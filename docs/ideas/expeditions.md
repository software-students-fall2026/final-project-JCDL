# Expeditions

Status: Exploring

Expeditions are settled in [../game-spec.md](../game-spec.md), section 12: the map, what each checkpoint tests, the single roll, damage, fatigue, the player's choice at each checkpoint, known paths, the way home, what a blob gains and how a trip ends. Their numbers are in the config, described in [../data-contract.md](../data-contract.md). Why they work the way they do is in [../../ai/decisions.md](../../ai/decisions.md).

This file holds what is still not settled: how the map looks and moves, checkpoint capacity, and wild blobs. It also keeps the thinking behind the expedition simulator. Nothing here is built from.

## How the map looks

The spec settles that expeditions are shown on a map of each biome, with a token for each blob out there. How it looks and moves is for show. The prototype in the art direction canvas is the starting point.

Open questions:

- **How does a token move?** It can wander as if exploring on a path the blob does not know yet, and walk straight on a known path, which matches the rule that known paths are quicker. The page knows when a blob will arrive, from `stretch_started_at` and `next_change_at`.
- **Does a trail stay** after the expedition is over, as a record of the trip?
- **What does the map show at a checkpoint?** The result has to land with some weight: the blob died, grew or broke through.

## Checkpoint capacity

Not in the class version. The idea: each checkpoint has a limit on how many blobs can wait there at once. One idea from Julian: it rises in the harder biomes later in the game. What happens to a blob that arrives at a full checkpoint is open.

## Wild blobs

Wild mates are not in the class version (spec section 12). The idea: at a checkpoint a blob meets a wild blob, which comes home with it and joins the world, carrying new genes and perhaps evolved stats nobody at home has. It was the rarest checkpoint result, and could not happen while the Meadow was full. Its fields stay in the data contract, unused, so a later version can bring it back.

If wild mates come back, the earlier thinking on how they would fit the player's choice at each checkpoint:

- A wild blob joins at the checkpoint where it is found. From then on the player can see its stats, but it is not part of the world until it reaches home.
- It follows the blob that found it, on to the next checkpoint or home. The player cannot choose for it. It can die on the way, like any blob.
- If the blob that found it dies, the wild blob stays in the wild and is lost to the player.
- It does not count towards the Meadow's capacity until it is home. What happens when the Meadow is full by the time it arrives is open.

Not settled, if it comes back:

- **How are a wild blob's genes and stats made?** The spec says it carries new genes and perhaps evolved stats nobody at home has. How strong it is, and whether that depends on the checkpoint where it was found, is open.

## An expedition simulator

This is now built as the developer sandbox in `sandbox/`. The thinking behind it stays here.

A small sandbox, separate from the game, that runs the real expedition functions at high speed. It sends thousands of made-up blobs through a biome with the real randomness and reports what happened: how many died at each checkpoint, how fast stats grew, how often each outcome came up. It is for tuning the numbers before players feel them.

The expedition rules were shaped for this. Every number is in the config, and so is the shape of every curve, so a model tuned in the simulator is a config the engine can run unchanged.

Open questions:

- **How hard should each checkpoint be?** Settled as a tuning target in [../../ai/decisions.md](../../ai/decisions.md): an average founder sent straight on survives checkpoint 1 about 80% of the time, checkpoint 2 about 65% and checkpoint 3 about 45%, counted from home. Fairness comes from the numbers and from the player's choice, since a blob never turns back on its own.
- **How often should a blob that exactly meets a checkpoint die?** Earlier drafts disagreed widely. The config has a starting value, not an agreed one.
