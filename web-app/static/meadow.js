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
  loveChip.setAttribute('aria-label', 'Love pool: ' + pool + ' of ' + cap);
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
  const card = data.cards[blob.id];
  if (card) window.BlobCard.open(card);
}

window.stageOptions = { onTap: giveLove, onMenu: openCard };
})();
