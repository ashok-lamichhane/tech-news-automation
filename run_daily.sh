#!/usr/bin/env bash
# Daily pipeline: fetch feeds -> pick stories -> render image -> send to Telegram.
set -uo pipefail
cd "$(dirname "$0")"
export PATH="$PATH:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin"
PY=${PY:-.venv/bin/python}
DAY=$(TZ=Asia/Kathmandu date +%F)
mkdir -p logs output work
LOG="logs/$DAY.log"
[ -n "${CI:-}" ] || exec >>"$LOG" 2>&1   # in the cloud, print to the job log instead
echo "=== run $(date) ==="

# already delivered today (e.g. timer re-fired after a reboot)? stop.
[ -f "work/sent-$DAY" ] && { echo "already sent today"; exit 0; }

fail() {
  echo "FAILED: $1"
  $PY send_telegram.py text "⚠️ Tech update for $DAY failed at: $1. See logs/$DAY.log" || true
  exit 1
}

# wait up to 10 min for the network (laptop just woke up, etc.)
for i in $(seq 1 20); do curl -s -m 5 -o /dev/null https://api.telegram.org && break; sleep 30; done

$PY fetch_news.py            || fail "fetching news"
$PY select_news.py           || fail "selecting stories"
$PY render.py work/news.json "output/tech-update-$DAY.png" || fail "rendering image"
# in the cloud the job starts a little early; hold the picture until 08:00 Nepal time
if [ -n "${SEND_AT_0800:-}" ]; then
  now=$(TZ=Asia/Kathmandu date +%s); target=$(TZ=Asia/Kathmandu date -d "today 08:00" +%s)
  [ "$now" -lt "$target" ] && { echo "waiting $((target-now))s until 08:00"; sleep $((target-now)); }
fi
$PY send_telegram.py photo "output/tech-update-$DAY.png" work/news.json || fail "sending to Telegram"
# then the headlines as text, each one a link to the full story (a problem here only warns; the picture is already out)
$PY send_telegram.py headlines work/news.json \
  || $PY send_telegram.py text "⚠️ Headline links for $DAY could not be sent." || true
cp work/news.json "output/news-$DAY.json"
touch "work/sent-$DAY"
echo "done"
