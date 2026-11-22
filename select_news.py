#!/usr/bin/env python3
"""Pick the day's stories from work/candidates.json and write work/news.json.

Keyword picker (no AI): scores stories by tech topics and source quality,
drops non-tech items, and removes stories about the same event, including
the same event reported once in English and once in Nepali.
"""
import datetime as dt
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
N_NEPAL, N_WORLD = 5, 3
MAX_CHARS = 120

TOPIC_WEIGHT = {"ai": 5, "telecom": 4, "fintech": 4, "edtech": 4, "egov": 3, "startup": 2}
TAG_NAMES = {"ai": "AI", "telecom": "Telecom", "fintech": "FinTech", "edtech": "Ed-Tech", "egov": "E-Gov", "startup": "IT"}

# English/Nepali spellings mapped to one key, so the same event in two languages is caught.
ENTITIES = {
    "ncell": ["ncell", "एनसेल"], "ntc": ["nepal telecom", "ntc", "नेपाल टेलिकम", "टेलिकम"],
    "nta": ["nta", "telecommunications authority", "दूरसञ्चार प्राधिकरण"], "nrb": ["nrb", "rastra bank", "राष्ट्र बैंक"],
    "court": ["supreme court", "court", "सर्वोच्च", "अदालत", "रिट", "petition", "writ"],
    "ai": ["ai", "एआई"], "detection": ["detection", "डिटेक्सन"], "openai": ["openai", "ओपनएआई"],
    "anthropic": ["anthropic", "एन्थ्रोपिक"], "google": ["google", "गुगल"], "meta": ["meta", "मेटा"],
    "apple": ["apple", "एप्पल"], "samsung": ["samsung", "सामसुङ"], "youtube": ["youtube", "युट्युब"],
    "fbi": ["fbi", "एफबीआई"], "starlink": ["starlink", "स्टारलिंक"], "esewa": ["esewa", "इसेवा"],
    "khalti": ["khalti", "खल्ती"], "flood": ["flood", "बाढी"], "campus": ["campus", "college", "क्याम्पस", "कलेज"],
    "pokhara_uni": ["pokhara university", "पोखरा विश्वविद्यालय"], "convocation": ["convocation", "दीक्षान्त"],
    "bitcoin": ["bitcoin", "बिटक्वाइन"], "hack": ["hack", "ह्याक"], "npl": ["npl", "एनपिएल"],
    "nvidia": ["nvidia", "एनभिडिया"], "microsoft": ["microsoft", "माइक्रोसफ्ट"], "tiktok": ["tiktok", "टिकटक"],
}
NE_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
WORD = re.compile(r"[a-z0-9]{4,}|[ऀ-ॿ]{3,}")


def fingerprint(title):
    t = title.lower().translate(NE_DIGITS)
    keys = set()
    for key, names in ENTITIES.items():
        for n in names:
            hit = (re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", t) if n.isascii() else n in t)
            if hit:
                keys.add(key)
                break
    keys |= {f"#{n}" for n in re.findall(r"\d{2,}", t)}       # numbers like 32, 669, 2083
    return keys, set(WORD.findall(t))


def same_event(a, b):
    (ka, wa), (kb, wb) = a, b
    if len((ka & kb) - {"ai"}) >= 2:           # two shared names/numbers (AI alone is too common)
        return True
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.4


def tidy(title):
    t = re.sub(r"\s*[\(\[](video|photos?|भिडियो[^\)\]]*|फोटो[^\)\]]*)[\)\]]", "", title, flags=re.I)
    t = re.sub(r"\s*(…|\.\.\.)$", "", t).strip(" -–|")
    t = t.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    # drop a stray quote left over from the source headline (English apostrophes like "universities'" stay)
    if t.count('"') == 1:
        t = t.replace('"', "")
    if re.search(r"[\u0900-\u097F]", t) and t.count("'") == 1:
        t = t.replace("'", "")
    if len(t) > MAX_CHARS:
        t = t[:MAX_CHARS - 1].rsplit(" ", 1)[0] + "…"
    return t


def is_nepal(c, markers):
    summary = re.sub(r"^[^।\n]{0,40}।", "", c["summary"])        # drop dateline like "काठमाडौं, मंसिर ६ ।"
    summary = re.sub(r"^[A-Za-z ,.0-9]{0,30}:", "", summary)       # drop "KATHMANDU, Nov 22:"
    t = f" {c['title']} {summary[:200]} ".lower()
    return any((re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", t) if m.isascii() else m in t) for m in markers)


def pick(cands, not_tech, markers):
    bad = re.compile("|".join(re.escape(w) for w in not_tech) + r"|\?\s*$", re.I)

    # Nepali outlets also report world news: only stories about Nepal stay in the Nepal section,
    # the rest join the world pool (which also brings Nepali-language headlines there).
    for c in cands:
        if c["scope"] == "nepal" and not is_nepal(c, markers):
            c["scope"] = "world"

    # importance signal: how many other outlets covered the same event
    fps = [fingerprint(c["title"] + " " + c["summary"][:120]) for c in cands]
    for i, c in enumerate(cands):
        c["_fp"] = fps[i]
        c["_echo"] = len({cands[j]["source"] for j in range(len(cands)) if j != i and same_event(fps[i], fps[j])} - {c["source"]})

    def score(c):
        topics = c.get("topics", [])
        if bad.search(c["title"]) or not topics:
            return -1
        s = sum(TOPIC_WEIGHT.get(t, 1) for t in topics) + 3 * min(c["_echo"], 3)
        if c["tech_only"]:
            s += 3                                   # dedicated tech outlets
        elif not set(topics) & {"ai", "telecom", "fintech", "edtech", "egov"}:
            return -1                                # general outlet with only a weak tech hint
        return s

    out, taken = {}, []                              # taken: fingerprints of everything already picked
    for scope, want in (("nepal", N_NEPAL), ("world", N_WORLD)):
        pool = sorted((c for c in cands if c["scope"] == scope and score(c) >= 0),
                      key=lambda c: (score(c), c["published"]), reverse=True)
        picked, used, per_source, per_tag = [], set(), {}, {}
        for max_per in (1, 2):                       # first pass: one story per outlet, then allow two
            for i, c in enumerate(pool):
                if len(picked) == want:
                    break
                if i in used:
                    continue
                main_topic = max(c.get("topics") or ["x"], key=lambda t: TOPIC_WEIGHT.get(t, 0))
                tag = TAG_NAMES.get(main_topic, "Tech")
                if re.search(r"hack|cyber|breach|ह्याक|साइबर", c["title"], re.I):
                    tag = "Cyber Security"
                if per_source.get(c["source"], 0) >= max_per or per_tag.get(tag, 0) >= 2:
                    continue
                fp = c["_fp"]
                if any(same_event(fp, f) for f in taken):
                    continue
                used.add(i)
                taken.append(fp)
                picked.append({"tag": tag, "text": tidy(c["title"]), "source": c["source"], "link": c["link"]})
                per_source[c["source"]] = per_source.get(c["source"], 0) + 1
                per_tag[tag] = per_tag.get(tag, 0) + 1
        out[scope] = picked
    return out


def main():
    cands = json.loads((WORK / "candidates.json").read_text(encoding="utf-8"))
    cfg = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    news = pick(cands, cfg.get("not_tech_news", []), cfg.get("nepal_markers", []))
    news["date"] = dt.datetime.now(ZoneInfo("Asia/Kathmandu")).date().isoformat()
    (WORK / "news.json").write_text(json.dumps(news, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"selected {len(news['nepal'])} nepal + {len(news['world'])} world")


if __name__ == "__main__":
    main()
