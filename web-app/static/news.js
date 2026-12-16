/* The News pop-up, opened from the News button on the Meadow. It follows the News screen
   in the design canvas: "While you were away", one line for each thing that happened,
   newest first, with the blob it is about drawn beside it (both blobs for a friendship).
   Dead blobs are greyed out. The lines are sorted into five groups that fold shut, and
   a trip shows only its latest line. "Earlier news" brings older lines back.

   The server writes the sentences (GET /news). Opening the pop-up marks the news as seen
   (POST /news/seen) up to the newest line shown, and clears the badge on the button.
   When nothing is new, the pop-up says so and shows the last few older lines.

   Use it from a page as window.News, after blob.js:
     News.open()             fetches the news and shows it
     News.showCount(count)   sets the badge on the News button; 0 hides it

   Every sentence is set with textContent, never as HTML, because players name their blobs. */
(function () {
'use strict';

const CLOSE_ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="#3b2a4f" stroke-width="3.5" stroke-linecap="round"/></svg>';
const PICTURE_SIZE = 100; // every blob at full size, so each line's picture reads clearly
const when = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

let dialog = null;
let body = null;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// "5 minutes ago", "yesterday": how long ago, in the largest unit that fits.
function ago(iso) {
  const seconds = Math.round((new Date(iso).getTime() - Date.now()) / 1000);
  const units = [['day', 86400], ['hour', 3600], ['minute', 60]];
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) return when.format(Math.round(seconds / size), unit);
  }
  return 'just now';
}

function showCount(count) {
  const button = document.querySelector('[data-news]');
  const badge = document.querySelector('[data-news-badge]');
  if (!button || !badge) return;
  badge.textContent = count;
  badge.hidden = !count;
  button.setAttribute('aria-label', count ? 'News, ' + count + ' new' : 'News');
}

function row(item) {
  const line = el('li', 'news-row');
  const picture = el('span', 'news-picture' + (item.blobs.length > 1 ? ' pair' : ''));
  item.blobs.forEach((blob) => {
    // Drawn from the blob's look genes, which are numbers and fixed words only.
    const one = el('span', 'news-blob' + (blob.gone ? ' gone' : ''));
    one.innerHTML = window.BlobGod.svg(blob.genes, PICTURE_SIZE);
    picture.appendChild(one);
  });
  if (!item.blobs.length) {
    picture.classList.add('star');
    picture.textContent = '✦';
  }
  const words = el('span', 'news-words', item.text);
  // A mishap death reads "Pip died." with what happened underneath.
  if (item.why) words.appendChild(el('span', 'news-why', item.why));
  words.appendChild(el('span', 'news-when', ago(item.at)));
  line.append(picture, words);
  // A newborn that still has its automatic name can be named from its birth's line.
  if (item.name_id && window.Meadow && window.Meadow.nameBlob) {
    const name = el('button', 'btn news-name', 'Name it');
    name.type = 'button';
    name.addEventListener('click', () => window.Meadow.nameBlob(item.name_id));
    line.appendChild(name);
  }
  return line;
}

function list(items) {
  const node = el('ul', 'news-list');
  items.forEach((item) => node.appendChild(row(item)));
  return node;
}

// One folding section for each group that has lines, in the server's order.
function grouped(items, groups) {
  const parts = [];
  groups.forEach((group) => {
    const mine = items.filter((item) => item.group === group.key);
    if (!mine.length) return;
    const section = el('details', 'news-group');
    section.open = true;
    const summary = el('summary', '', group.title);
    summary.appendChild(el('span', 'news-count', String(mine.length)));
    section.append(summary, list(mine));
    parts.push(section);
  });
  const known = new Set(groups.map((group) => group.key));
  const rest = items.filter((item) => !known.has(item.group));
  if (rest.length) parts.push(list(rest));
  return parts;
}

let groups = [];
let oldest = null;   // the time of the oldest line shown, for "Earlier news"
let older = null;    // the box the earlier lines go in

async function showEarlier(button) {
  button.disabled = true;
  let found;
  try {
    const query = oldest ? '?before=' + encodeURIComponent(oldest) : '';
    const response = await fetch('/news/earlier' + query, { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('refused');
    found = (await response.json()).earlier;
  } catch (error) {
    button.disabled = false;
    return;
  }
  if (!found.length) {
    button.replaceWith(el('p', 'card-line muted-ink', 'That is all the news there is.'));
    return;
  }
  oldest = found[found.length - 1].at;
  if (!older.childNodes.length) older.appendChild(el('p', 'news-earlier', 'Earlier'));
  older.appendChild(list(found));
  button.disabled = false;
}

function show(news) {
  groups = news.groups || [];
  const parts = news.fresh.length
    ? grouped(news.fresh, groups)
    : [el('p', 'card-line', 'Nothing new since you last looked.')];
  older = el('div', 'news-older');
  const shown = news.fresh.length ? news.fresh : [];
  oldest = shown.length ? shown[shown.length - 1].at : null;
  const more = el('button', 'btn deity-earn', 'Earlier news');
  more.type = 'button';
  more.addEventListener('click', () => showEarlier(more));
  body.replaceChildren(...parts, older, more);
}

async function markSeen(until) {
  if (!until) return;
  try {
    const response = await fetch('/news/seen', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ until }),
    });
    if (response.ok) showCount(0);
  } catch (error) {
    // Not marked: the badge stays, and the same news shows again next time.
  }
}

function build() {
  dialog = el('dialog', 'popup news');
  dialog.setAttribute('aria-labelledby', 'news-title');
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  const close = el('button', 'close');
  close.type = 'button';
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = CLOSE_ICON;
  close.addEventListener('click', () => dialog.close());
  const title = el('h2', '', 'While you were away');
  title.id = 'news-title';
  body = el('div', 'news-scroll');
  const back = el('button', 'btn primary', 'Back to the Meadow');
  back.type = 'button';
  back.addEventListener('click', () => dialog.close());
  dialog.append(close, title, body, back);
  document.body.appendChild(dialog);
}

async function open() {
  if (!dialog) build();
  body.replaceChildren(el('p', 'card-line', 'Gathering the news…'));
  if (!dialog.open) dialog.showModal();
  let news;
  try {
    const response = await fetch('/news', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('refused');
    news = await response.json();
  } catch (error) {
    body.replaceChildren(el('p', 'card-line', 'The news could not load. Close it and try again.'));
    return;
  }
  show(news);
  markSeen(news.seen_until);
}

window.News = { open, showCount };
})();
