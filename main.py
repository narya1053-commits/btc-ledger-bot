"""BTC Ledger bot: EMA trend-following with a stop-loss, in Python 3.13
with the standard library only.

For each asset (ETH, SOL, RAY, quoted in BTC) it keeps a fast EMA (6
candles) and a slow EMA (16 candles) of the close price, in pBTC per
whole unit, as floats. It is deterministic: no randomness, no time,
no network, no state beyond the candles it has seen.

  - Buy 30% of total holdings when it holds none of the asset, the
    fast EMA is more than 0.2% above the slow EMA, and the candle
    closed up (close > open).
  - Sell 100% when it holds the asset and either the fast EMA falls
    more than 0.2% below the slow EMA, or the close falls 3% below
    the price the position filled at (its stop-loss).
  - Otherwise hold.

Fill tracking: an order decided on an asset's line fills at the open
of that asset's next candle, which is the next step (t + 15 minutes).
So when the asset's next line closes at exactly t + 15 minutes the
pending order filled: a buy leaves it holding (entry = that candle's
open), a sell of 100% leaves it holding none. When the next line is
later, the order was rejected and nothing changed. An order on the
last step never fills.

A line it cannot read (not JSON, or a price that is not a decimal
integer string) is answered hold, so it stays in lockstep whatever
comes. Prices are compared as integers where they are prices; the
EMAs are floats of those exact integers.
"""

import json
import sys

STEP_MS = 15 * 60_000
FAST_N = 6
SLOW_N = 16
BUY_PCT = 30
SELL_PCT = 100
THRESH = 0.002
STOP_LOSS = 0.03
HOLD = {"action": "hold"}

# Each asset's view: fast EMA, slow EMA, held, pending order, entry price.
# pending is None or (side, t of the line it was decided on).
views = {}


def decide(line):
    """The decision for one candle line."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    view = views.setdefault(asset, [None, None, False, None, None])
    # The order decided on this asset's previous line filled at this
    # candle's open only when this is the very next step.
    pending = view[3]
    if pending is not None and t == pending[1] + STEP_MS:
        if pending[0] == "buy":
            view[2] = True
            view[4] = int(open_)
        else:
            view[2] = False
            view[4] = None
    view[3] = None
    o, k = int(open_), int(close)
    # Update the EMAs with this candle's close.
    if view[0] is None:
        view[0] = float(k)
        view[1] = float(k)
    else:
        af = 2.0 / (FAST_N + 1)
        asl = 2.0 / (SLOW_N + 1)
        view[0] = k * af + view[0] * (1.0 - af)
        view[1] = k * asl + view[1] * (1.0 - asl)
    if view[2]:
        # Holding: stop-loss first, then the trend turning down.
        # The stop-loss is checked before the trend flip, because a
        # sharp drop can hurt more than a slow trend change.
        if view[4] is not None and k < view[4] * (1.0 - STOP_LOSS):
            view[3] = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
        if view[0] < view[1] * (1.0 - THRESH):
            view[3] = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
    else:
        # Flat: buy the uptrend, confirmed by an up candle.
        if view[0] > view[1] * (1.0 + THRESH) and k > o:
            view[3] = ("buy", t)
            return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    """Answer every line on stdin with one decision line on stdout,
    flushed at once, until end of input."""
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
