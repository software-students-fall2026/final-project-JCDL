// Drawing a blob from its genes: cleaning the genes, the pattern and sheen bands, and the markup.
// Run with Node's own test runner: node --test web-app/tests/js/*.test.js
'use strict';

const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const {
  svg, cleanGenes, patternBand, sheenBand, ELEMENTS, SHAPES, SIZE_BY_STAGE, lookOf, stageClass, wanderShare,
} = require('../../static/blob.js');

// What blob.js drew before pattern and sheen were drawn, saved from that version.
const before = require(path.join(__dirname, 'fixtures', 'blob-before.json'));

// Each blob's ids carry a running number, so set them aside when comparing markup.
const plain = (markup) => markup.replace(/blob\d+/g, 'blobN');

test('pattern and sheen default to no pattern and glossy when missing or not a number', () => {
  for (const genes of [{}, { pattern: null, sheen: null }, { pattern: 'lots', sheen: '' }, { pattern: true, sheen: [] }, undefined]) {
    const clean = cleanGenes(genes, 85);
    assert.strictEqual(clean.pattern, 0);
    assert.strictEqual(clean.sheen, 7);
  }
});

test('pattern and sheen keep their decimals and are kept between 0 and 10', () => {
  assert.deepStrictEqual(
    [cleanGenes({ pattern: 4.37, sheen: 9.51 }).pattern, cleanGenes({ pattern: 4.37, sheen: 9.51 }).sheen],
    [4.37, 9.51],
  );
  assert.strictEqual(cleanGenes({ pattern: -3 }).pattern, 0);
  assert.strictEqual(cleanGenes({ sheen: 14.2 }).sheen, 10);
  assert.strictEqual(cleanGenes({ pattern: '8.25' }).pattern, 8.25);
});

test('the pattern bands change exactly at the spec boundaries', () => {
  const cases = [[0, 'none'], [1.99, 'none'], [2, 'freckles'], [3.99, 'freckles'], [4, 'spots'], [5.99, 'spots'],
    [6, 'stripes'], [7.99, 'stripes'], [8, 'hearts'], [9.49, 'hearts'], [9.5, 'stars'], [10, 'stars']];
  for (const [value, name] of cases) assert.strictEqual(patternBand(value), name, `pattern ${value}`);
});

test('the sheen bands change exactly at the spec boundaries', () => {
  const cases = [[0, 'matte'], [2.99, 'matte'], [3, 'soft'], [5.99, 'soft'], [6, 'glossy'], [7.99, 'glossy'],
    [8, 'pearl'], [9.49, 'pearl'], [9.5, 'holo'], [10, 'holo']];
  for (const [value, name] of cases) assert.strictEqual(sheenBand(value), name, `sheen ${value}`);
});

test('a blob with no pattern and a glossy sheen draws exactly what it drew before', () => {
  assert.ok(before.length >= 20);
  for (const saved of before) {
    assert.strictEqual(plain(svg(saved.genes, saved.size)), saved.svg, JSON.stringify(saved.genes));
    const glossy = Object.assign({}, saved.genes, { pattern: 1.5, sheen: 7.4 });
    assert.strictEqual(plain(svg(glossy, saved.size)), saved.svg, JSON.stringify(glossy));
  }
});

test('every element, shape, eye count, pattern and sheen draws without a missing number', () => {
  const values = [0, 3, 5, 7, 8.5, 10];
  for (const element of ELEMENTS) {
    for (const shape of SHAPES) {
      for (const eyes of [1, 5]) {
        for (const value of values) {
          const genes = { hue: 210, eyes, legs: 3, spikes: 4, shape, element, pattern: value, sheen: value };
          const markup = svg(genes, 60);
          assert.ok(!/NaN|undefined/.test(markup), JSON.stringify(genes));
          assert.ok(markup.startsWith('<svg') && markup.endsWith('</svg>'));
        }
      }
    }
  }
});

test('an unknown element draws as classic', () => {
  assert.strictEqual(cleanGenes({ element: 'nonsense' }).element, 'classic');
  assert.strictEqual(plain(svg({ hue: 40, element: 'nonsense' }, 85)), plain(svg({ hue: 40, element: 'classic' }, 85)));
});

test('each pattern band draws its own marks', () => {
  const draw = (pattern) => svg({ hue: 270, shape: 'dome', pattern }, 85);
  assert.ok(!draw(0).includes('scale('));
  assert.strictEqual((draw(3).match(/<circle cx="[^"]*" cy="[^"]*" r="[^"]*"\/>/g) || []).length, 9);
  assert.ok(draw(5).includes('fill="hsl(270 65% 60%)" opacity=".45"'));
  const curves = (markup) => (markup.match(/ Q0,/g) || []).length; // the mouth has some too
  assert.strictEqual(curves(draw(7)) - curves(draw(0)), 3);
  assert.strictEqual((draw(8.8).match(/C-6,-2 -6,-7/g) || []).length, 6);
  assert.strictEqual((draw(9.9).match(/<polygon points="0.0,-6.0/g) || []).length, 6);
});

test('a blob with its own palette draws spots in its outline colour', () => {
  assert.ok(svg({ element: 'shadow', pattern: 5 }, 85).includes('fill="#06030c" opacity=".35"'));
});

test('matte drops the glow, glints, rim and shine; soft only fades them', () => {
  const glossy = svg({ hue: 270, sheen: 7 }, 85);
  const matte = svg({ hue: 270, sheen: 1 }, 85);
  const soft = svg({ hue: 270, sheen: 4 }, 85);
  for (const piece of [/k\)"\/>/, /stroke="#fff" stroke-opacity/, /r\)" stroke-width/, /g\)"\/>/, /class="light"/]) {
    assert.ok(piece.test(glossy), `glossy has ${piece}`);
    assert.ok(!piece.test(matte), `matte has no ${piece}`);
  }
  assert.ok(soft.includes('opacity=".5"/>') && soft.includes('stroke-opacity=".3"') && soft.includes('<g opacity=".45">'));
  assert.ok(!/class="light"/.test(soft));
});

test('pearl and holo lay a sheen over the body, and holo adds two twinkles', () => {
  const pearl = svg({ hue: 270, sheen: 9 }, 85);
  const holo = svg({ hue: 270, sheen: 9.8 }, 85);
  assert.ok(pearl.includes('stop-color="#d6fbff"') && pearl.includes('stroke-opacity=".85"'));
  assert.ok(holo.includes('stop-color="#b6ffb0"') && holo.includes('stroke-opacity=".85"'));
  assert.strictEqual((pearl.match(/stroke="#9b7be0"/g) || []).length, 0);
  assert.strictEqual((holo.match(/stroke="#9b7be0"/g) || []).length, 2);
});

test('the eyes blink at the same moments whatever the sheen', () => {
  const delays = (sheen) => svg({ hue: 100, eyes: 3, sheen }, 85).match(/class="eye" style="animation-delay:[^"]*"/g);
  assert.deepStrictEqual(delays(1), delays(7));
  assert.deepStrictEqual(delays(4), delays(9.9));
});

test('the element list is the 35 values of the data contract, in order', () => {
  const contract = 'classic blossom moon forest frost light galaxy shadow drippy storm cake bubble chick frog pumpkin lemon ember'
    + ' toadstool watermelon axolotl teacup sushi owl crystal ghost firefly dragon pirate robot witch butterfly rainbow unicorn royal astronaut';
  assert.deepStrictEqual(ELEMENTS, contract.split(' '));
});

test('every new element adds its own parts to the plain blob', () => {
  for (const element of ELEMENTS.slice(11)) {
    const genes = { hue: 120, eyes: 2, shape: 'dome', element };
    assert.strictEqual(cleanGenes(genes).element, element);
    assert.notStrictEqual(plain(svg(genes, 85)), plain(svg({ ...genes, element: 'classic' }, 85)), element);
    assert.ok(svg(genes, 85).includes('<g transform="scale(1.0625)">'), `${element} parts are scaled to size 85`);
  }
});

test('an element with its own palette ignores the hue, and one without follows it', () => {
  assert.ok(svg({ hue: 10, element: 'chick' }, 85).includes('stop-color="#fff9c9"'));
  assert.ok(svg({ hue: 200, element: 'chick' }, 85).includes('stop-color="#fff9c9"'));
  assert.ok(svg({ hue: 200, element: 'witch' }, 85).includes('stop-color="hsl(260 95% 83%)"'));
});

test('a ghost has its own wavy outline on either shape, floats, and has no legs', () => {
  const dome = plain(svg({ element: 'ghost', shape: 'dome', legs: 4 }, 85));
  const mound = plain(svg({ element: 'ghost', shape: 'mound', legs: 4 }, 85));
  const outline = (markup) => markup.match(/<path id="blobNb" d="([^"]*)"/)[1];
  assert.strictEqual(outline(dome), outline(mound));
  assert.ok(outline(dome).includes(' Q'), 'the hem is scalloped');
  assert.ok(dome.includes('<g transform="translate(0 -15.2)">'), 'raised by H x 0.17');
  assert.ok(!dome.includes('fill="#ece8ff" stroke'), 'no legs in body colour');
});

test('a teacup has no legs, an owl always has two orange feet, and a chick has orange legs', () => {
  const legs = (markup, fill) => (markup.match(new RegExp(`<ellipse cx="[^"]*" cy="[^"]*" rx="[^"]*" ry="[^"]*" fill="${fill}"`, 'g')) || []).length;
  const teacup = svg({ hue: 150, element: 'teacup', legs: 5 }, 85);
  assert.strictEqual(legs(teacup, 'hsl\\(150 90% 72%\\)'), 0);
  for (const count of [0, 1, 6]) assert.strictEqual(legs(svg({ element: 'owl', legs: count }, 85), '#ff9a2a'), 2);
  assert.strictEqual(legs(svg({ element: 'chick', legs: 3 }, 85), '#ffa23a'), 3);
});

test('robot legs are rounded blocks, one for each leg', () => {
  const markup = svg({ element: 'robot', legs: 4 }, 85);
  assert.strictEqual((markup.match(/<rect x="[^"]*" y="[^"]*" width="[^"]*" height="[^"]*" rx="[^"]*" fill="#6b7689"\/>/g) || []).length, 4);
});

test('an owl has a cream ring under every eye', () => {
  for (const eyes of [1, 2, 3, 4, 5]) {
    const rings = svg({ element: 'owl', eyes }, 85).match(/fill="#fff4dc" stroke="#d9b48a"/g) || [];
    assert.strictEqual(rings.length, eyes);
  }
});

test('the gradients an element brings are named after their own blob', () => {
  const one = svg({ element: 'toadstool' }, 85), two = svg({ element: 'toadstool' }, 85);
  const id = (markup) => markup.match(/<linearGradient id="(blob\d+cap)"/)[1];
  assert.notStrictEqual(id(one), id(two));
  assert.ok(one.includes(`fill="url(#${id(one)})"`));
});

test('an elder wears spectacles, and a child and an adult do not', () => {
  assert.deepStrictEqual(lookOf('elder'), { glasses: true });
  ['child', 'adult', undefined, 'toString'].forEach((stage) => assert.deepStrictEqual(lookOf(stage), { glasses: false }));
});

test('spectacles are drawn with a rim for every eye, for every eye count', () => {
  for (let eyes = 1; eyes <= 5; eyes += 1) {
    const genes = { eyes, hue: 200 };
    const glasses = svg(genes, 80, { glasses: true });
    const block = glasses.match(/<g class="spectacles">(.*?)<\/g>/);
    assert.ok(block, `eyes ${eyes}`);
    const rims = (block[1].match(/<circle[^>]*stroke="#c9962b"/g) || []).length;
    assert.strictEqual(rims, eyes, `eyes ${eyes}`);
    assert.ok(!/NaN|undefined/.test(block[1]), `eyes ${eyes}`);
    assert.ok(!svg(genes, 80).includes('spectacles'), `eyes ${eyes}`);
    assert.ok(!svg(genes, 80, { glasses: false }).includes('spectacles'), `eyes ${eyes}`);
  }
});

test('a blob is born small and grows with age (game spec, section 3)', () => {
  assert.ok(SIZE_BY_STAGE.child < SIZE_BY_STAGE.adult && SIZE_BY_STAGE.adult <= SIZE_BY_STAGE.elder);
});

test('each life stage has its own class on the stage, and anything else has none', () => {
  assert.strictEqual(stageClass('child'), 'stage-child');
  assert.strictEqual(stageClass('adult'), 'stage-adult');
  assert.strictEqual(stageClass('elder'), 'stage-elder');
  [undefined, null, 'baby', 'toString', 'constructor'].forEach((stage) => assert.strictEqual(stageClass(stage), null));
});

test('a child hops more than it walks, an elder walks less than an adult', () => {
  assert.ok(wanderShare('child') < wanderShare('elder') && wanderShare('elder') < wanderShare('adult'));
  assert.strictEqual(wanderShare(undefined), wanderShare('adult'));
  assert.strictEqual(wanderShare('toString'), wanderShare('adult'));
});
