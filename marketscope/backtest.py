"""Basic backtest of the scanner rule.

The history is split into an in-sample period (first 70%) and an
out-of-sample period (last 30%), and the rule is run on each separately.
Indicators are causal, so the signal at bar ``i`` uses only data up to
``i`` — no lookahead.

A trade enters at the close on a BUY (long) or SELL (short) signal and
exits at the idea card's target (+2R), its invalidation (-1R), or the end
of the period (marked-to-close). The sample here is small and the rule is
unvalidated — the numbers are a demo of the method, not evidence of an edge.
"""

import pandas as pd

from marketscope.indicators import rsi, sma
from marketscope.scanner import RSI_BUY, RSI_SELL, signal_for

WARMUP = 50  # bars needed before SMA50 exists


def _run_slice(bars: pd.DataFrame) -> dict:
    closes = bars["Close"].astype(float)
    rsi_series = rsi(closes, 2)
    sma50 = sma(closes, 50)

    trades: list[dict] = []
    in_trade = False
    direction = 0  # +1 long, -1 short
    entry = invalidation = target = risk = 0.0
    entry_date = None

    for i in range(WARMUP, len(bars)):
        date = bars.index[i]
        price = float(closes.iloc[i])

        if in_trade:
            high = float(bars["High"].iloc[i])
            low = float(bars["Low"].iloc[i])
            exited = False
            exit_price = None
            if direction == 1:
                if high >= target:
                    exit_price, exited = target, True
                elif low <= invalidation:
                    exit_price, exited = invalidation, True
            else:
                if low <= target:
                    exit_price, exited = target, True
                elif high >= invalidation:
                    exit_price, exited = invalidation, True
            if exited:
                r_mult = direction * (exit_price - entry) / risk
                trades.append(
                    {"entry_date": entry_date, "exit_date": date, "r": round(r_mult, 4)}
                )
                in_trade = False
            continue

        rsi_last = float(rsi_series.iloc[i])
        sma50_last = float(sma50.iloc[i])
        signal = signal_for(rsi_last, price, sma50_last)
        if signal == "WATCH":
            continue

        if signal == "BUY":
            inv = min(float(bars["Low"].iloc[max(0, i - 19) : i + 1].min()), sma50_last)
            risk = price - inv
            tgt = price + 2.0 * risk
            direction = 1
        else:  # SELL
            inv = max(float(bars["High"].iloc[max(0, i - 19) : i + 1].max()), sma50_last)
            risk = inv - price
            tgt = price - 2.0 * risk
            direction = -1

        if risk <= 0:
            continue
        entry, invalidation, target = price, inv, tgt
        entry_date = date
        in_trade = True

    if in_trade:
        exit_price = float(closes.iloc[-1])
        r_mult = direction * (exit_price - entry) / risk
        trades.append(
            {"entry_date": entry_date, "exit_date": bars.index[-1], "r": round(r_mult, 4)}
        )

    n = len(trades)
    wins = sum(1 for t in trades if t["r"] > 0)
    avg_r = round(sum(t["r"] for t in trades) / n, 4) if n else 0.0
    return {
        "n_trades": n,
        "wins": wins,
        "win_rate": round(wins / n, 4) if n else 0.0,
        "avg_r": avg_r,
        "total_r": round(sum(t["r"] for t in trades), 4),
        "trades": trades,
    }


def backtest(ticker: str, bars: pd.DataFrame) -> dict:
    """Split ``bars`` 70/30 into in-sample and out-of-sample and run the
    scanner rule on each. Returns per-period stats plus a combined total."""
    if bars is None or len(bars) < WARMUP + 10:
        return {"ticker": ticker, "error": "not enough history"}

    split = int(len(bars) * 0.7)
    in_sample = _run_slice(bars.iloc[:split])
    out_sample = _run_slice(bars.iloc[split:])

    in_sample["period"] = f"{bars.index[0].date()} to {bars.index[split - 1].date()}"
    out_sample["period"] = f"{bars.index[split].date()} to {bars.index[-1].date()}"

    combined_trades = in_sample["trades"] + out_sample["trades"]
    n = len(combined_trades)
    wins = sum(1 for t in combined_trades if t["r"] > 0)
    return {
        "ticker": ticker,
        "in_sample": in_sample,
        "out_of_sample": out_sample,
        "combined": {
            "n_trades": n,
            "wins": wins,
            "win_rate": round(wins / n, 4) if n else 0.0,
            "avg_r": round(sum(t["r"] for t in combined_trades) / n, 4) if n else 0.0,
            "total_r": round(sum(t["r"] for t in combined_trades), 4),
        },
    }


def render_report(result: dict) -> str:
    """Render a backtest result as plain text."""
    if "error" in result:
        return f"{result['ticker']}: {result['error']}"
    lines = [f"=== Backtest: {result['ticker']} ==="]
    for label, key in (("In-sample", "in_sample"), ("Out-of-sample", "out_of_sample")):
        p = result[key]
        lines.append(
            f"{label} ({p['period']}): {p['n_trades']} trades, "
            f"{p['wins']} wins, win rate {p['win_rate']:.1%}, "
            f"avg R {p['avg_r']:+.2f}, total R {p['total_r']:+.2f}"
        )
    c = result["combined"]
    lines.append(
        f"Combined: {c['n_trades']} trades, win rate {c['win_rate']:.1%}, "
        f"avg R {c['avg_r']:+.2f}"
    )
    lines.append(
        "Small sample, unvalidated rule — these numbers demonstrate the "
        "method, not an edge."
    )
    return "\n".join(lines)
