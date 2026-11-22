#!/usr/bin/env python3
"""Render a daily '24 HR Tech Update' image from a news JSON file.

Usage: python render.py news.json [out.png]

news.json:
{
  "date": "2026-11-22",            # optional, defaults to today (Asia/Kathmandu)
  "nepal": [{"tag": "TELECOM", "text": "...", "source": "Nepali Telecom"}, ...],
  "world": [{"tag": "AI", "text": "...", "source": "TechCrunch"}, ...]
}
"""
import datetime, html, json, re, subprocess, sys, tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

import nepali_datetime

ROOT = Path(__file__).resolve().parent
CONFIG = {"page": "Tech Tips Hub", "logo": "assets/logo.png"}
cfg_file = ROOT / "config.json"
if cfg_file.exists():
    CONFIG.update(json.loads(cfg_file.read_text()))

DEVANAGARI = re.compile(r"[ऀ-ॿ]")


# simple line icons (24x24, stroke = currentColor)
_I = lambda d: f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{d}</svg>'
ICONS = {
    "ai":       _I('<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/><path d="M10 10h4v4h-4z"/>'),
    "telecom":  _I('<path d="M12 10v12M8 22h8M9 14l3-4 3 4"/><path d="M7.8 5.8a6 6 0 0 0 0 8.4M16.2 5.8a6 6 0 0 1 0 8.4M5 3a10 10 0 0 0 0 14M19 3a10 10 0 0 1 0 14"/>'),
    "fintech":  _I('<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/>'),
    "edtech":   _I('<path d="M22 9 12 4 2 9l10 5 10-5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/>'),
    "security": _I('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>'),
    "gadget":   _I('<rect x="6" y="2" width="12" height="20" rx="2"/><path d="M11 18h2"/>'),
    "innovation": _I('<path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/>'),
    "egov":     _I('<path d="M3 21h18M5 21V10M19 21V10M9 21v-7M15 21v-7M2 10l10-7 10 7z"/>'),
    "startup":  _I('<path d="M5 15c-1.5 1.5-2 5-2 5s3.5-.5 5-2M9 12a22 22 0 0 1 11-9 22 22 0 0 1-9 11l-2-2z"/><path d="M9 12H5l2-4h5M12 15v4l4-2v-5"/>'),
    "bigtech":  _I('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>'),
    "space":    _I('<circle cx="12" cy="12" r="4"/><path d="M3 15c-1 2 0 3 2 3 3 0 9-3 13-7s5-8 3-8c-1 0-2 .5-3 1"/>'),
}
ICON_KEYS = [  # (keyword in tag, icon)
    ("ai", "ai"), ("artificial", "ai"), ("telecom", "telecom"), ("internet", "telecom"), ("5g", "telecom"),
    ("fin", "fintech"), ("bank", "fintech"), ("pay", "fintech"), ("crypto", "fintech"),
    ("edtech", "edtech"), ("ed-tech", "edtech"), ("educat", "edtech"), ("cyber", "security"), ("secur", "security"), ("privacy", "security"),
    ("gadget", "gadget"), ("mobile", "gadget"), ("phone", "gadget"), ("launch", "gadget"),
    ("innov", "innovation"), ("research", "innovation"), ("gov", "egov"), ("policy", "egov"),
    ("startup", "startup"), ("it ", "startup"), ("space", "space"), ("satellite", "space"),
]


def icon_for(tag):
    t = tag.lower() + " "
    if t.strip() == "ai":
        return ICONS["ai"]
    for key, name in ICON_KEYS:
        if (key == "ai" and t.startswith("ai ")) or (key != "ai" and key in t):
            return ICONS[name]
    return ICONS["bigtech"]


NEPAL_FLAG = ('<svg viewBox="0 0 26 32"><path d="M1 1 L24 15 H10 L24 31 H1 Z" fill="#DC143C" stroke="#003893" stroke-width="2" '
              'stroke-linejoin="round"/><circle cx="7" cy="12" r="2" fill="#fff"/><circle cx="7.5" cy="24" r="2.6" fill="#fff"/></svg>')
GLOBE = _I('<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>').replace(
    'stroke="currentColor"', 'stroke="#003893"')


def items_html(nepal, world):
    out, n = [], 0
    for scope, items in (("np", nepal), ("world", world)):
        for it in items:
            n += 1
            tag = it.get("tag", "Tech")
            lang = "ne" if DEVANAGARI.search(it["text"]) else "en"
            where = (f'{NEPAL_FLAG}NEPAL' if scope == "np" else f'{GLOBE}WORLD')
            out.append(
                f'<li class="{scope}"><div class="n">{n:02d}</div><div class="body">'
                f'<div class="meta"><span class="tag">{icon_for(tag)}{html.escape(tag.upper())}</span>'
                f'<span class="where">{where}</span></div>'
                f'<div class="h" lang="{lang}">{html.escape(it["text"])}</div></div></li>'
            )
    return "".join(out)


def trimmed_logo(path):
    """Cut away plain white margins so the logo fills its circle."""
    if not path.exists():
        return None
    try:
        from PIL import Image, ImageChops
        im = Image.open(path).convert("RGB")
        diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255)))
        box = diff.point(lambda v: 255 if v > 30 else 0).getbbox()
        if not box:
            return path
        pad = int(0.04 * max(box[2] - box[0], box[3] - box[1]))
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        out = ROOT / "work" / "logo_trimmed.png"
        out.parent.mkdir(exist_ok=True)
        im.crop(box).save(out)
        return out
    except Exception:
        return path


def render(news_path, out_path):
    news = json.loads(Path(news_path).read_text(encoding="utf-8"))
    d = (datetime.date.fromisoformat(news["date"]) if news.get("date")
         else datetime.datetime.now(ZoneInfo("Asia/Kathmandu")).date())
    bs = nepali_datetime.date.from_datetime_date(d)

    logo_path = trimmed_logo(ROOT / CONFIG["logo"])
    logo = (f'<img src="{logo_path.as_uri()}">' if logo_path else "<span>LOGO</span>")

    sources = []
    for it in news.get("nepal", []) + news.get("world", []):
        s = it.get("source")
        if s and s not in sources:
            sources.append(s)

    page = (ROOT / "template.html").read_text(encoding="utf-8")
    fills = {
        "LOGO": logo,
        "WEEKDAY": d.strftime("%A").upper(),
        "DATE_AD": f"{d.day} {d.strftime('%B %Y')}",
        "DATE_BS": bs.strftime("%N %D, %K"),
        "ITEMS": items_html(news.get("nepal", []), news.get("world", [])),
        "SOURCES": html.escape(" · ".join(sources)),
        "PAGE": html.escape(CONFIG["page"]),
    }
    for k, v in fills.items():
        page = page.replace("{{" + k + "}}", v)

    with tempfile.NamedTemporaryFile("w", suffix=".html", dir=ROOT, delete=False, encoding="utf-8") as f:
        f.write(page)
        tmp = Path(f.name)
    try:
        subprocess.run([
            "google-chrome", "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--window-size=1080,1350",
            "--virtual-time-budget=3000", "--allow-file-access-from-files",
            f"--screenshot={Path(out_path).resolve()}", tmp.as_uri(),
        ], check=True, capture_output=True, timeout=90)
    finally:
        tmp.unlink(missing_ok=True)
    return out_path


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "news.json"
    out = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / "output" / f"tech-update-{datetime.date.today()}.png")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    print(render(src, out))
