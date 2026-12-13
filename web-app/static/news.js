/* The News pop-up, opened from the News button on the Meadow. It follows the News screen
   in the design canvas: "While you were away", one line for each thing that happened,
   newest first, with the blob it is about drawn beside it (both blobs for a friendship).
   Dead blobs are greyed out.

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
  words.appendChild(el('span', 'news-when', ago(item.at)));
  line.append(picture, words);
  return line;
}

function list(items) {
  const node = el('ul', 'news-list');
  items.forEach((item) => node.appendChild(row(item)));
  return node;
}

function show(news) {
  if (news.fresh.length) {
    body.replaceChildren(list(news.fresh));
    return;
  }
  const parts = [el('p', 'card-line', 'Nothing new since you last looked.')];
  if (news.earlier.length) {
    parts.push(el('p', 'news-earlier', 'Earlier'), list(news.earlier));
  }
  body.replaceChildren(...parts);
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
