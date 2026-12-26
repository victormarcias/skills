#!/usr/bin/env bash

# Script that sets up a GitHub repo for Gitflow: develop, merge methods and a
# protected main.
# author: @victormarcias
#
# Usage: install-gitflow.sh <repo>
#   repo  path to the repo

set -euo pipefail

RULESET='Protect main'

function stop {
    printf '⚠️ - %s\n' "$1" >&2
    exit 1
}

function checkRepo {
    git rev-parse --git-dir > /dev/null 2>&1 || stop 'This is not a git repo.'
    git remote get-url origin > /dev/null 2>&1 \
        || stop 'The repo has no origin remote.'
    [ "$(gh repo view "$(git remote get-url origin)" --json isFork \
        --jq .isFork)" = false ] \
        || stop 'The repo is a fork, or GitHub cannot be reached.'
    git fetch --quiet origin || stop 'Could not fetch origin.'
    git show-ref --verify --quiet refs/remotes/origin/main \
        || stop 'GitHub has no main branch yet: push the first commit to it.'

    # They would stay behind on main, which no longer takes direct commits
    if git show-ref --verify --quiet refs/heads/main \
        && [ -n "$(git rev-list origin/main..main)" ]
    then
        stop 'The local main has commits that are not on GitHub.'
    fi
}

function createDevelop {
    if git show-ref --verify --quiet refs/remotes/origin/develop
    then
        printf '✅ - develop is already on GitHub.\n'
    elif git show-ref --verify --quiet refs/heads/develop
    then
        stop 'develop exists only on this machine: push it first.'
    else
        git push --quiet origin refs/remotes/origin/main:refs/heads/develop
        printf '🌱 - Created develop from main.\n'
    fi
}

function setRepo {
    # Squash is for features; main takes only merge commits
    gh repo edit "$1" --default-branch develop --enable-merge-commit \
        --enable-squash-merge --enable-rebase-merge=false \
        --delete-branch-on-merge > /dev/null
    git remote set-head origin develop > /dev/null
    printf '✅ - develop is the default branch.\n'
    printf '✅ - Pull requests use merge commit or squash, '
    printf 'and merged branches are deleted.\n'
}

function protectMain {
    local found
    if ! found=$(gh api "repos/$1/rulesets" --jq '.[].name' 2>&1)
    then
        if grep -q 'Upgrade to GitHub' <<< "$found"
        then
            printf '⏭️ - GitHub cannot protect main: it needs a public repo'
            printf ' or a paid plan.\n'
            return
        fi
        stop "Could not read the rulesets: $found"
    fi
    if grep -qx -- "$RULESET" <<< "$found"
    then
        printf '✅ - main is already protected on GitHub.\n'
        return
    fi
    gh api "repos/$1/rulesets" --input - > /dev/null << JSON
{
  "name": "$RULESET",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": { "include": ["refs/heads/main"], "exclude": [] }
  },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    {
      "type": "pull_request",
      "parameters": {
        "allowed_merge_methods": ["merge"],
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false
      }
    }
  ]
}
JSON
    printf '🔒 - main only takes pull requests on GitHub.\n'
}

cd "${1:?Usage: install-gitflow.sh <repo>}"
checkRepo
SLUG=$(gh repo view "$(git remote get-url origin)" --json nameWithOwner \
    --jq .nameWithOwner)
createDevelop
setRepo "$SLUG"
protectMain "$SLUG"
git switch --quiet develop
printf '📍 - On develop.\n'
