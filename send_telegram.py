#!/usr/bin/env python3
"""Send the day's image (plus headlines and source links) to Telegram.

Usage:
  python send_telegram.py photo <image.png> <news.json>
  python send_telegram.py text "<message>"
  python send_telegram.py chat-id        # shows chat ids of people who messaged the bot
"""
import html
import json
import sys
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
import os
_cfg_file = ROOT / "config.json"
CFG = json.loads(_cfg_file.read_text()) if _cfg_file.exists() else {}
CFG["telegram_bot_token"] = os.environ.get("TELEGRAM_BOT_TOKEN") or CFG.get("telegram_bot_token", "")
CFG["telegram_chat_id"] = os.environ.get("TELEGRAM_CHAT_ID") or CFG.get("telegram_chat_id", "")
API = f"https://api.telegram.org/bot{CFG['telegram_bot_token']}"


def call(method, fields=None, files=None):
    if files:
        boundary = uuid.uuid4().hex
        body = b""
        for k, v in (fields or {}).items():
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, path in files.items():
            body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{Path(path).name}"\r\n'
                     f"Content-Type: image/png\r\n\r\n").encode() + Path(path).read_bytes() + b"\r\n"
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(f"{API}/{method}", data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        req = urllib.request.Request(f"{API}/{method}", data=urllib.parse.urlencode(fields or {}).encode())
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.loads(r.read())
    if not res.get("ok"):
        raise RuntimeError(res)
    return res["result"]


def send_photo(image, news_path=None):
    """Send only the image, as a file, so Telegram keeps it at full quality."""
    call("sendDocument", {"chat_id": CFG["telegram_chat_id"]}, {"document": image})


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "photo":
        send_photo(sys.argv[2])
    elif cmd == "text":
        call("sendMessage", {"chat_id": CFG["telegram_chat_id"], "text": sys.argv[2][:4000]})
    elif cmd == "chat-id":
        for u in call("getUpdates"):
            m = u.get("message") or u.get("channel_post") or {}
            c = m.get("chat", {})
            print(c.get("id"), c.get("type"), c.get("username") or c.get("title") or c.get("first_name"))
    print("ok")
