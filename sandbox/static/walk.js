// The balance walkthrough page. It holds the decisions and draws what the
// server works out. All the game maths is on the server, in sandbox/walk/.
'use strict';
var STORE = 'blobgod-sandbox-v1';
var COLORS = { gold: '#E8B45A', fg: '#ECEADF', grid: '#2A323B', plot: '#161B21', was: '#7C8893', good: '#8FD0AB', roll: '#B5423B', dmg: '#E08A4A', turn: '#5E6974', child: '#6FA8C9', elder: '#8A7CA8' };
var outline = null, D = {}, ui = { step: 0, biome: 'w', decided: {}, stale: {} };
var shownStep = null, lastView = null, lastSummary = null, rec = null, calls = 0, timer = null;
var $ = function (id) { return document.getElementById(id); };

function esc(text) { return String(text).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
function clamp(v) { return Math.max(0, Math.min(1, v)); }
function shown(v) { return typeof v === 'number' ? String(Math.round(v * 100) / 100) : String(v); }
var FORMATS = {
  one: function (v) { return String(Math.round(v * 10) / 10); },
  pct: function (v) { return Math.round(v * 100) + '%'; },
  pct1: function (v) { return (Math.round(v * 1000) / 10) + '%'; },
  times: function (v) { return (Math.round(v * 10) / 10) + '×'; }
};

function save() { try { localStorage.setItem(STORE, JSON.stringify({ D: D, decided: ui.decided, stale: ui.stale, step: ui.step, biome: ui.biome })); } catch (e) { /* private mode: nothing to keep */ } }
function restore() {
  try {
    var kept = JSON.parse(localStorage.getItem(STORE) || 'null');
    if (!kept || !kept.D) return;
    Object.keys(outline.defaults).forEach(function (k) { if (kept.D[k] !== undefined) D[k] = kept.D[k]; });
    ui.decided = kept.decided || {}; ui.stale = kept.stale || {};
    ui.step = Math.min(outline.steps.length, kept.step || 0); ui.biome = kept.biome === 'd' ? 'd' : 'w';
  } catch (e) { /* nothing kept */ }
}
function post(path, body) {
  return fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    .then(function (r) { return r.json().then(function (data) { if (!r.ok) throw new Error(data.error || 'The server could not work that out.'); return data; }); });
}
function problem(text) { $('problem').hidden = !text; $('problem').textContent = text || ''; }
function changedKeys() { return Object.keys(outline.defaults).filter(function (k) { return D[k] !== outline.defaults[k]; }); }
function stepIndex(id) { for (var i = 0; i < outline.steps.length; i++) if (outline.steps[i].id === id) return i; return -1; }

// ---- pictures ----
function legend(items) {
  return '<p class="legend">' + (items || []).map(function (item) {
    var mark = item.mark === 'dash' ? '<i class="dash"></i> ' : (item.mark ? '<i style="background:' + COLORS[item.mark] + '"></i> ' : '');
    return '<span>' + mark + esc(item.text) + '</span>';
  }).join('') + '</p>';
}
function chart(o) {
  var W = 640, H = 300, x0 = 70, x1 = 620, y0 = 16, y1 = 240, span = (o.x_max - o.x_min) || 1;
  var X = function (x) { return x0 + clamp((x - o.x_min) / span) * (x1 - x0); }, Y = function (y) { return y1 - clamp(y / (o.y_max || 1)) * (y1 - y0); };
  var xf = FORMATS[o.x_format || 'one'], yf = FORMATS[o.y_format || 'one'], used = [];
  var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(o.label) + '"><rect x="' + x0 + '" y="' + y0 + '" width="' + (x1 - x0) + '" height="' + (y1 - y0) + '" fill="' + COLORS.plot + '"/>';
  s += '<text x="16" y="' + (y0 + y1) / 2 + '" transform="rotate(-90 16 ' + (y0 + y1) / 2 + ')" text-anchor="middle" class="at">' + esc(o.y_title) + '</text><text x="' + (x0 + x1) / 2 + '" y="292" text-anchor="middle" class="at">' + esc(o.x_title) + '</text>';
  (o.y_ticks || []).forEach(function (t) { s += '<line x1="' + x0 + '" x2="' + x1 + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="' + COLORS.grid + '"/><text x="' + (x0 - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end" class="tk">' + esc(yf(t)) + '</text>'; });
  (o.x_ticks || []).forEach(function (t) { s += '<text x="' + X(t) + '" y="258" text-anchor="middle" class="tk">' + esc(xf(t)) + '</text>'; });
  (o.bars || []).forEach(function (b) { var w = (x1 - x0) / span * 0.7; s += '<rect x="' + (X(b.x) - w / 2) + '" y="' + Y(b.y) + '" width="' + w + '" height="' + (y1 - Y(b.y)) + '" fill="' + COLORS.gold + '" rx="2"/>'; });
  (o.lines || []).forEach(function (l) { s += '<polyline fill="none" stroke="' + COLORS[l.color] + '" stroke-width="' + (l.dash ? 2.5 : 3) + '"' + (l.dash ? ' stroke-dasharray="6 5"' : '') + ' stroke-linejoin="round" points="' + l.points.map(function (p) { return X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1); }).join(' ') + '"/>'; });
  (o.vlines || []).forEach(function (v, i) { var far = X(v.x) > 520; s += '<line x1="' + X(v.x) + '" x2="' + X(v.x) + '" y1="' + y0 + '" y2="' + y1 + '" stroke="' + COLORS.fg + '" stroke-width="2" stroke-dasharray="4 4"/><text x="' + X(v.x) + '" y="' + (y0 + 14 + i * 16) + '" text-anchor="' + (far ? 'end' : 'start') + '" dx="' + (far ? -6 : 6) + '" class="lb">' + esc(v.label) + '</text>'; });
  (o.hlines || []).forEach(function (h) { s += '<line x1="' + x0 + '" x2="' + x1 + '" y1="' + Y(h.y) + '" y2="' + Y(h.y) + '" stroke="' + COLORS.good + '" stroke-dasharray="2 5"/><text x="' + (x1 - 6) + '" y="' + (Y(h.y) - 5) + '" text-anchor="end" class="lb" style="fill:' + COLORS.good + '">' + esc(h.label) + '</text>'; });
  (o.dots || []).forEach(function (d) {
    var cx = X(d.x), cy = Y(d.y), right = cx < 430, ty = Math.max(y0 + 12, cy - 8);
    // Keep labels of nearby circles from landing on top of each other.
    while (used.some(function (u) { return Math.abs(u[0] - cx) < 260 && Math.abs(u[1] - ty) < 14; })) ty += 15;
    used.push([cx, ty]);
    s += '<circle cx="' + cx + '" cy="' + cy + '" r="6" fill="#12161B" stroke="' + COLORS.fg + '" stroke-width="2.5"/><text x="' + (cx + (right ? 11 : -11)) + '" y="' + ty + '" text-anchor="' + (right ? 'start' : 'end') + '" class="lb">' + esc(d.label) + '</text>';
  });
  return s + '</svg>' + legend(o.legend);
}
function bar(b) {
  var inner = b.segments.map(function (seg) { return '<div style="width:' + (clamp(seg.share) * 100).toFixed(1) + '%;background:' + COLORS[seg.color] + '"></div>'; }).join('');
  if (b.mark !== null && b.mark !== undefined) inner += '<div class="mark" title="target" style="left:' + (clamp(b.mark) * 100).toFixed(1) + '%"></div>';
  return '<div class="sb">' + inner + '</div>';
}
function bars(o) {
  var wide = o.rows.some(function (r) { return r.label.length > 16; });
  return '<div class="stack" role="img" aria-label="' + esc(o.label) + '">' + o.rows.map(function (r) {
    var body = r.bars.length > 1 ? '<div class="pair">' + r.bars.map(bar).join('') + '</div>' : bar(r.bars[0]);
    return '<div class="srow"><span class="sl' + (wide ? ' wide' : '') + '"' + (r.bold ? ' style="font-weight:700"' : '') + '>' + esc(r.label) + '</span>' + body + '<span class="sv">' + esc(r.value) + '</span></div>' + (r.detail ? '<p class="sdetail">' + esc(r.detail) + '</p>' : '');
  }).join('') + '</div>' + legend(o.legend);
}
function life(o) {
  return '<div class="life" role="img" aria-label="' + esc(o.label) + '">' + o.parts.map(function (p) { return '<div style="width:' + (p.share * 100).toFixed(1) + '%;background:' + COLORS[p.color] + '">' + esc(p.label) + '<br>' + esc(p.value) + '</div>'; }).join('') + '</div>' + legend(o.legend);
}
function picture(blocks) {
  return blocks.map(function (b) {
    if (b.type === 'heading') return '<h4 class="ph">' + esc(b.text) + '</h4>';
    if (b.type === 'chart') return chart(b);
    if (b.type === 'bars') return bars(b);
    return life(b);
  }).join('');
}

// ---- the rail ----
function renderRail() {
  var n = outline.steps.length, html = outline.steps.map(function (s, i) {
    var state = ui.decided[s.id] ? (ui.stale[s.id] ? 'look' : 'done') : 'todo', cur = i === ui.step;
    var sub = state === 'done' ? 'Decided' : (state === 'look' ? 'Look again: another step changed' : 'Not decided yet');
    return '<li><button class="rail' + (cur ? ' cur' : '') + '" data-go="' + i + '"' + (cur ? ' aria-current="step"' : '') + '><span class="n ' + state + '">' + (state === 'done' ? '✓' : i + 1) + '</span><span><span class="rt">' + esc(s.nav) + '</span><span class="rs">' + sub + '</span></span></button></li>';
  }).join('');
  var count = changedKeys().length, last = ui.step === n;
  html += '<li><button class="rail' + (last ? ' cur' : '') + '" data-go="' + n + '"' + (last ? ' aria-current="step"' : '') + '><span class="n todo">' + count + '</span><span><span class="rt">Your decisions</span><span class="rs">' + (count === 1 ? '1 value changed' : count + ' values changed') + '</span></span></button></li>';
  $('rail').innerHTML = html;
}

// ---- a step ----
function renderFields(fields) {
  $('fields').innerHTML = fields.map(function (f) {
    var id = 'f-' + f.k, v = D[f.k], start = outline.defaults[f.k], control;
    if (f.type === 'sel') control = '<select id="' + id + '" data-k="' + f.k + '">' + f.options.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (String(v) === String(o[0]) ? ' selected' : '') + '>' + esc(o[1]) + '</option>'; }).join('') + '</select>';
    else control = '<input class="num" id="' + id + '" data-k="' + f.k + '" type="text" inputmode="decimal" value="' + esc(shown(v)) + '"><input type="range" data-k="' + f.k + '" aria-label="' + esc(f.label) + '" min="0" max="' + (f.most || Math.max(start * 2.5, start + 4, v)) + '" step="' + (f.step || 1) + '" value="' + v + '">';
    return '<div class="field" data-field="' + f.k + '"><label for="' + id + '">' + esc(f.label) + '</label><div class="ctl">' + control + '</div><div class="meta"><span class="path">' + esc(f.path) + '</span><button class="reset" data-reset="' + f.k + '" hidden></button></div></div>';
  }).join('');
}
function markChanged(fields) {
  fields.forEach(function (f) {
    var button = document.querySelector('[data-reset="' + f.k + '"]'), differs = D[f.k] !== outline.defaults[f.k];
    if (!button) return;
    button.hidden = !differs; button.textContent = 'Reset to ' + (f.type === 'sel' ? "the engine's" : shown(outline.defaults[f.k]));
    button.closest('.field').classList.toggle('changed', differs);
  });
}
function loadStep() {
  var s = outline.steps[ui.step], mine = ++calls, key = s.id + ':' + ui.biome;
  $('picture').classList.add('busy');
  post('/api/step', { step: s.id, biome: ui.biome, decisions: D }).then(function (view) {
    if (mine !== calls) return;
    problem(''); lastView = view; adopt(view.decisions);
    if (shownStep !== key) { renderFields(view.fields); shownStep = key; }
    markChanged(view.fields);
    $('picture').innerHTML = picture(view.picture);
    $('means').innerHTML = view.means.map(function (m) { return '<li>' + esc(m) + '</li>'; }).join('');
  }).catch(function (err) { if (mine === calls) problem(err.message); })
    .then(function () { if (mine === calls) $('picture').classList.remove('busy'); });
}
// The server tidies numbers it cannot use (a lowest above the highest, say).
// Take its version, but never change a box while it is being typed in.
function adopt(tidied) {
  var moved = false;
  Object.keys(tidied || {}).forEach(function (k) {
    if (tidied[k] === D[k]) return;
    var box = document.querySelector('.field[data-field="' + k + '"]');
    if (box && box.contains(document.activeElement)) return;
    D[k] = tidied[k]; moved = true;
    if (!box) return;
    var text = box.querySelector('input.num'), range = box.querySelector('input[type=range]');
    if (text) text.value = shown(tidied[k]);
    if (range) range.value = tidied[k];
  });
  if (moved) { renderRail(); save(); }
}
function render() {
  clearTimeout(timer);
  rec = null; $('recbox').hidden = true; renderRail(); save();
  var n = outline.steps.length, last = ui.step === n;
  $('stepview').hidden = last; $('sumview').hidden = !last; $('copystep').disabled = last;
  if (last) { loadSummary(); return; }
  var s = outline.steps[ui.step];
  $('count').textContent = 'Step ' + (ui.step + 1) + ' of ' + n; $('q').textContent = s.q; $('how').textContent = s.how;
  $('biomepick').hidden = !s.biome;
  if (s.biome) $('biomepick').innerHTML = Object.keys(outline.biomes).map(function (b) { return '<button class="seg" data-biome="' + b + '" aria-pressed="' + (ui.biome === b) + '">' + esc(outline.biomes[b]) + '</button>'; }).join('');
  $('prev').hidden = ui.step === 0;
  $('next').textContent = ui.step === n - 1 ? 'Decide this and see all my decisions' : 'Decide this and go to step ' + (ui.step + 2);
  shownStep = null; loadStep();
}
// A changed number means every decided step that could depend on it gets a second look.
function touch(keys) {
  var here = ui.step;
  outline.steps.forEach(function (s, i) { if (i > here && ui.decided[s.id]) ui.stale[s.id] = true; });
  (keys || []).forEach(function (k) { var owner = outline.owners[k]; if (owner && stepIndex(owner) !== here && ui.decided[owner]) ui.stale[owner] = true; });
}
function setValue(k, v, from) {
  D[k] = v; touch([k]); rec = null; $('recbox').hidden = true;
  var box = document.querySelector('.field[data-field="' + k + '"]');
  if (box) {
    var text = box.querySelector('input.num'), range = box.querySelector('input[type=range]'), sel = box.querySelector('select');
    if (text && from !== 'text') text.value = shown(v);
    if (range && from !== 'range') { if (v > parseFloat(range.max)) range.max = v; range.value = v; }
    if (sel) sel.value = v;
  }
  renderRail(); save();
  clearTimeout(timer); timer = setTimeout(loadStep, from === 'sel' || !from ? 0 : 140);
}

// ---- the last page ----
function loadSummary() {
  var mine = ++calls, decided = outline.steps.filter(function (s) { return ui.decided[s.id] && !ui.stale[s.id]; }).map(function (s) { return s.id; });
  var todo = outline.steps.filter(function (s) { return decided.indexOf(s.id) < 0; }).map(function (s) { return s.nav; });
  $('sumtodo').textContent = todo.length ? 'Still to decide or look at again: ' + todo.join(', ') + '.' : 'Every step is decided.';
  post('/api/summary', { decisions: D, decided: decided }).then(function (sum) {
    if (mine !== calls) return;
    problem(''); lastSummary = sum; adopt(sum.decisions);
    $('sumresult').textContent = sum.result;
    $('patch').textContent = sum.copy.lines;
    $('sumlist').innerHTML = sum.changes.length ? sum.changes.map(function (c) {
      return '<li><div><strong>' + esc(c.label) + '</strong><span class="path">' + esc(c.path) + '</span></div><div class="chg"><span class="was">' + esc(c.was) + '</span> to <strong>' + esc(c.now) + '</strong></div><button class="reset" data-reset="' + c.k + '">Reset to ' + esc(c.was) + '</button></li>';
    }).join('') : '<li class="empty">You have not changed anything yet. These are the engine\'s numbers. Start at step 1.</li>';
  }).catch(function (err) { if (mine === calls) problem(err.message); });
}
function copyOut(text, box, status, what) {
  var blocked = box ? 'Copying was blocked here. Select the text in the box and copy it.' : 'Copying was blocked here. Allow this page to use the clipboard and try again.';
  var done = function (ok) { status.textContent = ok ? 'Copied: ' + what + '.' : blocked; };
  if (box) box.value = text;
  try { navigator.clipboard.writeText(text).then(function () { done(true); }, function () { if (box) box.select(); done(false); }); }
  catch (e) { if (box) box.select(); done(false); }
}

// ---- events ----
document.addEventListener('click', function (e) {
  var t = e.target.closest('button'); if (!t || !outline) return;
  var n = outline.steps.length;
  if (t.dataset.go !== undefined) { ui.step = parseInt(t.dataset.go, 10); render(); }
  else if (t.dataset.biome) { ui.biome = t.dataset.biome; render(); }
  else if (t.dataset.reset) {
    var k = t.dataset.reset;
    if (ui.step === n) {
      var from = stepIndex(outline.owners[k]);
      D[k] = outline.defaults[k];
      outline.steps.forEach(function (s, i) { if (i >= from && ui.decided[s.id]) ui.stale[s.id] = true; });
      renderRail(); save(); loadSummary();
    }
    else setValue(k, outline.defaults[k]);
  }
  else if (t.dataset.copy) { if (lastSummary) copyOut(lastSummary.copy[t.dataset.copy], $('copybox'), $('copied'), t.textContent.replace(/^Copy /, '')); }
  else if (t.id === 'copystep') { if (lastView) copyOut(lastView.context, null, $('stepcopied'), 'this step'); }
  else if (t.id === 'next') { var s = outline.steps[ui.step]; ui.decided[s.id] = true; delete ui.stale[s.id]; ui.step++; render(); }
  else if (t.id === 'prev') { ui.step--; render(); }
  else if (t.id === 'showrec') {
    t.disabled = true; t.textContent = 'Working it out…';
    var askedFor = JSON.stringify([ui.step, ui.biome, D]);
    post('/api/recommend', { step: outline.steps[ui.step].id, biome: ui.biome, decisions: D }).then(function (found) {
      if (askedFor !== JSON.stringify([ui.step, ui.biome, D])) return;
      rec = found; $('rectext').textContent = found.text;
      $('applyrec').hidden = !Object.keys(found.set).some(function (key) { return D[key] !== found.set[key]; });
      $('recbox').hidden = false; problem('');
    }).catch(function (err) { problem(err.message); })
      .then(function () { t.disabled = false; t.textContent = 'Show the recommended values'; });
  }
  else if (t.id === 'applyrec' && rec) { Object.keys(rec.set).forEach(function (key) { D[key] = rec.set[key]; }); touch(Object.keys(rec.set)); render(); }
  else if (t.id === 'resetall') { D = JSON.parse(JSON.stringify(outline.defaults)); ui.decided = {}; ui.stale = {}; ui.step = 0; render(); }
});
document.addEventListener('input', function (e) {
  var k = e.target.dataset && e.target.dataset.k; if (!k) return;
  if (e.target.tagName === 'SELECT') { var start = outline.defaults[k]; setValue(k, typeof start === 'number' ? parseFloat(e.target.value) : e.target.value, 'sel'); return; }
  var x = parseFloat(e.target.value); if (!isFinite(x) || x < 0) return;
  setValue(k, x, e.target.type === 'range' ? 'range' : 'text');
});

fetch('/api/outline').then(function (r) { return r.json(); }).then(function (found) {
  outline = found; D = JSON.parse(JSON.stringify(found.defaults)); restore(); render();
}).catch(function () { problem('The sandbox server is not answering. Start it with: pipenv run python app.py'); });
