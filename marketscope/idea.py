"""The idea card: a structured, tradable-format summary of one scan result.

A card names a direction, an entry, an invalidation, and a target — the
format a real idea needs — but it is a demo of the format, not a trade
recommendation. The target is a 1:2 risk/reward level from entry versus
invalidation.
"""

from dataclasses import dataclass

import pandas as pd

from marketscope.indicators import sma


@dataclass
class IdeaCard:
    ticker: str
    signal: str  # BUY, SELL, or WATCH
    entry: float
    invalidation: float | None
    target: float | None
    score: int  # 0-100
    as_of: str
    rsi2: float
    rvol20: float
    note: str = ""


def _swing_low(bars: pd.DataFrame, window: int = 20) -> float:
    return float(bars["Low"].iloc[-window:].min())


def _swing_high(bars: pd.DataFrame, window: int = 20) -> float:
    return float(bars["High"].iloc[-window:].max())


def _score(signal: str, rsi2: float, price: float, sma50: float, rvol20: float) -> int:
    """0-100 strength score, fully disclosed: 50 base, up to 25 for RSI(2)
    distance from neutral in the signal's direction, up to 15 for the
    price-versus-SMA50 gap, up to 10 for relative volume."""
    if signal == "WATCH":
        return 50
    if signal == "BUY":
        rsi_points = min(25.0, max(0.0, (35.0 - rsi2) / 35.0 * 25.0))
        gap_points = min(15.0, max(0.0, (price - sma50) / sma50 * 150.0))
    else:  # SELL
        rsi_points = min(25.0, max(0.0, (rsi2 - 65.0) / 35.0 * 25.0))
        gap_points = min(15.0, max(0.0, (sma50 - price) / sma50 * 150.0))
    vol_points = 10.0 if rvol20 >= 1.5 else (rvol20 - 1.0) * 20.0 if rvol20 > 1.0 else 0.0
    return int(round(50 + rsi_points + gap_points + max(0.0, vol_points)))


def build_idea(scan_row: dict) -> IdeaCard:
    """Build a card from a ``scan_ticker`` result.

    BUY:  invalidation = min(20-day swing low, SMA50); target = entry + 2*risk.
    SELL: invalidation = max(20-day swing high, SMA50); target = entry - 2*risk.
    WATCH: no invalidation/target — a WATCH is not a trade setup.
    """
    bars = scan_row["bars"]
    price = scan_row["price"]
    sma50 = scan_row["sma50"]
    signal = scan_row["signal"]

    if signal == "BUY":
        invalidation = min(_swing_low(bars), sma50)
        risk = price - invalidation
        target = price + 2.0 * risk if risk > 0 else None
        note = "Oversold pullback (RSI(2) < 35) while holding above the 50-day average."
    elif signal == "SELL":
        invalidation = max(_swing_high(bars), sma50)
        risk = invalidation - price
        target = price - 2.0 * risk if risk > 0 else None
        note = "Overbought pullback (RSI(2) > 65) while below the 50-day average."
    else:
        invalidation = None
        target = None
        note = "No setup under this rule — watch only."

    if invalidation is not None and invalidation == price:
        invalidation, target = None, None

    return IdeaCard(
        ticker=scan_row["ticker"],
        signal=signal,
        entry=price,
        invalidation=invalidation,
        target=target,
        score=_score(signal, scan_row["rsi2"], price, sma50, scan_row["rvol20"]),
        as_of=scan_row["as_of"],
        rsi2=scan_row["rsi2"],
        rvol20=scan_row["rvol20"],
        note=note,
    )


def render(card: IdeaCard) -> str:
    """Render the card as plain text."""
    lines = [
        f"--- {card.ticker}  {card.signal}  (score {card.score}/100) ---",
        f"As of: {card.as_of}   RSI(2): {card.rsi2:.1f}   RVOL(20): {card.rvol20:.2f}x",
        f"Entry:        ${card.entry:.2f}",
    ]
    if card.invalidation is not None:
        lines.append(f"Invalidation: ${card.invalidation:.2f}")
    if card.target is not None:
        lines.append(f"Target (1:2): ${card.target:.2f}")
    lines.append(card.note)
    lines.append("Educational demo — not financial advice.")
    return "\n".join(lines)
