import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from watch import analyze, cosine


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
