# Changelog

## 0.3.0 (2027-01-02)

The A/B tests: what a new version of the shop really changes, and when nobody can say.

- **Three tests**, one after the other, each planned for four weeks: the button to buy right below the price, a
  print that opens with its largest size, and a picture that shows how large a print is. The first was won. The
  others were stopped because they did harm, and one of these two was a false alarm, which only `make truth` can
  know.
- **The plan** of each test is a file with a date before its first day. It says why, what is new, who sees it,
  which number decides and what follows from each result. The desk does not start if a plan contradicts itself.
  A test can run again with the same draft.
- **The two versions.** A new one is a setting of the theme. Shopify's Rollouts decides who sees which, and the
  stand-in plays it. The theme tells the pixel what it shows, and the desk counts every visitor once, with all
  that they did from then on.
- **The rules.** A test is judged once, after its last day. Harm ends it earlier, and halves that are not even make
  it void. An undecided one says which rise it would have seen. What was done about an odd result is written in
  the plan too.
- **The report** of the tests is a page, a file for the client, and in print: both versions, what came out and how
  sure that is, and for a winner how many more orders a month.
- **The truth.** `make truth` says what each new version really does to those who saw it, how a thousand tests like
  it would end, and how many of a thousand find a difference between two shops that are the same.
- **The customers** come for 23 weeks now, and the shop opens ten weeks earlier. The numbers of the baseline are
  the same but for a few visits, and its dates are others.
- **Pictures** that end in the middle stop the desk, as those do that are missing.
- **Libraries.** Five updates. With one of them the order of Shopify's schema had to be settled by ourselves.

Before the update: the customers of 0.2.0 came on other days, so `make destroy` has to throw them away. Then
`make demo`. There is nothing but invented data in it.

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
