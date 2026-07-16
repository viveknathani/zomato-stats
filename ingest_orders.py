"""Ingest year-enriched Zomato order JSON Lines into SQLite."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path


PRICE_PATTERN = re.compile(r"^₹\s*([0-9]+(?:\.[0-9]+)?)$")


def parse_price(value: str, line_number: int) -> float:
    match = PRICE_PATTERN.fullmatch(value.strip())
    if not match:
        raise ValueError(f"Invalid price on line {line_number}: {value!r}")
    return float(match.group(1))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, nargs="?", default=Path("orders_with_year.txt"))
    parser.add_argument("database", type=Path, nargs="?", default=Path("zomato_orders.sqlite3"))
    args = parser.parse_args()

    inserted = 0
    duplicates = 0
    unknowns = 0

    with sqlite3.connect(args.database) as database:
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                restaurant_name TEXT NOT NULL,
                food_items TEXT NOT NULL,
                price REAL NOT NULL,
                date TEXT NOT NULL
            )
            """
        )

        with args.source.open(encoding="utf-8") as source:
            for line_number, line in enumerate(source, start=1):
                order = json.loads(line)
                if order["order_id"] == "unknown":
                    unknowns += 1
                    continue

                cursor = database.execute(
                    """
                    INSERT INTO orders (
                        order_id,
                        restaurant_name,
                        food_items,
                        price,
                        date
                    )
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(order_id) DO NOTHING
                    """,
                    (
                        order["order_id"],
                        order["restaurant_name"],
                        json.dumps(order["food_items"], ensure_ascii=False),
                        parse_price(order["price"], line_number),
                        order["date"],
                    ),
                )
                if cursor.rowcount == 1:
                    inserted += 1
                else:
                    duplicates += 1

    print(f"Database: {args.database}")
    print(f"Inserted: {inserted}")
    print(f"Duplicates skipped: {duplicates}")
    print(f"Unknown order IDs skipped: {unknowns}")


if __name__ == "__main__":
    main()

