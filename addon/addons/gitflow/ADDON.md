---
model: sonnet
---

# gitflow

Sets the repo up for
[Gitflow](https://nvie.com/posts/a-successful-git-branching-model/): work goes
on `develop` or `feature/*`, and `main` only gets `release/*` and `hotfix/*`.

## Look

It needs `gh` signed in with admin access to the repo, an `origin` remote and a
first commit pushed to `main`. Fetch `origin`, then say why and stop when:

- one of those is missing, or the repo is a fork
  (`gh repo view --json isFork`);
- the local `main` has commits GitHub lacks (`git log origin/main..main`):
  `main` stops taking direct commits, so they would stay behind;
- `develop` exists only on this machine: the user pushes it first.

Read the current config:

```bash
gh api repos/{owner}/{repo}
gh api repos/{owner}/{repo}/rulesets
gh api repos/{owner}/{repo}/rulesets/<id>
```

## Install

Show the current default branch, merge methods, branch deletion and rulesets
next to what will change, and ask for confirmation before changing them.

A step that is already done is skipped, so installing again only changes what
differs. When a command fails, show its message and stop: never commit, force a
push, stash or switch branches to get past it.

1. Create `develop` from `main` when GitHub lacks it:
   `git push origin refs/remotes/origin/main:refs/heads/develop`.
2. Set the repo (`gh api -X PATCH repos/{owner}/{repo}`). Squash is for
   features; `main` takes only merge commits.

   | Setting                  | Value     |
   | ------------------------ | --------- |
   | `default_branch`         | `develop` |
   | `allow_merge_commit`     | `true`    |
   | `allow_squash_merge`     | `true`    |
   | `allow_rebase_merge`     | `false`   |
   | `delete_branch_on_merge` | `true`    |

3. Add the ruleset (`POST repos/{owner}/{repo}/rulesets`). When one of that
   name exists and differs, ask before replacing it.

   ```json
   {
     "name": "Protect main",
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
   ```

   Rulesets need a public repo or a paid plan. Without them, say so and keep
   the rest.

4. Point the clone at the new default (`git remote set-head origin develop`).
5. Check out `develop`, unless uncommitted changes prevent it. Never commit,
   push or stash to get there.

## Check

Read the config again and compare it with the table and the ruleset. Report
what changed, with the previous values.

## Remove

Look for the `develop` default branch, the settings of the table and the
`Protect main` ruleset. After the confirmation, go back to GitHub's defaults:

- `main` is the default branch.
- `allow_merge_commit`, `allow_squash_merge` and `allow_rebase_merge` are
  `true`.
- `delete_branch_on_merge` is `false`.
- The `Protect main` ruleset is deleted.

No branch is deleted.
