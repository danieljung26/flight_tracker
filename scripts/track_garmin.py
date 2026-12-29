#!/usr/bin/env python3
"""Check Garmin Forerunner 265 (46mm, black) prices via SerpApi's Google
Shopping engine, record them, and email the cheapest price found among
known, trustworthy retailers.

Required environment variables:
    SERPAPI_KEY        API key from https://serpapi.com
    EMAIL_ADDRESS       Gmail address to send from
    EMAIL_APP_PASSWORD  Gmail app password (not your normal password)
    EMAIL_TO            Address to send the report to (defaults to EMAIL_ADDRESS)

Optional:
    GARMIN_QUERY        Search query, default
                         "Garmin Forerunner 265 46mm Black"

Only listings from ALLOWED_RETAILERS are considered -- Google Shopping
surfaces unverified third-party sellers at implausibly low prices, so an
open "cheapest wins" search isn't safe to buy from.
"""
import json
import os
import re
import smtplib
import sys
from datetime import datetime, timezone
from email.mime.text import MIMEText
from pathlib import Path

import requests

SERPAPI_URL = "https://serpapi.com/search"
HISTORY_PATH = Path(__file__).resolve().parent.parent / "data" / "garmin_price_history.json"

GARMIN_QUERY = os.environ.get("GARMIN_QUERY", "Garmin Forerunner 265 46mm Black")

# Only listings from these known, trustworthy retailers are considered.
# Matched against the Google Shopping result's "source" field,
# case-insensitive substring match.
ALLOWED_RETAILERS = [
    "garmin",
    "amazon",
    "best buy",
    "walmart",
    "target",
    "rei",
    "dick's sporting goods",
    "dicks sporting goods",
    "costco",
]


def matches_allowed_retailer(source):
    source_lower = (source or "").lower()
    return any(name in source_lower for name in ALLOWED_RETAILERS)


def parse_price(extracted_price, price_str):
    if isinstance(extracted_price, (int, float)):
        return float(extracted_price)
    if price_str:
        match = re.search(r"[\d,]+\.?\d*", price_str)
        if match:
            return float(match.group().replace(",", ""))
    return None


def fetch_cheapest(api_key):
    """Returns {"price": ..., "source": ..., "title": ..., "link": ...} for
    the cheapest matching listing, or None if none was found."""
    params = {
        "engine": "google_shopping",
        "q": GARMIN_QUERY,
        "hl": "en",
        "gl": "us",
        "api_key": api_key,
    }
    resp = requests.get(SERPAPI_URL, params=params, timeout=60)
    resp.raise_for_status()
    payload = resp.json()

    candidates = []
    for item in payload.get("shopping_results", []):
        if not matches_allowed_retailer(item.get("source")):
            continue
        price = parse_price(item.get("extracted_price"), item.get("price"))
        if price is None:
            continue
        candidates.append(
            {
                "price": price,
                "source": item.get("source"),
                "title": item.get("title"),
                "link": item.get("link") or item.get("product_link"),
            }
        )

    if not candidates:
        return None
    return min(candidates, key=lambda c: c["price"])


def load_history():
    if HISTORY_PATH.exists():
        return json.loads(HISTORY_PATH.read_text())
    return {"runs": []}


def save_history(history):
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history, indent=2))


def send_email(subject, body):
    email_address = os.environ["EMAIL_ADDRESS"]
    email_password = os.environ["EMAIL_APP_PASSWORD"]
    email_to = os.environ.get("EMAIL_TO") or email_address

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = email_address
    msg["To"] = email_to

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(email_address, email_password)
        server.send_message(msg)


def main():
    api_key = os.environ.get("SERPAPI_KEY")
    if not api_key:
        print("SERPAPI_KEY is not set", file=sys.stderr)
        sys.exit(1)

    try:
        cheapest_this_run = fetch_cheapest(api_key)
    except requests.RequestException as exc:
        print(f"Error fetching prices: {exc}", file=sys.stderr)
        cheapest_this_run = None

    history = load_history()

    prior_cheapest = [run["cheapest"] for run in history["runs"] if run.get("cheapest")]
    prior_record = min(prior_cheapest, key=lambda c: c["price"]) if prior_cheapest else None

    run_timestamp = datetime.now(timezone.utc).isoformat()
    history["runs"].append(
        {
            "timestamp": run_timestamp,
            "query": GARMIN_QUERY,
            "cheapest": cheapest_this_run,
        }
    )
    save_history(history)

    is_new_record = bool(
        cheapest_this_run
        and (prior_record is None or cheapest_this_run["price"] < prior_record["price"])
    )
    all_time_cheapest = (
        cheapest_this_run
        if is_new_record
        else (prior_record if prior_record is not None else cheapest_this_run)
    )

    lines = [
        f"Tracking: {GARMIN_QUERY}",
        f"Retailers checked: {', '.join(ALLOWED_RETAILERS)}",
        "",
    ]
    if cheapest_this_run:
        lines.append(
            f"Cheapest price found THIS check: ${cheapest_this_run['price']:.2f}"
            f" at {cheapest_this_run['source']}"
        )
        lines.append(f"  {cheapest_this_run['title']}")
        if cheapest_this_run.get("link"):
            lines.append(f"  {cheapest_this_run['link']}")
    else:
        lines.append("No matching listing found this check.")
    if all_time_cheapest:
        lines.append("")
        lines.append(
            f"Cheapest price ever recorded: ${all_time_cheapest['price']:.2f}"
            f" at {all_time_cheapest['source']}"
        )

    if is_new_record:
        lines.insert(0, "*** NEW ALL-TIME LOW PRICE ***")
        lines.insert(1, "")

    body = "\n".join(lines)
    subject_prefix = "[NEW LOW] " if is_new_record else ""
    if cheapest_this_run:
        subject = (
            f"{subject_prefix}Garmin Forerunner 265 (46mm, Black): "
            f"${cheapest_this_run['price']:.2f} at {cheapest_this_run['source']}"
        )
    else:
        subject = "Garmin Forerunner 265 (46mm, Black): no listing found this check"

    if os.environ.get("EMAIL_ADDRESS") and os.environ.get("EMAIL_APP_PASSWORD"):
        send_email(subject, body)
        print("Email sent.")
    else:
        print("EMAIL_ADDRESS/EMAIL_APP_PASSWORD not set; skipping email.")

    print(body)


if __name__ == "__main__":
    main()
