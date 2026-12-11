# My status page

```bash
python3 tools/team-status/status.py            # opens http://127.0.0.1:<port>
python3 tools/team-status/status.py --no-fetch # skip git fetch
python3 tools/team-status/status.py --json     # print the data instead
python3 -m unittest discover tools/team-status # tests
```

Run it from anywhere in your clone or one of its worktrees. It reads your transcripts from `ai/transcripts/<git user.name>/`, your worktrees, and the team's pull requests through `gh`. Standard library only. It never changes anything except `git fetch origin --prune`. The server listens on 127.0.0.1 only.

## What each tab means

- **Working now**: worktrees whose transcript was saved in the last 15 minutes. Quiet worktrees fold away underneath.
- **Waiting on you**: teammates' PRs you haven't reviewed, your PRs with changes asked or missing Supervision / Human verification / Problems found, drafts to mark ready, idle worktrees with uncommitted or unpushed work, and transcripts to push.
- **Red checks**: rule breaks: wrong git name, commit hook off, commits straight to main, multi-line commit messages, edits to instructor files, transcripts credited to someone else, failing tests on your PRs.
- **Amber checks**: tidy-ups: PR sections missing, transcripts not on GitHub, token-like text in unpushed transcripts, duplicate transcript files, no transcript saved in a day.
- **Transcripts on GitHub**: a transcript counts as on GitHub when the exact same file (and its `.meta.json`) is on any branch of `origin`.
- **Open PRs**: yours first, with test status and missing sections. Closed and merged PRs fold away.
