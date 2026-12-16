// The expedition map's sums: where a blob's token sits, and the counts on the Map button.
// Run with Node's own test runner: node --test web-app/tests/js/*.test.js
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const { along, tokenPoint, counts, found, uncovered, ROUTE } = require('../../static/map.js');
const { about, answerWords } = require('../../static/actions.js');

const close = (a, b) => assert.ok(Math.abs(a[0] - b[0]) < 1e-9 && Math.abs(a[1] - b[1]) < 1e-9, `${a} is not ${b}`);

test('a share along a bent line is measured by distance, not by corner', () => {
  const line = [[0, 0], [10, 0], [10, 30]];
  close(along(line, 0), [0, 0]);
  close(along(line, 0.25), [10, 0]);
  close(along(line, 0.5), [10, 10]);
  close(along(line, 1), [10, 30]);
  close(along(line, 7), [10, 30]);
  close(along(line, -1), [0, 0]);
});

test('a waiting blob sits on its checkpoint', () => {
  close(tokenPoint({ state: 'waiting', checkpoint: 2 }), ROUTE[3]);
  close(tokenPoint({ state: 'waiting', checkpoint: 0 }), ROUTE[0]);
});

test('an exploring blob is between its checkpoint and the next', () => {
  close(tokenPoint({ state: 'exploring', checkpoint: 1, share: 0 }), ROUTE[2]);
  close(tokenPoint({ state: 'exploring', checkpoint: 1, share: 1 }), ROUTE[3]);
  close(tokenPoint({ state: 'exploring', checkpoint: 0, share: 0 }), ROUTE[0]);
  close(tokenPoint({ state: 'exploring', checkpoint: 0, share: 1 }), ROUTE[2]);
  const half = tokenPoint({ state: 'exploring', checkpoint: 2, share: 0.5 });
  close(half, [(ROUTE[3][0] + ROUTE[4][0]) / 2, (ROUTE[3][1] + ROUTE[4][1]) / 2]);
});

test('a blob walking home goes back along the whole way', () => {
  close(tokenPoint({ state: 'coming_home', checkpoint: 3, share: 0 }), ROUTE[4]);
  close(tokenPoint({ state: 'coming_home', checkpoint: 3, share: 1 }), ROUTE[0]);
  close(tokenPoint({ state: 'coming_home', checkpoint: 1, share: 0 }), ROUTE[2]);
});

test('the Map button counts blobs by what they are doing', () => {
  const cards = {
    a: { trip: { state: 'waiting' } }, b: { trip: { state: 'waiting' } },
    c: { trip: { state: 'coming_home' } }, d: { trip: null }, e: {},
  };
  assert.deepStrictEqual(counts(cards), { waiting: 2, exploring: 0, coming_home: 1 });
  assert.deepStrictEqual(counts(undefined), { waiting: 0, exploring: 0, coming_home: 0 });
});

test('an estimated time reads in the largest unit that fits', () => {
  assert.strictEqual(about(20), 'under a minute');
  assert.strictEqual(about(60), 'about 1 minute');
  assert.strictEqual(about(290), 'about 5 minutes');
  assert.strictEqual(about(3600), 'about 1 hour');
  assert.strictEqual(about(7500), 'about 2 hours 5 min');
  assert.strictEqual(about(null), 'some time');
});

test("the engine's answer is put in the pop-up's words", () => {
  assert.deepStrictEqual(answerWords({ status: 'done' }), ['Done!', 'done']);
  assert.deepStrictEqual(answerWords({ status: 'rejected', reason: "That can't be done yet." }), ['Coming soon', 'soon']);
  assert.deepStrictEqual(answerWords({ status: 'rejected', reason: 'Too few deity points.' }), ['Too few deity points.', 'no']);
  assert.deepStrictEqual(answerWords({ status: 'rejected' }), ['That did not work.', 'no']);
});

// What of the trail the world has found.
const NONE = [1, 2, 3].map((number) => ({ number, reached: false }));
const FIRST = [1, 2, 3].map((number) => ({ number, reached: number === 1 }));

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, a + ' is not ' + b);

test('a world that has sent nobody sees no trail and no checkpoint', () => {
  assert.deepStrictEqual(found(NONE, []), { reached: 0, trail: 0 });
  assert.strictEqual(uncovered(found(NONE, [])), 0);
});

test('a reached checkpoint stays found, with its whole clearing', () => {
  const seen = found(FIRST, []);
  assert.strictEqual(seen.reached, 1);
  near(uncovered(seen), ROUTE[2][0] + 6);
  // The next checkpoint's clearing is still out of sight.
  assert.ok(uncovered(seen) < ROUTE[3][0] - 6);
});

test('the trail is uncovered as far as a blob has walked', () => {
  const first = { state: 'exploring', checkpoint: 0, share: 0.5 };
  const part = found(NONE, [first]);
  assert.strictEqual(part.reached, 0);
  // The end of the trail is just ahead of the walking blob's token.
  near(uncovered(part), tokenPoint(first)[0] + 1);
  const next = { state: 'exploring', checkpoint: 1, share: 0.8 };
  near(uncovered(found(FIRST, [next])), tokenPoint(next)[0] + 1);
});

test('a blob waiting at or walking home from a checkpoint has found it', () => {
  assert.strictEqual(found(NONE, [{ state: 'waiting', checkpoint: 2 }]).reached, 2);
  const home = found(NONE, [{ state: 'coming_home', checkpoint: 3, share: 0.9 }]);
  assert.strictEqual(home.reached, 3);
  assert.strictEqual(home.trail, 1);
  assert.strictEqual(uncovered(home), 100);
});

test('the trail never shrinks below what is already found', () => {
  const seen = found(FIRST, [{ state: 'exploring', checkpoint: 0, share: 0.1 }]);
  near(uncovered(seen), ROUTE[2][0] + 6);
});
