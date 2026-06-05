# Merchant

## Role in the Ecosystem

The Merchant sells goods or services and accepts card payments. They are the entry point of every transaction. The Merchant communicates upstream with their Acquirer and must follow card network rules to remain in good standing. They never see the Consumer's raw PAN — only a payment token. At end of day, the Merchant submits a batch of captured transactions to the Acquirer for clearing and eventual settlement.

---

## Responsibilities by Phase

### Authorization (real-time, seconds)
- Collects payment credentials via terminal or checkout (chip, contactless, swipe, keyed, or ecom_token).
- Submits an authorization request to the Acquirer with amount, MID, MCC, entry mode, and payment token.
- Receives an approval or decline response; approved transactions place a hold at the Issuer.
- Must **not** store the CVV after authorization is complete.

### Clearing (T+0 to T+1)
- Must **capture** each authorized transaction within **7 days** or the authorization hold expires with no charge.
- Submits an end-of-day batch file to the Acquirer containing all captured transaction records.
- Batch includes transaction details, amounts, MID, MCC, and entry modes for interchange qualification.

### Settlement (T+1 to T+3)
- Receives funds from the Acquirer, **net of fees** (interchange + network assessment + acquirer markup = MDR).
- Does not interact directly with the Network or Issuer during settlement.
- Reconciles the net deposit against expected batch totals.

---

## Data Owned

```json
{
  "merchant_id": "MID-7823940",
  "merchant_name": "Acme Electronics",
  "merchant_category_code": "5734",
  "acquirer_id": "ACQ-001",
  "terminal_id": "TID-004421",
  "entry_mode": "chip",
  "channel": "card_present",
  "transaction_amount": 84.99,
  "currency": "USD",
  "payment_token": "tok_4xK9mNpQrS2vW7yZ",
  "order_id": "ORD-20260602-9911",
  "authorization_code": "AUTH-552341",
  "capture_timestamp": "2026-06-02T23:59:00Z",
  "chargeback_ratio": 0.0041
}
```

The Merchant must **not** store: raw PAN, CVV, full magnetic stripe data.

---

## Hard Boundaries — What the Merchant Must NOT Do

- Must **never** store CVV/CVC after authorization is complete.
- Must **never** store or log a raw PAN — only tokenized values.
- Must **not** capture a transaction that was not first authorized (or re-authorize if the original expired).
- Must **not** submit a batch with transactions older than 7 days without re-authorization.
- Must **not** approve or decline transactions — that decision belongs solely to the Issuer.

---

## Business Rules

- **MID and MCC required**: Every authorization request must include a valid Merchant ID and Merchant Category Code.
- **Capture window**: Authorized transactions must be captured within **7 days**; after that the hold expires automatically.
- **End-of-day batch**: All captured transactions must be submitted to the Acquirer in a single daily batch.
- **CVV handling**: CVV may be used for authorization only and must be discarded immediately after.
- **Chargeback ratio limits**:
  - Mastercard: must stay below **1.0%**
  - Visa VAMP: must stay below **1.5%**
  - Exceeding these thresholds triggers network monitoring programs and potential fines.
- **Entry modes**: `chip`, `contactless`, `swipe`, `keyed`, `ecom_token`
- **Channels**: `card_present`, `ecom`, `moto`
- **MDR**: Merchant pays ~2.4%–3.5% of the transaction amount in total fees (interchange + network assessment + acquirer markup). This is deducted from the settlement deposit.

---

## Decision Codes Produced / Consumed

| Code | Direction  | Meaning |
|------|-----------|---------|
| 00   | Consumed  | Authorization approved — proceed to capture |
| 05   | Consumed  | Do not honor — do not fulfill order |
| 51   | Consumed  | Insufficient funds — request alternate payment |
| 54   | Consumed  | Expired card |
| 61   | Consumed  | Exceeds limit |
| 65   | Consumed  | Velocity limit exceeded |
| CAPTURED | Produced | Transaction captured and added to batch |
| VOIDED   | Produced | Authorization released before capture |

---

## Transaction States Relevant to Merchant

```
authorized → captured → cleared → settled
      ↓
   voided (merchant releases hold before capture)
      ↓
   expired (7-day capture window missed)
      ↓
   refunded (post-settlement credit issued)
      ↓
   disputed (consumer initiates chargeback)
```

---

## Example JSON Input (Authorization Response from Acquirer)

```json
{
  "event": "authorization_response",
  "response_code": "00",
  "status": "authorized",
  "authorization_code": "AUTH-552341",
  "approved_amount": 84.99,
  "currency": "USD",
  "payment_token": "tok_4xK9mNpQrS2vW7yZ",
  "hold_expires_at": "2026-06-09T14:23:01Z",
  "network": "Visa",
  "timestamp": "2026-06-02T14:23:02Z"
}
```

## Example JSON Output (Batch Submission to Acquirer)

```json
{
  "event": "batch_submission",
  "merchant_id": "MID-7823940",
  "merchant_category_code": "5734",
  "batch_date": "2026-06-02",
  "batch_total": 4821.33,
  "transaction_count": 57,
  "transactions": [
    {
      "authorization_code": "AUTH-552341",
      "payment_token": "tok_4xK9mNpQrS2vW7yZ",
      "amount": 84.99,
      "currency": "USD",
      "entry_mode": "chip",
      "channel": "card_present",
      "capture_timestamp": "2026-06-02T23:59:00Z"
    }
  ]
}
```
