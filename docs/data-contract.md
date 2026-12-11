# Data contract

Every MongoDB collection, who writes each field, and the allowed values. MongoDB is the only link between the web app and the evolution engine, so this file is their shared interface. Agents build from this file.

It stores what [game-spec.md](game-spec.md) settles and nothing more. A change to this file merges in its own pull request before any code that depends on it.

## The one rule

**The web app asks. The engine decides.**

- The web app writes to two collections only: it creates `users`, and it adds requests to `actions`.
- The engine is the only writer of `worlds`, `blobs` and `expeditions`. It reads `actions` in the order they were made, applies or rejects each one, and records the result.
- The web app reads everything it needs to draw the game, and never changes game state directly. Giving love, naming a blob and every other player move goes through `actions`.

So no field has two writers, and work on one service cannot corrupt what the other one owns.

## Where each part of the spec is stored

| Game spec section | Stored in |
|---|---|
| 2. The world | `users`, `worlds` |
| 3 to 5. A blob, stats, states | `blobs` |
| 6. Life at home | `blobs.friends`. Activities are not stored |
| 7. Life and death | `blobs.age`, `life_stage`, `alive`, `died_at`, `death_cause` |
| 8. Love | `worlds.love_pool`, `love_cap`; `blobs.love`, `love_level` |
| 9. Breeding | `blobs.parents`, `generation`, `times_bred`, `last_bred_at`, `found_by` |
| 10. Ranks | `blobs.rank` |
| 11. Deity points | `worlds.deity_points`, `achievements`, and the purchase counts |
| 12. Expeditions | `expeditions` (provisional) |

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
| `capacity` | number | E | How many living blobs the Meadow has room for. Blobs away on expeditions count |
| `meadow_expansions` | number | E | How many times the Meadow has been expanded. Each one costs more than the last |
| `love_cap_raises` | number | E | How many times the love cap has been raised |
| `open_biomes` | list of enum | E | Biomes |
| `generation` | number | E | The highest generation born so far |
| `achievements` | list of object | E | One entry each time an achievement is earned, see below. The player can see them |
| `seed` | number | E | Starts the world's random numbers, so a test can repeat an exact result |

Each entry in `achievements` has:

| Field | Type | Notes |
|---|---|---|
| `key` | enum | Achievement |
| `item` | string or number or null | Which one, for an achievement earned once per item. Null otherwise |
| `earned_at` | time | |

| Achievement key | `item` | Earned |
|---|---|---|
| `new_generation` | the generation number | Every time. Every fifth pays more |
| `checkpoint_cleared` | biome and checkpoint, such as `whispering_woods:2` | Once per checkpoint |
| `biome_cleared` | the biome | Once per biome |
| `evolved_stat` | the stat's key | Once per evolved stat |
| `rank_reached` | the rank | Once per rank |
| `first_wild_mate` | null | Once |
| `first_beloved` | null | Once |
| `first_big_mutation` | null | Once |
| `first_old_age_death` | null | Once |
| `all_evolved_stats` | null | Once |
| `meadow_full` | null | Once |

### `blobs`

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `world_id` | id | E | |
| `name` | string | E | An automatic name at birth, replaced when the player names the blob |
| `origin` | enum | E | Blob origin |
| `parents` | list of id | E | Two for a blob born in the world, empty otherwise |
| `found_by` | id or null | E | For a wild blob, the blob that found it. The two pair up at home |
| `generation` | number | E | |
| `genes` | object | E | `hue`, `eyes`, `pattern`, `sheen` |
| `base` | object | E | `strength`, `speed`, `health`, `stamina`. Every blob has all four. Full-grown values |
| `evolved` | object | E | Any of `evasion`, `heat_resistance`, `poison_resistance`, `physical_resistance`, `regen`. **Only the ones the blob has.** A missing key means the blob lacks that stat, never zero. Full-grown values |
| `stats_now` | object | E | Every stat in `base` and `evolved` with the blob's age counted in. **This is what the player sees and what an expedition uses** |
| `hidden` | object | E | `luck`, `talent`, `fertility`. **The web app must never send these to the browser.** `fertility` is the adult value, and counts as zero while the blob is a child |
| `age` | number | E | Stored, not worked out from the birth time, because a Beloved blob at home stops ageing |
| `life_stage` | enum | E | Life stage |
| `health_now` | number | E | Health left, from 0 up to `stats_now.health` |
| `fatigue` | number | E | |
| `love` | number | E | The blob's current, fading love |
| `love_level` | enum | E | Love level. `beloved` is set only by a `make_beloved` action |
| `rank` | enum | E | Rank |
| `location` | enum | E | Location |
| `expedition_id` | id or null | E | The running expedition, when the blob is away |
| `friends` | list of id | E | Other living blobs in the same world. Friendship goes both ways, so each blob lists the other. The engine removes an entry from both when a friendship ends or a friend dies |
| `times_bred` | number | E | A Matchmake counts |
| `last_bred_at` | time or null | E | |
| `born_at` | time | E | For a founder or a wild blob, when it joined the world |
| `alive` | boolean | E | |
| `died_at` | time or null | E | |
| `death_cause` | enum or null | E | Death cause |

`base` and `evolved` hold what the blob's stats are at full strength, as an adult. Inheritance and growth work on these. `stats_now` is the same stats as they are today: lower for a child or an elder, equal for an adult. The engine keeps it up to date, so the web app never works out the age curve itself.

Dead blobs are kept, because the family tree shows them.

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
| `log` | list of object | E | One entry per checkpoint reached, in order: `checkpoint`, `result` (Checkpoint result) and `gains` (stat name to amount gained). This is the report the player sees. A blob can have a breakthrough and carry on, so a log can hold several |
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

## Not stored

- **Activities at home and the activity lines.** They are for show and change no rule, so the web app picks and animates them itself. The lists of lines live with the web app's own files.
- **A blob's size.** The web app draws it from `age`.
- **Pairs.** Two blobs pair, breed and are done. Only `times_bred` and `last_bred_at` remember it.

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
| Checkpoint result | `died`, `grew`, `breakthrough`, `wild_mate` |
| Achievement | the eleven keys in the table under `worlds` |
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
