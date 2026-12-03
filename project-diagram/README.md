# project-diagram

![Example architecture diagram, from inputs through modules to output](example.svg)

`/project-diagram` reads the code of the current repo and draws a
holistic architecture diagram: one box per role, colored by type (inputs,
client, logic, data, outputs), dashed borders for third-party services and
arrows that follow the data from input to output, with no file or
function names.

It writes a page from [template.html](template.html) in the agent's
scratch folder, publishes it as a private page and never touches the
repo. Instructions: [SKILL.md](SKILL.md).
