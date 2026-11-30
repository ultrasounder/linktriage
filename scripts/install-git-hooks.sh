#!/usr/bin/env bash
# Install a git pre-commit hook that runs the confidentiality scan on staged content.
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
hook="$root/.git/hooks/pre-commit"
cat > "$hook" <<'EOF'
#!/usr/bin/env bash
exec python3 "$(git rev-parse --show-toplevel)/scripts/confidential_scan.py" --staged
EOF
chmod +x "$hook"
echo "Installed pre-commit hook: $hook"
