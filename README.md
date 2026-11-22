# 24 HR Tech Update: daily automation

Every day at **8:00 AM Nepal time**, this collects the last 24 hours of tech news, picks 5 Nepal and 3 world stories,
makes the image and sends it to Telegram as a full-quality file (image only).

| File | What it does |
|---|---|
| `sources.json` | 10 global + 20 Nepali news feeds, plus the keywords used to spot tech stories |
| `fetch_news.py` | Reads every feed and keeps stories from the last 24 hours → `work/candidates.json` |
| `select_news.py` | Keyword picker: scores tech topics, keeps only Nepal-related stories in the Nepal section, drops non-tech and same-event repeats (English + Nepali) → `work/news.json` |
| `render.py` + `template.html` | Turns `news.json` into the 1080×1350 image |
| `send_telegram.py` | Sends only the image, as a full-quality file |
| `run_daily.sh` | Runs all of the above; writes `logs/<date>.log` |
| `config.json` | Page name, logo path, Telegram bot token and chat id (keep this private) |

## Setup
1. Put the bot token in `config.json`. Send any message to your bot, then run
   `.venv/bin/python send_telegram.py chat-id` and copy the number into `telegram_chat_id`.
2. The timer is already on: `systemctl --user list-timers tech-news.timer`.

## Handy commands
- Run now: `systemctl --user start tech-news.service` (it runs only once per day; to resend, delete `work/sent-<date>`)
- Make an image from your own list: `.venv/bin/python render.py my_news.json out.png`
- Pause the daily run: `systemctl --user disable --now tech-news.timer`
