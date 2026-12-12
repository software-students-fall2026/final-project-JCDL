---
name: open-pr
description: Run when work on a branch is ready to be opened as a pull request in this repository. Checks the branch, links the issues, fills in the template and opens a draft.
---

Do these in order. The rules are in `docs/workflow.md` under "Branches and pull requests".

1. **Check the branch.** You are not on `main`. `git log -1 --format=%b` prints nothing, because commit messages are a single line. In the folder you changed, the format, lint and test commands from that folder's `CLAUDE.md` pass.
2. **Bring in main** with `git merge origin/main`. Never rebase.
3. **Find every issue this work solves.** Read the open issues with `gh issue list -R software-students-fall2026/final-project-JCDL --state open --limit 100 --json number,title,assignees,body`, including Backlog ideas nobody claimed. Use `Closes #12` for each one it finishes and `Part of #12` for each one it only advances. If no issue covers the work, run the `start-task` skill first.
4. **If it changes a single source of truth** (`docs/game-spec.md`, `docs/data-contract.md`, `docs/architecture.md`), it must contain no code and nothing unrelated. Split it if it does.
5. **Commit and push the teammate's transcript folder** as `instructions-agentic.md` describes, after checking the new files for secrets.
6. **Write the body** from `.github/pull_request_template.md`. Fill in Goal, Agents used and Transcripts. Draft Supervision and Problems found only from what really happened in this session. Write Human verification as a checklist of concrete things for the teammate to check, all unticked.
7. **Open it as a draft** against the team repository with a body file. Never use `--fill`:
   `gh pr create -R software-students-fall2026/final-project-JCDL --draft --base main --title "<short title>" --body-file <file>`
8. **Tell your teammate** the link and which sections they need to confirm. Never approve or merge it yourself. A different teammate, or their agent, does that.
