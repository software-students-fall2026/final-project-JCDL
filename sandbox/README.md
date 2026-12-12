# Sandbox (dev only)

For optimization and fine-tuning. The plan and architecture are in [PLAN.md](PLAN.md).

A design lab for the engine's rules, for developers only. It is not part of the game and is not in any Docker image.

Each decision the engine makes is written as a **model**: named inputs and an ordered list of steps. The page shows every step with its formula, a chart of that formula and a notes box. It runs the model once step by step, showing each roll, and as many times as you choose, charting how often each outcome came up. When a model is right, save it. The saved file is the spec the engine is built from. The sandbox never changes game code.

## Run it

From inside `sandbox/`:

| To | Run |
|---|---|
| Install | `pipenv sync --dev` |
| Open the page | `pipenv run streamlit run app.py` |
| Test with coverage | `pipenv run pytest` |
| Format | `pipenv run black .` |
| Lint | `pipenv run pylint app.py expedition_page.py time_page.py lab adapters tests` |

## The page

| Tab | What it is for |
|---|---|
| 1 · Design | Every step in order: its formula, its numbers, a chart and notes. |
| 2 · Run | One run step by step with every roll, and the chosen number of runs as a chart of outcomes. |
| 3 · Compare | Your current version against the saved file, or a version you pinned: what you changed, how each outcome's share moved, and how the amounts moved. |
| Expeditions (engine) | The engine's real expedition rules from `evolution-engine/expeditions/`, run with a config you can change: one checkpoint with every roll, many trips as charts, and a compare against a pinned config. |
| Time | The world's time settings as knobs: speed, tick, Meadow capacity, life stages and the cap on time away (counted in real time, game time or both). Shows one wake-up, a player-away scenario with the engine's own clock, and a world over days with the real breeding rules, next to the engine's defaults. |
| Formula library | Try any formula on its own. |

The seed and the number of runs are in the sidebar. Run number i always gets the same random numbers for a given seed, so in Compare a run only comes out differently when your change made it different.

## Steps

| Kind | What it does |
|---|---|
| `chance` | A curve turns one input into a chance, and one roll decides it. If it happens, the run ends with that outcome. |
| `choice` | Each outcome gets a score from its own curve. Softmax turns the scores into odds, and one roll picks one. |
| `amount` | Draws a number from a distribution. With `when`, only after one of those outcomes. |

Curves: linear, exponential, logistic, step. Distributions: uniform, Gaussian. All are in `lab/formulas.py`.

## Files

- `app.py`: the page.
- `lab/formulas.py`: the formulas a step can use.
- `lab/model.py`: checking, running, saving and loading models.
- `lab/compare.py`: what changed between two versions of a model, and what that does to the outcomes.
- `lab/recorder.py`: a random generator that writes down every roll, so engine functions can be shown step by step without changing them.
- `models/`: saved models, one JSON file each. `example.json` is made up and only shows how it works.
