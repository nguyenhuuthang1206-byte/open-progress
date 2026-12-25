# Open Progress

A no-account positive news digest built for [POIDH bounty #1627](https://poidh.xyz/base/bounty/1627).

[Open the live digest](https://nguyenhuuthang1206-byte.github.io/open-progress/)

## How the feed works

A GitHub Actions job runs daily and does four things:

1. `refresh.py` reads ten public RSS and Atom feeds. Seven general newsrooms and agencies must match a rule for a finished outcome. Three good-news publishers skip that rule and are screened for round-ups, promotions and similar filler.
2. It accepts HTTPS links on each publisher's own hosts, removes repeats, and opens every source link. A story is dropped if its source returns 404 or 410.
3. It carries over the published edition, up to 200 stories, so a story stays after it leaves its feed and one feed outage does not empty the page.
4. `build_pages.py` gives each story its own page and Open Graph image under `/s/<id>/`.

A match means a publisher reported it. It is not an independent fact-check. The site stores headlines and link metadata, not article text, and has no accounts, API keys or trackers.

## Suggest a story

[Open an issue](https://github.com/nguyenhuuthang1206-byte/open-progress/issues/new?title=Story%20suggestion) with the original link and what changed. Accepted suggestions go into `curated.json`.

## Run locally

    pip install pillow
    python refresh.py
    mkdir public && cp *.html *.css *.js stories.json og.png public/
    python build_pages.py public
    python -m http.server 8000 -d public

Open http://localhost:8000. Check topic and region filters, original source links, and a direct story link from Copy link.

Code is released under the MIT license. Publisher content remains subject to the publisher's terms.
