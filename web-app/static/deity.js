/* Deity points on the Meadow, as the redesign canvas has them. There is no shop: each
   purchase is offered where it is used. This file holds the pop-ups that belong to
   deity points themselves:

     - Deity points: how many, how to earn them, and where each one is spent.
     - Achievements: every achievement as a tree of tracks, with what each one pays.
     - Matchmake: pick two blobs that can have children right now.
     - Make Beloved: asks once more before the points are spent, because it is for life.

   Every purchase is a real action (POST /deity/<purchase>). The engine is the only judge
   of the rules, deity points included, so a button is never greyed out for want of
   points: the engine's own words show under it.

   Use it from a page as window.Deity, after actions.js and blob.js:
     Deity.open()                       the Deity points pop-up
     Deity.achievements()               the Achievements pop-up
     Deity.matchmake()                  the Matchmake pop-up
     Deity.makeBeloved(id, name, price) the confirm pop-up for one Loved blob
     Deity.buy(purchase, payload, onWord)  asks for one purchase and returns the answer
     Deity.points(count)                "1 deity point", "6 deity points"

   Every name is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

const { el, run } = window.Actions;
const CLOSE_ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';
const STAR = '<svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true"><path d="M16 2c1.5 7 5 10.5 14 14-9 3.5-12.5 7-14 14-1.5-7-5-10.5-14-14 9-3.5 12.5-7 14-14z" fill="#b38cf5" stroke="#3b2a4f" stroke-width="2.5" stroke-linejoin="round"/></svg>';
// Where each purchase is made, for the Deity points pop-up.
const WHERE = {
  open_biome: 'On the Map, on the locked biome',
  raise_love_cap: 'In "Your love", behind the love bar',
  expand_meadow: 'In "Your blobs", behind the blob count',
  matchmake: 'The Matchmake button on the Meadow',
  make_beloved: 'On the card of a blob that is Loved',
};

function button(className, text, onClick) {
  const node = el('button', className, text);
  node.type = 'button';
  node.addEventListener('click', onClick);
  return node;
}

function points(count) { return count + (count === 1 ? ' deity point' : ' deity points'); }

// A cream pop-up with a close button and a title. Returns the dialog and its body.
function popup(className, titleText) {
  const dialog = el('dialog', 'popup ' + className);
  const id = className.replace(/ /g, '-') + '-title';
  dialog.setAttribute('aria-labelledby', id);
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  const close = button('close', undefined, () => dialog.close());
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = CLOSE_ICON;
  const title = el('h2', '', titleText);
  title.id = id;
  const body = el('div', 'deity-scroll');
  dialog.append(close, title, body);
  document.body.appendChild(dialog);
  return { dialog, body, title };
}

async function load() {
  try {
    const response = await fetch('/deity', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('refused');
    return await response.json();
  } catch (error) {
    return null;
  }
}

function showPoints(count) {
  const chip = document.querySelector('[data-deity-chip]');
  if (!chip) return;
  chip.querySelector('[data-deity-text]').textContent = count;
  chip.setAttribute('aria-label', count + ' deity points. See how to earn and spend them');
}

// Asks for one purchase. The Meadow's numbers are read again once it is done.
async function buy(purchase, payload, onWord) {
  const answer = await run('/deity/' + purchase, payload, onWord);
  if (answer && answer.status === 'done' && window.Meadow) window.Meadow.refresh();
  return answer;
}

function wordLine() {
  const line = el('p', 'deity-word');
  line.setAttribute('role', 'status');
  return line;
}
function sayOn(line) {
  return (text, kind) => { line.textContent = text; line.dataset.kind = kind; };
}

// The Deity points pop-up.

let pointsPopup = null;

function pointsBody(state) {
  const count = el('p', 'deity-count');
  count.innerHTML = STAR;
  count.appendChild(el('strong', '', String(state.points)));
  count.appendChild(el('span', '', state.points === 1 ? 'deity point' : 'deity points'));

  const earn = el('div', 'deity-box');
  earn.append(
    el('h3', '', 'How to earn them'),
    el('p', 'card-line', 'Your world earns deity points through achievements: new generations, checkpoints cleared, new ranks and stats, and a few firsts.'),
    button('btn deity-earn', 'See the achievements', () => { pointsPopup.dialog.close(); achievements(); }),
  );

  const spend = el('div', 'deity-box');
  spend.appendChild(el('h3', '', 'Where to spend them'));
  const list = el('ul', 'deity-list');
  state.purchases.forEach((item) => {
    const row = el('li', 'deity-row');
    const words = el('div', 'deity-words');
    words.append(el('strong', '', item.title), el('span', '', WHERE[item.key] || ''));
    const price = el('span', 'deity-pay', item.state === 'owned' ? 'Open' : String(item.price));
    row.append(words, price);
    list.appendChild(row);
  });
  spend.appendChild(list);

  const money = el('div', 'deity-box later');
  money.append(el('h3', '', 'Buy more with money'), el('p', 'card-line', 'Coming later.'));
  return [count, earn, spend, money];
}

async function open() {
  if (!pointsPopup) pointsPopup = popup('deity', 'Deity points');
  pointsPopup.body.replaceChildren(el('p', 'card-line', 'Counting your deity points…'));
  if (!pointsPopup.dialog.open) pointsPopup.dialog.showModal();
  const state = await load();
  if (!state) {
    pointsPopup.body.replaceChildren(el('p', 'card-line', 'Your deity points could not load. Close this and try again.'));
    return;
  }
  showPoints(state.points);
  pointsPopup.body.replaceChildren(...pointsBody(state));
}

// The Achievements pop-up: one row of nodes for each track.

let treePopup = null;

function track(one) {
  const box = el('section', 'ach-track');
  const done = one.nodes.filter((node) => node.earned).length;
  const head = el('div', 'ach-head');
  head.append(el('h3', '', one.title), el('span', 'ach-count', done + ' of ' + one.nodes.length));
  const row = el('ol', 'ach-nodes');
  one.nodes.forEach((node) => {
    const item = el('li', 'ach-node' + (node.earned ? ' earned' : ''));
    const mark = el('span', 'ach-mark', node.earned ? '✓' : '');
    mark.setAttribute('aria-hidden', 'true');
    const pay = el('span', 'ach-pay', node.pays === null || node.pays === undefined ? '?' : '+' + node.pays);
    item.append(mark, el('span', 'ach-label', node.label), pay);
    item.setAttribute('aria-label', node.label + ', ' + (node.earned ? 'earned' : 'not earned yet')
      + (node.pays === null || node.pays === undefined ? '' : ', pays ' + points(node.pays)));
    row.appendChild(item);
  });
  box.append(head, row);
  return box;
}

async function achievements() {
  if (!treePopup) treePopup = popup('achievements', 'Achievements');
  treePopup.body.replaceChildren(el('p', 'card-line', 'Gathering your achievements…'));
  if (!treePopup.dialog.open) treePopup.dialog.showModal();
  const state = await load();
  if (!state) {
    treePopup.body.replaceChildren(el('p', 'card-line', 'Your achievements could not load. Close this and try again.'));
    return;
  }
  showPoints(state.points);
  const intro = el('p', 'card-line', 'Each one pays deity points the first time your world earns it. The harder it is, the more it pays.');
  treePopup.body.replaceChildren(intro, ...state.tree.map(track));
}

// The Matchmake pop-up.

let matchPopup = null;
let picked = [];
let matchState = null;
let matchSaid = null;

function drawMatch() {
  const state = matchState;
  const item = state.purchases.find((one) => one.key === 'matchmake');
  const intro = el('p', 'card-line', 'Pick two blobs that can have children right now. Only adults at home with breedings left are shown. The rest between breedings does not apply.');
  const list = el('ul', 'deity-pick');
  state.adults.forEach((blob) => {
    const chosen = picked.includes(blob.id);
    const pick = button('deity-blob' + (chosen ? ' chosen' : ''), undefined, () => {
      picked = chosen ? picked.filter((id) => id !== blob.id) : picked.concat(blob.id).slice(-2);
      drawMatch();
      // The list was drawn again, so the focus goes back to the blob just pressed.
      const again = matchPopup.body.querySelector('[data-blob="' + blob.id + '"]');
      if (again) again.focus();
    });
    pick.dataset.blob = blob.id;
    pick.setAttribute('aria-pressed', String(chosen));
    const picture = el('span', 'deity-blob-picture');
    picture.innerHTML = window.BlobGod.svg(blob.genes, 95); // drawn from numbers only
    const left = el('span', 'deity-blob-left', blob.left === 1 ? '1 breeding left' : blob.left + ' breedings left');
    pick.append(picture, el('span', '', blob.name || 'A blob'), left);
    const li = el('li');
    li.appendChild(pick);
    list.appendChild(li);
  });
  const parts = [intro];
  if (state.adults.length < 2) {
    parts.push(el('p', 'card-line', state.adults.length
      ? 'Only one blob can have children right now. Matchmake needs two.'
      : 'No blob can have children right now.'));
  }
  const line = wordLine();
  if (matchSaid) sayOn(line)(...matchSaid);
  const go = button('btn primary', 'Matchmake · ' + points(item.price), async () => {
    go.disabled = true;
    const answer = await buy('matchmake', { blob_a: picked[0], blob_b: picked[1] }, (text, kind) => {
      matchSaid = [text, kind];
      if (line.isConnected) sayOn(line)(text, kind);
    });
    if (answer && answer.status === 'done') {
      picked = [];
      matchState = (await load()) || matchState;
    }
    drawMatch();
  });
  go.disabled = picked.length !== 2;
  parts.push(list, go, line);
  matchPopup.body.replaceChildren(...parts);
}

async function matchmake() {
  if (!matchPopup) matchPopup = popup('deity matchmake', 'Matchmake');
  picked = [];
  matchSaid = null;
  matchPopup.body.replaceChildren(el('p', 'card-line', 'Looking for blobs that can have children…'));
  if (!matchPopup.dialog.open) matchPopup.dialog.showModal();
  matchState = await load();
  if (!matchState) {
    matchPopup.body.replaceChildren(el('p', 'card-line', 'Matchmake could not load. Close this and try again.'));
    return;
  }
  showPoints(matchState.points);
  drawMatch();
}

// Making a blob Beloved: one more question first, because it cannot be undone.

let belovedPopup = null;

function makeBeloved(blobId, name, price) {
  if (!belovedPopup) belovedPopup = popup('deity beloved', 'Make Beloved');
  const who = name || 'this blob';
  belovedPopup.title.textContent = 'Make ' + who + ' Beloved?';
  const line = wordLine();
  const go = button('btn primary', 'Make Beloved · ' + points(price), async () => {
    go.disabled = true;
    const answer = await buy('make_beloved', { blob_id: blobId }, sayOn(line));
    if (answer && answer.status === 'done') { belovedPopup.dialog.close(); return; }
    go.disabled = false;
  });
  const back = button('btn deity-earn', 'Not now', () => belovedPopup.dialog.close());
  const row = el('div', 'button-row');
  row.append(go, back);
  belovedPopup.body.replaceChildren(
    el('p', 'card-line', who + ' stays Beloved for the rest of its life. A Beloved blob stops ageing while it is at home. It still ages on an expedition, and it can still die there.'),
    el('p', 'card-line', 'This cannot be undone.'),
    row,
    line,
  );
  if (!belovedPopup.dialog.open) belovedPopup.dialog.showModal();
}

window.Deity = { open, achievements, matchmake, makeBeloved, buy, points, showPoints };
})();
