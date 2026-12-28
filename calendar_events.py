"""Every date-based reminder the bot posts.

To add or change a reminder, edit events_for_year() below. Each helper
returns (post_date, id, message) tuples; the bot posts any whose post_date
is today.

Dates were checked against the official park/agency pages on 2026-09-30.
Items marked "approx" follow a typical pattern rather than an official rule.
"""
import datetime as dt

import scu_calendar

LINKS = {
    "mystery": "https://www.recreation.gov/permits/4251916",
    "subway": "https://www.recreation.gov/permits/4251917",
    "zion_permits": "https://www.nps.gov/zion/planyourvisit/canyoneeringpermits.htm",
    "wave": "https://www.blm.gov/programs/recreation/permits-and-passes/lotteries-and-permit-systems/arizona/coyote-buttes-north",
    "havasupai": "https://havasupaireservations.com/",
    "whitney": "https://www.recreation.gov/permits/445860",
    "half_dome": "https://www.nps.gov/yose/planyourvisit/hdpermits.htm",
    "jotr_camp": "https://www.nps.gov/jotr/planyourvisit/campgrounds.htm",
    "yose_camp": "https://www.nps.gov/yose/planyourvisit/camping.htm",
    "pinn_camp": "https://www.nps.gov/pinn/planyourvisit/camp.htm",
    "pinn_raptor": "https://www.nps.gov/pinn/planyourvisit/advisory.htm",
    "reserve_ca": "https://www.reservecalifornia.com/",
}

DAY = dt.timedelta(days=1)


def nth_weekday(year, month, weekday, n):
    """nth (1-based) weekday of a month. weekday: Monday=0 ... Sunday=6."""
    first = dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + dt.timedelta(days=offset + 7 * (n - 1))


def last_weekday(year, month, weekday):
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - DAY
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def last_day_of_month(year, month):
    return dt.date(year + (month == 12), month % 12 + 1, 1) - DAY


def add_months(d, n):
    """Same day n months later (or earlier, for negative n), clamped to month end."""
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return dt.date(y, m, min(d.day, last_day_of_month(y, m).day))


def months_before(d, n):
    return add_months(d, -n)


def yosemite_release(arrival):
    """The 15th-of-month release that includes this arrival date."""
    back = 4 if arrival.day >= 15 else 5
    return add_months(dt.date(arrival.year, arrival.month, 15), -back)


def fmt(d):
    return d.strftime("%a %b ") + str(d.day)


def window(id, name, opens, closes, details, link="", plural=False):
    """Heads-up the day before a window opens, and again the day before it closes."""
    s = "" if plural else "s"
    link = f"\n{link}" if link else ""
    return [
        (opens - DAY, f"{id}-open",
         f"🎟️ {name} open{s} tomorrow ({fmt(opens)}).\n{details}\n"
         f"Window closes {fmt(closes)}.{link}"),
        (closes - DAY, f"{id}-close",
         f"⏰ Last call: {name} close{s} tomorrow ({fmt(closes)}).\n{details}{link}"),
    ]


def heads_up(id, when, text):
    """A single post the day before `when`."""
    return [(when - DAY, id, text)]


def reminder(id, when, text):
    """A single post on `when`."""
    return [(when, id, text)]


def countdown(id, last_day, what, link, weekends=(1,), approx=False):
    """A Monday post when one weekend remains before last_day."""
    posts = []
    for n in weekends:
        # The Saturday that is the nth-to-last weekend on or before last_day.
        last_sat = last_day - dt.timedelta(days=(last_day.weekday() - 5) % 7)
        sat = last_sat - dt.timedelta(weeks=n - 1)
        monday = sat - dt.timedelta(days=5)
        label = "Last weekend" if n == 1 else f"{n} weekends left"
        when = f"usually around {last_day:%b} {last_day.day}" if approx else f"last day {fmt(last_day)}"
        posts.append((monday, f"{id}-{n}wk", f"⏳ {label} {what} ({when}).\n{link}"))
    return posts


def days_off(first, last):
    """SCU breaks that start between two dates, e.g. 'MLK weekend (Jan 16–18)'."""
    found = [f"{name} ({scu_calendar.date_range(a, b)})"
             for y in (first.year - 1, first.year)
             for _, name, a, b in scu_calendar.breaks_for_academic_year(y) if first <= a <= last]
    return f"SCU days off then: {', '.join(found)}." if found else ""


# When to aim for in each three-month Zion season. Jul-Sep is skipped on purpose:
# it's flash flood season and most students are away.
MYSTERY_TIPS = {
    1: "This is the off season: the water is very cold and snow can block the top-down Subway "
       "route. Late March is the best bet.",
    4: "June is peak season, after the snowmelt and before the summer storms, so put June "
       "weekends first.",
    10: "October is peak season, before the water gets really cold, so put October weekends first.",
}
PINE_CREEK_TIPS = {
    1: "The water is very cold this time of year, so aim for late March.",
    4: "Late May and June are peak season, so go for those weekends first.",
    10: "October is peak season, so go for those weekends first.",
}


def events_for_year(y):
    ev = []

    # ================================================= PERMITS & LOTTERIES

    # --- Zion canyons, by three-month season. Mystery Canyon + The Subway: lottery
    # the 1st-25th two months ahead, leftovers on the 15th of the next month.
    # Pine Creek: first come first served, from the 5th of the month before.
    # (May is skipped: it's the lottery for Jul-Sep, flash flood season.) ---
    for apply_month in (2, 8, 11):
        opens = dt.date(y, apply_month, 1)
        leftovers, pine = add_months(opens, 1).replace(day=15), add_months(opens, 1).replace(day=5)
        start = add_months(opens, 2)
        end = add_months(start, 3) - DAY
        trips = f"{start:%b}–{end:%b} {end.year}"
        off = days_off(start, end)
        off = f"\n{off}" if off else ""
        links = f"Mystery: {LINKS['mystery']}\nSubway: {LINKS['subway']}"
        ev += window(f"mystery-{opens:%Y-%m}", "Zion MYSTERY CANYON + SUBWAY lotteries",
                     opens, dt.date(y, apply_month, 25),
                     f"For trips {trips}. {MYSTERY_TIPS[start.month]}{off}\n"
                     f"Pick up to 4 dates and have everyone in your group apply. Results come "
                     f"out on the 27th, and leftovers are released {leftovers:%b} "
                     f"{leftovers.day} at 9am (CA time).\n{links}",
                     plural=True)
        ev += heads_up(f"pinecreek-{pine:%Y-%m}", pine,
                       f"🎟️ Zion PINE CREEK reservations for {trips} open tomorrow at 9am "
                       f"(CA time). {PINE_CREEK_TIPS[start.month]}{off}\n"
                       f"First come, first served, and they go fast, so set an alarm.\n"
                       f"{LINKS['zion_permits']}")

    # --- The Wave (apply any day in month M for trips in month M+4). Spring and
    # fall are peak, so: March for spring break, October for the 3-day weekend. ---
    for apply_month, trip_month in [(11, "MARCH"), (6, "OCTOBER")]:
        opens = dt.date(y, apply_month, 1)
        trip = add_months(opens, 4)
        off = days_off(trip, last_day_of_month(trip.year, trip.month))
        ev += window(f"wave-{opens:%Y-%m}", f"THE WAVE lottery for {trip_month}",
                     opens, last_day_of_month(y, apply_month),
                     f"It's peak season and a long shot, so have everyone apply. {off}\n"
                     "Backup plan: the daily lottery 2 days before (you have to be near Kanab).",
                     LINKS["wave"])

    # --- Havasupai (tribal permits; first come first served) ---
    ev += heads_up(f"havasupai-{y}", dt.date(y, 2, 1),
                   "💧 HAVASUPAI permits go on sale tomorrow at 7am (CA time). They sell out "
                   "fast, so be logged in and ready.\n" + LINKS["havasupai"])

    # --- Mt. Whitney lottery ---
    ev += window(f"whitney-{y}", "MT. WHITNEY lottery",
                 dt.date(y, 2, 1), dt.date(y, 3, 1),
                 "July and August are peak season. September weekends have good weather and "
                 "better odds.\nResults Mar 15; claim by Apr 21. Leftovers open up Apr 22.",
                 LINKS["whitney"])

    # --- Yosemite: Half Dome lottery ---
    ev += window(f"halfdome-{y}", "HALF DOME lottery",
                 dt.date(y, 3, 1), dt.date(y, 3, 31),
                 "Weekends are the hardest to win, and dates early or late in the season are "
                 f"less popular. {days_off(dt.date(y, 5, 20), dt.date(y, 10, 14))}\n"
                 "Results mid-April. Backup plan: the daily lottery 2 days before your hike.",
                 LINKS["half_dome"])

    # ================================================= CAMPSITES (big SCU breaks only)

    big = [b for b in scu_calendar.breaks_for_academic_year(y)
           if b[0].startswith(("thanksgiving", "winter", "spring", "memorial"))]

    # Joshua Tree, Pinnacles (Recreation.gov, 7am) and Bay Area state parks
    # (ReserveCalifornia, 8am) open on a rolling 6-month window, one night at a
    # time. Post the day before the Friday night of each break opens.
    for key, name, first, last in big:
        arrival = first - DAY  # people head out the night before the first day off
        opens = months_before(arrival, 6)
        hot = key.startswith("memorial")  # Joshua Tree is too hot by late May
        parks = ("Pinnacles opens" if hot else "Joshua Tree and Pinnacles open")
        links = [LINKS["pinn_camp"], LINKS["reserve_ca"]] if hot else \
                [LINKS["jotr_camp"], LINKS["pinn_camp"], LINKS["reserve_ca"]]
        ev += heads_up(f"camp-{key}", opens,
                       f"🏕️ Campsites for {name} ({scu_calendar.date_range(first, last)}) start "
                       f"opening tomorrow. {parks} at 7am on Recreation.gov; Bay Area state "
                       f"parks open at 8am on ReserveCalifornia. Sites open 6 months ahead, "
                       f"one night at a time, so {fmt(arrival)} night opens first.\n"
                       + "\n".join(links))

    # Yosemite Valley: on the 15th of each month at 7am, arrival dates from the
    # 15th four months out through the 14th five months out open.
    # A long break (like winter break) can span two monthly releases.
    by_release = {}
    for key, name, first, last in big:
        label = f"{name} ({scu_calendar.date_range(first, last)})"
        night = first
        while night < last:  # every night of the break (last day is the drive home)
            names = by_release.setdefault(yosemite_release(night), [])
            if label not in names:
                names.append(label)
            night += DAY
    for release, names in by_release.items():
        win_start = add_months(release, 4)
        win_end = add_months(release, 5) - DAY
        winter = win_start.month in (11, 12, 1, 2)
        ev += heads_up(f"yose-camp-{release:%Y-%m}", release,
                       f"🏕️ Yosemite Valley campsites for {' and '.join(names)} open tomorrow "
                       f"at 7am (arrival dates {scu_calendar.date_range(win_start, win_end)}). "
                       f"They sell out in minutes, so be logged in early."
                       + (" In winter, Upper Pines is the only Valley campground open."
                          if winter else "")
                       + "\n" + LINKS["yose_camp"])

    # ================================================= SEASONS CLOSING

    ev += countdown(f"halfdome-cables-down-{y}", nth_weekday(y, 10, 0, 2) + DAY,
                    "before the Half Dome cables come down", LINKS["half_dome"])
    ev += countdown(f"pinn-raptor-{y}", dt.date(y, 1, 14),
                    "to climb at Pinnacles before falcon-nesting route closures begin",
                    LINKS["pinn_raptor"], approx=True)
    ev += countdown(f"jotr-heat-{y}", dt.date(y, 5, 1),
                    "of prime Joshua Tree season before it gets too hot to climb",
                    LINKS["jotr_camp"], approx=True)

    return ev


def posts_for(day):
    """All (id, message) pairs scheduled to post on `day`."""
    out = []
    for y in (day.year - 1, day.year, day.year + 1):
        out += [(id, msg) for when, id, msg in events_for_year(y) if when == day]
    return out
