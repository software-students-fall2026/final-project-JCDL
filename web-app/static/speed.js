/* The speed button: pick how fast your own world runs.

   Each choice asks the engine through Actions.run (actions.js). Once the engine
   says done, the page reloads, so the love bar and trip times read the new pace.
   The speed changes game time only. Nothing here, or in meadow.js, makes the
   blobs move faster on screen. */
(function () {
'use strict';

// The menu comes after this script in the page, so wait for the whole page.
function start() {
const menu = document.getElementById('speed-menu');
if (!menu || !window.Actions) return;
const word = menu.querySelector('[data-speed-word]');
const choices = Array.from(menu.querySelectorAll('[data-speed]'));

function say(text, kind) {
  word.textContent = text;
  word.dataset.kind = kind;
}

choices.forEach((button) => {
  button.addEventListener('click', async () => {
    if (button.getAttribute('aria-pressed') === 'true') {
      menu.close();
      return;
    }
    choices.forEach((other) => { other.disabled = true; });
    const answer = await window.Actions.run('/world/speed', { speed: Number(button.dataset.speed) }, say);
    if (answer && answer.status === 'done') {
      window.location.reload();
      return;
    }
    // No answer yet means the action is still waiting for the engine. Keep the
    // choices locked, so a second speed is not queued behind the first.
    if (!answer) return;
    choices.forEach((other) => { other.disabled = false; });
  });
});
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
else start();
})();
