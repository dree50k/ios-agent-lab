import json
import math
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import technical_analysis as ta


START = datetime(2024, 1, 1, tzinfo=timezone.utc)


def dataset(closes):
    return {
        "market": "BTC-EUR", "source": "Bitvavo", "interval": "1d",
        "candles": [
            {"timestamp": int((START + timedelta(days=i)).timestamp() * 1000), "close": str(close)}
            for i, close in enumerate(closes)
        ],
    }


def analyze(closes):
    return ta.analyze_candles(dataset(closes), START + timedelta(days=len(closes)))


class AnalysisTests(unittest.TestCase):
    def test_known_linear_series_and_sorting(self):
        data = dataset(range(1, 61))
        data["candles"].reverse()
        result = ta.analyze_candles(data, START + timedelta(days=60))
        indicators = result["indicators"]
        self.assertEqual(indicators["sma20"], 50.5)
        self.assertEqual(indicators["sma50"], 35.5)
        self.assertEqual(indicators["rsi14"], 100)
        self.assertAlmostEqual(indicators["return_7d"], 60 / 53 - 1)
        self.assertAlmostEqual(indicators["return_30d"], 1)
        self.assertEqual(result["consecutive_candle_count"], 60)
        json.dumps(result, allow_nan=False)

    def test_wilder_smoothing_known_example(self):
        closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42,
                  45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00]
        self.assertAlmostEqual(analyze(closes)["indicators"]["rsi14"], 66.2496185536, places=7)

    def test_volatility_known_alternating_returns(self):
        closes = [100 * math.exp(0.01 if i % 2 else 0) for i in range(31)]
        self.assertAlmostEqual(analyze(closes)["indicators"]["volatility_30d_annualized"],
                               0.01 * math.sqrt(365), places=12)

    def test_flat_rsi_and_insufficient_history(self):
        result = analyze([10] * 15)
        self.assertEqual(result["indicators"]["rsi14"], 50)
        self.assertIsNone(result["indicators"]["sma20"])
        self.assertTrue(any("sma20 requires" in warning for warning in result["warnings"]))

    def test_gap_and_incomplete_candle(self):
        data = dataset(range(1, 62))
        del data["candles"][30]
        result = ta.analyze_candles(data, START + timedelta(days=60, hours=12))
        self.assertEqual(result["missing_dates_utc"], ["2024-01-31"])
        self.assertEqual(result["consecutive_candle_count"], 29)
        self.assertEqual(result["indicators"]["sma20"], 50.5)
        self.assertIsNone(result["indicators"]["sma50"])
        self.assertTrue(any("incomplete" in warning for warning in result["warnings"]))

    def test_invalid_data(self):
        for close in ("NaN", "0", "-1", "inf", None, True):
            with self.subTest(close=close):
                with self.assertRaises(ta.AnalysisError):
                    analyze([close])
        data = dataset([1])
        data["candles"].append(data["candles"][0])
        with self.assertRaises(ta.AnalysisError):
            ta.analyze_candles(data)
        with self.assertRaises(ta.AnalysisError):
            ta.analyze_candles(dataset([1]), datetime(2024, 1, 2))

    def test_missing_latest_day_and_empty(self):
        result = ta.analyze_candles(dataset([]), START)
        self.assertTrue(any("stale" in warning for warning in result["warnings"]))
        self.assertTrue(all(value is None for value in result["indicators"].values()))

    @patch("technical_analysis.market_data.get_daily_candles")
    def test_fetch_integration(self, fetch):
        fetch.return_value = dataset([])
        ta.get_technical_analysis(timeout=4)
        fetch.assert_called_once_with(timeout=4)


if __name__ == "__main__":
    unittest.main()
