import sys, os, logging, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

logger = logging.getLogger(__name__)

SYMBOLS = {"Gold": "GC=F", "Silver": "SI=F", "Platinum": "PL=F", "Palladium": "PA=F"}
from database.db import get_daily_ohlc

PERIOD_TO_RANGE = {
    "5d":  "5d",
    "1mo": "1mo",
    "3mo": "3mo",
    "6mo": "6mo",
    "1y":  "1y",
}

_YAHOO_BLOCKED_UNTIL_UTC = None


def _naive(ts) -> datetime.datetime:
    try:
        import pandas as pd
        pts = pd.Timestamp(ts)
        if pts.tzinfo is not None:
            pts = pts.tz_convert("UTC").tz_localize(None)
        return pts.to_pydatetime()
    except Exception:
        pass
    if hasattr(ts, "replace"):
        return ts.replace(tzinfo=None)
    return datetime.datetime.now()


def _yahoo_blocked() -> bool:
    global _YAHOO_BLOCKED_UNTIL_UTC
    if _YAHOO_BLOCKED_UNTIL_UTC and datetime.datetime.utcnow() < _YAHOO_BLOCKED_UNTIL_UTC:
        return True
    return False


def _set_yahoo_block(minutes=10):
    global _YAHOO_BLOCKED_UNTIL_UTC
    _YAHOO_BLOCKED_UNTIL_UTC = datetime.datetime.utcnow() + datetime.timedelta(minutes=minutes)
    logger.warning(f"Yahoo API {minutes} dakika bloke.")


def _yahoo_api_call(sym: str, range_param: str = "2d") -> list:
    """Yahoo API'den closes listesi döner, hata varsa []."""
    import urllib.request, urllib.error, urllib.parse, json
    if _yahoo_blocked():
        return []
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + urllib.parse.quote(sym)
        + f"?range={range_param}&interval=1d"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; rv:109.0) Gecko/20100101 Firefox/115.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        result = data.get("chart", {}).get("result", [])
        if not result:
            return []
        closes = (result[0].get("indicators", {}).get("quote", [{}]) or [{}])[0].get("close") or []
        return [c for c in closes if c is not None]
    except urllib.error.HTTPError as e:
        if getattr(e, "code", None) == 429:
            _set_yahoo_block(10)
        else:
            logger.warning(f"Yahoo HTTPError {sym}: {e}")
        return []
    except Exception as e:
        logger.warning(f"Yahoo API {sym}: {e}")
        return []


def _yahoo_api_full(sym: str, range_param: str = "1mo") -> dict:
    """Yahoo API'den ham result[0] döner, hata varsa None."""
    import urllib.request, urllib.error, urllib.parse, json
    if _yahoo_blocked():
        return None
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + urllib.parse.quote(sym)
        + f"?range={range_param}&interval=1d"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; rv:109.0) Gecko/20100101 Firefox/115.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        result = data.get("chart", {}).get("result", [])
        return result[0] if result else None
    except urllib.error.HTTPError as e:
        if getattr(e, "code", None) == 429:
            _set_yahoo_block(10)
        else:
            logger.warning(f"Yahoo HTTPError {sym}: {e}")
        return None
    except Exception as e:
        logger.warning(f"Yahoo API {sym}: {e}")
        return None


def _yf_closes(sym: str, period: str = "2d") -> list:
    """yfinance ile closes, hata varsa []."""
    try:
        import yfinance as yf
        h = yf.Ticker(sym).history(period=period)
        if h is None or h.empty:
            return []
        closes = h["Close"].dropna().tolist()
        return [round(float(c), 2) for c in closes if c > 0]
    except Exception as e:
        logger.warning(f"yfinance {sym}: {e}")
        return []


def get_prices() -> dict:
    prices = {}
    for metal, sym in SYMBOLS.items():
        closes = _yahoo_api_call(sym, "2d")
        if closes:
            prices[metal] = round(float(closes[-1]), 2)
            continue
        closes = _yf_closes(sym, "2d")
        if closes:
            prices[metal] = round(float(closes[-1]), 2)
    return prices


def get_change(metal: str) -> dict:
    sym = SYMBOLS.get(metal, "")
    closes = _yahoo_api_call(sym, "5d")
    if not closes:
        closes = _yf_closes(sym, "5d")
    if len(closes) >= 2:
        cur  = round(float(closes[-1]), 2)
        prev = round(float(closes[-2]), 2)
        chg  = round(cur - prev, 2)
        pct  = round((chg / prev) * 100, 3) if prev else 0.0
        return {"current": cur, "previous": prev, "change": chg, "change_pct": pct}
    return {}


def _fetch_history_yahoo_api(metal: str, period: str) -> list:
    sym = SYMBOLS.get(metal)
    if not sym:
        return []
    range_param = PERIOD_TO_RANGE.get(period, "1mo")
    r = _yahoo_api_full(sym, range_param)
    if not r:
        return []
    try:
        timestamps = r.get("timestamp") or []
        quote  = (r.get("indicators", {}).get("quote", []) or [{}])[0]
        opens  = quote.get("open")  or []
        highs  = quote.get("high")  or []
        lows   = quote.get("low")   or []
        closes = quote.get("close") or []
        out = []
        for i in range(len(timestamps)):
            ts = timestamps[i]
            if ts is None:
                continue
            try:
                dt = datetime.datetime.utcfromtimestamp(ts)
            except Exception:
                continue
            o  = float(opens[i])  if i < len(opens)  and opens[i]  is not None else 0.0
            hi = float(highs[i])  if i < len(highs)  and highs[i]  is not None else o
            lo = float(lows[i])   if i < len(lows)   and lows[i]   is not None else o
            c  = float(closes[i]) if i < len(closes) and closes[i] is not None else o
            if c == 0 and o == 0:
                continue
            out.append({
                "timestamp": dt,
                "open":  round(o,  2),
                "high":  round(hi, 2),
                "low":   round(lo, 2),
                "close": round(c,  2),
            })
        if out:
            logger.info(f"History Yahoo {metal} {period}: {len(out)} rows")
        return out
    except Exception as e:
        logger.warning(f"Yahoo parse {metal}: {e}")
        return []


def _fetch_history_yfinance(metal: str, period: str) -> list:
    try:
        import yfinance as yf
        sym = SYMBOLS.get(metal)
        if not sym:
            return []
        h = yf.Ticker(sym).history(period=period)
        if h is None or h.empty:
            return []
        result = []
        for ts, row in h.iterrows():
            try:
                result.append({
                    "timestamp": _naive(ts),
                    "open":  round(float(row["Open"]),  2),
                    "high":  round(float(row["High"]),  2),
                    "low":   round(float(row["Low"]),   2),
                    "close": round(float(row["Close"]), 2),
                })
            except Exception:
                continue
        return result
    except Exception as e:
        logger.warning(f"yfinance history {metal}: {e}")
        return []


def _synthetic_history(metal: str, period: str, current_price: float) -> list:
    range_days = {"5d": 5, "1mo": 22, "3mo": 66, "6mo": 132, "1y": 252}
    days  = range_days.get(period, 22)
    today = datetime.datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    import random
    price = current_price
    out   = []
    for i in range(days):
        dt    = today - datetime.timedelta(days=days - 1 - i)
        var   = 0.002 * (random.random() - 0.5)
        price = round(price * (1 + var), 2)
        hi    = round(price * (1 + abs(var) * 2), 2)
        lo    = round(price * (1 - abs(var) * 2), 2)
        out.append({"timestamp": dt, "open": price, "high": hi, "low": lo, "close": price})
    return out


def _local_daily_history(metal: str, period: str) -> list:
    period_days = {"5d": 10, "1mo": 40, "3mo": 120, "6mo": 250, "1y": 420}
    days = period_days.get(period, 40)
    rows = get_daily_ohlc(metal, days=days)
    if not rows or len(rows) < 2:
        return []
    out = []
    for day_iso, o, hi, lo, c in rows:
        try:
            dt = datetime.datetime.strptime(day_iso, "%Y-%m-%d")
        except Exception:
            dt = datetime.datetime.utcnow()
        out.append({
            "timestamp": dt,
            "open":  round(float(o),  2),
            "high":  round(float(hi), 2),
            "low":   round(float(lo), 2),
            "close": round(float(c),  2),
        })
    return out


def get_historical_data(metal: str, period: str = "1mo", current_price: float = None) -> list:
    local = _local_daily_history(metal, period)
    if local:
        return local
    data = _fetch_history_yahoo_api(metal, period)
    if data:
        return data
    data = _fetch_history_yfinance(metal, period)
    if data:
        return data
    current = current_price
    if not current or current <= 0:
        try:
            current = get_prices().get(metal)
        except Exception:
            pass
    if current and current > 0:
        return _synthetic_history(metal, period, current)
    return []