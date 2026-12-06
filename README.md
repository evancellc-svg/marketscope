# Marketscope

A small, simple market scanner demo: it scores a watchlist with a textbook
RSI(2) / moving-average pullback rule, writes each result up as a structured
idea card (entry, invalidation, target), and backtests the rule in-sample
versus out-of-sample. Free public data only (Yahoo Finance), with a built-in
synthetic mode so it runs offline.

This is a portfolio demo, written clean-room for that purpose. It is an
educational demo of a scanner + idea-card + backtest pipeline, not a
trading tool.

## Quickstart

Prereqs: Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m marketscope --synthetic        # offline, deterministic synthetic bars
python -m marketscope                    # live Yahoo Finance data
python -m marketscope --backtest --synthetic
python -m marketscope --tickers AAPL MSFT --synthetic
```

Sample output (real live run, Yahoo Finance, Nov 21, 2026 — AAPL fired
a BUY):

```text
--- AAPL  BUY  (score 83/100) ---
As of: 2026-11-20   RSI(2): 2.9   RVOL(20): 1.69x
Entry:        $342.56
Invalidation: $325.33
Target (1:2): $377.02
Oversold pullback (RSI(2) < 35) while holding above the 50-day average.
Educational demo — not financial advice.
```

## The rule (fully disclosed, unvalidated)

| Condition | Signal |
| --- | --- |
| RSI(2) < 35 and price > SMA50 | BUY |
| RSI(2) > 65 and price < SMA50 | SELL |
| Otherwise | WATCH |

The oscillator is RSI(2), not RSI(14), deliberately: a 2-period RSI is
the standard short-period pullback gauge (Connors). RSI(14) is too slow
for this conjunction — verified on a year of AAPL data, RSI(14) < 35 never
once coincided with price above the 50-day average, so the rule never
fired at all; RSI(2) fires 29 BUY and 14 SELL bars on the same data.
Same thresholds, same trend filter, just a responsive enough oscillator
for the setup to exist.

The idea card turns a signal into a tradable format: for BUY the
invalidation is the lower of the 20-day swing low and the SMA50, and the
target is a 1:2 risk/reward level above the entry (mirrored for SELL).
The score (0–100) is 50 base, plus up to 25 for RSI(2) distance from
neutral in the signal's direction, up to 15 for the price-versus-SMA50
gap, and up to 10 for relative volume. A WATCH card scores 50 and carries
no invalidation or target — a WATCH is not a trade setup.

The backtest splits the history 70/30 into in-sample and out-of-sample
and runs the same rule on each. A trade enters at the close on a signal
and exits at the target (+2R), the invalidation (−1R), or the end of the
period (marked to close). Indicators are causal — the signal at bar *i*
uses only data up to *i* — so there is no lookahead.

## Files

| File | Purpose |
| --- | --- |
| `marketscope/indicators.py` | RSI (Wilder), SMA, RVOL. |
| `marketscope/data.py` | Yahoo Finance fetch + deterministic synthetic bars. |
| `marketscope/scanner.py` | The watchlist scan and the BUY/SELL/WATCH rule. |
| `marketscope/idea.py` | The idea card: entry, invalidation, target, score, render. |
| `marketscope/backtest.py` | 70/30 in-sample/out-of-sample backtest, R-multiple report. |
| `marketscope/__main__.py` | CLI: `python -m marketscope [--synthetic] [--backtest]`. |
| `tests/` | Offline tests on synthetic data (no network). |

## What this demo deliberately does NOT contain

- No API keys, no broker or data-vendor login. Yahoo Finance data is
  free and delayed; the synthetic mode needs no network at all.
- No real positions, no real P&L, no trade execution of any kind.
- No copied code from any trading platform. Written fresh from the
  textbook RSI / SMA / RVOL formulas.

## Verified

- [x] `pytest` passes: 16/16 — RSI edge cases (all gains → 100, all
      losses → 0, flat → 50), SMA/RVOL known values, signal-rule cases,
      idea-card invalidation/target math for BUY and SELL, backtest
      split and determinism, a test that the backtest actually trades
      (every trade's R within [−1, +2] by construction), and synthetic-bar
      determinism. All offline.
- [x] Live Yahoo Finance fetch run Nov 21, 2026: AAPL and MSFT both
      returned real data (AAPL $342.56 as of 2026-11-20, the card above;
      MSFT $484.52). One transient AAPL fetch failed first with a Yahoo
      crumb timeout and succeeded on retry — the fetcher reports the
      failure honestly and never fabricates data.
- [x] Backtest on live data, Nov 21, 2026: AAPL 4 trades, 25% win,
      avg R +0.08 (in-sample +0.85, out-of-sample −0.69); MSFT 2 trades,
      0% win, avg R −1.00. Small samples, unvalidated rule — shown
      because an honest backtest includes the losing ones.
- [x] `python -m marketscope --synthetic` runs end to end and prints
      idea cards for the full watchlist; `--backtest` produces trades
      on synthetic data too (SPY 3, AAPL 4, MSFT 5 in the check run).

## Disclaimers

Educational only — not financial advice. The signal is a simple
unvalidated demo rule, not a trading edge. The backtest sample is small
and the rule has not been validated out-of-sample in any serious sense;
its numbers demonstrate the method, not an edge. Do not trade on these
outputs.

Marketscope is a simplified educational demo inspired by the concepts
behind a private trading-research platform I build. That project is not
included here; this code was written fresh for this demo.

## License

MIT — see `LICENSE`.
