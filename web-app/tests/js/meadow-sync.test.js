// The Meadow follows blobs coming and going without reloading the page.
// Run with Node's own test runner, no packages needed: node --test web-app/tests/js/*.test.js
//
// Each test loads static/blob.js and static/meadow.js into a small fake page, puts the
// blobs at home on the stage with BlobGod.roam(), as base.html does, and then changes
// what the fake server's /meadow/state says. Time is mocked, so a refresh takes a moment.
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const BLOB = fs.readFileSync(path.join(__dirname, '../../static/blob.js'), 'utf8');
const MEADOW = fs.readFileSync(path.join(__dirname, '../../static/meadow.js'), 'utf8');
const REFRESH_MS = 5000; // meadow.js polls /meadow/state this often

// Just enough of a page element for blob.js and meadow.js: children, classes, data,
// style, attributes and listeners. querySelector finds blobs by data-blob-id.
class Element {
  constructor(tag) {
    this.tagName = tag;
    this.children = [];
    this.parent = null;
    this.dataset = {};
    this.attributes = {};
    this.listeners = {};
    this.textContent = '';
    const classes = new Set();
    this.classList = {
      add: (...names) => names.forEach((name) => classes.add(name)),
      remove: (...names) => names.forEach((name) => classes.delete(name)),
      contains: (name) => classes.has(name),
      toggle: (name, on) => { if (on === undefined ? !classes.has(name) : on) classes.add(name); else classes.delete(name); },
    };
    this.style = { setProperty(key, value) { this[key] = value; } };
  }
  set className(value) { String(value).split(/\s+/).filter(Boolean).forEach((name) => this.classList.add(name)); }
  set innerHTML(value) { this.html = value; }
  get firstChild() { return new Element('svg'); }
  get offsetWidth() { return 0; }
  get offsetHeight() { return 100; }
  getBoundingClientRect() { return { left: 0, bottom: 1000, width: 1000, height: 1000 }; }
  get isConnected() { return Boolean(this.parent); }
  setAttribute(key, value) { this.attributes[key] = value; }
  addEventListener(type, handler) { (this.listeners[type] = this.listeners[type] || []).push(handler); }
  fire(type, event = {}) { (this.listeners[type] || []).slice().forEach((handler) => handler(event)); }
  appendChild(child) { child.parent = this; this.children.push(child); return child; }
  append(...children) { children.forEach((child) => this.appendChild(child)); }
  replaceChildren() { this.children = []; }
  remove() {
    if (!this.parent) return;
    this.parent.children = this.parent.children.filter((child) => child !== this);
    this.parent = null;
  }
  closest() { return null; }
  querySelector(query) {
    if (query === '.blob-name') return this.find((one) => one !== this && one.classList.contains('blob-name'));
    const id = /data-blob-id="([^"]+)"/.exec(query);
    const notLeaving = query.includes(':not(.leaving)');
    return id ? this.children.find((child) => child.dataset.blobId === id[1]
      && !(notLeaving && child.classList.contains('leaving'))) || null : null;
  }
  click() { this.fire('click'); }
  blur() { this.blurred = true; }
  select() {}
  focus() {}
  find(test) {
    if (test(this)) return this;
    for (const child of this.children) { const found = child.find(test); if (found) return found; }
    return null;
  }
  showModal() { this.open = true; }
  close() { this.open = false; this.fire('close'); }
}

const card = (id, extra = {}) => ({ id, name: 'Blob ' + id, genes: {}, life_stage: 'adult', location: 'home', ...extra });

// The two lines under the stage, as home.html writes them.
const HINT = 'Click a blob to give it love. Drag it to move it. Right-click it to see its stats.';
const AWAY = 'Your blobs are all away from home.';

// A Meadow with the given cards and blobs at home. `still` turns on reduced motion.
// server.cards and server.home are what the next /meadow/state answers. Each number put in
// server.delays makes one read that long to come back, with the world as it was when asked.
function meadow(t, { cards, home, still = false, names = false }) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'] });
  const server = { cards: JSON.parse(JSON.stringify(cards)), home: home.slice(), delays: [] };
  const page = { reloads: 0, posts: [], opened: [] };
  const stage = new Element('main');
  if (names) stage.dataset.names = '';
  const body = new Element('body');
  const note = new Element('p');
  note.className = 'meadow-note hint';
  note.dataset.hint = HINT;
  note.dataset.away = AWAY;
  note.textContent = HINT;
  // The blob list behind the "4 / 8 blobs" chip, open, and the pills on the Map button.
  const roster = new Element('ul');
  const rosterDialog = new Element('dialog');
  rosterDialog.open = true;
  roster.closest = () => rosterDialog;
  const pills = new Element('div');
  // Listeners on the whole page, as a drag adds while a blob is held.
  const pageListeners = {};
  const fetch = async (url) => {
    if (url === '/meadow/state') {
      // The world has ended: not found, as own_world_or_404 answers. Or the login has
      // run out, and the fetch followed the redirect to the login page.
      if (server.gone) return { ok: false, status: 404, redirected: false };
      if (server.loggedOut) return { ok: true, status: 200, redirected: true, json: async () => { throw new Error('html'); } };
      const answer = JSON.parse(JSON.stringify({
        world: { love_pool: 50, love_cap: 100, living: Object.keys(server.cards).length, capacity: 8, deity_points: 0 },
        cards: server.cards,
        home: server.home,
      }));
      const delay = server.delays.shift();
      if (delay) await new Promise((done) => setTimeout(done, delay));
      return { ok: true, json: async () => answer };
    }
    page.posts.push(url);
    return { ok: false, status: 500 };
  };
  const context = {
    document: {
      hidden: false,
      body,
      activeElement: null,
      getElementById: (id) => (id === 'meadow-data'
        ? { textContent: JSON.stringify({ love_pool: 50, love_cap: 100, per_tap: 5, refill: {}, cards, home }) }
        : null),
      querySelector: (query) => {
        if (query === 'dialog[open]') return body.children.find((child) => child.open) || null;
        if (query === '.blob.dragging') return stage.children.find((child) => child.classList.contains('dragging')) || null;
        return ({ '.stage': stage, '.meadow-note': note, '[data-roster]': roster, '[data-map-pills]': pills })[query] || null;
      },
      addEventListener: (type, handler) => { (pageListeners[type] = pageListeners[type] || []).push(handler); },
      removeEventListener: (type, handler) => {
        pageListeners[type] = (pageListeners[type] || []).filter((one) => one !== handler);
      },
      createElement: (tag) => new Element(tag),
    },
    location: { reload: () => { page.reloads += 1; } },
    matchMedia: () => ({ matches: still }),
    innerWidth: 1200,
    BlobCard: { update() {}, open(id) { page.opened.push(id); } },
    ExpeditionMap: {
      update() {},
      counts: (all) => Object.values(all).reduce((found, one) => {
        const state = (one.trip || {}).state;
        if (state) found[state] = (found[state] || 0) + 1;
        return found;
      }, {}),
    },
    Actions: { run: async (url, body) => { page.posts.push(url + ' ' + JSON.stringify(body)); return { status: 'done' }; } },
    localStorage: { store: {}, getItem(key) { return this.store[key] || null; }, setItem(key, value) { this.store[key] = value; } },
    fetch, setTimeout, clearTimeout, setInterval, Date, JSON, Math, Object, Number, String, Promise, Error, Array, Set,
  };
  context.window = context;
  vm.createContext(context);
  vm.runInContext(BLOB, context);
  vm.runInContext(MEADOW, context);
  const atHome = home.map((id) => ({ id, name: cards[id].name, genes: {}, life_stage: 'adult' }));
  context.BlobGod.roam(stage, atHome, context.stageOptions);
  page.stage = stage;
  page.note = note;
  page.server = server;
  page.document = context.document;
  page.roster = roster;
  page.pills = pills;
  page.listening = (type) => (pageListeners[type] || []).length;
  page.firePage = (type, event) => (pageListeners[type] || []).slice().forEach((handler) => handler(event));
  page.refresh = () => context.Meadow.refresh();
  page.lostCards = () => body.children.filter((child) => child.classList.contains('lost-card'));
  page.nameCards = () => body.children.filter((child) => child.classList.contains('name-card'));
  page.data = context.Meadow.data;
  page.blob = (id) => stage.querySelector('.blob[data-blob-id="' + id + '"]');
  page.ids = () => stage.children.filter((child) => child.dataset.blobId).map((child) => child.dataset.blobId);
  return page;
}

// Move mocked time on in small steps, letting each step's promises settle.
async function wait(t, ms) {
  for (let passed = 0; passed < ms; passed += 50) {
    t.mock.timers.tick(50);
    for (let i = 0; i < 10; i += 1) await Promise.resolve();
  }
}

test('a blob that leaves on a trip fades off the stage and the others stay as they were', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b'), c: card('c') }, home: ['a', 'b', 'c'] });
  const a = page.blob('a');
  const c = page.blob('c');
  page.server.cards.b = card('b', { location: 'away', trip: { state: 'exploring' } });
  page.server.home = ['a', 'c'];
  await wait(t, REFRESH_MS + 100);
  assert.strictEqual(page.blob('b').classList.contains('leaving'), true);
  await wait(t, 500);
  assert.deepStrictEqual(page.ids(), ['a', 'c']);
  assert.strictEqual(page.blob('a'), a); // the same blobs, not drawn again
  assert.strictEqual(page.blob('c'), c);
  assert.strictEqual(page.data.cards.b.location, 'away'); // still a living blob, on the map
  assert.strictEqual(page.reloads, 0);
});

test('a blob born or come home pops onto the stage and can be tapped', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  const a = page.blob('a');
  page.server.cards.d = card('d', { life_stage: 'child' });
  page.server.home = ['a', 'd'];
  await wait(t, REFRESH_MS + 100);
  const d = page.blob('d');
  assert.ok(d, 'the newborn is on the stage');
  assert.strictEqual(d.classList.contains('arriving'), true);
  assert.strictEqual(page.data.cards.d.name, 'Blob d');
  await wait(t, 500);
  assert.strictEqual(d.classList.contains('arriving'), false);
  assert.strictEqual(page.blob('a'), a);
  d.click(); // the Meadow's own tap, given to a blob added after the page was drawn
  await wait(t, 100);
  assert.deepStrictEqual(page.posts.filter((url) => url.endsWith('/love')), ['/blobs/d/love']);
  assert.strictEqual(page.reloads, 0);
});

test('a blob that dies at home leaves the stage and its card goes', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  delete page.server.cards.b;
  page.server.home = ['a'];
  await wait(t, REFRESH_MS + 600);
  assert.deepStrictEqual(page.ids(), ['a']);
  assert.strictEqual('b' in page.data.cards, false);
  assert.strictEqual(page.reloads, 0);
});

test('the note under the stage follows whether any blob is home', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  page.server.cards.a = card('a', { location: 'away', trip: { state: 'waiting' } });
  page.server.home = [];
  await wait(t, REFRESH_MS + 600);
  assert.deepStrictEqual(page.ids(), []);
  assert.strictEqual(page.note.textContent, AWAY);
  assert.strictEqual(page.note.classList.contains('hint'), false);
  page.server.cards.a = card('a');
  page.server.home = ['a'];
  await wait(t, REFRESH_MS);
  assert.deepStrictEqual(page.ids(), ['a']);
  assert.strictEqual(page.note.textContent, HINT); // home.html's words, with the drag hint
  assert.strictEqual(page.note.classList.contains('hint'), true);
  assert.strictEqual(page.reloads, 0);
});

test('with reduced motion blobs come and go at once and nobody else moves', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b'), c: card('c') }, home: ['a', 'b', 'c'], still: true });
  const where = (id) => [page.blob(id).style.left, page.blob(id).style.bottom];
  const a = where('a');
  const c = where('c');
  delete page.server.cards.b;
  page.server.cards.e = card('e');
  page.server.home = ['a', 'c', 'e'];
  await wait(t, REFRESH_MS + 50);
  assert.deepStrictEqual(page.ids(), ['a', 'c', 'e']);
  assert.strictEqual(page.blob('e').classList.contains('arriving'), false);
  assert.deepStrictEqual(where('a'), a);
  assert.deepStrictEqual(where('c'), c);
  assert.strictEqual(page.reloads, 0);
});

test('a refresh with the same blobs touches nothing on the stage', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  const before = page.stage.children.slice();
  await wait(t, 3 * REFRESH_MS);
  assert.deepStrictEqual(page.stage.children, before);
  assert.strictEqual(page.reloads, 0);
});

test('a blob that grows old while the page is open is drawn as an elder in place', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  const a = page.blob('a');
  const b = page.blob('b');
  page.server.cards.a = card('a', { life_stage: 'elder' });
  await wait(t, REFRESH_MS + 100);
  assert.strictEqual(page.blob('a'), a); // the same blob, not taken off and put back
  assert.ok(a.classList.contains('stage-elder') && !a.classList.contains('stage-adult'));
  assert.ok(a.hopper.html.includes('class="spectacles"'));
  assert.ok(b.classList.contains('stage-adult')); // the others are left as they were
  assert.strictEqual(page.reloads, 0);
});

test('a blob that dies on a trip is told once, and its card goes', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b', { location: 'away', trip: { state: 'exploring' } }) }, home: ['a'] });
  delete page.server.cards.b;
  await wait(t, 3 * REFRESH_MS);
  assert.strictEqual(page.lostCards().length, 1);
  assert.strictEqual('b' in page.data.cards, false);
});

test('a late answer from before a blob died does not bring it back or tell its loss again', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b', { location: 'away', trip: { state: 'exploring' } }) }, home: ['a'] });
  await wait(t, REFRESH_MS - 100);
  page.server.delays = [3000]; // the next timed read is slow, and answers with b still alive
  await wait(t, 200);
  delete page.server.cards.b; // b dies on its trip
  page.refresh(); // a quicker read, as after an action, sees it first
  await wait(t, 100);
  assert.strictEqual(page.lostCards().length, 1);
  await wait(t, 3000 + 2 * REFRESH_MS); // the slow answer comes back, then more reads
  assert.strictEqual(page.lostCards().length, 1);
  assert.strictEqual('b' in page.data.cards, false);
});

test('a late answer from before a blob left does not put it back on the stage', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  await wait(t, REFRESH_MS - 100);
  page.server.delays = [3000];
  await wait(t, 200);
  page.server.cards.b = card('b', { location: 'away', trip: { state: 'exploring' } });
  page.server.home = ['a'];
  page.refresh();
  await wait(t, 600);
  assert.deepStrictEqual(page.ids(), ['a']);
  await wait(t, 3000);
  assert.deepStrictEqual(page.ids(), ['a']);
});

test('a blob that comes back while it is still fading out, then leaves again, leaves no copy behind', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  page.server.home = ['a'];
  await page.refresh();
  page.server.home = ['a', 'b'];
  await page.refresh();
  page.server.home = ['a'];
  await page.refresh();
  await wait(t, 600);
  assert.deepStrictEqual(page.ids(), ['a']);
});

test('a blob that leaves stops its wandering, drops a held press and the keyboard focus, and takes no Enter', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  const b = page.blob('b');
  const left = b.style.left;
  page.document.activeElement = b;
  b.listeners.pointerdown[0]({ button: 0 }); // a press starts, to open b's card in half a second
  page.server.home = ['a'];
  page.server.cards.b = card('b', { location: 'away', trip: { state: 'exploring' } });
  await page.refresh();
  assert.strictEqual(b.blurred, true);
  b.click(); // Enter on the fading blob
  await wait(t, 20000);
  assert.strictEqual(b.style.left, left); // no wander was started after it began to leave
  assert.deepStrictEqual(page.posts, []); // no love was sent
  assert.deepStrictEqual(page.opened, []); // and the held press did not open its card
  assert.strictEqual(b.isConnected, false);
});

test('a child born while the page is open is offered a name as it arrives, once', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  page.server.cards.d = card('d', { life_stage: 'child', named: false });
  page.server.home = ['a', 'd'];
  await wait(t, REFRESH_MS + 100);
  assert.ok(page.blob('d'), 'the newborn is on the stage');
  assert.strictEqual(page.nameCards().length, 1);
  page.nameCards()[0].close(); // "Later": the pop-up goes
  assert.strictEqual(page.nameCards().length, 0);
  await wait(t, 3 * REFRESH_MS);
  assert.strictEqual(page.nameCards().length, 0); // and the same child is not asked again
  assert.strictEqual(page.reloads, 0);
});

test('naming a child changes the name under it on the stage, without a reload', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), d: card('d', { life_stage: 'child', named: false }) }, home: ['a', 'd'], names: true });
  const d = page.blob('d');
  await wait(t, REFRESH_MS + 100); // the refresh offers the name pop-up
  const dialog = page.nameCards()[0];
  assert.ok(dialog, 'the name pop-up is open');
  dialog.find((one) => one.tagName === 'input').value = 'Pip';
  dialog.find((one) => one.textContent === 'Keep this name').click();
  await wait(t, 100);
  assert.strictEqual(page.blob('d'), d); // the same blob, not drawn again
  assert.strictEqual(d.querySelector('.blob-name').textContent, 'Pip');
  assert.strictEqual(d.attributes['aria-label'], 'Pip');
  await wait(t, 3 * REFRESH_MS);
  assert.strictEqual(page.reloads, 0);
});

// Press a blob, move it by `dx` pixels and let go, as a mouse does; then the click the
// browser sends after a press.
function drag(page, element, dx) {
  element.fire('pointerdown', { button: 0, pointerId: 1, clientX: 100, clientY: 900 });
  page.firePage('pointermove', { pointerId: 1, clientX: 100 + dx, clientY: 900 });
  page.firePage('pointerup', { pointerId: 1 });
  element.fire('pointerup');
  element.click();
}

test('a blob that arrives after the page was drawn can be dragged, and a drop gives no love', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  page.server.cards.e = card('e');
  page.server.home = ['a', 'e'];
  await wait(t, REFRESH_MS + 500);
  const e = page.blob('e');
  drag(page, e, 300);
  assert.strictEqual(e.style.left, '40.0%'); // the spot under the pointer, kept in the lane
  await wait(t, 1000);
  assert.deepStrictEqual(page.posts, []); // the drop was not a tap
  assert.deepStrictEqual(page.opened, []); // and not a held press
  assert.strictEqual(page.listening('pointermove'), 0);
});

test('a blob that leaves while it is being dragged is let go', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  const b = page.blob('b');
  b.fire('pointerdown', { button: 0, pointerId: 1, clientX: 100, clientY: 900 });
  page.firePage('pointermove', { pointerId: 1, clientX: 400, clientY: 900 });
  assert.strictEqual(b.classList.contains('dragging'), true);
  page.server.cards.b = card('b', { location: 'away', trip: { state: 'exploring' } });
  page.server.home = ['a'];
  await page.refresh();
  assert.strictEqual(page.listening('pointermove'), 0); // the page no longer follows the pointer
  assert.strictEqual(b.classList.contains('dragging'), false);
  await wait(t, 600);
  assert.deepStrictEqual(page.ids(), ['a']);
  assert.deepStrictEqual(page.opened, []);
});

test('a child born while a blob is being dragged is offered a name once it is put down', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  const a = page.blob('a');
  a.fire('pointerdown', { button: 0, pointerId: 1, clientX: 100, clientY: 900 });
  page.firePage('pointermove', { pointerId: 1, clientX: 400, clientY: 900 });
  page.server.cards.d = card('d', { life_stage: 'child', named: false });
  page.server.home = ['a', 'd'];
  await page.refresh();
  assert.strictEqual(page.nameCards().length, 0); // not in the middle of a drag
  page.firePage('pointerup', { pointerId: 1 });
  await page.refresh();
  assert.strictEqual(page.nameCards().length, 1);
});

test('closing one name pop-up offers the next unnamed child straight away', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  page.server.cards.c = card('c', { life_stage: 'child', named: false });
  page.server.cards.d = card('d', { life_stage: 'child', named: false });
  page.server.home = ['a', 'c', 'd'];
  await page.refresh();
  assert.strictEqual(page.nameCards().length, 1);
  const first = page.nameCards()[0];
  first.close(); // "Later"
  assert.strictEqual(page.nameCards().length, 1); // the other child, without waiting for a refresh
  assert.notStrictEqual(page.nameCards()[0], first);
});

test('a read asked before a name was given does not put the old name back', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), d: card('d', { life_stage: 'child', named: false }) }, home: ['a', 'd'], names: true });
  await page.refresh(); // offers the name pop-up
  const dialog = page.nameCards()[0];
  page.server.delays = [3000];
  page.refresh(); // a timed read leaves now, with the automatic name, and comes back late
  dialog.find((one) => one.tagName === 'input').value = 'Pip';
  dialog.find((one) => one.textContent === 'Keep this name').click();
  await wait(t, 100);
  page.server.cards.d = card('d', { life_stage: 'child', named: true, name: 'Pip' });
  await wait(t, 3500);
  assert.strictEqual(page.data.cards.d.name, 'Pip');
  assert.strictEqual(page.blob('d').querySelector('.blob-name').textContent, 'Pip');
});

test('the open blob list and the Map pills follow a blob leaving on a trip', async (t) => {
  const page = meadow(t, { cards: { a: card('a'), b: card('b') }, home: ['a', 'b'] });
  page.server.cards.b = card('b', { location: 'away', trip: { state: 'exploring' } });
  page.server.home = ['a'];
  await page.refresh();
  assert.strictEqual(page.roster.children.length, 2);
  assert.ok(page.roster.find((one) => one.textContent === 'Adult · Exploring'), 'the list says b is exploring');
  assert.strictEqual(page.pills.children.map((one) => one.textContent).join(), 'Exploring: 1');
});

test('when the world ends the page draws itself again, once, to offer a new world', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  page.server.gone = true;
  page.server.delays = [];
  await Promise.all([page.refresh(), page.refresh()]); // two reads on their way at once
  assert.strictEqual(page.reloads, 1);
  await wait(t, REFRESH_MS * 2 + 100); // the timer keeps asking until the page goes
  assert.strictEqual(page.reloads, 1);
});

test('a login that ran out is not taken for an ended world', async (t) => {
  const page = meadow(t, { cards: { a: card('a') }, home: ['a'] });
  page.server.loggedOut = true;
  await page.refresh();
  assert.strictEqual(page.reloads, 0);
  assert.deepStrictEqual(page.ids(), ['a']);
});
