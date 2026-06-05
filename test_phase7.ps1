# Phase 7 Smoke Tests — every endpoint, flat pattern, @file bodies
# Run with: powershell -ExecutionPolicy Bypass -File test_phase7.ps1

$BASE = "http://localhost:8000"
$PASS = 0
$FAIL = 0

function Check($label, $got, $expected) {
    if ($got -eq $expected) {
        Write-Host "  PASS: $label" -ForegroundColor Green
        $script:PASS++
    } else {
        Write-Host "  FAIL: $label (got '$got', expected '$expected')" -ForegroundColor Red
        $script:FAIL++
    }
}

function Extract($file, $key) {
    python -c "import json; d=json.load(open('$file')); print(d.get('$key',''))"
}

function Body($json) {
    $json | Out-File -Encoding ascii tmp7_body.json
}

Write-Host "=== Phase 7 Smoke Tests ===" -ForegroundColor Cyan

# ── Health ────────────────────────────────────────────────────────────────────
Write-Host "`n-- Health --"
curl.exe -s "$BASE/health" | Out-File -Encoding ascii tmp7.json
$status = Extract tmp7.json status
$version = Extract tmp7.json version
Check "GET /health status" $status "ok"
Check "GET /health version" $version "1.0.0"

# ── Game start ────────────────────────────────────────────────────────────────
Write-Host "`n-- Game Start --"
curl.exe -s -X POST "$BASE/game/start" | Out-File -Encoding ascii tmp7.json
$g_status = Extract tmp7.json status
$g_score = Extract tmp7.json score
$g_rank = Extract tmp7.json rank
$g_ts = Extract tmp7.json timestamp
Check "POST /game/start status" $g_status "started"
Check "POST /game/start score" $g_score "0"
Check "POST /game/start has rank" ($g_rank -ne "") "True"
Check "POST /game/start has timestamp" ($g_ts -ne "") "True"

# ── Game state ────────────────────────────────────────────────────────────────
Write-Host "`n-- Game State --"
curl.exe -s "$BASE/game/state" | Out-File -Encoding ascii tmp7.json
$gs_score = Extract tmp7.json score
$gs_rank = Extract tmp7.json rank
$gs_ts = Extract tmp7.json timestamp
$gs_msg = Extract tmp7.json message
Check "GET /game/state has score" ($gs_score -ne "") "True"
Check "GET /game/state has rank" ($gs_rank -ne "") "True"
Check "GET /game/state has timestamp" ($gs_ts -ne "") "True"
Check "GET /game/state has message" ($gs_msg -ne "") "True"

# ── Game score ────────────────────────────────────────────────────────────────
Write-Host "`n-- Game Score --"
curl.exe -s "$BASE/game/score" | Out-File -Encoding ascii tmp7.json
$sc_score = Extract tmp7.json score
$sc_rank = Extract tmp7.json rank
$sc_ts = Extract tmp7.json timestamp
Check "GET /game/score score=0" $sc_score "0"
Check "GET /game/score has rank" ($sc_rank -ne "") "True"
Check "GET /game/score has timestamp" ($sc_ts -ne "") "True"

# ── Game stats ────────────────────────────────────────────────────────────────
Write-Host "`n-- Game Stats --"
curl.exe -s "$BASE/game/stats" | Out-File -Encoding ascii tmp7.json
$st_score = Extract tmp7.json score
$st_rank = Extract tmp7.json rank
$st_ts = Extract tmp7.json timestamp
$st_msg = Extract tmp7.json message
Check "GET /game/stats has score" ($st_score -ne "") "True"
Check "GET /game/stats has rank" ($st_rank -ne "") "True"
Check "GET /game/stats has timestamp" ($st_ts -ne "") "True"
Check "GET /game/stats has message" ($st_msg -ne "") "True"

# ── Consumers ─────────────────────────────────────────────────────────────────
Write-Host "`n-- State: Consumers --"
curl.exe -s "$BASE/game/state/consumers" | Out-File -Encoding ascii tmp7.json
$con_meta = python -c "import json; d=json.load(open('tmp7.json')); m=d.get('_meta',{}); print(m.get('score',''))"
$con_ts = python -c "import json; d=json.load(open('tmp7.json')); m=d.get('_meta',{}); print(m.get('timestamp',''))"
Check "GET /game/state/consumers _meta.score" ($con_meta -ne "") "True"
Check "GET /game/state/consumers _meta.timestamp" ($con_ts -ne "") "True"

# ── Merchants ─────────────────────────────────────────────────────────────────
Write-Host "`n-- State: Merchants --"
curl.exe -s "$BASE/game/state/merchants" | Out-File -Encoding ascii tmp7.json
$mer_meta = python -c "import json; d=json.load(open('tmp7.json')); m=d.get('_meta',{}); print(m.get('score',''))"
Check "GET /game/state/merchants _meta.score" ($mer_meta -ne "") "True"

# ── Issuer ────────────────────────────────────────────────────────────────────
Write-Host "`n-- State: Issuer --"
curl.exe -s "$BASE/game/state/issuer" | Out-File -Encoding ascii tmp7.json
$iss_score = Extract tmp7.json score
$iss_rank = Extract tmp7.json rank
$iss_ts = Extract tmp7.json timestamp
Check "GET /game/state/issuer has score" ($iss_score -ne "") "True"
Check "GET /game/state/issuer has rank" ($iss_rank -ne "") "True"
Check "GET /game/state/issuer has timestamp" ($iss_ts -ne "") "True"

# ── Events log ────────────────────────────────────────────────────────────────
Write-Host "`n-- Events Log --"
curl.exe -s "$BASE/game/events/log" | Out-File -Encoding ascii tmp7.json
$ev_score = Extract tmp7.json score
$ev_rank = Extract tmp7.json rank
$ev_ts = Extract tmp7.json timestamp
$ev_msg = Extract tmp7.json message
Check "GET /game/events/log has score" ($ev_score -ne "") "True"
Check "GET /game/events/log has rank" ($ev_rank -ne "") "True"
Check "GET /game/events/log has timestamp" ($ev_ts -ne "") "True"
Check "GET /game/events/log has message" ($ev_msg -ne "") "True"

# ── Input validation — authorize ──────────────────────────────────────────────
Write-Host "`n-- Input Validation: Authorize --"
Body '{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":-50}'
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$err_code = Extract tmp7.json code
Check "authorize negative amount -> VALIDATION_ERROR" $err_code "VALIDATION_ERROR"

Body '{"payment_token":"   ","merchant_id":"MID-001","amount":10}'
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$err_code2 = Extract tmp7.json code
Check "authorize empty token -> VALIDATION_ERROR" $err_code2 "VALIDATION_ERROR"

Body '{"payment_token":"4111110000001001","merchant_id":"  ","amount":10}'
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$err_code3 = Extract tmp7.json code
Check "authorize empty merchant_id -> VALIDATION_ERROR" $err_code3 "VALIDATION_ERROR"

# ── Settle a transaction for dispute tests ────────────────────────────────────
Write-Host "`n-- Settle a transaction for dispute tests --"
Body '{"payment_token":"4111110000001001","merchant_id":"MID-001","amount":50.00}'
curl.exe -s -X POST "$BASE/transactions/authorize" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$val_txn = Extract tmp7.json transaction_id

curl.exe -s -X POST "$BASE/transactions/$val_txn/capture" | Out-File -Encoding ascii tmp7.json
curl.exe -s -X POST "$BASE/batch/clear" | Out-File -Encoding ascii tmp7.json
curl.exe -s -X POST "$BASE/settlement/run" | Out-File -Encoding ascii tmp7.json
$settle_status = Extract tmp7.json status
Check "setup: transaction settled" $settle_status "settled"

# ── Input validation — disputes ───────────────────────────────────────────────
Write-Host "`n-- Input Validation: Disputes --"
Body '{"reason":"short"}'
curl.exe -s -X POST "$BASE/disputes/$val_txn" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$d_err = Extract tmp7.json code
Check "dispute short reason -> VALIDATION_ERROR" $d_err "VALIDATION_ERROR"

Body '{"reason":""}'
curl.exe -s -X POST "$BASE/disputes/$val_txn" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$d_err2 = Extract tmp7.json code
Check "dispute empty reason -> VALIDATION_ERROR" $d_err2 "VALIDATION_ERROR"

Body '{"reason":"Item was defective and merchant refused refund"}'
curl.exe -s -X POST "$BASE/disputes/$val_txn" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$d_id = Extract tmp7.json dispute_id
$d_ts = Extract tmp7.json timestamp
$d_rank = Extract tmp7.json rank
Check "dispute open has dispute_id" ($d_id -ne "") "True"
Check "dispute open has timestamp" ($d_ts -ne "") "True"
Check "dispute open has rank" ($d_rank -ne "") "True"

Body '{"response":"","accept":false}'
curl.exe -s -X POST "$BASE/disputes/$d_id/respond" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$r_err = Extract tmp7.json code
Check "dispute respond empty response -> VALIDATION_ERROR" $r_err "VALIDATION_ERROR"

# ── Full dispute lifecycle ─────────────────────────────────────────────────────
Write-Host "`n-- Dispute Lifecycle --"
Body '{"response":"We have proof of delivery signed by customer","accept":false}'
curl.exe -s -X POST "$BASE/disputes/$d_id/respond" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$r_status = Extract tmp7.json status
$r_ts = Extract tmp7.json timestamp
$r_rank = Extract tmp7.json rank
Check "dispute respond status=merchant_contested" $r_status "merchant_contested"
Check "dispute respond has timestamp" ($r_ts -ne "") "True"
Check "dispute respond has rank" ($r_rank -ne "") "True"

Body '{"found_for_consumer":false}'
curl.exe -s -X POST "$BASE/disputes/$d_id/adjudicate" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$a_status = Extract tmp7.json status
$a_ts = Extract tmp7.json timestamp
$a_rank = Extract tmp7.json rank
Check "adjudicate status=resolved_merchant" $a_status "resolved_merchant"
Check "adjudicate has timestamp" ($a_ts -ne "") "True"
Check "adjudicate has rank" ($a_rank -ne "") "True"

# ── Disputes list and get ─────────────────────────────────────────────────────
Write-Host "`n-- Disputes List --"
curl.exe -s "$BASE/disputes" | Out-File -Encoding ascii tmp7.json
$dl_ts = Extract tmp7.json timestamp
$dl_rank = Extract tmp7.json rank
$dl_msg = Extract tmp7.json message
Check "GET /disputes has timestamp" ($dl_ts -ne "") "True"
Check "GET /disputes has rank" ($dl_rank -ne "") "True"
Check "GET /disputes has message" ($dl_msg -ne "") "True"

curl.exe -s "$BASE/disputes/$d_id" | Out-File -Encoding ascii tmp7.json
$dg_ts = Extract tmp7.json timestamp
$dg_rank = Extract tmp7.json rank
Check "GET /disputes/{id} has timestamp" ($dg_ts -ne "") "True"
Check "GET /disputes/{id} has rank" ($dg_rank -ne "") "True"

# ── 404 error format ──────────────────────────────────────────────────────────
Write-Host "`n-- Error Format --"
curl.exe -s "$BASE/disputes/no-such-id" | Out-File -Encoding ascii tmp7.json
$nf_err = Extract tmp7.json error
$nf_code = Extract tmp7.json code
Check "404 has error field" ($nf_err -ne "") "True"
Check "404 code=NOT_FOUND" $nf_code "NOT_FOUND"

# ── Leaderboard submit + get ──────────────────────────────────────────────────
Write-Host "`n-- Leaderboard --"
Body '{"player_name":"TestPlayer"}'
curl.exe -s -X POST "$BASE/game/leaderboard/submit" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$lb_score = Extract tmp7.json score
$lb_rank = Extract tmp7.json rank
$lb_ts = Extract tmp7.json timestamp
Check "leaderboard submit has score" ($lb_score -ne "") "True"
Check "leaderboard submit has rank" ($lb_rank -ne "") "True"
Check "leaderboard submit has timestamp" ($lb_ts -ne "") "True"

curl.exe -s "$BASE/game/leaderboard" | Out-File -Encoding ascii tmp7.json
$gl_ts = Extract tmp7.json timestamp
$gl_rank = Extract tmp7.json rank
$gl_msg = Extract tmp7.json message
Check "GET /game/leaderboard has timestamp" ($gl_ts -ne "") "True"
Check "GET /game/leaderboard has rank" ($gl_rank -ne "") "True"
Check "GET /game/leaderboard has message" ($gl_msg -ne "") "True"

# ── Game loop ─────────────────────────────────────────────────────────────────
Write-Host "`n-- Game Loop --"
curl.exe -s -X POST "$BASE/game/reset" | Out-File -Encoding ascii tmp7.json
Body '{"rounds":2,"speed":"fast"}'
curl.exe -s -X POST "$BASE/game/loop/run" -H "Content-Type: application/json" -d "@tmp7_body.json" | Out-File -Encoding ascii tmp7.json
$lp_score = Extract tmp7.json score
$lp_rank = Extract tmp7.json rank
$lp_ts = Extract tmp7.json timestamp
$lp_msg = Extract tmp7.json message
Check "loop/run has score" ($lp_score -ne "") "True"
Check "loop/run has rank" ($lp_rank -ne "") "True"
Check "loop/run has timestamp" ($lp_ts -ne "") "True"
Check "loop/run has message" ($lp_msg -ne "") "True"

# ── Game reset ────────────────────────────────────────────────────────────────
Write-Host "`n-- Game Reset --"
curl.exe -s -X POST "$BASE/game/reset" | Out-File -Encoding ascii tmp7.json
$reset_status = Extract tmp7.json status
$reset_ts = Extract tmp7.json timestamp
Check "POST /game/reset status" $reset_status "reset"
Check "POST /game/reset has timestamp" ($reset_ts -ne "") "True"

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Results: $PASS passed, $FAIL failed ===" -ForegroundColor Cyan
if ($FAIL -eq 0) {
    Write-Host "All smoke tests passed!" -ForegroundColor Green
} else {
    Write-Host "$FAIL test(s) failed. Check server logs." -ForegroundColor Red
}

Remove-Item -Force tmp7.json -ErrorAction SilentlyContinue
Remove-Item -Force tmp7_body.json -ErrorAction SilentlyContinue
