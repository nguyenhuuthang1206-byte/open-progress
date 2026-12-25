"""Refresh a static digest from allowlisted public institutional feeds."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
# name, default region, allowed hosts, feed, mode
# "strict": general newsroom, a headline must match an outcome rule in SIGNALS.
# "desk": publisher that only covers solutions and good news, screened by BLOCK.
SOURCES = [
    ("Natural England", "Europe", ("www.gov.uk",), "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=natural-england", "strict"),
    ("UK Environment Agency", "Europe", ("www.gov.uk",), "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=environment-agency", "strict"),
    ("NASA", "Space", ("www.nasa.gov", "science.nasa.gov"), "https://www.nasa.gov/news-release/feed/", "strict"),
    ("NOAA", "Americas", ("www.noaa.gov",), "https://www.noaa.gov/rss.xml", "strict"),
    ("United Nations", "World", ("www.un.org", "news.un.org"), "https://www.un.org/sustainabledevelopment/feed/", "strict"),
    ("WHO Africa", "Africa", ("www.afro.who.int",), "https://www.afro.who.int/rss/featured-news.xml", "strict"),
    ("Mongabay", "World", ("news.mongabay.com",), "https://news.mongabay.com/feed/?post_type=post&feedtype=bulletpoints&topic=conservation-solutions", "strict"),
    ("Good News Network", "World", ("www.goodnewsnetwork.org",), "https://www.goodnewsnetwork.org/feed/", "desk"),
    ("Reasons to be Cheerful", "World", ("reasonstobecheerful.world",), "https://reasonstobecheerful.world/feed/", "desk"),
    ("Good Good Good", "World", ("www.goodgoodgood.co",), "https://www.goodgoodgood.co/articles/rss.xml", "desk"),
]
KEEP, PER_SOURCE = 200, 12
SIGNALS = [
    ("Health", r"\b(?:ends? ebola|ending ebola|eliminat(?:es|ion of) (?:malaria|trachoma|measles)|polio vaccin\w* drive|certified malaria.free)\b"),
    ("Nature", r"\b(?:population\w* recover\w*|restore[ds]? \d[\d,]* (?:acres|hectares)|lifeline for native|nature reserve opens|new nature reserve|coast paths link up|path completed|funding boost for river|million for river work)\b"),
    ("Science", r"\b(?:longest.operating|first.ever (?:image|images|map)|confirmed for the first time|successfully (?:launches|landed|tests)|returns? (?:sample|samples))\b"),
    ("Nature", r"\b(?:regenerate \w+|rediscovered|returns? to the wild|comeback|win landmark|rebounds?|restore degraded)\b"),
]
TOPICS = [
    ("Health", r"\b(?:health|hospital|cancer|vaccin\w*|malaria|disease|medical|surgery|patients?|nicu|safe water|therapy|deaf|hearing)\b"),
    ("Nature", r"\b(?:forests?|trees?|rivers?|ocean|species|wildlife|otters?|birds?|salmon|coral|whales?|sharks?|plastic|nature|conservation|animals?|dogs?|cats?|kangaroo|plants?|bees?|rewild\w*)\b"),
    ("Science", r"\b(?:scien\w+|study|research\w*|discover\w*|space|solar|telescope|battery|fossils?|astronom\w*|inventor|app)\b"),
]
PLACES = [
    ("Africa", r"\b(?:africa\w*|kenya|ghana|nigeria\w*|uganda|ethiopia|tanzania|maasai|rwanda|senegal|egypt|morocco|malawi|sudan)\b"),
    ("Asia", r"\b(?:asia\w*|india\w*|indonesia\w*|japan\w*|korea\w*|seoul|china|chinese|bhutan|buddhist kingdom|nepal|bangladesh|vietnam\w*|philippines|himalayan|ladakh|thailand|pakistan|palestin\w+)\b"),
    ("Europe", r"\b(?:europe\w*|uk|britain|british|england|scotland|wales|ireland|irish|france|french|german\w*|spain|portugal|italy|italian|dutch|netherlands|sweden|norway|denmark|poland|prague|czech|greece)\b"),
    ("Americas", r"\b(?:america\w*|u\.s\.|us|usa|canada|canadian|mexico|brazil\w*|colombia\w*|bogot\S|peru|chile|argentina|california|texas|montana|kentucky|new york\w*|seattle|portland|klamath|maryland|florida|amazon)\b"),
    ("Oceania", r"\b(?:australia\w*|new zealand|fiji|samoa|tonga|maori)\b"),
]
BLOCK = re.compile(r"\b(?:opinion|watch live|planned|proposes|could|may soon|warning|arrested|sweeps|gadget|sponsored|good news in history|what we.re reading|good news this week|more good news|annual report|gift guide|quotes|horoscope|best of 20\d\d|interview with|strippers?|giveaway|discount)\b", re.I)


def get_date(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        try:
            return parsedate_to_datetime(value).date().isoformat()
        except (TypeError, ValueError):
            return ""


def match(rules, title, default=""):
    return next((label for label, pattern in rules if re.search(pattern, title, re.I)), default)


def get_story(node, source, region, hosts, mode):
    title = " ".join(unescape(node.findtext("{*}title", default="")).split())
    link = node.find("{*}link")
    url = (link.get("href") or link.text or "").strip() if link is not None else ""
    guid = (node.findtext("{*}guid") or "").strip()
    if "/feed/view/" in url and guid.startswith("https://"):
        url = guid  # UN syndication links are not reader pages; the guid is.
    target = urlsplit(url)
    if target.scheme != "https" or target.hostname not in hosts or BLOCK.search(title):
        return None
    label = match(SIGNALS, title) if mode == "strict" else match(TOPICS, title, "People")
    published = get_date(next((node.findtext("{*}" + tag) for tag in ("pubDate", "published", "updated")
                              if node.findtext("{*}" + tag)), ""))
    if not label or not published:
        return None
    return {"id": hashlib.sha256(url.encode()).hexdigest()[:12], "title": title, "url": url,
            "source": source, "region": region if region != "World" else match(PLACES, title, region), "topic": label, "date": published, "curated": False}


def load_source(record):
    name, region, hosts, feed, mode = record
    request = Request(feed, headers={"User-Agent": "OpenProgress/1.0 (public institutional feed reader)"})
    try:
        with urlopen(request, timeout=12) as response:
            root = ET.fromstring(response.read(2_000_000))
        entries = root.findall(".//{*}item") or root.findall(".//{*}entry")
        stories = [story for entry in entries if (story := get_story(entry, name, region, hosts, mode))]
        return name, stories, bool(entries)
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"{name}: {type(error).__name__}: {error}")
        return name, [], False


def is_live(story):
    """Drop a story only when its source says the page is gone. Blocks and timeouts are inconclusive."""
    try:
        with urlopen(Request(story["url"], headers={"User-Agent": "Mozilla/5.0 (compatible; OpenProgress/1.0)"}), timeout=10):
            return True
    except HTTPError as error:
        return error.code not in (404, 410)
    except (OSError, ValueError):
        return True


def refresh():
    output = ROOT / "stories.json"
    previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {"stories": []}
    curated = json.loads((ROOT / "curated.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        batches = list(pool.map(load_source, SOURCES))
    available = [name for name, _, ok in batches if ok]
    if not available:
        raise SystemExit("No feed reachable. The existing digest was kept.")
    discovered = {story["url"]: story for _, items, _ in batches for story in items[:PER_SOURCE]}
    prior = {story["url"]: story for story in previous["stories"] if not story["curated"]}
    seen_titles = {" ".join(story["title"].casefold().split()) for story in curated}
    picks = [{key: value for key, value in story.items() if key != "dedupe_pattern"}
             for story in curated]
    stories = list(picks)
    for story in sorted((prior | discovered).values(), key=lambda item: (item["date"], not item["curated"]), reverse=True):
        title = " ".join(story["title"].casefold().split())
        duplicate_pick = any(story["url"] == item["url"] or
                             re.search(item.get("dedupe_pattern", r"(?!)"), title, re.I)
                             for item in curated)
        if title not in seen_titles and not duplicate_pick and not BLOCK.search(title):
            stories.append(story)
            seen_titles.add(title)
    stories.sort(key=lambda item: item["date"], reverse=True)
    with ThreadPoolExecutor(max_workers=12) as pool:
        live = list(pool.map(is_live, stories[:KEEP]))
    for story in (s for s, ok in zip(stories, live) if not ok):
        print("Source page gone, dropped:", story["url"])
    stories = [story for story, ok in zip(stories, live) if ok]
    if not stories:
        raise SystemExit("No story left after link checks. The existing digest was kept.")
    payload = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "available": available, "sourceCount": len(SOURCES), "stories": stories}
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(f"{len(payload['stories'])} stories; {len(available)}/{len(SOURCES)} feeds reachable")


if __name__ == "__main__":
    refresh()
