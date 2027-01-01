# shopify-cro-lab

[![check](https://github.com/lecorrr/shopify-cro-lab/actions/workflows/check.yaml/badge.svg)](https://github.com/lecorrr/shopify-cro-lab/actions/workflows/check.yaml)

Hangwell sells twelve art prints in six countries and is the client of an agency that improves shops on
Shopify. This repository is the work of that agency, from the code in the shop to the papers that the client
gets: where customers give up, what is wrong there, what to do about it first, and whether it has helped.

Three changes were tested. On phones the button to buy moved up to the price, and 35% more visitors ordered.
The client's own idea, to open every print with its largest size, was stopped after three weeks, because 14%
fewer visitors put something into the cart. A picture that shows how large a print is was stopped after one
week, and that was a false alarm.

Anybody can know that, because Hangwell, its customers and the agency are invented, and a stand-in plays
Shopify. In a real shop nobody ever learns whether a test was right. Here it can be looked up, so the method
is put to the test as well.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/tests-dark.png">
  <img src="docs/pictures/tests-light.png" alt="Three A/B tests, one won and two lost. The button to buy right below the price: 35% more orders on phones, likely between 13% and 62%. Every print opens with its largest size: 14% fewer carts. A picture that shows how large a print is: 21% fewer carts.">
</picture>

Three of [six parts](#what-comes-next) are done: a funnel that can be trusted, an audit of the shop, and three
A/B tests.

## What the client learns

Before the first week the client signs a [measurement plan](docs/client/measurement-plan.md): which numbers,
where they come from, and thirteen things to try in the shop that prove the counting.

Eight weeks later comes the [baseline](docs/client/baseline.pdf), four pages long. It says where customers
give up:

- **Look at phones first.** Of those who look at a print on a phone, 12.0% put one into the cart, against
  18.9% on a computer. If as many did, there would be 32% more orders. The next gap on the list would bring 9%.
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

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/audit-dark.png">
  <img src="docs/pictures/audit-light.png" alt="The audit: ten things to mend, and which of them first. For each it says what to do and how many days of work that takes, and for six of them how many more orders a month it could bring and how sure that is. First: nobody can buy without an account, 210 orders a month, 50% sure, a quarter of a day.">
</picture>

In the autumn three new versions of the shop are tested, one after the other. Half of the visitors see the new
version, and the others see the shop as it is. Each test has a [plan](trials) that was written before it began,
and the [report](docs/client/tests.pdf) says what came out:

- **Won: on a phone the button to buy stands right below the price.** Of the visitors who saw it there 3.92%
  ordered, and of the others 2.89%. That is 35% more, and likely between 13% and 62%. Every phone has it now.
- **Lost: every print opens with its largest size.** That was a wish of the client. After three weeks 14% fewer
  visitors had something in the cart, and by its plan that ends the test, even if those who do buy pay more.
  Whether the shop took in more or less by then nobody can say: between 16% less and 21% more.
- **Lost: a picture shows how large a print is.** After one week 21% fewer visitors had something in the cart.
  Nobody found a fault in the page, or any other reason. So the same test runs once more in January.

What the audit wants to have mended without a test waits for January as well. That is a project of its own, and
part 4.

On the left the shop as it was, and on the right the version that won. Before, one had to go down two screens to
find a size, a frame and the button:

<img src="trials/button-below-price/control.jpg" width="260" alt="A print on a phone as it was: below the price comes the text, and no size or button is in sight"> <img src="trials/button-below-price/treatment.jpg" width="260" alt="The new version: sizes, frames and the button to buy stand right below the price, and the text comes after them">

## How much of it is true

The shop makes eight mistakes, as a shop does that nobody has looked at for a while. How many orders each of them
costs is written in [lab/shoppers](lab/shoppers/mistakes.py), and so is what each new version
[does to the customers](lab/shoppers/storefront.py). Neither the audit nor the tests can look there: a rule of
the linter keeps the desk, and the browser that walks through the shop, away from it.

Then the two are compared. First the audit:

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
findings are not in this table, the window for the newsletter and the missing imprint. No invented customer
leaves because of them.

- **Four of the six estimates are off by a quarter at the most.**
- **The two that compare phones with computers are two and a half times as high as the truth.** The audit warns
  of that. It is only half sure of either, because a part of the gap would be there without the mistake as well.
- **Eight of eight says less than it seems to.** Whoever wrote the rules knew the mistakes. The numbers are the
  harder test. Five come from the visits alone, and the one for the account from a survey of other shops. None
  was changed after the truth was known.

And then the tests:

```
What a new version changes                               carts          orders         revenue
                                                  test   truth    test   truth    test   truth
The button to buy right below the price         +26.8%  +25.0%  +35.4%  +25.0%  +37.6%  +25.0%
Every print opens with its largest size         -14.5%  -15.0%  -13.0%  -13.9%   +0.9%   +0.6%
A picture that shows how large a print is       -21.3%   +4.2%  -16.7%   +4.2%   -8.3%   +4.2%
```

- **The last result is wrong.** The picture helps a little, and in its only week chance ran the other way, as it
  does once in about 50,000 such weeks. That is hard to believe, so we looked for a fault in the dice,
  and found none: with 1,000 other crowds neither version is favoured. In a real shop nobody would ever know. All
  one can do is look for a fault in the page, and test once more before the idea is given up.
- **The first is right, and too high,** as it often is with what wins, because luck helps to win. It says 35% more
  orders on phones, and 25% is so. That is 13% of all orders, as in the first table, where the audit had hoped
  for 32%. Of 1,000 tests like it 666 are won, and 332 say nothing although the button helps.
- **Nobody chose these results.** What each version does to the customers was written down before the first test
  was played, and each was played once. By what they really do one would have expected one that is won, one that
  is lost and one that is undecided.

## See it work

It needs Docker 25 and Compose 2.24 or newer, `make`, 650 MB of free memory and 3 GB of disk. No account, no
key, and nothing leaves your machine.

```bash
make demo
```

builds everything, lets 23 weeks of customers in, reads the orders and holds the count against what really
happened. That takes about three minutes, and longer the first time, when it downloads Python and PostgreSQL.
It ends with the tables above, and before them with this one:

```
                                                    the desk     the truth
orders                                                 2,995         2,995
  that the pixel saw                                   1,852         1,852
paid for prints                                   205,643.25    205,643.25
...
visits that the pixel saw                             89,498        89,498
  that looked at a print                              47,546        47,546
  that had one in the cart                             6,626         6,626
...
visitors who saw a version of an A/B test             39,634        39,634
...
17 of 17 equal what really happened.
```

| What | Where |
|---|---|
| The shop, as it was in August | http://localhost:8940 |
| A print in the version that won. Make the window as narrow as a phone | http://localhost:8940/products/eclipse?preview_theme_id=150000000101 |
| The baseline | http://localhost:8941 |
| The audit | http://localhost:8941/audit |
| The A/B tests | http://localhost:8941/tests |
| What the pixel tells at this moment | http://localhost:8941/live |

![The first page of the shop: art prints in frames on a wall, whose colour can be changed](docs/pictures/shop.jpg)

Buy a print, with the live hits open in a second window. Card number `1` pays and `2` is declined. If you say
no to the question about cookies, nothing shows up there, and that is right.

```bash
make drill
```

kills the database and the desk while the hits arrive, and checks that everything is still there that the
desk had called saved. Then it kills the refresh while the orders are read, and does all of it again. It takes
three minutes and has to end with the same tables.

```bash
make report
```

writes the baseline, the audit and the tests into one file each, as the client gets them: without a script, so
they open from a mail and print.

`make down` stops everything and keeps the data, `make up` starts it again, and `make destroy` deletes it. If
something of yours uses the ports 8940 and 8941 or the addresses 10.193.58.0/28, write others into `.env`, as
[.env.example](.env.example) shows.

## How it counts

The [theme](theme) is the shop, written in Liquid. In it runs a [custom pixel](pixel/pixel.js), which tells the
[desk](src/crolab) what visitors do, if they have agreed. The desk also reads the orders from Shopify's Admin
API, groups the hits into visits by Shopify's rule, and writes the report.

- **Money comes from Shopify, rates come from the pixel, and the orders of everybody are never divided by the
  visits of some.** Shopify knows every order. The pixel knows six of ten.
- **The baseline and the audit mention a difference only if chance makes one like it once in a thousand times.**
  The baseline compares about 25 pairs of numbers, and with the usual one in twenty about one of them would be
  mere chance. An A/B test asks one question, so there one in twenty is enough.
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

## How a test is made

1. **The [plan](trials/button-below-price/plan.toml) comes first.** It says why, what is new, which one number
   decides, how many weeks it takes, how large a change has to be to be seen by then, and what follows from each
   result. What happened afterwards is written below it, so nobody can take the one for the other.
2. **Shopify's [Rollouts](docs/shopify-notes.md) decides who sees which version,** and keeps it for them. Its own
   report does not say how many ordered, nor what chance has to do with it. So the theme tells the pixel which
   version it shows, and the desk counts for itself: every visitor once, with all that they did from then on.
3. **The desk keeps the result to itself until the last day.** With two versions that are the same, whoever looks
   every day and stops as soon as they differ finds a difference in 254 of 1,000 tests. Whoever looks once, after
   the last day, finds one in 55 of 1,000.
4. **Harm ends it earlier.** Every Monday the desk says whether the new version has so many fewer carts or orders
   that chance makes such a gap less than once in a thousand times. It also says when one version was seen by more
   visitors than chance allows. Then something has sorted them, and the test counts for nothing.

[What the numbers mean](docs/metrics.md) has the formulas. [ARCHITECTURE.md](ARCHITECTURE.md) has what must
never happen, what is done when something fails, and the decisions with their price.

## What was measured

| Result | Of how much, or against what |
|---|---|
| The count equals the truth in 17 of 17 numbers | 806,863 hits, with 89,498 visits in the baseline and 39,634 visitors in the tests. The same after it was killed twice in the middle |
| The audit finds 8 of 8 mistakes. Four estimates of six are off by a quarter at the most, two are 2.5 times the truth | Against what each mistake costs the invented customers |
| Two tests of three say what is so, and one was a false alarm | Against what each version does to them, and 1,000 more tests like each |
| The desk takes 500 hits a second, each in a request of its own, 99 of 100 within 15 ms | The busiest minute of this shop has 42 of them |
| Every page opens in 0.6 s at the most, and all visits are built anew in 10 s | With ten times the data it is 5 s, and a minute and a half |
| A walk through the shop takes three quarters of a minute | Twelve prints, two devices, and the payment in six countries |
| Everything together needs 610 MB of memory at the most | The database is held to 512 MB, everything else to 256 MB each |
| The tests notice 99% of 1,576 mistakes put into the rules on purpose | `make mutate` |

On 4 cores and 16 GB, in the containers of `make demo`.

## What is real, and what is played

| Real | Played |
|---|---|
| The theme and its new versions. Shopify's own linter checks them, with all of its rules | The shop that shows it, a [stand-in](lab/shopify) that knows the Liquid this theme uses |
| The pixel, compiled against Shopify's own types | The checkout and the events that it listens to |
| The program that reads the orders, by the schema of the Admin API 2026-10 | The API that answers it, by the same schema |
| The browser that walks through the shop, and the rules with their sources | The phone and its slow connection. No Safari, no screen reader and no person was asked |
| The plans of the tests, and the rules by which they are judged | Rollouts, which splits the visitors, and the calendar. 15 June to 24 November 2026 pass in three minutes, and the dates in the plans are of that calendar. The history of this repository shows that the plans came before the results |
| The desk, the database and the reports | The customers and their money |

None of it has met a real Shopify store yet. [What this relies on about Shopify](docs/shopify-notes.md) says
what was read where, and what is taken for granted until part 5.

## What comes next

| Version | What | The client gets |
|---|---|---|
| 0.1 | The shop, and a funnel that can be trusted | Measurement plan, baseline |
| 0.2 | The audit: what is wrong with the shop, how we know, and what to try first | Audit, with a list of ideas in the order of their worth |
| **0.3** | **A/B tests: how many visitors one needs, when to stop, and when nobody can say** | **Report of three tests: one won, two stopped because of harm** |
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
real browser, on a phone and on a computer, puts every new version through the cart, and walks through the shop
once more, to see whether the audit still holds. If the shop has changed, `make walk` writes down what is there
now.

## Licence

[MIT](LICENSE). The fonts have [their own](theme/assets/OFL.txt).
