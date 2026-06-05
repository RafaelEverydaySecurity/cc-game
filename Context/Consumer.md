# Consumer

## Role in the Ecosystem

The Consumer is the cardholder who initiates a purchase using a credit card. They interact exclusively with the Merchant at point of sale or checkout. They never communicate directly with the Acquirer, Network, or Issuer — all downstream processing is invisible to them. Their identity and card details are abstracted behind a payment token so the raw PAN never travels through the merchant's systems.

---

## Responsibilities by Phase

### Authorization (real-time, seconds)
- Presents payment credentials (chip, contactless, swipe, or tokenized card-on-file) to the Merchant.
- Consents to the transaction amount.
- Available credit is reduced immediately by the authorization hold amount — the consumer cannot spend those funds elsewhere while the hold is open.

### Clearing (T+0 to T+1)
- No active responsibility. The transaction posts to the cardholder account during this phase, changing status from a pending hold to a posted transaction.
- The consumer can review the posted transaction on their statement.

### Settlement (T+1 to T+3)
- No active responsibility. The Issuer pays the net settlement position to the Network on the consumer's behalf.
- The consumer's billing cycle statement reflects settled transactions.

---

## Data Owned

The Consumer owns their identity and account credentials. Example fields:

```json
{
  "cardholder_name": "Jane Doe",
  "payment_token": "tok_4xK9mNpQrS2vW7yZ",
  "billing_address": {
    "street": "123 Main St",
    "city": "Austin",
    "state": "TX",
    "zip": "78701",
    "country": "US"
  },
  "email": "jane.doe@example.com",
  "phone": "+15125550100",
  "available_credit": 3200.00,
  "credit_limit": 5000.00
}
```

The Consumer does **not** own or see: interchange fees, MDR, network routing, or raw BIN data.

---

## Hard Boundaries — What the Consumer Must NOT Do

- Must **never** transmit a raw PAN directly to a merchant's application layer — only payment tokens issued by the Issuer or a tokenization vault.
- Must **not** attempt to circumvent CVV validation by replaying captured network traffic.
- Must **not** initiate a dispute after 120 days from the transaction date.

---

## Business Rules

- **Zero-liability fraud protection**: The consumer bears $0 liability for unauthorized transactions reported in accordance with network rules.
- **Dispute window**: Disputes may be initiated within **120 days** of the transaction date.
- **Authorization hold impact**: Available credit is reduced immediately on authorization. The hold expires after **7 days** if the Merchant does not capture.
- **Token usage**: All payments must use a network-issued or Issuer-issued payment token, never a raw PAN.
- **Billing cycle**: Transactions appear as pending (authorized but not cleared) and then post (cleared/settled) within the billing cycle.

---

## Decision Codes Consumed

The Consumer sees a simplified result; the underlying codes come from the Issuer:

| Code | Meaning |
|------|---------|
| 00   | Approved |
| 05   | Do not honor (generic decline) |
| 51   | Insufficient funds / credit |
| 54   | Expired card |
| 61   | Exceeds withdrawal limit |
| 65   | Exceeds velocity limit |

---

## Transaction States Relevant to Consumer

```
authorized → captured → cleared → settled
                  ↓
               voided (hold released, no charge)
                  ↓
            expired (hold expired after 7 days)
                  ↓
            refunded (post-settlement credit)
                  ↓
            disputed (chargeback initiated)
```

---

## Example JSON Input (Consumer Initiates Payment)

```json
{
  "event": "payment_initiated",
  "payment_token": "tok_4xK9mNpQrS2vW7yZ",
  "amount": 84.99,
  "currency": "USD",
  "merchant_name": "Acme Electronics",
  "entry_mode": "contactless",
  "channel": "card_present",
  "timestamp": "2026-06-02T14:23:01Z"
}
```

## Example JSON Output (Consumer Sees Result)

```json
{
  "event": "authorization_result",
  "status": "approved",
  "amount": 84.99,
  "currency": "USD",
  "merchant_name": "Acme Electronics",
  "available_credit_after_hold": 3115.01,
  "hold_expires_at": "2026-06-09T14:23:01Z",
  "reference_id": "REF-20260602-00841"
}
```
