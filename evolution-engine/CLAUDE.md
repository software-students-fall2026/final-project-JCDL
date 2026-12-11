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
| Run | Not available yet. See below. |

`pipenv run pytest` fails under 80% coverage, so it fails until this subsystem has code and tests. Tests use `mongomock`, never a real database.

## MongoDB

- Write only the fields [../docs/data-contract.md](../docs/data-contract.md) assigns to this subsystem, and read the rest.
- Never import from or call the other subsystem. MongoDB is the only link.
- Read connection details from the environment, never hard-code them. The variable names are in `../env.example`.

## This file is incomplete

The first version of this subsystem is not built yet, so there is no run command and no `Dockerfile`. If your task builds or changes how this subsystem runs, add the run command and anything the next agent needs to this file in the same pull request, and tell your teammate that you did.

## Updating this file

Add folder-wide rules here as the team learns them, but only after asking your teammate. How to check and propose a rule is in "Updating the CLAUDE.md files" in [../CLAUDE.md](../CLAUDE.md).
