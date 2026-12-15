// Activities at home and the line about what a blob is doing (activities.js).
// Run with Node's own test runner: node --test web-app/tests/js/*.test.js
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const { LINES, activityOf, nextActivity, pickLine, isMeadow } = require('../../static/activities.js');

test('a blob standing still is idle', () => {
  assert.strictEqual(activityOf([]), 'idle');
  assert.strictEqual(activityOf(['blob']), 'idle');
});

test("blob.js's walk and jump read as wandering and jumping", () => {
  assert.strictEqual(activityOf(['blob', 'walking']), 'wandering');
  assert.strictEqual(activityOf(['blob', 'hop']), 'jumping');
});

test('resting and playing read as themselves', () => {
  assert.strictEqual(activityOf(['blob', 'resting']), 'resting');
  assert.strictEqual(activityOf(['blob', 'playing']), 'playing');
});

test('walking or a jump win over a rest or a game that is ending', () => {
  assert.strictEqual(activityOf(['blob', 'resting', 'walking']), 'wandering');
  assert.strictEqual(activityOf(['blob', 'playing', 'hop']), 'jumping');
});

test('a blob being dragged has no activity, so it gets no turn and no bubble', () => {
  assert.strictEqual(activityOf(['blob', 'dragging']), null);
  assert.strictEqual(activityOf(['blob', 'dragging', 'walking', 'resting']), null);
});

test('a blob popping onto or fading off the stage has no activity, so its animation shows', () => {
  assert.strictEqual(activityOf(['blob', 'arriving']), null);
  assert.strictEqual(activityOf(['blob', 'leaving']), null);
  assert.strictEqual(activityOf(['blob', 'leaving', 'playing']), null);
});

test('a turn gives a rest, a game, or nothing', () => {
  assert.strictEqual(nextActivity(0), 'resting');
  assert.strictEqual(nextActivity(0.29), 'resting');
  assert.strictEqual(nextActivity(0.3), 'playing');
  assert.strictEqual(nextActivity(0.54), 'playing');
  assert.strictEqual(nextActivity(0.55), null);
  assert.strictEqual(nextActivity(0.999), null);
});

test('every activity a blob can be in has lines to say', () => {
  ['wandering', 'jumping', 'resting', 'playing', 'idle'].forEach((activity) => {
    assert.ok(Array.isArray(LINES[activity]) && LINES[activity].length > 0, activity);
    LINES[activity].forEach((line) => assert.ok(typeof line === 'string' && line.trim().length > 0, activity));
  });
});

test("a line comes from its own activity's list, first to last", () => {
  Object.keys(LINES).forEach((activity) => {
    const list = LINES[activity];
    assert.strictEqual(pickLine(activity, 0), list[0]);
    assert.strictEqual(pickLine(activity, 0.9999), list[list.length - 1]);
    assert.ok(list.includes(pickLine(activity, 0.5)));
  });
});

test('a roll of exactly 1 still picks the last line, not past the end', () => {
  assert.strictEqual(pickLine('resting', 1), LINES.resting[LINES.resting.length - 1]);
});

test('an activity with no list of its own says an idle line', () => {
  assert.ok(LINES.idle.includes(pickLine('juggling', 0.3)));
});

test('only the Meadow stage has activities', () => {
  const stage = (...classes) => ({ classList: { contains: (name) => classes.includes(name) } });
  assert.strictEqual(isMeadow(stage('stage', 'meadow')), true);
  assert.strictEqual(isMeadow(stage('stage')), false);
  assert.strictEqual(isMeadow(null), false);
});
