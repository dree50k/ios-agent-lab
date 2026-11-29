"""Read public BTC-EUR market data from Bitvavo."""

import json
import socket
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://api.bitvavo.com/v2"
MARKET = "BTC-EUR"


class MarketDataError(Exception):
    """A request failed or Bitvavo returned an unusable response."""


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _timestamp(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise MarketDataError("Invalid millisecond timestamp")
    try:
        return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError) as exc:
        raise MarketDataError("Timestamp out of range") from exc


def _number(value, field):
    if not isinstance(value, str):
        raise MarketDataError(f"Invalid {field}: expected a numeric string")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise MarketDataError(f"Invalid {field}: expected a numeric string") from exc
    if not number.is_finite() or number < 0:
        raise MarketDataError(f"Invalid {field}: expected a finite nonnegative number")
    return value


def _request(path, parameters, timeout):
    url = f"{BASE_URL}{path}?{urlencode(parameters)}"
    request = Request(url, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise MarketDataError(f"Bitvavo HTTP error {exc.code} for {url}") from exc
    except (URLError, TimeoutError, socket.timeout, OSError) as exc:
        raise MarketDataError(f"Bitvavo request failed for {url}: {exc}") from exc
    except (ValueError, UnicodeError) as exc:
        raise MarketDataError(f"Invalid JSON from {url}") from exc
    return payload, url


def _single_market(payload):
    # A market-filtered response is commonly an object; accept the documented
    # array representation as well.
    if isinstance(payload, list) and len(payload) == 1:
        payload = payload[0]
    if not isinstance(payload, dict) or payload.get("market") != MARKET:
        raise MarketDataError("Invalid or unexpected market response")
    return payload


def _result(data, url):
    return {
        "market": MARKET,
        "source": "Bitvavo",
        "source_url": url,
        "retrieved_at_utc": _utc_now(),
        **data,
    }


def get_price(timeout=10):
    """Return the latest traded BTC-EUR price as a decimal string."""
    payload, url = _request("/ticker/price", {"market": MARKET}, timeout)
    payload = _single_market(payload)
    if "price" not in payload:
        raise MarketDataError("Missing price")
    # Bitvavo explicitly returns null when no latest price is available.
    price = payload["price"]
    if price is not None:
        price = _number(price, "price")
    return _result({"price": price}, url)


def get_24h_statistics(timeout=10):
    """Return rolling 24-hour market statistics and their UTC timestamps."""
    payload, url = _request("/ticker/24h", {"market": MARKET}, timeout)
    payload = _single_market(payload)
    numeric_fields = ("open", "high", "low", "last", "bid", "bidSize",
                      "ask", "askSize", "volume", "volumeQuote")
    timestamp_fields = ("startTimestamp", "timestamp", "openTimestamp", "closeTimestamp")
    try:
        stats = {field: _number(payload[field], field) for field in numeric_fields}
        for field in timestamp_fields:
            stats[field] = payload[field]
            stats[f"{field}_utc"] = _timestamp(payload[field])
    except KeyError as exc:
        raise MarketDataError(f"Missing 24-hour field: {exc.args[0]}") from exc
    return _result({"statistics": stats}, url)


def get_daily_candles(timeout=10):
    """Return up to 100 daily OHLCV candles, newest first."""
    payload, url = _request(
        f"/{MARKET}/candles", {"interval": "1d", "limit": 100}, timeout
    )
    if not isinstance(payload, list) or len(payload) > 100:
        raise MarketDataError("Invalid candle response")
    candles = []
    for row in payload:
        if not isinstance(row, list) or len(row) != 6:
            raise MarketDataError("Invalid candle row")
        timestamp = row[0]
        candle = {"timestamp": timestamp, "timestamp_utc": _timestamp(timestamp)}
        for field, value in zip(("open", "high", "low", "close", "volume"), row[1:]):
            candle[field] = _number(value, field)
        candles.append(candle)
    return _result({"interval": "1d", "candles": candles}, url)
