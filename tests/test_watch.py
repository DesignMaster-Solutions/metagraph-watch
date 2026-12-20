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


class _Chain:
    """Epochs of 10 blocks. uid 1 sends at 5 and is shown at 10; uid 2 sends uid 1's old vector at 13, shown at 20."""

    def _weights(self, netuid, block):
        e = block // 10
        return {1: {100 + e: 1.0}, 2: {99 + e: 1.0}}

    def _neurons(self, block):
        from types import SimpleNamespace as N
        sent = lambda offset: (block - offset) // 10 * 10 + offset
        return [N(uid=1, last_update=sent(5)), N(uid=2, last_update=sent(3))]

    def __init__(self):
        from types import SimpleNamespace as N
        self.weights = N(weights=self._weights)
        self.at = lambda block: N(neurons=N(neurons=lambda netuid: self._neurons(block)))


def test_timeline_gives_exact_blocks_of_the_last_late_moves():
    from watch import timeline
    chain, blocks = _Chain(), [8, 18, 28, 38]
    snaps = [chain._weights(0, b) for b in blocks]
    assert timeline(chain, 0, 2, 1, blocks, snaps, last=1) == [
        {"leader_sent": 15, "leader_public": 20, "follower_sent": 23, "follower_public": 30}]
    assert len(timeline(chain, 0, 2, 1, blocks, snaps, last=9)) == 2  # the first late move has no known start
    assert timeline(chain, 0, 1, 2, blocks, snaps) == []  # the leader is never late


def test_near_but_not_identical_old_vector_is_not_following():
    # Rank-decay subnets: honest validators sit above 0.999 of each other without sharing a vector.
    base = {m: 0.995 ** m for m in range(200)}
    lead = [{**base, i: 0.3} for i in range(5)]
    near = [{**v, 150: v[150] * 1.02} for v in lead]
    snaps = [{1: lead[i + 1], 2: near[i]} for i in range(4)]
    assert cosine(near[0], lead[0]) > 0.999
    assert {r["validator"]: r["late_moves"] for r in lead_lag(snaps)} == {1: 0, 2: 0}
    snaps = [{1: lead[i + 1], 2: lead[i]} for i in range(4)]
    assert {r["validator"]: r["verdict"] for r in lead_lag(snaps)}[2] == "follows"


def test_miner_replaced_between_two_snapshots_does_not_hide_a_copy():
    # When a uid is re-registered the chain zeroes its weight in every vector at once (subnet 5, uid 171, 17 Dec 2026).
    lead = [{m: 1.0 + (m * (i + 3)) % 7 for m in range(100)} for i in range(6)]
    drop = lambda w, i: {m: v for m, v in w.items() if m != i}
    snaps = [{1: lead[i + 1], 2: drop(lead[i], i)} for i in range(5)]  # a different miner leaves every epoch
    assert {r["validator"]: r["verdict"] for r in lead_lag(snaps)} == {1: "own-timing", 2: "follows"}
    # the clearing itself is not a move by anybody
    assert [r["moves"] for r in lead_lag([{1: lead[0], 2: lead[0]}, {1: drop(lead[0], 5), 2: drop(lead[0], 5)}])] == [0, 0]


def test_short_vectors_with_a_different_miner_are_not_the_same():
    from watch import same_vector
    assert not same_vector({10: 1.0}, {10: 0.5, 11: 0.5})
    assert not same_vector({}, {})


def test_read_waits_when_the_public_node_is_out_of_budget_and_raises_anything_else(monkeypatch):
    import pytest
    import watch
    waits, answers = [], [RuntimeError("budget_exhausted"), RuntimeError("budget_exhausted"), {1: {2: 1.0}}]
    monkeypatch.setattr(watch.time, "sleep", waits.append)

    def call(result=answers):
        r = result.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    assert watch.patient(call) == {1: {2: 1.0}} and len(waits) == 2
    with pytest.raises(RuntimeError, match="no such subnet"):
        watch.patient(lambda: call([RuntimeError("no such subnet")]))
    with pytest.raises(RuntimeError, match="budget_exhausted"):  # gives up instead of waiting forever
        watch.patient(lambda: call([RuntimeError("budget_exhausted")]))


def test_survey_tape_gives_the_copier_the_number_the_leader_had_before():
    from survey import tape
    snaps = _series({1: 10, 2: 9}, {1: 11, 2: 10}, {1: 12, 2: 11})
    assert tape(snaps, [1, 2, 3]) == [{"uid": 1, "vectors": [0, 2, 3]}, {"uid": 2, "vectors": [1, 0, 2]},
                                      {"uid": 3, "vectors": [None] * 3}]


def test_site_counts_a_hotkey_only_in_windows_where_the_subnet_was_read():
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "docs"))
    from build import join

    def row(end, *hotkeys):
        return {"netuid": 7, "blocks": [end - 9, end], "validators": 3, "possible_copy": 0, "tape": [],
                "follows": [{"validator": 4, "hotkey": h} for h in hotkeys]}
    got = join({100: [row(100, "old")], 200: [{"netuid": 7, "error": "x"}], 300: [row(300, "new", "old")]})
    # uid 4 changed hands: the new hotkey must not inherit the old one's record, and the failed window counts for nobody
    assert [(f["hotkey"], f["seen"], f["of"]) for f in got["subnets"][0]["follows"]] == [("new", 1, 2), ("old", 2, 2)]
    assert got["windows"][1] == {"end": 200, "read": 0, "failed": 1}


def test_site_does_not_count_a_reading_that_shares_blocks_with_a_newer_one():
    from build import join

    def row(first, last):
        return {"netuid": 7, "blocks": [first, last], "validators": 3, "possible_copy": 0, "tape": [],
                "follows": [{"validator": 4, "hotkey": "h"}]}
    got = join({100: [row(50, 100)], 200: [row(120, 200)], 300: [row(150, 300)]})
    assert [(f["seen"], f["of"]) for f in got["subnets"][0]["follows"]] == [(2, 2)]
