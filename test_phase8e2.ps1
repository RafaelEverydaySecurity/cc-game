# Phase 8e-ii: Merchant Reputation Scoring — 10 smoke tests
# Run with: .\test_phase8e2.ps1
# Requires: uvicorn running on localhost:8000

$base = "http://localhost:8000"
$pass = 0
$fail = 0

function Check($label, $result, $expect) {
    if ($result -like "*$expect*") {
        Write-Output "  PASS  $label"
        $script:pass++
    } else {
        Write-Output "  FAIL  $label"
        Write-Output "        expected: $expect"
        Write-Output "        got:      $result"
        $script:fail++
    }
}

Write-Output ""
Write-Output "=== Phase 8e-ii: Merchant Reputation Scoring ==="
Write-Output ""

# ── T01: /game/start resets state ────────────────────────────────────────────
$r = curl.exe -s -X POST "$base/game/start"
Write-Output $r
Check "T01 game/start returns started" $r "started"

# ── T02: Seeded reputations exist (bulk list) ────────────────────────────────
$r = curl.exe -s "$base/fraud/merchant/reputations"
Write-Output $r
Check "T02a MID-001 trusted in bulk list" $r "trusted"
Check "T02b MID-003 elevated in bulk list" $r "elevated"
Check "T02c total_merchants is 3" $r '"total_merchants":3'

# ── T03: GET single reputation for MID-001 ───────────────────────────────────
$r = curl.exe -s "$base/fraud/merchant/reputation/MID-001"
Write-Output $r
Check "T03 MID-001 reputation_score 100" $r '"reputation_score":100'

# ── T04: GET single reputation for MID-003 ───────────────────────────────────
$r = curl.exe -s "$base/fraud/merchant/reputation/MID-003"
Write-Output $r
Check "T04 MID-003 risk_category elevated" $r '"risk_category":"elevated"'

# ── T05: Unknown merchant returns 404 ────────────────────────────────────────
$r = curl.exe -s "$base/fraud/merchant/reputation/MID-999"
Write-Output $r
Check "T05 unknown merchant 404" $r "No reputation record"

# ── T06: Set threshold to 90 so we can see signals clearly ───────────────────
'{"threshold":90}' | Out-File -FilePath "$env:TEMP\t06_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/threshold" -H "Content-Type: application/json" -d "@$env:TEMP\t06_body.json"
Write-Output $r
Check "T06 threshold set to 90" $r '"new_threshold":90'

# ── T07: Trusted merchant (-10) appears in risk signals ──────────────────────
# Pre-warm: authorize once at MID-001 so new_merchant won't fire on the next call
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":50.00}' | Out-File -FilePath "$env:TEMP\t07_warm.json" -Encoding utf8
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_warm.json" | Out-Null

# Large amount at trusted MID-001: amount_anomaly(+30) + merchant_trusted(-10) = 20 => approve
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":5000.00}' | Out-File -FilePath "$env:TEMP\t07_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_body.json"
Write-Output $r
Check "T07 merchant_trusted signal present" $r "merchant_trusted"

# ── T08: Elevated merchant (+15) appears in risk signals ─────────────────────
# MID-003 elevated: new_merchant(+20) + high_risk_mcc(+25) + merchant_elevated_risk(+15) = 60
# threshold=90 => score 60 lands in review zone => pending_review
'{"payment_token":"4111110000001001","merchant_id":"MID-003","amount":50.00}' | Out-File -FilePath "$env:TEMP\t08_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t08_body.json"
Write-Output $r
Check "T08 merchant_elevated_risk signal present" $r "merchant_elevated_risk"

# ── T09: Settlement updates merchant reputation ───────────────────────────────
# Use Bob's token (CON-002, $2500 credit) which has not been used yet
# Authorize → capture → batch clear → settle at MID-001
'{"payment_token":"4222220000001002","merchant_id":"MID-001","amount":64.20}' | Out-File -FilePath "$env:TEMP\t09_auth.json" -Encoding utf8
$r_auth = curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t09_auth.json"
Write-Output $r_auth
[System.IO.File]::WriteAllText("$env:TEMP\t09_auth_resp.json", $r_auth)
$txn_id = python.exe -c "import json; d=json.load(open(r'$env:TEMP\t09_auth_resp.json')); print(d.get('transaction_id','NONE'))"
Write-Output "  txn_id=$txn_id"

# Capture (no body needed)
$r_cap = curl.exe -s -X POST "$base/transactions/$txn_id/capture"
Write-Output $r_cap

# Batch clear (no body)
$r_clear = curl.exe -s -X POST "$base/batch/clear"
Write-Output $r_clear

# Settle
$r_settle = curl.exe -s -X POST "$base/settlement/run"
Write-Output $r_settle
Check "T09 settlement returns settlement_id" $r_settle "settlement_id"

# ── T10: After settlement, MID-001 total_transactions incremented ─────────────
$r = curl.exe -s "$base/fraud/merchant/reputation/MID-001"
Write-Output $r
Check "T10 MID-001 total_transactions incremented" $r '"total_transactions":1'

Write-Output ""
Write-Output "=== Results: $pass passed, $fail failed ==="
Write-Output ""
