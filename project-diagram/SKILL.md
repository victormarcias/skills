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

- One box per role. Its name says what the role is, never a file name.
- No file extensions, function names, constants, API routes, class names
  or framework service names anywhere. Anything that changes between
  iterations of the code stays out.
- Each box has the role's name and one short line saying what it does.
- No title or description on the page: only the drawing. The README
  explains the project.

## Categories and colors

The color says the module's type, never its brand: a vendor's product
takes the color of its role, not the vendor's color.

- Inputs: what starts the system or feeds it.
- Client: what a person uses to read and write through the system. It
  starts the exchange, so it is not an output, and its arrow is two-way.
- Logic: the system's own code that moves and transforms data.
- Data: rules, settings and stored values the logic reads. The
  platform's own config store (ids and keys kept by the runtime, not by
  the code) is named after the platform's config and is external.
- Outputs: where the system writes on its own.

External things (frameworks, libraries, external APIs, third-party
services) keep their category color and get a dashed border. The
system's own code has a solid border.

The developer's machine (setup and deploy) is a gray strip at the bottom,
outside the categories.

## Layout

- Three zones, left to right: inputs and client, the runtime container
  with the logic and data, outputs and external services. The container
  border is neutral. The left zone's label says only `INPUTS`, even with
  a client in it.
- Boxes sit on the template's grid, so every run lays out the same way.
- An external input may sit on the right when that keeps arrows from
  crossing; its color still says it is an input.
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
  top of a line.

## Iterating

When a module fits two categories, pick one, apply it and say why in one
line, instead of asking first. Each run publishes a new page with a new
link, and never touches a diagram published before. Within a run, each
change the user asks for republishes that run's page, so its link stays
the same.
