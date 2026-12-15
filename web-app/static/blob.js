/* Draws a blob from its look genes, in the "12-painted-world" style of the Blob god logo,
   and lets a few blobs wander and hop across a stage.

   The drawing code is ported from the team's painted-world prototype. A blob's look genes are
   listed in docs/data-contract.md: hue, eyes, legs, spikes, shape, element, pattern and sheen.
   Pattern and sheen are drawn as the bands in docs/game-spec.md section 3.
   Size is not a gene: the page passes it in, from the blob's life stage.

   Use it from a page as window.BlobGod:
     BlobGod.svg(genes, size)          the SVG markup for one blob
     BlobGod.randomGenes()             random genes, for decorative blobs
     BlobGod.roam(stage, list)         puts blobs on a stage and lets them wander and hop;
                                       list holds {genes, name} records with a size,
                                       or a life_stage to take the size from */
(function () {
'use strict';

// Ranges for random decorative blobs. The real ranges are tuning, kept in `config` by the engine.
const RANGES = { hue: [0, 359] };
const ELEMENTS = ['classic', 'blossom', 'moon', 'forest', 'frost', 'light', 'galaxy', 'shadow', 'drippy', 'storm', 'cake'];
const SHAPES = ['mound', 'dome'];
// Elements whose body has its own colours instead of colours from the hue gene (see colours()).
const OWN_PALETTE = ['shadow', 'galaxy'];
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

// The extra shapes for an element: `back` goes behind the body, `inside` is clipped to the body,
// and `top` goes in front of everything.
function elementParts(genes, W, H, random) {
  let back = '', inside = '', top = '';
  const element = genes.element;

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

function bodyPath(shape, W, H) {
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
function blobSVG(genes) {
  const id = 'blob' + nextId++;
  const W = genes.size * 0.66;
  const H = genes.size * 1.05;
  const c = colours(genes);
  const random = steadyFrom(genes);
  const parts = elementParts(genes, W, H, random);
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
  for (let i = 0; i < genes.legs; i++) {
    const x = genes.legs === 1 ? 0 : -W * 0.7 + (W * 1.4 * i) / (genes.legs - 1);
    const wide = Math.min(W * 0.2, (W * 0.7 * 1.15) / genes.legs);
    behind += `<ellipse cx="${n(x)}" cy="${n(H * 0.012)}" rx="${n(wide)}" ry="${n(wide * 0.62)}" fill="${c.mid}" stroke="${c.edge}" stroke-width="${n(W * 0.03)}"/>`;
  }

  const outline = `<path id="${id}b" d="${bodyPath(genes.shape, W, H)}"/>`;
  // Sheen: matte has no glow, glints, white rim or shine; soft has them faint; glossy is the
  // look every blob had before sheen was drawn; pearl and holo add a sheen over the body.
  const sheen = sheenBand(genes.sheen);
  const matte = sheen === 'matte';
  const soft = sheen === 'soft';
  const overlay = sheen === 'pearl' || sheen === 'holo';
  const glints = !matte && !soft;

  let inner = `<use href="#${id}b" fill="url(#${id})"/>`;
  if (!matte) {
    inner += `<ellipse cx="0" cy="${n(-H * 0.34)}" rx="${n(W * 0.72)}" ry="${n(H * 0.36)}" fill="url(#${id}k)"${soft ? ' opacity=".5"' : ''}/>`;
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
  if (soft) {
    inner += `<use href="#${id}b" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="${n(W * 0.1)}"/>`;
  } else if (overlay) {
    inner += `<use href="#${id}b" fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="${n(W * 0.12)}"/>`;
  } else if (!matte) {
    inner += `<use href="#${id}b" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="${n(W * 0.1)}"/>`;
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

  const [sx, sy] = SHINE_SPOT[genes.shape];
  const shineX = W * sx, shineY = H * sy;
  const shine = `<ellipse cx="${n(shineX + W * 0.1)}" cy="${n(shineY)}" rx="${n(W * 0.5)}" ry="${n(H * 0.2)}" transform="rotate(-24 ${n(shineX)} ${n(shineY)})" fill="url(#${id}g)"/>`
    + `<ellipse cx="${n(shineX)}" cy="${n(shineY)}" rx="${n(W * 0.15)}" ry="${n(H * 0.045)}" transform="rotate(-40 ${n(shineX)} ${n(shineY)})" fill="#fff" opacity=".95"/>`
    + `<circle cx="${n(shineX - W * 0.16)}" cy="${n(shineY + H * 0.15)}" r="${n(W * 0.035)}" fill="#fff" opacity=".9"/>`;
  if (soft) inner += `<g opacity=".45">${shine}</g>`;
  else if (!matte) inner += shine;

  // On the grass: a pool of the slime's own light (golden light only) and a soft shadow under it.
  const idleDelay = -(random() * 2.2).toFixed(2);
  const ground = `<ellipse class="pool" cx="0" cy="${n(H * 0.02)}" rx="${n(W * 1.7)}" ry="${n(W * 0.5)}" fill="url(#${id}p)"/>`
    + `<ellipse class="shadow" cx="${n(W * 0.08)}" cy="${n(H * 0.02)}" rx="${n(W * 1.06)}" ry="${n(W * 0.2)}" fill="#1a1426" opacity=".32"/>`;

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
    + sheenDef
    + `<radialGradient id="${id}k"><stop offset="0" stop-color="${c.core}" stop-opacity=".6"/><stop offset="1" stop-color="${c.core}" stop-opacity="0"/></radialGradient>`
    + `<linearGradient id="${id}r" x1="0" y1="0" x2="0" y2="1"><stop offset="0.5" stop-color="${c.rim}" stop-opacity="0"/><stop offset="0.97" stop-color="${c.rim}" stop-opacity=".95"/></linearGradient>`
    + `<radialGradient id="${id}g"><stop offset="0" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>`
    + `<radialGradient id="${id}p"><stop offset="0.2" stop-color="${c.rim}" stop-opacity=".7"/><stop offset="1" stop-color="${c.rim}" stop-opacity="0"/></radialGradient></defs>`
    + ground
    + `<g class="jumper"><g class="squash" style="animation-delay:${idleDelay}s">${behind}`
    + `<use class="edge" href="#${id}b" fill="none" stroke="${c.edge}" stroke-opacity=".7" stroke-width="${n(W * 0.045)}" stroke-linejoin="round"/>`
    + `<g clip-path="url(#${id}c)">${inner}</g>${front}</g></g></svg>`;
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

function svg(genes, size) { return blobSVG(cleanGenes(genes, size)); }

// Node's test runner loads the drawing code without a page; the rest needs a browser.
if (typeof module !== 'undefined') module.exports = { svg, cleanGenes, patternBand, sheenBand, ELEMENTS, SHAPES };
if (typeof window === 'undefined') return;

// ---------- wandering and hopping ----------
const stillness = window.matchMedia('(prefers-reduced-motion: reduce)');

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
  const x = area.left + Math.random() * (area.right - area.left);
  const y = area.low + Math.random() * (area.high - area.low);
  const from = parseFloat(element.style.left);
  element.style.setProperty('--turn', x < from ? '-1' : '1');
  element.classList.add('walking');
  place(element, x, y, area);
  setTimeout(() => {
    element.classList.remove('walking');
    if (Math.random() < 0.8) hop(element);
  }, 2400);
}

// options.onTap(blob, element) runs after a click's hop, and options.onMenu(blob, element)
// on a right-click or a press held for half a second. Without them a click only hops.
function roam(stage, list, options) {
  const on = options || {};
  addSharedGradients();
  const area = lane(stage);
  list.forEach((blob, i) => {
    const element = document.createElement('div');
    element.className = 'blob';
    if (blob.name) {
      element.setAttribute('role', 'img');
      element.setAttribute('aria-label', blob.name);
    } else {
      element.setAttribute('aria-hidden', 'true');
    }
    const size = blob.size || SIZE_BY_STAGE[blob.life_stage];
    element.innerHTML = '<span class="hopper">' + svg(blob.genes, size) + '</span>';
    // A stage with data-names writes each blob's name under it.
    if (blob.name && 'names' in stage.dataset) {
      const label = document.createElement('span');
      label.className = 'blob-name';
      label.setAttribute('aria-hidden', 'true');
      label.textContent = blob.name;
      element.appendChild(label);
    }
    const share = list.length === 1 ? 0.5 : i / (list.length - 1);
    place(element, area.left + share * (area.right - area.left), area.low + Math.random() * (area.high - area.low), area);
    stage.appendChild(element);
    if (on.onTap || on.onMenu) {
      element.setAttribute('role', 'button');
      element.tabIndex = 0;
    }
    let held = false;
    let pressTimer;
    element.addEventListener('click', () => {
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
        clearTimeout(pressTimer);
        pressTimer = setTimeout(() => { held = true; on.onMenu(blob, element); }, 500);
      });
      ['pointerup', 'pointerleave', 'pointercancel'].forEach((type) =>
        element.addEventListener(type, () => clearTimeout(pressTimer)));
    }
    if (stillness.matches) return;
    const again = () => {
      if (!document.hidden) {
        if (Math.random() < 0.5) wander(element, stage); else hop(element);
      }
      element.roamTimer = setTimeout(again, 2600 + Math.random() * 3800);
    };
    element.roamTimer = setTimeout(again, 400 + Math.random() * 2400);
  });
}

window.BlobGod = { svg, randomGenes, cleanGenes, roam, SIZE_BY_STAGE };
})();
