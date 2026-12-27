"""Score every local design for Integrity and summarise the result.

Writes outputs/measure/integrity_score.csv (one row per design: each check's
count and the score) and prints how scores spread and which checks drive them.

    uv run python scripts/score_integrity.py
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import numpy as np

from desbench.data import crello
from desbench.metrics import integrity

OUT = Path("outputs/measure/integrity_score.csv")


def main() -> None:
    ds = crello.load_parquet(crello.local_shards())
    rows = []
    for i, design in enumerate(crello.iter_designs(ds)):
        counts = integrity.checks(design)
        rows.append({"row": i, "id": design.id, **counts, "score": integrity.score(counts)})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    scores = np.array([r["score"] for r in rows])
    print(f"{len(rows)} designs -> {OUT}\n")
    print(f"no mistakes (score 1): {(scores == 1).mean():.0%}")
    bands = [(0.95, 1.0, "0.95-1 (one cheap mistake)"), (0.8, 0.95, "0.80-0.95"),
             (0.6, 0.8, "0.60-0.80"), (0.0, 0.6, "below 0.60")]  # fmt: skip
    for lo, hi, name in bands:
        print(f"  {name:<28} {((scores >= lo) & (scores < hi)).mean():.0%}")
    print("\ncheck            designs  mistakes  share of all score lost")
    lost = Counter()
    for r in rows:
        for c, cost in integrity.COSTS.items():
            lost[c] += -r[c] * np.log(1 - cost)  # each check's share of the log-score
    total = sum(lost.values())
    for c in integrity.COSTS:
        n_designs = sum(r[c] > 0 for r in rows)
        n = sum(r[c] for r in rows)
        print(f"  {c:<15} {n_designs:6d}  {n:8d}  {lost[c] / total:6.0%}")


if __name__ == "__main__":
    main()
