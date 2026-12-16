/* Activities at home (game spec section 6) and the line about what a blob is doing
   (section 5), for show only: nothing here is stored or sent, and nothing changes a
   stat or love.

   blob.js already lets blobs wander and jump. This file adds resting and playing in
   between: on its turn a blob standing still may lie down for a nap, bounce about, or
   walk over to a friend and play with it, and walking, a jump or being picked up ends
   that at once. Close friends playing together have golden butterflies round them.
   Now and then one blob shows a bubble with a short line, picked at random, about
   what it is doing. Friendships are read only as tiers, from the cards meadow.js has.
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
  together: [
    'Catching up with {friend}',
    'Telling {friend} a secret',
    'Giggling with {friend}',
    'Sharing a sunbeam with {friend}',
    'Playing tag with {friend}',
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
const LENGTH = { resting: [6000, 11000], playing: [2500, 4500], together: [4500, 7500] };

// Which friends a blob walks over to, and how much more often the closer they are.
// Strangers and acquaintances are not visited. Only the tier names, never a strength.
const VISIT_PULL = { friends: 1, close_friends: 2, best_friends: 3 };
// Golden butterflies round a pair playing together: close friends and best friends only.
const BUTTERFLIES = { close_friends: 2, best_friends: 3 };
const own = (object, key) => Object.prototype.hasOwnProperty.call(object, key);

// Classes that mean a blob is busy: blob.js's walk and jump, being dragged, and popping
// onto or fading off the stage as it arrives or leaves (blob.js add and remove).
const BUSY = ['walking', 'hop', 'dragging', 'arriving', 'leaving'];

// What a blob is doing, from its classes. A dragged blob has no line: the player is
// holding it. Nor does a blob popping in or fading out, so its animation shows. Two
// friends say the together lines only once they are playing side by side.
function activityOf(classes) {
  const has = (name) => classes.indexOf(name) !== -1;
  if (has('dragging') || has('arriving') || has('leaving')) return null;
  if (has('together') && has('playing')) return 'together';
  if (has('walking')) return 'wandering';
  if (has('hop')) return 'jumping';
  if (has('resting')) return 'resting';
  if (has('playing')) return 'playing';
  return 'idle';
}

// What a blob standing still does on its turn, from a random number in [0, 1):
// a rest, a game, a visit to a friend, or nothing this time.
function nextActivity(roll) {
  if (roll < 0.3) return 'resting';
  if (roll < 0.55) return 'playing';
  if (roll < 0.75) return 'visiting';
  return null;
}

// The friend a blob visits, from its card's tiers (friend id to tier) and the ids of
// the blobs free to play, with a random number in [0, 1): { id, tier }, or null when
// none of them is a friend. A best friend is three times as likely as a plain friend.
function friendToVisit(friends, freeIds, roll) {
  const tiers = friends || {};
  const pool = freeIds.filter((id) => own(tiers, id) && own(VISIT_PULL, tiers[id]));
  const total = pool.reduce((sum, id) => sum + VISIT_PULL[tiers[id]], 0);
  let left = roll * total;
  for (const id of pool) {
    left -= VISIT_PULL[tiers[id]];
    if (left < 0) return { id, tier: tiers[id] };
  }
  return pool.length ? { id: pool[pool.length - 1], tier: tiers[pool[pool.length - 1]] } : null;
}

// How many golden butterflies fly round two friends of this tier playing together.
function butterfliesFor(tier) {
  return own(BUTTERFLIES, tier) ? BUTTERFLIES[tier] : 0;
}

// A line for an activity, from a random number in [0, 1).
function pickLine(activity, roll) {
  const list = LINES[activity] || LINES.idle;
  return list[Math.min(list.length - 1, Math.floor(roll * list.length))];
}

// A line with the friend's name in it. Other lines come back as they are.
function fillFriend(line, name) {
  return line.split('{friend}').join(name || 'a friend');
}

// Only the Meadow has activities. Login and signup have decorative blobs, not a home.
function isMeadow(stage) {
  return Boolean(stage) && stage.classList.contains('meadow');
}

if (typeof module !== 'undefined') {
  module.exports = { LINES, activityOf, nextActivity, pickLine, isMeadow, friendToVisit, butterfliesFor, fillFriend };
}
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

// A golden butterfly: two pairs of wings that flap, and a slim body. Drawn facing up.
// Its wings use one shared gradient, added to the page once (as blob.js does its own).
const BUTTERFLY = '<svg viewBox="-12 -12 24 24" aria-hidden="true">'
  + '<g class="wing left"><path d="M-1,-1 C-9,-11 -12,-3 -6,1 C-11,4 -7,10 -1,3 Z" fill="url(#gold-wing)" stroke="#b9770e" stroke-width=".8"/></g>'
  + '<g class="wing right"><path d="M1,-1 C9,-11 12,-3 6,1 C11,4 7,10 1,3 Z" fill="url(#gold-wing)" stroke="#b9770e" stroke-width=".8"/></g>'
  + '<path d="M0,-6 L0,7" stroke="#7a4b0a" stroke-width="1.6" stroke-linecap="round"/>'
  + '<path d="M0,-6 Q-2,-10 -3,-11 M0,-6 Q2,-10 3,-11" fill="none" stroke="#7a4b0a" stroke-width=".7"/></svg>';

// Butterflies circling a pair of friends, on the stage between them, each on its own
// path and pace. Returns something to call leave() on, or null for a tier with none.
function addGoldWing() {
  if (document.getElementById('gold-wing')) return;
  const holder = document.createElement('div');
  holder.innerHTML = '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
    + '<linearGradient id="gold-wing" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff3b0"/>'
    + '<stop offset=".55" stop-color="#ffd54a"/><stop offset="1" stop-color="#e59a17"/></linearGradient></defs></svg>';
  document.body.appendChild(holder.firstChild);
}

function butterflies(one, two, tier) {
  const count = butterfliesFor(tier);
  if (!count) return null;
  addGoldWing();
  const swarm = document.createElement('span');
  swarm.className = 'butterflies' + (tier === 'best_friends' ? ' best' : '');
  swarm.setAttribute('aria-hidden', 'true');
  const middle = (side) => (parseFloat(one.style[side]) + parseFloat(two.style[side])) / 2;
  swarm.style.left = middle('left').toFixed(1) + '%';
  swarm.style.bottom = middle('bottom').toFixed(1) + '%';
  // As big as the pair: blobs further back are drawn smaller (blob.js place).
  const depth = (blob) => parseFloat(blob.style.getPropertyValue
    ? blob.style.getPropertyValue('--depth') : blob.style['--depth']) || 1;
  swarm.style.setProperty('--depth', ((depth(one) + depth(two)) / 2).toFixed(3));
  for (let i = 0; i < count; i += 1) {
    const path = document.createElement('span');
    path.className = 'butterfly';
    path.style.setProperty('--speed', between(3.4, 5.2).toFixed(2) + 's');
    path.style.setProperty('--delay', (-i * 1.3 - Math.random()).toFixed(2) + 's');
    path.style.setProperty('--tilt', between(-25, 25).toFixed(0) + 'deg');
    path.style.setProperty('--reach', between(0.8, 1.15).toFixed(2));
    if (i % 2) path.classList.add('back'); // every other one starts from the other side
    path.innerHTML = '<span class="glide"><span class="flyer">' + BUTTERFLY + '</span></span>';
    swarm.appendChild(path);
  }
  stage.appendChild(swarm);
  return {
    leave() {
      swarm.classList.add('leaving');
      setTimeout(() => swarm.remove(), 700);
    },
  };
}

// A bubble over one blob, gone after a few seconds. Its text is set as text, never markup.
function say(element, text) {
  const old = stage.querySelector('.blob-bubble');
  if (old) old.remove();
  const bubble = document.createElement('span');
  bubble.className = 'blob-bubble';
  bubble.setAttribute('aria-hidden', 'true');
  bubble.textContent = text;
  element.appendChild(bubble);
  setTimeout(() => bubble.remove(), 3800);
}

// A blob walks over to a friend that is free and they play together for a while, with
// golden butterflies if they are close. Being picked up, leaving, a click's hop, or the
// friend walking off ends it for both. Nothing happens if no free blob is a friend.
function visit(element, free) {
  const cards = (window.Meadow && window.Meadow.data && window.Meadow.data.cards) || {};
  const card = cards[element.dataset.blobId];
  if (!card) return;
  const others = free.filter((one) => one !== element && one.dataset.blobId);
  const pick = friendToVisit(card.friends, others.map((one) => one.dataset.blobId), Math.random());
  if (!pick) return;
  const friend = others.find((one) => one.dataset.blobId === pick.id);
  const pair = [element, friend];
  element.dataset.friendName = (cards[pick.id] || {}).name || '';
  friend.dataset.friendName = card.name || '';
  pair.forEach((one) => one.classList.add('together'));
  let walking = true;
  let timer;
  let swarm = null;
  let over = false;
  // While the visitor walks over, its own walk is not an interruption.
  const stops = (one) => ['dragging', 'leaving', 'arriving', 'hop']
    .concat(walking && one === element ? [] : ['walking'])
    .some((name) => one.classList.contains(name)) || !one.isConnected;
  const watcher = new MutationObserver(() => { if (pair.some(stops)) end(); });
  function end() {
    if (over) return;
    over = true;
    clearTimeout(timer);
    watcher.disconnect();
    pair.forEach((one) => {
      one.classList.remove('together', 'playing');
      delete one.dataset.friendName;
    });
    if (swarm) swarm.leave();
  }
  const walkMs = window.BlobGod.walkTo(element, stage, friend);
  pair.forEach((one) => watcher.observe(one, { attributes: true, attributeFilter: ['class'] }));
  timer = setTimeout(() => {
    walking = false;
    if (pair.some(stops)) { end(); return; }
    pair.forEach((one) => one.classList.add('playing'));
    swarm = butterflies(element, friend, pick.tier);
    say(element, fillFriend(pickLine('together', Math.random()), element.dataset.friendName));
    timer = setTimeout(end, between(LENGTH.together[0], LENGTH.together[1]));
  }, walkMs + 100);
}

// Every couple of seconds one blob standing still gets a turn. A blob waiting for a
// friend to walk over is not free, though it stands still.
function turn() {
  if (!document.hidden) {
    const free = blobs().filter((element) => activityOf(classesOf(element)) === 'idle'
      && !element.classList.contains('together'));
    if (free.length) {
      const activity = nextActivity(Math.random());
      if (activity === 'visiting') visit(anyOf(free), free);
      else if (activity) begin(anyOf(free), activity);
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
      const line = pickLine(activityOf(classesOf(element)), Math.random());
      say(element, fillFriend(line, element.dataset.friendName));
    }
  }
  setTimeout(speak, between(6000, 10000));
}

// With reduced motion the blobs stand still, so they only talk.
if (!still) setTimeout(turn, between(1500, 3000));
setTimeout(speak, between(3000, 5000));
})();
