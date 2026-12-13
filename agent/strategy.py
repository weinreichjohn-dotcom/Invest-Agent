"""Dual momentum med volatilitets-mål.

1. Rangér ETF'erne efter gennemsnitlig momentum (3/6/12 mdr.).
2. Behold kun de top N, hvis momentum er positivt (absolut filter – ellers kontanter).
3. Vægt omvendt efter volatilitet (mindre risiko-koncentration).
4. Skalér ned, så porteføljens forventede volatilitet ≤ mål.
Genvurderes ca. månedligt. Ingen garanti for profit – se backtest.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_HISTORY = 253


def dual_momentum(px: pd.DataFrame, top_n=3, vol_target=0.10, cap=0.20) -> pd.Series:
    lb = [63, 126, 252]
    mom = sum(px.iloc[-1] / px.iloc[-l - 1] - 1 for l in lb) / len(lb)
    chosen = mom[mom > 0].nlargest(top_n).index
    if len(chosen) == 0:
        return pd.Series(0.0, index=px.columns)
    rets = px[chosen].pct_change().iloc[-63:]
    iv = 1 / rets.std()
    w = (iv / iv.sum()).clip(upper=cap)
    port_vol = float((rets * w).sum(axis=1).std() * np.sqrt(252))
    scale = min(1.0, vol_target / port_vol) if port_vol > 0 else 1.0
    out = pd.Series(0.0, index=px.columns)
    out[chosen] = w * scale * 0.95
    return out


SMA_SYMBOLS = ("SPY", "QQQ", "VTI", "IWM", "EFA", "TLT", "GLD")  # som oprindeligt


def sma_equal(px: pd.DataFrame, fast=50, slow=200, cap=0.2) -> pd.Series:
    """Hold et papir hvis SMA50 > SMA200; ens vægt, 10 % kontanter, loft pr. papir."""
    px = px[[c for c in SMA_SYMBOLS if c in px.columns]]
    on = px.rolling(fast).mean().iloc[-1] > px.rolling(slow).mean().iloc[-1]
    n = on.sum()
    if n == 0:
        return pd.Series(0.0, index=px.columns)
    return (on / n * 0.9).clip(upper=cap)


STRATEGIES = {"sma": sma_equal, "dual_momentum": dual_momentum}


def target_weights(prices: dict[str, pd.Series], name: str = "sma") -> dict[str, float]:
    """prices: symbol -> daglige lukkekurser. Returnerer symbol -> målvægt for én strategi."""
    df = pd.DataFrame(prices).ffill().dropna()
    if len(df) < MIN_HISTORY:
        return {s: 0.0 for s in prices}
    return STRATEGIES[name](df).reindex(list(prices)).fillna(0.0).to_dict()
