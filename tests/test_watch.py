import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from watch import analyze, cosine, lead_lag


def test_identical_vectors_flagged_as_copy():
    w = {1: {10: 0.5, 11: 0.5}, 2: {10: 0.5, 11: 0.5}, 3: {10: 0.9, 12: 0.1}}
    rows = {r["validator"]: r for r in analyze(w)}
    assert "possible-copy" in rows[1]["flags"] and rows[1]["closest_peer"] == 2
    assert "possible-copy" not in rows[3]["flags"]


def test_disjoint_validator_is_outlier():
    w = {1: {10: 1.0}, 2: {10: 1.0}, 3: {99: 1.0}}
    rows = {r["validator"]: r for r in analyze(w)}
    assert "outlier" in rows[3]["flags"]


def test_empty_vectors_ignored_and_cosine_zero_safe():
    assert cosine({}, {1: 1.0}) == 0.0
    assert [r["validator"] for r in analyze({1: {}, 2: {5: 1.0}})] == [2]


def _series(*vectors):
    """Each vector is a miner uid that gets the full weight, so any change is a clear move."""
    return [{v: {m: 1.0} for v, m in step.items()} for step in vectors]


def test_copier_one_snapshot_behind_is_named_with_its_leader():
    rows = {r["validator"]: r for r in lead_lag(_series(
        {1: 10, 2: 9}, {1: 11, 2: 10}, {1: 12, 2: 11}, {1: 13, 2: 12}))}
    assert rows[2] == {"validator": 2, "moves": 3, "late_moves": 3, "leader": 1, "tied_leaders": [1], "verdict": "follows"}
    assert rows[1]["verdict"] == "own-timing"


def test_honest_twins_moving_together_are_not_followers():
    snaps = _series({1: 10, 2: 10}, {1: 11, 2: 11}, {1: 12, 2: 12}, {1: 13, 2: 13})
    assert analyze(snaps[-1])[0]["flags"] == ["possible-copy"]  # similarity alone accuses them
    assert {r["verdict"] for r in lead_lag(snaps)} == {"own-timing"}


def test_still_weights_give_no_verdict():
    assert {r["verdict"] for r in lead_lag(_series(*[{1: 10, 2: 10}] * 5))} == {"too-few-moves"}


def test_two_validators_oscillating_do_not_accuse_each_other():
    snaps = _series(*[{1: 10 + i % 2, 2: 10 + (i + 1) % 2} for i in range(6)])
    assert {r["verdict"] for r in lead_lag(snaps)} == {"own-timing"}


def test_honest_twin_that_updates_one_snapshot_later_is_not_accused():
    # 2 reaches the same vector a snapshot after 1, but it is still what 1 publishes: no stale copy.
    snaps = _series({1: 10, 2: 10}, {1: 11, 2: 10}, {1: 11, 2: 11}, {1: 12, 2: 11}, {1: 12, 2: 12},
                    {1: 13, 2: 12}, {1: 13, 2: 13})
    assert {r["verdict"] for r in lead_lag(snaps)} == {"own-timing"}


def test_survey_line_counts_both_checks():
    from survey import summary
    snaps = _series({1: 10, 2: 9}, {1: 11, 2: 10}, {1: 12, 2: 11}, {1: 13, 2: 12})
    row = summary(7, [1, 2, 3, 4], snaps)
    assert (row["validators"], row["possible_copy"], row["verdicts"]) == (2, 0, {"own-timing": 1, "follows": 1})
    assert row["follows"][0]["leader"] == 1


def test_leader_tied_with_a_group_is_reported_as_a_group():
    snaps = _series({1: 10, 2: 10, 3: 10, 4: 9}, {1: 11, 2: 11, 3: 11, 4: 10},
                    {1: 12, 2: 12, 3: 12, 4: 11}, {1: 13, 2: 13, 3: 13, 4: 12})
    row = {r["validator"]: r for r in lead_lag(snaps)}[4]
    assert row["verdict"] == "follows" and row["leader"] == 3 and row["tied_leaders"] == [1, 2, 3]
