# How far back should a rent comparison look?

**Decision:** use the last 90 days when there are at least 10 similar contracts, in the same project first and then the same place. Otherwise look back a year, in the same order.

## Why we tested it

The first version always looked back a year. On the real register, the middle rent for a new one-bedroom contract in Dubai Marina went from about AED 105,000 in December 2025 to 80,000 in December 2026. When rents fall like that, a one-year figure runs high and an ordinary price can look like a bargain.

The effect depends on timing. Most of the fall came before the summer, so by December the two rules give close figures: both say 85,000 for a Marina one-bedroom, while Dubai Silicon Oasis moves from 60,000 to 56,000.

## How we tested it

We hid one real contract at a time, predicted its rent from contracts that had started earlier, and compared the two. Each row below covers 8,000 contracts. We chose the rule on June to August 2026, then confirmed it on September to December 2026.

- **Typical miss:** half of the predictions were closer than this.
- **Lean:** above zero means the rule tends to guess too high.

| Period | Size known | Rule | Answered | Typical miss | Lean | Off by over 25% |
|---|---|---|---|---|---|---|
| Choose, Jun to Aug 2026 | yes | Last year only | 96% | 10.8% | +6.7% | 17% |
| Choose, Jun to Aug 2026 | yes | 90 days, then a year | 96% | 8.3% | +0.0% | 12% |
| Choose, Jun to Aug 2026 | yes | Same project first, any age | 96% | 8.6% | +2.4% | 13% |
| Choose, Jun to Aug 2026 | yes | Same project up to 180 days first | 96% | 8.3% | +1.2% | 12% |
| Choose, Jun to Aug 2026 | yes | 90, 180, then 365 days | 96% | 8.3% | +0.0% | 12% |
| Choose, Jun to Aug 2026 | no | Last year only | 99% | 12.3% | +7.1% | 20% |
| Choose, Jun to Aug 2026 | no | 90 days, then a year | 99% | 9.3% | +0.0% | 16% |
| Choose, Jun to Aug 2026 | no | Same project first, any age | 99% | 9.4% | +2.1% | 16% |
| Choose, Jun to Aug 2026 | no | Same project up to 180 days first | 99% | 9.2% | +1.2% | 16% |
| Choose, Jun to Aug 2026 | no | 90, 180, then 365 days | 99% | 9.3% | +0.0% | 16% |
| Confirm, Sep to Dec 2026 | yes | Last year only | 96% | 9.1% | +3.3% | 12% |
| Confirm, Sep to Dec 2026 | yes | 90 days, then a year | 96% | 8.1% | +0.0% | 11% |
| Confirm, Sep to Dec 2026 | yes | Same project first, any age | 96% | 7.8% | +0.0% | 10% |
| Confirm, Sep to Dec 2026 | yes | Same project up to 180 days first | 96% | 7.7% | +0.0% | 10% |
| Confirm, Sep to Dec 2026 | yes | 90, 180, then 365 days | 96% | 8.0% | +0.0% | 11% |
| Confirm, Sep to Dec 2026 | no | Last year only | 99% | 10.0% | +3.3% | 16% |
| Confirm, Sep to Dec 2026 | no | 90 days, then a year | 99% | 8.3% | +0.0% | 13% |
| Confirm, Sep to Dec 2026 | no | Same project first, any age | 99% | 8.0% | +0.0% | 12% |
| Confirm, Sep to Dec 2026 | no | Same project up to 180 days first | 99% | 8.0% | +0.0% | 13% |
| Confirm, Sep to Dec 2026 | no | 90, 180, then 365 days | 99% | 8.3% | +0.0% | 13% |

## What we learned

- Using only the last year leaned about 7% high in the first period and 3% high in the second.
- "90 days, then a year" did not lean either way in either period. More complicated rules were within about half a point, so we kept the simple one.
- Trying the same project at any age first was slightly better in the second period, but leaned high in the first, when rents were moving faster.
- **Even the best rule typically misses by about 8%, and about one contract in nine is off by more than 25% when the size is known.** The register has no floor, view, condition or furnishing. The app therefore says whether a price is below, within or above the usual range, and does not present a small difference as a bargain.

## Limits

- It predicts registered contract rents, not asking prices.
- It uses start dates. In real use, some contracts are registered late and would not be visible yet.
- Both periods are in 2026. Run it again when the market changes.

Repeat it from `backend/` with `uv run --with numpy python evals/rent_windows.py data/rents.parquet`.

Source: Dubai Land Department, Rent Contracts, Open Data Licence, https://data.dubai/en/l/468586. Not endorsed by the department.
