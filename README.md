# metagraph-watch

**For the subnet owner who sees nine of ten validators with the same weights and has to decide whether they are
copying or just running the same code.** Similarity cannot tell. Timing can help: metagraph-watch reads past weight
matrices from mainnet and shows who keeps publishing a vector somebody else has already abandoned.

Entry for the **2026 Bittensor Global Hackathon** (HackQuest), track **Developer Tools & Infrastructure**
(monitoring and analytics). [95-second video](https://youtu.be/s5vTtXSw50Y). Pitch and go-to-market: [PITCH.md](PITCH.md).

## What it found on mainnet

![Subnet 107: every vector uid 58 publishes shows up one column later on uid 43](docs/sn107-timeline.png)

**Subnet 107** ([full run](run-sn107.txt)): uid 43, with 17.4% of the stake that sets weights, changed its weights 23
times in 24 epochs. All 23 times the new vector was **identical** to the one seven other validators had published an
epoch earlier and had already replaced. The exact blocks of the last three:

| uid 58 sent | uid 58 public | uid 43 sent | uid 43 public |
|---|---|---|---|
| 9738912 | 9739080 | 9739404 (324 blocks after it was public) | 9739440 |
| 9739271 | 9739440 | 9739763 (323) | 9739800 |
| 9739636 | 9739800 | 9740124 (324) | 9740160 |

A validator that scores honestly but always finishes a round late would leave the same trace. Only the subnet owner
can tell the two apart, and this table is what to ask the operator about.

**Subnet 5** ([full run](run-sn5.txt)) stays just under the line: uid 245 published uid 211's old vector, identical
over 245 miners, in 18 of 23 changes (78%, the rule asks for 80%), and in the last three it sent its weights 4 or 5
blocks after that vector became public. The tool prints the count and does not call it `follows`.

**Subnet 118** also stays under it: uids 28, 34, 72 and 187 did the same in 12 of 17 changes.

Subnets 5 and 107 have commit-reveal on, with a reveal period of one epoch. Commit-reveal does not stop copying, it
makes the copy late, and that delay is what the timing check looks for.

**Survey of mainnet.** Being measured again with the stricter rule described below; the previous numbers were withdrawn.

**Correction, 17 Dec 2026.** The first version of the timing check accepted a vector that was 0.999 similar to the
old one. On subnets where weights decay by rank, honest validators are that close to each other, so the check was too
easy to trip: it named 7 validators on subnets 5, 107 and 118. It now asks for the identical vector. Of those 7, only
uid 43 on subnet 107 is still flagged.

**Subnet 1** is the other case: 9 of 10 validators look like copies by similarity ([run](run-sn1.txt)), and the
timing check answers `too-few-moves` for all of them ([run](run-sn1-lag.txt)). Nobody should be accused on that.

## Run it

Needs [uv](https://docs.astral.sh/uv/). No key, wallet or node.

```bash
git clone https://github.com/DesignMaster-Solutions/metagraph-watch && cd metagraph-watch
uv run --no-project --python 3.12 --with bittensor python watch.py 107 --lag 24             # who moved first
uv run --no-project --python 3.12 --with bittensor python watch.py 107 --lag 24 --when 43   # exact blocks
uv run --no-project --python 3.12 --with bittensor python watch.py 1                        # similarity now
uv run --no-project --with pytest python -m pytest -q tests                                 # unit tests, offline
```

Add `--json` for machine-readable output and `--step N` to change the blocks between snapshots (default: one reveal
period of the subnet).
Exit code is 1 when something is flagged, so it can run from cron or CI.

## How it decides

**Similarity** (default): cosine similarity between weight vectors. `possible-copy` at 0.999 or more with any other
validator, `outlier` below 0.5 against the median.

**Timing** (`--lag N`): a *move* is a validator publishing a vector that differs from its own previous one. A move is
*late* when the new vector is identical to what another validator had one snapshot earlier **and that validator has already
moved on**. The second half matters: without it, honest validators on a slower clock would be accused (on subnet 80
it would have accused validators that were only updating at a different hour).

**Exact blocks** (`--when UID`, with `--lag`): for the last three late moves of one validator, the block where each side
sent the vector and the block where it became public. Works for subnets with a reveal period of one epoch.

| Verdict | Meaning |
|---|---|
| `follows` | at least 3 late moves, 80% of all its moves, and the leader does not follow back |
| `own-timing` | moves, but not consistently behind one leader |
| `too-few-moves` | fewer than 3 moves in the window: no evidence either way |

## Limits (read before acting on a flag)

- `follows` is evidence, not proof. An honest validator whose data arrives one reveal period late would look the same.
  Ask the operator before you act.
- A copier that adds noise to the vector is not caught by the timing check, which asks for an identical one.
- A copier fast enough to publish the leader's *current* vector is not caught by the timing check.
- Snapshots are sampled. A change made and undone between two of them is not seen.
- Validators are tracked by uid. A uid that changed hands inside the window mixes two histories.
- Stake share counts only the validators that set weights, in subnet alpha, at the head of the chain.

## Disclosure

New project. First commit on 10 Dec 2026, inside the hackathon window, no code from earlier work. Built with AI
coding assistants. MIT license.
