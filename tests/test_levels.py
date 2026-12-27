import math

from desbench.metrics import levels
from desbench.metrics.levels import Target

TARGETS = {
    "a": Target(centers=(0.0, 1.0, 2.0, 3.0, 4.0), width=0.5),
    "b": Target(centers=(4.0, 3.0, 2.0, 1.0, 0.0), width=0.5),
}


def test_on_target_scores_one():
    assert TARGETS["a"].score(2.0, 3) == 1.0
    assert math.isclose(TARGETS["a"].score(2.5, 3), math.exp(-0.5))


def test_best_level_follows_the_measures():
    scores = levels.level_scores({"a": 3.0, "b": 1.0}, TARGETS)
    assert levels.best_level(scores) == 4
    assert 3.5 < levels.expected_level(scores) < 4.5


def test_measures_that_do_not_apply_are_skipped():
    only_a = levels.level_scores({"a": 0.0, "b": None}, TARGETS)
    assert levels.best_level(only_a) == 1
    assert levels.level_scores({"a": None, "b": None}, TARGETS) is None


def test_arrangement_targets_load_and_run_boring_to_fun():
    t = levels.load("arrangement")
    assert set(t) == {"positions_per_unit", "aligned_share", "max_tilt", "straddle_share"}
    assert t["positions_per_unit"].centers[0] < t["positions_per_unit"].centers[-1]
    assert t["aligned_share"].centers[0] > t["aligned_share"].centers[-1]


def test_spacing_targets_run_boring_to_fun():
    t = levels.load("spacing")
    assert set(t) == {"edge_margin", "coverage", "gap_variety", "n_content"}
    assert t["edge_margin"].centers[0] > t["edge_margin"].centers[-1]  # generous -> tight
    assert t["coverage"].centers[0] < t["coverage"].centers[-1]  # empty -> filled


def test_color_targets_run_boring_to_fun():
    t = levels.load("color")
    assert set(t) == {"chroma", "colorfulness", "n_colors"}
    for measure in t.values():  # all three grow toward fun
        assert measure.centers[0] < measure.centers[-1]
