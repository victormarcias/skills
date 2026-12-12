---
name: breakdown
description: Split a larger task from the conversation into ordered steps and walk the user through them, asking a multiple-choice question wherever a step needs a decision and applying each answer before the next step. Use when the user runs /breakdown, usually after a long discussion or a report that left a big task open.
model: sonnet
metadata:
  author: Victor Marcias
---

# Breakdown

1. **Find the task:** the larger task discussed earlier in the conversation,
   or only the one the user named in the request. If there is none, say so
   and stop.
2. **Split it into steps,** in the order they have to happen. Each step is
   small enough to decide and apply on its own. Show the numbered list, one
   line per step, and start.
3. **One step at a time.** A step with a real choice is asked with
   `AskUserQuestion`, one question per call. A step with nothing to choose is
   just done. For a question:
   - It stands on its own: it names the repo, file or item and says in one
     line what was found, since the dialog may hide the chat.
   - 2–4 options, each a concrete outcome with its trade-off in the
     description. The recommended one goes first, marked `(Recommended)`.
   - Use `preview` when the options are concrete content to compare side by
     side (the resulting text, a diff, a snippet).
4. **Links before every question:** each URL, file or page the step refers
   to goes in the chat text right before the question, not only inside the
   dialog, where links are not clickable. URLs are written in full
   (`https://…`) so they open in the browser. A file gets a VS Code link
   (`vscode://file/<absolute path>:<line>`) only when the change to review in
   it is large (about 20 lines or more, or hard to judge from the chat).
5. **Context before the question, only when it helps the choice:**
   - A Markdown table when the options differ on several attributes, or the
     step covers several things at once (repos, files, branches).
   - A chart (`mcp__easel__chart`, when available) only for numbers across
     categories or over time. Never a chart for a single number or a yes/no.
6. **Act on each answer before the next step:** apply the decision if it is a
   change in the working tree, leaving it uncommitted. A free-text answer
   that changes the plan is followed as the user wrote it, and the remaining
   steps are adjusted. If an answer needs a follow-up to be applied, ask it
   next.
7. When the last step is done, stop.
