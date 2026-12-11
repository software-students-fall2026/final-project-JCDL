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
9. **Does a blob keep going after a breakthrough?** The spec settles that death, growth, a breakthrough and a wild mate are each decided at a checkpoint, and that a wild mate ends the trip. It does not say whether a blob that breaks through carries on to the next checkpoint.

## Questions for the reviewer

Leo, your review of this pull request is how the model gets settled. The most useful things to answer:

- Do the ten rules in the spec match what we discussed? Is any of them wrong or missing?
- Question 3 above: is one roll per checkpoint enough for this version?
- Question 2 above: target checkpoint, or keep going?

## Future idea: an expedition simulator

A small sandbox, separate from the game, that runs the expedition functions at high speed. It would send thousands of made-up blobs through a biome with the real randomness and report what happened: how many died at each checkpoint, how fast stats grew, how often each outcome came up. We would use it to tune the numbers before players feel them.

Not to be built now. It only becomes useful once the questions above are settled and the functions exist.
