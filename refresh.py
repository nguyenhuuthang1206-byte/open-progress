"""Refresh a static digest from allowlisted public institutional feeds."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ("Natural England", "Europe", ("www.gov.uk",), "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=natural-england"),
    ("UK Environment Agency", "Europe", ("www.gov.uk",), "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=environment-agency"),
    ("NASA", "Space", ("www.nasa.gov", "science.nasa.gov"), "https://www.nasa.gov/news-release/feed/"),
    ("NOAA", "Americas", ("www.noaa.gov",), "https://www.noaa.gov/rss.xml"),
    ("United Nations", "World", ("www.un.org", "news.un.org"), "https://www.un.org/sustainabledevelopment/feed/"),
]
SIGNALS = [
    ("Health", r"\b(?:ends? ebola|ending ebola|eliminat(?:es|ion of) (?:malaria|trachoma|measles)|polio vaccin\w* drive|certified malaria.free)\b"),
    ("Nature", r"\b(?:population\w* recover\w*|restore[ds]? \d[\d,]* (?:acres|hectares)|lifeline for native|nature reserve opens|new nature reserve|coast paths link up|path completed|funding boost for river|million for river work)\b"),
    ("Science", r"\b(?:longest.operating|first.ever (?:image|images|map)|confirmed for the first time|successfully (?:launches|landed|tests)|returns? (?:sample|samples))\b"),
]
BLOCK = re.compile(r"\b(?:opinion|watch live|planned|proposes|could|may soon|warning|arrested|sweeps|gadget|sponsored)\b", re.I)


def get_date(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        try:
            return parsedate_to_datetime(value).date().isoformat()
        except (TypeError, ValueError):
            return ""


def get_story(node, source, region, hosts):
    title = " ".join(unescape(node.findtext("{*}title", default="")).split())
    link = node.find("{*}link")
    url = (link.get("href") or link.text or "").strip() if link is not None else ""
    target = urlsplit(url)
    if target.scheme != "https" or target.hostname not in hosts or BLOCK.search(title):
        return None
    label = next((label for label, pattern in SIGNALS if re.search(pattern, title, re.I)), "")
    published = get_date(next((node.findtext("{*}" + tag) for tag in ("pubDate", "published", "updated")
                              if node.findtext("{*}" + tag)), ""))
    if not label or not published:
        return None
    return {"id": hashlib.sha256(url.encode()).hexdigest()[:12], "title": title, "url": url,
            "source": source, "region": region, "topic": label, "date": published, "curated": False}


def load_source(record):
    name, region, hosts, feed = record
    request = Request(feed, headers={"User-Agent": "OpenProgress/1.0 (public institutional feed reader)"})
    try:
        with urlopen(request, timeout=12) as response:
            root = ET.fromstring(response.read(2_000_000))
        entries = root.findall(".//{*}item") or root.findall(".//{*}entry")
        stories = [story for entry in entries if (story := get_story(entry, name, region, hosts))]
        return name, stories, bool(entries)
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"{name}: {type(error).__name__}: {error}")
        return name, [], False


def refresh():
    output = ROOT / "stories.json"
    previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {"stories": []}
    curated = json.loads((ROOT / "curated.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        batches = list(pool.map(load_source, SOURCES))
    available = [name for name, _, ok in batches if ok]
    if not available:
        raise SystemExit("No feed reachable. The existing digest was kept.")
    discovered = {story["url"]: story for _, items, _ in batches for story in items}
    prior = {story["url"]: story for story in previous["stories"] if not story["curated"]}
    seen_titles = {" ".join(story["title"].casefold().split()) for story in curated}
    stories = [{key: value for key, value in story.items() if key != "dedupe_pattern"}
               for story in curated]
    for story in sorted((prior | discovered).values(), key=lambda item: (item["date"], not item["curated"]), reverse=True):
        title = " ".join(story["title"].casefold().split())
        duplicate_pick = any(story["url"] == item["url"] or
                             re.search(item.get("dedupe_pattern", r"(?!)"), title, re.I)
                             for item in curated)
        if title not in seen_titles and not duplicate_pick:
            stories.append(story)
            seen_titles.add(title)
    payload = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "available": available, "sourceCount": len(SOURCES), "stories": stories[:36]}
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(f"{len(payload['stories'])} stories; {len(available)}/{len(SOURCES)} feeds reachable")


if __name__ == "__main__":
    refresh()
