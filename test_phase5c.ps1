# Phase 5c - Leaderboard Test Script
# Simplified: no loops, no nested blocks, no ConvertFrom-Json.
# Run from C:\EverydaySec\cc-game with the server running on port 8000.
# Server start: python -m uvicorn main:app --reload --port 8000

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5c: Leaderboard" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Body files
'{"rounds":5,"speed":"fast"}' | Out-File -Encoding utf8 body_loop5.json
'{"rounds":3,"speed":"fast"}' | Out-File -Encoding utf8 body_loop3.json
'{"player_name":"Alice"}' | Out-File -Encoding utf8 body_alice.json
'{"player_name":"Bob"}' | Out-File -Encoding utf8 body_bob.json
'{"player_name":""}' | Out-File -Encoding utf8 body_empty_name.json
'{"player_name":"ThisNameIsWayTooLongForTheLeaderboard"}' | Out-File -Encoding utf8 body_long_name.json

# Test 1: Start fresh game
Write-Host ""
Write-Host "--- TEST 1: START FRESH GAME ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/start
Write-Host $r
$score = Write-Output $r | python get_field.py score
Write-Host "  >> score=$score" -ForegroundColor Cyan

# Test 2: Run 5 rounds to build a score
Write-Host ""
Write-Host "--- TEST 2: RUN 5 ROUNDS FAST ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop5.json"
Write-Host $r
$final_score = Write-Output $r | python get_field.py final_score
$final_rank = Write-Output $r | python get_field.py final_rank
Write-Host "  >> final_score=$final_score  final_rank=$final_rank" -ForegroundColor Cyan

# Test 3: Submit score as Alice
Write-Host ""
Write-Host "--- TEST 3: SUBMIT SCORE AS ALICE ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/leaderboard/submit -H "Content-Type: application/json" -d "@body_alice.json"
Write-Host $r
$status = Write-Output $r | python get_field.py status
$position = Write-Output $r | python get_field.py position
$score = Write-Output $r | python get_field.py score
$rank_title = Write-Output $r | python get_field.py rank_title
Write-Host "  >> status=$status  position=$position  score=$score  rank_title=$rank_title" -ForegroundColor Cyan

# Test 4: Run 3 more rounds
Write-Host ""
Write-Host "--- TEST 4: RUN 3 MORE ROUNDS FAST ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/loop/run -H "Content-Type: application/json" -d "@body_loop3.json"
Write-Host $r
$final_score = Write-Output $r | python get_field.py final_score
$final_rank = Write-Output $r | python get_field.py final_rank
Write-Host "  >> final_score=$final_score  final_rank=$final_rank" -ForegroundColor Cyan

# Test 5: Submit score as Bob
Write-Host ""
Write-Host "--- TEST 5: SUBMIT SCORE AS BOB ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/leaderboard/submit -H "Content-Type: application/json" -d "@body_bob.json"
Write-Host $r
$status = Write-Output $r | python get_field.py status
$position = Write-Output $r | python get_field.py position
$score = Write-Output $r | python get_field.py score
$rank_title = Write-Output $r | python get_field.py rank_title
Write-Host "  >> status=$status  position=$position  score=$score  rank_title=$rank_title" -ForegroundColor Cyan

# Test 6: View leaderboard
Write-Host ""
Write-Host "--- TEST 6: VIEW LEADERBOARD ---" -ForegroundColor Cyan
$r = curl.exe -s http://localhost:8000/game/leaderboard
Write-Host $r
$total_entries = Write-Output $r | python get_field.py total_entries
Write-Host "  >> total_entries=$total_entries" -ForegroundColor Cyan

# Test 7: Empty name validation (expect 400)
Write-Host ""
Write-Host "--- TEST 7: EMPTY PLAYER NAME (expect 400) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/leaderboard/submit -H "Content-Type: application/json" -d "@body_empty_name.json"
Write-Host $r
$detail = Write-Output $r | python get_field.py detail
Write-Host "  >> detail=$detail" -ForegroundColor Cyan

# Test 8: Name too long validation (expect 400)
Write-Host ""
Write-Host "--- TEST 8: NAME TOO LONG (expect 400) ---" -ForegroundColor Cyan
$r = curl.exe -s -X POST http://localhost:8000/game/leaderboard/submit -H "Content-Type: application/json" -d "@body_long_name.json"
Write-Host $r
$detail = Write-Output $r | python get_field.py detail
Write-Host "  >> detail=$detail" -ForegroundColor Cyan

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Phase 5c Tests Complete" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

