# Zomato Stats

Extract your own Zomato order history from Zomato network traffic and load it
into SQLite for personal analysis.

Zomato does not expose a public order-history API. This project observes the
app's order-history responses through a local mitmproxy instance, converts the
server-driven UI payload into JSON Lines, adds missing years, and imports the
result into SQLite.

> This relies on an undocumented private endpoint and response format. Zomato
> may change either without notice. Use it only with an account and traffic you
> are authorized to access.

## Requirements

- A computer capable of running mitmproxy
- A device or client whose traffic can be routed through that proxy
- Python 3
- [mitmproxy](https://www.mitmproxy.org/)
- SQLite 3

Follow the [official mitmproxy installation instructions](https://docs.mitmproxy.org/stable/overview-installation/)
for your operating system.

## 1. Capture order history

Start mitmweb from the project directory:

```bash
mitmweb -s capture_order_history.py
```

By default, the proxy listens on port `8080` and the web interface opens on
`http://127.0.0.1:8081`.

Find the proxy computer's local network IP using the network settings or tools
available on its operating system.

Configure the device or client running Zomato to use the computer's IP and port
`8080` as its HTTP/HTTPS proxy. Both devices must be able to reach each other.

Then visit `http://mitm.it` through the proxied device and follow its platform-
specific instructions to install and trust the mitmproxy certificate.

Once HTTPS traffic is visible in mitmweb, open Zomato's order history and keep
scrolling until all orders have loaded.

The add-on observes responses from:

```text
https://api.zomato.com/gw/order/history/online_order
```

Every observed order is printed in the terminal and appended to `orders.txt` as
one JSON object per line:

```json
{"order_id":"8356915700","restaurant_name":"Third Wave Coffee","food_items":["1 x Iced Americano [Regular]"],"price":"₹227.17","date":"16 Jul, 3:04PM"}
```

The raw capture is append-only and may contain duplicates when pages are loaded
again. That is expected.

When finished, stop mitmweb, disable the proxy on the client device, and remove
or disable trust for the mitmproxy certificate.

## 2. Add missing years

Order-history dates usually omit the year. Since the response is newest-first,
`add_years.py` treats a forward jump in month—January to December, for example—as
the previous calendar year. Records that already contain a year are used as
validation anchors.

Pass the year containing the newest captured order:

```bash
python3 add_years.py \
  orders.txt \
  orders_with_year.txt \
  --start-year 2026
```

The source file is never modified, and the script refuses to overwrite an
existing destination. Dates in the output are normalized to:

```text
16 Jul 2026, 3:04PM
```

Review the inferred year boundaries before importing, especially if the order
history contains a gap spanning New Year's Day.

## 3. Import into SQLite

```bash
python3 ingest_orders.py
```

This reads `orders_with_year.txt` and creates `zomato_orders.sqlite3`. During
import:

- `order_id = "unknown"` records are skipped;
- the rupee symbol is removed and `price` is stored as `REAL`;
- `food_items` is stored as stringified JSON;
- `order_id` is the primary key; and
- duplicate IDs are ignored with `ON CONFLICT DO NOTHING`.

The importer is idempotent, so it is safe to run again.

### Schema

```sql
CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    restaurant_name TEXT NOT NULL,
    food_items TEXT NOT NULL,
    price REAL NOT NULL,
    date TEXT NOT NULL
);
```

## Example queries

Open the database:

```bash
sqlite3 zomato_orders.sqlite3
```

Lifetime orders and spend:

```sql
SELECT
    COUNT(*) AS orders,
    ROUND(SUM(price), 2) AS spend,
    ROUND(AVG(price), 2) AS average_order_value
FROM orders;
```

Spend by year:

```sql
SELECT
    CAST(substr(date, 8, 4) AS INTEGER) AS year,
    COUNT(*) AS orders,
    ROUND(SUM(price), 2) AS spend
FROM orders
GROUP BY year
ORDER BY year DESC;
```

Most frequently ordered restaurants:

```sql
SELECT
    restaurant_name,
    COUNT(*) AS orders,
    ROUND(SUM(price), 2) AS spend
FROM orders
GROUP BY restaurant_name
ORDER BY orders DESC, spend DESC
LIMIT 5;
```

## Privacy

The following files contain private order data and are excluded from Git:

- `orders.txt`
- `orders_with_year.txt`
- `zomato_orders.sqlite3` and its temporary SQLite sidecar files

Saved mitmproxy flows can contain active cookies and authorization headers. Do
not commit or share them.
