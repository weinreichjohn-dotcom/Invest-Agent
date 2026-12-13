"""Alle indstillinger ét sted. Risikogrænserne er bevidst konservative."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class RiskLimits:
    max_position_pct: float = 0.20      # maks. 20 % af kontoen i ét papir
    max_total_exposure_pct: float = 0.90  # mindst 10 % kontanter
    max_order_value_pct: float = 0.10   # maks. 10 % af kontoen pr. enkelt ordre
    max_daily_loss_pct: float = 0.03    # stop al handel hvis dagens tab > 3 %
    max_drawdown_pct: float = 0.15      # kill switch hvis kontoen er -15 % fra toppen
    max_orders_per_run: int = 10        # beskytter mod loops/bugs
    min_order_value: float = 50.0       # ignorér småjusteringer


@dataclass(frozen=True)
class Config:
    api_key: str = field(default_factory=lambda: os.getenv("ALPACA_API_KEY", ""))
    secret_key: str = field(default_factory=lambda: os.getenv("ALPACA_SECRET_KEY", ""))
    # Hårdkodet til paper. Live-handel kræver at du bevidst ændrer koden.
    paper: bool = True
    universe: tuple = ("SPY", "QQQ", "VTI", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "VNQ")
    active_strategy: str = "sma"  # den der handler; de andre køres som skygge (kun logget)
    risk: RiskLimits = field(default_factory=RiskLimits)
    log_dir: str = "logs"
    state_file: str = "logs/state.json"
