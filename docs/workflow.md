# Workflow

How work moves from an idea to a merged pull request. For people and for their agents. Agents do the issue and board steps themselves, with `gh`. This repository is a fork, so every `gh` command needs `-R software-students-fall2026/final-project-JCDL`, or it may act on the upstream course repository.

## The board

Every task is a GitHub issue, and every issue is a card on the [Blob God board](https://github.com/orgs/software-students-fall2026/projects/140).

| Column | Meaning | Who moves the card here |
|---|---|---|
| Backlog | An idea or a task that cannot start yet. No assignee. | Automatic for new issues. |
| Ready | Fully described and nothing blocks it. Nobody is on it yet. | Anyone, or their agent. |
| In progress | Someone has claimed it. | The person claiming, or their agent. |
| In review | A pull request says `Closes` it. | Automatic. `Part of` moves nothing, so those cards stay In progress. |
| Done | The pull request merged. | Automatic. |

## Issues

Every issue has these headings, whether a person files it with the **Agent task** form or an agent creates it with `gh issue create`:

- **Goal**
- **Definition of done**, as a checklist
- **Files and folders it will touch**, one path per line
- **Depends on**, as issue numbers or "none"
- **Area**: web-app, engine, database, devops or docs
- **Tests to add** and **Out of scope**, when they apply

Anyone can add ideas to the Backlog. An agent shows its teammate the issue text before creating it.

## Starting work

Talking through ideas needs no issue. As soon as you decide to build something, do this before writing anything.

1. **Read every open issue**, not just a keyword search: `gh issue list -R software-students-fall2026/final-project-JCDL --state open --limit 100 --json number,title,assignees,body`. Compare the work and the "Files and folders it will touch" lists with yours.
2. **If an assigned issue overlaps, stop.** Tell your teammate who has it and which issue, for example "Leo is working on this in #12". The two people talk before either continues. If it is assigned to your own teammate, ask whether another of their sessions is on it.
3. **If an unassigned issue matches, take it.** Otherwise create a new one.
4. **Claim it:** assign the issue to the teammate, move the card to In progress, and set its Area. The assignee is the claim.
5. Open a draft pull request early if you can, so the team sees the work.

If the work grows to files the issue does not list, add them to the issue and check the other open issues again. To give a task up, remove the assignee, move the card back to Ready, and comment with what was done.

A claim with no pushed commit and no comment on the issue or its pull request for 24 hours is stale. To take it over, comment on the issue, tag the owner, and then assign yourself.

## Board commands

Each teammate runs `gh auth refresh -s project` once, presses Enter in the terminal, and approves the code in the browser. After that:

```bash
REPO=software-students-fall2026/final-project-JCDL
PROJECT=PVT_kwDOE64P884BvaAL
STATUS=PVTSSF_lADOE64P884BvaALzhtaWD4   # Backlog f75ad846, Ready 61e4505c, In progress 47fc9ee4, In review df73e18b, Done 98236657
AREA=PVTSSF_lADOE64P884BvaALzhtaadg     # web-app a062f68a, engine 4fbda798, database f906dbee, devops 0510b3e1, docs 6aaf6108

# Claim issue 12: assign, then set the card's Status and Area
gh issue edit 12 -R $REPO --add-assignee @me
ITEM=$(gh project item-add 140 --owner software-students-fall2026 --url https://github.com/$REPO/issues/12 --format json -q .id)
gh project item-edit --project-id $PROJECT --id $ITEM --field-id $STATUS --single-select-option-id 47fc9ee4
gh project item-edit --project-id $PROJECT --id $ITEM --field-id $AREA --single-select-option-id 6aaf6108
```

To move a card in one step: `bash .claude/skills/board-sync/move.sh 12 in-progress`.

## Branches and pull requests

- Any branch name is fine. Never commit to `main`.
- An issue does not need a pull request yet, but every pull request names its issues: `Closes #12` for one it finishes, `Part of #12` for one it only advances. `Closes` is what moves the card. Before opening one, run the `board-sync` skill: it names every issue the work solves, including Backlog ideas nobody claimed, and claims them. A Claude Code hook (`.claude/hooks/pr_board_check.py`) blocks `gh pr create` until every linked issue is assigned and In progress.
- Prefer several small pull requests to one large one. A reviewer may ask for a split.
- Keep a branch fresh with `git merge origin/main`. Never rebase and never force-push.
- A change to `docs/game-spec.md`, `docs/data-contract.md` or `docs/architecture.md` goes in its own pull request with no code, and merges before any code that uses it.
- Commit your own transcript folder and link the transcripts in the pull request. The rules are in [instructions-agentic.md](../instructions-agentic.md).

## Reviews

- The author requests a teammate as reviewer on GitHub. No reply in 24 hours means ask someone else.
- The reviewer's agent may comment. Each comment says it is AI-generated and names the teammate supervising it.
- The reviewing teammate decides which findings to pass on, and approves with a short note of what they checked themselves and links to the review transcripts.
- The reviewing teammate may tell their agent to submit that approval and to merge, after checking the pull request themselves. An agent never approves or merges on its own judgement.
- `main` accepts only pull requests with one approval from someone other than the last pusher, every comment resolved, and a merge commit. Nobody approves or merges their own pull request, and neither does their agent.
