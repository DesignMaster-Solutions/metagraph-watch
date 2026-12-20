"""Survey: run the similarity check and the lag check over many subnets, one JSON line each.

    uv run --no-project --python 3.12 --with bittensor python survey.py 1-128 [END_BLOCK] > survey.jsonl
"""
import collections
import json
import sys

from watch import analyze, connect, fetch_history, lead_lag, patient, same_vector

EPOCHS = 24


def tape(snaps, uids):
    """Which vector each uid showed in each snapshot, as small numbers: equal numbers are identical vectors."""
    known, rows = [], {u: [] for u in uids}
    for snap in snaps:
        for u in uids:
            w = snap.get(u)
            if not w:
                rows[u].append(None)
                continue
            hit = next((n for n, k in enumerate(known) if same_vector(w, k)), None)
            if hit is None:
                known.append(w)
                hit = len(known) - 1
            rows[u].append(hit)
    return [{"uid": u, "vectors": rows[u]} for u in uids]


def summary(netuid, blocks, snaps, neurons=()):
    lag = lead_lag(snaps)
    follows = [r for r in lag if r["verdict"] == "follows"]
    hotkeys = {n.uid: n.hotkey for n in neurons}
    stake = {n.uid: float(n.total_stake.alpha) for n in neurons}
    total = sum(stake.get(r["validator"], 0.0) for r in lag)
    for r in follows:
        r["hotkey"] = hotkeys.get(r["validator"])
        r["stake_share"] = round(stake.get(r["validator"], 0.0) / total, 4) if total else None
    shown = list(dict.fromkeys([r["leader"] for r in follows] + [r["validator"] for r in follows]))
    return {"netuid": netuid, "blocks": [blocks[0], blocks[-1]],
            "validators": len(analyze(snaps[-1])),
            "possible_copy": sum("possible-copy" in r["flags"] for r in analyze(snaps[-1])),
            "verdicts": dict(collections.Counter(r["verdict"] for r in lag)),
            "follows": follows, "tape": tape(snaps, shown)}


if __name__ == "__main__":
    netuids = [n for a in sys.argv[1].split(",") for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    sub = connect("archive")
    end = int(sys.argv[2]) if len(sys.argv) > 2 else sub.block  # same last block for every subnet, so a run can be repeated
    for netuid in netuids:
        try:
            neurons = patient(lambda: sub.at(end).neurons.neurons(netuid=netuid))
            row = summary(netuid, *fetch_history(sub, netuid, EPOCHS, end=end), neurons)
        except Exception as e:  # recorded, not hidden: the line says which subnet has no result
            row = {"netuid": netuid, "error": repr(e)[:200]}
        print(json.dumps(row), flush=True)
