// What there is on a page, measured in the page itself. Nothing here says whether that is good.
//
// The walk puts it into every page before the scripts of the shop. Things are found by what every
// theme has from Shopify, such as the addresses of products and the names of the two buttons.

globalThis.crolab = (() => {
  const TO_PRODUCTS = 'a[href*="/products/"], a[href*="/collections/"]';
  const TO_BUY = 'form[action*="/cart/add"] :is([name="add"], [type="submit"], button:not([type]))';
  const TO_CHECKOUT = '[name="checkout"], a[href*="/checkout"]';
  // “1.234,50”, and in France a space that does not break. The sign stands on the same line, because
  // the name above a price may end with a number.
  const NUMBER = String.raw`(\d{1,3}(?:[., \u00a0\u202f]\d{3})+|\d+)(?:[.,](\d{2}))?`;
  const MONEY = new RegExp(
    String.raw`€[^\S\n]?${NUMBER}(?!\d)|${NUMBER}[^\S\n]?€(?!\d)`,
    'g',
  );
  const CODE = /discount|coupon|promo|voucher/i;
  // On a phone the summary may be folded. Then its heading says what all of it costs.
  const TOTAL = /\b(total|order summary)\b/gi;

  /** Drawn, and neither beside the page nor folded away. @param {Element} element */
  function isVisible(element) {
    const { left, right, width, height } = element.getBoundingClientRect();
    const isDrawn = element.checkVisibility({ opacityProperty: true, visibilityProperty: true });
    const isBeside = right <= 0 || left >= innerWidth;
    return isDrawn && width > 1 && height > 1 && !isBeside && !isFolded(element);
  }

  /** In something that hides what it has no room for, and has no height. @param {Element} element */
  function isFolded(element) {
    /** @type {Element | null} */
    let each = element;
    while (each && each !== document.body && getComputedStyle(each).position !== 'fixed') {
      const { height } = each.getBoundingClientRect();
      if (height < 1 && getComputedStyle(each).overflowY !== 'visible') return true;
      each = each.parentElement;
    }
    return false;
  }

  /**
   * @param {string} selector
   * @param {ParentNode} [root]
   * @returns {HTMLElement[]}
   */
  const visible = (selector, root = document) =>
    /** @type {HTMLElement[]} */ ([...root.querySelectorAll(selector)]).filter(isVisible);

  const content = () => document.querySelector('main') ?? document.body;

  /** “€1.234,50” and “1,234.50 €” are both 1234.50. @param {string} text */
  const amountsIn = (text) =>
    [...text.matchAll(MONEY)].map(
      ([, before, cents, after, centsAfter]) =>
        `${(before ?? after ?? '').replace(/\D/g, '')}.${cents ?? centsAfter ?? '00'}`,
    );

  /** The smallest thing that has all of an amount in it. */
  const price = () =>
    visible('*', content()).find(
      (each) =>
        amountsIn(each.innerText).length &&
        !visible('*', each).some((part) => amountsIn(part.innerText).length),
    );

  const things = {
    wayToProducts: () => visible(TO_PRODUCTS)[0],
    price,
    buttonToBuy: () => visible(TO_BUY)[0],
    buttonToCheckout: () => visible(TO_CHECKOUT)[0],
    codeField: () =>
      /** @type {HTMLInputElement[]} */ (visible('input')).find((each) =>
        CODE.test(`${each.name} ${each.id} ${each.placeholder} ${each.labels?.[0]?.innerText}`),
      ),
  };

  /** All that a page says, also in its pictures. */
  const words = () =>
    [
      document.body.innerText,
      ...visible('img[alt]').map((img) => /** @type {HTMLImageElement} */ (img).alt),
      ...visible('svg').map((svg) => svg.querySelector('title')?.textContent ?? ''),
      ...visible('[aria-label]').map((each) => each.ariaLabel),
    ].join('\n');

  /** The largest amount after such a word. Others are a saving, or a print called “Total”. */
  function total() {
    const text = document.body.innerText;
    const named = [...text.matchAll(TOTAL)].flatMap(({ index }) =>
      amountsIn(text.slice(index)).slice(0, 1),
    );
    return named.sort((one, other) => Number(other) - Number(one))[0] ?? null;
  }

  /** In screens from the top of the page. @param {Element} thing */
  const endsAt = (thing) => (thing.getBoundingClientRect().bottom + scrollY) / innerHeight;

  /** All that stands around a link to a product and belongs to no other. @param {Element} link */
  function cardAround(link) {
    const isAlone = (/** @type {Element} */ around) =>
      new Set(visible('a[href*="/products/"]', around).map(handleOf)).size === 1;
    let card = link;
    while (card.parentElement && card.parentElement !== content() && isAlone(card.parentElement)) {
      card = card.parentElement;
    }
    return /** @type {HTMLElement} */ (card);
  }

  /** @param {Element} link */
  const handleOf = (link) => link.getAttribute('href')?.match(/\/products\/([^/?#]+)/)?.[1] ?? '';

  /** The first link to each of them. */
  function products() {
    /** @type {Map<string, HTMLElement>} */
    const found = new Map();
    for (const link of visible('a[href*="/products/"]', content())) {
      if (!found.has(handleOf(link))) found.set(handleOf(link), link);
    }
    return found;
  }

  function cards() {
    const all = [...products().values()].map(cardAround);
    // “from €24.95 EUR” has letters, too.
    const isName = (/** @type {string} */ line) =>
      /\p{L}/u.test(line.replace(MONEY, '').replace(/\b(from|eur)\b/gi, ''));
    return {
      shown: all.length,
      with_picture: all.filter((card) =>
        visible('img', card).some((img) => /** @type {HTMLImageElement} */ (img).naturalWidth),
      ).length,
      with_name: all.filter((card) => card.innerText.split('\n').some(isName)).length,
      with_price: all.filter((card) => amountsIn(card.innerText).length).length,
    };
  }

  /** Also those in a menu that is folded. Whoever wants one unfolds it. */
  const links = () => {
    const all = /** @type {HTMLAnchorElement[]} */ ([...document.querySelectorAll('a[href]')]);
    const found = all.map((link) => ({
      // What is folded has no `innerText`.
      says: (link.innerText || link.textContent).replace(/\s+/g, ' ').trim() || link.ariaLabel || '',
      path: link.origin === location.origin ? link.pathname : link.href,
    }));
    return [...new Map(found.map((link) => [JSON.stringify(link), link])).values()];
  };

  /** Draws a line around something, for a picture of it. @param {keyof typeof things} name */
  function mark(name) {
    const thing = things[name]();
    if (!thing) return;
    const { left, top, width, height } = thing.getBoundingClientRect();
    const line = document.createElement('div');
    line.style.cssText = `position: absolute; z-index: 2147483647; pointer-events: none;
      left: ${left + scrollX - 8}px; top: ${top + scrollY - 8}px;
      width: ${width + 16}px; height: ${height + 16}px;
      border: 3px solid #e4154b; border-radius: 8px; box-shadow: 0 0 0 2px #fff;`;
    document.body.append(line);
  }

  return {
    find: (/** @type {keyof typeof things} */ name) => things[name]() ?? null,
    endsAt,
    cards,
    handles: () => [...products().keys()],
    links,
    mark,
    words,
    asksForACode: () => Boolean(things.codeField()),
    amounts: () => [...new Set(amountsIn(document.body.innerText))],
    total,
  };
})();
