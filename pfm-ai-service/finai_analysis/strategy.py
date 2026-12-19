"""Phase 2.5 saving options, debt strategies, goal feasibility and allocation."""
from __future__ import annotations

from datetime import date, timedelta
from statistics import median

from .foundation import DAYS_PER_MONTH, Ledger, as_date, monthly_minimum, num
from .health import flow_inputs
from .model import DataState, Indicator, Kind, Registry

PRIORITY = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
MAX_MONTHS = 600


def free_cashflow(led: Ledger) -> list[float]:
    """income − consumption − debt payments per closed month: money left before any saving."""
    return [led.flows[m]["income"] - led.flows[m]["consumption"] - led.flows[m]["debtPayment"] for m in led.closed]


def add_saving(reg: Registry, led: Ledger, sim_fn) -> dict | None:
    n = len(led.closed)
    if n < 3:
        reg.add(Indicator("rec.saving", Kind.RECOMMENDATION_INPUT, None, "list", "Phương án tiết kiệm",
                          method="cần ≥ 3 tháng đã khép lại", state=DataState.INSUFFICIENT, coverage={"closedMonths": n}))
        return None
    fcf = free_cashflow(led)
    saved = [led.flows[m]["goalTransfer"] - led.flows[m]["goalWithdrawal"] + led.flows[m]["savingsUnlinked"]
             for m in led.closed]
    spend_cut = (reg.get("rec.spendingOptions").details["capacity"]["totalMonthlySaving"]
                 if reg.ok("rec.spendingOptions") else 0)
    options = {
        "conservative": (max(0.0, min(fcf)), "min(dòng tiền tự do các tháng)", "đạt được ở tháng thấp nhất"),
        "balanced": (max(0.0, median(fcf)), "median(dòng tiền tự do các tháng)", "đạt được ở ít nhất một nửa số tháng"),
        "accelerated": (max(0.0, median(fcf)) + spend_cut, "median(dòng tiền tự do) + Σ phương án đưa chi linh hoạt về trung vị",
                        "cần thực hiện các phương án điều chỉnh chi tiêu"),
    }
    out = []
    for name, (amount, formula, condition) in options.items():
        months_ok = sum(1 for v in fcf if v >= amount)
        check = sim_fn(amount) if amount > 0 else None
        out.append({"option": name, "monthly": round(amount), "formula": formula, "condition": condition,
                    "achievedMonths": f"{months_ok}/{n}",
                    "keepsBalancePositive90d": None if check is None else check["min"] >= 0,
                    "min90d": None if check is None else round(check["min"]),
                    "impact": {"3": round(3 * amount), "6": round(6 * amount), "12": round(12 * amount)}})
    reg.add(Indicator("rec.saving", Kind.RECOMMENDATION_INPUT, out, "list", "Ba phương án tiết kiệm hằng tháng",
                      led.closed_period(), method="dòng tiền tự do = thu nhập − chi tiêu − trả nợ, theo từng tháng đã khép lại",
                      inputs=flow_inputs(led, "income") + flow_inputs(led, "consumption") + flow_inputs(led, "debtPayment"),
                      details={"feasibility": "đối chiếu số tháng đã đạt và đường số dư dự kiến 90 ngày",
                               "capacity": {"freeCashflow": [round(v) for v in fcf], "currentlySaving": [round(v) for v in saved],
                                            "spendingAdjustment": spend_cut}},
                      limits=("Thặng dư thu − chi không phải khoản tiết kiệm được bảo đảm",
                              "Dòng tiền tự do đã gồm phần đang góp mục tiêu/đầu tư")))
    # Goal contributions are not consumption: the balanced free cashflow already contains what the user moves into
    # goals/savings. Split it so a recommendation never counts the same money as both "already saved" and "new".
    balanced = max(0.0, median(fcf))
    reserved = max(0.0, median(saved))
    additional = max(0.0, balanced - reserved)
    reg.add(Indicator("saving.additional", Kind.DERIVED, round(additional), "VND/month",
                      "Khả năng tiết kiệm thêm ngoài phần đang để dành", led.closed_period(),
                      method="max(0, median(dòng tiền tự do) − median(góp mục tiêu − rút mục tiêu + tiết kiệm/đầu tư))",
                      inputs=("rec.saving",),
                      details={"availableMonthly": round(balanced), "reservedMonthly": round(reserved),
                               "additionalMonthly": round(additional)},
                      limits=("Phần đang để dành là trung vị các tháng đã khép lại, không phải cam kết",)))
    return {**{o["option"]: o["monthly"] for o in out}, "reserved": round(reserved), "additional": round(additional)}


# ---------------------------------------------------------------- debts

def debt_names(led: Ledger) -> dict[str, str]:
    """A readable name per debt from its own schedule title ("Trả nợ: Vay mua xe" → "Vay mua xe")."""
    names: dict[str, str] = {}
    for o in led.debt_occurrences:
        title = str(o.get("title") or "")
        name = title.split(":", 1)[1].strip() if ":" in title else title.strip()
        if name:
            names.setdefault(str(o["debtId"]), name[:60])
    return names


def _debts(led: Ledger) -> list[dict]:
    out = []
    names = debt_names(led)
    for d in led.debts:
        if d["debtType"] != "BORROWING" or d.get("status") not in ("ACTIVE", "OVERDUE") or not d.get("remaining"):
            continue
        rate = num(d.get("interestRate"))
        itype = d.get("interestType")
        overdue = d.get("status") == "OVERDUE" or any(
            str(o["debtId"]) == str(d["id"]) and o["status"] == "OVERDUE" for o in led.debt_occurrences)
        due = as_date(d.get("dueDate"))
        minimum = monthly_minimum(d)
        derived_min = None
        if minimum is None and due:
            months = max(1.0, (due - led.today).days / DAYS_PER_MONTH)
            derived_min = float(d["remaining"]) / months
        out.append({"id": str(d["id"]), "name": names.get(str(d["id"]), f"Khoản vay {len(out) + 1}"),
                    "remaining": float(d["remaining"]), "rate": rate, "interestType": itype,
                    "statusOverdue": d.get("status") == "OVERDUE",
                    "rateKnown": itype == "NONE" or (rate is not None and itype in ("FIXED", "VARIABLE", None)),
                    "minimum": minimum, "derivedMinimum": derived_min, "overdue": overdue, "dueDate": due,
                    "nextPaymentDate": as_date(d.get("nextPaymentDate")), "frequency": d.get("paymentFrequency")})
    return out


def _monthly_rate(debt: dict) -> float:
    if debt["interestType"] == "NONE" or not debt["rate"]:
        return 0.0
    return debt["rate"] / 100 / 12  # DebtService: remaining × annualRate / periodsPerYear (MONTHLY)


def simulate_debts(debts: list[dict], order: list[str], extra: float) -> dict:
    """Monthly payoff: interest, then each debt's minimum, then `extra` (plus freed minimums) in `order`."""
    bal = {d["id"]: d["remaining"] for d in debts}
    pay_min = {d["id"]: d["minimum"] if d["minimum"] is not None else (d["derivedMinimum"] or 0.0) for d in debts}
    budget = sum(pay_min.values()) + extra
    interest, finish, month = 0.0, {}, 0
    if budget <= 0:
        return {"months": None, "interest": None, "finish": {}, "reason": "không có khoản trả hằng tháng"}
    while any(v > 0.5 for v in bal.values()) and month < MAX_MONTHS:
        month += 1
        for d in debts:
            if bal[d["id"]] > 0:
                accrued = bal[d["id"]] * _monthly_rate(d)
                bal[d["id"]] += accrued
                interest += accrued
        left = budget
        for d in debts:
            pay = min(pay_min[d["id"]], bal[d["id"]], left)
            bal[d["id"]] -= pay
            left -= pay
        for ident in order:
            if left <= 0:
                break
            pay = min(bal[ident], left)
            bal[ident] -= pay
            left -= pay
        for ident, value in bal.items():
            if value <= 0.5 and ident not in finish:
                finish[ident] = month
    if month >= MAX_MONTHS and any(v > 0.5 for v in bal.values()):
        return {"months": None, "interest": round(interest), "finish": finish,
                "reason": "khoản trả hằng tháng không đủ để hết nợ (lãi ≥ khoản trả)"}
    return {"months": month, "interest": round(interest), "finish": finish}


def add_debt(reg: Registry, led: Ledger, extra: float, alternative: float | None = None) -> None:
    """extra: what the single allocation plan (goal.plan) leaves for debt; alternative: the whole balanced
    capacity, shown as an either/or option, never added to the goal allocation."""
    debts = _debts(led)
    asof = {"asOf": led.today.isoformat()}
    if not debts:
        reg.add(Indicator("debt.strategy", Kind.RECOMMENDATION_INPUT, None, "list", "So sánh chiến lược trả nợ",
                          method="không có khoản nợ phải trả đang mở", state=DataState.NO_DATA))
        return
    for d in debts:
        reg.add(Indicator(f"debt.{d['id']}", Kind.FACT, round(d["remaining"]), "VND", f"Dư nợ còn lại: {d['name']}", asof,
                          source=("analysis.debts", "analysis.debtOccurrences"),
                          details={"name": d["name"], "interestRate": d["rate"], "interestType": d["interestType"],
                                   "paymentFrequency": d["frequency"], "monthlyMinimum": round(d["minimum"]) if d["minimum"] else None,
                                   "overdue": d["overdue"], "dueDate": d["dueDate"].isoformat() if d["dueDate"] else None,
                                   "nextPaymentDate": d["nextPaymentDate"].isoformat() if d["nextPaymentDate"] else None}))
    unknown_rate = [d["id"] for d in debts if not d["rateKnown"]]
    no_plan = [d["id"] for d in debts if d["minimum"] is None and d["derivedMinimum"] is None]
    orders = {
        "overdueFirst": sorted(debts, key=lambda d: (not d["overdue"], d["dueDate"] or date.max)),
        "avalanche": sorted(debts, key=lambda d: (not d["rateKnown"], -(d["rate"] or 0))),
        "snowball": sorted(debts, key=lambda d: d["remaining"]),
    }
    results = {"minimumOnly": simulate_debts(debts, [], 0.0)}
    for name, ordered in orders.items():
        results[name] = {**simulate_debts(debts, [d["id"] for d in ordered], extra), "order": [d["id"] for d in ordered]}
    if alternative and alternative > extra:
        results["alternativeAllCapacity"] = {
            "extraMonthly": round(alternative),
            "note": "thay thế cho goal.plan: dùng toàn bộ khả năng cân bằng để trả nợ, mục tiêu không được góp",
            **{name: simulate_debts(debts, [d["id"] for d in ordered], alternative) for name, ordered in orders.items()}}
    liquid_left = reg.value("liquid.afterObligations30")
    early = []
    for d in debts:
        alone = simulate_debts([d], [], 0.0)
        early.append({"debtId": d["id"], "name": d["name"], "payNow": round(d["remaining"]),
                      "interestAvoided": alone["interest"] if d["rateKnown"] else None,
                      "liquidAfter": round(liquid_left - d["remaining"]) if liquid_left is not None else None,
                      "feasible": liquid_left is not None and liquid_left - d["remaining"] >= 0})
    state = DataState.PARTIAL if unknown_rate or no_plan else DataState.OK
    missing = ([f"{len(unknown_rate)} khoản nợ chưa ghi lãi suất"] if unknown_rate else []) + (
        [f"{len(no_plan)} khoản nợ không có lịch trả và hạn trả"] if no_plan else [])
    reg.add(Indicator("debt.strategy", Kind.RECOMMENDATION_INPUT, results, "list",
                      "So sánh chiến lược trả nợ (ưu tiên quá hạn, lãi cao trước, dư nợ nhỏ trước)", asof,
                      method="mô phỏng theo tháng: cộng lãi, trả tối thiểu, dồn phần thêm theo thứ tự chiến lược",
                      inputs=tuple(f"debt.{d['id']}" for d in debts) + (("rec.saving",) if "rec.saving" in reg else ()),
                      state=state, coverage={"missing": missing} if missing else {},
                      details={"feasibility": "phần trả thêm là phần còn lại sau goal.plan (một kế hoạch phân bổ duy nhất)",
                               "capacity": {"extraMonthly": round(extra)}, "earlyPayoff": early,
                               "interestMethod": "dư nợ × lãi năm / 12 mỗi tháng (như lịch trả của DebtService)"},
                      limits=("Không giả định lãi suất, phí hay điều khoản chưa được ghi",
                              "Lãi thả nổi được giữ nguyên mức hiện tại",
                              "Khoản nợ không có lịch trả dùng mức cần trả đều tới hạn (suy ra, không phải điều khoản)")))
    # A missed instalment is in obligations.overdue (risk.obligations.overdue); this risk is a debt whose
    # status itself is OVERDUE (past its due date as a whole), so its full remaining is due.
    overdue = [d for d in debts if d["statusOverdue"]]
    if overdue:
        reg.add(Indicator("risk.debt.overdue", Kind.RISK, round(sum(d["remaining"] for d in overdue)), "VND",
                          "Khoản nợ đã quá hạn toàn bộ", asof, method="Σ dư nợ các khoản có trạng thái OVERDUE",
                          inputs=tuple(f"debt.{d['id']}" for d in overdue), priority=1,
                          details={"trigger": "trạng thái nợ OVERDUE", "debts": [d["id"] for d in overdue]}))


# ---------------------------------------------------------------- goals

def _months_until(today: date, target: date) -> float:
    return (target - today).days / DAYS_PER_MONTH


def add_goals(reg: Registry, led: Ledger, capacity: float | None) -> float:
    """One allocation of the balanced capacity: overdue obligations, then goals (priority, then nearest
    deadline), then the remainder (returned) for extra debt payment or reserve. Nothing is allocated twice."""
    goals = [g for g in led.goals if g.get("status") == "IN_PROGRESS"]
    asof = {"asOf": led.today.isoformat()}
    overdue = reg.value("obligations.overdue") or 0
    # A completed goal needs nothing more; it is still a fact the user may ask about ("mục tiêu du lịch bị ảnh
    # hưởng gì?"), so it is recorded with its own name and status, outside the allocation.
    for g in led.goals:
        if g.get("status") != "ACHIEVED":
            continue
        saved = float(g.get("currentAmount") or 0)
        target = float(g.get("targetAmount") or 0)
        reg.add(Indicator(f"goal.{g['id']}", Kind.FACT, round(saved), "VND",
                          f"Số đã góp cho mục tiêu đã hoàn thành {g['name']}", asof,
                          source=("analysis.goals",),
                          details={"goalId": str(g["id"]), "name": g["name"], "status": "ACHIEVED",
                                   "saved": round(saved), "target": round(target), "remaining": 0,
                                   "targetDate": g.get("targetDate")},
                          limits=("Mục tiêu đã hoàn thành không nhận phân bổ khả năng tiết kiệm",)))
    if not goals:
        reg.add(Indicator("goal.plan", Kind.RECOMMENDATION_INPUT, None, "list", "Khả thi mục tiêu",
                          method="không có mục tiêu đang thực hiện", state=DataState.NO_DATA))
        return max(0.0, (capacity or 0.0) - overdue)
    recent = led.closed[-3:]
    rows = []
    for g in goals:
        gid = str(g["id"])
        remaining = max(float(g["targetAmount"] or 0) - float(g["currentAmount"] or 0), 0.0)
        target = as_date(g.get("targetDate"))
        contrib = led.goal_contrib.get(gid, {})
        created = (g.get("createdDate") or "")[:7]
        life = [m for m in recent if m >= created]
        pace = sum(contrib.get(m, 0.0) for m in life) / len(life) if life else None
        row = {"goalId": gid, "name": g["name"], "priority": g.get("priority"), "remaining": round(remaining),
               "targetDate": target.isoformat() if target else None,
               "pace": round(pace) if pace is not None else None, "paceMonths": life}
        if target:
            months = _months_until(led.today, target)
            row["monthsLeft"] = round(months, 1)
            row["requiredMonthly"] = round(remaining / months) if months > 0 else None
            row["pastDue"] = months <= 0
            row["deadlineOptions"] = {f"+{k}": round(remaining / (months + k)) for k in (3, 6) if months + k > 0}
        if pace and pace > 0:
            finish = led.today + timedelta(days=round(remaining / pace * DAYS_PER_MONTH))
            row["expectedCompletion"] = finish.isoformat()
            row["onTime"] = bool(target) and finish <= target
        else:
            row["expectedCompletion"], row["onTime"] = None, False if remaining > 0 else True
        rows.append(row)
        reg.add(Indicator(f"goal.{gid}", Kind.DERIVED, row.get("requiredMonthly"), "VND/month",
                          f"Cần góp mỗi tháng cho mục tiêu {g['name']}", asof,
                          method="(target − current) / số tháng còn lại tới targetDate",
                          inputs=("goal.savedRecorded",),
                          state=DataState.OK if row.get("requiredMonthly") is not None else DataState.INSUFFICIENT,
                          details=row,
                          limits=("Tốc độ góp tính từ 3 tháng đã khép lại gần nhất",)))
    order = sorted(rows, key=lambda r: (PRIORITY.get(r["priority"], 3), r["targetDate"] or "9999"))
    left, alloc = capacity, []
    if capacity is not None:
        if overdue:
            give = min(overdue, left)
            left -= give
            alloc.append({"use": "OVERDUE_OBLIGATIONS", "allocated": round(give), "required": round(overdue),
                          "covered": give >= overdue})
        for r in order:
            need = r.get("requiredMonthly") or 0
            give = min(need, left)
            left -= give
            alloc.append({"use": "GOAL", "goalId": r["goalId"], "name": r["name"], "allocated": round(give),
                          "required": need, "covered": give >= need})
        alloc.append({"use": "DEBT_EXTRA_OR_RESERVE", "allocated": round(left)})
        assert sum(a["allocated"] for a in alloc) <= round(capacity) + len(alloc)
    reg.add(Indicator("goal.plan", Kind.RECOMMENDATION_INPUT, alloc if capacity is not None else None, "list",
                      "Phân bổ khả năng tiết kiệm cho các mục tiêu", asof,
                      method="nghĩa vụ quá hạn trước; rồi mục tiêu theo ưu tiên (HIGH→LOW), hạn gần trước, mỗi mục tiêu "
                             "tối đa mức cần góp; phần còn lại dành trả nợ thêm/dự phòng; tổng = khả năng",
                      inputs=tuple(f"goal.{r['goalId']}" for r in rows) + (("rec.saving",) if "rec.saving" in reg else ()),
                      state=DataState.OK if capacity is not None else DataState.INSUFFICIENT,
                      details={"feasibility": "mục tiêu covered=false cần dời hạn hoặc tăng khả năng tiết kiệm",
                               "capacity": {"balancedMonthly": round(capacity) if capacity is not None else None,
                                            "unallocated": round(left) if capacity is not None else None},
                               "noDoubleAllocation": True},
                      limits=("Một khoản tiền chỉ được phân bổ một lần",)))
    at_risk = [r for r in rows if r["remaining"] > 0 and (r.get("pastDue") or not r["onTime"])]
    if at_risk:
        reg.add(Indicator("risk.goals", Kind.RISK, len(at_risk), "count", "Mục tiêu có nguy cơ trễ hạn", asof,
                          method="tốc độ góp hiện tại không kịp hạn, hoặc đã quá hạn",
                          inputs=tuple(f"goal.{r['goalId']}" for r in at_risk), priority=3,
                          details={"trigger": "ngày hoàn thành dự kiến > targetDate hoặc chưa có tốc độ góp",
                                   "goals": [r["name"] for r in at_risk]}))
    return left if capacity is not None else 0.0
