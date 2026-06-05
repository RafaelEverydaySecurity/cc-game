# test_phase5e.ps1 — Phase 5e: Stats and Polish

Write-Host "=== Phase 5e: Stats and Polish ===" -ForegroundColor Cyan

# Test 1 — Start fresh game
Write-Host "`n--- Test 1: Start fresh game (POST /game/start) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Output $r

# Test 2 — Run 5 loop rounds to generate data
Write-Host "`n--- Test 2: Run 5 loop rounds (POST /game/loop/run) ---" -ForegroundColor Cyan
'{"rounds":5,"speed":"fast"}' | Out-File -Encoding utf8 body_loop5.json
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop5.json"
Write-Output $r

# Test 3 — Check stats
Write-Host "`n--- Test 3: Detailed stats (GET /game/stats) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/stats
Write-Output $r

# Test 4 — Check events log
Write-Host "`n--- Test 4: Events log (GET /game/events/log) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/events/log
Write-Output $r

# Test 5 — Check game state includes network_health in meta
Write-Host "`n--- Test 5: Game state — verify meta.network_health present (GET /game/state) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/state
Write-Output $r

# Test 6 — Submit to leaderboard
Write-Host "`n--- Test 6: Submit to leaderboard (POST /game/leaderboard/submit) ---" -ForegroundColor Cyan
'{"player_name":"TestPlayer"}' | Out-File -Encoding utf8 body_submit.json
$r = curl.exe -s -X POST http://localhost:8000/game/leaderboard/submit -H "Content-Type: application/json" -d "@body_submit.json"
Write-Output $r

# Test 7 — Reset game and verify network_health resets
Write-Host "`n--- Test 7a: Reset game (POST /game/reset) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/reset
Write-Output $r
Write-Host "`n--- Test 7b: Verify network_health reset to 0 (GET /game/state) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/state
Write-Output $r

# Test 8 — Verify leaderboard persists after reset
Write-Host "`n--- Test 8: Leaderboard persists after reset (GET /game/leaderboard) ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/leaderboard
Write-Output $r
