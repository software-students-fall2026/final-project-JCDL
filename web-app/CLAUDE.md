# web-app

The Flask web app. It serves the game pages to the player's browser, handles sign-in, and reads and writes game state in MongoDB. What it must do is in [../docs/game-spec.md](../docs/game-spec.md). The repository-wide rules are in [../CLAUDE.md](../CLAUDE.md) and are not repeated here.

## Commands

Run these from inside `web-app/`.

| To | Run |
|---|---|
| Install | `pipenv sync --dev` |
| Test with coverage | `pipenv run pytest` |
| Run one test | `pipenv run pytest tests/test_file.py::test_name` |
| Test the page scripts | `node --test tests/js/*.test.js` (Node's own runner, no packages; CI runs it after `pytest`) |
| Format | `pipenv run black .` |
| Lint | `pipenv run pylint $(git ls-files '*.py')` |
| Run locally | Start MongoDB with `docker compose up -d mongodb` from the repository root, then `pipenv run flask --app app run`. Settings come from `.env`, see `../env.example` |
| Build the image | `docker build -t blob-god-web-app .` |
| Run the whole game in containers | `docker compose up --build` from the repository root, then open http://localhost:5001. Needs `.env` with `SECRET_KEY` set |

`pipenv run pytest` fails under 80% coverage, so it fails until this subsystem has code and tests. Tests use `mongomock`, never a real database.

## MongoDB

- Write only the fields [../docs/data-contract.md](../docs/data-contract.md) assigns to this subsystem, and read the rest.
- Never import from or call the other subsystem. MongoDB is the only link.
- Read connection details from the environment, never hard-code them. The variable names are in `../env.example`.

## Layout

- `app/__init__.py` holds `create_app()`. Tests pass `{"DB": <mongomock db>}` to it instead of connecting.
- `app/db.py` holds every write the web app makes to `actions`. Game state is only ever asked for through an action.
- Images, CSS and other files the pages use live in `static/` (served from `/static`). Pages follow the style guide in `../docs/design/`: painted meadow, Fredoka lettering, cream cards with an ink outline. Login and signup already do; the home page still has the older dark look.
- Julian's design canvas, <https://claude.ai/artifact/QTxodtgE1iNEPVpqMXze4Q>, is the beta design. An agent doing design work builds from its teammate's own copy of that canvas, with that teammate's edits, not from the original.
- Login sessions are signed cookies (`SECRET_KEY`). `g.user` never carries `password_hash`.

## Container

- `Dockerfile` installs from `Pipfile.lock` and serves the app with Gunicorn on port 8000. Flask's own server is only for running locally.
- A new top-level folder the app needs at run time must be copied in `Dockerfile`.
- If your task changes how this subsystem runs, update this file in the same pull request.

## Updating this file

Add folder-wide rules here as the team learns them, but only after asking your teammate. How to check and propose a rule is in "Updating the CLAUDE.md files" in [../CLAUDE.md](../CLAUDE.md).
