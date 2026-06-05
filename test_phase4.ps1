Write-Host "=== Step 1: Start new game ===" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Host $r
Write-Host ""

Write-Host "=== Step 2: Authorize approved ($64.20) ===" -ForegroundColor Cyan
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -Encoding utf8 C:\EverydaySec\cc-game\body.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@C:\EverydaySec\cc-game\body.json"
Write-Host $r
Write-Host ""

Write-Host "=== Step 3: Extract transaction ID ===" -ForegroundColor Cyan
$txnId = Write-Output $r | python C:\EverydaySec\cc-game\get_field.py transaction_id
Write-Host "Transaction ID: $txnId" -ForegroundColor Yellow
Write-Host ""

Write-Host "=== Step 4: Capture ===" -ForegroundColor Cyan
$r = curl.exe -s -X POST "http://localhost:8000/transactions/$txnId/capture"
Write-Host $r
Write-Host ""

Write-Host "=== Step 5: Clear batch ===" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/batch/clear
Write-Host $r
Write-Host ""

Write-Host "=== Step 6: Settlement ===" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/settlement/run
Write-Host $r
Write-Host ""

Write-Host "=== Step 7: Authorize declined ($9999.00) ===" -ForegroundColor Cyan
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":9999.00}' | Out-File -Encoding utf8 C:\EverydaySec\cc-game\body_decline.json
$r = curl.exe -s -X POST http://localhost:8000/transactions/authorize -H "Content-Type: application/json" -d "@C:\EverydaySec\cc-game\body_decline.json"
Write-Host $r
Write-Host ""

Write-Host "=== Step 8: Final score ===" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/score
Write-Host $r
Write-Host ""
