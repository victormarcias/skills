# Turn /addon into a skill of nine guides that a subagent follows

`/addon` is one short skill and nine `ADDON.md` guides. A subagent follows each
guide with the model it declares and adapts the tool to the repo. Four skills
become addons, and the installer, its records and its tests are deleted.

## Weight of each addon

Bytes of all the files of each addon, READMEs aside.

| Addon                               | Reference | Now   | Change |
| ----------------------------------- | --------- | ----- | ------ |
| `firebase`                          | 5440      | 5849  | +8%    |
| `sponsor`                           | 1080      | 860   | -20%   |
| `pr-agent`                          | 3023      | 3228  | +7%    |
| `gitflow`                           | 4437      | 3336  | -25%   |
| `unit-testing` + `mutation-testing` | 13758     | 10705 | -22%   |
| `demo`                              | 2868      | 2747  | -4%    |
| `readme-images`                     | 4370      | 4314  | -1%    |
| `linter`                            | ~3000     | 2578  | -14%   |

No addon grew much: the largest increase is `firebase` (+409 bytes), which adds
the steps to remove it.

`addon/SKILL.md` is 3055 bytes.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
