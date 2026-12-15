from agent.config import RiskLimits
from agent.risk import AccountSnapshot, Order, RiskManager

rm = RiskManager(RiskLimits())


def snap(equity=10000, last=10000, peak=10000, pos=None):
    return AccountSnapshot(equity, last, peak, pos or {})


def test_position_cap():
    ok, _ = rm.filter([Order("SPY", "buy", 5000)], snap())
    assert ok[0].notional == 1000  # begrænset af max_order_value_pct (10 %)


def test_position_room():
    ok, _ = rm.filter([Order("SPY", "buy", 5000)], snap(pos={"SPY": 1960}))
    assert ok == []  # kun 40 plads, under min_order_value


def test_daily_loss_halts_buys_allows_sells():
    a = snap(equity=9600, last=10000, pos={"SPY": 1000})
    ok, notes = rm.filter([Order("QQQ", "buy", 500), Order("SPY", "sell", 500)], a)
    assert [o.side for o in ok] == ["sell"] and any("HALT" in n for n in notes)


def test_drawdown_kill_switch():
    assert rm.halted(snap(equity=8000, last=8000, peak=10000)) is not None


def test_max_orders():
    orders = [Order(f"S{i}", "buy", 100) for i in range(30)]
    ok, _ = rm.filter(orders, snap(equity=1_000_000, last=1_000_000, peak=1_000_000))
    assert len(ok) == 10


def test_cannot_sell_more_than_held():
    ok, _ = rm.filter([Order("SPY", "sell", 900)], snap(pos={"SPY": 300}))
    assert ok[0].notional == 300


def test_full_exit_uses_close():
    ok, _ = rm.filter([Order("QQQ", "sell", 2000.9)], snap(pos={"QQQ": 2000.0}))
    assert ok[0].close and ok[0].notional == 2000.0


def test_partial_sell_not_close():
    ok, _ = rm.filter([Order("QQQ", "sell", 500)], snap(pos={"QQQ": 2000.0}))
    assert not ok[0].close
