# Leasing Desk

Turns a messy Dubai rental enquiry into a checked shortlist and a drafted reply, for a broker to review and send.

> **Status: early development.** There is nothing to run yet. The [design](docs/superpowers/specs/2026-12-20-leasing-desk-design.md) explains what is being built and why.

## Principles

- Every factual claim opens the record behind it.
- Code does the arithmetic. Claude reads, investigates and explains.
- Too little data means no figure, not a guess.
- A broker approves everything. Nothing is sent automatically.
- No scraping.

## Development

Needs [uv](https://docs.astral.sh/uv/).

```bash
cd backend
uv sync
uv run pre-commit install
uv run pytest
```

This is a public repo. Never commit real customer data. A check blocks secrets and UAE mobile numbers before each commit and on every push.

## Data credit

Rent figures come from Dubai Land Department, Rent Contracts, published on the [Dubai Data portal](https://data.dubai/en/l/468586) under the Dubai Open Data Licence. This project is not affiliated with or endorsed by the department.

## Licence

The code is under the [MIT licence](LICENSE). Data keeps its publisher's licence.
