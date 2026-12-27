"""Fit boring → fun level targets for an area from human ratings.

For each measure: a straight line through (rating, value) pairs gives the target
at each level, clipped to the range real designs span; the width is how far
designs with the same rating scatter around the line, with a floor so no target
is razor thin. Then reports how well the fitted levels reproduce the ratings,
in-sample and leave-one-out (refit without each design, then predict it).

    uv run python scripts/fit_levels.py arrangement ratings/arrangement_round2_wireframe.csv
"""

from __future__ import annotations

import argparse
import csv
import json

import numpy as np

from desbench.data import crello
from desbench.metrics import alignment, color, levels, spacing

AREAS = {
    "arrangement": {
        "measure": alignment.measure,
        "measures": ["positions_per_unit", "aligned_share", "max_tilt", "straddle_share"],
    },
    "spacing": {
        "measure": spacing.measure,
        "measures": ["edge_margin", "coverage", "gap_variety", "n_content"],
    },
    "color": {
        "measure": color.measure,
        "measures": ["chroma", "colorfulness", "n_colors"],
    },
}
MIN_WIDTH = 0.15  # width floor, as a share of the range real designs span


def fit(values: np.ndarray, ratings: np.ndarray, lo: float, hi: float) -> levels.Target:
    slope, intercept = np.polyfit(ratings, values, 1)
    centers = np.clip(intercept + slope * np.array(levels.LEVELS), lo, hi)
    resid = values - (intercept + slope * ratings)
    width = max(float(resid.std()), MIN_WIDTH * (hi - lo), 1e-6)
    return levels.Target(tuple(float(c) for c in centers), width)


def fit_all(stats: list[dict], ratings: np.ndarray, measures, ranges) -> dict:
    out = {}
    for k in measures:
        keep = [i for i, s in enumerate(stats) if s[k] is not None]
        vals = np.array([stats[i][k] for i in keep], dtype=float)
        out[k] = fit(vals, ratings[keep], *ranges[k])
    return out


def rank(a: np.ndarray) -> np.ndarray:
    r = np.empty(len(a))
    r[a.argsort()] = np.arange(len(a))
    for v in np.unique(a):
        r[a == v] = r[a == v].mean()
    return r


def report(name: str, ratings: np.ndarray, predicted: np.ndarray) -> None:
    rho = np.corrcoef(rank(predicted), rank(ratings))[0, 1]
    mae = np.abs(predicted - ratings).mean()
    within1 = (np.abs(np.round(predicted) - ratings) <= 1).mean()
    print(
        f"{name:<14} rank agreement {rho:+.2f}   mean error {mae:.2f} levels   within 1 level {within1:.0%}"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("area", choices=AREAS)
    ap.add_argument("ratings")
    args = ap.parse_args()
    area = AREAS[args.area]

    ds = crello.load_parquet(crello.local_shards())
    with open(args.ratings, newline="") as f:
        rated = list(csv.DictReader(f))
    ratings = np.array([float(r["rating"]) for r in rated])
    stats = [
        area["measure"](crello.row_to_design(ds[int(r["row"])], ds.features)).to_dict()
        for r in rated
    ]

    # The range real designs span, so targets stay inside plausible values.
    everyone = [area["measure"](d).to_dict() for d in crello.iter_designs(ds)]
    ranges = {}
    for k in area["measures"]:
        vals = np.array([s[k] for s in everyone if s[k] is not None], dtype=float)
        ranges[k] = (float(np.percentile(vals, 2)), float(np.percentile(vals, 98)))

    targets = fit_all(stats, ratings, area["measures"], ranges)
    print(f"targets for {args.area} (level 1 -> 5), from {len(rated)} ratings:")
    for k, t in targets.items():
        print(f"  {k:<20} " + "  ".join(f"{c:6.2f}" for c in t.centers) + f"   width {t.width:.2f}")

    insample = np.array([levels.expected_level(levels.level_scores(s, targets)) for s in stats])
    loo = []
    for i in range(len(rated)):
        keep = [j for j in range(len(rated)) if j != i]
        t = fit_all([stats[j] for j in keep], ratings[keep], area["measures"], ranges)
        loo.append(levels.expected_level(levels.level_scores(stats[i], t)))
    print()
    report("in-sample", ratings, insample)
    report("leave-one-out", ratings, np.array(loo))

    path = levels.TARGETS_DIR / f"{args.area}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fitted_from": args.ratings,
        "n_ratings": len(rated),
        "measures": {k: {"centers": list(t.centers), "width": t.width} for k, t in targets.items()},
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
