# 📰 24 HR Tech Update — Daily Tech News Automation

Every morning at **8:00 AM (Nepal time)** this project collects the last 24 hours of technology news from **30 RSS feeds** (20 Nepali, 10 global), picks the **5 most important Nepal stories and 3 world stories**, designs a ready-to-post **1080×1350 image** in English and नेपाली, and delivers it to **Telegram** — followed by a message with every headline linked to the full article.

It runs for free on **GitHub Actions**: no server, no laptop that has to stay on, and **no paid AI API** (story selection is keyword-based).

<p align="center"><img src="docs/sample-output.png" width="420" alt="Sample daily image"></p>

---

## ✨ Features

- **30 curated sources** — TechCrunch, The Verge, BBC, CNBC… plus Nepali outlets such as Technology Khabar, Nepali Telecom, ICT Samachar, Onlinekhabar and The Kathmandu Post, with backup feeds if global sources fail.
- **Smart picking without AI** — scores stories by topic (AI, telecom, fintech, ed-tech, e-gov, startups), source quality and how many outlets covered the event, filters non-tech items from general-news outlets, and groups the *same event* from different outlets into one story — even when worded differently, or once in English and once in Nepali.
- **Bilingual design** — Devanagari + Latin fonts, AD and BS (Bikram Sambat) dates, topic tags and auto-fitting text.
- **On-time delivery** — the image is built a few minutes early and held until exactly 08:00; built-in "already sent today" guard prevents duplicates.
- **Self-reporting** — if any step fails you get a ⚠️ message on Telegram instead of silence.

## 🧭 How it works

```mermaid
flowchart LR
    A[sources.json<br/>30 RSS feeds] --> B[fetch_news.py<br/>last 24 h stories]
    B --> C[select_news.py<br/>score · filter · de-duplicate]
    C --> D[render.py + template.html<br/>headless Chrome → PNG]
    D --> E[send_telegram.py<br/>image + linked headlines]
    S[GitHub Actions schedule<br/>or cron-job.org trigger] --> R[run_daily.sh]
    R -.runs.-> B
```

| File | Purpose |
|---|---|
| `sources.json` | Feed list (global, Nepal, backups) and the keywords that identify tech stories |
| `fetch_news.py` | Downloads every feed in parallel, keeps stories from the last ~24 h → `work/candidates.json` |
| `select_news.py` | Picks 5 Nepal + 3 world stories, tags them and drops duplicates → `work/news.json` |
| `render.py` · `template.html` | Fills the HTML template and screenshots it with headless Chrome → `output/tech-update-<date>.png` |
| `send_telegram.py` | Telegram Bot API client: sends the image (full quality), headline links, or alert text |
| `run_daily.sh` | Runs the whole pipeline with logging, retries and failure alerts |
| `.github/workflows/daily.yml` | Cloud schedule (07:25–07:55 NPT backups, sends at 08:00) |
| `.github/workflows/keepalive.yml` | Stops GitHub from disabling the schedule after 60 quiet days |
| `CRON_JOB_SETUP.md` | Optional: exact-minute trigger through cron-job.org |

## 🚀 Quick start (GitHub Actions — recommended)

1. **Fork** this repository.
2. **Create a Telegram bot:** message [@BotFather](https://t.me/BotFather) → `/newbot` → copy the **bot token**.
3. **Get your chat ID:** send any message to your new bot (or add it to your channel/group), then run locally:
   ```bash
   TELEGRAM_BOT_TOKEN=<your-token> python send_telegram.py chat-id
   ```
4. **Add repository secrets** — *Settings → Secrets and variables → Actions*:

   | Secret | Value |
   |---|---|
   | `TELEGRAM_BOT_TOKEN` | token from BotFather |
   | `TELEGRAM_CHAT_ID` | chat / channel ID from step 3 |

5. **Enable Actions** in your fork (*Actions* tab), then press **Run workflow** on *Daily tech update* to test. From then on it runs every morning.

> GitHub's scheduler can start late. For an exact 08:00 post, follow [`CRON_JOB_SETUP.md`](CRON_JOB_SETUP.md).

## 💻 Run locally

Requires **Python 3.10+**, **Google Chrome** and Noto fonts (`sudo apt install fonts-noto-core` on Ubuntu).

```bash
git clone https://github.com/ashok-lamichhane/tech-news-automation.git
cd tech-news-automation
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config.example.json config.json      # add your bot token and chat id

.venv/bin/python fetch_news.py          # → work/candidates.json
.venv/bin/python select_news.py         # → work/news.json
.venv/bin/python render.py work/news.json output/today.png   # just the image, nothing is sent
bash run_daily.sh                       # full pipeline, including sending to Telegram
```

To run it daily on your own machine instead of GitHub, add a cron entry:
```cron
50 7 * * *  cd /path/to/tech-news-automation && bash run_daily.sh
```

## ⚙️ Configuration

| Setting | Where | Default |
|---|---|---|
| Bot token / chat ID | env `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (or `config.json`) | — |
| Page name shown on the image | `config.json` → `page` | `Tech Tips Hub` |
| Logo | `config.json` → `logo` | `assets/logo.png` |
| Feeds and topic keywords | `sources.json` | 30 feeds |
| Stories per section | `select_news.py` → `N_NEPAL`, `N_WORLD` | 5 and 3 |
| Time window | `fetch_news.py` → `WINDOW_HOURS` | 26 h |
| Look and layout | `template.html` | — |

**Make your own image from any list:** write a `news.json` like [`sample_news.json`](sample_news.json) and run `python render.py my_news.json out.png`.

**Adding a feed:** append `{"name": "...", "url": "...", "feed": "https://.../rss", "tech_only": true}` to `global` or `nepal` in `sources.json`. Use `"tech_only": false` for general-news sites so only tech stories pass the keyword filter.

## 🧪 Tests

Duplicate-story detection has unit tests built from real headlines (same event in different words, English vs Nepali, different countries, shared years):

```bash
python -m unittest discover tests -v
```

They also run on every push and pull request (`.github/workflows/tests.yml`).

## 🔐 Security

- **No credentials are stored in the code or history.** The bot token and chat ID come from GitHub Secrets (masked in logs) or a local `config.json`, which is git-ignored — never commit it.
- Workflows run with a **read-only** `GITHUB_TOKEN`; the keepalive job only gets `actions: write`.
- Feed content is untrusted: headlines are **HTML-escaped** before rendering and sending, story links are limited to `http(s)://`, and feed downloads are **capped at 5 MB** with timeouts.
- For the optional cron-job.org trigger use a **fine-grained token** limited to this repository with only *Actions: read and write* (see [`CRON_JOB_SETUP.md`](CRON_JOB_SETUP.md)).
- If your bot token ever leaks, revoke it with BotFather (`/revoke`) and update the secret.

## 🛠️ Troubleshooting

| Symptom | Fix |
|---|---|
| No image arrived | *Actions* tab → open the latest *Daily tech update* run and check the log |
| `401 Unauthorized` from Telegram | wrong `TELEGRAM_BOT_TOKEN` |
| `400 chat not found` | wrong `TELEGRAM_CHAT_ID`, or the bot was never messaged / added to the channel |
| A feed shows `failed: ParseError` | the site's RSS is temporarily broken; the run continues without it |
| Need to resend today | *Run workflow* with **force** ticked (locally: delete `work/sent-<date>`) |

## 🧰 Tech stack

Python (standard library + `pillow`, `nepali-datetime`) · headless Google Chrome · HTML/CSS · Telegram Bot API · GitHub Actions

## 👤 Author

**Ashok Lamichhane** — AI Engineer · [ashoklamichhane.com.np](https://ashoklamichhane.com.np)

Issues and pull requests are welcome — especially new Nepali tech feeds.
