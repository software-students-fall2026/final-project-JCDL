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

## 2026-12-10: Scope of the class version (Julian)

**Decided:** The class version is a small game: accounts, one world per player, life at home, breeding, love, two biomes with three checkpoints each, and deity points. The rules are in `docs/game-spec.md`.

**Problem:** We have far more ideas for the game than the days left before the presentation on Dec 16 allow.

**Options considered:**
- Build as many of the ideas as possible. Rejected: nothing would be finished or tested.

**Why this one:** The grade depends on the course requirements and on supervision, not on the size of the game. A small game leaves time for tests, pipelines and reviews.

## 2026-12-10: Feature branches merge straight into main (Julian)

**Decided:** There is no `dev` branch. Every feature branch opens a pull request against `main`.

**Problem:** The team had considered a `dev` branch to collect work before it reached `main`.

**Options considered:**
- A `dev` branch. Rejected: the instructor's event logger only records pull requests into `main`, so work merged into `dev` would not count for anyone.

**Why this one:** It matches how contributions are counted and keeps one place to look for the current state.

## 2026-12-10: A project board and a claim rule (Julian)

**Decided:** Tasks live as issues on the organisation's "Blob God" project board. A person claims a task by assigning the issue to themselves and moving it to In progress. The assignee is the claim. Anyone may work in any folder. The full rules are in `docs/workflow.md`.

**Problem:** Four people each run their own agents on one repository. Agents in different accounts cannot talk to each other, so two could build the same thing or edit the same files.

**Options considered:**
- One owner per folder. Rejected: it blocks people from picking up whatever needs doing.
- Coordinating through one tool's features, such as worktrees. Rejected: teammates work in different ways.

**Why this one:** The shared state is on GitHub, where every person and every agent can see it whatever tool they use.

## 2026-12-10: Two rulesets protect the branches (Julian)

**Decided:** `protect-main` requires a pull request with one approval from someone other than the last pusher, all review comments resolved, and merge commits only. `no-force-push-anywhere` blocks force pushes on every branch. Nobody can bypass either.

**Problem:** The earlier rulesets required a pull request but no approval, and every admin could bypass them. All four of us are admins, so they stopped no one.

**Options considered:**
- Keep the old rulesets and rely on written rules. Rejected: an agent can ignore or be talked out of a written rule.
- Allow squash or rebase merges. Rejected: squash merges write multi-line commit messages and rebase merges rewrite history, and the course forbids both.

**Why this one:** GitHub enforces the course rules on every push and merge, for every tool and every agent. Required CI checks will be added once the workflows exist.

## 2026-12-10: Documentation layout, with settled and unsettled kept apart (Julian)

**Decided:** Each fact lives in one place, and the kind of document says how far to trust it. `docs/game-spec.md`, `docs/data-contract.md` and `docs/architecture.md` hold only what is settled, and agents build from them. `docs/ideas/` holds unsettled thinking and is never built from. The map is in `docs/README.md`.

**Problem:** Agents treat anything written down as true. A half-formed idea next to a settled rule gets built.

**Why this one:** Settled and unsettled content never mix, and the team still has a shared place to work ideas out. A topic moves from ideas to the spec when the team settles it, and leaves an entry here. The spec stays at concept level, with no formulas or numbers, so tuning never needs a spec change.

## 2026-12-10: Agent instructions live in CLAUDE.md only (Julian)

**Decided:** `CLAUDE.md` stays the one instruction file for agents, with a short `CLAUDE.md` in each service folder. There is no `AGENTS.md`.

**Problem:** `AGENTS.md` is the shared format for other coding tools, and we considered moving the rules there.

**Options considered:**
- `AGENTS.md` as the source, imported by `CLAUDE.md`. Rejected: all four of us use Claude, so it would be a second file with the same rules. An imported file is also loaded in full every session, so it saves nothing.

**Why this one:** One file to keep correct. If a teammate changes tools, the rules can move to `AGENTS.md` later with a one-line import.

## 2026-12-10: One DigitalOcean Droplet runs all three containers (Julian)

**Decided:** The web app, the engine and MongoDB run on a single Droplet with docker compose. GitHub Actions updates it over SSH after a merge to `main`. See `docs/architecture.md`.

**Problem:** The course requires deployment to DigitalOcean, and we keep MongoDB as our own container.

**Options considered:**
- DigitalOcean App Platform. Rejected: it gives containers no permanent disk, so a MongoDB container would lose its data on every restart.
- A managed database or Atlas. Rejected: we chose to keep MongoDB as a container.

**Why this one:** The same compose setup runs on a laptop and in production, so what we test is what we deploy.

## 2026-12-10: The first prototype was removed (Julian)

**Decided:** The tap-to-favor prototype from Dec 4 (the engine, its gene code, the Flask app and their tests) was deleted, and the README was rewritten for Blob God. The test and lint setup in each service folder was kept.

**Problem:** The repository still held a different, older game, and its data shapes were described in the README.

**Options considered:**
- Adapt the prototype. Rejected: its loop of removing the least-loved blob shares nothing with the new game.

**Why this one:** Starting clean avoids agents building on the wrong model. Until version 0.1 is built, nothing runs.

## 2026-12-10: Three groups of stats (Julian)

**Decided:** Stats are base (every blob, always shown), evolved (gained during life or by breeding, shown once a blob has one) or hidden (every blob, fixed, never shown). The lists are in `docs/game-spec.md`.

**Problem:** An earlier idea was hidden stats that every blob carried from birth and that were revealed the first time they were used. That needs a revealed flag per blob per stat, and it was unclear what a reveal should show.

**Options considered:**
- Keep "hidden until first used". Rejected as harder to explain and to store.

**Why this one:** A blob either has an evolved stat or it does not, which is simple to store and gives expeditions a visible reward. Not yet discussed with the whole team.

## 2026-12-11: The web app asks, the engine decides, and MongoDB enforces it (Julian)

**Decided:** The web app writes only accounts and the player's requests. The engine is the only writer of game state, and handles requests in the order they were made. Each service connects to MongoDB with its own login, which can write only to the collections that service owns. The table is in `docs/data-contract.md`.

**Problem:** Two services share one database, and four people's agents write code for both. A field with two writers can be corrupted by either, and a written rule alone does not stop an agent from breaking it.

**Options considered:**
- Keep the rule in the docs only. Rejected: web app code that edits a blob directly would work, and quietly break the game.

**Why this one:** A mistake fails with a permission error the first time it runs, so it is caught in testing.

**Known limits:** On a developer's machine and in tests a service may connect without these logins. Setting them up is part of deployment.

## 2026-12-11: Four more look genes, from the agreed blob design (Leo)

**Decided:** A blob's look has four more genes: `legs` (a whole number from 0 to 8), `spikes` (a whole number from 0 to 12), `shape` (`mound` or `dome`) and `element` (one of eleven, listed in `docs/data-contract.md`). Of the genes already listed, `hue` is an angle in degrees from 0 to 359 and `eyes` is a whole number from 1 to 5. A gene that is a word is inherited by copying: the child copies one parent's value, a throwback copies an ancestor's, and a big mutation picks a different value at random. `pattern` and `sheen` stay, and size still comes from age.

**Problem:** The team agreed on a blob design that draws each blob from hue, eyes, legs, spikes, shape and element. The spec and the data contract listed only hue, eyes, pattern and sheen, so most of the agreed look would never be stored or inherited.

**Options considered:**
- Make size a gene, as the design prototype does. Rejected: the spec already says a blob is born small and grows with age.
- Write the ranges of the number genes in the data contract. Rejected: the contract says every limit is tuning and lives in `config`.

**Why this one:** The stored genes now match what the agreed design draws, so the web app can draw a blob and the engine can pass its look on.

**Known limits:** One teammate agreed that the spec can change when the reason is explained. The list of new genes has not been discussed with the whole team yet. The design does not draw `pattern` or `sheen`, and whether they should be removed is asked in the pull request. The ranges above are recorded only here until the `config` defaults are agreed.

## 2026-12-11: A personal checker subagent, named by owner and role (Leo)

**Decided:** `.claude/agents/leo-checker.md` defines a subagent that checks a finished change against `docs/game-spec.md`, `docs/data-contract.md`, its issue and `CLAUDE.md` before a pull request is opened. It is Leo's, and anyone on the team may use it by asking for it by name. It runs only when asked for, reports every real mismatch with the five most serious in full, and never edits, commits, pushes, approves or merges. A teammate who adds a subagent names it the same way: their name, then the role.

**Problem:** The agent that wrote a change checks it against its own understanding, so it misses the places where that understanding differs from the spec or the contract. A checker that has not seen the conversation reads the change the way a reviewer will. A teammate's review of pull request #28 found a conflict with the spec that this kind of check would have caught earlier.

**Options considered:**
- Keep the subagent only on my own PC. Rejected: the report has to link to each agent's definition file, and teammates could not see or use it.
- Let it start automatically for every teammate. Rejected: a teammate's agent would run it without being asked.
- Cap the report at five findings, as review-pr does. Rejected after a teammate pointed out a real sixth mismatch would be hidden.

**Why this one:** It reports only real mismatches and tests that prove nothing, and leaves style to `black` and `pylint`, so the report stays short: the five most serious in full and one line for each of the rest. The owner's name in the file name shows whose strictness it has and keeps teammates' subagents from colliding.

**Known limits:** Its tool list includes Bash, so "never edits" is a written instruction, not something the tool list enforces. `.claude/settings.json` is unchanged. It does not replace the teammate review that `main` requires. The naming pattern is a suggestion until the team agrees to it.

## 2026-12-12: A 2-second tick, and the world pauses after the cap on time away (Julian)

**Decided:** The engine wakes every 2 seconds (`TICK_SECONDS=2`). The world keeps living in real time while the player is away, up to a cap of 2 days. Past the cap it pauses. When the player comes back, the engine moves every stored time that is waiting on the clock (`blobs.last_bred_at` and `expeditions.next_change_at`) forward by how long the world was paused, then carries on.

**Problem:** A player's click only takes effect on the engine's next wake-up, so a 5-second tick made every click lag by up to 5 seconds. The cap on time away was settled, but not what happens when the player returns: the times stored in the database would all be days in the past, so every rest would be over and every checkpoint overdue at once.

**Options considered:**
- Keep a 5-second tick, or 5 seconds normally and 1 for the demo. Rejected: the tick does not set the game's pace, which is in `config`, so a short tick costs nothing and a second setting is one more thing to forget.
- When the player returns, resume without shifting the stored times. Rejected: everything waiting fires in one burst.
- No cap, so the whole break counts. Rejected: with a lifespan of about a week, a player who skips a week comes back to a dead bloodline.
- Leave each world alone while its player is away and fast-forward it when they log in. Rejected: the player sees the same result, but it needs a loading screen and a "player arrived" signal between the services. Running live needs neither.

**Why this one:** A player can close the game and come back to a world that really lived on, and a long break never kills a bloodline or causes a burst. Age is stored as a counter, so it needs no shift.

**Known limits:** A click still waits for the next tick. The web app may show the expected result of a predictable click, such as giving love, straight away and replace it with the real one when the engine has handled it. Pages for clicks with a random result, such as sending an expedition, wait for the engine.

## 2026-12-12: Starting values for the world's pace (Julian)

**Decided:** These are the first values the engine writes into `config`. They are starting points to tune, not final balance.

| Setting | Value |
|---|---|
| World speed | 1 (real time). 300 for a demo, where a week-long life passes in about 35 minutes |
| Cap on time away | 2 days |
| Lifespan | 7 days: childhood 1 day, adulthood 5 days, elder stage 1 day |
| Breeding | At most 3 times in a life, with 12 hours' rest between |
| Children per breeding | Up to 3, each with a 50% chance |
| Starting Meadow capacity | 8: the four founders and room for four more |

**Problem:** The engine has to create `config` with a value for every number before a world can be played (#36), and the spec deliberately leaves them out.

**Options considered:**
- Wait to agree every number in `config` first. Rejected: most of them can only be judged by playing or simulating, which needs a working engine.

**Why this one:** The lifespan follows the team's plan of about a week, with a short childhood, a long adulthood and a short elder stage. Three breedings with 12 hours' rest fit easily into a 5-day adulthood. The breeding numbers match the ones Leo's tests use, and Leo's gene ranges and breeding odds stay as his code has them.

**Known limits:** Numbers not in this table, such as love, friends, deity point prices and the founders' stats, are picked by whoever builds #36 and listed in that pull request. All of them are meant to be tuned in the sandbox (#70). Leo hasn't confirmed these values yet. #36 says he and Julian were to agree them, so his review of this pull request is that check.
