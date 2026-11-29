import copy
import json
import unittest
from unittest.mock import Mock, mock_open, patch

from agent_runtime import AgentResult
import market_analyst
import market_data
import run_analysis
import technical_analysis


REPORT = {
    "market_regime": "mixed",
    "summary": "Signals differ.",
    "key_observations": ["RSI is available."],
    "bullish_signals": [],
    "bearish_signals": [],
    "conflicting_signals": ["Signals differ."],
    "uncertainties": ["Limited history."],
    "data_quality_assessment": "History is limited.",
}


class MarketAnalystTests(unittest.TestCase):
    def test_runner_receives_analysis_and_schema(self):
        runner = Mock()
        runner.run.return_value = AgentResult("market_analyst", True, REPORT, 1, 0, None)
        data = {"warnings": ["Limited history."], "indicators": {"sma50": None}}
        self.assertEqual(market_analyst.analyze(data, runner), REPORT)
        config, supplied = runner.run.call_args.args
        self.assertEqual(supplied, data)
        self.assertEqual(set(config.output_schema["required"]), set(REPORT))
        self.assertFalse(config.output_schema["additionalProperties"])
        self.assertIn("Do not execute tools", config.instructions)

    def test_rejects_invalid_reports(self):
        invalid = [None, [], {**REPORT, "extra": 1},
                   {key: value for key, value in REPORT.items() if key != "summary"},
                   {**REPORT, "market_regime": "unknown"},
                   {**REPORT, "summary": None},
                   {**REPORT, "data_quality_assessment": []},
                   {**REPORT, "uncertainties": [1]}]
        for field in market_analyst.LIST_FIELDS:
            invalid.append({**REPORT, field: "not an array"})
        for report in invalid:
            with self.subTest(report=report):
                with self.assertRaises(market_analyst.MarketAnalystError):
                    market_analyst.validate_report(report)

    def test_agent_failure_and_invalid_success(self):
        runner = Mock()
        runner.run.return_value = AgentResult("market_analyst", False, None, 1, 1, "failed")
        with self.assertRaisesRegex(market_analyst.MarketAnalystError, "Agent failed"):
            market_analyst.analyze({}, runner)
        runner.run.return_value = AgentResult("market_analyst", True, {}, 1, 0, None)
        with self.assertRaises(market_analyst.MarketAnalystError):
            market_analyst.analyze({}, runner)

    def test_schema_matches_validator_fields(self):
        schema = json.loads(market_analyst.SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(set(schema["properties"]), market_analyst.FIELDS)
        self.assertEqual(set(schema["properties"]["market_regime"]["enum"]), market_analyst.REGIMES)


class WorkflowTests(unittest.TestCase):
    @patch("run_analysis.print_report")
    @patch("pathlib.Path.open", new_callable=mock_open)
    @patch("run_analysis.market_analyst.analyze")
    @patch("run_analysis.technical_analysis.analyze_candles")
    @patch("run_analysis.market_data.get_daily_candles")
    def test_workflow_saves_valid_report(self, fetch, calculate, analyze, opened, printed):
        fetch.return_value = {"candles": []}
        calculate.return_value = {"warnings": ["stale"]}
        analyze.return_value = copy.deepcopy(REPORT)
        path = run_analysis.run()
        calculate.assert_called_once_with(fetch.return_value)
        analyze.assert_called_once_with(calculate.return_value)
        printed.assert_called_once_with(REPORT)
        self.assertTrue(path.name.startswith("market_report_"))
        self.assertEqual(opened.call_args.args[0], "x")
        written = "".join(call.args[0] for call in opened().write.call_args_list)
        document = json.loads(written)
        self.assertEqual(document["technical_analysis"], calculate.return_value)
        self.assertEqual(document["market_analyst_report"], REPORT)
        self.assertTrue(document["created_at_utc"].endswith("+00:00"))

    @patch("run_analysis.run")
    def test_failures_return_nonzero(self, run):
        for error in (market_data.MarketDataError("network"),
                      technical_analysis.AnalysisError("data"),
                      market_analyst.MarketAnalystError("agent"),
                      OSError("disk")):
            with self.subTest(error=error), patch("sys.stderr"):
                run.side_effect = error
                self.assertEqual(run_analysis.main(), 1)

    @patch("run_analysis.market_analyst.analyze")
    @patch("run_analysis.technical_analysis.analyze_candles")
    @patch("run_analysis.market_data.get_daily_candles")
    def test_agent_failure_does_not_save(self, fetch, calculate, analyze):
        analyze.side_effect = market_analyst.MarketAnalystError("invalid")
        with patch("pathlib.Path.open", mock_open()) as opened:
            with self.assertRaises(market_analyst.MarketAnalystError):
                run_analysis.run()
            opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
