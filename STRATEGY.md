# Strategy

The bot trades ETH, SOL and RAY against BTC on 15-minute candles, starting with
1 BTC of paper money. The score is final BTC times (1 − worst drawdown), so every
decision is judged twice: once on what it earns, once on how far the equity curve
dips. The strategy is built around that: buy once, early, and small; then guard,
never chase.

## Entry

On the first line of each asset the bot buys 20% of total holdings. Three assets,
so 60% ends up invested and 40% stays in BTC cash. It buys once per asset and
never buys again, whatever happens later.

Why buy at once, with no signal at all? The practice data (2026-12-01..04, in the
kit) shows 15-minute candle returns are slightly mean-reverting, not trending:
lag-1 autocorrelation about −0.13 for ETH and −0.16 for SOL, and an up candle is
no more likely to follow an up candle than a down one. There is no short-horizon
signal worth paying the 0.3% fee per trade for. The only durable edge available
is the drift of the window itself, and the way to take it is to be invested.
Waiting for a trend confirmation costs hours of the move and, on this data, still
leaves the bot whipsawed: the kit's momentum baseline, which buys every up candle
and sells every down one, scores 0.62 on the practice window with 440 trades.

## Exit

After the entry the bot only watches two guards, per asset, and sells everything
(100% of total holdings, which is the whole position) when either trips:

1. **Trailing stop, 2%.** The close falls 2% below the highest price since the
   position filled (the fill's open, then each later close). This caps how far any
   one position can fall from its own peak.
2. **Trend guard.** The fast integer EMA(8) of closes falls below the slow integer
   EMA(16), once 16 closes have been seen. A sustained multi-hour turn down, not a
   single red candle.

No re-entry. After an exit the bot holds cash to the end of the window. Re-entering
on this data only adds trades and drawdown: every re-entry rule tested (breakout
re-entry, EMA re-entry) scored worse on all four test windows.

## Size and risk

- 20% per asset keeps any single asset's drawdown small in the total holdings,
  and the three buys together (60%) can never exceed the BTC balance, so no buy
  is ever rejected for insufficient funds.
- At most 6 trades in a whole run (3 buys, 3 sells): the round-trip fee is 0.6%,
  so few trades is itself a source of return.
- The bot holds no position into a falling market longer than the guards allow,
  which is what keeps the worst drawdown under ~1.3% on every window tested.

## What it does not do

- No leverage, no shorting (the protocol has none), no prediction of the next
  candle, no fitting to the practice window beyond the choice of the two guard
  levels (2% stop, EMA 8/16), which were picked for stability across four
  different windows, not for the best score on any one of them.
- No network, no clock, no randomness, no files, no environment. Integer
  arithmetic only: the same input lines always give the same decisions.
