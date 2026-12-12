---
name: project-diagram
description: "Draw a holistic architecture diagram of the current project from its code: modules by role, colored by type (inputs, client, logic, data, outputs), dashed borders for external services, arrows following the data from input to output. Published as a private page. Use when the user runs /project-diagram or asks for an architecture diagram of a repo."
model: sonnet
metadata:
  author: Victor Marcias
---

# Project diagram

Input: the repo in the current directory, or the path the user gives.
The result is one inline SVG on a page built from
[template.html](template.html), published as a private web page when the
agent can publish one, or else opened in the browser. Write the file in
the agent's scratch folder, never in the repo, and never commit it.

## Read the code

Read the repo's `AGENTS.md`, README and the entry points first. Find the
modules, what starts the system, what it reads, what it writes and which
outside services it calls. Then group the code by role, not by file.

## What the diagram shows

The view is holistic, not detailed:

- One box per role. Its name is the role's concept alone: never a file
  name, and never a detail of how it works or is configured.
- No file extensions, function names, constants, API routes, class names
  or framework service names anywhere. Anything that changes between
  iterations of the code or with a setting stays out. A third-party
  service shows its product name.
- Each box has the role's name and one short line saying what it does.
- No title or description on the page: only the drawing. The README
  explains the project.

## Categories and colors

The color says the module's type, never its brand: a vendor's product
takes the color of its role, not the vendor's color.

- Inputs: what comes from the user's side: the user's own sources and
  what starts each run.
- Client: what a person uses to read and write through the system. It
  starts the exchange, so it is not an output, and its arrow is two-way.
- Logic: the system's own code that moves and transforms data.
- Data: rules, settings and stored values the logic reads. The
  platform's own config store (ids and keys kept by the runtime, not by
  the code) is named after the platform's config.
- Outputs: where the system writes on its own.

A third-party service the code calls is part of the system: its box
sits inside the runtime container, beside the logic that uses it, in
its category color with a dashed border. Third-party means from a
vendor other than the platform's: every service from the platform's own
vendor is part of the system, with a solid border, and so is the
project's own code, wherever it is hosted.

A source the system reads from and writes back to is one box, linked
both ways.

The developer's machine (setup and deploy) is always a gray strip at the
bottom, outside the categories, with one build arrow to every part it
deploys.

## Layout

- Three zones, left to right: inputs and client, the runtime container
  with the logic and data, outputs. The container border is neutral.
  Every zone label sits above its zone, outside any box. The left zone's
  label says only `INPUTS`, even with a client in it.
- Boxes sit on the template's grid, so every run lays out the same way.
- The main path's logic modules have a border 1px thicker than the
  rest. Every box keeps the same size.
- The main path, from the first logic module to the one that writes the
  output, stacks down the container's left column, so its arrows run
  straight down. Each supporting module sits in the right column, on the
  row of the module it feeds, so its arrow is one straight horizontal
  line.
- Every box keeps the grid's height. The layout serves the arrows, not
  the modules' importance: the link with the most arrows or labels gets
  the straight row, and a single plain arrow takes the bend. Every
  other input sits on a row of the module it enters, so its arrow is one
  straight horizontal line. A second arrow into the same module enters
  the container and turns once to reach the module's top or bottom.
- Arrows run only horizontal and vertical, with as few bends as
  possible, never diagonal.
- The legend sits small at the bottom right, inside the drawing, with
  one entry per category, External, and the two arrow styles (Runtime,
  Build).
- Light and dark themes, through the template's tokens.

## Arrows

- Arrows follow the data, from input to output, so the main path reads in
  one line from the first input to the last output.
- An input enters the module that starts the flow, not the module that
  fetches it.
- Each data box has one arrow, into the logic module that depends on it
  most.
- Line style says when the arrow happens. Solid: at runtime, every data
  flow and config read included. Dashed: at build time, only from the
  developer's machine.
- A label only where the arrow is not obvious, in a few words, never on
  top of a line. A horizontal arrow's label sits above it.
- Only two links are two-way: a client and its entry point, and an input
  the system writes back to. Every other link follows the main flow one
  way, even where the code also reads back.
- A two-way link is one arrow with two heads. When its directions need
  labels, it is two parallel arrows instead, one per direction, each
  with its own label.

## Check before publishing

- Every box name is a concept alone. A name that carries an interval, a
  count, a provider or any other setting drops it.
- Only third-party services have a dashed border, and they sit inside
  the container.
- Every input arrow is straight.
- Every horizontal arrow's label sits above its line.
- Two-way links are only the client's and an input's write-back, and
  every data box has exactly one arrow.
- Every box inside the container sits exactly on the grid's rows and
  columns. When supporting boxes outnumber the free rows, the ones that
  feed the same module merge into one box, except a third-party service,
  which keeps its own.
- The developer strip, the zone labels and the legend are all there.

## Iterating

When a module fits two categories, pick one, apply it and say why in one
line, instead of asking first. Each run publishes a new page with a new
link, and never touches a diagram published before. Within a run, each
change the user asks for republishes that run's page, so its link stays
the same.
