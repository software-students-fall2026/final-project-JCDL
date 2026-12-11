#!/usr/bin/env python3
"""Personal project status page for whoever runs it.

Run from anywhere inside the repository:

    python3 tools/team-status/status.py

It works out who you are from ``git config user.name`` (where your
transcripts are filed) and ``gh api user`` (your GitHub login), collects
read-only status from git and GitHub, and opens a small local web page at
http://127.0.0.1:<port>. Press Ctrl+C in the terminal to stop it.

Standard library only. The one command that touches the network besides
``gh`` is ``git fetch origin --prune`` (skip it with ``--no-fetch``).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import threading
import webbrowser
from collections import Counter
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_SLUG = "software-students-fall2026/final-project-JCDL"
REQUIRED_SECTIONS = [
    "Goal",
    "Agents used",
    "Supervision",
    "Human verification",
    "Problems found",
    "Transcripts",
]
PROTECTED = [
    ".automations",
    ".githooks",
    ".claude/settings.json",
    ".cursor",
    ".codex",
    ".github/hooks",
    ".github/workflows/event-logger.yml",
]
WORKTREE_RE = re.compile(r"worktrees/([A-Za-z0-9_-]+)")
SECRET_RE = re.compile(
    r"(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{30,}"
    r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|xox[baprs]-[A-Za-z0-9-]{20,})"
)
LIVE_MINUTES = 15
FAILING = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED"}


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------


def run(args: list[str], cwd: Path | None = None) -> str:
    """Run a command and return stripped stdout, or "" if it fails."""
    try:
        out = subprocess.run(
            args, cwd=cwd, capture_output=True, text=True, timeout=60, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.rstrip() if out.returncode == 0 else ""


def git(*args: str, cwd: Path) -> str:
    """Run git in ``cwd``."""
    return run(["git", *args], cwd=cwd)


def minutes_since(iso: str | None, now: datetime) -> float | None:
    """Minutes between an ISO timestamp and ``now``, or None."""
    if not iso:
        return None
    try:
        then = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return round((now - then).total_seconds() / 60, 1)


def item(title: str, detail: str = "", **extra) -> dict:
    """One row on the page."""
    return {"title": title, "detail": detail, **extra}


def check(title: str, ok: bool, level: str, why: str, fix: str, items=None) -> dict:
    """A rule check. ``level`` is red or amber, used only when it fails."""
    # pylint: disable=too-many-arguments,too-many-positional-arguments
    return {
        "title": title,
        "status": "ok" if ok else level,
        "why": why,
        "fix": fix,
        "items": [] if ok else list(items or []),
    }


def main_checkout(start: Path) -> Path:
    """The main working tree, even when run from a linked worktree."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=start)
    return Path(common).parent if common else start


def pr_sections_missing(body: str) -> list[str]:
    """Required PR headings that are absent or still empty."""
    heads = {h.strip().lower() for h in re.findall(r"^#+\s*(.+?)\s*$", body, re.M)}
    return [s for s in REQUIRED_SECTIONS if s.lower() not in heads]


def ci_state(rollup: list[dict]) -> str:
    """Summarise a statusCheckRollup as passing, failing, running or none."""
    if not rollup:
        return "none"
    states = {(c.get("conclusion") or c.get("state") or "").upper() for c in rollup}
    if states & FAILING:
        return "failing"
    if states & {"", "PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED"}:
        return "running"
    return "passing"


# --------------------------------------------------------------------------
# collectors
# --------------------------------------------------------------------------


def who_am_i(main: Path) -> dict:
    """Git name (transcript folder) and GitHub login of the person running."""
    name = git("config", "user.name", cwd=main)
    login = run(["gh", "api", "user", "-q", ".login"], cwd=main)
    return {"git_name": name, "login": login or name, "gh_ok": bool(login)}


def remote_transcript_blobs(main: Path, folder: str) -> dict[str, set[str]]:
    """For every remote branch, map transcript path -> blob ids found there."""
    found: dict[str, set[str]] = {}
    refs = git(
        "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin", cwd=main
    )
    for ref in refs.splitlines():
        if ref in ("origin", "origin/HEAD"):
            continue
        listing = git("ls-tree", "-r", ref, "--", folder, cwd=main)
        for line in listing.splitlines():
            meta, _, path = line.partition("\t")
            parts = meta.split()
            if len(parts) == 3:
                found.setdefault(path, set()).add(parts[2])
    return found


def collect_transcripts(main: Path, user: str, now: datetime) -> list[dict]:
    """Every transcript of ``user`` in the main checkout, with its state."""
    # pylint: disable=too-many-locals
    root = main / "ai" / "transcripts" / user
    if not root.exists():
        return []
    remote = remote_transcript_blobs(main, f"ai/transcripts/{user}")
    files = []
    for path in sorted(root.glob("*/*.jsonl")):
        rel = path.relative_to(main).as_posix()
        meta_path = path.with_name(path.name[: -len(".jsonl")] + ".meta.json")
        meta = {}
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                meta = {"unreadable": True}
        text = path.read_text(encoding="utf-8", errors="replace")
        trees = Counter(WORKTREE_RE.findall(text)).most_common(1)
        blob = git("hash-object", str(path), cwd=main)
        meta_rel = meta_path.relative_to(main).as_posix()
        meta_blob = git("hash-object", str(meta_path), cwd=main) if meta else ""
        on_github = blob in remote.get(rel, set()) and (
            not meta or meta_blob in remote.get(meta_rel, set())
        )
        session, _, branch = path.stem.partition("--")
        files.append(
            {
                "file": path.name,
                "path": rel,
                "tool": path.parent.name,
                "session": session[:8],
                "branch": branch,
                "worktree": trees[0][0] if trees else None,
                "meta_user": meta.get("git_user_name"),
                "has_meta": bool(meta),
                "last_saved": meta.get("last_saved"),
                "minutes_ago": minutes_since(meta.get("last_saved"), now),
                "on_github": on_github,
                "older_copy_on_github": not on_github and rel in remote,
                "duplicate": bool(re.search(r" \d+\.jsonl$", path.name)),
                "secret_hits": len(SECRET_RE.findall(text)),
            }
        )
    return files


def collect_worktrees(main: Path, transcripts: list[dict]) -> list[dict]:
    """Every checkout of the repository on this computer."""
    # pylint: disable=too-many-locals
    trees, cur = [], {}
    porcelain = git("worktree", "list", "--porcelain", cwd=main).splitlines()
    for line in porcelain + [""]:
        if not line:
            if cur:
                trees.append(cur)
            cur = {}
            continue
        key, _, val = line.partition(" ")
        cur[key] = val or True
    result = []
    for tree in trees:
        path = Path(tree["worktree"])
        name = "main folder" if path == main else path.name
        branch = str(tree.get("branch", "")).replace("refs/heads/", "")
        dirty = [
            ln
            for ln in git("status", "--porcelain", cwd=path).splitlines()
            if "ai/transcripts/" not in ln
        ]
        upstream = git("rev-parse", "--abbrev-ref", "@{u}", cwd=path)
        unpushed = (
            git("rev-list", "--count", "@{u}..HEAD", cwd=path) if upstream else ""
        )
        if not upstream and branch:
            unpushed = git("rev-list", "--count", "origin/main..HEAD", cwd=path)
        mine = [t for t in transcripts if t["worktree"] == path.name]
        ages = [t["minutes_ago"] for t in mine if t["minutes_ago"] is not None]
        result.append(
            {
                "name": name,
                "path": str(path),
                "branch": branch,
                "is_main": path == main,
                "subject": git("log", "-1", "--format=%s", cwd=path),
                "dirty": len(dirty),
                "unpushed": int(unpushed or 0),
                "has_upstream": bool(upstream),
                "minutes_ago": min(ages) if ages else None,
                "user_name": git("config", "user.name", cwd=path),
                "hooks_path": git("config", "core.hooksPath", cwd=path),
            }
        )
    return result


def collect_prs(main: Path) -> list[dict] | None:
    """Recent pull requests on the team repository, or None without gh."""
    fields = (
        "number,title,state,isDraft,headRefName,author,updatedAt,url,body,"
        "reviewDecision,reviewRequests,latestReviews,statusCheckRollup,mergedAt"
    )
    raw = run(
        [
            "gh",
            "pr",
            "list",
            "-R",
            REPO_SLUG,
            "--state",
            "all",
            "--limit",
            "50",
            "--json",
            fields,
        ],
        cwd=main,
    )
    if not raw:
        return None
    prs = []
    for pr in json.loads(raw):
        prs.append(
            {
                "number": pr["number"],
                "title": pr["title"],
                "state": pr["state"],
                "draft": pr["isDraft"],
                "branch": pr["headRefName"],
                "author": (pr.get("author") or {}).get("login", ""),
                "updated": pr["updatedAt"],
                "url": pr["url"],
                "merged_at": pr.get("mergedAt"),
                "decision": pr.get("reviewDecision") or "",
                "requested": [
                    r.get("login") or r.get("name") or ""
                    for r in pr.get("reviewRequests") or []
                ],
                "reviewers": [
                    (r.get("author") or {}).get("login", "")
                    for r in pr.get("latestReviews") or []
                ],
                "ci": ci_state(pr.get("statusCheckRollup") or []),
                "missing": pr_sections_missing(pr.get("body") or ""),
            }
        )
    return prs


# --------------------------------------------------------------------------
# turning raw data into the six tabs
# --------------------------------------------------------------------------


def build_checks(main: Path, me: dict, trees, transcripts, prs) -> list[dict]:
    """Rule checks for the person running. Each is ok, red or amber."""
    # pylint: disable=too-many-locals
    name, login = me["git_name"], me["login"]
    checks = []
    wrong_id = [
        f"{t['name']}: {t['user_name'] or 'not set'}"
        for t in trees
        if t["user_name"] != name
    ]
    checks.append(
        check(
            "Your git name is the same everywhere",
            not wrong_id,
            "red",
            "Transcripts and commits are credited by git name. A different name "
            "in one checkout sends that work to someone else.",
            'Run git config user.name "<your GitHub username>" in that folder.',
            wrong_id,
        )
    )
    unhooked = [t["name"] for t in trees if not t["hooks_path"]]
    checks.append(
        check(
            "The commit-message hook is turned on",
            not unhooked,
            "red",
            "Without it, a multi-line commit message can slip through.",
            "Run git config core.hooksPath .githooks in that folder.",
            unhooked,
        )
    )
    direct = [
        ln
        for ln in git(
            "log",
            "--first-parent",
            "--no-merges",
            "origin/main",
            f"--author={name}",
            "--format=%h %s",
            cwd=main,
        ).splitlines()
        if ln
    ]
    checks.append(
        check(
            "Nothing of yours went straight to main",
            not direct,
            "red",
            "Every change must reach main through a reviewed pull request.",
            "Tell your team. Don't rewrite main; add a note in ai/decisions.md.",
            direct,
        )
    )
    multi = []
    for tree in trees:
        if tree["is_main"] or not tree["branch"]:
            continue
        log = git(
            "log",
            f"origin/main..{tree['branch']}",
            f"--author={name}",
            "--format=%h%x1f%s%x1f%b%x1e",
            cwd=main,
        )
        for rec in log.split("\x1e"):
            parts = rec.strip().split("\x1f")
            if len(parts) == 3 and parts[2].strip():
                multi.append(f"{tree['branch']} {parts[0]} {parts[1]}")
    checks.append(
        check(
            "Your commit messages are one line",
            not multi,
            "red",
            "The course requires single-line messages with no trailers.",
            "If not pushed yet, ask your agent to redo the commit without a body. "
            "If pushed, leave it and note it in the PR.",
            multi,
        )
    )
    touched = []
    for tree in trees:
        if tree["is_main"] or not tree["branch"]:
            continue
        diff = git(
            "diff",
            "--name-only",
            f"origin/main...{tree['branch']}",
            "--",
            *PROTECTED,
            cwd=main,
        )
        touched += [f"{tree['branch']}: {p}" for p in diff.splitlines() if p]
    checks.append(
        check(
            "No branch of yours edits the instructor's files",
            not touched,
            "red",
            "Hooks, automations and .claude/settings.json must never change.",
            "Revert those files on that branch before opening a PR.",
            touched,
        )
    )
    wrong_meta = [
        t["file"] for t in transcripts if t["has_meta"] and t["meta_user"] != name
    ]
    checks.append(
        check(
            "Every transcript is credited to you",
            not wrong_meta,
            "red",
            "The .meta.json beside each transcript says whose work it is.",
            "Fix your git name, then start a new session.",
            wrong_meta,
        )
    )
    if prs is not None:
        failing = [
            f"#{p['number']} {p['title']}"
            for p in prs
            if p["state"] == "OPEN" and p["author"] == login and p["ci"] == "failing"
        ]
        checks.append(
            check(
                "Tests pass on your open PRs",
                not failing,
                "red",
                "A PR with failing checks can't be merged safely.",
                "Open the PR's Checks tab and ask your agent to fix the failure.",
                failing,
            )
        )
        missing = [
            f"#{p['number']} needs {', '.join(p['missing'])}"
            for p in prs
            if p["state"] == "OPEN" and p["author"] == login and p["missing"]
        ]
        checks.append(
            check(
                "Your open PRs have all six sections",
                not missing,
                "amber",
                "Graders look for Goal, Agents used, Supervision, Human verification, "
                "Problems found and Transcripts.",
                "Edit the PR description and add the missing headings.",
                missing,
            )
        )
    unpushed = [t["file"] for t in transcripts if not t["on_github"]]
    checks.append(
        check(
            "All your transcripts are on GitHub",
            not unpushed,
            "amber",
            "Only transcripts pushed to GitHub count for grading.",
            "Secret-scan, commit and push them on your transcripts branch.",
            unpushed,
        )
    )
    secrets = [
        f"{t['file']}: {t['secret_hits']} hit(s)"
        for t in transcripts
        if t["secret_hits"] and not t["on_github"]
    ]
    checks.append(
        check(
            "No token-like text in unpushed transcripts",
            not secrets,
            "amber",
            "A transcript can capture a password or key that was printed.",
            "Read each hit. Replace real secrets with [REDACTED] before pushing.",
            secrets,
        )
    )
    dupes = [t["file"] for t in transcripts if t["duplicate"]]
    checks.append(
        check(
            "No duplicate transcript files",
            not dupes,
            "amber",
            'Files like "name 2.jsonl" are accidental copies.',
            "Ask your team before deleting; never edit the originals.",
            dupes,
        )
    )
    newest = min(
        (t["minutes_ago"] for t in transcripts if t["minutes_ago"] is not None),
        default=None,
    )
    checks.append(
        check(
            "Transcripts saved in the last day",
            newest is not None and newest < 1440,
            "amber",
            "If nothing saved recently, the hooks may not be running.",
            "Ask your agent a question and check a new file appears.",
            [
                "Newest save: "
                + ("never" if newest is None else f"{newest/60:.0f} h ago")
            ],
        )
    )
    return checks


def build_tabs(me, trees, transcripts, prs, checks) -> dict:
    """Sort everything into the six tabs. Each tab has active and finished."""
    # pylint: disable=too-many-locals,too-many-branches
    login = me["login"]
    tabs = {}

    working, idle = [], []
    for tree in trees:
        if tree["is_main"]:
            continue
        live = tree["minutes_ago"] is not None and tree["minutes_ago"] <= LIVE_MINUTES
        row = item(
            tree["name"],
            tree["subject"],
            branch=tree["branch"],
            minutes_ago=tree["minutes_ago"],
            path=tree["path"],
        )
        (working if live else idle).append(row)
    tabs["working"] = {"active": working, "finished": idle}

    waiting, done = [], []
    for pr in prs or []:
        if pr["state"] != "OPEN":
            continue
        if pr["author"] != login and not pr["draft"] and login not in pr["reviewers"]:
            waiting.append(
                item(
                    f"Review #{pr['number']}: {pr['title']}",
                    f"Opened by {pr['author']}. A teammate must approve it.",
                    url=pr["url"],
                    kind="review",
                )
            )
        if pr["author"] == login:
            if pr["decision"] == "CHANGES_REQUESTED":
                waiting.append(
                    item(
                        f"Changes asked on #{pr['number']}",
                        pr["title"],
                        url=pr["url"],
                        kind="changes",
                    )
                )
            gaps = [
                s
                for s in pr["missing"]
                if s in ("Supervision", "Human verification", "Problems found")
            ]
            if gaps:
                waiting.append(
                    item(
                        f"Write {', '.join(gaps)} on #{pr['number']}",
                        pr["title"],
                        url=pr["url"],
                        kind="sections",
                    )
                )
            elif pr["draft"]:
                waiting.append(
                    item(
                        f"Mark #{pr['number']} ready for review",
                        "It's still a draft.",
                        url=pr["url"],
                        kind="draft",
                    )
                )
    for tree in trees:
        live = tree["minutes_ago"] is not None and tree["minutes_ago"] <= LIVE_MINUTES
        if tree["is_main"] or live:
            continue
        if tree["dirty"] or (tree["unpushed"] and tree["branch"]):
            bits = []
            if tree["dirty"]:
                bits.append(f"{tree['dirty']} uncommitted file(s)")
            if tree["unpushed"]:
                bits.append(f"{tree['unpushed']} commit(s) not pushed")
            waiting.append(
                item(
                    f"Left-over work in {tree['name']}",
                    ", ".join(bits) + f" on {tree['branch']}",
                    path=tree["path"],
                    kind="leftover",
                )
            )
    unpushed = sum(not t["on_github"] for t in transcripts)
    if unpushed:
        waiting.append(
            item(
                f"Push {unpushed} transcript(s)",
                "See the Transcripts tab.",
                kind="transcripts",
            )
        )
    for pr in prs or []:
        if pr["state"] == "MERGED" and pr["author"] == login:
            done.append(item(f"#{pr['number']} merged", pr["title"], url=pr["url"]))
    tabs["waiting"] = {"active": waiting, "finished": done[:15]}

    tabs["red"] = {
        "active": [c for c in checks if c["status"] == "red"],
        "finished": [c for c in checks if c["status"] == "ok"],
    }
    tabs["amber"] = {
        "active": [c for c in checks if c["status"] == "amber"],
        "finished": [],
    }

    tabs["transcripts"] = {
        "active": [t for t in transcripts if not t["on_github"]],
        "finished": [t for t in transcripts if t["on_github"]],
    }

    open_prs = [p for p in prs or [] if p["state"] == "OPEN"]
    open_prs.sort(key=lambda p: (p["author"] != login, p["updated"]), reverse=False)
    tabs["prs"] = {
        "active": open_prs,
        "finished": [p for p in prs or [] if p["state"] != "OPEN"][:15],
    }
    return tabs


def collect(start: Path, fetch: bool = True) -> dict:
    """Everything the page needs, as one JSON-ready dict."""
    now = datetime.now(timezone.utc)
    main = main_checkout(start)
    if fetch:
        git("fetch", "origin", "--prune", "--quiet", cwd=main)
    me = who_am_i(main)
    transcripts = collect_transcripts(main, me["git_name"], now)
    trees = collect_worktrees(main, transcripts)
    prs = collect_prs(main)
    checks = build_checks(main, me, trees, transcripts, prs)
    return {
        "generated_at": now.isoformat(),
        "repo": REPO_SLUG,
        "me": me,
        "github_ok": prs is not None,
        "tabs": build_tabs(me, trees, transcripts, prs, checks),
    }


# --------------------------------------------------------------------------
# tiny local web server
# --------------------------------------------------------------------------


def make_handler(start: Path, fetch: bool):
    """Request handler serving the page and /api/status."""
    page = (HERE / "page.html").read_bytes()
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        """GET / for the page, GET /api/status for fresh data."""

        def do_GET(self):  # pylint: disable=invalid-name
            """Serve the page or the data."""
            if self.path in ("/", "/index.html"):
                self._send(200, "text/html; charset=utf-8", page)
            elif self.path.startswith("/api/status"):
                with lock:
                    data = collect(start, fetch=fetch)
                self._send(200, "application/json", json.dumps(data).encode())
            else:
                self._send(404, "text/plain", b"not found")

        def _send(self, code: int, kind: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # keep the terminal quiet
            return

    return Handler


def cli() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description="Open your project status page.")
    parser.add_argument("--port", type=int, default=0, help="default: any free port")
    parser.add_argument("--no-open", action="store_true", help="don't open a browser")
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch")
    parser.add_argument("--json", action="store_true", help="print the data and exit")
    args = parser.parse_args()
    if args.json:
        print(json.dumps(collect(Path.cwd(), fetch=not args.no_fetch), indent=1))
        return
    server = ThreadingHTTPServer(
        ("127.0.0.1", args.port), make_handler(Path.cwd(), not args.no_fetch)
    )
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Your status page: {url}  (Ctrl+C to stop)")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    cli()
