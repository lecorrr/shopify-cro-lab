import assert from 'node:assert/strict';
import { test } from 'node:test';
import { IPHONE, openPage } from './page.js';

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
    address1: 'Museumstraat 1',
    zip: '1071 XX',
    city: 'Amsterdam',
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

const told = (...names) => names.map((name) => ({ name, data: EVENTS[name] }));

test('a print in the cart is told with what it is and what it costs', async () => {
  const page = openPage({ pathname: '/cart', search: '?utm_source=instagram&utm_medium=paid' });
  await page.publish(...told('product_added_to_cart'));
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
  await page.publish(...told(...Object.keys(EVENTS)));
  const sent = JSON.stringify(page.batches);
  assert.equal(page.batches.flat().length, Object.keys(EVENTS).length);
  assert.match(sent, /"country":"NL"/);
  assert.doesNotMatch(sent, /mila|jansen|kinderhuis|2013|haarlem|\+31/i);
});

const NEVER = new Promise(() => {});
const namesOf = (batches) => batches.map((batch) => batch.map((hit) => hit.name));
const isUntouched = ({ batches, storage }) => batches.length === 0 && storage.size === 0;

test('nothing is sent or written down of a visitor who has not agreed', async () => {
  const page = openPage({ allowed: false });
  await page.publish(...told(...Object.keys(EVENTS)));
  assert.ok(isUntouched(page));
  await page.say(false);
  assert.ok(isUntouched(page));
});

const seen = (customData) => ({ name: 'crolab:trial_seen', customData });
const SEEN = seen({ trial: 'low-button', version: 'treatment', shownTo: 'mila@example.com' });

test('the version of an A/B test is told, and nothing else that the theme may say', async () => {
  const page = openPage({ pathname: '/products/low-tide' });
  await page.publish(SEEN);
  const [[hit]] = page.batches;
  assert.equal(hit.name, 'trial_seen');
  assert.deepEqual([hit.trial, hit.version, hit.path], ['low-button', 'treatment', '/products/low-tide']);
  assert.doesNotMatch(JSON.stringify(hit), /mila/);
});

test('whoever has not agreed has seen no version either, as far as the desk knows', async () => {
  const page = openPage({ allowed: false });
  await page.publish(SEEN);
  assert.ok(isUntouched(page));
  await page.say(true);
  assert.deepEqual(namesOf(page.batches), [['trial_seen']]);
});

test('nonsense that somebody tells from a console stops no other event', async () => {
  const page = openPage();
  await page.publish(seen(null), ...told('page_viewed'));
  assert.deepEqual(namesOf(page.batches), [['trial_seen'], ['page_viewed']]);
});

test('whoever agrees is counted from the page on which they did', async () => {
  const page = openPage({ allowed: false, search: '?utm_source=instagram&utm_medium=paid_social' });
  await page.publish(...told('page_viewed', 'collection_viewed'));
  await page.say(true);
  await page.publish(...told('product_viewed'));
  const seen = ['page_viewed', 'collection_viewed', 'product_viewed'];
  assert.deepEqual(namesOf(page.batches).flat(), seen);
  assert.equal(page.batches[0][0].utm_source, 'instagram');
  assert.equal(page.storage.get('crolab_unsent'), '[]');
});

test('what somebody did before they said no is forgotten, even if they agree later', async () => {
  const page = openPage({ allowed: false });
  await page.publish(...told('page_viewed'));
  await page.say(false);
  await page.publish(...told('product_viewed'));
  await page.say(true);
  assert.deepEqual(namesOf(page.batches), [['product_viewed']]);
});

test('whoever says the same again is not counted twice', async () => {
  const page = openPage({ allowed: false });
  await page.publish(...told('page_viewed'));
  await page.say(true);
  await page.say(true);
  assert.deepEqual(namesOf(page.batches), [['page_viewed']]);
});

test('whoever takes their yes back is not counted from then on, nor what is unsent', async () => {
  const page = openPage({ status: 0 });
  await page.publish(...told('page_viewed'));
  assert.equal(JSON.parse(page.storage.get('crolab_unsent')).length, 1);
  await page.say(false);
  await page.publish(...told('product_viewed'));
  assert.equal(page.storage.get('crolab_unsent'), '[]');
  assert.deepEqual(page.batches, []);
});

test('a hit goes out by itself, whatever became of the one before', async () => {
  const page = openPage({ status: NEVER });
  await page.publish(...told('checkout_started'));
  await page.publish(...told('checkout_completed'));
  assert.deepEqual(namesOf(page.batches), [['checkout_started'], ['checkout_completed']]);
});

for (const [what, status] of [
  ['a dead network', 0],
  ['a desk that is down', 503],
  ['a page that closed before the answer', NEVER],
]) {
  test(`what ${what} held back goes out with the next page`, async () => {
    const { storage, publish } = openPage({ status });
    await publish(...told('page_viewed', 'product_viewed'));
    await publish(...told('cart_viewed'));
    const next = openPage({ storage });
    await next.publish();
    assert.deepEqual(namesOf(next.batches), [['page_viewed', 'product_viewed', 'cart_viewed']]);
    assert.equal(storage.get('crolab_unsent'), '[]');
  });
}

for (const status of [200, 400]) {
  test(`after an answer of ${status} the hits are done with`, async () => {
    const page = openPage({ status });
    await page.publish(...told('page_viewed', 'product_viewed'));
    assert.equal(page.storage.get('crolab_unsent'), '[]');
  });
}

test('a desk that is down for long does not fill up the browser', async () => {
  const page = openPage({ status: 503 });
  for (let n = 0; n < 130; n += 1) await page.publish(...told('page_viewed'));
  assert.equal(JSON.parse(page.storage.get('crolab_unsent')).length, 100);
});

test('what was held back goes out also when it is more than a closed page may send', async () => {
  const { storage, publish } = openPage({ status: 0, search: `?utm_campaign=${'a'.repeat(700)}` });
  await publish(...Array(100).fill(told('page_viewed')).flat());
  const next = openPage({ storage });
  await next.publish();
  assert.equal(next.batches.flat().length, 100);
});

test('a browser that keeps nothing still sends', async () => {
  const blocked = () => {
    throw new Error('storage is blocked');
  };
  const page = openPage({ storage: { size: 0, get: blocked, set: blocked } });
  await page.publish(...told('page_viewed', 'product_viewed'));
  assert.deepEqual(namesOf(page.batches), [['page_viewed'], ['product_viewed']]);
});

for (const unreadable of ['', '[{"id":"sh-', 'null', '{}']) {
  test(`"${unreadable}" where hits should be written down does no harm`, async () => {
    const page = openPage({ storage: new Map([['crolab_unsent', unreadable]]), status: 503 });
    await page.publish(...told('page_viewed'));
    assert.equal(JSON.parse(page.storage.get('crolab_unsent')).length, 1);
  });
}

test('a sum in floating point is sent in cents', async () => {
  const page = openPage();
  EVENTS.cart_viewed.cart.cost.totalAmount = { amount: 24.95 * 3, currencyCode: 'EUR' };
  await page.publish(...told('cart_viewed'));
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
    await page.publish(...told('page_viewed'));
    assert.equal(page.batches[0][0].device, device);
  });
}

for (const [pathname, sent] of [
  ['/', '/'],
  ['/cart', '/cart'],
  ['/products/low-tide', '/products/low-tide'],
  ['/collections/all/products/low-tide', '/collections/all/products/low-tide'],
  ['/pages/about', '/pages/about'],
  ['/nl', '/nl'],
  ['/en-gb/products/low-tide', '/en-gb/products/low-tide'],
  ['/en-gb/cart/c/Z2NwLWV1cm9wZQ', '/en-gb/cart'],
  ['/checkouts/cn/Z2NwLWV1cm9wZQ/information', '/checkouts'],
  ['/61234567890/orders/b1946ac92492d234', '/61234567890'],
  ['/account/reset/7011234567/6b3c6f1d', '/account'],
  ['/gift_cards/61234567890/b1946ac9', '/gift_cards'],
]) {
  test(`of the path ${pathname} the desk is told ${sent}`, async () => {
    const page = openPage({ pathname });
    await page.publish(...told('page_viewed'));
    assert.equal(page.batches[0][0].path, sent);
  });
}

for (const [referrer, site] of [
  ['https://www.google.com/search?q=mila+jansen', 'www.google.com'],
  ['https://hangwell.example/collections/all', null],
  ['', null],
  ['no address at all', null],
]) {
  test(`of the way here, "${referrer}", only the other site is told`, async () => {
    const page = openPage({ referrer });
    await page.publish(...told('page_viewed'));
    assert.equal(page.batches[0][0].referrer, site);
  });
}
