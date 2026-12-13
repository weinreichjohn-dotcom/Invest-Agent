"""Simpel daglig backtest. Brug:  python -m agent.backtest"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd

from .strategy import dual_momentum, sma_equal

COST = 0.0005  # 5 bp pr. omsætning (slippage + gebyrer)


def load_prices(symbols, start="2016-01-01", cache="logs/prices.csv") -> pd.DataFrame:
    if os.path.exists(cache):
        return pd.read_csv(cache, index_col=0, parse_dates=True)
    from datetime import datetime, timezone
    from alpaca.data.enums import DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    from .config import Config
    c = Config()
    cl = StockHistoricalDataClient(c.api_key, c.secret_key)
    req = StockBarsRequest(symbol_or_symbols=list(symbols), timeframe=TimeFrame.Day,
                           start=datetime.fromisoformat(start).replace(tzinfo=timezone.utc),
                           feed=DataFeed.IEX)
    df = cl.get_stock_bars(req).df["close"].unstack("symbol")
    df.index = df.index.tz_localize(None).normalize()
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    df.to_csv(cache)
    return df


def run(prices: pd.DataFrame, weight_fn, rebalance_days=21, warmup=252) -> pd.Series:
    """weight_fn(history_df) -> Series af målvægte. Vægte bruges NÆSTE dag (ingen lookahead)."""
    rets = prices.pct_change().fillna(0)
    w = pd.Series(0.0, index=prices.columns)
    out = []
    for i in range(len(prices)):
        r = float((w * rets.iloc[i]).sum())
        if i >= warmup and (i - warmup) % rebalance_days == 0:
            new = weight_fn(prices.iloc[: i + 1]).reindex(prices.columns).fillna(0.0)
            r -= COST * float((new - w).abs().sum())
            w = new
        elif i >= warmup:  # vægte driver med kursen (resten er kontanter)
            w = w * (1 + rets.iloc[i]) / (1 + r)
        out.append(r)
    return pd.Series(out, index=prices.index).iloc[warmup:]


def stats(r: pd.Series) -> dict:
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    dd = (eq / eq.cummax() - 1).min()
    vol = r.std() * np.sqrt(252)
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    return {"CAGR": cagr, "Vol": vol, "Sharpe": (r.mean() * 252) / vol if vol else 0, "MaxDD": dd,
            "Slut": eq.iloc[-1]}


# ---------- Strategier ----------
def main():
    univ = ["SPY", "QQQ", "VTI", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "VNQ"]
    px = load_prices(univ).dropna(how="all")
    px = px.dropna(axis=1, thresh=int(len(px) * 0.9)).ffill().dropna()
    print("Data:", px.index[0].date(), "→", px.index[-1].date(), list(px.columns))
    strategies = {
        "Buy&hold SPY": lambda p: pd.Series({"SPY": 1.0}),
        "SMA50/200 (nuværende)": sma_equal,
        "Dual momentum + vol-mål (cap 20%)": dual_momentum,
    }
    res = {n: run(px, fn) for n, fn in strategies.items()}
    for n, r in res.items():
        s = stats(r)
        print(f"{n:26s} CAGR {s['CAGR']:6.1%}  Vol {s['Vol']:5.1%}  Sharpe {s['Sharpe']:4.2f}  MaxDD {s['MaxDD']:6.1%}")
    print("\nAfkast pr. kalenderår:")
    yr = pd.DataFrame({n: r.groupby(r.index.year).apply(lambda x: (1 + x).prod() - 1) for n, r in res.items()})
    print((yr * 100).round(1).to_string())


if __name__ == "__main__":
    main()
