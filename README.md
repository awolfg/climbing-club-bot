# Climbing Club Bot

A GroupMe bot for Santa Clara University's rock climbing club (about 390 members). It tells the group chat when popular permits and campsites are about to open, and warns people when smoke or a wildfire could affect a weekend trip.

Permits and campsites for places like Yosemite, Zion and Mt. Whitney open on set dates, often months ahead, and some sell out in minutes. The bot keeps track of those dates for the club.

## What it posts

About 25 scheduled posts a year:

- **Permit lotteries:** a heads-up the day before one opens, and a last call the day before it closes.
- **Campsite openings:** timed to Santa Clara's school breaks.
- **Season endings:** for example, the last weekend before falcon-nesting closures at Pinnacles.
- **Smoke and wildfire:** checked every Thursday, posted only if a California climbing area on its list is affected.

A real example:

> 🏕️ Yosemite Valley campsites for Memorial Day weekend (May 29–31) open tomorrow at 7am (arrival dates May 15 – Jun 14). They sell out in minutes, so be logged in early.

## How it works

| File | What it does |
|---|---|
| `calendar_events.py` | Works out every reminder date and writes the message |
| `scu_calendar.py` | Works out Santa Clara's breaks and 3-day weekends for any year |
| `bot.py` | Decides what's due, checks smoke and wildfire data, and posts to GroupMe |
| `example-workflow.yml` | The GitHub Actions schedule that runs it |

Wildfire closures come from the National Park Service, and smoke forecasts come from Open-Meteo. If the dates on an official park page change, the bot tells its owner instead of the group, so a person can check first.

## What changed after launch

The bot posted 22 times in November 2026, which was too much for a group chat. Rain warnings, general closure news and road updates came out. Permit deadlines, campsite openings and weekend fire warnings stayed.

## Try it

This prints the next year of scheduled posts. It needs Python 3.9 or newer, and no accounts or keys.

```
python3 bot.py --preview 365
```

## About this project

Made by Aaron Golding, the club's president, who built it with Claude, an AI assistant. This is a public copy of the code. The live bot runs from a private repository.
