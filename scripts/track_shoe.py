#!/usr/bin/env python3
"""Check Mizuno Wave Rebellion Flash 3 (men's size 10.5) prices via
SerpApi's Google Shopping engine, record them, and email the cheapest
price found across whichever retailer lists it.

Required environment variables:
    SERPAPI_KEY        API key from https://serpapi.com
    EMAIL_ADDRESS       Gmail address to send from
    EMAIL_APP_PASSWORD  Gmail app password (not your normal password)
    EMAIL_TO            Address to send the report to (defaults to EMAIL_ADDRESS)

Optional:
    SHOE_QUERY          Search query, default
                         "Mizuno Wave Rebellion Flash 3 Men's Size 10.5"

No retailer allow-list -- the cheapest listing Google Shopping returns
wins, whichever store it's from, so always check the retailer and listing
look legitimate before buying. Google Shopping also doesn't reliably
expose exact size per listing, so the size in the query is a hint to the
search, not a guaranteed filter -- always confirm size/availability on the
retailer's page before buying.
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
HISTORY_PATH = Path(__file__).resolve().parent.parent / "data" / "shoe_price_history.json"

SHOE_QUERY = os.environ.get("SHOE_QUERY", "Mizuno Wave Rebellion Flash 3 Men's Size 10.5")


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
    the cheapest listing, or None if none was found."""
    params = {
        "engine": "google_shopping",
        "q": SHOE_QUERY,
        "hl": "en",
        "gl": "us",
        "api_key": api_key,
    }
    resp = requests.get(SERPAPI_URL, params=params, timeout=60)
    resp.raise_for_status()
    payload = resp.json()

    candidates = []
    for item in payload.get("shopping_results", []):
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
    run_timestamp = datetime.now(timezone.utc).isoformat()
    history["runs"].append(
        {
            "timestamp": run_timestamp,
            "query": SHOE_QUERY,
            "cheapest": cheapest_this_run,
        }
    )
    save_history(history)

    past_cheapest = [run["cheapest"] for run in history["runs"] if run.get("cheapest")]
    all_time_cheapest = min(past_cheapest, key=lambda c: c["price"]) if past_cheapest else None

    is_new_record = bool(
        cheapest_this_run
        and all_time_cheapest
        and all_time_cheapest["price"] == cheapest_this_run["price"]
    )

    lines = [
        f"Tracking: {SHOE_QUERY}",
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
        lines.append("No listing found this check.")
    if all_time_cheapest:
        lines.append("")
        lines.append(
            f"Cheapest price ever recorded: ${all_time_cheapest['price']:.2f}"
            f" at {all_time_cheapest['source']}"
        )

    lines.append("")
    lines.append(
        "(This is the cheapest listing Google Shopping returned from any"
        " retailer -- verify the store is legitimate and size 10.5 is in"
        " stock before buying.)"
    )

    if is_new_record:
        lines.insert(0, "*** NEW ALL-TIME LOW PRICE ***")
        lines.insert(1, "")

    body = "\n".join(lines)
    subject_prefix = "[NEW LOW] " if is_new_record else ""
    if cheapest_this_run:
        subject = (
            f"{subject_prefix}Mizuno Rebellion Flash 3 (10.5): "
            f"${cheapest_this_run['price']:.2f} at {cheapest_this_run['source']}"
        )
    else:
        subject = "Mizuno Rebellion Flash 3 (10.5): no listing found this check"

    if os.environ.get("EMAIL_ADDRESS") and os.environ.get("EMAIL_APP_PASSWORD"):
        send_email(subject, body)
        print("Email sent.")
    else:
        print("EMAIL_ADDRESS/EMAIL_APP_PASSWORD not set; skipping email.")

    print(body)


if __name__ == "__main__":
    main()
