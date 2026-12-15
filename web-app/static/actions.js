/* Asking the engine for something, and waiting for its answer.

   Every move the player makes is an action: the page posts it, the server adds it to
   the engine's queue, and the engine marks it done or rejected on its next wake-up.
   The page follows it through GET /actions/<id>. This file is that one routine, for
   every pop-up that asks for something (purchases, expeditions). Giving love keeps
   its own, because it also keeps the love bar honest while taps are on their way.

   Use it from a page as window.Actions:
     Actions.run(url, body, onWord)   posts `body` to `url`, follows the action and
                                      returns the engine's answer ({status, reason}),
                                      or null when the page could not find out.
                                      onWord(text, kind) gets each step's words.
                                      kind is wait, done, soon or no
     Actions.about(seconds)           "about 5 minutes", for a time that is an estimate
     Actions.el(tag, className, text) a new element, its text set as text, never HTML */
(function () {
'use strict';

const NOT_READY = "That can't be done yet."; // engine/actions.py, NOT_AVAILABLE
const POLL_MS = 1000;
const GIVE_UP_AFTER = 30; // polls; the engine wakes every few seconds

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// What the engine said, in the words a pop-up shows, and how to colour it.
function answerWords(answer) {
  if (answer.status === 'done') return ['Done!', 'done'];
  if (answer.reason === NOT_READY) return ['Coming soon', 'soon'];
  return [answer.reason || 'That did not work.', 'no'];
}

async function follow(actionId) {
  for (let i = 0; i < GIVE_UP_AFTER; i += 1) {
    await new Promise((done) => setTimeout(done, POLL_MS));
    let answer;
    try {
      const response = await fetch('/actions/' + actionId, { headers: { Accept: 'application/json' } });
      if (!response.ok) break;
      answer = await response.json();
    } catch (error) {
      continue; // a dropped request is tried again on the next poll
    }
    if (answer.status !== 'pending') return answer;
  }
  return null;
}

async function run(url, body, onWord) {
  const say = onWord || (() => {});
  say('Asking the heavens…', 'wait');
  let actionId;
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body || {}),
    });
    if (!response.ok) throw new Error('refused');
    actionId = (await response.json()).action_id;
  } catch (error) {
    say('Could not reach the Meadow. Try again.', 'no');
    return null;
  }
  const answer = await follow(actionId);
  if (!answer) {
    say('No answer yet. It will happen when the world wakes.', 'wait');
    return null;
  }
  const [text, kind] = answerWords(answer);
  say(text, kind);
  return answer;
}

// A time that is only an estimate, in the largest unit that reads well.
function about(seconds) {
  if (seconds === null || seconds === undefined) return 'some time';
  if (seconds < 60) return 'under a minute';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return 'about ' + minutes + (minutes === 1 ? ' minute' : ' minutes');
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return 'about ' + hours + (hours === 1 ? ' hour' : ' hours') + (rest ? ' ' + rest + ' min' : '');
}

const api = { run, about, el, answerWords };
if (typeof window !== 'undefined') window.Actions = api;
if (typeof module !== 'undefined') module.exports = api;
})();
