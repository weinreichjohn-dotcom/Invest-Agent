"""Kør én handelscyklus:  python -m agent.main [--dry-run]
Kør den fx én gang om dagen via cron/scheduler."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

from .config import Config
from .risk import Order, RiskManager
from .strategy import STRATEGIES, target_weights


def log(cfg: Config, event: dict):
    os.makedirs(cfg.log_dir, exist_ok=True)
    event["ts"] = datetime.now(timezone.utc).isoformat()
    with open(os.path.join(cfg.log_dir, "decisions.jsonl"), "a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def load_peak(cfg: Config) -> float:
    try:
        return json.load(open(cfg.state_file))["peak_equity"]
    except (FileNotFoundError, KeyError):
        return 0.0


def save_peak(cfg: Config, peak: float):
    os.makedirs(cfg.log_dir, exist_ok=True)
    json.dump({"peak_equity": peak}, open(cfg.state_file, "w"))


def build_orders(weights: dict[str, float], equity: float, positions: dict[str, float]) -> list[Order]:
    orders = []
    for sym, w in weights.items():
        diff = w * equity - positions.get(sym, 0.0)
        orders.append(Order(sym, "buy" if diff > 0 else "sell", abs(diff)))
    return orders


def run(dry_run: bool = False):
    from .broker import Broker  # importeres her så tests ikke kræver netværk
    cfg = Config()
    broker = Broker(cfg)
    if not broker.market_open() and not dry_run:
        print("Markedet er lukket.")
        return
    acct = broker.snapshot(load_peak(cfg))
    save_peak(cfg, acct.peak_equity)

    hist = broker.history(cfg.universe)
    weights = target_weights(hist, cfg.active_strategy)
    shadow = {n: target_weights(hist, n) for n in STRATEGIES if n != cfg.active_strategy}
    wanted = build_orders(weights, acct.equity, acct.positions)

    approved, notes = RiskManager(cfg.risk).filter(wanted, acct)
    log(cfg, {"equity": acct.equity, "strategy": cfg.active_strategy, "weights": weights, "shadow_weights": shadow, "approved": [o.__dict__ for o in approved],
              "risk_notes": notes, "dry_run": dry_run})
    for n in notes:
        print("RISK:", n)
    results = []
    for o in approved:
        label = "CLOSE" if o.close else o.side.upper()
        print(("[DRY] " if dry_run else "") + f"{label} {o.symbol} ${o.notional}")
        if dry_run:
            continue
        try:  # én afvist ordre må ikke stoppe resten
            broker.submit(o)
            results.append({"symbol": o.symbol, "side": o.side, "ok": True})
        except Exception as e:  # noqa: BLE001
            print(f"FEJL {o.symbol}: {e}")
            results.append({"symbol": o.symbol, "side": o.side, "ok": False, "error": str(e)[:300]})
    if not dry_run:
        log(cfg, {"event": "submit_results", "results": results})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Beregn og log, men send ingen ordrer")
    run(ap.parse_args().dry_run)
