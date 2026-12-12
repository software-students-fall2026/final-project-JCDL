# Expeditions

Status: Exploring

The simple version of expeditions is settled in [../game-spec.md](../game-spec.md), section 12, and is the one built for class: what each checkpoint tests, the single roll, damage, fatigue, what a blob gains and how a trip ends. Its numbers are in the config, described in [../data-contract.md](../data-contract.md). Why it works the way it does is in [../../ai/decisions.md](../../ai/decisions.md).

This file holds what is still not settled: how to show an expedition on a map, the full version of expeditions, and wild blobs. It also keeps the thinking behind the expedition simulator. Nothing here is built from.

## Showing an expedition

The spec settles that the player can follow a blob that is away, and names two ways to show it. This is the thinking behind the second one.

**The map view.** The player sees a map of the biome from above, with its three checkpoints marked. The blob is a pin on the map. It wanders as if exploring, and leaves a dotted, squiggly trail behind it, so the player can see where it has been. Then it reaches a checkpoint, and the player sees what happened there.

**The simple view.** No map. The page says which checkpoint the blob last reached and whether it is travelling or resting, with its health and fatigue.

Settled since this was written: the page knows when a blob will arrive. The expedition stores when the current stretch began and when it ends, so the pin can be timed to reach the checkpoint at the right moment.

Open questions:

- **How does the blob wander?** The path is for show, so the page can draw it. It still needs to look like exploring and not like a straight line.
- **Does the trail stay** after the expedition is over, as a record of the trip?
- **What does the map show at a checkpoint?** The result has to land with some weight: the blob died, grew or broke through.
- **Is the way home shown?** In the simple version a trip ends at a checkpoint and the blob is at home at once.

## The full version

The spec's simple version runs an expedition on its own: the blob goes from checkpoint to checkpoint until it dies, turns back or finishes. The full version is Julian's idea of how expeditions should work in the end. It is not settled.

**The player decides at each checkpoint.**

- A blob that arrives at a checkpoint stays there. It can wait for as long as the player likes.
- While it waits it slowly recovers health and fatigue. Regen makes the health come back faster, as on the way (spec section 12, rule 7).
- If the player never answers, nothing else happens: the blob keeps resting at the checkpoint.
- At any time while the blob is at a checkpoint, the player clicks on it and chooses: come home, or keep going to the next checkpoint.
- Each checkpoint has a maximum capacity, a limit on how many blobs can rest there at once. The number is decided later.

**A wild blob joins at the checkpoint where it is found.**

- From then on the player can see its stats. It is not part of the world yet: it becomes the player's only when it reaches home.
- It follows the blob that found it, on to the next checkpoint or home. The player cannot choose for it.
- It can die on the way, like any blob.
- If the blob that found it dies, the wild blob stays in the wild and is lost to the player.
- It does not count towards the Meadow's capacity until it is home.

**Known paths are faster.** The first time a blob heads for a checkpoint it wanders, and the trip takes longer. Once it has reached that checkpoint, its trail there becomes a direct line and it gets there much faster. This is per blob: each blob has to find its own way the first time.

Still open:

- **How big is a checkpoint's capacity?** One idea from Julian: it rises in the harder biomes later in the game. What happens to a blob that arrives at a full checkpoint is also open.
- If a wild blob only joins the world at home, what happens when the Meadow is full by the time it arrives?

## Raised by the simple version

Questions for the full version that building the simple one brought up:

- **Does the way home take time,** and can anything happen on it?
- **May the player push a blob past the point where it would turn back** on its own in the simple version?
- **Can the player call a blob back** between checkpoints?
- **Does a checkpoint have to be opened?** One idea: a blob can only go on to a checkpoint once some blob of the world has cleared the one before it. The simple version has no such rule.

The simple version is built so that the full one can follow. Whether a blob carries on is decided in one place, and the full version would put the player's choice there.

## Wild blobs

Wild mates are not in the class version (spec section 12). The idea: at a checkpoint a blob meets a wild blob, which comes home with it and joins the world, carrying new genes and perhaps evolved stats nobody at home has. It was the rarest checkpoint result, and could not happen while the Meadow was full. Its fields stay in the data contract, unused, so a later version can bring it back.

Not settled, if it comes back:

- **How are a wild blob's genes and stats made?** The spec says it carries new genes and perhaps evolved stats nobody at home has. How strong it is, and whether that depends on the checkpoint where it was found, is open.

## An expedition simulator

This is now built as the developer sandbox in `sandbox/`. The thinking behind it stays here.

A small sandbox, separate from the game, that runs the real expedition functions at high speed. It sends thousands of made-up blobs through a biome with the real randomness and reports what happened: how many died at each checkpoint, how fast stats grew, how often each outcome came up. It is for tuning the numbers before players feel them.

The simple version was shaped for this. Every number is in the config, and so is the shape of every curve, so a model tuned in the simulator is a config the engine can run unchanged.

Open questions:

- **Does a blob need a second reason to turn back?** Settled: no. Only tiredness turns a blob round, and being badly hurt does not, so blobs can die on a trip (spec section 12). Fairness has to come from the numbers. The target in [../../ai/decisions.md](../../ai/decisions.md) is that about 80% of founders survive their first trip.
- **How often should a blob that exactly meets a checkpoint die?** Earlier drafts disagreed widely. The config has a starting value, not an agreed one.
