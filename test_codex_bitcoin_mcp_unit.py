"""Unit tests for the live integration test's response checks."""

import json
import unittest

from test_codex_bitcoin_mcp import validate_market_response


def response():
    data = {
        "market": "BTC-EUR",
        "source": "Bitvavo",
        "data_retrieved_at_utc": "2026-11-29T12:00:00+00:00",
        "calculated_at_utc": "2026-11-29T12:00:01+00:00",
        "latest_completed_candle_utc": "2026-11-28T00:00:00+00:00",
        "consecutive_candle_count": 99,
        "warnings": [],
        "indicators": {
            "sma20": 90000.0, "sma50": 85000.0, "rsi14": 55.0,
            "return_7d": -0.02, "return_30d": 0.1,
            "volatility_30d_annualized": 0.5,
        },
    }
    return {"result": {"content": [{"type": "text", "text": json.dumps(data)}]}}


class ResponseValidationTests(unittest.TestCase):
    def test_valid_market_data(self):
        self.assertTrue(validate_market_response(response())[0])

    def test_tool_acquisition_error(self):
        valid, detail = validate_market_response({"result": {"isError": True}})
        self.assertFalse(valid)
        self.assertIn("acquisition", detail)

    def test_rpc_error(self):
        valid, detail = validate_market_response({"error": {"code": -32603}})
        self.assertFalse(valid)
        self.assertIn("JSON-RPC", detail)

    def test_insufficient_or_nonfinite_data(self):
        for field, value in (("consecutive_candle_count", 4), ("indicators", {"sma20": float("nan")})):
            with self.subTest(field=field):
                message = response()
                data = json.loads(message["result"]["content"][0]["text"])
                data[field] = value
                message["result"]["content"][0]["text"] = json.dumps(data)
                self.assertFalse(validate_market_response(message)[0])

    def test_malformed_content(self):
        self.assertFalse(validate_market_response({"result": {"content": [None]}})[0])


if __name__ == "__main__":
    unittest.main()
