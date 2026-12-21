# Leasing Desk

Turns a messy Dubai rental enquiry into a checked shortlist and a drafted reply, for a broker to review and send.

> **Status: early development.** The first version runs on this computer with sample data. The [design](docs/superpowers/specs/2026-12-20-leasing-desk-design.md) explains what is being built and why.

![Leasing Desk showing a client's message with each need underlined, three matching homes with rent ranges, and a drafted reply](docs/images/leasing-desk.png)

*Made-up brokerage, homes and client. Rent ranges come from real registered contracts.*

## Principles

- Every factual claim opens the record behind it.
- Code does the arithmetic. Claude reads, investigates and explains.
- Too little data means no figure, not a guess.
- A broker approves everything. Nothing is sent automatically.
- No scraping.

## Try it

Needs [uv](https://docs.astral.sh/uv/) and Node.js 22 or later. Run the two parts in separate terminals.

```bash
cd backend
uv sync
uv run leasing-desk serve
```

```bash
cd web
npm ci
npm run build
npm run start
```

Open http://127.0.0.1:3000 and pick a sample. Both servers listen only on this computer. Without an API key, only the six samples work, using answers saved in `backend/demo/enquiries.json`. To use Claude on your own text, set `ANTHROPIC_API_KEY` before starting the backend. Rent checks need the rent data below; without it the app still works and says the checks are off.

### Where enquiry text goes

- The client's name, phone numbers and emails are replaced in the browser before anything is sent, and put back in the reply there.
- Other names in the message are not detected, so the screen says so.
- The backend keeps nothing: no database and no logs of enquiries. It sends the masked text to the Claude API.
- Anthropic deletes API inputs and outputs within 30 days, with some exceptions, such as a Usage Policy breach or a legal requirement ([Anthropic's retention terms](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)).
- Nothing is sent to the client. The broker copies the reply and sends it themselves.

## Development

```bash
(cd backend && uv sync && uv run pre-commit install && uv run pytest)
(cd web && npm ci && npm run lint && npm run typecheck && npm test && npm run e2e)
```

The browser tests start both servers themselves. Where Playwright cannot download its browser, set `CHROME_PATH` to an installed Chrome.

## Rent data

1. Download Rent Contracts from the [Dubai Data portal](https://data.dubai/en/l/468586) into `backend/data/`, which git ignores. Get every part: in December 2026 there were 11, about 5.4 GB in all. Each part is a mix of every year, so importing only some gives counts that are too low. Keep only one download in the folder.
2. From `backend/`, clean it, keeping contracts that started in the last two years or so:

   ```bash
   uv run leasing-desk rents import data/rent_contracts*.csv* --out data/rents.parquet --since 2024-12-01
   ```

3. Check that it is recent and covers enough of the city:

   ```bash
   uv run leasing-desk rents report --store data/rents.parquet --out ../docs/data/rent-records.md
   ```

   `leasing-desk serve` reads `data/rents.parquet` by default.

Comparisons use new, year-long residential contracts only, from the last 90 days where there are enough ([why](docs/data/rent-window.md)). The register has no building names, so a comparison is for the same project or the same community, never the same building.

## Private data

This is a public repo. Never commit real customer data. A check blocks secrets and UAE mobile numbers before each commit and on every push.

## Data credit

Rent figures come from Dubai Land Department, Rent Contracts, published on the [Dubai Data portal](https://data.dubai/en/l/468586) under its [Open Data Licence](docs/data/licence.md). This project is not affiliated with or endorsed by the department.

## Licence

The code is under the [MIT licence](LICENSE). Data keeps its publisher's licence.
