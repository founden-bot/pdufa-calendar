"""Write the release "this-week": what can move a biotech share this week and the next.

Reads the open feed of NewScience: FDA decisions, promised trial results, lock-ups that end, stock exchange deadlines and
the J.P. Morgan conference. From Saturday, New York time, it is the week that starts next. Python 3.9 or newer, no packages.

    python week.py                          prints the page
    GITHUB_TOKEN=... python week.py         writes it (what the daily workflow does)
"""
import os
import re

from months import API, SITE, get, github, words

TAG = "this-week"


def page(feed):
    week, after = feed["this_week"], feed["next_week"]
    line = lambda e: f"- **[{e['what']}]({e['url']})**. {e['detail']}"
    none = "No company on our lists named a day in this week."
    out = [f"**{week['label']}: {len(week['events'])} dates that can move a biotech share**, as far as the companies named them and we read it by {words(feed['read_on'])}.", "",
           *(map(line, week["events"]) if week["events"] else [none]),
           "", f"## Next week, {after['label']}", "", *(map(line, after["events"]) if after["events"] else [none]),
           "", "## Results without a date", "", "Large trials that have ended and not reported can bring news any day: "
           "[which they are](https://github.com/founden-bot/clinical-trial-result-timing/releases/tag/trials-ended-no-result-yet).",
           "", f"The same week with what came out in the last seven days, and a free weekly email: [{feed['page'][8:]}]({feed['page']}). "
           f"To see only your own companies, [paste your tickers]({SITE}/biotech-watchlist). [Researcher Pro]({SITE}/pricing) gives every list whole as a file and an email the same day an FDA or trial date moves: free for 21 days without a card, then $49 a month.",
           "", "Refreshed every morning. Data: CC BY 4.0. This is not investment advice."]
    return f"Biotech catalysts this week: {week['label']}", "\n".join(out)


def main():
    feed = get("/api/v1/catalysts?week=this")
    if "this_week" not in feed:
        return print("the feed has no week yet")
    title, body = page(feed)
    if "GITHUB_TOKEN" not in os.environ:
        return print(f"# {title}\n\n{body}")
    old = next((r for r in github("GET", API + "?per_page=100") if r["tag_name"] == TAG), None)
    plain = lambda text: re.sub(r"\s+", " ", text or "")
    if old and old["name"] == title and plain(old["body"]) == plain(body):
        return print("the same already")
    sent = {"tag_name": TAG, "name": title, "body": body, "make_latest": "false"}
    done = github("PATCH", f"{API}/{old['id']}", sent) if old else github("POST", API, {**sent, "target_commitish": "main"})
    print(done["html_url"])


if __name__ == "__main__":
    main()
