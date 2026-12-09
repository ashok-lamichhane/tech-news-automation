#!/usr/bin/env python3
"""Pick the day's stories from work/candidates.json and write work/news.json.

Keyword picker (no AI): scores stories by tech topics and source quality,
drops non-tech items, and removes stories about the same event, including
the same event reported once in English and once in Nepali.
"""
import datetime as dt
import json
import math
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
    "claude": ["claude", "क्लाउड"], "chatgpt": ["chatgpt", "च्याटजिपिटी", "च्याटजीपीटी"], "gemini": ["gemini", "जेमिनी"],
    "copilot": ["copilot"], "grok": ["grok"], "xai": ["xai"], "deepseek": ["deepseek", "डिपसिक"],
    "amazon": ["amazon", "अमेजन"], "tesla": ["tesla", "टेस्ला"], "whatsapp": ["whatsapp", "ह्वाट्सएप"],
    "facebook": ["facebook", "फेसबुक"], "instagram": ["instagram", "इन्स्टाग्राम"], "iphone": ["iphone", "आइफोन"],
}
# a product and its maker are one signal, not two ("Anthropic's Claude" must not count as two shared names)
FAMILY = {"claude": "anthropic", "chatgpt": "openai", "gemini": "google", "youtube": "google", "copilot": "microsoft",
          "grok": "xai", "whatsapp": "meta", "facebook": "meta", "instagram": "meta", "iphone": "apple"}

# countries: two headlines naming different ones are different events ("Australia's ban" vs "UK ban")
PLACES = {
    "nepal": ["nepal", "nepali", "नेपाल"], "india": ["india", "indian", "भारत"], "china": ["china", "chinese", "चीन"],
    "us": ["america", "american", "अमेरिका"], "uk": ["britain", "british", "बेलायत"], "eu": ["europe", "european"],
    "australia": ["australia", "australian", "अष्ट्रेलिया", "अस्ट्रेलिया"], "japan": ["japan", "japanese", "जापान"],
    "korea": ["korea", "korean", "कोरिया"], "canada": ["canada", "canadian"], "pakistan": ["pakistan", "पाकिस्तान"],
    "bangladesh": ["bangladesh", "बंगलादेश"], "france": ["france", "french"], "germany": ["germany", "german"],
    "russia": ["russia", "russian", "रुस"], "taiwan": ["taiwan", "taiwanese"],
}
CASED_PLACES = {"us": re.compile(r"\b(US|U\.S\.?|USA)\b"), "uk": re.compile(r"\bUK\b"), "eu": re.compile(r"\bEU\b")}

# words that say nothing about which event a headline is about
STOP = set("""about above after again against also among amid another around because been before being between both
could does doing down during each even every from further have having here into itself just like make makes made more
most much must next news only other over really report reports said says should since some still such than that their
them then there these they this those through today under until upon very week what when where which while whose will
with within without would year years your amid could gets least first last latest still officially plan plans
the and for are was were its has had but not you off new how why who can all our out now get got may one two via per""".split())
STOP |= {"गरेको", "गर्ने", "गर्न", "भएको", "हुने", "रहेको", "लागि", "पनि", "सम्बन्धी", "अनुसार", "बारे", "गरी", "भने",
         "हामी", "नयाँ", "होइन", "बन्ने", "हुन्छ", "थियो", "गर्दै", "भन्दै", "सक्ने", "रहेका", "गरिने", "भएका", "गरेका",
         "यस", "यो", "त्यो", "अब", "आज", "अझै", "तथा", "एवं", "वा"}

# different words outlets use for the same thing -> one canonical word
SYNONYMS = {}
for canon, words in {
    "ban": "ban bans banned block blocks blocked forbid forbids forbidden restrict restricts restricted prohibit prohibits bar bars",
    "break": "break breaks breaking crack cracks cracking",
    "encrypt": "encryption encrypted cryptography cryptographic",
    "security": "security cybersecurity cyber",
    "launch": "launch launches launched unveil unveils unveiled introduce introduces introduced debut debuts release releases released",
    "acquire": "acquire acquires acquired acquisition buy buys bought",
    "layoff": "layoff layoffs lay",
    "sue": "sue sues sued lawsuit lawsuits",
    "fine": "fine fined fines penalty penalised penalized",
    "outage": "outage outages down disruption disrupted",
    "cut": "cut cuts cutting slash slashes slashing reduction reductions",
}.items():
    for w in words.split():
        SYNONYMS[w] = canon
NE_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
WORD = re.compile(r"[a-z0-9]{3,}|[ऀ-ॿ]{3,}")
SAME_EVENT_SCORE = 0.5   # share of the (rarity-weighted) headline words two stories must have in common


def entity_keys(text):
    t = text.lower().translate(NE_DIGITS)
    keys = set()
    for key, names in ENTITIES.items():
        for n in names:
            hit = (re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", t) if n.isascii() else n in t)
            if hit:
                keys.add(key)
                break
    # numbers like 32, 669 tie reports of one event together; years (2026, 2083 BS) do not
    keys |= {f"#{n}" for n in re.findall(r"\d{2,}", t) if not is_year(n)}
    return keys


def places(title):
    t = title.lower()
    found = {k for k, names in PLACES.items()
             if any((re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", t) if n.isascii() else n in t) for n in names)}
    return found | {k for k, rx in CASED_PLACES.items() if rx.search(title)}


def is_year(n):
    return len(n) == 4 and n[:2] in ("19", "20")


# Nepali case endings and plural/emphatic markers: प्रविधिको / प्रविधिका -> प्रविधि, उपभोक्तामा -> उपभोक्ता, मात्रै -> मात्र
NE_SUFFIXES = ("हरूलाई", "हरुलाई", "हरूको", "हरुको", "हरूले", "हरुले", "हरूमा", "हरुमा", "हरू", "हरु",
               "लाई", "बाट", "सँग", "देखि", "सम्म", "को", "का", "की", "मा", "ले", "ै")


def stem(w):
    if not w.isascii():
        for end in NE_SUFFIXES:
            if w.endswith(end) and len(w) - len(end) >= 3:
                return w[: -len(end)]
        return w
    if len(w) <= 4:
        return w
    for end, new in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(end) and len(w) - len(end) >= 4:
            return w[: -len(end)] + new
    return w


def title_words(title):
    """Meaningful words of a headline: no filler, one form per word, synonyms merged, names as entity keys."""
    t = title.lower().translate(NE_DIGITS).replace("ः", " ")   # ः is used as a colon in Nepali headlines
    words = set()
    for w in WORD.findall(t):
        if w in STOP or w.isdigit():          # numbers are matched through entity_keys
            continue
        words.add(SYNONYMS.get(w) or SYNONYMS.get(stem(w)) or stem(w))
    return words | {k for k in entity_keys(title) if k != "ai"}


def fingerprints(stories):
    """Per story: (entity keys from title + start of summary, {headline word: weight}, countries in the title).
    A word's weight is its rarity among today's headlines, so sharing "anthropic" and "encrypt"
    says much more than sharing "phone"."""
    words = [title_words(s["title"]) for s in stories]
    df = {}
    for ws in words:
        for w in ws:
            df[w] = df.get(w, 0) + 1
    n = len(stories) + 1
    return [(entity_keys(s["title"] + " " + s["summary"][:120]),
             {w: math.log(n / df[w]) for w in ws}, places(s["title"])) for s, ws in zip(stories, words)]


def same_event(a, b):
    (ka, wa, pa), (kb, wb, pb) = a, b
    if pa and pb and not pa & pb:              # different countries -> different events
        return False
    fam_a, fam_b = {FAMILY.get(k, k) for k in ka}, {FAMILY.get(k, k) for k in kb}
    if len((fam_a & fam_b) - {"ai"}) >= 2:     # two shared names/numbers (AI alone is too common)
        return True
    if not wa or not wb:
        return False
    common = wa.keys() & wb.keys()
    if len(common) < 2:                        # one shared word ("Tech Life" vs "... Life ...") is not enough
        return False
    shared = sum(wa[w] for w in common)
    return shared / min(sum(wa.values()), sum(wb.values())) >= SAME_EVENT_SCORE


def event_clusters(fps):
    """Group stories into events: if A matches B and B matches C, all three are one event."""
    parent = list(range(len(fps)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(fps)):
        for j in range(i + 1, len(fps)):
            if same_event(fps[i], fps[j]):
                parent[root(i)] = root(j)
    return [root(i) for i in range(len(fps))]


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
    fps = fingerprints(cands)
    events = event_clusters(fps)
    outlets = {}
    for c, ev in zip(cands, events):
        outlets.setdefault(ev, set()).add(c["source"])
    for i, c in enumerate(cands):
        c["_fp"], c["_event"] = fps[i], events[i]
        c["_echo"] = len(outlets[events[i]] - {c["source"]})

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

    out, taken, taken_events = {}, [], set()         # fingerprints / events of everything already picked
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
                if c["_event"] in taken_events or any(same_event(fp, f) for f in taken):
                    continue
                used.add(i)
                taken.append(fp)
                taken_events.add(c["_event"])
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
