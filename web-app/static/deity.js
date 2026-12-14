/* The Deity powers pop-up, opened from the deity points chip in the Meadow's top right.
   It follows the deity screen in the design canvas: the points on top, then one row for
   each of the five purchases in the game spec (section 11) with its price, and a button
   at the bottom for how to earn more.

   Every purchase is a real action (POST /deity/<purchase>). The engine is the only judge
   of the rules, deity points included, so no button is greyed out for want of points.
   The page follows the action through GET /actions/<id>, as giving love does, and shows
   the engine's answer under the row:
     - "That can't be done yet." is the engine's answer to an action type it has no
       handler for. It shows as "Coming soon", so the pop-up works by itself once the
       engine learns the purchase.
     - any other refusal shows the engine's own words.
     - done reloads the points and prices.

   Use it from a page as window.Deity:
     Deity.open()                       fetches GET /deity and shows the pop-up
     Deity.makeBeloved(blobId, onWord)  asks for make_beloved; onWord(text, kind) gets
                                        each step's words, for the blob card to show

   Every name is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

const NOT_READY = "That can't be done yet."; // engine/actions.py, NOT_AVAILABLE
const POLL_MS = 1000;
const GIVE_UP_AFTER = 30; // polls; the engine wakes every few seconds
const CLOSE_ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';
const STAR = '<svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true"><path d="M16 2c1.5 7 5 10.5 14 14-9 3.5-12.5 7-14 14-1.5-7-5-10.5-14-14 9-3.5 12.5-7 14-14z" fill="#b38cf5" stroke="#3b2a4f" stroke-width="2.5" stroke-linejoin="round"/></svg>';

let dialog = null;
let pointsText = null;
let body = null;
let state = null;      // the last answer from GET /deity
let view = 'shop';     // shop, earn or match
let picked = [];       // blob ids picked for Matchmake
const said = {};       // the last words under each purchase, kept when the list redraws

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function button(className, text, onClick) {
  const node = el('button', className, text);
  node.type = 'button';
  node.addEventListener('click', onClick);
  return node;
}

function points(count) { return count + (count === 1 ? ' point' : ' points'); }

// What the engine said, in the words the pop-up shows, and how to colour it.
function answerWords(answer) {
  if (answer.status === 'done') return ['Done!', 'done'];
  if (answer.reason === NOT_READY) return ['Coming soon', 'soon'];
  return [answer.reason || 'That did not work.', 'no'];
}

async function follow(actionId) {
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
    if (answer.status !== 'pending') return answer;
  }
  return null;
}

// Sends one purchase and reports each step through onWord(text, kind).
async function send(purchase, payload, onWord) {
  onWord('Asking the heavens…', 'wait');
  let actionId;
  try {
    const response = await fetch('/deity/' + purchase, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload || {}),
    });
    if (!response.ok) throw new Error('refused');
    actionId = (await response.json()).action_id;
  } catch (error) {
    onWord('Could not reach the Meadow. Try again.', 'no');
    return;
  }
  const answer = await follow(actionId);
  if (!answer) {
    onWord('No answer yet. It will happen when the world wakes.', 'wait');
    return;
  }
  const [text, kind] = answerWords(answer);
  onWord(text, kind);
  if (answer.status === 'done') load();
}

function showPoints(count) {
  if (pointsText) pointsText.textContent = count;
  const chip = document.querySelector('[data-deity-chip]');
  if (chip) {
    chip.querySelector('[data-deity-text]').textContent = count;
    chip.setAttribute('aria-label', count + ' deity points. Spend them');
  }
}

function wordLine() {
  const line = el('p', 'deity-word');
  line.setAttribute('role', 'status');
  return line;
}
function say(line, key) {
  return (text, kind) => {
    said[key] = [text, kind];
    if (!line.isConnected) return draw(); // the list was redrawn meanwhile
    line.textContent = text;
    line.dataset.kind = kind;
  };
}
function lineFor(key) {
  const line = wordLine();
  if (said[key]) { line.textContent = said[key][0]; line.dataset.kind = said[key][1]; }
  return line;
}

function purchaseRow(item) {
  const row = el('li', 'deity-row');
  const words = el('div', 'deity-words');
  words.append(el('strong', '', item.title), el('span', '', item.blurb));
  const line = lineFor(item.key);
  words.appendChild(line);
  let action;
  if (item.state === 'owned') {
    action = el('span', 'deity-price owned', 'Open');
  } else if (item.state === 'on_blob') {
    action = el('span', 'deity-price owned', 'On a blob');
    action.title = 'Open a Loved blob\'s card to make it Beloved, for ' + points(item.price);
  } else if (item.key === 'matchmake') {
    action = button('deity-price', points(item.price), () => { picked = []; view = 'match'; draw(); });
  } else {
    const payload = item.biome ? { biome: item.biome } : {};
    action = button('deity-price', points(item.price), () => send(item.key, payload, say(line, item.key)));
  }
  row.append(words, action);
  return row;
}

function shop() {
  const list = el('ul', 'deity-list');
  state.purchases.forEach((item) => list.appendChild(purchaseRow(item)));
  const foot = el('div', 'deity-foot');
  foot.appendChild(button('btn deity-earn', 'How to earn deity points', () => { view = 'earn'; draw(); }));
  return [list, foot];
}

function earn() {
  const list = el('ul', 'deity-list');
  state.achievements.forEach((item) => {
    const row = el('li', 'deity-row' + (item.earned ? ' earned' : ''));
    const words = el('div', 'deity-words');
    words.append(el('strong', '', item.title), el('span', '', item.how));
    if (item.earned) words.appendChild(el('span', 'deity-earned', item.earned > 1 ? 'Earned ' + item.earned + ' times' : 'Earned'));
    row.append(words, el('span', 'deity-pay', item.points == null ? '?' : '+' + item.points));
    list.appendChild(row);
  });
  const intro = el('p', 'card-line', 'Your world earns deity points through achievements.');
  const back = button('btn deity-earn', '← Back to deity powers', () => { view = 'shop'; draw(); });
  return [intro, list, el('div', 'deity-foot'), back];
}

function match() {
  const item = state.purchases.find((one) => one.key === 'matchmake');
  const intro = el('p', 'card-line', 'Pick two adults at home to have children. The rest between breedings does not apply.');
  const list = el('ul', 'deity-pick');
  const line = lineFor('matchmake');
  const go = button('btn primary', 'Matchmake for ' + points(item.price), () => {
    send('matchmake', { blob_a: picked[0], blob_b: picked[1] }, say(line, 'matchmake'));
  });
  go.disabled = picked.length !== 2;
  state.adults.forEach((blob) => {
    const chosen = picked.includes(blob.id);
    const pick = button('deity-blob' + (chosen ? ' chosen' : ''), undefined, () => {
      picked = chosen ? picked.filter((id) => id !== blob.id) : picked.concat(blob.id).slice(-2);
      draw();
    });
    pick.setAttribute('aria-pressed', String(chosen));
    const picture = el('span', 'deity-blob-picture');
    picture.innerHTML = window.BlobGod.svg(blob.genes, 95); // drawn from numbers only
    pick.append(picture, el('span', '', blob.name || 'A blob'));
    const li = el('li');
    li.appendChild(pick);
    list.appendChild(li);
  });
  if (!state.adults.length) list.appendChild(el('li', 'card-line', 'No adults are at home right now.'));
  const back = button('btn deity-earn', '← Back to deity powers', () => { view = 'shop'; draw(); });
  return [intro, list, line, go, back];
}

function draw() {
  if (!state) return;
  showPoints(state.points);
  const parts = view === 'earn' ? earn() : view === 'match' ? match() : shop();
  body.replaceChildren(...parts);
}

function build() {
  dialog = el('dialog', 'popup deity');
  dialog.setAttribute('aria-labelledby', 'deity-title');
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  const close = button('close', undefined, () => dialog.close());
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = CLOSE_ICON;
  const head = el('div', 'deity-head');
  const title = el('h2', '', 'Deity powers');
  title.id = 'deity-title';
  const chip = el('span', 'deity-points');
  chip.innerHTML = STAR;
  pointsText = el('span', '', '');
  chip.appendChild(pointsText);
  chip.setAttribute('aria-label', 'Your deity points');
  head.append(title, chip);
  body = el('div', 'deity-scroll');
  dialog.append(close, head, body);
  document.body.appendChild(dialog);
}

async function load() {
  try {
    const response = await fetch('/deity', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('refused');
    state = await response.json();
  } catch (error) {
    if (!state && body) body.replaceChildren(el('p', 'card-line', 'Your deity powers could not load. Close this and try again.'));
    return;
  }
  draw();
}

async function open() {
  if (!dialog) build();
  view = 'shop';
  state = null;
  body.replaceChildren(el('p', 'card-line', 'Counting your deity points…'));
  if (!dialog.open) dialog.showModal();
  await load();
}

function makeBeloved(blobId, onWord) {
  return send('make_beloved', { blob_id: blobId }, onWord);
}

window.Deity = { open, makeBeloved };
})();
