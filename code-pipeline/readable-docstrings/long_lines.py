#!/usr/bin/env python3
"""Lists changed lines over 80 columns, or cut short, in Git repos.

Usage: long_lines.py [--markdown | --code] [--all | repo ...]. With no
argument it checks the repo of the current directory; with --all, every repo
under PROJECTS_ROOT. --markdown looks only at .md files and --code at every
other file. Checks the lines added against HEAD and every
line of untracked text files. Skips forks (a repo with an `upstream`
remote), clean repos, Markdown table rows, frontmatter, and lines with no
spaces. Python files use 88 columns. Emoji and wide characters count as 2 columns. In Markdown, a
changed line is also cut short when it ends before column 60 and the next
line of its paragraph starts with a word that would fit on it. A line
ending in a colon, and a next line starting with emphasis, mark a
deliberate break. Prints `path:line: width` or `path:line: short`, one per
line.
"""
import os
import re
import subprocess
import sys
import unicodedata

LIMIT = 80
PYTHON_LIMIT = 88
SHORT = 60
ONLY = None  # "markdown", "code" or None for every file


def width(text):
    total = 0
    for ch in text:
        if unicodedata.combining(ch) or ch in "‍️︎":
            continue
        wide = unicodedata.east_asian_width(ch) in ("W", "F")
        total += 2 if wide else 1
    return total


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", repo, *args], capture_output=True, text=True,
    ).stdout


def skip(line):
    stripped = line.strip()
    return stripped.startswith("|") or " " not in stripped


BREAKS = re.compile(r"\s*([-*+>#|_]|\d+\.|```|<)")


def short_lines(path):
    """Markdown lines whose paragraph's next word would still fit."""
    try:
        lines = open(path, encoding="utf-8").read().split("\n")
    except (OSError, UnicodeDecodeError):
        return set()
    found, fenced = set(), False
    for i, line in enumerate(lines[:-1]):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        following = lines[i + 1]
        if fenced or not line.strip() or not following.strip():
            continue
        if BREAKS.match(following) or line.endswith(("  ", ":")):
            continue
        word = following.split()[0]
        if width(line) < SHORT and width(line) + 1 + width(word) <= LIMIT:
            found.add(i + 1)
    return found


def frontmatter_lines(path):
    try:
        lines = open(path, encoding="utf-8").read().split("\n")
    except (OSError, UnicodeDecodeError):
        return set()
    if not path.endswith(".md") or not lines or lines[0] != "---":
        return set()
    for i, line in enumerate(lines[1:], start=2):
        if line == "---":
            return set(range(1, i + 1))
    return set()


def added_lines(repo):
    found = {}
    current, number = None, 0
    for line in git(repo, "diff", "-U0", "HEAD").split("\n"):
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            number = int(re.search(r"\+(\d+)", line).group(1))
        elif line.startswith("+") and current:
            found.setdefault(current, []).append((number, line[1:]))
            number += 1
    untracked = git(repo, "ls-files", "--others", "--exclude-standard")
    for path in filter(None, untracked.split("\n")):
        try:
            text = open(os.path.join(repo, path), encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        found[path] = list(enumerate(text.split("\n"), start=1))
    return found


def check(repo):
    if "upstream" in git(repo, "remote").split():
        return
    for path, lines in added_lines(repo).items():
        if (ONLY == "markdown") != path.endswith(".md") and ONLY:
            continue
        full = os.path.join(repo, path)
        front = frontmatter_lines(full)
        short = short_lines(full) if path.endswith(".md") else set()
        limit = PYTHON_LIMIT if path.endswith((".py", ".pyi")) else LIMIT
        for number, line in lines:
            if number in front:
                continue
            if number in short:
                print(f"{full}:{number}: short")
            elif not skip(line) and width(line) > limit:
                print(f"{full}:{number}: {width(line)}")


def main():
    global ONLY
    args = sys.argv[1:]
    for flag in ("markdown", "code"):
        if "--" + flag in args:
            ONLY = flag
            args.remove("--" + flag)
    top = git(".", "rev-parse", "--show-toplevel").strip()
    if args == ["--all"]:
        root = os.path.expanduser(os.environ.get("PROJECTS_ROOT", ""))
        if not root:
            sys.exit("Set PROJECTS_ROOT to the folder that holds the repos.")
        args = [os.path.join(root, n) for n in sorted(os.listdir(root))]
    repos = args or ([top] if top else [])
    for repo in repos:
        if os.path.isdir(os.path.join(repo, ".git")):
            check(os.path.abspath(repo))


main()
