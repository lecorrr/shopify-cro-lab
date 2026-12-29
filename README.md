# shopify-cro-lab

[![check](https://github.com/lecorrr/shopify-cro-lab/actions/workflows/check.yaml/badge.svg)](https://github.com/lecorrr/shopify-cro-lab/actions/workflows/check.yaml)

Hangwell is a client of an agency that improves online shops. Every week the agency finds out where
customers give up, tries a fix, keeps it if it earns more, and tells the client what the money went on.
This repository is that work, from the code in the shop to the papers that the client gets.

Hangwell is invented: a Dutch shop on Shopify that sells twelve art prints in six countries. So are its
customers, and that is on purpose. Only of invented customers does anybody know what they really did, so
every number in a report can be held against the truth.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/baseline-dark.png">
  <img src="docs/pictures/baseline-light.png" alt="The baseline: 21 of 1,000 visits end with an order. Conversion rate 2.11%, average order 68.66 euros, revenue 205,643 euros, 71.5% of the carts left behind. Where to look first: phones, putting a product into the cart, up to 32% more orders.">
</picture>

Version 0.1 is the first of [six parts](#what-comes-next): the shop, and a funnel that can be trusted.

## What the client learns

Before the first week the client signs a [measurement plan](docs/client/measurement-plan.md): which numbers,
where they come from, and thirteen things to try in the shop that prove the counting. Eight weeks later comes
the [baseline](docs/client/baseline.pdf), four pages long. It says:

- **Look at phones first.** Of those who look at a print on a phone, 12.0% put one into the cart, against
  18.9% on a computer. Mending that is worth up to 32% more orders, and the next place on the list 9%.
- **In the Netherlands one in five gives up when it comes to paying.** Elsewhere it is one in ten.
- **Conversion fell from 2.18% to 2.05%, and that is no sign of trouble.** A campaign brought many people
  who only look. What the same kinds of visitors did has not changed by more than chance.

This is what a customer on a phone sees first of a print. There is no size, no frame and no button to buy:

<img src="docs/pictures/phone.jpg" width="260" alt="A product page on a phone: the print, its name, its price and the first line of the text">

Whether that is the reason is for part 2 to show.

## See it work

It needs Docker 25 and Compose 2.24 or newer, `make`, 500 MB of free memory and 2 GB of disk. No account, no
key, and nothing leaves your machine.

```bash
make demo
```

builds everything, lets ten weeks of customers in, reads the orders and holds the count against what really
happened. That takes a minute and a half, and longer the first time, when it downloads Python and PostgreSQL.
It ends with:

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
14 of 14 equal what really happened.
```

Now the report is on http://localhost:8941 and the shop on http://localhost:8940.

![The first page of the shop: art prints in frames on a wall, whose colour can be changed](docs/pictures/shop.jpg)

Buy a print, with the [live hits](http://localhost:8941/live) open in a second window. Card number `1` pays
and `2` is declined. If you say no to the question about cookies, nothing shows up there, and that is right.

```bash
make drill
```

kills the database and the desk while the hits arrive, kills the refresh while the orders are read, and then
does everything again. It takes a minute and a half and has to end with the same 14 of 14.

```bash
make report
```

writes the report into one file, as the client gets it: without a script, so it opens from a mail and prints.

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
  about 25 pairs of numbers. With the usual one in twenty, one of them would be nothing, in every report.
- **A change is split into who visited and what they did,** so that a campaign does not look like a broken shop.
- **A report that lacks something says so.**

[What the numbers mean](docs/metrics.md) has the formulas. [ARCHITECTURE.md](ARCHITECTURE.md) has what must
never happen, what is done when something fails, and the decisions with their price.

## What was measured

| Result | Of how much, or against what |
|---|---|
| The count equals the truth in 14 of 14 numbers | 309,894 hits, 89,493 visits, 2,995 orders. The same after it was killed twice in the middle |
| The desk takes 500 hits a second, each in a request of its own, 99 of 100 within 15 ms | The busiest minute of this shop has 39 of them |
| The report opens in 0.3 s, and all visits are built anew in 3 s | With ten times the data it is 1.5 s, and half a minute |
| Everything together needs 500 MB of memory at the most | The database is held to 512 MB, everything else to 256 MB each |
| The tests notice 98% of 490 mistakes put into the rules on purpose | `make mutate` |

On 4 cores and 16 GB, in the containers of `make demo`.

## What is real, and what is played

| Real | Played |
|---|---|
| The theme. Shopify's own linter checks it, with all of its rules | The shop that shows it, a [stand-in](lab/shopify) that knows the Liquid this theme uses |
| The pixel, compiled against Shopify's own types | The checkout and the events that it listens to |
| The program that reads the orders, by the schema of the Admin API 2026-10 | The API that answers it, by the same schema |
| The desk, the database and the report | The customers and their money |

None of it has met a real Shopify store yet. [What this relies on about Shopify](docs/shopify-notes.md) says
what was read where, and what is taken for granted until part 5.

The shop has eight mistakes, as a shop has that nobody has looked at for a while. They are there on purpose,
and part 2 has to find them without being told. Whoever wants to know now:
[lab/shoppers/world.py](lab/shoppers/world.py).

## What comes next

| Version | What | The client gets |
|---|---|---|
| **0.1** | **The shop, and a funnel that can be trusted** | **Measurement plan, baseline** |
| 0.2 | The audit: what is wrong with the shop, how we know, and what to try first | Audit, list of ideas in the order of their worth |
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
tools on the pixel and the theme. The pipeline does the same, and then `make mutate`, `make audit`, `make demo`,
`make drill` and `make browser`, which buys a print in a real browser, on a phone and on a computer.

## Licence

[MIT](LICENSE). The fonts have [their own](theme/assets/OFL.txt).
