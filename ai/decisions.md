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

## 2026-12-10: Graded agent work runs only in Remote Control sessions on Julian's Mac (Julian)

**Decided:** All of Julian's graded agent work runs in Claude Code sessions on his Mac, started through Remote Control from the Claude project. The desktop app gives each session its own git worktree under `.claude/worktrees/<name>` on branch `claude/<name>`. Folder-access threads and cloud sessions are not used for graded work. The main folder stays on `transcripts-julian`, and each thread pushes its own transcripts there with a four-step check (find its file by worktree name, check the `.meta.json`, scan for secrets, confirm on GitHub) and links them in its PR. Draft PR 5 stays the only transcripts PR.

**Problem:** On 2026-12-09 several setups were tested. Folder-access threads and cloud sessions never ran the instructor's hooks, so they left no transcript and sent no credit ping, and they committed as "Claude" or with no git name. Cloud sessions also cannot reach `script.google.com`, which `give-student-credit.py` needs. Work from them would earn no credit.

**Options considered:**
- Folder access from the Claude project. Rejected: no hooks, no transcript.
- Cloud sessions. Rejected: no hooks, wrong git identity, credit script blocked.
- Hand-made "slot" worktrees in `Project 5/Work Trees`. Rejected as unnecessary: Remote Control sessions make their own worktree.
- Remote Control on the Mac. Chosen: hooks fire, transcripts land in the main folder under `Jrleitersdorf`, commits use the right identity, and several sessions can run in parallel.

**Known limits:** The `commit-msg` hook reads `.git/COMMIT_EDITMSG`, which does not exist inside a worktree (there `.git` is a file), so in worktrees it lets multi-line messages through. Agents must keep messages to one line themselves and check that `git log -1 --format=%b` prints nothing before pushing. The hook itself is not changed. Transcripts from a thread's last turn are saved after its push and are picked up by the next push or the final sweep.
