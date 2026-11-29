"""Indicators calculated from completed, consecutive UTC daily candles."""

import math
from datetime import datetime, timedelta, timezone

import market_data

DAY_MS = 86_400_000


class AnalysisError(ValueError):
    """The input cannot be interpreted as valid daily candle data."""


def _rsi(closes):
    changes = [b - a for a, b in zip(closes, closes[1:])]
    gain = sum(max(change, 0.0) for change in changes[:14]) / 14
    loss = sum(max(-change, 0.0) for change in changes[:14]) / 14
    for change in changes[14:]:
        gain = (gain * 13 + max(change, 0.0)) / 14
        loss = (loss * 13 + max(-change, 0.0)) / 14
    if loss == 0:
        return 50.0 if gain == 0 else 100.0
    return 100 - 100 / (1 + gain / loss)


def analyze_candles(data, as_of=None):
    """Analyze a market_data.get_daily_candles() result at an aware UTC instant.

    Invalid input raises AnalysisError. Unavailable indicators are null with
    accompanying warnings. Only the latest consecutive completed run is used.
    """
    now = datetime.now(timezone.utc) if as_of is None else as_of
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise AnalysisError("as_of must be a timezone-aware datetime")
    now = now.astimezone(timezone.utc)
    if not isinstance(data, dict) or data.get("interval") != "1d" or not isinstance(data.get("candles"), list):
        raise AnalysisError("Expected a daily candle result from market_data")

    candles = []
    seen = set()
    for candle in data["candles"]:
        if not isinstance(candle, dict):
            raise AnalysisError("Each candle must be a dictionary")
        stamp = candle.get("timestamp")
        if isinstance(stamp, bool) or not isinstance(stamp, int) or stamp < 0 or stamp % DAY_MS:
            raise AnalysisError("Candle timestamp must be UTC midnight in milliseconds")
        if stamp in seen:
            raise AnalysisError("Duplicate candle timestamp")
        seen.add(stamp)
        try:
            start = datetime.fromtimestamp(stamp / 1000, timezone.utc)
            raw_close = candle["close"]
            if isinstance(raw_close, bool) or not isinstance(raw_close, (str, int, float)):
                raise ValueError("invalid close type")
            close = float(raw_close)
            if not math.isfinite(close) or close <= 0:
                raise ValueError("invalid close")
        except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
            raise AnalysisError("Invalid candle timestamp or close") from exc
        candles.append((start, close))
    candles.sort(key=lambda candle: candle[0])

    warnings = []
    missing = []
    for previous, current in zip(candles, candles[1:]):
        day = previous[0] + timedelta(days=1)
        while day < current[0]:
            missing.append(day.date().isoformat())
            day += timedelta(days=1)
    if missing:
        warnings.append("Missing daily candles; indicators use only the latest consecutive completed run.")
    completed = [candle for candle in candles if candle[0] + timedelta(days=1) <= now]
    excluded = len(candles) - len(completed)
    if excluded:
        warnings.append(f"Excluded {excluded} incomplete or future daily candle(s).")
    latest_expected = now.date() - timedelta(days=1)
    if not completed or completed[-1][0].date() != latest_expected:
        warnings.append("The latest completed UTC day is missing; indicators may be stale.")
    run = completed[-1:]
    for candle in reversed(completed[:-1]):
        if run[0][0] - candle[0] != timedelta(days=1):
            break
        run.insert(0, candle)
    closes = [candle[1] for candle in run]
    indicators = {}

    def calculate(name, required, calculation):
        if len(closes) < required:
            indicators[name] = None
            warnings.append(f"{name} requires {required} consecutive completed closes; found {len(closes)}.")
        else:
            try:
                value = calculation()
                if not math.isfinite(value):
                    raise ArithmeticError("non-finite result")
                indicators[name] = value
            except (ArithmeticError, ValueError) as exc:
                indicators[name] = None
                warnings.append(f"{name} could not be calculated: {exc}.")

    calculate("sma20", 20, lambda: sum(closes[-20:]) / 20)
    calculate("sma50", 50, lambda: sum(closes[-50:]) / 50)
    calculate("rsi14", 15, lambda: _rsi(closes))
    calculate("return_7d", 8, lambda: closes[-1] / closes[-8] - 1)
    calculate("return_30d", 31, lambda: closes[-1] / closes[-31] - 1)

    def volatility():
        recent = closes[-31:]
        returns = [math.log(b) - math.log(a) for a, b in zip(recent, recent[1:])]
        mean = sum(returns) / len(returns)
        return math.sqrt(sum((value - mean) ** 2 for value in returns) / len(returns) * 365)

    calculate("volatility_30d_annualized", 31, volatility)
    return {
        "market": data.get("market"),
        "source": data.get("source"),
        "source_url": data.get("source_url"),
        "data_retrieved_at_utc": data.get("retrieved_at_utc"),
        "calculated_at_utc": now.isoformat(),
        "latest_completed_candle_utc": completed[-1][0].isoformat() if completed else None,
        "completed_candle_count": len(completed),
        "consecutive_candle_count": len(run),
        "missing_dates_utc": missing,
        "warnings": warnings,
        "indicators": indicators,
    }


def get_technical_analysis(timeout=10):
    """Fetch Bitvavo daily candles and analyze them."""
    return analyze_candles(market_data.get_daily_candles(timeout=timeout))
