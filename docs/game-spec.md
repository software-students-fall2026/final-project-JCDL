# Game spec

The settled rules of the class version of Blob God, at concept level: what each feature is and what must happen. There are no formulas or tuning numbers here. Agents build from this file.

- Every tuning number (how long, how many, how likely, how much) lives in the config document described in [data-contract.md](data-contract.md).
- Details the team has not agreed on are listed in section 13 or discussed in [ideas/](ideas/). They are not to be built until they move into this file.

## 1. The game

You are the god of a tiny world of slimes called blobs. You raise a bloodline at home in the Meadow, show blobs love, and send them on risky expeditions. A blob may die out there or come back stronger. Blobs at home live their own lives: they play, grow close to each other and have children, and each generation is a little different from the last.

It is a check-in game. A visit takes a few minutes, and the world keeps living while you are away.

The player does five things: gives love, names blobs, sends blobs on expeditions, spends deity points, and watches.

## 2. The world

**Accounts.** A player signs up with a username and password. Each account has one private world. Nobody else can see or change it. A player can delete their account, which removes their world for good.

**The Meadow.** The Meadow is home. It never moves and it is always safe. A new world starts there with four adult blobs, the founders. They are young adults of different ages, each picked at random from early in adulthood, so they do not all grow old together.

**Capacity.** The Meadow has room for a limited number of living blobs. Blobs away on expeditions still count, because they have a home to come back to. A new Meadow is small, with room for the founders and a few more. The player can expand it with deity points (section 11). While the Meadow is full:

- no children are born (section 9),
- Matchmake cannot be used (section 11).

Room opens up again when a blob dies or the Meadow is expanded.

**Time.** The world moves forward on its own. Blobs age, make friends, pair up, have children, travel and return whether or not the player is there. Time away counts up to a cap: a player who returns after a long break finds the world has moved on by no more than the cap. The cap is measured in game time, like every other length of time in the game, so it shrinks with the pace when a demo runs fast. Past the cap the world pauses. When the player comes back it carries on from where it paused, as if the paused time never happened: a blob that was an hour from a checkpoint is still an hour away, and nothing that was waiting happens all at once. The pace of everything is set in the config.

**Game speed.** The player can change how fast their own world runs, with a speed button in the Meadow. The choices, such as 1x, 4x, 60x and 300x, are set in the config, and each world keeps its own. The speed changes game time only: love refilling, trips, ageing, breeding, healing, friendships and the world clock. It never changes how the blobs move on screen: they wander the Meadow at the same pace at every speed. A change of speed keeps the game time still to wait: a blob halfway through a stretch of its trip is still halfway through it, and finishes the rest at the new speed. This is also how a demo runs fast, so there is no separate demo setting.

**The news.** When the player comes back, the game shows what happened since their last visit: births, deaths, friendships that reach a new tier or end (section 6), blobs that left or came home, new ranks and evolved stats, and achievements. The news is sorted into five groups: expeditions, births and deaths, friendships, ranks and stats, and achievements. Each trip shows as one line, its latest news. Every death is under births and deaths, however the blob died, and a trip that ended in death has no line under expeditions.

**The end of a world.** When every blob in a world is dead, the world ends and the player starts a new one from scratch.

## 3. A blob

Every blob has:

- **A name.** Every blob starts with an automatic name. The player can name or rename a blob only while it is a child. Founders arrive as adults, so they keep their automatic names.
- **A look**, drawn from its look genes: hue, eyes, legs, spikes, shape, element, pattern and sheen. Shape is the outline of the body. Element is an add-on drawn on top of the basic blob. It is purely cosmetic and has no effect on stats, expeditions or anything else in play. Shape and element are words, each one of a fixed set listed in [data-contract.md](data-contract.md). Pattern and sheen are numbers from 0 to 10, each drawn as one of a few bands, listed below. All of a blob's look is purely cosmetic. Size is not a gene. A blob is born small and grows with age.
- **Parents and a generation number.** Founders have no parents in the world and are generation 0. A child is one generation above its higher parent.
- **Stats** (section 4): what it is capable of.
- **States** (section 5): how it is right now.
- **Friendships** (section 6): how close it is to each other blob.

A blob's bio shows all of these except its hidden stats. It also marks any stat or look gene that came from a big mutation. For each stat the player can open a graph of how it has changed: one point for each expedition the blob has come home from. The family tree page shows every blob ever born in or brought into the world, with dead blobs faded and the founders at the root.

### Pattern and sheen

Pattern is drawn inside the body, under the face. Sheen is how the body catches the light. Each is drawn as the band its value falls in. A value on a boundary belongs to the band above it.

| Pattern | Value |
|---|---|
| None | below 2 |
| Freckles | 2 to below 4 |
| Spots | 4 to below 6 |
| Stripes | 6 to below 8 |
| Hearts | 8 to below 9.5 |
| Stars (rare) | 9.5 to 10 |

| Sheen | Value |
|---|---|
| Matte | below 3 |
| Soft | 3 to below 6 |
| Glossy | 6 to below 8 |
| Pearl | 8 to below 9.5 |
| Holo (rare) | 9.5 to 10 |

The bands only decide how a blob is drawn. The stored value is still a number and is inherited as one (section 9), so two parents in different bands can have a child in a band between them.

## 4. Stats

Stats come in three groups.

| Group | Stats | Who has them | Shown to the player |
|---|---|---|---|
| Base | Strength, Speed, Health, Stamina | Every blob, from birth | Always, as numbers |
| Evolved | Evasion, Heat resistance, Poison resistance, Physical damage resistance, Regen | Only blobs that have gained them. Founders have none | As a number, from the moment a blob has one |
| Hidden | Luck, Talent, Fertility | Every blob, from birth | Never |

### Base stats

- **Strength**: getting through challenges that need force, like fighting off an enemy or breaking through an obstacle.
- **Speed**: outrunning danger. It also shortens the time between checkpoints.
- **Health**: how much damage a blob can take before it dies.
- **Stamina**: how much fatigue a blob can take before it is exhausted.

### Evolved stats

- **Evasion**: a chance to avoid a hit completely.
- **Heat resistance** and **Poison resistance**: less harm from that hazard, where a checkpoint has it.
- **Physical damage resistance**: less damage from physical attacks.
- **Regen**: faster healing. Every blob heals slowly all the time. A blob with Regen heals faster.

A blob can gain an evolved stat in three ways:

1. By surviving a checkpoint that has the matching hazard. For Regen, the matching hazard is coming close to death and surviving.
2. By inheriting it from a parent that has it.
3. By a big mutation at birth.

Once a blob has an evolved stat, it can grow like a base stat.

### Hidden stats

- **Luck**: nudges every good outcome up a little.
- **Talent**: how easily a blob breaks through to the next rank.
- **Fertility**: raises the chance of more children from one breeding. It is zero until the blob is an adult.

Hidden stats are set at birth and never change, apart from Fertility switching on at adulthood. They are never shown as numbers, and in this version they are not shown at all.

### How stats change

- **Expeditions** grow base and evolved stats (section 12).
- **Age** raises and lowers base and evolved stats (section 7).
- **Nothing else** changes a stat. In particular, no stat drops because of an injury.

## 5. States

A state describes a blob right now. It is not a stat. Every state is shown to the player, at home and away.

| State | What it is |
|---|---|
| Age and life stage | How old the blob is, and whether it is a child, an adult or an elder (section 7) |
| Current health | How much of its Health it has left. A blob heals slowly all the time, at home and away |
| Fatigue | How tired it is. Fatigue builds on expeditions. It goes away quickly at home and slowly while waiting at a checkpoint. Stamina, a base stat, is the most fatigue the blob can carry. The player does not see fatigue as a number: they see **energy**, which is Stamina minus fatigue, shown against Stamina. A rested blob's energy is full and an exhausted one's is empty. A blob is marked tired once its fatigue passes a share of its Stamina set in the config, the point where fatigue starts to hurt (section 12) |
| Love level | How loved it is right now (section 8) |
| Rank | Its experience (section 10) |
| Location | At home in the Meadow, travelling (towards a checkpoint or on the way home), or waiting at a checkpoint |

**What a blob is doing.** Now and then a blob at home shows a bubble with a short line about its current activity, picked at random from a list for that activity. A blob that is away shows where it is on its card: exploring a biome, waiting at a checkpoint or walking home. The lines are for colour only and change nothing in the rules.

## 6. Life at home

Blobs at home act on their own. The player does not control them, apart from moving them: the player can pick a blob up and put it down elsewhere in the Meadow, and it wanders on from there. Where a blob stands is for show and changes nothing in the rules.

- **Activities.** A blob at home wanders, rests, plays, jumps and spends time with other blobs. Each activity has its own animation. Activities are for show: they do not change stats or love.
- **Friendships.** Blobs at home grow close to each other over time. Friendships are real: they are remembered, they are shown to the player, and closer friends are more likely to have children together (section 9). See below.
- **Recovery.** Home is where a blob recovers. Fatigue goes away quickly there, and health comes back.

### Friendships

Every pair of blobs has a friendship, which is one of five tiers, from lowest to highest: **Strangers**, **Acquaintances**, **Friends**, **Close friends**, **Best friends**. Every pair starts as Strangers.

- **Growing.** Now and then, two blobs at home spend time together, and their friendship grows a little. It takes only one of them to seek the other out. A friendship that has grown enough reaches the next tier. How often blobs spend time together is tuning in the config.
- **Fading.** While two blobs are apart, because one is away on an expedition, their friendship fades slowly.
- **A tier is never lost.** Fading can undo progress towards the next tier, but a pair never drops below a tier it has reached.
- **Ending.** A friendship ends only when one of the two blobs dies. A blob can have any number of friends.
- **Every life stage** makes friends: children, adults and elders.
- **Shown to the player.** A blob's bio shows its relationship with each blob it knows, which is their tier. Reaching a new tier is news (section 2).

How fast a friendship grows and fades, and how much each tier helps pairing, is tuning in the config.

## 7. Life and death

- A blob's life has three stages: a short childhood, a long adulthood and a short elder stage.
- **Each blob's life is its own length.** It is set by chance when the blob is born or joins the world. Most lives are close to the usual length. A few are a little shorter, and a few are longer, each extra day rarer than the one before. The elder stage varies the most and childhood the least.
- Base and evolved stats rise through childhood, stay level for the whole of adulthood, and fall through the elder stage. The fall is the player's warning that a blob is near the end of its life.
- **Health and fatigue as a blob ages.** When age raises a blob's Health, its current health rises by the same amount, so a healthy child stays at full health as it grows. When age lowers its Health, current health drops only if it is now above the new Health. So a blob at 100 of 100 whose Health falls to 80 is at 80 of 80, and one at 70 of 100 stays at 70. Fatigue is how tired a blob is, so it works the other way round: when age raises Stamina, fatigue stays where it is, and when age lowers Stamina, fatigue drops only if it is now above the new Stamina. Growing up never tires a blob.
- **How fast a blob ages.** A blob ages wherever it is, at home or away. A child always ages at the usual pace. An adult or an elder ages more slowly the more love it has (section 8). A Beloved blob does not age at all.
- A blob that reaches the end of its life dies of old age, wherever it is. A blob that dies of old age on an expedition dies out there, and its trip ends.
- **Mishaps.** Any blob except a Beloved one can die by chance, at any age, in a mishap. Mishaps are rare: most blobs never have one. An elder is the likeliest to have one, then a child, and an adult the least likely. The more love a blob has, the less likely a mishap, down to almost never at high love. A blob that is away is much less likely to have one, because an expedition has dangers of its own. A mishap during a trip ends the trip. The news tells the player, with a short, silly reason.
- Death is permanent, whether from old age, a mishap or on an expedition.

## 8. Love

- The player has a pool of love that refills over time, up to a cap. The cap can be raised with deity points (section 11).
- The player spends love on a blob that is at home. A blob that is away cannot be given love. A blob's love fades over time, so it has to be kept up.
- A blob's love level is one of five, from lowest to highest: **Stranger**, **Liked**, **Cared for**, **Loved**, **Beloved**.
- Love alone moves a blob between the first four. Fresh love moves it up. Fading moves it back down.
- The more love a blob has, the more it helps. An adult or an elder ages more slowly, so a blob whose love is kept high does not die of old age, and it is less likely to have a mishap (section 7). Its love level also helps it have children more readily and gives a small boost to its luck. These effects fade with the love.
- **Beloved** is the god's choice, not something love reaches on its own. Once a blob is Loved, the player may spend deity points to make it Beloved (section 11). Like giving love, this can only be done while the blob is at home.
- A blob that is made Beloved stays Beloved for the rest of its life.
- A Beloved blob never ages and never has a mishap, at home or away. It can still die of the dangers of an expedition.

## 9. Breeding

**Pairing.** Blobs at home pair up on their own. Pairing is mostly chance, but the closer two blobs' friendship, the more likely they are to pair, and well-loved blobs are more likely too. The player does not choose who pairs, except by Matchmake (section 11).

**Limits.**

- Only adults have children. Children and elders do not.
- A blob has children only a few times in its life, with a rest between. A Matchmake counts as one of those times.
- No children are born while the Meadow is full.

**Children.** One pairing can produce no child, one child or several. Higher Fertility makes more children likelier.

**What a child inherits.** Each look gene and each stat is decided separately, in one of three ways:

- **Blend** (the usual one): a value near the average of the two parents.
- **Throwback**: a copy of one ancestor's value, usually a parent, sometimes a grandparent.
- **Big mutation** (rare): a large jump upward.

This holds for all three groups of stats, with these additions:

- Stats a parent gained on expeditions pass on like any others.
- A child can inherit an evolved stat only from a parent that has it. A big mutation is the one way a child can be born with an evolved stat neither parent has.
- Luck comes from both parents plus chance.
- Talent comes from both parents, and is higher when the parents had higher ranks.
- Colours blend by shifting hue, never by mixing into brown.

A look gene that is a word, such as shape or element, cannot be averaged or jump upward. It is decided in the same three ways, but each one works like this:

- **Usual**: a copy of one parent's value.
- **Throwback**: a copy of one ancestor's value, as for a number.
- **Big mutation**: a different value, picked at random.

**Rank at birth.** Every child is born a Rookie, whatever its parents' ranks.

## 10. Ranks

Rank is experience, separate from stats. From lowest to highest: Rookie, Experienced, Professional, Hardened, Veteran, Master, Grandmaster.

- A blob moves up one rank each time it has a breakthrough on an expedition (section 12).
- A higher rank makes a blob safer on expeditions.
- Rank is never inherited.

## 11. Deity points

Deity points are the god's own currency, and they are rare.

**Earning.** A world earns deity points through achievements. Every achievement is announced in the news. The Achievements panel shows which of the others the world has earned. Checkpoints are shown on the map instead: each checkpoint no blob of the world has cleared yet shows the deity points its first clearing pays (section 12).

Achievements that can repeat:

- **A new generation.** Each time the first blob of a new generation is born, starting with the first children of the founders. Every fifth generation is a bigger achievement.

Achievements earned once per world, or once for each item named:

- **A checkpoint cleared for the first time.** Once per checkpoint.
- **A new evolved stat.** The first time any blob of the world gains it. Once per evolved stat.
- **A new rank.** The first time any blob of the world reaches it. Once per rank.
- **The first blob made Beloved.**
- **The first big mutation** born.
- **The first blob to die of old age.**
- **The first blob to hold every evolved stat.**
- **The Meadow full** for the first time.

More may be added. Ideas for them are collected in [ideas/achievements.md](ideas/achievements.md).

**Spending.** The player spends them on five things:

- **Opening the second biome.** A new world has only the Whispering Woods open.
- **Matchmake.** The player picks two adult blobs at home to have children, instead of waiting for them to pair up on their own. The rest between breedings does not apply, but both blobs must have breedings left. Unlike a pairing of their own (section 9), a Matchmake always gives at least one child.
- **A bigger love pool.** Raises the cap on the player's love.
- **Expanding the Meadow.** Makes room for more blobs. Each expansion adds more room than the last and costs more.
- **Making a blob Beloved.** Only for a blob that is already Loved (section 8).

## 12. Expeditions

**No wild mates in this version.** Meeting a wild blob and bringing it home is not part of the class version. The idea is kept in [ideas/expeditions.md](ideas/expeditions.md).

**The concept.** The player picks a blob at home and sends it into an open biome. Any blob can go, whatever its age. Inside the biome the blob meets three checkpoints in order. Between checkpoints it travels. At a checkpoint it faces a challenge that tests certain stats. If it lives, it stops there and waits for the player, who chooses whether it keeps going to the next checkpoint or comes home. Every checkpoint further offers bigger gains and a bigger chance of dying, and the player decides when to stop. What happens at a checkpoint is decided by one roll, made in secret when the blob sets off towards it (see One roll). A blob the roll dooms dies somewhere on the way, not at the checkpoint itself, so a death can come at any moment. Nothing is gained on the way between checkpoints. The player sees what happened at a checkpoint when the blob gets there, and its gains, a new rank and any achievements arrive at that moment.

**The map.** Expeditions are shown on a map of each biome, in a pop-up over the Meadow. The map shows the way from the Meadow only as far as the world's blobs have gone: the trail appears behind a blob as it walks, and a checkpoint appears once any blob of the world has reached it, and stays for the rest of the world. Each checkpoint not yet cleared, and the choice to keep going, shows the deity points that clearing new checkpoints would pay. The map also shows each blob that is out there as a token on its way or at the checkpoint where it waits. There is one map per biome. A biome that is not open yet is shown locked, and the player can open it there with deity points (section 11). Several blobs can be out at once, in the same biome or in different ones. The map is where the player sends a blob, and where they choose for a blob that waits at a checkpoint. A blob that is away can also be found on the map from its own card. The button that opens the map shows how many blobs are waiting at a checkpoint, exploring (travelling towards one) and coming home, leaving out any count that is 0. How a token moves on the map is for show and changes nothing in the rules. How the map looks is described in [ideas/expeditions.md](ideas/expeditions.md).

**Before sending.** When the player is about to send a blob, a pop-up lists each checkpoint's recommended stats next to the blob's own. Each of the blob's stats is coloured by how it compares: **green** when it meets the recommended level, **gold** when it is somewhat below, and **red** when it is well below. The cut-offs between the colours are in the config. If the blob is tired, the pop-up says so, and it says so if the blob is hurt: low on health, by a share set in the config. The colours and the warnings are advice only: any blob may go.

**Following an expedition.** While a blob is away, the player can see where it is, what it is doing, and its health and energy as they change (section 5). That is where the tension is: the player watches a blob wear down and does not know how the next checkpoint will go.

**Seeing the gains.** Until a blob is home, its card shows its stats with what this trip has added so far: a green arrow and the amount next to every stat that went up, and its new rank after a breakthrough. After each checkpoint the card shows that checkpoint's gains on top, so the player sees the latest result whenever they open the blob, for as long as it waits. A blob sent on further shows the gains of the whole trip. Once it is home, its card shows its stats as usual.

**Biomes.** This version has two, with three checkpoints each. Any blob can reach the start of an open biome straight from home.

| Biome | What it is like | What it tests |
|---|---|---|
| Whispering Woods | A forest of predators. Open from the start | Strength, Speed, Evasion, Physical damage resistance |
| Sunscorch Desert | Heat and venom, and harsh enough to wear a blob out. Opened with deity points | Strength, Heat resistance, Poison resistance. Fatigue builds faster here, so Stamina matters more |

Health is never tested. It is what damage comes off.

**Checkpoints.** Each checkpoint tests some of its biome's stats and recommends a level for each one. The first checkpoint of a biome tests base stats only. Deeper checkpoints add the biome's hazards, so a blob meets its first hazard at the second checkpoint and gains evolved stats as it goes further. A hazard is an evolved stat that a checkpoint tests. The recommended levels rise with each checkpoint. They are recommendations, not requirements: any blob may try.

| Biome | Checkpoint 1 | Checkpoint 2 adds | Checkpoint 3 adds |
|---|---|---|---|
| Whispering Woods | Strength, Speed | Physical damage resistance | Evasion |

The Sunscorch Desert follows the same pattern: Strength first, then Heat resistance, then Poison resistance.

A blob has **cleared** a checkpoint when it has faced it and lived.

**Checkpoints in order.** The player sends a blob to a checkpoint of their choice, but only to one whose previous checkpoint the blob has reached on an earlier trip. Checkpoint 1 is always allowed. On the way, the blob passes every earlier checkpoint without stopping: it faces each one as usual (one roll, damage, and gains), but it does not wait there and the player is not asked. So no blob ever skips a checkpoint. To grow safely, a player can send a blob to the first checkpoint, bring it home, and send it again: each visit can still teach it something while its stats are below or near the recommended levels.

**The trip.** The player chooses the blob, the biome and the checkpoint to go to, and then decides at each checkpoint where it stops:

1. The blob sets off from home towards the first checkpoint.
2. As it sets off, the roll for the checkpoint ahead is made in secret.
3. It travels. Travelling takes time, and less for a faster blob. Later stretches take longer. Fatigue builds on the way.
4. If the roll doomed it, it dies at a random moment on the way, and the trip is over.
5. Otherwise it arrives and faces the checkpoint: the result of the roll, its damage and its gains. The player can see it at once. If the damage takes the last of its health, it dies there, and the trip is over.
6. If this checkpoint is before the one the player sent it to, it goes straight on, and the trip goes on from step 2.
7. Otherwise it stops at the checkpoint and waits. While it waits it slowly heals and loses fatigue, and it still ages.
8. The player chooses: **keep going** to the next checkpoint, or **come home**. After the third checkpoint there is nowhere further, so the only choice is to come home.
9. If it keeps going, it sets off for the next checkpoint, and the trip goes on from step 2.
10. If it comes home, it walks back to the Meadow, and the trip ends when it gets there.

The player can choose only while the blob waits at a checkpoint. A blob that is travelling cannot be called back. A blob whose player never chooses waits at its checkpoint for as long as it takes. It keeps healing and resting, but it keeps ageing too, so it can die of old age out there. Being badly hurt or tired never makes a blob turn back on its own: that is the player's call, so a blob can die on an expedition.

**Known paths are quicker.** The first time a blob heads for a checkpoint it does not know the way, and the stretch takes longer. Once it has reached a checkpoint, it knows the way there, and every later stretch to that checkpoint, on this trip or a later one, is quicker. Each blob learns its own way. The game remembers how many times each blob has reached each checkpoint, and the player can see it. The way home is always known.

**The way home.** Coming home takes time: as long as the stretches back to the Meadow, at the quicker pace of a known path. On the way home the blob heals, gains no fatigue and faces no checkpoint. It can still die of old age.

**What can happen at a checkpoint.** Exactly one of these:

- **Dies.** The blob is gone for good.
- **Grows.** Some of the blob's stats rise a little. This is the common result.
- **Breakthrough.** A big jump in stats, and one rank higher. Uncommon, and rarer at each rank. A Grandmaster has no rank left to reach, so it cannot have one.

**One roll.** The result comes from a single roll, made in secret when the blob sets off towards the checkpoint, with the fatigue it will have when it gets there. Nothing about it is shown before the blob arrives, or before it dies on the way. The blob's stats are compared with the checkpoint's recommended levels, which gives one measure of how ready the blob is for that checkpoint. An evolved stat the blob does not have counts as none at all. That measure sets the chance of each of the three results. Rank, luck, love and fatigue then shift those chances, as the ten rules below describe.

**Damage.** A blob that lives through the roll still takes damage, which comes off its current health. The less ready the blob was, the more damage it takes. If that damage brings its health to nothing, it dies after all, whatever the roll said. At a checkpoint that tests Evasion, a blob with Evasion has a chance to avoid the damage completely.

**Health on a trip.** A blob heals slowly all the time: while travelling, while waiting at a checkpoint, on the way home and at home. A blob with Regen heals faster. Damage is never undone in any other way, so it carries over from one checkpoint to the next.

**Fatigue on a trip.**

- Each stretch towards a checkpoint adds fatigue. Later stretches add more, and every stretch adds more in a harsher biome.
- Fatigue can never be more than the blob's limit, which is its Stamina. A blob sent on while its next stretch would take it past the limit stays at the limit, as tired as it can be.
- Below a certain share of that limit, fatigue does nothing. Above it, the blob is tired: it is more likely to die, takes more damage, and is less likely to have a breakthrough. The nearer the limit, the worse.
- Waiting at a checkpoint takes fatigue away slowly. Being at home takes it away quickly. So the choice at a checkpoint is to push on tired, to wait out there, or to come home and rest.
- A blob that is sent out while it is still tired starts its trip with the fatigue it has.

**How a trip ends.** In one of two ways:

- The blob **dies**, at a checkpoint, or of old age or in a mishap on the way.
- The blob **comes home**, when the player brings it back from a checkpoint.

A blob that comes home keeps everything it gained on the way.

**What a blob gains.**

- **Growth.** A blob that grows gains a little in each stat the checkpoint tested, as long as it has that stat. It gains most in the stats where it was furthest below the recommended level, and next to nothing in those where it was far above. A child gains more.
- **Breakthrough.** The same gains, several times larger, and one rank higher.
- **A new evolved stat.** A blob that lives through a checkpoint with a hazard, without having that hazard's evolved stat, has a chance to gain the stat. It starts low and can grow from then on.
- **Regen.** A blob that a checkpoint leaves close to death, and that lives, has a chance to gain Regen, if it does not have it yet.
- **Stamina.** Stamina is not tested by any checkpoint. It grows when the trip ends and the blob is home again. The more checkpoints the blob cleared, the more it grows. A blob that set off for home exhausted, with its fatigue at its limit, grows it only slightly.

Health does not grow on expeditions.

**What shapes the result.** The ten rules below say which way each thing pushes the result. How strongly each one pushes is tuning: every strength, threshold and chance is a number in the config, described in [data-contract.md](data-contract.md).

1. **Stats too low.** A blob below a checkpoint's recommended stats is more likely to die there. If it survives, it is more likely to grow in the stats it was missing.
2. **Stats too high.** A blob far above the recommended stats is very unlikely to die and learns little. It rarely has a breakthrough.
3. **Rank.** A higher rank lowers the chance of dying everywhere, and softens the penalty for being below the recommended stats.
4. **Luck.** A lucky blob gets a small push toward every good outcome. Love adds a little more for as long as it lasts.
5. **Fatigue.** Fatigue builds with every stretch towards a checkpoint, and faster in a harsher biome. Past a certain point a tired blob does worse and dies more easily. Stamina sets the limit, so it decides how deep a blob can safely go. A long trip grows Stamina. A trip that ends in exhaustion grows it only slightly.
6. **Evolved and hidden stats.** An evolved stat matters only at a checkpoint that has its hazard. A blob without that stat faces the hazard unprotected, and may gain the stat if it survives. Talent makes a breakthrough more likely.
7. **Health carries over.** Damage taken at one checkpoint is still there at the next. A blob heals slowly the whole time, faster if it has Regen, but rarely enough to arrive fresh. A blob whose health runs out dies.
8. **Age.** Children and elders go with the lower stats they have at that age, so they are at more risk. A child grows faster from a good trip.
9. **Growth fills the gaps.** A blob grows in the stats that a checkpoint tested, and grows most where it fell furthest short. Easy checkpoints teach little.
10. **Randomness in every roll.** Nothing above is certain. Each is a push on the odds, and two identical blobs at the same checkpoint can come back differently. The game should feel clearly probabilistic, but not wild: a strong blob can still die and a weak one can still do well, yet stats and the player's choices decide most outcomes, and a result should make sense when the player looks back at the blob's stats and fatigue. The random numbers come from a seeded generator, so a test can repeat an exact result.

## 13. Not settled yet

These are known gaps. Nothing here is to be built until it is settled and written into the sections above.

- **Expeditions:** how the map is drawn, checkpoint capacity and wild mates. See [ideas/expeditions.md](ideas/expeditions.md).
- **Achievements:** whether to add more than the ones in section 11. Ideas are collected in [ideas/achievements.md](ideas/achievements.md).
- **Family:** whether blobs know who their relatives are, and whether relatives may pair. See [ideas/relationships.md](ideas/relationships.md).
