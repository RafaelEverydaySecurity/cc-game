# Phase 5b - Game Loop Test Script
# Simplified: no loops, no nested blocks, no ConvertFrom-Json.
# Run from C:\EverydaySec\cc-game with the server running on port 8000.
# Server start: python -m uvicorn main:app --reload --port 8000

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5b: Game Loop" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Body files
'{"rounds":3,"speed":"fast"}' | Out-File -Encoding utf8 body_loop3.json
'{"rounds":5,"speed":"fast"}' | Out-File -Encoding utf8 body_loop5.json
'{"rounds":25,"speed":"fast"}' | Out-File -Encoding utf8 body_loop25.json
'{"rounds":3,"speed":"turbo"}' | Out-File -Encoding utf8 body_loop_turbo.json

# Test 1: Start fresh game
Write-Host ""
Write-Host "--- TEST 1: START FRESH GAME ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Host $r
$score = Write-Output $r | python get_field.py score
$rank = Write-Output $r | python get_field.py rank
Write-Host "  >> score=$score  rank=$rank" -ForegroundColor Cyan

# Test 2: Run 3 rounds fast
Write-Host ""
Write-Host "--- TEST 2: RUN 3 ROUNDS FAST ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop3.json"
Write-Host $r
$rounds_completed = Write-Output $r | python get_field.py rounds_completed
$score_change = Write-Output $r | python get_field.py total_score_change
$final_score = Write-Output $r | python get_field.py final_score
$final_rank = Write-Output $r | python get_field.py final_rank
$game_over = Write-Output $r | python get_field.py game_over
Write-Host "  >> rounds_completed=$rounds_completed  total_score_change=$score_change  final_score=$final_score" -ForegroundColor Cyan
Write-Host "  >> final_rank=$final_rank  game_over=$game_over" -ForegroundColor Cyan

# Test 3: Check score after 3-round loop
Write-Host ""
Write-Host "--- TEST 3: CHECK SCORE AFTER 3-ROUND LOOP ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/score
Write-Host $r
$score = Write-Output $r | python get_field.py score
$rank = Write-Output $r | python get_field.py rank
Write-Host "  >> score=$score  rank=$rank" -ForegroundColor Cyan

# Test 4: Run 5 rounds fast
Write-Host ""
Write-Host "--- TEST 4: RUN 5 ROUNDS FAST ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop5.json"
Write-Host $r
$rounds_completed = Write-Output $r | python get_field.py rounds_completed
$score_change = Write-Output $r | python get_field.py total_score_change
$final_score = Write-Output $r | python get_field.py final_score
$final_rank = Write-Output $r | python get_field.py final_rank
$game_over = Write-Output $r | python get_field.py game_over
Write-Host "  >> rounds_completed=$rounds_completed  total_score_change=$score_change  final_score=$final_score" -ForegroundColor Cyan
Write-Host "  >> final_rank=$final_rank  game_over=$game_over" -ForegroundColor Cyan

# Test 5: Check final score and rank
Write-Host ""
Write-Host "--- TEST 5: CHECK FINAL SCORE AND RANK ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/score
Write-Host $r
$score = Write-Output $r | python get_field.py score
$rank = Write-Output $r | python get_field.py rank
Write-Host "  >> score=$score  rank=$rank" -ForegroundColor Cyan

# Test 6: Validation - rounds=25 (expect 400)
Write-Host ""
Write-Host "--- TEST 6: INVALID ROUNDS=25 (expect 400) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop25.json"
Write-Host $r
$detail = Write-Output $r | python get_field.py detail
Write-Host "  >> detail=$detail" -ForegroundColor Cyan

# Test 7: Validation - speed=turbo (expect 400)
Write-Host ""
Write-Host "--- TEST 7: INVALID SPEED=turbo (expect 400) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop_turbo.json"
Write-Host $r
$detail = Write-Output $r | python get_field.py detail
Write-Host "  >> detail=$detail" -ForegroundColor Cyan

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5b Tests Complete" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

