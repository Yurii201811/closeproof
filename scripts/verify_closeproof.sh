#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

# Exercise fresh generation without resetting the reviewer's saved case.
verification_dir="$(mktemp -d)"
trap 'rm -rf -- "$verification_dir"' EXIT
python3 -m accounting_agent.cli closeproof-demo --output "$verification_dir"
python3 -m unittest tests.test_closeproof tests.test_closeproof_media
npm --prefix apps/closeproof-web test
npm --prefix apps/closeproof-web run build
diff -qr apps/closeproof-web/dist plugins/closeproof/assets/web
python3 -m unittest discover
python3 -m json.tool plugins/closeproof/.codex-plugin/plugin.json >/dev/null

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git diff --check
fi

echo "BalanceDocket verification passed"
