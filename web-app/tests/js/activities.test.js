// Activities at home and the line about what a blob is doing (activities.js).
// Run with Node's own test runner: node --test web-app/tests/js/*.test.js
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const {
  LINES, activityOf, nextActivity, pickLine, isMeadow, friendToVisit, butterfliesFor, fillFriend,
} = require('../../static/activities.js');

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

test('a turn gives a rest, a game, a visit to a friend, or nothing', () => {
  assert.strictEqual(nextActivity(0), 'resting');
  assert.strictEqual(nextActivity(0.29), 'resting');
  assert.strictEqual(nextActivity(0.3), 'playing');
  assert.strictEqual(nextActivity(0.54), 'playing');
  assert.strictEqual(nextActivity(0.55), 'visiting');
  assert.strictEqual(nextActivity(0.74), 'visiting');
  assert.strictEqual(nextActivity(0.75), null);
  assert.strictEqual(nextActivity(0.999), null);
});

test('every activity a blob can be in has lines to say', () => {
  ['wandering', 'jumping', 'resting', 'playing', 'together', 'idle'].forEach((activity) => {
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

test('two friends read as together only once they play side by side', () => {
  assert.strictEqual(activityOf(['blob', 'together', 'playing']), 'together');
  assert.strictEqual(activityOf(['blob', 'together', 'walking']), 'wandering'); // still on its way
  assert.strictEqual(activityOf(['blob', 'together']), 'idle'); // waiting for its friend
  assert.strictEqual(activityOf(['blob', 'together', 'playing', 'dragging']), null); // picked up: no line
});

test("the butterflies' animations do not take a name style.css already uses", () => {
  const fs = require('node:fs');
  const path = require('node:path');
  const names = (file) => new Set([...fs.readFileSync(path.join(__dirname, '../../static', file), 'utf8')
    .matchAll(/@keyframes\s+([\w-]+)/g)].map((match) => match[1]));
  const base = names('style.css');
  const clash = [...names('activities.css')].filter((name) => base.has(name));
  assert.deepStrictEqual(clash, []);
});

test('a blob visits only a free blob that is a friend, close friend or best friend', () => {
  const friends = { a: 'strangers', b: 'acquaintances', c: 'friends', d: 'close_friends', e: 'best_friends' };
  const seen = new Set();
  for (let roll = 0; roll < 1; roll += 0.01) seen.add(friendToVisit(friends, ['a', 'b', 'c', 'd', 'e', 'z'], roll).id);
  assert.deepStrictEqual([...seen].sort(), ['c', 'd', 'e']);
  assert.strictEqual(friendToVisit(friends, ['a', 'b', 'z'], 0.5), null);
  assert.deepStrictEqual(friendToVisit(friends, ['d'], 0.9), { id: 'd', tier: 'close_friends' });
});

test('a blob with no friends, or none free, visits nobody', () => {
  assert.strictEqual(friendToVisit({}, ['a', 'b'], 0.3), null);
  assert.strictEqual(friendToVisit(undefined, ['a'], 0.3), null);
  assert.strictEqual(friendToVisit({ a: 'best_friends' }, [], 0.3), null);
});

test('the closer the friend, the more often it is visited: 1, 2 and 3 shares', () => {
  const friends = { c: 'friends', d: 'close_friends', e: 'best_friends' };
  const count = { c: 0, d: 0, e: 0 };
  for (let i = 0; i < 600; i += 1) count[friendToVisit(friends, ['c', 'd', 'e'], (i + 0.5) / 600).id] += 1;
  assert.deepStrictEqual(count, { c: 100, d: 200, e: 300 });
});

test('a roll of exactly 1 still picks a friend, not nothing', () => {
  assert.deepStrictEqual(friendToVisit({ c: 'friends', e: 'best_friends' }, ['c', 'e'], 1), { id: 'e', tier: 'best_friends' });
});

test('a tier name that is not a real tier is never visited', () => {
  assert.strictEqual(friendToVisit({ a: 'toString', b: 'constructor', c: 'besties' }, ['a', 'b', 'c'], 0.5), null);
});

test('golden butterflies: two for close friends, three for best friends, none below', () => {
  assert.strictEqual(butterfliesFor('best_friends'), 3);
  assert.strictEqual(butterfliesFor('close_friends'), 2);
  ['friends', 'acquaintances', 'strangers', undefined, 'toString'].forEach((tier) => {
    assert.strictEqual(butterfliesFor(tier), 0, String(tier));
  });
});

test("every together line names the friend, and a line is filled with the friend's name", () => {
  LINES.together.forEach((line) => assert.ok(line.includes('{friend}'), line));
  assert.strictEqual(fillFriend('Telling {friend} a secret', 'Pip'), 'Telling Pip a secret');
  assert.strictEqual(fillFriend('Telling {friend} a secret', ''), 'Telling a friend a secret');
  assert.strictEqual(fillFriend('Boing!', 'Pip'), 'Boing!');
  assert.strictEqual(fillFriend('Hi {friend}', '<b>$&</b>'), 'Hi <b>$&</b>'); // taken as it is
});
