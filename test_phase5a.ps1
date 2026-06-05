# Phase 5a - Random Events Test Script
# Simplified: no loops, no nested blocks, no ConvertFrom-Json.
# Run from C:\EverydaySec\cc-game with the server running on port 8000.
# Server start: python -m uvicorn main:app --reload --port 8000

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5a: Random Events" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Body files
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -Encoding utf8 body.json
'{"payment_token":"4222220000001002","merchant_id":"MID-002","amount":12.00}' | Out-File -Encoding utf8 body2.json

# Section 1: Reset
Write-Host ""
Write-Host "--- RESET ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/reset
Write-Host $r

# Section 2: 10 Authorizations to observe consumer events
Write-Host ""
Write-Host "--- 10 AUTHORIZATIONS - observe consumer events ---" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 1 (body.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 2 (body2.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body2.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 3 (body.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 4 (body2.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body2.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 5 (body.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 6 (body2.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body2.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 7 (body.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 8 (body2.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body2.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 9 (body.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

Write-Host ""
Write-Host "Auth 10 (body2.json):" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body2.json"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
Write-Host "  >> event=$evtLabel" -ForegroundColor Cyan

# Section 3: Reset for lifecycle test
Write-Host ""
Write-Host "--- RESET FOR LIFECYCLE TEST ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/reset
Write-Host $r

# Section 4: Authorize TXN 1 (Jane Doe / MID-001 / 64.20)
Write-Host ""
Write-Host "--- AUTHORIZE TXN 1 (Jane Doe / MID-001 / 64.20) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body.json"
Write-Host $r
$txnId1 = Write-Output $r | python get_field.py transaction_id
$evtLabel = Write-Output $r | python get_field.py event
$status1 = Write-Output $r | python get_field.py status
Write-Host "  >> event=$evtLabel  status=$status1" -ForegroundColor Cyan
Write-Host "  TXN 1 ID: $txnId1" -ForegroundColor Cyan

# Section 5: Authorize TXN 2 (Bob Smith / MID-002 / 12.00)
Write-Host ""
Write-Host "--- AUTHORIZE TXN 2 (Bob Smith / MID-002 / 12.00) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@body2.json"
Write-Host $r
$txnId2 = Write-Output $r | python get_field.py transaction_id
$evtLabel = Write-Output $r | python get_field.py event
$status2 = Write-Output $r | python get_field.py status
Write-Host "  >> event=$evtLabel  status=$status2" -ForegroundColor Cyan
Write-Host "  TXN 2 ID: $txnId2" -ForegroundColor Cyan

# Section 6: Capture TXN 1
Write-Host ""
Write-Host "--- CAPTURE TXN 1 ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST "http://localhost:8000/transactions/$txnId1/capture"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
$capStatus1 = Write-Output $r | python get_field.py status
Write-Host "  >> event=$evtLabel  status=$capStatus1" -ForegroundColor Cyan

# Section 7: Capture TXN 2
Write-Host ""
Write-Host "--- CAPTURE TXN 2 ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST "http://localhost:8000/transactions/$txnId2/capture"
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
$capStatus2 = Write-Output $r | python get_field.py status
Write-Host "  >> event=$evtLabel  status=$capStatus2" -ForegroundColor Cyan

# Section 8: Clear Batch
Write-Host ""
Write-Host "--- CLEAR BATCH ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/batch/clear
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
$cleared = Write-Output $r | python get_field.py transactions_cleared
Write-Host "  >> event=$evtLabel  transactions_cleared=$cleared" -ForegroundColor Cyan

# Section 9: Run Settlement
Write-Host ""
Write-Host "--- RUN SETTLEMENT ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/settlement/run
Write-Host $r
$evtLabel = Write-Output $r | python get_field.py event
$settled = Write-Output $r | python get_field.py transactions_settled
Write-Host "  >> event=$evtLabel  transactions_settled=$settled" -ForegroundColor Cyan

# Section 10: Final Score
Write-Host ""
Write-Host "--- FINAL SCORE ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/score
Write-Host $r

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5a Tests Complete" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

