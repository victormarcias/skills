#!/usr/bin/env bash

# Script that deletes the local branches of one git repo whose upstream was
# deleted on the remote.
# author: @victormarcias
#
# Usage: prune-stale-branches.sh [-n] [-y] <repo>
#   -n    dry run: only list what would be deleted
#   -y    don't ask for confirmation before deleting
#   repo  path to the repo

set -u

PROTECTED_BRANCHES='main|master|develop'
DRY_RUN=false
ASSUME_YES=false

function goneBranches {
    # A branch is 'gone' when its upstream was deleted in origin (usually
    # because the PR was merged). for-each-ref is stable, unlike parsing
    # `git branch -vv`, and it doesn't depend on the remote being 'origin'.
    git for-each-ref --format='%(refname:short)|%(upstream:track)' refs/heads \
        | awk -F'|' '$2 == "[gone]" {print $1}' \
        | grep -Ev "^($PROTECTED_BRANCHES)$"
}

function pruneLocalBranches {
    # Fetching first: if it fails (offline, no access) nothing gets deleted
    if ! git fetch --prune origin > /dev/null 2>&1
    then
        printf '⚠️ - Could not fetch origin, skipping.\n'
        return
    fi

    local current branches answer branch
    current=$(git symbolic-ref --short -q HEAD)
    branches=$(goneBranches)

    # The checked out branch can't be deleted
    if [ -n "$current" ] && grep -qx -- "$current" <<< "$branches"
    then
        printf '⏭️ - Keeping checked out branch \033[1;33m%s\033[0m.\n' \
            "$current"
        branches=$(grep -vx -- "$current" <<< "$branches")
    fi

    if [ -z "$branches" ]
    then
        printf '✅ - Nothing to prune.\n'
        return
    fi

    # `git branch -D` is needed because squash merges are never "merged" for
    # git, but it also means a branch deleted in origin WITHOUT being merged
    # loses its local commits. That's why we show the list first.
    printf '%s\n' "$branches" | sed 's/^/   - /'
    $DRY_RUN && return

    if ! $ASSUME_YES
    then
        read -r -p "   Delete these branches? [y/N] " answer
        [[ "$answer" =~ ^[Yy]$ ]] || return
    fi

    # Git prints the sha of each deleted branch: `git branch <name> <sha>`
    # (or the reflog) brings it back if it was a mistake.
    while IFS= read -r branch
    do
        printf '🔥 - '
        git branch -D "$branch"
    done <<< "$branches"
}

while getopts 'ny' option
do
    case $option in
        n) DRY_RUN=true ;;
        y) ASSUME_YES=true ;;
        *) exit 1 ;;
    esac
done
shift $((OPTIND - 1))

REPO=${1:?Usage: prune-stale-branches.sh [-n] [-y] <repo>}

if [ ! -e "$REPO/.git" ]
then
    printf '⚠️ - \033[1;31m%s\033[0m is not a git repo.\n' "$REPO"
    exit 1
fi

# Repos without an origin have nothing to prune against
git -C "$REPO" remote get-url origin > /dev/null 2>&1 || exit 0

printf '🔍 - Checking \033[1;37m%s\033[0m local branches.\n' \
    "$(basename "$(cd "$REPO" && pwd)")"
cd "$REPO" && pruneLocalBranches
printf '\n'
