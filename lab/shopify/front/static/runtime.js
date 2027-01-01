// What Shopify adds to every page of a shop, as far as a pixel depends on it: the pixel in a frame
// that cannot reach the page, and the question about tracking.

const YEAR = 365 * 24 * 60 * 60;
const page = JSON.parse(document.getElementById('shopify-page').textContent);

const cookie = {
  get: (name) => document.cookie.match(`(?:^|; )${name}=([^;]*)`)?.[1],
  set: (name, value) => (document.cookie = `${name}=${value}; path=/; max-age=${YEAR}; samesite=lax`),
};

/** "yes", "no", or nothing yet. */
const choice = () => cookie.get('_tracking_consent');

/** What a pixel is told about it, in the words of Shopify. */
function privacy() {
  const allowed = choice() === 'yes';
  return {
    customerPrivacy: {
      analyticsProcessingAllowed: allowed,
      marketingAllowed: allowed,
      preferencesProcessingAllowed: allowed,
      saleOfDataAllowed: allowed,
    },
  };
}

/** A frame without an origin of its own. It asks for everything by message. */
const prelude = (atPageLoad) => `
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
  const init = ${JSON.stringify(atPageLoad)};
  const ofConsent = [];
  const api = {
    analytics,
    browser,
    init,
    customerPrivacy: { subscribe: async (_name, listener) => void ofConsent.push(listener) },
  };
  addEventListener('message', ({ data }) => {
    if ('answer' in data) answers.get(data.call)(data.answer);
    else if ('consent' in data) ofConsent.forEach((listener) => listener(data.consent));
    else listeners[data.event.name]?.forEach((listener) => listener(data.event));
  });
`;

/** With the permission "Not required", so for everybody. Returns a way to tell it something. */
async function runPixel() {
  const atPageLoad = privacy();
  const pixel = await (await fetch(page.pixel)).text();
  const frame = document.createElement('iframe');
  frame.sandbox = 'allow-scripts allow-forms';
  frame.hidden = true;
  frame.srcdoc = `<script>${prelude(atPageLoad)}</script><script>${pixel}</script>`;
  addEventListener('message', ({ source, data }) => {
    if (source !== frame.contentWindow) return;
    const answer = window[data.area][data.method](...data.args);
    source.postMessage({ call: data.call, answer }, '*');
  });
  const isLoaded = new Promise((resolve) => frame.addEventListener('load', resolve));
  document.body.append(frame);
  await isLoaded;
  return (message) => frame.contentWindow.postMessage(message, '*');
}

// The number of this browser. It is kept only of those who have agreed.
const clientId = cookie.get('_client_id') ?? crypto.randomUUID();

function keepNumber() {
  if (choice() === 'yes') cookie.set('_client_id', clientId);
}

/** An event of Shopify has `data`, and one of a theme `customData`. */
function describe({ name, ...content }, seq) {
  const { hostname, href, origin, pathname, search } = location;
  return {
    id: `sh-${crypto.randomUUID()}`,
    clientId,
    name,
    timestamp: new Date().toISOString(),
    seq,
    type: 'data' in content ? 'standard' : 'custom',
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
    ...content,
  };
}

function askAboutTracking(tellPixel) {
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
    keepNumber();
    tellPixel({ consent: privacy() });
  });
  document.body.append(banner);
}

keepNumber();
const tellPixel = await runPixel();
let told = 0;
const tell = (event) => tellPixel({ event: describe(event, told++) });
[...page.events, ...Shopify.analytics.unheard].forEach(tell);
Shopify.analytics.publish = (name, customData) => tell({ name, customData });
if (!choice()) askAboutTracking(tellPixel);
