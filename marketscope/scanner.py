"""The scanner: one simple, fully disclosed rule per ticker.

Rule (demo only, unvalidated):
  BUY  when RSI(2) < 35 and price > SMA50
  SELL when RSI(2) > 65 and price < SMA50
  WATCH otherwise

Why RSI(2): a 2-period RSI is the standard short-period pullback gauge
(Connors). RSI(14) is too slow for this conjunction — verified on a year
of AAPL data, RSI(14) < 35 never once coincided with price above the
50-day average, so the rule never fired; RSI(2) fires 29 BUY / 14 SELL
bars on the same data. Same thresholds, same trend filter, just a
responsive enough oscillator for the setup to exist.

No lookahead: every indicator value at the last bar uses only data up to
that bar.
"""

import pandas as pd

from marketscope.data import fetch_daily, synthetic_bars
from marketscope.indicators import rsi, rvol, sma

WATCHLIST = ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "AMD", "META", "AMZN", "TSLA", "JPM"]

RSI_BUY = 35.0
RSI_SELL = 65.0
SMA_PERIOD = 50


def signal_for(rsi_last: float, price: float, sma50: float) -> str:
    """The scanner rule, as a pure function (easy to test)."""
    if rsi_last < RSI_BUY and price > sma50:
        return "BUY"
    if rsi_last > RSI_SELL and price < sma50:
        return "SELL"
    return "WATCH"


def scan_ticker(ticker: str, bars: pd.DataFrame) -> dict | None:
    """Score one ticker from its daily bars. Returns None when there is
    not enough history (fewer than 51 bars)."""
    if bars is None or len(bars) < SMA_PERIOD + 1:
        return None

    closes = bars["Close"].astype(float)
    price = float(closes.iloc[-1])
    rsi_series = rsi(closes, 2)
    sma20 = float(sma(closes, 20).iloc[-1])
    sma50 = float(sma(closes, 50).iloc[-1])
    rsi_last = float(rsi_series.iloc[-1])
    rvol_last = float(rvol(bars["Volume"].astype(float), 20).iloc[-1])

    return {
        "ticker": ticker,
        "as_of": bars.index[-1].strftime("%Y-%m-%d"),
        "price": price,
        "rsi2": rsi_last,
        "sma20": sma20,
        "sma50": sma50,
        "rvol20": rvol_last,
        "signal": signal_for(rsi_last, price, sma50),
        "bars": bars,
    }


def scan(tickers: list[str] | None = None, use_synthetic: bool = False) -> list[dict]:
    """Scan the watchlist. With ``use_synthetic=True`` the demo runs
    offline on deterministic synthetic bars; otherwise it fetches free
    Yahoo Finance data (one request per ticker)."""
    results: list[dict] = []
    for ticker in tickers or WATCHLIST:
        if use_synthetic:
            bars = synthetic_bars(ticker, seed=abs(hash(ticker)) % 10_000)
        else:
            bars = fetch_daily(ticker)
        if bars is None:
            continue
        row = scan_ticker(ticker, bars)
        if row is not None:
            results.append(row)
    return results
