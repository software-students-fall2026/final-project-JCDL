/* The Meadow's blobs: a click gives love, a right-click (or a held press) opens the
   blob's stats card. Loaded on the home page before blob.js runs roam(), which calls
   window.stageOptions.

   Giving love follows the design canvas: the blob hops, "♥ +5" floats up and three
   hearts spread out. The page then adds a give_love action and asks the server every
   second whether the engine has handled it. When a tap cannot work, one short note
   floats over the blob saying why, in the words of the love bar (see `note`).

   The engine keeps changing the world while the page is open, so every few seconds
   the page asks /meadow/state for the numbers as they are now and updates the corners
   and any open card in place. When a blob is born, dies, leaves or comes home, only that
   blob pops onto the stage or fades off it (syncStage), and the page never reloads, so
   the other blobs keep walking where they are.

   Other scripts reach the page's data through window.Meadow:
     Meadow.data            the page's data: cards, shop prices, the love pool's numbers
     Meadow.refresh()       reads the numbers again now, after an action is done
     Meadow.give(id, element)  gives love to a blob at home, as a click on it does */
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
const TRIP_WORDS = { waiting: 'Waiting at a checkpoint', exploring: 'Exploring', coming_home: 'Coming home' };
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
    sub.textContent = [words(card.life_stage), card.location === 'home' ? 'At home' : TRIP_WORDS[(card.trip || {}).state] || 'Away'].filter(Boolean).join(' · ');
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
// The love levels a blob can earn, and the love each one starts at.
function fillLoveLevels() {
  const list = document.querySelector('[data-love-levels]');
  if (!list) return;
  list.replaceChildren();
  (data.levels || []).forEach((one) => {
    const item = document.createElement('li');
    const name = document.createElement('strong');
    name.textContent = LEVELS[one.level] || words(one.level);
    const from = document.createElement('span');
    from.textContent = 'from ' + one.starts + ' love';
    item.append(name, from);
    list.appendChild(item);
  });
  const last = document.createElement('li');
  const name = document.createElement('strong');
  name.textContent = 'Beloved';
  const how = document.createElement('span');
  how.textContent = 'with deity points, on a Loved blob';
  last.append(name, how);
  list.appendChild(last);
}

// The two purchases that live in these pop-ups: a bigger love pool behind the love
// bar, and a bigger Meadow behind the blob count. The engine decides; its words show
// under the button.
const BUY_LABELS = {
  raise_love_cap: (item) => 'Bigger love pool (+' + item.adds + ')',
  expand_meadow: (item) => 'Expand the Meadow (+' + item.adds + ')',
};
function showShop() {
  Object.keys(BUY_LABELS).forEach((key) => {
    const button = document.querySelector('[data-buy="' + key + '"]');
    const item = (data.shop || {})[key];
    if (!button || !item) return;
    button.textContent = BUY_LABELS[key](item) + ' · ' + item.price + (item.price === 1 ? ' deity point' : ' deity points');
  });
}
// The pop-ups come after this script in the page, so the click is caught on the page.
let buying = false;
document.addEventListener('click', async (event) => {
  const button = event.target && event.target.closest ? event.target.closest('[data-buy]') : null;
  if (!button || buying || !window.Deity) return;
  const key = button.dataset.buy;
  const word = document.querySelector('[data-buy-word="' + key + '"]');
  buying = true;
  button.disabled = true;
  await window.Deity.buy(key, {}, (text, kind) => {
    if (!word) return;
    word.textContent = text;
    word.dataset.kind = kind;
  });
  button.disabled = false;
  buying = false;
});
document.addEventListener('DOMContentLoaded', showShop);

const loveOpener = document.querySelector('[data-open="love-info"]');
if (loveOpener) loveOpener.addEventListener('click', () => { fillLoveInfo(); fillLoveLevels(); });

const rosterOpener = document.querySelector('[data-open="blob-list"]');
if (rosterOpener) rosterOpener.addEventListener('click', fillRoster);

// The Family button opens the tree. Clicking a living blob there opens its card on top.
const treeOpener = document.querySelector('[data-family-tree]');
if (treeOpener && window.FamilyTree) {
  treeOpener.addEventListener('click', () => window.FamilyTree.open({ onPick: (id) => window.BlobCard.open(id, data.cards) }));
}

// The deity chip says how to earn and spend points. Achievements and Matchmake have
// their own buttons, and the Map button opens the expedition map.
function opens(query, owner, method) {
  const button = document.querySelector(query);
  if (button && window[owner]) button.addEventListener('click', () => window[owner][method]());
}
opens('[data-deity-chip]', 'Deity', 'open');
opens('[data-achievements]', 'Deity', 'achievements');
opens('[data-matchmake]', 'Deity', 'matchmake');
opens('[data-map]', 'ExpeditionMap', 'open');

// The pills on the Map button: how many blobs wait, explore and walk home.
function showMapPills() {
  const box = document.querySelector('[data-map-pills]');
  const button = document.querySelector('[data-map]');
  if (!box || !window.ExpeditionMap) return;
  const found = window.ExpeditionMap.counts(data.cards);
  const pills = [['waiting', 'Waiting'], ['exploring', 'Exploring'], ['coming_home', 'Coming home']]
    .filter(([key]) => found[key] > 0);
  box.replaceChildren();
  pills.forEach(([key, label]) => {
    const pill = document.createElement('span');
    pill.className = 'map-pill ' + key;
    pill.textContent = label + ': ' + found[key];
    box.appendChild(pill);
  });
  const said = pills.map(([key, label]) => label.toLowerCase() + ' ' + found[key]).join(', ');
  if (button) button.setAttribute('aria-label', said ? 'Map. ' + said : 'Map');
}
showMapPills();

// A blob that died on its trip is told once, on a card of its own. Its name is set as text.
function showLost(lost) {
  const dialog = document.createElement('dialog');
  dialog.className = 'popup lost-card';
  dialog.setAttribute('aria-labelledby', 'lost-card-title');
  const title = document.createElement('h2');
  title.id = 'lost-card-title';
  title.textContent = lost.map((card) => card.name || 'A blob').join(' and ') + ' did not come back';
  const where = document.createElement('p');
  where.className = 'card-line';
  where.textContent = lost.length === 1
    ? 'It died while it was away in the ' + ((lost[0].trip || {}).biome_name || 'wilds') + '.'
    : 'They died while they were away.';
  const kept = document.createElement('p');
  kept.className = 'card-line';
  kept.textContent = lost.length === 1 ? 'Its place in the Blob Tree is kept.' : 'Their places in the Blob Tree are kept.';
  const close = document.createElement('button');
  close.type = 'button';
  close.className = 'btn primary';
  close.textContent = 'Back to the Meadow';
  close.addEventListener('click', () => dialog.close());
  const row = document.createElement('div');
  row.className = 'btn-row';
  row.appendChild(close);
  if (treeOpener && window.FamilyTree) {
    const tree = document.createElement('button');
    tree.type = 'button';
    tree.className = 'btn';
    tree.textContent = 'See the Blob Tree';
    tree.addEventListener('click', () => { dialog.close(); treeOpener.click(); });
    row.appendChild(tree);
  }
  dialog.append(title, where, kept, row);
  document.body.appendChild(dialog);
  dialog.showModal();
}

// Naming a child: "A blob is born!" for one that still has its automatic name, and the
// same pop-up to rename one. The engine has the last word: only a child can be named.
const LONGEST_NAME = 14; // as the engine checks it (engine/naming.py)
const ASKED_KEY = 'blob-god-name-asked';

function askedAlready() {
  try { return JSON.parse(window.localStorage.getItem(ASKED_KEY)) || []; } catch (error) { return []; }
}
function rememberAsked(id) {
  try { window.localStorage.setItem(ASKED_KEY, JSON.stringify([...askedAlready().filter((one) => one !== id), id].slice(-200))); } catch (error) { /* asked again next visit */ }
}

function nameBlob(id) {
  const card = data.cards[id];
  if (!card || card.life_stage !== 'child') return false;
  rememberAsked(id);
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const dialog = make('dialog', 'popup name-card');
  dialog.setAttribute('aria-labelledby', 'name-card-title');
  const top = make('div', 'card-top');
  const picture = make('div', 'card-picture');
  picture.innerHTML = window.BlobGod.svg(card.genes, 90); // drawn from numbers only
  const who = make('div', 'card-who');
  const title = make('h2', '', card.named ? 'Rename ' + card.name : 'A blob is born!');
  title.id = 'name-card-title';
  const parents = card.parents || [];
  who.append(title, make('div', 'card-line', parents.length ? 'A child of ' + parents.join(' and ') + '.' : 'A new child in the Meadow.'));
  top.append(picture, who);
  const label = make('label', 'name-field');
  const input = make('input');
  input.type = 'text';
  input.maxLength = LONGEST_NAME;
  input.value = card.name || '';
  input.autocomplete = 'off';
  label.append(make('span', '', 'Give it a name'), input);
  const word = make('p', 'deity-word');
  word.setAttribute('role', 'status');
  const keep = make('button', 'btn primary', 'Keep this name');
  keep.type = 'button';
  const later = make('button', 'btn', 'Later');
  later.type = 'button';
  later.addEventListener('click', () => dialog.close());
  const save = async () => {
    const name = input.value.trim().replace(/\s+/g, ' ');
    if (!name) { word.textContent = 'A name needs at least one letter.'; word.dataset.kind = 'no'; input.focus(); return; }
    keep.disabled = true;
    const answer = await window.Actions.run('/blobs/' + id + '/name', { name }, (text, kind) => {
      word.textContent = text;
      word.dataset.kind = kind;
    });
    keep.disabled = false;
    if (!answer || answer.status !== 'done') return;
    card.name = name;
    card.named = true;
    skipReadsOnTheirWay();
    window.BlobCard.update(card);
    // The name under the blob on the stage changes in place, without reloading the page.
    const stage = document.querySelector('.stage');
    const onStage = stage && stage.querySelector('.blob[data-blob-id="' + id + '"]:not(.leaving)');
    if (onStage && window.BlobGod.rename) window.BlobGod.rename(onStage, name);
    dialog.close();
  };
  keep.addEventListener('click', save);
  input.addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); save(); } });
  const row = make('div', 'btn-row');
  row.append(keep, later);
  dialog.append(top, label, make('p', 'card-line muted-ink', 'You can change it until it grows up.'), row, word);
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener('close', () => { dialog.remove(); askAboutNewborns(); });
  document.body.appendChild(dialog);
  dialog.showModal();
  input.select();
  return true;
}

// A child that still has its automatic name is offered a name once, one child at a time.
function askAboutNewborns() {
  // Not over another pop-up, and not while the player is carrying a blob.
  if (document.querySelector('dialog[open]') || document.querySelector('.blob.dragging')) return;
  const asked = askedAlready();
  const next = Object.keys(data.cards).find((id) => data.cards[id].life_stage === 'child' && !data.cards[id].named && !asked.includes(id));
  if (next) nameBlob(next);
}

// The News button opens what happened since the player last looked.
const newsOpener = document.querySelector('[data-news]');
if (newsOpener && window.News) newsOpener.addEventListener('click', () => window.News.open());


function sameList(a, b) {
  return a.length === b.length && [...a].sort().join() === [...b].sort().join();
}

function showCorners(world) {
  const room = document.querySelector('[data-room-chip]');
  if (room) {
    // Only the count's own span, so the chip keeps its blob icon.
    (room.querySelector('[data-room-text]') || room).textContent = world.living + ' / ' + world.capacity + ' blobs';
    room.setAttribute('aria-label', 'Meadow room: ' + world.living + ' of ' + world.capacity + '. Show all your blobs');
  }
  const deity = document.querySelector('[data-deity-chip]');
  if (deity) {
    deity.querySelector('[data-deity-text]').textContent = world.deity_points;
    deity.setAttribute('aria-label', world.deity_points + ' deity points. See how to earn and spend them');
  }
  const line = document.querySelector('[data-roster-line]');
  if (line) line.textContent = world.living + ' of ' + world.capacity + ' places in the Meadow are taken. Click a blob to open its card.';
}

// The note under the stage: the click hint while any blob is home, or that all are away.
// Both lines come from home.html (data-hint, data-away), so the wording lives in one place.
function showStageNote(anyHome) {
  const line = document.querySelector('.meadow-note');
  if (!line) return;
  const text = anyHome ? line.dataset.hint : line.dataset.away;
  if (text) line.textContent = text;
  line.classList.toggle('hint', anyHome);
}

// A blob born, dead, gone on a trip or come home changes the stage. Only those blobs
// come or go, so the rest keep walking where they are. Returns whether anything changed.
function syncStage(state) {
  // New blobs (born since the page was drawn) get a card; blobs no longer alive lose theirs.
  Object.entries(state.cards).forEach(([id, fresh]) => { if (!data.cards[id]) data.cards[id] = fresh; });
  Object.keys(data.cards).forEach((id) => { if (!(id in state.cards)) delete data.cards[id]; });
  const home = state.home || [];
  const before = data.home || [];
  const stage = document.querySelector('.stage');
  const changed = !sameList(home, before);
  if (stage && window.BlobGod && window.BlobGod.add) {
    before.filter((id) => home.indexOf(id) === -1).forEach((id) => {
      // A blob already fading out is not the one to remove again.
      const element = stage.querySelector('.blob[data-blob-id="' + id + '"]:not(.leaving)');
      if (element) window.BlobGod.remove(element);
    });
    home.filter((id) => before.indexOf(id) === -1).forEach((id) => {
      const card = data.cards[id] || {};
      window.BlobGod.add(stage, { id, name: card.name, genes: card.genes, life_stage: card.life_stage });
    });
    // A blob that grew up since it was drawn is drawn again for its new stage, in place.
    home.filter((id) => before.indexOf(id) !== -1).forEach((id) => {
      const element = stage.querySelector('.blob[data-blob-id="' + id + '"]:not(.leaving)');
      const card = data.cards[id];
      if (element && card && card.life_stage && window.BlobGod.restage) window.BlobGod.restage(element, card.life_stage);
    });
  }
  data.home = home.slice();
  if (changed) showStageNote(home.length > 0);
  return changed;
}

// Reads of /meadow/state can overlap (the timer, a tab coming back, an action done), and
// their answers can come back out of order. Each read gets a number, and the blobs and
// cards only follow an answer newer than the last one they followed. Otherwise a late,
// older answer would bring back a blob that has just died or left.
let asked = 0;
let followed = 0;
let ended = false; // the world is gone and the page is being drawn again
// After the player changes something (a name), reads already on their way are older than
// that change, so the blobs and cards skip them and wait for the next one.
function skipReadsOnTheirWay() { followed = asked + 1; }

async function refresh() {
  if (document.hidden) return; // no polling from a tab nobody is looking at
  let state;
  const askedAt = Date.now();
  asked += 1;
  const number = asked;
  try {
    const response = await fetch('/meadow/state', { headers: { Accept: 'application/json' } });
    // No world any more: its last blob died. The page drawn again says so and offers
    // to start again. Once only, however many reads were on their way.
    if (response.status === 404 && !response.redirected) {
      if (!ended) { ended = true; window.location.reload(); }
      return;
    }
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
  if (state.shop) { data.shop = state.shop; showShop(); }
  if (number < followed) return; // an older answer than the blobs already show
  followed = number;
  showCorners(state.world);
  if (window.News && state.news_new !== undefined) window.News.showCount(state.news_new);
  // Keep each card object, so a card that is open stays the one being updated.
  Object.entries(state.cards).forEach(([id, fresh]) => {
    const card = data.cards[id];
    if (!card) return;
    Object.assign(card, fresh);
    window.BlobCard.update(card);
  });
  // A blob that was away and is no longer among the living died out there.
  const lost = Object.entries(data.cards)
    .filter(([id, card]) => !(id in state.cards) && card.trip && !card.told)
    .map(([, card]) => card);
  const before = Object.keys(data.cards);
  const moved = syncStage(state);
  showMapPills();
  if (window.ExpeditionMap) window.ExpeditionMap.update();
  const roster = document.querySelector('[data-roster]');
  const rosterOpen = roster && roster.closest('dialog') && roster.closest('dialog').open;
  if (rosterOpen && (moved || !sameList(before, Object.keys(state.cards)))) fillRoster();
  if (lost.length) {
    lost.forEach((card) => { card.told = true; });
    showLost(lost);
  }
  // A child born since the page was drawn is offered a name as it arrives, once no
  // other pop-up is open, as one already there was when the page loaded.
  askAboutNewborns();
}

setInterval(refresh, REFRESH_MS);
document.addEventListener('visibilitychange', refresh);

window.stageOptions = { onTap: giveLove, onMenu: openCard, drag: true };
window.Meadow = { data, refresh, nameBlob, give: (id, element) => giveLove({ id }, element) };
document.addEventListener('DOMContentLoaded', askAboutNewborns);
})();
