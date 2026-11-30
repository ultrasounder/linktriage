"""Repository paths. Resolved from the package location so the CLI works from any cwd."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = ROOT / "schemas"
PROMPTS_DIR = ROOT / "prompts"
CONFIG_DIR = ROOT / "config"
RUNS_DIR = ROOT / "runs"
