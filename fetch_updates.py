#!/usr/bin/env python3
"""Collects release notes and announcements and writes updates.json for the Pipeline Patterns board.

Standard library only. Run it daily (see .github/workflows/daily.yml).
If a feed fails, the previous items for that source are kept and marked stale,
so one broken feed never empties the board.
"""
import html as htmllib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

OUT = Path(__file__).with_name("updates.json")
MAX_ITEMS = 6
HEADERS = {"User-Agent": "pipeline-radar/1.0 (personal learning board)"}

# Skip release candidates and snapshots from GitHub feeds.
PRERELEASE = re.compile(r"(\brc\d+|-rc|alpha|beta|snapshot|\.dev\d*)", re.I)
# Google Cloud release-note entries are titled with a date, so use the body text instead.
DATE_TITLE = re.compile(
    r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},? \d{4}$", re.I
)
# Keep only the AWS "What's New" posts that touch the data stack.
AWS_KEEP = re.compile(
    r"(glue|redshift|athena|s3 tables|\bmsk\b|kinesis|lake formation|sagemaker|bedrock|"
    r"\bemr\b|iceberg|aurora|opensearch|\bdms\b|mwaa|step functions|datazone)",
    re.I,
)

# Add or remove feeds here. Google Cloud feed URLs follow the pattern
# https://cloud.google.com/feeds/<product>-release-notes.xml. Check each one once.
FEEDS = [
    {"id": "aws", "name": "AWS What's New (data and AI)",
     "url": "https://aws.amazon.com/about-aws/whats-new/recent/feed/", "keep": AWS_KEEP},
    {"id": "bigquery", "name": "BigQuery release notes",
     "url": "https://cloud.google.com/feeds/bigquery-release-notes.xml"},
    {"id": "dataflow", "name": "Dataflow release notes",
     "url": "https://cloud.google.com/feeds/dataflow-release-notes.xml"},
    {"id": "pubsub", "name": "Pub/Sub release notes",
     "url": "https://cloud.google.com/feeds/pubsub-release-notes.xml"},
    {"id": "iceberg", "name": "Apache Iceberg releases",
     "url": "https://github.com/apache/iceberg/releases.atom", "skip_pre": True},
    {"id": "flink", "name": "Apache Flink releases",
     "url": "https://github.com/apache/flink/releases.atom", "skip_pre": True},
    {"id": "kafka", "name": "Apache Kafka tags",
     "url": "https://github.com/apache/kafka/tags.atom", "skip_pre": True},
    {"id": "airflow", "name": "Apache Airflow releases",
     "url": "https://github.com/apache/airflow/releases.atom", "skip_pre": True},
    {"id": "spark", "name": "Apache Spark releases",
     "url": "https://github.com/apache/spark/releases.atom", "skip_pre": True},
    {"id": "dbt", "name": "dbt Core releases",
     "url": "https://github.com/dbt-labs/dbt-core/releases.atom", "skip_pre": True},
]


def local(tag):
    return tag.rsplit("}", 1)[-1]


def snippet(raw, limit=140):
    text = re.sub(r"<[^>]+>", " ", htmllib.unescape(raw or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def rss_date(text):
    try:
        return parsedate_to_datetime(text).astimezone(timezone.utc).date().isoformat()
    except Exception:
        return None


def parse(data):
    """Parse an Atom or RSS document into a list of {title, url, date}."""
    root = ET.fromstring(data)
    items = []
    for el in root.iter():
        kind = local(el.tag)
        if kind not in ("entry", "item"):
            continue
        title = link = date = body = None
        for c in el:
            name = local(c.tag)
            if name == "title":
                title = (c.text or "").strip()
            elif name == "link":
                link = link or c.attrib.get("href") or (c.text or "").strip()
            elif name in ("updated", "published") and not date:
                date = (c.text or "").strip()[:10]
            elif name == "pubDate" and not date:
                date = rss_date(c.text or "")
            elif name in ("content", "summary", "description") and not body:
                body = c.text
        if title and DATE_TITLE.match(title) and body:
            title = snippet(body)
        if title and link:
            items.append({"title": title, "url": link, "date": date})
    return items


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def main():
    previous = {}
    if OUT.exists():
        try:
            previous = {g["id"]: g for g in json.loads(OUT.read_text())["groups"]}
        except Exception:
            pass

    groups = []
    for feed in FEEDS:
        group = {"id": feed["id"], "name": feed["name"], "status": "ok", "items": []}
        try:
            items = parse(fetch(feed["url"]))
            if feed.get("keep"):
                items = [i for i in items if feed["keep"].search(i["title"])]
            if feed.get("skip_pre"):
                items = [i for i in items if not PRERELEASE.search(i["title"])]
            if not items:
                raise ValueError("no matching items")
            group["items"] = items[:MAX_ITEMS]
        except Exception as exc:
            old = previous.get(feed["id"], {})
            group["items"] = old.get("items", [])
            group["status"] = "stale" if group["items"] else "failed"
            group["error"] = f"{type(exc).__name__}: {exc}"[:200]
            print(f"[{feed['id']}] {group['error']}", file=sys.stderr)
        groups.append(group)

    payload = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "groups": groups,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    ok = sum(g["status"] == "ok" for g in groups)
    print(f"Wrote {OUT.name}: {ok}/{len(groups)} feeds ok")


if __name__ == "__main__":
    main()
