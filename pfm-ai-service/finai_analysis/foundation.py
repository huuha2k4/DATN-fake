"""Phase 2.0 data foundation: one definition per figure, read from the Spring `analysis` section.

Canonical sources (all Spring-authorised, receipt-backed):
- cash flow and history: core.personal_report_entries (the report view) restricted to VND by the
  FinancialSnapshotService rule (transaction currency_code, or the group expense currency for splits),
  amount = original amount (never base_amount, which is not converted yet);
- balances: core.accounts; debts: the Debt entity (DebtService's remaining); goals: the Goal entity;
  schedules: Schedule + RecurrenceService; budgets: BudgetService.

Classification by the nature of a row, not by its category alone: goal contributions/withdrawals,
debt payments/collections and balance adjustments are kept out of consumption, and a REGULAR expense
in "Tiết kiệm, đầu tư" is a saving/investment outflow, not flexible spending. Existing reports are not
changed; recordedIncome/recordedExpense equal what they show, and `reconcile` proves the split adds up.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from .model import Confidence, DataState, Indicator, Kind, Registry

LIQUID_TYPES = {"CASH", "BANK_ACCOUNT", "E_WALLET", "DEBIT_CARD"}
NON_LIQUID_TYPES = {"INVESTMENT", "CRYPTO"}
CREDIT_TYPE = "CREDIT_CARD"
SAVINGS_CODE = "SAVINGS_INVESTMENT"
DAYS_PER_MONTH = 365.25 / 12
MIN_BASELINE_MONTHS = 3
OPEN_DEBT = {"ACTIVE", "OVERDUE"}
DEBT_CODE = "DEBT_PAYMENT"
# Category nature (Phase 3): an obligation is a commitment the user cannot cut by spending less (rent,
# utilities, tuition, insurance, loan repayment, anything on an active expense schedule); PROTECTED is health;
# ESSENTIAL is the app's is_essential flag; everything else is DISCRETIONARY. FIXED/VARIABLE is a statistic
# about the amounts and says nothing about which of these a category is.
OBLIGATION_CODES = {"HOUSING", "UTILITIES", "EDUCATION", "INSURANCE", DEBT_CODE}
PROTECTED_CODES = {"HEALTHCARE"}
BUCKETS = ("income", "consumption", "savingsUnlinked", "goalTransfer", "goalWithdrawal", "debtPayment",
           "debtCollection", "adjustmentIn", "adjustmentOut", "groupShare", "recordedIncome", "recordedExpense")


def as_date(value: Any) -> date | None:
    return date.fromisoformat(str(value)[:10]) if value else None


def month_of(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def add_months(month: str, n: int) -> str:
    y, m = int(month[:4]), int(month[5:7]) - 1 + n
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def month_days(month: str) -> int:
    first = date(int(month[:4]), int(month[5:7]), 1)
    return ((first.replace(day=28) + timedelta(days=4)).replace(day=1) - first).days


def num(value: Any) -> float | None:
    return None if value is None else float(value)


@dataclass
class Ledger:
    today: date
    history: tuple[date, date]
    months: list[str]
    month_state: dict[str, str]
    current: str
    closed: list[str]
    flows: dict[str, dict[str, float]]
    categories: dict[str, dict]
    income_categories: dict[str, dict]
    rows: list[dict]
    recent: tuple[date, date]
    recent_truncated: bool
    accounts: list[dict]
    debts: list[dict]
    goals: list[dict]
    goal_contrib: dict[str, dict[str, float]]
    schedules: list[dict]
    debt_occurrences: list[dict]
    budgets: list[dict]
    coverage: dict
    excluded: dict = field(default_factory=dict)
    savings_ids: set = field(default_factory=set)
    gaps: list = field(default_factory=list)

    def nature(self, category_id: str) -> str:
        cat = self.categories.get(str(category_id)) or {}
        scheduled = any(str(s.get("categoryId")) == str(category_id) and s["transactionType"] == "EXPENSE"
                        for s in self.schedules)
        if cat.get("code") in OBLIGATION_CODES or scheduled:
            return "OBLIGATION"
        if cat.get("code") in PROTECTED_CODES:
            return "PROTECTED"
        return "ESSENTIAL" if cat.get("essential") else "DISCRETIONARY"

    def debt_category_ids(self) -> set[str]:
        return {cid for cid, c in self.categories.items() if c.get("code") == DEBT_CODE}

    def has_debt_plan(self) -> bool:
        """Debt repayments already enter forecasts/obligations through the debt schedule."""
        return any(o["direction"] == "EXPENSE" and o["status"] in ("DUE", "OVERDUE") for o in self.debt_occurrences) \
            or any(d.get("status") in OPEN_DEBT and d["debtType"] == "BORROWING" and monthly_minimum(d) is not None
                   for d in self.debts)

    @property
    def window(self) -> dict:
        return {"fromDate": self.history[0].isoformat(), "toDate": self.history[1].isoformat()}

    def month_period(self, month: str) -> dict:
        start = date(int(month[:4]), int(month[5:7]), 1)
        end = start + timedelta(days=month_days(month) - 1)
        return {"fromDate": start.isoformat(), "toDate": min(end, self.today).isoformat()}

    def closed_period(self, months: list[str] | None = None) -> dict | None:
        months = self.closed if months is None else months
        if not months:
            return None
        return {"fromDate": self.month_period(months[0])["fromDate"], "toDate": self.month_period(months[-1])["toDate"]}

    def series(self, bucket: str, months: list[str] | None = None) -> list[float]:
        return [self.flows[m][bucket] for m in (self.closed if months is None else months)]


def build_ledger(analysis: dict) -> Ledger:
    """Parse the Spring payload. Raises ValueError for a payload that is not the analysis section."""
    if not isinstance(analysis, dict) or analysis.get("version") != 1 or analysis.get("currency") != "VND":
        raise ValueError("not an analysis v1 payload")
    today = as_date(analysis["today"])
    history = (as_date(analysis["history"]["fromDate"]), as_date(analysis["history"]["toDate"]))
    coverage = dict(analysis.get("coverage") or {})
    first_ever = as_date(coverage.get("firstEverDate"))
    months, cursor = [], month_of(history[0])
    while cursor <= month_of(today):
        months.append(cursor)
        cursor = add_months(cursor, 1)
    current = month_of(today)
    state = {}
    for m in months:
        if first_ever is None or m < month_of(first_ever):
            state[m] = "NO_DATA"
        elif m == current:
            state[m] = "OPEN"
        elif m == month_of(first_ever) and first_ever.day > 1:
            state[m] = "INCOMPLETE"
        else:
            state[m] = "CLOSED"
    flows = {m: dict.fromkeys(BUCKETS, 0.0) for m in months}
    categories: dict[str, dict] = {}
    income_categories: dict[str, dict] = {}
    recorded_months: set[str] = set()
    savings_ids = {str(r["categoryId"]) for r in analysis.get("categoryMonths") or ()
                   if r.get("categoryCode") == SAVINGS_CODE and r.get("categoryId")}
    for row in analysis.get("categoryMonths") or ():
        m, kind, amount, count = row["month"], row["kind"], float(row["amount"]), int(row["count"])
        if m not in flows:
            continue
        if count:
            recorded_months.add(m)
        bucket = flows[m]
        if row["type"] == "INCOME":
            bucket["recordedIncome"] += amount
            target = {"REGULAR": "income", "GOAL_WITHDRAWAL": "goalWithdrawal",
                      "DEBT_COLLECTION": "debtCollection", "BALANCE_ADJUSTMENT": "adjustmentIn"}[kind]
            bucket[target] += amount
            if target == "income":
                _cat_add(income_categories, row, m, amount, count)
            continue
        bucket["recordedExpense"] += amount
        if kind == "REGULAR" and row.get("categoryCode") == SAVINGS_CODE:
            bucket["savingsUnlinked"] += amount
        elif kind == "REGULAR":
            bucket["consumption"] += amount
            if row.get("groupShare"):
                bucket["groupShare"] += amount
            _cat_add(categories, row, m, amount, count)
        else:
            bucket[{"GOAL_TRANSFER": "goalTransfer", "DEBT_PAYMENT": "debtPayment",
                    "BALANCE_ADJUSTMENT": "adjustmentOut"}[kind]] += amount
    recent = analysis.get("recentRows") or {}
    columns = recent.get("columns") or ["date", "type", "categoryId", "amount", "groupShare", "kind"]
    rows = [dict(zip(columns, values)) for values in recent.get("rows") or ()]
    for row in rows:
        row["date"], row["amount"] = as_date(row["date"]), float(row["amount"])
    window = analysis.get("recentWindow") or analysis["history"]
    excluded: dict[str, list] = {"accounts": [], "debts": [], "goals": [], "schedules": []}
    accounts = []
    for a in analysis.get("accounts") or ():
        (accounts if a.get("currency") == "VND" else excluded["accounts"]).append(a)
    debts = []
    for d in analysis.get("debts") or ():
        (debts if d.get("currency") in (None, "VND") else excluded["debts"]).append(d)
    goals = []
    for g in analysis.get("goals") or ():
        (goals if g.get("currency") in (None, "VND") else excluded["goals"]).append(g)
    schedules = []
    for s in analysis.get("scheduleOccurrences") or ():
        if s.get("scheduleType") != "TRANSACTION" or s.get("transactionType") == "TRANSFER":
            continue  # reminders move no money; transfers move it between own wallets
        (schedules if s.get("currency") in (None, "VND") else excluded["schedules"]).append(
            {**s, "date": as_date(s["date"]), "amount": float(s["amount"] or 0)})
    contrib: dict[str, dict[str, float]] = {}
    for c in analysis.get("goalContributions") or ():
        contrib.setdefault(str(c["goalId"]), {})[c["month"]] = float(c["amount"])
    debt_occ = [{**o, "dueDate": as_date(o["dueDate"]), "amount": float(o["amount"] or 0)}
                for o in analysis.get("debtOccurrences") or ()]
    budgets = list((analysis.get("budgets") or {}).get("budgets") or ())
    # A month inside the recorded life with no income or expense row at all is missing data, not a
    # zero-spend month: it leaves the closed series instead of pulling medians towards 0.
    gaps = [m for m in months if state[m] == "CLOSED" and m not in recorded_months]
    for m in gaps:
        state[m] = "GAP"
    return Ledger(today=today, history=history, months=months, month_state=state, current=current,
                  closed=[m for m in months if state[m] == "CLOSED"], flows=flows, categories=categories,
                  income_categories=income_categories, rows=rows,
                  recent=(as_date(window["fromDate"]), as_date(window["toDate"])),
                  recent_truncated=bool(recent.get("truncated")), accounts=accounts, debts=debts, goals=goals,
                  goal_contrib=contrib, schedules=schedules, debt_occurrences=debt_occ, budgets=budgets,
                  coverage=coverage, excluded=excluded, savings_ids=savings_ids, gaps=gaps)


def _cat_add(target: dict, row: dict, month: str, amount: float, count: int) -> None:
    key = str(row.get("categoryId") or "UNCATEGORIZED")
    entry = target.setdefault(key, {"id": key, "name": row.get("categoryName") or "Chưa phân loại",
                                    "code": row.get("categoryCode"), "essential": row.get("essential"),
                                    "months": {}})
    slot = entry["months"].setdefault(month, {"amount": 0.0, "count": 0})
    slot["amount"] += amount
    slot["count"] += count


def months_confidence(n: int, need: int) -> tuple[Confidence, str]:
    """Ordinal confidence from how many closed months a figure rests on (the only basis we claim)."""
    if n >= max(need, 6):
        return Confidence.HIGH, f"{n} tháng đã khép lại, đủ mức tối thiểu {need} tháng của phương pháp"
    if n >= need:
        return Confidence.MEDIUM, f"{n} tháng đã khép lại, vừa đủ mức tối thiểu {need} tháng"
    return Confidence.LOW, f"chỉ {n} tháng đã khép lại, dưới mức tối thiểu {need} tháng"


def add_foundation(reg: Registry, led: Ledger) -> None:
    src_cm, asof = ("analysis.categoryMonths",), {"asOf": led.today.isoformat()}
    nonvnd = int(led.coverage.get("nonVndRows") or 0)
    flow_cov = {"currency": "VND", "nonVndRowsExcluded": nonvnd,
                "excludedFromReportRows": int(led.coverage.get("excludedRows") or 0),
                "transfersExcluded": int(led.coverage.get("transferRows") or 0)}
    if nonvnd:
        flow_cov["missing"] = [f"{nonvnd} giao dịch ngoại tệ chưa quy đổi không được cộng"]
    flow_state = DataState.PARTIAL if nonvnd else DataState.OK
    for m in led.months:
        st = led.month_state[m]
        if st in ("NO_DATA", "GAP"):
            for b in ("income", "consumption"):
                reg.add(Indicator(f"flow.{b}.{m}", Kind.FACT, None, "VND", _FLOW_LABEL[b], led.month_period(m),
                                  source=src_cm, coverage={"monthState": st}, state=DataState.NO_DATA,
                                  limits=("Chưa có giao dịch nào trước tháng này",) if st == "NO_DATA" else
                                  ("Tháng không có giao dịch thu/chi nào được ghi: coi là thiếu dữ liệu, "
                                   "không tính là tháng chi 0 đồng",)))
            continue
        cov = {**flow_cov, "monthState": st}
        f = led.flows[m]
        for b in ("income", "consumption", "goalTransfer", "debtPayment", "recordedIncome", "recordedExpense"):
            reg.add(Indicator(f"flow.{b}.{m}", Kind.FACT, round(f[b]), "VND", _FLOW_LABEL[b], led.month_period(m),
                              source=src_cm, coverage=cov, state=flow_state,
                              details={"buckets": {k: round(v) for k, v in f.items()}} if b == "recordedExpense" else {},
                              limits=(("Tháng đang diễn ra, số liệu tính đến hôm nay",) if st == "OPEN" else ())))
        parts = f["consumption"] + f["savingsUnlinked"] + f["goalTransfer"] + f["debtPayment"] + f["adjustmentOut"]
        reg.add(Indicator(f"reconcile.expense.{m}", Kind.DERIVED, round(f["recordedExpense"] - parts), "VND",
                          "Chênh lệch đối soát chi (phải bằng 0)", led.month_period(m),
                          method="recordedExpense − (consumption + savingsUnlinked + goalTransfer + debtPayment + adjustmentOut)",
                          inputs=(f"flow.recordedExpense.{m}", f"flow.consumption.{m}", f"flow.goalTransfer.{m}",
                                  f"flow.debtPayment.{m}"), coverage=cov, state=flow_state))
    if led.gaps:
        reg.add(Indicator("limit.dataGaps", Kind.LIMITATION, None, "text",
                          f"{len(led.gaps)} tháng không có giao dịch thu/chi nào được ghi",
                          state=DataState.NO_DATA, method="tháng đã khép lại, không có dòng thu/chi nào",
                          coverage={"gapMonths": list(led.gaps)},
                          limits=("Các tháng này bị loại khỏi trung vị và dự báo thay vì tính là 0 đồng",)))
    _balances(reg, led, asof)


_FLOW_LABEL = {"income": "Thu nhập (không gồm rút quỹ, thu nợ, điều chỉnh)",
               "consumption": "Chi tiêu tiêu dùng (không gồm góp quỹ, trả nợ, tiết kiệm/đầu tư, điều chỉnh)",
               "goalTransfer": "Tiền chuyển vào mục tiêu", "debtPayment": "Tiền trả nợ",
               "recordedIncome": "Tổng thu như báo cáo", "recordedExpense": "Tổng chi như báo cáo"}


def _balances(reg: Registry, led: Ledger, asof: dict) -> None:
    excluded_acc = led.excluded["accounts"]
    cov = {"accounts": len(led.accounts)}
    state = DataState.OK
    if excluded_acc:
        cov["missing"] = [f"{len(excluded_acc)} ví ngoại tệ chưa quy đổi không được cộng"]
        state = DataState.PARTIAL
    included = [a for a in led.accounts if a.get("includedInTotal")]
    total = sum(float(a["balance"]) for a in included)
    liquid = sum(float(a["balance"]) for a in led.accounts if a["accountType"] in LIQUID_TYPES)
    non_liquid = sum(max(float(a["balance"]), 0.0) for a in led.accounts if a["accountType"] in NON_LIQUID_TYPES)
    cards = [a for a in led.accounts if a["accountType"] == CREDIT_TYPE]
    card_owed = sum(abs(float(a["balance"])) for a in cards)  # Account.getCreditUsed() = |balance|
    src = ("analysis.accounts",)
    reg.add(Indicator("balance.recordedTotal", Kind.FACT, round(total), "VND",
                      "Tổng số dư ghi nhận (các ví tính vào tổng)", asof, source=src, coverage=cov, state=state,
                      limits=("Không phải tài sản ròng: chưa trừ nợ",)))
    reg.add(Indicator("balance.liquid", Kind.FACT, round(liquid), "VND",
                      "Tiền thanh khoản (tiền mặt, ngân hàng, ví điện tử, thẻ ghi nợ)", asof, source=src,
                      coverage=cov, state=state))
    reg.add(Indicator("balance.nonLiquid", Kind.FACT, round(non_liquid), "VND", "Tài sản đầu tư/tiền mã hóa đã ghi",
                      asof, source=src, coverage=cov, state=state,
                      limits=("Giá trị do người dùng ghi, không phải giá thị trường",)))
    reg.add(Indicator("balance.creditCardOwed", Kind.FACT, round(card_owed), "VND", "Dư nợ thẻ tín dụng đã ghi",
                      asof, source=src, coverage={**cov, "cards": len(cards)}, state=state,
                      limits=("Theo quy ước của ứng dụng: dư nợ = |số dư thẻ|",)))
    open_debts = [d for d in led.debts if d.get("status") in OPEN_DEBT]
    dsrc, dcov = ("analysis.debts",), {"openDebts": len(open_debts)}
    dstate = DataState.OK
    if led.excluded["debts"]:
        dcov["missing"] = [f"{len(led.excluded['debts'])} khoản nợ ngoại tệ không được cộng"]
        dstate = DataState.PARTIAL
    borrow = sum(float(d["remaining"] or 0) for d in open_debts if d["debtType"] == "BORROWING")
    lend = sum(float(d["remaining"] or 0) for d in open_debts if d["debtType"] == "LENDING")
    reg.add(Indicator("debt.borrowingRemaining", Kind.FACT, round(borrow), "VND", "Nợ phải trả còn lại", asof,
                      source=dsrc, coverage=dcov, state=dstate))
    reg.add(Indicator("debt.lendingRemaining", Kind.FACT, round(lend), "VND", "Khoản cho vay chưa thu", asof,
                      source=dsrc, coverage=dcov, state=dstate,
                      limits=("Khả năng thu hồi không được bảo đảm",)))
    active_goals = [g for g in led.goals if g.get("status") == "IN_PROGRESS"]
    reg.add(Indicator("goal.savedRecorded", Kind.FACT, round(sum(float(g["currentAmount"] or 0) for g in active_goals)),
                      "VND", "Số đã góp vào các mục tiêu đang thực hiện", asof, source=("analysis.goals",),
                      coverage={"goals": len(active_goals)},
                      limits=("Tiền góp mục tiêu đã ghi là khoản chi khỏi ví; nơi giữ tiền thực tế không được ghi nhận",)))
    assets_state = DataState.PARTIAL if state == DataState.PARTIAL else DataState.OK
    reg.add(Indicator("networth.assets", Kind.DERIVED, round(liquid + non_liquid), "VND", "Tài sản đã ghi nhận",
                      asof, method="balance.liquid + balance.nonLiquid", inputs=("balance.liquid", "balance.nonLiquid"),
                      coverage=cov, state=assets_state))
    card_ids = {str(a["id"]) for a in cards}
    linked = [d for d in open_debts if d["debtType"] == "BORROWING" and str(d.get("accountId")) in card_ids]
    nw_inputs = ("networth.assets", "debt.lendingRemaining", "balance.creditCardOwed", "debt.borrowingRemaining")
    separate = liquid + non_liquid + lend - card_owed - borrow
    if linked and card_owed > 0:
        linked_amount = sum(float(d["remaining"] or 0) for d in linked)
        reg.add(Indicator("networth.value", Kind.DERIVED, None, "VND", "Tài sản ròng", asof,
                          method="assets + lending − creditCardOwed − borrowing", inputs=nw_inputs,
                          state=DataState.UNRECONCILED,
                          coverage={"linkedDebts": [str(d["id"]) for d in linked]},
                          details={"ifSeparate": round(separate),
                                   "ifSameLiability": round(separate + min(linked_amount, card_owed))},
                          limits=("Khoản nợ gắn với thẻ tín dụng có thể đã nằm trong dư nợ thẻ; "
                                  "không đủ dữ liệu để biết có bị tính hai lần hay không",)))
    else:
        nstate = DataState.PARTIAL if DataState.PARTIAL in (state, dstate) else DataState.OK
        ncov = {"missing": (cov.get("missing") or []) + (dcov.get("missing") or [])} if nstate == DataState.PARTIAL else {}
        reg.add(Indicator("networth.value", Kind.DERIVED, round(separate), "VND", "Tài sản ròng", asof,
                          method="assets + lending − creditCardOwed − borrowing", inputs=nw_inputs, coverage=ncov,
                          state=nstate,
                          limits=("Không gồm tiền đã góp mục tiêu (goal.savedRecorded) vì không biết nơi giữ",
                                  "Khoản cho vay tính theo giá trị ghi sổ")))
    reg.add(Indicator("fact.scheduleOccurrences", Kind.FACT, len(led.schedules), "count",
                      "Số lần phát sinh của lịch giao dịch đang hoạt động trong 180 ngày tới", asof,
                      source=("analysis.scheduleOccurrences",),
                      coverage={"foreignCurrencyExcluded": len(led.excluded["schedules"])}))
    reg.add(Indicator("fact.debtOccurrences", Kind.FACT, len(led.debt_occurrences), "count",
                      "Số kỳ trả/thu nợ theo lịch nợ", asof, source=("analysis.debtOccurrences",)))
    due = obligations_within(led, 30)
    debt_cats = led.debt_category_ids()
    overlap = any(str(s.get("categoryId")) in debt_cats and s["transactionType"] == "EXPENSE" for s in led.schedules) \
        and any(o["direction"] == "EXPENSE" for o in led.debt_occurrences)
    reg.add(Indicator("obligations.due30", Kind.DERIVED, round(due["total"]), "VND",
                      "Nghĩa vụ chi trong 30 ngày tới (gồm khoản quá hạn)",
                      {"fromDate": led.today.isoformat(), "toDate": (led.today + timedelta(days=30)).isoformat()},
                      method="Σ lịch chi (kể cả quá hạn) + Σ kỳ trả nợ DUE/OVERDUE ≤ 30 ngày",
                      inputs=("fact.scheduleOccurrences", "fact.debtOccurrences"), details={"items": due["items"][:12]},
                      coverage={"scheduleItems": due["scheduleCount"], "debtItems": due["debtCount"],
                                "groupObligations": "NOT_RETRIEVED"},
                      limits=("Chưa gồm nghĩa vụ đóng góp nhóm",) + (
                          ("Có lịch chi danh mục Trả nợ bên cạnh lịch trả nợ: nếu cùng một khoản thì tổng bị tính "
                           "hai lần (không đủ dữ liệu để gộp)",) if overlap else ())))
    reg.add(Indicator("obligations.overdue", Kind.DERIVED, round(due["overdue"]), "VND", "Nghĩa vụ đã quá hạn",
                      asof, method="Σ lịch chi quá hạn + Σ kỳ trả nợ OVERDUE", inputs=("obligations.due30",)))
    reg.add(Indicator("liquid.afterObligations30", Kind.DERIVED, round(liquid - due["total"]), "VND",
                      "Tiền thanh khoản còn lại sau nghĩa vụ 30 ngày", asof,
                      method="balance.liquid − obligations.due30", inputs=("balance.liquid", "obligations.due30"),
                      state=assets_state, coverage=cov,
                      limits=("Chưa cộng thu nhập dự kiến; chưa trừ chi tiêu linh hoạt",)))


def obligations_within(led: Ledger, days: int) -> dict:
    end = led.today + timedelta(days=days)
    items, total, overdue, sched, debt = [], 0.0, 0.0, 0, 0
    for s in led.schedules:
        if s["transactionType"] == "EXPENSE" and s["date"] <= end:
            late = bool(s.get("overdue"))
            items.append({"source": "SCHEDULE", "id": s["scheduleId"], "date": s["date"].isoformat(),
                          "amount": round(s["amount"]), "overdue": late})
            total += s["amount"]
            overdue += s["amount"] if late else 0
            sched += 1
    for o in led.debt_occurrences:
        if o["direction"] == "EXPENSE" and o["status"] in ("DUE", "OVERDUE") and o["dueDate"] <= end:
            late = o["status"] == "OVERDUE"
            items.append({"source": "DEBT", "id": str(o["debtId"]), "date": o["dueDate"].isoformat(),
                          "amount": round(o["amount"]), "overdue": late})
            total += o["amount"]
            overdue += o["amount"] if late else 0
            debt += 1
    items.sort(key=lambda i: (not i["overdue"], i["date"]))
    return {"total": total, "overdue": overdue, "items": items, "scheduleCount": sched, "debtCount": debt}


PER_MONTH = {"WEEKLY": 52 / 12, "BIWEEKLY": 26 / 12, "MONTHLY": 1.0, "QUARTERLY": 1 / 3, "YEARLY": 1 / 12}


def monthly_minimum(debt: dict) -> float | None:
    """Contractual payment converted to a month; None when the debt records no instalment plan."""
    amount, freq = num(debt.get("paymentAmount")), debt.get("paymentFrequency")
    if amount is None or freq not in PER_MONTH:
        return None
    return amount * PER_MONTH[freq]


def consumption_rows(led: Ledger) -> list[dict]:
    """Recent rows that are consumption under the same rule as the monthly buckets."""
    return [r for r in led.rows if r["type"] == "EXPENSE" and r["kind"] == "REGULAR"
            and str(r.get("categoryId")) not in led.savings_ids]
