# Phase 8e-iv: Adaptive Learning — 10 tests
# Run with: .\test_phase8e4.ps1
# Requires: uvicorn running on localhost:8000
#
# T4  uses Jane at MID-001 -> legitimate_approved correct decision
# T5  uses BOB at MID-001  -> first visit scores 10; with threshold=10 -> false positive
#     (Jane already visited MID-001 in T4 so her score would be 0 there)
# T6  injects large_amounts fraudster after switching to aggressive (threshold=80)
#     score=20 (amount_anomaly+30, merchant_trusted-10) < 30 -> approve, fraud slips through
# T7  5 auths by whichever token was NOT stolen in T6 -> all correct -> trend improving
#     large_amounts fraudster randomly steals Jane OR Bob. We detect which was stolen
#     and use the safe token. Both tokens have MID-001 history (T4 or T5), so
#     new_merchant never fires. Score = merchant_trusted(-10) -> max(0,-10)=0 -> approve.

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
Write-Output "=== Phase 8e-iv: Adaptive Learning ==="
Write-Output ""

# ── T01: /game/start resets adaptive learning state ──────────────────────────
$r = curl.exe -s -X POST "$base/game/start"
Write-Output $r
Check "T01 game/start returns started" $r "started"

# ── T02: GET /fraud/learning/summary — disabled by default ───────────────────
$r = curl.exe -s "$base/fraud/learning/summary"
Write-Output $r
Check "T02a learning disabled by default" $r '"enabled":false'
Check "T02b total_decisions is 0" $r '"total_decisions":0'
Check "T02c trend is stable" $r '"trend":"stable"'

# ── T03: POST /fraud/learning/enable ─────────────────────────────────────────
$r = curl.exe -s -X POST "$base/fraud/learning/enable"
Write-Output $r
Check "T03 learning enabled" $r '"enabled":true'

# ── T04: Legitimate transaction — correct decision recorded ───────────────────
# Jane at MID-001 (first time) -> score=10 (new_merchant+20, merchant_trusted-10)
# threshold=60: 10 < 30 -> approve; is_fraud=False -> legitimate_approved
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -FilePath "$env:TEMP\t04_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t04_body.json"
Write-Output $r
Check "T04a transaction authorized" $r "authorized"

$r = curl.exe -s "$base/fraud/learning/summary"
Write-Output $r
Check "T04b total_decisions > 0" $r '"total_decisions":1'
Check "T04c correct decisions recorded" $r '"correct":1'

# ── T05: Set threshold to 10 — Bob at MID-001 triggers false positive ─────────
# Bob's first visit to MID-001: new_merchant(+20) + merchant_trusted(-10) = 10
# threshold=10: 10 >= 10 -> decline; is_fraud=False -> false_positive
# -> threshold auto-adjusts from 10 -> 11, threshold_adjustments=1
'{"threshold":10}' | Out-File -FilePath "$env:TEMP\t05_thresh.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/threshold" -H "Content-Type: application/json" -d "@$env:TEMP\t05_thresh.json"
Write-Output $r
Check "T05a threshold set to 10" $r '"new_threshold":10'

'{"payment_token":"4222220000001002","merchant_id":"MID-001","amount":64.20}' | Out-File -FilePath "$env:TEMP\t05_auth.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t05_auth.json"
Write-Output $r
Check "T05b false positive - transaction declined" $r "declined"

$r = curl.exe -s "$base/fraud/learning/summary"
Write-Output $r
Check "T05c threshold_adjustments is 1" $r '"threshold_adjustments":1'
Check "T05d current_threshold is 11" $r '"current_threshold":11'
Check "T05e incorrect count is 1" $r '"incorrect":1'

# ── T06: Switch to aggressive, let fraud slip through, auto-adjust down ───────
# aggressive threshold=80; inject large_amounts fraudster
# score=20 (amount_anomaly+30, merchant_trusted-10) < 30 -> approve -> fraud missed
# -> threshold adjusts from 80 -> 78, threshold_adjustments=2
'{"profile_name":"aggressive"}' | Out-File -FilePath "$env:TEMP\t06_profile.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/issuer/profile" -H "Content-Type: application/json" -d "@$env:TEMP\t06_profile.json"
Write-Output $r
Check "T06a switched to aggressive" $r '"new_profile":"aggressive"'

'{"fraud_profile":"large_amounts"}' | Out-File -FilePath "$env:TEMP\t06_inject.json" -Encoding utf8
$r_inject = curl.exe -s -X POST "$base/fraud/consumer/inject" -H "Content-Type: application/json" -d "@$env:TEMP\t06_inject.json"
Write-Output $r_inject
[System.IO.File]::WriteAllText("$env:TEMP\t06_inject_resp.json", $r_inject)
$fc_id = python.exe -c "import json; d=json.load(open(r'$env:TEMP\t06_inject_resp.json')); print(d.get('fraudulent_consumer_id','NONE'))"
Write-Output "  fc_id=$fc_id"

"{`"fraudulent_consumer_id`":`"$fc_id`",`"merchant_id`":`"MID-001`"}" | Out-File -FilePath "$env:TEMP\t06_attempt.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/consumer/attempt" -H "Content-Type: application/json" -d "@$env:TEMP\t06_attempt.json"
Write-Output $r
Check "T06b fraud slips through (authorized)" $r "authorized"

$r = curl.exe -s "$base/fraud/learning/summary"
Write-Output $r
Check "T06c threshold_adjustments is 2" $r '"threshold_adjustments":2'

# ── T07: Switch to balanced, run 5 correct decisions -> trend improving ───────
'{"profile_name":"balanced"}' | Out-File -FilePath "$env:TEMP\t07_profile.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/issuer/profile" -H "Content-Type: application/json" -d "@$env:TEMP\t07_profile.json"
Write-Output $r
Check "T07a switched to balanced" $r '"new_profile":"balanced"'

$t07_token = python.exe -c "import json; d=json.load(open(r'$env:TEMP\t06_inject_resp.json')); stolen=d.get('payment_token',''); print('4222220000001002' if '4111110000001001' in stolen else '4111110000001001')"
Write-Output "  t07_safe_token=$t07_token"
"{`"payment_token`":`"$t07_token`",`"merchant_id`":`"MID-001`",`"amount`":64.20}" | Out-File -FilePath "$env:TEMP\t07_auth.json" -Encoding utf8
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_auth.json" | Out-Null
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_auth.json" | Out-Null
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_auth.json" | Out-Null
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_auth.json" | Out-Null
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_auth.json" | Out-Null

$r = curl.exe -s "$base/fraud/learning/summary"
Write-Output $r
Check "T07b trend is improving" $r '"trend":"improving"'

# ── T08: GET /fraud/issuer/profile — balanced restored, override cleared ──────
$r = curl.exe -s "$base/fraud/issuer/profile"
Write-Output $r
Check "T08a profile is balanced" $r '"active_profile":"balanced"'
Check "T08b threshold is 60" $r '"risk_threshold":60'
Check "T08c manually_overridden is false" $r '"manually_overridden":false'

# ── T09: GET /fraud/learning/log — has entries ────────────────────────────────
$r = curl.exe -s "$base/fraud/learning/log"
Write-Output $r
Check "T09a log has entries" $r '"total_entries"'
Check "T09b enabled field present" $r '"enabled"'
Check "T09c log array present" $r '"log"'

# ── T10: POST /fraud/learning/disable ────────────────────────────────────────
$r = curl.exe -s -X POST "$base/fraud/learning/disable"
Write-Output $r
Check "T10a learning disabled" $r '"enabled":false'

$r = curl.exe -s "$base/fraud/learning/summary"
Write-Output $r
Check "T10b summary shows disabled" $r '"enabled":false'

Write-Output ""
Write-Output "=== Results: $pass passed, $fail failed ==="
Write-Output ""
