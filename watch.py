"""metagraph-watch: flag validators whose weight vectors look copied.

Reads the on-chain weight matrix of a subnet (validator uid -> {miner uid: weight})
and reports, for each validator, how close its vector is to (a) every other validator
and (b) the median consensus. Near-identical vectors from different validators are the
classic weight-copying signal; a validator far from everyone may be broken or stale.
"""
import argparse
import json
import math
import statistics
import sys


def cosine(a: dict, b: dict) -> float:
    keys = a.keys() | b.keys()
    dot = sum(a.get(k, 0.0) * b.get(k, 0.0) for k in keys)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def consensus(weights: dict) -> dict:
    miners = set().union(*(w.keys() for w in weights.values())) if weights else set()
    return {m: statistics.median(w.get(m, 0.0) for w in weights.values()) for m in miners}


def analyze(weights: dict, copy_threshold: float = 0.999, outlier_threshold: float = 0.5) -> list:
    weights = {v: w for v, w in weights.items() if w}
    cons = consensus(weights)
    rows = []
    for v, w in sorted(weights.items()):
        peers = [(o, cosine(w, ow)) for o, ow in weights.items() if o != v]
        twin, twin_sim = max(peers, key=lambda p: p[1]) if peers else (None, 0.0)
        to_cons = cosine(w, cons)
        flags = []
        if twin is not None and twin_sim >= copy_threshold:
            flags.append("possible-copy")
        if to_cons < outlier_threshold:
            flags.append("outlier")
        rows.append({"validator": v, "miners": len(w), "closest_peer": twin,
                     "peer_similarity": round(twin_sim, 6), "consensus_similarity": round(to_cons, 6),
                     "flags": flags})
    return rows


def fetch(netuid: int, network: str) -> dict:
    import bittensor as bt  # imported lazily so tests run without the SDK
    return bt.Subtensor(network=network).weights.weights(netuid=netuid)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("netuid", type=int)
    p.add_argument("--network", default="finney", help="finney (mainnet) or test")
    p.add_argument("--copy-threshold", type=float, default=0.999)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    rows = analyze(fetch(a.netuid, a.network), a.copy_threshold)
    if a.json:
        json.dump(rows, sys.stdout, indent=2)
        print()
    else:
        print(f"subnet {a.netuid} on {a.network}: {len(rows)} validators setting weights")
        for r in rows:
            print(f"uid {r['validator']:>4}  miners {r['miners']:>4}  closest uid {r['closest_peer']!s:>4} "
                  f"sim {r['peer_similarity']:.4f}  consensus {r['consensus_similarity']:.4f}  {' '.join(r['flags'])}")
    return 1 if any(r["flags"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
