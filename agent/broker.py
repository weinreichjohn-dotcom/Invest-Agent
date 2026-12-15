"""Tynd wrapper om Alpaca. Al netværkskode bor her, så resten kan testes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
from alpaca.data.enums import DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from .config import Config
from .risk import AccountSnapshot, Order


class Broker:
    def __init__(self, cfg: Config):
        if not cfg.paper:
            raise RuntimeError("Live-handel er slået fra i denne version.")
        if not cfg.api_key or not cfg.secret_key:
            raise RuntimeError("Mangler ALPACA_API_KEY / ALPACA_SECRET_KEY i .env")
        self.trading = TradingClient(cfg.api_key, cfg.secret_key, paper=True)
        self.data = StockHistoricalDataClient(cfg.api_key, cfg.secret_key)

    def market_open(self) -> bool:
        return self.trading.get_clock().is_open

    def snapshot(self, peak_equity: float) -> AccountSnapshot:
        a = self.trading.get_account()
        equity = float(a.equity)
        positions = {p.symbol: float(p.market_value) for p in self.trading.get_all_positions()}
        return AccountSnapshot(equity, float(a.last_equity), max(peak_equity, equity), positions)

    def history(self, symbols, days: int = 400) -> dict[str, pd.Series]:
        start = datetime.now(timezone.utc) - timedelta(days=days)
        req = StockBarsRequest(symbol_or_symbols=list(symbols), timeframe=TimeFrame.Day,
                               start=start, feed=DataFeed.IEX)
        df = self.data.get_stock_bars(req).df
        return {s: df.xs(s, level="symbol")["close"] for s in symbols if s in df.index.get_level_values("symbol")}

    def submit(self, o: Order):
        if o.close:
            return self.trading.close_position(o.symbol)
        return self.trading.submit_order(MarketOrderRequest(
            symbol=o.symbol, notional=o.notional,
            side=OrderSide.BUY if o.side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY))
