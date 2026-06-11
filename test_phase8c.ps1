# test_phase8c.ps1
# Phase 8c: Behavioral Baselines
#
# Verifies that build_consumer_baseline populates correctly after settlement
# and that behavioral_deviation / mcc_deviation signals appear in risk assessments.
#
# Helpers used (file-first convention):
#   get_json_field.py  FILE KEY [KEY...]  - extract a (nested) JSON field
#   check_signal.py    FILE SIGNAL        - print YES/NO if signal in signals list
#
# TIMING NOTE: The fraud detector velocity check (Check 2) has a 5-minute window.
# When this script runs end-to-end, the 5 baseline transactions from Test 2 will
# still be within that window during Test 4, so velocity_exceeded appears alongside
# behavioral_deviation. The key verification is that behavioral_deviation IS present.
#
# Run with: powershell -ExecutionPolicy Bypass -File test_phase8c.ps1

$HELPERS = "C:\EverydaySec\cc-game"

Write-Output "=== Phase 8c: Behavioral Baselines ==="

# ── Test 1: Fresh game ────────────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 1: POST /game/start"
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r

# ── Test 2: Build baseline for CON-001 (token 4111110000001001) ──────────────
Write-Output ""
Write-Output "Test 2: 5 authorizations -> 5 captures -> batch/clear -> settlement"

'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -Encoding utf8 body8c_auth.json

# Auth 1
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8c_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8c_r1.json
$tid1 = python "$HELPERS\get_json_field.py" body8c_r1.json transaction_id
Write-Output "Auth 1: $tid1"

# Auth 2
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8c_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8c_r2.json
$tid2 = python "$HELPERS\get_json_field.py" body8c_r2.json transaction_id
Write-Output "Auth 2: $tid2"

# Auth 3
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8c_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8c_r3.json
$tid3 = python "$HELPERS\get_json_field.py" body8c_r3.json transaction_id
Write-Output "Auth 3: $tid3"

# Auth 4
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8c_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8c_r4.json
$tid4 = python "$HELPERS\get_json_field.py" body8c_r4.json transaction_id
Write-Output "Auth 4: $tid4"

# Auth 5
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8c_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8c_r5.json
$tid5 = python "$HELPERS\get_json_field.py" body8c_r5.json transaction_id
Write-Output "Auth 5: $tid5"

# Capture all 5 (3% terminal_error chance each; re-run the script if a capture fails)
$r = curl.exe -s -X POST "http://localhost:8000/transactions/$tid1/capture"
Write-Output "Capture 1: $r"

$r = curl.exe -s -X POST "http://localhost:8000/transactions/$tid2/capture"
Write-Output "Capture 2: $r"

$r = curl.exe -s -X POST "http://localhost:8000/transactions/$tid3/capture"
Write-Output "Capture 3: $r"

$r = curl.exe -s -X POST "http://localhost:8000/transactions/$tid4/capture"
Write-Output "Capture 4: $r"

$r = curl.exe -s -X POST "http://localhost:8000/transactions/$tid5/capture"
Write-Output "Capture 5: $r"

# Batch clear
$r = curl.exe -s -X POST http://localhost:8000/batch/clear -H "Content-Type: application/json"
Write-Output "Batch clear: $r"

# Settlement — state.consumer_baselines is updated for each settled token
$r = curl.exe -s -X POST http://localhost:8000/settlement/run -H "Content-Type: application/json"
Write-Output "Settlement: $r"

# ── Test 3: Verify baseline is populated ─────────────────────────────────────
Write-Output ""
Write-Output "Test 3: GET /fraud/baseline/4111110000001001 (expect transaction_count >= 3)"
$r = curl.exe -s http://localhost:8000/fraud/baseline/4111110000001001
Write-Output $r | Out-File -Encoding utf8 body8c_baseline.json
Write-Output $r

$bcount = python "$HELPERS\get_json_field.py" body8c_baseline.json baseline transaction_count
$bavg   = python "$HELPERS\get_json_field.py" body8c_baseline.json baseline average_amount
$bmccs  = python "$HELPERS\get_json_field.py" body8c_baseline.json baseline typical_mccs
Write-Output "transaction_count : $bcount  (expect >= 3)"
Write-Output "average_amount    : $bavg   (expect 64.2)"
Write-Output "typical_mccs      : $bmccs  (expect ['5734'])"

# ── Test 4: Behavioral deviation signal ───────────────────────────────────────
Write-Output ""
Write-Output "Test 4: Large amount at new merchant — expect behavioral_deviation in signals"
Write-Output "# velocity_exceeded will also fire when run within 5 min of Test 2 (expected)"
'{"payment_token":"4111110000001001","merchant_id":"MID-002","amount":500.00}' | Out-File -Encoding utf8 body8c_t4.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8c_t4.json"
Write-Output $r | Out-File -Encoding utf8 body8c_t4_resp.json
Write-Output $r

$rscore  = python "$HELPERS\get_json_field.py" body8c_t4_resp.json risk_score
$signals = python "$HELPERS\get_json_field.py" body8c_t4_resp.json signals
$has_bd  = python "$HELPERS\check_signal.py"   body8c_t4_resp.json behavioral_deviation
Write-Output "risk_score           : $rscore"
Write-Output "signals              : $signals"
Write-Output "behavioral_deviation : $has_bd  (expect YES)"

# ── Test 5: Large-amounts fraudster — very high risk score ────────────────────
Write-Output ""
Write-Output "Test 5: Inject large_amounts fraudster and attempt at MID-003"
'{"fraud_profile":"large_amounts"}' | Out-File -Encoding utf8 body8c_inj.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@body8c_inj.json"
Write-Output $r | Out-File -Encoding utf8 body8c_inj_resp.json
Write-Output "Inject: $r"

$fcid = python "$HELPERS\get_json_field.py" body8c_inj_resp.json fraudulent_consumer_id
Write-Output "Fraudulent consumer ID: $fcid"

('{"fraudulent_consumer_id":"' + $fcid + '","merchant_id":"MID-003"}') | Out-File -Encoding utf8 body8c_attempt.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@body8c_attempt.json"
Write-Output $r | Out-File -Encoding utf8 body8c_attempt_resp.json
Write-Output "Attempt: $r"

$rscore5  = python "$HELPERS\get_json_field.py" body8c_attempt_resp.json risk_score
$fdetect  = python "$HELPERS\get_json_field.py" body8c_attempt_resp.json fraud_detected
Write-Output "risk_score     : $rscore5   (expect >= 75, capped at 100)"
Write-Output "fraud_detected : $fdetect   (expect True)"

# ── Test 6: Fraud stats ────────────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 6: GET /fraud/stats (expect detection_rate > 0)"
$r = curl.exe -s http://localhost:8000/fraud/stats
Write-Output $r

# ── Test 7: Final score ────────────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 7: GET /game/score"
$r = curl.exe -s http://localhost:8000/game/score
Write-Output $r

Write-Output ""
Write-Output "=== Phase 8c Tests Complete ==="
