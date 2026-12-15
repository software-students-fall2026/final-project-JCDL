/* A blob's stats card: the pop-up that opens when the player right-clicks a blob, or
   presses and holds it, on the Meadow. It follows the blob pop-up in the design canvas:
   the blob and its name on top, then a "Right now" tab (health, energy, love) and an
   "About" tab (stats, generation, parents). The stats are a plain list, each with its
   number on the right and what this trip has added in green. Pressing a stat opens a
   graph of it right under its row: one point for each expedition the blob has come
   home from. Pressing it again closes the graph.

   A blob on an expedition shows its trip under "Right now": where it is, how long is
   left, and what it has gained. The buttons under the tabs are the things the player
   can do with this blob: give love, make it Beloved, send it out, or find it on the map.

   Use it from a page as window.BlobCard, after blob.js:
     BlobCard.open(id, cards) shows one blob's card. cards is every living blob's card,
                              keyed by id, as the server's blob_cards() makes them
     BlobCard.update(card)    redraws the open card if it shows that blob

   The Relationships button turns the card into the design's relationships view:
   the blob's love level with the player, then every other living blob, closest first.

   Every name is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

const LEVELS = { stranger: 'Stranger', liked: 'Liked', cared_for: 'Cared for', loved: 'Loved', beloved: 'Beloved' };
const STATS = [
  ['strength', 'Strength'], ['speed', 'Speed'], ['health', 'Health'], ['stamina', 'Stamina'],
  ['evasion', 'Evasion'], ['heat_resistance', 'Heat resistance'], ['poison_resistance', 'Poison resistance'],
  ['physical_resistance', 'Physical resistance'], ['regen', 'Regen'],
];
const TIERS = ['strangers', 'acquaintances', 'friends', 'close_friends', 'best_friends'];
const TIER_NAMES = ['Strangers', 'Acquaintances', 'Friends', 'Close friends', 'Best friends'];
const TIER_COLOURS = ['#eadfcd', '#d9efc4', '#bfe3f5', '#ffd36b', '#ffb8d1'];
const LOVE_ORDER = ['stranger', 'liked', 'cared_for', 'loved', 'beloved'];
// A blob is tired once its fatigue passes this share of its stamina, as in the design.
const TIRED = 0.4;

function words(value) {
  if (!value) return '';
  const text = String(value).replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
function whole(value) { return Math.round(Number(value) || 0); }
function share(part, total) { return total > 0 ? Math.max(0, Math.min(1, part / total)) : 0; }

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function meter(label, value, fraction, colour) {
  const row = el('div', 'meter');
  const head = el('div', 'meter-head');
  head.append(el('span', 'meter-label', label), el('span', 'meter-value', value));
  const track = el('div', 'meter-track');
  const fill = el('div', 'meter-fill');
  fill.style.width = Math.round(fraction * 100) + '%';
  fill.style.background = colour;
  track.appendChild(fill);
  row.append(head, track);
  return row;
}

function whereabouts(card) {
  if (card.location === 'home') return 'At home in the Meadow.';
  const trip = card.trip;
  if (!trip) return card.location ? 'Away on an expedition.' : '';
  if (trip.state === 'waiting') return 'Waiting at checkpoint ' + trip.checkpoint + ' of the ' + trip.biome_name + '.';
  if (trip.state === 'coming_home') return 'Walking home from the ' + trip.biome_name + '.';
  return 'Exploring the ' + trip.biome_name + '.';
}

function about(seconds) {
  return window.Actions ? window.Actions.about(seconds) : 'some time';
}
function capital(text) { return text.charAt(0).toUpperCase() + text.slice(1); }

// The trip of a blob that is away: how far along it is and what it has gained.
function tripPanel(card) {
  const trip = card.trip;
  const box = el('div', 'trip-panel');
  let line;
  if (trip.state === 'waiting') {
    line = 'It is waiting at checkpoint ' + trip.checkpoint + ' for you to choose: keep going or come home.';
  } else if (trip.state === 'exploring') {
    box.appendChild(meter('To checkpoint ' + (trip.checkpoint + 1), Math.round((trip.share || 0) * 100) + '%', trip.share || 0, '#ffd36b'));
    line = capital(about(trip.seconds_left)) + ' left. It cannot be called back.';
  } else {
    box.appendChild(meter('Walking home', Math.round((trip.share || 0) * 100) + '%', trip.share || 0, '#8ed36b'));
    line = capital(about(trip.seconds_left)) + ' left.';
  }
  box.appendChild(el('p', 'card-line', line));
  const gains = Object.entries(trip.gains || {}).filter(([, amount]) => Number(amount) > 0);
  if (gains.length || trip.new_rank) {
    const chips = el('div', 'gain-chips');
    chips.appendChild(el('span', 'gain-title', trip.state === 'waiting' ? 'At this checkpoint' : 'So far this trip'));
    gains.forEach(([key, amount]) => {
      const label = (STATS.find(([stat]) => stat === key) || [key, words(key)])[1];
      chips.appendChild(el('span', 'gain-chip', '+' + (Math.round(amount * 100) / 100) + ' ' + label));
    });
    if (trip.new_rank) chips.appendChild(el('span', 'gain-chip rank', 'New rank: ' + words(card.rank)));
    box.appendChild(chips);
  }
  return box;
}

// What the player can do with this blob, as buttons under the tabs.
function actionRow(card) {
  const id = shownId;
  const row = el('div', 'card-actions');
  const add = (className, text, onClick) => {
    const one = el('button', 'btn ' + className, text);
    one.type = 'button';
    one.addEventListener('click', onClick);
    row.appendChild(one);
    return one;
  };
  const meadow = window.Meadow;
  if (card.location === 'home') {
    if (meadow) add('primary', 'Give love', () => meadow.give(id, dialog.querySelector('.card-picture')));
    if (card.love_level === 'loved' && window.Deity && meadow) {
      const price = ((meadow.data.shop || {}).make_beloved || {}).price;
      add('primary', 'Make Beloved · ' + price, () => window.Deity.makeBeloved(id, card.name, price));
    }
    if (window.ExpeditionMap) add('primary', 'Send out', () => { dialog.close(); window.ExpeditionMap.open(id); });
  } else if (card.trip && window.ExpeditionMap) {
    const waiting = card.trip.state === 'waiting';
    add('primary', waiting ? 'Keep going or come home' : 'Find on the map', () => { dialog.close(); window.ExpeditionMap.open(id); });
  }
  return row;
}

function nowTab(card) {
  const stats = card.stats || {};
  const box = el('div', 'card-tab');
  const health = Number(stats.health) || 0;
  box.appendChild(meter('Health', whole(card.health_now) + ' / ' + whole(health), share(card.health_now, health), '#8ed36b'));
  const stamina = Number(stats.stamina) || 0;
  const tired = stamina > 0 && (Number(card.fatigue) || 0) / stamina > TIRED;
  // Energy is the stamina a blob has left, so the bar empties as it tires, as on the map.
  const energy = whole(stamina - (Number(card.fatigue) || 0)) + ' / ' + whole(stamina) + (tired ? ' · Tired' : '');
  box.appendChild(meter('Energy', energy, 1 - share(card.fatigue, stamina), tired ? '#f08a7a' : '#7cc4f0'));
  const full = card.love_full || card.love_max;
  const level = LEVELS[card.love_level] || words(card.love_level);
  const love = card.love_level === 'beloved' ? level : level + ' · ' + whole(Math.min(card.love, full)) + ' / ' + whole(full);
  box.appendChild(meter('Love', love, share(card.love, full), '#ff8fb3'));
  if (card.trip) box.appendChild(tripPanel(card));
  return box;
}

// What this trip has added to one stat so far, as "+1.5", or nothing.
function tripGain(card, key) {
  const amount = Number(((card.trip || {}).gains || {})[key]) || 0;
  return amount > 0 ? '+' + (Math.round(amount * 100) / 100) : '';
}

// One stat's row in the list, and under it the graph when the row is open.
function statRow(card, key, label) {
  const stats = card.stats || {};
  const open = graphKey === key;
  const item = el('div', 'stat-item');
  const row = el('button', 'stat-row');
  row.type = 'button';
  row.dataset.stat = key;
  row.setAttribute('aria-expanded', String(open));
  const gain = tripGain(card, key);
  row.setAttribute('aria-label', label + ' ' + whole(stats[key]) + (gain ? ', ' + gain + ' this trip' : '') + '. '
    + (open ? 'Hide' : 'Show') + ' how it has changed');
  row.addEventListener('click', () => {
    graphKey = open ? null : key;
    if (graphKey) readHistory(card);
    draw(card);
    const again = dialog.querySelector('.stat-row[data-stat="' + key + '"]');
    if (again) again.focus();
  });
  const value = el('strong', 'stat-value', String(whole(stats[key])));
  if ((card.mutations || []).includes(key)) {
    const mark = el('span', 'mutation', '✦');
    mark.title = 'From a big mutation at birth';
    value.appendChild(mark);
  }
  const chevron = el('span', 'stat-chevron' + (open ? ' open' : ''));
  chevron.setAttribute('aria-hidden', 'true');
  chevron.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18"><path d="M9 5l7 7-7 7" fill="none" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  row.append(el('span', 'stat-name', label), el('span', 'stat-gain', gain), value, chevron);
  item.appendChild(row);
  if (open) item.appendChild(statGraph(card, key, label));
  return item;
}

function aboutTab(card) {
  const box = el('div', 'card-tab');
  const list = el('div', 'stat-list');
  const stats = card.stats || {};
  STATS.forEach(([key, label]) => {
    if (!(key in stats)) return; // an evolved stat the blob lacks is missing, never zero
    list.appendChild(statRow(card, key, label));
  });
  box.appendChild(list);
  const parents = (card.parents || []).length ? card.parents.join(' and ') : 'A founder, with no parents in this world';
  const family = el('p', 'card-line');
  family.append(el('strong', '', 'Parents: '), document.createTextNode(parents));
  box.appendChild(family);
  const generation = el('p', 'card-line');
  // The band's name from the family tree (Primordials, Titans...), with the number after it.
  const number = whole(card.generation);
  const band = window.FamilyTree ? window.FamilyTree.bandName(number) + ' (' + number + ')' : String(number);
  generation.append(el('strong', '', 'Generation: '), document.createTextNode(band));
  box.appendChild(generation);
  // Only a child can be named, so only a child's card offers it.
  if (card.life_stage === 'child' && window.Meadow && window.Meadow.nameBlob) {
    const rename = el('button', 'rel-back', card.named ? 'Rename it' : 'Give it a name');
    rename.type = 'button';
    rename.addEventListener('click', () => window.Meadow.nameBlob(shownId));
    box.appendChild(rename);
  }
  if (window.FamilyTree) {
    const tree = el('button', 'rel-back', 'See the Blob Tree');
    tree.type = 'button';
    // The Meadow's own Family button knows how to open a blob picked in the tree.
    const family = document.querySelector('[data-family-tree]');
    tree.addEventListener('click', () => (family ? family.click() : window.FamilyTree.open()));
    box.appendChild(tree);
  }
  return box;
}

// ---- The graph of one stat: a point for each trip home ----

// The points of one stat: the trip's number and the stat's value then. A trip from
// before the blob had the stat (an evolved one) has no point.
function series(history, key) {
  return (history || [])
    .filter((entry) => entry && entry.stats && typeof entry.stats[key] === 'number')
    .map((entry) => ({ trip: entry.trip, value: entry.stats[key] }));
}

// Whole numbers for the up-and-down axis: the lowest and highest line, and each line
// between. Never fewer than two steps apart, and never below 0 unless a value is.
function scale(values) {
  const least = Math.min(...values);
  let low = Math.floor(least);
  let high = Math.ceil(Math.max(...values));
  if (high - low < 2) {
    low = least >= 0 ? Math.max(0, low - 1) : low - 1;
    high = Math.max(high + 1, low + 2);
  }
  const step = Math.ceil((high - low) / 4);
  const ticks = [];
  for (let tick = low; tick < high; tick += step) ticks.push(tick);
  ticks.push(ticks[ticks.length - 1] + step);
  return { low, high: ticks[ticks.length - 1], ticks };
}

// Where each point sits in a box: x by its place in the row, y by its value.
function plot(points, range, box) {
  const wide = box.right - box.left;
  const tall = box.bottom - box.top;
  return points.map((point, place) => ({
    x: box.left + (points.length > 1 ? (place / (points.length - 1)) * wide : wide / 2),
    y: box.bottom - ((point.value - range.low) / (range.high - range.low)) * tall,
  }));
}

// A value as the graph shows it: to one decimal, with no trailing zero.
function tenth(value) { return String(Math.round(value * 10) / 10); }

function svg(tag, attributes, text) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  Object.entries(attributes || {}).forEach(([name, value]) => node.setAttribute(name, value));
  if (text !== undefined) node.textContent = text;
  return node;
}

const INK = '#3b2a4f';
const BOX = { left: 54, right: 388, top: 14, bottom: 176 };

function chart(points, label) {
  const range = scale(points.map((point) => point.value));
  const spots = plot(points, range, BOX);
  const picture = svg('svg', { viewBox: '0 0 400 226', role: 'img' });
  picture.style.cssText = 'display: block; width: 100%; height: auto; background: #fff; border: 2px solid ' + INK + '; border-radius: 14px;';
  const told = points.map((point) => 'trip ' + point.trip + ': ' + tenth(point.value)).join(', ');
  picture.setAttribute('aria-label', label + ' after each trip home. ' + told);
  const small = { 'font-size': 12, fill: INK, 'font-family': 'inherit' };
  // The up-and-down axis: a line and a number for each step, and the stat's name.
  range.ticks.forEach((tick) => {
    const y = BOX.bottom - ((tick - range.low) / (range.high - range.low)) * (BOX.bottom - BOX.top);
    picture.append(
      svg('line', { x1: BOX.left, x2: BOX.right, y1: y, y2: y, stroke: '#eadfcd', 'stroke-width': 1 }),
      svg('text', { ...small, x: BOX.left - 8, y: y + 4, 'text-anchor': 'end' }, String(tick)),
    );
  });
  picture.append(svg('text', {
    ...small, 'font-weight': 600, 'text-anchor': 'middle', transform: 'translate(14 ' + (BOX.top + BOX.bottom) / 2 + ') rotate(-90)',
  }, label));
  // The side-to-side axis: the trip's number under its point, and what the numbers count.
  const every = Math.ceil(points.length / 8);
  points.forEach((point, place) => {
    if (place % every && place !== points.length - 1) return;
    if (place !== points.length - 1 && points.length - 1 - place < every) return;
    picture.append(svg('text', { ...small, x: spots[place].x, y: BOX.bottom + 18, 'text-anchor': 'middle' }, String(point.trip)));
  });
  picture.append(
    svg('text', { ...small, 'font-weight': 600, x: (BOX.left + BOX.right) / 2, y: 216, 'text-anchor': 'middle' }, 'Trips home'),
    svg('path', { d: 'M' + BOX.left + ' ' + BOX.top + 'V' + BOX.bottom + 'H' + BOX.right, fill: 'none', stroke: INK, 'stroke-width': 2 }),
  );
  if (spots.length > 1) {
    const line = spots.map((spot) => spot.x.toFixed(1) + ' ' + spot.y.toFixed(1)).join('L');
    picture.append(svg('path', { d: 'M' + line, fill: 'none', stroke: INK, 'stroke-width': 3, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
  }
  spots.forEach((spot, place) => {
    const dot = svg('circle', { cx: spot.x, cy: spot.y, r: points.length > 20 ? 3 : 5, fill: '#ffd36b', stroke: INK, 'stroke-width': 2 });
    dot.appendChild(svg('title', {}, 'Trip ' + points[place].trip + ': ' + tenth(points[place].value)));
    picture.appendChild(dot);
  });
  return picture;
}

// Ask the server for the open blob's history. The answer is kept by blob, so going
// from one stat to the next shows at once, and it is read again each time a graph opens.
function readHistory(card) {
  const id = shownId;
  if (histories[id] === undefined) histories[id] = null;
  fetch('/blobs/' + encodeURIComponent(id) + '/stats-history', { headers: { Accept: 'application/json' } })
    .then((answer) => (answer.ok ? answer.json() : Promise.reject(new Error('no history'))))
    .then((data) => { histories[id] = data.history || []; })
    .catch(() => { if (!histories[id]) histories[id] = false; })
    .then(() => { if (dialog.open && shownId === id && view === 'card' && tab === 'about' && graphKey) redraw(shown || card); });
}

// The graph that opens under a stat's row.
function statGraph(card, key, label) {
  const who = card.name || 'This blob';
  const body = el('div', 'stat-graph');
  const history = histories[shownId];
  const points = series(history, key);
  const note = who + ' gets a point each time it comes home from an expedition.';
  body.setAttribute('aria-live', 'polite');
  if (history === null || history === undefined) body.append(el('p', 'rel-note', 'Looking it up...'));
  else if (history === false) body.append(el('p', 'rel-note', 'The graph could not be read. Try again in a moment.'));
  else if (!points.length) body.append(el('p', 'rel-note', 'No trips home yet. ' + note));
  else body.append(chart(points, label), el('p', 'rel-note', note));
  return body;
}

function closeButton() {
  const close = el('button', 'close');
  close.type = 'button';
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';
  close.addEventListener('click', () => dialog.close());
  return close;
}

function heading(text) { return el('div', 'rel-heading', text); }

function withYou(card) {
  const box = el('div', 'rel-you');
  const level = Math.max(0, LOVE_ORDER.indexOf(card.love_level));
  const row = el('div', 'rel-you-row');
  const hearts = el('span', 'rel-hearts');
  hearts.setAttribute('role', 'img');
  hearts.setAttribute('aria-label', 'Love level ' + (level + 1) + ' of 5');
  LOVE_ORDER.forEach((_, n) => hearts.appendChild(el('span', n <= level ? 'heart on' : 'heart', '♥')));
  row.append(el('span', 'rel-level', LEVELS[card.love_level] || 'Stranger'), hearts);
  const note = card.love_level === 'beloved' ? 'Beloved for life.' : 'Click it on the Meadow to give it love. Love fades slowly.';
  box.append(heading('With you'), row, el('div', 'rel-note', note));
  return box;
}

function friendRow(other, tier) {
  const row = el('div', 'rel-row');
  const picture = el('div', 'rel-picture');
  picture.innerHTML = window.BlobGod.svg(other.genes, 95);
  const who = el('div', 'rel-who');
  const where = other.location === 'home' ? 'At home' : 'Away, so this is fading slowly';
  who.append(el('span', 'rel-name', other.name || 'A blob'), el('span', 'rel-note', where));
  const level = el('div', 'rel-tier');
  const pill = el('span', 'rel-pill', TIER_NAMES[tier]);
  pill.style.background = TIER_COLOURS[tier];
  const dots = el('span', 'rel-dots');
  dots.setAttribute('aria-hidden', 'true');
  [1, 2, 3, 4].forEach((n) => dots.appendChild(el('span', n <= tier ? 'dot on' : 'dot')));
  level.append(pill, dots);
  row.append(picture, who, level);
  return row;
}

function relationships(card) {
  const top = el('div', 'card-top');
  const picture = el('div', 'rel-portrait');
  picture.innerHTML = window.BlobGod.svg(card.genes, 95);
  const who = el('div', 'card-who');
  const name = el('h2', '', (card.name || 'A blob') + "'s relationships");
  name.id = 'blob-card-name';
  const back = el('button', 'rel-back', '← Back to ' + (card.name || 'the blob'));
  back.type = 'button';
  back.addEventListener('click', () => { view = 'card'; draw(card); });
  who.append(name, back);
  top.append(picture, who);

  const friends = card.friends || {};
  const rows = Object.entries(everyone)
    .filter(([id]) => id !== shownId)
    .map(([id, other]) => ({ other, tier: Math.max(0, TIERS.indexOf(friends[id] || 'strangers')) }))
    .sort((a, b) => b.tier - a.tier || String(a.other.name).localeCompare(String(b.other.name)));
  const list = el('div', 'rel-list');
  rows.forEach(({ other, tier }) => list.appendChild(friendRow(other, tier)));
  if (!rows.length) list.appendChild(el('p', 'card-line', 'No other blobs live in this world yet.'));

  dialog.append(closeButton(), top, withYou(card), heading('With other blobs'), list);
}

let dialog;
let shown = null;
let shownId = null;
let everyone = {};
let tab = 'now';
let view = 'card';
let graphKey = null;
const histories = {};

function build() {
  dialog = el('dialog', 'popup blob-card');
  dialog.setAttribute('aria-labelledby', 'blob-card-name');
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener('close', () => { shown = null; });
  document.body.appendChild(dialog);
}

function draw(card) {
  dialog.replaceChildren();
  if (view === 'rel') { relationships(card); return; }
  const close = closeButton();

  const top = el('div', 'card-top');
  const picture = el('div', 'card-picture');
  picture.innerHTML = window.BlobGod.svg(card.genes, 90); // drawn from numbers only
  const who = el('div', 'card-who');
  const name = el('h2', '', card.name || 'A blob');
  name.id = 'blob-card-name';
  // Age and rank as two labelled pills, as on the design canvas.
  const sub = el('div', 'card-pills');
  [['Age', words(card.life_stage)], ['Rank', words(card.rank)]].forEach(([label, value]) => {
    if (!value) return;
    const pill = el('span', 'card-pill');
    pill.append(el('span', 'card-pill-label', label), el('span', '', value));
    sub.appendChild(pill);
  });
  const relButton = el('button', 'rel-open');
  relButton.type = 'button';
  relButton.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" fill="#ffb8d1" stroke="#3b2a4f" stroke-width="2.2" stroke-linejoin="round"/></svg>';
  relButton.appendChild(el('span', '', 'Relationships'));
  relButton.addEventListener('click', () => { view = 'rel'; draw(card); });
  who.append(name, sub, el('div', 'card-line', whereabouts(card)), relButton);
  top.append(picture, who);

  const tabs = el('div', 'card-tabs');
  tabs.setAttribute('role', 'tablist');
  [['now', 'Right now'], ['about', 'About']].forEach(([key, label]) => {
    const button = el('button', 'card-tab-button', label);
    button.type = 'button';
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-selected', String(tab === key));
    button.addEventListener('click', () => { tab = key; draw(card); });
    tabs.appendChild(button);
  });

  dialog.append(close, top, tabs, tab === 'now' ? nowTab(card) : aboutTab(card), actionRow(card));
}

function open(id, cards) {
  if (!dialog) build();
  everyone = cards || {};
  shownId = id;
  const card = everyone[id];
  if (!card) return;
  shown = card;
  tab = 'now';
  view = 'card';
  graphKey = null;
  draw(card);
  if (!dialog.open) dialog.showModal();
}

// Draw again without moving the player: whichever button had the keyboard keeps it.
function redraw(card) {
  const held = [...dialog.querySelectorAll('button')].indexOf(document.activeElement);
  draw(card);
  const again = dialog.querySelectorAll('button')[held];
  if (again) again.focus();
}

function update(card) {
  if (!dialog || !dialog.open || shown !== card) return;
  redraw(card);
}

if (typeof module !== 'undefined') module.exports = { series, scale, plot };
if (typeof window === 'undefined') return;
window.BlobCard = { open, update };
})();
