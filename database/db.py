import sqlite3, os
from datetime import datetime
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "prices.db")


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    c = get_conn(); cur = c.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        metal TEXT NOT NULL, price REAL NOT NULL, timestamp TEXT NOT NULL)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        metal TEXT NOT NULL, condition TEXT NOT NULL,
        target_price REAL NOT NULL, active INTEGER DEFAULT 1,
        created_at TEXT NOT NULL)""")
    c.commit(); c.close()


def save_prices(prices: dict):
    c = get_conn(); cur = c.cursor()
    now = datetime.now().isoformat()
    for metal, price in prices.items():
        cur.execute("INSERT INTO price_history (metal,price,timestamp) VALUES(?,?,?)",
                    (metal, price, now))
    c.commit(); c.close()


def get_price_history(metal: str, limit: int = 100) -> list:
    c = get_conn(); cur = c.cursor()
    cur.execute("""SELECT price, timestamp FROM price_history
                   WHERE metal=? ORDER BY timestamp DESC LIMIT ?""", (metal, limit))
    rows = cur.fetchall(); c.close()
    return list(reversed(rows))


def get_daily_ohlc(metal: str, days: int = 35) -> list:
    """
    Return daily OHLC rows computed from local `price_history`.

    Output: list of tuples (day_iso, open, high, low, close)
    day_iso: 'YYYY-MM-DD'
    """
    try:
        days = int(days)
    except Exception:
        days = 35
    if days < 2:
        days = 2

    since = (datetime.now() - __import__("datetime").timedelta(days=days)).isoformat()
    c = get_conn()
    cur = c.cursor()
    cur.execute(
        """
        WITH daily AS (
          SELECT
            substr(timestamp, 1, 10) AS day,
            MIN(id) AS min_id,
            MAX(id) AS max_id,
            MIN(price) AS low,
            MAX(price) AS high
          FROM price_history
          WHERE metal = ? AND timestamp >= ?
          GROUP BY substr(timestamp, 1, 10)
        )
        SELECT
          d.day,
          (SELECT price FROM price_history WHERE id = d.min_id) AS open,
          d.high,
          d.low,
          (SELECT price FROM price_history WHERE id = d.max_id) AS close
        FROM daily d
        ORDER BY d.day
        """,
        (metal, since),
    )
    rows = cur.fetchall()
    c.close()
    return rows


def get_all_alerts() -> list:
    c = get_conn(); cur = c.cursor()
    cur.execute("SELECT * FROM alerts WHERE active=1")
    rows = cur.fetchall(); c.close()
    return rows


def get_recent_prices(limit: int = 500, metal: Optional[str] = None) -> list:
    """
    Return recent price rows from local db.
    Output: list of tuples (timestamp_iso, metal, price)
    """
    try:
        limit = int(limit)
    except Exception:
        limit = 500
    limit = max(1, min(limit, 5000))

    c = get_conn()
    cur = c.cursor()
    if metal:
        cur.execute(
            """SELECT timestamp, metal, price
               FROM price_history
               WHERE metal=?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (metal, limit),
        )
    else:
        cur.execute(
            """SELECT timestamp, metal, price
               FROM price_history
               ORDER BY timestamp DESC
               LIMIT ?""",
            (limit,),
        )
    rows = cur.fetchall()
    c.close()
    return rows


def add_alert(metal: str, condition: str, target_price: float):
    c = get_conn(); cur = c.cursor()
    cur.execute("INSERT INTO alerts (metal,condition,target_price,created_at) VALUES(?,?,?,?)",
                (metal, condition, target_price, datetime.now().isoformat()))
    c.commit(); c.close()


def delete_alert(aid: int):
    c = get_conn(); cur = c.cursor()
    cur.execute("UPDATE alerts SET active=0 WHERE id=?", (aid,))
    c.commit(); c.close()