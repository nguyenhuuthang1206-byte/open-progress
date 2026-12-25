"""Write one static page and one Open Graph image per story into public/s/<id>/."""
from html import escape
from pathlib import Path
from urllib.parse import quote
import json
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SITE = "https://nguyenhuuthang1206-byte.github.io/open-progress/"
SERIF = ("DejaVuSerif.ttf", "georgia.ttf")
SANS = ("DejaVuSans-Bold.ttf", "arialbd.ttf")
COLORS = {"Nature": "#224b3e", "Health": "#5b2f3a", "Science": "#24395c", "People": "#6a4318"}


def font(names, size):
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise SystemExit("No usable font: install fonts-dejavu-core")


def wrap(draw, text, face, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=face) <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    return [entry for entry in [*lines, line] if entry]


def card(story, target):
    image = Image.new("RGB", (1200, 630), COLORS.get(story["topic"], "#224b3e"))
    draw = ImageDraw.Draw(image)
    for size in (68, 60, 52, 44, 38):
        face = font(SERIF, size)
        lines = wrap(draw, story["title"], face, 1040)
        if len(lines) * size * 1.25 <= 330:
            break
    label = font(SANS, 24)
    draw.text((78, 68), f"{story['topic']}  /  {story['region']}".upper(), font=label, fill="#dce6a9")
    for index, line in enumerate(lines):
        draw.text((78, 128 + index * size * 1.25), line, font=face, fill="#fff9ec")
    draw.line((78, 508, 1122, 508), fill="#dce6a9", width=2)
    draw.text((78, 536), "Source: " + story["source"], font=label, fill="#fff9ec")
    mark = "Open Progress · POIDH #1627"
    draw.text((1122 - draw.textlength(mark, font=label), 536), mark, font=label, fill="#dce6a9")
    image.save(target, optimize=True)


def page(story):
    title, source, url = escape(story["title"]), escape(story["source"]), escape(story["url"])
    here = f"{SITE}s/{story['id']}/"
    note = f"<p class=\"lede\">{escape(story['note'])}</p>" if story.get("note") else ""
    how = "Chosen by the editor." if story["curated"] else "Found by the daily feed check."
    share = quote(f"{story['title']} {here}")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · Open Progress</title>
  <meta name="description" content="Good news from {source}, with a link to the original.">
  <link rel="canonical" href="{here}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Open Progress">
  <meta property="og:url" content="{here}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="Good news from {source}, with a link to the original.">
  <meta property="og:image" content="{here}og.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="stylesheet" href="../../style.css">
</head>
<body>
  <header class="masthead wrap">
    <a class="wordmark" href="../../"><span class="brand-dot" aria-hidden="true"></span> Open Progress</a>
    <a href="../../#digest">All stories</a>
  </header>
  <main class="single wrap">
    <p class="eyebrow">{escape(story['topic'])} / {escape(story['region'])}</p>
    <h1>{title}</h1>
    {note}
    <p class="small">{source} · <time datetime="{story['date']}">{story['date']}</time> · {how}</p>
    <p class="single-actions"><a class="primary" href="{url}">Read it at {source} ↗</a>
      <a href="https://x.com/intent/post?text={share}">Share on X ↗</a></p>
  </main>
  <footer class="wrap"><a href="https://poidh.xyz/base/bounty/1627">Built for POIDH bounty #1627</a></footer>
</body>
</html>
"""


def main(public):
    stories = json.loads((ROOT / "stories.json").read_text(encoding="utf-8"))["stories"]
    for story in stories:
        folder = public / "s" / story["id"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(page(story), encoding="utf-8")
        card(story, folder / "og.png")
    print(f"{len(stories)} story pages written")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "public"))
