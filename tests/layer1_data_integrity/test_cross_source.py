import os
import time
import pytest
import requests
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()

STOCKS = ["GOOG", "AAPL", "MSFT", "COST"]
AV_KEY = os.getenv("ALPHA_VANTAGE_KEY")
DEVIATION_THRESHOLD = 0.01  # 1%


def get_yahoo_price(ticker: str) -> float:
    stock = yf.Ticker(ticker)
    price = stock.info.get("currentPrice") or stock.info.get("regularMarketPrice")
    if price is None:
        pytest.skip(f"Yahoo Finance returned no price for {ticker}")
    return float(price)


def get_alpha_vantage_price(ticker: str) -> float:
    # Free tier asks for <=1 request/second. A short sleep keeps us within limits.
    time.sleep(1.5)
    url = (
        "https://www.alphavantage.co/query"
        f"?function=GLOBAL_QUOTE&symbol={ticker}&apikey={AV_KEY}"
    )
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    payload = r.json()

    if "Note" in payload or "Information" in payload:
        pytest.skip(f"Alpha Vantage rate-limited: {payload.get('Note') or payload.get('Information')}")

    quote = payload.get("Global Quote") or {}
    price = quote.get("05. price")
    if not price:
        pytest.skip(f"Alpha Vantage returned no price for {ticker}: {payload}")
    return float(price)


@pytest.mark.parametrize("ticker", STOCKS)
def test_price_cross_source_consistency(ticker):
    """
    WHAT: Two independent sources should agree on price within 1%.
    WHY:  If they don't, downstream financial calculations inherit
          silent errors — the kind that misroute trades or break alerts.
    """
    yahoo_price = get_yahoo_price(ticker)
    av_price = get_alpha_vantage_price(ticker)

    deviation = abs(yahoo_price - av_price) / av_price
    assert deviation < DEVIATION_THRESHOLD, (
        f"{ticker}: Yahoo=${yahoo_price} vs AlphaVantage=${av_price} "
        f"— {deviation:.2%} deviation exceeds {DEVIATION_THRESHOLD:.0%} threshold"
    )
