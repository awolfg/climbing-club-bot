"""RCC Notifier: posts permit deadlines, campsite reminders, and
weekend wildfire/smoke warnings to GroupMe.

Usage:
  python3 bot.py                     # normal run (posts for real)
  python3 bot.py --dry-run           # print what it WOULD post, send nothing
  python3 bot.py --dry-run --date 2026-10-31
  python3 bot.py --preview 365       # list every scheduled post in the next N days
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import ssl
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import calendar_events

HERE = Path(__file__).parent
STATE_FILE = HERE / "state.json"
PACIFIC = ZoneInfo("America/Los_Angeles")
CATCH_UP_DAYS = 2  # how far back to send reminders that missed their day

# NPS parks checked for wildfire closures. California only: out-of-state parks get
# permit reminders, but no closure news.
PARKS = {"yose": "Yosemite", "pinn": "Pinnacles", "jotr": "Joshua Tree",
         "seki": "Sequoia & Kings Canyon"}

FIRE = re.compile(r"\b(wild)?fires?\b", re.I)
NOT_WILDFIRE = re.compile(r"prescribed|campfire|fire (restriction|danger|road)", re.I)

# Official pages the bot re-reads weekly. If the dates on them change, the
# club admin is told privately (the group chat is not).
WATCHED_PAGES = [
    calendar_events.LINKS["zion_permits"],
    calendar_events.LINKS["half_dome"],
    calendar_events.LINKS["yose_camp"],
    calendar_events.LINKS["jotr_camp"],
    "https://www.scu.edu/registrar/ugrd-academic-calendar/",  # SCU breaks (scu_calendar.py)
]

# Weekend smoke check (US AQI 151+ = "Unhealthy").
SMOKE_SPOTS = {
    "Yosemite Valley": (37.7456, -119.5936),
    "Pinnacles": (36.4906, -121.1825),
    "Castle Rock": (37.2303, -122.0960),
    "Lover's Leap": (38.8007, -120.1394),
    "Joshua Tree": (34.0122, -116.1680),
}
SMOKE_AQI = 151


# ---------------------------------------------------------------- helpers

def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def http(url, data=None, headers=None):
    headers = {"User-Agent": "RCC-Notifier (GroupMe bot)", **(headers or {})}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as resp:
        return resp.read().decode("utf-8", "replace")


def get_json(url, headers=None):
    return json.loads(http(url, headers=headers))


def clean(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


# macOS Python installs can lack root certificates; use the system bundle if present.
SSL_CONTEXT = ssl.create_default_context()
if Path("/etc/ssl/cert.pem").exists():
    SSL_CONTEXT.load_verify_locations("/etc/ssl/cert.pem")


def bot_id():
    if os.environ.get("BOT_ID"):
        return os.environ["BOT_ID"].strip()
    return (HERE / "bot_id.txt").read_text().strip()


def post(text, dry_run):
    text = text[:1000]  # GroupMe limit
    if dry_run:
        print("----- WOULD POST -----\n" + text + "\n")
        return
    http("https://api.groupme.com/v3/bots/post", {"bot_id": bot_id(), "text": text})
    print("Posted:", text.splitlines()[0])


def notify_admin(title, body, dry_run):
    """Private notice to the club admin (a GitHub issue, which GitHub emails)."""
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if dry_run or not (repo and token):
        print(f"----- PRIVATE NOTICE (not sent to group) -----\n{title}\n{body}\n")
        return
    http(f"https://api.github.com/repos/{repo}/issues", {"title": title, "body": body},
         {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})


# ---------------------------------------------------------------- jobs

def pack_groups(items, limit=1000):
    """Group same-day (id, message) reminders into as few GroupMe messages as fit."""
    groups = []
    for id, m in items:
        if groups and sum(len(x) + 2 for _, x in groups[-1]) + len(m) <= limit:
            groups[-1].append((id, m))
        else:
            groups.append([(id, m)])
    return groups


def pack(msgs, limit=1000):
    return ["\n\n".join(m for _, m in g) for g in pack_groups([(None, m) for m in msgs], limit)]


def run_calendar(today, state, dry_run, ready):
    posted = set(state.get("posted", []))
    due = []
    # GitHub sometimes skips runs for hours, so also catch up on the last couple
    # of days' reminders in case none of that day's runs happened after 8am.
    for late in range(CATCH_UP_DAYS, -1 if ready else 0, -1):
        for id, msg in calendar_events.posts_for(today - dt.timedelta(days=late)):
            if id in posted:
                continue
            if late == 1:
                msg = msg.replace("tomorrow", "today")
            elif late > 1 and "tomorrow" in msg:
                continue  # already happened
            due.append((id, msg))
    for group in pack_groups(due):
        post("\n\n".join(m for _, m in group), dry_run)
        # Record each message as soon as it's sent, so a later failure can't cause a repeat.
        posted.update(id for id, _ in group)
        state["posted"] = sorted(posted)


MONTHS = ("January|February|March|April|May|June|July|August|September|October|"
          "November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec")
DATE_RE = re.compile(rf"\b(?:{MONTHS})\.? \d{{1,2}}\b")


SCU_CALENDAR_PAGE = "https://www.scu.edu/registrar/ugrd-academic-calendar/"


def page_dates(url):
    html = http(url)
    if url == SCU_CALENDAR_PAGE:
        # Track which calendar PDFs are posted (new years and revisions).
        return sorted(set(re.findall(r"\d{4}-\d{4}-UGRAD[^\"'/<>]*\.pdf", html)))
    html = re.sub(r"(?s)<(script|style).*?</\1>", " ", html)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    text = text.split("Last updated:")[0]  # ignore the page's own "last updated" stamp
    return sorted(set(DATE_RE.findall(text)))


def run_page_watch(today, state, dry_run, force=False):
    last = state.get("last_page_check")
    if not force and last and (today - dt.date.fromisoformat(last)).days < 7:
        return
    pages = state.setdefault("pages", {})
    for url in WATCHED_PAGES:
        try:
            dates = page_dates(url)
        except Exception as e:
            print(f"Could not read {url}: {e}")
            continue
        digest = hashlib.sha256("|".join(dates).encode()).hexdigest()[:16]
        old = pages.get(url)
        if old and old["hash"] != digest:
            added = sorted(set(dates) - set(old["dates"]))
            removed = sorted(set(old["dates"]) - set(dates))
            if url == SCU_CALENDAR_PAGE:
                notify_admin(
                    "SCU posted a new or revised academic calendar",
                    f"New calendar file(s): {', '.join(added) or '(none)'}\n{url}\n\n"
                    "The bot times campsite reminders to SCU breaks using rules in "
                    "scu_calendar.py. Check that spring break, winter break, and the 3-day "
                    "weekends still match (add the new dates to OFFICIAL and run "
                    "`python3 scu_calendar.py`).",
                    dry_run)
                pages[url] = {"hash": digest, "dates": dates}
                continue
            notify_admin(
                "Park page dates changed: please double-check the bot's calendar",
                f"The dates listed on this official page changed:\n{url}\n\n"
                f"New dates on page: {', '.join(added) or '(none)'}\n"
                f"Dates no longer on page: {', '.join(removed) or '(none)'}\n\n"
                "If a permit/booking date moved, update calendar_events.py.",
                dry_run)
        pages[url] = {"hash": digest, "dates": dates}
    state["last_page_check"] = today.isoformat()


def park_closures():
    key = os.environ.get("NPS_API_KEY")
    if not key:
        raise ValueError("no NPS_API_KEY set")
    url = f"https://developer.nps.gov/api/v1/alerts?parkCode={','.join(PARKS)}&limit=200"
    return [a for a in get_json(url, {"X-Api-Key": key})["data"] if a.get("category") == "Park Closure"]


def smoky_spots(days):
    """Crags with unhealthy air forecast during the day on any of `days`."""
    days = {d.isoformat() for d in days}
    bad = []
    for name, (lat, lon) in SMOKE_SPOTS.items():
        h = get_json("https://air-quality-api.open-meteo.com/v1/air-quality?"
                     f"latitude={lat}&longitude={lon}&hourly=us_aqi&forecast_days=7"
                     "&timezone=America%2FLos_Angeles")["hourly"]
        daytime = [a for t, a in zip(h["time"], h["us_aqi"])
                   if a is not None and t[:10] in days and 8 <= int(t[11:13]) <= 18]
        if daytime and max(daytime) >= SMOKE_AQI:
            bad.append(f"{name} (AQI up to {max(daytime)})")
    return bad


def weekly_day(today, weekday, ready):
    """This week's `weekday` once its post is due (8am that day), or the day
    before if that was missed (GitHub sometimes skips runs for hours)."""
    late = (today.weekday() - weekday) % 7
    if late > 1 or (late == 0 and not ready):
        return None
    return today - dt.timedelta(days=late)


def run_weekend_fire(today, state, dry_run, ready):
    """Thursdays: one warning if smoke or a wildfire closure affects this weekend."""
    thursday = weekly_day(today, 3, ready)
    id = f"smoke-{thursday}"
    if not thursday or id in state.get("posted", []):
        return
    smoky = smoky_spots(thursday + dt.timedelta(days=n) for n in (2, 3))
    # Each fire closure is announced once, not every week it lasts.
    seen = set(state.get("fire_seen", state.get("alerts_seen", [])))
    fires = [a for a in park_closures()
             if a["id"] not in seen and FIRE.search(a["title"] + " " + a.get("description", ""))
             and not NOT_WILDFIRE.search(a["title"] + " " + a.get("description", ""))]
    lines = [f"{PARKS[a['parkCode']]}: {a['title']}." for a in fires[:3]]
    if smoky:
        lines.append(f"Unhealthy smoke in the forecast at {', '.join(smoky)}.")
    if lines:
        post("🔥 Heads up for this weekend:\n" + "\n".join(f"• {l}" for l in lines)
             + "\nMight be worth picking another crag. Check the live map before you drive: "
               "https://fire.airnow.gov", dry_run)
    state["fire_seen"] = sorted(seen | {a["id"] for a in fires})
    state.setdefault("posted", []).append(id)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="print instead of posting")
    ap.add_argument("--date", help="pretend today is YYYY-MM-DD (implies --dry-run)")
    ap.add_argument("--preview", type=int, metavar="DAYS",
                    help="list every scheduled post in the next DAYS days")
    ap.add_argument("--check-pages", action="store_true", help="re-read watched pages now")
    args = ap.parse_args()

    now = dt.datetime.now(PACIFIC)
    today = dt.date.fromisoformat(args.date) if args.date else now.date()
    dry_run = args.dry_run or bool(args.date)

    if args.preview:
        for i in range(args.preview):
            day = today + dt.timedelta(days=i)
            msgs = pack([m for _, m in calendar_events.posts_for(day)])
            for msg in msgs:
                print(f"===== {day:%a %b %d, %Y} =====\n{msg}\n")
        return

    state = load_state()
    # Scheduled posts go out from 8am Pacific, and nothing posts overnight.
    ready = bool(args.date) or now.hour >= 8
    awake = bool(args.date) or 8 <= now.hour < 22
    jobs = [
        ("page watcher", lambda: run_page_watch(today, state, dry_run, force=args.check_pages)),
    ]
    if awake:
        jobs += [
            ("calendar", lambda: run_calendar(today, state, dry_run, ready)),
            ("weekend fire check", lambda: run_weekend_fire(today, state, dry_run, ready)),
        ]
    failures = state.setdefault("failures", {})
    for old in set(failures) - {name for name, _ in jobs} - ({"calendar", "weekend fire check"} if not awake else set()):
        del failures[old]  # checks that no longer exist
    for name, job in jobs:
        # One broken website shouldn't stop the other checks (or lose state).
        try:
            job()
            failures.pop(name, None)
        except Exception as e:
            print(f"ERROR in {name}: {e!r}")
            if not isinstance(failures.get(name), dict):
                failures[name] = {"since": now.isoformat()}
            # Websites hiccup; only bother the admin if it's broken for a day.
            # (Go by the clock, not a count of runs: GitHub often skips runs.)
            failure = failures[name]
            if (not failure.get("emailed")
                    and now - dt.datetime.fromisoformat(failure["since"]) >= dt.timedelta(days=1)):
                notify_admin(f"The bot's '{name}' check has been failing for a day",
                             f"Last error:\n{e!r}\n\nThe other checks are still running.",
                             dry_run)
                failure["emailed"] = True
    if not dry_run:
        save_state(state)


if __name__ == "__main__":
    sys.exit(main())
