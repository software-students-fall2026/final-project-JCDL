# Sandbox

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
| Lint | `pipenv run pylint app.py lab tests` |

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
- `lab/recorder.py`: a random generator that writes down every roll, so engine functions can be shown step by step without changing them.
- `models/`: saved models, one JSON file each. `example.json` is made up and only shows how it works.
