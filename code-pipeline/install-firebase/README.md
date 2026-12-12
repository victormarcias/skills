# install-firebase

`/install-firebase` sets up a new Firebase project for the repo you are in. The
agent fixes what would break the first deploy and hands you the command for
[setup.sh](setup.sh), which creates the project, installs dependencies, sets
secrets and deploys. Instructions: [SKILL.md](SKILL.md).

You run the script, so your Google credentials stay with the Firebase CLI. It
needs `firebase`, `node` and a billing account.
