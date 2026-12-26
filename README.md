# flight_tracker

Price trackers that run on a schedule via GitHub Actions and email the
cheapest price found. Currently three:

1. **Flight tracker** — LAX → ICN (Seoul) round-trip, April 2027. Currently
   **disabled** (workflow manually turned off after the trip was booked).
2. **Shoe tracker** — Mizuno Wave Rebellion Flash 3, men's size 10.5,
   across Running Warehouse, Amazon, and Mizuno's own store.
3. **Garmin tracker** — Garmin Forerunner 265, 46mm, Black.

## Flight tracker

- `scripts/track_flight.py` builds every (departure date, return date) pair
  in April 2027 where the trip is 14-16 days long and the return lands on a
  Saturday or Sunday (27 combinations for April 2027) — no fixed departure
  weekday, so it covers the whole "leave whenever, ~2 weeks, back on a
  weekend" space and finds whichever combination is actually cheapest.
- Each run only checks a rotating slice of 4 of those combinations (to stay
  within API budget — see below), appends results (including the
  airline(s) operating the cheapest itinerary for each date pair) to
  `data/price_history.json`, and emails a summary: cheapest fare this
  check, cheapest fare found today, and the cheapest fare ever recorded —
  each with its airline — flagging a new all-time low when one is found.
  Because the "ever recorded" figure is tracked across every combination
  as the rotation cycles through, it converges on the true cheapest option
  over time (roughly once every ~7 runs, or ~3.5 days at the default
  schedule).
- `.github/workflows/flight_price_tracker.yml` runs this on a schedule
  (twice a day, 12 hours apart) via GitHub Actions, and commits the updated
  history file back to the repo. **The workflow is currently disabled** —
  re-enable it under the Actions tab if you want to track another trip.
- That's 4 dates × 2 runs/day = 8 searches/day (~240/month), comfortably
  within SerpApi's free tier (250 searches/month).
- Prices are Google Flights' listed fare price as-is — baggage inclusion
  varies by airline/fare class and isn't filtered on, so check what's
  included at checkout before booking.

Optional environment overrides (edit the workflow or script defaults):

- `ORIGIN` (default `LAX`)
- `DESTINATION` (default `ICN`)
- `MIN_TRIP_DAYS` / `MAX_TRIP_DAYS` (default `14` / `16`)

Run manually: `python scripts/track_flight.py`

## Shoe tracker

- `scripts/track_shoe.py` searches SerpApi's Google Shopping engine for
  `SHOE_QUERY` (default `"Mizuno Wave Rebellion Flash 3 Men's Size 10.5"`),
  keeps only listings whose `source` matches a known, trustworthy
  retailer (see `ALLOWED_RETAILERS`: Mizuno, Amazon, Running Warehouse,
  Fleet Feet, Zappos, Holabird Sports, The Shoe Collective, Road Runner
  Sports, Dick's Sporting Goods, REI, Backcountry), and picks the
  cheapest. An earlier version had no retailer filter, which surfaced an
  unverified third-party listing at an implausibly low price — the
  allow-list trades a bit of coverage for only buying from stores you'd
  actually trust. Results append to `data/shoe_price_history.json`, and
  the email reports the cheapest price this check plus the cheapest ever
  recorded (each with the retailer name), flagging new lows.
- `.github/workflows/shoe_price_tracker.yml` runs this twice a day (12
  hours apart) via GitHub Actions and commits the updated history file.
  One SerpApi search per run covers every retailer at once, so this uses
  only ~60 searches/month.
- Google Shopping doesn't reliably expose exact shoe size per listing, so
  "size 10.5" in the query is a hint to the search, not a guaranteed
  filter — always confirm size and availability on the retailer's page
  before buying.

Optional environment override: `SHOE_QUERY` (the search text sent to
Google Shopping).

Run manually: `python scripts/track_shoe.py`

## Garmin tracker

- `scripts/track_garmin.py` follows the same pattern as the shoe tracker:
  searches SerpApi's Google Shopping engine for `GARMIN_QUERY` (default
  `"Garmin Forerunner 265 46mm Black"`), keeps only listings whose
  `source` matches a known retailer (see `ALLOWED_RETAILERS`: Garmin,
  Amazon, Best Buy, Walmart, Target, REI, Dick's Sporting Goods, Costco),
  and picks the cheapest. Results append to `data/garmin_price_history.json`,
  and the email reports the cheapest price this check plus the cheapest
  ever recorded, flagging new lows.
- `.github/workflows/garmin_price_tracker.yml` runs this twice a day (12
  hours apart) via GitHub Actions and commits the updated history file.
  One SerpApi search per run, so this uses only ~60 searches/month.

Optional environment override: `GARMIN_QUERY` (the search text sent to
Google Shopping).

Run manually: `python scripts/track_garmin.py`

## Setup (shared by all trackers)

Add these repository secrets under **Settings → Secrets and variables →
Actions**:

| Secret | Description |
| --- | --- |
| `SERPAPI_KEY` | API key from [serpapi.com](https://serpapi.com) (free tier: 250 searches/month) |
| `EMAIL_ADDRESS` | Gmail address to send the report from |
| `EMAIL_APP_PASSWORD` | A [Gmail App Password](https://myaccount.google.com/apppasswords) for that address (not your normal password) |
| `EMAIL_TO` | (optional) Address to send reports to — defaults to `EMAIL_ADDRESS` |

```bash
pip install -r requirements.txt
export SERPAPI_KEY=...
export EMAIL_ADDRESS=...
export EMAIL_APP_PASSWORD=...
python scripts/track_flight.py   # or scripts/track_shoe.py / scripts/track_garmin.py
```

You can also trigger either workflow on demand from the **Actions** tab via
"Run workflow" (workflow_dispatch).
