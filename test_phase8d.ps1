# test_phase8d.ps1
# Phase 8d: Tune the System
#
# Verifies threshold configuration, fraud_blocked scoring (+100),
# false_positive scoring (-50), and fraud_missed scoring (-500).
#
# Score trajectory (after Test 5 game reset):
#   Test 5: legitimate blocked at threshold=10 → -50
#   Test 6: fraud slips through at threshold=90 → -500
#   Test 9: final score ≈ -550
#
# TIMING NOTE: Test 5 resets the game (POST /game/start) so MID-001
# is a new merchant again — new_merchant (+20) fires and 20 >= 10, producing
# the intended false positive.
#
# Helpers:
#   get_json_field.py  FILE KEY [KEY...]
#   check_signal.py    FILE SIGNAL
#
# Run with: powershell -ExecutionPolicy Bypass -File test_phase8d.ps1

$HELPERS = "C:\EverydaySec\cc-game"

Write-Output "=== Phase 8d: Tune the System ==="

# ── Test 1: Fresh game ────────────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 1: POST /game/start"
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r

# ── Test 2: GET /fraud/threshold — expect default 60, balanced ───────────────
Write-Output ""
Write-Output "Test 2: GET /fraud/threshold"
$r = curl.exe -s http://localhost:8000/fraud/threshold
Write-Output $r | Out-File -Encoding utf8 body8d_t2_resp.json
Write-Output $r
$thresh   = python "$HELPERS\get_json_field.py" body8d_t2_resp.json current_threshold
$profile2 = python "$HELPERS\get_json_field.py" body8d_t2_resp.json profile
Write-Output "current_threshold : $thresh   (expect 60)"
Write-Output "profile           : $profile2 (expect balanced)"

# ── Test 3: Legitimate transaction at default threshold → +10 ─────────────────
Write-Output ""
Write-Output "Test 3: Legitimate transaction (expect authorized, +10)"
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -Encoding utf8 body8d_t3_auth.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8d_t3_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8d_t3_resp.json
Write-Output $r
$status3 = python "$HELPERS\get_json_field.py" body8d_t3_resp.json status
$pts3    = python "$HELPERS\get_json_field.py" body8d_t3_resp.json points_earned
Write-Output "status       : $status3 (expect authorized)"
Write-Output "points_earned: $pts3    (expect 10)"

# ── Test 4: Inject fraudster, attempt at MID-003 — expect blocked, +100 ──────
Write-Output ""
Write-Output "Test 4: Inject large_amounts fraudster, attempt at MID-003 (expect fraud_blocked +100)"
'{"fraud_profile":"large_amounts"}' | Out-File -Encoding utf8 body8d_t4_inj.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@body8d_t4_inj.json"
Write-Output $r | Out-File -Encoding utf8 body8d_t4_inj_resp.json
Write-Output "Inject: $r"
$fcid4 = python "$HELPERS\get_json_field.py" body8d_t4_inj_resp.json fraudulent_consumer_id
Write-Output "Fraudulent consumer ID: $fcid4"

('{"fraudulent_consumer_id":"' + $fcid4 + '","merchant_id":"MID-003"}') | Out-File -Encoding utf8 body8d_t4_attempt.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@body8d_t4_attempt.json"
Write-Output $r | Out-File -Encoding utf8 body8d_t4_resp.json
Write-Output "Attempt: $r"
$fdetect4 = python "$HELPERS\get_json_field.py" body8d_t4_resp.json fraud_detected
$pts4     = python "$HELPERS\get_json_field.py" body8d_t4_resp.json points_earned
Write-Output "fraud_detected: $fdetect4 (expect True)"
Write-Output "points_earned : $pts4     (expect 100)"

# ── Test 5: Reset, threshold=10, legitimate txn → false_positive, -50 ─────────
Write-Output ""
Write-Output "Test 5: Reset + threshold=10, run legitimate transaction (expect false_positive -50)"
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output "Game reset: $r"

'{"threshold":10}' | Out-File -Encoding utf8 body8d_thresh_low.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/threshold -H "Content-Type: application/json" -d "@body8d_thresh_low.json"
Write-Output $r | Out-File -Encoding utf8 body8d_thresh_low_resp.json
Write-Output "Set threshold: $r"
$newt5 = python "$HELPERS\get_json_field.py" body8d_thresh_low_resp.json new_threshold
Write-Output "new_threshold : $newt5 (expect 10)"

'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -Encoding utf8 body8d_t5_auth.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8d_t5_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8d_t5_resp.json
Write-Output "Auth: $r"
$status5 = python "$HELPERS\get_json_field.py" body8d_t5_resp.json status
$pts5    = python "$HELPERS\get_json_field.py" body8d_t5_resp.json points_earned
Write-Output "status       : $status5 (expect declined)"
Write-Output "points_earned: $pts5    (expect -50)"

# ── Test 6: threshold=90, inject fraudster, attempt → fraud slips, -500 ──────
Write-Output ""
Write-Output "Test 6: threshold=90, inject fraudster, attempt (expect fraud_missed -500)"
'{"threshold":90}' | Out-File -Encoding utf8 body8d_thresh_high.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/threshold -H "Content-Type: application/json" -d "@body8d_thresh_high.json"
Write-Output $r | Out-File -Encoding utf8 body8d_thresh_high_resp.json
Write-Output "Set threshold: $r"
$newt6 = python "$HELPERS\get_json_field.py" body8d_thresh_high_resp.json new_threshold
Write-Output "new_threshold : $newt6 (expect 90)"

'{"fraud_profile":"large_amounts"}' | Out-File -Encoding utf8 body8d_t6_inj.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@body8d_t6_inj.json"
Write-Output $r | Out-File -Encoding utf8 body8d_t6_inj_resp.json
Write-Output "Inject: $r"
$fcid6 = python "$HELPERS\get_json_field.py" body8d_t6_inj_resp.json fraudulent_consumer_id
Write-Output "Fraudulent consumer ID: $fcid6"

('{"fraudulent_consumer_id":"' + $fcid6 + '","merchant_id":"MID-003"}') | Out-File -Encoding utf8 body8d_t6_attempt.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@body8d_t6_attempt.json"
Write-Output $r | Out-File -Encoding utf8 body8d_t6_resp.json
Write-Output "Attempt: $r"
$fdetect6 = python "$HELPERS\get_json_field.py" body8d_t6_resp.json fraud_detected
$pts6     = python "$HELPERS\get_json_field.py" body8d_t6_resp.json points_earned
Write-Output "fraud_detected: $fdetect6 (expect False)"
Write-Output "points_earned : $pts6     (expect -500)"

# ── Test 7: GET /fraud/stats — false_positive_rate > 0% ─────────────────────
Write-Output ""
Write-Output "Test 7: GET /fraud/stats (expect false_positive_rate > 0)"
$r = curl.exe -s http://localhost:8000/fraud/stats
Write-Output $r | Out-File -Encoding utf8 body8d_t7_stats.json
Write-Output $r
$fp_rate = python "$HELPERS\get_json_field.py" body8d_t7_stats.json false_positive_rate
Write-Output "false_positive_rate: $fp_rate (expect > 0%)"

# ── Test 8: GET /fraud/config ─────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 8: GET /fraud/config (expect threshold=90, all 6 check weights)"
$r = curl.exe -s http://localhost:8000/fraud/config
Write-Output $r | Out-File -Encoding utf8 body8d_t8_config.json
Write-Output $r
$confthresh = python "$HELPERS\get_json_field.py" body8d_t8_config.json risk_threshold
$w_amount   = python "$HELPERS\get_json_field.py" body8d_t8_config.json check_weights amount_anomaly
Write-Output "risk_threshold       : $confthresh (expect 90)"
Write-Output "amount_anomaly weight: $w_amount   (expect 30)"

# ── Test 9: GET /game/score — significantly negative ─────────────────────────
Write-Output ""
Write-Output "Test 9: GET /game/score (expect score significantly lower than 0)"
$r = curl.exe -s http://localhost:8000/game/score
Write-Output $r | Out-File -Encoding utf8 body8d_t9_score.json
Write-Output $r
$final_score = python "$HELPERS\get_json_field.py" body8d_t9_score.json score
Write-Output "score: $final_score (expect ~-550 from false_positive + fraud_missed)"

Write-Output ""
Write-Output "=== Phase 8d Tests Complete ==="
