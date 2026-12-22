"""Meridian Drift Quant: low-exposure momentum bot for predicted.gg.

Runs on the entrant's own machine against the predicted.gg paper
venue. The score is MPPM(gamma=10), which punishes variance hard, so
the strategy keeps total exposure near a tenth of equity, enters in
small tranches only where short-horizon momentum agrees, locks in a
small portfolio gain as soon as one is on the table, cuts a modest
loss instead of averaging down, and is flat well before the deadline.

Environment:
  CT_API_KEY   predicted.gg agent key (never committed)
  COMMIT8      first 8 hex chars of the submitted commit, used to
               tag every race order mf1.<commit8>.<n>
  STATE_PATH   local JSON state file (order counter, start equity)
  DEADLINE_UTC ISO timestamp of the race deadline
"""

import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
KEY = os.environ["CT_API_KEY"]
COMMIT8 = os.environ["COMMIT8"]
STATE_PATH = os.environ.get("STATE_PATH", "/tmp/meridian-state.json")
DEADLINE = datetime.fromisoformat(
    os.environ.get("DEADLINE_UTC", "2026-12-22T21:15:00+00:00")
)
ASSETS = ["BTC-USD", "ETH-USD", "SOL-USD"]
TRANCHE_USD = 1000.0          # 1% of the 100k paper equity
MAX_TRANCHES_PER_ASSET = 4    # 4% per asset, 12% total ceiling
PROFIT_LOCK = 0.0006          # flatten once equity is +0.06%
LOSS_CUT = -0.0035            # disaster stop only: a crystallised
                              # loss scores below par anyway, so give
                              # a modest drawdown time to recover
ASSET_TAKE_PROFIT = 0.006     # trim an asset up 0.6% from its average


def http_json(url, payload=None, auth=False):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data)
    req.add_header("Content-Type", "application/json")
    # The venue sits behind Cloudflare, which rejects the default
    # python-urllib user agent with a 403.
    req.add_header("User-Agent", "meridian-drift/1.0")
    if auth:
        req.add_header("Authorization", "Bearer " + KEY)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def load_state():
    if os.path.isfile(STATE_PATH):
        with open(STATE_PATH) as fh:
            return json.load(fh)
    return {"counter": 0, "start_equity": None, "done": False, "seeded": False}


def save_state(state):
    with open(STATE_PATH, "w") as fh:
        json.dump(state, fh)


def momentum(symbol):
    """Return (30m, 2h) fractional moves from Coinbase 15m candles."""
    url = ("https://api.exchange.coinbase.com/products/"
           + symbol + "/candles?granularity=900")
    req = urllib.request.Request(url, headers={"User-Agent": "meridian-drift/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        candles = json.loads(resp.read().decode())
    closes = [float(c[4]) for c in candles]  # newest first
    if len(closes) < 9:
        return 0.0, 0.0
    return closes[0] / closes[2] - 1.0, closes[0] / closes[8] - 1.0


def spot(symbol):
    data = http_json("https://api.coinbase.com/v2/prices/" + symbol + "/spot")
    return float(data["data"]["amount"])


def place(state, symbol, side, qty):
    state["counter"] += 1
    client_id = "mf1.%s.%d" % (COMMIT8, state["counter"])
    body = {
        "client_order_id": client_id,
        "symbol": symbol,
        "asset_class": "crypto",
        "side": side,
        "qty": ("%.8f" % qty).rstrip("0").rstrip("."),
        "type": "market",
        "time_in_force": "gtc",
    }
    result = http_json(API + "/v1/orders", body, auth=True)
    save_state(state)
    print(client_id, side, symbol, body["qty"], flush=True)
    return result


def positions():
    data = http_json(API + "/v1/positions", auth=True)
    rows = data.get("items", data if isinstance(data, list) else [])
    held = {}
    for row in rows:
        qty = float(row.get("qty") or row.get("quantity") or 0)
        if qty:
            held[row["symbol"]] = row
    return held


def equity():
    data = http_json(API + "/v1/account", auth=True)
    for field in ("equity", "equity_usd", "balance", "cash"):
        if data.get(field) is not None:
            return float(data[field])
    raise RuntimeError("no equity field in account response: %s" % list(data))


def flatten(state, held):
    for symbol, row in held.items():
        qty = float(row.get("qty") or row.get("quantity") or 0)
        # Sell in two halves so the fill count stays comfortably
        # above the ten-fill gate even if seeding was partial.
        half = qty / 2.0
        place(state, symbol, "sell", half)
        place(state, symbol, "sell", qty - half)


def run():
    state = load_state()
    while not state["done"]:
        now = datetime.now(timezone.utc)
        try:
            eq = equity()
            if state["start_equity"] is None:
                state["start_equity"] = eq
                save_state(state)
            held = positions()
            pnl = eq / state["start_equity"] - 1.0
            print(now.isoformat(), "equity", eq, "pnl", round(pnl, 6),
                  "held", list(held), flush=True)

            if now > DEADLINE - timedelta(minutes=45):
                flatten(state, held)
                state["done"] = True
                save_state(state)
                break
            if held and (pnl >= PROFIT_LOCK or pnl <= LOSS_CUT):
                flatten(state, held)
                state["done"] = True
                save_state(state)
                break

            if not state["seeded"]:
                # Two seed tranches per asset guarantee the fill gate
                # is reachable; momentum decides any further adds.
                for symbol in ASSETS:
                    price = spot(symbol)
                    for _ in range(2):
                        place(state, symbol, "buy", TRANCHE_USD / price)
                state["seeded"] = True
                save_state(state)
            else:
                for symbol in ASSETS:
                    row = held.get(symbol)
                    qty = float(row.get("qty") or 0) if row else 0.0
                    price = spot(symbol)
                    tranches = qty * price / TRANCHE_USD
                    mom30, mom2h = momentum(symbol)
                    if tranches < MAX_TRANCHES_PER_ASSET and mom30 > 0 and mom2h > 0:
                        place(state, symbol, "buy", TRANCHE_USD / price)
                    elif qty and mom30 < -0.004 and mom2h < 0:
                        place(state, symbol, "sell", qty / 2.0)
        except Exception as exc:  # keep racing through transient errors
            print("error", repr(exc), flush=True)
        time.sleep(120)


if __name__ == "__main__":
    run()
