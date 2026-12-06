"""Offline tests for Marketscope (synthetic data only, no network)."""

import pandas as pd
import pytest

from marketscope.backtest import backtest
from marketscope.data import synthetic_bars
from marketscope.idea import build_idea, render
from marketscope.indicators import rsi, rvol, sma
from marketscope.scanner import scan_ticker, signal_for


def _bars_from_closes(closes: list[float]) -> pd.DataFrame:
    """Build OHLCV bars from a close list (open=close, tiny high/low band)."""
    idx = pd.date_range("2026-01-01", periods=len(closes), freq="B")
    return pd.DataFrame(
        {
            "Open": closes,
            "High": [c * 1.001 for c in closes],
            "Low": [c * 0.999 for c in closes],
            "Close": closes,
            "Volume": [1_000_000.0] * len(closes),
        },
        index=idx,
    )


# --- indicators ---


def test_rsi_all_gains_is_100():
    closes = pd.Series([100.0 + i for i in range(21)])
    assert rsi(closes, 14).iloc[-1] == pytest.approx(100.0)


def test_rsi_all_losses_is_0():
    closes = pd.Series([120.0 - i for i in range(21)])
    assert rsi(closes, 14).iloc[-1] == pytest.approx(0.0)


def test_rsi_flat_is_50():
    closes = pd.Series([100.0] * 21)
    assert rsi(closes, 14).iloc[-1] == pytest.approx(50.0)


def test_sma_known_values():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    assert sma(s, 3).iloc[-1] == pytest.approx(4.0)
    assert pd.isna(sma(s, 3).iloc[1])


def test_rvol_known_value():
    vols = pd.Series([100.0] * 20 + [300.0])
    assert rvol(vols, 20).iloc[-1] == pytest.approx(3.0)


# --- scanner rule ---


def test_signal_for_buy_sell_watch():
    assert signal_for(30.0, 105.0, 100.0) == "BUY"
    assert signal_for(70.0, 95.0, 100.0) == "SELL"
    assert signal_for(50.0, 105.0, 100.0) == "WATCH"
    assert signal_for(30.0, 95.0, 100.0) == "WATCH"  # oversold but below SMA50


def test_scan_ticker_structure_and_consistency():
    bars = synthetic_bars("TEST", n=120, seed=7)
    row = scan_ticker("TEST", bars)
    assert row is not None
    for key in ("ticker", "price", "rsi2", "sma20", "sma50", "rvol20", "signal", "bars"):
        assert key in row
    # The reported signal must match the rule applied to its own numbers.
    assert row["signal"] == signal_for(row["rsi2"], row["price"], row["sma50"])
    assert row["signal"] in ("BUY", "SELL", "WATCH")


def test_scan_ticker_needs_history():
    bars = synthetic_bars("TEST", n=30, seed=7)
    assert scan_ticker("TEST", bars) is None


# --- idea card ---


def _fake_scan_row(signal: str) -> dict:
    closes = [100.0 + i * 0.5 for i in range(60)]  # rising 100 -> 129.5
    bars = _bars_from_closes(closes)
    return {
        "ticker": "TEST",
        "as_of": "2026-03-20",
        "price": 129.5,
        "rsi2": 30.0 if signal == "BUY" else 70.0 if signal == "SELL" else 50.0,
        "sma20": 125.0,
        "sma50": 115.0,
        "rvol20": 1.2,
        "signal": signal,
        "bars": bars,
    }


def test_idea_buy_math():
    card = build_idea(_fake_scan_row("BUY"))
    # Swing low over last 20 bars is ~120.0 (close 120.0, low 119.88);
    # SMA50 is 115.0, so invalidation = min(119.88, 115.0) = 115.0.
    assert card.invalidation == pytest.approx(115.0)
    risk = card.entry - card.invalidation
    assert card.target == pytest.approx(card.entry + 2.0 * risk)
    assert card.target > card.entry


def test_idea_sell_math():
    card = build_idea(_fake_scan_row("SELL"))
    # Swing high over last 20 bars is ~129.6; SMA50 is 115.0, so
    # invalidation = max(129.6, 115.0) = 129.6, target = entry - 2*risk.
    assert card.invalidation == pytest.approx(129.5 * 1.001, rel=1e-3)
    risk = card.invalidation - card.entry
    assert card.target == pytest.approx(card.entry - 2.0 * risk)
    assert card.target < card.entry


def test_idea_watch_has_no_levels():
    card = build_idea(_fake_scan_row("WATCH"))
    assert card.invalidation is None
    assert card.target is None
    assert card.score == 50


def test_render_contains_fields():
    card = build_idea(_fake_scan_row("BUY"))
    text = render(card)
    assert "TEST" in text and "BUY" in text
    assert "Entry:" in text and "Invalidation:" in text and "Target (1:2):" in text


# --- backtest ---


def test_backtest_split_and_determinism():
    bars = synthetic_bars("TEST", n=250, seed=11)
    first = backtest("TEST", bars)
    second = backtest("TEST", bars)
    assert first == second  # deterministic, no randomness inside
    assert first["in_sample"]["n_trades"] + first["out_of_sample"]["n_trades"] == (
        first["combined"]["n_trades"]
    )
    # The out-of-sample period starts after the in-sample period ends.
    assert first["in_sample"]["period"] < first["out_of_sample"]["period"]
    # Avg R is a finite number and wins never exceed trades.
    assert first["combined"]["wins"] <= first["combined"]["n_trades"]


def test_backtest_actually_trades():
    # The RSI(2) rule must fire on synthetic data — if it never trades,
    # the backtest is vacuous. Across several seeds there is at least one
    # trade and every trade's R is within [-1, +2] by construction
    # (stop at -1R, target at +2R, marked-to-close in between).
    found = 0
    for seed in range(1, 11):
        bars = synthetic_bars("TEST", n=250, seed=seed)
        result = backtest("TEST", bars)
        found += result["combined"]["n_trades"]
        for trade in result["in_sample"]["trades"] + result["out_of_sample"]["trades"]:
            assert -1.0 <= trade["r"] <= 2.0
    assert found > 0


def test_backtest_needs_history():
    bars = synthetic_bars("TEST", n=30, seed=11)
    assert "error" in backtest("TEST", bars)


def test_synthetic_bars_deterministic():
    a = synthetic_bars("TEST", n=60, seed=3)
    b = synthetic_bars("TEST", n=60, seed=3)
    pd.testing.assert_frame_equal(a, b)
    c = synthetic_bars("TEST", n=60, seed=4)
    assert not a.equals(c)
