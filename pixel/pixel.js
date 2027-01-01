// Tells the desk how far a visit gets in the shop.
//
// Goes into Shopify under Settings, Customer events, Add custom pixel, with the permission
// "Not required", because it looks at the consent itself. With "Required" Shopify starts it only
// after the consent, and promises only to the pixels of apps to tell them what came before that.

const COLLECTOR = 'http://localhost:8941/collect';
const STORAGE = 'crolab_unsent';
const MOST_UNSENT = 100;

// Everybody can open these pages. Behind any other first word there may be a key: to a checkout, to
// an order, or to an account whose password was forgotten.
const PUBLIC = new Set(['products', 'collections', 'pages', 'blogs', 'policies']);
const LANGUAGE = /^[a-z]{2}(-[a-z]{2,4})?$/;

/**
 * @import { Checkout, CustomEvent, MoneyV2, PixelEvents, ProductVariant, StandardEvent } from '@shopify/web-pixels-extension'
 * @import { Hit } from './hit.d.ts'
 */

/** @typedef {Exclude<Hit['name'], 'trial_seen'>} Standard */
/** @typedef {Pick<Hit, 'trial' | 'version'>} Trial */
/** @typedef {Pick<Hit, 'product' | 'variant' | 'quantity' | 'amount' | 'currency' | 'checkout' | 'country'> & Trial} Details */

/**
 * The events that are sent on, and what of each. A checkout event also carries the name, the e-mail
 * and the address of the customer. They are not read here, so they never leave the browser.
 *
 * @type {{ [Name in Standard]: (data: PixelEvents[Name]['data']) => Details }}
 */
const DETAILS = {
  page_viewed: () => ({}),
  collection_viewed: () => ({}),
  product_viewed: ({ productVariant }) => ({
    ...ofVariant(productVariant),
    ...ofMoney(productVariant.price),
  }),
  product_added_to_cart: ({ cartLine }) => ({
    ...ofVariant(cartLine?.merchandise),
    ...ofMoney(cartLine?.cost.totalAmount),
    quantity: cartLine?.quantity,
  }),
  cart_viewed: ({ cart }) => ({
    ...ofMoney(cart?.cost.totalAmount),
    quantity: cart?.totalQuantity ?? 0,
  }),
  checkout_started: ofCheckout,
  checkout_contact_info_submitted: ofCheckout,
  checkout_address_info_submitted: ofCheckout,
  checkout_shipping_info_submitted: ofCheckout,
  payment_info_submitted: ofCheckout,
  checkout_completed: ofCheckout,
};

/** @param {ProductVariant | undefined} variant @returns {Details} */
function ofVariant(variant) {
  return { product: variant?.product.id, variant: variant?.id };
}

/** @param {MoneyV2 | null | undefined} money @returns {Details} */
function ofMoney(money) {
  if (!money) return {};
  // Prices are added up in floating point, so three prints can cost 74.85000000000001.
  return { amount: Math.round(money.amount * 100) / 100, currency: money.currencyCode };
}

/** @param {{ checkout: Checkout }} data @returns {Details} */
function ofCheckout({ checkout }) {
  return {
    ...ofMoney(checkout.subtotalPrice),
    checkout: checkout.token,
    country: checkout.shippingAddress?.countryCode,
    quantity: checkout.lineItems.reduce((sum, line) => sum + line.quantity, 0),
  };
}

/** @param {string} userAgent @returns {Hit['device']} */
function deviceOf(userAgent) {
  if (/iPad|Android(?!.*Mobile)/.test(userAgent)) return 'tablet';
  return /Mobi/.test(userAgent) ? 'phone' : 'computer';
}

/** Only the name of another site, because an address can say who somebody is.
 *
 * @param {string} referrer @param {string} own @returns {string | null} */
function otherSite(referrer, own) {
  try {
    const site = new URL(referrer).hostname;
    return site && site !== own ? site : null;
  } catch {
    // Most of the time there is none. `URL.canParse` is missing in browsers from before 2024.
    return null;
  }
}

/** @param {string} path */
function withoutKeys(path) {
  const words = path.split('/');
  const first = LANGUAGE.test(words[1] ?? '') ? 2 : 1;
  return PUBLIC.has(words[first] ?? '') ? path : words.slice(0, first + 1).join('/');
}

/** @param {StandardEvent | CustomEvent} event @param {Hit['name']} name @param {Details} details @returns {Hit} */
function toHit(event, name, details) {
  const { document, navigator } = event.context;
  const tags = new URLSearchParams(document.location.search);
  return {
    id: event.id,
    name,
    at: event.timestamp,
    visitor: event.clientId,
    device: deviceOf(navigator.userAgent),
    path: withoutKeys(document.location.pathname),
    referrer: otherSite(document.referrer, document.location.hostname),
    utm_source: tags.get('utm_source'),
    utm_medium: tags.get('utm_medium'),
    utm_campaign: tags.get('utm_campaign'),
    ...details,
  };
}

/**
 * The hits that the desk has not confirmed, of this page and of those before it.
 *
 * @returns {Promise<Hit[]>}
 */
async function writtenDown() {
  try {
    const hits = JSON.parse((await browser.localStorage.getItem(STORAGE)) ?? '[]');
    return Array.isArray(hits) ? hits : [];
  } catch {
    return [];
  }
}

// The storage answers later, so one change has to wait for the one before.
let lastChange = Promise.resolve();

/** @param {(hits: Hit[]) => Hit[]} change */
function rewrite(change) {
  lastChange = lastChange
    .then(async () => {
      const hits = change(await writtenDown()).slice(-MOST_UNSENT);
      await browser.localStorage.setItem(STORAGE, JSON.stringify(hits));
    })
    .catch(() => {
      // A browser that keeps nothing. Its hits still go out, once.
    });
}

/**
 * Crosses the hits out as soon as the desk has answered. The desk knows a hit by its id, so it does
 * no harm to send one again whose answer got lost.
 *
 * @param {Hit[]} hits @param {RequestInit} [how]
 */
async function send(hits, how) {
  const request = { method: 'POST', body: JSON.stringify({ hits }), ...how };
  const answer = await fetch(COLLECTOR, request).catch(() => null);
  if (!answer || answer.status >= 500) return;
  // Whatever the desk refuses today, it would refuse tomorrow.
  const sent = new Set(hits.map((hit) => hit.id));
  rewrite((all) => all.filter((hit) => !sent.has(hit.id)));
}

/** A closed tab, a dead network and a desk that is down all leave their hits to the next page. */
async function sendWhatIsLeft() {
  const hits = await writtenDown();
  // Without `keepalive`, which takes 64 KB at most. If this page closes too soon, the next one tries.
  if (hits.length > 0) await send(hits);
}

/** @param {Hit} hit */
function record(hit) {
  rewrite((hits) => [...hits, hit]);
  // The browser finishes this even if the page is gone by then.
  void send([hit], { keepalive: true });
}

let hasAgreed = false;

/**
 * What the visitor did on this page before they agreed. It is written down nowhere, so if they never
 * agree, it is gone with the page.
 *
 * @type {Hit[]}
 */
let waiting = [];

/** @param {Hit} hit */
function take(hit) {
  if (hasAgreed) record(hit);
  else waiting.push(hit);
}

/** @template {Standard} Name @param {Name} name */
function listen(name) {
  analytics.subscribe(name, (event) => {
    const { data } = /** @type {PixelEvents[Name]} */ (event);
    take(toHit(/** @type {StandardEvent} */ (event), name, DETAILS[name](data)));
  });
}

/** The theme tells which version of an A/B test it shows. Whatever else is in there stays here. */
function listenToTrials() {
  analytics.subscribe('crolab:trial_seen', (event) => {
    const { customData } = /** @type {CustomEvent} */ (event);
    const { trial, version } = /** @type {Trial} */ (customData ?? {});
    take(toHit(event, 'trial_seen', { trial, version }));
  });
}

/** @param {{ customerPrivacy: { analyticsProcessingAllowed: boolean } }} answer */
function heed({ customerPrivacy }) {
  const hadAgreed = hasAgreed;
  hasAgreed = customerPrivacy.analyticsProcessingAllowed;
  if (hasAgreed && !hadAgreed) {
    void sendWhatIsLeft();
    waiting.forEach(record);
  }
  if (hadAgreed && !hasAgreed) rewrite(() => []);
  waiting = [];
}

/** @type {Standard[]} */ (Object.keys(DETAILS)).forEach((name) => listen(name));
listenToTrials();
// `init` has the consent as it was when the page was loaded. Most people give it after that.
heed(init);
api.customerPrivacy.subscribe('visitorConsentCollected', heed);
