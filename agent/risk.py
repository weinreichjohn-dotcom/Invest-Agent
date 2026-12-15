"""Risikolag. Har det sidste ord – strategien kan ikke omgå det."""
from __future__ import annotations

from dataclasses import dataclass

from .config import RiskLimits


@dataclass
class Order:
    symbol: str
    side: str          # "buy" | "sell"
    notional: float    # beløb i USD
    close: bool = False  # luk hele positionen (undgår afrundingsfejl ved fuldt exit)


@dataclass
class AccountSnapshot:
    equity: float
    last_equity: float          # lukkekurs for forrige dag
    peak_equity: float          # højeste kendte kontoværdi
    positions: dict             # symbol -> markedsværdi


class RiskManager:
    def __init__(self, limits: RiskLimits):
        self.l = limits

    def halted(self, acct: AccountSnapshot) -> str | None:
        """Returnerer en årsag hvis al handel skal stoppes, ellers None."""
        if acct.last_equity > 0:
            day = (acct.equity - acct.last_equity) / acct.last_equity
            if day <= -self.l.max_daily_loss_pct:
                return f"Dagligt tab {day:.1%} overskrider grænsen"
        if acct.peak_equity > 0:
            dd = (acct.equity - acct.peak_equity) / acct.peak_equity
            if dd <= -self.l.max_drawdown_pct:
                return f"Drawdown {dd:.1%} overskrider grænsen (kill switch)"
        return None

    def filter(self, orders: list[Order], acct: AccountSnapshot) -> tuple[list[Order], list[str]]:
        """Skærer ordrer til eller afviser dem. Returnerer (godkendte, afvisninger)."""
        approved: list[Order] = []
        notes: list[str] = []
        eq = acct.equity

        reason = self.halted(acct)
        if reason:
            # Ved stop tillades kun salg (risikoreduktion)
            orders = [o for o in orders if o.side == "sell"]
            notes.append(f"HALT: {reason} – kun salg tilladt")

        exposure = sum(acct.positions.values())
        # Sælg først, så eksponering frigives
        for o in sorted(orders, key=lambda x: x.side != "sell"):
            if len(approved) >= self.l.max_orders_per_run:
                notes.append(f"Afvist {o.symbol}: max ordrer pr. kørsel")
                continue
            val = min(o.notional, eq * self.l.max_order_value_pct) if o.side == "buy" else o.notional
            if val < self.l.min_order_value:
                notes.append(f"Ignoreret {o.symbol}: beløb {val:.0f} for lille")
                continue
            if o.side == "buy":
                cur = acct.positions.get(o.symbol, 0.0)
                room_pos = eq * self.l.max_position_pct - cur
                room_tot = eq * self.l.max_total_exposure_pct - exposure
                val = min(val, room_pos, room_tot)
                if val < self.l.min_order_value:
                    notes.append(f"Afvist køb {o.symbol}: ingen plads inden for grænser")
                    continue
                exposure += val
            else:
                held = acct.positions.get(o.symbol, 0.0)
                val = min(val, held)
                exposure -= val
                if held > 0 and val >= held * 0.995:  # i praksis hele positionen
                    approved.append(Order(o.symbol, "sell", round(held, 2), close=True))
                    continue
            approved.append(Order(o.symbol, o.side, round(val, 2)))
        return approved, notes
