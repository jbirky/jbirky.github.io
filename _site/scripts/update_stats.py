#!/usr/bin/env python3
"""Refresh stats.json (h-index, citations, first-author citations, citations per year) from NASA ADS / SciX.

Usage:
    ADS_API_TOKEN=... python3 scripts/update_stats.py

Get a token at https://ui.adsabs.harvard.edu/user/settings/token.
Optional env vars:
    ADS_QUERY     ADS query selecting your papers
                  (default: your ORCID or author:"Birky, Jessica")
    FIRST_AUTHOR  surname matched against each paper's first author (default: Birky)
"""
import datetime
import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request

API = "https://api.adsabs.harvard.edu/v1"
QUERY = os.environ.get(
    "ADS_QUERY", 'orcid:"0000-0002-7961-6881" OR author:"Birky, Jessica"'
)
SURNAME = os.environ.get("FIRST_AUTHOR", "Birky").lower()
OUT = pathlib.Path(__file__).resolve().parent.parent / "stats.json"


def call(path, token, body=None):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    token = os.environ.get("ADS_API_TOKEN")
    if not token:
        sys.exit("Set ADS_API_TOKEN (https://ui.adsabs.harvard.edu/user/settings/token)")

    q = urllib.parse.urlencode(
        {"q": QUERY, "fl": "bibcode,first_author,citation_count", "rows": 2000}
    )
    docs = call(f"/search/query?{q}", token)["response"]["docs"]
    if not docs:
        sys.exit(f"No papers matched: {QUERY}")

    m = call(
        "/metrics",
        token,
        {"bibcodes": [d["bibcode"] for d in docs], "types": ["indicators", "basic", "citations", "histograms"]},
    )
    first = sum(
        d.get("citation_count") or 0
        for d in docs
        if (d.get("first_author") or "").lower().startswith(SURNAME)
    )
    # citations received per year: "total" counts every citing paper, "refereed" only refereed ones
    h = m["histograms"]["citations"]
    this_year = datetime.date.today().year
    years = sorted({int(y) for k in h if "normalized" not in k for y in h[k]})
    by_year = [
        {
            "y": y,
            "total": sum(h[k].get(str(y), 0) for k in h if "normalized" not in k),
            "refereed": sum(h[k].get(str(y), 0) for k in h if "normalized" not in k and k.startswith("refereed to")),
        }
        for y in years
        if y <= this_year
    ]
    stats = {
        "source": "SciX",
        "url": "https://scixplorer.org/search/metrics?q=" + urllib.parse.quote_plus(QUERY),
        "updated": datetime.date.today().isoformat(),
        "h_index": m["indicators"]["h"],
        "citations": m["citation stats"]["total number of citations"],
        "first_author_citations": first,
        "papers": len(docs),
        "citations_by_year": by_year,
    }
    OUT.write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
