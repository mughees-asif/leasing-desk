"""Which rule for choosing similar contracts best predicts a real rent?

Hides one contract at a time, predicts its rent from contracts that started earlier, and compares.
Rules are chosen on June to August 2026 and confirmed on September to December 2026.

    uv run --with numpy python evals/rent_windows.py data/rents.parquet
"""

import sys

import duckdb
import numpy as np

SAMPLE, SEED = 8_000, 2
MIN_RECORDS, SIZE_TOLERANCE = 10, 0.20
PERIODS = {
    "Choose, Jun to Aug 2026": ("2026-06-01", "2026-08-31"),
    "Confirm, Sep to Dec 2026": ("2026-09-01", "2026-12-18"),
}
P90, P180, P365 = ("project", 90), ("project", 180), ("project", 365)
N90, N180, N365 = ("place", 90), ("place", 180), ("place", 365)
RULES = {
    "Last year only": [P365, N365],
    "90 days, then a year": [P90, N90, P365, N365],
    "Same project first, any age": [P90, P365, N90, N365],
    "Same project up to 180 days first": [P90, P180, N90, N180, N365],
    "90, 180, then 365 days": [P90, N90, P180, N180, P365, N365],
}
STEPS = sorted({step for rule in RULES.values() for step in rule})


def load(store: str) -> dict[str, np.ndarray]:
    columns = duckdb.execute(
        """
        SELECT start_date - DATE '2020-01-01' AS day, annual_aed AS rent,
               coalesce(size_sqm, 0) AS size, coalesce(project, '') AS project,
               hash(coalesce('c' || community, 'a' || area), bedrooms, home_type) AS kind
        FROM read_parquet($store) WHERE start_date <= published ORDER BY kind, day, record_id
        """,
        {"store": store},
    ).fetchnumpy()
    return {name: np.asarray(values) for name, values in columns.items()}


def predict(data: dict[str, np.ndarray], target: int, use_size: bool) -> dict:
    """The median of similar earlier contracts for each step, where there are enough."""
    day, kind = data["day"], data["kind"]
    start = np.searchsorted(kind, kind[target], "left")
    group = slice(start, start + np.searchsorted(kind[start:], kind[target], "right"))
    age = day[target] - day[group]
    similar = age > 0
    if use_size:
        size = data["size"][target]
        similar &= np.abs(data["size"][group] - size) <= size * SIZE_TOLERANCE
    project = data["project"]
    same_project = (project[group] == project[target]) & (project[target] != "")
    found = {}
    for level, days in STEPS:
        chosen = similar & (age < days)
        if level == "project":
            chosen &= same_project
        if chosen.sum() >= MIN_RECORDS:
            found[level, days] = np.median(data["rent"][group][chosen])
    return found


def main(store: str) -> None:
    data = load(store)
    epoch = np.datetime64("2020-01-01")
    print("| Period | Size known | Rule | Answered | Typical miss | Lean | Off by over 25% |")
    print("|---|---|---|---|---|---|---|")
    for period, dates in PERIODS.items():
        first, last = ((np.datetime64(d) - epoch).astype(int) for d in dates)
        in_period = (data["day"] >= first) & (data["day"] <= last)
        for use_size in (True, False):
            pool = np.flatnonzero(in_period & ((data["size"] > 0) | (not use_size)))
            targets = np.random.default_rng(SEED).choice(pool, SAMPLE, replace=False)
            found = [predict(data, target, use_size) for target in targets]
            for name, rule in RULES.items():
                guesses = [next((f[step] for step in rule if step in f), np.nan) for f in found]
                error = np.array(guesses) / data["rent"][targets] - 1
                error = error[~np.isnan(error)]
                print(
                    f"| {period} | {'yes' if use_size else 'no'} | {name}"
                    f" | {len(error) / SAMPLE:.0%} | {np.median(np.abs(error)):.1%}"
                    f" | {np.median(error):+.1%} | {np.mean(np.abs(error) > 0.25):.0%} |"
                )


if __name__ == "__main__":
    main(sys.argv[1])
