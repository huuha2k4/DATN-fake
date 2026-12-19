"""Phase 2.2 financial health: separate indicators, no composite score."""
from __future__ import annotations

from statistics import median

from .foundation import MIN_BASELINE_MONTHS, Ledger, monthly_minimum, months_confidence
from .model import DataState, Indicator, Kind, Registry
from .robust import cv, theil_sen_slope

# Definitions used by the method (documented in the report, not probabilities):
VOLATILITY_BANDS = ((0.10, "ổn định"), (0.25, "dao động"), (float("inf"), "dao động mạnh"))
MIN_TREND_MONTHS, MIN_VOLATILITY_MONTHS = 4, 3


def flow_inputs(led: Ledger, bucket: str, months: list[str] | None = None) -> tuple[str, ...]:
    return tuple(f"flow.{bucket}.{m}" for m in (led.closed if months is None else months))


def add_health(reg: Registry, led: Ledger) -> None:
    n, closed = len(led.closed), led.closed
    period = led.closed_period()
    conf, basis = months_confidence(n, 3)
    if n == 0:
        for ident, label, unit in (("health.expenseIncomeRatio", "Tỷ lệ chi tiêu / thu nhập", "%"),
                                   ("health.surplusRate", "Tỷ lệ thặng dư", "%"),
                                   ("health.medianIncome", "Thu nhập tháng điển hình", "VND/month"),
                                   ("health.medianConsumption", "Chi tiêu tháng điển hình", "VND/month")):
            reg.add(Indicator(ident, Kind.DERIVED, None, unit, label, method="cần ít nhất 1 tháng đã khép lại",
                              state=DataState.INSUFFICIENT, coverage={"closedMonths": 0},
                              limits=("Chưa có tháng nào đã khép lại có dữ liệu",)))
        _balance_health(reg, led, None)
        return
    inc, con = led.series("income"), led.series("consumption")
    debt, goal = led.series("debtPayment"), led.series("goalTransfer")
    withdraw = led.series("goalWithdrawal")
    cov = {"closedMonths": n, "months": closed}
    reg.add(Indicator("health.medianIncome", Kind.DERIVED, round(median(inc)), "VND/month",
                      "Thu nhập tháng điển hình (trung vị)", period, method="median(flow.income, các tháng đã khép lại)",
                      inputs=flow_inputs(led, "income"), coverage=cov, confidence=conf, confidence_basis=basis))
    reg.add(Indicator("health.medianConsumption", Kind.DERIVED, round(median(con)), "VND/month",
                      "Chi tiêu tháng điển hình (trung vị)", period,
                      method="median(flow.consumption, các tháng đã khép lại)",
                      inputs=flow_inputs(led, "consumption"), coverage=cov, confidence=conf, confidence_basis=basis))
    total_inc = sum(inc)
    ratio_inputs = flow_inputs(led, "income") + flow_inputs(led, "consumption")
    if total_inc <= 0:
        for ident, label in (("health.expenseIncomeRatio", "Tỷ lệ chi tiêu / thu nhập"),
                             ("health.surplusRate", "Tỷ lệ thặng dư sau chi tiêu và trả nợ"),
                             ("health.goalSavingRate", "Tỷ lệ góp mục tiêu trên thu nhập")):
            reg.add(Indicator(ident, Kind.DERIVED, None, "%", label, period, method="mẫu số thu nhập = 0",
                              inputs=ratio_inputs, state=DataState.NO_DATA, coverage=cov,
                              limits=("Không ghi nhận thu nhập trong các tháng đã khép lại",)))
    else:
        reg.add(Indicator("health.expenseIncomeRatio", Kind.DERIVED, round(100 * sum(con) / total_inc, 1), "%",
                          "Tỷ lệ chi tiêu / thu nhập", period, method="Σ consumption / Σ income × 100 (tháng đã khép lại)",
                          inputs=ratio_inputs, coverage=cov, confidence=conf, confidence_basis=basis))
        surplus = total_inc - sum(con) - sum(debt)
        reg.add(Indicator("health.surplusRate", Kind.DERIVED, round(100 * surplus / total_inc, 1), "%",
                          "Tỷ lệ thặng dư sau chi tiêu và trả nợ", period,
                          method="(Σ income − Σ consumption − Σ debtPayment) / Σ income × 100",
                          inputs=ratio_inputs + flow_inputs(led, "debtPayment"), coverage=cov, confidence=conf,
                          confidence_basis=basis,
                          limits=("Thặng dư trên sổ sách, không phải khoản tiết kiệm được bảo đảm",)))
        reg.add(Indicator("health.goalSavingRate", Kind.DERIVED, round(100 * (sum(goal) - sum(withdraw)) / total_inc, 1),
                          "%", "Tỷ lệ góp mục tiêu ròng trên thu nhập", period,
                          method="(Σ goalTransfer − Σ goalWithdrawal) / Σ income × 100",
                          inputs=flow_inputs(led, "income") + flow_inputs(led, "goalTransfer"), coverage=cov,
                          confidence=conf, confidence_basis=basis))
    for bucket, label in (("income", "Xu hướng thu nhập"), ("consumption", "Xu hướng chi tiêu")):
        series = led.series(bucket)
        if n < MIN_TREND_MONTHS:
            reg.add(Indicator(f"trend.{bucket}", Kind.TREND, None, "VND/month", label,
                              method=f"Theil–Sen, cần ≥ {MIN_TREND_MONTHS} tháng đã khép lại",
                              state=DataState.INSUFFICIENT, coverage=cov))
            continue
        slope = theil_sen_slope(series)
        prev = median(series[:-1])
        reg.add(Indicator(f"trend.{bucket}", Kind.TREND, round(slope), "VND/month", label + " (thay đổi mỗi tháng)",
                          period, method="Theil–Sen: trung vị độ dốc từng cặp tháng đã khép lại",
                          inputs=flow_inputs(led, bucket), coverage=cov, confidence=conf, confidence_basis=basis,
                          details={"periods": closed, "series": [round(v) for v in series],
                                   "latest": {"month": closed[-1], "value": round(series[-1]),
                                              "vsMedianOfPrevious": round(series[-1] - prev),
                                              "previousMedian": round(prev)}},
                          limits=(f"Dựa trên {n} tháng; chưa tách mùa vụ (cần ≥ 13 tháng)",)))
    if n < MIN_VOLATILITY_MONTHS:
        reg.add(Indicator("health.incomeVolatility", Kind.DERIVED, None, "ratio", "Độ dao động thu nhập",
                          method=f"hệ số biến thiên, cần ≥ {MIN_VOLATILITY_MONTHS} tháng", state=DataState.INSUFFICIENT,
                          coverage=cov))
    else:
        value = cv(inc)
        if value is None:
            reg.add(Indicator("health.incomeVolatility", Kind.DERIVED, None, "ratio", "Độ dao động thu nhập",
                              method="hệ số biến thiên; thu nhập trung bình ≤ 0", inputs=flow_inputs(led, "income"),
                              state=DataState.NO_DATA, coverage=cov))
        else:
            band = next(name for limit, name in VOLATILITY_BANDS if value < limit)
            reg.add(Indicator("health.incomeVolatility", Kind.DERIVED, round(value, 3), "ratio",
                              "Độ dao động thu nhập (hệ số biến thiên)", period,
                              method="độ lệch chuẩn mẫu / trung bình của flow.income; dải: <0,10 ổn định, <0,25 dao động",
                              inputs=flow_inputs(led, "income"), coverage=cov, confidence=conf, confidence_basis=basis,
                              details={"band": band, "min": round(min(inc)), "max": round(max(inc))}))
    _balance_health(reg, led, period)


def essential_monthly(led: Ledger) -> tuple[float | None, dict]:
    """Median essential consumption over closed months + contractual monthly debt minimums."""
    if not led.closed:
        return None, {}
    debt_min, unknown = 0.0, []
    for d in led.debts:
        if d.get("status") in ("ACTIVE", "OVERDUE") and d["debtType"] == "BORROWING":
            value = monthly_minimum(d)
            if value is None:
                unknown.append(str(d["id"]))
            else:
                debt_min += value
    # Repayments recorded as ordinary expenses in the "Trả nợ" category would be counted a second time next to
    # the contractual minimum, so they leave the essential median whenever a minimum is counted.
    skip = led.debt_category_ids() if debt_min > 0 else set()
    per_month = []
    for m in led.closed:
        per_month.append(sum(c["months"].get(m, {}).get("amount", 0.0) for cid, c in led.categories.items()
                             if c.get("essential") and cid not in skip))
    return median(per_month) + debt_min, {"essentialMedian": round(median(per_month)), "debtMinimum": round(debt_min),
                                          "debtsWithoutPlan": unknown,
                                          "debtCategoryExcluded": bool(skip & set(led.categories))}


def _balance_health(reg: Registry, led: Ledger, period: dict | None) -> None:
    asof = {"asOf": led.today.isoformat()}
    liquid = reg.value("balance.liquid")
    con = reg.value("health.medianConsumption")
    representative = len(led.closed) >= MIN_BASELINE_MONTHS
    if con and representative:
        reg.add(Indicator("health.liquidityMonths", Kind.DERIVED, round(liquid / con, 1), "months",
                          "Số tháng chi tiêu điển hình mà tiền thanh khoản trang trải được", asof,
                          method="balance.liquid / health.medianConsumption",
                          inputs=("balance.liquid", "health.medianConsumption"),
                          limits=("Giả định không có thu nhập và chi tiêu giữ mức trung vị",)))
    else:
        reg.add(Indicator("health.liquidityMonths", Kind.DERIVED, None, "months", "Số tháng thanh khoản",
                          method="balance.liquid / health.medianConsumption", inputs=("balance.liquid",),
                          state=DataState.INSUFFICIENT if not representative else DataState.NO_DATA))
    essential, parts = essential_monthly(led)
    if essential:
        state = DataState.PARTIAL if parts["debtsWithoutPlan"] else DataState.OK
        cov = {"missing": [f"{len(parts['debtsWithoutPlan'])} khoản nợ không có lịch trả tối thiểu"]} if parts[
            "debtsWithoutPlan"] else {}
        reg.add(Indicator("health.essentialMonthly", Kind.DERIVED, round(essential), "VND/month",
                          "Chi thiết yếu + nghĩa vụ nợ tối thiểu mỗi tháng", period,
                          method="median(chi danh mục thiết yếu, tháng đã khép lại) + Σ trả nợ tối thiểu quy theo tháng",
                          inputs=("health.medianConsumption", "debt.borrowingRemaining"), details=parts, state=state,
                          coverage=cov))
    if essential and representative:
        reg.add(Indicator("health.incomeLossRunway", Kind.DERIVED, round(liquid / essential, 1), "months",
                          "Số tháng trụ được nếu mất thu nhập (chỉ chi thiết yếu và trả nợ tối thiểu)", asof,
                          method="balance.liquid / health.essentialMonthly",
                          inputs=("balance.liquid", "health.essentialMonthly"), state=state, coverage=cov,
                          limits=("Giả định cắt hết chi tiêu không thiết yếu",
                                  "Không tính tiền đã góp mục tiêu và khoản cho vay")))
    else:
        reg.add(Indicator("health.incomeLossRunway", Kind.DERIVED, None, "months", "Số tháng trụ được nếu mất thu nhập",
                          method="balance.liquid / health.essentialMonthly", inputs=("balance.liquid",),
                          state=DataState.INSUFFICIENT if not led.closed else DataState.NO_DATA,
                          limits=("Thiếu mức chi thiết yếu có đủ lịch sử đại diện",)))
    if essential and representative:
        low, high = 3 * essential, 6 * essential
        reg.add(Indicator("rec.emergencyFund", Kind.RECOMMENDATION_INPUT, {"low": round(low), "high": round(high)}, "list",
                          "Mức quỹ dự phòng tham khảo (3–6 tháng chi thiết yếu)", asof,
                          method="3 × và 6 × health.essentialMonthly", inputs=("health.essentialMonthly", "balance.liquid"),
                          details={"feasibility": "so với tiền thanh khoản hiện có",
                                   "capacity": {"liquid": round(liquid), "gapToLow": round(max(low - liquid, 0)),
                                                "gapToHigh": round(max(high - liquid, 0))},
                                   "conditions": "quy ước thực hành tham khảo, không phải quy định"},
                          limits=("Chi thiết yếu theo cờ is_essential của danh mục",)))
    goals = [g for g in led.goals if g.get("status") == "IN_PROGRESS"]
    target = sum(float(g["targetAmount"] or 0) for g in goals)
    if target > 0:
        reg.add(Indicator("health.goalCoverage", Kind.DERIVED, round(100 * reg.value("goal.savedRecorded") / target, 1),
                          "%", "Mức hoàn thành các mục tiêu đang thực hiện", asof,
                          method="goal.savedRecorded / Σ targetAmount × 100", inputs=("goal.savedRecorded",),
                          details={"goals": len(goals), "target": round(target)}))
    else:
        reg.add(Indicator("health.goalCoverage", Kind.DERIVED, None, "%", "Mức hoàn thành mục tiêu",
                          method="goal.savedRecorded / Σ targetAmount", inputs=("goal.savedRecorded",),
                          state=DataState.NO_DATA, limits=("Không có mục tiêu đang thực hiện",)))
    income = reg.value("health.medianIncome")
    debt_min = parts.get("debtMinimum") if parts else None
    if income and debt_min is not None:
        reg.add(Indicator("health.debtServiceRatio", Kind.DERIVED, round(100 * debt_min / income, 1), "%",
                          "Nghĩa vụ trả nợ tối thiểu / thu nhập điển hình", period,
                          method="Σ trả nợ tối thiểu quy theo tháng / health.medianIncome × 100",
                          inputs=("health.medianIncome", "debt.borrowingRemaining"),
                          state=DataState.PARTIAL if parts["debtsWithoutPlan"] else DataState.OK,
                          coverage={"missing": ["nợ không có lịch trả tối thiểu"]} if parts["debtsWithoutPlan"] else {}))
