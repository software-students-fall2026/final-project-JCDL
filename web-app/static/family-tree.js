/* The family tree pop-up, opened from the Family button on the Meadow. It follows the
   Family tree screen in the design canvas: every blob ever in the world, one row per
   generation with the founders on top, ink lines from each pair of parents down to
   their children, and a dashed line with the band's name where each band of
   generations starts. Dead blobs are greyed out and faded.

   Use it from a page as window.FamilyTree, after blob.js:
     FamilyTree.open(options)   fetches /family and shows the tree. A click on a blob
                                greys out all but it and its parents; a second click
                                on a living blob calls options.onPick(id)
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
const HINT = 'Click a blob to see its parents.';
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

  // Each child's own path up to its parents, so a click can light it up alone.
  const lines = [];
  const paths = new Map();
  let k = 0;
  families.forEach((family) => {
    const [a, b] = family.parents.map((id) => spots.get(id));
    const kids = family.children.map((id) => spots.get(id));
    // Families that share a row hang from slightly different heights, so their lines stay apart.
    const busY = Math.min(...kids.map((kid) => kid.y)) - BUS - (k % 3) * 7;
    k += 1;
    const joinX = (a.x + b.x) / 2;
    const trunk = [];
    let joinY;
    if (a.y === b.y) {
      joinY = a.y + PAIR_Y;
      trunk.push([[a.x, joinY], [b.x, joinY]]);
    } else {
      // Parents from different generations, like a wild blob and its mate: both drop to a
      // line just under the lower one's row, so the pair is joined before the children.
      const lower = a.y > b.y ? a : b;
      joinY = lower.y + CARD_H + 14;
      [a, b].forEach((parent) => trunk.push([[parent.x, parent.y + CARD_H], [parent.x, joinY]]));
      trunk.push([[Math.min(a.x, b.x), joinY], [Math.max(a.x, b.x), joinY]]);
    }
    trunk.push([[joinX, joinY], [joinX, busY]]);
    const xs = kids.map((kid) => kid.x).concat([joinX]);
    lines.push(...trunk, [[Math.min(...xs), busY], [Math.max(...xs), busY]]);
    kids.forEach((kid) => {
      const drop = [[kid.x, busY], [kid.x, kid.y]];
      lines.push(drop);
      paths.set(kid.blob.id, { parents: family.parents, lines: [...trunk, [[joinX, busY], [kid.x, busY]], drop] });
    });
  });

  // A dashed line with the band's name where each band starts, the first one included.
  const dividers = rows.map((row, generation) => generation)
    .filter((generation) => generation === 0 || bandName(generation) !== bandName(generation - 1))
    .map((generation) => ({ label: bandName(generation), y: TOP + generation * ROW - DIVIDER }));
  return { width, height: TOP + (rows.length - 1) * ROW + CARD_H + 10, spots: [...spots.values()], lines, paths, dividers };
}

function drawLines(plan, lines, className) {
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('class', 'tree-lines ' + className);
  svg.setAttribute('width', plan.width);
  svg.setAttribute('height', plan.height);
  svg.setAttribute('aria-hidden', 'true');
  lines.forEach(([[x1, y1], [x2, y2]]) => {
    const line = document.createElementNS(SVG_NS, 'line');
    line.setAttribute('x1', x1); line.setAttribute('y1', y1);
    line.setAttribute('x2', x2); line.setAttribute('y2', y2);
    svg.appendChild(line);
  });
  return svg;
}

function card(spot, choose) {
  const blob = spot.blob;
  const node = el('button', 'tree-blob' + (blob.alive ? '' : ' gone'));
  node.type = 'button';
  node.dataset.id = blob.id;
  node.style.left = (spot.x - CARD_W / 2) + 'px';
  node.style.top = spot.y + 'px';
  const name = blob.name || 'A blob';
  const picture = el('span', 'tree-picture');
  // Drawn from numbers only. The drawing's frame is fixed, so a bigger size fills more of
  // the card; children still come out smaller than adults.
  const size = (window.BlobGod.SIZE_BY_STAGE[blob.life_stage] || 85) + 50;
  picture.innerHTML = window.BlobGod.svg(blob.genes, size);
  node.append(picture, el('span', 'tree-name', name), el('span', 'tree-note', note(blob)));
  node.setAttribute('aria-label', 'Show the parents of ' + name + (blob.alive ? '' : ', gone'));
  node.setAttribute('aria-pressed', 'false');
  node.addEventListener('click', (event) => { event.stopPropagation(); choose(blob); });
  return node;
}

function names(ids, plan) {
  const byId = new Map(plan.spots.map((spot) => [spot.blob.id, spot.blob.name || 'a blob']));
  return ids.map((id) => byId.get(id)).join(' and ');
}

// What the line under the title says about the chosen blob.
function hintFor(blob, plan) {
  const name = blob.name || 'This blob';
  const path = plan.paths.get(blob.id);
  const parents = path ? name + "'s parents are " + names(path.parents, plan) + '.'
    : name + (blob.origin === 'wild' ? ' came from the wild, so it has no parents here.' : ' is a Primordial, so it has no parents.');
  return parents + (blob.alive && pick ? ' Click ' + name + ' again to open it.' : '');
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
  let lit = drawLines(plan, [], 'lit');
  tree.append(drawLines(plan, plan.lines, 'all'), lit);

  // Clicking a blob greys out everything but it, its parents and the line between them.
  // Clicking it again opens its card; clicking anywhere else in the tree lets go.
  let chosen = null;
  const choose = (blob) => {
    if (blob && chosen === blob.id) {
      if (blob.alive && pick) pick(blob.id);
      return;
    }
    chosen = blob ? blob.id : null;
    const path = blob ? plan.paths.get(blob.id) : null;
    const keep = new Set(blob ? [blob.id, ...(path ? path.parents : [])] : []);
    tree.classList.toggle('focus', Boolean(blob));
    tree.querySelectorAll('.tree-blob').forEach((node) => {
      node.classList.toggle('lit', keep.has(node.dataset.id));
      node.setAttribute('aria-pressed', String(node.dataset.id === chosen));
    });
    const next = drawLines(plan, path ? path.lines : [], 'lit');
    lit.replaceWith(next);
    lit = next;
    hint.textContent = blob ? hintFor(blob, plan) : HINT;
  };
  tree.addEventListener('click', () => { if (chosen) choose(null); });
  plan.spots.forEach((spot) => tree.appendChild(card(spot, choose)));
  const hint = el('p', 'tree-hint', HINT);
  hint.setAttribute('aria-live', 'polite');
  body.replaceChildren(hint, tree);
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
  const title = el('h2', '', 'Blob Tree');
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
