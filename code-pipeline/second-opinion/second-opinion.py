#!/usr/bin/env python3
"""Sends the uncommitted changes of the current repo to an external reviewer.

Usage: second-opinion [--dry-run] ["what was asked"]
"""

import json
import os
import ssl
import subprocess
import sys
import urllib.request
from pathlib import Path

API_URL = "https://api.deepseek.com/chat/completions"
MODEL = os.environ.get("SECOND_OPINION_MODEL", "deepseek-v4-pro")
KEY_FILE = Path.home() / ".config/second-opinion/.env"
INSTRUCTIONS = Path(__file__).resolve().parent / "review.md"
SYSTEM_CERTS = "/etc/ssl/cert.pem"
MAX_CHARS = 300_000
SECRET_SUFFIXES = (".env", ".pem", ".key", ".p12", ".clasp.json")
SECRET_WORDS = ("secret", "credential")
LOCKS = (
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "poetry.lock",
    "uv.lock",
)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True, errors="replace"
    ).stdout


def is_secret(name: str) -> bool:
    parts = Path(name.lower()).parts
    base = parts[-1]
    if base.endswith(".example"):
        return False
    if base.startswith(".env.") or base.endswith(SECRET_SUFFIXES):
        return True
    return any(word in part for part in parts for word in SECRET_WORDS)


def changed_files() -> list[str]:
    """Modified and untracked files, minus ignored, secret and lock ones."""
    names = git("diff", "--name-only", "-z", "HEAD").split("\0")
    names += git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
    return sorted(
        {n for n in names if n and not is_secret(n) and Path(n).name not in LOCKS}
    )


def payload(files: list[str]) -> str:
    """The diff of the files, plus their full current content."""
    parts = ["# Diff", git("diff", "HEAD", "--", *files)]
    for name in files:
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        parts += [f"# File: {name}", text]
    return "\n".join(parts)


def api_key() -> str:
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key and KEY_FILE.is_file():
        for line in KEY_FILE.read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "DEEPSEEK_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        sys.exit(f"Set DEEPSEEK_API_KEY in {KEY_FILE}")
    return key


def tls_context() -> ssl.SSLContext:
    """Verifies with the system's certificates when Python ships none."""
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"]:
        if os.path.isfile(SYSTEM_CERTS):
            context.load_verify_locations(SYSTEM_CERTS)
    return context


def main() -> None:
    args = sys.argv[1:]
    dry_run = "--dry-run" in args
    request = " ".join(a for a in args if a != "--dry-run")
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    files = changed_files()
    if not files:
        sys.exit("Nothing to review.")
    content = payload(files)
    print(f"{len(files)} files, {len(content)} characters:", *files, sep="\n  ")
    if len(content) > MAX_CHARS:
        sys.exit("Too large: commit in smaller steps.")
    if dry_run:
        return
    if request:
        content = f"# Request\n{request}\n{content}"
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS.read_text()},
            {"role": "user", "content": content},
        ],
    }
    call = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {api_key()}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(call, timeout=600, context=tls_context()) as response:
        answer = json.load(response)
    print("\n" + answer["choices"][0]["message"]["content"])


if __name__ == "__main__":
    main()
