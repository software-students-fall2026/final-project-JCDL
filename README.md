# Blob Evolution

A population of little creatures that evolves by popular vote. Each blob is drawn from its genes: colour, size, eyes, legs and spikes. Visitors click the blobs they like. On a timer, the least loved blobs die and the most loved ones breed, with small random mutations. Over many generations, the crowd breeds its own species.

## Team

- [Carina Ilie](https://github.com/carinutza)
- [Abubakar Diallo](https://github.com/Dialloni)
- [Julian Leitersdorf](https://github.com/Jrleitersdorf)
- [Leonid (Leo) Gurevich](https://github.com/Leonid2004)

## Subsystems

| Subsystem | Folder | What it does |
|---|---|---|
| Web app | `web-app/` | Flask site. Shows the living blobs, lets visitors love them, shows past generations. |
| Evolution engine | `evolution-engine/` | Python program on a timer. Kills the least loved blobs and breeds the most loved. |
| Database | none (official `mongo` image) | Stores the blobs. The two services only communicate through it. |

## Data contract

Both services must follow this exactly.

A document in the `blobs` collection, one for every blob ever born:

```text
{
  "generation": 7,
  "genes": {"hue": 210, "size": 64, "eyes": 3, "legs": 4, "spikes": 0},
  "parents": [id of parent 1, id of parent 2],
  "loves": 5,
  "alive": true,
  "born_at": time of birth (UTC)
}
```

`generation` is the generation the blob was born in. `parents` is an empty list for blobs in generation 1.

| Gene | Range (whole numbers) | What it draws |
|---|---|---|
| `hue` | 0 to 359 | Body colour |
| `size` | 30 to 100 | Body size |
| `eyes` | 1 to 5 | Number of eyes |
| `legs` | 0 to 8 | Number of legs |
| `spikes` | 0 to 12 | Number of spikes |

A document in the `generations` collection, one per generation, written by the engine:

```text
{
  "number": 8,
  "started_at": time the generation began (UTC),
  "blob_ids": [ids of the blobs alive in this generation],
  "average_genes": {"hue": 201.5, "size": 61.2, "eyes": 2.9, "legs": 3.8, "spikes": 1.1}
}
```

The web app reads the document with the highest `number` to get the current generation. The countdown is `started_at` plus `EVOLVE_EVERY_SECONDS`.

One evolution step, run by the engine every `EVOLVE_EVERY_SECONDS`:

1. Take the living blobs and sort them by `loves`. Ties are broken at random.
2. The bottom half die: `alive` becomes `false`.
3. The top half survive and have children until the population is back to `POPULATION_SIZE`. Each child has two different random survivors as parents and takes each gene from one of them.
4. Each gene of a child has a 10% chance to mutate by a small amount, staying inside its range.
5. `loves` is set back to 0 on the survivors.
6. A new `generations` document is saved with the next number.

Who writes what: the web app only adds 1 to `loves`. The engine creates blobs, sets `alive`, resets `loves`, and writes `generations`.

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
To run the app locally, start the two services in two terminals:

```bash
cd evolution-engine
pipenv run python engine.py
```

```bash
cd web-app
pipenv run flask run --port 5001
```

Then open http://localhost:5001. To watch evolution quickly, set `EVOLVE_EVERY_SECONDS=30` in `.env` before starting both.

## My status page

See your own agent work at a glance (who you are comes from your git name and `gh` login):

```bash
python3 tools/team-status/status.py
```

It opens a local page with six tabs: Working now, Waiting on you, Red checks, Amber checks, Transcripts on GitHub and Open PRs. Finished items fold away. Needs Python 3 and the `gh` CLI (`gh auth login`). It only reads; press Ctrl+C to stop it. Details in [tools/team-status/README.md](tools/team-status/README.md).
