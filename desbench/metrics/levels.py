"""Score measurements against boring → fun level targets.

Each measure has a target value per level (1 = boring, 5 = fun) and a width.
A design's score at a level is how close each measure sits to that level's
target, exp(-½·(distance / width)²): 1 on target, falling off smoothly. The area
score at a level is the mean over its measures (equal weights until Tier 3
learns real ones). Measures that don't apply to a design (None) are skipped.

Targets are fitted from human ratings by scripts/fit_levels.py and stored as
JSON in desbench/metrics/targets/.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

LEVELS = (1, 2, 3, 4, 5)
TARGETS_DIR = Path(__file__).parent / "targets"


@dataclass(frozen=True)
class Target:
    centers: tuple[float, ...]  # target value at each level, 1..5
    width: float

    def score(self, value: float, level: int) -> float:
        d = (value - self.centers[level - 1]) / self.width
        return math.exp(-0.5 * d * d)


def load(area: str) -> dict[str, Target]:
    data = json.loads((TARGETS_DIR / f"{area}.json").read_text())
    return {k: Target(tuple(v["centers"]), v["width"]) for k, v in data["measures"].items()}


def level_scores(stats: dict, targets: dict[str, Target]) -> list[float] | None:
    """Score at each level 1..5, or None if no measure applies."""
    present = {k: stats[k] for k in targets if stats.get(k) is not None}
    if not present:
        return None
    return [
        sum(targets[k].score(v, level) for k, v in present.items()) / len(present)
        for level in LEVELS
    ]


def best_level(scores: list[float]) -> int:
    return max(LEVELS, key=lambda lv: scores[lv - 1])


def expected_level(scores: list[float]) -> float:
    """Score-weighted mean level: a continuous reading of where the design sits."""
    total = sum(scores)
    return sum(lv * s for lv, s in zip(LEVELS, scores)) / total if total else 3.0
