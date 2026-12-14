/* The Meadow's blobs: a click gives love, a right-click (or a held press) opens the
   blob's stats card. Loaded on the home page before blob.js runs roam(), which calls
   window.stageOptions.

   Giving love follows the design canvas: the blob hops, "♥ +5" floats up and three
   hearts spread out. The page then adds a give_love action and asks the server every
   second whether the engine has handled it. A rejection shows the engine's reason over
   the blob.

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
// number then keeps going only down until a fresh read of the engine's pool comes in
// a refresh later, so the engine has had time to handle that tap.
let pool = data.love_pool;
let poolAt = Date.now(); // when pool was last read, for the refill estimate
let inFlight = 0;        // love tapped but not yet done or rejected by the engine
let shown = pool;
let unsureUntil = 0;     // until then, a tap of unknown fate keeps the number from rising
const REFRESH_MS = 5000;

function shownPool() {
  const holding = inFlight > 0 || Date.now() < unsureUntil;
  shown = holding ? Math.max(0, Math.min(shown, pool)) : pool;
  return shown;
}

// A tap whose fate is unknown: hold the number down, then read the pool again.
function lostTrack() {
  unsureUntil = Date.now() + REFRESH_MS;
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
function float(element, text, kind) {
  const puff = document.createElement('span');
  puff.className = 'love-puff ' + kind;
  puff.textContent = text;
  element.appendChild(puff);
  setTimeout(() => puff.remove(), 1200);
  if (kind === 'love') {
    const sparks = document.createElement('span');
    sparks.className = 'love-sparks';
    sparks.textContent = '♥ ♥ ♥';
    element.appendChild(sparks);
    setTimeout(() => sparks.remove(), 1200);
  }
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
      float(element, answer.reason || 'The love did not reach it', 'note');
      return true;
    }
  }
  return false; // given up on: the engine may still handle it
}

async function giveLove(blob, element) {
  if (shownPool() < data.per_tap) {
    float(element, 'No love left', 'note');
    return;
  }
  inFlight += data.per_tap;
  shown -= data.per_tap;
  showPool();
  float(element, '♥ +' + data.per_tap, 'love');
  try {
    const response = await fetch('/blobs/' + blob.id + '/love', { method: 'POST', headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('refused');
    const { action_id: actionId } = await response.json();
    follow(actionId, blob, element);
  } catch (error) {
    lostTrack(); // the server may have taken the tap even though no answer came back
    inFlight -= data.per_tap;
    showPool();
    float(element, 'Could not reach the Meadow', 'note');
  }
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
  try {
    const response = await fetch('/meadow/state', { headers: { Accept: 'application/json' } });
    if (!response.ok) return;
    state = await response.json();
  } catch (error) {
    return; // tried again on the next round
  }
  pool = state.world.love_pool;
  poolAt = Date.now();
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
