/* A blob's stats card: the pop-up that opens when the player right-clicks a blob, or
   presses and holds it, on the Meadow. It follows the blob pop-up in the design canvas:
   the blob and its name on top, then a "Right now" tab (health, energy, love) and an
   "About" tab (stats, generation, parents).

   Use it from a page as window.BlobCard, after blob.js:
     BlobCard.open(card)   shows the card for one blob, as the server's blob_cards() makes it
     BlobCard.update(card) redraws the open card if it shows that blob

   Every name is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

const LEVELS = { stranger: 'Stranger', liked: 'Liked', cared_for: 'Cared for', loved: 'Loved', beloved: 'Beloved' };
const STATS = [
  ['strength', 'Strength'], ['speed', 'Speed'], ['health', 'Health'], ['stamina', 'Stamina'],
  ['evasion', 'Evasion'], ['heat_resistance', 'Heat resistance'], ['poison_resistance', 'Poison resistance'],
  ['physical_resistance', 'Physical resistance'], ['regen', 'Regen'],
];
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
  if (card.location) return 'Away on an expedition.';
  return '';
}

function nowTab(card) {
  const stats = card.stats || {};
  const box = el('div', 'card-tab');
  const health = Number(stats.health) || 0;
  box.appendChild(meter('Health', whole(card.health_now) + ' / ' + whole(health), share(card.health_now, health), '#8ed36b'));
  const stamina = Number(stats.stamina) || 0;
  const tired = stamina > 0 && (Number(card.fatigue) || 0) / stamina > TIRED;
  box.appendChild(meter('Energy', tired ? 'Tired' : 'Rested', 1 - share(card.fatigue, stamina), tired ? '#f08a7a' : '#7cc4f0'));
  box.appendChild(meter('Love', LEVELS[card.love_level] || words(card.love_level), share(card.love, card.love_max), '#ff8fb3'));
  return box;
}

function aboutTab(card) {
  const box = el('div', 'card-tab');
  const grid = el('div', 'stat-grid');
  const stats = card.stats || {};
  const mutated = new Set(card.mutations || []);
  STATS.forEach(([key, label]) => {
    if (!(key in stats)) return; // an evolved stat the blob lacks is missing, never zero
    const row = el('div', 'stat-row');
    const value = el('strong', '', String(whole(stats[key])));
    row.append(el('span', '', label), value);
    if (mutated.has(key)) {
      const mark = el('span', 'mutation', '✦');
      mark.title = 'From a big mutation at birth';
      value.appendChild(mark);
    }
    grid.appendChild(row);
  });
  box.appendChild(grid);
  const parents = (card.parents || []).length ? card.parents.join(' and ') : 'A founder, with no parents in this world';
  const family = el('p', 'card-line');
  family.append(el('strong', '', 'Parents: '), document.createTextNode(parents));
  box.appendChild(family);
  const generation = el('p', 'card-line');
  generation.append(el('strong', '', 'Generation: '), document.createTextNode(String(whole(card.generation))));
  box.appendChild(generation);
  return box;
}

let dialog;
let shown = null;
let tab = 'now';

function build() {
  dialog = el('dialog', 'popup blob-card');
  dialog.setAttribute('aria-labelledby', 'blob-card-name');
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener('close', () => { shown = null; });
  document.body.appendChild(dialog);
}

function draw(card) {
  dialog.replaceChildren();
  const close = el('button', 'close');
  close.type = 'button';
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';
  close.addEventListener('click', () => dialog.close());

  const top = el('div', 'card-top');
  const picture = el('div', 'card-picture');
  picture.innerHTML = window.BlobGod.svg(card.genes, 90); // drawn from numbers only
  const who = el('div', 'card-who');
  const name = el('h2', '', card.name || 'A blob');
  name.id = 'blob-card-name';
  const sub = [words(card.life_stage), words(card.rank)].filter(Boolean).join(' · ');
  who.append(name, el('div', 'card-sub', sub), el('div', 'card-line', whereabouts(card)));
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

  dialog.append(close, top, tabs, tab === 'now' ? nowTab(card) : aboutTab(card));
}

function open(card) {
  if (!dialog) build();
  shown = card;
  tab = 'now';
  draw(card);
  if (!dialog.open) dialog.showModal();
}

function update(card) {
  if (dialog && dialog.open && shown === card) draw(card);
}

window.BlobCard = { open, update };
})();
