# Strategy: EMA trend-following with a stop-loss

The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY
against BTC on 15-minute candles, quoted in BTC.

## Signal

For each asset it keeps two exponential moving averages of the close
price (in pBTC per whole unit):

- fast EMA over 6 candles
- slow EMA over 16 candles

A trend is up when the fast EMA is more than 0.2% above the slow EMA,
and down when it is more than 0.2% below it. The 0.2% band stops the
bot whipsawing on flat candles.

## Entries

When it holds none of an asset and the trend is up, confirmed by the
candle closing up (close > open), it buys **30% of total holdings**.
It never goes all-in on one asset, so one bad trade cannot sink the
ledger, and it can hold up to three positions at once.

## Exits

When it holds an asset it sells **100%** on whichever comes first:

1. **Stop-loss:** the close falls 3% below the price the position
   filled at (the open of the candle after the buy). This caps how
   much any one trade can lose, which is what the score rewards:
   score = final BTC x (1 - worst drawdown).
2. **Trend flip:** the fast EMA falls more than 0.2% below the slow
   EMA, so the uptrend that justified the trade is gone.

Otherwise it holds. It never shorts, never uses leverage, and never
trades on volume (the feed always reports volume 0).

## Why this should win

The score punishes drawdowns as much as it rewards gains, so the bot
is built to survive first and profit second: small 30% entries, a
hard 3% stop, and exits as soon as the trend turns. On the practice
window (1-4 December 2026, 288 steps) this bot finished with about
1.046 BTC and a worst drawdown of about 2.2%, for a practice score
near 1.023 BTC — better than holding (which takes no prize) and far
better than chasing every up candle.

## Determinism

No randomness, no clock, no network. The same candles always give
the same decisions, so the bot's two grading runs agree.
