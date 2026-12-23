# Leasing Desk: design

This document covers the whole plan, including parts that are not built yet.

| Built | Planned |
|---|---|
| Reading an enquiry into needs | Reading screenshots |
| Checking the brokerage's listings in code | An agent that investigates the remaining homes |
| Comparing rents with registered contracts | Move-in costs and metro distances worked out by the app |
| Drafting a reply, with every figure written by code | A stored evidence record for every claim |
| The broker's screen | The Quality page and published evaluation results |
| Hiding the client's name, phones and emails in the browser | A database, separate brokerages, and a public demo |

## What it is

Leasing Desk helps a small Dubai brokerage turn a messy rental enquiry into a checked shortlist and a drafted reply. A broker reviews and sends everything.

Example enquiry: "2 bed near metro, 130k, 4 chqs, have a dog".

## Why we are building it

Rental enquiries arrive as short, incomplete messages. A broker has to work out what the client needs, search their own stock, check whether the price is fair and write back quickly. Leasing Desk does the preparation and shows its evidence, so the broker can spend their time on judgement and the client.

## Goals

1. A broker gets from enquiry to a shortlist they would send, faster than by hand.
2. Every factual claim in a shortlist opens the record behind it.
3. Published evaluation results, including failures.
4. A public demo anyone can try in two minutes without logging in.
5. A second brokerage can be set up through configuration, with no new code.

## Not in the first version

- Scraping or automated browsing of Bayut, Property Finder or dubizzle
- Sending messages automatically
- Property sales, short lets, or emirates other than Dubai
- Multiple cooperating agents, fine-tuning, or a mobile app

## What would make it a failure

- It shows a home that breaks a firm requirement as if it were a match.
- It states a price comparison it cannot back up.
- It demos well, but no broker would use it twice.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| A. App for renters | Easy to demo, but little customer evidence and listings are hard to get | No |
| **B. Assistant for a brokerage** | Real users and their own listings, but needs a partner | **Chosen** |
| C. Helper for relocation firms | Clear workflow, but listings are still hard to get | No |

## How it works

Steps 4, 5 and 7 are planned, as is uploading a screenshot. Today, code checks Claude's wording instead of step 5.

1. **Enquiry in.** The broker pastes a message or uploads a screenshot, in English, Arabic or a mix.
2. **Understand.** Claude turns it into a brief: budget, bedrooms, areas, cheques, pets, move-in date. Each item is marked firm, flexible or missing.
3. **Filter.** Ordinary code removes listings that break firm requirements. A listing with missing information stays in, flagged "confirm with landlord".
4. **Investigate.** The agent checks the remaining candidates using the tools below.
5. **Verify.** Code rejects any claim without a matching evidence record.
6. **Review.** The broker edits the shortlist and reply, approves it, then copies it into WhatsApp.
7. **Learn.** Edits, rejections and reasons are saved, and become new evaluation cases once anonymised.

### Main screen

This was the first sketch. [The screen as built](design/screen.md) is simpler.

```
 Enquiries          Sara, 2 bed near metro          Shortlist (3)
 ┌──────────────┐  ┌───────────────────────────┐  ┌─────────────────────┐
 │ Sara    new  │  │ "2 bed near metro, 130k,  │  │ 1. JLT, 2 bed       │
 │ Omar   ready │  │  4 chqs, have a dog"      │  │ AED 125k, 4 cheques │
 │ Priya  sent  │  │                           │  │ Rent check [12 rec] │
 │              │  │ Firm: 2 bed, 130k, dog    │  │ Pets: CONFIRM       │
 │              │  │ Flexible: 4 cheques       │  ├─────────────────────┤
 │              │  │ Missing: move-in date     │  │ Draft reply   [Edit]│
 │ [+ Enquiry]  │  │ [How it worked: 6 steps]  │  │ [Approve and copy]  │
 └──────────────┘  └───────────────────────────┘  └─────────────────────┘
```

"How it worked" shows the agent's steps, evidence, time and cost. A separate Quality page shows evaluation results. All figures above are made up.

## The agent (planned)

One agent handles one enquiry. It has limits on steps, time and cost, and returns a partial result labelled as partial if it reaches one.

| Tool | Returns |
|---|---|
| `search_listings` | Matching homes from the brokerage's own stock |
| `get_listing` | Full details of one home |
| `registered_rents` | Comparable registered rents, with count, date range and record IDs |
| `move_in_cost` | Itemised cost from a fee table that records each fee's source and date |
| `nearest_metro` | Distance to the nearest station |

- Code does all arithmetic. Claude chooses what to check and explains the result.
- No tool can send, delete or change customer data.
- If there are too few comparable rents, it says so and gives no comparison.
- The same tools are offered through a small MCP server.

## Data

- **Listings:** a CSV export from the brokerage. Each brokerage has a column-mapping file. CRM connections come later, only if a partner needs one.
- **Registered rents:** the Rent Contracts file on the Dubai Data portal, downloaded by a person. Confirmed on the file published 18 December 2026: it is current and covers the city well. Its [licence](data/licence.md) allows commercial use with conditions. We do not call the Land Department's search form from code, because it is protected by a captcha.
- **No building names:** rent contracts name the project, community and area, but not the building. A comparison therefore says which level it used, such as "same project" or "same community", and never claims to be for the same building.
- **Recent rents first:** a comparison uses the last 90 days when there are at least 10 similar contracts, then a year. This was [tested on real contracts](data/rent-window.md).
- **Ranges, not precise bargains:** the typical contract is about 8% away from its comparison, so the app says whether a price is below, within or above the usual range (the middle half of similar contracts) and shows that range. It does not present a small difference as a good or bad deal.
- **Place and project names:** market names differ from official ones. JLT, for example, is "DMCC Master Community". We compare rules, text similarity and embeddings, and keep the simplest that performs well.
- **Demo:** made-up brokerages, listings and enquiries, clearly labelled, with real registered rents if the terms allow.

## Evaluation (planned)

| Set | Size | Measures |
|---|---|---|
| Enquiry understanding | 100 | Accuracy for each field; firm versus flexible |
| Place and project matching | 150 | Correct matches; wrong matches counted separately |
| Shortlists | 40 | Firm requirements broken; agreement with a human ranking |
| Evidence | Taken from shortlist runs | Claims the cited record does not support |
| Hostile text | 30 | Instructions hidden in listings or enquiries that change the result |

Starting release rules: no broken firm requirements and no unsupported price claims in the test sets. Other targets are set after the first baseline.

The agent is compared with a single prompt on quality, time and cost. If the single prompt does as well, we use that and report it.

A person checks every label. Labels written by a model and unchecked do not count.

## Privacy and security

- Phone numbers, emails and the client name the broker enters are removed in the browser before text goes to Claude, and restored there. A name left only in the message is not detected, and the screen says so.
- Enquiries are not stored today. Once they are, they will be deleted after 30 days by default.
- Planned: each brokerage's data is separate, and tests prove one cannot read another's.
- Listing and enquiry text is treated as data, never as instructions.
- Secrets, real customer data and pilot details never go in this public repo. An automatic check blocks secrets and phone numbers before each commit and on every change.
- Before a real pilot: written agreement with the brokerage and a check of UAE data protection duties.

## Technology

- **Backend:** Python with FastAPI. The planned agent loop is written directly on the Claude API, so limits and traces stay visible and testable.
- **Frontend:** TypeScript with Next.js.
- **Data:** rent records are read-only, so they stay in a file queried with DuckDB. Planned: Postgres for enquiries and background jobs, and for vectors if embeddings earn their place.
- **Models:** set in configuration. A smaller model reads enquiries and a stronger one writes. Evaluation will confirm the choice.
- **Hosting (planned):** AWS with CDK. One small environment, with a spending limit on the public demo.
- **Checks on every change:** tests, linting and a scan for private data. Planned: a small evaluation set on every change, with the full set on demand.

## Order of work

1. **Data test (done):** confirm the registered rents are usable before anything depends on them. [Result](data/rent-records.md)
2. **Thin end-to-end version (done):** paste an enquiry, get a filtered shortlist and a draft reply in the real interface.
3. **Agent and evidence:** tools, limits, claim checking and the "How it worked" view.
4. **Evaluation:** full test sets, baseline comparison and the Quality page.
5. **Public demo:** deployment, spending limit and hostile-text tests.
6. **Pilot:** watch a broker work, record today's time from enquiry to shortlist, then run it for a few weeks.
7. **Second brokerage and case study:** set up by configuration, handover guide, and before and after numbers published only with the brokerage's written agreement.

Steps 1 to 5 do not need a partner brokerage. Step 6 does.

## Pilot measures

- Main: time from enquiry to a shortlist the broker would send
- Share of drafts sent with little or no editing
- Enquiries handled each week, and whether use continues after the first week
- Cost for each enquiry
