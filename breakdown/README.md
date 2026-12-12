# breakdown

`/breakdown` takes a larger task from the conversation, splits it into ordered
steps and goes through them one by one. Wherever a step needs a decision, it
asks a multiple-choice question with a recommended option, and a step with
nothing to choose is just done. Each question comes with clickable links to
the URLs it is about, VS Code links to the files with large changes, and a
table or chart only when it makes the choice clearer.

Each answer is applied before the next step, as uncommitted changes in the
working tree. It touches only the files the steps are about. Instructions:
[SKILL.md](SKILL.md).
