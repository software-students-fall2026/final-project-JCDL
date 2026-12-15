/* Activities at home (game spec section 6) and the line about what a blob is doing
   (section 5), for show only: nothing here is stored or sent, and nothing changes a
   stat or love.

   blob.js already lets blobs wander and jump. This file adds resting and playing in
   between: on its turn a blob standing still may lie down for a nap or bounce about,
   and walking, a jump or being picked up ends that at once. Now and then one blob
   shows a bubble with a short line, picked at random, about what it is doing.
   It runs only on the Meadow. Load it after blob.js has put the blobs on the stage. */
(function () {
'use strict';

// The lines, one list for each activity. Picked at random for colour only.
const LINES = {
  wandering: [
    'Off to see what is over there',
    'Taking the long way round',
    'Looking for the perfect patch of grass',
    'Following a butterfly',
    'Going for a little stroll',
  ],
  jumping: [
    'Boing!',
    'Testing gravity again',
    'Practising for the big jump',
    'Jumping for joy',
    'Trying to touch a cloud',
  ],
  resting: [
    'Napping in a sunny patch',
    'Dreaming of snacks',
    'Five more minutes…',
    'Resting its wobbly bits',
    'Counting clouds with its eyes shut',
  ],
  playing: [
    'Chasing its own shadow',
    'Bouncing just because',
    'Playing tag with nobody',
    'Wiggling to a song only it can hear',
    'Rolling about in the grass',
  ],
  idle: [
    'Watching the clouds go by',
    'Thinking very small thoughts',
    'Smelling the flowers',
    'Wondering what is for dinner',
    'Listening to the grass grow',
  ],
};

// How long a rest or a game lasts, in milliseconds, unless something ends it sooner.
const LENGTH = { resting: [6000, 11000], playing: [2500, 4500] };

// Classes that mean a blob is busy: blob.js's walk and jump, being dragged, and popping
// onto or fading off the stage as it arrives or leaves (blob.js add and remove).
const BUSY = ['walking', 'hop', 'dragging', 'arriving', 'leaving'];

// What a blob is doing, from its classes. A dragged blob has no line: the player is
// holding it. Nor does a blob popping in or fading out, so its animation shows.
function activityOf(classes) {
  const has = (name) => classes.indexOf(name) !== -1;
  if (has('dragging') || has('arriving') || has('leaving')) return null;
  if (has('walking')) return 'wandering';
  if (has('hop')) return 'jumping';
  if (has('resting')) return 'resting';
  if (has('playing')) return 'playing';
  return 'idle';
}

// What a blob standing still does on its turn, from a random number in [0, 1):
// a rest, a game, or nothing this time.
function nextActivity(roll) {
  if (roll < 0.3) return 'resting';
  if (roll < 0.55) return 'playing';
  return null;
}

// A line for an activity, from a random number in [0, 1).
function pickLine(activity, roll) {
  const list = LINES[activity] || LINES.idle;
  return list[Math.min(list.length - 1, Math.floor(roll * list.length))];
}

// Only the Meadow has activities. Login and signup have decorative blobs, not a home.
function isMeadow(stage) {
  return Boolean(stage) && stage.classList.contains('meadow');
}

if (typeof module !== 'undefined') module.exports = { LINES, activityOf, nextActivity, pickLine, isMeadow };
if (typeof window === 'undefined') return;

const stage = document.querySelector('.stage');
if (!isMeadow(stage)) return;
const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const classesOf = (element) => Array.from(element.classList);
const between = (low, high) => low + Math.random() * (high - low);
const anyOf = (list) => list[Math.floor(Math.random() * list.length)];
const blobs = () => Array.from(stage.querySelectorAll('.blob'));

// Rest or play until the time runs out, or until the blob walks, jumps or is picked up.
function begin(element, activity) {
  element.classList.add(activity);
  let timer;
  const watcher = new MutationObserver(() => {
    if (BUSY.some((name) => element.classList.contains(name))) end();
  });
  function end() {
    clearTimeout(timer);
    watcher.disconnect();
    element.classList.remove(activity);
  }
  watcher.observe(element, { attributes: true, attributeFilter: ['class'] });
  timer = setTimeout(end, between(LENGTH[activity][0], LENGTH[activity][1]));
}

// Every couple of seconds one blob standing still gets a turn.
function turn() {
  if (!document.hidden) {
    const free = blobs().filter((element) => activityOf(classesOf(element)) === 'idle');
    if (free.length) {
      const activity = nextActivity(Math.random());
      if (activity) begin(anyOf(free), activity);
    }
  }
  setTimeout(turn, between(1800, 3600));
}

// Now and then one blob says what it is up to, in a bubble that moves with it.
function speak() {
  const old = stage.querySelector('.blob-bubble');
  if (old) old.remove();
  if (!document.hidden) {
    const talkers = blobs().filter((element) => activityOf(classesOf(element)) !== null);
    if (talkers.length) {
      const element = anyOf(talkers);
      const bubble = document.createElement('span');
      bubble.className = 'blob-bubble';
      bubble.setAttribute('aria-hidden', 'true');
      bubble.textContent = pickLine(activityOf(classesOf(element)), Math.random());
      element.appendChild(bubble);
      setTimeout(() => bubble.remove(), 3800);
    }
  }
  setTimeout(speak, between(6000, 10000));
}

// With reduced motion the blobs stand still, so they only talk.
if (!still) setTimeout(turn, between(1500, 3000));
setTimeout(speak, between(3000, 5000));
})();
