// Friends visiting each other in the Meadow, with golden butterflies (activities.js).
// Run with Node's own test runner: node --test web-app/tests/js/*.test.js
//
// activities.js runs in a small fake page: a stage with blobs, the cards meadow.js would
// hold, and a stand-in for blob.js's walkTo. Time and chance are both fixed, so a turn
// always picks a visit and the second blob is the one that walks over.
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ACTIVITIES = fs.readFileSync(path.join(__dirname, '../../static/activities.js'), 'utf8');
const WALK_MS = 2400;

// Just enough of an element: classes that tell observers when they change, data, style,
// children and text.
class Element {
  constructor(tag, page) {
    this.tagName = tag;
    this.page = page;
    this.children = [];
    this.parent = null;
    this.dataset = {};
    this.attributes = {};
    this.textContent = '';
    this.style = { setProperty(key, value) { this[key] = value; } };
    const classes = new Set();
    const changed = () => page.observers.filter((one) => one.targets.includes(this)).forEach((one) => one.callback());
    this.classList = {
      add: (...names) => { names.forEach((name) => classes.add(name)); changed(); },
      remove: (...names) => { names.forEach((name) => classes.delete(name)); changed(); },
      contains: (name) => classes.has(name),
      [Symbol.iterator]: () => classes.values(),
    };
  }
  set className(value) { String(value).split(/\s+/).filter(Boolean).forEach((name) => this.classList.add(name)); }
  set innerHTML(value) { this.html = value; }
  get firstChild() { const child = new Element('svg', this.page); child.html = this.html; return child; }
  get isConnected() { return Boolean(this.parent); }
  setAttribute(key, value) { this.attributes[key] = value; }
  appendChild(child) { child.parent = this; this.children.push(child); return child; }
  remove() {
    if (!this.parent) return;
    this.parent.children = this.parent.children.filter((child) => child !== this);
    this.parent = null;
  }
  querySelectorAll(query) { return this.all((one) => one.classList.contains(query.slice(1))); }
  querySelector(query) { return this.querySelectorAll(query)[0] || null; }
  all(test) {
    const found = [];
    const walk = (one) => one.children.forEach((child) => { if (test(child)) found.push(child); walk(child); });
    walk(this);
    return found;
  }
}

// A Meadow with blobs a (Pip) and b (Mo) standing still, friends of the given tier.
function meadow(t, tier) {
  t.mock.timers.enable({ apis: ['setTimeout', 'Date'] });
  const page = { observers: [], walks: [] };
  const stage = new Element('main', page);
  stage.className = 'stage meadow';
  const blob = (id, left) => {
    const element = new Element('div', page);
    element.className = 'blob';
    element.dataset.blobId = id;
    element.style.left = left;
    element.style.bottom = '10';
    return stage.appendChild(element);
  };
  const a = blob('a', '20');
  const b = blob('b', '60');
  const cards = {
    a: { name: 'Pip', friends: { b: tier } },
    b: { name: 'Mo', friends: { a: tier } },
  };
  class MutationObserver {
    constructor(callback) { this.callback = callback; this.targets = []; page.observers.push(this); }
    observe(target) { this.targets.push(target); }
    disconnect() { page.observers = page.observers.filter((one) => one !== this); }
  }
  const body = new Element('body', page);
  const context = {
    document: {
      hidden: false,
      body,
      getElementById: (id) => body.all((one) => one.html && one.html.includes(`id="${id}"`))[0] || null,
      querySelector: (query) => {
        if (query === '.stage') return stage;
        if (query === '.blob-bubble') return stage.all((one) => one.classList.contains('blob-bubble'))[0] || null;
        return null;
      },
      createElement: (tag) => new Element(tag, page),
    },
    matchMedia: () => ({ matches: false }),
    Meadow: { data: { cards } },
    // blob.js's walkTo: the visitor walks for a while, then stands beside its friend.
    BlobGod: {
      walkTo(element, _stage, friend) {
        page.walks.push([element.dataset.blobId, friend.dataset.blobId]);
        element.classList.add('walking');
        setTimeout(() => element.classList.remove('walking'), WALK_MS);
        return WALK_MS;
      },
    },
    MutationObserver,
    Math: Object.assign(Object.create(Math), { random: () => 0.6 }),
    setTimeout, clearTimeout, Date, Array, Object, String, Number, Set,
  };
  context.window = context;
  vm.createContext(context);
  vm.runInContext(ACTIVITIES, context);
  page.stage = stage;
  page.body = body;
  page.a = a;
  page.b = b;
  page.cards = cards;
  page.swarm = () => stage.children.find((one) => one.classList.contains('butterflies')) || null;
  page.bubble = () => stage.all((one) => one.classList.contains('blob-bubble'))[0] || null;
  return page;
}

// Move mocked time on in small steps.
function wait(t, ms) {
  for (let passed = 0; passed < ms; passed += 50) t.mock.timers.tick(50);
}

// The first turn comes within 3 seconds; the visitor then walks over.
const FIRST_TURN_MS = 3000;

test('a blob walks over to its best friend, they play, and three golden butterflies come', (t) => {
  const page = meadow(t, 'best_friends');
  wait(t, FIRST_TURN_MS);
  assert.deepStrictEqual(page.walks, [['b', 'a']]); // Mo walks over to Pip
  assert.ok(page.a.classList.contains('together') && page.b.classList.contains('together'));
  assert.strictEqual(page.swarm(), null); // no butterflies before Mo gets there
  wait(t, WALK_MS + 200);
  assert.ok(page.a.classList.contains('playing') && page.b.classList.contains('playing'));
  const swarm = page.swarm();
  assert.ok(swarm.classList.contains('best'));
  assert.strictEqual(swarm.children.length, 3);
  assert.strictEqual(swarm.style.left, '40.0%'); // between the two
  assert.strictEqual(swarm.attributes['aria-hidden'], 'true');
  assert.ok(page.bubble().textContent.includes('Pip'), page.bubble().textContent);
  assert.strictEqual(page.bubble().parent, page.b);
  // The wings' gradient is on the page once, not once for each butterfly.
  assert.strictEqual(page.body.children.length, 1);
  assert.ok(page.body.children[0].html.includes('id="gold-wing"'));
  swarm.children.forEach((one) => assert.ok(!one.html.includes('<linearGradient')));
});

test('a blob waiting for its friend to walk over is not picked for anything else', (t) => {
  const page = meadow(t, 'best_friends');
  wait(t, FIRST_TURN_MS);
  assert.ok(page.a.classList.contains('together') && !page.a.classList.contains('playing'));
  wait(t, 2000); // more turns while Mo walks
  assert.ok(!page.a.classList.contains('resting'));
  assert.deepStrictEqual(page.walks, [['b', 'a']]);
});

test('close friends get two butterflies, plain friends play with none', (t) => {
  const close = meadow(t, 'close_friends');
  wait(t, FIRST_TURN_MS + WALK_MS + 200);
  assert.strictEqual(close.swarm().children.length, 2);
  assert.ok(!close.swarm().classList.contains('best'));
  t.mock.timers.reset();
  const plain = meadow(t, 'friends');
  wait(t, FIRST_TURN_MS + WALK_MS + 200);
  assert.ok(plain.a.classList.contains('playing') && plain.b.classList.contains('playing'));
  assert.strictEqual(plain.swarm(), null);
});

test('blobs that are only acquaintances never visit each other', (t) => {
  const page = meadow(t, 'acquaintances');
  wait(t, FIRST_TURN_MS + WALK_MS + 200);
  assert.deepStrictEqual(page.walks, []);
  assert.ok(!page.a.classList.contains('together') && !page.b.classList.contains('together'));
});

test('the visit ends after a while: classes gone, and the butterflies fade away', (t) => {
  const page = meadow(t, 'best_friends');
  wait(t, FIRST_TURN_MS + WALK_MS + 200);
  const swarm = page.swarm();
  wait(t, 7600);
  assert.ok(!page.a.classList.contains('together') && !page.b.classList.contains('together'));
  assert.ok(!page.a.classList.contains('playing') && !page.b.classList.contains('playing'));
  assert.strictEqual(page.a.dataset.friendName, undefined);
  assert.ok(swarm.classList.contains('leaving') || !swarm.isConnected);
  wait(t, 800);
  assert.ok(!swarm.isConnected);
});

test('picking up either blob ends the visit for both at once', (t) => {
  const page = meadow(t, 'close_friends');
  wait(t, FIRST_TURN_MS + WALK_MS + 200);
  const swarm = page.swarm();
  page.a.classList.add('dragging');
  assert.ok(!page.a.classList.contains('together') && !page.b.classList.contains('together'));
  assert.ok(swarm.classList.contains('leaving'));
});

test('the friend leaving while the visitor walks over calls the visit off, with no butterflies', (t) => {
  const page = meadow(t, 'best_friends');
  wait(t, FIRST_TURN_MS);
  page.a.classList.add('leaving'); // Pip goes off on a trip, or dies
  assert.ok(!page.b.classList.contains('together'));
  wait(t, WALK_MS + 400);
  assert.strictEqual(page.swarm(), null);
  assert.ok(!page.b.classList.contains('playing'));
});

test("the visitor's own walk over does not end the visit, but a click's hop does", (t) => {
  const page = meadow(t, 'friends');
  wait(t, FIRST_TURN_MS + 500); // Mo is walking
  assert.ok(page.b.classList.contains('walking') && page.b.classList.contains('together'));
  wait(t, WALK_MS);
  assert.ok(page.b.classList.contains('playing'));
  page.a.classList.add('hop');
  assert.ok(!page.a.classList.contains('together') && !page.b.classList.contains('playing'));
});
