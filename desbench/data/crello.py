"""Loader for the Crello dataset (https://huggingface.co/datasets/cyberagent/crello).

Crello stores each design as parallel per-element lists with categorical fields
encoded as integers. This module turns a row into a `Design`.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from datasets import ClassLabel, Dataset, Features, load_dataset

from desbench.data.schema import Design, Element, ElementType

REPO_ID = "cyberagent/crello"
REVISION = "5.1.0"  # pinned: splits are not compatible across dataset revisions
DEFAULT_DIR = Path("data/crello")

_TYPE_MAP = {
    "SvgElement": ElementType.SVG,
    "TextElement": ElementType.TEXT,
    "ImageElement": ElementType.IMAGE,
    "ColoredBackground": ElementType.BACKGROUND,
    "SvgMaskElement": ElementType.SVG_MASK,
}


def download(
    split: str = "validation", shards: int | None = 1, out_dir: Path = DEFAULT_DIR
) -> list[Path]:
    """Download parquet shards for `split`. `shards=None` downloads all of them.

    The full dataset is ~18 GB; one validation shard (~470 MB, ~600 designs) is
    plenty for development.
    """
    from huggingface_hub import HfApi, hf_hub_download

    files = sorted(
        f
        for f in HfApi().list_repo_files(REPO_ID, repo_type="dataset", revision=REVISION)
        if f.startswith(f"data/{split}-") and f.endswith(".parquet")
    )
    if not files:
        raise ValueError(f"no parquet files for split {split!r}")
    if shards is not None:
        files = files[:shards]

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for f in files:
        local = hf_hub_download(
            REPO_ID, f, repo_type="dataset", revision=REVISION, local_dir=out_dir
        )
        paths.append(Path(local))
    return paths


def load_parquet(paths: str | Path | list[str | Path]) -> Dataset:
    if not isinstance(paths, list):
        paths = [paths]
    return load_dataset("parquet", data_files=[str(p) for p in paths], split="train")


def local_shards(split: str = "validation", root: Path = DEFAULT_DIR) -> list[Path]:
    return sorted((root / "data").glob(f"{split}-*.parquet")) + sorted(
        root.glob(f"{split}-*.parquet")
    )


def _label(features: Features, key: str, value: int) -> str | None:
    feat = features[key]
    feat = getattr(feat, "feature", feat)  # unwrap List(ClassLabel)
    if isinstance(feat, ClassLabel):
        return feat.int2str(value)
    return None


def _line_count(text_line: list[int]) -> int:
    return max(text_line) + 1 if text_line else 0


def _mostly(flags: list[bool]) -> bool:
    """Crello stores bold/italic per character; most characters decide."""
    return bool(flags) and sum(flags) > len(flags) / 2


def row_to_design(row: dict, features: Features) -> Design:
    elements = []
    for i in range(row["length"]):
        etype = _TYPE_MAP[_label(features, "type", row["type"][i])]
        is_text = etype is ElementType.TEXT
        elements.append(
            Element(
                type=etype,
                left=float(row["left"][i]),
                top=float(row["top"][i]),
                width=float(row["width"][i]),
                height=float(row["height"][i]),
                angle=float(row["angle"][i]),
                opacity=float(row["opacity"][i]),
                image=row["image"][i],
                colors=list(row["color"][i]),
                text=row["text"][i] if is_text else "",
                font=_label(features, "font", row["font"][i]) if is_text else None,
                font_size=float(row["font_size"][i]) if is_text else 0.0,
                text_align=_label(features, "text_align", row["text_align"][i])
                if is_text
                else None,
                text_colors=list(row["text_color"][i]) if is_text else [],
                line_count=_line_count(row["text_line"][i]) if is_text else 0,
                bold=is_text and _mostly(row["font_bold"][i]),
                italic=is_text and _mostly(row["font_italic"][i]),
                all_caps=is_text and bool(row["capitalize"][i]),
                line_height=float(row["line_height"][i]) if is_text else 1.0,
                letter_spacing=float(row["letter_spacing"][i]) if is_text else 0.0,
            )
        )

    return Design(
        id=row["id"],
        width=int(row["canvas_width"]),
        height=int(row["canvas_height"]),
        elements=elements,
        preview=row["preview"],
        meta={
            "source": "crello",
            "title": row["title"],
            "format": _label(features, "format", row["format"]),
            "category": _label(features, "category", row["category"]),
            "group": _label(features, "group", row["group"]),
            "keywords": list(row["keywords"]),
        },
    )


def iter_designs(ds: Dataset, limit: int | None = None) -> Iterator[Design]:
    n = len(ds) if limit is None else min(limit, len(ds))
    for i in range(n):
        yield row_to_design(ds[i], ds.features)
