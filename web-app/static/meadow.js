/* The Meadow's blobs: a click gives love, a right-click (or a held press) opens the
   blob's stats card. Loaded on the home page before blob.js runs roam(), which calls
   window.stageOptions.

   Giving love follows the design canvas: the blob hops, "♥ +5" floats up and three
   hearts spread out. The page then adds a give_love action and asks the server every
   second whether the engine has handled it. When a tap cannot work, one short note
   floats over the blob saying why, in the words of the love bar (see `note`).

   The engine keeps changing the world while the page is open, so every few seconds
   the page asks /meadow/state for the numbers as they are now and updates the corners
   and any open card in place. When a blob is born, dies, leaves or comes home, the stage
   has to be drawn again, so the page reloads once no pop-up is open. */
(function () {
'use strict';

const data = JSON.parse(document.getElementById('meadow-data').textContent);
const loveChip = document.querySelector('[data-love-chip]');
const POLL_MS = 1000;
const GIVE_UP_AFTER = 30; // fast polls; the engine wakes every few seconds
const SLOW_POLLS = 60;    // then one poll a refresh, for a slow engine, before giving up

// `pool` is only ever the engine's number. While taps are on their way, the page
// counts the pool itself: each tap takes its love off at once, and the number only
// goes down, never above the engine's. A rejected tap gives nothing back right away,
// because the engine refuses a tap most often when the pool is short. It also refuses
// one for a blob that has died or left home, and then the pool shows too little until
// every tap is done or rejected. At that point the pool shown is the engine's number
// again, which the server rounds down, so it never shows love that cannot be spent.
//
// Sometimes the page cannot know what became of a tap: the server never answered the
// tap itself, though it may have taken it, or the engine still had not handled it
// after about five minutes of asking, so the page gave up on it. The
// number then keeps going only down until a read of the engine's pool comes in that
// was asked for at least a refresh later, so the engine has had time to handle that
// tap. While the connection is down no such read comes, so the number stays down.
let pool = data.love_pool;
let poolAt = Date.now(); // when pool was last read, for the refill estimate
let inFlight = 0;        // love tapped but not yet done or rejected by the engine
let shown = pool;
let unsureSince = 0;     // when a tap's fate was last lost; 0 once a later read settles it
const REFRESH_MS = 5000;

function shownPool() {
  const holding = inFlight > 0 || unsureSince > 0;
  shown = holding ? Math.max(0, Math.min(shown, pool)) : pool;
  return shown;
}

// A tap whose fate is unknown: hold the number down, then read the pool again.
function lostTrack() {
  unsureSince = Date.now();
  setTimeout(refresh, REFRESH_MS + 50);
}

function showPool() {
  if (!loveChip) return;
  const cap = data.love_cap;
  shownPool();
  loveChip.querySelector('[data-love-text]').textContent = shown + ' / ' + cap;
  loveChip.querySelector('[data-love-fill]').style.width = (cap ? Math.min(100, Math.round(100 * shown / cap)) : 0) + '%';
  loveChip.setAttribute('aria-label', 'Love pool: ' + shown + ' of ' + cap + '. Show how fast it fills');
}

// Text that floats up from a blob and fades. Kind "love" also spreads three hearts.
// A note lasts as long as its animation (2.2s, 2.5s with reduced motion), and a new note replaces the old one, so
// tapping again never stacks notes on top of each other.
function float(element, text, kind) {
  if (kind === 'note') {
    const old = element.querySelector('.love-puff.note');
    if (old) old.remove();
  }
  const puff = document.createElement('span');
  puff.className = 'love-puff ' + kind;
  puff.textContent = text;
  element.appendChild(puff);
  setTimeout(() => puff.remove(), kind === 'note' ? 2600 : 1200);
  if (kind === 'love') {
    const sparks = document.createElement('span');
    sparks.className = 'love-sparks';
    sparks.textContent = '♥ ♥ ♥';
    element.appendChild(sparks);
    setTimeout(() => sparks.remove(), 1200);
  }
}

// Why a tap did not work, said the same way wherever it comes from.
function soon(seconds) {
  if (seconds < 60) return 'under a minute';
  const minutes = Math.ceil(seconds / 60);
  if (minutes < 60) return minutes + ' min';
  return Math.floor(minutes / 60) + ' h ' + (minutes % 60 ? (minutes % 60) + ' min' : '');
}
function outOfLove() {
  if (loveChip) {
    loveChip.classList.remove('nudge');
    void loveChip.offsetWidth; // restart the animation on a second tap
    loveChip.classList.add('nudge');
  }
  const perMinute = Number((data.refill || {}).per_minute) || 0;
  if (perMinute <= 0) return 'Out of love for now';
  const wait = (60 * (data.per_tap - shownPool())) / perMinute;
  return 'Out of love · more in ' + soon(wait).trim();
}
const NOT_HERE = 'Not here any more';
// The engine's reasons (evolution-engine/engine/love.py and actions.py), in the
// love bar's words. Any other reason is shown as the engine wrote it.
const REASONS = {
  'There is not enough love in the pool.': outOfLove,
  'That blob is away. Love can only be given at home.': () => 'Away from home',
  'That blob has died.': () => NOT_HERE,
  'That blob could not be found.': () => NOT_HERE,
};
function note(element, text) {
  float(element, text, 'note');
}

async function follow(actionId, blob, element) {
  let settled = false;
  try {
    settled = await waitFor(actionId, blob, element);
  } finally {
    // Done, rejected or given up on: this love is no longer on its way. A rejected
    // tap needs nothing else, because its love was never taken from `pool`.
    if (!settled) lostTrack();
    inFlight -= data.per_tap;
    showPool();
  }
}

async function waitFor(actionId, blob, element) {
  for (let i = 0; i < GIVE_UP_AFTER + SLOW_POLLS; i += 1) {
    await new Promise((done) => setTimeout(done, i < GIVE_UP_AFTER ? POLL_MS : REFRESH_MS));
    let answer;
    try {
      const response = await fetch('/actions/' + actionId, { headers: { Accept: 'application/json' } });
      if (!response.ok) break;
      answer = await response.json();
    } catch (error) {
      continue; // a dropped request is tried again on the next poll
    }
    if (answer.status === 'done') {
      if (answer.love_pool !== undefined) { pool = answer.love_pool; poolAt = Date.now(); data.love_cap = answer.love_cap; }
      const card = data.cards[blob.id];
      if (card && answer.love_level) {
        card.love = answer.love;
        card.love_level = answer.love_level;
        window.BlobCard.update(card);
      }
      return true;
    }
    if (answer.status === 'rejected') {
      const reason = REASONS[answer.reason];
      note(element, reason ? reason() : answer.reason || 'That did not work. Try again');
      return true;
    }
  }
  return false; // given up on: the engine may still handle it
}

async function giveLove(blob, element) {
  const card = data.cards[blob.id];
  // Love fades all the time, so a full blob holds 99.97, which its card shows as 100.
  if (card && card.love_max && Math.round(card.love) >= card.love_max) {
    note(element, 'Already full of love');
    return;
  }
  if (shownPool() < data.per_tap) {
    note(element, outOfLove());
    return;
  }
  inFlight += data.per_tap;
  shown -= data.per_tap;
  showPool();
  float(element, '♥ +' + data.per_tap, 'love');
  let response;
  try {
    response = await fetch('/blobs/' + blob.id + '/love', { method: 'POST', headers: { Accept: 'application/json' } });
  } catch (error) {
    response = null;
  }
  // The blob is gone, so the server took nothing: the love goes straight back.
  if (response && !response.redirected && response.status === 404) {
    inFlight -= data.per_tap;
    showPool();
    note(element, NOT_HERE); // a blob that died or left since the page was drawn
    refresh();
    return;
  }
  // Any other error from the server: it may or may not have taken the tap.
  if (response && !response.redirected && !response.ok) {
    lostTrack();
    inFlight -= data.per_tap;
    showPool();
    note(element, 'Something went wrong. Try again');
    return;
  }
  // A login that ran out sends the tap to the login page, which takes nothing.
  if (response && response.redirected) {
    inFlight -= data.per_tap;
    showPool();
    note(element, 'Log in again to give love');
    return;
  }
  let actionId;
  try {
    actionId = response && (await response.json()).action_id;
  } catch (error) {
    actionId = undefined;
  }
  if (actionId) {
    follow(actionId, blob, element);
    return;
  }
  lostTrack(); // the server may have taken the tap even though no answer came back
  inFlight -= data.per_tap;
  showPool();
  note(element, 'No connection. Try again');
}

function openCard(blob) {
  window.BlobCard.open(blob.id, data.cards);
}

// The list behind the "4 / 8 blobs" chip: every living blob, at home or away,
// oldest first. Clicking one closes the list and opens that blob's card.
const LEVELS = { stranger: 'Stranger', liked: 'Liked', cared_for: 'Cared for', loved: 'Loved', beloved: 'Beloved' };
function words(value) {
  const text = String(value || '').replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
function fillRoster() {
  const list = document.querySelector('[data-roster]');
  if (!list) return;
  const dialog = list.closest('dialog');
  list.replaceChildren();
  Object.entries(data.cards).forEach(([id, card]) => {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'roster-row';
    const picture = document.createElement('span');
    picture.className = 'roster-picture';
    picture.innerHTML = window.BlobGod.svg(card.genes, 95); // drawn from numbers only
    const who = document.createElement('span');
    who.className = 'roster-who';
    const name = document.createElement('span');
    name.className = 'roster-name';
    name.textContent = card.name || 'A blob';
    const sub = document.createElement('span');
    sub.className = 'roster-sub';
    sub.textContent = [words(card.life_stage), card.location === 'home' ? 'At home' : 'Away'].filter(Boolean).join(' · ');
    who.append(name, sub);
    const love = document.createElement('span');
    love.className = 'roster-love';
    love.textContent = '♥ ' + (LEVELS[card.love_level] || 'Stranger');
    button.append(picture, who, love);
    button.setAttribute('aria-label', 'Open ' + (card.name || 'this blob') + "'s card");
    button.addEventListener('click', () => {
      dialog.close();
      window.BlobCard.open(id, data.cards);
    });
    item.appendChild(button);
    list.appendChild(item);
  });
}
// The pop-up behind the love bar: how much love there is, how fast it comes,
// and how long until the pool is full again.
function duration(seconds) {
  if (seconds < 60) return 'under a minute';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return minutes + (minutes === 1 ? ' minute' : ' minutes');
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return hours + (hours === 1 ? ' hour' : ' hours') + (rest ? ' ' + rest + ' min' : '');
}
function fillLoveInfo() {
  const refill = data.refill || {};
  const perMinute = Number(refill.per_minute) || 0;
  const perSecond = perMinute / 60;
  const elapsed = (Date.now() - poolAt) / 1000;
  const now = Math.min(data.love_cap, Math.floor(shownPool() + perSecond * elapsed));
  document.querySelector('[data-love-now]').textContent = now + ' of ' + data.love_cap;
  const rate = perMinute >= 1 ? perMinute.toFixed(perMinute % 1 ? 1 : 0) + ' love a minute'
    : perMinute > 0 ? '1 love every ' + duration(1 / perSecond) : 'Not filling';
  document.querySelector('[data-love-rate]').textContent = rate;
  const missing = data.love_cap - (shownPool() + perSecond * elapsed);
  document.querySelector('[data-love-full]').textContent = missing <= 0 ? 'It is full now'
    : perSecond > 0 ? 'about ' + duration(missing / perSecond) : 'Not on its own';
}
const loveOpener = document.querySelector('[data-open="love-info"]');
if (loveOpener) loveOpener.addEventListener('click', fillLoveInfo);

const rosterOpener = document.querySelector('[data-open="blob-list"]');
if (rosterOpener) rosterOpener.addEventListener('click', fillRoster);

// The Family button opens the tree. Clicking a living blob there opens its card on top.
const treeOpener = document.querySelector('[data-family-tree]');
if (treeOpener && window.FamilyTree) {
  treeOpener.addEventListener('click', () => window.FamilyTree.open({ onPick: (id) => window.BlobCard.open(id, data.cards) }));
}

// The deity chip opens the Deity powers pop-up.
const deityOpener = document.querySelector('[data-deity-chip]');
if (deityOpener && window.Deity) deityOpener.addEventListener('click', () => window.Deity.open());

// The News button opens what happened since the player last looked.
const newsOpener = document.querySelector('[data-news]');
if (newsOpener && window.News) newsOpener.addEventListener('click', () => window.News.open());


function sameList(a, b) {
  return a.length === b.length && [...a].sort().join() === [...b].sort().join();
}

function showCorners(world) {
  const room = document.querySelector('[data-room-chip]');
  if (room) {
    room.textContent = world.living + ' / ' + world.capacity + ' blobs';
    room.setAttribute('aria-label', 'Meadow room: ' + world.living + ' of ' + world.capacity + '. Show all your blobs');
  }
  const deity = document.querySelector('[data-deity-chip]');
  if (deity) {
    deity.querySelector('[data-deity-text]').textContent = world.deity_points;
    deity.setAttribute('aria-label', world.deity_points + ' deity points. Spend them');
  }
}

let reloadWanted = false;
function reloadWhenFree() {
  if (document.querySelector('dialog[open]')) { reloadWanted = true; return; }
  window.location.reload();
}

async function refresh() {
  if (document.hidden) return; // no polling from a tab nobody is looking at
  let state;
  const askedAt = Date.now();
  try {
    const response = await fetch('/meadow/state', { headers: { Accept: 'application/json' } });
    if (!response.ok) return;
    state = await response.json();
  } catch (error) {
    return; // tried again on the next round
  }
  // An answer that left the server before a newer pool came in (from a handled tap)
  // would put love that is already spent back on the bar, so its pool is skipped.
  if (askedAt >= poolAt) {
    pool = state.world.love_pool;
    poolAt = Date.now();
  }
  // A read asked for a refresh after a tap's fate was lost shows that tap's effect.
  if (unsureSince && askedAt >= unsureSince + REFRESH_MS) unsureSince = 0;
  data.love_cap = state.world.love_cap;
  data.refill = state.refill;
  showPool();
  showCorners(state.world);
  if (window.News && state.news_new !== undefined) window.News.showCount(state.news_new);
  // Keep each card object, so a card that is open stays the one being updated.
  Object.entries(state.cards).forEach(([id, fresh]) => {
    const card = data.cards[id];
    if (!card) return;
    Object.assign(card, fresh);
    window.BlobCard.update(card);
  });
  if (!sameList(Object.keys(state.cards), Object.keys(data.cards)) || !sameList(state.home, data.home)) reloadWhenFree();
}

setInterval(refresh, REFRESH_MS);
document.addEventListener('visibilitychange', refresh);
// A reload that waited for a pop-up happens once the pop-up closes.
document.addEventListener('close', () => { if (reloadWanted) reloadWhenFree(); }, true);

window.stageOptions = { onTap: giveLove, onMenu: openCard };
})();
