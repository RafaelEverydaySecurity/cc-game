# Network

## Role in the Ecosystem

The Network (e.g., Visa, Mastercard) is the rails operator — the neutral intermediary that routes authorization messages between Acquirers and Issuers and computes the financial positions that govern settlement. The Network sets the rules every other participant must follow, calculates interchange fees, charges its own assessment fee, and runs the daily multilateral netting process that determines how much each institution owes or is owed.

The Network does **not** hold Consumer or Merchant funds, and it does **not** make the final approve/decline decision — that belongs exclusively to the Issuer.

---

## Responsibilities by Phase

### Authorization (real-time, seconds)
- Receives the authorization request from the Acquirer.
- Routes the request to the correct Issuer based on the BIN.
- If the Issuer is unreachable, may perform **Stand-In Processing (STIP)** — approving or declining on the Issuer's behalf using pre-agreed rules.
- Returns the Issuer's response (or STIP response) to the Acquirer.

### Clearing (T+0 to T+1)
- Receives cleared transaction data from Acquirers.
- Calculates the applicable **interchange fee** for each transaction based on card type, MCC, and channel.
- Charges the **network assessment fee** per transaction.
- Aggregates all transactions across all Acquirers and Issuers to compute **multilateral net settlement positions**.

### Settlement (T+1 to T+3)
- Publishes net settlement files to each participant (Acquirers owe, Issuers owe, or are owed).
- Settlement is **netted**: participants pay or receive one net amount per cycle, not one transfer per transaction.
- Collects its own assessment fee from the net flows.
- Does not fund Merchants directly — that is the Acquirer's responsibility.

---

## Data Owned

```json
{
  "network": "Visa",
  "bin": "411111",
  "issuer_id": "ISS-003",
  "acquirer_id": "ACQ-001",
  "request_id": "AREQ-20260602-00441",
  "interchange_rate": 0.021,
  "interchange_amount": 1.78,
  "assessment_rate": 0.0014,
  "assessment_per_transaction": 0.0195,
  "assessment_amount": 0.14,
  "stip_invoked": false,
  "net_settlement_position": {
    "acquirer_id": "ACQ-001",
    "owes_to_network": 142.31
  },
  "routing_timestamp": "2026-06-02T14:23:01Z"
}
```

The Network does **not** own: Consumer account balances, Merchant account balances, raw PAN data beyond routing needs.

---

## Hard Boundaries — What the Network Must NOT Do

- Must **not** hold Consumer or Merchant account balances at any time.
- Must **not** make the final approve or decline decision — that is the Issuer's role (STIP is an exception with pre-agreed Issuer parameters, not an independent judgment).
- Must **not** expose BIN-to-Issuer routing tables to Merchants or Consumers.
- Must **not** pass raw PAN data to parties without appropriate PCI-DSS certification.

---

## Business Rules

- **BIN routing**: Authorization requests are routed to the Issuer registered for the BIN (first 6–8 digits).
- **STIP (Stand-In Processing)**: Invoked when the Issuer is unreachable (response code 91). The Network approves or declines using the Issuer's pre-registered STIP parameters (velocity limits, floor limits). STIP responses are flagged so the Issuer can review them during clearing.
- **Interchange fee**: ~1.5%–2.6% of the transaction amount, varying by:
  - Card type (credit, debit, rewards, corporate)
  - MCC (merchant category)
  - Channel (card_present, ecom, moto)
  - Entry mode (chip qualifies for lower rates than keyed)
- **Network assessment fee**: ~0.14% + $0.0195 per transaction.
- **Multilateral netting**: Each settlement cycle produces a single net position per participant — no per-transaction money movement.
- **Rule enforcement**: The Network may fine or terminate Acquirers/Merchants for violations (excessive chargebacks, PCI non-compliance, rule breaches).

---

## Decision Codes Produced / Consumed

| Code | Direction | Meaning |
|------|----------|---------|
| 00   | Consumed from Issuer / relayed to Acquirer | Approved |
| 05   | Consumed / relayed | Do not honor |
| 14   | Consumed / relayed | Invalid card number |
| 51   | Consumed / relayed | Insufficient funds |
| 54   | Consumed / relayed | Expired card |
| 61   | Consumed / relayed | Exceeds withdrawal limit |
| 65   | Consumed / relayed | Exceeds velocity limit |
| 91   | Triggers STIP | Issuer unavailable |
| STIP_APPROVED  | Produced | Stand-in approval (Issuer unreachable) |
| STIP_DECLINED  | Produced | Stand-in decline (Issuer unreachable) |
| ROUTING_ERROR  | Produced | BIN not found / unrecognized network |

---

## Transaction States Relevant to Network

```
authorized → captured → cleared → settled
      ↓
   voided (Network removes hold from netting)
      ↓
   expired (hold aged out; no clearing record submitted)
      ↓
   refunded (Network processes credit interchange in reverse)
      ↓
   disputed (Network arbitrates if Acquirer/Issuer cannot resolve)
```

---

## Example JSON Input (Authorization Request from Acquirer)

```json
{
  "event": "network_authorization_request",
  "acquirer_id": "ACQ-001",
  "network": "Visa",
  "merchant_id": "MID-7823940",
  "merchant_category_code": "5734",
  "payment_token": "tok_4xK9mNpQrS2vW7yZ",
  "bin": "411111",
  "amount": 84.99,
  "currency": "USD",
  "entry_mode": "chip",
  "channel": "card_present",
  "request_id": "AREQ-20260602-00441",
  "timestamp": "2026-06-02T14:23:01Z"
}
```

## Example JSON Output (Authorization Response to Acquirer)

```json
{
  "event": "network_authorization_response",
  "request_id": "AREQ-20260602-00441",
  "response_code": "00",
  "status": "authorized",
  "authorization_code": "AUTH-552341",
  "issuer_id": "ISS-003",
  "stip_invoked": false,
  "interchange_rate": 0.021,
  "interchange_amount": 1.78,
  "assessment_amount": 0.14,
  "timestamp": "2026-06-02T14:23:02Z"
}
```
