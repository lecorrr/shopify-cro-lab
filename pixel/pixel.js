// Tells the desk how far a visit gets in the shop.
//
// Goes into Shopify under Settings, Customer events, Add custom pixel, with the permission
// "Required: Analytics". Shopify then runs it only for visitors who have agreed to that.

const COLLECTOR = 'http://localhost:8941/collect';
const STORAGE = 'crolab_unsent';
// A browser sends at most 64 KB after the page is gone, and a hit has about 400 bytes.
const MOST_UNSENT = 100;

/**
 * @import { Checkout, MoneyV2, PixelEvents, ProductVariant, StandardEvent } from '@shopify/web-pixels-extension'
 * @import { Hit } from './hit.d.ts'
 */

/** @typedef {Pick<Hit, 'product' | 'variant' | 'quantity' | 'amount' | 'currency' | 'checkout' | 'country'>} Details */

/**
 * The events that are sent on, and what of each. A checkout event also carries the name, the e-mail
 * and the address of the customer. They are not read here, so they never leave the browser.
 *
 * @type {{ [Name in Hit['name']]: (data: PixelEvents[Name]['data']) => Details }}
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

/** @param {StandardEvent} event @param {Hit['name']} name @param {Details} details @returns {Hit} */
function toHit(event, name, details) {
  const { document, navigator } = event.context;
  const tags = new URLSearchParams(document.location.search);
  return {
    id: event.id,
    name,
    at: event.timestamp,
    visitor: event.clientId,
    device: deviceOf(navigator.userAgent),
    path: document.location.pathname,
    referrer: otherSite(document.referrer, document.location.hostname),
    utm_source: tags.get('utm_source'),
    utm_medium: tags.get('utm_medium'),
    utm_campaign: tags.get('utm_campaign'),
    ...details,
  };
}

/** @type {Hit[]} */
let waiting = [];
let isSending = false;

/** @returns {Promise<Hit[]>} */
async function unsent() {
  return JSON.parse((await browser.localStorage.getItem(STORAGE)) || '[]');
}

/**
 * Hits are written down before they are sent, and crossed out once the desk has answered. So those
 * that a closed tab or a dead network held back go out with the next page. The desk knows a hit by
 * its id, and does not count it twice.
 */
async function send() {
  if (isSending) return;
  isSending = true;
  try {
    while (waiting.length > 0) {
      const batch = [...(await unsent()), ...waiting].slice(-MOST_UNSENT);
      waiting = [];
      await browser.localStorage.setItem(STORAGE, JSON.stringify(batch));
      const answer = await fetch(COLLECTOR, {
        method: 'POST',
        keepalive: true,
        body: JSON.stringify({ hits: batch }),
      });
      if (answer.status >= 500) return;
      // Whatever the desk refuses today, it would refuse tomorrow.
      const sent = new Set(batch.map((hit) => hit.id));
      const left = (await unsent()).filter((hit) => !sent.has(hit.id));
      await browser.localStorage.setItem(STORAGE, JSON.stringify(left));
    }
  } catch {
    // No network. The batch stays written down.
  } finally {
    isSending = false;
  }
}

/** @template {Hit['name']} Name @param {Name} name */
function listen(name) {
  analytics.subscribe(name, (event) => {
    const { data } = /** @type {PixelEvents[Name]} */ (event);
    waiting.push(toHit(/** @type {StandardEvent} */ (event), name, DETAILS[name](data)));
    void send();
  });
}

// Shopify has checked this already, unless somebody sets the permission to "Not required".
if (init.customerPrivacy.analyticsProcessingAllowed) {
  /** @type {Hit['name'][]} */ (Object.keys(DETAILS)).forEach((name) => listen(name));
}
