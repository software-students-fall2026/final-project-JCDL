"""The reasons the news gives when a blob dies in a mishap (game spec, section 7).

The engine stores only the death cause `mishap` (data contract, `events`). The
reason is for show, so the web app picks it, as it does the activity lines. Each
reason is written to follow a name ("Pip tried to hug a cactus and lost"), and the
news shows it, capitalised, under "Pip died.". The pick comes from the event itself, so
the same death always reads the same, on every page and after every restart.
"""

import zlib

# Each reason is the line under "Pip died." in the News, so it need not repeat the
# death. A mishap can happen at home or away, so no reason names a place.
REASONS = (
    # Leo's first ten.
    "forgot how to breathe and died",
    "tried to hug a cactus and lost",
    "challenged a thundercloud to a staring contest",
    "sneezed so hard it popped",
    "tried to swallow the moon's reflection in a puddle",
    "rolled down a hill and never stopped",
    "was mistaken for a pudding by a passing bear",
    "argued with a bee about who was rounder",
    "fell asleep inside a teapot",
    "tried to fly by flapping its eyelids",
    # The rest.
    "laughed at its own joke for three days straight",
    "tried to count every blade of grass in the world",
    "lost a game of tag to a falling acorn",
    "wobbled once too many times",
    "tried to bounce higher than the clouds and almost made it",
    "held its breath to win an argument with itself",
    "mistook a beehive for a hat",
    "tripped over its own shadow",
    "tried to outstare the sun",
    "was carried off by an unusually strong breeze",
    "drank an entire puddle on a dare",
    "tried to juggle three hedgehogs",
    "went to sleep in a snowdrift to see what dreams felt like there",
    "tried to teach a rock to swim",
    "ate a mushroom that was clearly labelled 'no'",
    "got stuck in a rabbit hole and was too polite to ask for help",
    "spun round and round until it unravelled",
    "tried to win a race against a waterfall",
    "was squished by a very affectionate cow",
    "blew a bubble so big it floated away inside it",
    "tried to sneak up on a lightning bolt",
    "stepped on a rake, twice",
    "read the last page of a very scary book",
    "wondered what was inside a volcano and went to look",
    "tried to fit into a walnut shell",
    "tickled a sleeping badger",
    "stretched to reach a cloud and snapped",
    "tried to whistle through a straw and inhaled a dandelion",
    "was startled by a particularly loud butterfly",
    "melted into a pudding during a sunny afternoon nap",
    "tried to win a tug of war with the wind",
    "challenged a goose to a duel",
    "jumped into a pond to catch its reflection",
    "tried to eat soup with a fork for a whole week",
    "slipped on a banana peel it had placed there itself",
    "followed a firefly a little too far",
    "tried to sing higher than a bird",
    "was flattened by a falling pinecone the size of a pumpkin",
    "hid in a cupboard during hide-and-seek and was never found",
    "tried to give a hedgehog a back rub",
    "fell into a pie and could not stop eating",
    "dared a frog to a jumping contest and jumped off a cliff",
    "tried to catch the rain one drop at a time",
    "was politely asked to leave by a thunderstorm and refused",
    "hiccuped itself into the sky",
    "took a nap on an anthill",
    "tried to herd a flock of very angry ducks",
    "got tangled in a spiderweb and was too embarrassed to wriggle",
    "attempted a handstand without any hands",
    "ate the whole birthday cake, candles included",
    "tried to tickle a crab",
    "wandered into a nettle patch to make friends",
    "tried to see how long it could stay upside down",
    "got lost inside its own daydream",
    "made a face that got stuck, forever",
    "tried to lick a frozen fence post",
    "challenged a snail to a race and was too proud to admit defeat",
    "was knocked over by a gust of applause",
    "tried to make a snow angel in the sand",
    "fell off a mushroom it was using as a stool",
    "tried to hatch a pebble",
    "rode a leaf down a stream into a waterfall",
    "played hide-and-seek with a fox and was very good at seeking",
    "tried to hug the sun",
    "laughed so hard it forgot to stop",
    "was swallowed by an extremely large yawn",
    "kept walking to find the end of a rainbow",
    "tried to win a staring contest with an owl",
    "ate a whole jar of very spicy jam",
    "tried to bottle a breeze and was blown away",
    "sat on a hedgehog by mistake",
    "tried to sleep standing up, like a horse",
    "went to ask a bear for directions",
    "bounced off a trampoline made of jelly",
    "tried to dig to the other side of the world",
    "was chased off a log by an indignant squirrel",
    "fell into a well while wishing for a longer life",
    "tried to catch its own tail, and did",
    "took the shortcut through the bramble patch",
    "forgot which way was up",
    "tried to see how many berries fit in its mouth",
    "got stuck in a hollow log trying to hear the echo",
    "was rolled away by a very enthusiastic beetle",
    "tried to ride a startled deer",
    "danced so hard its feet flew off",
    "dared the river to a swimming race",
    "tried to wake a hibernating bear for a chat",
    "waved goodbye to a cloud and floated after it",
    "tried a cartwheel on a cliff edge",
    "listened to the crickets so long it forgot to eat",
)


def reason_for(event):
    """The reason the news gives for this mishap, the same every time for one event.

    The pick hashes the event's `_id` with CRC-32, which never changes between
    runs, as Python's own `hash` would. An event without an `_id` is hashed by
    its time and its blobs.
    """
    if event.get("_id") is not None:
        key = str(event["_id"])
    else:
        key = f"{event.get('at')}:{event.get('blob_ids')}"
    return REASONS[zlib.crc32(key.encode("utf-8")) % len(REASONS)]
