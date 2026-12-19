"""Phase 2.6 deterministic what-if simulator. Pure: results live only in the returned indicator."""
from __future__ import annotations

import math
from datetime import date, timedelta

from .foundation import DAYS_PER_MONTH, MIN_BASELINE_MONTHS, as_date, obligations_within
from .forecast import simulate
from .model import DataState, Indicator, Kind
from .strategy import _debts, simulate_debts

EMERGENCY_GUIDE_MONTHS = 3  # common 3–6 month emergency-fund guideline; used as a stated condition only


def _monthly(today: date, amount: float, months: int, label: str, start_offset: int = 1) -> list[dict]:
    return [{"date": today + timedelta(days=round((k + start_offset) * DAYS_PER_MONTH) - 1), "amount": amount,
             "label": label} for k in range(months)]


class Simulator:
    def __init__(self, result) -> None:
        self.r, self.reg, self.led = result, result.registry, result.ledger
        self.base_sim = result.context.get("forecast", {}).get("sim") if result.context.get("forecast") else None
        self.base = result.context.get("forecast", {}).get("base") if result.context.get("forecast") else None
        self.counter = 0

    # -- shared base state
    def state(self) -> dict:
        v = self.reg.value
        essential = v("health.essentialMonthly")
        return {"liquid": v("balance.liquid"), "monthlyIncome": v("health.medianIncome"),
                "monthlyConsumption": v("health.medianConsumption"), "essentialMonthly": essential,
                "obligations30": v("obligations.due30"),
                "freeCashflowMedian": (self.r.context.get("saving") or {}).get("balanced"),
                "min90": round(self._min(90)) if self.base_sim else None}

    def unsettled(self, ids) -> list[str]:
        """Inputs a conclusion would rest on that are missing, partial, unreconciled or insufficient."""
        out = []
        for i in ids:
            ind = self.reg.get(i)
            if ind is None or ind.state.value != "OK":
                out.append(i)
        return out

    def _min(self, days: int, extra: list[dict] = (), start: float | None = None) -> float:
        sim = simulate(self.led, self.reg.value("balance.liquid") if start is None else start, days, self.base, list(extra))
        return sim["min"]

    def _record(self, kind: str, label: str, assumptions: dict, result: dict, delta: dict, short: str, long: str,
                risks: list[str], limits: tuple[str, ...], inputs: tuple[str, ...]) -> dict:
        self.counter = sum(1 for i in self.reg if i.id.startswith("scenario.")) + 1  # unique per registry
        unsettled = sorted(set(result.get("unsettledInputs") or ()) | set(self.unsettled(inputs)))
        result = {**result, "conclusive": not unsettled, "unsettledInputs": unsettled}
        base = self.state()
        if kind == "incomeLoss" and "closedMonths" in result:
            base = {key: base[key] for key in ("liquid", "obligations30")}
        headline = result.get("headline")
        ind = Indicator(f"scenario.{kind}.{self.counter}", Kind.SCENARIO, headline, result.get("unit", "VND"),
                        label, {"fromDate": self.led.today.isoformat(),
                                "toDate": (self.led.today + timedelta(days=365)).isoformat()},
                        method=f"mô phỏng xác định: {kind}", inputs=tuple(i for i in inputs if i in self.reg),
                        details={"base": base, "assumptions": assumptions, "result": result, "delta": delta,
                                 "shortTerm": short, "longTerm": long, "risks": risks, "writesData": False},
                        limits=limits + ("Chỉ là mô phỏng, không ghi vào dữ liệu",),
                        state=DataState.INSUFFICIENT if headline is None else DataState.OK)
        self.reg.add(ind)
        return ind.to_dict()

    # -- scenarios
    def spending_change(self, monthly_delta: float, category: str | None = None) -> dict:
        """monthly_delta < 0 = spend less."""
        extra = _monthly(self.led.today, -monthly_delta, 12, "thay đổi chi tiêu")
        min90 = self._min(90, [e for e in extra if e["date"] <= self.led.today + timedelta(days=90)])
        saving = -monthly_delta
        fund = self.reg.value("rec.emergencyFund")
        balanced = (self.r.context.get("saving") or {}).get("balanced") or 0.0
        months_to_fund = None
        if fund:
            gap = max(fund["low"] - self.reg.value("balance.liquid"), 0)
            pace = balanced + saving
            months_to_fund = 0 if gap == 0 else (math.ceil(gap / pace) if pace > 0 else None)
        return self._record("spending", "Thay đổi chi tiêu", {"monthlyDelta": monthly_delta, "category": category},
                            {"headline": round(12 * saving), "monthlyEffect": round(saving), "min90": round(min90),
                             "monthsToEmergencyLow": months_to_fund},
                            {"3": round(3 * saving), "6": round(6 * saving), "12": round(12 * saving),
                             "min90": round(min90 - self._min(90)) if self.base_sim else None},
                            f"Sau 1 tháng dòng tiền thay đổi {round(saving):,} đ",
                            f"Sau 12 tháng tích lũy thay đổi {round(12 * saving):,} đ",
                            [] if saving >= 0 else ["Chi tiêu tăng làm giảm khả năng tiết kiệm"],
                            ("Giả định các khoản khác không đổi",), ("health.medianConsumption", "balance.liquid"))

    def income_change(self, monthly_delta: float) -> dict:
        extra = _monthly(self.led.today, monthly_delta, 12, "thay đổi thu nhập")
        min90 = self._min(90, [e for e in extra if e["date"] <= self.led.today + timedelta(days=90)])
        income = self.reg.value("health.medianIncome")
        return self._record("income", "Thay đổi thu nhập", {"monthlyDelta": monthly_delta},
                            {"headline": round(12 * monthly_delta), "newMonthlyIncome": round(income + monthly_delta) if income else None,
                             "min90": round(min90)},
                            {"12": round(12 * monthly_delta),
                             "min90": round(min90 - self._min(90)) if self.base_sim else None},
                            f"Số dư thấp nhất 90 ngày: {round(min90):,} đ", f"12 tháng: {round(12 * monthly_delta):,} đ",
                            ["Số dư dự kiến xuống dưới 0"] if min90 < 0 else [],
                            ("Giả định chi tiêu giữ mức nền",), ("health.medianIncome", "forecast.balance.d90"))

    def income_loss(self, months: int) -> dict:
        liquid = self.reg.value("balance.liquid")
        days = round(months * DAYS_PER_MONTH)
        end = self.led.today + timedelta(days=days)
        # A closed month is a calendar boundary, not evidence that a short history represents
        # future living costs. Keep known obligations, without treating unknown expenses as zero.
        if len(self.led.closed) < MIN_BASELINE_MONTHS:
            due = obligations_within(self.led, days)["total"]
            return self._record(
                "incomeLoss", f"Mất thu nhập {months} tháng", {"months": months, "income": 0},
                {"headline": None, "knownObligations": round(due), "endsOn": end.isoformat(),
                 "unsettledInputs": ["health.essentialMonthly", "health.medianConsumption"],
                 "closedMonths": len(self.led.closed)},
                {}, "Tách khoản đã lên lịch khỏi chi phí sinh hoạt chưa ước tính được",
                "Chưa đủ lịch sử để ước tính số dư cuối kỳ hoặc thời gian cầm cự", [],
                (f"Chỉ có {len(self.led.closed)} tháng đã khép lại có dữ liệu, chưa đủ làm mức chi đại diện",
                 "Nghĩa vụ đã ghi nhận không bao gồm tất cả chi phí sinh hoạt"),
                ("balance.liquid", "fact.scheduleOccurrences", "fact.debtOccurrences"))
        essential = self.reg.value("health.essentialMonthly")
        full = (self.reg.value("health.medianConsumption") or 0) + ((self.reg.get("health.essentialMonthly").details or {})
                                                                  .get("debtMinimum", 0) if essential else 0)
        res = {"headline": None, "unit": "VND"}
        if essential:
            res.update(headline=round(liquid - months * essential),
                       afterEssentialOnly=round(liquid - months * essential),
                       afterUsualSpending=round(liquid - months * full) if full else None,
                       essentialForPeriod=round(months * essential),
                       runwayEssential=round(liquid / essential, 1),
                       runwayUsual=round(liquid / full, 1) if full else None,
                       # What is left when the loss ends, and how long that remainder lasts from then on.
                       endsOn=end.isoformat(),
                       runwayEssentialAfter=round(max(liquid - months * essential, 0) / essential, 1),
                       runwayUsualAfter=round(max(liquid - months * full, 0) / full, 1) if full else None)
        res["goalsPaused"] = [r["name"] for r in (self.reg.value("goal.plan") or []) if r.get("use") == "GOAL"]
        risks = []
        if essential and liquid - months * essential < 0:
            risks.append(f"Không đủ tiền cho {months} tháng kể cả khi chỉ chi thiết yếu")
        return self._record("incomeLoss", f"Mất thu nhập {months} tháng", {"months": months, "income": 0},
                            res, {"balanceChange": round(-months * essential) if essential else None},
                            "Tháng đầu chỉ còn chi từ tiền thanh khoản",
                            f"Sau {months} tháng số dư còn {res.get('afterEssentialOnly')}", risks,
                            ("Không tính trợ cấp, thu nhập phụ hay vay mượn",),
                            ("balance.liquid", "health.essentialMonthly"))

    def purchase(self, amount: float, on: date | None = None, category_id: str | None = None,
                 goal_id: str | None = None) -> dict:
        on = on or self.led.today
        unsettled = self.unsettled(("balance.liquid", "obligations.due30", "networth.value", "health.essentialMonthly",
                                    "rec.saving"))
        liquid = self.reg.value("balance.liquid")
        essential = self.reg.value("health.essentialMonthly")
        balanced = (self.r.context.get("saving") or {}).get("balanced")
        min90 = self._min(90, [{"date": on, "amount": -amount, "label": "mua sắm"}])
        after = liquid - amount
        due30 = self.reg.value("obligations.due30")
        reserve_after = after / essential if essential and len(self.led.closed) >= MIN_BASELINE_MONTHS else None
        budget_left = None
        if category_id:
            for b in self.led.budgets:
                if as_date(b["startDate"]) <= on <= as_date(b["endDate"]):
                    for item in b.get("categoryLimits") or ():
                        if str(item.get("categoryId")) == str(category_id):
                            budget_left = round(float(item["totalAmount"]) - float(item["spentAmount"]) - amount)
        months_to_save = math.ceil(amount / balanced) if balanced else None
        options = {"buyNow": {"min90": round(min90), "reserveMonthsAfter": round(reserve_after, 1) if reserve_after is not None else None,
                              # no yes/no verdict while a decisive input is missing or partial
                              "ok": None if unsettled else min90 >= 0 and (reserve_after or 0) >= EMERGENCY_GUIDE_MONTHS},
                   "delay": {"months": months_to_save, "basis": "số tháng để khả năng tiết kiệm cân bằng bù đủ khoản chi"},
                   "saveFirst": {"monthly": round(amount / months_to_save) if months_to_save else None,
                                 "months": months_to_save}}
        risks = []
        if min90 < 0:
            risks.append("Số dư dự kiến xuống dưới 0 trong 90 ngày")
        if reserve_after is not None and reserve_after < EMERGENCY_GUIDE_MONTHS:
            risks.append(f"Quỹ dự phòng còn dưới {EMERGENCY_GUIDE_MONTHS} tháng chi thiết yếu")
        if budget_left is not None and budget_left < 0:
            risks.append("Vượt hạn mức ngân sách danh mục")
        goal_delay = round(amount / balanced, 1) if balanced else None
        goal_completed = False
        if goal_id:
            named = self.reg.get(f"goal.{goal_id}")
            goal_completed = bool(named and (named.details or {}).get("status") == "ACHIEVED")
            alloc = {a["goalId"]: a for a in (self.reg.value("goal.plan") or []) if a.get("use") == "GOAL"}
            given = (alloc.get(str(goal_id)) or {}).get("allocated")
            # A completed goal is not delayed by spending: its money is already saved.
            goal_delay = 0 if goal_completed else round(amount / given, 1) if given else None
        return self._record("purchase", "Đánh giá khoản mua lớn", {"amount": amount, "date": on.isoformat(), "categoryId": category_id},
                            {"headline": round(after), "liquidAfter": round(after), "obligations30": due30,
                             "afterPurchaseAndKnownObligations": round(after - due30) if due30 is not None else None,
                             "purchaseSharePercent": round(100 * amount / liquid, 1) if liquid > 0 else None,
                             "conclusive": not unsettled, "unsettledInputs": unsettled, "goalId": goal_id,
                             "goalCompleted": goal_completed, "budgetLeftAfter": budget_left, "goalDelayMonths": goal_delay, "options": options},
                            {"liquid": round(-amount), "min90": round(min90 - self._min(90)) if self.base_sim else None},
                            f"Tiền thanh khoản còn {round(after):,} đ",
                            "Mục tiêu đã hoàn thành nên không bị ảnh hưởng" if goal_completed else "Mục tiêu có thể chậm khoảng "
                            f"{goal_delay} tháng nếu lấy từ khả năng tiết kiệm" if goal_delay else "Chưa ước tính được ảnh hưởng mục tiêu",
                            risks, (f"Ngưỡng quỹ dự phòng {EMERGENCY_GUIDE_MONTHS} tháng là quy ước tham khảo",),
                            ("balance.liquid", "obligations.due30", "health.essentialMonthly", "rec.saving"))

    def early_debt_payoff(self, debt_id: str, amount: float, deposit_rate: float | None = None) -> dict:
        """deposit_rate: annual % the user says the money would earn instead (never assumed)."""
        debts = [d for d in _debts(self.led) if d["id"] == str(debt_id)]
        if not debts:
            raise ValueError("debt not found among open borrowings")
        d = debts[0]
        before = simulate_debts([d], [], 0.0)
        after_debt = {**d, "remaining": max(d["remaining"] - amount, 0.0)}
        after = simulate_debts([after_debt], [], 0.0) if after_debt["remaining"] > 0 else {"months": 0, "interest": 0}
        liquid_after = self.reg.value("balance.liquid") - amount
        months = before["months"] or 0
        deposit = round(amount * deposit_rate / 100 / 12 * months) if deposit_rate is not None and months else None
        return self._record("earlyDebtPayoff", "Trả nợ trước hạn",
                            {"debtId": debt_id, "amount": amount, "depositRate": deposit_rate,
                             "depositMethod": "lãi đơn trên số tiền trong số tháng còn lại của khoản nợ" if deposit_rate is not None else None},
                            {"headline": round(after_debt["remaining"]), "monthsBefore": before["months"],
                             "monthsAfter": after["months"], "interestBefore": before["interest"],
                             "interestAfter": after["interest"], "liquidAfter": round(liquid_after),
                             "depositInterestInstead": deposit},
                            {"interestSaved": (before["interest"] - after["interest"]) if d["rateKnown"] and before["interest"] is not None else None,
                             "monthsSaved": (before["months"] - after["months"]) if before["months"] and after["months"] is not None else None},
                            f"Tiền thanh khoản giảm {round(amount):,} đ", "Hết nợ sớm hơn theo lịch trả tối thiểu",
                            ["Tiền thanh khoản sau khi trả thấp hơn nghĩa vụ 30 ngày"]
                            if liquid_after < (self.reg.value("obligations.due30") or 0) else [],
                            ("Lãi suất chưa ghi thì không tính được tiền lãi tiết kiệm",) if not d["rateKnown"] else (),
                            (f"debt.{debt_id}", "balance.liquid"))

    def higher_saving(self, monthly: float) -> dict:
        extra = _monthly(self.led.today, -monthly, 3, "tiết kiệm thêm")
        min90 = self._min(90, extra)
        options = (self.reg.value("rec.saving") or [])
        within = [o["option"] for o in options if monthly <= o["monthly"]]
        return self._record("saving", "Tăng tiết kiệm hằng tháng", {"monthly": monthly},
                            {"headline": round(12 * monthly), "min90": round(min90), "withinOptions": within},
                            {"min90": round(min90 - self._min(90)) if self.base_sim else None},
                            f"Số dư thấp nhất 90 ngày {round(min90):,} đ", f"12 tháng tích lũy {round(12 * monthly):,} đ",
                            ([] if within else ["Vượt cả phương án tiết kiệm tăng tốc"]) + (["Số dư dự kiến < 0"] if min90 < 0 else []),
                            ("Giả định thu/chi giữ mức nền",), ("rec.saving", "forecast.balance.d90"))

    def goal_deadline(self, goal_id: str, new_date: date) -> dict:
        ind = self.reg.get(f"goal.{goal_id}")
        if ind is None:
            raise ValueError("goal not found")
        row = ind.details
        months = (new_date - self.led.today).days / DAYS_PER_MONTH
        required = round(row["remaining"] / months) if months > 0 else None
        alloc = {a["goalId"]: a for a in (self.reg.value("goal.plan") or []) if a.get("use") == "GOAL"}
        allocated = alloc.get(str(goal_id), {}).get("allocated")
        return self._record("goalDeadline", "Đổi hạn mục tiêu", {"goalId": goal_id, "newDate": new_date.isoformat()},
                            {"headline": required, "unit": "VND/month", "requiredBefore": row.get("requiredMonthly"),
                             "requiredAfter": required, "allocated": allocated,
                             "feasible": required is not None and allocated is not None and allocated >= required},
                            {"monthly": (required - row["requiredMonthly"]) if required is not None and row.get("requiredMonthly") is not None else None},
                            "Mức góp hằng tháng thay đổi ngay", f"Hoàn thành vào {new_date.isoformat()} nếu góp đều",
                            [] if required is not None else ["Hạn mới đã qua"], (), (f"goal.{goal_id}", "goal.plan"))

    def goal_pace(self, goal_id: str, monthly: float) -> dict:
        """Saving `monthly` for one goal: months to finish, against its deadline (no interest assumed)."""
        ind = self.reg.get(f"goal.{goal_id}")
        if ind is None or monthly <= 0:
            raise ValueError("goal not found")
        row = ind.details
        months = math.ceil(row["remaining"] / monthly) if row["remaining"] > 0 else 0
        finish = self.led.today + timedelta(days=round(months * DAYS_PER_MONTH))
        target = as_date(row.get("targetDate"))
        return self._record("goalPace", f"Góp đều cho mục tiêu {row['name']}", {"goalId": goal_id, "monthly": monthly},
                            {"headline": months, "unit": "months", "months": months,
                             "expectedCompletion": finish.isoformat(), "targetDate": row.get("targetDate"),
                             "onTime": bool(target) and finish <= target,
                             "requiredMonthly": row.get("requiredMonthly")},
                            {"monthsVsDeadline": round(months - row["monthsLeft"], 1) if row.get("monthsLeft") is not None else None},
                            f"Mỗi tháng góp {round(monthly):,} đ", f"Hoàn thành khoảng {finish.isoformat()}",
                            [] if (not target or finish <= target) else ["Không kịp hạn đã đặt"],
                            ("Không tính lãi tiền gửi",), (f"goal.{goal_id}", "goal.plan"))

    def budget_adjustment(self, budget_id: str, category_id: str, new_limit: float) -> dict:
        proj = self.reg.get(f"budget.{budget_id}.projection")
        if proj is None:
            raise ValueError("budget not active")
        item = next((i for i in proj.details["items"] if i["categoryId"] == str(category_id)), None)
        if item is None:
            raise ValueError("category not in budget")
        return self._record("budget", "Điều chỉnh hạn mức ngân sách", {"budgetId": budget_id, "categoryId": category_id,
                                                                        "newLimit": new_limit},
                            {"headline": round(item["projected"] - new_limit), "projected": item["projected"],
                             "limitBefore": item["limit"], "limitAfter": round(new_limit),
                             "overrunBefore": max(item["projected"] - item["limit"], 0),
                             "overrunAfter": round(max(item["projected"] - new_limit, 0))},
                            {"limit": round(new_limit - item["limit"])}, "Áp dụng cho kỳ hiện tại",
                            "Nên so với mức chi cá nhân trước khi áp dụng kỳ sau",
                            ["Hạn mức mới vẫn thấp hơn mức dự kiến"] if item["projected"] > new_limit else [],
                            ("Không cập nhật ngân sách thật",), (f"budget.{budget_id}.projection",))

    def new_goal(self, amount: float, months: int, already: float = 0.0) -> dict:
        """A goal the user is considering: PMT = (amount − already) / months against the balanced capacity."""
        balanced = (self.r.context.get("saving") or {}).get("balanced")
        need = max(amount - already, 0.0) / months
        ratio = need / balanced if balanced else None
        months_at_capacity = math.ceil(max(amount - already, 0.0) / balanced) if balanced else None
        # Money the user already holds and could put towards it without touching the 30-day obligations and a
        # reference reserve of EMERGENCY_GUIDE_MONTHS months of essential spending (stated as a condition).
        liquid, due30 = self.reg.value("balance.liquid"), self.reg.value("obligations.due30") or 0
        essential = self.reg.value("health.essentialMonthly")
        reserve = EMERGENCY_GUIDE_MONTHS * essential if essential else None
        usable = max(0.0, liquid - due30 - reserve) if liquid is not None and reserve is not None else None
        rest = max(amount - already - usable, 0.0) if usable is not None else None
        need_with = rest / months if rest is not None else None
        return self._record("newGoal", "Mục tiêu mới đang cân nhắc", {"amount": amount, "months": months, "already": already},
                            {"headline": round(need), "unit": "VND/month", "requiredMonthly": round(need),
                             "capacityBalanced": round(balanced) if balanced else None,
                             "shareOfCapacity": round(ratio, 2) if ratio is not None else None,
                             "feasible": ratio is not None and ratio <= 1,
                             "monthsAtBalancedCapacity": months_at_capacity,
                             "usableNow": round(usable) if usable is not None else None,
                             "reserveKept": round(reserve) if reserve is not None else None,
                             "reserveMonths": EMERGENCY_GUIDE_MONTHS,
                             "remainingAfterUsable": round(rest) if rest is not None else None,
                             "requiredMonthlyAfterUsable": round(need_with) if need_with is not None else None,
                             "feasibleWithUsable": (need_with is not None and balanced is not None and need_with <= balanced),
                             "monthsWithUsable": (math.ceil(rest / balanced) if rest and balanced else 0 if rest == 0 else None)},
                            {"monthly": round(need)}, f"Cần góp {round(need):,} đ mỗi tháng",
                            f"Với khả năng cân bằng cần khoảng {months_at_capacity} tháng" if months_at_capacity else "Chưa có khả năng tiết kiệm ổn định",
                            [] if ratio is not None and ratio <= 1 else ["Mức góp cần thiết vượt khả năng tiết kiệm cân bằng"],
                            ("Không tính lãi tiền gửi hay trượt giá",
                             f"Phần dùng được từ tiền hiện có giữ lại {EMERGENCY_GUIDE_MONTHS} tháng chi thiết yếu và nghĩa vụ 30 ngày"),
                            ("rec.saving", "balance.liquid", "health.essentialMonthly", "obligations.due30"))
