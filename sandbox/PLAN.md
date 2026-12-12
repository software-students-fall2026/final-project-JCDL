# Sandbox plan and architecture

This file covers the sandbox only. It is not part of the game's architecture, and nothing here changes `docs/`, `web-app/` or `evolution-engine/`. The game is built from `docs/game-spec.md`, `docs/data-contract.md` and `docs/architecture.md`, not from this file.

## 1. What the sandbox is for

The sandbox is for optimization and fine-tuning. The engine is built first, with rough but working rules. The sandbox then helps developers see what those rules do and make them better.

It answers questions like these:

- If I change the death curve from linear to logistic, how many more blobs die, and at which checkpoint?
- Is the game getting harder or easier, and by how much?
- What does one blob's trip look like, roll by roll?
- How often does each outcome come up over 10,000 trips?

It does that with a clear page that shows each decision as numbered steps: the inputs, each formula in order with a chart, each roll, and the result. It runs a decision as many times as the developer chooses, and compares two versions side by side.

## 2. Rules the sandbox keeps

1. **It never changes game code.** It may import engine functions to run them, read-only. It never writes to `evolution-engine/` or `web-app/` and never touches MongoDB.
2. **It is dev-only.** It lives in `sandbox/` at the repo root, has its own Pipfile, and is in no Docker image or deployment.
3. **A saved model is a proposal, not a rule.** A change goes into the game only through a normal engine PR, which the developer asks for.
4. **Seeded and repeatable.** The same seed always gives the same results, and comparisons use the same random numbers for both versions.
5. **Same quality bar as the subsystems.** Tests, black and pylint, as `CLAUDE.md` asks.

## 3. How it fits next to the engine

```
                 sandbox/ (dev only)
  ┌───────────────────────────────────────────────┐
  │  app.py: the page                              │
  │     │                                          │
  │  lab/ ── formulas ── model ── compare          │
  │     │                  │                       │
  │     │            design models (JSON)          │
  │     │                                          │
  │  adapters/ ── imports, read-only ──────────────┼──► evolution-engine/ (real functions)
  └───────────────────────────────────────────────┘
```

There are two ways to run a decision:

- **Design model.** The steps are written in a JSON file in `sandbox/models/` and run by the sandbox's own runner. Any formula can be swapped. This is where new ideas are tried before any engine code exists.
- **Engine adapter.** A thin wrapper runs the real engine function with the sandbox's config and a random generator that records every roll. This shows what the game really does today. Only numbers in config can change here, unless the engine function reads its curve shape from config (see question 1 in section 8).

The hand-off works like this:

1. Try an idea as a design model.
2. When it's right, save it. The JSON file is the spec.
3. A developer builds it into the engine in a normal PR.
4. A **parity test** in the sandbox runs the design model and the engine function on the same seeds and checks that they agree. After that, the engine adapter is the source of truth and the design model is a playground.

## 4. What exists now (PR 69, issue #66)

| File | What it does |
|---|---|
| `lab/formulas.py` | Curves: linear, exponential, logistic, step. Distributions: uniform, Gaussian, each with a density for charts. Softmax. `pick` for choosing by odds. |
| `lab/model.py` | Checks, runs, saves and loads design models. Step kinds: `chance`, `choice`, `amount`. `run_many` gives each run number its own seed. |
| `lab/compare.py` | What changed between two versions, and how each outcome's share and each amount's average moved. |
| `lab/recorder.py` | A `random.Random` that logs every roll and gives the same numbers. This is the basis for engine adapters. |
| `app.py` | Tabs: 1 · Design, 2 · Run, 3 · Compare, Formula library. The seed, run count and inputs are in the sidebar. |
| `models/example.json` | A made-up example. Death first, then softmax picks one of three outcomes, then a Gaussian draws the growth. |

There are 50 tests, with 100% coverage of `lab/`.

Phase 2 (engine adapters) is now started on top of this:

| File | What it does |
|---|---|
| `adapters/expeditions.py` | Runs the engine's real checkpoint and reward functions with any config: one checkpoint with every roll recorded, whole trips (travel, fatigue, rest, carry on), and summaries of many trips. |
| `expedition_page.py` | The Expeditions (engine) tab: a curve editor that changes shape and numbers, the config as JSON, one checkpoint, many trips, and Compare against a pinned config. |

Because the engine reads every curve's shape from config (question 1 in section 8), the engine tab can swap shapes on the real rules, so phase 1's design model of a checkpoint is no longer needed. Parity tests are not needed either while the engine tab runs the real code.

Phase 5 (time and speed, #70) is started too: `adapters/world.py` and `time_page.py`. The clock, founders, breeding and inheritance are the engine's real code. Ageing, death of old age and how pairs form are the sandbox's stand-in until the engine has tick steps for them, and stats do not rise and fall with age yet.

## 5. The design model format

```json
{
  "name": "checkpoint",
  "title": "Shown at the top of the page",
  "description": "What this decision is",
  "inputs": {
    "gap": {"label": "Stat gap", "value": 0, "min": -10, "max": 10}
  },
  "steps": [
    {"id": "death", "kind": "chance", "outcome": "died",
     "input": "gap", "formula": "logistic", "params": {...}, "notes": ""},
    {"id": "result", "kind": "choice", "temperature": 1.0,
     "outcomes": {"grew": {"input": "...", "formula": "...", "params": {...}}, ...}},
    {"id": "growth", "kind": "amount", "when": ["grew"],
     "formula": "gaussian", "params": {...}}
  ]
}
```

- `chance`: a curve gives a chance, and one roll decides it. A hit ends the run with that outcome.
- `choice`: softmax over scores, then one roll picks. The run carries on.
- `amount`: a draw from a distribution, optionally only after certain outcomes.

### Additions planned for the expedition work

- **Derived inputs.** An input that is worked out from others, for example `gap = strength - recommended_strength`, or a weighted sum such as `risk = gap - 0.5 × fatigue + 0.2 × rank`. The page will show the sum written out with today's numbers.
- **Shifts on a chance.** Extra inputs that move a chance up or down after the curve, each with its own small curve, so rank, luck and fatigue can each push the death chance as spec rules 2 to 5 say. The page will show each push as its own line: "base 12% → rank −3% → luck −1% → fatigue +5% = 13%".
- **State changes.** A step that changes an input for the next checkpoint, for example health after damage or fatigue after travel. This is what lets a trip carry state from one checkpoint to the next (spec rules 5 and 7).

### Biomes and expeditions as data

Each biome is its own file in `sandbox/biomes/`, so every biome's difficulty can be tested and compared. A biome file holds:

- its checkpoints, in order, each with the **recommended stats** it tests and any hazard it has;
- **travel time** to each checkpoint: a base time, how much Speed shortens it, and how random it is (a distribution, so arrival times spread out);
- how fast **fatigue** builds on each stretch, since a harsher biome wears a blob out faster;
- which expedition model (section 5) decides each checkpoint, so two biomes can share rules and differ only in numbers.

For a biome, the page shows:

- **difficulty per checkpoint:** recommended stats, death rate and outcome mix for a blob you choose, or for a spread of blobs;
- **time:** the average and spread of time to reach each checkpoint, and the total trip time, as a histogram;
- **how far blobs get:** the share that reaches each checkpoint, and where they die or turn back;
- **biome against biome:** the same blobs sent into two biomes, side by side, with the same Compare view as models.

Blobs for these runs come from a **blob generator**: a few sliders for typical stats and their spread, or a preset such as "fresh founder" or "rank 3 veteran".

The simple version (the blob carries on until it dies, turns back or finishes) is built first. The biome and trip code keeps "carry on?" as its own step, so the full version (phase 4) only swaps that step for a player strategy.

## 6. Phases

Each phase is its own PR. Phases 1 to 3 wait until Julian says go, because the engine comes first.

### Phase 0: foundation (done, PR 69, #66)

Formulas, design models, roll recorder, Run and Compare tabs, saved models.

### Phase 1: expedition checkpoint, simple version (#68)

Builds on what #54 settles. If the sandbox starts before #54 merges, it uses placeholder names and the made-up numbers are marked as such.

- A model for one checkpoint, in the order the outcomes are decided: inputs → death chance with its shifts → one roll → if alive, softmax over grew, breakthrough and wild mate → one roll → growth drawn from a distribution, largest where the blob fell furthest short (spec rule 9).
- **Biome files** for the Whispering Woods (and the Sunscorch Desert later), with recommended stats, travel times and fatigue rates, as described in section 5.
- **A trip view** that runs a biome's three checkpoints in a row, carrying health and fatigue forward and turning back at the Stamina limit.
- **Charts for a trip:**
  - a funnel of how many blobs reach each checkpoint and how many die at each;
  - the outcome mix per checkpoint;
  - health and fatigue across the trip, as an average with a band;
  - the stat gained per trip, as a histogram;
  - time to reach each checkpoint and total trip time, as histograms with the average marked.
- **A decision diagram** at the top of each model, drawn with Streamlit's built-in Graphviz chart (no new dependency): `death? → yes: died / no: grew | breakthrough | wild mate → how much?`
- Compare works on trips as well: "deaths at checkpoint 2: 14% → 19%".

### Phase 2: engine adapters and parity

Starts once #55 and #56 are merged.

- `adapters/expeditions.py` runs Julian's real checkpoint and reward functions with the sandbox config and the recording random generator.
- An "Engine" switch on the page swaps the design model for the real function, with the same charts and the same Compare.
- Parity tests check that the design model and the engine functions give the same outcome shares on the same seeds.

### Phase 3: breeding and inheritance (#67)

- `adapters/breeding.py` runs Leo's `count_children` and inheritance through the recorder, so each roll shows up: "blend 90 / throwback 8 / mutation 2, rolled 0.42 → blend".
- Design models of the same rules, with a parity test against his code on the same seed and config.
- Charts: children per pairing, how far a child's stat lands from its parents' average, and how often each way (blend, throwback, mutation) happens.

### Phase 4: the full version tab

- A second Expeditions tab where the player decides at each checkpoint. The player is played by a **strategy** you pick, such as "always go on", "come home below 50% health" or "come home when fatigue passes 70%".
- Compare strategies against each other, for example how many more deaths "always go on" causes than "careful".
- Waiting at a checkpoint recovers fatigue, and health with Regen.

### Phase 5: time and speed

Starts only after the engine loop (#35, #37) exists, because this is where time matters.

- A simulated world clock that runs the real engine functions over simulated days, with a speed control: one hour of game time per second, one day per second, and so on.
- Charts over time: population, average stats, deaths by cause, and how long it takes to reach each rank.
- This answers "is the game too hard or too slow?" across a whole week, not just one trip.

## 7. What the page will look like

- **Sidebar:** model, seed, run count, inputs, Save, Reload.
- **1 · Design:** the decision diagram, then one card per step: what it does, its formula dropdown, its numbers, a chart with today's input marked, and notes.
- **2 · Run:** one run written out step by step with every roll, then the chosen number of runs as charts.
- **3 · Compare:** what changed, what it does (one sentence per outcome, biggest first), before/after bars, a table, amount averages.
- **Formula library:** try any formula on its own.
- Later tabs: Biomes and Trip (phase 1), Engine switch (phase 2), Breeding (phase 3), Full version (phase 4), World over time (phase 5).

## 8. Open questions for Julian

1. **Named curves in the engine's config.** If your expedition functions read the shape of each curve from config (for example `"death_curve": {"shape": "logistic", "midpoint": -3, "steepness": 0.8}`) instead of having the formula written in the code, the sandbox can swap shapes on the real engine and not just on design models. This is a choice for the #54 spec PR. It costs a little more work now and saves rewriting functions after tuning.
2. **Function names.** Phase 2 adapters follow whatever names #54 settles. Nothing in the sandbox fixes them.
3. **CI.** The sandbox has its own tests, but no workflow runs them, because workflows are changed only by a person. Should a small sandbox job be added, or are local runs enough?
4. **Order after the engine is done.** Phase 1 (expeditions) is the default next step. Say if breeding should come first.

## 9. Risks

- **Time before the Tuesday freeze.** The sandbox must not take time from the engine. Each phase is small and can stop after any PR.
- **The design model and the engine drifting apart.** Parity tests (phase 2) catch this.
- **Confusing teammates.** The sandbox stays in `sandbox/`, says "dev only" at the top of its README, and is never mentioned in the three source-of-truth docs.
