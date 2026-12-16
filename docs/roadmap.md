# Roadmap

What each version of the game adds. Ordered by version, with no dates and no names, so anyone can pick up work whenever they can.

Each version is playable on its own, so work can stop after any of them and still leave a working game. A version is done when its features work as [game-spec.md](game-spec.md) describes, its tests pass with at least 80% coverage, and it is deployed. Tasks for the current version are on the [project board](https://github.com/orgs/software-students-fall2026/projects/140).

## 0.1 Skeleton

Something runs end to end.

- Sign up, log in, log out.
- Starting a world: four founders appear in the Meadow, drawn from their look genes.
- The engine wakes up on its own, handles player requests and moves the world's clock forward.
- Each service writes only what the data contract allows it. Separate database logins that enforce this are planned but not set up in the class version.
- Both services build, test and deploy through their own pipeline.

## 0.2 Life at home

A bloodline you can watch and care for.

- Ageing through the three life stages, and death of old age.
- The love pool, giving love, and the love levels up to Loved.
- Blobs acting on their own at home: activities, and friendships that grow through five tiers.
- Breeding: pairing, children, and inheritance by blend, throwback and big mutation.
- Meadow capacity.
- Naming blobs, the blob bio and the family tree page.
- The end of a world, and starting again.
- The news: what happened since the player's last visit.
- Deleting an account.

## 0.3 Expeditions

Risk, and a reason to take it. The expedition model in [game-spec.md](game-spec.md), section 12: the player decides at each checkpoint whether a blob keeps going or comes home.

- Sending a blob into the Whispering Woods from the map, to the checkpoint the player picks, after a pop-up compares its stats with the recommended ones in green, gold and red.
- A blob's card showing the gains of its trip so far, and the map button showing how many blobs are waiting, exploring and coming home.
- Checkpoints, what can happen at each one, and the choice to keep going or come home.
- Fatigue and health on a trip, the way home, and quicker known paths.
- Stat growth, evolved stats and ranks.
- Following a blob that is away on the map: where it is, its health and its energy.

## 0.4 Deity points

The god's own choices.

- Achievements, and the deity points they earn.
- Opening the Sunscorch Desert.
- Matchmake.
- A bigger love pool, and expanding the Meadow.
- Making a blob Beloved.

## 1.0 Class release

- Everything above, deployed and playable at a public address.
- The README is complete, and a person has followed its setup steps from scratch.
- The team's report on working with agents is written.

## Later

Not planned for the class version. Listed so good ideas are not lost.

- Wild mates: meeting a wild blob on an expedition and bringing it home (see [ideas/expeditions.md](ideas/expeditions.md)).
- Checkpoint capacity: a limit on how many blobs can wait at one checkpoint (see [ideas/expeditions.md](ideas/expeditions.md)).
- Family: blobs that know their relatives, and rules for who may pair (see [ideas/relationships.md](ideas/relationships.md)).
- Omen.
- More achievements (see [ideas/](ideas/)).
