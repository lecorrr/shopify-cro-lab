# What the numbers mean

For whoever has to explain one of them. The words for the client are in the
[measurement plan](client/measurement-plan.md), the code in `src/crolab/core`.

## Two sources

| | Comes from | Covers |
|---|---|---|
| Orders, revenue, average order | Shopify, through the Admin API | Everybody |
| Visits, steps, every rate | Hits of the pixel | Visitors who agreed to be counted and block nothing |

What covers everybody is never divided by what covers some. How many of Shopify's orders the pixel has
seen is a figure of its own, for all weeks and for each of them.

The amount in a hit is stored but never added up, because anybody can send one. The money of a visit
is looked up in Shopify by the token of its checkout. So the revenue per visit of a channel is right:
what its counted visits have paid, divided by these visits.

## Visits

A visit is a row of hits of one browser. It ends when 30 minutes pass without a hit, and at midnight
UTC. This is Shopify's rule for a session.

- It has the channel and the device of its first hit. Whoever goes on after a longer break comes from
  a page of the shop itself, so the second visit is Direct. If they load a page again that still has
  the tags of a campaign in its address, it is a visit from that campaign.
- Its country is that of the delivery address, so it is unknown before the step "Gave an address".
- A hit that arrives late can join two visits. So they are all built anew with every refresh.

## Steps

| | Step | Reached with |
|---|---|---|
| 1 | Came to the shop | any hit |
| 2 | Looked at a product | `product_viewed` |
| 3 | Had something in the cart | `product_added_to_cart`, or `cart_viewed` with something in it |
| 4 | Were in the checkout | `checkout_started`, `checkout_contact_info_submitted` |
| 5 | Gave an address | `checkout_address_info_submitted` |
| 6 | Chose the delivery | `checkout_shipping_info_submitted` |
| 7 | Tried to pay | `payment_info_submitted` |
| 8 | Ordered | `checkout_completed` |

A visit counts for every step up to the furthest it reached. Whoever comes back to a full cart has
"looked at a product", although no product was opened this time. Counted by single events instead, a
step could have more visits than the one before it, and express checkouts such as Shop Pay would leave
holes.

An order counts for the first visit that ended with it. Whoever opens the page of the order again a
week later has not bought again.

## Rates

| Rate | How |
|---|---|
| Went on | visits that reached a step ÷ visits that reached the step before |
| Conversion | visits with an order ÷ all visits. Two orders in one visit count once |
| Carts left behind | 1 − visits with an order ÷ visits with something in the cart |
| Average order | subtotal ÷ orders. After discounts, with VAT, without delivery |

Money leaves out test orders and cancelled ones. A visit that ended with a cancelled order still
counts as one with an order, because somebody did buy. Refunds are not taken off: they come weeks
later, and an old report would change.

Rates are made from sums. They are never averaged: the mean of eight weekly rates is not the rate of
eight weeks.

## How sure a rate is

By week, by channel and by country the page draws where the true rate lies, 95 times out of 100, by
Wilson's formula. The usual one says "exactly 0 %" when none of 30 visits bought. For phones and
computers it shows as soon as the pointer is on a row. The conversion rate of the whole shop stands
alone, because it is sure to a tenth of a point.

A report compares about 25 pairs of rates. At 95 % one of them would differ by chance alone. So it
speaks of a difference only if chance makes one like it **once in a thousand times**, to one side or
the other. Whether a group goes on less often than others is Fisher's exact test, which holds for four
visits as well as for forty thousand. Whether the shop has changed takes 3.29 standard errors.

The price: a real but small difference is not mentioned. In the baseline of Hangwell that
happens to Belgium. One in ten cannot pay there, and the 323 visits that got so far are too few to
show it.

## What a gap could bring

"+32 % orders if as many did" for a step where phones fall behind computers is

    share of the orders that come from phones × (rate of computers ÷ rate of phones − 1)

As long as none of them has ordered, the others have to say how many of those who got to the step
would.

This is made for ranking, and is no forecast. It is too high where a part of the gap would stay whatever
the shop does: people on a phone may be less ready to buy. It is too low where the others lose people for
the same reason, only fewer of them: a missing way to pay costs orders in the Netherlands, and some in every
other country.

## Other visits, or other behaviour

A campaign that brings many people who only look pulls down the conversion of the whole shop, while
nobody buys less than before. So the change from the first half of the weeks to the second one is
split over all pairs of channel and device. Only the share of the visits that a pair had in both
halves can have changed what it does:

    from what they did  Σ smaller share × (rate after − rate before)
    from who visited    Σ share gained × rate after − share lost × rate before

The two add up to the whole change. The first one has a standard error, and the page says whether it
is more than chance. A campaign that begins on the last day of the first half counts as other visits,
and not as people who suddenly do something else.

## Channels

The names of Google Analytics 4, and its rules in the same order. Tags win over the referrer. A paid
medium (`cpc`, `ppc`, `paid…`) needs a source that is a search engine or a social network. A visit with
tags that fit no rule is "Other".

Next to the client's own GA4 the rows will be alike and not equal:

- The lists of search engines and social networks are short, those of Google have hundreds of names.
- GA4 has channels of their own for videos, display ads, shopping sites and affiliates. YouTube counts
  as social here, and the rest as "Referral" or "Other".
- GA4 needs a consent of its own, and does not count the same visitors.

## Days, devices and other small print

- Days are days in UTC, as in Shopify's sessions. In summer an order at half past one at night in
  Amsterdam belongs to the day before.
- Weeks begin on a Monday, and a period has whole weeks only.
- The device comes from the browser. Most iPads say that they are a Mac, and count as computers.
- A hit that is more than 5 minutes in the future is refused, and so is one older than 7 days. A
  clock that is wrong by less stays unnoticed.
- Hits can be up to 7 days late, so a report from the day after its last week may still gain a few
  visits.
- An order that somebody deletes in Shopify stays in the sums. Shopify no longer tells of it. One that
  is cancelled is taken out, unless it is older than 60 days by then.
- The same hit sent twice counts once, by its id.
