#!/bin/bash
# Keeps Inaya server + Cloudflare quick tunnel alive and announces the URL on ntfy.
D="$HOME/indus-tts"; cd "$D"
TOPIC="awaaz-inaya-7f3c91d2a4"
while true; do
  pkill -f "indus-tts/server.py" 2>/dev/null; pkill -f "cloudflared tunnel --url http://127.0.0.1:8765" 2>/dev/null
  PORT=8765 nice -n 10 ./venv/bin/python "$D/server.py" >> server.log 2>&1 &
  SP=$!
  for i in $(seq 1 90); do curl -sf http://127.0.0.1:8765/health >/dev/null && break; sleep 2; done
  : > tunnel.log
  ./cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8765 >> tunnel.log 2>&1 &
  TP=$!
  URL=""
  for i in $(seq 1 60); do URL=$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' tunnel.log | head -1); [ -n "$URL" ] && break; sleep 2; done
  echo "$(date) URL=$URL" >> run.log
  while kill -0 $SP 2>/dev/null && kill -0 $TP 2>/dev/null && [ -n "$URL" ]; do
    UNTIL=$(( $(date +%s) + 2400 ))
    curl -s -m 15 -d "{\"url\":\"$URL\",\"until\":$UNTIL}" "https://ntfy.sh/$TOPIC" >/dev/null
    sleep 1200
    curl -sf -m 20 "$URL/health" >/dev/null || break
  done
  kill $SP $TP 2>/dev/null; sleep 5
done
