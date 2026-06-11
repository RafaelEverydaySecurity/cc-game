# cc-game — Credit Card Network Simulation

A FastAPI simulation of a real card payment network. Every API call moves money through the same five-agent pipeline that processes your credit card at a coffee shop: Consumer → Merchant → Acquirer → Network → Issuer.

---

## What is this?

`cc-game` is a self-contained in-memory game that teaches payment infrastructure by letting you operate it. You authorize transactions, capture and void them, run clearing batches, trigger settlement, open disputes, and adjudicate chargebacks — all through a REST API. A scoring system tracks how well you run the network.

There is no database. There is no frontend. The entire payment network lives in memory and resets when you restart the server.

---

## What you will learn

- How authorization holds work (and why `available_credit` drops before you're charged)
- The difference between authorization, capture, clearing, and settlement
- What interchange fees are, how they vary by MCC, and who keeps them
- How the Merchant Discount Rate (MDR) is calculated under interchange-plus pricing
- Why chargeback ratios matter to merchants
- How provisional credits work when a consumer opens a dispute
- How random events (fraud spikes, network congestion, chargebacks) affect a real network

---

## Tech stack

- **Python 3.12** — runtime
- **FastAPI** — API framework, auto-docs at `/docs`
- **Pydantic v2** — data models and input validation
- **Uvicorn** — ASGI server
- No database, no cache, no external services

---

## How to install

```powershell
cd C:\EverydaySec\cc-game
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## How to play

**Start the server:**
```powershell
uvicorn main:app --reload
```

**Open the interactive docs:**
```
http://localhost:8000/docs
```

**Run the guided demo** (requires server running):
```powershell
powershell -ExecutionPolicy Bypass -File demo.ps1
```

**Basic flow:**

1. `POST /game/start` — seed the network (or use `/game/reset` to wipe and reseed)
2. `POST /transactions/authorize` — authorize a purchase
3. `POST /transactions/{txn_id}/capture` — capture the hold
4. `POST /transactions/clear` — batch-clear all captured transactions
5. `POST /transactions/settle` — settle with merchants and calculate fees
6. `POST /disputes/{txn_id}` — open a consumer dispute on a settled transaction
7. `GET /game/stats` — check your score and network health

---

## API reference

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Server health check |
| POST | `/game/start` | Wipe state and start a new game |
| POST | `/game/reset` | Same as start |
| GET | `/game/state` | Full snapshot of all agents and transactions |
| GET | `/game/score` | Current score, rank, and transaction stats |
| GET | `/game/stats` | Detailed fee and volume breakdown |
| GET | `/game/state/consumers` | Consumer accounts and available credit |
| GET | `/game/state/merchants` | Merchant accounts, batch status, chargeback ratios |
| GET | `/game/state/issuer` | Issuer accounts and open authorization holds |
| GET | `/game/events/log` | All random events that have fired |
| POST | `/game/leaderboard/submit` | Submit your score to the leaderboard |
| GET | `/game/leaderboard` | Top 10 leaderboard entries |
| POST | `/game/loop/run` | Auto-run N rounds of transactions |
| POST | `/transactions/authorize` | Authorize a payment |
| POST | `/transactions/{txn_id}/capture` | Capture an authorized hold |
| POST | `/transactions/{txn_id}/void` | Void an authorized hold |
| POST | `/transactions/clear` | Batch-clear all captured transactions |
| POST | `/transactions/settle` | Settle cleared transactions with merchants |
| POST | `/disputes/{txn_id}` | Open a dispute on a settled transaction |
| GET | `/disputes` | List all disputes |
| GET | `/disputes/{dispute_id}` | Get a single dispute |
| POST | `/disputes/{dispute_id}/respond` | Merchant accepts or contests the dispute |
| POST | `/disputes/{dispute_id}/adjudicate` | Adjudicate a contested dispute |

---

## Ranks

| Score | Rank |
|-------|------|
| < 0 | Flagged Account |
| 0–49 | Junior Analyst |
| 50–149 | Payment Processor |
| 150–299 | Senior Analyst |
| 300–499 | Risk Manager |
| 500+ | Chief Payments Officer |

---

## Random events

Twelve events can fire during the payment lifecycle. Each has a fixed probability and point impact.

| Phase | Event | Points |
|-------|-------|--------|
| Authorize | `fraud_spike` — high-risk transaction detected | −10 |
| Authorize | `suspicious_activity` — velocity check triggered | −5 |
| Authorize | `network_congestion` — routing delayed | −3 |
| Authorize | `premium_approval` — smooth approval on large transaction | +5 |
| Capture | `quick_capture` — captured within 60 seconds | +3 |
| Capture | `late_capture` — captured after 24 hours | −2 |
| Clear | `batch_bonus` — batch cleared with 5+ transactions | +8 |
| Clear | `partial_batch` — batch had unresolved transactions | −4 |
| Settlement | `perfect_settlement` — all transactions settled cleanly | +15 |
| Settlement | `settlement_delay` — processing took longer than expected | −5 |
| Settlement | `high_interchange` — MCC earned elevated interchange | +7 |
| Settlement | `chargeback_warning` — merchant chargeback ratio approaching threshold | −10 |

---

## Seeded test data

The following entities are seeded on every start/reset:

**Consumers**
- `CON-001` — Jane Doe — token `4111110000001001` — $5,000 limit
- `CON-002` — Bob Smith — token `4222220000001002` — $2,500 limit

**Merchants**
- `MID-001` — Acme Electronics — MCC 5734 (electronics) — chip/card-present
- `MID-002` — Java Junction Coffee — MCC 5812 (restaurant) — contactless

**Acquirer**
- `ACQ-001` — First Commerce Bank — MDR 2.8% + $0.10 (interchange-plus)

**Network**
- `NET-VISA` — Visa — interchange 2.1% (5734), 1.9% (5812), 2.0% (default)
- Assessment fee: 0.14% + $0.0195 per transaction

**Issuer**
- `ISS-001` — Capital Trust Bank — holds accounts for both consumers

---

## Part 2 — Fraud Detection System

Part 2 extends the payment network with a real-time fraud detection system. You will learn how card networks actually detect, score, and decide on suspicious transactions — and what happens when the system gets it wrong.

### What you will learn in Part 2

- How a multi-signal fraud scoring pipeline works
- Why risk thresholds exist and how they trade off fraud prevention against false positives
- What a review queue is and how analysts approve or reject flagged transactions
- How merchant reputation scores are built from transaction history
- How issuer risk profiles change detection behavior network-wide
- How adaptive learning adjusts detection thresholds based on past decisions

### Fraud detection pipeline

Every authorization is scored against six independent checks. If the total score meets or exceeds the configured threshold, the transaction is declined as suspected fraud.

| Check | Points | Trigger |
|-------|--------|---------|
| `amount_anomaly` | +30 | Transaction amount is 3× or more above the token's median spend |
| `velocity_exceeded` | +25 | 3 or more transactions from this token in the last 60 seconds |
| `new_merchant` | +20 | Token has never transacted at this merchant before |
| `high_risk_mcc` | +25 | Merchant MCC is in the high-risk category (e.g. 7995 gambling) |
| `behavioral_deviation` | +25 or +10 | Amount or time-of-day deviates significantly from the token's baseline |
| `merchant_reputation` | -30 to +30 | Adjusts score based on the merchant's historical fraud rate |

Transactions scoring in `[30, threshold)` are held in a **review queue** instead of being auto-declined.

### Issuer risk profiles

The issuer's active risk profile sets the default threshold:

| Profile | Threshold | Trade-off |
|---------|-----------|-----------|
| `conservative` | 40 | Catches more fraud, but generates more false positives |
| `balanced` | 60 | Default — balanced detection and approval rate |
| `aggressive` | 80 | Approves more transactions, but misses more fraud |

Profiles can be overridden with `POST /fraud/threshold`. When you switch profiles, the override is cleared.

### Adaptive learning

Enable adaptive learning with `POST /fraud/learning/enable`. Once enabled, every correct or incorrect decision is recorded, and the threshold automatically adjusts:

- **Fraud missed** (false negative): threshold lowers by 2 — catches more fraud next time
- **False positive** (wrongly declined): threshold raises by 1 — approves more next time

`GET /fraud/learning/summary` reports accuracy, threshold adjustment count, and current trend (`improving` / `stable` / `degrading`).

### How to use the fraud system

1. `POST /game/start` — seed the network
2. `POST /fraud/consumer/inject` — inject a fraudulent consumer with a stolen token
3. `POST /fraud/consumer/attempt` — run a fraud attempt through the full auth pipeline
4. `GET /fraud/stats` — check detection rate and false positive rate
5. `GET /fraud/review/queue` — inspect borderline transactions awaiting manual review
6. `POST /fraud/review/{id}/approve` or `reject` — process review queue items
7. `POST /fraud/learning/enable` — enable adaptive threshold adjustment
8. `GET /fraud/learning/summary` — monitor how the system is learning

### Seeded fraud data (Part 2)

**Additional merchants seeded in Part 2:**
- `MID-003` — Lucky Strike Casino — MCC 7995 (gambling) — high-risk MCC

**Fraudulent consumer profiles** (injected on demand via `POST /fraud/consumer/inject`):

| Profile | Behavior |
|---------|----------|
| `large_amounts` | Makes one very large purchase to drain credit before detection |
| `high_velocity` | Makes rapid-fire small transactions to exhaust credit |
| `new_merchant_hopper` | Visits unfamiliar merchants to avoid behavioral baseline detection |
| `off_hours` | Transacts outside the cardholder's normal time-of-day window |

### API reference — fraud system

| Method | Path | Description |
|--------|------|-------------|
| POST | `/fraud/consumer/inject` | Inject a fraudulent consumer with a stolen token |
| POST | `/fraud/merchant/inject` | Inject a fraudulent merchant with a fraud-type MCC |
| POST | `/fraud/consumer/attempt` | Run a fraud attempt through the full auth pipeline |
| GET | `/fraud/stats` | Fraud counters, detection rate, and false positive rate |
| GET | `/fraud/actors` | All active fraudulent consumers and merchants |
| POST | `/fraud/threshold` | Set the risk score threshold (1-100) |
| GET | `/fraud/threshold` | Current threshold and profile label |
| GET | `/fraud/config` | Threshold, check weights, and current fraud rate |
| GET | `/fraud/baseline/{token}` | Behavioral baseline for a payment token |
| GET | `/fraud/review/queue` | All review queue items with status counts |
| POST | `/fraud/review/{id}/approve` | Approve a pending review item |
| POST | `/fraud/review/{id}/reject` | Reject a pending review item |
| GET | `/fraud/merchant/reputation/{merchant_id}` | Reputation record for a merchant |
| GET | `/fraud/merchant/reputations` | All merchant reputations with category counts |
| GET | `/fraud/issuer/profiles` | All three issuer risk profiles |
| POST | `/fraud/issuer/profile` | Switch active issuer risk profile |
| GET | `/fraud/issuer/profile` | Active profile with effective threshold |
| POST | `/fraud/learning/enable` | Enable adaptive learning |
| POST | `/fraud/learning/disable` | Disable adaptive learning |
| GET | `/fraud/learning/summary` | Accuracy rate, trend, and threshold adjustments |
| GET | `/fraud/learning/log` | Full event log of all decisions and adjustments |

---

## Known issues

- **PowerShell 5.1 loop parsing bug** — `.ps1` files with `while`/`for` loops containing `ConvertFrom-Json` fail to parse. Workaround: use PowerShell 7 (`pwsh.exe`) or paste commands inline. All included test scripts use a flat (no-loop) pattern.
- **Leaderboard not persisted** — the leaderboard survives `/game/reset` within a session, but is lost when the server restarts.
- **Single-issuer routing** — the network routing table only maps two BIN prefixes to `ISS-001`. Tokens with other BIN prefixes will be declined.
