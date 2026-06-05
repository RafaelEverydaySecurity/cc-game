# test_phase6.ps1 — Phase 6: Disputes and Chargebacks

Write-Host "=== Phase 6: Disputes and Chargebacks ===" -ForegroundColor Cyan

# Test 1 — Start fresh game
Write-Host "`n--- Test 1: Start fresh game (POST /game/start) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r

# Test 2 — Run 3 loop rounds to generate settled transactions
Write-Host "`n--- Test 2: Run 3 loop rounds (POST /game/loop/run) ---" -ForegroundColor Cyan
'{"rounds":3,"speed":"fast"}' | Out-File -Encoding utf8 body_loop3.json
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop3.json"
Write-Output $r

# Test 3 — Check game state to find settled transaction IDs
Write-Host "`n--- Test 3: Game state — find settled transaction IDs (GET /game/state) ---" -ForegroundColor Cyan
$state_r = curl.exe -s http://localhost:8000/game/state
Write-Output $state_r
$state_r | Out-File -Encoding ascii state_tmp.json
$txn1 = python -c "import json; d=json.load(open('state_tmp.json')); t=[k for k,v in d.get('transactions',{}).items() if v.get('status')=='settled']; print(t[0] if t else '')"
$txn2 = python -c "import json; d=json.load(open('state_tmp.json')); t=[k for k,v in d.get('transactions',{}).items() if v.get('status')=='settled']; print(t[1] if len(t)>1 else '')"
Write-Host "  >> txn1=$txn1  txn2=$txn2" -ForegroundColor Cyan

# Test 4 — Open a dispute on the first settled transaction
Write-Host "`n--- Test 4: Open dispute on txn1 (POST /disputes/{transaction_id}) ---" -ForegroundColor Cyan
'{"reason":"Item never received"}' | Out-File -Encoding utf8 body_dispute1.json
$r = curl.exe -s -X POST "http://localhost:8000/disputes/$txn1" -H "Content-Type: application/json" -d "@body_dispute1.json"
Write-Output $r
$r | Out-File -Encoding ascii dispute1_tmp.json
$dis1 = python -c "import json; print(json.load(open('dispute1_tmp.json')).get('dispute_id',''))"
Write-Host "  >> dispute_id=$dis1" -ForegroundColor Cyan

# Test 5 — Merchant contests the dispute
Write-Host "`n--- Test 5: Merchant contests (POST /disputes/{dispute_id}/respond) ---" -ForegroundColor Cyan
'{"response":"Customer received item","accept":false}' | Out-File -Encoding utf8 body_respond_contest.json
$r = curl.exe -s -X POST "http://localhost:8000/disputes/$dis1/respond" -H "Content-Type: application/json" -d "@body_respond_contest.json"
Write-Output $r

# Test 6 — Issuer adjudicates for consumer
Write-Host "`n--- Test 6: Issuer adjudicates for consumer (POST /disputes/{dispute_id}/adjudicate) ---" -ForegroundColor Cyan
'{"found_for_consumer":true}' | Out-File -Encoding utf8 body_adjudicate.json
$r = curl.exe -s -X POST "http://localhost:8000/disputes/$dis1/adjudicate" -H "Content-Type: application/json" -d "@body_adjudicate.json"
Write-Output $r

# Test 7 — Check merchant balance was debited
Write-Host "`n--- Test 7: Merchant balances after chargeback (GET /game/state/merchants) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/state/merchants
Write-Output $r

# Test 8 — Check consumer credit was kept (provisional credit not reversed)
Write-Host "`n--- Test 8: Consumer credit after resolved dispute (GET /game/state/consumers) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/state/consumers
Write-Output $r

# Test 9a — Open another dispute on txn2
Write-Host "`n--- Test 9a: Open dispute on txn2 (POST /disputes/{transaction_id}) ---" -ForegroundColor Cyan
'{"reason":"Wrong item sent"}' | Out-File -Encoding utf8 body_dispute2.json
$r = curl.exe -s -X POST "http://localhost:8000/disputes/$txn2" -H "Content-Type: application/json" -d "@body_dispute2.json"
Write-Output $r
$r | Out-File -Encoding ascii dispute2_tmp.json
$dis2 = python -c "import json; print(json.load(open('dispute2_tmp.json')).get('dispute_id',''))"
Write-Host "  >> dispute_id=$dis2" -ForegroundColor Cyan

# Test 9b — Merchant accepts (chargeback issued immediately)
Write-Host "`n--- Test 9b: Merchant accepts (POST /disputes/{dispute_id}/respond) ---" -ForegroundColor Cyan
'{"response":"Our mistake","accept":true}' | Out-File -Encoding utf8 body_respond_accept.json
$r = curl.exe -s -X POST "http://localhost:8000/disputes/$dis2/respond" -H "Content-Type: application/json" -d "@body_respond_accept.json"
Write-Output $r

# Test 10 — View all disputes
Write-Host "`n--- Test 10: All disputes (GET /disputes) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/disputes
Write-Output $r

# Test 11 — Final score
Write-Host "`n--- Test 11: Final score (GET /game/score) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/score
Write-Output $r

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host " Phase 6 Tests Complete" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
