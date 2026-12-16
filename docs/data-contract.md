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

This table says what each service may do. Both services follow it in their code, and tests check parts of it. Giving each service its own database user, limited to this table, is planned but not set up in the class version, so MongoDB does not enforce it yet.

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
- Once these users are set up, a third user, the database administrator, will exist for setup and for people fixing things by hand. No service will use it.
- Until then, every service connects without a database user, on a developer's machine, in tests and on the server. The rule still holds, kept by the code and by this file.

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
| `last_seen_at` | time | W | Updated on every request from a logged-in player. The engine reads it to apply the cap on time away |
| `news_seen_at` | time or null | W | When the player last opened the news. Null until they first do |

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
| `last_tick_at` | time | E | How far the engine has moved this world forward. It stops moving once the world has run for the cap on time away, counted in game time, since `users.last_seen_at`. See [Pausing and resuming](#pausing-and-resuming) |
| `seed` | number | E | Starts the world's random numbers, so a test can repeat an exact result |
| `step` | number | E | How many steps the engine has moved this world forward. With `seed`, it fixes the random numbers of every step, so no roll is ever repeated or skipped |
| `generation` | number | E | The highest generation born so far |
| `speed` | number or null | E | How fast this world's clock runs: game seconds per real second. Null means the default, `time.speed` in `config`. Changed only by the `set_speed` action. See [Changing speed](#changing-speed) |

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
| `biome_cleared` | the biome | No longer earned. A world made before this change may still hold it |
| `evolved_stat` | the stat's key, such as `regen` | Once per evolved stat |
| `rank_reached` | the rank | Once per rank |
| `first_wild_mate` | null | Once |
| `first_beloved` | null | Once |
| `first_big_mutation` | null | Once |
| `first_old_age_death` | null | Once |
| `all_evolved_stats` | null | Once |
| `meadow_full` | null | Once |

**Indexes:** `user_id` with `status`.

#### Pausing and resuming

A world keeps running while its player is away, up to the cap on time away in the `time` group. Past the cap it pauses: `last_tick_at` stops moving. When the player comes back, the engine first skips the paused time on the world, then moves every stored time that waits on the clock forward by the same amount, so nothing that was waiting happens all at once:

- `blobs.last_bred_at`, for living blobs,
- `expeditions.stretch_started_at`, `next_change_at` and `doomed_at`, for running trips.

`age` is a counter, so it needs no shift. Why the world pauses instead of catching up is in [../ai/decisions.md](../ai/decisions.md).

#### Changing speed

The stored times above are real times, worked out at the speed in force when they were set. When a `set_speed` action changes a world's speed, the engine rescales each of them, `doomed_at` included, for the same documents as above. It rescales them around the world's clock, `last_tick_at`, not the real time now: the game time up to `last_tick_at` has already been counted at the old speed, and the clock covers the rest at the new speed. So the game time between each stored time and `last_tick_at` stays the same:

`new time = last_tick_at + (old time - last_tick_at) * old speed / new speed`

This holds for a time still to come, such as `next_change_at`, and for one already past, such as `last_bred_at`. A blob doomed on its stretch still dies at the same point of it, before the checkpoint. A blob halfway through a stretch is still halfway through it. The engine writes the new `speed` before it rescales, under the same crash rule as a pause.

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
| `found_by` | id or null | E | For a wild blob, the blob that found it. Not used in the class version, which has no wild blobs (see [Provisional parts](#9-provisional-parts)) |
| `generation` | number | E | 0 for a founder or a wild blob. For a blob born in the world, one more than its higher parent |
| `life` | object | E | `child_seconds`, `adult_seconds`, `elder_seconds`: this blob's own stage lengths, in game seconds, drawn when it joins the world. Its life ends when `age` reaches their sum. A blob stored before this field existed has none and uses the lengths in `config.life` |
| `born_at` | time | E | For a founder or a wild blob, when it joined the world |
| `genes` | object | E | `hue`, `eyes`, `legs`, `spikes`, `shape`, `element`, `pattern`, `sheen`. `hue` is a number, an angle in degrees on the colour wheel. `eyes`, `legs` and `spikes` are whole numbers. `pattern` and `sheen` are plain numbers. Each is drawn as one of a few bands, listed in [game-spec.md, section 3](game-spec.md#pattern-and-sheen). `shape` is a Shape and `element` is an Element, see [Enums](#7-enums). `element` is purely cosmetic and has no effect on stats, expeditions or anything else in play |
| `mutations` | list of string | E | The stat keys and gene keys that came from a big mutation at birth. Empty for most blobs. Hidden stats are left out when sent to the browser |

**Stats.** What it is capable of.

| Field | Type | By | Notes |
|---|---|---|---|
| `base` | object | E | `strength`, `speed`, `health`, `stamina`. Every blob has all four. Full-grown values |
| `evolved` | object | E | Any of `evasion`, `heat_resistance`, `poison_resistance`, `physical_resistance`, `regen`. **Only the ones the blob has.** A missing key means the blob lacks that stat, never zero. Full-grown values |
| `stats_now` | object | E | Every stat in `base` and `evolved`, with the blob's age counted in. **This is what the player sees and what an expedition uses** |
| `hidden` | object | E | `luck`, `talent`, `fertility`. Never sent to the browser. `fertility` is the adult value, and counts as zero while the blob is a child |

`base` and `evolved` hold the stats at full strength, as an adult. Growth and inheritance work on these. `stats_now` is the same stats as they are today: lower for a child or an elder, equal for an adult. The engine keeps it up to date, so the web app never works out the age curve itself.

**On an expedition, results land at checkpoints.** Between checkpoints only `health_now`, `fatigue` and `location` change, and the player can watch them. At a checkpoint the engine applies the result to the blob at once (its gains, a new rank, a new evolved stat) and adds an entry to the expedition's `log`.

**States.** How it is right now.

| Field | Type | By | Notes |
|---|---|---|---|
| `age` | number | E | Stored, not worked out from `born_at`, because love slows the ageing of adults and elders and a Beloved blob does not age. Founders start at different ages early in adulthood |
| `life_stage` | enum | E | Life stage |
| `health_now` | number | E | Health left, from 0 up to `stats_now.health`. Kept up to date at home and away. When age raises `stats_now.health`, this rises by the same amount. When age lowers it, this is only cut down to the new limit |
| `fatigue` | number | E | From 0 up to `stats_now.stamina`. Kept up to date at home and away. When age raises `stats_now.stamina`, this stays as it is. When age lowers it, this is only cut down to the new limit |
| `love` | number | E | The blob's current, fading love |
| `love_level` | enum | E | Love level. Love alone moves it between the first four. `beloved` is set only by a `make_beloved` action |
| `rank` | enum | E | Rank. A new blob is `rookie` |
| `location` | enum or null | E | Location. `travelling` is on the way to a checkpoint or on the way home, `resting` is waiting at a checkpoint. Null once the blob is dead |
| `expedition_id` | id or null | E | The running expedition, while the blob is away |
| `stats_history` | list of object | E | One entry each time the blob comes home alive from an expedition, oldest first: `at` (date, when it came home), `expedition_id` (id) and `stats` (object, its `stats_now` at that moment, stat key to number). Never a hidden stat. A blob that has never come home from a trip has an empty list. The web app draws the graphs in the blob's bio from it (game spec, section 3) |
| `checkpoint_visits` | object | E | Biome to a list of 3 numbers: how many times this blob has reached each checkpoint of that biome, the first entry for checkpoint 1. A missing biome is all 0. The player can see the counts. A checkpoint with a count above 0 is one the blob knows the way to, so stretches to it are quicker (game spec, section 12) |

**Friends and breeding.**

| Field | Type | By | Notes |
|---|---|---|---|
| `friends` | list of object | E | One entry for each living blob in the same world that this blob has spent time with, see below. A pair with no entry is Strangers. Friendship goes both ways, so each blob has an entry for the other, with the same `strength` and `tier`. The engine removes the entry from both when a friend dies, so a dead blob has none |
| `times_bred` | number | E | How many times it has had children. A Matchmake counts |
| `last_bred_at` | time or null | E | For the rest between |

**Each entry in `friends`:**

| Field | Type | Notes |
|---|---|---|
| `blob_id` | id | The other blob |
| `strength` | number | How close the two are. It grows each time one picks the other, and fades while they are apart. It never falls below the start of `tier`. Where each tier starts is in `config` |
| `tier` | enum | Friendship tier: the highest tier the pair has reached. It only ever rises |

**Death.**

| Field | Type | By | Notes |
|---|---|---|---|
| `alive` | boolean | E | |
| `died_at` | time or null | E | |
| `death_cause` | enum or null | E | Death cause |

**Indexes:** `world_id` with `alive`.

### `expeditions`

One trip by one blob. The player chooses the blob, the biome and the checkpoint to go to, and then, at each checkpoint the blob lives through, whether it keeps going or comes home. The engine runs the rest.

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
| `target` | number | E | The checkpoint the player sent the blob to, from 1 to 3. The blob passes every checkpoint before it without stopping |
| `doomed_at` | time or null | E | Secret. When the blob will die on the stretch it is travelling, if the roll made as it set off says it dies there. Null otherwise. Never sent to the browser (section 5) |
| `rolled` | enum or null | E | Secret. The Checkpoint result rolled for the checkpoint ahead as the blob set off, applied when it arrives. Null while it waits or walks home. Never sent to the browser (section 5) |
| `heading` | enum or null | E | Heading. `onward` while the blob travels towards the next checkpoint, `home` while it walks home. Null while it waits at a checkpoint and once the trip is over |
| `stretch_started_at` | time or null | E | When the blob set off on the stretch it is travelling, or arrived at the checkpoint where it waits. Null once the trip is over |
| `next_change_at` | time or null | E | When the travelling blob arrives at the next checkpoint, or at home. Null while it waits at a checkpoint, because only the player's choice moves it on, and null once the trip is over. The engine needs it to carry a trip across wake-ups |
| `outcome` | enum or null | E | How the trip ended. Null while running |
| `wild_blob_id` | id or null | E | The wild blob that came home, for a `wild_mate` outcome |
| `stamina_gain` | number or null | E | The Stamina the trip as a whole taught the blob, set when the blob comes home. Null while running, and null if the blob died |
| `log` | list of object | E | One entry per checkpoint reached, in order, added when the blob gets there, including the checkpoints it passes on the way to `target`. The player can read each one as soon as it exists. A blob that dies on the way adds no entry for the checkpoint it never reached |

**Each entry in `log`:**

| Field | Type | Notes |
|---|---|---|
| `checkpoint` | number | 1 to 3 |
| `result` | enum | Checkpoint result. `died` also when the roll spared the blob and the damage then took the last of its health |
| `damage` | number | The health the blob lost at this checkpoint. 0 if it avoided the hit |
| `gains` | object | Stat key to amount gained. Includes a newly gained evolved stat, with the value it starts at. Empty when nothing was gained |
| `at` | time | |

A blob that lives can keep going, so one log can hold several results. Whether the blob is travelling or waiting right now is on the blob, in `location`.

**How the fields move during a trip.**

- **Setting off on a stretch.** Whenever the blob sets off towards a checkpoint, from home or from the one before, the engine makes the checkpoint's roll at once, with the fatigue the blob will have when it arrives, and stores it in `rolled`. If the roll is `died`, it also picks a random moment of the stretch for `doomed_at`. It sets the blob's `location` to `travelling`, `heading` to `onward`, and `stretch_started_at` and `next_change_at` to the start and end of the stretch.
- **Sending.** The engine creates the document with `checkpoint` 0 and `target` from the action, and sets off on the first stretch.
- **Travelling.** On each wake-up the engine adds the share of the stretch's fatigue that has passed, and heals the blob. Nothing else changes.
- **Dying on the way.** At `doomed_at` the blob dies with `death_cause` `expedition`, and the trip ends as below. Its `log` gets no entry for the checkpoint it did not reach.
- **Arriving.** At `next_change_at` the engine raises `checkpoint` by one, applies `rolled` with the checkpoint's damage and gains, changes the blob, adds 1 to the blob's `checkpoint_visits` for this checkpoint, adds the `log` entry and a `checkpoint_reached` event, and sets `rolled` to null. If the damage kills the blob, the trip ends. If `checkpoint` is below `target`, the blob sets off on the next stretch at once. Otherwise its `location` becomes `resting`, `heading` becomes null, `stretch_started_at` becomes the time it arrived and `next_change_at` null.
- **Waiting.** On each wake-up the engine heals the blob and takes away fatigue at the rate for resting at a checkpoint. It waits until the player sends an `expedition_choice`.
- **Keep going.** The engine raises `target` by one and sets off on the next stretch.
- **Come home.** The engine sets `heading` to `home`, the blob's `location` to `travelling`, and the two times to the start and end of the way home. On the way home the engine heals the blob and adds no fatigue.
- **The end.** When the blob reaches home, or dies, the engine sets `status`, `ended_at`, `outcome` and, for a living blob, `stamina_gain`. It sets `heading`, `doomed_at`, `rolled` and the two times to null. A living blob's `location` becomes `home` and its `expedition_id` null at the same moment.

`stretch_started_at` and `next_change_at` are real times, like every time in this file. Durations in `config` are in game seconds, so the engine turns them into real time with the world's speed before it stores them.

A blob that dies of old age during a trip ends it: the engine sets `status`, `ended_at` and `outcome` `died` as for any death, and the blob's `death_cause` is `old_age`. A blob that dies in a mishap during a trip ends it the same way, with `death_cause` `mishap`.

**Indexes:** `world_id` with `status`; `blob_id`.

### `events`

The news of a world: one short entry each time something worth telling the player happens. The page uses it to show what changed since the player last looked: entries with `at` after `users.news_seen_at` are new, and every entry is new while that is null. The engine adds entries and never changes them.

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
| `befriended` | the two blobs | null. The pair reached `acquaintances`, the first tier above Strangers |
| `friendship_grew` | the two blobs | the tier the pair reached, from `friends` up |
| `friendship_ended` | the two blobs | null |
| `love_level_changed` | the blob | its new love level |
| `expedition_left` | the blob | the biome |
| `expedition_returned` | the blob, then the wild blob if there is one | the outcome |
| `checkpoint_reached` | the blob | the checkpoint and its Checkpoint result, as `2:breakthrough`. Added for every checkpoint the blob reaches, including ones it passes |
| `rank_up` | the blob | its new rank |
| `evolved_stat_gained` | the blob | the stat's key |
| `achievement` | empty | the achievement key |
| `world_ended` | empty | null |

The web app writes the sentence the player reads. The engine stores only what happened.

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
| `name_blob` | `blob_id`, `name` | Name or rename a blob | The blob is not a living child, the name is empty once extra spaces are taken out, or it is longer than 14 characters |
| `send_expedition` | `blob_id`, `biome`, `checkpoint` | Send a blob into a biome, to stop first at `checkpoint` (1 to 3). It passes the checkpoints before it without stopping | The blob is not at home, the biome is not open, `checkpoint` is not a whole number from 1 to the biome's last checkpoint, or it is above 1 and the blob's `checkpoint_visits` for the checkpoint before it is 0 |
| `expedition_choice` | `blob_id`, `choice` | For a blob waiting at a checkpoint: keep going to the next checkpoint, or come home. `choice` is a Choice | The blob is not waiting at a checkpoint, or `choice` is `keep_going` at the third checkpoint |
| `matchmake` | `blob_a`, `blob_b` | Have two blobs breed | Either is not an adult at home, either has no breedings left, the Meadow is full, or there are too few deity points. The rest between breedings does not apply, and at least one child is born |
| `open_biome` | `biome` | Open a biome | It is already open, or there are too few deity points |
| `expand_meadow` | none | Make more room | There are too few deity points |
| `raise_love_cap` | none | Raise the cap on the love pool | There are too few deity points |
| `set_speed` | `speed` | Run the world's clock at another speed | `speed` is not one of the choices in `time.speed_choices` |
| `make_beloved` | `blob_id` | Make a blob Beloved, for good | Its love level is not `loved`, it is not at home, or there are too few deity points |
| `delete_account` | none | Delete the account and everything in it | Never |

Every action is also rejected when the blob or world it names does not exist, does not belong to the user, or the world has ended.

**Deleting an account.** The web app adds a `delete_account` action and deletes the `users` document straight away, so the player is logged out and the username is free. The engine then deletes every world, blob, expedition, event and action that belonged to that user. This is the only time anything is deleted.

**Indexes:** `status` with `created_at`.

### `config`

A single document with `_id: "config"`. It holds every tuning number in the game, so the pace and balance can change without changing code. The engine creates it with default values if it is missing. After that, both services only read it.

This file lists which groups of values exist. For `expeditions` it also lists the keys. The values themselves are not part of the contract.

**Game time and real time.** Every duration and rate in `config` is in game time, including the cap on time away. A world's speed turns game time into real time: at speed 300, 300 game seconds pass in one real second. Each world runs at its own `worlds.speed`, or at `time.speed` while that is null. The one exception is the engine's own upkeep in the `time` group, such as how late a player may come back before their world counts as paused. Those are real seconds, and their keys say so.

| Group | What it tunes |
|---|---|
| `time` | The default speed of a world, the speeds a player can choose (`speed_choices`, a list of numbers), and the cap on time away (in game time) |
| `blobs` | The founders' starting stats, the range of each hidden stat, the range of each look gene that is a number, and how stats rise and fall with age |
| `life` | How long a life and each life stage usually last, and how much a blob's own lengths vary |
| `love` | The starting cap, how fast the pool refills, how fast a blob's love fades, where each love level starts, how much love slows the ageing of adults and elders, and how much each level helps |
| `mishaps` | How likely a mishap is in a game day for a child, an adult and an elder, and how much less likely it is away. Love lowers it through the same protection that slows ageing, set in the `love` group |
| `friends` | How often blobs at home spend time together, how much a friendship grows each time, how fast it fades while two blobs are apart, where each tier starts, and how much each tier helps pairing |
| `breeding` | How often blobs pair, the rest between, how many times in a life, how many children, and the odds of blend, throwback and big mutation |
| `meadow` | The starting capacity, and the size and cost of each expansion |
| `deity` | What each achievement pays and what each purchase costs |
| `expeditions` | The biomes and their checkpoints, and every number an expedition uses: odds, damage, fatigue, healing, travel and growth. Its keys are listed below, because the web app reads some of them to show a checkpoint's recommended stats |

#### The `expeditions` group

Every duration is in game seconds and its key ends in `_seconds`. A rate ends in `_per_second` and is also per game second. The world's clock runs at the world's speed, so one setting speeds up a whole trip.

**Biomes and checkpoints.** `biomes` has one entry per Biome, keyed by the enum value.

| Key | Type | Meaning |
|---|---|---|
| `biomes.<biome>.fatigue_rate` | number | Multiplies the fatigue of every stretch in this biome. Higher in a harsher biome |
| `biomes.<biome>.checkpoints` | list of 3 objects | The checkpoints in order. The first entry is checkpoint 1 |

Each checkpoint:

| Key | Type | Meaning |
|---|---|---|
| `recommended` | object | Stat key to recommended level, for every stat this checkpoint tests. An evolved stat listed here is one of the checkpoint's hazards. `health` and `stamina` are never listed |
| `damage` | number | The health a blob loses here if it exactly meets the recommended stats |
| `travel_seconds` | number | How long the stretch that leads to this checkpoint takes, before Speed shortens it |
| `fatigue` | number | The fatigue that stretch adds, before the biome's `fatigue_rate` |

**Everything else.**

| Key | Type | Meaning |
|---|---|---|
| `readiness.ratio_cap` | number | The most one stat can count for when stats are compared with the recommended levels, so one very high stat cannot make up for the rest |
| `readiness.hazard_weight` | number | How much a hazard counts next to a base stat in that comparison |
| `readiness.low_at` | number | For the pop-up before sending: a blob's stat at or above this share of the recommended level, but below the level itself, is shown gold. Below it, red. At or above the level, green. The web app reads it |
| `odds.death_curve` | curve | From how ready the blob is to its chance of dying |
| `odds.rank_death_curve` | curve | From rank to a multiplier on the chance of dying. Rank is counted from 0 for `rookie` to 6 for `grandmaster` |
| `odds.rank_relief_curve` | curve | From rank to the share of a shortfall that rank makes up for |
| `odds.wild_mate_curve` | curve | From how ready the blob is to its chance of a wild mate, if it lives |
| `odds.luck_weight` | number | How far one point of luck pushes the odds |
| `readiness.hurt_at` | number | For the pop-up before sending: a blob whose `health_now` is below this share of its Health is shown as hurt. The web app reads it |
| `fatigue.tired_share` | number | Fatigue, as a share of the blob's limit, past which the blob is tired. The web app reads it to mark a blob tired, and `hurt_curve` is 0 up to it |
| `fatigue.hurt_curve` | curve | From fatigue, as a share of the blob's limit, to how tired the blob is: 0 for not at all, 1 for helpless. It leaves 0 at `tired_share` |
| `fatigue.rest_recovery_per_second` | number | The share of its limit a blob recovers while waiting at a checkpoint |
| `fatigue.home_recovery_per_second` | number | The same at home. Much larger |
| `damage.curve` | curve | From how ready the blob is to a multiplier on the checkpoint's `damage` |
| `damage.spread` | number | How far chance can move the damage up or down, as a share |
| `damage.evasion_curve` | curve | From a blob's Evasion, as a share of the recommended Evasion, to its chance of avoiding the damage completely |
| `healing.per_second` | number | The share of its Health every blob heals, at home and away |
| `healing.regen_bonus` | number | How much faster each point of Regen makes that |
| `travel.speed_curve` | curve | From a blob's Speed to a multiplier on `travel_seconds` |
| `travel.spread` | number | How far chance can move the travel time up or down, as a share |
| `travel.known_path_factor` | number | Multiplies the travel time of a stretch to a checkpoint the blob already knows (one with a count above 0 in `blobs.checkpoint_visits`), and of every stretch on the way home. Below 1 |
| `growth.curve` | curve | From one stat, as a share of its recommended level, to how much that stat grows, as a share of the recommended level |
| `growth.spread` | number | How far chance can move each gain up or down, as a share |
| `growth.child_factor` | number | Multiplies a child's gains |
| `breakthrough.curve` | curve | From how ready the blob is to its chance of a breakthrough, if it lives |
| `breakthrough.rank_curve` | curve | From rank to a multiplier on that chance. It falls as rank rises |
| `breakthrough.talent_weight` | number | How much each point of Talent raises that chance |
| `breakthrough.jump_factor` | number | How many times larger the gains of a breakthrough are |
| `evolved.gain_chance` | number | The chance of gaining a hazard's evolved stat after living through that hazard without it |
| `evolved.start_value` | number | The value a newly gained evolved stat starts at |
| `evolved.regen_health_share` | number | A blob left with this share of its Health or less, and alive, was close to death |
| `evolved.regen_gain_chance` | number | The chance that coming close to death gives Regen |
| `stamina.per_checkpoint` | number | The Stamina a trip teaches for each checkpoint cleared |
| `stamina.exhausted_factor` | number | Multiplies that when the blob set off for home with its fatigue at its limit |

How much love adds to luck is the `luck` of the blob's love level in the `love` group (`love.level_effects`), with the rest of what each level does.

**Curves.** A curve turns one number into another. It is stored as an object, and its `shape` says how to read the rest. Storing the shape lets the balance change from one kind of curve to another without changing code.

| `shape` | Other keys | What it does |
|---|---|---|
| `linear` | `x0`, `y0`, `x1`, `y1` | A straight line from `y0` at `x0` to `y1` at `x1`. Flat outside those two points |
| `logistic` | `y0`, `y1`, `midpoint`, `steepness` | An S-shaped step from `y0` far below `midpoint` to `y1` far above it. A higher `steepness` makes the step sharper |
| `exponential` | `y0`, `y1`, `rate` | Starts at `y0` at zero and closes in on `y1`, quickly at first and then ever more slowly. A higher `rate` closes in faster |

In every shape `y0` is the value at the low end and `y1` the value at the high end. A curve falls when `y0` is the larger.

## 5. What the browser must never receive

The web app can read every collection, so it must leave these out of anything it sends to a browser:

- **`blobs.hidden`**. The spec says hidden stats are never shown.
- **`worlds.seed`**. It would let a player predict results.
- **`users.password_hash`**.
- **`worlds.step`**, for the same reason as the seed.
- **`expeditions.doomed_at` and `expeditions.rolled`.** They tell how a trip will go before the blob gets there.
- **Hidden stat keys in `blobs.mutations`.**
- **`blobs.life`.** It tells when a blob will die of old age.
- **Anything from another user's world.**

## 6. What is not stored

- **Where a blob is on the map.** How a blob's token moves across the map is for show, so the web app draws it itself from `location`, `checkpoint`, `heading`, `stretch_started_at` and `next_change_at`.
- **The colours before sending.** The web app colours each of a blob's stats green, gold or red from `stats_now`, the checkpoint's `recommended` levels and `readiness.low_at`. It warns that a blob is hurt from `health_now`, the Health in `stats_now` and `readiness.hurt_at`.
- **The gains shown on a blob's card.** The web app adds them up from the trip's `log`.
- **How many blobs are waiting, exploring and coming home.** The web app counts them from `location` and `heading`.
- **Activities at home and the activity lines.** They are for show and change no rule, so the web app picks and animates them itself. The lists of lines live with the web app's own files.
- **A blob's size.** The web app draws it from `age`.
- **Where a blob stands in the Meadow.** The player can move a blob there, but that is for show, so nothing is stored.
- **How much of a map is uncovered.** The web app works it out from the `checkpoint_cleared` entries in `worlds.achievements` and from the running trips.
- **The reason for a mishap.** The engine stores only the death cause `mishap`. The web app picks the reason the news shows, the same one every time for one event. The list of reasons lives with the web app's own files.
- **Pairs.** Two blobs pair, breed and are done. Only `times_bred` and `last_bred_at` remember it.
- **Login sessions.** They are kept in signed cookies, not in the database.
- **The rules themselves.** Which checkpoint tests which stat, and how the odds work, live in `config` and the engine's code.

## 7. Enums

Stored as lowercase strings, exactly as written here.

| Enum | Values |
|---|---|
| World status | `active`, `ended` |
| Blob origin | `founder`, `born`, `wild` |
| Shape | `mound`, `dome` |
| Element | `classic`, `blossom`, `moon`, `forest`, `frost`, `light`, `galaxy`, `shadow`, `drippy`, `storm`, `cake`, `bubble`, `chick`, `frog`, `pumpkin`, `lemon`, `ember`, `toadstool`, `watermelon`, `axolotl`, `teacup`, `sushi`, `owl`, `crystal`, `ghost`, `firefly`, `dragon`, `pirate`, `robot`, `witch`, `butterfly`, `rainbow`, `unicorn`, `royal`, `astronaut` |
| Life stage | `child`, `adult`, `elder` |
| Love level | `stranger`, `liked`, `cared_for`, `loved`, `beloved` |
| Rank | `rookie`, `experienced`, `professional`, `hardened`, `veteran`, `master`, `grandmaster` |
| Location | `home`, `travelling`, `resting` |
| Death cause | `old_age`, `mishap`, `expedition` |
| Biome | `whispering_woods`, `sunscorch_desert` |
| Expedition status | `running`, `finished` |
| Outcome | `died`, `came_home`, `wild_mate` |
| Heading | `onward`, `home` |
| Choice | `keep_going`, `come_home` |
| Checkpoint result | `died`, `grew`, `breakthrough`, `wild_mate` |
| Friendship tier | `strangers`, `acquaintances`, `friends`, `close_friends`, `best_friends` |
| Event type | `born`, `grew_up`, `died`, `befriended`, `friendship_grew`, `friendship_ended`, `love_level_changed`, `expedition_left`, `expedition_returned`, `checkpoint_reached`, `rank_up`, `evolved_stat_gained`, `achievement`, `world_ended` |
| Action type | `create_world`, `give_love`, `name_blob`, `send_expedition`, `expedition_choice`, `matchmake`, `open_biome`, `expand_meadow`, `raise_love_cap`, `make_beloved`, `set_speed`, `delete_account` |
| Action status | `pending`, `done`, `rejected` |
| Curve shape | `linear`, `logistic`, `exponential` |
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
| 2. The world | `users`, and the `delete_account` and `set_speed` actions; `worlds.status`, `capacity`, `last_tick_at`, `speed`; `users.last_seen_at` for the cap on time away; `events` for what happened meanwhile |
| 3. A blob | `blobs.name`, `named_by_player`, `genes`, `parents`, `generation`, `origin` |
| 4. Stats | `blobs.base`, `evolved`, `stats_now`, `hidden`, `stats_history` |
| 5. States | `blobs.age`, `life_stage`, `health_now`, `fatigue`, `love_level`, `rank`, `location` |
| 6. Life at home | `blobs.friends`, with each friendship's `strength` and `tier`. Activities are not stored |
| 7. Life and death | `blobs.age`, `life`, `life_stage`, `health_now`, `fatigue`, `alive`, `died_at`, `death_cause` |
| 8. Love | `worlds.love_pool`, `love_cap`; `blobs.love`, `love_level` |
| 9. Breeding | `blobs.parents`, `found_by`, `mutations`, `times_bred`, `last_bred_at` |
| 10. Ranks | `blobs.rank` |
| 11. Deity points | `worlds.deity_points`, `achievements`, `open_biomes`, `love_cap_raises`, `meadow_expansions` |
| 12. Expeditions | `expeditions`, and the `expedition_choice` action; `blobs.location`, `expedition_id`, `checkpoint_visits`, `health_now`, `fatigue`; `worlds.seed`, `step` for repeatable results; the `expeditions` group in `config` for the biomes and checkpoints |

## 9. Provisional parts

Expeditions are settled (game spec, section 12), and so are the `expeditions` collection, `blobs.checkpoint_visits`, the `send_expedition` and `expedition_choice` payloads and the `expeditions` group in `config`.

**Wild blobs are not in the class version** (game spec, section 12). The fields and values for them stay in this file so a later version can use them, but the engine never writes them: `blobs.origin` `wild`, `blobs.found_by`, `expeditions.wild_blob_id`, the `wild_mate` Outcome and Checkpoint result, the `first_wild_mate` achievement, and `odds.wild_mate_curve`, which stays at 0.

**`biome_cleared` is no longer earned** (game spec, section 11). The value stays in the Achievement enum because worlds made before the change may hold it, but the engine never writes it again.

Two things about expeditions may still add to this file. Neither changes what is here:

- **Checkpoint capacity**, a limit on how many blobs can wait at one checkpoint, is not in the class version (see [ideas/expeditions.md](ideas/expeditions.md)).
- **Wild blobs.** If a later version brings them back, how a wild blob's genes and stats are made is not settled, so `expeditions` in `config` may gain keys for it.

Starting a world goes through `actions` like every other request: the web app adds a `create_world` action, and the founders appear on the engine's next wake-up.

Everything else in this file is settled.

## 10. Environment variables

Listed in [`env.example`](../env.example). These are deployment settings. Game tuning belongs in `config`, not here.

| Variable | Used by | What it is |
|---|---|---|
| `MONGO_URI` | both | Where MongoDB is. Once database users are set up, each service will have its own value, carrying its own database user (see [Database roles](#2-database-roles)) |
| `MONGO_DBNAME` | both | The database name. Give each working copy its own, so two people's tests never share data |
| `SECRET_KEY` | web app | Signs login sessions |
| `SESSION_COOKIE_SECURE` | web app | `true` marks the login cookie for HTTPS only. Leave it `false` while the site is served over plain HTTP |
| `TICK_SECONDS` | engine | How often the engine wakes up to handle actions and move worlds forward |

Real values are never committed. In deployment they are GitHub Actions secrets, entered by a person.
