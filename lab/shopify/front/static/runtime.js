// What Shopify adds to every page of a shop, as far as a pixel depends on it: the question about
// tracking, and once a visitor has agreed, the pixel in a frame that cannot reach the page.

const YEAR = 365 * 24 * 60 * 60;
const page = JSON.parse(document.getElementById('shopify-page').textContent);

const cookie = {
  get: (name) => document.cookie.match(`(?:^|; )${name}=([^;]*)`)?.[1],
  set: (name, value) => (document.cookie = `${name}=${value}; path=/; max-age=${YEAR}; samesite=lax`),
};

/** A frame without an origin of its own. It asks for everything by message. */
const PRELUDE = `
  const listeners = {};
  const answers = new Map();
  const ask = (area, method, ...args) =>
    new Promise((resolve) => {
      answers.set(answers.size, resolve);
      parent.postMessage({ call: answers.size - 1, area, method, args }, '*');
    });
  const storage = (area) => ({
    getItem: (key) => ask(area, 'getItem', key),
    setItem: (key, value) => ask(area, 'setItem', key, value),
    removeItem: (key) => ask(area, 'removeItem', key),
  });
  const browser = {
    localStorage: storage('localStorage'),
    sessionStorage: storage('sessionStorage'),
  };
  const analytics = {
    subscribe: async (name, listener) => void (listeners[name] ??= []).push(listener),
  };
  const init = {
    customerPrivacy: {
      analyticsProcessingAllowed: true,
      marketingAllowed: true,
      preferencesProcessingAllowed: true,
      saleOfDataAllowed: true,
    },
  };
  addEventListener('message', ({ data }) => {
    if ('answer' in data) answers.get(data.call)(data.answer);
    else listeners[data.event.name]?.forEach((listener) => listener(data.event));
  });
`;

async function runPixel() {
  const pixel = await (await fetch(page.pixel)).text();
  const frame = document.createElement('iframe');
  frame.sandbox = 'allow-scripts allow-forms';
  frame.hidden = true;
  frame.srcdoc = `<script>${PRELUDE}</script><script>${pixel}</script>`;
  addEventListener('message', ({ source, data }) => {
    if (source !== frame.contentWindow) return;
    const answer = window[data.area][data.method](...data.args);
    source.postMessage({ call: data.call, answer }, '*');
  });
  frame.addEventListener('load', () =>
    page.events.forEach((event, n) => frame.contentWindow.postMessage({ event: tell(event, n) }, '*')),
  );
  document.body.append(frame);
}

function tell({ name, data }, seq) {
  const { hostname, href, origin, pathname, search } = location;
  if (!cookie.get('_shopify_y')) cookie.set('_shopify_y', crypto.randomUUID());
  return {
    id: `sh-${crypto.randomUUID()}`,
    clientId: cookie.get('_shopify_y'),
    name,
    timestamp: new Date().toISOString(),
    seq,
    type: 'standard',
    context: {
      document: {
        characterSet: document.characterSet,
        location: { hostname, href, origin, pathname, search },
        referrer: document.referrer,
        title: document.title,
      },
      navigator: { language: navigator.language, userAgent: navigator.userAgent },
      window: { innerHeight, innerWidth },
    },
    data,
  };
}

function askAboutTracking() {
  const banner = document.createElement('form');
  banner.className = 'consent';
  banner.setAttribute('aria-label', 'Cookies');
  banner.innerHTML = `
    <p>May we count how the shop is used? It works the same if you say no.</p>
    <button value="yes">Yes, count me</button>
    <button value="no">No</button>`;
  banner.addEventListener('submit', (event) => {
    event.preventDefault();
    cookie.set('_tracking_consent', event.submitter.value);
    banner.remove();
    if (event.submitter.value === 'yes') void runPixel();
  });
  document.body.append(banner);
}

const consent = cookie.get('_tracking_consent');
if (consent === 'yes') void runPixel();
if (!consent) askAboutTracking();
