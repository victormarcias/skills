#!/usr/bin/env python3
"""Print the APIs, consoles and test pages of a repo as one Markdown list.

Sources: URLs written in files tracked by git, consoles and local
servers derived from config files, and the saved list of the agent pass.
Secret files are never opened. With --full, docs, skill folders, files
not yet tracked, repo pages and third party links are listed too.
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

APP = "App"
API = "API"
ADMIN = "Consoles and admin"
REPO = "Repo and CI"
DOCS = "Docs and third party"
# Group -> its mark. The list follows this order.
MARKS = {APP: "🌐", API: "⚙️", ADMIN: "💻", REPO: "🐙", DOCS: "📄"}
API_HOST = re.compile(r"^api\.|\.(cloudfunctions\.net|run\.app)$")
CACHE = Path(".claude/memory/links.md")
MAX_BYTES = 500_000

URL = re.compile(r"https?://[^\s\"'`<>()\[\]{}|\\^*]+")
SECRET_FILE = re.compile(
    r"(^|/)(\.env(?!.*\.(example|sample|template)$)[^/]*"
    r"|[^/]*secret[^/]*|[^/]*\.(pem|key|p12)|\.npmrc|\.netrc)$",
    re.I,
)
SKIPPED_FILE = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|Pods|tests?|fixtures)/"
    r"|(-lock\.(json|yaml)|\.lock|\.resolved|\.sum|\.min\.\w+|\.map|\.svg)$"
    r"|(^|/)(LICENSE|CHANGELOG)[^/]*$"
)
DOC_FILE = re.compile(r"\.(md|mdx|rst|adoc)$")
NOISE_HOST = re.compile(
    r"(^|\.)(w3\.org|example\.(com|org|net)|json-schema\.org"
    r"|schemas?\.[\w.-]+|apache\.org|apple\.com/DTDs|purl\.org)$"
)
# Images and OAuth scope identifiers are nothing to click.
NOT_A_PAGE = re.compile(r"\.(svg|png|jpe?g|gif)$|^/auth/")
SECRET_QUERY = re.compile(r"(token|key|secret|sig|password|auth)=", re.I)
LOCAL_HOST = re.compile(r"^(localhost|127\.|0\.0\.0\.0|\[::1\])")
ADMIN_HOST = re.compile(r"^(console|dashboard|dash|admin|app|portal)\.")

# Dependency or env variable prefix -> vendor console.
CONSOLES: dict[str, tuple[str, str]] = {
    "stripe": ("Stripe", "https://dashboard.stripe.com"),
    "sentry": ("Sentry", "https://sentry.io"),
    "openai": ("OpenAI", "https://platform.openai.com"),
    "anthropic": ("Anthropic", "https://console.anthropic.com"),
    "deepseek": ("DeepSeek", "https://platform.deepseek.com"),
    "gemini": ("Google AI Studio", "https://aistudio.google.com"),
    "supabase": ("Supabase", "https://supabase.com/dashboard"),
    "resend": ("Resend", "https://resend.com/emails"),
    "twilio": ("Twilio", "https://console.twilio.com"),
    "posthog": ("PostHog", "https://app.posthog.com"),
    "telegram": ("Telegram bots", "https://t.me/BotFather"),
    "mercadopago": (
        "Mercado Pago",
        "https://www.mercadopago.com.ar/developers/panel/app",
    ),
}
# Config file -> hosting dashboard.
PLATFORMS: dict[str, tuple[str, str]] = {
    "vercel.json": ("Vercel", "https://vercel.com/dashboard"),
    "netlify.toml": ("Netlify", "https://app.netlify.com"),
    "wrangler.toml": ("Cloudflare", "https://dash.cloudflare.com"),
    "fly.toml": ("Fly.io", "https://fly.io/dashboard"),
    "render.yaml": ("Render", "https://dashboard.render.com"),
    "supabase/config.toml": CONSOLES["supabase"],
}
# Dependency -> default port of its dev server.
PORTS: dict[str, int] = {
    "next": 3000,
    "react-scripts": 3000,
    "vite": 5173,
    "astro": 4321,
    "@angular/cli": 4200,
    "uvicorn": 8000,
    "django": 8000,
    "flask": 5000,
}

Link = tuple[str, str, str]  # group, label, url


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True)
    return done.stdout.strip()


def read(path: Path) -> str:
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        return ""
    text = path.read_text(errors="ignore")
    return "" if "\0" in text else text


def load_json(path: Path) -> dict[str, Any]:
    try:
        data: Any = json.loads(read(path) or "{}")
    except json.JSONDecodeError:
        return {}
    return cast("dict[str, Any]", data) if isinstance(data, dict) else {}


def repo_files(full: bool) -> list[str]:
    untracked = ["-co", "--exclude-standard"] if full else []
    listed = git("ls-files", *untracked).splitlines()
    return [f for f in listed if not SECRET_FILE.search(f)]


def named(files: list[str], name: str) -> list[Path]:
    found = [
        Path(f)
        for f in files
        if (f == name or f.endswith(f"/{name}")) and not SKIPPED_FILE.search(f)
    ]
    # A config file at the root counts even when git ignores it.
    root = Path(name)
    if root.is_file() and root not in found and not SECRET_FILE.search(name):
        found.append(root)
    return found


def classify(url: str) -> str:
    parts = urlsplit(url)
    host = parts.netloc.lower()
    if LOCAL_HOST.match(host):
        return APP
    if host.endswith("github.com"):
        return REPO
    if ADMIN_HOST.match(host) or "/admin" in parts.path:
        return ADMIN
    if API_HOST.search(host) or "/api/" in parts.path:
        return API
    if host.endswith((".web.app", ".github.io", ".vercel.app")):
        return APP
    return DOCS


def written_links(files: list[str], full: bool) -> Iterator[Link]:
    # A skill is tooling: nothing in its folder is a page of the project.
    skills = {Path(f).parent for f in files if Path(f).name == "SKILL.md"}
    for name in files:
        tooling = skills.intersection(Path(name).parents)
        if not full and (tooling or DOC_FILE.search(name)):
            continue
        # The URL tables of this script are not links of the repo.
        own = Path(name).resolve() == Path(__file__).resolve()
        if own or SKIPPED_FILE.search(name):
            continue
        text = read(Path(name))
        for match in URL.finditer(text):
            # Cut short by a placeholder: not a real URL.
            if text[match.end() : match.end() + 1] in ("{", "$", "<", "["):
                continue
            url = match.group().rstrip(".,;:!?")
            try:
                parts = urlsplit(url)
                host = parts.hostname or ""
            except ValueError:
                continue
            bare = "." not in host and host != "localhost"
            if (
                bare
                or "$" in url
                or "@" in parts.netloc
                or SECRET_QUERY.search(parts.query)
                or NOISE_HOST.search(host)
                or NOT_A_PAGE.search(parts.path)
            ):
                continue
            group = classify(url)
            if full or group in (APP, API, ADMIN):
                yield group, name, url


def github_links(files: list[str], full: bool) -> Iterator[Link]:
    remote = git("remote", "get-url", "origin")
    match = re.search(r"github\.com[:/]([^/]+)/(.+?)(\.git)?$", remote)
    if not match:
        return
    owner, name = match[1], match[2]
    workflows = [f for f in files if f.startswith(".github/workflows/")]
    if full:
        base = f"https://github.com/{owner}/{name}"
        yield REPO, "Repository", base
        for page in ("pulls", "issues", "releases", "settings"):
            yield REPO, page.capitalize(), f"{base}/{page}"
        if workflows:
            yield REPO, "Actions", f"{base}/actions"
            yield REPO, "Secrets", f"{base}/settings/secrets/actions"
    domains = [read(p).strip() for p in named(files, "CNAME")]
    for domain in filter(None, domains):
        yield APP, "Custom domain", f"https://{domain.split()[0]}"
    if any("deploy-pages" in read(Path(f)) for f in workflows):
        yield APP, "GitHub Pages", f"https://{owner}.github.io/{name}/"


def firebase_links(files: list[str], full: bool) -> Iterator[Link]:
    for rc in named(files, ".firebaserc"):
        config = load_json(rc.parent / "firebase.json")
        projects: dict[str, str] = load_json(rc).get("projects", {})
        for alias, project in projects.items():
            base = f"https://console.firebase.google.com/project/{project}"
            tag = f"Firebase {alias}"
            yield ADMIN, tag, f"{base}/overview"
            if "hosting" in config:
                hosting = config["hosting"]
                sites = cast(
                    "list[dict[str, str]]",
                    hosting if isinstance(hosting, list) else [hosting],
                )
                for site in sites:
                    host = site.get("site", project)
                    yield APP, f"Hosting {alias}", f"https://{host}.web.app"
            # The overview leads to every other page of the project.
            if not full:
                continue
            yield ADMIN, f"{tag} auth", f"{base}/authentication/users"
            for key in ("hosting", "functions", "firestore", "storage"):
                if key in config:
                    page = "hosting/sites" if key == "hosting" else key
                    yield ADMIN, f"{tag} {key}", f"{base}/{page}"
            cloud = "https://console.cloud.google.com"
            for label, page in (
                ("Cloud", "home/dashboard"),
                ("Logs", "logs/query"),
                ("Secrets", "security/secret-manager"),
                ("Billing", "billing/linkedaccount"),
            ):
                url = f"{cloud}/{page}?project={project}"
                yield ADMIN, f"{label} {alias}", url


def local_links(files: list[str]) -> Iterator[Link]:
    for path in named(files, "firebase.json"):
        emulators: dict[str, Any] = load_json(path).get("emulators", {})
        for name, options in emulators.items():
            if isinstance(options, dict) and "port" in options:
                url = f"http://localhost:{options['port']}"
                yield APP, f"Emulator {name}", url
    for path in named(files, "package.json"):
        data = load_json(path)
        deps: dict[str, str] = data.get("dependencies", {})
        deps |= data.get("devDependencies", {})
        commands: dict[str, str] = data.get("scripts", {})
        scripts = " ".join(commands.values())
        ports = re.findall(r"(?:--port[ =]|\s-p |PORT=)(\d{4,5})", scripts)
        found = ports or [str(PORTS[d]) for d in PORTS if d in deps]
        for port in found:
            yield APP, f"Local ({path})", f"http://localhost:{port}"
    for manifest in ("requirements.txt", "pyproject.toml"):
        for path in named(files, manifest):
            text = read(path).lower()
            for dep, port in PORTS.items():
                if re.search(rf"(^|[\"'\s]){dep}\b", text, re.M):
                    url = f"http://localhost:{port}"
                    yield APP, f"Local ({dep})", url
                    if dep == "uvicorn":
                        yield ADMIN, "API docs", f"{url}/docs"


def vendor_links(files: list[str]) -> Iterator[Link]:
    for config, (label, url) in PLATFORMS.items():
        if named(files, config):
            yield ADMIN, label, url
    manifests = ("package.json", "requirements.txt", "pyproject.toml")
    templates = (".env.example", ".env.sample", ".env.template")
    text = "\n".join(read(p) for n in manifests + templates for p in named(files, n))
    text = text.lower()
    for prefix, (label, url) in CONSOLES.items():
        if re.search(rf"(^|[\"'@\s/_]){prefix}", text, re.M):
            yield ADMIN, label, url


def saved_links() -> Iterator[Link]:
    group = APP
    for line in read(CACHE).splitlines():
        if line.startswith("## ") and line[3:] in MARKS:
            group = line[3:]
        elif match := re.match(r"- (.+?): (https?://\S+)$", line):
            yield group, match[1], match[2]


def main() -> None:
    full = "--full" in sys.argv
    paths = [arg for arg in sys.argv[1:] if arg != "--full"]
    root = git("-C", paths[0] if paths else ".", "rev-parse", "--show-toplevel")
    if not root:
        sys.exit("Not a git repository.")
    os.chdir(root)
    files = repo_files(full)
    seen: dict[str, Link] = {}
    # The first source to name a URL gives its label and group.
    for source in (
        saved_links(),
        github_links(files, full),
        firebase_links(files, full),
        local_links(files),
        vendor_links(files),
        written_links(files, full),
    ):
        for link in source:
            seen.setdefault(link[2].rstrip("/"), link)
    order = list(MARKS)
    rows = sorted(seen.values(), key=lambda link: order.index(link[0]))
    for group, label, url in rows:
        print(f"- {MARKS[group]} {label}: {url}")
    if rows:
        used = {link[0] for link in rows}
        legend = [f"{MARKS[g]} {g}" for g in MARKS if g in used]
        print("\n" + " · ".join(legend))
    if not seen:
        print("No links found.")
    if not CACHE.is_file():
        print("AGENT PASS PENDING")


if __name__ == "__main__":
    main()
