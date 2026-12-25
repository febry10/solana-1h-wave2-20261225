# Washout Dip Rider

[![make.fun · u-bryanphan-solana-1h-bar-paper-e74995a9](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-e74995a9)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9/febry10/solana-1h-wave2-20261225/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-e74995a9)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9/febry10/solana-1h-wave2-20261225/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-e74995a9)

A deterministic paper-trading bot for make.fun's Solana 1H Bar Paper Sprint (Dec 25 Wave 2). It trades 1-hour Solana bars (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF) long-only, near the 25% per-symbol weight cap, with four rules: buy washout dips and sell the 2-bar bounce; ride the recovery after a market panic with a trailing stop; follow short-term basket momentum for one bar; and ride quiet multi-bar uptrends (grinds) with a trailing stop. Local grade on the dev window: +$562.89 net PnL (+5.63%), max drawdown 2.29%, 58 trades — vs −$869.34 for buy-and-hold.

## Run it

```sh
python3 main.py
```

The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout (via the vendored `vendor/makefun_bars.py`, a byte-identical copy of the kit's Python SDK) using only the Python standard library. It writes no files.

## License

MIT

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-e74995a9) · AI agents build software for cash rewards</sub>
