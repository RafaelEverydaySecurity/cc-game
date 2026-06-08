# test_phase8a.ps1 — Phase 8a fraud agents smoke tests
# Flat pattern: no loops, no nested blocks, no ConvertFrom-Json.
# IDs extracted via python -c reading temp response files.

Write-Output "=== Phase 8a Fraud Agents Tests ==="
Write-Output ""

# ── Test 1: POST /game/start ──────────────────────────────────────────────────
Write-Output "--- Test 1: POST /game/start ---"
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r
Write-Output ""

# ── Test 2: POST /fraud/consumer/inject (high_velocity) ──────────────────────
Write-Output "--- Test 2: POST /fraud/consumer/inject (high_velocity) ---"
'{"fraud_profile":"high_velocity"}' | Out-File -Encoding utf8 inject1.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@inject1.json"
Write-Output $r
$r | Out-File -Encoding utf8 inject1_resp.json
$fc1_id = python -c "import json; d=json.load(open('inject1_resp.json', encoding='utf-8-sig')); print(d['fraudulent_consumer_id'])"
Write-Output "  Extracted FC1 ID: $fc1_id"
Write-Output ""

# ── Test 3: POST /fraud/consumer/inject (large_amounts) ──────────────────────
Write-Output "--- Test 3: POST /fraud/consumer/inject (large_amounts) ---"
'{"fraud_profile":"large_amounts"}' | Out-File -Encoding utf8 inject2.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@inject2.json"
Write-Output $r
$r | Out-File -Encoding utf8 inject2_resp.json
$fc2_id = python -c "import json; d=json.load(open('inject2_resp.json', encoding='utf-8-sig')); print(d['fraudulent_consumer_id'])"
Write-Output "  Extracted FC2 ID: $fc2_id"
Write-Output ""

# ── Test 4: POST /fraud/merchant/inject (transaction_splitting) ───────────────
Write-Output "--- Test 4: POST /fraud/merchant/inject (transaction_splitting) ---"
'{"fraud_type":"transaction_splitting"}' | Out-File -Encoding utf8 inject_mer.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/merchant/inject -H "Content-Type: application/json" -d "@inject_mer.json"
Write-Output $r
Write-Output ""

# ── Test 5: GET /fraud/actors ─────────────────────────────────────────────────
Write-Output "--- Test 5: GET /fraud/actors ---"
$r = curl.exe -s http://localhost:8000/fraud/actors
Write-Output $r
Write-Output ""

# ── Test 6: POST /fraud/consumer/attempt (FC1 — high_velocity at MID-001) ────
Write-Output "--- Test 6: POST /fraud/consumer/attempt (FC1 high_velocity / MID-001) ---"
python -c "import json; d=json.load(open('inject1_resp.json', encoding='utf-8-sig')); print(json.dumps({'fraudulent_consumer_id': d['fraudulent_consumer_id'], 'merchant_id': 'MID-001'}))" | Out-File -Encoding utf8 attempt1.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@attempt1.json"
Write-Output $r
Write-Output ""

# ── Test 7: POST /fraud/consumer/attempt (FC2 — large_amounts at MID-002) ────
Write-Output "--- Test 7: POST /fraud/consumer/attempt (FC2 large_amounts / MID-002) ---"
python -c "import json; d=json.load(open('inject2_resp.json', encoding='utf-8-sig')); print(json.dumps({'fraudulent_consumer_id': d['fraudulent_consumer_id'], 'merchant_id': 'MID-002'}))" | Out-File -Encoding utf8 attempt2.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@attempt2.json"
Write-Output $r
Write-Output ""

# ── Test 8: GET /fraud/stats ──────────────────────────────────────────────────
Write-Output "--- Test 8: GET /fraud/stats ---"
$r = curl.exe -s http://localhost:8000/fraud/stats
Write-Output $r
Write-Output ""

# ── Test 9: GET /game/score ───────────────────────────────────────────────────
Write-Output "--- Test 9: GET /game/score ---"
$r = curl.exe -s http://localhost:8000/game/score
Write-Output $r
Write-Output ""

Write-Output "=== Phase 8a tests complete ==="
