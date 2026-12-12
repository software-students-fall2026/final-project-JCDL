# Relationships

Status: Proposed

The settled part is in [../game-spec.md](../game-spec.md), section 6: every pair of blobs has a friendship, one of five tiers from Strangers to Best friends, and the bio shows it as their relationship. This file holds ideas that go further. Nothing here is built from.

## Family

The idea is one package. It is meant to be accepted or rejected as a whole, because family labels without a rule against relatives pairing would be odd.

- **Family labels.** A blob's relationship with a relative shows the family tie instead of a friendship tier: parent, child, grandparent, grandchild or sibling. Cousins and anything further count as not family. Every tie can be worked out from `parents`, which every blob already stores, so the labels need no new stored data.
- **Family are not friends.** Relatives have no friendship tier and get no friendship bonus to pairing.
- **Family cannot pair.** Parent and child, grandparent and grandchild, and siblings never have children together.
- **One mate each.** A blob that has bred has one lasting mate, shown as "mate" in its relationships, and breeds only with that mate.

Open questions:

- **When a mate dies, can the blob take a new one?** One suggestion: yes.
- **Do small worlds survive it?** With four founders, one mate each, no pairing between siblings and no wild mates, a world can run out of allowed pairs. If one founding couple has no children, every blob of the next generation is a sibling of every other. Starting with more founders is one fix. The die-out rate should be checked in the sandbox before this is settled.
- **Who builds it?** It changes pairing, which is part of the breeding work, so the team should agree before pairing is built on it.

## Childhood friends

A pair that becomes friends while both are children could earn a special "childhood friends" status, which no other pair can get. What it would do, if anything beyond the label, is open.
