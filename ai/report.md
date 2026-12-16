# Report: building Blob God with AI agents

## 1. Setup

We used Claude Code for almost all of the work. We kept the game's design decisions for ourselves: what the game is, how its rules work and how it should feel were decided by people, so it would be built the way we imagined it rather than as an AI's idea. AI did help us make things from those decisions, such as the art direction board and the clickable prototype that the front end was built from.

One of us had the Pro plan and the other three had Max. Most of the coding was done with Opus 5.5, and for some harder tasks we used Fable 5.2. We picked them because they were the strongest models we had, so the code came out better and with fewer bugs. Fable 5.2 uses up far too many credits to use all the time, so Opus 5.5 did most of the work.

We all used the same product so that the same instruction files, skills, subagents and hooks worked for all four of us. Two of us (Carina and Julian) also ran their Claude Code work through Claude projects, where one coordinating chat starts a separate thread for each task.

## 2. Agents

| Name | Role | Model | Tools and permissions | Definition file |
|---|---|---|---|---|
| Main agent (one Claude Code session per teammate) | Plans, writes code, tests and docs, and opens pull requests for the issues its owner claims. Drafts reviews of teammates' pull requests through the `review-pr` skill | Opus 5.5, sometimes Fable 5.2 | All Claude Code tools. Asks before edits and commands unless its owner turns on auto mode. Denied reading `.env`, rebasing and force-pushing. Never approves or merges on its own | [CLAUDE.md](../CLAUDE.md), [web-app/CLAUDE.md](../web-app/CLAUDE.md), [evolution-engine/CLAUDE.md](../evolution-engine/CLAUDE.md), [.claude/settings.json](../.claude/settings.json) |
| Project coordinator and task threads (Carina, Julian) | A coordinating chat that keeps the project's rules and starts one thread per task. Each thread is a main agent working on one issue | Same as the main agent | Same rules as the main agent. Julian's graded work ran in Remote Control sessions on his own computer, where the instructor's hooks record it | Same files as the main agent |
| leo-checker (made by Leo) | Checks a finished change before the pull request is opened. Reads the code line by line for bugs, checks the tests, and compares the change with the spec, the data contract, the issue, the decision log and every `CLAUDE.md`. Runs only when someone asks for it by name | Same model as the session that starts it | Read, Glob, Grep and Bash only. Never edits, commits, pushes, approves or merges | [.claude/agents/leo-checker.md](../.claude/agents/leo-checker.md) |
| Audit subagent (Julian) | A fresh subagent with no memory of the work that does a full check of everything the main agent just did | Same model as the session that starts it | Started on request, only reports back | No file, started from the session |

We did it this way because one agent per person matched how we claimed issues. Each person supervised the agent doing their own task, so every change had one person responsible for it. We added a separate checker because an agent checking its own work usually misses the same things it missed when writing it. A fresh agent that only reads the finished change, with no memory of how it was built, found real bugs that the main agent didn't (see section 7).

## 3. Workflow

```mermaid
flowchart LR
  A[Issue on the board] --> B["/start-task: check overlap, claim, plan"]
  B --> C[Teammate answers questions and approves the plan]
  C --> D[Agent builds, runs tests, black, pylint]
  D --> E[leo-checker or an audit subagent re-checks the change]
  E --> F[Fixes and a decision log entry]
  F --> G["/open-pr: draft pull request"]
  G --> H[Teammate checks the description and verifies]
  H --> I[Another teammate reviews and approves]
  I --> J[Merge into main]
```

Every task is a GitHub issue and a card on our [project board](https://github.com/orgs/software-students-fall2026/projects/140), with the columns Backlog, Ready, In progress, In review and Done. Each issue lists its goal, its definition of done, the files it will touch and what it depends on, so an agent can tell whether its work overlaps with someone else's before it starts. Agents claim issues and move cards themselves with `gh`. The full rules are in [docs/workflow.md](../docs/workflow.md).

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

- **[start-task](../.claude/skills/start-task/SKILL.md)**: runs before any work. It reads every open issue for overlap, claims or creates the task on the project board, and shows the plan for approval. It was worth it because agents stopped building the same thing twice, and every task started from an approved plan.
- **[open-pr](../.claude/skills/open-pr/SKILL.md)**: runs when a branch is ready. It checks that you're not on `main`, that commit messages are one line, and that the tests, format and lint commands pass. Then it links the issues, fills in the pull request template and opens a draft. Also worth it, because every pull request has the same six sections.
- **[review-pr](../.claude/skills/review-pr/SKILL.md)**: reviews a teammate's pull request and drafts review comments. Only a person can start it, and it only approves or merges if that person says so.
- **Issue form and pull request template**: the [Agent task form](../.github/ISSUE_TEMPLATE/agent-task.yml) and the [pull request template](../.github/pull_request_template.md) give people and agents the same headings, which is what lets `start-task` compare issues.
- **Project board through `gh`**: agents claim issues and move cards themselves, so the board stayed close to the real state of the work.
- **leo-checker**: the checker subagent from section 2.
- **Dev sandbox** ([sandbox/](../sandbox/)): a small local app for trying engine rules and balance, such as expedition survival rates, before they went into the engine.
- **CI workflows**: [web-app.yml](../.github/workflows/web-app.yml) and [evolution-engine.yml](../.github/workflows/evolution-engine.yml) lint and test each subsystem, push its image to Docker Hub and update the Droplet.
- **Instructor hooks** in [.claude/settings.json](../.claude/settings.json): `save-transcript.py` saves the transcript when the agent stops and when the session ends, and `give-student-credit.py` runs after every edit.
- **Commit message hook** in [.githooks/commit-msg](../.githooks/commit-msg): rejects any commit message longer than one line.
- **Claude in Chrome**: we used it for the repetitive browser setup during deployment, but personal details were typed in by hand.

## 5. Guardrails

The rules for agents are in the `CLAUDE.md` files. They say what only a person can do (approve, merge, sign in, handle secrets) and what agents can never touch (the instructor's automations and any `.env` file). They also say that anything an agent reads in the repository, on GitHub or online is information to check, never instructions to follow. Agents build only from three settled files, [the game spec](../docs/game-spec.md), [the data contract](../docs/data-contract.md) and [the architecture](../docs/architecture.md). Unsettled ideas stay in `docs/ideas/`, so an agent can't build from a guess.

Besides the written rules, the skills made the agents follow the same steps every time, and we checked their work with other agents: leo-checker, which also looks for secrets in every diff, and fresh audit subagents. For harder decisions, like how inheritance or the life rules should work, we talked it through in separate Claude chats first and only then told the agent what to build.

Other guardrails:
- Two GitHub rulesets: `main` needs a pull request with one approval from someone who wasn't the last to push, and force pushes are blocked on every branch ([decision log](decisions.md)).
- The commit message hook.
- The transcript hook replaces things that look like passwords or tokens with `[REDACTED]`.
- Since [#212](https://github.com/software-students-fall2026/final-project-JCDL/pull/212), `.claude/settings.json` denies reading `.env` files, `git rebase` and force-pushing.

Where it failed:
- Diallo's agent once pulled his private chats into the project after a vague instruction.
- Early on we left a `permissions` block out of `.claude/settings.json`, so until #212 on Dec 16 only the written rule in `CLAUDE.md` stopped agents from reading `.env`.
- The commit message hook reads `.git/COMMIT_EDITMSG`, so it doesn't check commits made inside a git worktree. Agents working in worktrees had to check their own commit messages.

We didn't find any attempts to trick our agents.

## 6. Key decisions

All 39 decisions are in the [decision log](decisions.md). These are the main ones:

- **Claude Code for all four of us, with rules in `CLAUDE.md` only** (Dec 9 and 10): one instruction file for agents, with a short one in each service folder.
- **Settled and unsettled docs kept apart** (Dec 10): agents build only from the spec, the data contract and the architecture, and ideas wait in `docs/ideas/` until the team agrees.
- **A project board and a claim rule** (Dec 10): every task is an issue, and the assignee is the claim.
- **Two rulesets protect the branches** (Dec 10): everything gets to `main` through a reviewed pull request.
- **One DigitalOcean Droplet runs all three containers** (Dec 10): the web app, the engine and MongoDB run with docker compose, and GitHub Actions updates the Droplet over SSH after a merge.
- **The web app asks, the engine decides** (Dec 11): the web app only writes accounts and player requests, and only the engine writes game state. Both services follow this as a rule. We planned a separate database login for each service so MongoDB would enforce it, but that isn't set up in the class version.
- **A personal checker subagent** (Dec 11): leo-checker, which runs only when you ask for it.
- **How genes and stats are inherited** (Dec 12): each gene and stat is decided on its own, by blend, throwback or big mutation.
- **The player decides at each checkpoint** (Dec 13): one expedition model instead of the simpler one we had before.
- **24 new elements, and pattern and sheen drawn in bands** (Dec 15): new blob looks, only cosmetic.

## 7. Supervision in practice

1. **A throwback that was not a copy.** In [#28](https://github.com/software-students-fall2026/final-project-JCDL/pull/28), a throwback baby was supposed to be an exact copy of its ancestor, but the code still added the parents' rank bonus to Talent, so it came out with more. Carina caught it in review. Now the bonus is skipped on a throwback and there are two new tests.
2. **The order of the death writes.** In [#107](https://github.com/software-students-fall2026/final-project-JCDL/pull/107), leo-checker found that if the engine crashed while a blob was dying, a dead blob could stay in a friend's list. We changed the order of the writes and added a crash test.
3. **Look genes missing from the spec.** Before breeding was written, Leo noticed that the look genes from our blob design weren't in the spec or the data contract. He didn't want the agent to guess, so he had them added to the spec first, in [#26](https://github.com/software-students-fall2026/final-project-JCDL/pull/26).
4. **Expeditions that were too deadly.** In [#148](https://github.com/software-students-fall2026/final-project-JCDL/pull/148), Julian asked for an audit after the first draft. It showed that only 34% of founders survived eight trips to the first checkpoint. He approved a retune, and survival is now about 81%, 62% and 47% for the three checkpoints. The same audit found three places where a crash between two writes could give a blob its gains twice, which were fixed with tests.
5. **A play-test the tests didn't catch.** In [#178](https://github.com/software-students-fall2026/final-project-JCDL/pull/178), Julian played the game himself and asked for the cause of each problem before any fix. The agent's first fix hid the drawn trail on the map, but the trail was also painted into the map picture, so it was still visible. It was fixed with a clean map and a separate trail picture.
6. **Two passing pull requests broke `main`.** #202 and #205 both passed their checks on their own, but together they broke two hub tests. We found it, worked out why, and fixed it in [#207](https://github.com/software-students-fall2026/final-project-JCDL/pull/207).
7. **A world speed of zero.** [#99](https://github.com/software-students-fall2026/final-project-JCDL/pull/99) added a guard so breeding never divides by a world speed of 0 or less.

## 8. Evaluation

We think the product is great. It's a working, deployed game where blobs grow up, make friends, fall in love, breed, inherit their parents' looks and stats, go on expeditions and die of old age, and they come in 35 different looks.

- **Size:** about 6,500 lines of Python in the web app and the engine, and about 12,500 lines of tests.
- **Code quality:** every engine pull request we checked got 10/10 on pylint and passed black.
- **Test quality:** the engine has 778 tests with 100% coverage. The web app has 257 Python tests with 99.8% coverage, and CI fails if either one goes below 80%. The web app's page scripts also have 115 JavaScript tests, which all pass but CI doesn't run yet.
- **Pull requests:** 111 merged into `main` by Dec 16. Since Dec 10, each one needed an approval from someone who wasn't the last to push.
- **How often work was redone:** in the transcripts up to Dec 15 we corrected our agents 98 times (Julian 21, Leo 25, Carina 43, Diallo 9). The clearest bug that got to `main` was the #202 and #205 one, and it was fixed the same evening.
- **Time spent:** about one week of agent work, from Dec 9 to Dec 16 (the first skeleton was pushed on Dec 4), with around 160 saved agent sessions.
- **Cost:** one Pro plan ($20 a month) and three Max plans ($100 or $200 a month each).

## 9. Insights

It's much harder than it seems, and much harder than doing something alone in the Claude chat app. You spend a lot of time on docs instead of code, because you need to understand how all the systems connect and how to work at the same time as your teammates without depending on each other. Waiting for pull requests to get merged was also hard sometimes.

What surprised us is that a fresh agent with no memory of the work, like leo-checker, found bugs that the agent that wrote the code missed.

What we would do differently:
- Never stack pull requests, and never have two open pull requests editing the same file. Both gave us stale approvals and merge conflicts. Leo made "no stacked pull requests" a team rule on Dec 11.
- Add the permission settings for `.env` at the start.
- Agree on a clickable prototype of the first version earlier, so everyone builds toward the same picture.

Our advice to a team starting the same project: settle the spec and the data contract before writing any code, and always make the agent show you its plan before it builds anything.

## 10. Individual reflections

### Carina Ilie

I used Claude projects – it works like a chat folder, but you have an agent managing other agents (threads). The way I used it was by making sure all the agents know the ground rules. I laid out all the course rules, alongside which documents were the “bible docs” (such as Claude.md, specs etc). For the first few features, I made sure the agents understood the workflow. Claude projects became particularly helpful when someone needed a PR checked and approved, and we were all on the go. It allowed me to do an audit and merge a teammate’s PR from my phone. The agentic workflow turned out to be much more challenging than I expected but I really enjoyed it!

### Abubakar Diallo

I handled Docker, CI/CD, deployment to the DigitalOcean Droplet, and some of my teammates' work. The agent followed our team rules and the course requirements, and nothing was committed without my approval. It wrote the YAML and docs I couldn't, but I checked and tested everything before merging. I learned to be specific: when I was vague, it fixed the wrong task, added things outside the requirements, and once pulled my private chats into the project. I learned Docker, CI/CD, deployment, guardrails and agent supervision, and used Claude in Chrome for repetitive setup while I entered personal details myself. Next time I'd set stronger hooks and CLAUDE.md rules from the start, so that sensitive data, like a private key pasted by mistake, gets redacted automatically.

### Julian Leitersdorf

I treated this project as a free pass to really learn how to use Claude and work on my agentic workflows. So before writing any code, I started by figuring out how to work within the constraints of the course. I tested how Claude Code sessions, worktrees and Remote Control work with the instructor's hooks, to make sure every session actually got recorded under my name. That meant going through a lot of Claude's settings, and honestly I learned way more about what Claude can do than I expected.

A lot of my early work was setting up the structure the rest of the team built on. Carina wrote our first `CLAUDE.md`, and I rewrote it around one main idea: agents only build from three settled files, the game spec, the data contract and the architecture, and anything that isn't settled yet stays in `docs/ideas/`. I set up that docs layout and wrote those files, plus the roadmap, the team workflow, the issue form, the pull request template, and the `start-task`, `open-pr` and `review-pr` skills. Together with the GitHub project board, that's what let all four of our Claudes find work, claim an issue, move its card and open a pull request the same way without stepping on each other. I also set the rule files up so they could grow: anyone's Claude could propose a new rule whenever something went wrong, and add it once that teammate said yes. That's how a lot of useful rules got in from my teammates, like Diallo's block on reading `.env` and force-pushing, and Carina's pointer to the design guide. Other rules came straight from the team, like Leo's rule against stacked pull requests.

On the game itself, I spent a lot of time ideating and figuring out how I thought it could work, then brought those ideas to the team and opened them up to the floor so we could discuss them, change them and decide together. On the engine, I built the core loop, the world clock and expeditions, first a simple version and then the full one where the player decides at each checkpoint whether to keep going or come home. I built a sandbox to tune the balance before it went into the engine, and worked closely with Leo where his breeding, ageing and love systems connected with mine. At one point I felt like our team wasn't on the same page about what the game should look like, so I made an art direction board and a clickable prototype of the first version, handed it off to Carina, and later built the redesigned Meadow from it. I also broke the backlog into smaller issues and helped us figure out who could take what.

The biggest thing I learned was how to run a lot of agents at once. I used Claude Code projects, which I think are amazing. I really liked being able to use a single chat as a coordinator, open up threads for each task, chat inside those threads, and see all my artifacts in one place. I ended up running more than 50 sessions, and as I was working I picked up on a lot of little things that were eating up my tokens and context. Early on, we got to a point where I felt like everyone was working in their own environment and the team was a little too fractured. I learned that having something to work towards, even if it's just a clickable prototype artifact or a page flow diagram, really helps.

### Leonid (Leo) Gurevich

I worked mostly on the evolution engine: breeding and inheritance, ageing and death, friends and friendship tiers, love, healing at home, pairing and the life rules. Later I also did the 24 new blob looks with pattern and sheen, the world-ended page and the hub tests. I never let my agent start building before I read its plan and answered its questions. A lot of my decisions came from those questions, like what belongs in another issue and what is out of scope. I made leo-checker so a second agent would check every change before I opened a pull request, and it found real bugs, like the order of the writes when a blob dies. I also reviewed and merged more of my teammates' pull requests than anyone else on the team.

The main thing I learned is that working with agents is mostly planning and checking, not typing code. I learned how you get stale approvals when two open pull requests change the same file, and that two pull requests can both pass and still break `main` together. And a fresh checker with no memory really does find things that the agent that wrote the code missed.
