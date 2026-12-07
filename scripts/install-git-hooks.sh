#!/bin/sh
set -eu

repo_root="$(git rev-parse --show-toplevel)"
cd "$repo_root"

git config core.hooksPath .githooks
chmod +x \
  .githooks/pre-push \
  scripts/docpact \
  scripts/docpact-gate.sh \
  scripts/build-docpact-0.1.9.sh \
  scripts/validate-changed-xml.py \
  scripts/test-docpact-scripts.sh

echo "Configured git hooks: core.hooksPath=.githooks"
