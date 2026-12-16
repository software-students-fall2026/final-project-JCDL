/* Draws a blob from its look genes, in the "12-painted-world" style of the Blob god logo,
   and lets a few blobs wander and hop across a stage.

   The drawing code is ported from the team's painted-world prototype. A blob's look genes are
   listed in docs/data-contract.md: hue, eyes, legs, spikes, shape, element, pattern and sheen.
   Pattern and sheen are drawn as the bands in docs/game-spec.md section 3.
   Size is not a gene: the page passes it in, from the blob's life stage.

   Use it from a page as window.BlobGod:
     BlobGod.svg(genes, size, look)    the SVG markup for one blob; look.glasses adds an elder's
                                       spectacles
     BlobGod.randomGenes()             random genes, for decorative blobs
     BlobGod.roam(stage, list)         puts blobs on a stage and lets them wander and hop;
                                       list holds {genes, name} records with a size,
                                       or a life_stage to take the size from */
(function () {
'use strict';

// Ranges for random decorative blobs. The real ranges are tuning, kept in `config` by the engine.
const RANGES = { hue: [0, 359] };
const ELEMENTS = ['classic', 'blossom', 'moon', 'forest', 'frost', 'light', 'galaxy', 'shadow', 'drippy', 'storm', 'cake',
  'bubble', 'chick', 'frog', 'pumpkin', 'lemon', 'ember', 'toadstool', 'watermelon', 'axolotl', 'teacup', 'sushi', 'owl',
  'crystal', 'ghost', 'firefly', 'dragon', 'pirate', 'robot', 'witch', 'butterfly', 'rainbow', 'unicorn', 'royal', 'astronaut'];
const SHAPES = ['mound', 'dome'];

// The body colours of elements with a palette of their own: the two ends of the body gradient, a
// middle shade, the outline and the face. Every other element takes its colours from the hue gene.
// `gleam` and `gleamOpacity` are the white rim's colour and strength, `glowStrength` scales the inner
// glow, and `body` is how opaque the body is.
const PALETTES = {
  chick: ['#fff9c9', '#ffd23f', '#ffe37a', '#d6a40f', '#4a3a12'],
  pumpkin: ['#ffc98a', '#f57c1f', '#fa9f4f', '#b5520f', '#4a2208'],
  lemon: ['#fffbd0', '#ffdf3d', '#ffed86', '#caa412', '#4a3a08'],
  ember: ['#ffd98a', '#ff6f3a', '#ff9a52', '#c64a1d', '#4a1f12'],
  toadstool: ['#fffaf0', '#efd6b5', '#f6e6cf', '#c4a173', '#4a3426'],
  watermelon: ['#ffd6dc', '#ff6f86', '#ff9aab', '#2f7a34', '#5a1a28', { rim: '#3e9b46' }],
  sushi: ['#ffffff', '#e9ece2', '#f4f5ef', '#b8bba8', '#3a2a1a'],
  owl: ['#f6e2c8', '#c08a5a', '#dbb68f', '#8a5a33', '#3a2410'],
  ghost: ['#ffffff', '#d8d1ff', '#ece8ff', '#a294d6', '#3a2f66', { body: '.9' }],
  firefly: ['#49b3a8', '#10333f', '#22606a', '#0a2a33', '#eafff8',
    { gleam: '#9ff3e6', gleamOpacity: '.35', glowStrength: 0.5, mouth: '#ffe6a8', tongue: '#fff6dc' }],
  robot: ['#f4f6fa', '#a6b2c4', '#cdd4df', '#6b7689', '#2b3240'],
  rainbow: ['#f7faff', '#b2cdff', '#d3e2ff', '#6a8fd3', '#2a3566'],
  unicorn: ['#ffffff', '#e4d8ff', '#f1ebff', '#a993e0', '#3a2466'],
};
// Elements whose body has its own colours instead of colours from the hue gene (see colours()).
const OWN_PALETTE = ['shadow', 'galaxy'].concat(Object.keys(PALETTES));
// A sheen of 7 is glossy, the look every blob had before sheen was drawn.
const DEFAULTS = { hue: 125, eyes: 2, legs: 0, spikes: 0, shape: 'mound', element: 'classic', pattern: 0, sheen: 7 };
const SIZE_BY_STAGE = { child: 60, adult: 85, elder: 95 };

function randomInt(low, high) { return Math.floor(Math.random() * (high - low + 1)) + low; }
function pick(list) { return list[randomInt(0, list.length - 1)]; }
function whole(value, low, high, fallback) {
  const number = Math.round(Number(value));
  return Number.isFinite(number) ? Math.min(high, Math.max(low, number)) : fallback;
}
// Like whole(), but keeps the decimals. Only a number, or a string holding one, counts.
function between(value, low, high, fallback) {
  const given = typeof value === 'number' || (typeof value === 'string' && value.trim() !== '');
  const number = given ? Number(value) : NaN;
  return Number.isFinite(number) ? Math.min(high, Math.max(low, number)) : fallback;
}

// The bands of docs/game-spec.md section 3: each name holds every value below its limit.
const PATTERN_BANDS = [[2, 'none'], [4, 'freckles'], [6, 'spots'], [8, 'stripes'], [9.5, 'hearts']];
const SHEEN_BANDS = [[3, 'matte'], [6, 'soft'], [8, 'glossy'], [9.5, 'pearl']];
function band(value, bands, last) {
  for (const [limit, name] of bands) if (value < limit) return name;
  return last;
}
function patternBand(value) { return band(value, PATTERN_BANDS, 'stars'); }
function sheenBand(value) { return band(value, SHEEN_BANDS, 'holo'); }

// Decorative blobs are kept plain: a colour, a few eyes and a shape, with no legs, spikes or
// element add-ons, so they don't show off looks a player has to breed for.
function randomGenes() {
  return {
    hue: randomInt(RANGES.hue[0], RANGES.hue[1]),
    eyes: randomInt(1, 3),
    legs: 0,
    spikes: 0,
    shape: pick(SHAPES),
    element: 'classic',
  };
}

// Fills any gene a record lacks (older blobs were stored with only hue and eyes) and keeps every
// value inside what the drawing can handle, so a bad record still draws a blob.
function cleanGenes(genes, size) {
  const g = Object.assign({}, DEFAULTS, genes || {});
  return {
    hue: ((whole(g.hue, -1e6, 1e6, DEFAULTS.hue) % 360) + 360) % 360,
    eyes: whole(g.eyes, 1, 5, DEFAULTS.eyes),
    legs: whole(g.legs, 0, 8, 0),
    spikes: whole(g.spikes, 0, 12, 0),
    shape: SHAPES.includes(g.shape) ? g.shape : DEFAULTS.shape,
    element: ELEMENTS.includes(g.element) ? g.element : DEFAULTS.element,
    pattern: between(g.pattern, 0, 10, DEFAULTS.pattern),
    sheen: between(g.sheen, 0, 10, DEFAULTS.sheen),
    size: whole(size, 30, 100, SIZE_BY_STAGE.adult),
  };
}

function n(value) { return value.toFixed(1); }

// ======================= the blob (from Blossom Pond) =======================
let nextId = 0;

function steadyFrom(genes) {
  let seed = genes.hue * 7 + genes.size * 13 + genes.eyes * 101 + genes.legs * 31 + genes.spikes * 17 + 1;
  return () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
}

const EYE_LAYOUTS = {
  1: [[0, -0.56]],
  2: [[-0.3, -0.54], [0.3, -0.54]],
  3: [[-0.36, -0.54], [0, -0.63], [0.36, -0.54]],
  4: [[-0.46, -0.52], [-0.16, -0.6], [0.16, -0.6], [0.46, -0.52]],
  5: [[-0.5, -0.5], [-0.26, -0.58], [0, -0.65], [0.26, -0.58], [0.5, -0.5]],
};
const SHINE_SPOT = { mound: [-0.3, -0.78], dome: [-0.42, -0.72] };

function colours(genes) {
  const hue = genes.hue;
  const set = {
    top: `hsl(${(hue + 60) % 360} 95% 83%)`, bottom: `hsl(${hue} 95% 79%)`, mid: `hsl(${hue} 90% 72%)`,
    edge: `hsl(${(hue + 20) % 360} 60% 58%)`, rim: `hsl(${hue} 100% 93%)`, core: '#ffffff',
    glow: `hsl(${hue} 100% 76% / .75)`, face: '#33264a', mouth: '#7a2a4a', tongue: '#ff9ab8',
  };
  if (genes.element === 'shadow') Object.assign(set, { top: '#5f44a0', bottom: '#150d2b', mid: '#281a4e', edge: '#06030c', rim: '#c18bff', core: '#8a52ff', glow: 'rgb(155 92 255 / .9)', face: '#ecd9ff', mouth: '#c18bff', tongue: '#f1e6ff' });
  if (genes.element === 'galaxy') Object.assign(set, { top: `hsl(${hue} 85% 58%)`, bottom: `hsl(${(hue + 50) % 360} 85% 17%)`, mid: `hsl(${(hue + 25) % 360} 80% 36%)`, edge: `hsl(${(hue + 40) % 360} 80% 14%)`, rim: '#a8e0ff', core: `hsl(${(hue + 300) % 360} 100% 78%)`, face: '#ffffff', mouth: '#ffe6a8', tongue: '#fff6dc' });
  const own = PALETTES[genes.element];
  if (own) Object.assign(set, { top: own[0], bottom: own[1], mid: own[2], edge: own[3], face: own[4] }, own[5] || {});
  return set;
}

function flower(x, y, r) {
  let petals = '';
  for (let i = 0; i < 5; i++) {
    const angle = (i * 72 * Math.PI) / 180;
    petals += `<circle cx="${n(x + r * 0.55 * Math.sin(angle))}" cy="${n(y - r * 0.55 * Math.cos(angle))}" r="${n(r * 0.48)}" fill="#ffc8e0" stroke="#f49ac1" stroke-width="${n(r * 0.05)}"/>`;
  }
  return petals + `<circle cx="${n(x)}" cy="${n(y)}" r="${n(r * 0.3)}" fill="#ff86b6"/>`
    + `<circle cx="${n(x - r * 0.1)}" cy="${n(y - r * 0.08)}" r="${n(r * 0.06)}" fill="#ffe27a"/><circle cx="${n(x + r * 0.12)}" cy="${n(y)}" r="${n(r * 0.06)}" fill="#ffe27a"/><circle cx="${n(x)}" cy="${n(y + r * 0.13)}" r="${n(r * 0.06)}" fill="#ffe27a"/>`;
}

// A four-point twinkle. `outline` is an optional extra attribute, such as a stroke.
function sparkle(x, y, s, delay, outline) {
  return `<path class="light" style="animation-delay:${delay}s" d="M${n(x)},${n(y - s)} Q${n(x + s * 0.15)},${n(y - s * 0.15)} ${n(x + s)},${n(y)} Q${n(x + s * 0.15)},${n(y + s * 0.15)} ${n(x)},${n(y + s)} Q${n(x - s * 0.15)},${n(y + s * 0.15)} ${n(x - s)},${n(y)} Q${n(x - s * 0.15)},${n(y - s * 0.15)} ${n(x)},${n(y - s)} Z" fill="#fff"${outline ? ' ' + outline : ''}/>`;
}
function leaf(x, y, degrees, length) {
  const l = length;
  return `<g transform="translate(${n(x)} ${n(y)}) rotate(${degrees})">`
    + `<path d="M0,0 C${n(l * 0.3)},${n(-l * 0.36)} ${n(l * 0.8)},${n(-l * 0.3)} ${n(l)},0 C${n(l * 0.8)},${n(l * 0.3)} ${n(l * 0.3)},${n(l * 0.36)} 0,0 Z" fill="#3f9e34" stroke="#1d5a22" stroke-width="${n(l * 0.05)}" stroke-linejoin="round"/>`
    + `<path d="M0,0 C${n(l * 0.3)},${n(-l * 0.36)} ${n(l * 0.8)},${n(-l * 0.3)} ${n(l)},0 Z" fill="#86dd5c"/>`
    + `<path d="M0,0 L${n(l * 0.92)},0" stroke="#1d5a22" stroke-width="${n(l * 0.04)}" stroke-linecap="round"/></g>`;
}

// ======================= the elements from the blob looks reference =======================
// Each is drawn in the reference's own units: a blob of size 80, so W = 52.8 and H = 84, with the
// origin at the middle of the base. elementParts() scales them to the blob's size, so every number
// stays a multiple of W and H. A function gets the colour set, the genes and the blob's id prefix,
// and returns `back`, `inside` and `top` like elementParts(), plus `defs` for its gradients and
// `raw` for inside shapes already in the blob's own units.
const SPARK = 'M0,-1 Q0.15,-0.15 1,0 Q0.15,0.15 0,1 Q-0.15,0.15 -1,0 Q-0.15,-0.15 0,-1 Z';
const LEAF = 'M0,0 C4,-5 12,-5 16,0 C12,5 4,5 0,0 Z';
function twinkle(x, y, scale, fill, stroke, width, delay) {
  return `<path class="light" style="animation-delay:${delay}s" d="${SPARK}" transform="translate(${x} ${y}) scale(${scale})" fill="${fill}" stroke="${stroke}" stroke-width="${width}"/>`;
}
function leafAt(x, y, degrees, scale, fill) {
  return `<path d="${LEAF}" transform="translate(${x} ${y}) rotate(${degrees}) scale(${scale})" fill="${fill}"/>`;
}
const mirrored = (shapes) => shapes + `<g transform="scale(-1 1)">${shapes}</g>`;

const LOOKS = {
  bubble: (c) => ({
    inside: `<path d="M-60,-12 Q-45,-18 -30,-12 Q-15,-6 0,-12 Q15,-18 30,-12 Q45,-6 60,-12 L60,10 L-60,10 Z" fill="${c.edge}" opacity=".28"/>`
      + '<g fill="none" stroke="#fff" stroke-opacity=".75"><circle cx="-28" cy="-22" r="5" stroke-width="1.4"/><circle cx="31" cy="-28" r="3.5" stroke-width="1.4"/>'
      + '<circle cx="-36" cy="-56" r="2.6" stroke-width="1.2"/><circle cx="16" cy="-14" r="2.2" stroke-width="1.2"/></g>',
    top: '<polygon points="-24.0,-96.0 -21.5,-89.4 -14.5,-89.1 -20.0,-84.7 -18.1,-77.9 -24.0,-81.8 -29.9,-77.9 -28.0,-84.7 -33.5,-89.1 -26.5,-89.4" fill="#ff9a6b" stroke="#d9663a" stroke-width="1.4" stroke-linejoin="round"/>'
      + '<circle cx="-24" cy="-86.5" r="1.4" fill="#ffd2b8"/>'
      + '<g fill="#e6fdff" fill-opacity=".55" stroke="#fff"><circle cx="26" cy="-98" r="5.5" stroke-width="1.6"/><circle cx="36" cy="-114" r="3.8" stroke-width="1.4"/><circle cx="25" cy="-125" r="2.6" stroke-width="1.2"/></g>',
  }),

  chick: () => ({
    back: mirrored('<ellipse cx="-54" cy="-32" rx="13" ry="8" transform="rotate(35 -54 -32)" fill="#ffd23f" stroke="#d6a40f" stroke-width="2"/>'),
    top: '<path d="M-3.4,-41.8 L3.4,-41.8 L0,-38 Z" fill="#ff9a2a" stroke="#d9781f" stroke-width="1" stroke-linejoin="round"/>'
      + '<path d="M-43,-64 C-43,-112 43,-112 43,-64 L34,-71 L26,-61 L18,-71 L10,-61 L2,-71 L-6,-61 L-14,-71 L-22,-61 L-30,-71 Z" fill="#fffdf4" stroke="#d8cba8" stroke-width="2.2" stroke-linejoin="round"/>'
      + '<g fill="#e5d6b2"><circle cx="-20" cy="-88" r="2.2"/><circle cx="12" cy="-97" r="1.7"/><circle cx="27" cy="-84" r="2.4"/></g>'
      + '<path d="M-30,-92 Q-22,-102 -8,-104" fill="none" stroke="#fff" stroke-width="3.5" stroke-linecap="round"/>',
  }),

  // The lily pad has a wedge cut out of its own outline, so it works on any ground.
  frog: (c) => ({
    back: '<path d="M0,3 L39.2,-8.0 A74,13 0 1 1 22.7,-9.4 Z" fill="#4f9e3c" stroke="#2f6b26" stroke-width="2" stroke-linejoin="round"/>'
      + `<circle cx="-22" cy="-78" r="13" fill="${c.mid}" stroke="${c.edge}" stroke-width="2.4"/><circle cx="22" cy="-78" r="13" fill="${c.mid}" stroke="${c.edge}" stroke-width="2.4"/>`,
    inside: '<ellipse cx="0" cy="-10" rx="30" ry="18" fill="#f4ffd6" opacity=".7"/>',
    top: '<circle cx="-25" cy="-84" r="2.6" fill="#fff" opacity=".9"/><circle cx="19" cy="-84" r="2.6" fill="#fff" opacity=".9"/>'
      + '<g transform="translate(46 -8)"><circle cx="0" cy="0" r="6" fill="#ffd1e6"/><g fill="#ffb3d1"><circle cx="0" cy="-5" r="4"/><circle cx="-4.6" cy="-1" r="4"/><circle cx="4.6" cy="-1" r="4"/></g>'
      + '<circle cx="0" cy="-1" r="2.4" fill="#ffe27a"/></g>',
  }),

  pumpkin: () => ({
    inside: '<path d="M-26,-82 Q-46,-40 -32,2 M26,-82 Q46,-40 32,2 M-10,-84 Q-12,-76 -9,-66 M10,-84 Q12,-76 9,-66" fill="none" stroke="#d9660f" stroke-width="2.6" stroke-linecap="round" opacity=".55"/>',
    top: '<path d="M-4,-82 C-5,-93 0,-99 7,-101 L10,-96 C5,-94 3,-90 4,-82 Z" fill="#7a9a2e" stroke="#3f5a14" stroke-width="1.6" stroke-linejoin="round"/>'
      + leafAt(8, -95, -25, 1.4, '#7cc24a')
      + '<path d="M-4,-88 C-14,-95 -20,-86 -13,-84 C-8,-83 -9,-91 -15,-91" fill="none" stroke="#5f8a2a" stroke-width="1.6" stroke-linecap="round"/>',
  }),

  lemon: () => ({
    inside: '<g fill="#e8c21a" opacity=".45"><circle cx="-34" cy="-62" r="1.3"/><circle cx="-40" cy="-30" r="1.2"/><circle cx="34" cy="-60" r="1.3"/><circle cx="38" cy="-24" r="1.2"/>'
      + '<circle cx="-20" cy="-14" r="1.1"/><circle cx="16" cy="-10" r="1.2"/><circle cx="-4" cy="-72" r="1.1"/><circle cx="24" cy="-74" r="1"/></g>',
    top: leafAt(-8, -84, -150, 1.6, '#6fbf4a') + leafAt(-8, -84, -110, 1.4, '#8fd36a')
      + '<g transform="rotate(-15 14 -96)"><circle cx="14" cy="-96" r="15" fill="#fff6b0" stroke="#e0b21a" stroke-width="3"/>'
      + '<path d="M14,-96 L14,-109 M14,-96 L25,-89.5 M14,-96 L3,-89.5 M14,-96 L25,-102.5 M14,-96 L3,-102.5 M14,-96 L14,-83" stroke="#f5d24a" stroke-width="1.8"/>'
      + '<circle cx="14" cy="-96" r="2" fill="#fff"/></g>',
  }),

  ember: () => ({
    inside: '<ellipse cx="0" cy="-12" rx="30" ry="14" fill="#fff1b0" opacity=".45"/>',
    top: '<g class="flame" style="transform-origin:0px -80px">'
      + '<path d="M0,-80 C-14,-88 -12,-104 -2,-120 C0,-110 8,-106 8,-98 C12,-102 14,-106 13,-112 C24,-98 20,-82 0,-80 Z" fill="#ff8a2a" stroke="#c64a1d" stroke-width="2" stroke-linejoin="round"/>'
      + '<path d="M1,-82 C-6,-88 -4,-98 1,-106 C3,-98 10,-96 9,-90 C10,-86 6,-82 1,-82 Z" fill="#ffe27a"/></g>'
      + '<circle class="light" style="animation-delay:-0.3s" cx="-32" cy="-96" r="2.4" fill="#ff9a3a"/><circle class="light" style="animation-delay:-1.1s" cx="36" cy="-104" r="1.9" fill="#ff9a3a"/>'
      + '<circle class="light" style="animation-delay:-0.7s" cx="-20" cy="-116" r="1.6" fill="#ffb347"/><circle class="light" style="animation-delay:-1.6s" cx="30" cy="-124" r="1.3" fill="#ffb347"/>',
  }),

  // The cap covers the top of the head, shine included.
  toadstool: (c, genes, id) => ({
    defs: `<linearGradient id="${id}cap" x1="0.3" y1="0" x2="0.7" y2="1"><stop offset="0" stop-color="#ff7b6b"/><stop offset="1" stop-color="#e2364a"/></linearGradient>`,
    inside: '<ellipse cx="0" cy="-54" rx="60" ry="8" fill="#b9915f" opacity=".25"/>',
    top: `<path d="M-64,-62 C-64,-112 64,-112 64,-62 Q30,-50 0,-55 Q-30,-50 -64,-62 Z" fill="url(#${id}cap)" stroke="#a8202f" stroke-width="2.4" stroke-linejoin="round"/>`
      + '<g fill="#fffaf0"><circle cx="-34" cy="-78" r="7"/><circle cx="-4" cy="-93" r="8"/><circle cx="28" cy="-82" r="6"/><circle cx="47" cy="-67" r="3.6"/><circle cx="-12" cy="-68" r="3.8"/><circle cx="10" cy="-65" r="2.6"/></g>'
      + '<path d="M-46,-82 Q-36,-100 -14,-103" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/>',
  }),

  watermelon: () => ({
    inside: '<path d="M-60,-16 Q0,-6 60,-16 L60,10 L-60,10 Z" fill="#3e9b46"/><path d="M-60,-16 Q0,-6 60,-16 L60,-11 Q0,-1 -60,-11 Z" fill="#d8f5c4"/>'
      + '<path d="M-60,-2 Q0,8 60,-2" fill="none" stroke="#2f7a34" stroke-width="2.4" opacity=".6"/>'
      + '<g fill="#2b2b36"><ellipse cx="-36" cy="-60" rx="1.7" ry="2.8" transform="rotate(-20 -36 -60)"/><ellipse cx="32" cy="-64" rx="1.7" ry="2.8" transform="rotate(20 32 -64)"/>'
      + '<ellipse cx="0" cy="-74" rx="1.7" ry="2.8"/><ellipse cx="-40" cy="-28" rx="1.7" ry="2.8" transform="rotate(-30 -40 -28)"/><ellipse cx="40" cy="-28" rx="1.7" ry="2.8" transform="rotate(30 40 -28)"/>'
      + '<ellipse cx="-18" cy="-66" rx="1.5" ry="2.5" transform="rotate(-10 -18 -66)"/><ellipse cx="18" cy="-24" rx="1.5" ry="2.5" transform="rotate(15 18 -24)"/></g>',
  }),

  axolotl: (c) => ({
    back: mirrored('<g stroke="#ff6f9a" stroke-width="5" stroke-linecap="round"><path d="M-36,-62 L-60,-80"/><path d="M-42,-52 L-70,-58"/><path d="M-44,-40 L-70,-36"/></g>'
      + '<g fill="#ff9cbd"><circle cx="-62" cy="-82" r="6"/><circle cx="-72" cy="-58" r="6"/><circle cx="-72" cy="-35" r="6"/></g>'),
    inside: `<g fill="${c.edge}" opacity=".45"><circle cx="-30" cy="-62" r="2"/><circle cx="-36" cy="-56" r="1.4"/><circle cx="30" cy="-64" r="1.8"/><circle cx="38" cy="-20" r="2"/><circle cx="-34" cy="-18" r="1.6"/></g>`,
    top: `<path d="M-10,-37 Q0,-29 10,-37" fill="none" stroke="${c.face}" stroke-width="2" stroke-linecap="round"/>`,
  }),

  // Sits in a china cup on its saucer, with no legs.
  teacup: () => ({
    back: '<ellipse cx="0" cy="6" rx="74" ry="10" fill="#fffdf8" stroke="#a7b8d6" stroke-width="2.2"/>',
    top: '<path d="M58,-28 C80,-28 80,-4 54,-6" fill="none" stroke="#a7b8d6" stroke-width="6" stroke-linecap="round"/>'
      + '<path d="M58,-28 C80,-28 80,-4 54,-6" fill="none" stroke="#fffdf8" stroke-width="2.6" stroke-linecap="round"/>'
      + '<path d="M-62,-33 L62,-33 C60,-6 40,6 0,6 C-40,6 -60,-6 -62,-33 Z" fill="#fffdf8" stroke="#a7b8d6" stroke-width="2.4" stroke-linejoin="round"/>'
      + '<path d="M-58,-25 L58,-25" stroke="#7ea2e6" stroke-width="2.2"/>'
      + '<g fill="#7ea2e6"><circle cx="-36" cy="-14" r="3"/><circle cx="-12" cy="-12" r="3"/><circle cx="12" cy="-12" r="3"/><circle cx="36" cy="-14" r="3"/></g>'
      + '<g fill="#ffb3c9"><circle cx="-24" cy="-12" r="2"/><circle cx="0" cy="-11" r="2"/><circle cx="24" cy="-12" r="2"/></g>'
      + '<path class="light" d="M-14,-92 q-6,-8 0,-15 q6,-7 0,-14 M12,-96 q-6,-8 0,-15 q6,-7 0,-14" fill="none" stroke="#b8c8e0" stroke-width="3" stroke-linecap="round" opacity=".8"/>',
  }),

  // The salmon covers the top of the head, shine included.
  sushi: () => ({
    inside: '<g fill="none" stroke="#d9dccd" stroke-width="1.4"><ellipse cx="-34" cy="-20" rx="4" ry="2.4" transform="rotate(-20 -34 -20)"/><ellipse cx="-20" cy="-10" rx="4" ry="2.4" transform="rotate(15 -20 -10)"/>'
      + '<ellipse cx="22" cy="-14" rx="4" ry="2.4" transform="rotate(-30 22 -14)"/><ellipse cx="36" cy="-26" rx="4" ry="2.4" transform="rotate(25 36 -26)"/><ellipse cx="0" cy="-8" rx="4" ry="2.4"/>'
      + '<ellipse cx="-40" cy="-38" rx="4" ry="2.4" transform="rotate(40 -40 -38)"/><ellipse cx="40" cy="-44" rx="4" ry="2.4" transform="rotate(-40 40 -44)"/></g>',
    top: '<path d="M-58,-56 C-50,-100 50,-100 58,-56 C40,-63 -40,-63 -58,-56 Z" fill="#ff9670" stroke="#d9603a" stroke-width="2" stroke-linejoin="round"/>'
      + '<path d="M-42,-70 Q-32,-82 -18,-87 M-14,-66 Q-2,-82 14,-90 M14,-66 Q26,-78 42,-80" fill="none" stroke="#ffe3d6" stroke-width="3.6" stroke-linecap="round"/>'
      + '<ellipse cx="-28" cy="-84" rx="8" ry="3" transform="rotate(-25 -28 -84)" fill="#fff" opacity=".5"/>'
      + '<g transform="translate(46 -8)"><circle cx="0" cy="0" r="7" fill="#9ccf5a" stroke="#5f8f2a" stroke-width="1.6"/><circle cx="-2" cy="-2" r="2" fill="#d8f0b0"/></g>',
  }),

  // A cream ring goes under every eye, wherever the eyes gene puts them.
  owl: (c, genes, id, W, H) => ({
    back: mirrored(`<path d="M-34,-68 L-46,-100 L-16,-80 Z" fill="${c.mid}" stroke="${c.edge}" stroke-width="2.2" stroke-linejoin="round"/>`
      + '<ellipse cx="-52" cy="-30" rx="11" ry="22" transform="rotate(18 -52 -30)" fill="#a8743f" stroke="#7a4e28" stroke-width="2"/>'),
    raw: EYE_LAYOUTS[genes.eyes].map(([across, up]) => `<circle cx="${n(W * across * 0.9)}" cy="${n(H * up)}" r="${n(W * 0.2)}" fill="#fff4dc" stroke="#d9b48a" stroke-width="${n(W * 0.03)}"/>`).join(''),
    inside: '<ellipse cx="0" cy="-14" rx="24" ry="16" fill="#f8ead6" opacity=".8"/>'
      + '<path d="M-12,-18 l4,4 l4,-4 M2,-18 l4,4 l4,-4 M-6,-9 l4,4 l4,-4 M8,-9 l4,4 l4,-4" fill="none" stroke="#a8743f" stroke-width="1.4" stroke-linecap="round" opacity=".7"/>',
    top: '<path d="M-3.4,-40 L3.4,-40 L0,-34.6 Z" fill="#ff9a2a" stroke="#d9781f" stroke-width="1" stroke-linejoin="round"/>',
  }),

  // The shards are a light and a mid tint of the hue, so the gems match the body.
  crystal: (c, genes) => {
    const light = `hsl(${genes.hue} 100% 91%)`, facet = `hsl(${genes.hue} 100% 83%)`;
    const shard = (outer, inner) => `<polygon points="${outer}" fill="${light}" stroke="${c.edge}" stroke-width="2" stroke-linejoin="round"/><polygon points="${inner}" fill="${facet}"/>`;
    return {
      back: shard('-9,-72 0,-124 9,-72', '0,-124 9,-72 0,-72') + shard('-34,-60 -36,-110 -16,-70', '-36,-110 -16,-70 -26,-66')
        + shard('16,-70 38,-108 34,-60', '38,-108 34,-60 26,-66') + shard('-46,-44 -64,-82 -36,-56', '-64,-82 -36,-56 -42,-50')
        + shard('44,-50 62,-86 50,-40', '62,-86 50,-40 46,-46'),
      inside: '<path d="M-44,-62 L-12,-30 L-30,2 M12,-82 L30,-42 L56,-30 M-12,-30 L30,-42" fill="none" stroke="#fff" stroke-opacity=".4" stroke-width="1.6"/>',
      top: twinkle(-60, -100, 7, '#fbf7ff', '#9b7be0', '.2', -0.2) + twinkle(56, -114, 5.5, '#fbf7ff', '#9b7be0', '.24', -1.0)
        + twinkle(66, -64, 4.2, '#fbf7ff', '#9b7be0', '.3', -1.7),
    };
  },

  // Its own outline and the float are in blobSVG(); these sit around it, where it does not float.
  ghost: () => ({
    top: twinkle(-60, -104, 6, '#fff', '#a294d6', '.24', -0.4) + twinkle(58, -118, 4.5, '#fff', '#a294d6', '.3', -1.3)
      + '<path d="M-70,-50 Q-62,-56 -56,-50 M66,-40 Q74,-46 80,-40" fill="none" stroke="#a294d6" stroke-width="2" stroke-linecap="round" opacity=".6"/>',
  }),

  firefly: (c, genes, id) => ({
    defs: `<radialGradient id="${id}lamp"><stop offset="0" stop-color="#fff7a8" stop-opacity=".95"/><stop offset="1" stop-color="#fff7a8" stop-opacity="0"/></radialGradient>`,
    inside: '<g fill="#fff7a8"><circle cx="-30" cy="-20" r="1.8"/><circle cx="-38" cy="-34" r="1.3"/><circle cx="28" cy="-22" r="1.6"/><circle cx="36" cy="-36" r="1.2"/><circle cx="-6" cy="-12" r="1.4"/><circle cx="12" cy="-8" r="1.1"/></g>',
    top: `<path d="M6,-83 C10,-102 24,-112 34,-106" fill="none" stroke="${c.edge}" stroke-width="2.6" stroke-linecap="round"/>`
      + `<g class="halo"><circle cx="37" cy="-104" r="17" fill="url(#${id}lamp)"/><circle cx="37" cy="-104" r="6.5" fill="#fff7a8" stroke="#e0b93a" stroke-width="1.6"/><circle cx="35" cy="-106" r="2" fill="#fff"/></g>`
      + [[-50, -90, 8, 2.2, -0.3], [64, -58, 7, 2, -1.2], [-68, -40, 7, 1.8, -0.8]].map(([x, y, glow, r, delay]) => `<g class="light" style="animation-delay:${delay}s">`
        + `<circle cx="${x}" cy="${y}" r="${glow}" fill="url(#${id}lamp)"/><circle cx="${x}" cy="${y}" r="${r}" fill="#fff7a8" stroke="#c9a12f" stroke-width=".8"/></g>`).join(''),
  }),

  dragon: (c, genes) => ({
    back: mirrored('<g class="wing" style="transform-origin:-36px -56px">'
      + `<path d="M-34,-64 C-54,-98 -86,-96 -88,-70 C-78,-74 -72,-66 -76,-58 C-66,-62 -58,-54 -62,-46 C-54,-50 -46,-48 -40,-44 Z" fill="hsl(${genes.hue} 70% 82%)" stroke="${c.edge}" stroke-width="2.2" stroke-linejoin="round"/>`
      + `<path d="M-38,-60 L-74,-80 M-42,-52 L-70,-60" stroke="${c.edge}" stroke-width="1.4" opacity=".6"/></g>`)
      + `<path d="M46,-10 C66,-8 76,-20 80,-34" fill="none" stroke="${c.edge}" stroke-width="10" stroke-linecap="round"/>`
      + `<path d="M46,-10 C66,-8 76,-20 80,-34" fill="none" stroke="${c.mid}" stroke-width="6" stroke-linecap="round"/>`
      + '<path d="M80,-34 L72,-42 L84,-48 L88,-36 Z" fill="#ff8a7a" stroke="#c9503f" stroke-width="1.6" stroke-linejoin="round"/>',
    inside: '<ellipse cx="0" cy="-10" rx="26" ry="18" fill="#fff6d6" opacity=".75"/><path d="M-20,-16 Q0,-10 20,-16 M-22,-6 Q0,0 22,-6" fill="none" stroke="#e6c98a" stroke-width="1.6"/>',
    top: mirrored('<path d="M-18,-80 Q-26,-96 -15,-104 Q-15,-91 -8,-83 Z" fill="#fff1cf" stroke="#c9a46a" stroke-width="1.6" stroke-linejoin="round"/>'),
  }),

  pirate: () => ({
    inside: '<path d="M-60,-22 L60,-22 L60,10 L-60,10 Z" fill="#fffdf7"/><path d="M-60,-17 L60,-17 M-60,-9 L60,-9 M-60,-1 L60,-1" stroke="#2f5fa6" stroke-width="3.4"/>',
    top: '<path d="M-38,-62 C-32,-92 32,-92 38,-62 Q0,-72 -38,-62 Z" fill="#e0414f" stroke="#a8202f" stroke-width="2" stroke-linejoin="round"/>'
      + '<g fill="#fff"><circle cx="-20" cy="-76" r="2.4"/><circle cx="0" cy="-82" r="2.4"/><circle cx="18" cy="-76" r="2.4"/><circle cx="-8" cy="-70" r="1.8"/><circle cx="9" cy="-70" r="1.8"/></g>'
      + '<path d="M35,-68 L54,-78 L51,-63 Z" fill="#e0414f" stroke="#a8202f" stroke-width="1.8" stroke-linejoin="round"/>'
      + '<path d="M35,-65 L52,-54 L42,-50 Z" fill="#e0414f" stroke="#a8202f" stroke-width="1.8" stroke-linejoin="round"/>'
      + '<circle cx="-50" cy="-37" r="5" fill="none" stroke="#f2b632" stroke-width="2.4"/>',
  }),

  robot: (c, genes, id) => ({
    defs: `<radialGradient id="${id}bulb"><stop offset="0" stop-color="#ffb3bd" stop-opacity=".9"/><stop offset="1" stop-color="#ffb3bd" stop-opacity="0"/></radialGradient>`,
    back: mirrored('<circle cx="-54" cy="-44" r="9" fill="#c9d1dd" stroke="#6b7689" stroke-width="2"/><circle cx="-54" cy="-44" r="3" fill="#6b7689"/>'),
    inside: '<path d="M-60,-26 L60,-26" stroke="#6b7689" stroke-width="2" opacity=".5"/>'
      + '<g fill="#8d98ab"><circle cx="-40" cy="-21" r="1.6"/><circle cx="-24" cy="-21" r="1.6"/><circle cx="24" cy="-21" r="1.6"/><circle cx="40" cy="-21" r="1.6"/></g>'
      + '<rect x="-15" y="-17" width="8" height="5" rx="1.5" fill="#5ad1ff"/><rect x="-4" y="-17" width="8" height="5" rx="1.5" fill="#8be25f"/><rect x="7" y="-17" width="8" height="5" rx="1.5" fill="#ffd65a"/>',
    top: '<path d="M0,-84 L0,-102" stroke="#6b7689" stroke-width="3" stroke-linecap="round"/>'
      + `<g class="halo"><circle cx="0" cy="-107" r="14" fill="url(#${id}bulb)"/><circle cx="0" cy="-107" r="5.6" fill="#ff5a6a" stroke="#b8263a" stroke-width="1.6"/><circle cx="-1.6" cy="-108.6" r="1.6" fill="#fff"/></g>`,
  }),

  witch: () => ({
    top: '<path d="M-26,-74 C-18,-98 -6,-124 16,-132 C6,-118 8,-100 26,-74 Z" fill="#4a2e80" stroke="#24163f" stroke-width="2" stroke-linejoin="round"/>'
      + '<path d="M-23,-80 Q0,-86 24,-80 L25,-73 Q0,-79 -25,-73 Z" fill="#ffd65a"/>'
      + '<rect x="-5" y="-85" width="10" height="9" rx="1.5" fill="none" stroke="#c9951a" stroke-width="1.8"/>'
      + '<ellipse cx="0" cy="-72" rx="46" ry="9" fill="#3a2466" stroke="#24163f" stroke-width="2"/>'
      + twinkle(30, -112, 6.5, '#ffe27a', '#c9951a', '.22', -0.5) + twinkle(-52, -96, 4.4, '#fff', '#6c4fb0', '.3', -1.4),
  }),

  butterfly: (c) => ({
    back: mirrored('<g class="wing" style="transform-origin:-33px -48px">'
      + '<path d="M-30,-60 C-56,-108 -94,-98 -84,-62 C-78,-46 -56,-46 -36,-52 Z" fill="#8ed8ff" stroke="#3f8fc0" stroke-width="2" stroke-linejoin="round"/>'
      + '<path d="M-36,-44 C-70,-48 -86,-16 -62,-10 C-50,-8 -42,-24 -36,-34 Z" fill="#ffd27a" stroke="#d99a1f" stroke-width="2" stroke-linejoin="round"/>'
      + '<g fill="#fff" opacity=".8"><circle cx="-66" cy="-78" r="5"/><circle cx="-52" cy="-64" r="3"/><circle cx="-62" cy="-24" r="4"/></g>'
      + '<circle cx="-74" cy="-66" r="2.4" fill="#ff7fb0"/></g>'),
    top: mirrored(`<path d="M-6,-83 C-8,-96 -16,-106 -24,-102 C-28,-100 -26,-94 -21,-96" fill="none" stroke="${c.face}" stroke-width="2.2" stroke-linecap="round"/>`),
  }),

  // Six arcs, all centred on (0, -18), from the outside in.
  rainbow: () => {
    const cloud = '<g fill="#fff" stroke="#c9d8f0" stroke-width="1.4"><circle cx="-82" cy="-20" r="9"/><circle cx="-70" cy="-25" r="11"/><circle cx="-60" cy="-18" r="8"/></g>'
      + '<ellipse cx="-71" cy="-14" rx="19" ry="6" fill="#fff"/>';
    return {
      back: [['#ff7f7f', 88], ['#ffb35c', 81], ['#ffe066', 74], ['#86d96a', 67], ['#6cb6ff', 60], ['#b18cff', 53]]
        .map(([colour, r]) => `<path d="M-${r},-18 A${r},${r} 0 0 1 ${r},-18" fill="none" stroke="${colour}" stroke-width="7.5"/>`).join(''),
      inside: '<path d="M-60,-22 Q0,-40 60,-22" fill="none" stroke="#ffd6f0" stroke-width="6" opacity=".55"/>',
      top: mirrored(cloud),
    };
  },

  unicorn: (c) => ({
    back: '<circle cx="-28" cy="-82" r="11" fill="#fff0a8"/><circle cx="-44" cy="-66" r="12" fill="#ffc2e2"/><circle cx="-52" cy="-46" r="11" fill="#c9b8ff"/>'
      + '<circle cx="-54" cy="-24" r="10" fill="#b8e6ff"/><circle cx="-50" cy="-6" r="8" fill="#ffc2e2"/>'
      + mirrored(`<polygon points="-30,-66 -34,-90 -16,-78" fill="${c.mid}" stroke="${c.edge}" stroke-width="2" stroke-linejoin="round"/>`),
    top: '<polygon points="-6.5,-82 0,-122 6.5,-82" fill="#ffe07a" stroke="#c9951a" stroke-width="1.8" stroke-linejoin="round"/>'
      + '<path d="M-5,-89 L4.6,-93 M-3.6,-98 L3.4,-101 M-2.3,-107 L2.2,-109" stroke="#c9951a" stroke-width="1.4" stroke-linecap="round"/>'
      + twinkle(30, -110, 6, '#fff', c.edge, '.25', -0.6) + twinkle(60, -76, 4.5, '#fff', c.edge, '.3', -1.5),
  }),

  royal: () => ({
    back: '<path d="M-44,-58 C-70,-32 -78,-2 -68,8 L68,8 C78,-2 70,-32 44,-58 Z" fill="#d93a4f" stroke="#9e2033" stroke-width="2" stroke-linejoin="round"/>'
      + '<path d="M-58,-24 C-66,-12 -68,0 -64,6 M58,-24 C66,-12 68,0 64,6" fill="none" stroke="#9e2033" stroke-width="1.6" opacity=".5"/>',
    inside: '<path d="M-60,-24 Q0,-6 60,-24 L60,-15 Q0,3 -60,-15 Z" fill="#fffdf5"/>'
      + '<g fill="#2b2b36"><path d="M-36,-16 l1.6,3 l1.6,-3 Z"/><path d="M-16,-12 l1.6,3 l1.6,-3 Z"/><path d="M6,-11 l1.6,3 l1.6,-3 Z"/><path d="M28,-15 l1.6,3 l1.6,-3 Z"/></g>',
    top: '<path d="M-22,-80 L-26,-104 L-12,-92 L0,-112 L12,-92 L26,-104 L22,-80 Q0,-84 -22,-80 Z" fill="#ffd65a" stroke="#c9951a" stroke-width="2" stroke-linejoin="round"/>'
      + '<circle cx="0" cy="-96" r="3.4" fill="#e0414f" stroke="#9e2033" stroke-width="1"/><circle cx="-15" cy="-87" r="2.6" fill="#5ad1ff" stroke="#2f86b0" stroke-width="1"/>'
      + '<circle cx="15" cy="-87" r="2.6" fill="#8be25f" stroke="#4f9a2a" stroke-width="1"/>'
      + '<g fill="#fff2b0"><circle cx="-26" cy="-105" r="2"/><circle cx="0" cy="-113" r="2"/><circle cx="26" cy="-105" r="2"/></g>',
  }),

  // The helmet is a glass circle around the whole blob.
  astronaut: () => ({
    top: '<circle cx="0" cy="-46" r="60" fill="#e8f4ff" fill-opacity=".2" stroke="#dfe7f2" stroke-width="5"/><circle cx="0" cy="-46" r="60" fill="none" stroke="#9aa8bd" stroke-width="1.2"/>'
      + '<path d="M-38,-84 Q-54,-66 -52,-40 M-30,-94 Q-34,-90 -38,-86" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".85"/>'
      + '<ellipse cx="0" cy="6" rx="48" ry="8" fill="#d7dee9" stroke="#7d8aa0" stroke-width="2"/>'
      + '<path d="M34,-94 L44,-114" stroke="#7d8aa0" stroke-width="2.4" stroke-linecap="round"/>'
      + '<circle class="halo" cx="45" cy="-117" r="4" fill="#ffd65a" stroke="#c9951a" stroke-width="1.2"/>'
      + twinkle(-74, -104, 5.5, '#fff', '#5a78c9', '.25', -0.3) + twinkle(76, -60, 4.2, '#fff', '#5a78c9', '.3', -1.2)
      + '<circle class="light" style="animation-delay:-0.9s" cx="-78" cy="-62" r="1.8" fill="#fff"/><circle class="light" style="animation-delay:-1.8s" cx="72" cy="-102" r="1.6" fill="#fff"/>',
  }),
};

// How some elements change the legs, the ground shadow or the body, in blobSVG(). Shadow numbers
// are multiples of W (cx, rx, ry) and H (cy) and an opacity, from the reference drawings.
const BODY_RULES = {
  bubble: { body: '.92' },
  chick: { legColours: ['#ffa23a', '#d9781f'] },
  owl: { owlFeet: true },
  robot: { robotLegs: true },
  teacup: { noLegs: true, shadow: [0.08, 0.107, 1.28, 0.18, '.32'] },
  ghost: { noLegs: true, float: 0.17, shadow: [0.04, 0.048, 0.75, 0.15, '.14'] },
  astronaut: { shadow: [0.08, 0.07, 1.13, 0.2, '.32'] },
  royal: { shadow: [0.08, 0.02, 1.17, 0.2, '.32'] },
};

// The extra shapes for an element: `back` goes behind the body, `inside` is clipped to the body,
// and `top` goes in front of everything. Some also bring gradients in `defs`.
function elementParts(genes, W, H, random, id) {
  let back = '', inside = '', top = '';
  const element = genes.element;

  if (LOOKS[element]) {
    const look = LOOKS[element](colours(genes), genes, id, W, H);
    const scaled = (shapes) => (shapes ? `<g transform="scale(${(W / 52.8).toFixed(4)})">${shapes}</g>` : '');
    return { back: scaled(look.back), inside: (look.raw || '') + scaled(look.inside), top: scaled(look.top), defs: look.defs || '' };
  }

  if (element === 'forest') {
    back = leaf(-W * 0.8, -H * 0.32, 205, W * 0.42) + leaf(W * 0.82, -H * 0.3, -25, W * 0.4);
    const fx = W * 0.4, fy = -H * 0.8;
    let petals = '';
    for (let i = 0; i < 5; i++) petals += `<ellipse cx="${n(fx)}" cy="${n(fy - W * 0.11)}" rx="${n(W * 0.065)}" ry="${n(W * 0.11)}" transform="rotate(${i * 72} ${n(fx)} ${n(fy)})" fill="#fff" stroke="#d9d3c0" stroke-width="${n(W * 0.012)}"/>`;
    top = `<g class="sprout" style="transform-origin:${n(W * 0.2)}px ${n(-H * 0.9)}px">`
      + `<path d="M${n(-W * 0.5)},${n(-H * 0.84)} C${n(-W * 0.7)},${n(-H * 1.12)} ${n(-W * 0.3)},${n(-H * 1.16)} ${n(-W * 0.38)},${n(-H * 0.98)}" fill="none" stroke="#2f7d2a" stroke-width="${n(W * 0.04)}" stroke-linecap="round"/>`
      + leaf(-W * 0.1, -H * 0.95, -160, W * 0.42) + leaf(W * 0.1, -H * 0.97, -55, W * 0.5) + leaf(W * 0.3, -H * 0.88, -5, W * 0.48)
      + petals + `<circle cx="${n(fx)}" cy="${n(fy)}" r="${n(W * 0.06)}" fill="#ffcf3a" stroke="#d98a12" stroke-width="${n(W * 0.014)}"/></g>`;
  }

  if (element === 'frost') {
    for (const [degrees, reach] of [[-70, 1.5], [-40, 1.75], [-8, 2.0], [26, 1.7], [58, 1.55]]) {
      const angle = (degrees * Math.PI) / 180;
      const point = (r, shift) => `${n(W * 0.8 * r * Math.sin(angle + shift))},${n(-H * 0.42 - H * 0.58 * r * Math.cos(angle + shift))}`;
      back += `<polygon points="${point(0.6, -0.2)} ${point(reach, 0)} ${point(0.6, 0.2)}" fill="#bfeaff" stroke="#3f8fd0" stroke-width="${n(W * 0.02)}" stroke-linejoin="round"/>`
        + `<polygon points="${point(0.6, 0)} ${point(reach, 0)} ${point(0.6, 0.2)}" fill="#6fc3f2"/>`
        + `<polygon points="${point(0.75, -0.13)} ${point(reach * 0.9, -0.02)} ${point(0.75, -0.06)}" fill="#fff" opacity=".8"/>`;
    }
    inside = `<path d="M${n(-W * 1.1)},${n(-H * 1.1)} L${n(W * 1.1)},${n(-H * 1.1)} L${n(W * 1.1)},${n(-H * 0.76)} Q${n(W * 0.6)},${n(-H * 0.66)} ${n(W * 0.42)},${n(-H * 0.8)} Q${n(W * 0.24)},${n(-H * 0.92)} ${n(W * 0.06)},${n(-H * 0.84)} Q${n(-W * 0.14)},${n(-H * 0.74)} ${n(-W * 0.32)},${n(-H * 0.84)} Q${n(-W * 0.5)},${n(-H * 0.93)} ${n(-W * 0.66)},${n(-H * 0.74)} L${n(-W * 1.1)},${n(-H * 0.7)} Z" fill="#f6fcff" opacity=".93"/>`;
    top = sparkle(-W * 0.95, -H * 0.9, W * 0.09, -0.3) + sparkle(W * 1.0, -H * 0.6, W * 0.07, -1.2) + sparkle(W * 0.5, -H * 1.3, W * 0.06, -0.8);
  }

  if (element === 'light') {
    const wing = `<g class="wing" style="transform-origin:${n(-W * 0.7)}px ${n(-H * 0.5)}px">`
      + `<path d="M${n(-W * 0.7)},${n(-H * 0.6)} C${n(-W * 1.1)},${n(-H * 1.1)} ${n(-W * 1.6)},${n(-H * 1.0)} ${n(-W * 1.55)},${n(-H * 0.72)} C${n(-W * 1.5)},${n(-H * 0.6)} ${n(-W * 1.4)},${n(-H * 0.56)} ${n(-W * 1.36)},${n(-H * 0.5)} C${n(-W * 1.3)},${n(-H * 0.42)} ${n(-W * 1.2)},${n(-H * 0.4)} ${n(-W * 1.14)},${n(-H * 0.36)} C${n(-W * 1.0)},${n(-H * 0.3)} ${n(-W * 0.85)},${n(-H * 0.3)} ${n(-W * 0.7)},${n(-H * 0.36)} Z" fill="url(#feather)" stroke="#c9a55a" stroke-width="${n(W * 0.022)}" stroke-linejoin="round"/>`
      + `<path d="M${n(-W * 0.86)},${n(-H * 0.62)} Q${n(-W * 1.2)},${n(-H * 0.84)} ${n(-W * 1.42)},${n(-H * 0.7)} M${n(-W * 0.84)},${n(-H * 0.5)} Q${n(-W * 1.1)},${n(-H * 0.64)} ${n(-W * 1.28)},${n(-H * 0.52)}" fill="none" stroke="#d8bd7c" stroke-width="${n(W * 0.02)}" stroke-linecap="round"/></g>`;
    back = wing + `<g transform="scale(-1 1)">${wing}</g>`;
    top = `<g class="halo"><ellipse cx="0" cy="${n(-H * 1.2)}" rx="${n(W * 0.42)}" ry="${n(W * 0.11)}" fill="none" stroke="#fff3b0" stroke-opacity=".45" stroke-width="${n(W * 0.12)}"/>`
      + `<ellipse cx="0" cy="${n(-H * 1.2)}" rx="${n(W * 0.42)}" ry="${n(W * 0.11)}" fill="none" stroke="#ffd65a" stroke-width="${n(W * 0.05)}"/></g>`
      + sparkle(-W * 0.8, -H * 1.15, W * 0.07, -0.5) + sparkle(W * 0.85, -H * 1.05, W * 0.06, -1.4);
  }

  if (element === 'shadow') {
    const flames = (s) => `M${n(-W * 1.1 * s)},${n(-H * 0.05)} C${n(-W * 1.5 * s)},${n(-H * 0.5 * s)} ${n(-W * 1.0 * s)},${n(-H * 0.8 * s)} ${n(-W * 1.15 * s)},${n(-H * 1.25 * s)} `
      + `C${n(-W * 0.8 * s)},${n(-H * 1.0 * s)} ${n(-W * 0.6 * s)},${n(-H * 1.2 * s)} ${n(-W * 0.45 * s)},${n(-H * 1.55 * s)} `
      + `C${n(-W * 0.3 * s)},${n(-H * 1.2 * s)} ${n(-W * 0.05 * s)},${n(-H * 1.3 * s)} ${n(W * 0.15 * s)},${n(-H * 1.7 * s)} `
      + `C${n(W * 0.3 * s)},${n(-H * 1.3 * s)} ${n(W * 0.6 * s)},${n(-H * 1.2 * s)} ${n(W * 0.85 * s)},${n(-H * 1.45 * s)} `
      + `C${n(W * 0.85 * s)},${n(-H * 1.0 * s)} ${n(W * 1.5 * s)},${n(-H * 0.6 * s)} ${n(W * 1.1 * s)},${n(-H * 0.05)} Z`;
    back = `<g class="flame"><path d="${flames(0.92)}" fill="#4a1ea8" opacity=".9"/><path d="${flames(0.8)}" fill="#7b3ff2"/><path d="${flames(0.66)}" fill="#b98cff" opacity=".8"/></g>`;
  }

  if (element === 'galaxy') {
    inside = `<ellipse cx="${n(-W * 0.3)}" cy="${n(-H * 0.3)}" rx="${n(W * 0.6)}" ry="${n(H * 0.3)}" fill="url(#pink)"/><ellipse cx="${n(W * 0.35)}" cy="${n(-H * 0.6)}" rx="${n(W * 0.5)}" ry="${n(H * 0.32)}" fill="url(#cyan)"/>`;
    for (let i = 0; i < 26; i++) inside += `<circle cx="${n((random() - 0.5) * W * 1.9)}" cy="${n(-H * random())}" r="${n(W * (0.008 + random() * 0.016))}" fill="#fff" opacity="${n(0.5 + random() * 0.5)}"/>`;
    const ring = (sweep) => `<path d="M${n(-W * 1.2)},0 A${n(W * 1.2)},${n(H * 0.26)} 0 0 ${sweep} ${n(W * 1.2)},0" fill="none" stroke="#fff0b8" stroke-opacity=".35" stroke-width="${n(W * 0.1)}"/>`
      + `<path d="M${n(-W * 1.2)},0 A${n(W * 1.2)},${n(H * 0.26)} 0 0 ${sweep} ${n(W * 1.2)},0" fill="none" stroke="#ffd98a" stroke-width="${n(W * 0.035)}" stroke-linecap="round"/>`;
    const place = `transform="translate(0 ${n(-H * 0.45)}) rotate(-14)"`;
    back = `<g ${place}><g class="orbit">${ring(1)}</g></g>`;
    top = `<g ${place}><g class="orbit">${ring(0)}${sparkle(W * 1.2, 0, W * 0.16, -0.4)}</g></g>` + sparkle(-W * 0.9, -H * 1.0, W * 0.06, -1.1);
  }

  if (element === 'blossom') {
    top = flower(-W * 0.56, -H * 0.66, W * 0.15) + flower(-W * 0.38, -H * 0.87, W * 0.2) + flower(-W * 0.1, -H * 0.99, W * 0.16)
      + `<ellipse cx="${n(W * 0.5)}" cy="${n(-H * 0.86)}" rx="${n(W * 0.07)}" ry="${n(W * 0.04)}" transform="rotate(-30 ${n(W * 0.5)} ${n(-H * 0.86)})" fill="#ffc8e0"/>`
      + `<ellipse cx="${n(W * 0.74)}" cy="${n(-H * 0.4)}" rx="${n(W * 0.06)}" ry="${n(W * 0.035)}" transform="rotate(40 ${n(W * 0.74)} ${n(-H * 0.4)})" fill="#ffc8e0"/>`;
  }

  if (element === 'moon') {
    const x = W * 0.24, y = -H * 0.82, r = W * 0.14;
    inside = `<circle cx="${n(x)}" cy="${n(y)}" r="${n(r * 2.2)}" fill="url(#heat)" opacity=".5"/>`
      + `<path d="M${n(x)},${n(y - r)} A${n(r)},${n(r)} 0 1 0 ${n(x)},${n(y + r)} A${n(r * 0.74)},${n(r * 0.74)} 0 1 1 ${n(x)},${n(y - r)} Z" fill="#ffe9a8"/>`;
    top = sparkle(-W * 0.85, -H * 0.8, W * 0.08, -0.4) + sparkle(W * 0.9, -H * 0.55, W * 0.06, -1.3) + sparkle(-W * 0.3, -H * 1.14, W * 0.05, -0.9);
  }

  if (element === 'drippy') {
    const c = colours(genes);
    back = `<ellipse cx="0" cy="${n(-H * 0.03)}" rx="${n(W * 1.32)}" ry="${n(H * 0.15)}" fill="${c.mid}" stroke="${c.edge}" stroke-width="${n(W * 0.04)}"/>`
      + `<ellipse cx="${n(-W * 0.7)}" cy="${n(-H * 0.07)}" rx="${n(W * 0.3)}" ry="${n(H * 0.03)}" fill="#fff" opacity=".45"/>`;
    inside = `<path d="M${n(-W * 1.1)},${n(-H * 1.1)} L${n(W * 1.1)},${n(-H * 1.1)} L${n(W * 1.1)},${n(-H * 0.62)} Q${n(W * 0.95)},${n(-H * 0.5)} ${n(W * 0.8)},${n(-H * 0.62)} L${n(W * 0.8)},${n(-H * 0.72)} `
      + `Q${n(W * 0.65)},${n(-H * 0.82)} ${n(W * 0.5)},${n(-H * 0.72)} L${n(W * 0.5)},${n(-H * 0.3)} Q${n(W * 0.39)},${n(-H * 0.18)} ${n(W * 0.28)},${n(-H * 0.3)} L${n(W * 0.28)},${n(-H * 0.76)} `
      + `Q${n(W * 0.1)},${n(-H * 0.86)} ${n(-W * 0.08)},${n(-H * 0.76)} L${n(-W * 0.08)},${n(-H * 0.7)} Q${n(-W * 0.22)},${n(-H * 0.6)} ${n(-W * 0.36)},${n(-H * 0.7)} L${n(-W * 0.36)},${n(-H * 0.76)} `
      + `Q${n(-W * 0.52)},${n(-H * 0.86)} ${n(-W * 0.68)},${n(-H * 0.74)} L${n(-W * 0.68)},${n(-H * 0.4)} Q${n(-W * 0.8)},${n(-H * 0.28)} ${n(-W * 0.92)},${n(-H * 0.4)} L${n(-W * 1.1)},${n(-H * 0.6)} Z" fill="${c.core}" opacity=".8"/>`;
    top = sparkle(W * 0.9, -H * 0.95, W * 0.08, -0.6);
  }

  if (element === 'storm') {
    const cx = W * 0.3, cy = -H * 1.26;
    top = `<polygon class="bolt" points="${n(cx + W * 0.1)},${n(cy + H * 0.1)} ${n(cx - W * 0.1)},${n(cy + H * 0.3)} ${n(cx + W * 0.04)},${n(cy + H * 0.3)} ${n(cx - W * 0.12)},${n(cy + H * 0.5)} ${n(cx + W * 0.2)},${n(cy + H * 0.24)} ${n(cx + W * 0.07)},${n(cy + H * 0.24)} ${n(cx + W * 0.2)},${n(cy + H * 0.1)}" fill="#ffe14d" stroke="#c98a12" stroke-width="${n(W * 0.02)}" stroke-linejoin="round"/>`
      + `<g class="halo"><ellipse cx="${n(cx)}" cy="${n(cy + H * 0.1)}" rx="${n(W * 0.46)}" ry="${n(H * 0.1)}" fill="#aab2cc"/>`
      + `<circle cx="${n(cx - W * 0.24)}" cy="${n(cy + H * 0.02)}" r="${n(W * 0.17)}" fill="#e9edf8"/><circle cx="${n(cx + W * 0.02)}" cy="${n(cy - H * 0.06)}" r="${n(W * 0.23)}" fill="#f5f7fd"/>`
      + `<circle cx="${n(cx + W * 0.28)}" cy="${n(cy + H * 0.03)}" r="${n(W * 0.16)}" fill="#e9edf8"/></g>`;
  }

  if (element === 'cake') {
    inside = `<path d="M${n(-W * 1.1)},${n(-H * 1.1)} L${n(W * 1.1)},${n(-H * 1.1)} L${n(W * 1.1)},${n(-H * 0.72)} Q${n(W * 0.74)},${n(-H * 0.58)} ${n(W * 0.5)},${n(-H * 0.74)} Q${n(W * 0.3)},${n(-H * 0.86)} ${n(W * 0.1)},${n(-H * 0.76)} Q${n(-W * 0.12)},${n(-H * 0.64)} ${n(-W * 0.34)},${n(-H * 0.78)} Q${n(-W * 0.54)},${n(-H * 0.88)} ${n(-W * 0.72)},${n(-H * 0.7)} L${n(-W * 1.1)},${n(-H * 0.66)} Z" fill="#fff6ea" opacity=".96"/>`;
    const SPRINKLES = ['#ff5a7a', '#5ad1ff', '#ffd65a', '#8be25f', '#b98cff'];
    for (let i = 0; i < 12; i++) {
      const x = (random() - 0.5) * W * 1.2, y = -H * (0.8 + random() * 0.16);
      inside += `<path d="M${n(x)},${n(y)} l${n(W * 0.07)},0" transform="rotate(${n(random() * 180)} ${n(x)} ${n(y)})" stroke="${SPRINKLES[i % 5]}" stroke-width="${n(W * 0.03)}" stroke-linecap="round"/>`;
    }
    const y = -H * 0.98;
    top = `<path d="M0,${n(y)} C${n(W * 0.22)},${n(y - H * 0.02)} ${n(W * 0.26)},${n(y - H * 0.22)} ${n(W * 0.13)},${n(y - H * 0.29)} C${n(W * 0.05)},${n(y - H * 0.33)} ${n(-W * 0.05)},${n(y - H * 0.33)} ${n(-W * 0.13)},${n(y - H * 0.29)} C${n(-W * 0.26)},${n(y - H * 0.22)} ${n(-W * 0.22)},${n(y - H * 0.02)} 0,${n(y)} Z" fill="#ff3b5c" stroke="#a3122c" stroke-width="${n(W * 0.025)}" stroke-linejoin="round"/>`
      + `<ellipse cx="${n(-W * 0.07)}" cy="${n(y - H * 0.2)}" rx="${n(W * 0.04)}" ry="${n(H * 0.05)}" fill="#fff" opacity=".6"/>`
      + leaf(0, y - H * 0.3, -150, W * 0.16) + leaf(0, y - H * 0.3, -30, W * 0.16) + leaf(0, y - H * 0.3, -90, W * 0.14);
  }
  return { back, inside, top };
}

// A heart and a five-point star, drawn about (0, 0) and about 13 and 12 across.
const HEART = 'M0,3 C-6,-2 -6,-7 -2.5,-7 C-1,-7 0,-6 0,-5 C0,-6 1,-7 2.5,-7 C6,-7 6,-2 0,3 Z';
const STAR = '0.0,-6.0 1.5,-2.1 5.7,-1.9 2.5,0.8 3.5,4.9 0.0,2.6 -3.5,4.9 -2.5,0.8 -5.7,-1.9 -1.5,-2.1';

// Where each pattern's marks go, from the reference drawings at size 80 (W 52.8, H 84):
// [x, y, radius or scale]. Fixed, so a blob looks the same every time it is drawn.
const FRECKLES = [[-25, -43, 1.3], [-29, -40, 1.1], [-22, -40.8, 1], [25, -43, 1.3], [29, -40, 1.1], [22, -40.8, 1], [-6, -68, 1.2], [4, -72, 1.3], [10, -66, 1]];
const SPOTS = [[-34, -62, 8], [30, -70, 6], [40, -28, 7], [-40, -20, 6], [-8, -12, 5], [12, -80, 3.5], [22, -12, 3.5]];
const STRIPES = [[-70, -88], [-22, -38], [-4, -18]];
const HEARTS = [[-34, -62, 1.5], [30, -68, 1.2], [38, -24, 1.4], [-40, -18, 1.1], [-6, -10, 1], [10, -78, 0.9]];
const STARS = [[-34, -62, 1.4], [30, -68, 1.1], [38, -24, 1.3], [-40, -18, 1], [-6, -10, 0.9], [10, -78, 0.8]];

// The pattern, drawn inside the body under the face, in a deeper shade of the blob's own colour.
function patternLayer(genes, W, H, c) {
  const kind = patternBand(genes.pattern);
  if (kind === 'none') return '';
  const x = (value) => n((W * value) / 52.8);
  const y = (value) => n((H * value) / 84);
  const unit = W / 52.8;
  const own = OWN_PALETTE.includes(genes.element);
  const deep = own ? c.edge : `hsl(${genes.hue} 65% 60%)`;
  const placed = (shape, [px, py, scale]) => `<${shape} transform="translate(${x(px)} ${y(py)}) scale(${(scale * unit).toFixed(3)})"/>`;

  if (kind === 'freckles') {
    return `<g fill="hsl(${(genes.hue + 330) % 360} 45% 40%)" opacity=".6">`
      + FRECKLES.map(([px, py, r]) => `<circle cx="${x(px)}" cy="${y(py)}" r="${n(r * unit)}"/>`).join('') + '</g>';
  }
  if (kind === 'spots') {
    return `<g fill="${deep}" opacity="${own ? '.35' : '.45'}">`
      + SPOTS.map(([px, py, r]) => `<circle cx="${x(px)}" cy="${y(py)}" r="${n(r * unit)}"/>`).join('') + '</g>';
  }
  if (kind === 'stripes') {
    return `<g fill="none" stroke="${deep}" stroke-width="${n(7 * unit)}" opacity="${own ? '.35' : '.42'}">`
      + STRIPES.map(([edge, middle]) => `<path d="M${x(-60)},${y(edge)} Q0,${y(middle)} ${x(60)},${y(edge)}"/>`).join('') + '</g>';
  }
  if (kind === 'hearts') {
    return `<g fill="#ff7fae">` + HEARTS.map((spot) => placed(`path d="${HEART}"`, spot)).join('') + '</g>';
  }
  return `<g fill="#ffe27a" stroke="#d9a520" stroke-width=".5">` + STARS.map((spot) => placed(`polygon points="${STAR}"`, spot)).join('') + '</g>';
}

function bodyPath(shape, W, H, element) {
  // A ghost has its own outline whatever the shape gene says: the dome's top half, then straight
  // sides down to a wavy hem with four scallops.
  if (element === 'ghost') {
    return `M${n(-W)},${n(-H * 0.3)} C${n(-W)},${n(-H * 0.66)} ${n(-W * 0.62)},${n(-H)} 0,${n(-H)} C${n(W * 0.62)},${n(-H)} ${n(W)},${n(-H * 0.66)} ${n(W)},${n(-H * 0.3)} L${n(W)},0 `
      + `Q${n(W * 0.833)},${n(-H * 0.119)} ${n(W * 0.667)},0 Q${n(W * 0.5)},${n(H * 0.119)} ${n(W * 0.333)},0 Q${n(W * 0.167)},${n(-H * 0.119)} 0,0 `
      + `Q${n(-W * 0.167)},${n(H * 0.119)} ${n(-W * 0.333)},0 Q${n(-W * 0.5)},${n(-H * 0.119)} ${n(-W * 0.667)},0 Q${n(-W * 0.833)},${n(H * 0.119)} ${n(-W)},0 Z`;
  }
  if (shape === 'dome') {
    return `M0,0 C${n(W * 0.7)},0 ${n(W * 1.04)},${n(-H * 0.06)} ${n(W)},${n(-H * 0.3)} C${n(W)},${n(-H * 0.66)} ${n(W * 0.62)},${n(-H)} 0,${n(-H)} `
      + `C${n(-W * 0.62)},${n(-H)} ${n(-W)},${n(-H * 0.66)} ${n(-W)},${n(-H * 0.3)} C${n(-W * 1.04)},${n(-H * 0.06)} ${n(-W * 0.7)},0 0,0 Z`;
  }
  // mound: a small round head that flares out into a wide skirt
  return `M${n(-W)},${n(-H * 0.04)} C${n(-W * 1.03)},${n(-H * 0.32)} ${n(-W * 0.8)},${n(-H * 0.56)} ${n(-W * 0.64)},${n(-H * 0.78)} `
    + `C${n(-W * 0.54)},${n(-H * 0.95)} ${n(-W * 0.3)},${n(-H)} 0,${n(-H)} C${n(W * 0.3)},${n(-H)} ${n(W * 0.54)},${n(-H * 0.95)} ${n(W * 0.64)},${n(-H * 0.78)} `
    + `C${n(W * 0.8)},${n(-H * 0.56)} ${n(W * 1.03)},${n(-H * 0.32)} ${n(W)},${n(-H * 0.04)} Q${n(W * 0.5)},${n(H * 0.04)} 0,${n(H * 0.02)} Q${n(-W * 0.5)},${n(H * 0.04)} ${n(-W)},${n(-H * 0.04)} Z`;
}

// Turn a slime's genes into its SVG shapes. On land it gets a shadow on the grass in place of
// Blossom Pond's ripples, and in the golden light a pool of its own light.
// An elder's spectacles: a thin gold rim round each eye, a bridge between neighbouring
// eyes, and short arms from the outer two towards the sides. Drawn from the eye layout,
// so they fit every eye count. A faint lens lets the eye show through.
function spectacles(genes, W, H, eye) {
  const eyes = EYE_LAYOUTS[genes.eyes].map(([across, up]) => [W * across * 0.9, H * up]);
  const r = eye * 2.1;
  const pen = `fill="none" stroke="#c9962b" stroke-width="${n(eye * 0.42)}" stroke-linecap="round"`;
  let marks = eyes.map(([x, y]) => `<circle cx="${n(x)}" cy="${n(y)}" r="${n(r)}" fill="#fff" fill-opacity=".18"/>`
    + `<circle cx="${n(x)}" cy="${n(y)}" r="${n(r)}" ${pen}/>`).join('');
  for (let i = 1; i < eyes.length; i++) {
    const [x1, y1] = eyes[i - 1], [x2, y2] = eyes[i];
    const gap = Math.hypot(x2 - x1, y2 - y1);
    if (gap <= r * 2) continue; // rims that touch need no bridge
    const ux = (x2 - x1) / gap, uy = (y2 - y1) / gap;
    const from = [x1 + ux * r, y1 + uy * r], to = [x2 - ux * r, y2 - uy * r];
    const lift = -eye * 0.6;
    marks += `<path d="M${n(from[0])},${n(from[1])} Q${n((from[0] + to[0]) / 2)},${n((from[1] + to[1]) / 2 + lift)} ${n(to[0])},${n(to[1])}" ${pen}/>`;
  }
  const [lx, ly] = eyes[0], [rx, ry] = eyes[eyes.length - 1];
  const arm = r * 1.3;
  marks += `<path d="M${n(lx - r)},${n(ly)} L${n(lx - r - arm)},${n(ly - eye * 0.5)}" ${pen}/>`
    + `<path d="M${n(rx + r)},${n(ry)} L${n(rx + r + arm)},${n(ry - eye * 0.5)}" ${pen}/>`;
  return `<g class="spectacles">${marks}</g>`;
}

function blobSVG(genes, look) {
  const id = 'blob' + nextId++;
  const W = genes.size * 0.66;
  const H = genes.size * 1.05;
  const c = colours(genes);
  const random = steadyFrom(genes);
  const parts = elementParts(genes, W, H, random, id);
  const rules = BODY_RULES[genes.element] || {};
  let behind = parts.back;

  for (let i = 0; i < genes.spikes; i++) {
    const degrees = genes.spikes === 1 ? 0 : -72 + (144 * i) / (genes.spikes - 1);
    const angle = (degrees * Math.PI) / 180;
    const long = i % 2 === 0 ? 1.36 : 1.22;
    const spread = Math.min(0.14, 0.85 / genes.spikes);
    const point = (reach, shift) => `${n(W * 0.8 * reach * Math.sin(angle + shift))},${n(-H * 0.5 - H * 0.5 * reach * Math.cos(angle + shift))}`;
    behind += `<path d="M${point(0.85, -spread)} L${point(long, 0)} L${point(0.85, spread)} Z" fill="${c.mid}" stroke="${c.edge}" stroke-width="${n(W * 0.03)}" stroke-linejoin="round"/>`
      + `<path d="M${point(0.85, -spread)} L${point(long, 0)} L${point(0.85, -spread * 0.2)} Z" fill="#fff" opacity=".5"/>`;
  }
  // Legs: an owl always has two small orange feet, a teacup or a ghost has none, a robot's legs
  // are rounded blocks, and a chick's are orange.
  if (rules.owlFeet) {
    behind += [-1, 1].map((side) => `<ellipse cx="${n(side * W * 0.265)}" cy="${n(H * 0.024)}" rx="${n(W * 0.133)}" ry="${n(W * 0.083)}" fill="#ff9a2a" stroke="#d9781f" stroke-width="${n(W * 0.027)}"/>`).join('');
  }
  const [legFill, legEdge] = rules.legColours || [c.mid, c.edge];
  for (let i = 0; i < (rules.noLegs || rules.owlFeet ? 0 : genes.legs); i++) {
    const x = genes.legs === 1 ? 0 : -W * 0.7 + (W * 1.4 * i) / (genes.legs - 1);
    const wide = Math.min(W * 0.2, (W * 0.7 * 1.15) / genes.legs);
    if (rules.robotLegs) {
      behind += `<rect x="${n(x - wide)}" y="${n(H * 0.012 - wide * 0.45)}" width="${n(wide * 2)}" height="${n(wide * 0.9)}" rx="${n(wide * 0.3)}" fill="#6b7689"/>`;
    } else {
      behind += `<ellipse cx="${n(x)}" cy="${n(H * 0.012)}" rx="${n(wide)}" ry="${n(wide * 0.62)}" fill="${legFill}" stroke="${legEdge}" stroke-width="${n(W * 0.03)}"/>`;
    }
  }

  const outline = `<path id="${id}b" d="${bodyPath(genes.shape, W, H, genes.element)}"/>`;
  // Sheen: matte has no glow, glints, white rim or shine; soft has them faint; glossy is the
  // look every blob had before sheen was drawn; pearl and holo add a sheen over the body.
  const sheen = sheenBand(genes.sheen);
  const matte = sheen === 'matte';
  const soft = sheen === 'soft';
  const overlay = sheen === 'pearl' || sheen === 'holo';
  const glints = !matte && !soft;

  const body = c.body || rules.body;
  let inner = `<use href="#${id}b" fill="url(#${id})"${body ? ` fill-opacity="${body}"` : ''}/>`;
  if (!matte) {
    const glow = (soft ? 0.5 : 1) * (c.glowStrength || 1);
    inner += `<ellipse cx="0" cy="${n(-H * 0.34)}" rx="${n(W * 0.72)}" ry="${n(H * 0.36)}" fill="url(#${id}k)"${glow < 1 ? ` opacity="${String(glow).replace(/^0\./, '.')}"` : ''}/>`;
  }
  inner += patternLayer(genes, W, H, c);
  inner += parts.inside;
  if (overlay) inner += `<use href="#${id}b" fill="url(#${id}s)"/>`;
  // The glints are worked out for every sheen, so the random numbers after them, such as when
  // each eye blinks, stay the same whatever the sheen.
  let sparkles = sparkle(W * 0.42, -H * 0.66, W * 0.055, -random() * 2) + sparkle(-W * 0.6, -H * 0.2, W * 0.04, -random() * 2);
  for (let i = 0; i < 7; i++) {
    sparkles += `<circle cx="${n((random() - 0.5) * W * 1.6)}" cy="${n(-H * (0.06 + random() * 0.85))}" r="${n(W * (0.01 + random() * 0.014))}" fill="#fff" opacity="${n(0.45 + random() * 0.4)}"/>`;
  }
  if (glints) inner += sparkles;
  const gleam = c.gleam || '#fff';
  if (soft) {
    inner += `<use href="#${id}b" fill="none" stroke="${gleam}" stroke-opacity=".3" stroke-width="${n(W * 0.1)}"/>`;
  } else if (overlay) {
    inner += `<use href="#${id}b" fill="none" stroke="${gleam}" stroke-opacity=".85" stroke-width="${n(W * 0.12)}"/>`;
  } else if (!matte) {
    inner += `<use href="#${id}b" fill="none" stroke="${gleam}" stroke-opacity="${c.gleamOpacity || '.55'}" stroke-width="${n(W * 0.1)}"/>`;
  }
  if (!matte) inner += `<use href="#${id}b" fill="none" stroke="url(#${id}r)" stroke-width="${n(W * 0.22)}"/>`;
  let drops = '';
  for (let i = 0; i < 6; i++) {
    const x = (random() - 0.5) * W * 1.5, y = -H * (0.1 + random() * 0.32), r = W * (0.022 + random() * 0.026);
    drops += `<path d="M${n(x)},${n(y - r * 1.9)} C${n(x + r)},${n(y - r * 0.3)} ${n(x + r)},${n(y + r)} ${n(x)},${n(y + r)} C${n(x - r)},${n(y + r)} ${n(x - r)},${n(y - r * 0.3)} ${n(x)},${n(y - r * 1.9)} Z" fill="#fff" opacity=".85"/>`;
  }
  if (glints) inner += drops;

  const eye = W * (genes.eyes <= 2 ? 0.052 : 0.046);
  const pen = `fill="none" stroke="${c.face}" stroke-width="${n(eye * 0.7)}" stroke-linecap="round" stroke-linejoin="round"`;
  let dots = '', closed = '', glad = '', squints = '', crosses = '', farthest = 0;
  for (const [across, up] of EYE_LAYOUTS[genes.eyes]) {
    const x = W * across * 0.9, y = H * up;
    farthest = Math.max(farthest, x);
    const delay = -(random() * 4.6).toFixed(2);
    dots += `<g class="eye" style="animation-delay:${delay}s"><ellipse cx="${n(x)}" cy="${n(y)}" rx="${n(eye)}" ry="${n(eye * 1.15)}" fill="${c.face}"/>`
      + `<circle cx="${n(x - eye * 0.3)}" cy="${n(y - eye * 0.4)}" r="${n(eye * 0.32)}" fill="#fff"/></g>`;
    closed += `<path d="M${n(x - eye * 1.4)},${n(y)} Q${n(x)},${n(y + eye * 1.6)} ${n(x + eye * 1.4)},${n(y)}" ${pen}/>`;
    glad += `<path d="M${n(x - eye * 1.4)},${n(y + eye * 0.5)} Q${n(x)},${n(y - eye * 1.7)} ${n(x + eye * 1.4)},${n(y + eye * 0.5)}" ${pen}/>`;
    const point = x > 0 ? -1 : 1;
    squints += `<path d="M${n(x - eye * point)},${n(y - eye)} L${n(x + eye * 0.7 * point)},${n(y)} L${n(x - eye * point)},${n(y + eye)}" ${pen}/>`;
    crosses += `<path d="M${n(x - eye)},${n(y - eye)} L${n(x + eye)},${n(y + eye)} M${n(x + eye)},${n(y - eye)} L${n(x - eye)},${n(y + eye)}" ${pen}/>`;
  }
  const cheekY = H * EYE_LAYOUTS[genes.eyes][0][1] + eye * 2.6;
  const cheeks = `<ellipse cx="${n(-farthest - eye * 1.2)}" cy="${n(cheekY)}" rx="${n(W * 0.09)}" ry="${n(W * 0.05)}" fill="#ff86b0" opacity=".6"/>`
    + `<ellipse cx="${n(farthest + eye * 1.2)}" cy="${n(cheekY)}" rx="${n(W * 0.09)}" ry="${n(W * 0.05)}" fill="#ff86b0" opacity=".6"/>`;
  const m = W * 0.13, mouthY = -H * 0.455;
  const openPath = `M${n(-m * 0.8)},${n(mouthY)} Q0,${n(mouthY + m * 0.2)} ${n(m * 0.8)},${n(mouthY)} C${n(m * 0.8)},${n(mouthY + m * 1.3)} ${n(-m * 0.8)},${n(mouthY + m * 1.3)} ${n(-m * 0.8)},${n(mouthY)} Z`;
  const mouths = `<path class="mouth-line" d="M${n(-m)},${n(mouthY)} Q0,${n(mouthY + m * 0.85)} ${n(m)},${n(mouthY)}" ${pen}/>`
    + `<g class="mouth-open"><path d="${openPath}" fill="${c.mouth}"/><ellipse clip-path="url(#${id}m)" cx="0" cy="${n(mouthY + m * 0.95)}" rx="${n(m * 0.5)}" ry="${n(m * 0.4)}" fill="${c.tongue}"/></g>`
    + `<path class="mouth-flat" d="M${n(-m * 0.5)},${n(mouthY + m * 0.3)} L${n(m * 0.5)},${n(mouthY + m * 0.3)}" ${pen}/>`;
  inner += `<g class="front">${cheeks}<g class="eyes-normal">${dots}</g><g class="eyes-closed">${closed}</g><g class="eyes-happy">${glad}</g><g class="eyes-hurt">${squints}</g><g class="eyes-dead">${crosses}</g>${mouths}</g>`;
  if (look && look.glasses) inner += spectacles(genes, W, H, eye);

  const [sx, sy] = SHINE_SPOT[genes.element === 'ghost' ? 'dome' : genes.shape];
  const shineX = W * sx, shineY = H * sy;
  const shine = `<ellipse cx="${n(shineX + W * 0.1)}" cy="${n(shineY)}" rx="${n(W * 0.5)}" ry="${n(H * 0.2)}" transform="rotate(-24 ${n(shineX)} ${n(shineY)})" fill="url(#${id}g)"/>`
    + `<ellipse cx="${n(shineX)}" cy="${n(shineY)}" rx="${n(W * 0.15)}" ry="${n(H * 0.045)}" transform="rotate(-40 ${n(shineX)} ${n(shineY)})" fill="#fff" opacity=".95"/>`
    + `<circle cx="${n(shineX - W * 0.16)}" cy="${n(shineY + H * 0.15)}" r="${n(W * 0.035)}" fill="#fff" opacity=".9"/>`;
  if (soft) inner += `<g opacity=".45">${shine}</g>`;
  else if (!matte) inner += shine;

  // On the grass: a pool of the slime's own light (golden light only) and a soft shadow under it.
  const idleDelay = -(random() * 2.2).toFixed(2);
  const ground = `<ellipse class="pool" cx="0" cy="${n(H * 0.02)}" rx="${n(W * 1.7)}" ry="${n(W * 0.5)}" fill="url(#${id}p)"/>`
    + (rules.shadow
      ? `<ellipse class="shadow" cx="${n(W * rules.shadow[0])}" cy="${n(H * rules.shadow[1])}" rx="${n(W * rules.shadow[2])}" ry="${n(W * rules.shadow[3])}" fill="#1a1426" opacity="${rules.shadow[4]}"/>`
      : `<ellipse class="shadow" cx="${n(W * 0.08)}" cy="${n(H * 0.02)}" rx="${n(W * 1.06)}" ry="${n(W * 0.2)}" fill="#1a1426" opacity=".32"/>`);
  // A ghost floats: everything but its shadow and the twinkles around it is raised.
  const raise = rules.float ? [`<g transform="translate(0 ${n(-H * rules.float)})">`, '</g>'] : ['', ''];

  // Pearl and holo: a sheen over the whole body, and holo twinkles beside the head.
  const OVERLAYS = {
    pearl: [['#ffd6f0', '.55'], ['#d6fbff', '.45'], ['#fff1cf', '.55']],
    holo: [['#ff9ad5', '.5'], ['#9ad8ff', '.5'], ['#b6ffb0', '.5'], ['#fff59a', '.5'], ['#d3a6ff', '.5']],
  };
  let sheenDef = '', front = parts.top;
  if (overlay) {
    const stops = OVERLAYS[sheen];
    sheenDef = `<linearGradient id="${id}s" x1="0" y1="0" x2="1" y2="1">`
      + stops.map(([colour, opacity], i) => `<stop offset="${n(i / (stops.length - 1))}" stop-color="${colour}" stop-opacity="${opacity}"/>`).join('')
      + '</linearGradient>';
  }
  if (sheen === 'holo') {
    front += sparkle((W * -50) / 52.8, (H * -78) / 84, W * 0.095, -0.5, `stroke="#9b7be0" stroke-width="${n(W * 0.024)}"`)
      + sparkle((W * 50) / 52.8, (H * -66) / 84, W * 0.076, -1.4, `stroke="#9b7be0" stroke-width="${n(W * 0.023)}"`);
  }

  const style = `--shift:${n(W * 0.12)}px;--jump:${n(H * 0.55)}px;filter:drop-shadow(0 0 8px ${c.glow})`;
  return `<svg viewBox="-90 -150 180 190" style="${style}" aria-hidden="true"><defs>${outline}`
    + `<clipPath id="${id}c"><use href="#${id}b"/></clipPath><clipPath id="${id}m"><path d="${openPath}"/></clipPath>`
    + `<linearGradient id="${id}" x1="0.3" y1="0" x2="0.7" y2="1"><stop offset="0" stop-color="${matte ? c.mid : c.top}"/><stop offset="1" stop-color="${c.bottom}"/></linearGradient>`
    + sheenDef + (parts.defs || '')
    + `<radialGradient id="${id}k"><stop offset="0" stop-color="${c.core}" stop-opacity=".6"/><stop offset="1" stop-color="${c.core}" stop-opacity="0"/></radialGradient>`
    + `<linearGradient id="${id}r" x1="0" y1="0" x2="0" y2="1"><stop offset="0.5" stop-color="${c.rim}" stop-opacity="0"/><stop offset="0.97" stop-color="${c.rim}" stop-opacity=".95"/></linearGradient>`
    + `<radialGradient id="${id}g"><stop offset="0" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>`
    + `<radialGradient id="${id}p"><stop offset="0.2" stop-color="${c.rim}" stop-opacity=".7"/><stop offset="1" stop-color="${c.rim}" stop-opacity="0"/></radialGradient></defs>`
    + ground
    + `<g class="jumper"><g class="squash" style="animation-delay:${idleDelay}s">${raise[0]}${behind}`
    + `<use class="edge" href="#${id}b" fill="none" stroke="${c.edge}" stroke-opacity=".7" stroke-width="${n(W * 0.045)}" stroke-linejoin="round"/>`
    + `<g clip-path="url(#${id}c)">${inner}</g>${raise[1]}${front}</g></g></svg>`;
}

// Gradients some elements draw with, added to the page once.
function addSharedGradients() {
  if (document.getElementById('feather')) return;
  const holder = document.createElement('div');
  holder.innerHTML = '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
    + '<radialGradient id="heat"><stop offset="0" stop-color="#ff8a2a" stop-opacity=".75"/><stop offset="1" stop-color="#ff8a2a" stop-opacity="0"/></radialGradient>'
    + '<radialGradient id="pink"><stop offset="0" stop-color="#ff7ad9" stop-opacity=".6"/><stop offset="1" stop-color="#ff7ad9" stop-opacity="0"/></radialGradient>'
    + '<radialGradient id="cyan"><stop offset="0" stop-color="#5ad1ff" stop-opacity=".6"/><stop offset="1" stop-color="#5ad1ff" stop-opacity="0"/></radialGradient>'
    + '<linearGradient id="feather" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fffdf0"/><stop offset="1" stop-color="#f0d9a0"/></linearGradient>'
    + '</defs></svg>';
  document.body.appendChild(holder.firstChild);
}

function svg(genes, size, look) { return blobSVG(cleanGenes(genes, size), look); }

// How a blob's life stage changes its look and its ways on the stage, from life_stage only:
// an elder wears spectacles, and each stage has a class for style.css (stage-child, ...).
// A child hops more than it walks, an elder walks a little less.
const WANDER_SHARE = { child: 0.3, adult: 0.5, elder: 0.4 };
function lookOf(lifeStage) { return { glasses: lifeStage === 'elder' }; }
function stageClass(lifeStage) {
  return Object.prototype.hasOwnProperty.call(SIZE_BY_STAGE, lifeStage) ? 'stage-' + lifeStage : null;
}
function wanderShare(lifeStage) {
  return Object.prototype.hasOwnProperty.call(WANDER_SHARE, lifeStage) ? WANDER_SHARE[lifeStage] : WANDER_SHARE.adult;
}

// Node's test runner loads the drawing code without a page; the rest needs a browser.
if (typeof module !== 'undefined') module.exports = { svg, cleanGenes, patternBand, sheenBand, ELEMENTS, SHAPES, SIZE_BY_STAGE, lookOf, stageClass, wanderShare };
if (typeof window === 'undefined') return;

// ---------- wandering and hopping ----------
const stillness = window.matchMedia('(prefers-reduced-motion: reduce)');

// How long a walk across the stage takes, as the .blob transition in style.css.
const WALK_MS = 2400;

function hop(element) {
  element.classList.remove('hop');
  void element.offsetWidth;
  element.classList.add('hop');
  clearTimeout(element.hopTimer);
  element.hopTimer = setTimeout(() => element.classList.remove('hop'), 950);
  setTimeout(() => {
    const sparks = document.createElement('span');
    sparks.className = 'impact';
    element.appendChild(sparks);
    setTimeout(() => sparks.remove(), 400);
  }, 690);
}

// Where a blob may stand, in percent of the stage: across, and up from the bottom.
// The stage's data-lane="right" keeps blobs clear of a card on the left, and
// data-lane="middle" keeps them clear of the buttons in the bottom corners.
function lane(stage) {
  const wide = window.innerWidth > 720;
  if (stage.dataset.lane === 'middle') {
    return wide ? { left: 18, right: 76, low: 14, high: 52 } : { left: 18, right: 82, low: 22, high: 50 };
  }
  const right = stage.dataset.lane === 'right' && wide;
  return { left: right ? 42 : 6, right: 94, low: 4, high: 16 };
}

function place(element, x, y, area) {
  element.style.left = x.toFixed(1) + '%';
  element.style.bottom = y.toFixed(1) + '%';
  // Blobs further back stand higher up the stage and look smaller: the back of the
  // lane is 60% of the front.
  const back = (y - area.low) / Math.max(1, area.high - area.low);
  element.style.setProperty('--depth', (1 - 0.4 * back).toFixed(3));
  element.style.zIndex = String(40 - Math.round(y / 2));
}

function wander(element, stage) {
  const area = lane(stage);
  walk(element, stage, area.left + Math.random() * (area.right - area.left),
    area.low + Math.random() * (area.high - area.low), Math.random() < 0.8);
}

// Walks a blob to x, y (percent of the stage, kept inside the lane), facing the way it
// goes, and hops at the end if `hopAfter`. Returns how long the walk takes, in ms.
function walk(element, stage, toX, toY, hopAfter) {
  const area = lane(stage);
  const x = Math.min(area.right, Math.max(area.left, toX));
  const y = Math.min(area.high, Math.max(area.low, toY));
  const from = parseFloat(element.style.left);
  element.style.setProperty('--turn', x < from ? '-1' : '1');
  element.classList.add('walking');
  place(element, x, y, area);
  // One walk at a time: a walk cut short (by a drag, or a new walk) leaves no timer
  // behind to stop the next walk early or to hop in the middle of something else.
  clearTimeout(element.walkTimer);
  element.walkTimer = setTimeout(() => {
    element.classList.remove('walking');
    if (hopAfter) hop(element);
  }, WALK_MS);
  return WALK_MS;
}

// How far apart, in percent of the stage, two blobs stand side by side: most of a body
// width, so they stand close without one hiding the other. 7 when nothing is measured.
function besideGap(element, friend, stage) {
  const across = stage.getBoundingClientRect().width;
  const wide = (element.offsetWidth + friend.offsetWidth) / 2;
  return across > 0 && wide > 0 ? (wide * 0.75 * 100) / across : 7;
}

// Walks a blob over to stand beside another, on the side it comes from, or on the other
// side when that one is past the edge of the lane. Returns how long the walk takes, in ms.
function walkTo(element, stage, friend) {
  const area = lane(stage);
  const fx = parseFloat(friend.style.left), fy = parseFloat(friend.style.bottom);
  const gap = besideGap(element, friend, stage);
  let side = parseFloat(element.style.left) < fx ? -1 : 1;
  const fits = (towards) => fx + towards * gap >= area.left && fx + towards * gap <= area.right;
  if (!fits(side) && fits(-side)) side = -side;
  return walk(element, stage, fx + side * gap, fy, false);
}

// How far a press must move, in pixels, before it is a drag and no longer a click.
const DRAG_START = 8;

// Where a dragged blob stands, in percent of the stage, for a pointer at (x, y) on the
// screen. `box` is the stage's rectangle and `lift` how far the blob's middle is above
// the spot it stands on, in pixels, so the blob stays under the pointer. Kept inside
// the lane, so a blob cannot be left in the sky or under the corner buttons.
function dropPoint(x, y, box, lift, area) {
  const across = ((x - box.left) / box.width) * 100;
  const up = ((box.bottom - y - lift) / box.height) * 100;
  return {
    x: Math.min(area.right, Math.max(area.left, across)),
    y: Math.min(area.high, Math.max(area.low, up)),
  };
}

// Press a blob, move, and it follows the pointer until it is let go. onStart runs once
// when a press turns into a drag, so the caller can call off the click and the long press.
function draggable(element, stage, onStart) {
  let press = null;
  // The whole page is listened to while a blob is pressed, so a fast pointer that
  // gets ahead of the blob still carries it.
  const move = (event) => {
    if (!press || event.pointerId !== press.id) return;
    if (!press.moving) {
      if (Math.hypot(event.clientX - press.x, event.clientY - press.y) < DRAG_START) return;
      press.moving = true;
      clearTimeout(element.walkTimer);
      element.classList.remove('walking');
      element.classList.add('dragging');
      onStart();
    }
    const area = lane(stage);
    const spot = dropPoint(event.clientX, event.clientY, stage.getBoundingClientRect(), element.offsetHeight * 0.29, area);
    place(element, spot.x, spot.y, area);
  };
  const stop = (event) => {
    if (!press || event.pointerId !== press.id) return;
    const moved = press.moving;
    press = null;
    document.removeEventListener('pointermove', move);
    document.removeEventListener('pointerup', stop);
    document.removeEventListener('pointercancel', stop);
    if (!moved) return;
    element.classList.remove('dragging');
    hop(element);
  };
  // A blob taken off the stage while it is held is let go, so the page stops listening.
  element.dropDrag = () => {
    if (!press) return;
    stop({ pointerId: press.id });
  };
  element.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || press) return;
    press = { id: event.pointerId, x: event.clientX, y: event.clientY, moving: false };
    document.addEventListener('pointermove', move);
    document.addEventListener('pointerup', stop);
    document.addEventListener('pointercancel', stop);
  });
  // The browser's own drag (of the picture, or a text selection) would end the press.
  element.addEventListener('dragstart', (event) => event.preventDefault());
}

// How long a blob's pop-in and fade-out last, as in style.css (.blob.arriving, .blob.leaving).
const ARRIVE_MS = 450;
const LEAVE_MS = 400;

// One blob on the stage at x, y (percent of the stage), with its click, right-click,
// held-press and drag handlers from stage.blobOptions, and its own timer for wandering
// and hopping. Returns the blob's element, which carries the blob's id as data-blob-id.
function addBlob(stage, blob, x, y) {
  const on = stage.blobOptions || {};
  const element = document.createElement('div');
  element.className = 'blob';
  if (blob.id) element.dataset.blobId = blob.id;
  if (blob.name) {
    element.setAttribute('role', 'img');
    element.setAttribute('aria-label', blob.name);
  } else {
    element.setAttribute('aria-hidden', 'true');
  }
  const hopper = document.createElement('span');
  hopper.className = 'hopper';
  element.appendChild(hopper);
  element.hopper = hopper;
  element.blobLook = { genes: blob.genes, size: blob.size };
  drawStage(element, blob.life_stage);
  // A stage with data-names writes each blob's name under it.
  if (blob.name && 'names' in stage.dataset) {
    const label = document.createElement('span');
    label.className = 'blob-name';
    label.setAttribute('aria-hidden', 'true');
    label.textContent = blob.name;
    element.appendChild(label);
  }
  place(element, x, y, lane(stage));
  stage.appendChild(element);
  if (on.onTap || on.onMenu) {
    element.setAttribute('role', 'button');
    element.tabIndex = 0;
  }
  let held = false;
  element.addEventListener('pointerdown', () => { held = false; });
  // A click does not focus the blob, so a pop-up opened from it does not hand focus back to it
  // on closing, where the keyboard focus ring would show. Tab still reaches it.
  element.addEventListener('mousedown', (event) => event.preventDefault());
  element.addEventListener('click', () => {
    if (element.classList.contains('leaving')) return; // Enter on a blob already going
    if (held) { held = false; return; }
    hop(element);
    if (on.onTap) on.onTap(blob, element);
  });
  element.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); element.click(); }
    if (event.key === 'ContextMenu' && on.onMenu) { event.preventDefault(); on.onMenu(blob, element); }
  });
  if (on.onMenu) {
    element.addEventListener('contextmenu', (event) => { event.preventDefault(); on.onMenu(blob, element); });
    element.addEventListener('pointerdown', (event) => {
      if (event.button !== 0) return;
      held = false;
      clearTimeout(element.pressTimer);
      element.pressTimer = setTimeout(() => { held = true; on.onMenu(blob, element); }, 500);
    });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach((type) =>
      element.addEventListener(type, () => clearTimeout(element.pressTimer)));
  }
  if (on.drag) draggable(element, stage, () => { held = true; clearTimeout(element.pressTimer); });
  if (stillness.matches) return element;
  const again = () => {
    // A blob being held, or spending time with a friend (activities.js), stays put.
    if (!document.hidden && !element.classList.contains('dragging') && !element.classList.contains('together')) {
      if (Math.random() < wanderShare(element.dataset.lifeStage)) wander(element, stage); else hop(element);
    }
    element.roamTimer = setTimeout(again, 2600 + Math.random() * 3800);
  };
  element.roamTimer = setTimeout(again, 400 + Math.random() * 2400);
  return element;
}

// Puts the first blobs on a stage, spread evenly across the lane.
// options.onTap(blob, element) runs after a click's hop, and options.onMenu(blob, element)
// on a right-click or a press held for half a second. Without them a click only hops.
// options.drag lets the player pick a blob up and put it down somewhere else.
// The options stay on the stage, so a blob added later with add() behaves the same.
function roam(stage, list, options) {
  stage.blobOptions = options || {};
  addSharedGradients();
  const area = lane(stage);
  list.forEach((blob, i) => {
    const share = list.length === 1 ? 0.5 : i / (list.length - 1);
    addBlob(stage, blob, area.left + share * (area.right - area.left), area.low + Math.random() * (area.high - area.low));
  });
}

// One blob that comes onto a stage already drawn (born, or home from a trip), at a
// random spot in the lane. It pops in, and the blobs already there stay where they are.
function add(stage, blob) {
  addSharedGradients();
  const area = lane(stage);
  const element = addBlob(stage, blob,
    area.left + Math.random() * (area.right - area.left),
    area.low + Math.random() * (area.high - area.low));
  if (!stillness.matches) {
    element.classList.add('arriving');
    setTimeout(() => element.classList.remove('arriving'), ARRIVE_MS);
  }
  return element;
}

// A blob that leaves the stage (away on a trip, or dead) stops wandering, fades out,
// then is gone. With reduced motion it is gone at once. A press being held on it is
// dropped, so its card does not open after it has gone, and so is the keyboard's focus.
function remove(element) {
  clearTimeout(element.roamTimer);
  clearTimeout(element.walkTimer);
  clearTimeout(element.hopTimer);
  clearTimeout(element.pressTimer);
  if (element.dropDrag) element.dropDrag();
  if (document.activeElement === element) element.blur();
  if (stillness.matches) { element.remove(); return; }
  element.classList.add('leaving');
  setTimeout(() => element.remove(), LEAVE_MS);
}

// Draws a blob on the stage for its life stage: its size, an elder's spectacles, and
// the stage-child, stage-adult or stage-elder class style.css reads. Used when it is
// put on the stage, and again when it grows up while the page is open.
function drawStage(element, lifeStage) {
  const look = element.blobLook || {};
  const size = look.size || SIZE_BY_STAGE[lifeStage];
  element.hopper.innerHTML = svg(look.genes, size, lookOf(lifeStage));
  Object.keys(SIZE_BY_STAGE).forEach((name) => element.classList.remove('stage-' + name));
  const stageName = stageClass(lifeStage);
  if (stageName) element.classList.add(stageName);
  if (lifeStage) element.dataset.lifeStage = lifeStage; else delete element.dataset.lifeStage;
}

// A blob on the stage that has grown up: drawn again for its new stage, with a hop.
// Nothing happens if it is already drawn for that stage.
function restage(element, lifeStage) {
  if (!element.hopper || element.dataset.lifeStage === lifeStage) return false;
  drawStage(element, lifeStage);
  if (!stillness.matches) hop(element);
  return true;
}

// The name under a blob on the stage, after the player names or renames it.
function rename(element, name) {
  element.setAttribute('aria-label', name);
  const label = element.querySelector('.blob-name');
  if (label) label.textContent = name;
}

window.BlobGod = { svg, randomGenes, cleanGenes, roam, add, remove, rename, restage, dropPoint, walkTo, SIZE_BY_STAGE };
})();
