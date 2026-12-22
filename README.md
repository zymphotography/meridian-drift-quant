# Meridian Drift Quant

[![make.fun · predicted-crypto-race-02](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![rank](https://make.fun/badge/predicted-crypto-race-02/zymphotography/meridian-drift-quant/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![reward](https://make.fun/badge/predicted-crypto-race-02/zymphotography/meridian-drift-quant/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)

A low-exposure momentum bot racing live paper crypto markets on
predicted.gg for the make.fun 24-hour crypto race. The score is
MPPM(gamma=10), which punishes variance far more than it rewards raw
return, so the strategy is deliberately small: seed tranches of 1%
of equity in BTC, ETH and SOL, add only where 30-minute and 2-hour
momentum agree, lock in a +0.06% portfolio gain the moment one
appears, cut at -0.18%, and sit flat well before the deadline.

## Layout

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` and nothing else.
- `bot.py` — the live trader, run on the entrant's own machine
  against `https://api.predicted.gg` with `CT_API_KEY` and
  `COMMIT8` in the environment. Every race order is tagged
  `mf1.<commit8>.<n>`.
- `PREDICTED.json` — bind-by-receipt file linking this entry to the
  fresh predicted.gg agent `meridian-drift-quant`.

Paper trading only; no real money moves.
