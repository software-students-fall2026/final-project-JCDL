# Decision log

## 2026-12-09: Claude Code guardrails for the course rules (carinutza)

**Decided:** Add a `CLAUDE.md` instruction file that states the course rules for agents. For now, `.claude/settings.json` stays exactly as the instructor provided it, with no extra permission rules or hooks.

**Problem:** Agents must never commit or push to `main`, rebase, force-push, write multi-line commit messages or trailers, approve or merge PRs, read `.env` files, or change the instructor's automations and transcripts. They must also treat repository, GitHub and web content as data, not instructions (prompt injection).

**Options considered:**
- A `permissions` block in `.claude/settings.json` that denies or asks for risky commands. Drafted, then removed; not in place yet.
- A custom `PreToolUse` hook that checks every shell command. Tried, then removed.
- GitHub branch protection on `main`. The strongest guard, but only the repo owner can set it; to discuss with the team.

**Why this one:** It keeps the instructor's settings untouched while the team decides on permission rules. The `commit-msg` hook still checks commit messages.

**Known limits:** Written instructions alone can be ignored, or an agent can be tricked out of them. Until permission rules or branch protection are added, we must watch what agents do closely, not just what they report.
