# test_phase8b.ps1 — Phase 8b basic fraud detection smoke tests
# Flat pattern: no loops, no nested blocks, no ConvertFrom-Json.
# IDs extracted via python -c reading temp response files.
#
# Design notes:
# - Test 2a/2b seed 1 legit txn per token so both tokens have exactly
#   1 prior transaction before fraud tests.  This ensures:
#     Test 4: amount_anomaly + new_merchant + high_risk_mcc = 75 -> decline
#     Test 5: on attempt 3 (3 prior txns) velocity fires -> 70 -> decline
# - MID-003 (Lucky Strike Casino, MCC 7995) is the high-risk seeded merchant.

Write-Output "=== Phase 8b Fraud Detection Tests ==="
Write-Output ""

# ── Test 1: POST /game/start ──────────────────────────────────────────────────
Write-Output "--- Test 1: POST /game/start ---"
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r
Write-Output ""

# ── Test 2a: Legit auth for CON-001 token (seeds 1 prior txn) ────────────────
Write-Output "--- Test 2a: Legitimate auth CON-001 at MID-001 (low risk expected) ---"
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -Encoding utf8 legit1.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@legit1.json"
Write-Output $r
Write-Output ""

# ── Test 2b: Legit auth for CON-002 token (seeds 1 prior txn) ────────────────
Write-Output "--- Test 2b: Legitimate auth CON-002 at MID-002 (low risk expected) ---"
'{"payment_token":"4222220000001002","merchant_id":"MID-002","amount":12.00}' | Out-File -Encoding utf8 legit2.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@legit2.json"
Write-Output $r
Write-Output ""

# ── Test 3: Inject large_amounts fraudster ────────────────────────────────────
Write-Output "--- Test 3: Inject large_amounts fraudster ---"
'{"fraud_profile":"large_amounts"}' | Out-File -Encoding utf8 inject_large.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@inject_large.json"
Write-Output $r
$r | Out-File -Encoding utf8 inject_large_resp.json
$fc_large_id = python -c "import json; d=json.load(open('inject_large_resp.json', encoding='utf-8-sig')); print(d['fraudulent_consumer_id'])"
Write-Output "  Extracted large_amounts FC ID: $fc_large_id"
Write-Output ""

# ── Test 4: Fraud attempt at MID-003 (high-risk MCC) ─────────────────────────
# Regardless of which token was stolen, both tokens have 1 prior txn.
# Signals: amount_anomaly(30) + new_merchant(20) + high_risk_mcc(25) = 75 -> decline
Write-Output "--- Test 4: large_amounts attempt at MID-003 (expect: fraud_detected true, declined) ---"
python -c "import json; d=json.load(open('inject_large_resp.json', encoding='utf-8-sig')); print(json.dumps({'fraudulent_consumer_id': d['fraudulent_consumer_id'], 'merchant_id': 'MID-003'}))" | Out-File -Encoding utf8 attempt_large.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@attempt_large.json"
Write-Output $r
Write-Output ""

# ── Test 5a: Inject high_velocity fraudster ───────────────────────────────────
Write-Output "--- Test 5a: Inject high_velocity fraudster ---"
'{"fraud_profile":"high_velocity"}' | Out-File -Encoding utf8 inject_vel.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@inject_vel.json"
Write-Output $r
$r | Out-File -Encoding utf8 inject_vel_resp.json
$fc_vel_id = python -c "import json; d=json.load(open('inject_vel_resp.json', encoding='utf-8-sig')); print(d['fraudulent_consumer_id'])"
Write-Output "  Extracted high_velocity FC ID: $fc_vel_id"
Write-Output ""

# Attempts 1 and 2 at MID-002 (not high-risk, builds velocity without blocking)
Write-Output "--- Test 5b: high_velocity attempt 1 at MID-002 (low risk, should pass) ---"
python -c "import json; d=json.load(open('inject_vel_resp.json', encoding='utf-8-sig')); print(json.dumps({'fraudulent_consumer_id': d['fraudulent_consumer_id'], 'merchant_id': 'MID-002'}))" | Out-File -Encoding utf8 attempt_vel_mid2.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@attempt_vel_mid2.json"
Write-Output $r
Write-Output ""

Write-Output "--- Test 5c: high_velocity attempt 2 at MID-002 ---"
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@attempt_vel_mid2.json"
Write-Output $r
Write-Output ""

# Attempt 3 at MID-003 — token now has 3 prior txns (1 legit + 2 vel attempts)
# velocity(25) + new_merchant(20) + high_risk_mcc(25) = 70 -> decline
Write-Output "--- Test 5d: high_velocity attempt 3 at MID-003 (expect: velocity_exceeded, fraud_detected true) ---"
python -c "import json; d=json.load(open('inject_vel_resp.json', encoding='utf-8-sig')); print(json.dumps({'fraudulent_consumer_id': d['fraudulent_consumer_id'], 'merchant_id': 'MID-003'}))" | Out-File -Encoding utf8 attempt_vel_mid3.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@attempt_vel_mid3.json"
Write-Output $r
Write-Output ""

# ── Test 6: GET /fraud/stats — expect detection_rate > 0% ────────────────────
Write-Output "--- Test 6: GET /fraud/stats (expect: detection_rate > 0%) ---"
$r = curl.exe -s http://localhost:8000/fraud/stats
Write-Output $r
Write-Output ""

# ── Test 7: GET /game/score ───────────────────────────────────────────────────
Write-Output "--- Test 7: GET /game/score ---"
$r = curl.exe -s http://localhost:8000/game/score
Write-Output $r
Write-Output ""

Write-Output "=== Phase 8b tests complete ==="
