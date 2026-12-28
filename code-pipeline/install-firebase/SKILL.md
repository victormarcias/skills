---
name: install-firebase
description: Set up a new Firebase project for the repo in the current directory (hosting, functions, storage, secrets) and deploy it with a script the user runs. Use when the user runs /install-firebase or asks to create, set up or migrate the Firebase project of a repo.
model: sonnet
metadata:
  author: Victor Marcias
---

# Install Firebase

`setup.sh`, next to this file, does the setup. The user runs it: never run it
or any `firebase` or `gcloud` command yourself, and never read `.env` files.

1. **Check the repo** has a `firebase.json`. If not, ask the user to run
   `firebase init` first.

2. **Fix what breaks a first deploy**, showing each change:
   - Each `functions` entry in `firebase.json` has an `ignore` list with the
     dependency folder (`venv` or `node_modules`), caches, `.git` and logs.
   - Each HTTP function meant to be public declares its invoker as public.
     Protected ones check their own secret.
   - `.firebaserc`, every `.env` and the venv are gitignored, and each `.env`
     has an `.env.example`.

3. **Build the command.** Take the region and the secret names from the
   functions code, and ask for the project id. Give it in one line:

   ```bash
   ~/.claude/skills/install-firebase/setup.sh <id> --region <r> --secret <N>
   ```

   It runs from the repo's root, in a separate terminal: it asks questions and
   takes several minutes.

4. **On failure**, read the output the user pastes. A cause that applies to any
   repo is fixed in `setup.sh`.

5. **Migrating** from another project, once the new one works: list what to
   delete in the old one and how to move the custom domain, leaving the DNS
   records of email untouched. Deleting the whole old project needs the user to
   confirm it holds nothing else in use.
