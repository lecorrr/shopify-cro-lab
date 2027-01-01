# What this relies on about Shopify

Shopify brings out a new version of its interfaces every three months, and a stand-in is worth as much
as what it was copied from. So here is what the code takes for granted, and where that is from.

## Read in what Shopify publishes

| What | Where |
|---|---|
| A session ends after 30 minutes without activity and at midnight UTC. The conversion rate is the share of sessions with a completed checkout | [Help, behaviour reports](https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/default-reports/behaviour-reports) |
| An app that belongs to a shop gets a token for its ID and its secret, and the token is good for 24 hours. The tokens without an end, which a shop could once make in its admin, are no longer given out | [Client credentials grant](https://shopify.dev/docs/apps/build/authentication-authorization/client-credentials-grant), [Access tokens](https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens) |
| A shop needs no partner account to have such an app. Somebody with the role "App developer" makes it | [Dev Dashboard](https://shopify.dev/docs/apps/build/dev-dashboard) |
| Orders are protected customer data, also without a name in them. Besides `read_orders` the app has to ask for that once, and a custom app gets it right away | [Protected customer data](https://shopify.dev/docs/apps/launch/protected-customer-data) |
| The query for the orders, its fields and its types | The schema of the Admin API 2026-10, from the package `@shopify/dev-mcp`. `make schema` downloads it again and cuts out what is used |
| `checkoutToken` is there to tie an order to the events of a pixel | The same schema |
| `subtotalPriceSet` is after discounts and before returns, with tax if the prices have it | The same schema |
| An app is shown the orders that were made in the last 60 days, unless it is allowed `read_all_orders`. The eight weeks of the baseline are 56 days | [Access scopes](https://shopify.dev/docs/api/usage/access-scopes) |
| A query may cost 1,000 points. An object in it costs one as a rule, and a long list less than its objects: Shopify's own example with 50 orders costs 9. What a shop gets back every second depends on its plan | [Rate limits](https://shopify.dev/docs/apps/build/apis/graphql-admin/rate-limits). The desk takes the numbers from the answer |
| The search for orders takes a moment as a text in quotes | [Search syntax](https://shopify.dev/docs/api/usage/search-syntax), [orders](https://shopify.dev/docs/api/admin-graphql/latest/queries/orders) |
| Most internal errors come with the status 200 and the code `INTERNAL_SERVER_ERROR` | [Admin API, errors](https://shopify.dev/docs/api/admin-graphql) |
| Shopify answers for a retired version of the API with the oldest one it still has, and names it in `X-Shopify-API-Version` | [API versioning](https://shopify.dev/docs/api/usage/versioning) |
| A custom pixel runs in a frame with `sandbox="allow-scripts allow-forms"`, so it has no origin | [About web pixels](https://shopify.dev/docs/apps/build/marketing/pixels) |
| The consent in `init` is that of the moment when the page was loaded. An answer that is given later is told by `visitorConsentCollected`, once, and a pixel may act on both itself | [init](https://shopify.dev/docs/api/web-pixels-api/standard-api/init), [Pixel privacy](https://shopify.dev/docs/api/web-pixels-api/pixel-privacy), [Customer Privacy API](https://shopify.dev/docs/api/customer-privacy) |
| `clientId` is the number of a browser. The cookie `_shopify_y`, where it used to be, is gone since 2026 | [Changelog](https://shopify.dev/changelog/posts/shopifyy-and-shopifys-cookies-will-no-longer-be-set) |
| The events of a pixel and everything in them | The types in `@shopify/web-pixels-extension`. The pixel and the events of the stand-in are both compiled against them |
| The pixel of an app is shown no name and no address without a permission for it. A custom pixel is not concerned, and this one reads nothing of an address but the country | [Changelog](https://shopify.dev/changelog/posts/protected-customer-data-scopes-required) |
| `checkout_started` comes every time somebody enters the checkout. A visit counts it once | [checkout_started](https://shopify.dev/docs/api/web-pixels-api/standard-events/checkout_started) |
| `checkout_completed` comes once for a checkout, and never if the page that says thank you does not open | [checkout_completed](https://shopify.dev/docs/api/web-pixels-api/standard-events/checkout_completed) |
| A shop can ask for an account before the checkout. Then the cart has no buttons for Apple Pay and the like | [Help, checkout options](https://help.shopify.com/en/manual/checkout-settings/checkout-form-options) |
| What the theme may use | `@shopify/theme-check-node`, Shopify's own linter, with all of its rules |
| `/products/{handle}.js` tells a script what a product costs, in cents, and which of its variants can be bought. `/collections/all` lists every product | [Ajax Product API](https://shopify.dev/docs/api/ajax/reference/product), [routes](https://shopify.dev/docs/api/liquid/objects/routes) |
| `/cart.js` tells a script what the goods in the cart cost after every discount, in cents | [Ajax Cart API](https://shopify.dev/docs/api/ajax/reference/cart), [cart](https://shopify.dev/docs/api/liquid/objects/cart) |
| `selected_or_first_available_variant` is the variant that the address names, or else the first that can be bought | [product](https://shopify.dev/docs/api/liquid/objects/product) |
| Shopify makes a picture in every width that a theme asks for | [Use responsive images](https://shopify.dev/docs/storefronts/themes/best-practices/performance/use-responsive-images) |
| iDEAL and Bancontact belong to Shopify Payments and need prices in euros. For iDEAL, Shopify first wants to know who runs the company | [Help, ways to pay in the Netherlands](https://help.shopify.com/en/manual/payments/shopify-payments/supported-countries/netherlands/payment-methods), [international](https://help.shopify.com/en/manual/international/payments) |
| Rollouts can show half of the visitors another version of the theme, from one moment to another by the clock of the shop. For a test a shop needs the plan Grow or a larger one | [Help, creating a rollout](https://help.shopify.com/en/manual/markets/rollouts/create-a-rollout), [requirements](https://help.shopify.com/en/manual/markets/rollouts/requirements-and-considerations) |
| Chance puts a visitor into one of the two groups, and a necessary cookie keeps them there. Whoever clears it, or comes with another browser, can get into the other one. Nobody is asked for it, and only those who agreed are counted | [Help, analytics of a rollout](https://help.shopify.com/en/manual/markets/rollouts/analytics) |
| The old version is the theme that is published, and not a copy of it. Whoever edits it during a test changes what the new one is held against | [Help, managing rollouts](https://help.shopify.com/en/manual/markets/rollouts/managing-rollouts) |
| Of a test of a theme Shopify shows how many leave at once and how many put something into the cart. It cannot be told apart by device, and nothing is said of chance. So the desk counts for itself | [Help, analytics of a rollout](https://help.shopify.com/en/manual/markets/rollouts/analytics) |
| A theme can tell a pixel something of its own: `Shopify.analytics.publish('crolab:trial_seen', …)`, and the pixel finds it in `customData`. So can every visitor, from the console of their browser | [Emitting data](https://shopify.dev/docs/api/web-pixels-api/emitting-data) |
| The object `theme`, which knows the number of a theme, is not to be relied on. So the name of the test and of the version are settings of the theme | [theme](https://shopify.dev/docs/api/liquid/objects/theme), [input settings](https://shopify.dev/docs/storefronts/themes/architecture/settings/input-settings) |

## Told by developers, and not documented

| What | What the desk does |
|---|---|
| `checkout_completed` can [come a second time](https://community.shopify.com/t/meta-pixel-fires-purchase-twice-when-customer-returns-from-a-payment-redirect-paytrail-shop-pay-mobilepay-1-34-events-per-order/662047), with another id, when a customer comes back from the bank or opens the page of the order again. Shopify says that it does not | An order counts for the first visit that ended with it, and for no other |
| Whoever agrees to be counted [is missing on the page where they did](https://community.shopify.dev/t/shopify-pixels-shopify-consent-banner-and-google-consent-mode-v2/2123). Shopify promises only to the pixels of apps to tell them later what came before the consent | The pixel does not leave it to Shopify who is counted. It listens from the start, keeps what it hears in the memory of the page, and sends it when the visitor agrees |
| [Shop Pay, PayPal and Google Pay](https://community.shopify.dev/t/no-checkout-webhooks-or-pixel-events-for-express-checkout-shop-pay-paypal-google-pay-what-is-the-recommended-way-to-track-them/40223) can leave out the events between the cart and the order | A visit counts for every step up to the furthest it reached |
| An order that was made or changed is found by the search [some minutes later](https://community.shopify.dev/t/consistency-delay-for-graphql-orders-queries/38219), and Shopify promises no limit | Every run reads the last hour again, and says of no moment in it that all orders are there |
| With [`?preview_theme_id=`](https://community.shopify.dev/t/automatically-generate-theme-preview-links/24376) in its address a page shows a draft of the theme | The plan of a test has the number of its draft, so that everybody can look at both versions. Nothing that is counted hangs on it |
| Nothing in a page says [which group of a rollout](https://community.shopify.dev/t/a-rollouts-request/39627) somebody is in | Each version of the theme says it itself |

## Taken for granted, and still to be seen on a real store

Part 5 runs on a development store and settles these.

| What | If it is wrong |
|---|---|
| With the permission "Not required" a pixel runs before the question about cookies is answered. [Some have seen theirs wait](https://community.shopify.com/t/incorrect-customer-privacy-api-web-pixel-connection/338069) | The page on which somebody agrees could be missing, and with it the way they came to the shop |
| A visitor has the same `clientId` before and after they agree | That page would count as a visit of its own |
| `payment_info_submitted` comes when somebody presses the button to pay, also where the bank takes over | The last two steps would say something else |
| The events of the checkout come one after the other, also where all of it is on one page | The steps between its beginning and the payment would say something else |
| Every event of a checkout has its token. The types allow `null`, and nothing says when | The desk would refuse the hit, and the steps after the cart would lack visits |
| Orders older than 60 days are left out without an error | The refresh would stop, with the message of the error |
| An order that is cancelled when it is older than that still counts, because the desk is not told | The desk would hear of it, and count right |
| No pixel runs on the page for signing in, and `checkout_started` comes after it | Customers who leave there would show one step later |
| Each page of the checkout is loaded anew, its fields have the usual values of `autocomplete`, and its buttons say "Continue" | The [walk](../walk) of an audit would stop, and say what it did not find |
| The number of a card is typed on the page itself, or into a frame whose title speaks of a card number | It would stop there, too |
| What everything costs stands after "Total" or "Order summary". On a phone the summary is folded, and may stay so | The audit would say that no page has a total |
| Ways to pay stand on the page as text or as the names of pictures | One that the walk does not know it would leave out, so a person has to look at the picture of that page |
| A question about cookies has the words "cookies" or "consent" in it, and one of the usual answers | The walk would take it for a window that opens over the page. It would press no button in it, so nobody has agreed to anything |
| `Shopify.analytics.publish` is there when a script in the page of a product runs, and a pixel that loads later still gets what was told before | Visitors would be missing from a test, in both halves alike |

## What the stand-in does not do

- It takes no payment. Card number 1 pays, 2 is declined and 3 breaks, as with Shopify's test gateway.
- It sends no e-mail. The code for signing in stands on the page.
- It has no discount codes. The cart asks for one, and whatever is typed there is ignored.
- It throws away what is typed into the newsletter form.
- It answers one query of the Admin API, the one for orders. It does not hide orders older than 60 days,
  its tokens end when it is started again and not after a day. It takes a point for every object, where
  Shopify may take less, and gives back as many a second as a shop on the largest plan gets.
- It has the checkout on three pages. Shopify also has it on one, and the walk of an audit does not know
  that one yet.
- It tells the pixel about a payment on the page that follows, and not at the moment of the click.
- It has no admin and no theme editor. The theme is read from its files.
- It plays Rollouts by the plans in [trials](../trials): while one of them runs, a coin decides which version
  somebody gets. The name of the cookie that keeps it is invented. A draft that somebody looks at with
  `?preview_theme_id=` is there for one page, and Shopify keeps it for the next ones. A version that was won
  stays a draft, because the audit is about the shop as it was before.
- It tells the pixel the first size of a print in `product_viewed`, also where the page opens with another one.

The invented customers do not click through the pages, because 23 weeks of that would take days. They
send what the pixel would have sent. A test buys a print in the shop, lets the real pixel listen, and
checks that an invented visit leaves the same hits.
