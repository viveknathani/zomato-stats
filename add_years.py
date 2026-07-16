"""Add inferred years to an order-history JSON Lines file.

The source is newest-first. A forward jump in month therefore marks entry into
the previous calendar year. Dates that already contain a year act as anchors.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


MONTHS = {
    month: index
    for index, month in enumerate(
        "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), start=1
    )
}
DATE_PATTERN = re.compile(
    r"^(?P<day>\d{2}) (?P<month>[A-Z][a-z]{2})"
    r"(?: (?P<year>\d{4}))?(?:,| at) (?P<time>.+)$"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--start-year", type=int, required=True)
    args = parser.parse_args()

    if args.source.resolve() == args.destination.resolve():
        raise SystemExit("Source and destination must be different files")
    if args.destination.exists():
        raise SystemExit(f"Refusing to overwrite {args.destination}")

    year = args.start_year
    previous_month: int | None = None

    with args.source.open(encoding="utf-8") as source, args.destination.open(
        "x", encoding="utf-8"
    ) as destination:
        for line_number, line in enumerate(source, start=1):
            order = json.loads(line)
            match = DATE_PATTERN.fullmatch(order["date"])
            if not match:
                raise ValueError(f"Unrecognized date on line {line_number}: {order['date']}")

            month_name = match.group("month")
            month = MONTHS[month_name]
            explicit_year = match.group("year")

            if explicit_year is not None:
                explicit_year_number = int(explicit_year)
                if explicit_year_number != year:
                    raise ValueError(
                        f"Year anchor mismatch on line {line_number}: "
                        f"inferred {year}, found {explicit_year_number}"
                    )
            elif previous_month is not None and month > previous_month:
                year -= 1

            order["date"] = (
                f'{match.group("day")} {month_name} {year}, {match.group("time")}'
            )
            destination.write(json.dumps(order, ensure_ascii=False) + "\n")
            previous_month = month


if __name__ == "__main__":
    main()

