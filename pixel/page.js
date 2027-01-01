// One page of the shop with the pixel on it, as far as the pixel can tell.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { setImmediate as allDone } from 'node:timers/promises';
import vm from 'node:vm';

const SOURCE = readFileSync(new URL('./pixel.js', import.meta.url), 'utf8');
export const IPHONE =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) Mobile/15E148 Safari/604.1';
const EVERYTHING_ELSE = {
  marketingAllowed: true,
  preferencesProcessingAllowed: true,
  saleOfDataAllowed: true,
};
// What a browser agrees to send on after the page is gone.
const MOST_KEPT_ALIVE = 64 * 1024;

/** As customers have it whose phone is a few years old. */
class OldURL extends URL {
  static canParse = undefined;
}

/**
 * `status` is what the desk answers. With 0 there is no network, and a promise makes it wait.
 * `allowed` is what the visitor had said when the page was loaded.
 */
export function openPage({ storage = new Map(), status = 200, allowed = true, ...page } = {}) {
  const listeners = {};
  const consentListeners = [];
  const batches = [];
  let count = storage.size * 1000;
  vm.runInNewContext(SOURCE, {
    URL: OldURL,
    URLSearchParams,
    init: { customerPrivacy: { analyticsProcessingAllowed: allowed } },
    api: {
      customerPrivacy: {
        subscribe: async (name, listener) => {
          assert.equal(name, 'visitorConsentCollected');
          consentListeners.push(listener);
        },
      },
    },
    analytics: { subscribe: (name, listener) => (listeners[name] = listener) },
    browser: {
      localStorage: {
        getItem: async (key) => storage.get(key) ?? null,
        setItem: async (key, value) => void storage.set(key, value),
      },
    },
    fetch: async (_address, { body, keepalive = false }) => {
      const isTooMuch = keepalive && Buffer.byteLength(body) > MOST_KEPT_ALIVE;
      if (status === 0 || isTooMuch) throw new TypeError('Failed to fetch');
      batches.push(JSON.parse(body).hits);
      return { status: await status };
    },
  });
  const { userAgent = IPHONE, referrer = '', search = '', pathname = '/' } = page;
  const context = {
    document: { location: { hostname: 'hangwell.example', pathname, search }, referrer },
    navigator: { userAgent },
  };
  return {
    batches,
    storage,
    /** The visitor answers the question about cookies, or changes their mind. */
    async say(analyticsProcessingAllowed) {
      const event = { customerPrivacy: { ...EVERYTHING_ELSE, analyticsProcessingAllowed } };
      for (const listener of consentListeners) listener(event);
      await allDone();
    },
    /** Takes `{ name, data }` for each event, or `{ name, customData }` for one of the theme. */
    async publish(...events) {
      for (const event of events) {
        const id = `sh-${String((count += 1)).padStart(8, '0')}`;
        const timestamp = '2026-09-07T10:00:00.120Z';
        listeners[event.name]({ id, timestamp, clientId: 'b1946ac9', context, ...event });
      }
      await allDone();
    },
  };
}
