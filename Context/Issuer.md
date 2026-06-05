# Issuer

## Role in the Ecosystem

The Issuer is the bank or financial institution that issued the Consumer's credit card. It is the **only** agent in the ecosystem with the authority to approve or decline a transaction. During authorization, the Issuer validates the card, checks available credit, runs fraud scoring, and places a hold if approved — no money moves yet. During clearing, the Issuer posts the transaction to the cardholder account. During settlement, the Issuer pays its net position to the Network.

---

## Responsibilities by Phase

### Authorization (real-time, seconds)
- Receives the authorization request from the Network (routed by BIN).
- Validates card status: active, blocked, expired, lost, or stolen.
- Checks available credit against the requested transaction amount.
- Runs fraud scoring and velocity checks.
- Returns response code 00 (approved) or an appropriate decline code.
- On approval: places an **authorization hold** — available credit is reduced, but no funds transfer yet.
- Authorization hold expires after **7 days** if not captured by the Merchant.

### Clearing (T+0 to T+1)
- Receives the cleared transaction record from the Network.
- Posts the transaction to the cardholder's account, converting the pending hold into a posted charge.
- Verifies cleared amount matches or is within tolerance of authorized amount.
- Updates the Consumer's statement balance.

### Settlement (T+1 to T+3)
- Receives the net settlement position file from the Network.
- Pays the net amount owed to the Network (which distributes it back to the Acquirer/Merchant chain).
- Collects interchange fees it is owed as part of the same net settlement.

---

## Data Owned

```json
{
  "issuer_id": "ISS-003",
  "issuer_name": "Capital Trust Bank",
  "cardholder_id": "CH-88821",
  "card_token": "tok_4xK9mNpQrS2vW7yZ",
  "card_status": "active",
  "card_expiry": "2028-09",
  "credit_limit": 5000.00,
  "available_credit": 3200.00,
  "current_balance": 1800.00,
  "authorization_holds": [
    {
      "authorization_code": "AUTH-552341",
      "amount": 84.99,
      "merchant_id": "MID-7823940",
      "placed_at": "2026-06-02T14:23:02Z",
      "expires_at": "2026-06-09T14:23:02Z"
    }
  ],
  "fraud_score": 12,
  "velocity_24h": 2,
  "velocity_72h": 3
}
```

---

## Hard Boundaries — What the Issuer Must NOT Do

- Must **not** delegate the approve/decline decision to any other party (the Network's STIP is a pre-authorized exception, not a transfer of authority).
- Must **not** release an authorization hold before 7 days unless the Merchant explicitly voids it or the transaction is captured and cleared.
- Must **not** double-post a transaction that has already been cleared.
- Must **not** expose raw card credentials or CVV in any authorization response.

---

## Business Rules

- **Card status validation**: Only `active` cards may be approved. `blocked`, `expired`, `lost`, and `stolen` statuses produce specific decline codes.
- **Available credit check**: Transaction amount must be ≤ available credit (credit limit minus current balance minus all open holds).
- **Fraud scoring**: Each transaction is scored in real time. A high fraud score may trigger decline code 05 regardless of available credit.
- **Velocity checks**: Flag or decline if the cardholder exceeds **5 transactions in any 72-hour window** (code 65).
- **Authorization hold**: Placed immediately on approval. Reduces available credit. Expires automatically after **7 days** if not captured.
- **Hold expiry**: Expired holds are released; available credit is restored. No charge is posted.
- **Clearing match**: Cleared amounts must match the authorized amount. Amounts up to 20% higher (e.g., restaurant tips) may be accepted per network rules; larger discrepancies are rejected.
- **Settlement payment**: The Issuer pays the net settlement position to the Network on T+1 to T+3.
- **STIP review**: Transactions approved via Network STIP during Issuer downtime must be reviewed and confirmed or reversed during the next clearing cycle.

---

## Response Codes Produced

| Code | Meaning |
|------|---------|
| 00   | Approved |
| 05   | Do not honor (fraud score, generic decline) |
| 14   | Invalid card number |
| 51   | Insufficient funds / credit |
| 54   | Expired card |
| 61   | Exceeds withdrawal limit |
| 65   | Exceeds velocity limit (>5 txn in 72h) |
| 91   | Issuer unavailable (triggers Network STIP) |

---

## Transaction States Relevant to Issuer

```
authorized → captured → cleared → settled
      ↓
   voided (hold released; available credit restored)
      ↓
   expired (hold aged out after 7 days; credit restored)
      ↓
   refunded (credit posted back to cardholder account)
      ↓
   disputed (chargeback opened; provisional credit may be issued)
```

---

## Example JSON Input (Authorization Request from Network)

```json
{
  "event": "issuer_authorization_request",
  "request_id": "AREQ-20260602-00441",
  "network": "Visa",
  "acquirer_id": "ACQ-001",
  "merchant_id": "MID-7823940",
  "merchant_category_code": "5734",
  "payment_token": "tok_4xK9mNpQrS2vW7yZ",
  "bin": "411111",
  "amount": 84.99,
  "currency": "USD",
  "entry_mode": "chip",
  "channel": "card_present",
  "timestamp": "2026-06-02T14:23:01Z"
}
```

## Example JSON Output (Authorization Response to Network)

```json
{
  "event": "issuer_authorization_response",
  "request_id": "AREQ-20260602-00441",
  "response_code": "00",
  "status": "authorized",
  "authorization_code": "AUTH-552341",
  "approved_amount": 84.99,
  "currency": "USD",
  "available_credit_after_hold": 3115.01,
  "hold_expires_at": "2026-06-09T14:23:02Z",
  "fraud_score": 12,
  "velocity_72h": 3,
  "timestamp": "2026-06-02T14:23:02Z"
}
```
