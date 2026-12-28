#!/usr/bin/env bash
# Sets up the Firebase project of the repo in the current directory and deploys
# it. Safe to run again: each step skips what is already done.
#
# Usage: setup.sh <project-id> [--region <region>] [--secret <NAME>]...
set -euo pipefail

usage="Usage: setup.sh <project-id> [--region <region>] [--secret <NAME>]..."
project="${1:?$usage}"
shift
region="us-central1"
secrets=()
while [ $# -gt 0 ]; do
  case "$1" in
    --region) region="${2:?$usage}" ;;
    --secret) secrets+=("${2:?$usage}") ;;
    *) echo "$usage" >&2; exit 1 ;;
  esac
  shift 2
done

step() { printf '\n== %s\n' "$1"; }
pause() { read -r -p "$1 Then press Enter. " _; }

[ -t 0 ] || { echo "Run this in an interactive terminal." >&2; exit 1; }
[ -f firebase.json ] || { echo "No firebase.json here." >&2; exit 1; }
for tool in firebase node openssl curl; do
  command -v "$tool" >/dev/null || { echo "Missing: $tool" >&2; exit 1; }
done

# Prints the result of a JS expression over firebase.json (`c`).
config() {
  node -e 'const c = require("./firebase.json");
    const f = [].concat(c.functions || []);
    console.log(eval(process.argv[1]))' "$1"
}

step "Project"
# Captured first: `grep -q` on a pipe can fail under pipefail.
projects="$(firebase projects:list --json)"
if ! grep -qF "\"projectId\": \"$project\"" <<<"$projects"; then
  firebase projects:create "$project"
fi
firebase use "$project" --alias default

step "Console steps"
console="https://console.firebase.google.com/project/$project"
echo "Billing (Blaze plan): $console/usage/details"
if [ "$(config '!!c.storage')" = true ]; then
  echo "Storage bucket:       $console/storage"
fi
pause "Finish them."

step "Env files"
for example in .env.example */.env.example; do
  [ -f "$example" ] || continue
  env_file="${example%.example}"
  [ -f "$env_file" ] && continue
  cp "$example" "$env_file"
  pause "Fill in $env_file."
done

step "Function dependencies"
config 'f.map(x => [x.source || "functions", x.runtime || "node"]
  .join(" ")).join("\n")' | while read -r source runtime; do
  [ -n "$source" ] || continue
  case "$runtime" in
    python*)
      version="${runtime#python}"
      python="python${version:0:1}.${version:1}"
      venv="$PWD/$source/venv"
      # A venv breaks when its folder moves: it stores absolute paths.
      if ! grep -qF -- "$venv" "$venv/pyvenv.cfg" 2>/dev/null; then
        "$python" -m venv --clear "$venv"
      fi
      "$venv/bin/pip" install -q -r "$source/requirements.txt" </dev/null
      ;;
    *) npm --prefix "$source" install </dev/null ;;
  esac
done

step "Secrets"
for name in ${secrets[@]+"${secrets[@]}"}; do
  if ! firebase functions:secrets:get "$name" --project "$project" \
    >/dev/null 2>&1; then
    openssl rand -hex 32 | tr -d '\n' |
      firebase functions:secrets:set "$name" --data-file - \
        --project "$project"
  fi
  # The cloud value wins over whatever .env holds.
  value="$(firebase functions:secrets:access "$name" --project "$project")"
  rest="$(grep -v "^$name=" .env 2>/dev/null || true)"
  printf '%s\n%s=%s\n' "$rest" "$name" "$value" >.env
done

step "Deploy"
targets="$(config '["hosting", "functions", "storage", "firestore"]
  .filter(k => c[k]).join()')"
deploy() { firebase deploy --project "$project" --only "$targets"; }
# A first deploy of functions fails until the region has a cleanup policy.
if ! deploy; then
  firebase functions:artifacts:setpolicy --location "$region" \
    --project "$project" --force
  deploy
fi

if [ "$(config '!!c.hosting')" = true ]; then
  step "Check"
  url="https://$project.web.app"
  curl -sS -o /dev/null -w "$url -> %{http_code}\n" "$url/"
fi
