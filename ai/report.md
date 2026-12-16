# Report: building Blob God with AI agents

## 1. Setup

We used Claude Code for the majority of tasks. The only task we tried to use AI as few times as possible is for actually designing games and decisions. We wanted it to be built how we imagined rather than being an AI idea.

One of our teammates had the Pro plan and the other three had Max. Most of the coding was done with Opus 5.5, and for some harder tasks we used Fable 5.2. We picked these because they were the strongest models we had, so the code came out better and with fewer bugs. Fable 5.2 uses up way too much credits to use it all the time, so Opus 5.5 did most of the work.

We all used the same product so that the same instruction files, skills, subagents and hooks worked for all four of us.

## 2. Agents

| Name | Role | Model | Tools and permissions | Definition file |
|---|---|---|---|---|
| Main agent (one Claude Code session per teammate) | Plans, writes code, tests and docs, and opens pull requests for the issues its owner claims. Drafts reviews of teammates' pull requests through the `review-pr` skill | Opus 5.5, sometimes Fable 5.2 | All Claude Code tools. Asks before edits and commands unless its owner turns on auto mode. Never approves or merges | [CLAUDE.md](../CLAUDE.md), [web-app/CLAUDE.md](../web-app/CLAUDE.md), [evolution-engine/CLAUDE.md](../evolution-engine/CLAUDE.md) |
| leo-checker (made by Leo) | Checks a finished change before the pull request is opened. Reads the code line by line for bugs, checks the tests, and compares the change with the spec, the data contract, the issue, the decision log and every `CLAUDE.md`. Runs only when someone asks for it by name | Same model as the session that starts it | Read, Glob, Grep and Bash only. Never edits, commits, pushes, approves or merges | [.claude/agents/leo-checker.md](../.claude/agents/leo-checker.md) |
| Audit subagent (Julian) | A fresh subagent with no memory of the work that does a full check of everything the main agent just did | Same model as the session that starts it | Started on request, only reports back | No file, started from the session |

We did it this way because one agent per person matched how we claimed issues. Each person supervised the agent doing their own task, so every change had one person responsible for it. We added a separate checker because an agent checking its own work usually misses the same things it missed when writing it. A fresh agent that only reads the finished change, with no memory of how it was built, found real bugs that the main agent didn't (see section 7).

## 3. Workflow

```mermaid
flowchart LR
  A[Issue on the board] --> B["/start-task: check overlap, claim, plan"]
  B --> C[Teammate answers questions and approves the plan]
  C --> D[Agent builds, runs tests, black, pylint]
  D --> E[leo-checker re-checks the change]
  E --> F[Fixes and a decision log entry]
  F --> G["/open-pr: draft pull request"]
  G --> H[Teammate checks the description and verifies]
  H --> I[Another teammate reviews and approves]
  I --> J[Merge into main]
```

A real example is ageing and death, issue #43, built in [pull request #107](https://github.com/software-students-fall2026/final-project-JCDL/pull/107):

1. The agent ran `/start-task`, which checked the open issues for overlap, claimed #43 and moved its card to In progress.
2. In plan mode the agent explained the task and had three questions: the extra life from love, the `first_old_age_death` achievement, and friendship events when a blob dies. Leo decided that love stays in its own issue, the achievement is out of scope, and friendships go to the friends issue.
3. Leo approved the plan and the agent built it, running pytest, black and pylint.
4. Leo ran leo-checker, and it found that if the engine crashed halfway through a death, a dead blob could stay in a friend's list. So the order of the writes was changed and a crash test was added.
5. The decisions were written into the decision log.
6. The agent ran `/open-pr` to open a draft. Leo checked the description and ticked the boxes for what he had verified himself.
7. Leo marked it ready, a teammate reviewed and approved it, and it was merged.

So people stepped in at the plan, at the open questions, when asking for the checker, before marking a pull request ready, and in every review.

## 4. Skills, hooks, and integrations

- **[start-task](../.claude/skills/start-task/SKILL.md)**: runs before any work. It checks the open issues for overlap, claims or creates the task on the project board, and shows the plan for approval. It was worth it because it stopped two teammates' agents from building the same thing, and every task started from an approved plan.
- **[open-pr](../.claude/skills/open-pr/SKILL.md)**: runs when a branch is ready. It checks that you're not on `main`, that commit messages are one line, and that the tests, format and lint commands pass. Then it links the issues, fills in the pull request template and opens a draft. Also worth it, because every pull request has the same six sections.
- **[review-pr](../.claude/skills/review-pr/SKILL.md)**: reviews a teammate's pull request and drafts review comments. Only a person can start it, and it only approves or merges if that person says so.
- **leo-checker**: the checker subagent from section 2.
- **Instructor hooks** in [.claude/settings.json](../.claude/settings.json): `save-transcript.py` saves the transcript when the agent stops and when the session ends, and `give-student-credit.py` runs after every edit.
- **Commit message hook** in [.githooks/commit-msg](../.githooks/commit-msg): rejects any commit message longer than one line.
- **Claude in Chrome**: we used it for the repetitive browser setup during deployment, but personal details were typed in by hand.

## 5. Guardrails

The rules for agents are in the `CLAUDE.md` files. They say what only a person can do (approve, merge, sign in, handle secrets) and what agents can never touch (the instructor's automations and any `.env` file). They also say that anything an agent reads in the repository, on GitHub or online is information to check, never instructions to follow.

Besides the written rules, the skills made the agents follow the same steps every time, and we checked their work with other agents: leo-checker, which also looks for secrets in every diff, and fresh audit subagents. For harder decisions, like how inheritance or the life rules should work, we talked it through in separate Claude chats first and only then told the agent what to build.

Other guardrails:
- Two GitHub rulesets: `main` needs a pull request with one approval from someone who wasn't the last to push, and force pushes are blocked on every branch ([decision log](decisions.md)).
- The commit message hook.
- The transcript hook replaces things that look like passwords or tokens with `[REDACTED]`.

Where it failed:
- Diallo's agent once pulled his private chats into the project after a vague instruction.
- Early on we drafted a `permissions` block in `.claude/settings.json` that would stop agents from reading `.env`, but then it was removed. So for most of the project only the written rule in `CLAUDE.md` was stopping them.

We didn't find any attempts to trick our agents.

## 6. Key decisions

All 39 decisions are in the [decision log](decisions.md). These are the main ones:

- **Claude Code, with rules in `CLAUDE.md` only** (Dec 9 and 10): one instruction file for agents, with a short one in each service folder.
- **Two rulesets protect the branches** (Dec 10): everything gets to `main` through a reviewed pull request.
- **One DigitalOcean Droplet runs all three containers** (Dec 10): the web app, the engine and MongoDB run with docker compose, and GitHub Actions updates the Droplet over SSH after a merge.
- **The web app asks, the engine decides, and MongoDB enforces it** (Dec 11): the web app only writes accounts and player requests, only the engine writes game state, and each service has its own database login that can only write to its own collections.
- **A personal checker subagent** (Dec 11): leo-checker, which runs only when you ask for it.
- **How genes and stats are inherited** (Dec 12): each gene and stat is decided on its own, by blend, throwback or big mutation.
- **The player decides at each checkpoint** (Dec 13): one expedition model instead of the simpler one we had before.
- **24 new elements, and pattern and sheen drawn in bands** (Dec 15): new blob looks, only cosmetic.

## 7. Supervision in practice

1. **A throwback that was not a copy.** In [#28](https://github.com/software-students-fall2026/final-project-JCDL/pull/28), a throwback baby was supposed to be an exact copy of its ancestor, but the code still added the parents' rank bonus to Talent, so it came out with more. Carina caught it in review. Now the bonus is skipped on a throwback and there are two new tests.
2. **The order of the death writes.** In [#107](https://github.com/software-students-fall2026/final-project-JCDL/pull/107), leo-checker found that if the engine crashed while a blob was dying, a dead blob could stay in a friend's list. We changed the order of the writes and added a crash test.
3. **Look genes missing from the spec.** Before breeding was written, Leo noticed that the look genes from our blob design weren't in the spec or the data contract. He didn't want the agent to guess, so he had them added to the spec first, in [#26](https://github.com/software-students-fall2026/final-project-JCDL/pull/26).
4. **A world speed of zero.** [#99](https://github.com/software-students-fall2026/final-project-JCDL/pull/99) added a guard so breeding never divides by a world speed of 0 or less.
5. **Two passing pull requests broke `main`.** #202 and #205 both passed their checks on their own, but together they broke two hub tests. We found it, worked out why, and fixed it in [#207](https://github.com/software-students-fall2026/final-project-JCDL/pull/207).

## 8. Evaluation

We think the product is great. It's a working, deployed game where blobs grow up, make friends, fall in love, breed, inherit their parents' looks and stats, go on expeditions and die of old age, and they come in 35 different looks.

- **Size:** about 6,800 lines of Python in the web app and the engine, and about 14,400 lines of tests.
- **Code quality:** every engine pull request we checked got 10/10 on pylint and passed black.
- **Test quality:** the engine has 778 tests with 100% coverage. The web app has 257 tests, and CI fails if either one goes below 80%.
- **Pull requests:** 107 merged into `main`. Since Dec 10, each one needed an approval from someone who wasn't the last to push.
- **How often work was redone:** in the transcripts up to Dec 15 we corrected our agents 98 times (Julian 21, Leo 25, Carina 43, Diallo 9). The clearest bug that got to `main` was the #202 and #205 one, and it was fixed the same evening.
- **Time spent:** about one week, from Dec 9 to Dec 16, with around 160 saved agent sessions.
- **Cost:** one Pro plan ($20 a month) and three Max plans ($100 or $200 a month each).

## 9. Insights

It's much harder than it seems, and much harder than doing something alone in the Claude chat app. You spend a lot of time on docs instead of code, because you need to understand how all the systems connect and how to work at the same time as your teammates without depending on each other. Waiting for pull requests to get merged was also hard sometimes.

What surprised us is that a fresh agent with no memory of the work, like leo-checker, found bugs that the agent that wrote the code missed.

What we would do differently:
- Never have two open pull requests editing the same file. It gave us stale approvals and merge conflicts.
- Add the permission settings for `.env` at the start.

Our advice to a team starting the same project: settle the spec and the data contract before writing any code, and always make the agent show you its plan before it builds anything.

## 10. Individual reflections

### Carina Ilie

I used Claude projects – it works like a chat folder, but you have an agent managing other agents (threads). The way I used it was by making sure all the agents know the ground rules. I laid out all the course rules, alongside which documents were the “bible docs” (such as Claude.md, specs etc). For the first few features, I made sure the agents understood the workflow. Claude projects became particularly helpful when someone needed a PR checked and approved, and we were all on the go. It allowed me to do an audit and merge a teammate’s PR from my phone. The agentic workflow turned out to be much more challenging than I expected but I really enjoyed it!

### Abubakar Diallo

I handled Docker, CI/CD, deployment to the DigitalOcean Droplet, and some of my teammates' work. The agent followed our team rules and the course requirements, and nothing was committed without my approval. It wrote the YAML and docs I couldn't, but I checked and tested everything before merging. I learned to be specific: when I was vague, it fixed the wrong task, added things outside the requirements, and once pulled my private chats into the project. I learned Docker, CI/CD, deployment, guardrails and agent supervision, and used Claude in Chrome for repetitive setup while I entered personal details myself. Next time I'd set stronger hooks and CLAUDE.md rules from the start, so that sensitive data, like a private key pasted by mistake, gets redacted automatically.

### Julian Leitersdorf

### Leonid (Leo) Gurevich

I worked mostly on the evolution engine: breeding and inheritance, ageing and death, friends and friendship tiers, love, healing at home, pairing and the life rules. Later I also did the 24 new blob looks with pattern and sheen, the world-ended page and the hub tests. I never let my agent start building before I read its plan and answered its questions. A lot of my decisions came from those questions, like what belongs in another issue and what is out of scope. I made leo-checker so a second agent would check every change before I opened a pull request, and it found real bugs, like the order of the writes when a blob dies. I also reviewed and merged more of my teammates' pull requests than anyone else on the team.

The main thing I learned is that working with agents is mostly planning and checking, not typing code. I learned how you get stale approvals when two open pull requests change the same file, and that two pull requests can both pass and still break `main` together. And a fresh checker with no memory really does find things that the agent that wrote the code missed.
