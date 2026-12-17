# metagraph-watch

**For the subnet owner who sees nine of ten validators with the same weights and has to decide whether they are
copying or just running the same code.** Similarity cannot tell. Timing can help: metagraph-watch reads past weight
matrices from mainnet and shows who keeps publishing a vector somebody else has already abandoned.

Entry for the **2026 Bittensor Global Hackathon** (HackQuest), track **Developer Tools & Infrastructure**
(monitoring and analytics). [95-second video](https://youtu.be/s5vTtXSw50Y). Pitch and go-to-market: [PITCH.md](PITCH.md).

## What it found on mainnet

**Survey of mainnet** ([data, one line per subnet](survey.jsonl), 17 Dec 2026, 24 reveal periods each): 98 subnets
with two or more validators were measured. Of the 853 validators setting weights there, **745 (87%) look like copies
by similarity. Only 7 show a consistent delay**, on subnets 5, 107 and 118. For most of the others the chain has too
few weight changes to say anything, and the tool says so instead of accusing them.

Not covered: 3 subnets with fewer than two validators (3, 57, 79), and 27 where the public archive node refused more
historical reads. Those rows carry the error in the data file.

![Subnet 5: each vector published by uid 211 shows up one column later on uids 1, 22 and 58](docs/sn5-timeline.png)

**Subnet 5** ([full run](run-sn5.txt)): uids 1, 22 and 58 changed their weights 21 times in 24 epochs, and 19 times
the new vector was the one uid 211 had an epoch earlier and had already replaced. Uid 81 runs two epochs behind 211.
The pattern holds with snapshots six times closer ([run](run-sn5-fine.txt)).

**Subnet 107** ([full run](run-sn107.txt)): uid 43, with 18.4% of the stake that sets weights, was one epoch behind a
group of six validators in 23 of 23 changes.

Both subnets have commit-reveal on, with a reveal period of one epoch. Commit-reveal does not stop copying, it
makes the copy late, so a copier there has to wait exactly one epoch. That is the delay measured above, and it is why
the tool samples once per reveal period.

**Subnet 1** is the other case: 9 of 10 validators look like copies by similarity ([run](run-sn1.txt)), and the
timing check answers `too-few-moves` for all of them ([run](run-sn1-lag.txt)). Nobody should be accused on that.

## Run it

Needs [uv](https://docs.astral.sh/uv/). No key, wallet or node.

```bash
git clone https://github.com/DesignMaster-Solutions/metagraph-watch && cd metagraph-watch
uv run --no-project --python 3.12 --with bittensor python watch.py 5 --lag 24   # who moved first
uv run --no-project --python 3.12 --with bittensor python watch.py 1            # similarity now
uv run --no-project --with pytest python -m pytest -q tests                     # unit tests, offline
```

Add `--json` for machine-readable output and `--step N` to change the blocks between snapshots (default: one reveal
period of the subnet).
Exit code is 1 when something is flagged, so it can run from cron or CI.

## How it decides

**Similarity** (default): cosine similarity between weight vectors. `possible-copy` at 0.999 or more with any other
validator, `outlier` below 0.5 against the median.

**Timing** (`--lag N`): a *move* is a validator publishing a vector that differs from its own previous one. A move is
*late* when the new vector matches what another validator had one snapshot earlier **and that validator has already
moved on**. The second half matters: without it, honest validators on a slower clock would be accused (on subnet 80
it would have accused validators that were only updating at a different hour).

| Verdict | Meaning |
|---|---|
| `follows` | at least 3 late moves, 80% of all its moves, and the leader does not follow back |
| `own-timing` | moves, but not consistently behind one leader |
| `too-few-moves` | fewer than 3 moves in the window: no evidence either way |

## Limits (read before acting on a flag)

- `follows` is evidence, not proof. An honest validator whose data arrives one reveal period late would look the same.
  Ask the operator before you act.
- A copier fast enough to publish the leader's *current* vector is not caught by the timing check.
- Snapshots are sampled. A change made and undone between two of them is not seen.
- Validators are tracked by uid. A uid that changed hands inside the window mixes two histories.
- Stake share counts only the validators that set weights, in subnet alpha, at the head of the chain.

## Disclosure

New project. First commit on 10 Dec 2026, inside the hackathon window, no code from earlier work. Built with AI
coding assistants. MIT license.
