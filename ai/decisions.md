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

## 2026-12-09: Worktrees for parallel agent threads, transcripts on their own branch (Jrleitersdorf)

**Decided:** Agent threads keep working in separate git worktrees (one branch each), so several can run in parallel. The main repository folder stays on a long-lived `transcripts-julian` branch. When a thread finishes, it commits and pushes `ai/transcripts/Jrleitersdorf/` on that branch and links its transcript files in its own PR. That branch is merged into `main` by PR from time to time.

**Problem:** A verification thread found that the `save-transcript.py` hook does not write into the worktree. It runs through `$CLAUDE_PROJECT_DIR`, which points at the main repository folder, so transcripts land in the main folder and are tagged with whatever branch is checked out there (`main` in the first test). The transcripts would therefore not be committed alongside the work on the feature branch.

**Options considered:**
- Drop worktrees and run threads one at a time on feature branches in the main folder. Transcripts would sit next to the work, but threads could not run in parallel, and a lot of parallel work is expected.
- Copy transcripts into each worktree before committing. Rejected: it leaves duplicate files tagged `--main` and comes close to the course rule against moving or renaming transcripts.
- Change the hook or settings so it writes into the worktree. Rejected: the instructor's hooks and `.claude/settings.json` must not be changed.

**Why this one:** It keeps parallel work and breaks no course rule. Transcripts are never moved or edited, nothing is committed to `main`, and the instructor collects transcripts pushed on any branch.

**Known limits:** The hook saves at the end of each turn, so a thread's last turn is written after its push and is picked up by the next transcripts commit. The `.meta.json` files name `transcripts-julian` (or `main`, for the first session) as the branch rather than the feature branch, so PR descriptions must link the transcripts explicitly.
