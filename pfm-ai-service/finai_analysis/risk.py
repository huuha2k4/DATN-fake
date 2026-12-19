"""Phase 2.6 risk list. Rule table (priority 1 = act first):
1 shortfall, overdue obligations, liquidity below 30-day obligations;
2 projected budget overrun, emergency fund under the 3-month guideline;
3 goals at risk, strongly irregular income;
4 unusual spending increase / unusually large transactions (statistical, not fraud), irregular income.
"""
from __future__ import annotations

from statistics import median

from .foundation import Ledger, consumption_rows
from .model import Indicator, Kind, Registry
from .robust import mad, one_off_flags, robust_gate
from .spending import cat_series

EMERGENCY_GUIDE_MONTHS = 3


def add_risks(reg: Registry, led: Ledger) -> None:
    asof = {"asOf": led.today.isoformat()}
    if reg.ok("obligations.overdue") and reg.value("obligations.overdue") > 0:
        reg.add(Indicator("risk.obligations.overdue", Kind.RISK, reg.value("obligations.overdue"), "VND",
                          "Nghĩa vụ đã quá hạn chưa thanh toán", asof, method="obligations.overdue > 0",
                          inputs=("obligations.overdue",), priority=1, details={"trigger": "có lịch chi/kỳ nợ quá hạn"}))
    if reg.ok("liquid.afterObligations30") and reg.value("liquid.afterObligations30") < 0:
        reg.add(Indicator("risk.liquidity.obligations", Kind.RISK, reg.value("liquid.afterObligations30"), "VND",
                          "Tiền thanh khoản thấp hơn nghĩa vụ 30 ngày", asof, method="liquid.afterObligations30 < 0",
                          inputs=("liquid.afterObligations30",), priority=1,
                          details={"trigger": "balance.liquid < obligations.due30"}))
    runway = reg.get("health.incomeLossRunway")
    if runway is not None and reg.ok("health.incomeLossRunway") and runway.value < EMERGENCY_GUIDE_MONTHS:
        reg.add(Indicator("risk.emergencyFund", Kind.RISK, runway.value, "months", "Quỹ dự phòng dưới mức tham khảo",
                          asof, method=f"health.incomeLossRunway < {EMERGENCY_GUIDE_MONTHS}",
                          inputs=("health.incomeLossRunway",), priority=1 if runway.value < 1 else 2,
                          details={"trigger": f"tiền thanh khoản trang trải < {EMERGENCY_GUIDE_MONTHS} tháng chi thiết yếu",
                                   "guideline": "quy ước tham khảo 3–6 tháng, không phải quy định"}))
    vol = reg.get("health.incomeVolatility")
    if vol is not None and reg.ok("health.incomeVolatility") and vol.details.get("band") != "ổn định":
        strong = vol.details["band"] == "dao động mạnh"
        reg.add(Indicator("risk.income.unstable", Kind.RISK, vol.value, "ratio", "Thu nhập không đều", vol.period,
                          method="health.incomeVolatility ≥ 0,10", inputs=("health.incomeVolatility",),
                          priority=3 if strong else 4, details={"trigger": f"hệ số biến thiên thu nhập ≥ 0,10 ({vol.details['band']})",
                                                              "min": vol.details["min"], "max": vol.details["max"]}))
    _spending_jumps(reg, led)
    _large_transactions(reg, led)


def _spending_jumps(reg: Registry, led: Ledger) -> None:
    """Latest closed month of a category vs its own earlier months (robust z on monthly totals)."""
    if len(led.closed) < 4:
        return
    last, before = led.closed[-1], led.closed[:-1]
    hits = []
    for cid, cat in led.categories.items():
        prior = cat_series(cat, before)
        latest = cat_series(cat, [last])[0]
        center, spread = median(prior), mad(prior)
        if center <= 0 or latest <= center:
            continue
        gate = robust_gate(latest, center, spread)
        if gate["statistical"]:
            hits.append({"categoryId": cid, "name": cat["name"], "latest": round(latest), "median": round(center),
                         "ratio": round(gate["ratio"], 2), "robustZ": round(gate["robustZ"], 2)})
    if hits:
        reg.add(Indicator("risk.spending.jump", Kind.RISK, len(hits), "count", f"Danh mục tăng bất thường tháng {last}",
                          led.closed_period(), method="robust gate (ratio ≥ 3 hoặc z ≥ 3,5) trên tổng tháng so với các tháng trước",
                          inputs=tuple(f"flow.consumption.{m}" for m in led.closed), priority=4,
                          details={"trigger": "tổng tháng của danh mục vượt ngưỡng robust", "categories": hits},
                          limits=("Bất thường thống kê, không phải kết luận gian lận hay lãng phí",)))


def _large_transactions(reg: Registry, led: Ledger) -> None:
    rows = consumption_rows(led)
    by_cat: dict[str, list[dict]] = {}
    for r in rows:
        by_cat.setdefault(str(r.get("categoryId")), []).append(r)
    hits = []
    for cid, items in by_cat.items():
        amounts = [r["amount"] for r in items]
        center = median(amounts) if amounts else 0.0
        for r, flagged in zip(items, one_off_flags(amounts)):
            if flagged:
                gate = robust_gate(r["amount"], center, mad(amounts))
                name = led.categories.get(cid, {}).get("name", "Chưa phân loại")
                hits.append({"date": r["date"].isoformat(), "category": name, "amount": round(r["amount"]),
                             "categoryMedian": round(center), "ratio": round(gate["ratio"], 1)})
    if hits:
        hits.sort(key=lambda h: -h["ratio"])
        reg.add(Indicator("risk.transactions.large", Kind.RISK, len(hits), "count",
                          "Giao dịch lớn bất thường so với chính danh mục",
                          {"fromDate": led.recent[0].isoformat(), "toDate": led.recent[1].isoformat()},
                          method="robust gate mức extreme (ratio ≥ 6 hoặc z ≥ 6) và không lặp lại "
                                 "(< 2 giao dịch khác cùng danh mục trong ±10%), không fit mô hình",
                          inputs=(f"flow.consumption.{led.current}",), priority=4,
                          details={"trigger": "giao dịch vượt ngưỡng extreme của danh mục", "transactions": hits[:8]},
                          limits=("Không phải gian lận; có thể là khoản mua lớn có chủ đích",)))


def ranked(reg: Registry) -> list[dict]:
    return [{"id": r.id, "label": r.label, "priority": r.priority, "value": r.value}
            for r in sorted(reg.by_kind(Kind.RISK), key=lambda r: (r.priority, r.id))]
