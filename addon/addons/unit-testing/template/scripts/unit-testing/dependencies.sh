#!/bin/sh
# Installs the dependencies of the project on GitHub: npm for package.json, and
# uv for pyproject.toml and requirements*.txt.
set -e
cd "$(dirname "$0")/../.."

if [ -f package-lock.json ]; then
  npm ci
elif [ -f package.json ]; then
  npm install
fi

if [ -f uv.lock ]; then
  uv sync --locked --all-extras --all-groups
  exit
fi
if grep -q '^\[project\]' pyproject.toml 2>/dev/null; then
  uv sync --all-extras --all-groups
fi
for file in requirements*.txt; do
  [ -f "$file" ] || continue
  [ -d .venv ] || uv venv
  uv pip install -r "$file"
done
