/* The expedition map: a pop-up over the Meadow with one painted map per biome (game
   spec, section 12). It shows the way from the Meadow to the biome's three checkpoints
   and every blob that is out there as a token. It is where the player sends a blob,
   and where they choose for a blob that waits at a checkpoint.

   Before a blob sets off, a second pop-up lists what each checkpoint on its way
   recommends next to the blob's own stats, coloured green, gold or red, with a warning
   if the blob is tired or hurt. It is advice only: any blob may go.

   The blobs come from the Meadow's own data (window.Meadow.data.cards), which the page
   reads again every few seconds, so a token moves and a blob that arrives shows its
   buttons without a reload. How a token moves is for show and changes nothing.

   Use it from a page as window.ExpeditionMap, after actions.js, blob.js and deity.js:
     ExpeditionMap.open(blobId)   shows the map; with a blob, on that blob
     ExpeditionMap.update()       redraws the open map from the Meadow's latest data
     ExpeditionMap.counts(cards)  how many blobs are waiting, exploring and coming home

   Every name is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

// Where the route runs on each painting, in percent of its width and height: the
// Meadow, the start of the trail, then checkpoints 1, 2 and 3.
const ROUTE = [[7, 88], [17, 74], [30, 63], [55, 47], [80, 27]];
const STAT_NAMES = {
  strength: 'Strength', speed: 'Speed', health: 'Health', stamina: 'Stamina',
  evasion: 'Evasion', heat_resistance: 'Heat resistance', poison_resistance: 'Poison resistance',
  physical_resistance: 'Physical resistance', regen: 'Regen',
};
// Half the width of a checkpoint's painted clearing, in percent of the painting.
const CLEARING = 6;
const BADGES = { waiting: '!', exploring: '→', coming_home: '←' };
const STATES = { waiting: 'Waiting', exploring: 'Exploring', coming_home: 'Coming home' };

// The point a share `t` (0 to 1) of the way along a line through `points`.
function along(points, t) {
  const lengths = [];
  let total = 0;
  for (let i = 1; i < points.length; i += 1) {
    const length = Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]);
    lengths.push(length);
    total += length;
  }
  let left = Math.max(0, Math.min(1, t)) * total;
  for (let i = 0; i < lengths.length; i += 1) {
    if (left <= lengths[i] || i === lengths.length - 1) {
      const share = lengths[i] ? Math.min(1, left / lengths[i]) : 0;
      return [
        points[i][0] + share * (points[i + 1][0] - points[i][0]),
        points[i][1] + share * (points[i + 1][1] - points[i][1]),
      ];
    }
    left -= lengths[i];
  }
  return points[0];
}

// Where a blob's token sits for its trip: at its checkpoint while it waits, part of
// the way to the next one while it explores, and part of the way back while it walks home.
function tokenPoint(trip) {
  const here = Math.max(0, Math.min(3, trip.checkpoint || 0));
  const spot = (number) => ROUTE[number + 1];
  if (trip.state === 'exploring') {
    const next = Math.min(3, here + 1);
    const stretch = here === 0 ? [ROUTE[0], ROUTE[1], ROUTE[2]] : [spot(here), spot(next)];
    return along(stretch, trip.share || 0);
  }
  if (trip.state === 'coming_home') {
    return along(ROUTE.slice(0, here + 2).reverse(), trip.share || 0);
  }
  return here === 0 ? ROUTE[0] : spot(here);
}

// How far along the whole route a spot is, from 0 at the Meadow to 1 at checkpoint 3.
function routeShare(index) {
  const lengths = [0];
  for (let i = 1; i < ROUTE.length; i += 1) {
    lengths.push(lengths[i - 1] + Math.hypot(ROUTE[i][0] - ROUTE[i - 1][0], ROUTE[i][1] - ROUTE[i - 1][1]));
  }
  return lengths[Math.max(0, Math.min(ROUTE.length - 1, index))] / lengths[ROUTE.length - 1];
}

// What of a biome's trail the world has found. A checkpoint is found for good the
// first time any blob reaches it, and the trail to the next one is uncovered as far as
// a blob has walked it. `checkpoints` are the biome's, each with `reached`; `trips` are
// the trips of the blobs out there now. Returns how many checkpoints are found and how
// much of the route to draw, from 0 to 1.
function found(checkpoints, trips) {
  let reached = 0;
  (checkpoints || []).forEach((checkpoint) => {
    if (checkpoint.reached) reached = Math.max(reached, checkpoint.number);
  });
  (trips || []).forEach((trip) => { reached = Math.max(reached, Math.min(3, trip.checkpoint || 0)); });
  let trail = reached ? routeShare(reached + 1) : 0;
  (trips || []).forEach((trip) => {
    if (trip.state !== 'exploring') return;
    const here = Math.max(0, Math.min(3, trip.checkpoint || 0));
    if (here >= 3) return;
    const from = here === 0 ? 0 : routeShare(here + 1);
    const walked = Math.max(0, Math.min(1, trip.share || 0));
    trail = Math.max(trail, from + walked * (routeShare(here + 2) - from));
  });
  return { reached, trail };
}

// How much of the painting's width is uncovered, in percent from its left edge, for
// what `found` returned. The route only ever runs to the right, so everything left of
// its furthest found point is shown. A found checkpoint shows its whole clearing, and
// once the last one is found the whole painting is open.
function uncovered(seen) {
  if (!seen || seen.trail <= 0) return 0;
  if (seen.reached >= 3) return 100;
  const walked = along(ROUTE, Math.min(1, seen.trail))[0] + 1;
  return Math.max(walked, seen.reached ? ROUTE[seen.reached + 1][0] + CLEARING : 0);
}

// How many blobs are in each state, for the pills on the Map button.
function counts(cards) {
  const found = { waiting: 0, exploring: 0, coming_home: 0 };
  Object.values(cards || {}).forEach((card) => {
    if (card.trip && card.trip.state in found) found[card.trip.state] += 1;
  });
  return found;
}

const api = { along, tokenPoint, counts, found, uncovered, ROUTE };
if (typeof module !== 'undefined') module.exports = api;
if (typeof window === 'undefined') return;

const { el, run, about } = window.Actions;
const CLOSE_ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';

let dialog = null;
let tabs = null;
let stage = null;
let panel = null;
let biomes = null;   // from GET /expeditions/map
let biomeKey = null; // the biome whose map is shown
let selected = null; // the blob the panel is about, by id
let plan = null;     // the stats check for the selected blob, from GET /expeditions/plan
let planFor = '';    // what `plan` was fetched for, so it is fetched again when that changes
let picked = null;   // the checkpoint picked to send the selected blob to
let said = null;     // the engine's last words, shown in the panel

function button(className, text, onClick) {
  const node = el('button', className, text);
  node.type = 'button';
  node.addEventListener('click', onClick);
  return node;
}

function cards() { return (window.Meadow && window.Meadow.data.cards) || {}; }
function shop() { return (window.Meadow && window.Meadow.data.shop) || {}; }
function whole(value) { return Math.round(Number(value) || 0); }
function share(part, total) { return total > 0 ? Math.max(0, Math.min(1, part / total)) : 0; }
function percent(point) { return { left: point[0] + '%', top: point[1] + '%' }; }

function picture(card, className) {
  const node = el('span', className);
  node.innerHTML = window.BlobGod.svg(card.genes, 95); // drawn from numbers only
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

async function getJson(url) {
  try {
    const response = await fetch(url, { headers: { Accept: 'application/json' } });
    if (!response.ok) return null;
    return await response.json();
  } catch (error) {
    return null;
  }
}

function biome() { return (biomes || []).find((one) => one.key === biomeKey) || null; }

// The tabs: one per biome, a locked one marked so.

function drawTabs() {
  tabs.replaceChildren();
  (biomes || []).forEach((one) => {
    const tab = button('card-tab-button', one.name + (one.open ? '' : ' (locked)'), () => {
      biomeKey = one.key;
      const card = cards()[selected];
      if (card && card.trip && card.trip.biome !== one.key) selected = null;
      picked = null;
      forgetPlan();
      draw();
    });
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-selected', String(one.key === biomeKey));
    tabs.appendChild(tab);
  });
}

// The painting, the route over it, the checkpoints and the tokens.

// The trips of the blobs that are out in one biome.
function tripsIn(one) {
  return Object.values(cards()).filter((card) => card.trip && card.trip.biome === one.key).map((card) => card.trip);
}

// Only the trail the world has found shows: up to the furthest checkpoint any blob
// has reached, and on from there as far as a blob is walking right now. Each biome has
// a painting of the land alone and the trail as its own picture on top, which is cut
// off at that point.
function drawRoute(one) {
  const name = one.key.replace(/_/g, '-');
  stage.style.backgroundImage = 'url("/static/map-' + name + '-clean.jpg")';
  const trail = el('span', 'map-trail');
  trail.style.backgroundImage = 'url("/static/map-' + name + '-trail.png")';
  trail.setAttribute('aria-hidden', 'true');
  uncover(trail, one);
  return trail;
}

function uncover(trail, one) {
  const open = uncovered(found(one.checkpoints, tripsIn(one)));
  trail.style.clipPath = 'inset(0 ' + (100 - open) + '% 0 0)';
}

function drawStage() {
  const one = biome();
  stageShape = shape(false);
  stage.replaceChildren();
  if (!one) return;
  stage.setAttribute('aria-label', 'The map of the ' + one.name);
  stage.appendChild(drawRoute(one));

  const home = el('span', 'map-home', 'Meadow');
  Object.assign(home.style, percent(ROUTE[0]));
  stage.appendChild(home);

  const chosen = cards()[selected];
  const visits = (chosen && chosen.visits && chosen.visits[one.key]) || [];
  // A checkpoint no blob has reached yet is not on the map at all.
  const known = found(one.checkpoints, tripsIn(one)).reached;
  one.checkpoints.forEach((checkpoint) => {
    if (checkpoint.number > known) return;
    const node = el('span', 'map-node', String(checkpoint.number));
    Object.assign(node.style, percent(ROUTE[checkpoint.number + 1]));
    node.title = 'Checkpoint ' + checkpoint.number;
    const count = visits[checkpoint.number - 1] || 0;
    if (chosen && count) node.appendChild(el('span', 'map-visits', '×' + count));
    stage.appendChild(node);
  });

  Object.entries(cards()).forEach(([id, card]) => {
    if (!card.trip || card.trip.biome !== one.key) return;
    const moving = card.trip.state === 'waiting' ? '' : ' moving';
    const token = button('map-token' + moving + (id === selected ? ' chosen' : ''), undefined, () => select(id));
    token.dataset.blob = id;
    Object.assign(token.style, percent(tokenPoint(card.trip)));
    token.append(picture(card, 'map-token-picture'), el('span', 'map-token-name', card.name || 'A blob'));
    token.appendChild(el('span', 'map-badge ' + card.trip.state, BADGES[card.trip.state] || ''));
    token.setAttribute('aria-label', (card.name || 'A blob') + ', ' + STATES[card.trip.state].toLowerCase());
    stage.appendChild(token);
  });

  if (!one.open) stage.appendChild(lockedOverlay(one));
}

function lockedOverlay(one) {
  const cover = el('div', 'map-locked');
  const item = shop().open_biome || {};
  const line = el('p', 'deity-word');
  line.setAttribute('role', 'status');
  const unlock = button('btn primary', 'Unlock · ' + window.Deity.points(item.price || 0), async () => {
    unlock.disabled = true;
    const answer = await window.Deity.buy('open_biome', { biome: one.key }, (text, kind) => {
      line.textContent = text;
      line.dataset.kind = kind;
    });
    if (answer && answer.status === 'done') {
      biomes = (await getJson('/expeditions/map') || { biomes }).biomes;
      draw();
      return;
    }
    unlock.disabled = false;
  });
  cover.append(el('strong', '', 'The ' + one.name + ' is locked'), el('span', '', 'A second, harsher biome.'), unlock, line);
  return cover;
}

// The panel beside the map.

function chip(id, card) {
  const node = button('map-chip' + (id === selected ? ' chosen' : ''), undefined, () => select(id));
  node.append(picture(card, 'map-chip-picture'), el('span', '', card.name || 'A blob'));
  if (card.trip) {
    const badge = el('span', 'map-badge ' + card.trip.state, BADGES[card.trip.state] || '');
    badge.title = STATES[card.trip.state];
    node.appendChild(badge);
  }
  return node;
}

function chipList(entries, empty) {
  if (!entries.length) return el('p', 'card-line muted-ink', empty);
  const list = el('div', 'map-chips');
  entries.forEach(([id, card]) => list.appendChild(chip(id, card)));
  return list;
}

function listPanel(one) {
  const out = Object.entries(cards()).filter(([, card]) => card.trip && card.trip.biome === one.key);
  const parts = [el('h3', '', 'Out here'), chipList(out, 'No blob is out here right now.')];
  if (one.open) {
    const home = Object.entries(cards()).filter(([, card]) => card.location === 'home');
    parts.push(el('h3', '', 'Send a blob'), chipList(home, 'No blob is at home to send.'));
  }
  return parts;
}

function header(card) {
  const top = el('div', 'map-who');
  const words = el('div', 'card-who');
  words.append(
    el('strong', 'map-who-name', card.name || 'A blob'),
    button('rel-back', '← All blobs', () => select(null)),
  );
  top.append(picture(card, 'map-who-picture'), words);
  return top;
}

function wordLine() {
  const line = el('p', 'deity-word');
  line.setAttribute('role', 'status');
  if (said) { line.textContent = said[0]; line.dataset.kind = said[1]; }
  return line;
}

// What a trip pays the first time: deity points for each checkpoint on the way that
// no blob of this world has cleared yet.
function earns(count) {
  const pill = el('span', 'map-earns', '✦ +' + count);
  pill.title = 'New ground: ' + count + (count === 1 ? ' deity point' : ' deity points') + ' the first time a blob gets there';
  pill.setAttribute('aria-label', pill.title);
  return pill;
}

function sendPanel(card, one) {
  const parts = [header(card), el('h3', '', 'How far?')];
  if (!plan || !plan.destinations) {
    parts.push(el('p', 'card-line', plan === false ? 'The checkpoints could not load. Try again.' : 'Reading the trail…'));
    return parts;
  }
  const list = el('div', 'map-destinations');
  plan.destinations.forEach((place) => {
    const pick = button('map-destination' + (picked === place.checkpoint ? ' chosen' : ''), undefined, () => {
      picked = place.checkpoint;
      drawPanel();
      const again = panel.querySelector('.map-destination.chosen');
      if (again) again.focus();
    });
    pick.setAttribute('aria-pressed', String(picked === place.checkpoint));
    const note = place.allowed ? about(place.about_seconds) : 'Reach checkpoint ' + (place.checkpoint - 1) + ' first';
    pick.append(el('strong', '', 'Checkpoint ' + place.checkpoint), el('span', '', note));
    if (place.allowed && place.earns > 0) pick.appendChild(earns(place.earns));
    pick.disabled = !place.allowed;
    list.appendChild(pick);
  });
  parts.push(list);
  const note = picked > 1
    ? (card.name || 'It') + ' passes ' + (picked === 2 ? 'checkpoint 1' : 'checkpoints 1 and 2') + ' on the way without stopping. It cannot be called back while it travels.'
    : 'Once it sets off it cannot be called back until it reaches a checkpoint.';
  const go = button('btn primary', 'Check and send', () => openCheck(card, one, 'send'));
  go.disabled = !picked;
  parts.push(el('p', 'card-line', note), go, wordLine());
  return parts;
}

function outPanel(id, card) {
  const trip = card.trip;
  const stats = card.stats || {};
  const parts = [header(card)];
  let doing;
  if (trip.state === 'waiting') doing = 'Waiting at checkpoint ' + trip.checkpoint + ' for your choice.';
  else if (trip.state === 'exploring') doing = 'On its way to checkpoint ' + (trip.checkpoint + 1) + '. ' + sentence(about(trip.seconds_left)) + ' left. It cannot be called back.';
  else doing = 'Walking home. ' + sentence(about(trip.seconds_left)) + ' left.';
  parts.push(el('p', 'card-line', doing));
  const health = Number(stats.health) || 0;
  const stamina = Number(stats.stamina) || 0;
  parts.push(
    meter('Health', whole(card.health_now) + ' / ' + whole(health), share(card.health_now, health), '#8ed36b'),
    meter('Energy', whole(stamina - (Number(card.fatigue) || 0)) + ' / ' + whole(stamina), 1 - share(card.fatigue, stamina), '#7cc4f0'),
  );
  if (trip.state === 'waiting') {
    const onward = plan && plan.onward;
    if (onward && onward.next) {
      const keep = button('btn primary', 'Keep going to checkpoint ' + onward.next.checkpoint, () => openCheck(card, biome(), 'keep'));
      if (onward.next.earns > 0) keep.appendChild(earns(onward.next.earns));
      parts.push(keep);
    }
    const homeNote = onward && onward.home_seconds !== null && onward.home_seconds !== undefined ? ' · ' + about(onward.home_seconds) : '';
    parts.push(button('btn primary', 'Come home' + homeNote, () => choose(id, 'come_home')));
  }
  parts.push(button('btn deity-earn', 'See its stats', () => window.BlobCard.open(id, cards())), wordLine());
  return parts;
}

function sentence(text) { return text.charAt(0).toUpperCase() + text.slice(1); }

function drawPanel() {
  const one = biome();
  panelShape = shape(true);
  if (!one) { panel.replaceChildren(el('p', 'card-line', 'The map could not load. Close it and try again.')); return; }
  const card = cards()[selected];
  let parts;
  if (!card) parts = listPanel(one);
  else if (card.trip) parts = outPanel(selected, card);
  else if (card.location === 'home' && one.open) parts = sendPanel(card, one);
  else parts = listPanel(one);
  panel.replaceChildren(...parts);
}

// The stats check is read again whenever the blob, its place or the biome changes.
async function readPlan() {
  const card = cards()[selected];
  const one = biome();
  if (!card || !one) { plan = null; planFor = ''; return; }
  const waiting = card.trip && card.trip.state === 'waiting';
  if (card.trip && !waiting) { plan = null; planFor = ''; return; }
  const key = [selected, waiting ? 'onward:' + card.trip.checkpoint : one.key].join('|');
  if (key === planFor) return;
  planFor = key;
  plan = null;
  const url = '/expeditions/plan/' + selected + (waiting ? '' : '?biome=' + encodeURIComponent(one.key));
  const answer = await getJson(url);
  if (planFor !== key) return; // the player moved on meanwhile
  plan = answer || false;
  if (!answer) planFor = ''; // read again on the next round
  drawPanel();
}

function draw() {
  drawTabs();
  drawStage();
  drawPanel();
  readPlan();
}

// The stats check belongs to one blob in one place: forget it when either changes.
function forgetPlan() {
  plan = null;
  planFor = '';
}

function select(id) {
  selected = id;
  picked = null;
  said = null;
  forgetPlan();
  const card = cards()[id];
  if (card && card.trip && card.trip.biome) biomeKey = card.trip.biome;
  draw();
}

// The stats check before a blob sets off.

let check = null;

function checkRow(row, name) {
  const line = el('tr');
  const has = row.has === null || row.has === undefined ? 'None' : String(whole(row.has));
  const mark = { green: '▲', gold: '▾', red: '▼' }[row.colour] || '';
  const pill = el('span', 'check-pill ' + row.colour, has + ' ' + mark);
  const words = { green: 'meets it', gold: 'somewhat below', red: 'well below' }[row.colour] || '';
  pill.setAttribute('aria-label', name + ' has ' + has + ', ' + words);
  const cell = el('td');
  cell.appendChild(pill);
  line.append(el('th', '', STAT_NAMES[row.key] || row.key), el('td', '', String(whole(row.recommended))), cell);
  line.firstChild.setAttribute('scope', 'row');
  return line;
}

function checkTable(place, name) {
  const table = el('table', 'check-table');
  const head = el('tr');
  ['Stat', 'Recommended', name + ' has'].forEach((text) => {
    const cell = el('th', '', text);
    cell.setAttribute('scope', 'col');
    head.appendChild(cell);
  });
  const top = el('thead');
  top.appendChild(head);
  const rows = el('tbody');
  place.check.forEach((row) => rows.appendChild(checkRow(row, name)));
  table.append(top, rows);
  return table;
}

// What the three marks in the table mean, as on the design canvas.
function checkLegend() {
  const legend = el('p', 'check-legend');
  [['green', '▲', 'At or above'], ['gold', '▾', 'A little under'], ['red', '▼', 'Far under']].forEach(([colour, mark, words]) => {
    const item = el('span');
    const pill = el('span', 'check-pill ' + colour, mark);
    pill.setAttribute('aria-hidden', 'true');
    item.append(pill, document.createTextNode(' ' + words));
    legend.appendChild(item);
  });
  return legend;
}

function openCheck(card, one, kind) {
  const name = card.name || 'This blob';
  if (!plan || (kind === 'send' ? !plan.destinations : !plan.onward)) return;
  const place = kind === 'send'
    ? plan.destinations.find((item) => item.checkpoint === picked)
    : plan.onward.next;
  if (!place) return;
  if (!check) {
    check = el('dialog', 'popup stats-check');
    check.setAttribute('aria-labelledby', 'stats-check-title');
    check.addEventListener('click', (event) => { if (event.target === check) check.close(); });
    document.body.appendChild(check);
  }
  const close = button('close', undefined, () => check.close());
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = CLOSE_ICON;
  const title = el('h2', '', 'Checkpoint ' + place.checkpoint + ' of the ' + one.name);
  title.id = 'stats-check-title';

  // A blob sent past a checkpoint faces it too, so every checkpoint on the way is
  // listed (game spec, section 12), the one it is heading for first.
  const faced = kind === 'send'
    ? plan.destinations.filter((item) => item.checkpoint <= place.checkpoint).reverse()
    : [place];
  const parts = [close, title];
  faced.forEach((one) => {
    if (faced.length > 1) {
      parts.push(el('h3', 'check-heading', one === place
        ? 'Checkpoint ' + one.checkpoint + ', where it stops'
        : 'Checkpoint ' + one.checkpoint + ', on the way'));
    }
    parts.push(checkTable(one, name));
  });
  parts.push(checkLegend());
  if (plan.tired) parts.push(el('p', 'check-warning', name + ' is tired. A tired blob is more likely to die and takes more damage.'));
  if (plan.hurt) parts.push(el('p', 'check-warning', name + ' is hurt. Damage comes off the health it has left.'));
  parts.push(el('p', 'card-line muted-ink', 'This is advice only. Any blob may go, and the colours promise nothing.'));
  const go = button('btn primary', kind === 'send' ? 'Send ' + name : 'Keep going', () => {
    check.close();
    if (kind === 'send') send(selected, one.key, place.checkpoint);
    else choose(selected, 'keep_going');
  });
  const back = button('btn deity-earn', 'Not yet', () => check.close());
  const row = el('div', 'button-row');
  row.append(go, back);
  parts.push(row);
  check.replaceChildren(...parts);
  if (!check.open) check.showModal();
}

// The two requests. The Meadow's data is read again as soon as the engine answers.

function say(text, kind) {
  said = [text, kind];
  drawPanel();
}

async function send(id, key, checkpoint) {
  const answer = await run('/expeditions/send', { blob_id: id, biome: key, checkpoint }, say);
  if (answer && answer.status === 'done') {
    said = null;
    picked = null;
    await window.Meadow.refresh();
    draw();
  }
}

async function choose(id, choice) {
  const answer = await run('/expeditions/choice', { blob_id: id, choice }, say);
  if (answer && answer.status === 'done') {
    said = null;
    planFor = '';
    await window.Meadow.refresh();
    draw();
  }
}

function build() {
  dialog = el('dialog', 'popup expedition-map');
  dialog.setAttribute('aria-labelledby', 'map-title');
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  const close = button('close', undefined, () => dialog.close());
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = CLOSE_ICON;
  const title = el('h2', '', 'Expedition map');
  title.id = 'map-title';
  tabs = el('div', 'card-tabs');
  tabs.setAttribute('role', 'tablist');
  const head = el('div', 'map-head');
  head.append(title, tabs);
  stage = el('div', 'map-stage');
  stage.setAttribute('role', 'group');
  panel = el('div', 'map-panel');
  const body = el('div', 'map-body');
  body.append(stage, panel);
  dialog.append(close, head, body);
  document.body.appendChild(dialog);
}

async function open(blobId) {
  if (!dialog) build();
  selected = blobId && cards()[blobId] ? blobId : null;
  picked = null;
  said = null;
  planFor = '';
  if (!dialog.open) dialog.showModal();
  if (!biomes) {
    panel.replaceChildren(el('p', 'card-line', 'Unrolling the map…'));
    const answer = await getJson('/expeditions/map');
    biomes = answer ? answer.biomes : null;
  } else {
    // Checkpoints cleared since the map was last open show as reached.
    getJson('/expeditions/map').then((answer) => { if (answer) { biomes = answer.biomes; if (dialog.open) draw(); } });
  }
  const card = cards()[selected];
  if (card && card.trip && card.trip.biome) biomeKey = card.trip.biome;
  if (!biomeKey && biomes && biomes.length) biomeKey = biomes[0].key;
  draw();
}

// What the map shows, as text: when it is the same as last time nothing is redrawn,
// so a button the player is about to press, or has focus on, stays where it is.
function shape(withTime) {
  return JSON.stringify(Object.entries(cards()).map(([id, card]) => [
    id, card.location, card.trip && [card.trip.state, card.trip.biome, card.trip.checkpoint],
    withTime && id === selected && [whole(card.health_now), whole(card.fatigue), card.trip && about(card.trip.seconds_left)],
  ]));
}
let stageShape = '';
let panelShape = '';

function update() {
  if (!dialog || !dialog.open) return;
  if (selected && !cards()[selected]) selected = null; // it died, or the world moved on
  if (shape(false) !== stageShape) {
    drawStage();
    // A blob arrived, left or died: read again which checkpoints the world has found.
    getJson('/expeditions/map').then((answer) => {
      if (answer) { biomes = answer.biomes; if (dialog.open) { drawTabs(); drawStage(); } }
    });
  } else {
    // Only the tokens move, and the trail grows behind the one that walks furthest.
    stage.querySelectorAll('.map-token').forEach((token) => {
      const card = cards()[token.dataset.blob];
      if (card && card.trip) Object.assign(token.style, percent(tokenPoint(card.trip)));
    });
    const one = biome();
    const cover = stage.querySelector('.map-trail');
    if (one && cover) uncover(cover, one);
  }
  if (shape(true) !== panelShape) drawPanel();
  readPlan();
}

window.ExpeditionMap = { open, update, counts };
})();
