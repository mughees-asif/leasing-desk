# Leasing Desk

Leasing Desk turns a Dubai rental enquiry into a checked shortlist and a drafted reply. A client writes the way people do on WhatsApp, in English or Arabic. The broker gets the homes that fit, how each rent compares with registered contracts, and a reply to edit and copy.

![Leasing Desk showing a client's message with each need underlined, matching homes with rent ranges, and a drafted reply](docs/images/leasing-desk.png)

*The brokerage, homes and client are made up. The rent ranges come from real registered contracts.*

## What it does

- **Reads the message.** Each phrase it used is underlined, with what it was taken to mean, so a misreading is easy to spot. Words it could not use are marked, not ignored.
- **Finds homes that fit.** It checks every listing against every need, and shows how many homes each need ruled out.
- **Checks the rent.** It says whether a rent is below, within or above the usual range for similar homes, with the number of contracts, their dates and their contract numbers. With fewer than 10 similar contracts, it gives no figure.
- **Drafts the reply** in the client's language, and asks for up to two missing details, such as a move-in date. The broker edits it and copies it. The app never sends anything.

## How it works

```mermaid
flowchart TB
  A[Browser hides the client's name, phones and emails] --> B[Claude reads the needs]
  B --> C[Code checks every listing]
  C --> D[Code compares rents with the register]
  C --> E[Claude writes the linking sentences]
  E --> F[Code checks the wording and adds every figure]
  D --> G[Broker reviews, edits and copies]
  F --> G
```

Claude handles language, and ordinary code handles facts:

- **Claude must quote the client.** Each need comes with the client's own words. If the quote is not in the message, the need is dropped.
- **Code picks the homes.** A home that breaks a firm need cannot reach the shortlist, whatever the message or Claude says.
- **Code writes every figure in the reply.** Claude's sentences are rejected if they contain a number, judge the price, or claim something the listing does not confirm. A plain template takes their place.

The backend is Python with FastAPI, DuckDB and the Anthropic SDK. The frontend is Next.js and TypeScript. The [design document](docs/design.md) explains the choices behind it and what is planned next.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 or later. No API key is needed for the six sample enquiries, which use saved answers.

Start the backend:

```bash
cd backend
uv sync
uv run leasing-desk serve
```

Start the frontend in a second terminal:

```bash
cd web
npm ci
npm run build
npm run start
```

Then open http://127.0.0.1:3000 and pick a sample.

### Use your own messages

Set `ANTHROPIC_API_KEY` before you start the backend. By default, Claude Haiku 5.5 reads and Claude Sonnet 5.5 writes. Set `READ_MODEL` or `WRITE_MODEL` to change them. The screen shows the time and cost of each enquiry.

### Turn on rent checks

Rent checks need the Dubai Land Department's register of rent contracts, which is free to download but too large to include here. [Set up the rent data](docs/data/setup.md) explains how. Without it, everything else still works.

## Rent comparisons

A home is compared with new, year-long contracts for the same type of home and number of bedrooms, and a similar size where it is known. The app looks at the last 90 days first, then the last year, and tries the same project before the wider community. The usual range is the middle half of those rents.

In a test on 8,000 real contracts from September to December 2026, the middle rent was typically about 8% away from the actual one. The register does not record floor, view, condition or furnishing, so the app never calls a home a bargain. [How the method was chosen](docs/data/rent-window.md)

## Privacy

- The browser replaces the client's name, phone numbers and emails before anything is sent, and puts them back in the reply. Other names in the message are not detected, and the screen says so.
- The backend has no database and does not log enquiries. It sends the masked text to the Claude API.
- Anthropic deletes API inputs and outputs within 30 days, [with some exceptions](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data).

## Limits

- It runs on one computer and has no user accounts.
- It comes with one made-up brokerage of 40 homes. Another brokerage's export needs a [settings file](backend/demo/mapping.toml) that names its columns, and a small code change to load it.
- The saved samples show how the app behaves. How accurately Claude reads real enquiries has not been measured yet.
- The register has no building names, so rents are compared by project or community, never by building.

## Development

```bash
(cd backend && uv sync && uv run pre-commit install && uv run pytest)
(cd web && npm ci && npm run lint && npm run typecheck && npm test && npm run e2e)
```

The browser tests start both servers themselves. If Playwright cannot download its browser, set `CHROME_PATH` to an installed Chrome.

Never commit real customer data. A check blocks secrets and UAE mobile numbers before each commit and on every push.

## Data and licence

The code is under the [MIT licence](LICENSE).

Rent figures come from Dubai Land Department, Rent Contracts, published on the [Dubai Data portal](https://data.dubai/en/l/468586) under the [Dubai Open Data Licence](docs/data/licence.md). This project is not affiliated with or endorsed by the department.
