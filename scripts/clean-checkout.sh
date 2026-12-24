#!/usr/bin/env bash
set -euo pipefail

echo "=== Starting 3-service stack ==="
docker compose down -v --remove-orphans
docker compose up --build --wait
trap 'docker compose down -v' EXIT

echo "=== Checking health endpoints ==="
curl -sf http://127.0.0.1:8000/health
echo ""
curl -sf http://127.0.0.1:8501/_stcore/health
echo ""

echo "=== Creating sample game ==="
curl -sf -X POST http://127.0.0.1:8000/games \
  -H "Content-Type: application/json" \
  -d '{"title":"Metro 2033","platform":"PC","genre":"Horror, Shooter","status":"playing","hours_played":4.0,"estimated_hours":9.0}'
echo ""

echo "=== Verifying persistence across backend restart ==="
docker compose restart backend
sleep 3
curl -sf http://127.0.0.1:8000/games | grep -q "Metro 2033"
echo "Persistence OK"

echo "=== Testing AI recommendation end-to-end ==="
curl -sf -X POST http://127.0.0.1:8000/games/recommend \
  -H "Content-Type: application/json" \
  -d '{"mood":"dark horror","available_minutes":60,"play_preference":"all","priority":"continue"}'
echo ""
echo "=== Clean checkout smoke check PASSED ==="
