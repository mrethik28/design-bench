"""Score every local Crello design with the Tier 1 scorecard, in parallel.

One worker per shard; each shard's results go to outputs/score_all/<shard>.csv,
so an interrupted run picks up where it stopped (finished shards are skipped).
Then summarise the whole thing:

    uv run python scripts/score_dataset.py            # score (resumes)
    uv run python scripts/score_dataset.py --summary  # distributions + charts
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

OUT = Path("outputs/score_all")
DATA = Path("data/crello")
AREAS = ("arrangement", "spacing", "color")
SIGNALS = ("n_fonts", "size_contrast", "headline_scale", "caps_share", "spaced_share",
           "bold_share", "expressive_share")  # fmt: skip


def _fields() -> list[str]:
    from desbench.metrics.integrity import COSTS

    return (
        ["split", "shard", "row", "id", "format", "category", "integrity", *COSTS]
        + [f"{a}_{k}" for a in AREAS for k in ("best", "expected")]
        + list(SIGNALS)
        + ["error"]
    )


def score_shard(path: str) -> tuple[str, int, int, float]:
    warnings.filterwarnings("ignore")
    from desbench.data import crello
    from desbench.metrics.integrity import COSTS
    from desbench.scorecard import scorecard

    start = time.time()
    shard = Path(path).stem
    split = shard.split("-")[0]
    ds = crello.load_parquet(path)
    rows, errors = [], 0
    for i in range(len(ds)):
        rec = {"split": split, "shard": shard, "row": i}
        try:
            design = crello.row_to_design(ds[i], ds.features)
            rec |= {"id": design.id, "format": design.meta["format"],
                    "category": design.meta["category"]}  # fmt: skip
            card = scorecard(design)
            rec["integrity"] = round(card.integrity, 4)
            rec |= {c: card.mistakes.get(c, 0) for c in COSTS}
            for a in AREAS:
                s = card.areas[a]
                rec[f"{a}_best"] = s.best if s else ""
                rec[f"{a}_expected"] = round(s.expected, 3) if s else ""
            rec |= {k: "" if v is None else round(v, 4) for k, v in card.typography.items()}
        except Exception as e:  # noqa: BLE001 - one odd design must not stop a shard
            errors += 1
            rec["error"] = f"{type(e).__name__}: {e}"[:200]
        rows.append(rec)

    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / f"{shard}.csv.part"
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=_fields(), restval="")
        w.writeheader()
        w.writerows(rows)
    tmp.rename(OUT / f"{shard}.csv")
    return shard, len(rows), errors, time.time() - start


def run(workers: int) -> None:
    shards = sorted(str(p) for p in DATA.rglob("*.parquet"))
    todo = [p for p in shards if not (OUT / f"{Path(p).stem}.csv").exists()]
    print(f"{len(shards)} shards, {len(todo)} to score, {workers} workers", flush=True)
    t0, done = time.time(), 0
    with ProcessPoolExecutor(workers) as pool:
        for fut in as_completed([pool.submit(score_shard, p) for p in todo]):
            shard, n, err, secs = fut.result()
            done += n
            print(f"{shard}: {n} designs, {err} errors, {secs / 60:.1f} min "
                  f"[{done} total, {(time.time() - t0) / 60:.0f} min elapsed]", flush=True)  # fmt: skip


def summary() -> None:
    import numpy as np
    import pandas as pd

    from desbench.metrics.integrity import COSTS

    df = pd.concat(pd.read_csv(p) for p in sorted(OUT.glob("*.csv")))
    ok = df[df["error"].isna()]
    print(f"{len(df)} designs scored, {len(df) - len(ok)} errors\n")
    print(ok.groupby("split").size().to_string(), "\n")

    s = ok["integrity"]
    print("Integrity")
    print(f"  no mistakes (1.0)  {(s == 1).mean():6.1%}")
    for lo, hi in ((0.95, 1), (0.8, 0.95), (0.6, 0.8), (0.4, 0.6), (0, 0.4)):
        print(f"  {lo:.2f}-{hi:.2f}          {((s >= lo) & (s < hi)).mean():6.1%}")
    print(f"  mean {s.mean():.3f}, median {s.median():.3f}\n")

    print("check              designs   share")
    lost = {c: (ok[c] * -np.log(1 - cost)).sum() for c, cost in COSTS.items()}
    total = sum(lost.values()) or 1
    for c in COSTS:
        print(f"  {c:<15} {(ok[c] > 0).mean():7.1%}   {lost[c] / total:5.0%} of score lost")

    print("\nBest-fit level (boring 1 -> 5 fun)")
    print(f"  {'':<12}" + "".join(f"{lv:>7}" for lv in range(1, 6)) + "   mean reading")
    for a in AREAS:
        col = ok[f"{a}_best"].dropna()
        share = col.value_counts(normalize=True)
        cells = "".join(f"{share.get(lv, 0):7.0%}" for lv in range(1, 6))
        print(f"  {a:<12}{cells}   {ok[f'{a}_expected'].mean():.2f}")

    print("\nBy format (formats with 300+ designs): mean integrity, mean levels")
    fm = ok.groupby("format").agg(
        n=("integrity", "size"), integrity=("integrity", "mean"),
        **{a: (f"{a}_expected", "mean") for a in AREAS},
    )  # fmt: skip
    print(fm[fm.n >= 300].sort_values("n", ascending=False).round(2).to_string())
    _charts(ok)


def _charts(ok) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 4, figsize=(16, 3.6))
    ax = axes[0]
    ax.hist(ok["integrity"], bins=20, range=(0, 1), color="#3b5bdb")
    ax.set_title("Integrity score")
    ax.set_xlabel("score (1 = no mistakes)")
    ax.set_ylabel("designs")
    for ax, a in zip(axes[1:], AREAS):
        ax.hist(ok[f"{a}_expected"].dropna(), bins=40, range=(1, 5), color="#868e96")
        ax.set_title(f"{a.capitalize()} reading")
        ax.set_xlabel("boring 1 ... 5 fun")
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(f"Tier 1 scores across {len(ok):,} Crello designs")
    fig.tight_layout()
    path = OUT / "distribution.png"
    fig.savefig(path, dpi=110)
    print(f"\nchart: {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    sys.exit(summary() if args.summary else run(args.workers))
