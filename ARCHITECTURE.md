# Architecture

## What must never happen

1. What covers everybody is divided by what covers some. Shopify knows every order, and the pixel knows
   only visitors who agreed to be counted. All revenue divided by the counted visits would look like a
   number.
2. Anything is recorded about a visitor who did not agree.
3. A hit or an order is lost or counted twice, whatever is switched off in the middle.
4. A report lacks something and does not say so.
5. The desk or the audit gets to see what really happened. Both are checked against that, and would prove
   nothing.
6. The audit claims what nobody has seen. Behind every finding stand a rule with its source, a place in
   the shop and what was measured there. What could not be looked at is listed too.
7. The walk through a shop orders something there, or lets itself be counted as a visit.
8. An A/B test is won because somebody looked until it was, or because they chose afterwards what was to
   decide. What is counted, how long and what follows from it has been written down before.

## How much

| What | How much |
|---|---|
| Hangwell | 1,500 counted visits, 5,400 hits and 55 orders a day |
| Its busiest minute | 42 hits |
| The collector | 500 hits a second, each in a request of its own, 99 of 100 within 15 ms |
| All of it in the database | 23 weeks of orders and 21 of hits: 807,000 hits, 490 MB. Visits built anew in 10 s, every page in 0.6 s at the most |
| Ten times that | 8,070,000 hits, 5 GB. Visits built anew in a minute and a half, the page of the tests in 5 s, the others in 1.5 s |
| An audit | One walk of three quarters of a minute, 19 rules, 18 pictures of 0.7 MB together |
| An A/B test | Four weeks. On phones that is 13,500 visitors, and four such tests of five see a rise of 29% in the orders |
| Memory | 610 MB for everything together, at the most |

Measured on 4 cores and 16 GB, with the database held to 512 MB as in `compose.yaml`. So one process
and one PostgreSQL are enough, and there is no queue between them.

## The parts

```mermaid
flowchart LR
  subgraph B [Browser of a customer]
    T[Theme, as it is or as it might be] --> P[Pixel]
  end
  subgraph S [Shopify, or its stand-in]
    F[Shop and checkout]
    A[Admin API]
  end
  subgraph D [Desk]
    C["/collect"] --> DB[(PostgreSQL)]
    R[crolab refresh] --> DB
    DB --> V[Baseline, audit and A/B tests: a page each, and a file for the client]
  end
  subgraph W [Whoever looks for what to change]
    K[Walk, in a browser] --> X[Facts and pictures]
    M[Findings, written by a person]
    N[Plans of the tests, written before they begin]
  end
  F --> T
  F --> K
  P -- hits, by those who agree --> C
  A -- orders, all of them --> R
  X --> V
  M --> V
  N -- which half sees what --> F
  N -- what decides, and when --> V
```

| Part | What it owns | What it may use |
|---|---|---|
| `theme/` | The shop, in Liquid. Every new version is a setting in it, and off | Nothing but Shopify |
| `pixel/` | What leaves the browser | Nothing but Shopify |
| `src/crolab/contracts.py` | The shape of a hit and of an order | Nothing |
| `src/crolab/facts.py`, `findings.py`, `plans.py` | The shape of what a walk finds, of what a person writes about it, and of the plan of an A/B test | `contracts`, and what `core` knows of periods and of how long a test may take |
| `src/crolab/core/` | The rules. For the numbers: steps, channels, rates, what moved, what is worth mending. For the audit: what a shop should do, what a mistake costs, how long a test takes. For the tests: what has changed and how sure that is, whether one does harm, when it is won | `contracts`, `facts`, `findings`, `plans` |
| `src/crolab/folders.py`, `audit_folder.py`, `trials_folder.py` | Reading an audit and the plans of the tests, and refusing what contradicts itself | `core` and above |
| `src/crolab/db/` | The tables, and how hits become visits | `contracts`, `core` |
| `src/crolab/shopify/` | Reading orders from the Admin API | `contracts` |
| `src/crolab/web/` | The collector and the pages | `config`, `contracts`, `findings`, `plans`, `core`, `db`, and the readers of the folders |
| `src/crolab/cli.py`, `refresh.py`, `config.py` | Putting it together | Everything above |
| `walk/` | Going through a shop in a browser, and writing down what is there | `contracts`, `core`, `facts`, `audit_folder` |
| `audit/` | The audit of Hangwell: facts, pictures, findings | |
| `trials/` | The A/B tests of Hangwell: for each one its plan, a picture of both versions, and what was done afterwards | |
| `lab/` | The stand-in for Shopify, its customers, and the truth | Everything. Nothing may use it |

Two of these rules fail the check when they are broken (`make lint`): the core has no files, network,
database or web in it, and neither the desk nor the walk knows `lab`.

A hit has one definition, in `contracts.py`. The type that the pixel is checked against is generated
from it, and the pipeline fails if the two differ.

## When something fails

| What | What happens then | Seen in |
|---|---|---|
| The browser closes or loses the network while it sends | A hit is written down when it happens, and crossed out when the desk has answered. What is left goes out with the next page. Up to 100 of them, for 7 days | `pixel.test.js`, `test_purchase.py` |
| The answer gets lost, so the same hits are sent twice | They are known by their id, and count once | `test_collect.py`, and 1% of the invented hits |
| A customer opens the page of an old order, and Shopify tells of the purchase again | The order stays with the first visit that ended with it | `test_visits.py` |
| Two windows send the same hits at once | Rows are written in the order of their ids, so neither waits for the other for ever | `test_at_once.py` |
| The desk is down, or takes a request and never answers | Its hits stay written down, and no other hit waits for the answer. Whoever does not come back within 7 days is lost | `pixel.test.js` |
| Somebody sends nonsense to `/collect` | Every hit is checked by itself, and the good ones are saved. No more than 500 at once, or 512 KB | `test_collect.py` |
| Shopify is slow, down or has had enough | Five attempts, each after a longer pause, or after the one that Shopify asks for. Then the run stops. The visits are counted all the same | `test_admin.py`, `test_refresh.py` |
| Shopify retires the version of the API | It would go on with another one and say so only in a header. The desk reads the header and stops | `test_admin.py` |
| Shopify sends an order that the desk cannot use | The run stops, and names the order and the field. The pages of orders before it are saved. Every later run stops there, too, until somebody has seen to that order | `test_admin.py` |
| `crolab refresh` is killed, or stops | Each page of orders is saved together with how far it goes, and the next run goes on from there. Only one that came to its end notes that nothing is missing. Until then the page says that something may be | `test_refresh.py`, `test_report.py`, `make drill` |
| The first refresh comes so late that Shopify no longer shows the first orders, or the desk has slept for more than 60 days | The desk notes from when on it knows the orders, and the page says that some may be missing. An A/B test that began before counts for nothing, because nobody can judge it any more | `test_refresh.py`, `test_report.py`, `web/test_trials.py` |
| The baseline is moved to an earlier Monday | The orders are read again from the new beginning, and until then the page says the same | `test_refresh.py`, `test_report.py` |
| Somebody reads a page during a refresh | They see visits and orders as both were when they asked. Nobody waits for anybody | `test_report.py`, `web/test_audit.py`, `web/test_trials.py` |
| The database is killed | PostgreSQL recovers by itself. The desk calls a hit saved when it is on the disk, so none of these is lost | `make drill` |
| PostgreSQL has not looked at its tables yet, or did so while much was being written, and takes them for empty | The visits are built without a join, so it cannot choose a slow one | `test_visits.py` |
| The walk comes to a product that it cannot read, or to a cart, a checkout or a page to pay that it does not know | It stops, says on which page and what it has missed there, and leaves the folder as it was | `test_steps.py`, `test_walk.py` |
| The shop asks about cookies again after a no | The walk stops, because from then on it might be counted | `test_steps.py` |
| The shop sends a code to sign in with, and nobody types it | The walk stops and says so. It waits for the code last, when all else is done | `test_walk_command.py` |
| The findings leave out a rule that is broken, speak of one that holds, or name a picture that is missing or cut off | The desk does not start, and `crolab audit` prints no file. Both say everything that is wrong at once | `test_audit_folder.py`, `test_cli.py` |
| The shop changes after the walk | The pipeline walks again, and fails when it finds anything other than what the audit says. Loading times are left out, because they depend on the machine | `test_walk.py` |
| Too few visits have met a mistake to tell what it costs | The audit has the finding without a number, below those that have one | `test_worth.py`, `core/test_audit.py` |
| The new version of an A/B test does harm | The page says so on the next Monday, and that the test should be stopped. A person does that in Shopify, writes the day into the plan and starts the desk again. It counts as lost | `test_outcomes.py`, `web/test_trials.py` |
| Chance looks like harm | The test is stopped all the same, because nobody can tell. Of 1,000 tests like the third one that happens to about one, although the picture helps. A person looks for a fault in the page and writes into the plan what they found, and before the idea is given up the test runs once more | `make truth`, `browser/test_versions.py` |
| The theme gives a test another name than its folder has, or does not tell the pixel | Nobody who was counted has seen either version, and the page says so on the first Monday | `web/test_trials.py` |
| One of the two versions was seen by more visitors than the other, and by more than chance allows | Something other than chance has sorted them. The test counts for nothing, whatever it says | `test_outcomes.py` |
| A visitor loses the cookie that keeps their version, and sees the other one | They count for neither, and the page says how many they are | `test_storefront.py`, `db/test_trials.py`, `web/test_trials.py` |
| An order is cancelled after its test was judged | The page judges with the orders as they stand, so its result can change. What went live stays told | `web/test_trials.py` |
| A test is over, but the orders of its last days have not been read | It counts as running, without a result | `web/test_trials.py` |
| A plan was written after its test began, overlaps with another one, stops it on a day when nobody looked, or is missing in its folder | The desk and the stand-in do not start, and say everything that is wrong at once | `test_plans.py`, `test_trials_folder.py`, `test_cli.py`, `test_rollouts.py` |

## Who can do harm

| Who sends what | What could go wrong | What is done |
|---|---|---|
| Any browser in the world to `/collect` | Invented hits | No amount in a hit is ever money. Invented visits do count, as in all web analytics, because a pixel has no secret that a visitor could not read |
| | That they have seen a version which they have not. They can say so from the console of their browser, too | They count once, as one more visitor. But one or two hundred of them, all with one version and with something in the cart, look like harm, and fewer are enough to win a test by carts. The halves are still even enough then, so nobody notices. Only orders and money are safe from that, because Shopify has to know them |
| | One visitor with a million names of tests | PostgreSQL runs out of memory when it builds that visit. It comes back by itself, but the pages stay as they were until somebody deletes these hits. Only the proxy can stop that, see below |
| | A script in a path or a referrer | Every value is escaped, and the pages allow no script at all |
| | Rewriting what is there | The desk signs in to the database as a user that reads and adds hits, and does nothing else. No hit and no order can be changed through it |
| People who work on the shop, to the pages | Anybody else reads them | They have no sign-in and listen on this machine only. See below |
| The pixel to the desk | An address with a key in it: to a checkout, an order, or an account whose password was forgotten | It sends the whole path only of pages that everybody can open, and of all others the first word |
| The desk to Shopify | The secret of its app leaks | It opens the orders of one shop for reading, and nothing else. It is not in the image, in git or in a log, and the shop can change it. Every run trades it for a token that ends after a day. The query asks for no name and no address |
| The desk to the client | The file holds too much | It holds sums, and no visitor and no order |
| The walk to a shop | It orders something | It stops where somebody would pay. Shopify, too, [asks robots](https://www.modernretail.co/technology/shopify-has-quietly-set-boundaries-for-buy-for-me-ai-bots-on-merchant-sites/) not to go further without a person |
| | It leaves something behind | A checkout that was never finished, and an account where the shop wants one, with the address of whoever does the audit. So it goes only through a shop whose owner knows of it |
| | It is counted | It says no to cookies wherever it is asked, and checks that the question is gone. A shop that asks nobody counts it like everybody else |
| A shop to the walk | A script in a name, a link or a price | The browser runs in its sandbox, is signed in nowhere and forgets each visit. What it brings back is checked like a hit: no text without an end, and nothing that a terminal would obey. The page escapes it |

## Decisions

| Decision | Why | What it costs |
|---|---|---|
| All visits are built anew with every refresh | A late hit can join two visits. Anything smarter has to find out which ones | It grows with every hit that was ever sent. Beyond some ten million it has to go day by day |
| Step and channel are worked out when a hit arrives | The rules are in Python, tested without a database, and exist once | If a rule changes, old hits have to be worked out again by a migration |
| The pixel looks at the consent itself, and does not leave that to a setting in Shopify | It hears of the page on which somebody agrees, and with it of the way they came. And no setting can make it count somebody who did not agree | The rule is ours to get right. Until they agree, a page keeps in its memory what they did on it |
| The report has no script | It opens from a mail, prints, and needs no permission from a browser | Nothing can be filtered. The counts are in tables behind every figure |
| In the baseline and the audit a difference counts only if chance makes one like it once in a thousand times. For the end of an A/B test it is one in twenty | The baseline makes about 25 comparisons, and a test makes one | Small differences are not mentioned |
| The desk, the commands and the owner of the tables are three users of the database | Whoever gets in through the collector gets no further than adding hits | Three passwords, and migrations in a container of their own |
| The stand-in renders the theme itself, with a Liquid library for Python | `shopify theme dev` needs an account, and nobody could try this without one | It knows only what this theme uses, and stops at anything else |
| What really happened is counted by other code, from the customers and not from their hits | To agree and be wrong, both would have to make the same mistake | The rules for a visit are written twice |
| The shop of the invented customers is not mended by hand | Its mistakes are what the audit has to find | A visitor sees a shop that is worse than it could be |
| An audit is made of three things. A browser writes down what is there, rules say what of it is wrong, and a person writes why that matters and what to do | Each can be wrong by itself, so each is checked by itself: a rule without a browser, and the words against the rules. No text can hide that a rule holds | A new rule often needs a new fact, and that is two places to change |
| Facts, words and pictures of an audit lie in the repository | Nobody needs a browser to read it, and the next walk shows as a difference what has changed in the shop | They get old, so the pipeline walks again and compares |
| What a mistake costs is an estimate, from the visits that met it, held against those that did not. Where everybody met it, a survey of other shops is borrowed, or nobody knows | Everything else would be a number that somebody made up | Not every finding has a number, and those without one cannot be ranked |
| The order is worth × confidence ÷ days of work | Whoever disagrees can say with which of the three | The days are the estimate of a person |
| What a mistake really costs is worked out from the chances of the customers. Nobody is sent through a mended shop | The same crowd buys a different number of prints every time. A mistake that costs one order in a hundred is lost in that | The chances are used twice, by the crowd and by the sum. A test sends a crowd and compares |
| Shopify's own Rollouts decides who sees which version, and the desk counts what they do | No script changes a page that somebody is looking at already, nothing slows the shop down, and no other company hears of its visitors. What Rollouts shows itself cannot be told apart by device, and says nothing of chance | Only the theme can be tested. One test at a time, because two would share the visitors |
| An A/B test counts visitors and not visits | A visitor sees the same version each time. Two of their visits are not two throws of the coin, and would make every result look surer than it is | The page of the tests has other rates than the baseline, and both are right |
| A test is judged once, after the last day that its plan names. Only harm, or halves that are not even, end it earlier | Whoever stops as soon as they differ finds a difference in every fourth pair of equal shops | A clear winner waits for four weeks as well |
| Plans and audits are read when the desk starts, and only then | What is wrong in them stops it there, and nobody reads half of a change | After every change `docker compose restart desk shop` |
| The plan is a file with a date before the test, and what came afterwards is written below it | Nobody can choose later what was to decide, and git knows if somebody tries | A plan that turns out to be a bad one is carried out all the same, or the test begins anew |
| What a new version does to the invented customers was written down before the first test was played, and every test was played once | It is easy to play on until one is won, one is lost and one is undecided. Then they would show nothing | One of the three results is wrong, and it stays in the report |
| The customers after the report have dice of their own, each of them. What is decided on a Monday is met from Tuesday on | No decision changes what somebody did before it, nor the numbers that it was based on | The crowd is played in two parts |

## Left out on purpose

- **A sign-in for the pages.** For a real shop only `/collect` may face the internet, and the pages
  belong behind a proxy that knows who is asking. It comes with part 5.
- **A limit on how much one sender may send.** The same proxy does that. Without it one request is enough to end
  an A/B test, and two thousand to stop the refresh.
- **Deleting hits.** A real shop has to say how long it keeps them. Also part 5.
- **Several shops on one desk, and several currencies in one shop.** Nobody needs them yet.
- **Ending a test early because it goes well.** There are methods that allow it, and each has a price: the
  bar is higher, or every other test takes longer. With three tests in a quarter of a year nothing is gained.
- **Several tests at once.** Hangwell has too few visitors for that.
- **Watching people.** Invented customers cannot be filmed or asked, so the audit has no recordings, no
  survey and no user tests, and says so. Clarity comes with part 5.

## How to add

- **An event of the pixel:** a name in `HitName`, its step in `core/funnel.py`, what to read from it in
  `pixel.js`, a migration for the constraint. A test or a type fails for each one that is missing.
- **A rule for a channel:** `core/channels.py` and a line in `test_channels.py`.
- **Another shop:** its name, the first Monday of its baseline, its address, an app that may read its
  orders, and a database, see `config.py`. The address of the desk stands at the top of `pixel.js`. The report
  speaks of euros and of prints, in `web/words.py` and in its template.
- **A rule for shops:** what it demands, why and who says so in `core/rules.py`, and in `core/checks.py`
  how to tell from the facts. If it needs a fact that nobody has written down yet: `facts.py`, `walk/look.js`
  and a small page in `test_look.py`. If some visits meet the mistake and others do not: `core/worth.py`.
- **An A/B test:** the new version as a setting of the theme that is off at first, with `trial-seen` on the
  pages where it makes a difference. A folder in `trials/` with a `plan.toml`. Then
  `docker compose restart shop`, so that the shop knows the draft, and `make versions` for the pictures. What
  the new version does to the invented customers goes into `lab/shoppers/storefront.py`, before anybody has
  seen a result. Then `make destroy` and `make demo`, because these customers live their autumn anew.
- **An audit of another shop:** `uv run python -m walk https://shop.example folder --email you@example.com`,
  then a `findings.toml` in that folder, and the folder in `CROLAB_AUDIT`. The walk reads English and euros,
  and knows Shopify's checkout where it has three pages. It has not met a real shop yet. `test_look.py`
  and `test_steps.py` show, on small pages, what other themes and checkouts do.
