# Bitcoin market data

Standard-library Python module for Bitvavo's public BTC-EUR REST API. No API key is needed and no trading operations are provided.

```python
from market_data import get_price, get_24h_statistics, get_daily_candles, MarketDataError

try:
    price = get_price()
    statistics = get_24h_statistics()
    candles = get_daily_candles()
except MarketDataError as error:
    print(f"Market data unavailable: {error}")
```

Each function returns a dictionary with `market`, `source`, `source_url`, and `retrieved_at_utc`, plus its data. Timestamps are ISO 8601 UTC strings; Bitvavo's original millisecond timestamps are retained. Prices and volumes remain decimal strings to avoid floating-point rounding; use `decimal.Decimal` for arithmetic. `price` can be `None` when Bitvavo has no latest trade price.

`get_24h_statistics()` returns the rolling ticker fields in `statistics` using Bitvavo's field names, with `_utc` counterparts for timestamps. `get_daily_candles()` returns up to 100 daily candles, newest first, in `candles`. The current daily candle may still be incomplete. Bitvavo can omit intervals without trades, so fewer than 100 candles may be returned. Retrieval timestamps are local observation times, not trade timestamps; the three calls are independent and do not form an atomic snapshot.

Each function accepts a `timeout` in seconds (default 10). Network, HTTP, JSON, and invalid response errors raise `MarketDataError`. No automatic retry or rate-limit handling is performed.

Run the mocked unit tests from this directory:

```sh
python3 -m unittest -v
```

Bitvavo documentation: [latest prices](https://docs.bitvavo.com/docs/rest-api/get-ticker-prices/), [24-hour ticker](https://docs.bitvavo.com/docs/rest-api/get-ticker-data-24-h/), and [candlesticks](https://docs.bitvavo.com/docs/rest-api/get-candlestick-data/).

## Technical analysis

```python
from technical_analysis import get_technical_analysis, analyze_candles, AnalysisError

result = get_technical_analysis()  # Fetches daily candles; can raise MarketDataError.
# Alternatively: result = analyze_candles(get_daily_candles())
print(result["indicators"], result["warnings"])
```

`analyze_candles` accepts the dictionary returned by `get_daily_candles`. It sorts UTC daily candles, reports missing dates between supplied candles, and excludes candles whose day has not ended at calculation time. It calculates indicators only from the most recent uninterrupted run of completed candles. It never fills gaps; a missing latest completed day produces a stale-data warning. Duplicate or unaligned timestamps and invalid or nonpositive closes raise `AnalysisError`. An optional timezone-aware `as_of` datetime makes calculations reproducible.

SMA20 and SMA50 are arithmetic means of the last 20 and 50 closes. RSI14 uses Wilder's initial 14-change average and recursive smoothing over the available consecutive run; a flat series returns 50, and a series with gains and no losses returns 100. Returns are fractional close-to-close changes over 7 or 30 days. Volatility is the population standard deviation of the last 30 daily log returns, multiplied by the square root of 365. Returns and volatility are fractions, not percentages.

Indicators lacking enough consecutive history are `None`, with warnings stating the required count. Results include source metadata, a UTC calculation timestamp, candle counts, missing dates and warnings. Floating-point values are approximate. The limited history fetched by `market_data` affects RSI's initial seed; missing dates outside the returned range cannot be detected.

## Market Analyst Agent

From the `agent-lab` project root in a-Shell, run the complete workflow:

```sh
python3 bitcoin-intelligence/run_analysis.py
```

This fetches live BTC-EUR daily candles from Bitvavo, calculates the indicators
above, and sends the structured analysis to the shared `agent_runtime` for
interpretation. It prints a readable report and saves a JSON document containing
the report, its input analysis, and a UTC timestamp as
`bitcoin-intelligence/market_report_<UTC timestamp>.json`. Failures are reported
on standard error with a nonzero exit status. The workflow requires network
access and an installed, authenticated Codex CLI; a run can incur usage costs.

The schema defines the required fields, regime values, and types. Although the
runtime passes the schema to Codex, it only parses JSON and does not validate
the output itself; the Market Analyst explicitly validates the fields, types,
and regime before saving. Validation cannot establish factual correctness or
guarantee that the agent followed its instructions. The output is never executed.
On Debian the runtime uses a read-only shell sandbox. On a-Shell it uses
`danger-full-access`, which allows the agent to access resources available to
the current user. See
[the runtime documentation](../agent_runtime/README.md) for details.

Run all relevant mocked tests from the project root:

```sh
python3 -m unittest discover -s bitcoin-intelligence -v
python3 -m unittest agent_runtime.test_agent_runner -v
```
