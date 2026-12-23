# Set up the rent data

Rent checks use the Rent Contracts file from the [Dubai Data portal](https://data.dubai/en/l/468586). In December 2026 it came in 11 parts, about 5.4 GB in all.

1. Download **every part** into `backend/data/`, which git ignores. Each part is a mix of all years, so a missing part makes the counts too low. Keep only one download in the folder.

2. From `backend/`, clean the data. This keeps new home contracts that started on or after the date you give. Choose a date about two years back:

   ```bash
   uv run leasing-desk rents import data/rent_contracts*.csv* --out data/rents.parquet --since 2024-12-01
   ```

3. Check that the result is recent and covers enough of the city:

   ```bash
   uv run leasing-desk rents report --store data/rents.parquet --out ../docs/data/rent-records.md
   ```

4. Restart the backend. It reads `data/rents.parquet` by default.

You can delete the downloaded parts afterwards. Keep `rents.parquet` and `rents.import.json`.

The app stops giving rent checks once the newest contract is more than 90 days old, so download the data again every couple of months.

See the [latest data check](rent-records.md), [how the comparison was chosen](rent-window.md) and [what the licence asks for](licence.md).
