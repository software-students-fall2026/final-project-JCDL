// The love bar on the Meadow never shows love the engine does not have.
// Run with Node's own test runner, no packages needed: node --test web-app/tests/js/*.test.js
//
// Each test loads static/meadow.js into a bare page and a fake server. The fake engine
// handles waiting taps in a batch every 2 seconds, like the real one. Time is mocked,
// so a run of minutes takes a moment.
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const SOURCE = fs.readFileSync(path.join(__dirname, '../../static/meadow.js'), 'utf8');
const PER_TAP = 5;

// A page element that accepts anything. Only the love bar's text, and the text of
// each note floated over a blob (passed to `onNote`), are kept.
function element(onText, onNote) {
  return new Proxy({}, {
    get(target, key) {
      if (key === 'querySelector') {
        return (query) => (query === '[data-love-text]' && onText
          ? { set textContent(value) { onText(value); } }
          : element());
      }
      if (['addEventListener', 'setAttribute', 'appendChild', 'remove'].includes(key)) return () => {};
      if (key === 'classList') return { add() {}, remove() {} };
      if (key === 'style') return {};
      return target[key];
    },
    set(target, key, value) {
      target[key] = value;
      if (key === 'textContent' && onNote && String(target.className).includes('note')) onNote(value);
      return true;
    },
  });
}

// A world with `pool` love. `lose` drops the answer to every tap; `refuse` is the
// status the server turns every tap down with; nothing reaches the server for the
// first `offlineMs` after a tap is sent; the engine handles nothing until `stallMs` has passed;
// each read of /meadow/state takes `slowStateMs` to come back. `blob` is the tapped
// blob's card, and `perMinute` how fast the pool refills.
function world(t, { pool, lose = false, refuse = 0, offlineMs = 0, stallMs = 0, slowStateMs = 0, blob = {}, perMinute = 0 }) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'] });
  const game = { pool, actions: [], bar: [], overshot: [], notes: [] };
  const owed = () => PER_TAP * game.actions.filter((a) => a.status === 'pending').length;
  const onText = (text) => {
    const shown = parseInt(text, 10);
    game.bar.push(shown);
    // Love already tapped but not yet handled is spent: the bar must leave it out.
    if (shown > Math.floor(game.pool - owed())) game.overshot.push(shown);
  };
  const json = (body) => ({ ok: true, json: async () => body });
  let offlineUntil = 0;
  const fetch = async (url) => {
    if (Date.now() < offlineUntil) throw new Error('offline');
    if (url.endsWith('/love')) {
      if (refuse) return { ok: false, status: refuse };
      game.actions.push({ status: 'pending' });
      if (offlineMs) offlineUntil = Date.now() + offlineMs;
      if (lose) throw new Error('the answer was lost');
      return json({ action_id: String(game.actions.length - 1) });
    }
    if (url.startsWith('/actions/')) {
      const action = game.actions[Number(url.split('/')[2])];
      return json(action.status === 'done'
        ? { status: 'done', love_pool: Math.floor(game.pool), love_cap: 100 }
        : action);
    }
    if (url === '/meadow/state') {
      const read = Math.floor(game.pool);
      if (slowStateMs) await new Promise((done) => setTimeout(done, slowStateMs));
      return json({ world: { love_pool: read, love_cap: 100 }, cards: { blob }, home: [] });
    }
    return { ok: false };
  };
  const started = Date.now();
  setInterval(() => {
    if (Date.now() - started < stallMs) return;
    for (const action of game.actions) {
      if (action.status !== 'pending') continue;
      if (game.pool >= PER_TAP) { game.pool -= PER_TAP; action.status = 'done'; } else {
        action.status = 'rejected';
        action.reason = 'There is not enough love in the pool.';
      }
    }
  }, 2000);
  const page = {
    document: {
      hidden: false,
      getElementById: () => ({ textContent: JSON.stringify({
        love_pool: pool, love_cap: 100, per_tap: PER_TAP, refill: { per_minute: perMinute }, cards: { blob }, home: [],
      }) }),
      querySelector: (query) => (query === '[data-love-chip]' ? element(onText) : null),
      addEventListener: () => {},
      createElement: () => element(null, (text) => game.notes.push(text)),
    },
    window: { BlobCard: { update() {} } },
    fetch, setTimeout, setInterval, Date, JSON, Math, Object, Number, String, Promise, Error,
  };
  vm.runInNewContext(SOURCE, page);
  game.tap = () => page.window.stageOptions.onTap({ id: 'blob' }, element());
  return game;
}

// Move mocked time on in small steps, letting each step's promises settle.
async function wait(t, ms) {
  for (let passed = 0; passed < ms; passed += 50) {
    t.mock.timers.tick(50);
    for (let i = 0; i < 10; i += 1) await Promise.resolve();
  }
}

test('fast taps spend the pool and the bar never climbs back', async (t) => {
  const game = world(t, { pool: 100 });
  for (let i = 0; i < 30; i += 1) { game.tap(); await wait(t, 150); }
  await wait(t, 10000);
  assert.deepStrictEqual(game.overshot, []);
  assert.strictEqual(game.actions.filter((a) => a.status === 'rejected').length, 0);
  assert.strictEqual(game.bar.at(-1), 0);
});

test('a tap whose answer is lost does not come back on the bar', async (t) => {
  const game = world(t, { pool: 50, lose: true });
  game.tap();
  await wait(t, 12000);
  assert.deepStrictEqual(game.overshot, []);
  assert.strictEqual(game.bar.at(-1), 45);
});

test('a tap the engine is slow to handle stays off the bar', async (t) => {
  const game = world(t, { pool: 50, stallMs: 40000 });
  game.tap();
  await wait(t, 50000);
  assert.deepStrictEqual(game.overshot, []);
  assert.strictEqual(game.bar.at(-1), 45);
});

test('a slow read of the pool does not put a handled tap back on the bar', async (t) => {
  const game = world(t, { pool: 50, slowStateMs: 1500 });
  await wait(t, 4100); // the read at 5s leaves before the engine handles the tap at 6s
  game.tap();
  await wait(t, 4000);
  assert.deepStrictEqual(game.overshot, []);
  assert.strictEqual(game.bar.at(-1), 45);
});

test('with too little love a tap says when more comes, and sends nothing', async (t) => {
  const game = world(t, { pool: 3, perMinute: 1 });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['Out of love · more in 2 min']);
  assert.strictEqual(game.actions.length, 0);
});

test('a pool that does not refill says so', async (t) => {
  const game = world(t, { pool: 0 });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['Out of love for now']);
});

test('a blob already full of love takes no tap', async (t) => {
  const game = world(t, { pool: 50, blob: { love: 100, love_max: 100 } });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['Already full of love']);
  assert.strictEqual(game.actions.length, 0);
  assert.strictEqual(game.bar.at(-1) ?? 50, 50);
});

test('a tap the server turns down gives its love straight back', async (t) => {
  const game = world(t, { pool: 50, refuse: 404 });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['Not here any more']);
  assert.strictEqual(game.bar.at(-1), 50);
});

test("the engine's refusal for a short pool reads like the love bar", async (t) => {
  const game = world(t, { pool: 5, perMinute: 1 });
  game.pool = 0; // the pool emptied after the page was drawn
  game.tap();
  await wait(t, 3000);
  assert.strictEqual(game.notes.at(-1).startsWith('Out of love'), true);
});

test('a lost answer says to try again', async (t) => {
  const game = world(t, { pool: 50, lose: true });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['No connection. Try again']);
});

test('a blob whose love has faded a little from full still counts as full', async (t) => {
  const game = world(t, { pool: 50, blob: { love: 99.97, love_max: 100 } });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['Already full of love']);
  assert.strictEqual(game.actions.length, 0);
});

test('a server error says something went wrong and keeps the love off the bar', async (t) => {
  const game = world(t, { pool: 50, refuse: 500 });
  game.tap();
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['Something went wrong. Try again']);
  assert.strictEqual(game.bar.at(-1), 45);
});

test('while the connection is down a lost tap still counts as spent', async (t) => {
  const game = world(t, { pool: 5, lose: true, offlineMs: 20000 });
  game.tap(); // the engine takes it, but its answer never comes back
  await wait(t, 10000);
  game.tap(); // still offline: the page must not offer the love the first tap spent
  await wait(t, 100);
  assert.deepStrictEqual(game.notes, ['No connection. Try again', 'Out of love for now']);
  await wait(t, 20000);
  assert.deepStrictEqual(game.overshot, []);
  assert.strictEqual(game.bar.at(-1), 0);
});
