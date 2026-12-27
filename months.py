"""Write one release per month: the FDA decisions due, those made and the trial results expected.

Reads the open feeds of NewScience and keeps the releases 2027-01, 2027-02 and so on of this repository as the pages
of the current month and the six after it. Python 3.9 or newer, no packages.

    python months.py                          prints the pages
    GITHUB_TOKEN=... python months.py         writes them (what the daily workflow does)
"""
import datetime as dt
import json
import os
import re
import urllib.request

SITE = "https://newscience.ac"
API = f"https://api.github.com/repos/{os.environ.get('GITHUB_REPOSITORY', 'founden-bot/pdufa-calendar')}/releases"


def get(path):
    ask = urllib.request.Request(SITE + path, headers={"User-Agent": "fda-decision-dates-repo/1.0"})
    with urllib.request.urlopen(ask, timeout=60) as answer:
        return json.load(answer)


def github(method, url, body=None):
    ask = urllib.request.Request(url, json.dumps(body).encode() if body else None, method=method, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(ask, timeout=60) as answer:
        return json.load(answer)


def words(day):
    d = dt.date.fromisoformat(day)
    return f"{d:%B} {d.day}, {d.year}"


def name(row):
    brand, drug = row.get("brand"), row["drug"]
    return f"{brand} ({drug})" if brand and brand.lower() != drug.lower() else drug


def who(row):
    return row["company"] + (f" ({row['ticker']})" if row.get("ticker") else "")


def page(month, feed, results):
    label = f"{dt.date.fromisoformat(month + '-01'):%B %Y}"
    quarter = f"{month[:4]}-Q{(int(month[5:]) + 2) // 3}"
    rows = sorted(feed["decisions"], key=lambda r: (len(r["date"]) < 10, r["date"], name(r).lower()))
    due = [r for r in rows if r["status"] == "waiting" and r["date"][:7] == month]
    made = [r for r in rows if r["status"] != "waiting" and r["date"][:7] == month]
    early = [r for r in rows if r["status"] != "waiting" and ((r.get("was_due") or {}).get("date") or "")[:7] == month and r["date"][:7] < month]
    loose = [r for r in rows if r["status"] == "waiting" and r["date"] == quarter]
    trials = [r for r in results if r["status"] == "waiting" and r["expected"] == f"in {label}"]
    if not due and not made:
        return None

    def line(r):
        when = words(r["date"]) if len(r["date"]) == 10 else f"{label}, no day named"
        note = f" {r['note']}" if r.get("note") else ""
        return f"- **{when}: [{name(r)}]({r['url']})**, {who(r)}, for {r['for']}.{note} [The company's announcement]({r['source_url']})"

    n = len(due)
    out = [f"**{n} FDA decision{'s' if n != 1 else ''} on drugs {'are' if n != 1 else 'is'} due in {label}**, still waiting when we last "
           f"read the companies' announcements on {words(feed['read_on'])}. These days are called PDUFA dates or goal dates: the FDA can "
           "decide earlier, and sometimes later.", "", *map(line, due)]
    if early:
        out += ["", f"## No longer due in {label}: the FDA decided early", "", *(
            f"- [{name(r)}]({r['url']}), {who(r)}: {r['status']} on {words(r['date'])}. Its date was {words(r['was_due']['date'])}, and some lists still show that. "
            f"[The company's announcement]({r['source_url']})" for r in early)]
    if made:
        out += ["", f"## Decided in {label}", "", *(
            f"- [{name(r)}]({r['url']}), {who(r)}: {r['status']} on {words(r['date'])}. [The company's announcement]({r['source_url']})" for r in made)]
    if loose:
        out += ["", "## Due in the same quarter, without a month", "", *(f"- [{name(r)}]({r['url']}), {who(r)}, for {r['for']}." for r in loose)]
    if trials:
        out += ["", f"## Trial results expected in {label}", "", *(
            f"- [{r['drug']}]({r['url']}), {who(r)}, for {r['for']}, phase {r['phase']}." for r in trials)]
    if month == "2027-01":
        out += ["", "## The J.P. Morgan Healthcare Conference, January 11 to 14", "",
                "Many biotechs tell investors there what they expect from the year: "
                "[who speaks when](https://github.com/founden-bot/jpm-healthcare-conference-2027), by day."]
    here = f"{SITE}/pdufa-calendar/{label.lower().replace(' ', '-')}"
    out += ["", f"The same month with each company's own sentence, and a free weekly email of what moved: [{here[8:]}]({here}). "
            f"To see only your own companies, [paste your tickers]({SITE}/biotech-watchlist). [Researcher Pro]({SITE}/pricing) gives every list whole as a file and an email the same day an FDA or trial date moves: free for 21 days without a card, then $49 a month.", "",
            "Refreshed every morning. Data: CC BY 4.0. This is not investment advice."]
    return f"PDUFA dates {label}: {n} FDA decision{'s' if n != 1 else ''} due, and biotech catalysts", "\n".join(out)


def main():
    feed, results = get("/api/v1/fda-decisions"), get("/api/v1/expected-readouts")["expected_results"]
    today = dt.date.today()
    months = [f"{y}-{m:02d}" for y, m in ((today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12 + 1) for i in range(7))]
    write = "GITHUB_TOKEN" in os.environ
    there = {r["tag_name"]: r for r in github("GET", API + "?per_page=100")} if write else {}
    for month in months:
        made = page(month, feed, results)
        if not made:
            continue
        title, body = made
        if not write:
            print(f"# {title}\n\n{body}\n\n")
            continue
        old = there.get(month)
        plain = lambda text: re.sub(r"\s+", " ", text or "")
        if old and old["name"] == title and plain(old["body"]) == plain(body):
            print(month, "the same already")
            continue
        sent = {"tag_name": month, "name": title, "body": body, "make_latest": "false"}
        done = github("PATCH", f"{API}/{old['id']}", sent) if old else github("POST", API, {**sent, "target_commitish": "main"})
        print(month, done["html_url"])


if __name__ == "__main__":
    main()
