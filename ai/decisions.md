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

## 2026-12-12: The simple expedition model (Julian)

**Decided:** In the simple version a blob runs its trip on its own. The player picks the blob and the biome and nothing else. At each checkpoint one roll decides whether the blob dies, grows, breaks through or finds a wild mate. The odds come from one measure of how ready the blob is, which is its stats set against the checkpoint's recommended levels, shifted by rank, luck, love and fatigue. A blob that lives takes damage, rests, and then carries on unless the next stretch would bring its fatigue to its Stamina limit. The first checkpoint of a biome tests base stats only, and deeper ones add hazards. When a trip ends the blob is at home at once. The rules are in `docs/game-spec.md` section 12, and the stored fields and config keys are in `docs/data-contract.md`. Every number is in `config.expeditions`, and so is the shape of every curve. The rule functions are pure and split between `expeditions/rules.py`, `expeditions/rewards.py` and `expeditions/curves.py`. Their names are listed at the end of this entry.

**Problem:** The spec said which way each of ten things pushes a checkpoint's result, but not how they combine, how far a blob goes, or what each checkpoint tests. The contract's expedition parts were provisional. No expedition code could be built, and two people needed to build the rule functions and the engine wiring at the same time.

**Options considered:**
- A target checkpoint in `send_expedition`, chosen by the player. Rejected: the full version will let the player choose at each checkpoint, so a target would be a third way of doing the same thing, and a payload field to remove later.
- A separate roll for each rule, such as one for the fight and one for the hazard. Rejected: harder to tune, and harder to explain to the player. One roll with a table of four chances can be shown and tested as it is.
- Fixed formulas in the code, with only their numbers in config. Rejected: the tuning sandbox needs to try a different shape of curve, not only a different number, and it should tune the real engine.
- A blob that also turns back when the next checkpoint looks too dangerous. Not taken for now: the spec gives a blob one reason to turn back, exhaustion. The choice sits in one function, `carry_on`, so this can be added without touching the rest.
- A way home that takes time. Not taken for now: it needs a way to say that a running trip is heading home, and nothing can happen on it in this version.

**Why this one:** It is the least that makes all ten rules true. Readiness is one number, so every rule is a visible push on it or on the four chances. Health and fatigue are the two things the player watches, and each has one job: health is what damage comes off, and fatigue decides how deep a blob can go. Because `carry_on` is its own function, the full version can replace it with the player's choice.

**Known limits:**
- The numbers below are starting points to tune in the sandbox. Leo has not agreed them, and they are not the config defaults until he has.
- They assume a founder has about 10 in each base stat and hidden stats from 0 to 10, as the engine's tests do. If `config.blobs` settles on another scale, the recommended levels, `damage`, `fatigue`, `start_value` and the weights change with it.
- Only tiredness turns a blob back, so a blob with plenty of Stamina walks into a checkpoint it is too weak for. Whether tuning alone keeps that fair is the first thing to check in the sandbox.
- Health does not grow on expeditions, because no checkpoint tests it. Not discussed with the team.
- The order of hazards in the Whispering Woods, Physical damage resistance at checkpoint 2 and Evasion at checkpoint 3, is a first choice. It is one line of config.
- The Sunscorch Desert has the same shape of config and placeholder values only.
- How a wild blob is made is not settled. Until it is, the wild mate curve starts at 0, so no trip ends in a wild mate.
- The love bonus to luck is the `luck` of the blob's level in `config.love.level_effects`.

**Suggested starting values for `config.expeditions`.** A curve is written the way it is stored.

Biomes:

| Key | Whispering Woods | Sunscorch Desert (placeholder) |
|---|---|---|
| `fatigue_rate` | 1.0 | 1.5 |
| Checkpoint 1 `recommended` | strength 10, speed 10 | strength 18 |
| Checkpoint 1 `damage`, `travel_seconds`, `fatigue` | 3, 10800, 3 | 5, 14400, 3 |
| Checkpoint 2 `recommended` | strength 13, speed 13, physical_resistance 5 | strength 24, heat_resistance 8 |
| Checkpoint 2 `damage`, `travel_seconds`, `fatigue` | 4, 14400, 4 | 7, 21600, 4 |
| Checkpoint 3 `recommended` | strength 18, speed 18, physical_resistance 9, evasion 6 | strength 32, heat_resistance 14, poison_resistance 10 |
| Checkpoint 3 `damage`, `travel_seconds`, `fatigue` | 5, 21600, 6 | 9, 28800, 6 |

Everything else:

| Key | Starting value | What it gives |
|---|---|---|
| `rest_seconds` | 7200 | Two game hours at each checkpoint |
| `readiness.ratio_cap` | 2.0 | A stat counts for at most twice its recommended level |
| `readiness.hazard_weight` | 0.5 | A hazard counts half as much as a base stat |
| `odds.death_curve` | `{"shape": "logistic", "y0": 0.6, "y1": 0.01, "midpoint": 0.6, "steepness": 10}` | About 2% for a blob that exactly meets the checkpoint, 8% at four fifths of it, 30% at three fifths |
| `odds.rank_death_curve` | `{"shape": "linear", "x0": 0, "y0": 1.0, "x1": 6, "y1": 0.4}` | A Grandmaster dies 40% as often as a Rookie |
| `odds.rank_relief_curve` | `{"shape": "linear", "x0": 0, "y0": 0.0, "x1": 6, "y1": 0.5}` | A Grandmaster makes up for half of a shortfall |
| `odds.wild_mate_curve` | `{"shape": "linear", "x0": 0, "y0": 0.0, "x1": 1, "y1": 0.0}` | Never, until wild blobs are specified. Then try `{"shape": "logistic", "y0": 0.01, "y1": 0.08, "midpoint": 1.5, "steepness": 6}`: 1% for most blobs, up to 8% far above the checkpoint |
| `odds.luck_weight` | 0.02 | The luckiest blob has a fifth less chance of dying and a fifth more of the two rare results |
| `fatigue.hurt_curve` | `{"shape": "linear", "x0": 0.7, "y0": 0.0, "x1": 1.0, "y1": 0.4}` | Fatigue starts to hurt at 70% of the limit, Julian's idea. At the limit a blob is 40% worse |
| `fatigue.rest_recovery_per_second` | 0.000014 | A tenth of the limit over one rest |
| `fatigue.home_recovery_per_second` | 0.00005 | From the limit to fresh in under six game hours |
| `damage.curve` | `{"shape": "logistic", "y0": 1.8, "y1": 0.2, "midpoint": 1.0, "steepness": 5}` | The checkpoint's `damage` for a blob that exactly meets it, nearly twice that far below, a fifth far above |
| `damage.spread` | 0.25 | A quarter more or less |
| `damage.evasion_curve` | `{"shape": "linear", "x0": 0.0, "y0": 0.0, "x1": 2.0, "y1": 0.6}` | A 30% chance to avoid the hit at the recommended Evasion |
| `healing.per_second` | 0.0000023 | From nothing to full health in about five game days, so a hurt blob rarely arrives fresh (rule 7) |
| `healing.regen_bonus` | 0.1 | Regen of 5 heals half as fast again |
| `travel.speed_curve` | `{"shape": "exponential", "y0": 1.3, "y1": 0.5, "rate": 0.05}` | About the listed time at Speed 10, two thirds of it at Speed 30, never less than half |
| `travel.spread` | 0.15 | |
| `growth.curve` | `{"shape": "logistic", "y0": 0.08, "y1": 0.005, "midpoint": 1.0, "steepness": 6}` | About 4% of the recommended level for a stat that exactly meets it, 7% for one at three fifths, under 1% for one at one and a half times |
| `growth.spread` | 0.3 | |
| `growth.child_factor` | 1.5 | |
| `breakthrough.curve` | `{"shape": "logistic", "y0": 0.12, "y1": 0.01, "midpoint": 1.3, "steepness": 8}` | About 11% for a Rookie that exactly meets the checkpoint, before Talent. 1% far above it |
| `breakthrough.rank_curve` | `{"shape": "exponential", "y0": 1.0, "y1": 0.1, "rate": 0.5}` | Under a third as likely for a Hardened blob as for a Rookie |
| `breakthrough.talent_weight` | 0.1 | Talent of 5 makes a breakthrough half as likely again |
| `breakthrough.jump_factor` | 4 | |
| `evolved.gain_chance` | 0.5 | |
| `evolved.start_value` | 3 | |
| `evolved.regen_health_share` | 0.3 | Julian's idea: down to about 30% of its Health |
| `evolved.regen_gain_chance` | 1.0 | Coming that close to death always gives Regen |
| `stamina.per_checkpoint` | 0.4 | 1.2 for a full trip |
| `stamina.exhausted_factor` | 0.25 | |

With these values a founder with Stamina 10 reaches checkpoint 2 of the Whispering Woods and turns back there: 3 fatigue on the first stretch, 1 recovered at rest, 4 on the second, 1 recovered, and the third stretch would add 6 and take it past 10. A blob needs Stamina of about 11 to try checkpoint 3. At checkpoint 2 a founder (about 10 in each base stat, no evolved stats) is about 0.6 ready and has roughly a 28% chance of dying, so the Woods are meant to be grown into across generations.

**The rule functions.** Every one is pure: blobs shaped as `blobs` stores them, the checkpoint from config, the config and a seeded `random.Random` in, plain values out. A function that takes `rng` makes the same number of draws whatever the blob. Durations are game seconds.

`expeditions/curves.py`: `evaluate(curve, x)` reads `curve["shape"]` and returns the value at `x`.

`expeditions/rules.py` (#55):

| Function | Returns | Spec rule |
|---|---|---|
| `checkpoint_at(biome, number, config)` | the checkpoint definition for checkpoint `number` (1 to 3) | Section 12, checkpoints |
| `readiness(blob, checkpoint, config)` | number. 1.0 means the blob exactly meets the recommended stats | 1, 2, 6, 8 |
| `tiredness(blob, config)` | number from 0 to 1. 0 until fatigue starts to hurt | 5 |
| `luck_push(blob, config)` | number. The blob's luck plus what its love level adds, times `luck_weight` | 4 |
| `checkpoint_odds(blob, checkpoint, room, config)` | dict with the four Checkpoint result values as keys and their chances as values. The chances add up to 1 | 1 to 6 |
| `roll_result(odds, rng)` | one Checkpoint result. One draw | 10 |
| `checkpoint_damage(blob, checkpoint, config, rng)` | number, 0 or more. Two draws | 6, 7 |
| `face_checkpoint(blob, checkpoint, room, config, rng)` | `{"result": ..., "damage": ...}`. Three draws | 1 to 7, 10 |
| `stretch_fatigue(biome, number, config)` | number. The fatigue the stretch to checkpoint `number` adds | 5 |
| `travel_seconds(blob, checkpoint, config, rng)` | number of game seconds. One draw | Section 4, Speed |
| `heal(blob, seconds, config)` | the blob's new `health_now` | 7 |
| `recover(blob, seconds, config)` | the blob's new `fatigue` | 5, and sections 5 and 6 |
| `carry_on(blob, expedition, config)` | `True` to set off for the next checkpoint, `False` to turn back | 5 |

`carry_on` is the one place that decides whether a blob goes on. The full version replaces this call with the player's choice. `rules.checkpoint_odds` calls `rewards.breakthrough_chance`, the only call between the two files.

`expeditions/rewards.py` (#56):

| Function | Returns | Spec rule |
|---|---|---|
| `breakthrough_chance(blob, ready, config)` | number from 0 to 1. The chance of a breakthrough for a blob that lives, before luck and fatigue | 2, 6, and section 10 |
| `stat_growth(blob, checkpoint, config, rng, breakthrough=False)` | dict of stat key to amount gained | 1, 2, 8, 9 |
| `next_rank(rank)` | the rank one above, or the same rank for a Grandmaster | Section 10 |
| `new_evolved_stats(blob, checkpoint, damage, config, rng)` | dict of evolved stat key to the value it starts at. Empty for most checkpoints | 6, and section 4 for Regen |
| `checkpoint_gains(blob, checkpoint, outcome, config, rng)` | `{"gains": {...}, "rank": ...}` | 1, 2, 6, 8, 9 |
| `stamina_growth(blob, checkpoints_cleared, outcome, config)` | number | 5 |

**Ground rules for the engine wiring.**

- Rules read `stats_now`, with `stats_now.stamina` as the fatigue limit. Gains are added to `base` or `evolved` (the full-grown values), and the engine then brings `stats_now` up to date for the blob's age.
- A function that rolls makes one draw per stat a checkpoint lists, whether the blob has that stat or not, so the draw count depends on the checkpoint and never on the blob. The rolls at a checkpoint use the generator of the world step in which the blob arrives.
- While travelling, each step adds `stretch_fatigue * step game seconds / stretch game seconds`, never past the limit. Healing and recovery are worked out per step from the step's game seconds.
- `room` is the Meadow's capacity minus its living blobs, counting those away. A wild mate needs `room` of at least 1; with none, its share goes to `grew`.
- A blob that dies has `location` and `expedition_id` set to null. A trip that ends adds one `expedition_returned` event, and a death also adds a `died` event.
- The engine may only insert `config`. It reads the stored config laid over its own defaults, so a database stored before these keys existed still gets them.

**How the rules work out, in `rules.py`.**

**`readiness`.** For each stat in `checkpoint["recommended"]`, the ratio is the blob's `stats_now` value over the recommended level, and never more than `readiness.ratio_cap`. A missing evolved stat gives a ratio of 0. Readiness is the weighted average of the ratios: a base stat has weight 1 and a hazard has weight `readiness.hazard_weight`.

**`tiredness`.** `evaluate(fatigue.hurt_curve, blob["fatigue"] / blob["stats_now"]["stamina"])`, kept between 0 and 1.

**`luck_push`.** `odds.luck_weight * (hidden.luck + love bonus)`. The love bonus is `config.love.level_effects[love_level].luck`.

**`checkpoint_odds`.** In this order:

1. `ready = readiness(...)`.
2. Rank softens a shortfall (rule 3). If `ready < 1`: `ready += relief * (1 - ready)`, where `relief = evaluate(odds.rank_relief_curve, rank position)`.
3. Fatigue (rule 5). `effective = ready * (1 - tiredness)`.
4. Dying (rules 1, 2, 3, 4). `died = evaluate(odds.death_curve, effective) * evaluate(odds.rank_death_curve, rank position) * (1 - luck_push)`, kept between 0 and 1.
5. The rest is shared among the blobs that live, `alive = 1 - died`:
   - `breakthrough = alive * rewards.breakthrough_chance(blob, ready, config) * (1 - tiredness) * (1 + luck_push)`.
   - `wild_mate = alive * evaluate(odds.wild_mate_curve, ready) * (1 - tiredness) * (1 + luck_push)`, and 0 when `room <= 0`.
   - If the two together come to more than `alive`, both are scaled down to fit.
   - `grew` is what is left.

Steps 4 and 5 use different measures on purpose. Dying uses `effective`, so a tired blob dies more easily. Breakthrough and wild mate use `ready` from step 2, because a tired blob must not look like a blob that is being stretched.

**`roll_result`.** One `rng.random()`, checked against the chances in the fixed order `died`, `breakthrough`, `wild_mate`, `grew`.

**`checkpoint_damage`.** `checkpoint["damage"] * evaluate(damage.curve, effective)`, moved up or down by chance within `damage.spread`. `effective` is the same measure as in step 3 above. If the checkpoint recommends Evasion and the blob has it, the blob avoids all of it with the chance `evaluate(damage.evasion_curve, evasion / recommended evasion)`. Both draws are always made, in the order evasion, then spread.

**`face_checkpoint`.** The one function the wiring calls on arrival. It makes the roll first and the damage draws second, always all three. If the roll says `died`, the damage is the blob's whole `health_now`. If the roll spares the blob and the damage is `health_now` or more, the result becomes `died` (rule 7). Otherwise the result is the roll's.

**`stretch_fatigue`.** `checkpoint["fatigue"] * biomes[biome]["fatigue_rate"]`. The wiring adds it bit by bit over the stretch, using `stretch_started_at` and `next_change_at`, and never lets `fatigue` pass `stats_now.stamina`.

**`travel_seconds`.** `checkpoint["travel_seconds"] * evaluate(travel.speed_curve, stats_now.speed)`, moved up or down by chance within `travel.spread`.

**`heal`.** Adds `seconds * healing.per_second * stats_now.health * (1 + healing.regen_bonus * regen)`, with `regen` 0 for a blob without it. Never more than `stats_now.health`. The same function serves at home and away.

**`recover`.** Takes away `seconds * rate * stats_now.stamina`, where the rate is `fatigue.home_recovery_per_second` when `location` is `home`, `fatigue.rest_recovery_per_second` when it is `resting`, and 0 when it is `travelling`. Never below 0.

**`carry_on`.** Called when a rest ends, and only when `expedition["checkpoint"]` is below 3. Called also after checkpoint 3 only to say no: there is no rest after the last checkpoint, and the blob comes home at once. Returns `False` (turn back) when `blob["fatigue"] + stretch_fatigue(expedition["biome"], expedition["checkpoint"] + 1, config)` is `stats_now.stamina` or more. This is the one place that decides whether a blob goes on. The full version replaces this call with the player's choice and changes nothing else in the trip.

**How the rewards work out, in `rewards.py`.**

**`breakthrough_chance`.** `evaluate(breakthrough.curve, ready) * evaluate(breakthrough.rank_curve, rank position) * (1 + breakthrough.talent_weight * hidden.talent)`, kept between 0 and 1. Always 0 for a Grandmaster, and that share of the odds goes to `grew`. `ready` is passed in as a number, so this file needs nothing from `rules.py`.

**`stat_growth`.** For each stat in `checkpoint["recommended"]` that the blob has: `recommended level * evaluate(growth.curve, stat / recommended level)`, moved up or down by chance within `growth.spread`. Times `growth.child_factor` when `life_stage` is `child`. Times `breakthrough.jump_factor` when `breakthrough` is true. One draw per stat in `recommended`, in the order of `BASE_STATS` then `EVOLVED_STATS` in `genes/table.py`, made even for a stat the blob lacks.

**`new_evolved_stats`.** `blob` is the blob as it arrived, before the damage. For each hazard in `checkpoint["recommended"]` that the blob lacks: gained with the chance `evolved.gain_chance`. For Regen, if the blob lacks it: gained with the chance `evolved.regen_gain_chance` when `damage > 0` and `(health_now - damage) / stats_now.health` is `evolved.regen_health_share` or less. Each gained stat starts at `evolved.start_value`. One draw per evolved stat in `EVOLVED_STATS`, always all five, so the count never depends on the checkpoint.

**`checkpoint_gains`.** The one function the wiring calls after `face_checkpoint`. `outcome` is the dict `face_checkpoint` returned.

| Result | `gains` | `rank` |
|---|---|---|
| `died` | empty | unchanged |
| `grew` | `stat_growth`, plus any `new_evolved_stats` | unchanged |
| `breakthrough` | `stat_growth` with `breakthrough=True`, plus any `new_evolved_stats` | `next_rank` |
| `wild_mate` | any `new_evolved_stats` only | unchanged |

It makes every draw of `stat_growth` and `new_evolved_stats` whatever the result. The `gains` dict is what goes into the expedition's `log` entry.

**`stamina_growth`.** Called once when a trip ends with the blob alive. `stamina.per_checkpoint * checkpoints_cleared`, times `stamina.exhausted_factor` when `outcome` is `turned_back`. A `wild_mate` trip counts in full, and the checkpoint where the mate was met counts as cleared. The result is added to `base.stamina` and stored in `expeditions.stamina_gain`. Here `outcome` is the trip's Outcome, a string.

## 2026-12-12: How genes and stats are inherited (Leo)

**Decided:** `inherit` in `evolution-engine/genes/inheritance.py` works out a child's look genes and stats. Each gene and each stat is decided on its own, by blend, throwback or big mutation, as `docs/game-spec.md` section 9 says. Built in pull request #28.

- `genes/table.py` holds one table with a row for each look gene, giving its kind: number, whole number, wheel or word. Each kind is inherited by one function. `inherit` loops over the table and never names a gene, so adding or removing a gene is one row.
- `hue` is a wheel gene. A blend lands halfway round the shorter side of the colour wheel, so 350 and 10 give about 0, not 180.
- `pattern` and `sheen` are plain numbers, blended like a stat.
- A Talent throwback is an exact copy of an ancestor's Talent. The bonus for the parents' ranks is added only on a blend and on a big mutation.
- A big mutation with no room is decided the usual way instead, and its key is not listed in `mutations`. This happens when a gene or hidden stat is already at the top of its range, or when the parents already hold every value of a word gene, such as both shapes.
- An evolved stat that only one parent has passes on by a chance kept in the breeding settings. When both parents have it, the child always has it.

**Problem:** Section 9 names the three ways but leaves details open. The data contract did not say what kind of value `pattern` and `sheen` hold. The spec says Talent is higher with higher-ranked parents and also that a throwback is a copy, and it does not say which wins on a Talent throwback. It calls a big mutation a large jump upward, and does not say what happens when there is nowhere higher to go.

**Options considered:**
- Add the Talent rank bonus on a throwback too. Built first, and listed as an assumption in #28. Rejected after Carina's review: section 9 says a throwback is a copy of an ancestor's value.
- Named variants for `eyes`, `pattern` and `sheen` instead of numbers. The agent offered it in a question. Not taken: no list of variants had been agreed.
- An evolved stat that one parent has is always inherited, or is inherited only when both parents have it. The agent asked, and the question was not answered. Section 9 says only that "a child can inherit an evolved stat only from a parent that has it", which does not settle it. Leo set the chance rule for #28.

**Why this one:** With one table, a gene can be added or removed without rewriting the functions. That matters while the question of removing `pattern` and `sheen` is open. Blending round the wheel follows the spec's rule that colours shift hue and never mix into brown. Because a mutation with no room is not listed, `mutations` holds only values that really went beyond both parents, which is what a blob's bio marks.

**Known limits:** The data contract still does not give the kind of `pattern` and `sheen` (#60). With no range in `config` they are only kept at zero or above. A big mutation's jump has a fixed size from `config`, not a random one.

## 2026-12-12: Breeding in a frozen world (Leo)

**Decided:** At a world speed of 0 or less, `can_breed` treats a blob that has bred before as still resting, however long ago it bred. A blob that never bred, and a Matchmake, are decided as at any other speed. Built in pull request #99 for issue #85.

**Problem:** `can_breed` divides the rest between breedings, which is game time, by `config.time.speed`. A speed of 0 raised `ZeroDivisionError`, and a negative speed made every resting blob count as rested. `engine/clock.py` already treats a speed of 0 or less as a frozen world. The spec and the data contract do not say what a speed of 0 means.

**Options considered:**
- Refuse all breeding at a speed of 0 or less. Rejected: the rest is the only part of `can_breed` that depends on the speed. A blob that never bred has no rest to wait out, and the spec says a Matchmake skips the rest.

**Why this one:** No game time passes in a frozen world, so a rest never ends. That agrees with `engine/clock.py`. Nothing changes at any speed above 0.

**Known limits:** A speed of 0 or less is not in the spec or the data contract. It is listed as an assumption in #99. A pair that never bred can still breed in a frozen world if something pairs them. `can_breed` had no caller outside the tests when this was written. `config` is not checked for a speed of 0 or less.

## 2026-12-12: Ageing and death of old age: what #43 builds and leaves out (Leo)

**Decided:** Five rules for `evolution-engine/engine/ageing.py`, settled while building #43.

- **Love does not lengthen a life yet.** Every blob lives for the three stage lengths in `config.life`. The length of a life is in one function, `lifespan_seconds`, which takes the blob, so love can be added there later (#104).
- **The `first_old_age_death` achievement is not awarded yet.** It is its own issue (#105).
- **A death adds one `friendship_ended` event for each friend,** with the dead blob and the friend in `blob_ids`, next to the `died` event. Two friends that die in the same step add one event, not two.
- **Health and fatigue keep their share as a blob ages.** When age changes `stats_now.health` or `stats_now.stamina`, `health_now` and `fatigue` keep their share of it. A blob at full health stays at full health as it grows, and a blob at half stays at half. The old limit is worked out from the blob's age before the step, not read from the stored `stats_now`.
- **The death writes happen in this order:** read the blob's friends, pull its id from the other blobs' `friends`, mark the blob dead and clear its own list, then add the `friendship_ended` events and the `died` event.

**Problem:** Issue #43 left three things open. The spec says love makes a blob live longer, and `config.love.level_effects` has the numbers, but #44 lists that as a question still to settle. The data contract has a `first_old_age_death` achievement, but the engine has no achievement code. The issue says a death ends friendships but names only `grew_up`, `died` and `world_ended` as events. Two more came up while building. A child's Health rises from 0.3 to 1.0 of its full value in the one-day childhood, a factor of 3.33, and the default heal rate is about 20% of Health per game day, so a child born at full health would reach adulthood at about 30% of its Health. And the engine can stop between any two writes of a death, while the data contract says `friends` holds only living blobs.

**Options considered:**
- Read the love level in `lifespan_seconds` now. Rejected: how much love helps is an open question in #44, and until #44 is built every blob is a Stranger.
- Award `first_old_age_death` in #43. Rejected: it would mean writing the first achievement code inside an ageing change. Achievements and deity points are roadmap 0.4.
- No `friendship_ended` event on a death, only the `died` event. This was my first answer. Rejected: the contract has the event for a friendship that ends, and the news should show each friendship that was lost.
- Leave the friends lists to #45. Rejected: until #45 is built a dead blob would stay in a friend's list, which the contract forbids.
- Only cap `health_now` at `stats_now.health` and `fatigue` at `stats_now.stamina`. This was the first version built. Rejected: it keeps an elder inside the contract's ranges but leaves every growing child looking badly hurt.
- Take the old limit from the stored `stats_now`. Rejected: a stat gained on a trip since `stats_now` was last written would also raise `health_now`, which is a free heal.
- Add the events before the state is written. Rejected: a crash would add the same event twice on the next step.
- Mark the blob dead first, then pull its id from the others. This was the order first built. Rejected after `leo-checker` found that a crash between the two writes leaves a dead blob in its friends' lists for good, because later steps only read living blobs.

**Why this one:** #43 stays one piece of work: ageing, stages, death and the world ending. What it leaves out has its own issue, and `lifespan_seconds` is the one place to change when love is added. Age changes how much health and stamina a blob has, not how hurt or how tired it is. For the death, a crash after the pull leaves the blob alive with its own list intact, so the next step does the death again and repairs it. A crash after the blob is marked dead can lose an event but never add one twice, which is the crash-safety rule `engine/clock.py` states.

**Known limits:** The share rule and the `friendship_ended` event on a death are not in the spec, the data contract or the text of #43. Both are listed as assumptions in the pull request for #43. A crash can still lose a `friendship_ended` or `died` event. Which stage the extra life from love lengthens is not settled (#104). Healing and fatigue recovery at home are not built (#106). A blob that dies of old age on a trip gets `location` and `expedition_id` set to null, but its `expeditions` document is left running, because no trip code exists yet (#58).

## 2026-12-12: Pattern and sheen stay, and "element" keeps its name (Leo)

**Decided:** `pattern` and `sheen` stay as look genes. The data contract now says they are plain numbers. Their range stays in `config.blobs.gene_ranges`, where both are 0 to 10. Nothing draws them yet: the agreed design does not use them, and they are kept so later designs can. The `element` gene keeps its name. The spec and the contract now say it is purely cosmetic and has no effect on stats, expeditions or anything else in play. Written in the docs-only pull request for issue #60.

**Problem:** The contract listed `pattern` and `sheen` with no kind, and the 2026-12-11 look-genes entry left open whether to remove them. Julian pointed out in #60 that "element" was also the name of a gameplay mechanic and an "Elemental affinity" stat that were cut from the first spec, so a reader or an agent could think the gene does something in play.

**Options considered:**
- Remove `pattern` and `sheen`. Not taken: later designs may draw them.
- Write the range 0 to 10 in the contract, as #60's definition of done asks ("a type and a range or enum"). Rejected: the 2026-12-11 look-genes decision keeps every gene range in `config`, and the contract gives no range for any other gene.
- Rename `element`, for example to `accessory` or `topper`. Rejected: the web app's `web-app/static/blob.js` already reads `genes.element` and falls back to `classic` when it is missing, so after a rename every blob would be drawn plain with no error until the web app changed too. The engine's gene table and tests also use the name.

**Why this one:** It matches what the code already does (`genes/table.py` has both as plain numbers and the default config has both at 0 to 10), so no code changes. One sentence removes the confusion about `element` without touching working code in two subsystems.

**Known limits:** `pattern` and `sheen` are stored and inherited but nothing shows them to the player. The "Known limits" of the 2026-12-12 inheritance entry say they have no range in `config`. That is out of date: both now have one.

## 2026-12-12: Making friends at home: what #45 builds and leaves out (Leo)

**Decided:** Six rules for `evolution-engine/engine/friends.py`, settled with Leo while building #45.

- **The rate is per pair.** Every pair of living blobs at home that are not friends yet gets one roll per step. The chance is `config.friends.befriend_chance_per_hour` for one game hour, compounded for a shorter or longer step: `1 - (1 - rate) ^ (hours in the step)`. A rate outside 0 to 1 is held inside it.
- **Every life stage makes friends.** Children, adults and elders at home all can. A blob that is away makes no new friends, and going on a trip ends none.
- **Only a death ends a friendship, and there is no limit on friends.** Spec section 13 leaves both open.
- **The step runs at order 30,** after ageing (10) and the planned love step (20), before the planned pairing step (40). It rolls with the step's own seeded generator, in the order of the blobs' ids.
- **A new friendship is written state first, news last:** the first blob's list, the second blob's list, then one `befriended` event with the lower id first.
- **A friendship only one blob lists is completed without news.** Before rolling, the step adds the missing side for any two living blobs of the world, and adds no event.

The friendship part of a death moved out of `ageing.py` into two functions in `friends.py`, `leave_friends` and `add_friendships_ended`, so that expedition deaths (#58) can call them. The order of the death writes in the ageing entry above is unchanged: read the friends, pull the id from the others, mark the blob dead, then the events.

**Problem:** Issue #45 asks for friendships that "form at the `config.friends` rate" and names nothing more. The spec says only that blobs at home make friends over time. That leaves open what the rate applies to, which blobs can befriend, how a step shorter than a game hour is handled, and what happens when the engine stops between the two list writes. The death code from #43 sat in `ageing.py`, where #58 could not reuse it.

**Options considered:**
- One roll per blob per hour, to befriend one random other blob. Rejected: per pair is the plainest reading of the config key, and per blob only slows down the filling-up described under known limits.
- Adults only. Rejected: the spec says "blobs at home" and nothing more.
- Leave the death code in `ageing.py`. Rejected: #58 would have to copy it or move it later.
- One function in `friends.py` that does the whole death. Rejected: marking a blob dead belongs to whatever killed it, and its write has to sit between the pull and the events.
- The repair completes a one-sided friendship and adds the `befriended` event the crash prevented. This was the first plan. Rejected after Leo pointed out that a half-done death looks the same: if the death's own write fails without stopping the engine, `_run_steps` in `engine/clock.py` skips the rest of the ageing step and runs the friends step in the same step, which would add a second `befriended` event for an old friendship.
- The repair removes a one-sided entry instead. Rejected: after a half-done death the blob's own list would be emptied, and its death would then add no `friendship_ended` event.

**Why this one:** A silent repair is right in both cases it cannot tell apart. After a half-done death the friendship is put back, which is the true state while the blob still lives, and the next step's death ends it once. After a half-made friendship both lists end up right and only the event is lost, which is the crash-safety rule `engine/clock.py` states: an event can be lost but never added twice. Rolling in id order with the step's generator means a world's seed and step always give the same friendships.

**Known limits:**
- At 0.05 per pair per game hour, a pair has a 91% chance of being friends after 48 game hours and 97.5% after 72. A full Meadow of 8 has 28 pairs, so about 26 of them are friends after two game days, and a life is 7 days. The pairing bonus for friends then no longer tells pairs apart. The fix is tuning the rate or settling the limit on friends (spec section 13). Neither is part of #45.
- The per-pair rate, the compounding, the id order in `befriended` and the silent repair are not in the spec, the data contract or the text of #45. They are listed as assumptions in the pull request for #45.
- A crash can lose a `befriended` event, either after both list writes or between them. Such a friendship still gets a `friendship_ended` event when one of the two dies.
- The repair cannot tell a half-made friendship from a half-done death. After a death whose write failed, the friends step puts the friendship back in the same step without an event, and the next step's death removes it again. In that step the blob is still alive, so it can also make a new friend, which the death ends one step later.
- If the engine stops between the two list writes and the blob that holds the entry dies before the repair runs, a `friendship_ended` event exists for a friendship that never had a `befriended` event.
- #45 only stores friendships. The pairing bonus in `config.friends.pairing_bonus` is applied by #46.

## 2026-12-12: Health and fatigue as age changes Health and Stamina (Julian)

**Decided:** When age raises a blob's Health, `health_now` rises by the same amount. When age lowers Health, `health_now` is only cut down to the new limit if it is above it. Fatigue is tiredness, so it works the other way round: when age raises Stamina, `fatigue` stays where it is, and when age lowers Stamina, `fatigue` is only cut down to the new limit. A blob at 100 of 100 that ages to a Health of 80 is at 80 of 80. A blob at 80 of 100 that ages to 80 stays at 80 of 80. The rule is in `docs/game-spec.md` section 7 and the `health_now` and `fatigue` notes of `docs/data-contract.md`.

**Problem:** The ageing entry above (#43) keeps each one's share: a blob at half health stays at half as its Health rises and falls. That means an elder at full health stays at full while its Health falls, but a hurt elder also gets less hurt, and a blob at 80 of 100 drops to 64 of 80 just by ageing.

**Options considered:**
- Keep the share rule from #43. Rejected: ageing should change how much Health a blob has, not how hurt it is, and the share rule moves a hurt blob's health on its own.
- Only cap, on the way up as well. Rejected, for the reason the #43 entry gives: a child's Health more than triples in its first day, so every child would grow up looking badly hurt.

**Why this one:** Growing up never hurts or tires a blob, and growing old never heals one. A child at full health stays at full, and a hurt child stays hurt by the same number of points.

An earlier draft of this entry had fatigue rise with Stamina like health does. Leo caught in review that a rested child would then reach adulthood about 70% tired, because fatigue counts tiredness, not what is left.

**Known limits:** `evolution-engine/engine/ageing.py` still uses the share rule from #43, so the code and the spec disagree until it changes. That change belongs to the owner of #43.

## 2026-12-12: Friendships grow through five tiers (Julian)

**Decided:** Every pair of blobs has a friendship in one of five tiers: Strangers, Acquaintances, Friends, Close friends, Best friends. Now and then two blobs at home spend time together, and that pair's strength grows. Only one side needs to seek the other out. How often is a rate in `config.friends`: it can stay the per-pair chance #45 already uses (0.05 per game hour), with each success growing strength instead of making a friend outright, and is tuned later. It fades slowly while one of them is away. A pair never drops below a tier it has reached, so a tier, once reached, is kept. A friendship ends only when one of the two dies. The closer the tier, the likelier the pair is to breed. The bio shows each pair's tier as their relationship. Reaching a tier is news. `blobs.friends` now holds an entry per pair with its `strength` and `tier`, and there is a new `friendship_grew` event.

**Problem:** #45 made a friendship yes or no. At its default rate about 26 of the 28 pairs in a full Meadow are friends after two game days, so the friends bonus to pairing no longer tells pairs apart (see the #45 entry above).

**Options considered:**
- Tune the rate of #45 down. Rejected on its own: friends still fill up, only later, and a friendship that is yes or no cannot show how close two blobs are.
- Strength that can fall back to nothing. Rejected: a week on an expedition would wipe out a lifelong friendship.
- A family package as well: family labels instead of tiers for relatives, relatives not friends, relatives cannot pair, one mate each. Not taken for now: it changes breeding, it can leave a small world with no allowed pairs, and family labels without a rule against relatives pairing would be odd. The whole package is in `docs/ideas/relationships.md` for the team to decide, together with "childhood friends".

**Why this one:** Strong friendships stay rare and matter for pairing, and the five names mirror the love levels players already know.

**Known limits:** How fast strength grows and fades, where each tier starts, and how much each tier helps pairing are tuning, not settled here. The shape of a `friends` entry (`blob_id`, `strength`, `tier`), storing only pairs that have spent time together, and using `befriended` for the first tier are choices made while writing this, for the team to check in review. `evolution-engine/engine/friends.py` still stores a list of ids, so it changes with this, before pairing (#46) is built on it. Leo rebuilds it. Breeding rules are unchanged.

## 2026-12-12: The cap on time away counts game time (Julian)

**Decided:** The cap on time away is counted in game time, like every other duration in `config`. The engine divides it by `time.speed`. At speed 1 the 2-day cap is 2 real days. At demo speed 300 it is about 10 real minutes. This answers #82.

**Problem:** The cap was counted in real seconds while every other duration was in game seconds. At demo speed a blob's whole life is about 35 real minutes, so a player away for 40 minutes found every blob dead, and the cap only paused the world after 2 real days.

**Options considered:**
- Keep real time and lower the cap by hand in the demo config. Rejected: anyone changing the speed has to remember to change the cap too.
- Real time with a second limit in game time. Rejected: one more value for the same protection.

**Why this one:** The cap protects at every speed with no extra setting.

**Known limits:** A real-life break is measured in game days, so at demo speed a short break pauses the world. `evolution-engine/engine/clock.py` still counts the cap in real seconds. The change belongs to the expeditions work.

## 2026-12-12: No wild mates in the class version (Julian)

**Decided:** Meeting a wild blob on an expedition and bringing it home is not part of the class version. A checkpoint has three results (dies, grows, breakthrough) and a trip ends in three ways (dies, turns back, comes home). The data contract keeps the wild-blob fields and values, unused, so a later version can bring them back. The idea is in `docs/ideas/expeditions.md`.

**Problem:** The spec had wild mates, but how a wild blob is made was never settled, and the code already sets their chance to 0 (see the simple expedition model entry above). The data contract and roadmap still listed them as open for class.

**Options considered:**
- Settle how wild blobs are made and build them. Rejected: there is no time before the code freeze.

**Why this one:** It matches what the engine already does and removes a feature nobody would see.

**Known limits:** A world gets no new blood: every blob descends from the four founders.

## 2026-12-12: Expedition rules confirmed, with a survival target (Julian)

**Decided:**
- The simple expedition model stays as it is. The expedition page should make it clear.
- A badly hurt blob does not turn back. Only fatigue turns a blob round, so blobs can die on a trip.
- A blob can die of old age on an expedition. Its trip ends with outcome `died` and death cause `old_age`.
- Target: about 80% of founders survive their first trip into the Whispering Woods, up from 42% with today's numbers. This is a goal for tuning, not a rule.
- The founders start at random ages early in adulthood, not all at the start of it.

**Problem:** With today's numbers 58% of founders die on their first trip. Every founder starts at the same age, so all four die of old age in the same step, and until pairing (#46) is built every world ends on game day 6. The Dec 12 meeting also called the model confusing.

**Options considered:**
- Simplify the model. Rejected: the page will make it clear, and the model is already built and tested.
- Turn back when badly hurt. Rejected: it would make deaths on a trip too rare.

**Why this one:** Survival is fixed by tuning the numbers toward a target, not by new rules. Staggered ages stop four founders dying together.

**Known limits:** The 80% target comes from damage and odds alone, since a hurt blob never turns back. How many adult years the founders' ages spread over is tuning.

## 2026-12-12: Choices from #43 and #45 that stay (Julian)

**Decided:** Children, adults and elders all make friends. An evolved stat from only one parent passes on by chance, so it spreads more slowly through a bloodline than one both parents have, which is wanted. Love making a blob live longer is still planned, in #104.

**Problem:** These came out of building #43 and #45 and had not been confirmed against what the game should do.

**Why this one:** Each matches the spec, and the slower spread makes an evolved stat worth more.

**Known limits:** #104 waits on love itself (#44).

## 2026-12-12: Love: what #44 builds and leaves out (Leo)

**Decided:** Ten rules for `evolution-engine/engine/love.py`, settled with Leo while building #44.

- **#44 only keeps `love` and `love_level` right.** What each level does for a blob (`config.love.level_effects`) is read by the code it helps: lifespan in #104, pairing in #46, luck on trips in #58.
- **Refill and fade count game hours.** Each step the pool gains `refill_per_hour` and each living blob loses `fade_per_hour`, for the step's game seconds. Both stop while the world is paused. The pool stops at `love_cap` and love stops at 0. A rate below 0 counts as 0.
- **Love fades everywhere.** A blob that is travelling or resting fades like one at home. Dead blobs are left alone.
- **The level follows the love.** A level starts exactly at its number in `level_starts`. Love alone moves a blob between Stranger and Loved, and never makes it Beloved.
- **A Beloved blob's love keeps fading, and its level stays `beloved`.** Only the level is for life.
- **A gift past `most_per_blob` gives what fits.** The pool must hold the whole `amount`, as the data contract says. The blob then takes only what it can still hold, and the pool pays only for that. A gift to a full blob is `done` and writes nothing.
- **A bad `give_love` is rejected and writes nothing.** That covers an amount that is zero, negative, not a number or not finite, and a blob that is dead, unknown or in another world. The handler looks the blob up by its id and the action's world together, and does not rely on the check the queue makes first.
- **A change across two levels is one event,** with the final level as its detail. This holds for a gift and for a long step.
- **The step runs at order 20,** after ageing (10) and before friends (30) and the planned pairing step (40). It takes blobs in the order of their ids and uses no randomness.
- **State first, news last.** The step writes the pool, then each blob's `love` and `love_level` in one update, then that blob's `love_level_changed` event. The handler checks everything, then writes the pool, then the blob, then the event.

**Problem:** Issue #44 names the three jobs and leaves the rest open. It asks whether the level effects are needed now. The spec says love fades over time and does not say whether that holds on a trip or for a Beloved blob. `config.love.most_per_blob` exists, but the data contract lists only two reasons to reject a gift: a short pool and a blob that is not at home. Nothing says what a bad amount or a gift across two levels does.

**Options considered:**
- Helper functions here for lifespan, pairing and luck. Rejected: the numbers are already in config, and each reader is its own issue.
- Take the full amount from the pool and waste what does not fit. Rejected: the player loses love for nothing.
- Reject a gift that does not fit. Rejected: it is a reason to reject that the data contract does not list.
- Love fades only at home. Rejected: the spec names no exception.
- Freeze a Beloved blob's love. Rejected: the spec promises the level for life and says nothing about the number.
- Real hours for refill and fade. Rejected: every other rate in the engine counts game time, and a paused world would keep filling its pool.
- Mark a bad gift `done` and do nothing. Rejected: the player should be told why nothing happened.
- One event per level crossed. Rejected: the contract's detail is the blob's new love level, which is one value.
- Write the blob before the pool. Rejected: a crash between the two would give love for free.

**Why this one:** Each rule is the plainest reading of the spec and the data contract, and adds no stored field and no new reason the contract would have to list. Writing the pool first means a crash can only cost the player, never pay them. Writing the event last is the crash-safety rule `engine/clock.py` states: an event can be lost but never added twice.

**Known limits:**
- A retried `give_love` spends twice. `engine/actions.py` tries an action again if the connection is lost after the handler ran and before the action is marked. `create_world` is safe because its world takes the action's id. A gift has no stored field that could show it was already given, so closing this needs a change to the data contract first.
- If the engine stops between the pool write and the blob write, the player loses that love and the blob does not get it.
- A crash can lose a `love_level_changed` event.
- Love fading on a trip means a long trip lowers a blob's love level, and with it the luck that level adds at later checkpoints (#58). Julian has not confirmed this for expeditions.
- A gift that only just reaches a level can be undone in the same wake-up. The engine handles actions and then runs the step, so a gift of exactly 20 to a Stranger adds a `liked` event and then a `stranger` event with the same time. The web app cannot order the two by `at` alone. Leo has not decided whether to keep this.
- A gift is rejected when the pool is short of `amount`, even if the pool would cover the part that fits. A gift to a full blob is `done` and the player is given no reason.
- `love` and `love_pool` are stored unrounded, so the web app has to format them.
- Every step writes every living blob that holds any love, because its love changes each step.
- Fading on a trip, a Beloved blob's fading number, the gift that is cut to fit, the reasons for a bad gift and the single event are not in the spec, the data contract or the text of #44. They are listed as assumptions in the pull request for #44.

## 2026-12-12: The #43 share rule in the ageing code is replaced (Leo)

**Decided:** `evolution-engine/engine/ageing.py` no longer keeps each blob's share of health and fatigue as it ages. It follows the rule Julian's entry above settled in #114, built in #119:

- **Health.** When age raises `stats_now.health`, `health_now` rises by the same amount. When age lowers it, `health_now` is only cut down to the new limit.
- **Fatigue.** When age raises `stats_now.stamina`, `fatigue` stays where it is. When age lowers it, `fatigue` is only cut down to the new limit.
- **What age adds is still worked out from the age.** It is the blob's stats at its age after the step less its stats at its age before it, not the stored `stats_now`. This part of the #43 entry stays.
- **Health at or above the old limit lands exactly on the new one.** It is not reached by adding the rise.

`keep_share` is removed and `aged_health` takes its place. The line "Health and fatigue keep their share as a blob ages" in the #43 entry no longer holds.

**Problem:** The spec and the data contract changed in #114, and the code still used the share rule from #43. A blob at 80 of 100 whose Health fell to 80 dropped to 64, a hurt elder got less hurt in points, and a child's fatigue rose with its Stamina. The known limit of Julian's entry names this gap.

**Options considered:**
- Read the old limit from the stored `stats_now`. Rejected, as in #43: a stat gained on a trip since `stats_now` was last written would be counted as a rise from age and heal the blob for free.
- Add the rise and only hold the result under the new limit. Rejected: both limits are rounded to two decimals, and a sum like 0.05 + (0.21 - 0.05) comes out a hair under 0.21. A child at full health would then be just short of full health after a step.
- Keep `keep_share` for fatigue. Rejected: fatigue counts tiredness, so a rested child would grow tired by growing up.

**Why this one:** The code now does what spec section 7 says, with no new stored field and no config. Sending health at the old limit straight to the new one keeps a healthy child at exactly full health at every step, which is what the first line of the rule promises.

**Known limits:**
- `health_now` is not rounded. Health under the old limit gets the rise added as a plain sum, so it can carry a float error in its last digits. The data contract sets no rounding for it.
- A step that crosses two stages uses the net change. A child that turns elder in one step gains only what its Health gained from the start of the step to its end.
- Healing and fatigue recovery at home are still not built (#106).

## 2026-12-13: Healing and rest at home run after ageing and before trips (Leonid)

**Decided:** A tick step at order 15 heals every living blob at home and takes away its fatigue, with the `heal` and `recover` rules in `expeditions/rules.py` (#106).

- It runs after ageing (order 10), so it uses the limits ageing just set, and a blob that died of old age in the step is skipped.
- It runs before the trips step (#58), so it only sees blobs that began the step at home. The trips step must be registered above 15.
- `health_now` and `fatigue` are stored unrounded.
- Healing adds no news event, and a blob with nothing to change gets no write.

**Problem:** The rules existed but nothing called them, so no blob ever healed or rested.

**Options considered:**
- Before ageing. Rejected: healing would use last step's limits.
- After the trips step. Rejected: a blob healed on the road would be healed again at home for the same step.
- Round to 2 decimals, as ageing does for stats. Rejected: a blob with 10 Health heals 0.000023 a second, so rounding would erase the healing on a short step.

**Why this one:** Each blob is healed once per step, at the limits it has now.

**Known limits:** In a catch-up step of up to one game hour, a blob that arrives home mid-step gets no home-rate rest for the remainder of that step. That is at most 18% of its Stamina limit, once per trip.

## 2026-12-13: The player decides at each checkpoint, and the simple expedition model is dropped (Julian)

**Decided:** Expeditions have one version, the one where the player decides at each checkpoint. It replaces "The simple expedition model" above and the parts of "Expedition rules confirmed, with a survival target" that assumed the blob runs its trip on its own. What each checkpoint tests, the single roll, damage, healing, fatigue and growth stay as they were.

- A blob that lives through a checkpoint stops there and waits. The player chooses keep going or come home, through a new `expedition_choice` action. A blob whose player never chooses waits for as long as it takes, healing and resting, and still ages, so it can die of old age out there.
- No blob turns back on its own. A blob may be sent on even when the next stretch takes it to its Stamina limit: its fatigue stops at the limit and it is as tired as it can be. A trip ends in one of two ways, died or came home, so the `turned_back` Outcome goes. A blob that sets off for home at its limit learns less Stamina.
- The player can choose only at a checkpoint, never while the blob travels.
- The way home takes time, at the pace of a known path. The blob heals on it, gains no fatigue and faces nothing.
- Known paths are quicker: once a blob has reached a checkpoint, stretches to it are quicker on every later trip. Each blob learns its own way. `blobs.checkpoint_visits` counts how many times each blob has reached each checkpoint (Julian asked for the counts, so the player can see them), and a checkpoint with a count above 0 is a known path.
- Checkpoints are met in order: every trip starts at checkpoint 1, and a blob reaches a deeper one only from the one before it. Repeating easy checkpoints is the safe way to grow: send a blob to checkpoint 1, bring it home, and send it again.
- Expeditions are shown on a map pop-up, one map per biome, as in Julian's prototype in the art direction canvas. Before sending, each checkpoint shows ready, a little low or risky for the chosen blob, and the map warns if it is tired. The player sees energy, the opposite of fatigue. The cut-offs are `readiness.ready_at`, `readiness.low_at` and `fatigue.tired_share` in `config`, so the web app and the engine use the same numbers.
- Survival targets, replacing the 80% target of Dec 12: an average founder sent straight on, never resting at home in between, is alive after checkpoint 1 about 80% of the time, after checkpoint 2 about 65%, and after checkpoint 3 about 45%, counted from home. Stronger blobs do much better. These are averages for tuning. The game should feel clearly probabilistic, more than a little but not wild: a strong blob can still die and a weak one can still do well, yet stats and choices decide most outcomes, and every result should make sense looking back.

**Problem:** In the simple model the player picks a blob and waits. There is no decision once it leaves, so the risk the game is about is not the player's. Julian's prototype put the trip on a map the player follows, which suits a choice at each checkpoint.

**Options considered:**
- Keep the simple model, with the map only as a way to follow a trip. Rejected: send-and-wait is the least interesting part of the game.
- A timeout that brings a waiting blob home by itself. Rejected: the world already pauses while the player is away, and a blob waiting at a checkpoint is a reason to come back.
- Keep turning back exhausted as a third ending. Rejected: the player now decides when to stop, and fatigue still matters through the odds, the slow recovery while waiting and the smaller Stamina gain.
- Checkpoint capacity, from the earlier idea. Not taken for the class version; kept in `docs/ideas/expeditions.md`.

**Why this one:** It turns each checkpoint into a push-your-luck decision with no new rule for the checkpoint itself. The engine already keeps "does the blob go on?" in one function, so the player's choice replaces it there.

**Known limits:** The map's look and animation are open. The sandbox's trip runner follows the old carry-on rule until it is updated.

## 2026-12-13: Friendship tiers in the engine: the numbers and what #115 builds (Leo)

**Decided:** Starting values for `config.friends` and eight rules for `evolution-engine/engine/friends.py`, settled with Leo while building #115.

- **The numbers.** A pair at home has a 0.25 chance each game hour to spend time together (`meet_chance_per_hour`), which adds 1 to its strength (`strength_per_meeting`). A pair that is apart loses 0.05 an hour (`fade_per_hour`). Tiers start at 3 (Acquaintances), 9 (Friends), 16 (Close friends) and 24 (Best friends). The pairing multipliers are 1.0, 1.25, 1.5, 2.0 and 2.5 from Strangers to Best friends (`tier_pairing`). #115 only stores them; #46 applies them.
- **The chance for a step is the rate times its hours,** held between 0 and 1. It is no longer compounded.
- **Every pair at home rolls on every step,** not only pairs that are not friends yet.
- **A pair has an entry from its first meeting,** with tier `strangers` until its strength reaches 3.
- **A friendship fades whenever the two are not both at home,** so also when both are away.
- **A list of ids from before tiers is converted without news:** each id becomes an entry at strength 3, tier `acquaintances`.
- **Sides that disagree are levelled without news.** Before rolling, the step gives both blobs of a pair the higher strength and the higher tier, and adds the missing side of an entry only one of them holds.
- **An entry for a blob that is not a living blob of the same world is dropped without news,** and a death adds no `friendship_ended` for such a blob.
- **A death adds no `friendship_ended` for a pair still at `strangers`.** The entry is still removed from both blobs.

This replaces three parts of the #45 entry above ("Making friends at home"): the key `befriend_chance_per_hour`, the compounded chance, and the roll only for pairs that are not friends yet. `config.friends.pairing_bonus` is replaced by `tier_pairing`. The rest of that entry stands: every life stage makes friends, only a death ends a friendship, state is written before news, and the lower id comes first in an event.

**Problem:** The tiers decision above (2026-12-12) left the rates, the tier starts and the pairing bonus as tuning, and #115 names none of them. It also leaves open how a short step is handled, whether a pair below Acquaintances is stored, what happens to lists stored before tiers, and whether a friendship fades when both blobs are away.

**Options considered:**
- Keep the meeting chance at 0.05 an hour, with tiers at 1, 3, 5 and 8 meetings. Rejected: with about 8 meetings in a life the day a pair reaches a tier swings by more than two days either way. At 0.25 an hour it swings by about one.
- Tiers at 3, 15, 27 and 39, so Best friends comes near the end of a seven-day life. This was the first proposal. Rejected by Leo: only adults breed, adulthood is five days and founders start as adults, so a founder pair would reach Close friends as breeding ends and never use the top pairing bonus.
- Keep compounding the chance. Rejected: it was right for a one-off befriending, but when meetings are counted it gives about 6.9 a day on short steps instead of 6.
- Keep the key `befriend_chance_per_hour`. Rejected: a database that stored 0.05 under it would ignore the new default, and the name no longer says what the roll does.
- Leave an entry for a dead blob in place, as #45 did. Rejected by Leo: the data contract says `friends` holds only living blobs, so a stale entry should heal itself.

**Why this one:** At 6 meetings a game day a pair that is always home together reaches the tiers after about 0.5, 1.5, 2.7 and 4 days, so a founder pair has about one adult day left as Best friends. Fading is a fifth of the growth rate: a one-day trip costs 1.2 strength, and the 6 the pair did not gain matters more.

**Known limits:**
- All of these are starting values to tune in the sandbox (#70). Nobody but Leo has agreed them.
- Fading when both blobs are away, the stored `strangers` entry and no `friendship_ended` for a `strangers` pair are not in the spec, the data contract or the text of #115. They are listed as assumptions in the pull request for #115.
- An existing database keeps its stored config. Its `befriend_chance_per_hour` and `pairing_bonus` stay in the document unused, and the new keys come from the defaults. A rate someone tuned under the old key is ignored.
- A crash between the two writes of a step can lose a `befriended` or `friendship_grew` event, and undoes that step's fade for the pair, because the repair keeps the higher side.
- Strength has no upper limit.

## 2026-12-14: Expedition rolls happen when a blob sets off, and a blob can be sent past known checkpoints (Julian)

**Decided.**
- **The roll is made in secret when the blob sets off towards a checkpoint,** not when it arrives. A blob the roll dooms dies at a random moment on the way. The engine keeps the roll and the time of death in `expeditions.rolled` and `expeditions.doomed_at`, and the browser never receives them.
- **The player picks the checkpoint to go to.** A blob may be sent to checkpoint N only if it has reached checkpoint N−1 before. It passes the earlier checkpoints without stopping or being asked, but faces each one as usual: a roll, damage and gains. Gains still matter there, because a blob can still be below a checkpoint's recommended stats.
- **Every checkpoint reached adds a `checkpoint_reached` event,** so the news shows each result.
- **Before sending, a pop-up compares the blob's stats with the checkpoint's recommended ones,** each stat coloured green, gold or red. This replaces colouring the checkpoints on the map, which read as "visited or not". `readiness.ready_at` is dropped: green always means the stat meets the level.
- **A blob's card shows its stats with the gains of its trip so far** (green arrows and amounts) until it is home, and the map button shows how many blobs are waiting, exploring and coming home, hiding any 0. Both are worked out by the web app from stored data.

**Problem.** A blob could only die the moment it reached a checkpoint, which felt staged. Repeated trips to checkpoint 1 were the only way to reach deeper checkpoints again. The coloured checkpoints were confusing.

**Options.** Roll on arrival (as before), or roll on departure. Always start at checkpoint 1, or let a blob go straight to a checkpoint it has earned. Colour the checkpoints, or compare stats in a pop-up.

**Why.** Dying anywhere on the way is more believable. Skipping the stops saves the player clicks on checkpoints the blob already knows. The pop-up shows which stats fall short, not just that something does.

**Tuning.** With the engine's new defaults, an average founder sent straight on is alive after checkpoints 1, 2 and 3 about 81%, 62% and 47% of the time (3,000 simulated trips), against the targets of 80%, 65% and 45%. Checkpoint 1 recommends 12 Strength and Speed, a little above a typical founder. The death curve runs from 0.3 for an unready blob down to 0.01 for a very ready one, and falls fast around the recommended level: about 13% at the level and 3% at 30% above it. So repeat trips to checkpoint 1 are the safe way to grow: in simulation, a founder sent there eight times grows from 10 to about 15 Strength, and 42% survive all eight. Checkpoint damage is lower, so health wears down but rarely kills on its own. A blob is tired past 40% of its Stamina, and a known path takes half the time.

**Known limits.** The roll uses the fatigue the blob will have on arrival, so it is decided before the stretch is walked. Opening the Desert with deity points needs `open_biome` and the expedition achievements, which are Leo's (#146).

## 2026-12-14: First-version config for love, deity points and trip times (Julian)

**Decided.** These defaults replace the first guesses in `engine/config.py`. They were checked by running whole worlds on the real engine with a scripted player who visits a few times a day.

| Setting | Value |
|---|---|
| Love one tap gives | 1 |
| Most love a blob holds | 50. Liked at 4, Cared for at 20, Loved at 40 |
| Love pool | Starts at 5, refills 1.25 a game hour (empty to full in 4 hours), cap raise 5 |
| Love fading | 0.05 a game hour |
| Deity points at the start | 1 |
| Checkpoint cleared | 1, 2 and 3 points for checkpoints 1, 2 and 3, in both biomes |
| Biome cleared | 2 |
| New rank | 1 for experienced and professional, 2 for hardened and veteran, 3 for master and grandmaster |
| Other firsts | 1 each. Every evolved stat on one blob 3, every fifth generation 3 |
| Prices | Open the Desert 6, make Beloved 5, Meadow expansion 2 then 2 more each time, Matchmake 2, bigger love pool 2 then 1 more each time |
| Travel to each checkpoint | Woods 1, 5 and 10 game minutes. Desert 20, 45 and 60 |

**Problem.** A first trip earned 10 to 18 deity points and a blob could be filled with love in a few taps, so the early game ran out of goals in a day.

**Why this one.** Love now takes days of visits: a blob reaches Loved in about 2.5 days at four visits a day, 4.5 at two and 10 at one. A bigger love pool is the way to go faster later. An engaged player earns about 3 points on day 1 and opens the Desert on day 2 or 3. Short trips make the first expedition quick, like a tutorial. Healing between trips is unchanged, so it sets the pace: faster healing let careless players lose every blob on the first day.

**Known limits.** A config already stored in a database keeps its old values until it is replaced. The web app keeps its own copies of the tap size and the fallback numbers, which must change with these. Notes for pairing at home, such as a quick first pairing so a new player sees a birth, are a comment on #46 for whoever builds it.

## 2026-12-14: Pairing at home: what #46 builds and leaves out (Leo)

**Decided.**
- **The rate is per pair.** On every step each pair of blobs that are able to breed gets one roll. The chance is `config.breeding.pair_chance_per_hour` for one game hour, and a shorter or longer step gets its share, as a meeting does in `engine/friends.py`.
- **Friendship and love multiply it.** The chance is multiplied by `friends.tier_pairing` for the pair's tier and by the average of what `love.level_effects` gives the two blobs for `pairing`. The result is held between 0 and 1.
- **A pairing with no children changes nothing.** When `count_children` gives 0, neither blob's `times_bred` or `last_bred_at` changes and there is no news. The two can pair again at once.
- **A blob has children at most once in a step.** The pairs are shuffled with the step's generator before they roll, so a blob that wins with two others does not always breed with the oldest. A blob whose pairing gave no children can still pair in the same step.
- **The step runs at order 40,** after ageing, recovery, love, trips and friends. It writes the parents first, then the children, then `worlds.generation`, and the news last.
- **A child** is born at home at age 0, at full health for its age, with an automatic name, no fatigue, no love, no friends and an empty `checkpoint_visits`. Its stats and number genes are kept to two decimals, like a founder's. Its grandparents, as `inherit` takes them, are its parents' own parents, living or dead. The parent with the lower id comes first in `parents` and in the `born` event.
- **`pair_chance_per_hour` stays 0.1** and `engine/config.py` is unchanged.
- **Left out:** the achievements for a new generation, the first big mutation and a full Meadow (#157), Matchmake (#156), and a quick first pairing as a tutorial.

**Problem.** The breeding rules of #28 had no caller, so every world ended when its founders died. Issue #46 left open how often pairing is tried. The spec says friendship and love make a pair likelier but not how the two combine, or what happens when one blob wins with two others in one step. Julian's comment on #46 adds three notes from his simulations: with `child_chance` 0.5 and `max_children` 3, one pairing in eight has no children, which a player is likely to read as a bug; a first pairing soon after the first love would show a new player a birth; and a rate of about 0.03 fills the Meadow over a week where 0.1 fills it in two days.

**Options.**
- One pairing attempt for the whole world on each step, with the pair picked by weight. Rejected: per pair has the same shape as meetings in `engine/friends.py`, and the tier and love multipliers apply to it directly.
- The product of the two love multipliers, or the higher of the two. Rejected: with the product, two Loved best friends reach 0.56 a game hour at the default rate. With the higher one, loving the second blob adds nothing.
- An empty pairing counts as a breeding: both blobs use one of their three breedings and start the rest, with no news. This was the agent's proposal, as the literal reading of "one pairing can produce no child" in spec section 9. Rejected by Leo: the data contract defines `times_bred` as how many times a blob has had children, so a pairing without children is not one of them, and that reading needs no spec change.
- Guarantee at least one child for every pairing, as Julian's note suggests. Not taken: it contradicts the spec line above and would need a spec change first. The rule above gives the player the same thing, no pairing that visibly fails.
- Change the default rate to 0.03 here. Not taken: the rate is tuning, and a database with a stored config keeps its old value anyway.
- Take pairs in id order. Rejected: on a long catch-up step, where several pairs win at once, the oldest blobs would always breed first.
- Children first, then the parents. Rejected: a crash between the two would leave the parents free to have the same litter again. Parents first can lose a litter, which is the rule `give_love` follows: the player may lose something, and never gets it twice.
- Store what `inherit` returns as it is. Rejected: an adult's `stats_now` is its full-grown stats, so the player would see a long tail of digits.

**Why this one.** The step only decides who pairs and stores the result. Every limit and every inherited value still comes from the functions of #28, which are unchanged. The state is written before the news, the crash-safety rule `engine/clock.py` states.

**Tuning.** The real loop was run for seven game days in 10-minute steps on 30 seeded worlds, with nobody giving love or sending blobs away. At 0.1 the first birth comes after a median of 1.3 game hours, the Meadow is full (8) after one day in 25 of 30 worlds and after two days in all of them. At 0.03 the first birth comes after a median of 4.3 hours, the Meadow is full after one day in 12 of 30 worlds and after two days in 29. So the rate changes the first day and little after it: once the Meadow is full, room opens only when a blob dies.

**Known limits.**
- Because an empty pairing costs nothing, a pair that rolled no children simply tries again, so the real rate of pairings with children is the rate times the chance of at least one child (7 in 8 at the defaults).
- If the engine stops after a litter is stored and before the world is written, `worlds.generation` is one litter behind until the next child of that generation or a higher one is born. Whatever reads it for the new generation achievement (#157) should know that.
- Relatives may pair, parent with child and brother with sister. Spec section 13 leaves that unsettled.
- The speed is `config.time.speed`, as `can_breed` reads it. A per-world speed (#64) changes that later.
- The per-pair rate, the average of the love multipliers, one pairing per blob per step, the shuffle, the rounding, the parent order and the write order are not in the spec, the data contract or the text of #46. They are listed as assumptions in the pull request for #46.
- The data contract lists `blobs.checkpoint_visits` as always present. A child gets an empty one. `make_founder` in `engine/create_world.py` does not write it, and that is not changed here.

## 2026-12-15: 24 new elements, and pattern and sheen drawn in bands (Leo)

**Decided:** The `element` gene gains 24 new values, listed in the data contract after the first 11. `pattern` and `sheen` are now drawn, each as one of a few bands set out in spec section 3. This replaces the 2026-12-12 entry's "nothing draws them yet … kept so later designs can" for `pattern` and `sheen`. All three genes stay purely cosmetic. Their inheritance does not change. Leo chose the designs. Written in the docs-only pull request for #192.

**Problem:** Every blob stores `pattern` and `sheen` and the engine inherits them, but the player never sees them, so a litter whose parents share an element looks almost the same. There were also only 11 elements.

**Options considered:**
- Draw pattern and sheen as a smooth scale, such as more spots or more shine as the number rises. Not taken: small differences would be hard to see, and bands make a child's look clearly differ from its parents'.
- Start stars and holo at exactly 10, as the design drawings' captions say. Not taken: values are stored with two decimals, so exactly 10 would almost never happen. They start at 9.5.
- Remove `pattern` and `sheen`. Not taken again: there is now a design that draws them.
- Give elements a rarity, so that rare ones are picked less often. Left for a separate decision: it changes the spec's rule for a big mutation of a word gene (section 9).

**Why this one:** The engine already stores, blends and mutates both genes on a 0 to 10 scale, so drawing bands needs no change to the engine's rules and none to stored data. Blending a number and cutting it into bands lets two parents in different bands have a child in a band between them, and the top bands stay rare. New elements need only the list in the contract, the engine and the web app.

**Known limits:**
- The bands assume the 0 to 10 range in `config.blobs.gene_ranges`. If that range changes, the bands need changing too.
- The design labels each new element Common, Uncommon, Rare or Legendary, but nothing uses those labels yet. Founders and big mutations pick an element uniformly from all 35.
- The engine and web app changes come in their own pull requests after this one.

## 2026-12-14: Love slows ageing, random life lengths, mishaps and an immortal Beloved (Leo)

**Decided:** The team agreed these rules for a blob's life and death. They are written into spec sections 7, 8 and 12 and the data contract (#173), and built in #104, #105, #174 and #175.

- **Love slows ageing.** An adult or an elder ages more slowly the more love it has; a child always ages at the usual pace. On each step, age grows by the step's game time times `1 - shield`, where `shield = min(1, love / stop_at) ** power`. The starting values are `stop_at` 45 and `power` 2, so a blob ages at 100% speed at 0 love, 56% at 30, 21% at 40 and not at all from 45 up. A blob kept at 45 or more never dies of old age.
- **Each blob has its own life length.** It is drawn once when the blob joins the world and stored in `blobs.life`. One normal roll `z`, held between -2.5 and 3.5, stretches each stage of `config.life` by `exp(spread * z)`. The spreads are 0.02 for childhood, 0.04 for adulthood and 0.55 for the elder stage. A life is about 6.4 days at z = -1, 7 at 0, 8 at +1, 9.5 at +2 and 11.9 at +3, and about 15% of lives pass 8 days, 4.5% pass 9 and 1% pass 10.
- **Mishaps.** Any blob except a Beloved one can die by chance, with death cause `mishap`. The starting chances per game day are 0.2% for an adult, 0.5% for a child and 2% for an elder. They are multiplied by `1 - shield` and by 0.1 while the blob is away. A step rolls `1 - exp(-chance * days * multipliers)`, so the result does not depend on step size or speed. A blob that never gets love has about a 4% chance of a mishap over its life.
  - **Changed later on 2026-12-14 (Leo), in #182:** the chances per game day are now 0.8% for a child, 0.2% for an adult and 1.8% for an elder. A blob that never gets love still has about a 4% chance of a mishap over its life (3.8% averaged over all life lengths, 3.5% for a 7-day life), close to before: the change moves the risk from old age to childhood.
- **The mishap reason is the web app's.** The engine stores only the cause. The web app picks a silly reason from its own list, the same one each time for one event.
- **Beloved.** A Beloved blob never ages and never has a mishap, at home or away. It can still die of expedition dangers.
- **`blobs.life` is never sent to the browser.**
- **`first_old_age_death`** is earned only by a death of old age, never by a mishap or an expedition death.

This replaces "Love does not lengthen a life yet" in the #43 entry (2026-12-12) and the per-level `life` share in `config.love.level_effects`, which is removed. `level_effects` keeps `pairing` and `luck`.

**Problem:** #104 planned a fixed share of life for each love level. With the config values, a Loved blob would get about 16.8 extra hours on a 7-day life, which is not worth the love it takes. Every life was the same length and old age was the only death at home, so deaths were fully predictable. The team wanted love to matter in days, some chance in how long a blob lives, and rare surprise deaths.

**Options considered:**
- A fixed bonus for each love level, added to the lifespan. This was the plan in #104. Rejected: the bonus is small, and when a level changes the end of life jumps, so an elder past its new end would die at once.
- Love slowing childhood as well. Rejected: a loved child would stay a child, and unable to breed, for weeks.
- Love lengthening only the elder stage. Rejected: a loved blob would live on as an elder with lowered stats.
- Varying only the elder stage. Rejected by Leo: the whole life should vary, with more weight on the elder stage and less on childhood.
- The same mishap chance at home and away. Rejected by Leo: an expedition already has its own dangers, so a mishap there should be very rare.
- A Beloved blob immortal everywhere, including expedition dangers. Rejected: trips would carry no risk for Beloved blobs, and the trip rules would need changes.
- The engine storing the mishap reason in the `died` event. Rejected: player-facing text lives with the web app, as the activity lines do, so the contract only gains one death cause.

**Why this one:** Love that slows ageing is worth more the more is given, and it never makes the end of life jump. A blob whose love fades simply starts ageing again. One roll for the whole life keeps a blob's stages in proportion. A chance per game day stays fair at any step size and game speed. Keeping expedition dangers for Beloved blobs keeps trips risky and leaves the trip code alone.

**Known limits:**
- The numbers are starting values to tune in play.
- Love fades slowly (0.05 a game hour), so a blob filled to 50 love and then left alone gains about 16 days of life in total.
- `age` is now the blob's biological age, not the time since it was born, and the web app draws its size from that.
- Blobs stored before `blobs.life` existed use `config.life`.

## 2026-12-09: Claude Code as the AI product for all four teammates (team)

**Decided:** All four teammates use Claude Code as their agent for this project.

**Problem:** Each of us works with several agents. If we used different AI products, the agents, their transcripts and their setup would differ from person to person and get confusing. We wanted one tool for the whole team.

**Options considered:**
- Claude Code. Chosen.
- Cursor.
- OpenAI Codex.
- GitHub Copilot.

**Why this one:** All four of us were already using Claude and Claude Code before this project. We find it more comfortable and better than the other tools, both for coding and for managing agents. We all have paid Claude subscriptions, and we understand each Claude model well and how it works.

**Known limits:** The subscription is expensive, and it has usage limits. Claude reset the usage limits for all of us during the project, and we made use of those resets.

## 2026-12-15: The docs follow the play-test changes, and a cleared biome no longer earns an achievement (Julian)

**Decided:** The game spec, data contract and design notes now describe what #178 built. The map shows the trail and checkpoints only as far as the world's blobs have gone, and shows what new checkpoints pay. Checkpoint achievements are shown on the map and announced in the news, not in the Achievements panel. The player can drag a blob in the Meadow, for show. A name is 1 to 14 characters. A blob that is away has no random line about its trip, only where it is. `biome_cleared` is no longer earned: it already paid 0, and the third checkpoint's reward covers the whole biome.

**Problem:** #178 changed how the map, achievements, naming and the Meadow work, and the docs still described the old game. `biome_cleared` was still earned and shown in the news while paying nothing.

**Options considered:**
- Keep `biome_cleared` as a news item that pays nothing. Rejected by Julian: it adds noise and no reward.
- Make the news name which checkpoint was cleared, with a bigger item the first time. Left for later: it is new behaviour, and the code freeze is tonight.

**Why this one:** The docs are the source of truth and should match the game being handed in. Removing a 0-point achievement is the smallest change.

**Known limits:** Worlds made before the change may hold a `biome_cleared` entry, so the enum keeps the value. The news still says only "Checkpoint cleared", without which one.

## 2026-12-16: Separate database logins are not set up in the class version (Julian)

**Decided:** The docs now say that each service's database login is planned but not set up. The 2026-12-11 entry still stands as the plan. Until the logins exist, the write split is kept by the code, with tests checking parts of it, not by MongoDB.

**Problem:** `docs/architecture.md`, `docs/data-contract.md` and `docs/roadmap.md` said MongoDB enforces the split with one login per service. But `docker-compose.yml` gives both services `mongodb://mongodb:27017` with no login, and the server uses the same file, so no logins exist.

**Options considered:**
- Set up the logins now. Left for later: it changes deployment after the code freeze.

**Why this one:** The docs are the source of truth and should describe the game being handed in.

**Known limits:** Code that breaks the split would not fail with a permission error. Only code review and the tests catch it.
