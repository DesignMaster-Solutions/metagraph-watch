# metagraph-watch: short pitch

**Who it is for.** A subnet owner opens their weight matrix and sees nine of ten validators with almost the
same vector. Are nine people copying one, or are nine honest validators running the same scoring code? Acting on
the wrong answer costs money either way: accuse honest validators and they leave; ignore a copier and it keeps
earning dividends for work it did not do.

**What it does.** Similarity alone cannot answer that, so metagraph-watch also looks at time. It reads past
weight matrices from a Bittensor archive node and asks, for every change a validator made, whether the new vector
is one that somebody else had already published and already abandoned. Honest twins land on the current vector.
A copier that reads the chain lands on the old one.

**What is different.** The output is a verdict with its evidence (moves, late moves, leader, share of stake), and
it says "too few moves" when the chain does not contain enough evidence. No key, wallet or node of your own is needed.
Exit code 1 makes it an alert in cron or CI.

## Go-to-market

| Step | Who | How we reach them | What they get |
|---|---|---|---|
| 1 | Subnet owners | [Public page](https://designmaster-solutions.github.io/metagraph-watch/) with every subnet, a link per netuid to send to its owner, and an open-source CLI to repeat the reading | Free check, nothing to install |
| 2 | Validators and delegators | The same report seen from the stake side: is the validator I delegate to doing its own work? | Free, read-only |
| 3 | Owners who want it watched | Hosted run every epoch with alert to Discord or e-mail, and history kept | Paid, monthly, per subnet |

**Revenue.** The CLI stays free and open source. The hosted watch is the paid product. The price is not set:
the first step is to run it free for a few owners and learn what an alert is worth to them.

**Cost to run.** One check reads 24 snapshots plus the neuron list. There is no GPU and no chain of our own, so
cost grows with the number of subnets watched.

**Does it need TAO emissions?** No. It is a tool beside the subnets, not a subnet, so it does not depend on emissions.

## Where it stands today

Built: similarity check, lag check, stake share, JSON output, exact blocks of each late change, unit tests that run offline.
Also live: [a public page](https://designmaster-solutions.github.io/metagraph-watch/) where anyone types a subnet number. A GitHub
Action reads all of mainnet again every other day and the page counts in how many readings each hotkey was flagged.
Not built: alerts, per-epoch reading, billing. No customers yet.

## Roadmap

1. Alert webhook when a new hotkey is flagged on a subnet.
2. Reading every epoch for the first owners who ask for it.
3. Follow hotkeys inside one window too. Between readings the page already does.

Team: Alan De Bortolo, Design Master Solutions LLC.
