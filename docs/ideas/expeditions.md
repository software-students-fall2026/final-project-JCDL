# Expeditions

Status: Proposed

The concept of an expedition is settled in [../game-spec.md](../game-spec.md), section 12: what an expedition is, the two biomes, what can happen at a checkpoint and how a trip ends, and which way each of ten things pushes the result. This file holds what is not settled: how strongly each one pushes, and how they combine. Nothing here is built from.

## Open questions

1. **Which stats does each checkpoint test?** The spec says what each biome tests. One idea: the first checkpoint tests only base stats, and deeper ones add the biome's hazards, so blobs gain evolved stats as they go further.
2. **How far does a blob go?** Does the player pick a target checkpoint when sending a blob, or does the blob keep going until it turns back, dies or reaches the end?
3. **How do the pushes combine into one result?** The spec lists ten things that shift the odds. One idea: each checkpoint is a single roll, where the gap between the blob's stats and the recommended stats sets the base odds, and rank, luck and fatigue each shift them.
4. **How likely is each outcome** for a blob that exactly meets the recommended stats? Earlier drafts disagreed widely on how often such a blob should die.
5. **Where does fatigue start to hurt?** One idea from Julian: past a threshold, for example about 70% of the blob's limit, it starts to do worse.
6. **How much does a stat grow,** and how much bigger is a breakthrough?
7. **How is an evolved stat first gained?** Every time a blob survives the hazard, or only by chance? For Regen, how close to death counts? One idea from Julian: dropping to about 30% health.
8. **When does the next checkpoint open?** One idea: when any blob of the world has cleared the one before it.

## Showing an expedition

The spec settles that the player can follow a blob that is away, and names two ways to show it. This is the thinking behind the second one.

**The map view.** The player sees a map of the biome from above, with its three checkpoints marked. The blob is a pin on the map. It wanders as if exploring, and leaves a dotted, squiggly trail behind it, so the player can see where it has been. Then it reaches a checkpoint, and the player sees what happened there.

**The simple view.** No map. The page says which checkpoint the blob last reached and whether it is travelling or resting, with its health and fatigue.

Open questions:

- **How does the blob wander?** The path is for show, so the page can draw it. It still needs to look like exploring and not like a straight line.
- **How long does it take to reach a checkpoint?** Julian's idea is that it is partly random. The spec only says that Speed shortens it. Does the page know the arrival time in advance, or does the pin wander until the engine says it has arrived?
- **Does the trail stay** after the expedition is over, as a record of the trip?
- **Known paths are faster.** An idea from Julian: the first time a blob heads for a checkpoint it wanders, and the trip takes longer. Once it has reached that checkpoint before, the squiggly trail becomes a direct line and it gets there much faster. Open: is this per blob, or does one blob's first visit open the direct path for the whole world?
- **What does the map show at a checkpoint?** The result has to land with some weight: the blob died, grew, broke through or met a wild blob.

## Carrying on or going home

The spec says a blob that finds a wild mate brings it home, and that this ends the expedition. Julian has since said the blob could carry on to the next checkpoint or go home. This belongs with open question 2, how far a blob goes, and is not settled:

- Who decides, the player or the blob?
- Does the choice come at every checkpoint, or only after a wild mate?
- If the blob carries on, where is the wild blob meanwhile?

## Questions for Leo

The model gets settled when Leo answers these, here or in a pull request that edits this file:

- Do the ten rules in the spec match what we discussed? Is any of them wrong or missing?
- Question 3 above: is one roll per checkpoint enough for this version?
- Question 2 above: target checkpoint, or keep going?

## Future idea: an expedition simulator

A small sandbox, separate from the game, that runs the expedition functions at high speed. It would send thousands of made-up blobs through a biome with the real randomness and report what happened: how many died at each checkpoint, how fast stats grew, how often each outcome came up. We would use it to tune the numbers before players feel them.

Not to be built now. It only becomes useful once the questions above are settled and the functions exist.
