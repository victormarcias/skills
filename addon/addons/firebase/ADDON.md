---
model: sonnet
---

# firebase

A Firebase project for the repo: hosting, functions, storage and secrets.
`setup.sh`, next to this file, does the setup. The user runs it: never run it
or any `firebase` or `gcloud` command yourself, and never read `.env` files.

## Look

The repo needs a `firebase.json`. If it has none, ask the user to run
`firebase init` first. Read `.firebaserc`, `.gitignore` and the functions code.

## Install

1. **Fix what breaks a first deploy**, showing each change:
   - Each `functions` entry in `firebase.json` has an `ignore` list with the
     dependency folder (`venv` or `node_modules`), caches, `.git` and logs.
   - Each HTTP function meant to be public declares its invoker as public.
     Protected ones check their own secret.
   - `.firebaserc`, every `.env` and the venv are gitignored, and each `.env`
     has an `.env.example`.

2. **Build the command.** Take the region and the secret names from the
   functions code, and ask for the project id. Give it in one line, with the
   path written from the home folder:

   ```bash
   bash ~/.claude/skills/addon/addons/firebase/setup.sh \
     <id> --region <r> --secret <N>
   ```

   It runs from the repo's root, in a separate terminal: it asks questions and
   takes several minutes.

3. **Migrating** from another project, once the new one works: list what to
   delete in the old one and how to move the custom domain, leaving the DNS
   records of email untouched. Deleting the whole old project needs the user to
   confirm it holds nothing else in use.

## Check

Ask the user to paste the output. The script ends with the deploy and, with
hosting, the status of the site. A failure whose cause applies to any repo is
fixed in `setup.sh`.

## Remove

Look for `firebase.json`, `.firebaserc`, the rules and index files that
`firebase.json` names, the deploy workflows, the Firebase packages and scripts
in the manifests, and the Firebase lines of `.gitignore`. Code of the project
that calls Firebase is listed for the user, not edited. `.env` files stay.

The cloud project is not touched. Give the link to its console, with the id
from `.firebaserc`: `https://console.firebase.google.com/project/<id>`.
