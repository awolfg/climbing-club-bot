"""Santa Clara University undergrad breaks and 3-day weekends.

SCU's quarter calendar follows fixed rules, so the bot computes breaks for
any year. These rules match the official 2026–27 through 2029–30 undergraduate
calendars (https://www.scu.edu/registrar/ugrd-academic-calendar/); the bot
also watches that page and tells the admin when SCU posts a new calendar.

Each break is (key, name, first_day_off, last_day_off).
"""
import datetime as dt

DAY = dt.timedelta(days=1)


def nth_weekday(year, month, weekday, n):
    """nth (1-based) weekday of a month. weekday: Monday=0 ... Sunday=6."""
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def last_weekday(year, month, weekday):
    last = dt.date(year + (month == 12), month % 12 + 1, 1) - DAY
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def easter(year):
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(year, month, day)


def breaks_for_academic_year(y):
    """Breaks and 3-day weekends for the academic year starting in fall of year y."""
    out = []

    # Fall quarter (classes start the 3rd Monday of Sep; finals end 11 weeks later)
    ipd = nth_weekday(y, 10, 0, 2)  # Indigenous Peoples' Day (2nd Monday of Oct)
    out.append(("ipd", "Indigenous Peoples' Day weekend", ipd - 2 * DAY, ipd))
    thanksgiving = nth_weekday(y, 11, 3, 4)  # whole week off
    out.append(("thanksgiving", "Thanksgiving break",
                thanksgiving - 5 * DAY, thanksgiving + 3 * DAY))
    finals_end = nth_weekday(y, 9, 0, 3) + 81 * DAY
    winter_classes = nth_weekday(y + 1, 1, 0, 1)  # classes resume first Monday of Jan
    if winter_classes.day == 1:  # New Year's Day is a holiday
        winter_classes += 7 * DAY
    out.append(("winter", "winter break", finals_end + DAY, winter_classes - DAY))

    # Winter quarter
    mlk = nth_weekday(y + 1, 1, 0, 3)
    out.append(("mlk", "MLK weekend", mlk - 2 * DAY, mlk))
    presidents = nth_weekday(y + 1, 2, 0, 3)
    out.append(("presidents", "Presidents' Day weekend", presidents - 2 * DAY, presidents))
    spring_start = winter_classes + 75 * DAY  # Saturday after the 11-week winter quarter
    spring_end = spring_start + 8 * DAY  # through Sunday...
    easter_monday = easter(y + 1) + DAY
    if easter_monday == spring_end + DAY:  # ...or Easter Monday, an academic holiday
        spring_end = easter_monday
    out.append(("spring", "spring break", spring_start, spring_end))

    # Spring quarter
    good_friday = easter(y + 1) - 2 * DAY
    if not spring_start <= good_friday <= spring_end:
        out.append(("easter", "Easter weekend", good_friday, good_friday + 2 * DAY))
    memorial = last_weekday(y + 1, 5, 0)
    out.append(("memorial", "Memorial Day weekend", memorial - 2 * DAY, memorial))

    return [(f"{key}-{first.year}", name, first, last) for key, name, first, last in out]


def date_range(first, last):
    if first.month == last.month:
        return f"{first:%b} {first.day}–{last.day}"
    return f"{first:%b} {first.day} – {last:%b} {last.day}"


# Official dates, used by test_scu_calendar() to keep the rules honest:
# (Indigenous Peoples' Day, Thanksgiving week off, fall finals end, winter classes
#  start, MLK, Presidents' Day, winter finals end, spring recess, spring classes
#  start, Good Friday, Memorial Day)
D = dt.date
OFFICIAL = {
    2026: (D(2026, 10, 12), D(2026, 11, 23), D(2026, 12, 11), D(2027, 1, 4), D(2027, 1, 18), D(2027, 2, 15),
           D(2027, 3, 19), D(2027, 3, 22), D(2027, 3, 30), D(2027, 3, 26), D(2027, 5, 31)),
    2027: (D(2027, 10, 11), D(2027, 11, 22), D(2027, 12, 10), D(2028, 1, 3), D(2028, 1, 17), D(2028, 2, 21),
           D(2028, 3, 17), D(2028, 3, 20), D(2028, 3, 27), D(2028, 4, 14), D(2028, 5, 29)),
    2028: (D(2028, 10, 9), D(2028, 11, 20), D(2028, 12, 8), D(2029, 1, 8), D(2029, 1, 15), D(2029, 2, 19),
           D(2029, 3, 23), D(2029, 3, 26), D(2029, 4, 3), D(2029, 3, 30), D(2029, 5, 28)),
    2029: (D(2029, 10, 8), D(2029, 11, 19), D(2029, 12, 7), D(2030, 1, 7), D(2030, 1, 21), D(2030, 2, 18),
           D(2030, 3, 22), D(2030, 3, 25), D(2030, 4, 1), D(2030, 4, 19), D(2030, 5, 27)),
}


def test_scu_calendar():
    for y, (ipd, tg, fall_end, winter, mlk, pres, wf_end, recess, spring, good_fri, mem) in OFFICIAL.items():
        b = {key.rsplit("-", 1)[0]: (first, last) for key, _, first, last in breaks_for_academic_year(y)}
        assert b["ipd"][1] == ipd, y
        assert b["thanksgiving"] == (tg - 2 * DAY, tg + 6 * DAY), y
        assert b["winter"] == (fall_end + DAY, winter - DAY), y
        assert b["mlk"][1] == mlk and b["presidents"][1] == pres, y
        assert b["spring"] == (wf_end + DAY, spring - DAY) and b["spring"][0] + 2 * DAY == recess, y
        assert b["easter"][0] == good_fri if "easter" in b else b["spring"][0] <= good_fri <= b["spring"][1], y
        assert b["memorial"][1] == mem, y
    print("SCU calendar rules match the official 2026–27 through 2029–30 calendars.")


if __name__ == "__main__":
    test_scu_calendar()
    for y in OFFICIAL:
        for key, name, first, last in breaks_for_academic_year(y):
            print(f"{key:18} {name:32} {first:%a %b %d %Y} → {last:%a %b %d %Y}")
