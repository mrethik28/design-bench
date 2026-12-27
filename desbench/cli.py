"""Command-line entry point: `desbench <command>`."""

from __future__ import annotations

import argparse
from pathlib import Path


def _download(args: argparse.Namespace) -> None:
    from desbench.data import crello

    shards = None if args.all else args.shards
    for p in crello.download(args.split, shards=shards, out_dir=Path(args.out)):
        print(p)


def _render(args: argparse.Namespace) -> None:
    from desbench.data import crello
    from desbench.data.render import preview_diff, render

    shards = crello.local_shards(args.split, Path(args.data))
    if not shards:
        raise SystemExit(
            f"no local {args.split} shards in {args.data}; run `desbench download` first"
        )
    ds = crello.load_parquet(shards)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    diffs = []
    for design in crello.iter_designs(ds, limit=args.n):
        img = render(design, max_side=args.size)
        img.convert("RGB").save(out / f"{design.id}.png")
        if args.compare:
            design.preview.convert("RGB").save(out / f"{design.id}_preview.png")
        d = preview_diff(design)
        diffs.append(d)
        print(
            f"{design.id}  {design.meta['format']:<18} {len(design.elements):>3} layers  diff={d:.3f}"
        )
    if diffs:
        print(
            f"\nrendered {len(diffs)} designs to {out}/  mean diff vs preview = {sum(diffs) / len(diffs):.3f}"
        )


def _score(args: argparse.Namespace) -> None:
    from desbench.data import crello
    from desbench.scorecard import picture, scorecard

    ds = crello.load_parquet(crello.local_shards(args.split, Path(args.data)))
    out = Path(args.out) if args.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    for row in args.rows:
        design = crello.row_to_design(ds[row], ds.features)
        card = scorecard(design)
        print(f"== row {row}  {design.id}  ({design.meta['format']})")
        print(card.text(), end="\n\n")
        if out:
            picture(design, card).save(out / f"{row}_{design.id}.png")
    if out:
        print(f"pictures in {out}/")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="desbench", description="Graphic design quality benchmark"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("download", help="download Crello parquet shards")
    p.add_argument("--split", default="validation", choices=["train", "validation", "test"])
    p.add_argument("--shards", type=int, default=1, help="number of shards (default 1)")
    p.add_argument("--all", action="store_true", help="download every shard of the split")
    p.add_argument("--out", default="data/crello")
    p.set_defaults(func=_download)

    p = sub.add_parser("render", help="render Crello designs from their layers")
    p.add_argument("--split", default="validation", choices=["train", "validation", "test"])
    p.add_argument("--data", default="data/crello")
    p.add_argument("-n", type=int, default=10, help="number of designs")
    p.add_argument("--size", type=int, default=1024, help="longer side in pixels")
    p.add_argument("--out", default="renders")
    p.add_argument(
        "--compare", action="store_true", help="also save the dataset preview next to each render"
    )
    p.set_defaults(func=_render)

    p = sub.add_parser("score", help="Tier 1 scorecard for Crello designs")
    p.add_argument("rows", type=int, nargs="+", help="row numbers in the local shard")
    p.add_argument("--split", default="validation", choices=["train", "validation", "test"])
    p.add_argument("--data", default="data/crello")
    p.add_argument("--out", help="also save design + scorecard pictures here")
    p.set_defaults(func=_score)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
