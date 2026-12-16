# Architecture

How the system is built and deployed. Settled content only. Agents build from this file.

## Three containers

| Container | Folder | What it does |
|---|---|---|
| Web app | `web-app/` | A Flask site. It handles accounts, shows a player their world, and turns each thing the player does into a request. |
| Evolution engine | `evolution-engine/` | A Python worker with no web interface. It wakes up on a timer, handles the waiting requests, and moves every active world forward in time. |
| MongoDB | none | The official `mongo` image, with its data on a volume so it survives restarts. |

## They talk only through MongoDB

```
 browser ──► web app ──► MongoDB ◄── evolution engine
```

The web app and the engine never call each other. Everything one needs to tell the other goes through the database:

- The web app adds player requests to the `actions` collection and reads game state to draw the screen.
- The engine reads those requests, decides what happens, and is the only writer of game state.

Both services follow this split in their code, and tests check parts of it. In the class version both services connect to MongoDB with the same connection and no separate logins, so MongoDB does not enforce the split itself. Giving each service its own login, able to write only to the collections it owns, is planned. The full table is in the data contract.

The exact shape of every collection is in [data-contract.md](data-contract.md). That file is the interface between the two services, so a change to it merges before any code that depends on it.

This keeps the two services independent. Each can be built, tested and deployed without the other running, and each has its own Dockerfile, its own tests and its own pipeline.

## Deployment

All three containers run on one DigitalOcean Droplet, started by the same `docker compose` setup used on a developer's machine.

- Each custom service has its own GitHub Actions workflow. On a push or pull request to `main` it builds, lints and tests the service. On a merge to `main` it also pushes the image to Docker Hub and updates the Droplet over SSH.
- Only the web app is reachable from the internet. MongoDB is reachable only by the other two containers.
- Settings come from environment variables, listed in [`env.example`](../env.example). Real values and all credentials are GitHub Actions secrets, entered by a person.
