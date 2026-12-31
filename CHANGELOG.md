# Changelog

## 0.2.0 (2026-12-31)

The audit: what is wrong with the shop, how we know, and what to try first.

- **The walk.** A browser goes through a shop as its customers do, on a phone up to the payment and on a
  computer up to the cart. It writes down what is there, says no to cookies and orders nothing. `make walk`
  does it again.
- **The rules.** 19 things that a shop should do, each with whoever says so. They look at what the walk has
  written down, and answer with the numbers they have seen.
- **The audit.** Ten findings in the order of what a day of work brings and how sure that is: what is wrong,
  what it costs, what to change, and whether to mend it, to test it or to ask first. Beside what it costs stands
  how far chance may have moved that. A test comes with its length, and with the rise that it can show. As a
  page, as one file for the client, and in print.
- **What it costs** is counted from the visits that met a mistake and those that did not. For that the desk
  now knows with which product a visit began, and what the goods in its checkout cost. `make up` brings the
  tables up to date and keeps what is in them.
- **The truth.** `make truth` says how many of the shop's mistakes the audit has found, and what it brings to
  mend each of them: by the audit, and really.
- **The baseline** no longer calls what a gap could bring "at most". Where the others lose people for the same
  reason, it can be more.
- **`make drill`** also looks whether every hit is still there that the desk had called saved before it was
  killed.
- **Building the visits** takes the same time whatever PostgreSQL believes of its tables. If it had looked at
  them while many hits were being written, 20,000 of these took minutes instead of a tenth of a second.
- **uv 0.14** installs the project.

## 0.1.0 (2026-12-30)

The shop, and a funnel that can be trusted.

- **The shop.** A Shopify theme for twelve art prints, and a custom pixel that sends what visitors do, if
  they have agreed. Without a Shopify account a stand-in shows the theme, runs the checkout and answers
  the Admin API.
- **The desk.** It collects the hits, reads the orders, and puts hits together to visits by Shopify's rule.
- **The baseline.** Conversion, average order, revenue and carts left behind for eight weeks, where visits
  end, and where to look first. As a page, and as one file for the client.
- **The customers.** Ten weeks of them, invented, and what they really did, counted by other code. `make
  demo` holds the two against each other, and `make drill` does it again after killing the desk twice in the
  middle of its work.
- **The papers.** A measurement plan with a list to accept the counting by, and the baseline in print.
