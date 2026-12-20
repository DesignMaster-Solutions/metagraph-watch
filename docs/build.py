"""Joins every survey/window*-end<BLOCK>.jsonl into docs/data.json, which docs/index.html reads.

    python docs/build.py
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def join(windows):
    """`windows` is {end_block: rows}. The newest is shown; the others say how often a hotkey was flagged."""
    ends = sorted(windows)
    latest = ends[-1]
    read = {e: {r["netuid"] for r in windows[e] if "error" not in r} for e in ends}
    flagged = {(e, r["netuid"], f["hotkey"]) for e in ends for r in windows[e] for f in r.get("follows", [])}
    subnets = []
    for r in sorted(windows[latest], key=lambda r: r["netuid"]):
        if "error" in r:
            subnets.append({"netuid": r["netuid"], "error": True})
            continue
        of, start = [latest], r["blocks"][0]
        for e in reversed(ends[:-1]):  # subnets with long reveal periods overlap: shared blocks are not a second reading
            old = next((x for x in windows[e] if x["netuid"] == r["netuid"] and "error" not in x), None)
            if old and old["blocks"][1] < start:
                of.append(e)
                start = old["blocks"][0]
        follows = [{**f, "seen": sum((e, r["netuid"], f["hotkey"]) in flagged for e in of), "of": len(of)}
                   for f in r["follows"]]
        subnets.append({k: r[k] for k in ("netuid", "blocks", "validators", "possible_copy", "tape")} | {"follows": follows})
    return {"end": latest, "windows": [{"end": e, "read": len(read[e]), "failed": len(windows[e]) - len(read[e])} for e in ends],
            "subnets": subnets}


if __name__ == "__main__":
    files = {int(re.search(r"end(\d+)", f.name)[1]): f for f in (ROOT / "survey").glob("window*-end*.jsonl")}
    data = join({e: [json.loads(line) for line in f.read_text().splitlines()] for e, f in files.items()})
    (ROOT / "docs/data.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(data["windows"])
