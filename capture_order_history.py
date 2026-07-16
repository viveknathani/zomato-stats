"""Append orders observed in Zomato order-history responses to a text file.

Usage:
    mitmweb -s capture_order_history.py

Every order from /gw/order/history/online_order is appended to orders.txt as one
JSON object per line and is also printed in the terminal. Duplicates are retained
in this raw capture and can be removed during a later SQLite import.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mitmproxy import ctx, http


ENDPOINT_PATH = "/gw/order/history/online_order"
OUTPUT_PATH = Path("orders.txt")


def plain_text(value: str) -> str:
    """Strip Zomato's nested SDUI markdown tags from visible text."""
    previous = None
    while value != previous:
        previous = value
        value = re.sub(r"<[^|<>]+\|([^<>]*)>", r"\1", value)
        value = re.sub(r"\{[^|{}]+\|([^{}]*)\}", r"\1", value)
    return value.strip()


def order_id_from(card: dict) -> str:
    url = card.get("click_action", {}).get("deeplink", {}).get("url", "")
    query_id = parse_qs(urlparse(url).query).get("order_id")
    if query_id:
        return query_id[0]
    match = re.search(r"/(\d+)(?:\?|$)", url)
    return match.group(1) if match else "unknown"


class OrderHistoryCapture:
    def response(self, flow: http.HTTPFlow) -> None:
        if flow.request.host != "api.zomato.com":
            return
        if flow.request.path.split("?", 1)[0] != ENDPOINT_PATH:
            return
        if flow.response is None:
            return

        try:
            payload = json.loads(flow.response.get_text(strict=False))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            ctx.log.warn(f"Order-history response was not valid JSON: {error}")
            return

        for result in payload.get("results", []):
            card = result.get("order_history_snippet_type_2")
            if not card:
                continue

            restaurant_name = plain_text(
                card.get("top_container", {}).get("title", {}).get("text", "")
            )
            food_items = [
                plain_text(item.get("title", {}).get("text", ""))
                for item in card.get("items", [])
            ]
            price = plain_text(
                card.get("bottom_container", {}).get("subtitle1", {}).get("text", "")
            )
            date = plain_text(
                card.get("bottom_container", {}).get("title", {}).get("text", "")
            )
            date = re.sub(r"^Order placed on\s+", "", date, flags=re.IGNORECASE)
            order = {
                "order_id": order_id_from(card),
                "restaurant_name": restaurant_name,
                "food_items": food_items,
                "price": price,
                "date": date,
            }
            with OUTPUT_PATH.open("a", encoding="utf-8") as output:
                output.write(json.dumps(order, ensure_ascii=False) + "\n")

            ctx.log.info(
                f"order_id = {order['order_id']}, "
                f"restaurant_name = {restaurant_name}, "
                f"food_items = {json.dumps(food_items, ensure_ascii=False)}, "
                f"price = {price}, "
                f"date = {date}"
            )


addons = [OrderHistoryCapture()]
