# Design: BTC Ledger entry

## The task (from the kit: `competition.yaml`, `RULES.txt`, `protocol.schema.json`)

- Start with 1 BTC of paper money. Trade ETH, SOL, RAY against BTC on 15-minute
  candles; every price is quoted in BTC (pBTC per whole unit). Fee 0.3% per trade.
- Each line is one candle; answer it with exactly one decision before the next
  line arrives: `{"action":"hold"}` or `{"action":"buy"|"sell","pct":N}`, N a whole
  number 20–100 (% of total holdings). Anything else counts as a hold.
- Orders fill at the next candle's open. A buy spends floor(E × N / 100); a sell
  sells that much at the latest close, or the whole position. At the end every
  position is sold at its latest close with the same fee: that is the final BTC, F.
- Score = floor(F × (1 − D)) pBTC, D the worst drawdown of the equity curve
  (e_0 = 1 BTC, then holdings at each step's closes, then F). Ranking by score,
  then higher F, then earlier receipt. At least 1 filled trade is needed to take
  a prize; a bot that only holds ranks below every entry that traded.
- Final window: 288 steps, 2026-12-11T12:15Z → 2026-12-14T12:00Z, recorded after
  entries close — so the final data does not exist yet and cannot be fitted.
  Practice window (in the kit): 288 steps, 2026-12-01T00:15Z → 2026-12-04T00:00Z.
- Limits: no network, 1 CPU, 512 MB, 300 s wall budget, two runs must give the
  same action log. Entrypoint `main.py` (python3.13) at the repo root, MIT license,
  `STRATEGY.md` at the root, `.makefun/owner.json` naming the account wallet.

## What the data says

Practice window (BTC-quoted, from the kit's dataset, converted exactly as the
harness does): ETH +9.5% vs BTC, SOL +7.1%, RAY +9.9% over the 3 days, with
buy-and-hold max drawdowns of 1.8%, 3.6% and 4.7%. Per-15-minute log-return
volatility is 0.31% (ETH), 0.37% (SOL), 0.46% (RAY).

The returns are slightly **mean-reverting at 15 minutes**, not trending:
lag-1 autocorrelation −0.13 (ETH), −0.16 (SOL), +0.08 (RAY); P(up candle | previous
up) 0.47/0.47/0.54 against a base rate near 0.50. Four-hour momentum is weak and
inconsistent across assets (block correlation 0.47 / 0.04 / 0.17, n=15). So there
is no short-horizon signal worth paying 0.6% a round trip for — and the kit's
momentum baseline proves it: it scores **0.6209** on the practice window with
440 trades (final 0.788 BTC, drawdown 21.2%). Hold scores 1.0000 with 0 trades
but takes no prize.

## The chosen strategy: anchor + guard

Buy once, early, and small; then guard, never chase. (Full reasoning in
STRATEGY.md.)

- **Entry:** first line of each asset → buy 20% of total holdings. 60% invested,
  40% cash. Never buys again.
- **Exit (sell 100%):** trailing stop 2% below the peak since the fill (peak
  starts at the fill's open, then each later close), or integer EMA(8) below
  integer EMA(16) once 16 closes are seen. No re-entry.
- **Implementation:** `main.py`, Python stdlib only. Integer arithmetic throughout
  (prices are exact integer strings; EMAs are integer EMAs). No floats, no
  randomness, no clock, no network, no files, no environment reads. A malformed
  input line is answered `hold`, so the bot stays in lockstep whatever comes.
  Pending orders are tracked per asset: an order fills only when the asset's next
  line is exactly one step (15 min) later, else it was rejected (no candle) and
  nothing changed — the same accounting the baselines use.

## Backtests

Exact replica of the house engine (`sim/btc-ledger/ledger.ts`, integer math),
validated against the real grader: on the kit's momentum baseline it reproduces
score / final / drawdown / trades to the pBTC (0.620892 / 0.787967 / 21.20% / 440).
Four windows were used; the last three are synthetic stress windows built from
the practice data, so no strategy was picked for one window alone:

| window | what it is | score | final | drawdown | trades |
|---|---|---|---|---|---|
| practice | 2026-12-01..04, alts +7–10% vs BTC | 0.9858 | 0.9929 | 0.71% | 6 |
| reversed | same candles in reverse order (down market) | 0.9793 | 0.9916 | 1.24% | 6 |
| mirrored | prices inverted around the start (down market) | 0.9941 | 0.9987 | 0.46% | 6 |
| dampened | log-returns scaled ×0.3 (sideways market) | 0.9854 | 0.9927 | 0.73% | 6 |

Worst case 0.9793, best 0.9941 — the bot is deliberately flat across regimes,
because the final window's regime is unknowable and only one entry per account
ranks (submission rule Force_Last: the last entry is the kept one).

## Alternatives tested and rejected

| alternative | practice | worst window | why rejected |
|---|---|---|---|
| Buy-and-hold, 33% × 3, 5% stop | 1.0544 | 0.8978 (reversed) | wins the up window, loses ~10% in a down one |
| Buy-and-hold, 33% × 3, no stop | 1.0544 | 0.8216 (reversed) | same, worse |
| EMA trend-follow (8/24, 30%, stop 2%) | 0.9057 | 0.8637 | whipsawed by mean-reverting noise |
| Breakout (32-candle high, 30%) | 0.9941 | 0.9172 | better, but still −8% in a down window |
| Exit + breakout re-entry (20%) | 0.9885 | 0.9483 | re-entry adds trades and drawdown, helps nothing |
| Slow EMA exit (16/48) | 0.9685 | 0.8978 | exits still fire on pullbacks, missing the recovery |
| Pyramid (20% + 20% on confirmation) | 0.9783 | 0.9780 | no better than the chosen bot, more complex |

The pattern behind every rejection: any exit rule fires at some point in a 72-hour
window of 0.3–0.46% noise, and without re-entry the bot then misses the recovery;
with re-entry it whipsaws. The chosen bot accepts that trade: it gives up the
last few percent of a strong up move in exchange for never losing more than ~2%
in a down one.

## Files

- `main.py` — the entrypoint.
- `STRATEGY.md` — how the bot decides (required by the bounty rules).
- `README.md` — make.fun badges + how to run it.
- `LICENSE` — MIT.
- `.makefun/owner.json` — wallet claim file (account has no GitHub login linked).
- `DESIGN.md` — this file. `TESTS.md` — test results.
