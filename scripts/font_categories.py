"""Build desbench/metrics/fonts.json: font family -> category.

Categories come from Google Fonts' public metadata (Serif, Sans Serif, Display,
Handwriting, Monospace). Fonts Crello uses that aren't on Google Fonts were
sorted by eye from rendered samples (MANUAL below).

    curl -sSL -o data/google_fonts/metadata.json https://fonts.google.com/metadata/fonts
    uv run python scripts/font_categories.py
"""

from __future__ import annotations

import json
from pathlib import Path

SOURCE = Path("data/google_fonts/metadata.json")
OUT = Path(__file__).resolve().parents[1] / "desbench" / "metrics" / "fonts.json"

MANUAL = {
    "Handwriting": [
        "Arkana", "Beacon", "Brusher Free Font", "Lauren", "Lemon Tuesday",
        "Playlist Script", "Rise", "Selima Script", "Shadows Into Two",
    ],
    "Display": [
        "Arima Madurai", "Baloo Tamma", "Breathe", "Breathe Press", "Knewave Outline",
        "Mikodacs", "Okolaks", "Pirou", "Sansita One", "Sensei",
    ],
    "Sans Serif": ["Blogger Sans", "Brusher", "Open Sans Condensed", "Rubik One"],
    "Serif": ["Droid Serif", "Source Serif Pro", "Superclarendon"],
}  # fmt: skip


def main() -> None:
    families = json.loads(SOURCE.read_text())["familyMetadataList"]
    fonts = {f["family"]: f["category"] for f in families}
    for category, names in MANUAL.items():
        fonts.update(dict.fromkeys(names, category))
    OUT.write_text(json.dumps(dict(sorted(fonts.items())), indent=0) + "\n")
    print(f"{len(fonts)} fonts -> {OUT}")


if __name__ == "__main__":
    main()
