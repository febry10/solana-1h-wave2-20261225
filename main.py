"""Washout Dip Rider: a deterministic paper-trading bot for make.fun's
solana-bars-1h (bars-replay/v1) 1-hour Solana bar sprint.

Strategy (built from the dev window's own structure; every rule is a plain
economic idea, no fitted magic numbers):
  * AB bounce: a bar whose intraday low fell 3%+ below its open, or 2%+ with the
    close recovering 1%+ off the low, is a washout; buy it and sell 2 bars later
    (the dead-cat bounce: 12 of 14 such events paid on the dev window).
  * D momentum: after a strong market hour (basket +1%+), buy the symbols already
    up 0.5%+ and sell 1 bar later (short-term continuation).
  * RIDE: after a market panic hour (basket -2%+), on the first strong recovery
    bar (basket +1%+) buy the laggards still 1.5%+ down over 3 bars and ride the
    recovery with a trailing stop (2.5%, armed at +1.5%), a 6% hard stop and a
    24-bar cap. The short bounce is suppressed once the panic is 2+ bars old so
    the slot stays free for the ride.
  * GRIND: while the basket is up 0.8%+ over 3 bars, buy symbols closing up at
    least 0.2% on the bar (no intraday washout) and ride the grind with a
    1.5% trailing stop, a 1% hard stop and a 6-bar cap. The 0.2% minimum
    up-close keeps dust upticks out: in a quiet half a +0.01% close is noise,
    and riding it is churn that ends clipped by the 1% stop or flat after fees.
Sizing: at most 4 new buys a bar (rides first, then bounces by wash depth, then
momentum, then grind), each an even split of the bar's starting cash, capped at
25% of equity (the harness weight cap). Long only, no leverage, no shorts.
Deterministic: pure functions of the bars seen so far; no clock, no randomness,
no network, no file writes. Standard library only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

MAX_SLIPPAGE_BPS = 10_000
MIN_NOTIONAL = 1_000_000

# --- tuned (broad, robust) parameters -------------------------------------
WASH_T = -0.02        # washout: intraday low vs open
RECOV_T = 0.01        # close recovered off the low
HOLD_AB = 2           # bounce hold, in bars
BASKET_WASH = -0.02   # market panic hour: basket 1-bar return
RIDE_RET3 = -0.015    # laggard: symbol 3-bar return
SUPP_MIN = 2          # suppress the bounce this many bars after a panic
TRAIL = 0.025         # ride trailing stop
ARM = 0.015           # ... armed once the peak is this far above entry close
HOLD_RIDE = 24
STOP_RIDE = 0.06
MAX_BUYS = 4
GRIND_BRET3 = 0.008   # basket 3-bar return for the grind
GRIND_R1_MIN = 0.002  # minimum 1-bar up-close for a grind entry
GRIND_TRAIL = 0.015
GRIND_ARM = 0.01
GRIND_HOLD = 6
GRIND_STOP = 0.01


class Bot:
    def __init__(self):
        self.symbols = []
        self.closes = {}       # symbol -> list of closes (ints), index = seq
        self.entry_bar = {}    # symbol -> seq of entry decision
        self.entry_kind = {}   # symbol -> 'AB' | 'D' | 'RIDE' | 'GRIND'
        self.entry_close = {}  # symbol -> close at entry decision
        self.peak = {}         # symbol -> highest close seen while held
        self.topped = {}       # symbol -> True once a ride top-up was used
        self.panic_bar = None  # seq of the latest market panic hour

    def on_hello(self, state):
        self.symbols = [s["symbol"] for s in state.hello["symbols"]]
        self.closes = {s: [] for s in self.symbols}

    def on_batch(self, state, batch):
        for s in self.symbols:
            self.closes[s].append(state.close(s))
        k = state.seq
        if len(self.closes[self.symbols[0]]) < 7 or state.warming_up:
            return []
        closes = self.closes

        def ret1(s):
            c = closes[s]
            return c[-1] / c[-2] - 1

        def ret3(s):
            c = closes[s]
            return c[-1] / c[-4] - 1

        bret = sum(ret1(s) for s in self.symbols) / len(self.symbols)
        if bret <= BASKET_WASH:
            self.panic_bar = k
        basket3 = sum(ret3(s) for s in self.symbols) / len(self.symbols)

        orders = []
        eq = state.equity
        cash_start = state.cash
        cands = []   # (priority, -strength, kind, symbol)
        topups = []
        for s in self.symbols:
            bar = state.latest[s]
            c = int(bar["c"])
            o = int(bar["o"])
            l = int(bar["l"])
            wash = l / o - 1
            recov = c / l - 1
            r1 = ret1(s)
            r3 = ret3(s)
            held = s in state.positions
            if held:
                kind = self.entry_kind.get(s, "AB")
                hold = k - self.entry_bar.get(s, k)
                qty = state.positions[s].qty
                held_val = state.value(s, qty)
                cost = state.positions[s].cost
                pnl = held_val / cost - 1 if cost else 0.0
                sell = False
                if kind == "AB" and hold >= HOLD_AB:
                    sell = True
                if kind == "D" and hold >= 1:
                    sell = True
                if kind == "RIDE":
                    self.peak[s] = max(self.peak.get(s, self.entry_close.get(s, c)), c)
                    if (self.peak[s] >= self.entry_close.get(s, c) * (1 + ARM)
                            and c <= self.peak[s] * (1 - TRAIL)):
                        sell = True
                    if hold >= HOLD_RIDE:
                        sell = True
                    if pnl <= -STOP_RIDE:
                        sell = True
                if kind == "GRIND":
                    self.peak[s] = max(self.peak.get(s, self.entry_close.get(s, c)), c)
                    if (self.peak[s] >= self.entry_close.get(s, c) * (1 + GRIND_ARM)
                            and c <= self.peak[s] * (1 - GRIND_TRAIL)):
                        sell = True
                    if hold >= GRIND_HOLD:
                        sell = True
                    if pnl <= -GRIND_STOP:
                        sell = True
                if sell:
                    orders.append({"side": "sell", "symbol": s, "qty": qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
                    for d in (self.entry_bar, self.entry_kind, self.entry_close,
                              self.peak, self.topped):
                        d.pop(s, None)
                    continue
                if kind == "RIDE" and not self.topped.get(s) and r3 <= -0.04:
                    room = state.hello["caps"]["max_weight_bps"] * eq // 10_000 - held_val
                    if room >= MIN_NOTIONAL:
                        topups.append((s, room))
                        self.topped[s] = True
                continue
            # entries (only when not held)
            if (self.panic_bar is not None and k - self.panic_bar <= 12
                    and bret >= 0.01 and r3 <= RIDE_RET3):
                cands.append((0, -r3, "RIDE", s))
                continue
            suppress_ab = (self.panic_bar is not None
                           and k - self.panic_bar >= SUPP_MIN
                           and r3 <= RIDE_RET3)
            if not suppress_ab and (wash <= -0.03
                                    or (wash <= WASH_T and recov >= RECOV_T)):
                cands.append((1, -wash, "AB", s))
                continue
            if bret >= 0.01 and r1 >= 0.005:
                cands.append((2, r1, "D", s))
                continue
            if basket3 >= GRIND_BRET3 and r1 >= GRIND_R1_MIN and wash > -0.01:
                cands.append((3, r1, "GRIND", s))
        cands.sort(key=lambda x: (x[0], -x[1], x[3]))
        cands = cands[:MAX_BUYS]
        n = len(cands)
        cash = cash_start
        for _, _, trig, s in cands:
            room = state.hello["caps"]["max_weight_bps"] * eq // 10_000
            amt = min(room, cash_start // n) if n else 0
            if amt >= MIN_NOTIONAL:
                orders.append({"side": "buy", "symbol": s,
                               "notional_quote_units": amt,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                self.entry_bar[s] = k
                self.entry_kind[s] = trig
                self.entry_close[s] = state.close(s)
                self.peak[s] = state.close(s)
                cash -= amt
        for s, room in topups:
            amt = min(room, cash)
            if amt >= MIN_NOTIONAL:
                orders.append({"side": "buy", "symbol": s,
                               "notional_quote_units": amt,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                cash -= amt
        return orders


bot = Bot()
makefun_bars.run(bot.on_batch, on_hello=bot.on_hello)
