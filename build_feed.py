"""Rebuild feed.xml from the MP3s in episodes/.

Usage: python3 build_feed.py [keep_n]
Keeps the newest `keep_n` episodes (default 42) and deletes older MP3s.
Episode titles/descriptions come from episodes/<stem>.txt if present.
Stems: <date> (morning, 5:00am AZ), <date>-midday (10:00am), <date>-eod (2:45pm).
"""
import os, sys, subprocess, datetime, html
from email.utils import format_datetime
from zoneinfo import ZoneInfo

BASE = "https://ch4otc-sudo.github.io/morning-brief"
ROOT = os.path.dirname(os.path.abspath(__file__))
EP = os.path.join(ROOT, "episodes")
AZ = ZoneInfo("America/Phoenix")
keep = int(sys.argv[1]) if len(sys.argv) > 1 else 42

# Publish time (Arizona) and sort order for each episode type, keyed by stem suffix.
SLOTS = {"": (5, 0, 0), "-midday": (10, 0, 1), "-eod": (14, 45, 2)}

def slot(stem):
    return SLOTS.get(stem[10:], (5, 0, 0))

eps = sorted((f for f in os.listdir(EP) if f.endswith(".mp3")),
             key=lambda f: (f[:10], slot(f[:-4])[2]), reverse=True)
for old in eps[keep:]:
    for ext in (".mp3", ".txt"):
        p = os.path.join(EP, old[:-4] + ext)
        if os.path.exists(p):
            os.remove(p)
eps = eps[:keep]

def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    s = int(float(out or 0))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"

items = []
for f in eps:
    stem = f[:-4]                      # e.g. 2026-12-01 or 2026-12-01-test
    path = os.path.join(EP, f)
    hh, mm, _ = slot(stem)
    day = datetime.datetime.strptime(stem[:10], "%Y-%m-%d").replace(hour=hh, minute=mm, tzinfo=AZ)
    label = {"-midday": "Midday Check", "-eod": "End of Day"}.get(stem[10:], "Morning Brief")
    title = label + ": " + day.strftime("%A, %B %-d")
    desc = "Markets, futures, and world news for the day."
    meta = os.path.join(EP, stem + ".txt")
    if os.path.exists(meta):
        lines = open(meta, encoding="utf-8").read().strip().split("\n", 1)
        title = lines[0].strip() or title
        if len(lines) > 1 and lines[1].strip():
            desc = lines[1].strip()
    items.append(f"""    <item>
      <title>{html.escape(title)}</title>
      <description>{html.escape(desc)}</description>
      <enclosure url="{BASE}/episodes/{f}" length="{os.path.getsize(path)}" type="audio/mpeg"/>
      <guid isPermaLink="false">morning-brief-{stem}-{os.path.getsize(path)}</guid>
      <pubDate>{format_datetime(day)}</pubDate>
      <itunes:duration>{duration(path)}</itunes:duration>
      <itunes:explicit>false</itunes:explicit>
    </item>""")

now = format_datetime(datetime.datetime.now(AZ))
feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Morning Brief</title>
    <link>{BASE}/</link>
    <atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>David's private daily briefing: markets, futures, and world news.</description>
    <language>en-gb</language>
    <lastBuildDate>{now}</lastBuildDate>
    <itunes:author>Morning Brief</itunes:author>
    <itunes:image href="{BASE}/cover.jpg"/>
    <itunes:category text="News"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
{chr(10).join(items)}
  </channel>
</rss>
"""
open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf-8").write(feed)
print(f"feed.xml written with {len(items)} episode(s)")
