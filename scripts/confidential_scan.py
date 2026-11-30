#!/usr/bin/env python3
"""Keep confidential material out of the LinkTriage repo.

Scans staged content (default), all tracked and untracked non-ignored files
(--all), or the given paths for:
  1. the owner's private terms in .confidential-patterns.txt (gitignored): one
     case-insensitive regex per line, '#' comments, 'allow: <regex>' exceptions.
     Findings name the pattern's line number, never the term itself.
  2. generic secrets and network identifiers.

Usage: python3 scripts/confidential_scan.py [--staged | --all | PATH ...]
Exit status: 0 clean, 1 findings, 2 setup error.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_FILE = ROOT / ".confidential-patterns.txt"
SKIP_NAMES = {".confidential-patterns.txt", ".confidential-patterns.example.txt"}
SKIP_PREFIXES = (".git/", ".venv/", "runs/", "evals/results/")
MAX_BYTES = 2_000_000

GENERIC: dict[str, re.Pattern[str]] = {
    "anthropic-api-key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{16,}"),
    "aws-access-key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private-key-block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "secret-assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|secret|password|passwd|token)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"
    ),
    "private-ipv4": re.compile(
        r"\b(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b"
    ),
    "email-address": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}
SAFE_EMAIL = re.compile(r"(?i)(?:@example\.(?:com|org|net)$|@users\.noreply\.github\.com$|^noreply@)")

Pattern = re.Pattern[str]


def _compile(expr: str) -> Pattern:
    try:
        return re.compile(expr, re.IGNORECASE)
    except re.error:
        return re.compile(re.escape(expr), re.IGNORECASE)


def load_private() -> tuple[list[tuple[int, Pattern]], list[Pattern]]:
    patterns: list[tuple[int, Pattern]] = []
    allows: list[Pattern] = []
    if not PRIVATE_FILE.exists():
        return patterns, allows
    for number, raw in enumerate(PRIVATE_FILE.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("allow:"):
            allows.append(_compile(line[len("allow:"):].strip()))
        else:
            patterns.append((number, _compile(line)))
    return patterns, allows


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def _walk() -> list[str]:
    names: list[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in {".git", ".venv", "__pycache__", "node_modules"}]
        for filename in filenames:
            names.append(str(Path(dirpath, filename).relative_to(ROOT)))
    return names


def targets(mode: str, paths: list[str]) -> list[tuple[str, bytes]]:
    if paths:
        return [(p, Path(p).read_bytes()) for p in paths if Path(p).is_file()]
    if mode == "staged":
        listing = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode()
        names = [n for n in listing.split("\0") if n]
        return [(n, _git("show", f":{n}")) for n in names]
    try:
        listing = _git("ls-files", "-z", "--cached", "--others", "--exclude-standard").decode()
        names = [n for n in listing.split("\0") if n]
    except (subprocess.CalledProcessError, FileNotFoundError):
        names = _walk()
    return [(n, (ROOT / n).read_bytes()) for n in names if (ROOT / n).is_file()]


def _skip(name: str) -> bool:
    norm = name.replace("\\", "/")
    return Path(norm).name in SKIP_NAMES or norm.startswith(SKIP_PREFIXES)


def _matches(text: str, pattern: Pattern) -> list[re.Match[str]]:
    """Match against a copy with '_' read as a space, so \\bTerm\\b also catches Term_notes.

    The copy has the same length as the original, so match spans index both.
    """
    return list(pattern.finditer(text.replace("_", " ")))


def _redact(text: str, private: list[tuple[int, Pattern]]) -> str:
    """Hide every private term so a finding never echoes one."""
    spans = sorted((m.start(), m.end()) for _, p in private for m in _matches(text, p))
    merged: list[list[int]] = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    for start, end in reversed(merged):
        text = text[:start] + "[...]" + text[end:]
    return text


def _mask(line: str, start: int, end: int, hide_all: bool, private: list[tuple[int, Pattern]]) -> str:
    hit = line[start:end]
    if hide_all:
        shown = "[...]"
    else:
        shown = hit[:2] + "..." + hit[-2:] if len(hit) > 6 else "..."
    return _redact(line[:start] + shown + line[end:], private).strip()[:160]


def scan(name: str, blob: bytes, private: list[tuple[int, Pattern]], allows: list[Pattern]) -> list[str]:
    findings: list[str] = []
    shown_name = _redact(name, private)
    for number, pattern in private:
        if _matches(name, pattern):
            findings.append(f"{shown_name}: file path matches private term #{number}")
    if len(blob) > MAX_BYTES or b"\0" in blob[:8192]:
        return findings
    text = blob.decode("utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), start=1):
        for number, pattern in private:
            for match in _matches(line, pattern):
                if any(a.search(line[match.start():match.end()]) for a in allows):
                    continue
                snippet = _mask(line, match.start(), match.end(), True, private)
                findings.append(f"{shown_name}:{lineno}: private term #{number}: {snippet}")
        for rule, pattern in GENERIC.items():
            for match in pattern.finditer(line):
                hit = match.group(0)
                if rule == "email-address" and SAFE_EMAIL.search(hit):
                    continue
                if any(a.search(hit) for a in allows):
                    continue
                snippet = _mask(line, match.start(), match.end(), False, private)
                findings.append(f"{shown_name}:{lineno}: {rule}: {snippet}")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Block confidential material from the repo.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="scan staged content (default)")
    group.add_argument("--all", action="store_true", help="scan tracked and untracked, non-ignored files")
    parser.add_argument("paths", nargs="*", help="scan these files instead")
    args = parser.parse_args()

    private, allows = load_private()
    if not PRIVATE_FILE.exists():
        print("note: .confidential-patterns.txt not found; only generic checks ran", file=sys.stderr)
    try:
        files = targets("all" if args.all else "staged", args.paths)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"error: could not list files ({exc}). Run inside a git repository or pass paths.", file=sys.stderr)
        return 2

    findings: list[str] = []
    scanned = 0
    for name, blob in files:
        if _skip(name):
            continue
        scanned += 1
        findings.extend(scan(name, blob, private, allows))

    if findings:
        print(f"BLOCKED: {len(findings)} possible confidential item(s). Fix them, or add a narrow 'allow:' line for a false positive.")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print(f"confidential scan: clean ({scanned} file(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
