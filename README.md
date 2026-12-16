# Blob God

[![web-app](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/web-app.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/web-app.yml)
[![evolution-engine](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/evolution-engine.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/evolution-engine.yml)

A god game about a tiny world of slimes. You raise a bloodline of blobs at home in the Meadow, breed them, show them love, and send them on risky expeditions from which they may come back stronger, or not come back at all. Each generation is a little different from the last.

This repository is the class version: a small, playable slice of the game. The rules and plans live in [docs/](docs/README.md).

**Play it:** http://159.65.40.34

## Team

- [Carina Ilie](https://github.com/carinutza)
- [Abubakar Diallo](https://github.com/Dialloni)
- [Julian Leitersdorf](https://github.com/Jrleitersdorf)
- [Leonid (Leo) Gurevich](https://github.com/Leonid2004)

## Subsystems

| Subsystem | Folder | What it does |
|---|---|---|
| Web app | `web-app/` | Flask site. Shows a player their world and takes their actions. |
| Evolution engine | `evolution-engine/` | Python worker. Moves each world forward in time: ageing, breeding and expeditions. |
| Database | none (official `mongo` image) | Stores the worlds. The two services only communicate through it. |

The `sandbox/` folder is a developer-only tool for tuning the game's balance. It is not one of the three subsystems and is not in any Docker image. See [sandbox/README.md](sandbox/README.md).

## Automated checks

Each service has its own GitHub Actions workflow: [web-app.yml](.github/workflows/web-app.yml) and [evolution-engine.yml](.github/workflows/evolution-engine.yml). Both run on every push and pull request to `main`. They check the code with black and pylint, run the tests, which must cover at least 80% of the code, and build the Docker image. The badges at the top show the latest result on `main`.

## Container images

- Web app: [diallo24/blob-god-web-app](https://hub.docker.com/r/diallo24/blob-god-web-app)
- Evolution engine: [diallo24/blob-god-evolution-engine](https://hub.docker.com/r/diallo24/blob-god-evolution-engine)

Each merge to `main` publishes a new version of both, then updates the live game on our DigitalOcean Droplet.

## Documentation

Start with [docs/README.md](docs/README.md), which explains what each document is for. The shapes of the stored data, which both services must follow exactly, are in [docs/data-contract.md](docs/data-contract.md).

People and AI agents working on this repository follow [CLAUDE.md](CLAUDE.md) and [instructions-agentic.md](instructions-agentic.md).

How we used AI agents, and what we learned, is in [ai/report.md](ai/report.md).

## Run the game

You need [Git](https://git-scm.com/downloads) and [Docker Desktop](https://www.docker.com/products/docker-desktop/), open and running. The steps are the same on macOS, Windows and Linux. On Windows, use PowerShell or Git Bash.

1. Get the code:

   ```bash
   git clone https://github.com/software-students-fall2026/final-project-JCDL.git
   cd final-project-JCDL
   ```

2. Create your settings file:

   ```bash
   cp env.example .env
   ```

   Open `.env` and replace `change-me` after `SECRET_KEY=` with a long random value of your own. The other settings can stay as they are.

3. Start all three services. The first time takes a few minutes:

   ```bash
   docker compose up --build
   ```

4. Open <http://localhost:5001> and sign up. The engine makes your world a few seconds later.

Press `Ctrl+C` to stop. Your worlds are kept for next time. To delete them and start fresh, run `docker compose down -v`.

If MongoDB does not start because port 27017 is already in use, another MongoDB is running on your computer. Stop it and try again.

### Settings

They live in `.env`, which is never committed. [env.example](env.example) is the copy with example values.

| Setting | What it is |
|---|---|
| `SECRET_KEY` | Signs the login sessions. Required. Use a long random value and keep it private. |
| `SESSION_COOKIE_SECURE` | Set to `true` only when the site is served over HTTPS, so the login cookie is sent over HTTPS alone. Leave it `false` otherwise, or logging in stops working. |
| `MONGO_DBNAME` | The name of the database. |
| `TICK_SECONDS` | How many seconds the engine waits between updates of the worlds. |
| `MONGO_URI` | Where MongoDB is, when you run a service without Docker. Docker Compose ignores it. |
| `DOCKERHUB_USERNAME` | The Docker Hub account the images are published under. Leave it empty to build them on your computer. |

### Starter data

There is none to import. The engine stores the game's default numbers the first time it runs, and every new world starts with four blobs.

## Development setup

To work on the code you also need Python 3.12 and [pipenv](https://pipenv.pypa.io/). Create `.env` as above, then start only the database and install both services:

```bash
docker compose up -d mongodb

cd web-app
pipenv sync --dev
cd ../evolution-engine
pipenv sync --dev
```

Run the two services without Docker, each in its own terminal, starting from the repository root:

```bash
cd evolution-engine
pipenv run python -m engine
```

```bash
cd web-app
pipenv run flask --app app run --port 5001
```

Then open <http://localhost:5001>. Only one engine may run at a time, so stop the Docker version first.

Run tests inside either folder with `pipenv run pytest`. Before pushing, run `pipenv run black .` in the folder you changed.
