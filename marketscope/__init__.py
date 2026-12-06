"""Marketscope — a simple, educational market scanner demo.

Clean-room portfolio demo. Textbook indicators (RSI, SMA, RVOL) over a
small watchlist, a structured idea card, and a basic in-sample /
out-of-sample backtest. Free public data only (Yahoo Finance via yfinance,
or built-in synthetic bars for offline use).

Educational only — not financial advice. The scanner rule is a simple
unvalidated demo rule, not a trading edge.
"""

__version__ = "0.1.0"

from marketscope.idea import IdeaCard, build_idea, render
from marketscope.scanner import scan, scan_ticker, WATCHLIST

__all__ = ["IdeaCard", "build_idea", "render", "scan", "scan_ticker", "WATCHLIST"]
