"""Survey: run the similarity check and the lag check over many subnets, one JSON line each.

    uv run --no-project --python 3.12 --with bittensor python survey.py 1-128 [END_BLOCK] > survey.jsonl
"""
import collections
import json
import sys

from watch import analyze, connect, fetch_history, lead_lag

EPOCHS = 24


def summary(netuid, blocks, snaps):
    lag = lead_lag(snaps)
    return {"netuid": netuid, "blocks": [blocks[0], blocks[-1]],
            "validators": len(analyze(snaps[-1])),
            "possible_copy": sum("possible-copy" in r["flags"] for r in analyze(snaps[-1])),
            "verdicts": dict(collections.Counter(r["verdict"] for r in lag)),
            "follows": [r for r in lag if r["verdict"] == "follows"]}


if __name__ == "__main__":
    netuids = [n for a in sys.argv[1].split(",") for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    end = int(sys.argv[2]) if len(sys.argv) > 2 else None  # same last block for every subnet, so a run can be repeated
    sub = connect("archive")
    for netuid in netuids:
        try:
            row = summary(netuid, *fetch_history(sub, netuid, EPOCHS, end=end))
        except Exception as e:  # recorded, not hidden: the line says which subnet has no result
            row = {"netuid": netuid, "error": repr(e)[:200]}
        print(json.dumps(row), flush=True)
