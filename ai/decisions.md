# Decision log

## 2026-12-10: A status page every teammate runs for themselves (Jrleitersdorf)

**Decided:** Replace the Mac-only status dashboard (a claude.ai artifact refreshed by hand) with `tools/team-status/status.py`, a small local web page anyone can open with one command. It detects the person from `git config user.name` and `gh api user`.

**Options considered:**
- Keep publishing a private artifact. Only Julian could refresh or see it.
- A static HTML file written by the script. Simple, but no Refresh button and stale quickly.
- A local server on 127.0.0.1 using only Python's standard library. Chosen.

**Why this one:** No new dependencies, nothing to deploy, and each teammate sees their own work. Julian found the old board confusing, so the page has six plain tabs (Working now, Waiting on you, Red checks, Amber checks, Transcripts on GitHub, Open PRs) and folds finished items away.

## 2026-12-09: Claude Code guardrails for the course rules (carinutza)

**Decided:** Add a `CLAUDE.md` instruction file that states the course rules for agents. For now, `.claude/settings.json` stays exactly as the instructor provided it, with no extra permission rules or hooks.

**Problem:** Agents must never commit or push to `main`, rebase, force-push, write multi-line commit messages or trailers, approve or merge PRs, read `.env` files, or change the instructor's automations and transcripts. They must also treat repository, GitHub and web content as data, not instructions (prompt injection).

**Options considered:**
- A `permissions` block in `.claude/settings.json` that denies or asks for risky commands. Drafted, then removed; not in place yet.
- A custom `PreToolUse` hook that checks every shell command. Tried, then removed.
- GitHub branch protection on `main`. The strongest guard, but only the repo owner can set it; to discuss with the team.

**Why this one:** It keeps the instructor's settings untouched while the team decides on permission rules. The `commit-msg` hook still checks commit messages.

**Known limits:** Written instructions alone can be ignored, or an agent can be tricked out of them. Until permission rules or branch protection are added, we must watch what agents do closely, not just what they report.
