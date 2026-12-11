# Data contract

What is stored in MongoDB, who may write it, and what the values may be. MongoDB is the only link between the web app and the evolution engine, so this file is the interface between them. Agents build from this file.

This file is the single source of truth for what is stored. The rules of the game are in [game-spec.md](game-spec.md), and this file holds what those rules need. It can change, but only on purpose: a change is made for a feature that needs it, in its own pull request, and merges before any code that depends on it.

**Contents**

1. [The one rule](#1-the-one-rule)
2. [Database roles](#2-database-roles)
3. [Conventions](#3-conventions)
4. [Collections](#4-collections): [`users`](#users), [`worlds`](#worlds), [`blobs`](#blobs), [`expeditions`](#expeditions), [`events`](#events), [`actions`](#actions), [`config`](#config)
5. [What the browser must never receive](#5-what-the-browser-must-never-receive)
6. [What is not stored](#6-what-is-not-stored)
7. [Enums](#7-enums)
8. [Where each part of the spec is stored](#8-where-each-part-of-the-spec-is-stored)
9. [Provisional parts](#9-provisional-parts)
10. [Environment variables](#10-environment-variables)

## 1. The one rule

**The web app asks. The engine decides.**

- The **web app** owns accounts. It creates and updates `users`, and it adds the player's requests to `actions`. It reads everything else to draw the game.
- The **engine** owns the game. It is the only writer of `worlds`, `blobs`, `expeditions` and `events`. It takes requests from `actions` in the order they were made, applies or rejects each one, and records the result.
- Every player move goes through `actions`: giving love, naming a blob, sending an expedition, spending deity points. The web app never changes game state directly, even for something as small as a name.

So every field has exactly one writer, and work on one service cannot corrupt what the other one owns.

## 2. Database roles

The rule above is enforced by MongoDB itself, not only by this file. Each service connects as its own database user, and each user can do only what this table allows.

| Collection | Web app | Engine |
|---|---|---|
| `users` | read, insert, update, delete | read |
| `worlds` | read | read, insert, update, delete |
| `blobs` | read | read, insert, update, delete |
| `expeditions` | read | read, insert, update, delete |
| `events` | read | read, insert, delete |
| `actions` | read, insert | read, update, delete |
| `config` | read | read, insert |

- Delete rights exist for one purpose only: a player deleting their account (see [`actions`](#actions)). Nothing else is ever deleted.
- The engine can only insert `config` and `events`, never update them. The config is seeded once and then left alone, and an event is a record of something that happened.
- A third user, the database administrator, exists for setup and for people fixing things by hand. No service uses it.
- On a developer's machine and in tests, a service may connect without these users. The rule still holds there, kept by the code and by this file.

## 3. Conventions

- **Ids** are MongoDB `ObjectId` values, except in `config`.
- **Times** are UTC datetimes.
- **Enums** are lowercase strings, exactly as listed in [Enums](#7-enums).
- **Null and missing.** A field in a table below is always present. When it has no value it is `null`. The one exception is `blobs.evolved`, where a missing key has a meaning.
- **Nothing is deleted while an account exists.** Dead blobs, ended worlds, finished expeditions, events and handled actions all stay. The family tree and the player's history need them. When a player deletes their account, everything of theirs goes.
- **Numbers are plain numbers.** How big a stat can be, how much love a blob can hold and every other limit is tuning, and lives in `config`.
- **"By"** in the tables below says who writes the field: **W** for the web app, **E** for the engine.

## 4. Collections

| Collection | One document per | Written by |
|---|---|---|
| [`users`](#users) | account | web app |
| [`worlds`](#worlds) | world, active or ended | engine |
| [`blobs`](#blobs) | blob, living or dead | engine |
| [`expeditions`](#expeditions) | expedition, running or finished | engine |
| [`events`](#events) | thing that happened in a world | engine |
| [`actions`](#actions) | player request | web app adds, engine records the result |
| [`config`](#config) | game (a single document) | engine, once |

How they point at each other:

```
users ◄── worlds ◄── blobs ◄──► expeditions
  ▲          ▲  ▲
  │          │  └── events
  └── actions ┘
```

A world belongs to one user. A blob, an expedition and an event belong to one world. An action names the user who asked and the world it is about.

### `users`

An account. Nothing about the game is stored here.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | W | |
| `username` | string | W | Unique |
| `password_hash` | string | W | Never the password itself |
| `created_at` | time | W | |
| `last_seen_at` | time | W | Updated when the player loads their world. The engine reads it to apply the cap on time away |

**Indexes:** `username`, unique.

### `worlds`

One world. A user's current world is the one with their `user_id` and status `active`. Older, ended worlds stay.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `user_id` | id | E | The owner. At most one world per user is `active` |
| `status` | enum | E | World status |
| `created_at` | time | E | |
| `ended_at` | time or null | E | Set when the last blob dies |
| `last_tick_at` | time | E | How far the engine has moved this world forward. It stops moving once the player has been away longer than the cap |
| `seed` | number | E | Starts the world's random numbers, so a test can repeat an exact result |
| `step` | number | E | How many steps the engine has moved this world forward. With `seed`, it fixes the random numbers of every step, so no roll is ever repeated or skipped |
| `generation` | number | E | The highest generation born so far |

Love and deity points:

| Field | Type | By | Notes |
|---|---|---|---|
| `love_pool` | number | E | Love the player can spend right now |
| `love_cap` | number | E | The most the pool can hold |
| `love_cap_raises` | number | E | How many times the cap has been raised |
| `deity_points` | number | E | |
| `open_biomes` | list of enum | E | Biomes. A new world has only `whispering_woods` |
| `achievements` | list of object | E | One entry each time an achievement is earned, see below |

The Meadow:

| Field | Type | By | Notes |
|---|---|---|---|
| `capacity` | number | E | How many living blobs the Meadow has room for. Blobs away on expeditions count |
| `meadow_expansions` | number | E | How many times it has been expanded. Each one adds more room and costs more than the last |

**Each entry in `achievements`:**

| Field | Type | Notes |
|---|---|---|
| `key` | enum | Achievement |
| `item` | string, number or null | Which one, for an achievement earned once per item. Null otherwise |
| `points` | number | The deity points it paid, kept so that later tuning does not change the past |
| `earned_at` | time | |

| Achievement key | `item` | How often |
|---|---|---|
| `new_generation` | the generation number | Every new generation. Every fifth pays more |
| `checkpoint_cleared` | biome and checkpoint, such as `whispering_woods:2` | Once per checkpoint |
| `biome_cleared` | the biome | Once per biome |
| `evolved_stat` | the stat's key, such as `regen` | Once per evolved stat |
| `rank_reached` | the rank | Once per rank |
| `first_wild_mate` | null | Once |
| `first_beloved` | null | Once |
| `first_big_mutation` | null | Once |
| `first_old_age_death` | null | Once |
| `all_evolved_stats` | null | Once |
| `meadow_full` | null | Once |

**Indexes:** `user_id` with `status`.

### `blobs`

One blob, from the moment it joins the world. It stays after it dies.

**Who it is.** Set once, apart from the name.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `world_id` | id | E | |
| `name` | string | E | An automatic name at first, replaced when the player names the blob. The player can name or rename a blob only while it is a child |
| `named_by_player` | boolean | E | False while the blob still has its automatic name |
| `origin` | enum | E | Blob origin |
| `parents` | list of id | E | Two for a blob born in the world, empty for a founder or a wild blob |
| `found_by` | id or null | E | For a wild blob, the blob that found it. The two pair up at home |
| `generation` | number | E | 0 for a founder or a wild blob. For a blob born in the world, one more than its higher parent |
| `born_at` | time | E | For a founder or a wild blob, when it joined the world |
| `genes` | object | E | `hue`, `eyes`, `pattern`, `sheen` |
| `mutations` | list of string | E | The stat keys and gene keys that came from a big mutation at birth. Empty for most blobs. Hidden stats are left out when sent to the browser |

**Stats.** What it is capable of.

| Field | Type | By | Notes |
|---|---|---|---|
| `base` | object | E | `strength`, `speed`, `health`, `stamina`. Every blob has all four. Full-grown values |
| `evolved` | object | E | Any of `evasion`, `heat_resistance`, `poison_resistance`, `physical_resistance`, `regen`. **Only the ones the blob has.** A missing key means the blob lacks that stat, never zero. Full-grown values |
| `stats_now` | object | E | Every stat in `base` and `evolved`, with the blob's age counted in. **This is what the player sees and what an expedition uses** |
| `hidden` | object | E | `luck`, `talent`, `fertility`. Never sent to the browser. `fertility` is the adult value, and counts as zero while the blob is a child |

`base` and `evolved` hold the stats at full strength, as an adult. Growth and inheritance work on these. `stats_now` is the same stats as they are today: lower for a child or an elder, equal for an adult. The engine keeps it up to date, so the web app never works out the age curve itself.

**While a blob is away, its document is frozen.** The player learns how a trip went only when it is over. So during a trip the engine keeps everything the trip changes on the expedition: gains in its `log`, and the blob's health and fatigue in its own `health` and `fatigue`. On the blob it leaves `base`, `evolved`, `rank`, `health_now` and `fatigue` as they were when it left, and applies everything at once when the trip is over. For the trip's own rolls, the engine counts the blob's stats and rank together with what the log holds so far. Ageing, love and location are not frozen.

**States.** How it is right now.

| Field | Type | By | Notes |
|---|---|---|---|
| `age` | number | E | Stored, not worked out from `born_at`, because a Beloved blob at home stops ageing |
| `life_stage` | enum | E | Life stage |
| `health_now` | number | E | Health left, from 0 up to `stats_now.health`. Frozen while the blob is away |
| `fatigue` | number | E | From 0 up to `stats_now.stamina`. Frozen while the blob is away |
| `love` | number | E | The blob's current, fading love |
| `love_level` | enum | E | Love level. Love alone moves it between the first four. `beloved` is set only by a `make_beloved` action |
| `rank` | enum | E | Rank. A new blob is `rookie` |
| `location` | enum or null | E | Location. Null once the blob is dead |
| `expedition_id` | id or null | E | The running expedition, while the blob is away |

**Friends and breeding.**

| Field | Type | By | Notes |
|---|---|---|---|
| `friends` | list of id | E | Living blobs in the same world. Friendship goes both ways, so each blob lists the other. The engine removes the entry from both when a friendship ends or a friend dies, so a dead blob has none |
| `times_bred` | number | E | How many times it has had children. A Matchmake counts |
| `last_bred_at` | time or null | E | For the rest between |

**Death.**

| Field | Type | By | Notes |
|---|---|---|---|
| `alive` | boolean | E | |
| `died_at` | time or null | E | |
| `death_cause` | enum or null | E | Death cause |

**Indexes:** `world_id` with `alive`.

### `expeditions`

**Provisional.** One trip by one blob. The fields that record who went, where and how it ended are settled. The rest may change with the expedition model (see [Provisional parts](#9-provisional-parts)).

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `world_id` | id | E | |
| `blob_id` | id | E | |
| `biome` | enum | E | Biome |
| `status` | enum | E | Expedition status |
| `started_at` | time | E | |
| `ended_at` | time or null | E | |
| `checkpoint` | number | E | The last checkpoint reached, from 1 to 3. 0 before the first |
| `health` | number | E | The blob's health during the trip. It starts from the blob's `health_now` and is written back when the trip is over |
| `fatigue` | number | E | The blob's fatigue during the trip, kept the same way |
| `next_change_at` | time or null | E | When the blob next arrives at a checkpoint or sets off from one. Null once the trip is over. The engine needs it to carry a trip across wake-ups |
| `outcome` | enum or null | E | How the trip ended. Null while running |
| `wild_blob_id` | id or null | E | The wild blob that came home, for a `wild_mate` outcome |
| `log` | list of object | E | One entry per checkpoint reached, in order. This is the report the player reads when the trip is over |

**Each entry in `log`:**

| Field | Type | Notes |
|---|---|---|
| `checkpoint` | number | 1 to 3 |
| `result` | enum | Checkpoint result |
| `gains` | object | Stat key to amount gained. Includes a newly gained evolved stat |
| `at` | time | |

A blob that has a breakthrough carries on, so one log can hold several results. Whether the blob is travelling or resting right now is on the blob, in `location`.

**Indexes:** `world_id` with `status`; `blob_id`.

### `events`

The news of a world: one short entry each time something worth telling the player happens. The page uses it to show what changed since the player's last visit, by comparing `at` with `users.last_seen_at`. The engine adds entries and never changes them.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | E | |
| `world_id` | id | E | |
| `at` | time | E | |
| `type` | enum | E | Event type |
| `blob_ids` | list of id | E | The blobs it is about, in the order given below |
| `detail` | string or null | E | Extra information, see below |

| Event type | `blob_ids` | `detail` |
|---|---|---|
| `born` | the child, then its two parents | null |
| `grew_up` | the blob | its new life stage |
| `died` | the blob | the death cause |
| `befriended` | the two blobs | null |
| `friendship_ended` | the two blobs | null |
| `love_level_changed` | the blob | its new love level |
| `expedition_left` | the blob | the biome |
| `expedition_returned` | the blob, then the wild blob if there is one | the outcome |
| `rank_up` | the blob | its new rank |
| `evolved_stat_gained` | the blob | the stat's key |
| `achievement` | empty | the achievement key |
| `world_ended` | empty | null |

The web app writes the sentence the player reads. The engine stores only what happened.

For a blob that is away, the engine adds `rank_up`, `evolved_stat_gained` and `achievement` events only when the trip is over, because the player sees what happened on a trip only at its end. Achievements earned on a trip, and the deity points they pay, are added to the world at the same moment.

**Indexes:** `world_id` with `at`.

### `actions`

The queue of player requests. The web app adds a document and never touches it again. The engine never adds one.

| Field | Type | By | Notes |
|---|---|---|---|
| `_id` | id | W | |
| `user_id` | id | W | Who asked |
| `world_id` | id or null | W | Null for `create_world` and `delete_account` |
| `type` | enum | W | Action type |
| `payload` | object | W | Depends on the type, see below |
| `created_at` | time | W | The engine handles actions in this order |
| `status` | enum | W, then E | Action status. The web app always writes `pending` |
| `reason` | string or null | E | Why it was rejected, in words the player can read |
| `handled_at` | time or null | E | |

**The life of an action.** The web app adds it as `pending`. On its next wake-up the engine takes every pending action, oldest first. It checks the game rules and either applies the action and marks it `done`, or changes nothing and marks it `rejected` with a reason. The web app shows the result. Nothing happens at the moment the player clicks, so the page waits for the engine's next wake-up.

**Who checks what.** The web app checks that a request is well formed and comes from the logged-in user about their own world. The engine checks the game rules and is the only judge of them.

| Action type | Payload | What the player is asking | The engine rejects it when |
|---|---|---|---|
| `create_world` | none | Start a world with four founders | The user already has an active world |
| `give_love` | `blob_id`, `amount` | Spend love from the pool on a blob | The pool holds less than `amount`, or the blob is not at home |
| `name_blob` | `blob_id`, `name` | Name or rename a blob | The blob is not a child |
| `send_expedition` | `blob_id`, `biome` | Send a blob into a biome | The blob is not at home, or the biome is not open |
| `matchmake` | `blob_a`, `blob_b` | Have two blobs breed | Either is not an adult at home, either has no breedings left, the Meadow is full, or there are too few deity points. The rest between breedings does not apply |
| `open_biome` | `biome` | Open a biome | It is already open, or there are too few deity points |
| `expand_meadow` | none | Make more room | There are too few deity points |
| `raise_love_cap` | none | Raise the cap on the love pool | There are too few deity points |
| `make_beloved` | `blob_id` | Make a blob Beloved, for good | Its love level is not `loved`, or there are too few deity points |
| `delete_account` | none | Delete the account and everything in it | Never |

Every action is also rejected when the blob or world it names does not exist, does not belong to the user, or the world has ended.

**Deleting an account.** The web app adds a `delete_account` action and deletes the `users` document straight away, so the player is logged out and the username is free. The engine then deletes every world, blob, expedition, event and action that belonged to that user. This is the only time anything is deleted.

**Indexes:** `status` with `created_at`.

### `config`

A single document with `_id: "config"`. It holds every tuning number in the game, so the pace and balance can change without changing code. The engine creates it with default values if it is missing. After that, both services only read it.

This file lists which groups of values exist. The values themselves are not part of the contract.

| Group | What it tunes |
|---|---|
| `time` | How fast the world moves, and the cap on time away |
| `blobs` | The founders' starting stats, the range of each hidden stat, and how stats rise and fall with age |
| `life` | How long a blob lives and how long each life stage lasts |
| `love` | The starting cap, how fast the pool refills, how fast a blob's love fades, where each love level starts, and how much each level helps |
| `friends` | How readily blobs make friends, and how much friendship helps pairing |
| `breeding` | How often blobs pair, the rest between, how many times in a life, how many children, and the odds of blend, throwback and big mutation |
| `meadow` | The starting capacity, and the size and cost of each expansion |
| `deity` | What each achievement pays and what each purchase costs |
| `expeditions` | **Provisional.** Everything about biomes, checkpoints, fatigue, healing and odds |

## 5. What the browser must never receive

The web app can read every collection, so it must leave these out of anything it sends to a browser:

- **`blobs.hidden`**. The spec says hidden stats are never shown.
- **`worlds.seed`**. It would let a player predict results.
- **`users.password_hash`**.
- **The `log`, `health`, `fatigue` and `next_change_at` of a running expedition.** The player sees what happened only when the trip is over. Until then the page shows the blob's own document, which is frozen as it was when it left, and where the blob is now.
- **`worlds.step`**, for the same reason as the seed.
- **Hidden stat keys in `blobs.mutations`.**
- **Anything from another user's world.**

## 6. What is not stored

- **Activities at home and the activity lines.** They are for show and change no rule, so the web app picks and animates them itself. The lists of lines live with the web app's own files.
- **A blob's size.** The web app draws it from `age`.
- **Pairs.** Two blobs pair, breed and are done. Only `times_bred` and `last_bred_at` remember it.
- **Login sessions.** They are kept in signed cookies, not in the database.
- **The rules themselves.** Which checkpoint tests which stat, and how the odds work, live in `config` and the engine's code.

## 7. Enums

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
| Event type | `born`, `grew_up`, `died`, `befriended`, `friendship_ended`, `love_level_changed`, `expedition_left`, `expedition_returned`, `rank_up`, `evolved_stat_gained`, `achievement`, `world_ended` |
| Action type | `create_world`, `give_love`, `name_blob`, `send_expedition`, `matchmake`, `open_biome`, `expand_meadow`, `raise_love_cap`, `make_beloved`, `delete_account` |
| Action status | `pending`, `done`, `rejected` |
| Achievement | `new_generation`, `checkpoint_cleared`, `biome_cleared`, `evolved_stat`, `rank_reached`, `first_wild_mate`, `first_beloved`, `first_big_mutation`, `first_old_age_death`, `all_evolved_stats`, `meadow_full` |

Stat keys, used in `base`, `evolved`, `stats_now`, `hidden` and `gains`:

| Group | Keys |
|---|---|
| Base | `strength`, `speed`, `health`, `stamina` |
| Evolved | `evasion`, `heat_resistance`, `poison_resistance`, `physical_resistance`, `regen` |
| Hidden | `luck`, `talent`, `fertility` |

## 8. Where each part of the spec is stored

| Game spec section | Stored in |
|---|---|
| 2. The world | `users`, and the `delete_account` action; `worlds.status`, `capacity`, `last_tick_at`; `users.last_seen_at` for the cap on time away; `events` for what happened meanwhile |
| 3. A blob | `blobs.name`, `named_by_player`, `genes`, `parents`, `generation`, `origin` |
| 4. Stats | `blobs.base`, `evolved`, `stats_now`, `hidden` |
| 5. States | `blobs.age`, `life_stage`, `health_now`, `fatigue`, `love_level`, `rank`, `location` |
| 6. Life at home | `blobs.friends`. Activities are not stored |
| 7. Life and death | `blobs.age`, `life_stage`, `alive`, `died_at`, `death_cause` |
| 8. Love | `worlds.love_pool`, `love_cap`; `blobs.love`, `love_level` |
| 9. Breeding | `blobs.parents`, `found_by`, `mutations`, `times_bred`, `last_bred_at` |
| 10. Ranks | `blobs.rank` |
| 11. Deity points | `worlds.deity_points`, `achievements`, `open_biomes`, `love_cap_raises`, `meadow_expansions` |
| 12. Expeditions | `expeditions`; `blobs.location`, `expedition_id`; `worlds.seed`, `step` for repeatable results |

## 9. Provisional parts

The expedition model is not settled (see [ideas/expeditions.md](ideas/expeditions.md)). These parts of the contract may change when it is:

- The `expeditions` collection, apart from `world_id`, `blob_id`, `biome`, `status`, `started_at`, `ended_at` and `outcome`.
- The payload of `send_expedition`. It may gain a target checkpoint, if the player chooses how far a blob goes.
- The `expeditions` group in `config`.

One more thing is not decided: whether starting a world should go through `actions` at all. As written, a new player waits for the engine's next wake-up before the founders appear.

Everything else in this file is settled. Build against the provisional parts only as far as the game spec goes.

## 10. Environment variables

Listed in [`env.example`](../env.example). These are deployment settings. Game tuning belongs in `config`, not here.

| Variable | Used by | What it is |
|---|---|---|
| `MONGO_URI` | both | Where MongoDB is. In deployment each service has its own value, carrying its own database user (see [Database roles](#2-database-roles)) |
| `MONGO_DBNAME` | both | The database name. Give each working copy its own, so two people's tests never share data |
| `SECRET_KEY` | web app | Signs login sessions |
| `TICK_SECONDS` | engine | How often the engine wakes up to handle actions and move worlds forward |

Real values are never committed. In deployment they are GitHub Actions secrets, entered by a person.
