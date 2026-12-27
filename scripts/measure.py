"""Run Tier 1 measurements over local Crello designs and summarise them.

Writes one CSV row per design to outputs/measure/<metric>.csv and prints the
spread of each measurement (percentiles), which is where level ranges start.

    uv run python scripts/measure.py alignment
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

from desbench.data import crello
from desbench.metrics import alignment, color, integrity, spacing, typography

METRICS = {
    "alignment": alignment.measure,
    "spacing": spacing.measure,
    "typography": typography.measure,
    "color": color.measure,
    "integrity": integrity.measure,
}
PERCENTILES = (10, 25, 50, 75, 90)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("metric", choices=METRICS)
    ap.add_argument("--split", default="validation")
    ap.add_argument("-n", type=int, default=None, help="limit number of designs")
    ap.add_argument("--out", default="outputs/measure")
    args = ap.parse_args()

    ds = crello.load_parquet(crello.local_shards(args.split))
    rows = []
    for i, design in enumerate(crello.iter_designs(ds, limit=args.n)):
        stats = METRICS[args.metric](design).to_dict()
        rows.append({"row": i, "id": design.id, "format": design.meta["format"], **stats})

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{args.metric}.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(rows)} designs -> {path}\n")
    print(
        f"{'measurement':<20}"
        + "".join(f"{'p' + str(p):>8}" for p in PERCENTILES)
        + f"{'zero%':>8}"
    )
    for key in rows[0]:
        if key in ("row", "id", "format"):
            continue
        vals = np.array([r[key] for r in rows if r[key] is not None], dtype=float)
        pcts = np.percentile(vals, PERCENTILES)
        zero = (vals == 0).mean() * 100
        print(f"{key:<20}" + "".join(f"{v:>8.2f}" for v in pcts) + f"{zero:>7.0f}%")


if __name__ == "__main__":
    main()
