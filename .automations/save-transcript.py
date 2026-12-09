#!/usr/bin/env python3
"""
DO NOT MODIFY THIS FILE

Save a copy of the current AI agent session's transcript into this repository,
so that it can be committed and reviewed with the rest of the team's work.

Run as a hook by Claude Code, GitHub Copilot and OpenAI Codex at the end of
every agent turn and session (see .claude/settings.json, .github/hooks/ and
.codex/hooks.json). The hook reads the event's JSON from standard input, finds
the session's transcript file and writes two files:

    ai/transcripts/<git username>/<tool>/<session id>--<branch>.jsonl       the transcript
    ai/transcripts/<git username>/<tool>/<session id>--<branch>.meta.json   who, where, when

Each student's transcripts go in a folder of their own, named after their git
username (git config user.name), so teammates' files never mix.

The copy keeps every record of the transcript, with three changes that keep it
small enough to commit and safe to share:

- very long text values, such as the contents of files the agent read, are
  shortened, keeping their start and end;
- internal bookkeeping records that the tools write for themselves are left
  out;
- text that looks like a password, token or other secret is replaced with
  [REDACTED].

The hook never stops or slows the agent: any problem is reported on standard
error and the hook still exits successfully.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1

# The repository this script belongs to: the folder above .automations.
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "ai" / "transcripts"

# Text values longer than the first number are shortened, keeping that many
# characters from their start and end (the second number). If the copy is
# still larger than MAX_COPY_BYTES, it is made again with the next, stricter
# limits, so that it stays well under GitHub's 100 MB limit on file size.
SHORTENING_LIMITS = [(4000, 1500), (1000, 400), (300, 100)]
MAX_COPY_BYTES = 40_000_000

# Record types that tools write for their own bookkeeping; they hold no part
# of the conversation and can be very large.
SKIPPED_RECORD_TYPES = {
    "api-request",
    "api-request-blob",
    "api-request-shape",
    "api-request-route",
    "file-history-snapshot",
    "file-history-delta",
    "queue-operation",
    "atis-latch",
}

# Fields that repeat other parts of a record or hold encrypted data, and are
# left out of the copy: Claude Code's toolUseResult repeats a tool's output
# (and, for edits, the whole original file); signature and encrypted_content
# hold the model's encrypted reasoning.
SKIPPED_FIELDS = {"toolUseResult", "signature", "encrypted_content"}

# Patterns of common secrets. Each replacement keeps any prefix captured in
# group 1 and replaces the secret itself. Replacements never contain quotes or
# backslashes, so the JSON they are applied to stays valid.
SECRET_PATTERNS = [
    # private key blocks (inside JSON, line breaks are written as \n)
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----"), ""),
    # well-known token formats
    (re.compile(r"()\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"), None),
    (re.compile(r"()\bgithub_pat_[A-Za-z0-9_]{20,}"), None),
    (re.compile(r"()\bsk-ant-[A-Za-z0-9_\-]{20,}"), None),
    (re.compile(r"()\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}"), None),
    (re.compile(r"()\bdckr_pat_[A-Za-z0-9_\-]{10,}"), None),
    (re.compile(r"()\bdo[por]_v1_[A-Fa-f0-9]{40,}"), None),
    (re.compile(r"()\bAKIA[0-9A-Z]{16}\b"), None),
    (re.compile(r"()\bxox[abpr]-[A-Za-z0-9\-]{10,}"), None),
    (re.compile(r"()\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"), None),
    # passwords in connection strings, e.g. mongodb+srv://user:password@host
    (re.compile(r"(\b[a-z][a-z0-9+.\-]*://[^\s:/@\"\\]+:)[^\s/@\"\\]+(?=@)"), None),
    # NAME=value where NAME is an environment-variable-style name suggesting
    # a secret, e.g. MONGO_PASSWORD=... or DOCKERHUB_TOKEN: ... in a .env or
    # configuration file. Case-sensitive, so ordinary code such as
    # `const savedToken = ...` is left alone.
    (
        re.compile(
            r"((?:(?<=\\[nt])|(?<![A-Za-z0-9_]))"  # start of a name, even right after an escaped line break
            r"[A-Z0-9_]*(?:SECRET|TOKEN|PASSWORD|PASSWD|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CREDENTIALS?)[A-Z0-9_]*"
            r"(?<!_PATH)(?<!_FILE)(?<!_DIR)"  # names of files holding secrets are not secrets
            r"\s*[=:]\s*(?:\\?[\"'])?)"  # =, and an opening quote if any
            r"(?!\[REDACTED\])[^\s\"'\\,;]{6,}"
        ),
        None,
    ),
]


def log(message):
    """Report a problem on standard error without stopping the agent."""
    print(f"save-transcript: {message}", file=sys.stderr)


def git(*args):
    """Run a git command in this repository and return its output, or ''."""
    try:
        out = subprocess.run(
            ["git", *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def first(payload, *keys):
    """The first non-empty value among the payload's keys, or None."""
    for key in keys:
        value = payload.get(key)
        if value:
            return value
    return None


def find_codex_transcript(session_id):
    """Find a Codex session's transcript by its id, when the hook was not told it."""
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    matches = sorted((codex_home / "sessions").glob(f"**/rollout-*{session_id}*.jsonl"))
    return matches[-1] if matches else None


def detect_tool(path, fallback):
    """Work out which tool wrote a transcript from its first records.

    VS Code runs the hooks of both .github/hooks and .claude/settings.json for
    Copilot sessions, so the --tool argument alone cannot be trusted.
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for _, line in zip(range(20), f):
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                kind = record.get("type")
                if kind == "session.start" or str(kind).startswith(("user.", "assistant.")):
                    return "copilot"
                if kind in ("session_meta", "response_item", "event_msg", "turn_context"):
                    return "codex"
                if "sessionId" in record and kind in ("user", "assistant", "summary", "system"):
                    return "claude"
    except OSError:
        pass
    return fallback


def shorten(value, counts, limits):
    """Shorten every long text value inside a parsed JSON value."""
    longest, keep = limits
    if isinstance(value, str):
        if len(value) > longest:
            counts["shortened"] += 1
            removed = len(value) - 2 * keep
            return f"{value[:keep]}\n[... {removed} characters removed ...]\n{value[-keep:]}"
        return value
    if isinstance(value, list):
        return [shorten(v, counts, limits) for v in value]
    if isinstance(value, dict):
        return {
            k: shorten(v, counts, limits) for k, v in value.items() if k not in SKIPPED_FIELDS
        }
    return value


def redact(text, counts):
    """Replace anything in a JSON line that looks like a secret with [REDACTED]."""
    for pattern, replacement in SECRET_PATTERNS:

        def replace(match):
            counts["redacted"] += 1
            if replacement is not None:
                return replacement + "[REDACTED]"
            return (match.group(1) if match.groups() else "") + "[REDACTED]"

        text = pattern.sub(replace, text)
    return text


def copy_transcript(source, destination):
    """Write the shortened, redacted copy of a transcript; return the counts.

    Uses the first shortening limits that keep the copy under MAX_COPY_BYTES,
    or the strictest ones if none do.
    """
    for limits in SHORTENING_LIMITS:
        counts = copy_with_limits(source, destination, limits)
        if destination.stat().st_size <= MAX_COPY_BYTES:
            break
    if destination.stat().st_size > MAX_COPY_BYTES:
        log(f"{destination.name} is {destination.stat().st_size} bytes, too large to commit")
    return counts


def copy_with_limits(source, destination, limits):
    """Write the copy with the given shortening limits; return the counts."""
    counts = {"records": 0, "skipped": 0, "shortened": 0, "redacted": 0, "unreadable": 0}
    counts["limits"] = list(limits)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, suffix=".tmp")
    try:
        with open(source, encoding="utf-8", errors="replace") as src, os.fdopen(
            fd, "w", encoding="utf-8", newline="\n"
        ) as dst:
            for line in src:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    counts["unreadable"] += 1
                    continue
                if isinstance(record, dict) and record.get("type") in SKIPPED_RECORD_TYPES:
                    counts["skipped"] += 1
                    continue
                text = json.dumps(shorten(record, counts, limits), ensure_ascii=False)
                dst.write(redact(text, counts) + "\n")
                counts["records"] += 1
        os.replace(temporary, destination)  # all at once, so a reader never sees half a file
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise
    return counts


def slug(text):
    """A file-name-safe version of a branch name."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-") or "unknown"


def write_metadata(path, tool, session_id, branch, event, source, counts):
    """Create or update the session's metadata file."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {"schema_version": SCHEMA_VERSION, "first_saved": now, "branches": []}
    meta.update(
        {
            "tool": tool,
            "session_id": session_id,
            "git_user_name": git("config", "--get", "user.name"),
            "git_user_email": git("config", "--get", "user.email"),
            "repository_url": git("config", "--get", "remote.origin.url"),
            "last_saved": now,
            "last_event": event,
            "source_file": Path(source).name,
            "source_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(),
            "copy": counts,
        }
    )
    if branch not in meta["branches"]:
        meta["branches"].append(branch)
    meta["saves"] = meta.get("saves", 0) + 1
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tool", default="unknown", help="the tool running the hook")
    args = parser.parse_args()

    # read as UTF-8 on every system; Windows would otherwise use its own code page
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace") or "{}")
    session_id = first(payload, "session_id", "sessionId")
    source = first(payload, "transcript_path", "transcriptPath")
    event = first(payload, "hook_event_name", "hookEventName") or ""
    if not source and session_id and args.tool == "codex":
        source = find_codex_transcript(session_id)
    if not source or not Path(source).is_file():
        log(f"no transcript to save for session {session_id} ({event})")
        return
    session_id = session_id or Path(source).stem

    tool = detect_tool(source, args.tool)
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "unknown"
    username = git("config", "--get", "user.name")
    if not username:
        log("git user.name is not set, so this transcript cannot be credited to you; see the instructions")
    base = OUTPUT_DIR / slug(username or "unknown-user") / tool / f"{slug(session_id)}--{slug(branch)}"
    counts = copy_transcript(source, base.parent / (base.name + ".jsonl"))
    meta_path = base.parent / (base.name + ".meta.json")
    write_metadata(meta_path, tool, session_id, branch, event, source, counts)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # never let a problem here stop the agent
        log(f"{type(error).__name__}: {error}")
    print("{}")
    sys.exit(0)
