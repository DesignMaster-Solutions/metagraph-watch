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
import time


def cosine(a: dict, b: dict) -> float:
    keys = a.keys() | b.keys()
    dot = sum(a.get(k, 0.0) * b.get(k, 0.0) for k in keys)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def same_vector(a: dict, b: dict) -> bool:
    """Identical weights, not similar ones: with rank-based weights, honest validators are above 0.999 of each other.

    Up to 5% of the miners may be missing on one side: when a uid is re-registered the chain zeroes its weight in
    every vector at once, so an exact copy taken before that stops matching on that one entry.
    """
    a, b = ({k: v for k, v in w.items() if v} for w in (a or {}, b or {}))
    common = a.keys() & b.keys()
    if not common or len(a.keys() ^ b.keys()) > 0.05 * max(len(a), len(b)):
        return False
    return cosine({k: a[k] for k in common}, {k: b[k] for k in common}) >= 1 - 1e-9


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


def lead_lag(snaps: list, min_moves: int = 3, min_ratio: float = 0.8) -> list:
    """Who moved first. `snaps` is a list of weight matrices, oldest first.

    A "move" is a validator publishing a vector that differs from its own previous one.
    The move is "late" for a leader when the new vector matches what that leader published
    one snapshot earlier AND the leader has already moved on. An honest twin, even one that
    updates on a slower clock, lands on the leader's current vector; a copier reading the
    chain lands on the previous one.
    """
    moves, late = {}, {}
    for prev, cur in zip(snaps, snaps[1:]):
        for v, w in cur.items():
            if not w or not prev.get(v):
                continue
            moves.setdefault(v, 0)
            if same_vector(prev[v], w):
                continue
            moves[v] += 1
            for o, ow in prev.items():
                if o != v and same_vector(w, ow) and not same_vector(w, cur.get(o)):
                    late[v, o] = late.get((v, o), 0) + 1
    rows = []
    for v, n in sorted(moves.items()):
        # Best leader: most late moves, then the one that follows v back the least.
        cands = [(c, -late.get((o, v), 0), o) for (f, o), c in late.items() if f == v]
        c, back, leader = max(cands) if cands else (0, 0, None)
        tied = sorted(o for n2, b2, o in cands if (n2, b2) == (c, back))
        if n < min_moves:
            verdict = "too-few-moves"
        elif c >= min_moves and c / n >= min_ratio and c > -back:
            verdict = "follows"
        else:
            verdict = "own-timing"
        rows.append({"validator": v, "moves": n, "late_moves": c, "leader": leader,
                     "tied_leaders": tied, "verdict": verdict})
    return rows


def connect(network: str):
    import bittensor as bt  # imported lazily so tests run without the SDK
    return bt.Subtensor(network=network)


def patient(read, tries: int = 30, wait: int = 20):
    """Run a historical read, waiting while the public archive node says our read budget is used up."""
    for left in range(tries - 1, -1, -1):
        try:
            return read()
        except Exception as e:  # the SDK does not export this error class, so match the node's own reason
            if "budget_exhausted" not in str(e) or not left:
                raise
            print("archive node is rate limiting, waiting...", file=sys.stderr)
            time.sleep(wait)


def fetch(sub, netuid: int) -> dict:
    return sub.weights.weights(netuid=netuid)


def fetch_history(sub, netuid: int, epochs: int, step: int = None, end: int = None) -> tuple:
    # A copier waits for the reveal, so its delay is one reveal period: sample at that pace.
    step = step or (sub.read("subnet_hyperparameters", netuid=netuid)["tempo"]
                    * (max(1, sub.read("reveal_period", netuid=netuid))
                       if sub.read("commit_reveal_enabled", netuid=netuid) else 1))
    head = end or sub.block
    blocks = [head - step * i for i in range(epochs - 1, -1, -1)]
    return blocks, [patient(lambda: sub.weights.weights(netuid=netuid, block=b)) for b in blocks]


def stakes(sub, netuid: int) -> dict:
    return {n.uid: float(n.total_stake.alpha) for n in sub.neurons.neurons(netuid=netuid)}


def first_block(test, lo: int, hi: int) -> int:
    """First block in (lo, hi] where `test` is true, given it is false at lo and true at hi."""
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if test(mid) else (mid, hi)
    return hi


def timeline(sub, netuid: int, uid: int, leader: int, blocks: list, snaps: list, last: int = 3) -> list:
    """Exact blocks behind the last late moves of `uid`: when each side sent the vector and when it became public."""
    def shows(who, vector):
        return lambda block: same_vector(patient(lambda: sub.weights.weights(netuid=netuid, block=block)).get(who), vector)

    def sent(who, public):  # last weight commit before the vector became public
        return next(n.last_update for n in patient(lambda: sub.at(public - 1).neurons.neurons(netuid=netuid))
                    if n.uid == who)

    rows = []
    for i in range(len(snaps) - 1, 1, -1):
        older, prev, cur = snaps[i - 2], snaps[i - 1], snaps[i]
        w = cur.get(uid)
        late = w and not same_vector(prev.get(uid), w) and same_vector(prev.get(leader), w) \
            and not same_vector(cur.get(leader), w)
        if not late or same_vector(older.get(leader), w):  # the leader published it before the window we hold
            continue
        lead = first_block(shows(leader, w), blocks[i - 2], blocks[i - 1])
        own = first_block(shows(uid, w), blocks[i - 1], blocks[i])
        rows.append({"leader_sent": sent(leader, lead), "leader_public": lead,
                     "follower_sent": sent(uid, own), "follower_public": own})
        if len(rows) == last:
            break
    return rows[::-1]


def print_timeline(uid, leader, rows):
    print(f"\nuid {uid} against uid {leader}, last {len(rows)} late moves, exact blocks (12 s each)")
    for r in rows:
        print(f"  uid {leader} sent {r['leader_sent']}, public {r['leader_public']}  |  uid {uid} sent "
              f"{r['follower_sent']} ({r['follower_sent'] - r['leader_public']:+d} from public), "
              f"public {r['follower_public']}")


def print_lag(netuid, network, blocks, rows, stake):
    total = sum(stake.get(r["validator"], 0.0) for r in rows)
    print(f"subnet {netuid} on {network}: {len(blocks)} snapshots, blocks {blocks[0]} to {blocks[-1]}")
    for r in rows:
        s = stake.get(r["validator"], 0.0)
        share = f"{s / total:.1%}" if total else "n/a"
        more = len(r["tied_leaders"]) - 1
        who = f"uid {r['leader']}" + (f" and {more} more" if more else "") if r["verdict"] == "follows" else "-"
        print(f"uid {r['validator']:>4}  stake {share:>6}  moves {r['moves']:>3}  late {r['late_moves']:>3}  "
              f"{r['verdict']:<13}  leader {who}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("netuid", type=int)
    p.add_argument("--network", help="finney (mainnet), archive or test; default finney, or archive with --lag")
    p.add_argument("--copy-threshold", type=float, default=0.999)
    p.add_argument("--lag", type=int, metavar="N", help="read N past snapshots and report who moved first")
    p.add_argument("--step", type=int, help="blocks between snapshots; default is one reveal period of the subnet")
    p.add_argument("--end", type=int, metavar="BLOCK", help="with --lag: last snapshot, to repeat a published run")
    p.add_argument("--when", type=int, metavar="UID",
                   help="with --lag: exact blocks of the last 3 late moves of this validator")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    if a.lag is not None and a.lag < 2:
        p.error("--lag needs at least 2 snapshots")
    if a.step is not None and a.step < 1:
        p.error("--step must be positive")
    if a.when is not None and not a.lag:
        p.error("--when needs --lag")
    network = a.network or ("archive" if a.lag else "finney")
    sub = connect(network)
    if a.lag:
        blocks, snaps = fetch_history(sub, a.netuid, a.lag, a.step, a.end)
        rows, stake = lead_lag(snaps), stakes(sub, a.netuid)
        row = next((r for r in rows if r["validator"] == a.when and r["leader"] is not None), None)
        if a.when is not None and not row:
            p.error(f"uid {a.when} has no late move in this window")
        if row and sub.read("commit_reveal_enabled", netuid=a.netuid) and sub.read("reveal_period", netuid=a.netuid) > 1:
            p.error("--when supports a reveal period of one epoch only: longer ones have several commits in flight")
        if row:
            row["timeline"] = timeline(sub, a.netuid, a.when, row["leader"], blocks, snaps)
        if a.json:
            json.dump([{**r, "stake": stake.get(r["validator"], 0.0)} for r in rows], sys.stdout, indent=2)
            print()
        else:
            print_lag(a.netuid, network, blocks, rows, stake)
            if row:
                print_timeline(a.when, row["leader"], row["timeline"])
        return 1 if any(r["verdict"] == "follows" for r in rows) else 0
    rows = analyze(fetch(sub, a.netuid), a.copy_threshold)
    if a.json:
        json.dump(rows, sys.stdout, indent=2)
        print()
    else:
        print(f"subnet {a.netuid} on {network}: {len(rows)} validators setting weights")
        for r in rows:
            print(f"uid {r['validator']:>4}  miners {r['miners']:>4}  closest uid {r['closest_peer']!s:>4} "
                  f"sim {r['peer_similarity']:.4f}  consensus {r['consensus_similarity']:.4f}  {' '.join(r['flags'])}")
    return 1 if any(r["flags"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
