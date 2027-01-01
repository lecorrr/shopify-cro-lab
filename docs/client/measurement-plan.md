# Measurement plan for Hangwell

22 June 2026, version 1

> Hangwell is invented, and so is the agency that writes to it here. The plan is the one that the
> code in this repository carries out.

## What you will know on 25 August

1. How many of your visitors buy, how much they spend, and what that comes to in a week.
2. Where the others give up: before they have seen a print, in front of it, in the cart, or in the
   checkout.
3. Which of these places is worth mending first, and about what that could bring.

Until then nothing in the shop is changed. Every later change is held against this report, so if the
report is wrong, everything after it is wrong as well. That is why most of this plan is about how
the counting is checked.

## The numbers

| | What it says |
|---|---|
| **Conversion rate** | Of all visits, how many end with an order |
| **Average order** | What a customer pays for prints, after discounts, with VAT and without delivery |
| **Revenue** | All of these orders together |
| **Carts left behind** | Of all visits with something in the cart, how many end without an order |

A visit ends after 30 minutes without a click, and at midnight UTC. Shopify counts the same way in
your own reports, so the two can be compared.

Between the first page and the order there are six more steps: a product was looked at, something is
in the cart, the checkout is open, the address is given, the delivery is chosen, the payment is
tried. For each we report how many of those who reached the step before went on.

## Where they come from

**Money and orders come from Shopify.** They are complete.

**What visitors do comes from a small script in the shop**, a custom pixel. It sees those who agree
to be counted and whose browser does not block it. We expect that to be about six of ten customers.

What covers everybody is never divided by what covers some. Your revenue divided by the visits that
the script saw looks like a number, but it is none. Where we report revenue per visit, it is the
money of the counted visits only.

Those who say no may not behave like those who say yes, and nobody can find out. For a comparison of
before and after that does no harm, as long as the question about cookies stays the same. So please
tell us before you change the banner.

## What is not recorded

The script does not read names, e-mail addresses or street addresses, and it does not send the
address of a page that only one customer may open. Whoever says no leaves nothing at all, and whoever
takes their yes back is not counted from then on.

Of those who say yes it sends a random number for the browser, the kind of device, the time, the
pages, the prints and the prices, the site they came from and the tags of its link, the country once
they have given an address for the delivery, and the number of their checkout. That number is how we
find the order that belongs to a visit. In your Shopify it leads to a customer, so all of this is
personal data, and your privacy notice has to name it. We read no names from Shopify either.

If we try out a new version of a page later on, the script also sends which of the two somebody has seen.

## How your links have to be marked

Without these tags a click in a newsletter looks like somebody who typed your address.

| A link in | utm_source | utm_medium | utm_campaign |
|---|---|---|---|
| an advertisement on Instagram or Facebook | `instagram`, `facebook` | `paid_social` | its name, as in `summer-walls` |
| an advertisement on Google | `google` | `cpc` | its name |
| the newsletter | `newsletter` | `email` | its subject, as in `new-print` |
| your own posts and your profile | none needed | | |

## How the counting is accepted

We go through this list on a phone and on a computer, with the live view of the desk open beside the
shop. Every line has to hold on both. For this the desk counts from Monday 22 June. Then you sign,
and on 29 June it begins anew. Whatever we try out in the shop after that, we do without agreeing
to be counted.

| | Do this | This has to show |
|---|---|---|
| 1 | Open the shop, leave the question about cookies unanswered, look at a print | Nothing |
| 2 | Say no, and put a print into the cart | Nothing |
| 3 | In a new private window open the shop with `?utm_source=instagram&utm_medium=paid_social`, and say yes | `page_viewed`, with the right device and the channel "Paid social" |
| 4 | Open a collection, then a print | `collection_viewed`, `product_viewed` |
| 5 | Put it into the cart | `product_added_to_cart`, `cart_viewed` |
| 6 | Go to the checkout and sign in | `checkout_started` |
| 7 | Give an address | `checkout_contact_info_submitted`, `checkout_address_info_submitted` |
| 8 | Choose the delivery | `checkout_shipping_info_submitted` |
| 9 | Pay with a card that is declined | `payment_info_submitted`, and no `checkout_completed` |
| 10 | Pay with a card that works | `checkout_completed`, once, with the checkout of line 6 |
| 11 | Load the last page again | No second `checkout_completed` |
| 12 | Switch the desk off, look at a print, switch it on, and look at another one | Both, the first one late |
| 13 | On the next morning compare the orders since Monday with Shopify | The same number and the same sum, without our test orders |

## When

| Until | What | Who |
|---|---|---|
| Wed 24 June | One of us has the role "App developer" in your Shopify | Hangwell |
| Fri 26 June | An app of your own reads the orders, without names and addresses, and may do nothing else. The script is in the shop, and the list above has been gone through | Agency |
| Sat 27 June | The list is signed | Hangwell |
| Mon 29 June to Sun 23 August | Eight whole weeks are counted | |
| Every Monday | Orders in Shopify against orders on the desk, and how many of them the script saw, week by week | Agency |
| Tue 25 August | The report, and a call about it | Both |

**Why eight weeks.** We expect to see about 1,500 visits a day, and an order from two in a hundred.
After eight weeks that tells the conversion rate to a tenth of a point. If customers on a phone fall
behind by five points somewhere in the checkout, it shows. After two weeks it would have to be ten.

**Why not longer.** What we try out afterwards takes a quarter of a year, and has to be over before
Black Friday, on 27 November. A week like that says nothing about an ordinary one.

## What we need from you in these weeks

- No change to the theme, the prices, the delivery costs, the ways to pay or the question about
  cookies. If one cannot wait, tell us on the day, and it goes into the report.
- The dates of your campaigns, before they start.

## What can go wrong

| | How we notice | What we do |
|---|---|---|
| The script stops, after an update of the theme or a changed setting | On Monday it has seen far fewer of the orders than before | Repair it on the same day, and count as many whole weeks longer |
| A campaign brings people who only look, and the conversion rate falls | The channels have other shares than before | The report says how much comes from who visited, and how much from what they did |
| The question about cookies changes | The share of the orders that the script saw jumps | The eight weeks begin again |
| Shopify retires the interface that we read | The desk refuses the answer and says which version it got | Move to the new one. Orders of the last 60 days can still be read, so nothing is lost |
