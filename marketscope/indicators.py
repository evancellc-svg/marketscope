"""Textbook indicators: RSI (Wilder), SMA, and RVOL.

All functions are causal — the value at index ``i`` depends only on data
at or before ``i`` — so using them in a backtest introduces no lookahead.
"""

import pandas as pd


def sma(series: pd.Series, period: int) -> pd.Series:
    """Simple moving average. First ``period - 1`` values are NaN."""
    return series.rolling(window=period).mean()


def rsi(closes: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index, Wilder's method.

    The first ``period`` values are NaN. A series of all gains gives 100,
    all losses gives 0, and a flat series gives 50.

    Method: seed the average gain/loss with the simple mean of the first
    ``period`` price changes, then smooth with Wilder's recursion
    ``avg = prev * (period - 1) / period + change / period``.
    """
    values = closes.astype(float).tolist()
    n = len(values)
    out: list[float | None] = [None] * n

    if n <= period:
        return pd.Series(out, index=closes.index, dtype=float)

    changes = [values[i] - values[i - 1] for i in range(1, n)]
    gains = [max(c, 0.0) for c in changes]
    losses = [max(-c, 0.0) for c in changes]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    def _rsi(ag: float, al: float) -> float:
        if al == 0.0:
            return 100.0 if ag > 0.0 else 50.0
        if ag == 0.0:
            return 0.0
        return 100.0 - (100.0 / (1.0 + ag / al))

    # Index period holds the first RSI value (it uses changes[0:period]).
    out[period] = _rsi(avg_gain, avg_loss)

    for i in range(period + 1, n):
        # changes[i - 1] is the move into bar i.
        avg_gain = (avg_gain * (period - 1) + gains[i - 1]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i - 1]) / period
        out[i] = _rsi(avg_gain, avg_loss)

    return pd.Series(out, index=closes.index, dtype=float)


def rvol(volumes: pd.Series, period: int = 20) -> pd.Series:
    """Relative volume: today's volume divided by the mean of the previous
    ``period`` days' volume (the current day is excluded from the mean)."""
    volumes = volumes.astype(float)
    prior_mean = volumes.shift(1).rolling(window=period).mean()
    return volumes / prior_mean
