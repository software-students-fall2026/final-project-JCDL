# Sandbox (dev only)

A step-by-step walkthrough for balancing the game, for developers only. It is not part of the game and is not in any Docker image.

It takes the numbers in the engine's config in the order they depend on each other, a few at a time. Each step shows the numbers, a picture of what they do, what that means in plain words, and a recommended value. The last page lists what you changed and lets you copy it out. The sandbox never changes game code or the config: a person takes the copied numbers to the team.

Every percentage comes from the engine's own code in `evolution-engine/`, run with your numbers.

## Run it

From inside `sandbox/`:

| To | Run |
|---|---|
| Install | `pipenv sync --dev` |
| Open the page | `pipenv run python app.py`, then open http://127.0.0.1:5050 |
| Test with coverage | `pipenv run pytest` |
| Format | `pipenv run black .` |
| Lint | `pipenv run pylint app.py walk adapters lab tests` |

## The steps

| Step | The question it answers |
|---|---|
| 1 · Founders | What does a starting blob look like? |
| 2 · Getting stronger | How fast does a blob get stronger? |
| 3 · Checkpoint levels | Who is each checkpoint for? |
| 4 · What ready buys | How much does being ready protect a blob? |
| 5 · How far a trip goes | How far should one trip get, and what does pushing on cost? |
| 6 · Pace | How long does a generation take? |
| 7 · The long game | How long does the game stay interesting? |
| 8 · Rewards | What do god points buy, and how fast? |

A later step depends on the earlier ones. When you change a number, the steps you had already decided that could depend on it are marked to look at again.

## Using a step

- Type a number or drag its slider. A changed number turns gold and gets a **Reset** button with the engine's value.
- Under each number is where it lives in `DEFAULT_CONFIG`, or a note when it is not a config value.
- **Show the recommended values** explains a suggestion, and **Use these values** applies it.
- **Copy this step for a chat** copies the step, your numbers and what they lead to as text, to paste into a chat with an assistant.
- Your numbers are kept in the browser, so a reload does not lose them.

## The last page

**Your decisions** lists every changed number and has four copy buttons: the config lines (path, the engine's value, yours), the same as a nested block, your decisions in plain words, and every number whether changed or not.

## What is and is not the engine

- Founders' trips in step 5 run the engine's real expedition rules for 1,500 founders. The same founders and the same luck are used every time, so a number only moves when your change moved it.
- Step 5 follows the expedition rules where the player decides at each checkpoint and no blob turns back by itself. The engine does not wait for the player yet, so the sandbox applies the choice on top of the engine's rules: each founder is sent straight on through all three checkpoints without stopping to recover, and coming home after checkpoint 1 or 2 is read off that run.
- Left out of step 5 because they change how long a trip takes, not who survives a push straight on: known paths, the walk home, and waiting at a checkpoint to recover.
- Three kinds of number are not config values, and the page says so under each: the survival targets in step 5 (80%, 65% and 45% alive after checkpoints 1, 2 and 3), the assumptions and extra places in step 7, and the bell-curve founder roll in step 1, which the engine cannot do today.
- Steps 6 to 8 are arithmetic on the config, not a simulation. Step 7 is a straight-line projection of an average family with no deaths and no luck.

## Files

- `app.py`: the server. It serves the page and answers its four calls.
- `static/`: the page. It holds your numbers and draws what the server sends. No game maths lives here.
- `walk/decisions.py`: the numbers the page asks for and the engine config they make.
- `walk/founders.py`, `walk/trips.py`: rolling founders and sending them on trips with the engine's rules.
- `walk/blob_steps.py`, `walk/trip_steps.py`, `walk/world_steps.py`: the eight steps.
- `walk/steps.py`, `walk/summary.py`: the list of steps, and the last page with its copy-out text.
- `walk/pictures.py`, `walk/words.py`: the shape of a picture, and how numbers are written.
- `adapters/expeditions.py`: runs the engine's real expedition functions, read-only.
- `lab/recorder.py`: a random generator that writes down every roll.

## Adding or changing a step

A step is a dict with its question, its explanation and four functions: `fields`, `picture`, `means` and `recommend`. Add a number to `walk/decisions.py` first, then use it in a step. Every chart names both of its axes, and the tests check that.
