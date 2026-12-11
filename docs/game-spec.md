# Game spec

The settled rules of the class version of Blob God, at concept level: what each feature is and what must happen. There are no formulas or tuning numbers here. Agents build from this file.

Unsettled details live in [ideas/](ideas/) until the team agrees on them. Every tuning number lives in the config document described in [data-contract.md](data-contract.md). The full, long-term game design is in the [blob-god repository](https://github.com/Jrleitersdorf/blob-god); this file is the small slice of it that the class version builds.

## 1. The game

You are the god of a tiny world of slimes called blobs. You raise a bloodline at home in the Meadow, show blobs love, and send them on risky expeditions. A blob may die out there, come back stronger, or come back with a wild mate. Survivors breed, and each generation is a little different from the last.

It is a check-in game. A visit takes a few minutes, and the world keeps living while you are away.

## 2. Accounts and worlds

- A player signs up with a username and password.
- Each account has one private world. Nobody else can see or change it.
- A new world starts with four adult blobs, the founders.
- The Meadow has room for a limited number of living blobs, counting those away on expeditions. It starts small, with room for the founders and a few more, and the player can expand it (section 9).
- When every blob in a world is dead, the world ends and the player starts a new one from scratch.

## 3. A blob

Every blob has:

- **A name.** The player can name a blob. Until then it has an automatic name.
- **A look**, drawn from its look genes: hue, eyes, pattern and sheen. Children's colours blend by shifting hue, never by mixing colours into brown. Size is not a gene: a blob is born small and grows with age.
- **Stats** (section 4) and **states** (section 5).
- **Parents and a generation number.** Founders have no parents.

A blob's bio shows all of these except its hidden stats. The family tree page shows every blob ever born in the world, with dead blobs faded and the founders at the root.

## 4. Stats

Stats come in three groups.

| Group | Stats | Who has them | Shown to the player |
|---|---|---|---|
| Base | Strength, Speed, Health, Stamina | Every blob, from birth | Always, as numbers |
| Evolved | Evasion, Heat resistance, Poison resistance, Physical damage resistance, Regen | Only blobs that have gained them. Founders have none | As a number, from the moment a blob has one |
| Hidden | Luck, Talent, Fertility | Every blob, from birth | Never |

**Base stats**

- **Strength**: getting through challenges that need force, like fighting off an enemy or breaking through an obstacle.
- **Speed**: outrunning danger. It also shortens the time between checkpoints.
- **Health**: how much damage a blob can take before it dies.
- **Stamina**: how much tiredness a blob can take before it is exhausted (see fatigue in section 5).

**Evolved stats**

- **Evasion**: a chance to avoid a hit completely.
- **Heat resistance**, **Poison resistance**: less harm from that hazard, where a checkpoint has it.
- **Physical damage resistance**: less damage from physical attacks.
- **Regen**: every blob heals slowly on its own. A blob with Regen heals faster.

A blob can gain an evolved stat in four ways: by surviving a checkpoint that has the matching hazard, by inheriting it from a parent that has it, from a wild mate that brings it home, or from a big mutation at birth. Regen's matching hazard is coming close to death and surviving. Once a blob has an evolved stat, it can grow.

**Hidden stats**

- **Luck**: nudges every good outcome up a little.
- **Talent**: how easily a blob breaks through to the next rank. It is higher when the blob's parents had higher ranks.
- **Fertility**: raises the chance of more children from one breeding. It is zero until the blob is an adult.

Hidden stats are fixed for life. They are never shown as numbers, and in this version they are not shown at all.

**How stats change**

- Base and evolved stats grow on expeditions (section 10).
- Base and evolved stats follow age (section 6).
- No stat ever drops because of an injury.

## 5. States

A state describes a blob right now. It is not a stat.

- **Age and life stage**: child, adult or elder.
- **Current health**: how much of its Health the blob has left.
- **Fatigue**: how tired the blob is. It builds on expeditions and goes away with rest: quickly at home, slowly at a checkpoint.
- **Love level**: how loved the blob is right now (section 7).
- **Rank**: the blob's experience (section 9).
- **Location**: at home in the Meadow, travelling between checkpoints, or resting at a checkpoint.

**What a blob is doing.** Next to its location, the game shows a short line about what the blob is up to, picked at random from a list for that location. A travelling blob gets a funny line about its journey, a resting blob one about its camp, and a blob at home one about its activity. These lines are for colour only and change nothing in the rules.

**Life at home.** Blobs at home act on their own. They wander, rest, play, jump and make friends, each with its own animation. Most of this is for show only and does not change a blob's stats or love. Making friends is the exception: friendships are real and affect breeding (section 8).

## 6. Life and death

- A blob's life has three stages: a short childhood, a long adulthood and a short elder stage.
- Base and evolved stats rise through childhood, stay level for the whole of adulthood, and fall through the elder stage. The fall is the player's warning that a blob is near the end of its life.
- A blob that reaches the end of its life dies of old age.
- Death is permanent, whether from old age or on an expedition.
- A blob of any age can go on an expedition. Children and elders go with the lower stats they have at that age, so they are at more risk.

## 7. Love

- The player has a pool of love that refills over time, up to a cap.
- The player spends love on a blob. A blob's love fades over time, so it has to be kept up.
- A blob's love level is one of five, from lowest to highest: **Stranger**, **Liked**, **Cared for**, **Loved**, **Beloved**. Fresh love moves a blob up; fading moves it back down.
- The more loved a blob is, the more love helps it: it lives longer, breeds more readily, and gets a small boost to its luck. These effects fade with the love.
- A **Beloved** blob stops ageing while it is at home. It can still die on an expedition.

## 8. Breeding

- Blobs at home make friends with each other over time.
- Blobs at home pair up on their own. Pairing is mostly chance, but friends are more likely to pair. The player does not choose, except by Matchmake (section 9).
- While the Meadow is full, no children are born.
- A blob breeds only a few times in its life, with a rest between.
- A breeding can produce no child, one child or several.
- Each of the child's stats is decided separately, in one of three ways:
  - **Blend** (the usual one): a value near the average of the two parents.
  - **Throwback**: a copy of one ancestor's value, usually a parent, sometimes a grandparent.
  - **Big mutation** (rare): a large jump upward.
- Look genes pass on the same way.
- Stats a parent gained on expeditions are passed on like any others.
- Every child is born a Rookie, whatever its parents' ranks. Experienced parents give it higher Talent instead.

## 9. Ranks and deity points

**Ranks.** Rank is experience, separate from stats. From lowest to highest: Rookie, Experienced, Professional, Hardened, Veteran, Master, Grandmaster. A blob moves up one rank each time it has a breakthrough on an expedition.

**Deity points.** Deity points are rare. A world earns them the first time one of its blobs clears a checkpoint. The player spends them on four things:

- **Opening the second biome.** A new world has one biome open.
- **Matchmake.** The player picks two blobs at home to breed, instead of waiting for them to pair up on their own.
- **A bigger love pool.** Raises the cap on the player's love.
- **Expanding the Meadow.** Makes room for more blobs. Each expansion adds more room than the last and costs more.

## 10. Expeditions

**The concept.** The player picks a blob at home and sends it into a biome. The blob is away for a while, and the player does not watch the trip. Inside the biome the blob meets checkpoints in order. Each checkpoint is a challenge that tests certain stats. The expedition ends with one outcome, and the player sees what happened when it is over.

**Biomes.** This version has two, with three checkpoints each. Any blob can reach the start of an open biome straight from home.

| Biome | What it is like | What it tests |
|---|---|---|
| Whispering Woods | A forest of predators | Strength, Speed, Evasion, Physical damage resistance |
| Sunscorch Desert | Heat and venom, and harsh enough to wear a blob out | Strength, Heat resistance, Poison resistance. It also builds fatigue faster, so Stamina matters more |

Health is never tested. It is what damage comes off.

**Outcomes.** Every expedition ends in exactly one of these:

- **Dies.** The blob is gone for good.
- **Grows.** The blob comes home with some stats a little higher. This is the common result.
- **Breakthrough.** The blob comes home with a big jump in stats and one rank higher. Uncommon, and rarer at each rank.
- **Wild mate.** The blob comes home with a wild blob that joins the world, carrying new genes. The rarest. It cannot happen while the Meadow is full.
- **Turns back.** The blob became exhausted and came home early. It keeps what it gained on the way.

**What shapes the result.** Each checkpoint recommends a level for the stats it tests. These are recommendations, not requirements: any blob may try. The rules below say which way each thing pushes the result. How strongly is not settled yet, and is discussed in [ideas/expeditions.md](ideas/expeditions.md).

1. **Stats too low.** A blob below a checkpoint's recommended stats is more likely to die there. If it survives, it is more likely to grow in the stats it was missing.
2. **Stats too high.** A blob far above the recommended stats is very unlikely to die and learns little. It rarely has a breakthrough, but it is more likely to wander off and find a wild mate.
3. **Rank.** A higher rank lowers the chance of dying everywhere, and softens the penalty for being below the recommended stats.
4. **Luck.** A lucky blob gets a small push toward every good outcome. Love adds a little more for as long as it lasts.
5. **Fatigue.** Fatigue builds with every stretch between checkpoints, and faster in a harsher biome. A very tired blob does worse and dies more easily. A blob that reaches its limit, set by its Stamina, turns back. A long trip grows Stamina. A trip that ends in exhaustion grows it only slightly.
6. **Evolved and hidden stats.** An evolved stat matters only at a checkpoint that has its hazard. A blob without that stat faces the hazard unprotected, and may gain the stat if it survives. Talent makes a breakthrough more likely.
7. **Health carries over.** Damage taken at one checkpoint is still there at the next. A blob heals a little at each checkpoint, more if it has Regen, and fully only at home. A blob whose health runs out dies.
8. **Age.** Children and elders go with the lower stats they have at that age. A child grows faster from a good trip.
9. **Growth fills the gaps.** A blob grows in the stats that a checkpoint tested, and grows most where it fell furthest short. Easy checkpoints teach little.
10. **Randomness in every roll.** Nothing above is certain. Each is a push on the odds, and two identical blobs at the same checkpoint can come back differently. The random numbers come from a seeded generator, so a test can repeat an exact result.

## 11. Time

- The world moves forward on its own: blobs age, pair up, breed, travel and return whether or not the player is there.
- Time away counts, up to a cap. A player who comes back after a long break finds the world has moved on by no more than the cap.
- The pace of everything is set in the config, so a demo can run fast.

## 12. Not in this version

Goo and buildings, miracles other than Matchmake, parties, elements, merging, combat and items, the branching world map and bosses, a live view of expeditions, the narrator, traits, the cut stats (Cunning, Leadership, Elemental affinity, Night sight, Cold resistance, Magical damage resistance), and showing hidden stats.
