# evolution-engine

The engine worker. It runs in the background and advances every world in MongoDB over time. It has no web pages and takes no requests. What it must do is in [../docs/game-spec.md](../docs/game-spec.md). The repository-wide rules are in [../CLAUDE.md](../CLAUDE.md) and are not repeated here.

## Commands

Run these from inside `evolution-engine/`.

| To | Run |
|---|---|
| Install | `pipenv sync --dev` |
| Test with coverage | `pipenv run pytest` |
| Run one test | `pipenv run pytest tests/test_file.py::test_name` |
| Format | `pipenv run black .` |
| Lint | `pipenv run pylint $(git ls-files '*.py')` |
| Run | `pipenv run python -m engine` (needs `MONGO_URI`, `MONGO_DBNAME`, `TICK_SECONDS`; see `../env.example`) |
| Build the image | `docker build -t blob-god-evolution-engine .` |
| Run the whole game in containers | `docker compose up --build` from the repository root. `docker compose logs -f evolution-engine` shows the engine's log |

`pipenv run pytest` fails under 80% coverage. Tests use `mongomock`, never a real database.

## MongoDB

- Write only the fields [../docs/data-contract.md](../docs/data-contract.md) assigns to this subsystem, and read the rest.
- Never import from or call the other subsystem. MongoDB is the only link.
- Read connection details from the environment, never hard-code them. The variable names are in `../env.example`.

## How features plug in

- The loop (`engine/loop.py`) wakes every `TICK_SECONDS`: it handles pending actions oldest first, then moves every active world forward. It never needs editing for a new feature.
- A feature registers itself in `engine/registry.py`: `@action_handler("type")` for an action type, `@tick_step(order=N)` for something that runs for each active world on each step (lowest `order` first; leave gaps).
- Each wake-up moves every active world's clock (`engine/clock.py`) in steps. A tick step gets a `StepContext` with `step`, `game_seconds` (real time times the world's speed: `worlds.speed`, or `config.time.speed` while that is null) and a seeded `rng` for that world, step and step name. Never use unseeded randomness.
- A stored time that waits on the clock (like `last_bred_at`) must be listed in `TIMERS` in `engine/clock.py`, so it is shifted when a paused world resumes.
- Then name the feature's module once in `FEATURES` in `engine/features.py`.
- A handler gets an `ActionContext` and either returns (the action is `done`) or raises `Rejected("reason the player reads")`. The common rejections (missing world, another user's world, ended world, a named blob not in the world) are already applied before it runs.
- One engine runs at a time, and an action is marked only after its handler runs. So a handler checks every rule first and writes last, and a `Rejected` never leaves a partial change.
- Rule code (breeding, inheritance, expedition rules) stays pure: blobs, config, time and a seeded `random.Random` in, values out. Only handlers and tick steps touch MongoDB.
- Times are UTC without a time zone (`engine/timeutil.utc_now()`), because that is how pymongo reads them back.

## Container

- `Dockerfile` installs from `Pipfile.lock` and runs `python -m engine`. It opens no port.
- A new top-level package must be copied in `Dockerfile`, or the container fails to import it.
- Never run the container and `python -m engine` at the same time on one database. Only one engine may run.
- If your task changes how this subsystem runs, update this file in the same pull request.

## Updating this file

Add folder-wide rules here as the team learns them, but only after asking your teammate. How to check and propose a rule is in "Updating the CLAUDE.md files" in [../CLAUDE.md](../CLAUDE.md).
