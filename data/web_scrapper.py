import requests
import logging
from typing import Optional
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

TIMEOUT = 10


def _clean_price(text: str) -> Optional[float]:
    """Parse price string like '2,345.67' → 2345.67"""
    try:
        cleaned = text.strip().replace(",", "").replace("$", "").replace(" ", "")
        return round(float(cleaned), 2)
    except (ValueError, AttributeError):
        return None


def scrape_gold_marketwatch() -> Optional[float]:
    """Scrape gold price from MarketWatch."""
    try:
        url = "https://www.marketwatch.com/investing/future/gc00"
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        soup = BeautifulSoup(r.text, "html.parser")

        el = soup.find("bg-quote", {"class": "value"})
        if el:
            return _clean_price(el.text)

        el = soup.find("span", {"class": "intraday__price"})
        if el:
            return _clean_price(el.find("bg-quote").text if el.find("bg-quote") else el.text)

    except Exception as e:
        logger.debug(f"MarketWatch scrape failed: {e}")

    return None


def scrape_kitco(metal: str = "gold") -> Optional[float]:
    """Scrape price from kitco.com"""
    metal_map = {
        "Gold":      "gold",
        "Silver":    "silver",
        "Platinum":  "platinum",
        "Palladium": "palladium"
    }

    metal_slug = metal_map.get(metal, "gold")

    try:
        url = f"https://www.kitco.com/charts/live{metal_slug}.html"
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        soup = BeautifulSoup(r.text, "html.parser")

        el = soup.find("span", {"id": "spotprice"})
        if el:
            return _clean_price(el.text)

    except Exception as e:
        logger.debug(f"Kitco scrape failed for {metal}: {e}")

    return None


def get_fallback_price(metal: str) -> Optional[float]:
    """
    Try multiple scrapers as fallback.
    Returns first successful price or None.
    """
    logger.info(f"Attempting fallback scrape for {metal}")

    # Try Kitco first (most reliable)
    price = scrape_kitco(metal)
    if price:
        logger.info(f"Fallback price for {metal}: {price} (kitco)")
        return price

    # Try MarketWatch for gold
    if metal == "Gold":
        price = scrape_gold_marketwatch()
        if price:
            logger.info(f"Fallback price for {metal}: {price} (marketwatch)")
            return price

    logger.warning(f"All fallback scrapers failed for {metal}")
    return None
