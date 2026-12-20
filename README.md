# metagraph-watch

**For the subnet owner who sees nine of ten validators with the same weights and has to decide whether they are
copying or just running the same code.** Similarity cannot tell. Timing can help: metagraph-watch reads past weight
matrices from mainnet and shows who keeps publishing a vector somebody else has already abandoned.

**[Open the live page](https://designmaster-solutions.github.io/metagraph-watch/)**, type a subnet number, see who is behind. No install.

Entry for the **2026 Bittensor Global Hackathon** (HackQuest), track **Developer Tools & Infrastructure**
(monitoring and analytics). [109-second video](https://youtu.be/d4ytn9gGTe0). Pitch and go-to-market: [PITCH.md](PITCH.md).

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
can tell the two apart, and this table is what to ask the operator about. On Minos every honest validator should
produce the same vector for the same round, so one round behind is a plausible innocent reading; we asked the subnet
owner ([issue](https://github.com/minos-protocol/minos_subnet/issues/45)).

**Subnet 5** ([full run](run-sn5.txt)): uids 1, 22, 58 and 245 changed their weights 23 times each, and all 23 times
published the vector uid 211 had already replaced. Uid 213 did it in 6 of 6. In the last three changes uid 245 sent its
weights 4 or 5 blocks after that vector became public. We asked the subnet owner what it means
([issue](https://github.com/hone-subnet-org/hone-subnet/issues/31)).

**Subnet 118** ([full run](run-sn118.txt)) stays under the line: uids 28, 34, 72 and 187 did the same in 12 of 17
changes (71%, the rule asks for 80%). The tool prints the count and does not call it `follows`.

Subnets 5 and 107 have commit-reveal on, with a reveal period of one epoch. Commit-reveal does not stop copying, it
makes the copy late, and that delay is what the timing check looks for.

**Survey of mainnet, read three times.** All 128 subnets, 24 reveal periods each.

| Window ends at block | Subnets read | Flagged `follows` |
|---|---|---|
| [9731749](survey/window2-end9731749.jsonl) | the 27 flagged in the next one | 73 validators |
| [9740389](survey/window1-end9740389.jsonl) | 128 | 79 validators on 27 subnets |
| [9763292](survey/window-end9763292.jsonl) (20 Dec 2026) | 128 | 88 validators on 29 subnets |

**39 cases (one hotkey on one subnet) across 15 subnets were flagged in all three, in windows that share no block.** Two corrections to what this page
said before. It counted 69 validators in the first two windows by uid, but on subnet 2 uid 64 changed owner in between.
It also called those windows separate, and on five subnets with long reveal periods (2, 18, 19, 48 and 54) they overlap.
The survey now records the hotkey, so a new owner does not inherit the old one's record, and a window that shares blocks
with a newer one is not counted as another reading.

**One hotkey explains a lot of it.** The 88 flags of the reading at block 9763292 belong to 43 hotkeys, and
`5E2LP6EnZ54m3wS8s1yPvD5c3xo71kQroBw7aUVK32TKeZ5u` alone is behind on 20 of the 29 subnets, uid 43 on subnet 107 among
them. It set weights on 120 subnets that day, so it was not flagged on the other 100. The next two hotkeys are behind on
11 of 80 and 7 of 49. A per-subnet check cannot show this. Cases near the 80% line move with the window: read again 45 blocks later
([data](survey/window-end9763337.jsonl)), the count was 46 hotkeys on 30 subnets and 19 subnets for that hotkey. It is
still a timing pattern, and the operator is the one to ask.

From here on a [GitHub Action](.github/workflows/watch.yml) reads
all of mainnet every other day, and the [live page](https://designmaster-solutions.github.io/metagraph-watch/) shows
the newest reading.

A flag that repeats is a stable timing pattern, not proof of copying: where the subnet makes every honest validator compute the same vector (Minos above), a validator
that is always one round late looks the same. It is the list of questions for each owner, not a list of cheaters.

**Correction, 17 Dec 2026.** The first version of the timing check accepted a vector that was 0.999 similar to the old
one. Where weights decay by rank, honest validators are that close to each other, so the check was too easy to trip. It
now asks for the identical vector. Of the 7 validators first named, uid 81 on subnet 5 and uid 92 on subnet 118 are no
longer flagged; uids 1, 22, 58 and 213 on subnet 5 and uid 43 on subnet 107 still are, and uid 245 on subnet 5 is new.
For 14 minutes that day this page said only uid 43 was left. That was wrong too: when a miner's uid is re-registered,
the chain clears its weight in every vector at once, and the strict comparison missed copies made across that moment.

**Subnet 1** is the other case: 9 of 10 validators look like copies by similarity ([run](run-sn1.txt)). Over 24 epochs
those nine changed their weights 18 to 21 times each, and none of them trails one leader in 80% of the changes
([run](run-sn1-lag.txt)). Nobody should be accused on that. That was 17 Dec. On 20 Dec uid 138 did cross
the line there, with 18 late changes out of 22.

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
period of the subnet). `--end BLOCK` repeats a published run on the same window. The public archive node limits how much
history one address can read: when that happens the tool says so, waits and goes on.
Exit code is 1 when something is flagged, so it can run from cron or CI.

## How it decides

**Similarity** (default): cosine similarity between weight vectors. `possible-copy` at 0.999 or more with any other
validator, `outlier` below 0.5 against the median.

**Timing** (`--lag N`): a *move* is a validator publishing a vector that differs from its own previous one. A move is
*late* when the new vector is identical, over the miners both have, to what another validator had one snapshot earlier **and that validator has already
moved on**. Up to 5% of the miners may be missing on one side, because a re-registered uid loses its weight in every
vector at once. The second half matters: without it, honest validators on a slower clock would be accused (on subnet 80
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
- Inside one window validators are tracked by uid, so a uid that changed hands there mixes two histories. Between
  windows they are matched by hotkey.
- Stake share counts only the validators that set weights, in subnet alpha, at the head of the chain.

## Disclosure

New project. First commit on 10 Dec 2026, inside the hackathon window, no code from earlier work. Built with AI
coding assistants. MIT license.
