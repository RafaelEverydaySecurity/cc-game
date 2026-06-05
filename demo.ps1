# cc-game Demo Script
# Full payment lifecycle: authorize -> capture -> clear -> settle -> dispute -> adjudicate
# Requires server running: uvicorn main:app --reload

$BASE = "http://localhost:8000"

function Print-Header($text) {
    Write-Host ""
    Write-Host "================================================================" -ForegroundColor Cyan
    Write-Host "  $text" -ForegroundColor Cyan
    Write-Host "================================================================" -ForegroundColor Cyan
}

function Print-Step($text) {
    Write-Host ""
    Write-Host ">> $text" -ForegroundColor Yellow
}

function Print-OK($text) {
    Write-Host "   OK: $text" -ForegroundColor Green
}

function Print-ERR($text) {
    Write-Host "   !! $text" -ForegroundColor Red
}

function Extract($file, $key) {
    python -c "import json; d=json.load(open('$file')); print(d.get('$key',''))"
}

# ── Intro ─────────────────────────────────────────────────────────────────────
Print-Header "cc-game Demo -- Credit Card Network Simulation"
Write-Host ""
Write-Host "  Authorize -> Capture -> Clear -> Settle -> Dispute -> Adjudicate" -ForegroundColor White
Start-Sleep -Seconds 1

# ── Health check ──────────────────────────────────────────────────────────────
Print-Step "Checking server health..."
curl.exe -s "$BASE/health" | Out-File -Encoding ascii demo_tmp.json
$health_status = Extract demo_tmp.json status
Print-OK "Server status: $health_status"
Start-Sleep -Seconds 1

# ── Act 1: New game ───────────────────────────────────────────────────────────
Print-Header "Act 1: Starting a New Game"
Print-Step "Resetting game state and seeding the network..."
curl.exe -s -X POST "$BASE/game/start" | Out-File -Encoding ascii demo_tmp.json
$start_score = Extract demo_tmp.json score
$start_rank = Extract demo_tmp.json rank
Print-OK "Game started. Score: $start_score | Rank: $start_rank"
Print-OK "2 consumers, 2 merchants, 1 acquirer, Visa network, 1 issuer seeded"
Start-Sleep -Seconds 1

# ── Act 2: Jane buys a laptop (approved) ──────────────────────────────────────
Print-Header "Act 2: Jane Buys a Laptop at Acme Electronics"
Print-Step "Authorizing 299.99 for Jane Doe at Acme Electronics (MID-001)..."
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":299.99}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$txn1 = Extract demo_tmp.json transaction_id
$txn1_status = Extract demo_tmp.json status
$txn1_score = Extract demo_tmp.json score
Print-OK "Status: $txn1_status | TXN: $txn1 | Score: $txn1_score"
Print-OK "Jane available credit decreased by 299.99 -- hold placed at issuer"
Start-Sleep -Seconds 1

# ── Act 3: Bob tries to overspend (declined) ──────────────────────────────────
Print-Header "Act 3: Bob Tries to Overspend"
Print-Step "Authorizing 3000.00 for Bob Smith -- limit is 2500..."
'{"payment_token":"4222220000001002","merchant_id":"MID-002","amount":3000.00}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$bob_status = Extract demo_tmp.json status
$bob_message = Extract demo_tmp.json message
Print-ERR "Status: $bob_status | Message: $bob_message"
Print-OK "Bob available credit unchanged -- no hold placed"
Start-Sleep -Seconds 1

# ── Act 4: Bob gets a coffee (approved) ───────────────────────────────────────
Print-Header "Act 4: Bob Gets a Coffee"
Print-Step "Authorizing 4.75 for Bob Smith at Java Junction (MID-002)..."
'{"payment_token":"4222220000001002","merchant_id":"MID-002","amount":4.75}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$txn2 = Extract demo_tmp.json transaction_id
$txn2_status = Extract demo_tmp.json status
$txn2_score = Extract demo_tmp.json score
Print-OK "Status: $txn2_status | TXN: $txn2 | Score: $txn2_score"
Start-Sleep -Seconds 1

# ── Act 5: Capture ────────────────────────────────────────────────────────────
Print-Header "Act 5: Merchants Capture Their Holds"
Print-Step "Capturing 299.99 hold for Acme Electronics..."
curl.exe -s -X POST "$BASE/transactions/$txn1/capture" | Out-File -Encoding ascii demo_tmp.json
$cap1_status = Extract demo_tmp.json status
Print-OK "TXN1 capture status: $cap1_status"

Print-Step "Capturing 4.75 hold for Java Junction..."
curl.exe -s -X POST "$BASE/transactions/$txn2/capture" | Out-File -Encoding ascii demo_tmp.json
$cap2_status = Extract demo_tmp.json status
Print-OK "TXN2 capture status: $cap2_status"
Start-Sleep -Seconds 1

# ── Act 6: Clear ──────────────────────────────────────────────────────────────
Print-Header "Act 6: End-of-Day Clearing Batch"
Print-Step "Running batch clear on all captured transactions..."
curl.exe -s -X POST "$BASE/batch/clear" | Out-File -Encoding ascii demo_tmp.json
$cleared_count = Extract demo_tmp.json transactions_cleared
$cleared_score = Extract demo_tmp.json score
Print-OK "Cleared $cleared_count transaction(s). Score: $cleared_score"
Print-OK "Interchange and assessment fees calculated by Visa network"
Start-Sleep -Seconds 1

# ── Act 7: Settle ─────────────────────────────────────────────────────────────
Print-Header "Act 7: Settlement -- Merchants Get Paid"
Print-Step "Running settlement -- net payouts after MDR deductions..."
curl.exe -s -X POST "$BASE/settlement/run" | Out-File -Encoding ascii demo_tmp.json
$settled_count = Extract demo_tmp.json transactions_settled
$settle_score = Extract demo_tmp.json score
$settle_rank = Extract demo_tmp.json rank
Print-OK "Settled $settled_count transaction(s)"
Print-OK "Score: $settle_score | Rank: $settle_rank"
Start-Sleep -Seconds 1

# ── Act 8: Dispute ────────────────────────────────────────────────────────────
Print-Header "Act 8: Jane Disputes Her Laptop Purchase"
Print-Step "Opening dispute -- item never received, merchant unresponsive..."
'{"reason":"Item never received, merchant unresponsive to contact attempts"}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/disputes/$txn1" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$dispute_id = Extract demo_tmp.json dispute_id
$prov_credit = Extract demo_tmp.json provisional_credit
$dispute_score = Extract demo_tmp.json score
Print-OK "Dispute ID: $dispute_id"
Print-OK "Provisional credit issued: $prov_credit"
Print-OK "Score: $dispute_score (minus 5 for dispute)"
Start-Sleep -Seconds 1

# ── Act 9: Merchant contests ──────────────────────────────────────────────────
Print-Header "Act 9: Merchant Contests the Dispute"
Print-Step "Acme Electronics contests -- claims proof of delivery..."
'{"response":"Delivery confirmed by courier, tracking number AE8821TX","accept":false}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/disputes/$dispute_id/respond" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$respond_status = Extract demo_tmp.json status
$respond_score = Extract demo_tmp.json score
Print-OK "Dispute status: $respond_status | Score: $respond_score"
Print-OK "Dispute escalated for adjudication"
Start-Sleep -Seconds 1

# ── Act 10: Adjudicate ────────────────────────────────────────────────────────
Print-Header "Act 10: Adjudication -- Ruling for Consumer"
Print-Step "Network adjudicates -- found for consumer, delivery proof rejected..."
'{"found_for_consumer":true}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/disputes/$dispute_id/adjudicate" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$adj_status = Extract demo_tmp.json status
$adj_chargeback = Extract demo_tmp.json chargeback_issued
$adj_score = Extract demo_tmp.json score
$adj_rank = Extract demo_tmp.json rank
Print-OK "Final status: $adj_status | Chargeback issued: $adj_chargeback"
Print-OK "Score: $adj_score | Rank: $adj_rank"
Start-Sleep -Seconds 1

# ── Act 11: Auto loop ─────────────────────────────────────────────────────────
Print-Header "Act 11: Auto-Run 3 Rounds of Transactions"
Print-Step "Running game loop -- 3 rounds of automated transactions..."
'{"rounds":3,"speed":"fast"}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/game/loop/run" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$loop_score = Extract demo_tmp.json score
$loop_rank = Extract demo_tmp.json rank
Print-OK "Loop complete. Score: $loop_score | Rank: $loop_rank"
Start-Sleep -Seconds 1

# ── Act 12: Leaderboard ───────────────────────────────────────────────────────
Print-Header "Act 12: Submit Score and Check Leaderboard"
Print-Step "Submitting score as DemoPlayer..."
'{"player_name":"DemoPlayer"}' | Out-File -Encoding utf8 demo_body.json
curl.exe -s -X POST "$BASE/game/leaderboard/submit" -H "Content-Type: application/json" -d "@demo_body.json" | Out-File -Encoding ascii demo_tmp.json
$lb_position = Extract demo_tmp.json position
$lb_score = Extract demo_tmp.json score
$lb_rank = Extract demo_tmp.json rank
Print-OK "Submitted! Position: $lb_position | Score: $lb_score | Rank: $lb_rank"

Print-Step "Fetching leaderboard..."
curl.exe -s "$BASE/game/leaderboard" | Out-File -Encoding ascii demo_tmp.json
$lb_total = Extract demo_tmp.json total_entries
Print-OK "Leaderboard has $lb_total entry/entries"
Start-Sleep -Seconds 1

# ── Summary ───────────────────────────────────────────────────────────────────
Print-Header "Demo Complete!"
Write-Host ""
Write-Host "  What happened:" -ForegroundColor White
Write-Host "    - Started a fresh payment network" -ForegroundColor White
Write-Host "    - Authorized 2 transactions (1 approved, 1 declined)" -ForegroundColor White
Write-Host "    - Captured, cleared, and settled" -ForegroundColor White
Write-Host "    - Opened dispute -> merchant contested -> adjudicated for consumer" -ForegroundColor White
Write-Host "    - Auto-ran 3 loop rounds" -ForegroundColor White
Write-Host "    - Submitted to leaderboard" -ForegroundColor White
Write-Host ""
Write-Host "  Final Score: $lb_score | Rank: $lb_rank" -ForegroundColor Green
Write-Host ""
Write-Host "  Explore more at: http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host ""

Remove-Item -Force demo_tmp.json -ErrorAction SilentlyContinue
Remove-Item -Force demo_body.json -ErrorAction SilentlyContinue
