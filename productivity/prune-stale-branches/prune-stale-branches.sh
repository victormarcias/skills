#!/usr/bin/env bash

# Script that deletes the local branches of one git repo whose pull request was
# merged. Branches with commits outside a merged pull request are kept.
# It needs the GitHub CLI (gh), signed in.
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

function localBranches {
    git for-each-ref --format='%(refname:short)' refs/heads \
        | grep -Ev "^($PROTECTED_BRANCHES)$"
}

function mergedPulls {
    # One line per merged PR: number, head commit and branch. The origin is
    # explicit because gh looks at the parent repo when it runs in a fork.
    gh pr list -R "$(git remote get-url origin)" --state merged --limit 1000 \
        --json number,headRefOid,headRefName \
        --jq '.[] | "\(.number) \(.headRefOid) \(.headRefName)"' 2> /dev/null
}

function isMerged {
    # Squash merges are never "merged" for git, so the branch is compared with
    # the head commit of its PR: it is merged when it adds no commit to it.
    local branch=$1 pulls=$2 number oid name
    while read -r number oid name
    do
        [ "$name" = "$branch" ] || continue
        # GitHub keeps the head of a PR after its branch is deleted
        git cat-file -e "$oid" 2> /dev/null \
            || git fetch origin "refs/pull/$number/head" > /dev/null 2>&1 \
            || continue
        git merge-base --is-ancestor "refs/heads/$branch" "$oid" \
            2> /dev/null && return 0
    done <<< "$pulls"
    return 1
}

function pruneLocalBranches {
    # Fetching first: if it fails (offline, no access) nothing gets deleted
    if ! git fetch --prune origin > /dev/null 2>&1
    then
        printf '⚠️ - Could not fetch origin, skipping.\n'
        return
    fi

    local current candidates pulls branches answer branch
    current=$(git symbolic-ref --short -q HEAD)
    candidates=$(localBranches)
    if [ -z "$candidates" ]
    then
        printf '✅ - Nothing to prune.\n'
        return
    fi

    if ! pulls=$(mergedPulls)
    then
        printf '⚠️ - Could not read the pull requests, skipping.\n'
        return
    fi

    branches=''
    while IFS= read -r branch
    do
        if ! isMerged "$branch" "$pulls"
        then
            printf '⏭️ - Keeping \033[1;33m%s\033[0m: not merged.\n' "$branch"
        elif [ "$branch" = "$current" ]
        then
            # The checked out branch can't be deleted
            printf '⏭️ - Keeping \033[1;33m%s\033[0m: checked out.\n' \
                "$branch"
        else
            branches+="$branch"$'\n'
        fi
    done <<< "$candidates"
    branches=${branches%$'\n'}

    if [ -z "$branches" ]
    then
        printf '✅ - Nothing to prune.\n'
        return
    fi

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
        # -D because git doesn't see squash merges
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
