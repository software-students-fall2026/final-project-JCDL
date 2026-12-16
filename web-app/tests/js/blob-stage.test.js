// Blobs on the stage by life stage, growing up in place, and walking over to a friend
// (blob.js). Run with Node's own test runner: node --test web-app/tests/js/*.test.js
//
// blob.js runs in a small fake page with a stage 1000 pixels wide. Time is mocked.
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const BLOB = fs.readFileSync(path.join(__dirname, '../../static/blob.js'), 'utf8');
const WALK_MS = 2400;

class Element {
  constructor(tag) {
    this.tagName = tag;
    this.children = [];
    this.parent = null;
    this.dataset = {};
    this.attributes = {};
    this.listeners = {};
    this.html = '';
    this.textContent = '';
    this.width = 0;
    const classes = new Set();
    this.classList = {
      add: (...names) => names.forEach((name) => classes.add(name)),
      remove: (...names) => names.forEach((name) => classes.delete(name)),
      contains: (name) => classes.has(name),
      list: () => [...classes].sort(),
    };
    this.style = { setProperty(key, value) { this[key] = value; } };
  }
  set className(value) { String(value).split(/\s+/).filter(Boolean).forEach((name) => this.classList.add(name)); }
  set innerHTML(value) { this.html = value; }
  get innerHTML() { return this.html; }
  get firstChild() { const child = new Element('svg'); child.html = this.html; return child; }
  get offsetWidth() { return this.width; }
  get offsetHeight() { return 100; }
  getBoundingClientRect() { return { left: 0, bottom: 1000, width: 1000, height: 1000 }; }
  setAttribute(key, value) { this.attributes[key] = value; }
  addEventListener(type, handler) { (this.listeners[type] = this.listeners[type] || []).push(handler); }
  appendChild(child) { child.parent = this; this.children.push(child); return child; }
  remove() {
    if (!this.parent) return;
    this.parent.children = this.parent.children.filter((child) => child !== this);
    this.parent = null;
  }
  querySelector(query) {
    const name = query.replace('.', '');
    return this.children.find((child) => child.classList.contains(name)) || null;
  }
  blur() {}
}

// A stage on a wide page, its lane the Meadow's middle one (18 to 76 across, 14 to 52 up).
function page(t) {
  t.mock.timers.enable({ apis: ['setTimeout', 'Date'] });
  const body = new Element('body');
  const stage = new Element('main');
  stage.dataset.lane = 'middle';
  stage.dataset.names = '';
  const context = {
    document: {
      hidden: false,
      body,
      activeElement: null,
      getElementById: (id) => body.children.find((one) => one.html.includes(`id="${id}"`)) || null,
      createElement: (tag) => new Element(tag),
      addEventListener() {},
      removeEventListener() {},
    },
    matchMedia: () => ({ matches: false }),
    innerWidth: 1400,
    setTimeout, clearTimeout, Date, Math, JSON, Object, Array, String, Number, Set,
  };
  context.window = context;
  vm.createContext(context);
  vm.runInContext(BLOB, context);
  return { BlobGod: context.BlobGod, stage };
}

function wait(t, ms) {
  for (let passed = 0; passed < ms; passed += 50) t.mock.timers.tick(50);
}

// As in a real visit (activities.js), the pair is marked together, so neither roams off
// on its own while the test walks it.
const hold = (...blobs) => blobs.forEach((one) => one.classList.add('together'));

const at = (element) => [parseFloat(element.style.left), parseFloat(element.style.bottom)];

test('each blob on the stage gets its life stage as a class, and only an elder wears spectacles', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [
    { id: 'c', name: 'Kid', genes: {}, life_stage: 'child' },
    { id: 'a', name: 'Pip', genes: {}, life_stage: 'adult' },
    { id: 'e', name: 'Gran', genes: {}, life_stage: 'elder' },
    { id: 'x', name: 'Odd', genes: {} },
  ]);
  const [child, adult, elder, unknown] = stage.children;
  assert.ok(child.classList.contains('stage-child') && child.dataset.lifeStage === 'child');
  assert.ok(adult.classList.contains('stage-adult'));
  assert.ok(elder.classList.contains('stage-elder'));
  assert.ok(!unknown.classList.list().some((name) => name.startsWith('stage-')));
  assert.ok(elder.hopper.html.includes('class="spectacles"'));
  [child, adult, unknown].forEach((one) => assert.ok(!one.hopper.html.includes('spectacles')));
  // The picture comes first and the name under it, as before.
  assert.ok(elder.children[0].classList.contains('hopper'));
  assert.strictEqual(elder.children[1].textContent, 'Gran');
});

test('a blob that grows up is drawn again for its new stage, and keeps its name', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'k', name: 'Kid', genes: { hue: 40 }, life_stage: 'adult' }]);
  const blob = stage.children[0];
  const hopper = blob.hopper;
  assert.strictEqual(BlobGod.restage(blob, 'elder'), true);
  assert.ok(blob.classList.contains('stage-elder') && !blob.classList.contains('stage-adult'));
  assert.strictEqual(blob.dataset.lifeStage, 'elder');
  assert.strictEqual(blob.hopper, hopper); // the same picture, drawn again
  assert.ok(hopper.html.includes('class="spectacles"'));
  assert.strictEqual(blob.querySelector('.blob-name').textContent, 'Kid');
  assert.ok(blob.classList.contains('hop')); // a little hop for growing up
  assert.strictEqual(BlobGod.restage(blob, 'elder'), false); // already drawn so
});

test('a visitor walks to stand beside its friend, on the side it comes from', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'v', genes: {} }, { id: 'f', genes: {} }]);
  const [visitor, friend] = stage.children;
  hold(visitor, friend);
  visitor.style.left = '20.0%';
  friend.style.left = '50.0%';
  friend.style.bottom = '30.0%';
  const ms = BlobGod.walkTo(visitor, stage, friend);
  assert.strictEqual(ms, WALK_MS);
  assert.deepStrictEqual(at(visitor), [43, 30]); // 7% to the left: nothing is measured
  assert.ok(visitor.classList.contains('walking'));
  wait(t, WALK_MS + 50);
  assert.ok(!visitor.classList.contains('walking'));
  assert.ok(!visitor.classList.contains('hop')); // it does not hop on arrival
});

test('the gap between friends is most of a body wide, from the blobs measured on the page', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'v', genes: {} }, { id: 'f', genes: {} }]);
  const [visitor, friend] = stage.children;
  hold(visitor, friend);
  visitor.width = 200;
  friend.width = 160;
  visitor.style.left = '20.0%';
  friend.style.left = '50.0%';
  friend.style.bottom = '30.0%';
  BlobGod.walkTo(visitor, stage, friend);
  assert.deepStrictEqual(at(visitor), [36.5, 30]); // 180 * 0.75 of 1000 pixels = 13.5%
});

test('near the edge of the lane the visitor stands on the side that has room', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'v', genes: {} }, { id: 'f', genes: {} }]);
  const [visitor, friend] = stage.children;
  hold(visitor, friend);
  visitor.style.left = '76.0%';
  friend.style.left = '74.0%';
  friend.style.bottom = '20.0%';
  BlobGod.walkTo(visitor, stage, friend);
  assert.deepStrictEqual(at(visitor), [67, 20]); // 81 is past the lane's right edge
});

test('a second walk cancels the first walk\'s timer, so it is not cut short', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'v', genes: {} }, { id: 'f', genes: {} }]);
  const [visitor, friend] = stage.children;
  hold(visitor, friend);
  friend.style.left = '50.0%';
  friend.style.bottom = '30.0%';
  BlobGod.walkTo(visitor, stage, friend);
  wait(t, 1500);
  BlobGod.walkTo(visitor, stage, friend);
  wait(t, 1000); // the first walk's 2.4 seconds are over
  assert.ok(visitor.classList.contains('walking'));
  wait(t, 1500);
  assert.ok(!visitor.classList.contains('walking'));
});

test('a blob spending time with a friend does not wander or hop off on its own', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'f', genes: {}, life_stage: 'child' }]);
  const friend = stage.children[0];
  friend.classList.add('together');
  const spot = at(friend);
  for (let i = 0; i < 40; i += 1) {
    wait(t, 500);
    assert.ok(!friend.classList.contains('walking') && !friend.classList.contains('hop'));
  }
  assert.deepStrictEqual(at(friend), spot);
  friend.classList.remove('together');
  let moved = false;
  for (let i = 0; i < 40 && !moved; i += 1) {
    wait(t, 500);
    moved = friend.classList.contains('walking') || friend.classList.contains('hop');
  }
  assert.ok(moved); // free again, it roams as before
});

test('a blob taken off the stage mid-walk leaves no walk timer behind', (t) => {
  const { BlobGod, stage } = page(t);
  BlobGod.roam(stage, [{ id: 'v', genes: {} }, { id: 'f', genes: {} }]);
  const [visitor, friend] = stage.children;
  hold(visitor, friend);
  friend.style.left = '50.0%';
  friend.style.bottom = '30.0%';
  BlobGod.walkTo(visitor, stage, friend);
  BlobGod.remove(visitor);
  wait(t, WALK_MS + 100);
  assert.ok(visitor.classList.contains('walking')); // its walk was never finished off
  assert.strictEqual(visitor.parent, null);
});
