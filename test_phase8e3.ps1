# Phase 8e-iii: Issuer Risk Profiles — 10 tests
# Run with: .\test_phase8e3.ps1
# Requires: uvicorn running on localhost:8000
#
# Test 5 uses MID-003 (casino) which scores 60 under any profile.
#   conservative (threshold=40): 60 >= 40 -> decline  [caught]
#   balanced     (threshold=60): 60 >= 60 -> decline  [also caught at boundary]
#   aggressive   (threshold=80): 60 in [30,80) -> review [not caught]
# This clearly shows conservative being more restrictive than aggressive.
#
# Test 7 pre-warms both tokens at MID-001 so new_merchant doesn't fire,
# then fraud attempt scores: amount_anomaly(+30) + merchant_trusted(-10) = 20 < 30
# => directly approved, demonstrating fraud slipping through with aggressive (threshold=80).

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
Write-Output "=== Phase 8e-iii: Issuer Risk Profiles ==="
Write-Output ""

# ── T01: /game/start resets state including profile back to balanced ──────────
$r = curl.exe -s -X POST "$base/game/start"
Write-Output $r
Check "T01 game/start returns started" $r "started"

# ── T02: GET /fraud/issuer/profiles — all three profiles listed ───────────────
$r = curl.exe -s "$base/fraud/issuer/profiles"
Write-Output $r
Check "T02a all profiles returned" $r "conservative"
Check "T02b aggressive profile listed" $r "aggressive"
Check "T02c active profile is balanced" $r '"active_profile":"balanced"'

# ── T03: GET /fraud/issuer/profile — balanced, threshold 60, not overridden ──
$r = curl.exe -s "$base/fraud/issuer/profile"
Write-Output $r
Check "T03a active profile balanced" $r '"active_profile":"balanced"'
Check "T03b threshold is 60" $r '"risk_threshold":60'
Check "T03c not manually overridden" $r '"manually_overridden":false'

# ── T04: Switch to conservative — threshold should change to 40 ───────────────
'{"profile_name":"conservative"}' | Out-File -FilePath "$env:TEMP\t04_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/issuer/profile" -H "Content-Type: application/json" -d "@$env:TEMP\t04_body.json"
Write-Output $r
Check "T04a new profile is conservative" $r '"new_profile":"conservative"'
Check "T04b new threshold is 40" $r '"new_threshold":40'

# ── T05: Conservative catches high-risk transaction ──────────────────────────
# MID-003 (casino): new_merchant(+20) + high_risk_mcc(+25) + merchant_elevated(+15) = 60
# conservative threshold=40: 60 >= 40 -> decline
'{"payment_token":"4111110000001001","merchant_id":"MID-003","amount":64.20}' | Out-File -FilePath "$env:TEMP\t05_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t05_body.json"
Write-Output $r
Check "T05 conservative declines score-60 transaction" $r "declined"

# ── T06: Switch to aggressive — threshold should change to 80 ─────────────────
'{"profile_name":"aggressive"}' | Out-File -FilePath "$env:TEMP\t06_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/issuer/profile" -H "Content-Type: application/json" -d "@$env:TEMP\t06_body.json"
Write-Output $r
Check "T06a new profile is aggressive" $r '"new_profile":"aggressive"'
Check "T06b new threshold is 80" $r '"new_threshold":80'

# ── T07: Fraud slips through with aggressive threshold ────────────────────────
# Pre-warm both tokens at MID-001 so new_merchant won't fire for the stolen token.
# Score will then be: amount_anomaly(+30) + merchant_trusted(-10) = 20 < 30 -> approve
'{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":64.20}' | Out-File -FilePath "$env:TEMP\t07_warm1.json" -Encoding utf8
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_warm1.json" | Out-Null

'{"payment_token":"4222220000001002","merchant_id":"MID-001","amount":64.20}' | Out-File -FilePath "$env:TEMP\t07_warm2.json" -Encoding utf8
curl.exe -s -X POST "$base/transactions/authorize" -H "Content-Type: application/json" -d "@$env:TEMP\t07_warm2.json" | Out-Null

# Inject large_amounts fraudster (steals Jane or Bob's token — both are pre-warmed at MID-001)
'{"fraud_profile":"large_amounts"}' | Out-File -FilePath "$env:TEMP\t07_inject.json" -Encoding utf8
$r_inject = curl.exe -s -X POST "$base/fraud/consumer/inject" -H "Content-Type: application/json" -d "@$env:TEMP\t07_inject.json"
Write-Output $r_inject
[System.IO.File]::WriteAllText("$env:TEMP\t07_inject_resp.json", $r_inject)
$fc_id = python.exe -c "import json; d=json.load(open(r'$env:TEMP\t07_inject_resp.json')); print(d.get('fraudulent_consumer_id','NONE'))"
Write-Output "  fc_id=$fc_id"

# Attempt at MID-001: score=20 < 30 -> approve -> fraud slips through
"{`"fraudulent_consumer_id`":`"$fc_id`",`"merchant_id`":`"MID-001`"}" | Out-File -FilePath "$env:TEMP\t07_attempt.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/consumer/attempt" -H "Content-Type: application/json" -d "@$env:TEMP\t07_attempt.json"
Write-Output $r
Check "T07 fraud slips through aggressive (authorized)" $r "authorized"

# ── T08: Switch back to balanced — threshold 60, override cleared ─────────────
'{"profile_name":"balanced"}' | Out-File -FilePath "$env:TEMP\t08_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/issuer/profile" -H "Content-Type: application/json" -d "@$env:TEMP\t08_body.json"
Write-Output $r
Check "T08a switched back to balanced" $r '"new_profile":"balanced"'

$r = curl.exe -s "$base/fraud/issuer/profile"
Write-Output $r
Check "T08b threshold is 60" $r '"risk_threshold":60'
Check "T08c manually_overridden is false" $r '"manually_overridden":false'

# ── T09: Manual threshold override — should set override flag ────────────────
'{"threshold":35}' | Out-File -FilePath "$env:TEMP\t09_body.json" -Encoding utf8
$r = curl.exe -s -X POST "$base/fraud/threshold" -H "Content-Type: application/json" -d "@$env:TEMP\t09_body.json"
Write-Output $r
Check "T09a manual override response" $r "manual_override_active"

$r = curl.exe -s "$base/fraud/issuer/profile"
Write-Output $r
Check "T09b manually_overridden is true" $r '"manually_overridden":true'
Check "T09c threshold is now 35" $r '"risk_threshold":35'
Check "T09d profile still balanced" $r '"active_profile":"balanced"'

# ── T10: GET /game/score ──────────────────────────────────────────────────────
$r = curl.exe -s "$base/game/score"
Write-Output $r
Check "T10 game/score returns score field" $r "score"

Write-Output ""
Write-Output "=== Results: $pass passed, $fail failed ==="
Write-Output ""
