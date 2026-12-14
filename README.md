# Blob God

[![web-app](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/web-app.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/web-app.yml)
[![evolution-engine](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/evolution-engine.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/final-project-JCDL/actions/workflows/evolution-engine.yml)

A god game about a tiny world of slimes. You raise a bloodline of blobs at home in the Meadow, breed them, show them love, and send them on risky expeditions from which they may come back stronger, come back with a mate, or not come back at all. Each generation is a little different from the last.

This repository is the class version: a small, playable slice of the game. The plan and rules live in [docs/](docs/README.md).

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

## Automated checks

Each service has its own GitHub Actions workflow: [web-app.yml](.github/workflows/web-app.yml) and [evolution-engine.yml](.github/workflows/evolution-engine.yml). Both run on every push and pull request to `main`. They check the code with black and pylint, run the tests, which must cover at least 80% of the code, and build the Docker image. The badges at the top show the latest result on `main`.

## Documentation

Start with [docs/README.md](docs/README.md), which explains what each document is for. The shapes of the stored data, which both services must follow exactly, are in [docs/data-contract.md](docs/data-contract.md).

People and AI agents working on this repository follow [CLAUDE.md](CLAUDE.md) and [instructions-agentic.md](instructions-agentic.md).

## Development setup

Requirements: Docker Desktop (open and running), Python 3.12, pipenv.

```bash
cp env.example .env
docker compose up -d mongodb

cd web-app
pipenv sync --dev
cd ../evolution-engine
pipenv sync --dev
```

Run tests inside either folder with `pipenv run pytest`. Before pushing, run `pipenv run black .` in the folder you changed.

Instructions for running the app will be added here once the first version is built.
