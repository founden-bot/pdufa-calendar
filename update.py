"""Write the FDA decision dates into this repository.

Reads the open feed of NewScience (or a saved copy of it), then writes data/fda-decision-dates.csv,
data/fda-decision-dates.json, data/fda-decision-dates.ics and the table in README.md.
Python 3.9 or newer, no packages.

    python update.py                  read the live feed
    python update.py feed.json        read a saved copy
"""
import csv
import datetime as dt
import io
import json
import pathlib
import re
import sys
import urllib.request

FEED = "https://newscience.ac/api/v1/fda-decisions"
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data"
FIELDS = ["date", "status", "drug", "brand", "company", "ticker", "application", "review", "for", "what_it_is",
          "quote", "source_url", "announced_on", "moved_from", "note", "nct", "slug", "url"]
START, END = "<!-- dates:start -->", "<!-- dates:end -->"


def read_feed():
    if len(sys.argv) > 1:
        return json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    ask = urllib.request.Request(FEED, headers={"User-Agent": "fda-decision-dates-repo/1.0"})
    with urllib.request.urlopen(ask, timeout=60) as answer:
        return json.load(answer)


def when(value):
    """A day as words. Some companies name only a month or a quarter, and those stay as they were given."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        day = dt.date.fromisoformat(value)
        return f"{day:%b} {day.day}, {day.year}"
    if re.fullmatch(r"\d{4}-\d{2}", value):
        return f"{dt.date.fromisoformat(value + '-01'):%B %Y}"
    return value


def cell(value):
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def name(row):
    drug, brand = row["drug"], row.get("brand")
    return f"{brand} ({drug})" if brand and brand.lower() != drug.lower() else drug


def table(rows, last):
    out = [f"| Date | Drug | Company | For | {last} |", "|---|---|---|---|---|"]
    for row in rows:
        ticker = f" ({row['ticker']})" if row.get("ticker") else ""
        end = f"[{'announcement' if last == 'Source' else row['status']}]({row['source_url']})"
        what = f"{row['for']}. {row['note']}" if row.get("note") else row["for"]
        out.append(f"| {when(row['date'])} | [{cell(name(row))}]({row['url']}) | {cell(row['company'])}{ticker} | "
                   f"{cell(what)} | {end} |")
    return "\n".join(out)


def ics(rows, read_on):
    def esc(text):
        return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", " ")

    def fold(line):
        raw, parts = line.encode("utf-8"), []
        while len(raw) > 73:
            cut = 73
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            parts.append(raw[:cut].decode("utf-8"))
            raw = raw[cut:]
        parts.append(raw.decode("utf-8"))
        return "\r\n ".join(parts)

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//NewScience//FDA decision dates//EN",
             "X-WR-CALNAME:FDA decision dates"]
    for row in rows:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["date"]):
            continue
        day = dt.date.fromisoformat(row["date"])
        lines += ["BEGIN:VEVENT", f"UID:{row['slug']}@newscience.ac", f"DTSTAMP:{read_on.replace('-', '')}T000000Z",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + dt.timedelta(days=1):%Y%m%d}",
                  "SUMMARY:" + esc(f"FDA decision due: {name(row)}, {row['company']}"),
                  "DESCRIPTION:" + esc(f"For {row['for']}. \"{row['quote']}\" {row['source_url']}"),
                  "URL:" + row["url"], "END:VEVENT"]
    return "\r\n".join(fold(line) for line in lines + ["END:VCALENDAR"]) + "\r\n"


def main():
    feed = read_feed()
    rows = feed["decisions"]
    if len(rows) < 20 or not all(row.get("quote") and row.get("source_url") and row.get("date") for row in rows):
        sys.exit("The feed looks incomplete, so nothing was written.")
    rows.sort(key=lambda row: (row["date"], row["drug"].lower()))
    waiting = [row for row in rows if row["status"] == "waiting"]
    decided = [row for row in rows if row["status"] != "waiting"]
    decided.sort(key=lambda row: row["date"], reverse=True)

    DATA.mkdir(exist_ok=True)
    sheet = io.StringIO()
    writer = csv.DictWriter(sheet, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "moved_from": (row.get("earlier") or {}).get("date")})
    (DATA / "fda-decision-dates.csv").write_text(sheet.getvalue(), encoding="utf-8")
    (DATA / "fda-decision-dates.json").write_text(json.dumps(feed, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (DATA / "fda-decision-dates.ics").write_bytes(ics(waiting, feed["read_on"]).encode("utf-8"))

    parts = [f"**{len(waiting)} drugs are waiting for an FDA decision.** Announcements last read on {when(feed['read_on'])}."]
    months = {}
    for row in waiting:
        months.setdefault(row["date"][:7], []).append(row)
    for month, group in months.items():
        parts.append(f"### {when(month)}\n\n{table(group, 'Source')}")
    if decided:
        parts.append(f"### Decided\n\n{table(decided, 'Decision')}")
    readme = HERE / "README.md"
    text = readme.read_text(encoding="utf-8")
    head, rest = text.split(START, 1)
    tail = rest.split(END, 1)[1]
    readme.write_text(f"{head}{START}\n" + "\n\n".join(parts) + f"\n{END}{tail}", encoding="utf-8")
    print(f"{len(waiting)} waiting, {len(decided)} decided, read on {feed['read_on']}")


if __name__ == "__main__":
    main()
