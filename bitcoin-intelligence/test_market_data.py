import io
import json
import socket
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import market_data


class Response(io.BytesIO):
    def __init__(self, payload):
        super().__init__(json.dumps(payload).encode())


class MarketDataTests(unittest.TestCase):
    def setUp(self):
        self.stats = {
            "market": "BTC-EUR", "startTimestamp": 1700000000000,
            "timestamp": 1700086400000, "openTimestamp": 1700000001000,
            "closeTimestamp": 1700086399000, "open": "100", "high": "120",
            "low": "90", "last": "110", "bid": "109", "bidSize": "1",
            "ask": "111", "askSize": "2", "volume": "3", "volumeQuote": "330",
        }

    @patch("market_data.urlopen")
    def test_price_and_request(self, open_mock):
        open_mock.return_value = Response({"market": "BTC-EUR", "price": "100.01"})
        result = market_data.get_price(timeout=3)
        self.assertEqual(result["price"], "100.01")
        self.assertEqual(result["source"], "Bitvavo")
        self.assertTrue(result["retrieved_at_utc"].endswith("+00:00"))
        self.assertIn("/ticker/price?market=BTC-EUR", open_mock.call_args.args[0].full_url)
        self.assertEqual(open_mock.call_args.kwargs["timeout"], 3)

    @patch("market_data.urlopen")
    def test_documented_list_and_null_price(self, open_mock):
        open_mock.return_value = Response([{"market": "BTC-EUR", "price": None}])
        self.assertIsNone(market_data.get_price()["price"])

    @patch("market_data.urlopen")
    def test_statistics(self, open_mock):
        open_mock.return_value = Response(self.stats)
        result = market_data.get_24h_statistics()
        self.assertEqual(result["statistics"]["volumeQuote"], "330")
        self.assertEqual(result["statistics"]["timestamp_utc"], "2023-11-15T22:13:20+00:00")
        self.assertIn("/ticker/24h?market=BTC-EUR", result["source_url"])

    @patch("market_data.urlopen")
    def test_candles(self, open_mock):
        open_mock.return_value = Response([[1700000000000, "100", "120", "90", "110", "3"]])
        result = market_data.get_daily_candles()
        self.assertEqual(result["candles"][0]["close"], "110")
        self.assertEqual(result["candles"][0]["timestamp_utc"], "2023-11-14T22:13:20+00:00")
        self.assertIn("interval=1d&limit=100", result["source_url"])

    @patch("market_data.urlopen")
    def test_request_failures(self, open_mock):
        for error in (HTTPError("url", 429, "rate limit", {}, None),
                      URLError("offline"), socket.timeout("timed out")):
            with self.subTest(error=error):
                open_mock.side_effect = error
                with self.assertRaises(market_data.MarketDataError):
                    market_data.get_price()

    @patch("market_data.urlopen")
    def test_bad_json(self, open_mock):
        open_mock.return_value = io.BytesIO(b"not json")
        with self.assertRaises(market_data.MarketDataError):
            market_data.get_price()

    @patch("market_data.urlopen")
    def test_malformed_responses(self, open_mock):
        cases = [
            (market_data.get_price, {"market": "ETH-EUR", "price": "1"}),
            (market_data.get_price, {"market": "BTC-EUR", "price": "NaN"}),
            (market_data.get_price, {"market": "BTC-EUR"}),
            (market_data.get_24h_statistics, {"market": "BTC-EUR"}),
            (market_data.get_daily_candles, [[True, "1", "2", "1", "2", "3"]]),
            (market_data.get_daily_candles, [[1700000000000, "1"]]),
            (market_data.get_daily_candles, {"error": "bad"}),
        ]
        for function, payload in cases:
            with self.subTest(payload=payload):
                open_mock.return_value = Response(payload)
                with self.assertRaises(market_data.MarketDataError):
                    function()


if __name__ == "__main__":
    unittest.main()
