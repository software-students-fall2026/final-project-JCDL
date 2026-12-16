// The sums behind the graph of one stat on a blob's card.
// Run with Node's own test runner: node --test web-app/tests/js/*.test.js
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const { series, scale, plot } = require('../../static/blob-card.js');

test('a stat has one point for each trip that recorded it', () => {
  const history = [
    { trip: 4, stats: { strength: 10 } },
    { trip: 5, stats: { strength: 12, regen: 1 } },
    null,
    { trip: 6, stats: { strength: '13' } },
  ];
  assert.deepStrictEqual(series(history, 'strength'), [{ trip: 4, value: 10 }, { trip: 5, value: 12 }]);
  assert.deepStrictEqual(series(history, 'regen'), [{ trip: 5, value: 1 }]);
  assert.deepStrictEqual(series(undefined, 'strength'), []);
});

test('the axis runs in whole numbers that hold every value', () => {
  const range = scale([10.2, 17.9, 13]);
  assert.deepStrictEqual(range.ticks, [10, 12, 14, 16, 18]);
  assert.strictEqual(range.low, 10);
  assert.strictEqual(range.high, 18);
});

test('a stat that never changed still gets room above and below', () => {
  assert.deepStrictEqual(scale([12]).ticks, [11, 12, 13]);
  const flat = scale([0, 0]);
  assert.strictEqual(flat.low, 0);
  assert.ok(flat.high >= 2);
  assert.ok(flat.ticks.every((tick) => Number.isInteger(tick) && tick >= 0));
});

test('points spread across the box, the highest value at the top', () => {
  const box = { left: 10, right: 110, top: 0, bottom: 100 };
  const spots = plot([{ value: 0 }, { value: 5 }, { value: 10 }], { low: 0, high: 10 }, box);
  assert.deepStrictEqual(spots, [{ x: 10, y: 100 }, { x: 60, y: 50 }, { x: 110, y: 0 }]);
});

test('a lone point sits in the middle', () => {
  const box = { left: 10, right: 110, top: 0, bottom: 100 };
  assert.deepStrictEqual(plot([{ value: 3 }], { low: 2, high: 4 }, box), [{ x: 60, y: 50 }]);
});

test('a value below 0 stays inside the axis', () => {
  const flat = scale([-3, -3]);
  assert.ok(flat.low <= -3 && flat.high >= -3);
  const wide = scale([-5, 5]);
  assert.ok(wide.low <= -5 && wide.high >= 5);
});
