#!/usr/bin/env python3
"""Collect tech stories from the last ~24 hours from every feed in sources.json.

Writes work/candidates.json: a list of stories, newest first, each with
title, summary, link, source, scope (nepal/world), lang, published, topics.
"""
import concurrent.futures as cf
import datetime as dt
import email.utils
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
WINDOW_HOURS = 26          # a little over 24h so nothing published just before the cut-off is lost
MAX_FEED_BYTES = 5 * 1024 * 1024   # a real feed is well under this; stops a huge or hostile response eating memory
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
TAG_RE = re.compile(r"<[^>]+>")


def clean(text):
    text = html.unescape(TAG_RE.sub(" ", text or ""))
    return re.sub(r"\s+", " ", text).strip()


def parse_date(s):
    if not s:
        return None
    s = s.strip()
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def child_text(el, *names):
    for c in el:
        if local(c.tag) in names:
            if local(c.tag) == "link" and c.get("href"):
                return c.get("href")
            if c.text and c.text.strip():
                return c.text
    return ""


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_FEED_BYTES + 1)
    if len(data) > MAX_FEED_BYTES:
        raise ValueError(f"feed larger than {MAX_FEED_BYTES} bytes")
    return data


def safe_link(url):
    """Keep only normal web links, so a feed cannot slip a javascript: or other odd link into the post."""
    return url if re.match(r"https?://", url, re.I) else ""


def read_feed(src, scope):
    raw = fetch(src["feed"])
    raw = re.sub(rb"^[^<]+", b"", raw)  # some feeds have junk before <?xml
    root = ET.fromstring(raw)
    out = []
    for i, el in enumerate(e for e in root.iter() if local(e.tag) in ("item", "entry")):
        title = clean(child_text(el, "title"))
        if not title:
            continue
        summary = clean(child_text(el, "description", "summary", "encoded", "content"))[:400]
        out.append({
            "title": title,
            "summary": summary,
            "link": safe_link(clean(child_text(el, "link", "guid", "id"))),
            "source": src["name"],
            "scope": scope,
            "tech_only": src.get("tech_only", True),
            "lang": "ne" if DEVANAGARI.search(title) else "en",
            "published": child_text(el, "pubDate", "published", "updated", "date"),
            "position": i,
        })
    return out


def topics_for(story, keywords):
    hay = f" {story['title']} {story['summary']} ".lower()
    hits = []
    for topic, words in keywords.items():
        for w in words:
            wl = w.lower()
            # short latin words (AI, NTA, 5G…) must match as whole words
            if re.fullmatch(r"[a-z0-9]{1,4}", wl):
                if re.search(rf"(?<![a-z0-9]){re.escape(wl)}(?![a-z0-9])", hay):
                    hits.append(topic); break
            elif wl in hay:
                hits.append(topic); break
    return hits


def main():
    cfg = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    feeds = [(s, "world") for s in cfg["global"]] + [(s, "nepal") for s in cfg["nepal"]]
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=WINDOW_HOURS)

    stories, failed = [], []
    with cf.ThreadPoolExecutor(max_workers=12) as pool:
        futs = {pool.submit(read_feed, s, scope): s for s, scope in feeds}
        for f in cf.as_completed(futs):
            try:
                stories.extend(f.result())
            except Exception as e:  # one dead feed must not stop the day's post
                failed.append(f"{futs[f]['name']}: {e.__class__.__name__}")

    # fall back to backup global feeds if several main ones failed
    if sum(1 for s in stories if s["scope"] == "world") < 15:
        for s in cfg.get("global_backup", []):
            try:
                stories.extend(read_feed(s, "world"))
            except Exception as e:
                failed.append(f"{s['name']}: {e.__class__.__name__}")

    # titles seen on earlier runs: lets undated feeds (e.g. ICT Samachar) count only their new items
    hist_file = WORK / "seen_titles.json"
    history = set(json.loads(hist_file.read_text())) if hist_file.exists() else set()
    first_run = not history
    now = dt.datetime.now(dt.timezone.utc)

    fresh, seen = [], set()
    for s in stories:
        key = re.sub(r"\W+", "", s["title"].lower())[:60]
        d = parse_date(s["published"])
        if d is None:
            # undated: accept only top-of-feed items not seen on a previous run
            if s["position"] >= 10 or (key in history) or (first_run and s["position"] >= 5):
                continue
            d = now
        if d < cutoff or key in seen:
            continue
        seen.add(key)
        s["published"] = d.isoformat()
        s["topics"] = topics_for(s, cfg["keywords"])
        # general-news outlets only count when the story is clearly about tech
        if not s["tech_only"] and not s["topics"]:
            continue
        fresh.append(s)

    fresh.sort(key=lambda s: s["published"], reverse=True)
    WORK.mkdir(exist_ok=True)
    all_keys = {re.sub(r"\W+", "", s["title"].lower())[:60] for s in stories}
    hist_file.write_text(json.dumps(sorted(all_keys | history)[-5000:], ensure_ascii=False))
    (WORK / "candidates.json").write_text(json.dumps(fresh, ensure_ascii=False, indent=1), encoding="utf-8")
    n_np = sum(1 for s in fresh if s["scope"] == "nepal")
    print(f"candidates: {len(fresh)} (nepal {n_np}, world {len(fresh) - n_np}); failed feeds: {len(failed)}")
    for f in failed:
        print("  failed:", f, file=sys.stderr)


if __name__ == "__main__":
    main()
