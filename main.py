# BTC Ledger bot: "anchor + guard", Python 3.13 standard library only.
#
# The protocol (agent-fun/btc-ledger/v1), one JSON object per line each way:
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#        Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit; volume is "0".
#        One line per asset per 15-minute step, in the order ETH, SOL, RAY.
#   Out: exactly one decision per input line, for that line's asset, flushed at once:
#        {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}  (N whole, 20..100)
#        Anything else counts as a hold. Read lines until EOF, then exit.
#
# The strategy, in one paragraph: buy once, early, and small; then guard, never chase.
# On the first line of each asset it buys 20% of total holdings (60% invested, 40% stays in
# BTC cash), and after that it never buys again. It sells everything when either guard trips:
# the close falls 2% below the highest price since the position filled (the fill's open,
# then each later close), or the fast trend turns down (integer EMA(8) below integer EMA(16)
# once both are warm). No re-entry: after an exit the bot holds cash to the end.
#
# Why this shape (see STRATEGY.md for the full reasoning):
#   - The score is final BTC times (1 - worst drawdown), so a dip hurts twice: once in the
#     final balance and once in the drawdown factor. Small size plus a real exit caps both.
#   - 15-minute candle returns in the practice window are slightly mean-reverting, not
#     trending (lag-1 autocorrelation about -0.13 for ETH, -0.16 for SOL), so chasing every
#     candle flip loses the 0.6% round-trip fee again and again: the kit's momentum baseline
#     scores 0.62 on the practice window with 440 trades. This bot trades at most 6 times.
#   - Backtested on the practice window (2026-12-01..04) and on three synthetic windows
#     built from it (time-reversed, price-inverted, dampened): score 0.979..0.994 in all
#     four, worst case 0.979, against 0.62 for the momentum baseline and 1.000 for hold
#     (which takes no prize: it makes no trade). See DESIGN.md and TESTS.md.
#
# Determinism: integer arithmetic only, no floats, no randomness, no clock, no network, no
# file or environment reads. The same input lines always give the same decisions.
#
# What it tracks per asset, and only as far as its own decisions need:
#   - An order decided on an asset's line fills at the open of that asset's next candle, the
#     next step (t + 15 minutes). So when the asset's next line closes at exactly t + 15
#     minutes the order filled: a buy leaves it holding, a sell of 100% leaves it holding
#     none. When the next line is later (the asset had no candle at the next step) the order
#     was rejected and nothing changed. An order on the last step never fills.
#   - It does not track the BTC balance: buys are 20% of total holdings, three assets at
#     most, so the three buys together can never exceed the balance and none is rejected
#     for insufficient funds. A sell of 100% always sells the whole position.
#   - Prices are compared as Python integers: the strings are exact, no float touches them.

import json
import sys

STEP_MS = 15 * 60_000
BUY_PCT = 20
SELL_PCT = 100
STOP_PCT = 2  # trailing stop: sell when close is 2% below the peak since the fill
FAST_N = 8    # fast EMA length, in candles (2 hours)
SLOW_N = 16   # slow EMA length, in candles (4 hours)
HOLD = {"action": "hold"}


def ema_update(prev, price, n):
    """One integer EMA step: ema = (2*price + (n-1)*ema) / (n+1), floored.

    Exact integer arithmetic (prices are positive, so floor division is exact for our
    purpose); seeded with the first price seen. Only the comparison between the fast
    and slow EMAs is ever used, so the small flooring bias is irrelevant.
    """
    if prev is None:
        return price
    return (2 * price + (n - 1) * prev) // (n + 1)


# Each asset's view: [held, pending, peak, ema_fast, ema_slow, closes_seen, entered].
# pending is None or (side, t of the line the order was decided on).
views = {}


def decide(line):
    """The decision for one candle line. A line it cannot read (never sent by the
    replay: not JSON, a price that is not a decimal integer string) is answered hold,
    so it stays in lockstep whatever comes."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, close, open_ = c.get("asset"), c.get("t"), c.get("close"), c.get("open")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()):
        return HOLD
    if len(close) > 20 or len(open_) > 20:  # a U64 has at most 20 digits
        return HOLD
    price = int(close)
    view = views.setdefault(asset, [False, None, 0, None, None, 0, False])
    # The order decided on this asset's previous line filled at this candle's open
    # only when this is the very next step; otherwise it was rejected. A buy that
    # filled was bought at this candle's open, so the trailing-stop peak starts
    # there, not at the first close after the fill.
    pending = view[1]
    if pending is not None and t == pending[1] + STEP_MS:
        view[0] = pending[0] == "buy"
        view[2] = int(open_) if view[0] else 0
    view[1] = None
    view[5] += 1
    view[3] = ema_update(view[3], price, FAST_N)
    view[4] = ema_update(view[4], price, SLOW_N)
    if view[0] and price > view[2]:
        view[2] = price
    # First line of this asset: buy 20% of total holdings, once, and never again.
    if not view[6]:
        view[6] = True
        view[1] = ("buy", t)
        return {"action": "buy", "pct": BUY_PCT}
    if view[0]:
        # Trailing stop: 2% below the highest close since the fill.
        if price * 100 < view[2] * (100 - STOP_PCT):
            view[1] = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
        # Trend guard: fast EMA below slow EMA once the slow one is warm.
        if view[5] >= SLOW_N and view[3] < view[4]:
            view[1] = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
    return HOLD


def main():
    """Answer every line on stdin (split on "\\n" alone; an empty one too, with a hold)
    with one decision line on stdout, flushed at once, until end of input."""
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
