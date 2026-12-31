# shopify-cro-lab

[![check](https://github.com/lecorrr/shopify-cro-lab/actions/workflows/check.yaml/badge.svg)](https://github.com/lecorrr/shopify-cro-lab/actions/workflows/check.yaml)

Hangwell sells twelve art prints in six countries, in a shop on Shopify, and is a client of an agency that
improves online shops. This repository is the work of that agency, from the code in the shop to the papers
that the client gets: where customers give up, what is wrong there, and what to do about it first.

The shop is invented, and so are the agency and the customers. That is on purpose. Only of invented customers
does anybody know what they really did, so every number in a report can be held against the truth.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/audit-dark.png">
  <img src="docs/pictures/audit-light.png" alt="The audit: ten things to mend, and which of them first. For each it says what to do and how many days of work that takes, and for six of them how many more orders a month it could bring and how sure that is. First: nobody can buy without an account, 210 orders a month, 50% sure, a quarter of a day.">
</picture>

Version 0.2 is the second of [six parts](#what-comes-next): a funnel that can be trusted, and an audit of the
shop.

## What the client learns

Before the first week the client signs a [measurement plan](docs/client/measurement-plan.md): which numbers,
where they come from, and thirteen things to try in the shop that prove the counting.

Eight weeks later comes the [baseline](docs/client/baseline.pdf), four pages long. It says where customers
give up:

- **Look at phones first.** Of those who look at a print on a phone, 12.0% put one into the cart, against
  18.9% on a computer. If as many did, there would be 32% more orders. At the next place on the list it is 9%.
- **In the Netherlands one in five gives up when it comes to paying.** Elsewhere it is one in ten.
- **Conversion fell from 2.18% to 2.05%, and that is no sign of trouble.** A campaign brought many people
  who only look. What the same kinds of visitors did has not changed by more than chance.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/baseline-dark.png">
  <img src="docs/pictures/baseline-light.png" alt="The baseline: 21 of 1,000 visits end with an order. Conversion rate 2.11%, average order 68.66 euros, revenue 205,643 euros, 71.5% of the carts left behind. Where to look first: phones, putting a product into the cart, 32% more orders if as many did as on a computer.">
</picture>

Then comes the [audit](docs/client/audit.pdf). Its first page says what to do first, and thirteen more say what
is wrong with the shop, what that may cost, and what to do about it:

- **Let people buy without an account, today.** It is one setting. Everybody meets it, so the shop's own
  numbers cannot tell what it costs. If it is the same here as in other shops, it is 210 orders a month.
- **Test where the button stands on a phone.** It comes after all of the text, on the third screen, and on a
  computer right below the price. But customers on a phone fall behind in most shops. How much of it is the
  button, only a test can tell. It takes four weeks.
- **Mend most of the others without a test.** With the visits that Hangwell has, a test of the whole shop needs
  eight weeks to find 13% more orders, and it overlooks many a smaller rise. So there is one test at a time.

This is what a customer on a phone sees first of a print. There is no size, no frame and no button to buy:

<img src="docs/pictures/phone.jpg" width="260" alt="A product page on a phone: the print, its name, its price and the first line of the text">

## How good the audit is

The shop makes eight mistakes, as a shop does that nobody has looked at for a while. Each of them costs orders
of invented customers, and how many stands in [lab/shoppers](lab/shoppers/mistakes.py). The audit cannot look
there. A rule of the linter keeps the desk, and the browser that walks through the shop, away from it.

Afterwards the two are held against each other:

```
What it brings to mend one of them alone           more orders           place
                                                 audit   truth   audit   truth
nobody can check out without an account           +13%    +16%       1       1
on a phone the button comes after the text        +32%    +13%       2       4
a size is chosen already, though sold out          +5%     +6%       3       2
there is only a credit card to pay with            +6%     +8%       4       3
every picture is sent 3,000 pixels wide            +9%     +3%       5       6
what delivery costs is told after the address      +9%     +8%       6       5
the cart asks for a discount code                    ?     +1%       ?       7
nothing shows how large a size is on a wall          ?     +4%       ?       8

The audit has found 8 of 8 mistakes.
```

The place says what to mend first: by the orders that a day of work brings, and in the audit also by how sure
that is. A question mark is what the audit says itself: nobody can know that before it was tried. Two of its
findings are not in this table, the window for the newsletter and the missing imprint. They cost the invented
customers nothing.

- **Four of the six estimates are off by a quarter at the most.**
- **The two that compare phones with computers are two and a half times too high.** The audit warns of that. It
  is only half sure of either, because a part of the gap would be there without the mistake as well.
- **Eight of eight says less than it seems to.** Whoever wrote the rules knew the mistakes. The numbers are the
  harder test. Five come from the visits alone, and the one for the account from a survey of other shops. None
  was changed after the truth was known.

## See it work

It needs Docker 25 and Compose 2.24 or newer, `make`, 500 MB of free memory and 2 GB of disk. No account, no
key, and nothing leaves your machine.

```bash
make demo
```

builds everything, lets ten weeks of customers in, reads the orders and holds the count against what really
happened. That takes a little over a minute, and longer the first time, when it downloads Python and PostgreSQL.
It ends with the table above, and before it with this one:

```
                                                    the desk     the truth
orders                                                 2,995         2,995
  that the pixel saw                                   1,852         1,852
paid for prints                                   205,643.25    205,643.25
...
visits that the pixel saw                             89,493        89,493
  that looked at a print                              47,545        47,545
  that had one in the cart                             6,625         6,625
...
15 of 15 equal what really happened.
```

Now the baseline is on http://localhost:8941, the audit on http://localhost:8941/audit and the shop on
http://localhost:8940.

![The first page of the shop: art prints in frames on a wall, whose colour can be changed](docs/pictures/shop.jpg)

Buy a print, with the [live hits](http://localhost:8941/live) open in a second window. Card number `1` pays
and `2` is declined. If you say no to the question about cookies, nothing shows up there, and that is right.

```bash
make drill
```

kills the database and the desk while the hits arrive, and looks whether everything is still there that the
desk had called saved. Then it kills the refresh while the orders are read, and does all of it again. It takes
a little over a minute and has to end with the same two tables.

```bash
make report
```

writes the baseline and the audit into one file each, as the client gets them: without a script, so they open
from a mail and print.

`make down` stops everything and keeps the data, `make up` starts it again, and `make destroy` deletes it. If
something of yours uses the ports 8940 and 8941 or the addresses 10.193.58.0/28, write others into `.env`, as
[.env.example](.env.example) shows.

## How it counts

The [theme](theme) is the shop, written in Liquid. In it runs a [custom pixel](pixel/pixel.js), which tells the
[desk](src/crolab) what visitors do, if they have agreed. The desk also reads the orders from Shopify's Admin
API, puts hits together to visits by Shopify's rule, and writes the report.

- **Money comes from Shopify, rates come from the pixel, and the orders of everybody are never divided by the
  visits of some.** Shopify knows every order. The pixel knows six of ten.
- **A difference is mentioned only if chance makes one like it once in a thousand times.** A report compares
  about 25 pairs of numbers. With the usual one in twenty, one of them would be mere chance, in every report.
- **A change is split into who visited and what they did,** so that a campaign does not look like a broken shop.
- **A report that lacks something says so.**

## How the audit is made

1. **A browser [walks](walk) through the shop** as a customer does, on a phone as far as the page where somebody
   would pay, and on a computer as far as the cart. It writes down [what is there](audit/facts.json), says no to
   cookies and buys nothing.
2. **[19 rules](src/crolab/core/rules.py) say what of it is wrong.** Behind each stands who says so: Google,
   Shopify, Baymard, the law.
3. **A person writes [why that matters and what to do](audit/findings.toml).** The desk does not start if that
   text leaves out a rule that is broken, or speaks of one that holds.
4. **The visits say what it costs.** Some have met a mistake and others have not, such as those who began with a
   print that opens "Sold out". Where everybody meets it, a survey of other shops is borrowed, or the audit says
   that nobody knows.

[What the numbers mean](docs/metrics.md) has the formulas. [ARCHITECTURE.md](ARCHITECTURE.md) has what must
never happen, what is done when something fails, and the decisions with their price.

## What was measured

| Result | Of how much, or against what |
|---|---|
| The count equals the truth in 15 of 15 numbers | 309,894 hits, 89,493 visits, 2,995 orders. The same after it was killed twice in the middle |
| The audit finds 8 of 8 mistakes. Four estimates of six are off by a quarter at the most, two are 2.5 times too high | Against what each mistake costs the invented customers |
| The desk takes 500 hits a second, each in a request of its own, 99 of 100 within 15 ms | The busiest minute of this shop has 39 of them |
| Both pages open in 0.3 s at the most, and all visits are built anew in 3 s | With ten times the data it is 1.5 s, and half a minute |
| A walk through the shop takes three quarters of a minute | Twelve prints, two devices, and the payment in six countries |
| Everything together needs 500 MB of memory at the most | The database is held to 512 MB, everything else to 256 MB each |
| The tests notice 99% of 1,378 mistakes put into the rules on purpose | `make mutate` |

On 4 cores and 16 GB, in the containers of `make demo`.

## What is real, and what is played

| Real | Played |
|---|---|
| The theme. Shopify's own linter checks it, with all of its rules | The shop that shows it, a [stand-in](lab/shopify) that knows the Liquid this theme uses |
| The pixel, compiled against Shopify's own types | The checkout and the events that it listens to |
| The program that reads the orders, by the schema of the Admin API 2026-10 | The API that answers it, by the same schema |
| The browser that walks through the shop, and the rules with their sources | The phone and its slow connection. No Safari, no screen reader and no person was asked |
| The desk, the database and the reports | The customers and their money |

None of it has met a real Shopify store yet. [What this relies on about Shopify](docs/shopify-notes.md) says
what was read where, and what is taken for granted until part 5.

## What comes next

| Version | What | The client gets |
|---|---|---|
| 0.1 | The shop, and a funnel that can be trusted | Measurement plan, baseline |
| **0.2** | **The audit: what is wrong with the shop, how we know, and what to try first** | **Audit, with a list of ideas in the order of their worth** |
| 0.3 | A/B tests: how many visitors one needs, when to stop, and when a result is none | A report for each: one won, one lost, one undecided |
| 0.4 | The project around it: scope, estimates, sprints, budget, risks, change requests | A status report every Friday |
| 0.5 | A real development store on Shopify, with Google Analytics 4 and Microsoft Clarity beside the desk | How far the three disagree, and why |
| 0.6 | An older shop moves from Magento to Shopify | Proof that no product, customer, order or address got lost |

## To change it

It needs [uv](https://docs.astral.sh/uv/), Node 22 and Docker.

```bash
make install
```

```bash
make check
```

looks at format, lint, import rules, types, tests against a real PostgreSQL, coverage, and runs Shopify's own
tools on the pixel and the theme. The pipeline does the same, and then `make mutate`, `make audit`, which looks
for known holes in the dependencies, `make demo`, `make drill` and `make browser`. The last one buys a print in a
real browser, on a phone and on a computer, and walks through the shop once more, to see whether the audit still
holds. If the shop has changed, `make walk` writes down what is there now.

## Licence

[MIT](LICENSE). The fonts have [their own](theme/assets/OFL.txt).
