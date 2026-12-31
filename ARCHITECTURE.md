# Architecture

## What must never happen

1. What covers everybody is divided by what covers some. Shopify knows every order, and the pixel knows
   only visitors who agreed to be counted. All revenue divided by the counted visits would look like a
   number.
2. Anything is recorded about a visitor who did not agree.
3. A hit or an order is lost or counted twice, whatever is switched off in the middle.
4. A report lacks something and does not say so.
5. The desk gets to see what really happened. It is checked against that, and would prove nothing.
6. The audit claims what nobody has seen. Behind every finding stand a rule with its source, a place in
   the shop and what was measured there. What could not be looked at is listed too.
7. The walk through a shop orders something there, or is counted as a visit.

## How much

| What | How much |
|---|---|
| Hangwell | 1,600 counted visits, 5,300 hits and 53 orders a day |
| Its busiest minute | 39 hits, in the evening of a campaign |
| The collector | 500 hits a second, each in a request of its own, 99 of 100 within 15 ms |
| Eight weeks in the database | 310,000 hits, 160 MB. Visits built anew in 3 s, the page in 0.3 s |
| Ten times that | 3,100,000 hits, 1.8 GB. Visits built anew in half a minute, the page in 1.5 s |
| Memory | 500 MB for everything together, at the most |

Measured on 4 cores and 16 GB, with the database held to 512 MB as in `compose.yaml`. So one process
and one PostgreSQL are enough, and there is no queue between them.

## The parts

```mermaid
flowchart LR
  subgraph B [Browser of a customer]
    T[Theme] --> P[Pixel]
  end
  subgraph S [Shopify, or its stand-in]
    F[Shop and checkout]
    A[Admin API]
  end
  subgraph D [Desk]
    C["/collect"] --> DB[(PostgreSQL)]
    R[crolab refresh] --> DB
    DB --> V[Baseline: a page, and a file for the client]
  end
  F --> T
  P -- hits, by those who agree --> C
  A -- orders, all of them --> R
```

| Part | What it owns | What it may use |
|---|---|---|
| `theme/` | The shop, in Liquid | Nothing but Shopify |
| `pixel/` | What leaves the browser | Nothing but Shopify |
| `src/crolab/contracts.py` | The shape of a hit and of an order | Nothing |
| `src/crolab/core/` | The rules: steps, channels, rates, what moved, what is worth mending | `contracts` |
| `src/crolab/db/` | The tables, and how hits become visits | `contracts`, `core` |
| `src/crolab/shopify/` | Reading orders from the Admin API | `contracts` |
| `src/crolab/web/` | The collector and the pages | `config`, `contracts`, `core`, `db` |
| `src/crolab/cli.py`, `refresh.py`, `config.py` | Putting it together | Everything above |
| `lab/` | The stand-in for Shopify, its customers, and the truth | Everything. Nothing may use it |

Two of these rules fail the check when they are broken (`make lint`): the core has no files, network,
database or web in it, and the desk does not know `lab`.

A hit has one definition, in `contracts.py`. The type that the pixel is checked against is generated
from it, and the pipeline fails if the two differ.

## When something fails

| What | What happens then | Seen in |
|---|---|---|
| The browser closes or loses the network while it sends | A hit is written down when it happens, and crossed out when the desk has answered. What is left goes out with the next page. Up to 100 of them, for 7 days | `pixel.test.js`, `test_purchase.py` |
| The answer gets lost, so the same hits are sent twice | They are known by their id, and count once | `test_collect.py`, and 1 % of the invented hits |
| A customer opens the page of an old order, and Shopify tells of the purchase again | The order stays with the first visit that ended with it | `test_visits.py` |
| Two windows send the same hits at once | Rows are written in the order of their ids, so neither waits for the other for ever | `test_at_once.py` |
| The desk is down, or takes a request and never answers | Its hits stay written down, and no other hit waits for the answer. Whoever does not come back within 7 days is lost | `pixel.test.js` |
| Somebody sends nonsense to `/collect` | Every hit is checked by itself, and the good ones are saved. No more than 500 at once, or 512 KB | `test_collect.py` |
| Shopify is slow, down or has had enough | Five attempts, each after a longer pause, or after the one that Shopify asks for. Then the run stops. The visits are counted all the same | `test_admin.py`, `test_refresh.py` |
| Shopify retires the version of the API | It would go on with another one and say so only in a header. The desk reads the header and stops | `test_admin.py` |
| Shopify sends an order that the desk cannot use | The run stops, and names the order and the field. The orders before it are saved | `test_admin.py` |
| `crolab refresh` is killed, or stops | Each page of orders is saved together with how far it goes, and the next run goes on from there. Only one that came to its end notes that nothing is missing. Until then the page says that something may be | `test_refresh.py`, `test_report.py`, `make drill` |
| The first refresh comes so late that Shopify no longer shows the first orders, or the desk has slept for more than 60 days | The desk notes from when on it knows the orders, and the page says that some may be missing | `test_refresh.py`, `test_report.py` |
| The baseline is moved to an earlier Monday | The orders are read again from the new beginning, and until then the page says the same | `test_refresh.py`, `test_report.py` |
| Somebody reads the page during a refresh | They see visits and orders as both were when they asked. Nobody waits for anybody | `test_report.py` |
| The database is killed | PostgreSQL recovers by itself. What was answered as saved is on the disk | `make drill` |

## Who can do harm

| Who sends what | What could go wrong | What is done |
|---|---|---|
| Any browser in the world to `/collect` | Invented hits | No amount in a hit is ever money. Invented visits do count, as in all web analytics, because a pixel has no secret that a visitor could not read |
| | A script in a path or a referrer | Every value is escaped, and the pages allow no script at all |
| | Rewriting what is there | The desk signs in to the database as a user that reads and adds hits, and does nothing else. No hit and no order can be changed through it |
| People who work on the shop, to the pages | Anybody else reads them | They have no sign-in and listen on this machine only. See below |
| The pixel to the desk | An address with a key in it: to a checkout, an order, or an account whose password was forgotten | It sends the whole path only of pages that everybody can open, and of all others the first word |
| The desk to Shopify | The secret of its app leaks | It opens the orders of one shop for reading, and nothing else. It is not in the image, in git or in a log, and the shop can change it. Every run trades it for a token that ends after a day. The query asks for no name and no address |
| The desk to the client | The file holds too much | It holds sums, and no visitor and no order |

## Decisions

| Decision | Why | What it costs |
|---|---|---|
| All visits are built anew with every refresh | A late hit can join two visits. Anything smarter has to find out which ones | It grows with every hit that was ever sent. Beyond some ten million it has to go day by day |
| Step and channel are worked out when a hit arrives | The rules are in Python, tested without a database, and exist once | If a rule changes, old hits have to be worked out again by a migration |
| The pixel looks at the consent itself, and does not leave that to a setting in Shopify | It hears of the page on which somebody agrees, and with it of the way they came. And no setting can make it count somebody who did not agree | The rule is ours to get right. Until they agree, a page keeps in its memory what they did on it |
| The report has no script | It opens from a mail, prints, and needs no permission from a browser | Nothing can be filtered. The counts are in tables behind every figure |
| A difference counts only if chance makes one like it once in a thousand times | About 25 comparisons in every report | Small differences are not mentioned |
| The desk, the commands and the owner of the tables are three users of the database | Whoever gets in through the collector gets no further than adding hits | Three passwords, and migrations in a container of their own |
| The stand-in renders the theme itself, with a Liquid library for Python | `shopify theme dev` needs an account, and nobody could try this without one | It knows only what this theme uses, and stops at anything else |
| What really happened is counted by other code, from the customers and not from their hits | If both agree, one would have to make the mistake of the other | The rules for a visit are written twice |
| The shop of the invented customers is not mended by hand | Its mistakes are what the audit has to find | A visitor sees a shop that is worse than it could be |
| An audit is made of three things. A browser writes down what is there, rules say what of it is wrong, and a person writes why that matters and what to do | Each can be wrong by itself, so each is checked by itself: a rule without a browser, and the words against the rules. No text can hide that a rule holds | A new rule often needs a new fact, and that is two places to change |
| Facts, words and pictures of an audit lie in the repository | Nobody needs a browser to read it, and the next walk shows as a difference what has changed in the shop | A megabyte of pictures. They get old, so the pipeline walks again and compares |
| What a mistake costs is said as "at most", from the visits that met it, held against those that did not. Where everybody met it, a survey of other shops is borrowed, or nobody knows | Everything else would be a number that somebody made up | Not every finding has a number, and those without one cannot be ranked |
| The order is worth × confidence ÷ days of work | Whoever disagrees can say with which of the three | The days are the estimate of a person |

## Left out on purpose

- **A sign-in for the pages.** For a real shop only `/collect` may face the internet, and the pages
  belong behind a proxy that knows who is asking. It comes with part 5.
- **A limit on how much one sender may send.** The same proxy does that.
- **Deleting hits.** A real shop has to say how long it keeps them. Also part 5.
- **Several shops on one desk, and several currencies in one shop.** Nobody needs them yet.
- **Watching people.** Invented customers cannot be filmed or asked, so the audit has no recordings, no
  survey and no user tests, and says so. Clarity comes with part 5.

## How to add

- **An event of the pixel:** a name in `HitName`, its step in `core/funnel.py`, what to read from it in
  `pixel.js`, a migration for the constraint. A test or a type fails for each one that is missing.
- **A rule for a channel:** `core/channels.py` and a line in `test_channels.py`.
- **Another shop:** its name, the first Monday of its baseline, its address, an app that may read its
  orders, and a database, see `config.py`. The address of the desk stands at the top of `pixel.js`. The report
  speaks of euros and of prints, in `web/words.py` and in its template.
