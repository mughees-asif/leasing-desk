# Leasing Desk

Turns a messy Dubai rental enquiry into a checked shortlist and a drafted reply, for a broker to review and send.

> **Status: early development.** Only the rent data step runs so far. The [design](docs/superpowers/specs/2026-12-20-leasing-desk-design.md) explains what is being built and why.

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

## Rent data

1. Download Rent Contracts from the [Dubai Data portal](https://data.dubai/en/l/468586) into `backend/data/`, which git ignores. Get every part: in December 2026 there were 11, about 5.4 GB in all. Each part is a mix of every year, so importing only some gives counts that are too low. Keep only one download in the folder.
2. Clean it, keeping contracts that started in the last two years or so:

   ```bash
   uv run leasing-desk rents import data/rent_contracts*.csv* --out data/rents.parquet --since 2024-12-01
   ```

3. Check that it is recent and covers enough of the city:

   ```bash
   uv run leasing-desk rents report --store data/rents.parquet --out ../docs/data/rent-records.md
   ```

Comparisons use new, year-long residential contracts only, from the last 90 days where there are enough ([why](docs/data/rent-window.md)). The register has no building names, so a comparison is for the same project or the same community, never the same building.

## Private data

This is a public repo. Never commit real customer data. A check blocks secrets and UAE mobile numbers before each commit and on every push.

## Data credit

Rent figures come from Dubai Land Department, Rent Contracts, published on the [Dubai Data portal](https://data.dubai/en/l/468586) under its [Open Data Licence](docs/data/licence.md). This project is not affiliated with or endorsed by the department.

## Licence

The code is under the [MIT licence](LICENSE). Data keeps its publisher's licence.
