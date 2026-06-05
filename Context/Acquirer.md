# Acquirer

## Role in the Ecosystem

The Acquirer (also called the acquiring bank or merchant bank) is the financial institution that onboards Merchants and connects them to the card payment network. Every transaction from a Merchant flows through the Acquirer before reaching the Network and Issuer. The Acquirer acts as a gateway and risk intermediary: it validates the Merchant, routes the authorization request to the correct Network using the card's BIN, and later funds the Merchant net of fees.

The Acquirer does **not** approve or decline transactions — that is exclusively the Issuer's role.

---

## Responsibilities by Phase

### Authorization (real-time, seconds)
- Receives the authorization request from the Merchant terminal or payment gateway.
- Validates that the Merchant is known, active, and not suspended.
- Identifies the correct card network to route to using the BIN (first 6–8 digits of the payment token / PAN).
- Formats and forwards the authorization request to the Network.
- Relays the Issuer's response (approval or decline) back to the Merchant unchanged.

### Clearing (T+0 to T+1)
- Receives the Merchant's end-of-day batch file.
- Validates each captured transaction against its corresponding authorized record.
- Submits the clearing file to the Network for interchange calculation and multilateral netting.
- Rejects any batch entries that reference expired or unknown authorization codes.

### Settlement (T+1 to T+3)
- Receives the net settlement position from the Network.
- Funds each Merchant's bank account net of the Merchant Discount Rate (MDR).
- MDR = interchange fee (paid to Issuer) + network assessment fee + acquirer markup.
- Operates on a **T+2** funding schedule by default.

---

## Data Owned

```json
{
  "acquirer_id": "ACQ-001",
  "acquirer_name": "First Commerce Bank",
  "merchant_id": "MID-7823940",
  "merchant_status": "active",
  "bin": "411111",
  "network_routed_to": "Visa",
  "authorization_request_id": "AREQ-20260602-00441",
  "forwarded_at": "2026-06-02T14:23:01Z",
  "mdr_rate": 0.028,
  "interchange_rate": 0.021,
  "network_assessment_rate": 0.0014,
  "acquirer_markup_rate": 0.0056,
  "settlement_due_date": "2026-06-04"
}
```

---

## Hard Boundaries — What the Acquirer Must NOT Do

- Must **not** approve or decline a transaction — only the Issuer makes that decision.
- Must **not** route transactions for unknown, suspended, or terminated Merchants.
- Must **not** forward a batch entry that has no corresponding authorization record.
- Must **not** hold Consumer or Merchant account balances beyond the settlement cycle.
- Must **not** modify the Issuer's response code when relaying back to the Merchant.

---

## Business Rules

- **Merchant validation**: Every incoming transaction must be matched to an active MID. Requests from unknown or suspended merchants are rejected before routing.
- **BIN-based routing**: The Acquirer uses the first 6–8 digits of the card's BIN to determine the correct network (Visa, Mastercard, Amex, Discover, etc.) and routes accordingly.
- **Merchant Discount Rate (MDR)**: ~2.4%–3.5% total, comprising:
  - Interchange fee: ~1.5%–2.6% (paid through to Issuer)
  - Network assessment: ~0.14% + $0.0195/transaction (paid to Network)
  - Acquirer markup: the remainder
- **Funding schedule**: Merchants are funded on **T+2** (two business days after transaction date) by default.
- **Batch validation**: Clearing batches are rejected if they contain transactions older than 7 days or without a valid authorization code.
- **Chargeback handling**: The Acquirer is the first line of defense for Merchant chargeback disputes — it may contest on behalf of the Merchant before escalating to the Network.

---

## Decision Codes Produced / Consumed

| Code | Direction | Meaning |
|------|----------|---------|
| 00   | Consumed from Issuer (relayed to Merchant) | Approved |
| 05   | Consumed / relayed | Do not honor |
| 14   | Consumed / relayed | Invalid card number |
| 51   | Consumed / relayed | Insufficient funds |
| 54   | Consumed / relayed | Expired card |
| 61   | Consumed / relayed | Exceeds withdrawal limit |
| 65   | Consumed / relayed | Exceeds velocity limit |
| 91   | Consumed / relayed | Issuer unavailable |
| MERCHANT_SUSPENDED | Produced | Merchant rejected before routing |
| INVALID_MID        | Produced | Unknown Merchant ID |
| BATCH_REJECTED     | Produced | Clearing batch failed validation |

---

## Transaction States Relevant to Acquirer

```
authorized → captured → cleared → settled
      ↓
   voided (Merchant releases hold; Acquirer notifies Network)
      ↓
   expired (capture window missed; Acquirer closes the record)
      ↓
   refunded (Acquirer processes credit back through Network)
      ↓
   disputed (Acquirer receives chargeback; may contest or accept)
```

---

## Example JSON Input (Authorization Request from Merchant)

```json
{
  "event": "authorization_request",
  "merchant_id": "MID-7823940",
  "terminal_id": "TID-004421",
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

## Example JSON Output (Routed to Network)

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
