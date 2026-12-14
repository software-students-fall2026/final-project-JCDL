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

// A page element that accepts anything; only the love bar's text is kept.
function element(onText) {
  return new Proxy({}, {
    get(target, key) {
      if (key === 'querySelector') {
        return (query) => (query === '[data-love-text]' && onText
          ? { set textContent(value) { onText(value); } }
          : element());
      }
      if (['addEventListener', 'setAttribute', 'appendChild', 'remove'].includes(key)) return () => {};
      if (key === 'style' || key === 'classList') return {};
      return target[key];
    },
    set(target, key, value) { target[key] = value; return true; },
  });
}

// A world with `pool` love. `lose` drops the answer to every tap; the engine handles
// nothing until `stallMs` has passed.
function world(t, { pool, lose = false, stallMs = 0 }) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'] });
  const game = { pool, actions: [], bar: [], overshot: [] };
  const owed = () => PER_TAP * game.actions.filter((a) => a.status === 'pending').length;
  const onText = (text) => {
    const shown = parseInt(text, 10);
    game.bar.push(shown);
    // Love already tapped but not yet handled is spent: the bar must leave it out.
    if (shown > Math.floor(game.pool - owed())) game.overshot.push(shown);
  };
  const json = (body) => ({ ok: true, json: async () => body });
  const fetch = async (url) => {
    if (url.endsWith('/love')) {
      game.actions.push({ status: 'pending' });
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
      return json({ world: { love_pool: Math.floor(game.pool), love_cap: 100 }, cards: {}, home: [] });
    }
    return { ok: false };
  };
  const started = Date.now();
  setInterval(() => {
    if (Date.now() - started < stallMs) return;
    for (const action of game.actions) {
      if (action.status !== 'pending') continue;
      if (game.pool >= PER_TAP) { game.pool -= PER_TAP; action.status = 'done'; } else action.status = 'rejected';
    }
  }, 2000);
  const page = {
    document: {
      hidden: false,
      getElementById: () => ({ textContent: JSON.stringify({ love_pool: pool, love_cap: 100, per_tap: PER_TAP, cards: {}, home: [] }) }),
      querySelector: (query) => (query === '[data-love-chip]' ? element(onText) : null),
      addEventListener: () => {},
      createElement: () => element(),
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
