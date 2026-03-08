import sys, os, logging
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from typing import Optional
from database.db import get_price_history

logger = logging.getLogger(__name__)
SYMBOLS = {"Gold":"GC=F","Silver":"SI=F","Platinum":"PL=F","Palladium":"PA=F"}


def _rsi(prices: list, period: int = 14) -> Optional[float]:
    if len(prices) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(prices)):
        d = prices[i] - prices[i-1]
        gains.append(max(d, 0))
        losses.append(abs(min(d, 0)))
    ag = sum(gains[-period:]) / period
    al = sum(losses[-period:]) / period
    if al == 0:
        return None
    return round(100 - 100 / (1 + ag/al), 2)


def _sma(prices: list, period: int) -> Optional[float]:
    if len(prices) < period:
        return None
    return round(sum(prices[-period:]) / period, 2)


def _yf_closes(metal: str) -> list:
    try:
        import yfinance as yf
        h = yf.Ticker(SYMBOLS[metal]).history(period="3mo")
        if h.empty:
            return []
        return [round(float(v), 2) for v in h["Close"].values[-60:]]
    except Exception as e:
        logger.error(f"yf closes {metal}: {e}")
        return []


def get_signal(metal: str, current_price: float) -> dict:
    empty = {"signal": "NEUTRAL", "reason": "Not enough data", "rsi": None, "sma_20": None}
    history = get_price_history(metal, limit=60)
    prices  = [r[0] for r in history] if len(history) >= 15 else _yf_closes(metal)
    if len(prices) < 5:
        return empty
    rsi    = _rsi(prices, period=min(14, len(prices)-1))
    sma_20 = _sma(prices, min(20, len(prices)))
    sma_50 = _sma(prices, min(50, len(prices)))
    signal, reason = "NEUTRAL", "No clear signal"
    if rsi is not None:
        if rsi < 35:
            signal, reason = "BUY",  f"RSI oversold ({rsi:.1f})"
        elif rsi > 65:
            signal, reason = "SELL", f"RSI overbought ({rsi:.1f})"
    if sma_20 and sma_50 and abs(sma_20 - sma_50) > 0.01:
        if current_price > sma_20 and sma_20 > sma_50:
            signal, reason = "BUY",  "Bullish trend"
        elif current_price < sma_20 and sma_20 < sma_50:
            signal, reason = "SELL", "Bearish trend"
    return {"signal": signal, "reason": reason, "rsi": rsi, "sma_20": sma_20}


def check_alerts(metal: str, current_price: float, alerts: list) -> list:
    triggered = []
    for alert in alerts:
        aid, alert_metal, condition, target_price, active, _ = alert
        if alert_metal != metal or not active:
            continue
        if (condition == "above" and current_price >= target_price) or \
           (condition == "below" and current_price <= target_price):
            triggered.append({
                "id": aid, "metal": metal,
                "message": f"{metal} ${current_price:.2f} hit {condition} ${target_price:.2f}"
            })
    return triggered


def get_display_signal_from_alerts(metal: str, current_price: float, alerts: list) -> Optional[str]:
    """Dashboard için: Uyarı koşuluna göre BUY/SELL döner. Eşleşme yoksa None."""
    for alert in alerts:
        aid, alert_metal, condition, target_price, active, _ = alert
        if alert_metal != metal or not active:
            continue
        if condition == "below" and current_price <= target_price:
            return "SELL"
        if condition == "above" and current_price >= target_price:
            return "BUY"
    return None