#!/usr/bin/env python3
"""Lists the actions of the last N messages of a session, one table row per step.

Only recorded events are read: messages, tool calls, their status and the
visible replies. With full, each step also shows its time, duration, exact
call and first output lines, and each message its model, tokens and hooks.
"""

import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, cast

NAME_WIDTH = 16
DETAIL_WIDTH = 48
LINE_WIDTH = 78
CALL_LINES = 6
OUTPUT_LINES = 5
DETAIL_KEYS = (
    "description",
    "file_path",
    "skill",
    "query",
    "url",
    "pattern",
    "task_id",
)

EMOJIS = {
    "Read": "📖",
    "Write": "📝",
    "Edit": "🔧",
    "NotebookEdit": "🔧",
    "Bash": "💻",
    "ToolSearch": "🔍",
    "WebSearch": "🌐",
    "WebFetch": "🌐",
    "Skill": "🧩",
    "Agent": "🤖",
    "TaskStop": "🛑",
}

Block = dict[str, Any]


@dataclass
class Step:
    emoji: str
    name: str
    detail: str
    failed: bool = False
    call: str = ""
    output: str = ""
    started: datetime | None = None
    ended: datetime | None = None
    only_full: bool = False


@dataclass
class Turn:
    prompt: str
    steps: list[Step] = field(default_factory=list[Step])
    reply: str = ""
    model: str = ""
    usage: dict[str, Block] = field(default_factory=dict[str, Block])


def cell(text: str, width: int) -> str:
    """Returns the first line of text, cut and safe to put in a table cell."""
    line = next((part.strip() for part in text.splitlines() if part.strip()), "")
    if len(line) > width:
        line = line[: width - 1] + "…"
    return line.replace("|", "\\|")


def blocks_of(content: object) -> list[Block]:
    """Returns the content blocks of a message, none for plain text."""
    return cast(list[Block], content) if isinstance(content, list) else []


def prompt_of(entry: dict[str, Any]) -> str:
    """Returns the text a person typed, or an empty string."""
    if entry.get("isMeta") or entry.get("isCompactSummary"):
        return ""
    content = entry["message"].get("content")
    if isinstance(content, str):
        text = content
    else:
        blocks = blocks_of(content)
        text = "\n".join(str(b.get("text", "")) for b in blocks if b["type"] == "text")
    command = re.search(r"<command-name>(.*?)</command-name>", text)
    if command:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.DOTALL)
        return f"{command[1]} {args[1] if args else ''}".strip()
    text = re.sub(r"<([\w-]+)[^>]*>.*?</\1>", "", text, flags=re.DOTALL).strip()
    return text


def step_of(tool: str, arguments: dict[str, Any]) -> Step:
    """Describes one tool call."""
    name = tool.split("__")[-1]
    emoji = "🔌" if tool.startswith("mcp__") else EMOJIS.get(tool, "🔹")
    path = str(arguments.get("file_path", ""))
    detail = next((str(arguments[k]) for k in DETAIL_KEYS if arguments.get(k)), "")
    if path:
        detail = Path(path).name
    if "/memory/" in path:
        emoji = "🧠"
    call = str(arguments.get("command") or path)
    if not call:
        call = json.dumps(arguments, ensure_ascii=False)
    return Step(emoji, name, detail, call=call)


def event_of(entry: dict[str, Any]) -> Step | None:
    """Describes something recorded outside the tool calls and replies."""
    if entry.get("subtype") == "model_refusal_no_fallback":
        return Step("🚫", "Safety block", "the response was stopped")
    attached: dict[str, Any] = entry.get("attachment") or {}
    if attached.get("type") == "hook_blocking_error":
        return Step("🪝", "Hook failed", str(attached.get("hookName", "")))
    if attached.get("type") == "hook_success":
        name = str(attached.get("hookName", ""))
        return Step("🪝", "Hook ok", name, only_full=True)
    return None


def time_of(entry: dict[str, Any]) -> datetime | None:
    """Returns when an entry was recorded, in local time."""
    stamp = str(entry.get("timestamp", ""))
    if not stamp:
        return None
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()


def output_of(content: object) -> str:
    """Returns the text of a tool result."""
    if isinstance(content, str):
        return content
    return "\n".join(str(b.get("text", "")) for b in blocks_of(content))


def read_turns(transcript: Path) -> list[Turn]:
    turns: list[Turn] = []
    pending: dict[str, Step] = {}
    for raw in transcript.read_text(encoding="utf-8").splitlines():
        entry: dict[str, Any] = json.loads(raw)
        kind = entry.get("type")
        if entry.get("isSidechain"):
            continue
        event = event_of(entry)
        if event and turns:
            event.started = time_of(entry)
            turns[-1].steps.append(event)
        if kind not in ("user", "assistant"):
            continue
        blocks = blocks_of(entry["message"].get("content"))
        results = [b for b in blocks if b.get("type") == "tool_result"]
        if kind == "user":
            for result in results:
                step = pending.get(result.get("tool_use_id", ""))
                if step:
                    step.failed = bool(result.get("is_error"))
                    step.output = output_of(result.get("content"))
                    step.ended = time_of(entry)
            prompt = "" if results else prompt_of(entry)
            if prompt.startswith("[Request interrupted"):
                if turns:
                    turns[-1].steps.append(Step("⛔", "Cancelled", "by the user"))
            elif prompt:
                turns.append(Turn(prompt))
            continue
        if not turns:
            continue
        message: Block = entry["message"]
        if message.get("usage"):
            turns[-1].model = str(message.get("model", ""))
            turns[-1].usage[str(message.get("id", ""))] = message["usage"]
        for block in blocks:
            if block.get("type") == "tool_use":
                step = step_of(block["name"], block.get("input", {}))
                step.started = time_of(entry)
                pending[block["id"]] = step
                turns[-1].steps.append(step)
            elif block.get("type") == "text" and block.get("text", "").strip():
                turns[-1].reply = block["text"]
    return turns


def is_verbose_run(turn: Turn) -> bool:
    """Tells whether a turn only asked for this log."""
    ran_skill = any(s.name == "Skill" and s.detail == "verbose" for s in turn.steps)
    return turn.prompt.startswith("/verbose") or ran_skill


def took(step: Step) -> str:
    """Returns how long a step ran, empty when it has no end."""
    if not step.started or not step.ended:
        return ""
    return f"{(step.ended - step.started).total_seconds():.1f}s"


def fenced(text: str, language: str, mark: str, limit: int) -> str:
    """Returns the first lines of text in a code block, empty without text."""
    lines = text.rstrip().replace("```", "'''").splitlines()
    if not lines:
        return ""
    shown = [f"{mark}{line}" for line in lines[:limit]]
    shown = [s if len(s) <= LINE_WIDTH else s[: LINE_WIDTH - 1] + "…" for s in shown]
    if len(lines) > limit:
        shown.append(f"  … {len(lines) - limit} more lines")
    body = "\n".join(shown)
    return f"```{language}\n{body}\n```\n"


def tokens_of(turn: Turn) -> str:
    """Returns the model and the tokens spent on one message."""
    keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    sent = sum(int(u.get(k) or 0) for u in turn.usage.values() for k in keys)
    got = sum(int(u.get("output_tokens") or 0) for u in turn.usage.values())
    return f"Model: {turn.model} · ↑{sent / 1000:.1f}k ↓{got / 1000:.1f}k"


def print_turn(number: int, turn: Turn, full: bool) -> None:
    print(f"**{number}.** {' '.join(turn.prompt.split())}\n")
    if full and turn.model:
        print(f"{tokens_of(turn)}\n")
    steps = [s for s in turn.steps if full or not s.only_full]
    extra = " Time | Took |" if full else ""
    print(f"| # | Type | Name | Detail |{extra}")
    print(f"|---:|:---:|---|---|{'---|---:|' if full else ''}")
    for index, step in enumerate(steps, 1):
        emoji = "❌" if step.failed else step.emoji
        name = cell(step.name, NAME_WIDTH)
        row = f"| {index} | {emoji} | {name} | {cell(step.detail, DETAIL_WIDTH)} |"
        if full:
            start = f"{step.started:%H:%M}" if step.started else ""
            row += f" {start} | {took(step)} |"
        print(row)
    tail = " | |" if full else ""
    if turn.reply:
        print(f"| | 💬 | Reply | {cell(turn.reply, DETAIL_WIDTH)} |{tail}")
    else:
        note = "nothing recorded: cancelled or local command"
        print(f"| | ⛔ | No reply | {note} |{tail}")
    print()
    if not full:
        return
    for index, step in enumerate(steps, 1):
        if step.call:
            print(f"**{index}. {step.emoji} {step.name}**\n")
            language = "json" if step.call.startswith("{") else "bash"
            print(fenced(step.call, language, "", CALL_LINES))
            # A diff block stays white: the arrow keeps lines from turning red.
            print(fenced(step.output, "diff", "→ ", OUTPUT_LINES))


def main() -> None:
    session = sys.argv[1]
    arguments = [a.lower() for a in sys.argv[2:]]
    full = "full" in arguments
    count = next((int(a) for a in arguments if a.isdigit()), 1)
    projects = Path.home() / ".claude" / "projects"
    transcript = next(projects.glob(f"*/{session}.jsonl"), None)
    if transcript is None:
        sys.exit(f"No transcript found for session {session}")
    # The last turn is the request being answered right now.
    turns = [t for t in read_turns(transcript)[:-1] if not is_verbose_run(t)]
    for number, turn in enumerate(turns[-count:], 1):
        print_turn(number, turn, full)


if __name__ == "__main__":
    main()
