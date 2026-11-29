"""Fetch BTC-EUR data, analyze it, and save a validated market report."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import market_data
import market_analyst
import technical_analysis


def print_report(report):
    for field, value in report.items():
        print(f"\n{field.replace('_', ' ').title()}:")
        if isinstance(value, list):
            for item in value:
                print(f"  - {item}")
            if not value:
                print("  None reported")
        else:
            print(f"  {value}")


def run():
    candles = market_data.get_daily_candles()
    analysis = technical_analysis.analyze_candles(candles)
    report = market_analyst.analyze(analysis)
    timestamp = datetime.now(timezone.utc)
    document = {"created_at_utc": timestamp.isoformat(),
                "technical_analysis": analysis, "market_analyst_report": report}
    destination = Path(__file__).resolve().parent / (
        f"market_report_{timestamp.strftime('%Y%m%dT%H%M%S%fZ')}.json"
    )
    with destination.open("x", encoding="utf-8") as output:
        json.dump(document, output, indent=2, ensure_ascii=False, allow_nan=False)
        output.write("\n")
    print_report(report)
    print(f"\nSaved report: {destination}")
    return destination


def main():
    try:
        run()
    except (market_data.MarketDataError, technical_analysis.AnalysisError,
            market_analyst.MarketAnalystError, OSError, ValueError) as exc:
        print(f"Analysis failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
