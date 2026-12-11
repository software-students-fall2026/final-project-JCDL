# Data contract

Every MongoDB collection, who writes each field, and the allowed values. MongoDB is the only link between the web app and the evolution engine, so this file is their shared interface. Agents build from this file.

It stores what [game-spec.md](game-spec.md) settles and nothing more. A change to this file merges in its own pull request before any code that depends on it.

## The one rule

**The web app asks. The engine decides.**

- The web app writes to two collections only: it creates `users`, and it adds requests to `actions`.
- The engine is the only writer of `worlds`, `blobs` and `expeditions`. It reads `actions` in the order they were made, applies or rejects each one, and records the result.
- The web app reads everything it needs to draw the game, and never changes game state directly. Giving love, naming a blob and every other player move goes through `actions`.

So no field has two writers, and work on one service cannot corrupt what the other one owns.

## Collections

| Collection | One document per | Written by |
|---|---|---|
| `users` | account | web app |
| `worlds` | world | engine |
| `blobs` | blob, living or dead | engine |
| `expeditions` | expedition, running or finished | engine |
| `actions` | player request | web app adds, engine marks the result |
| `config` | game (a single document) | seeded once, then read-only |

In the tables below, "W" means the web app writes the field and "E" means the engine does. Times are UTC datetimes. An id is a MongoDB `ObjectId`.

### `users`

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | W | |
| `username` | string | W | Unique |
| `password_hash` | string | W | Never the password itself |
| `created_at` | time | W | |

A user's world is found by `worlds.user_id`. Nothing about the game is stored here.

### `worlds`

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `user_id` | id | E | The owner. At most one world per user has status `active` |
| `status` | enum | E | World status |
| `created_at` | time | E | |
| `ended_at` | time or null | E | Set when the last blob dies |
| `last_tick_at` | time | E | How far the engine has moved this world forward |
| `love_pool` | number | E | Love the player can spend right now |
| `love_cap` | number | E | The most the pool can hold |
| `deity_points` | number | E | |
| `capacity` | number | E | How many living blobs the Meadow has room for |
| `open_biomes` | list of enum | E | Biomes |
| `generation` | number | E | The highest generation born so far |
| `achievements` | list of object | E | Each has a `key` and the time it was earned. The player can see them |

### `blobs`

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `world_id` | id | E | |
| `name` | string | E | An automatic name at birth, replaced when the player names the blob |
| `origin` | enum | E | Blob origin |
| `parents` | list of id | E | Two for a blob born in the world, empty otherwise |
| `generation` | number | E | |
| `genes` | object | E | `hue`, `eyes`, `pattern`, `sheen` |
| `base` | object | E | `strength`, `speed`, `health`, `stamina`. Every blob has all four |
| `evolved` | object | E | Any of `evasion`, `heat_resistance`, `poison_resistance`, `physical_resistance`, `regen`. **Only the ones the blob has.** A missing key means the blob lacks that stat, never zero |
| `hidden` | object | E | `luck`, `talent`, `fertility`. **The web app must never send these to the browser** |
| `age` | number | E | Stored, not worked out from the birth time, because a Beloved blob at home stops ageing |
| `life_stage` | enum | E | Life stage |
| `health_now` | number | E | Health left, from 0 up to `base.health` |
| `fatigue` | number | E | |
| `love` | number | E | The blob's current, fading love |
| `love_level` | enum | E | Love level. `beloved` is set only by a `make_beloved` action |
| `rank` | enum | E | Rank |
| `location` | enum | E | Location |
| `expedition_id` | id or null | E | The running expedition, when the blob is away |
| `friends` | list of id | E | Other blobs in the same world. Friendship goes both ways, so each blob lists the other |
| `times_bred` | number | E | |
| `last_bred_at` | time or null | E | |
| `born_at` | time | E | For a founder or a wild blob, when it joined the world |
| `alive` | boolean | E | |
| `died_at` | time or null | E | |
| `death_cause` | enum or null | E | Death cause |

Stat values in `base` and `evolved` are the blob's values right now, with its age already counted in. Dead blobs are kept, because the family tree shows them.

### `expeditions`

**Provisional.** The whole collection may change once the expedition model is settled (see [ideas/expeditions.md](ideas/expeditions.md)). Build against it only for the parts the game spec settles: who went, where, and how it ended.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `world_id` | id | E | |
| `blob_id` | id | E | |
| `biome` | enum | E | Biome |
| `status` | enum | E | Expedition status |
| `checkpoint` | number | E | The last checkpoint reached. 0 means none yet |
| `started_at` | time | E | |
| `ended_at` | time or null | E | |
| `outcome` | enum or null | E | How the trip ended. Null while running |
| `gains` | object | E | Stat name to amount gained, for the report the player sees |
| `breakthroughs` | number | E | How many breakthroughs the blob had on this trip |
| `wild_blob_id` | id or null | E | The wild blob that came home, for a `wild_mate` outcome |

### `actions`

The queue of player requests. The web app adds a document and never touches it again. The engine never adds one.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | W | |
| `user_id` | id | W | Who asked |
| `world_id` | id or null | W | Null only for `create_world` |
| `type` | enum | W | Action type |
| `payload` | object | W | Depends on the type, see below |
| `created_at` | time | W | The engine handles actions in this order |
| `status` | enum | W then E | Action status. The web app always writes `pending` |
| `reason` | string or null | E | Why it was rejected, in words the player can read |
| `handled_at` | time or null | E | |

| Action type | Payload | What the player is asking |
|---|---|---|
| `create_world` | none | Start a world. Rejected if the user has an active one |
| `give_love` | `blob_id`, `amount` | Spend love from the pool on a blob |
| `name_blob` | `blob_id`, `name` | Name or rename a blob |
| `send_expedition` | `blob_id`, `biome` | Send a blob at home into an open biome |
| `matchmake` | `blob_a`, `blob_b` | Have two adult blobs at home breed |
| `open_biome` | `biome` | Spend deity points to open a biome |
| `expand_meadow` | none | Spend deity points on more room |
| `raise_love_cap` | none | Spend deity points on a bigger love pool |
| `make_beloved` | `blob_id` | Spend deity points to make a Loved blob Beloved |

The web app checks that a request is well formed and belongs to the logged-in user. The engine checks the game rules (enough love, enough deity points, room in the Meadow, the blob is at home and alive) and is the only judge of them.

### `config`

A single document with `_id: "config"`. It holds every tuning number in the game, so the pace can be changed without changing code. The engine creates it with default values if it is missing. After that both services only read it.

This file lists which groups of values exist. The values themselves are not part of the contract.

| Group | What it tunes |
|---|---|
| `time` | How fast the world moves, and the cap on time away |
| `life` | How long a blob lives and how long each life stage lasts |
| `love` | The starting cap, how fast the pool refills, how fast love fades, where each love level starts |
| `breeding` | How often blobs pair, the rest between, how many times in a life, how many children, and the odds of blend, throwback and big mutation |
| `meadow` | The starting capacity, and the size and cost of each expansion |
| `deity` | What each achievement pays and what each purchase costs |
| `expeditions` | **Provisional.** Everything about biomes, checkpoints and odds |

The lists of activity lines shown next to a blob's location are not game state. They live with the web app's own files, not in the database.

## Enums

Stored as lowercase strings, exactly as written here.

| Enum | Values |
|---|---|
| World status | `active`, `ended` |
| Blob origin | `founder`, `born`, `wild` |
| Life stage | `child`, `adult`, `elder` |
| Love level | `stranger`, `liked`, `cared_for`, `loved`, `beloved` |
| Rank | `rookie`, `experienced`, `professional`, `hardened`, `veteran`, `master`, `grandmaster` |
| Location | `home`, `travelling`, `resting` |
| Death cause | `old_age`, `expedition` |
| Biome | `whispering_woods`, `sunscorch_desert` |
| Expedition status | `running`, `finished` |
| Outcome | `died`, `came_home`, `turned_back`, `wild_mate` |
| Action type | the nine in the table above |
| Action status | `pending`, `done`, `rejected` |

## Environment variables

Listed in [`env.example`](../env.example). These are deployment settings. Game tuning belongs in `config`, not here.

| Variable | Used by | What it is |
|---|---|---|
| `MONGO_URI` | both | Where MongoDB is |
| `MONGO_DBNAME` | both | The database name |
| `SECRET_KEY` | web app | Signs login sessions |
| `TICK_SECONDS` | engine | How often the engine wakes up to move worlds forward and handle actions |
