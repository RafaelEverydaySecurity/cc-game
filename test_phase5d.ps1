# Phase 5d - Enhanced Business Logic Test Script
# Simplified: no loops, no nested blocks, no ConvertFrom-Json.
# Run from C:\EverydaySec\cc-game with the server running on port 8000.
# Server start: python -m uvicorn main:app --reload --port 8000

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5d: Enhanced Business Logic" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Body files
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":5499.0}' | Out-File -Encoding utf8 body_partial.json
'{"payment_token":"4222220000001002","merchant_id":"MID-002","amount":5000.0}' | Out-File -Encoding utf8 body_decline_full.json
'{"rounds":5,"speed":"fast"}' | Out-File -Encoding utf8 body_loop5.json

# Test 1: Start fresh game
Write-Host ""
Write-Host "--- TEST 1: START FRESH GAME ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Host $r
$score = Write-Output $r | python get_field.py score
Write-Host "  >> score=$score" -ForegroundColor Cyan

# Test 2: Partial auth — Jane requests $5499 (9.1% over $5000 limit) => partial approval for $5000
Write-Host ""
Write-Host "--- TEST 2: PARTIAL AUTH (Jane $5499 -> approved $5000) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body_partial.json"
Write-Host $r
$partial_auth = Write-Output $r | python get_field.py partial_auth
$approved_amount = Write-Output $r | python get_field.py approved_amount
$premium_card = Write-Output $r | python get_field.py premium_card
$response_code = Write-Output $r | python get_field.py response_code
Write-Host "  >> partial_auth=$partial_auth  approved_amount=$approved_amount  premium_card=$premium_card  response_code=$response_code" -ForegroundColor Cyan

# Test 3: Full decline — Bob requests $5000 (100% over $2500 limit, >20%)
Write-Host ""
Write-Host "--- TEST 3: FULL DECLINE (Bob $5000, >20% over limit, expect 51) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body_decline_full.json"
Write-Host $r
$response_code = Write-Output $r | python get_field.py response_code
$partial_auth = Write-Output $r | python get_field.py partial_auth
Write-Host "  >> response_code=$response_code  partial_auth=$partial_auth (expect 51, False)" -ForegroundColor Cyan

# Test 4: Run 5 rounds fast then check network health in game state
Write-Host ""
Write-Host "--- TEST 4: RUN 5 ROUNDS FAST ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop5.json"
Write-Host $r
$final_score = Write-Output $r | python get_field.py final_score
$final_rank = Write-Output $r | python get_field.py final_rank
Write-Host "  >> final_score=$final_score  final_rank=$final_rank" -ForegroundColor Cyan

Write-Host ""
Write-Host "--- TEST 4b: CHECK NETWORK HEALTH IN GAME STATE ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/state
Write-Host $r
$network_health = Write-Output $r | python get_field.py network_health
Write-Host "  >> network_health=$network_health" -ForegroundColor Cyan

# Test 5: Merchant batch summary
Write-Host ""
Write-Host "--- TEST 5: MERCHANT BATCH SUMMARY ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/state/merchants
Write-Host $r

# Test 6: Final score
Write-Host ""
Write-Host "--- TEST 6: FINAL SCORE ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/score
Write-Host $r
$score = Write-Output $r | python get_field.py score
$rank = Write-Output $r | python get_field.py rank
Write-Host "  >> score=$score  rank=$rank" -ForegroundColor Cyan

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5d Tests Complete" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
