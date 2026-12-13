/* The family tree pop-up, opened from the Family button on the Meadow. It follows the
   Family tree screen in the design canvas: every blob ever in the world, one row per
   generation with the founders on top, ink lines from each pair of parents down to
   their children, and a dashed line with the band's name where each band of
   generations starts. Dead blobs are greyed out and faded.

   Use it from a page as window.FamilyTree, after blob.js:
     FamilyTree.open(options)   fetches /family and shows the tree. options.onPick(id)
                                is called when the player clicks a living blob
     FamilyTree.bandName(n)     the name of the band generation n belongs to
     FamilyTree.layout(blobs)   where each blob, line and divider goes, without drawing.
                                Kept separate so the layout can be checked on its own

   Every name is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

const CARD_W = 110;        // a blob's card, as in the design
const CARD_H = 108;
const GAP = 24;            // between cards in a row
const ROW = 180;           // from one row's top to the next
const TOP = 64;            // above the founders' row, room for the first band's name
const PAIR_Y = 40;         // where the line between two parents runs, from the card's top
const BUS = 18;            // the line the children hang from, above their row
const DIVIDER = 42;        // the dashed generation line, above a row
const SVG_NS = 'http://www.w3.org/2000/svg';
const CLOSE_ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';

let dialog = null;
let body = null;
let pick = null;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// Generations are grouped into bands named after the generations of the Greek gods
// (carina's choice; display only, not in the spec): Primordials for generation 0,
// the founders and wild blobs, Titans for the next 3, Demigods for the next 6, then
// Heroes 1, Heroes 2 and on without end, 6 generations each.
const BANDS = [['Primordials', 1], ['Titans', 3], ['Demigods', 6]];
const HERO_BAND = 6;

function bandName(generation) {
  let start = 0;
  for (const [name, size] of BANDS) {
    if (generation < start + size) return name;
    start += size;
  }
  return 'Heroes ' + (Math.floor((generation - start) / HERO_BAND) + 1);
}

function note(blob) {
  if (!blob.alive) return 'Gone';
  return blob.location === 'home' ? 'At home' : 'Away';
}

// Puts each blob next to the blobs it has had children with, keeping the given order
// otherwise, so a pair's line stays short.
function withPartnersBeside(row, partners) {
  const inRow = new Set(row.map((blob) => blob.id));
  const placed = new Set();
  const order = [];
  const place = (blob) => {
    if (placed.has(blob.id)) return;
    placed.add(blob.id);
    order.push(blob);
    row.filter((other) => inRow.has(other.id) && (partners.get(blob.id) || new Set()).has(other.id))
      .forEach(place);
  };
  row.forEach(place);
  return order;
}

function layout(blobs) {
  const byId = new Map(blobs.map((blob) => [blob.id, blob]));
  const partners = new Map();
  const families = new Map(); // "a|b" -> the children of that pair
  blobs.forEach((blob) => {
    const parents = blob.parents.filter((id) => byId.has(id));
    if (parents.length !== 2) return;
    const [a, b] = parents;
    if (!partners.has(a)) partners.set(a, new Set());
    if (!partners.has(b)) partners.set(b, new Set());
    partners.get(a).add(b);
    partners.get(b).add(a);
    const key = [a, b].sort().join('|');
    if (!families.has(key)) families.set(key, { parents: [a, b], children: [] });
    families.get(key).children.push(blob.id);
  });

  const rows = [];
  blobs.forEach((blob) => {
    const generation = Math.max(0, Math.round(Number(blob.generation) || 0));
    while (rows.length <= generation) rows.push([]);
    rows[generation].push(blob);
  });
  const widest = Math.max(1, ...rows.map((row) => row.length));
  const width = widest * (CARD_W + GAP);

  const spots = new Map();
  rows.forEach((row, generation) => {
    // Children sit under their parents: order a row by where the parents are.
    const under = (blob) => {
      const xs = blob.parents.filter((id) => spots.has(id)).map((id) => spots.get(id).x);
      return xs.length ? xs.reduce((sum, x) => sum + x, 0) / xs.length : Infinity;
    };
    const sorted = row.map((blob, i) => ({ blob, i, x: under(blob) }))
      .sort((p, q) => (p.x - q.x) || (p.i - q.i)).map((entry) => entry.blob);
    const ordered = withPartnersBeside(sorted, partners);
    const left = (width - ordered.length * (CARD_W + GAP)) / 2;
    ordered.forEach((blob, i) => {
      spots.set(blob.id, { blob, x: left + i * (CARD_W + GAP) + (CARD_W + GAP) / 2, y: TOP + generation * ROW });
    });
  });

  const lines = [];
  let k = 0;
  families.forEach((family) => {
    const [a, b] = family.parents.map((id) => spots.get(id));
    const kids = family.children.map((id) => spots.get(id));
    // Families that share a row hang from slightly different heights, so their lines stay apart.
    const busY = Math.min(...kids.map((kid) => kid.y)) - BUS - (k % 3) * 7;
    k += 1;
    let joinX = (a.x + b.x) / 2;
    let joinY;
    if (a.y === b.y) {
      joinY = a.y + PAIR_Y;
      lines.push([[a.x, joinY], [b.x, joinY]]);
    } else {
      // Parents from different generations: each drops to the bus on its own.
      joinY = busY;
      [a, b].forEach((parent) => lines.push([[parent.x, parent.y + CARD_H], [parent.x, busY]]));
      joinX = a.x;
    }
    lines.push([[joinX, joinY], [joinX, busY]]);
    const xs = kids.map((kid) => kid.x).concat([joinX]);
    if (a.y !== b.y) xs.push(b.x);
    lines.push([[Math.min(...xs), busY], [Math.max(...xs), busY]]);
    kids.forEach((kid) => lines.push([[kid.x, busY], [kid.x, kid.y]]));
  });

  // A dashed line with the band's name where each band starts, the first one included.
  const dividers = rows.map((row, generation) => generation)
    .filter((generation) => generation === 0 || bandName(generation) !== bandName(generation - 1))
    .map((generation) => ({ label: bandName(generation), y: TOP + generation * ROW - DIVIDER }));
  return { width, height: TOP + (rows.length - 1) * ROW + CARD_H + 10, spots: [...spots.values()], lines, dividers };
}

function drawLines(plan) {
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('class', 'tree-lines');
  svg.setAttribute('width', plan.width);
  svg.setAttribute('height', plan.height);
  svg.setAttribute('aria-hidden', 'true');
  plan.lines.forEach(([[x1, y1], [x2, y2]]) => {
    const line = document.createElementNS(SVG_NS, 'line');
    line.setAttribute('x1', x1); line.setAttribute('y1', y1);
    line.setAttribute('x2', x2); line.setAttribute('y2', y2);
    svg.appendChild(line);
  });
  return svg;
}

function card(spot) {
  const blob = spot.blob;
  const node = el(blob.alive ? 'button' : 'div', 'tree-blob' + (blob.alive ? '' : ' gone'));
  node.style.left = (spot.x - CARD_W / 2) + 'px';
  node.style.top = spot.y + 'px';
  const name = blob.name || 'A blob';
  const picture = el('span', 'tree-picture');
  // Drawn from numbers only. The drawing's frame is fixed, so a bigger size fills more of
  // the card; children still come out smaller than adults.
  const size = (window.BlobGod.SIZE_BY_STAGE[blob.life_stage] || 85) + 50;
  picture.innerHTML = window.BlobGod.svg(blob.genes, size);
  node.append(picture, el('span', 'tree-name', name), el('span', 'tree-note', note(blob)));
  if (blob.alive) {
    node.type = 'button';
    node.setAttribute('aria-label', 'Open ' + name);
    node.addEventListener('click', () => { if (pick) pick(blob.id); });
  } else {
    node.setAttribute('role', 'img');
    node.setAttribute('aria-label', name + ', gone');
  }
  return node;
}

function draw(blobs) {
  const plan = layout(blobs);
  const tree = el('div', 'tree');
  tree.style.width = plan.width + 'px';
  tree.style.height = plan.height + 'px';
  plan.dividers.forEach((divider) => {
    const line = el('div', 'tree-divider');
    line.style.top = divider.y + 'px';
    const label = el('span', 'tree-generation', divider.label);
    label.style.top = (divider.y - 20) + 'px';
    tree.append(line, label);
  });
  tree.appendChild(drawLines(plan));
  plan.spots.forEach((spot) => tree.appendChild(card(spot)));
  body.replaceChildren(tree);
}

function build() {
  dialog = el('dialog', 'popup family-tree');
  dialog.setAttribute('aria-labelledby', 'family-tree-title');
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  const close = el('button', 'close');
  close.type = 'button';
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = CLOSE_ICON;
  close.addEventListener('click', () => dialog.close());
  const title = el('h2', '', 'Family tree');
  title.id = 'family-tree-title';
  body = el('div', 'tree-scroll');
  dialog.append(close, title, body);
  document.body.appendChild(dialog);
}

async function open(options) {
  if (!dialog) build();
  pick = (options && options.onPick) || null;
  body.replaceChildren(el('p', 'card-line', 'Gathering the family…'));
  if (!dialog.open) dialog.showModal();
  try {
    const response = await fetch('/family', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(String(response.status));
    const answer = await response.json();
    draw(answer.blobs || []);
  } catch (error) {
    body.replaceChildren(el('p', 'card-line', 'The family tree could not load. Close it and try again.'));
  }
}

window.FamilyTree = { open, layout, bandName };
})();
