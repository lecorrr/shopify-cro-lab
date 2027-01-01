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
Wilson's formula. The usual one says "exactly 0%" when none of 30 visits bought. For phones and
computers it shows as soon as the pointer is on a row. The conversion rate of the whole shop stands
alone, because it is sure to a tenth of a point.

The baseline compares about 25 pairs of rates. At 95% one of them would differ by chance alone. So it
speaks of a difference only if chance makes one like it **once in a thousand times**, to one side or
the other. Whether a group goes on less often than others is Fisher's exact test, which holds for four
visits as well as for forty thousand. Whether the shop has changed takes 3.29 standard errors.

The price: a real but small difference is not mentioned. In the baseline of Hangwell that
happens to Belgium. One in ten cannot pay there, and the 323 visits that got so far are too few to
show it.

## What a gap could bring

"+32% orders if as many did" for a step where phones fall behind computers is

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

## What a mistake costs

The audit asks what would happen if a mistake of the shop were gone. The visits can answer that where some
of them meet it and others do not. Both are compared at one step, the first that fewer visits reach because
of the mistake:

    orders of those who met it × (rate of the others ÷ their own rate − 1) ÷ all orders

That is the sum for the baseline, see above, and it is only made if the gap is more than chance. Chance may
still have made a part of it, so beside the number stands where the true one lies, 95 times out of 100. For
that, the rate of the others ÷ their own is once divided by w and once multiplied with it. This is Katz's
formula, where a₁ of n₁ visits went on, and a₂ of n₂:

    w = e^(1.96 × √(1/a₁ − 1/n₁ + 1/a₂ − 1/n₂))

| What is wrong | Who has met it | Who has not | Step |
|---|---|---|---|
| Pages come too late | Phones | Computers | Looked at a product |
| The button to buy stands too low, on a phone only | Phones | Computers | Had something in the cart |
| Some products open "Sold out" | Visits that began with one of these | Visits that began with another one in stock | Had something in the cart |
| What the delivery costs is a surprise | Goods below the amount from which it is free | Goods for more | Chose the delivery |
| The usual way to pay is missing | Countries where it is | Countries where it is not | Tried to pay |

Two of these compare with less than one would like. Nobody has measured how long a computer waits, only that a
phone waits too long. And what is in stock is known of the day of the walk, not of the weeks before it.

Where everybody meets the mistake, the shop's own numbers say nothing. One of these has been asked about in
other shops: 18% of those who left a cart, and had not only looked around, did so because the shop wanted an
account. 42% had only looked around.

    carts left behind × (1 − 42%) × 18% ÷ visits in the checkout

Those who are won get into the checkout, and from there on do as the others do. They cannot be more than are
lost between the cart and the checkout. The survey asked people and not carts, and it asked them in America, so
it is a guess with a source. For everything else the audit says that nobody knows.

A month is one of 30.4 days, as good as the eight weeks of the baseline, with all the orders that Shopify
knows. So it assumes that those who did not want to be counted do as the others. In euros it is what those pay
for an order today who meet the mistake: whoever pays for the delivery buys for less than the average.

Each number is for one mistake alone. Mended together they bring more than the sum, because whoever is won at
one step finds the next one mended too.

## How sure the audit is

| | When |
|---|---|
| 80% | The shop's own numbers show a gap that is more than chance |
| 50% | They do, but there would be a gap without the mistake as well, as between phones and computers. Or only a survey says it |

Nothing gets 100% before it was tested. These are the steps of
[RICE](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers/), and so is the order:

    more orders a month × how sure ÷ days of work

What the law asks for has no number, so it stands below these, and is to be done at once all the same. What
nobody can put a number to comes last.

"How sure" is about what else may be behind a gap, and not about chance. Chance is in the range beside the
number, and where two ranges overlap, the order of the two may be the other way round. A gap that is only just
more than chance is more often too large than too small, because where chance has made it smaller, nobody speaks
of it.

## How long a test takes

Half of the visits see the shop as it is, and half of them the new one. A visit takes part when it gets to the
step before the one that is to change. For each half it takes

    2.8² × (p₁ × (1 − p₁) + p₂ × (1 − p₂)) ÷ (p₂ − p₁)²

visits to tell a rate p₂ from p₁. In 2.8 are the two usual promises: a difference that is not there is found
once in twenty times (1.96), and one that is there is overlooked once in five times (0.84).

- p₁ is how many order today, and p₂ is that and half of what the change could bring. The test has whole weeks,
  at least two and at most eight. After two months too many visitors have lost the cookie that says which of the
  two shops is theirs.
- If eight weeks are not enough, or nobody knows what the change could bring, it runs for four. It counts who
  gets to the step itself, because more visits do that than order, and says which rise it finds in four of five
  cases. A smaller one it may find too, only less often.
- Some mistakes meet all visits and belong to no step, a missing imprint for one. Only the orders of all visits
  can show what these cost, and that takes the eight weeks.

## How far off the audit is

`make truth` holds it against what each mistake really costs the invented customers. That is worked out from
their chances, and with it from everything that they do after the mistake, a second visit included.

| | Audit | Truth |
|---|---|---|
| Nobody can check out without an account | +13.0% | +16.3% |
| On a phone the button comes after the text | +32.2% | +12.9% |
| What delivery costs is told after the address | +9.0% | +8.3% |
| There is only a credit card to pay with | +6.3% | +8.1% |
| A size is chosen already, though sold out | +4.9% | +6.4% |
| Nothing shows how large a size is on a wall | nobody knows | +4.1% |
| Every picture is sent 3,000 pixels wide | +8.9% | +3.4% |
| The cart asks for a discount code | nobody knows | +0.9% |

No estimate was changed after this was known. For a real shop two things can be learned from it:

- **Behind a gap between phones and computers is more than one reason.** Here there are three: the button, what
  every shop loses on phones, and the channels, because social networks bring more phones and people who want
  less. The audit gives all of it to the button. To compare only visits from the same channel would take out one
  of the other two. Only a test takes out both.
- **What serves as a measure has losses of its own.** In France and Austria, too, some miss their way to pay. And
  whoever comes back to a full cart opens no product, so nobody sees that they began with one that opens "Sold
  out". Both make an estimate too low.

## Who counts in an A/B test

Everything above counts visits. A test counts **visitors**, each of them once, and a visitor is one browser.
Whoever comes back sees the same version again, so their second visit is no second throw of the coin.

- They count from the visit on which they first saw a page where the versions differ, and with all that they did
  until the last day of the test. Many who come back go to the cart at once and never see that page again. What
  they buy belongs to the version they saw.
- Whoever saw both versions counts for neither. They have lost the cookie that keeps it for them, or look at
  drafts because they work on the shop. The report says how many they are.
- Where the versions are the same for everybody with a computer, only phones count. The device is that of the
  first visit that takes part.
- Somebody with a phone and a computer is two visitors, and may see both versions. No shop can know that. It
  makes a difference look smaller than it is.

What four weeks can show was worked out before the tests, and their plans say it. It comes from those who looked
at a print in the first and in the last four weeks of the baseline, with the formula for an undecided test further
down:

| What decides | What is seen in four tests of five |
|---|---:|
| Orders, on phones | a rise of 26 to 29% |
| Money, all devices | 24 to 26% |
| Carts, all devices | 10 to 11% |

The audit says 28% for the first of them. It counts visits, of which there are more, but fewer of them end with an
order.

All three run for four weeks. For the first that is what the rule above asks for. What the other two could bring
nobody knew, and then it is four weeks as well. So all of them are over before Black Friday.

## What a test says

For both versions it is the same three numbers. One of them decides, and the plan says which.

| | How |
|---|---|
| Had something in the cart | visitors with something in the cart ÷ visitors |
| Ordered | visitors with an order that was not cancelled ÷ visitors. Two orders of one visitor count once, and an order of €0 does not count |
| Spent | the money of all orders ÷ visitors, and not ÷ orders. Somebody who buys nothing has spent nothing |

What changed is the number of the new version ÷ that of the old one − 1. Where the true change lies, 95 times
out of 100, comes from dividing and multiplying with w, as for the mistakes above. Here x is what one visitor
has spent, and n is how many there are:

    w = e^(1.96 × √(v₁ + v₂))    with  v = Σx² ÷ (Σx)² − 1 ÷ n

Where x can only be 1 or 0, v is 1/a − 1/n, and this is Katz's formula again. Money needs the longer one, because
a few large orders move it far.

- **Won** if all of that range lies above zero, **lost** if all of it lies below, and **undecided** otherwise.
- An undecided test has not shown that both versions are the same. So the report says what it could have seen: a
  rise by w^(1 + 0.84 ÷ 1.96) − 1 is found in four tests of five.
- Only the number that decides can win. The other two stand beside it. Whoever picks the best of the three
  afterwards finds something in every ninth test of two equal shops, and not in every twentieth.

## When a test ends

On the day that was agreed. Somebody looks every Monday all the same, for two things that end it at once:
harm, and halves that are not even. Both hold for every test. The plan of the second names the first of them,
because there it was likely.

| | When | What then |
|---|---|---|
| **Harm** | Fewer visitors of the new version have something in the cart, or have ordered, than chance makes once in a thousand times. This is Fisher's exact test, as in the baseline | It is lost, whatever was to decide |
| **The halves are not even** | n₁ and n₂ differ by more than 3.29 × √(n₁ + n₂), which chance does once in a thousand times as well | It is void. Something has sorted the visitors, and may have sorted the buyers too |

For harm the bar is so high because there are several looks. With the usual one in twenty, every look would be
another chance to stop a good idea. This way the end stays what it is without them. In medicine the same bar is
known as that of [Haybittle and Peto](https://en.wikipedia.org/wiki/Haybittle%E2%80%93Peto_boundary). There it ends
a trial whichever side is better, and here only if the new version is worse. For the halves, others take
[the same one in a thousand](https://confidence.spotify.com/glossary/sample-ratio-mismatch).

What a test shows when harm has ended it is too large on average, and most of all after the first week. It was
stopped because the gap was wide, and chance had a part in that.

It can even hit a version that is good. Of 1,000 tests like the third one of Hangwell about one is lost, although
the picture helps, and the one that was played is such a one. Nobody can tell that from its numbers. But that a
picture should cost every fifth cart is odd, and [odd figures are usually
wrong](https://en.wikipedia.org/wiki/Twyman%27s_law). So somebody looks for a fault in the page first, and before
the idea is given up, the test runs once more. Then only the new numbers count, because the old ones are the
reason for asking again.

Its gap is wider than the rule needs. The report says 21% fewer carts where 4% more are true, and chance brings
that once in about 50,000 such weeks. So the dice were looked at as well. 1,000 other crowds were
sent into the same week, with the program that makes the customers. In standard errors, the gap between the
halves was off by nothing on average (−0.01 ± 0.03), with a spread of 1.00, and by more than 4 in none of them.

A good result ends nothing early. `make truth` shows why: it plays the first test a thousand times with two
versions that are the same. Judged once, after the last day, 55 of them find a difference, as they have to. Judged
every day until there is one, it is 254. By the rules above, with a look for harm on every Monday, it is 57.

## What a won test brings

    share of the old half who ordered × visitors of both halves ÷ share of Shopify's orders that the pixel saw
        × 30.4 ÷ days of the test × what has changed

So it assumes that those who did not want to be counted do as the others. In euros it is as many times the average
order of the old half. The share that the pixel saw is that of all devices, because nothing in the orders that the
desk reads says where they came from. Phones block it less often than computers, so for a test on phones the
result is a few percent too high.

On average that is too much. Luck helps to win, and is in the number of every winner. Where 25% is true, the tests
like the first one that are won say 32% on average. The fewer visitors a test had, the more it is.

## What a test does not say

- **Whether it lasts.** Whoever knows the shop may look twice at something new, and not a third time. Few of
  Hangwell's visitors come back within four weeks, so here it is a small part.
- **What comes after the last day.** Whoever saw a version on the last Sunday and buys on Monday is missing, in
  both halves alike. So the shares are a little too low, and the change between them is not.
- **What those do who did not agree to be counted.** They see both versions as well.
- **Why.** Only people can say that.

## Days, devices and other small print

- Days are days in UTC, as in Shopify's sessions. In summer an order at half past one at night in
  Amsterdam belongs to the day before.
- Weeks begin on a Monday, and a period has whole weeks only.
- A test begins and ends by the clock of the shop, and in summer that is two hours before midnight in UTC.
  Whoever comes in the two hours before its first day sees a version, and counts from their next visit on.
  Whoever comes back in the last two sees the shop without the test, and still counts for their version.
- The device comes from the browser. Most iPads say that they are a Mac, and count as computers.
- A hit that is more than 5 minutes in the future is refused, and so is one older than 7 days. A
  clock that is wrong by less stays unnoticed.
- Hits can be up to 7 days late, so a report from the day after its last week may still gain a few
  visits.
- An order that somebody deletes in Shopify stays in the sums. Shopify no longer tells of it. One that
  is cancelled is taken out, unless it is older than 60 days by then.
- The same hit sent twice counts once, by its id.
