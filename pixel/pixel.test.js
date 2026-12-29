import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { setImmediate as allDone } from 'node:timers/promises';
import vm from 'node:vm';

const SOURCE = readFileSync(new URL('./pixel.js', import.meta.url), 'utf8');
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) Mobile/15E148 Safari/604.1';

const LOW_TIDE = {
  id: '810103',
  price: { amount: 39.95, currencyCode: 'EUR' },
  product: { id: '8101', title: 'Low Tide' },
};
const CHECKOUT = {
  token: 'c0a8012e5f',
  email: 'mila@example.com',
  phone: '+31201234567',
  subtotalPrice: { amount: 79.9, currencyCode: 'EUR' },
  shippingAddress: {
    firstName: 'Mila',
    lastName: 'Jansen',
    address1: 'Kinderhuissingel 12',
    zip: '2013 AS',
    city: 'Haarlem',
    countryCode: 'NL',
  },
  lineItems: [{ quantity: 2, title: 'Low Tide', variant: LOW_TIDE }],
};
const EVENTS = {
  page_viewed: {},
  collection_viewed: { collection: { id: '1', title: 'All' } },
  product_viewed: { productVariant: LOW_TIDE },
  product_added_to_cart: {
    cartLine: { merchandise: LOW_TIDE, quantity: 1, cost: { totalAmount: LOW_TIDE.price } },
  },
  cart_viewed: { cart: { totalQuantity: 1, cost: { totalAmount: LOW_TIDE.price } } },
  checkout_started: { checkout: CHECKOUT },
  checkout_contact_info_submitted: { checkout: CHECKOUT },
  checkout_address_info_submitted: { checkout: CHECKOUT },
  checkout_shipping_info_submitted: { checkout: CHECKOUT },
  payment_info_submitted: { checkout: CHECKOUT },
  checkout_completed: { checkout: CHECKOUT },
};

/** One page of the shop, with the pixel on it. */
function openPage({ storage = new Map(), status = 200, allowed = true, ...page } = {}) {
  const listeners = {};
  const batches = [];
  let count = storage.size * 1000;
  vm.runInNewContext(SOURCE, {
    URL,
    URLSearchParams,
    init: { customerPrivacy: { analyticsProcessingAllowed: allowed } },
    analytics: { subscribe: (name, listener) => (listeners[name] = listener) },
    browser: {
      localStorage: {
        getItem: async (key) => storage.get(key) ?? null,
        setItem: async (key, value) => void storage.set(key, value),
      },
    },
    fetch: async (_address, { body }) => {
      if (status === 0) throw new TypeError('Failed to fetch');
      batches.push(JSON.parse(body).hits);
      return { status };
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
    listeners,
    async publish(...names) {
      for (const name of names) {
        const id = `sh-${String((count += 1)).padStart(8, '0')}`;
        const timestamp = '2026-09-07T10:00:00.120Z';
        listeners[name]({ id, name, timestamp, clientId: 'b1946ac9', context, data: EVENTS[name] });
      }
      await allDone();
    },
  };
}

test('a print in the cart is told with what it is and what it costs', async () => {
  const page = openPage({ pathname: '/cart', search: '?utm_source=instagram&utm_medium=paid' });
  await page.publish('product_added_to_cart');
  assert.deepEqual(page.batches, [
    [
      {
        id: 'sh-00000001',
        name: 'product_added_to_cart',
        at: '2026-09-07T10:00:00.120Z',
        visitor: 'b1946ac9',
        device: 'phone',
        path: '/cart',
        referrer: null,
        utm_source: 'instagram',
        utm_medium: 'paid',
        utm_campaign: null,
        product: '8101',
        variant: '810103',
        amount: 39.95,
        currency: 'EUR',
        quantity: 1,
      },
    ],
  ]);
});

test('nothing that names a customer leaves the browser', async () => {
  const page = openPage();
  await page.publish(...Object.keys(EVENTS));
  const sent = JSON.stringify(page.batches);
  assert.equal(page.batches.flat().length, Object.keys(EVENTS).length);
  assert.match(sent, /"country":"NL"/);
  assert.doesNotMatch(sent, /mila|jansen|kinderhuis|2013|haarlem|\+31/i);
});

test('a visitor who refused is not even listened to', () => {
  assert.deepEqual(openPage({ allowed: false }).listeners, {});
});

test('what a dead network held back goes out with the next page', async () => {
  const { storage, publish } = openPage({ status: 0 });
  await publish('page_viewed', 'product_viewed');
  const next = openPage({ storage });
  await next.publish('cart_viewed');
  assert.deepEqual(
    next.batches.map((batch) => batch.map((hit) => hit.name)),
    [['page_viewed', 'product_viewed', 'cart_viewed']],
  );
  assert.equal(storage.get('crolab_unsent'), '[]');
});

for (const [status, kept] of [[200, 0], [400, 0], [503, 1]]) {
  test(`after an answer of ${status} the hit is ${kept ? 'kept' : 'done with'}`, async () => {
    const page = openPage({ status });
    await page.publish('page_viewed');
    assert.equal(JSON.parse(page.storage.get('crolab_unsent')).length, kept);
  });
}

test('a desk that is down for long does not fill up the browser', async () => {
  const page = openPage({ status: 503 });
  for (let n = 0; n < 130; n += 1) await page.publish('page_viewed');
  assert.equal(JSON.parse(page.storage.get('crolab_unsent')).length, 100);
});

test('a sum in floating point is sent in cents', async () => {
  const page = openPage();
  EVENTS.cart_viewed.cart.cost.totalAmount = { amount: 24.95 * 3, currencyCode: 'EUR' };
  await page.publish('cart_viewed');
  assert.equal(page.batches[0][0].amount, 74.85);
});

for (const [userAgent, device] of [
  [IPHONE, 'phone'],
  ['Mozilla/5.0 (Linux; Android 16; Pixel 10) Chrome/143.0.0.0 Mobile Safari/537.36', 'phone'],
  ['Mozilla/5.0 (Linux; Android 16; SM-X910) Chrome/143.0.0.0 Safari/537.36', 'tablet'],
  ['Mozilla/5.0 (iPad; CPU OS 18_1 like Mac OS X) Mobile/15E148 Safari/604.1', 'tablet'],
  ['Mozilla/5.0 (X11; Linux x86_64) Chrome/143.0.0.0 Safari/537.36', 'computer'],
]) {
  test(`${userAgent} is a ${device}`, async () => {
    const page = openPage({ userAgent });
    await page.publish('page_viewed');
    assert.equal(page.batches[0][0].device, device);
  });
}

for (const [referrer, site] of [
  ['https://www.google.com/search?q=mila+jansen', 'www.google.com'],
  ['https://hangwell.example/collections/all', null],
  ['', null],
]) {
  test(`of the way here, "${referrer}", only the other site is told`, async () => {
    const page = openPage({ referrer });
    await page.publish('page_viewed');
    assert.equal(page.batches[0][0].referrer, site);
  });
}
