"""Price data: free Yahoo Finance fetch, plus a deterministic synthetic
generator so the demo runs offline.

No API keys. Yahoo Finance data is delayed public data, used here for
education only.
"""

import random
from datetime import date

import pandas as pd


def fetch_daily(ticker: str, period: str = "1y") -> pd.DataFrame | None:
    """Fetch daily OHLCV bars from Yahoo Finance. Returns None (and prints
    a message) when the fetch fails or comes back empty — never fabricated
    data."""
    try:
        import yfinance as yf
    except ImportError:
        print("yfinance is not installed; run `pip install -r requirements.txt`.")
        return None

    try:
        bars = yf.Ticker(ticker).history(period=period, auto_adjust=False)
    except Exception as exc:  # network down, Yahoo error, bad ticker, ...
        print(f"[{ticker}] fetch failed: {exc}")
        return None

    if bars is None or bars.empty:
        print(f"[{ticker}] no data returned.")
        return None

    bars = bars.copy()
    # Flatten MultiIndex columns if present (newer yfinance).
    if isinstance(bars.columns, pd.MultiIndex):
        bars.columns = [c[0] for c in bars.columns]
    bars = bars[["Open", "High", "Low", "Close", "Volume"]].dropna()
    bars.index = pd.to_datetime(bars.index).tz_localize(None)
    return bars


def synthetic_bars(
    ticker: str, n: int = 250, seed: int = 42, start_price: float = 100.0
) -> pd.DataFrame:
    """Deterministic synthetic daily bars (seeded random walk).

    Same ``seed`` always gives the same bars, so tests and demos are
    reproducible without any network. Business days ending today.
    """
    rng = random.Random(seed)
    dates = pd.date_range(end=pd.Timestamp(date.today()), periods=n, freq="B")

    closes: list[float] = []
    opens: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    volumes: list[float] = []

    price = start_price
    for _ in range(n):
        ret = rng.gauss(0.0005, 0.015)  # ~0.05% drift, 1.5% daily vol
        open_price = price * (1.0 + rng.gauss(0.0, 0.003))
        close = price * (1.0 + ret)
        high = max(open_price, close) * (1.0 + abs(rng.gauss(0.0, 0.004)))
        low = min(open_price, close) * (1.0 - abs(rng.gauss(0.0, 0.004)))
        volume = max(100_000, rng.gauss(1_000_000, 300_000))
        opens.append(open_price)
        highs.append(high)
        lows.append(low)
        closes.append(close)
        volumes.append(volume)
        price = close

    return pd.DataFrame(
        {
            "Open": opens,
            "High": highs,
            "Low": lows,
            "Close": closes,
            "Volume": volumes,
        },
        index=dates,
    )
