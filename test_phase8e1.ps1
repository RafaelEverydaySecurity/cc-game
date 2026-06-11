# test_phase8e1.ps1
# Phase 8e-i: Review Queue
#
# Verifies that medium-risk transactions (score in [30, threshold)) are
# held in a review queue instead of being automatically approved or declined,
# and that the approve/reject endpoints apply correct scoring.
#
# --- Score analysis ---
# Test 3: $64.20 at MID-003 (fresh token)
#   new_merchant(+20) + high_risk_mcc(+25) = 45
#   threshold=55 → 45 < 55 → review   ✓
#
# Test 6: large_amounts fraudster at MID-001
#   amount $800-$2000 > 3×avg (avg ≤ $100) → amount_anomaly(+30)
#   + new_merchant(+20) = 50
#   threshold=55 → 50 < 55 → review   ✓
#   (NOTE: spec listed mcc_mismatch at MID-001 but mcc_mismatch amounts
#    $100-$500 only sometimes exceed 3×avg, making the result non-deterministic.
#    large_amounts always produces score=50 regardless of which victim is stolen.)
#
# Score trajectory:
#   Test 5 approve legit → +25
#   Test 7 reject fraud  → +100
#   Total before network noise ≈ +125
#
# Helpers:
#   get_json_field.py  FILE KEY [KEY...]
#   check_signal.py    FILE SIGNAL
#
# Run with: powershell -ExecutionPolicy Bypass -File test_phase8e1.ps1

$HELPERS = "C:\EverydaySec\cc-game"

Write-Output "=== Phase 8e-i: Review Queue ==="

# ── Test 1: Fresh game ────────────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 1: POST /game/start"
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r

# ── Test 2: Set threshold=55 (review zone: 30-54) ────────────────────────────
Write-Output ""
Write-Output "Test 2: POST /fraud/threshold {threshold:55}"
'{"threshold":55}' | Out-File -Encoding utf8 body8e1_thresh.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/threshold -H "Content-Type: application/json" -d "@body8e1_thresh.json"
Write-Output $r | Out-File -Encoding utf8 body8e1_thresh_resp.json
Write-Output $r
$t2 = python "$HELPERS\get_json_field.py" body8e1_thresh_resp.json new_threshold
Write-Output "new_threshold: $t2 (expect 55)"

# ── Test 3: Legitimate transaction → pending_review ───────────────────────────
# MID-003 (casino, MCC=7995): new_merchant(+20) + high_risk_mcc(+25) = 45
# 30 ≤ 45 < 55 → review
Write-Output ""
Write-Output 'Test 3: Legit $64.20 at MID-003 (expect pending_review)'
'{"payment_token":"4111110000001001","merchant_id":"MID-003","amount":64.20}' | Out-File -Encoding utf8 body8e1_t3_auth.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body8e1_t3_auth.json"
Write-Output $r | Out-File -Encoding utf8 body8e1_t3_resp.json
Write-Output $r
$status3   = python "$HELPERS\get_json_field.py" body8e1_t3_resp.json status
$review_id = python "$HELPERS\get_json_field.py" body8e1_t3_resp.json review_id
$rscore3   = python "$HELPERS\get_json_field.py" body8e1_t3_resp.json risk_score
Write-Output "status    : $status3   (expect pending_review)"
Write-Output "review_id : $review_id (expect REV-XXXXX)"
Write-Output "risk_score: $rscore3   (expect 45)"

# ── Test 4: GET /fraud/review/queue → 1 pending ───────────────────────────────
Write-Output ""
Write-Output "Test 4: GET /fraud/review/queue (expect 1 pending)"
$r = curl.exe -s http://localhost:8000/fraud/review/queue
Write-Output $r | Out-File -Encoding utf8 body8e1_t4_resp.json
Write-Output $r
$pending4 = python "$HELPERS\get_json_field.py" body8e1_t4_resp.json total_pending
Write-Output "total_pending: $pending4 (expect 1)"

# ── Test 5: Approve the review item → +25 points ─────────────────────────────
Write-Output ""
Write-Output "Test 5: Approve $review_id (expect authorized, +25 points)"
$approve_url = "http://localhost:8000/fraud/review/$review_id/approve"
$r = curl.exe -s -X POST $approve_url
Write-Output $r | Out-File -Encoding utf8 body8e1_t5_resp.json
Write-Output $r
$auth5     = python "$HELPERS\get_json_field.py" body8e1_t5_resp.json authorization_result
$pts5      = python "$HELPERS\get_json_field.py" body8e1_t5_resp.json points_earned
$fraud5    = python "$HELPERS\get_json_field.py" body8e1_t5_resp.json fraud_was_real
$decision5 = python "$HELPERS\get_json_field.py" body8e1_t5_resp.json reviewer_decision
Write-Output "authorization_result: $auth5     (expect authorized)"
Write-Output "points_earned       : $pts5      (expect 25)"
Write-Output "fraud_was_real      : $fraud5    (expect False)"
Write-Output "reviewer_decision   : $decision5 (expect approved)"

# ── Test 6: Inject large_amounts fraudster, attempt at MID-001 → pending_review
# amount $800-$2000 → amount_anomaly(+30) + new_merchant(+20) = 50
# threshold=55 → 50 < 55 → review
Write-Output ""
Write-Output "Test 6: Inject large_amounts fraudster, attempt at MID-001 (expect pending_review)"
'{"fraud_profile":"large_amounts"}' | Out-File -Encoding utf8 body8e1_t6_inj.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/inject -H "Content-Type: application/json" -d "@body8e1_t6_inj.json"
Write-Output $r | Out-File -Encoding utf8 body8e1_t6_inj_resp.json
Write-Output "Inject: $r"
$fcid6 = python "$HELPERS\get_json_field.py" body8e1_t6_inj_resp.json fraudulent_consumer_id
Write-Output "Fraudulent consumer ID: $fcid6"

('{"fraudulent_consumer_id":"' + $fcid6 + '","merchant_id":"MID-001"}') | Out-File -Encoding utf8 body8e1_t6_attempt.json
$r = curl.exe -s -X POST http://localhost:8000/fraud/consumer/attempt -H "Content-Type: application/json" -d "@body8e1_t6_attempt.json"
Write-Output $r | Out-File -Encoding utf8 body8e1_t6_resp.json
Write-Output "Attempt: $r"
$auth6      = python "$HELPERS\get_json_field.py" body8e1_t6_resp.json authorization_result
$rev_id6    = python "$HELPERS\get_json_field.py" body8e1_t6_resp.json review_id
$rscore6    = python "$HELPERS\get_json_field.py" body8e1_t6_resp.json risk_score
Write-Output "authorization_result: $auth6   (expect pending_review)"
Write-Output "review_id           : $rev_id6 (expect REV-XXXXX)"
Write-Output "risk_score          : $rscore6 (expect 50)"

# ── Test 7: Reject the fraud review item → +100 ───────────────────────────────
Write-Output ""
Write-Output "Test 7: Reject $rev_id6 (expect +100 fraud_caught_in_review)"
$reject_url = "http://localhost:8000/fraud/review/$rev_id6/reject"
$r = curl.exe -s -X POST $reject_url
Write-Output $r | Out-File -Encoding utf8 body8e1_t7_resp.json
Write-Output $r
$pts7      = python "$HELPERS\get_json_field.py" body8e1_t7_resp.json points_earned
$fraud7    = python "$HELPERS\get_json_field.py" body8e1_t7_resp.json fraud_was_real
$decision7 = python "$HELPERS\get_json_field.py" body8e1_t7_resp.json reviewer_decision
Write-Output "points_earned    : $pts7      (expect 100)"
Write-Output "fraud_was_real   : $fraud7    (expect True)"
Write-Output "reviewer_decision: $decision7 (expect rejected)"

# ── Test 8: GET /fraud/review/queue → 0 pending, 1 approved, 1 rejected ──────
Write-Output ""
Write-Output "Test 8: GET /fraud/review/queue (expect 0 pending, 1 approved, 1 rejected)"
$r = curl.exe -s http://localhost:8000/fraud/review/queue
Write-Output $r | Out-File -Encoding utf8 body8e1_t8_resp.json
Write-Output $r
$pending8  = python "$HELPERS\get_json_field.py" body8e1_t8_resp.json total_pending
$approved8 = python "$HELPERS\get_json_field.py" body8e1_t8_resp.json total_approved
$rejected8 = python "$HELPERS\get_json_field.py" body8e1_t8_resp.json total_rejected
Write-Output "total_pending : $pending8  (expect 0)"
Write-Output "total_approved: $approved8 (expect 1)"
Write-Output "total_rejected: $rejected8 (expect 1)"

# ── Test 9: GET /fraud/stats ──────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 9: GET /fraud/stats"
$r = curl.exe -s http://localhost:8000/fraud/stats
Write-Output $r | Out-File -Encoding utf8 body8e1_t9_stats.json
Write-Output $r
$blocked9 = python "$HELPERS\get_json_field.py" body8e1_t9_stats.json total_fraud_blocked
Write-Output "total_fraud_blocked: $blocked9 (expect 1 - from review reject)"

# ── Test 10: GET /game/score ──────────────────────────────────────────────────
Write-Output ""
Write-Output "Test 10: GET /game/score (expect score ~125: +25 approved + +100 rejected)"
$r = curl.exe -s http://localhost:8000/game/score
Write-Output $r | Out-File -Encoding utf8 body8e1_t10_score.json
Write-Output $r
$final_score = python "$HELPERS\get_json_field.py" body8e1_t10_score.json score
Write-Output "score: $final_score (expect ~125, may vary slightly due to network congestion)"

Write-Output ""
Write-Output "=== Phase 8e-i Tests Complete ==="
