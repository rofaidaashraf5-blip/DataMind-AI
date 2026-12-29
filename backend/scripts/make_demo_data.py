"""Generates the synthetic demo dataset. Run: python -m backend.scripts.make_demo_data"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "demo" / "sales_performance_demo.csv"

PRODUCTS = {
    "Aurora Desk Lamp": ("Home", 42.0),
    "Nimbus Notebook": ("Stationery", 12.5),
    "Pulse Wireless Earbuds": ("Electronics", 89.0),
    "Terra Ceramic Mug": ("Kitchen", 16.0),
    "Vertex Laptop Stand": ("Office", 54.0),
    "Lumen Monitor Light": ("Office", 63.0),
    "Harbor Canvas Backpack": ("Travel", 74.0),
    "Cedar Desk Organizer": ("Office", 29.5),
    "Orbit Phone Holder": ("Electronics", 21.0),
    "Willow Throw Blanket": ("Home", 48.0),
}
REGIONS = ["Cairo", "Giza", "Alexandria", "Delta", "Upper Egypt", "Red Sea"]
CHANNELS = ["Online Store", "Marketplace", "Retail Partner", "B2B"]
SEGMENTS = ["Student", "Professional", "Small Business", "Enterprise"]


def main() -> None:
    rng = random.Random(20261229)
    rows = []
    start = date(2025, 1, 1)
    days = 365
    for d in range(days):
        day = start + timedelta(days=d)
        month = day.month
        seasonal = 1.0 + 0.35 * (1 if month in (11, 12) else 0) + 0.18 * (1 if month in (6, 7) else 0)
        trend = 1.0 + d / days * 0.22
        orders_today = int(rng.gauss(6 * seasonal * trend, 1.4)) + 2
        for _ in range(max(orders_today, 1)):
            product = rng.choice(list(PRODUCTS))
            category, price = PRODUCTS[product]
            channel = rng.choices(CHANNELS, weights=[46, 24, 18, 12])[0]
            region = rng.choices(REGIONS, weights=[34, 18, 16, 14, 12, 6])[0]
            segment = rng.choices(SEGMENTS, weights=[28, 34, 26, 12])[0]
            units = rng.choices([1, 2, 3, 4, 6], weights=[54, 24, 12, 6, 4])[0]
            discount = rng.choices([0, 5, 10, 15, 20], weights=[52, 18, 16, 9, 5])[0]
            if month == 11 and rng.random() < 0.35:
                discount = max(discount, 20)
            revenue = round(units * price * (1 - discount / 100), 2)
            # deliberate, documented anomalies (~0.6% of rows)
            if rng.random() < 0.006:
                units = rng.choice([45, 60, 80])
                revenue = round(units * price * (1 - discount / 100), 2)
            satisfaction = round(min(5.0, max(1.0, rng.gauss(4.1 - discount / 100 * 0.6, 0.55))), 2)
            rows.append(
                {
                    "order_id": f"ORD-{len(rows) + 100001}",
                    "order_date": day.isoformat(),
                    "product": product,
                    "category": category,
                    "region": region,
                    "channel": channel,
                    "customer_segment": segment,
                    "units": units,
                    "unit_price": price,
                    "discount_pct": discount,
                    "revenue": revenue,
                    "satisfaction": satisfaction,
                }
            )
    # a few realistic data-quality problems
    for i in rng.sample(range(len(rows)), 24):
        rows[i]["satisfaction"] = ""
    for i in rng.sample(range(len(rows)), 9):
        rows[i]["region"] = ""
    rows.extend(rows[:18])  # duplicated records
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
