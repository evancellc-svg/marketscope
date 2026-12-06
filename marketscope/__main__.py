"""CLI: scan the watchlist and print the idea cards.

Usage:
    python -m marketscope                  # live Yahoo data
    python -m marketscope --synthetic      # offline, deterministic synthetic bars
    python -m marketscope --tickers AAPL MSFT --backtest
    python -m marketscope --backtest --synthetic
"""

import argparse
import sys

from marketscope.backtest import backtest, render_report
from marketscope.data import fetch_daily, synthetic_bars
from marketscope.idea import build_idea, render
from marketscope.scanner import WATCHLIST, scan_ticker


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="marketscope", description=__doc__)
    parser.add_argument("--tickers", nargs="+", default=WATCHLIST)
    parser.add_argument("--synthetic", action="store_true", help="offline synthetic bars")
    parser.add_argument("--backtest", action="store_true", help="also run the backtest")
    args = parser.parse_args(argv)

    cards = 0
    for ticker in args.tickers:
        if args.synthetic:
            bars = synthetic_bars(ticker, seed=abs(hash(ticker)) % 10_000)
        else:
            bars = fetch_daily(ticker)
        if bars is None:
            continue
        row = scan_ticker(ticker, bars)
        if row is None:
            print(f"[{ticker}] not enough history.")
            continue
        print(render(build_idea(row)))
        print()
        cards += 1
        if args.backtest:
            print(render_report(backtest(ticker, bars)))
            print()

    if cards == 0:
        print("No tickers scanned. Try --synthetic for an offline run.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
