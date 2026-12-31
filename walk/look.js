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
  // They do something here. Any other link leads away.
  const BUTTONS = `button, [role="button"], input:is([type="button"], [type="submit"]),
    a:is(:not([href]), [href^="#"], [href^="javascript:"])`;
  // “Allow selection” is neither.
  const AGREE = /\b(accept|agree|allow|yes|ok|okay|got it)\b(?!.*\bselect)/i;
  const REFUSE =
    /\b(decline|reject|refuse|deny|disagree|no|not|without|only|necessary|essential|required|opt out)\b/i;
  const CODE = /discount|coupon|promo|voucher/i;
  // On a phone the summary may be folded. Then its heading says what all of it costs.
  const TOTAL = /\b(total|order summary)\b/gi;
  // Smaller than this part of the screen is a button in a corner, and not a window.
  const IS_A_WINDOW = 0.1;
  // Some lists grow for as long as somebody scrolls.
  const MOST_SCREENS = 40;

  /** @param {number} ms */
  const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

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

  /** How much of the screen it takes, before anybody scrolls. @param {Element} element */
  function onScreen(element) {
    const { left, right, top, bottom } = element.getBoundingClientRect();
    const width = Math.min(right, innerWidth) - Math.max(left, 0);
    const height = Math.min(bottom, innerHeight) - Math.max(top, 0);
    return Math.max(width, 0) * Math.max(height, 0);
  }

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

  /** @param {HTMLElement} button */
  const saidBy = (button) =>
    (button.innerText || /** @type {HTMLInputElement} */ (button).value || '').trim();

  /** @param {HTMLElement} button */
  function describe(button) {
    const { color, backgroundColor, border, font } = getComputedStyle(button);
    return { says: saidBy(button), look: [color, backgroundColor, border, font].join(', ') };
  }

  /** Over the page, wherever somebody scrolls. @param {Element} element */
  function floats(element) {
    /** @type {Element | null} */
    let each = element;
    while (each) {
      if (each.matches(':modal, :popover-open')) return true;
      if (/fixed|sticky/.test(getComputedStyle(each).position)) return true;
      each = each.parentElement;
    }
    return false;
  }

  /**
   * With those in the shadow of an element, where some ask about cookies.
   * @param {Document | ShadowRoot} tree
   * @returns {(Document | ShadowRoot)[]}
   */
  const treesIn = (tree) => [
    tree,
    ...[...tree.querySelectorAll('*')].flatMap(({ shadowRoot }) =>
      shadowRoot ? treesIn(shadowRoot) : [],
    ),
  ];

  /** The two buttons under a question about cookies, or the first one if there is no other. */
  function answers() {
    // In the footer there may be an “OK” for a newsletter, and a page about cookies beside it.
    const isAsking = (/** @type {HTMLElement} */ button) =>
      AGREE.test(saidBy(button)) &&
      !REFUSE.test(saidBy(button)) &&
      (floats(button) || !button.closest('header, main, footer'));
    const buttons = treesIn(document).flatMap((tree) => visible(BUTTONS, tree));
    for (const agree of buttons.filter(isAsking)) {
      for (
        let around = agree.parentElement;
        around && around !== document.body && !around.querySelector('main, footer');
        around = around.parentElement
      ) {
        if (!/cookie|consent/i.test(`${around.innerText} ${around.ariaLabel}`)) continue;
        const refuse = visible(BUTTONS, around).find((each) => REFUSE.test(saidBy(each)));
        return { agree, refuse, around };
      }
    }
    return null;
  }

  function cookieQuestion() {
    const found = answers();
    if (!found) return null;
    return {
      agree: describe(found.agree),
      refuse: found.refuse ? describe(found.refuse) : null,
    };
  }

  /** Whoever says no to cookies is not counted, and sees the page behind the question. */
  const sayNo = () => answers()?.refuse?.click();

  /** The dark sheet behind a window has nothing to say. @param {HTMLElement} element */
  const saysSomething = (element) =>
    /\S/.test(element.innerText) || Boolean(element.querySelector('img, video, iframe, input'));

  const windows = () =>
    /** @type {HTMLElement[]} */ ([...document.querySelectorAll('body *')]).filter(
      (each) =>
        (getComputedStyle(each).position === 'fixed' || each.matches(':modal, :popover-open')) &&
        isVisible(each) &&
        onScreen(each) / (innerWidth * innerHeight) >= IS_A_WINDOW &&
        saysSomething(each),
    );

  /** By itself, within so many seconds. @param {number} seconds */
  async function whatOpens(seconds) {
    const before = new Set(windows());
    let opened = null;
    // The question about cookies may come after the window, and is none: a shop has to ask it.
    while (performance.now() < seconds * 1000 && !(opened && answers())) {
      const question = answers()?.around;
      const isQuestion = (/** @type {Element} */ each) =>
        question?.contains(each) || (question && each.contains(question));
      const found = windows().find((each) => !before.has(each) && !isQuestion(each));
      const after = performance.now() / 1000;
      // Some come in from the side.
      await pause(found && !opened ? 500 : 100);
      if (found && !opened) {
        opened = { after, covers: onScreen(found) / (innerWidth * innerHeight) };
      }
    }
    return opened;
  }

  // Both are told while the page loads, so somebody has to listen from the beginning.
  /** @type {any} */
  let largest;
  const burst = { sum: 0, began: 0, last: 0, most: 0 };
  new PerformanceObserver((list) => {
    largest = list.getEntries().at(-1);
  }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver((list) => {
    for (const { startTime, value, hadRecentInput } of /** @type {any[]} */ (list.getEntries())) {
      if (hadRecentInput) continue;
      // As web.dev counts it: what moves within five seconds and without a second of rest.
      const goesOn = startTime - burst.last < 1000 && startTime - burst.began < 5000;
      if (!goesOn) Object.assign(burst, { sum: 0, began: startTime });
      burst.sum += value;
      burst.last = startTime;
      burst.most = Math.max(burst.most, burst.sum);
    }
  }).observe({ type: 'layout-shift', buffered: true });

  /** When the largest thing on the first screen was there. A picture is not until all of it is. */
  function arrival() {
    const isWaiting = [...document.images].some(
      (img) => !img.complete && onScreen(img) > (largest?.size ?? 0),
    );
    return {
      largest_after: isWaiting || !largest ? null : largest.startTime / 1000,
      shift: burst.most,
    };
  }

  /** Some pictures wait until somebody comes near. */
  async function loadAll() {
    const end = () => Math.min(document.body.scrollHeight, MOST_SCREENS * innerHeight);
    for (let y = 0; y < end(); y += innerHeight / 2) {
      scrollTo(0, y);
      await pause(50);
    }
    const shown = /** @type {HTMLImageElement[]} */ (visible('img'));
    await Promise.all(shown.map((img) => img.decode().catch(() => {})));
    scrollTo(0, 0);
  }

  /** Of all of a picture, also of what its place cuts off. @param {HTMLImageElement} img */
  function shownWidth(img) {
    const { width, height } = img.getBoundingClientRect();
    const byHeight = (height * img.naturalWidth) / img.naturalHeight;
    const { objectFit } = getComputedStyle(img);
    if (objectFit === 'cover') return Math.max(width, byHeight);
    return /contain|scale-down/.test(objectFit) ? Math.min(width, byHeight) : width;
  }

  /**
   * How many pixels wide a picture was sent, and how many of them the screen has for it. A drawing
   * has no pixels. Its address does not always say so, so those that are known are given.
   * @param {string[]} drawings
   */
  async function widths(drawings) {
    const isDrawing = (/** @type {string} */ address) =>
      drawings.includes(address) || /^data:image\/svg/.test(address);
    const shown = /** @type {HTMLImageElement[]} */ (visible('img')).filter(
      (img) => img.naturalWidth && !isDrawing(img.currentSrc),
    );
    return Promise.all(
      shown.map(async (img) => {
        // Of one that is offered in several widths, the page itself is told another width.
        const file = new Image();
        file.src = img.currentSrc;
        await file.decode();
        const width = Math.round(shownWidth(img) * devicePixelRatio);
        return { sent_width: file.naturalWidth, shown_width: width };
      }),
    );
  }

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
    cookieQuestion,
    sayNo,
    whatOpens,
    arrival,
    loadAll,
    widths,
    mark,
    words,
    asksForACode: () => Boolean(things.codeField()),
    amounts: () => [...new Set(amountsIn(document.body.innerText))],
    total,
  };
})();
