/* The Meadow's blobs: a click gives love, a right-click (or a held press) opens the
   blob's stats card. Loaded on the home page before blob.js runs roam(), which calls
   window.stageOptions.

   Giving love follows the design canvas: the blob hops, "♥ +5" floats up and three
   hearts spread out. The page then adds a give_love action and asks the server every
   second whether the engine has handled it. A rejection takes the love back and shows
   the engine's reason over the blob. */
(function () {
'use strict';

const data = JSON.parse(document.getElementById('meadow-data').textContent);
const loveChip = document.querySelector('[data-love-chip]');
const POLL_MS = 1000;
const GIVE_UP_AFTER = 30; // polls; the engine wakes every few seconds

let pool = data.love_pool;

function showPool() {
  if (!loveChip) return;
  const cap = data.love_cap;
  loveChip.querySelector('[data-love-text]').textContent = pool + ' / ' + cap;
  loveChip.querySelector('[data-love-fill]').style.width = (cap ? Math.min(100, Math.round(100 * pool / cap)) : 0) + '%';
  loveChip.setAttribute('aria-label', 'Love pool: ' + pool + ' of ' + cap + '. Show how fast it fills');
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
  for (let i = 0; i < GIVE_UP_AFTER; i += 1) {
    await new Promise((done) => setTimeout(done, POLL_MS));
    let answer;
    try {
      const response = await fetch('/actions/' + actionId, { headers: { Accept: 'application/json' } });
      if (!response.ok) break;
      answer = await response.json();
    } catch (error) {
      continue; // a dropped request is tried again on the next poll
    }
    if (answer.status === 'done') {
      if (answer.love_pool !== undefined) { pool = answer.love_pool; data.love_cap = answer.love_cap; showPool(); }
      const card = data.cards[blob.id];
      if (card && answer.love_level) {
        card.love = answer.love;
        card.love_level = answer.love_level;
        window.BlobCard.update(card);
      }
      return;
    }
    if (answer.status === 'rejected') {
      pool += data.per_tap;
      showPool();
      float(element, answer.reason || 'The love did not reach it', 'note');
      return;
    }
  }
}

async function giveLove(blob, element) {
  if (pool < data.per_tap) {
    float(element, 'No love left', 'note');
    return;
  }
  pool -= data.per_tap;
  showPool();
  float(element, '♥ +' + data.per_tap, 'love');
  try {
    const response = await fetch('/blobs/' + blob.id + '/love', { method: 'POST', headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('refused');
    const { action_id: actionId } = await response.json();
    follow(actionId, blob, element);
  } catch (error) {
    pool += data.per_tap;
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
const loadedAt = Date.now();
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
  const elapsed = (Date.now() - loadedAt) / 1000;
  const now = Math.min(data.love_cap, Math.floor(pool + perSecond * elapsed));
  document.querySelector('[data-love-now]').textContent = now + ' of ' + data.love_cap;
  const rate = perMinute >= 1 ? perMinute.toFixed(perMinute % 1 ? 1 : 0) + ' love a minute'
    : perMinute > 0 ? '1 love every ' + duration(1 / perSecond) : 'Not filling';
  document.querySelector('[data-love-rate]').textContent = rate;
  const missing = data.love_cap - (pool + perSecond * elapsed);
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

window.stageOptions = { onTap: giveLove, onMenu: openCard };
})();
