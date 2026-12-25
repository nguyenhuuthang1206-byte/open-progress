# Open Progress

A no-account positive news digest built for [POIDH bounty #1627](https://poidh.xyz/base/bounty/1627).

[Open the live digest](https://nguyenhuuthang1206-byte.github.io/open-progress/)

## How the feed works

The refresh script reads RSS and Atom from five institutional publishers. It accepts HTTPS article links on their allowed hosts, applies outcome-oriented headline rules, removes repeated links and headlines, and retains a previous edition during upstream errors. The digest marks automated matches and editor picks separately. A feed match reflects what an institution published, not an independent fact-check.

The public site contains no API keys, accounts, or wallet connections. A repository workflow rebuilds and publishes the edition daily and can also be run on demand. The site displays the last successful check and how many sources responded. The feed stores publisher headlines and link metadata rather than copies of the articles.

## Run locally

    python refresh.py
    python -m http.server 8000

Open http://localhost:8000. Check topic and region filters, original source links, and a direct story link from Copy link.

Code is released under the MIT license. Publisher content remains subject to the publisher's terms.
