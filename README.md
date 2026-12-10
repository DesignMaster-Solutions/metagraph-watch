# metagraph-watch

Monitoring tool for Bittensor subnet owners and validators: reads a subnet's on-chain
weight matrix and flags validators whose weight vectors look copied, plus validators
that drift away from consensus.

Entry for the **2026 Bittensor Global Hackathon** (HackQuest), track **Developer Tools &
Infrastructure** (monitoring and analytics).

## Disclosure

New project. First commit on 10 Dec 2026, inside the hackathon window (27 Nov 2026 to
12 Jan 2027). No code from earlier work. Built with AI coding assistants.

## What works today

```bash
uv run --no-project --python 3.12 --with bittensor python watch.py 1          # mainnet (finney), subnet 1
uv run --no-project --python 3.12 --with bittensor python watch.py 1 --json   # machine-readable
uv run --no-project --with pytest python -m pytest -q tests                   # unit tests, no network
```

For each validator it prints the closest other validator (cosine similarity of weight
vectors), the similarity to the median consensus, and two flags:

- `possible-copy`: another validator's vector is at least 0.999 similar (`--copy-threshold`).
- `outlier`: similarity to consensus below 0.5 (broken, stale or adversarial scoring).

Exit code is 1 when any validator is flagged, so it can run from cron or CI.

Real run on subnet 1, 10 Dec 2026: 10 validators set weights, 9 of them within 0.9998 of
another validator (`run-sn1.txt`).

## Limits (read before trusting a flag)

High similarity is a signal, not proof. Honest validators that run the same deterministic
scoring also converge. Telling a copier from an honest twin needs timing: who set the
vector first, and whether one validator always follows another by a fixed lag. That is
the next milestone.

## Roadmap inside the hackathon

1. Lag analysis over a block range: for each near-identical pair, which side set weights first.
2. Stake context (validator stake and vtrust) so a flag shows how much emission is at risk.
3. Testnet walkthrough: run against a testnet subnet and document it for subnet owners.
4. HackQuest submission. Demo video (70 s, real subnet 1 run): https://youtu.be/Zds9lTGyalE
