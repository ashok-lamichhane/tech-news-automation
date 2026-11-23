#!/usr/bin/env python3
"""Send the day's headlines, each with a link to the full story, as one WhatsApp text.

Uses CallMeBot (free, sends to your own WhatsApp number). Needs:
  WHATSAPP_PHONE   your number with country code, e.g. +9779800000000
  WHATSAPP_APIKEY  the key CallMeBot sends you after you allow it
(or "whatsapp_phone" / "whatsapp_apikey" in config.json)

Usage:
  python send_whatsapp.py send <news.json>      # build and send
  python send_whatsapp.py preview <news.json>   # only print the message
"""
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import nepali_datetime

ROOT = Path(__file__).resolve().parent
_cfg_file = ROOT / "config.json"
CFG = json.loads(_cfg_file.read_text()) if _cfg_file.exists() else {}
PHONE = os.environ.get("WHATSAPP_PHONE") or CFG.get("whatsapp_phone", "")
APIKEY = os.environ.get("WHATSAPP_APIKEY") or CFG.get("whatsapp_apikey", "")
PAGE = CFG.get("page", "Tech Tips Hub")


def build_message(news):
    d = datetime.date.fromisoformat(news["date"])
    bs = nepali_datetime.date.from_datetime_date(d)
    lines = [
        "*📰 24 HR TECH UPDATE*",
        f"{d.strftime('%A')}, {d.day} {d.strftime('%B %Y')} | {bs.strftime('%N %D, %K')}",
    ]
    n = 0
    for title, items in (("🇳🇵 *NEPAL*", news.get("nepal", [])), ("🌍 *WORLD*", news.get("world", []))):
        if not items:
            continue
        lines += ["", title]
        for it in items:
            n += 1
            lines.append(f"\n*{n}.* {it['text']}")
            lines.append(f"_{it.get('source', '')}_")
            if it.get("link"):
                lines.append(f"🔗 {it['link']}")
    lines += ["", f"— {PAGE}"]
    return "\n".join(lines)


def send(text):
    if not (PHONE and APIKEY):
        print("WhatsApp not set up (no phone / apikey): skipped")
        return
    url = "https://api.callmebot.com/whatsapp.php?" + urllib.parse.urlencode(
        {"phone": PHONE, "text": text, "apikey": APIKEY})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tech-update"}), timeout=60) as r:
        body = r.read().decode("utf-8", "replace")
    if r.status != 200 or ("error" in body.lower() and "queued" not in body.lower()):
        raise RuntimeError(f"CallMeBot answered: {body[:300]}")
    print("WhatsApp sent")


if __name__ == "__main__":
    cmd, path = sys.argv[1], sys.argv[2]
    msg = build_message(json.loads(Path(path).read_text(encoding="utf-8")))
    if cmd == "preview":
        print(msg)
    else:
        send(msg)
