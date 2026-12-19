"""Phase 2 Financial Analysis Core: unit tests with hand-computed expectations (no Gemini, no DB)."""
import copy
import json
import time
from datetime import date, timedelta

import pytest

from finai_analysis import EnvelopeError, analyze, analyze_envelope
from finai_analysis.forecast import backtest
from finai_analysis.model import DataState, Indicator, IndicatorError, Kind, Registry
from finai_analysis.robust import one_off_flags, robust_gate
from finai_analysis.scenario import Simulator
from finai_analysis.select import select
from finai_analysis.strategy import simulate_debts
from finai_analysis.verify import Claim, check_claim, check_registry

TODAY = "2026-12-18"
FOOD, RENT, SHOP, EDU, SAVE, SAL = "c-food", "c-rent", "c-shop", "c-edu", "c-save", "c-sal"
DEBTCAT, HEALTH = "c-debt", "c-health"
NAMES = {DEBTCAT: ("DEBT_PAYMENT", "Trả nợ", True), HEALTH: ("HEALTHCARE", "Sức khỏe", True), FOOD: ("FOOD_DRINK", "Ăn uống", True), RENT: ("HOUSING", "Nhà ở", True), SHOP: ("SHOPPING", "Mua sắm", False),
         EDU: ("EDUCATION", "Giáo dục", True), SAVE: ("SAVINGS_INVESTMENT", "Tiết kiệm, đầu tư", False),
         SAL: ("SALARY", "Lương", None)}


def cm(month, typ, amount, cat=FOOD, kind="REGULAR", count=1, group=False):
    code, name, essential = NAMES.get(cat, (None, None, None))
    return {"month": month, "type": typ, "categoryId": cat, "categoryCode": code, "categoryName": name,
            "essential": essential, "groupShare": group, "kind": kind, "amount": float(amount), "count": count}


def payload(rows=(), recent=(), accounts=None, debts=(), goals=(), contrib=(), schedules=(), debt_occ=(),
            budgets=(), first="2026-07-01", nonvnd=0, today=TODAY):
    t = date.fromisoformat(today)
    return {"version": 1, "currency": "VND", "today": today,
            "history": {"fromDate": "2026-06-01", "toDate": today},
            "recentWindow": {"fromDate": (t - timedelta(days=119)).isoformat(), "toDate": today},
            "horizon": {"fromDate": today, "toDate": (t + timedelta(days=180)).isoformat()},
            "categoryMonths": list(rows),
            "recentRows": {"columns": ["date", "type", "categoryId", "amount", "groupShare", "kind"],
                           "rows": [list(r) for r in recent], "truncated": False},
            "coverage": {"nonVndRows": nonvnd, "uncategorizedExpenseRows": 0, "firstDate": first, "lastDate": today,
                         "firstEverDate": first, "excludedRows": 0, "transferRows": 0},
            "accounts": accounts if accounts is not None else [
                {"id": "a-bank", "accountType": "BANK_ACCOUNT", "balance": 30000000.0, "currency": "VND",
                 "includedInTotal": True, "creditLimit": None}],
            "debts": list(debts), "goals": list(goals), "goalContributions": list(contrib),
            "scheduleOccurrences": list(schedules), "debtOccurrences": list(debt_occ),
            "budgets": {"budgets": list(budgets)}}


def months_rows(incomes, consumptions, start=("2026-07", "2026-08", "2026-09", "2026-10", "2026-11")):
    rows = []
    for m, inc, con in zip(start, incomes, consumptions):
        rows.append(cm(m, "INCOME", inc, SAL))
        rows.append(cm(m, "EXPENSE", con, FOOD, count=10))
    return rows


# ------------------------------------------------------------ foundation

def test_buckets_reconcile_and_classify_by_nature():
    rows = [cm("2026-11", "INCOME", 20e6, SAL), cm("2026-11", "EXPENSE", 5e6, FOOD, count=10),
            cm("2026-11", "EXPENSE", 2e6, SAVE, kind="GOAL_TRANSFER"), cm("2026-11", "EXPENSE", 1e6, None, kind="DEBT_PAYMENT"),
            cm("2026-11", "EXPENSE", 5e5, SAVE), cm("2026-11", "EXPENSE", 3e5, None, kind="BALANCE_ADJUSTMENT"),
            cm("2026-11", "INCOME", 4e5, SAVE, kind="GOAL_WITHDRAWAL")]
    reg = analyze(payload(rows)).registry
    assert reg.value("flow.income.2026-11") == 20_000_000
    assert reg.value("flow.consumption.2026-11") == 5_000_000          # savings, goal, debt, adjustment excluded
    assert reg.value("flow.recordedExpense.2026-11") == 8_800_000      # equals what the report shows
    assert reg.value("flow.recordedIncome.2026-11") == 20_400_000
    assert reg.value("reconcile.expense.2026-11") == 0
    assert reg.get("flow.recordedExpense.2026-11").details["buckets"]["savingsUnlinked"] == 500_000


def test_month_states_never_turn_missing_into_zero():
    led = analyze(payload([cm("2026-08", "INCOME", 1e6, SAL)], first="2026-07-15")).ledger
    # Phase 3: a closed month with no income/expense row at all is a data gap, not a zero month
    assert led.month_state == {"2026-06": "NO_DATA", "2026-07": "INCOMPLETE", "2026-08": "CLOSED",
                               "2026-09": "GAP", "2026-10": "GAP", "2026-11": "GAP", "2026-12": "OPEN"}
    assert led.closed == ["2026-08"]
    reg = analyze(payload([cm("2026-08", "INCOME", 1e6, SAL)], first="2026-07-15")).registry
    assert reg.get("flow.income.2026-06").state == DataState.NO_DATA and reg.value("flow.income.2026-06") is None
    assert reg.get("flow.income.2026-09").state == DataState.NO_DATA and reg.value("flow.income.2026-09") is None
    assert reg.get("limit.dataGaps").coverage["gapMonths"] == ["2026-09", "2026-10", "2026-11"]
    # a month with income but no expense is a real month: consumption 0 is recorded, not a gap
    led2 = analyze(payload([cm(m, "INCOME", 1e6, SAL) for m in ("2026-08", "2026-09")], first="2026-08-01")).ledger
    assert led2.month_state["2026-09"] == "CLOSED" and led2.flows["2026-09"]["consumption"] == 0


def test_gap_month_does_not_pull_medians_to_zero():
    rows = months_rows((20e6, 20e6, 20e6), (8e6, 9e6, 10e6), start=("2026-07", "2026-08", "2026-10"))
    reg = analyze(payload(rows)).registry
    assert reg.value("health.medianConsumption") == 9_000_000     # median(8, 9, 10); 2026-09 is not a 0 month
    assert "2026-09" not in analyze(payload(rows)).ledger.closed


def test_net_worth_is_not_wallet_total_and_partial_for_foreign_currency():
    accounts = [{"id": "bank", "accountType": "BANK_ACCOUNT", "balance": 10e6, "currency": "VND", "includedInTotal": True},
                {"id": "card", "accountType": "CREDIT_CARD", "balance": -3e6, "currency": "VND", "includedInTotal": True},
                {"id": "inv", "accountType": "INVESTMENT", "balance": 5e6, "currency": "VND", "includedInTotal": True},
                {"id": "usd", "accountType": "BANK_ACCOUNT", "balance": 100.0, "currency": "USD", "includedInTotal": True}]
    debt = {"id": "d1", "debtType": "BORROWING", "status": "ACTIVE", "currency": "VND", "remaining": 4e6, "accountId": None}
    reg = analyze(payload(accounts=accounts, debts=[debt])).registry
    assert reg.value("balance.recordedTotal") == 12_000_000
    assert reg.value("balance.liquid") == 10_000_000
    assert reg.value("balance.creditCardOwed") == 3_000_000
    assert reg.value("networth.value") == 8_000_000                  # 15M assets − 3M card − 4M debt
    assert reg.get("networth.value").state == DataState.PARTIAL      # the USD wallet is named, not converted
    linked = analyze(payload(accounts=accounts, debts=[{**debt, "accountId": "card"}])).registry.get("networth.value")
    assert linked.state == DataState.UNRECONCILED and linked.value is None
    assert linked.details == {"ifSeparate": 8_000_000, "ifSameLiability": 11_000_000}


def test_partial_propagates_from_inputs():
    reg = analyze(payload(months_rows([20e6] * 5, [10e6] * 5), nonvnd=2)).registry
    ratio = reg.get("health.expenseIncomeRatio")
    assert ratio.state == DataState.PARTIAL and "2 giao dịch ngoại tệ" in ratio.coverage["missing"][0]


# ------------------------------------------------------------ health

def test_health_ratios_and_volatility_hand_computed():
    rows = months_rows([20e6, 22e6, 18e6], [10e6, 12e6, 11e6], ("2026-09", "2026-10", "2026-11"))
    reg = analyze(payload(rows, first="2026-09-01")).registry
    assert reg.value("health.expenseIncomeRatio") == 55.0          # 33 / 60
    assert reg.value("health.surplusRate") == 45.0                 # (60 − 33) / 60
    assert reg.value("health.medianIncome") == 20_000_000
    vol = reg.get("health.incomeVolatility")
    assert vol.value == 0.1 and vol.details["band"] == "dao động"  # sd 2M / mean 20M
    assert reg.get("trend.income").state == DataState.INSUFFICIENT  # 3 < 4 months


def test_no_income_is_no_data_not_zero_ratio():
    rows = [cm(m, "EXPENSE", 5e6, FOOD) for m in ("2026-08", "2026-09", "2026-10", "2026-11")]
    reg = analyze(payload(rows)).registry
    ratio = reg.get("health.expenseIncomeRatio")
    assert ratio.state == DataState.NO_DATA and ratio.value is None


def test_insufficient_history_degrades_per_algorithm():
    reg = analyze(payload([cm("2026-12", "EXPENSE", 1e6, FOOD)], first="2026-12-01")).registry
    assert reg.get("health.medianIncome").state == DataState.INSUFFICIENT
    assert reg.get("rec.saving").state == DataState.INSUFFICIENT
    assert reg.get("forecast.balance.eom").state == DataState.PARTIAL  # schedule-only, says what is missing
    assert reg.value("balance.liquid") == 30_000_000                    # facts still available


# ------------------------------------------------------------ spending

def test_change_decomposition_is_exact():
    rows = [cm("2026-10", "EXPENSE", 3e6, FOOD, count=10), cm("2026-11", "EXPENSE", 4.2e6, FOOD, count=12)]
    ind = analyze(payload(rows, first="2026-10-01")).registry.get("spend.change.latest")
    food = ind.details["byCategory"][0]
    assert ind.value == 1_200_000
    assert food["frequencyEffect"] == 600_000 and food["valueEffect"] == 600_000  # 2×300k + 12×50k
    assert ind.details["residual"] == 0


def test_fixed_semi_variable_classification():
    months = ("2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", 5e6, RENT) for m in months]
    rows += [cm(m, "EXPENSE", v, FOOD, count=10) for m, v in zip(months, (3.0e6, 3.3e6, 2.9e6))]
    rows += [cm(m, "EXPENSE", v, SHOP, count=2) for m, v in zip(months, (0.5e6, 2.0e6, 0.2e6))]
    base = {r["categoryId"]: r["class"] for r in analyze(payload(rows, first="2026-09-01")).registry.value("spend.baseline")}
    assert base == {RENT: "FIXED", FOOD: "SEMI_FIXED", SHOP: "VARIABLE"}


def test_spending_options_use_personal_median_not_fixed_cut():
    months = ("2026-08", "2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", v, SHOP, count=3) for m, v in zip(months, (1e6, 1.2e6, 0.8e6, 2e6))]
    opts = analyze(payload(rows, first="2026-08-01")).registry.get("rec.spendingOptions")
    shop = opts.value[0]
    assert shop["to"] == 1_100_000 and shop["monthlySaving"] == 900_000       # median(1, 1.2, 0.8, 2) = 1.1M
    assert shop["impact"] == {"3": 2_700_000, "6": 5_400_000, "12": 10_800_000}


# ------------------------------------------------------------ budgets

def budget(items, total=None, start="2026-12-01", end="2026-12-31", bid="b1"):
    spent = sum(i["spentAmount"] for i in items)
    return {"id": bid, "name": "B", "periodType": "MONTHLY", "startDate": start, "endDate": end,
            "totalAmount": total or sum(i["totalAmount"] for i in items), "spentAmount": spent,
            "alertLevel": "OK", "categoryLimits": items}


def test_budget_fixed_cost_paid_early_is_not_extrapolated():
    months = ("2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", 5e6, RENT) for m in months] + [cm(m, "EXPENSE", 3e6, FOOD, count=30) for m in months]
    items = [{"categoryId": RENT, "name": "Nhà ở", "totalAmount": 5e6, "spentAmount": 5e6},
             {"categoryId": FOOD, "name": "Ăn uống", "totalAmount": 4e6, "spentAmount": 1.8e6}]
    reg = analyze(payload(rows, first="2026-09-01", budgets=[budget(items)])).registry
    proj = reg.get("budget.b1.projection")
    assert proj.value == 8_100_000                         # 5M fixed + 1.8M + 100k/day × 13
    assert proj.details["linearReference"] == 11_711_111   # BudgetService: 6.8M / 18 × 31
    assert "risk.budget.b1" not in reg
    assert reg.value("budget.b1.pace") == 1.30             # 75.6% used / 58.1% elapsed
    assert reg.value("budget.b1.dailyAllowance") == 169_231  # 2.2M / 13
    unpaid = [{**items[0], "spentAmount": 0.0}, items[1]]
    assert analyze(payload(rows, first="2026-09-01", budgets=[budget(unpaid)])).registry.value(
        "budget.b1.projection") == 8_100_000              # rent still to come: 5M, not 0


def test_budget_one_off_purchase_not_extrapolated():
    recent = [(f"2026-{m:02d}-{d:02d}", "EXPENSE", FOOD, 100000.0, False, "REGULAR") for m in (9, 10, 11) for d in range(1, 11)]
    recent += [(f"2026-12-{d:02d}", "EXPENSE", FOOD, 100000.0, False, "REGULAR") for d in range(1, 11)]
    recent += [("2026-12-12", "EXPENSE", FOOD, 5e6, False, "REGULAR")]
    items = [{"categoryId": FOOD, "name": "Ăn uống", "totalAmount": 4e6, "spentAmount": 6e6}]
    proj = analyze(payload(recent=recent, budgets=[budget(items)])).registry.get("budget.b1.projection")
    assert proj.details["items"][0]["oneOffExcluded"] == 5_000_000
    assert proj.value == 6_722_222                         # 6M + (1M / 18) × 13, not 6M / 18 × 31


def test_budget_limit_below_usual_vs_spending_above_usual():
    months = ("2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", 4e6, FOOD, count=30) for m in months]
    past = [budget([{"categoryId": FOOD, "name": "Ăn uống", "totalAmount": 3e6, "spentAmount": 4e6}],
                   start=f"{m}-01", end=f"{m}-28", bid=f"p{m}") for m in months]
    low = budget([{"categoryId": FOOD, "name": "Ăn uống", "totalAmount": 3e6, "spentAmount": 2.4e6}])
    reg = analyze(payload(rows, first="2026-09-01", budgets=[low, *past])).registry
    assert reg.value("budget.b1.proposal")[0]["verdict"] == "LIMIT_BELOW_USUAL"
    ok = budget([{"categoryId": FOOD, "name": "Ăn uống", "totalAmount": 5e6, "spentAmount": 4.5e6}])
    assert analyze(payload(rows, first="2026-09-01", budgets=[ok])).registry.value(
        "budget.b1.proposal")[0]["verdict"] == "SPENDING_ABOVE_USUAL"


# ------------------------------------------------------------ forecast

def sched(i, day, amount, cat=EDU, typ="EXPENSE", overdue=False):
    return {"scheduleId": i, "scheduleType": "TRANSACTION", "date": day, "overdue": overdue, "transactionType": typ,
            "amount": amount, "currency": "VND", "categoryId": cat}


def test_schedule_not_double_counted_with_history():
    months = ("2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", 1.5e6, EDU) for m in months] + [cm(m, "EXPENSE", 3e6, FOOD, count=20) for m in months]
    occ = [sched(1, f"2027-{m:02d}-01", 1.5e6) for m in range(1, 7)]
    reg = analyze(payload(rows, first="2026-09-01", schedules=occ)).registry
    assert reg.value("forecast.baseline") == 3_000_000     # education comes only from the schedule


def test_shortfall_date_and_horizon_support():
    months = ("2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", 3e6, FOOD, count=20) for m in months]
    accounts = [{"id": "a", "accountType": "CASH", "balance": 1e6, "currency": "VND", "includedInTotal": True}]
    reg = analyze(payload(rows, first="2026-09-01", accounts=accounts)).registry
    assert reg.value("risk.liquidity.shortfall") == "2026-12-29"  # 1M / (3M / 30.4375 per day) → day 11
    assert reg.get("forecast.balance.d90").state == DataState.OK
    assert reg.get("forecast.balance.d180").state == DataState.INSUFFICIENT  # 3 months support 90 days


def test_overdue_schedule_counts_as_obligation_today():
    reg = analyze(payload(schedules=[sched(9, "2026-12-01", 1.5e6, overdue=True)])).registry
    assert reg.value("obligations.overdue") == 1_500_000
    assert reg.value("liquid.afterObligations30") == 28_500_000
    assert "risk.obligations.overdue" in reg


def test_backtest_mae_mase_hand_computed():
    out = backtest([10.0, 12.0, 11.0, 15.0])
    assert out["naive"]["mae"] == 2 and out["naive"]["mase"] == round(2.5 / (7 / 3), 3)  # errors 1, 4
    assert out["historicalMedian"]["mae"] == 2                                              # errors 0, 4
    assert out["movingAverage3"]["origins"] == 1 and out["movingAverage3"]["mae"] == 4
    assert out["seasonalNaive"]["mae"] is None
    flat = backtest([5.0, 5.0, 5.0, 5.0])
    assert flat["naive"]["mase"] is None and "maseReason" in flat["naive"]


# ------------------------------------------------------------ strategy

def debt(i, remaining, rate=None, itype=None, payment=None, freq=None, status="ACTIVE", due="2028-12-31"):
    return {"id": i, "debtType": "BORROWING", "status": status, "currency": "VND", "remaining": remaining,
            "interestRate": rate, "interestType": itype, "paymentAmount": payment, "paymentFrequency": freq,
            "dueDate": due, "nextPaymentDate": None, "accountId": None}


def test_debt_interest_follows_debtservice_method():
    from finai_analysis.strategy import _debts
    led = analyze(payload(debts=[debt("d", 10e6, 12, "FIXED", 10.1e6, "MONTHLY")])).ledger
    assert simulate_debts(_debts(led), [], 0.0) == {"months": 1, "interest": 100000, "finish": {"d": 1}}


def test_avalanche_beats_snowball_on_interest_when_rates_known():
    from finai_analysis.strategy import _debts
    led = analyze(payload(debts=[debt("a", 5e6, 20, "FIXED", 2e5, "MONTHLY"), debt("b", 2e6, 5, "FIXED", 2e5, "MONTHLY")])).ledger
    ds = _debts(led)
    aval = simulate_debts(ds, ["a", "b"], 1e6)
    snow = simulate_debts(ds, ["b", "a"], 1e6)
    assert aval["interest"] < snow["interest"]
    assert snow["finish"]["b"] < aval["finish"]["b"]


def test_unknown_rate_is_partial_and_payment_below_interest_never_ends():
    reg = analyze(payload(months_rows([20e6] * 5, [10e6] * 5), debts=[debt("x", 3e6)])).registry
    strat = reg.get("debt.strategy")
    assert strat.state == DataState.PARTIAL and "chưa ghi lãi suất" in strat.coverage["missing"][0]
    from finai_analysis.strategy import _debts
    led = analyze(payload(debts=[debt("h", 100e6, 24, "FIXED", 1e6, "MONTHLY")])).ledger
    assert simulate_debts(_debts(led), [], 0.0)["months"] is None


def test_goal_requirement_and_single_allocation():
    goals = [{"id": "g1", "name": "A", "status": "IN_PROGRESS", "priority": "HIGH", "currency": "VND",
              "targetAmount": 12e6, "currentAmount": 0.0, "targetDate": "2027-12-18", "createdDate": "2026-06-30"},
             {"id": "g2", "name": "B", "status": "IN_PROGRESS", "priority": "LOW", "currency": "VND",
              "targetAmount": 12e6, "currentAmount": 0.0, "targetDate": "2027-12-18", "createdDate": "2026-06-30"}]
    rows = months_rows([10e6] * 5, [8.5e6] * 5)              # free cash flow 1.5M every month
    res = analyze(payload(rows, goals=goals, schedules=[sched(3, "2026-12-01", 3e5, overdue=True)]))
    assert res.registry.value("goal.g1") == 1_000_685        # 12M / (365 / 30.4375)
    plan = res.registry.value("goal.plan")
    assert plan[0] == {"use": "OVERDUE_OBLIGATIONS", "allocated": 300000, "required": 300000, "covered": True}
    assert plan[1]["goalId"] == "g1" and plan[1]["allocated"] == 1_000_685
    assert plan[2]["goalId"] == "g2" and plan[2]["covered"] is False
    assert sum(a["allocated"] for a in plan) <= 1_500_000 + len(plan)


def test_saving_options_bounded_by_history():
    rows = months_rows([20e6, 20e6, 20e6, 20e6, 20e6], [15e6, 16e6, 14e6, 17e6, 15e6])
    opts = {o["option"]: o for o in analyze(payload(rows)).registry.value("rec.saving")}
    assert opts["conservative"]["monthly"] == 3_000_000 and opts["conservative"]["achievedMonths"] == "5/5"
    assert opts["balanced"]["monthly"] == 5_000_000 and opts["balanced"]["achievedMonths"] == "3/5"


# ------------------------------------------------------------ scenarios and risk

def test_scenarios_never_mutate_inputs():
    rows = months_rows([20e6] * 5, [10e6] * 5)
    p = payload(rows)
    snapshot = copy.deepcopy(p)
    res = analyze(p)
    before = {i.id for i in res.registry}
    sim = Simulator(res)
    out = sim.purchase(5e6)
    assert out["details"]["writesData"] is False and out["kind"] == "SCENARIO"
    assert p == snapshot
    assert {i.id for i in res.registry} - before == {out["id"]}


def test_phase3_obligations_never_become_spending_cut_options():
    months = ("2026-08", "2026-09", "2026-10", "2026-11")
    rows = []
    for m, k in zip(months, (1.0, 1.2, 0.8, 2.0)):           # every category jumps in the last month
        rows += [cm(m, "EXPENSE", 4e6 * k, RENT, count=3), cm(m, "EXPENSE", 1e6 * k, EDU, count=3),
                 cm(m, "EXPENSE", 1e6 * k, HEALTH, count=3), cm(m, "EXPENSE", 1e6 * k, DEBTCAT, count=3),
                 cm(m, "EXPENSE", 3e6 * k, FOOD, count=30), cm(m, "EXPENSE", 1e6 * k, SHOP, count=4)]
    ind = analyze(payload(rows, first="2026-08-01")).registry.get("rec.spendingOptions")
    assert [o["categoryId"] for o in ind.value] == [SHOP, FOOD]          # discretionary first, then essential
    assert {o["nature"] for o in ind.value} == {"DISCRETIONARY", "ESSENTIAL"}
    assert set(ind.details["excludedObligations"]) == {"Nhà ở", "Giáo dục", "Sức khỏe", "Trả nợ"}
    # a discretionary category with an active expense schedule is a commitment, not a cut option
    occ = [sched(1, "2027-01-05", 1e6, cat=SHOP)]
    ind2 = analyze(payload(rows, first="2026-08-01", schedules=occ)).registry.get("rec.spendingOptions")
    assert SHOP not in [o["categoryId"] for o in ind2.value]


def test_phase3_debt_payment_category_not_counted_twice():
    months = ("2026-08", "2026-09", "2026-10", "2026-11")
    rows = [cm(m, "EXPENSE", 3e6, FOOD, count=20) for m in months] + [cm(m, "EXPENSE", 2e6, DEBTCAT) for m in months]
    loan = debt("L", 20e6, 12, "FIXED", 2e6, "MONTHLY")
    occ = [{"source": "DEBT", "debtId": "L", "debtType": "BORROWING", "dueDate": f"2027-0{k}-10", "amount": 2e6,
            "direction": "EXPENSE", "status": "DUE", "debtStatus": "ACTIVE", "occurrenceNumber": k} for k in range(1, 4)]
    reg = analyze(payload(rows, first="2026-08-01", debts=[loan], debt_occ=occ)).registry
    ess = reg.get("health.essentialMonthly")
    assert ess.value == 5_000_000 and ess.details["debtCategoryExcluded"] is True    # 3M food + 2M minimum, not 7M
    assert reg.value("forecast.baseline") == 3_000_000                              # repayment only via the debt plan
    # without a recorded debt plan the logged repayments stay in the essential median
    reg2 = analyze(payload(rows, first="2026-08-01")).registry
    assert reg2.value("health.essentialMonthly") == 5_000_000 and reg2.value("forecast.baseline") == 5_000_000


def test_phase3_goal_contributions_are_split_not_double_counted():
    rows = months_rows([20e6] * 5, [12e6] * 5) + [cm(m, "EXPENSE", 3e6, SAVE, kind="GOAL_TRANSFER")
                                                  for m in ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11")]
    reg = analyze(payload(rows)).registry
    assert reg.value("flow.consumption.2026-11") == 12_000_000                     # contribution is not consumption
    split = reg.get("saving.additional")
    assert split.details == {"availableMonthly": 8_000_000, "reservedMonthly": 3_000_000, "additionalMonthly": 5_000_000}


def test_phase3_scenario_not_conclusive_when_a_decisive_input_is_partial():
    rows = months_rows([20e6] * 5, [10e6] * 5)
    clean = Simulator(analyze(payload(rows))).purchase(5e6)["details"]["result"]
    assert clean["conclusive"] is True and clean["options"]["buyNow"]["ok"] is not None
    # an open loan without an instalment plan leaves essential spending PARTIAL → no yes/no verdict
    res = analyze(payload(rows, debts=[debt("x", 3e6)]))
    assert res.registry.get("health.essentialMonthly").state == DataState.PARTIAL
    out = Simulator(res).purchase(5e6)["details"]["result"]
    assert out["conclusive"] is False and "health.essentialMonthly" in out["unsettledInputs"]
    assert out["options"]["buyNow"]["ok"] is None
    # the same rule applies to every scenario kind, not only purchases
    loss = Simulator(res).income_loss(3)["details"]["result"]
    assert loss["conclusive"] is False and "health.essentialMonthly" in loss["unsettledInputs"]


def test_income_loss_arithmetic():
    rows = [cm(m, "EXPENSE", 10e6, FOOD) for m in ("2026-08", "2026-09", "2026-10", "2026-11")]
    res = analyze(payload(rows))
    out = Simulator(res).income_loss(3)["details"]["result"]
    assert out["runwayEssential"] == 3.0 and out["afterEssentialOnly"] == 0  # 30M / 10M essential


def test_robust_gate_and_recurring_filter():
    gate = robust_gate(300, 100, 10)
    assert gate["ratio"] == 3.0 and gate["statistical"] and round(gate["robustZ"], 2) == 13.49 and gate["extreme"]
    assert one_off_flags([1e5] * 6 + [1.45e6] * 3) == [False] * 9
    assert one_off_flags([1e5] * 6 + [5e6]) == [False] * 6 + [True]


def test_emergency_fund_risk_and_ranking():
    rows = [cm(m, "EXPENSE", 15e6, FOOD) for m in ("2026-08", "2026-09", "2026-10", "2026-11")]
    reg = analyze(payload(rows)).registry
    risk = reg.get("risk.emergencyFund")
    assert risk.value == 2.0 and risk.priority == 2  # 30M / 15M essential


# ------------------------------------------------------------ typed indicators and verifier

def test_registry_refuses_untyped_indicators():
    reg = Registry()
    with pytest.raises(IndicatorError):
        reg.add(Indicator("f", Kind.FACT, 1, "VND", "x", {"asOf": TODAY}))          # no source
    reg.add(Indicator("f", Kind.FACT, 1, "VND", "x", {"asOf": TODAY}, source=("s",)))
    with pytest.raises(IndicatorError):
        reg.add(Indicator("s", Kind.SCENARIO, 1, "VND", "x", method="m", inputs=("f",), details={"result": 1}))
    with pytest.raises(IndicatorError):
        reg.add(Indicator("r", Kind.RISK, 1, "VND", "x", method="m", inputs=("f",), priority=1))  # no trigger
    with pytest.raises(IndicatorError):
        reg.add(Indicator("d", Kind.DERIVED, 0, "VND", "x", method="m", inputs=("f",), state=DataState.NO_DATA))


def test_every_value_traces_to_facts_on_full_analysis():
    rows = months_rows([20e6] * 5, [10e6] * 5)
    goals = [{"id": "g", "name": "A", "status": "IN_PROGRESS", "priority": "HIGH", "currency": "VND",
              "targetAmount": 10e6, "currentAmount": 1e6, "targetDate": "2027-06-30", "createdDate": "2026-06-30"}]
    res = analyze(payload(rows, goals=goals, debts=[debt("d", 5e6, 10, "FIXED", 5e5, "MONTHLY")]))
    assert check_registry(res.registry) == []
    json.dumps(res.registry.to_list(), ensure_ascii=False)  # serialisable for Phase 3


def test_verifier_checks_kind_obligations_not_keywords():
    rows = months_rows([20e6] * 5, [15e6, 16e6, 14e6, 17e6, 15e6])
    reg = analyze(payload(rows)).registry
    d30 = reg.value("forecast.balance.d30")
    assert "FRAMING forecast.balance.d30: FORECAST presented as fact" in check_claim(reg, Claim("forecast.balance.d30", "fact", d30))[0]
    assert check_claim(reg, Claim("forecast.balance.d30", "forecast", d30, {"horizon"})) == ["MISSING_METHOD forecast.balance.d30"]
    assert check_claim(reg, Claim("forecast.balance.d30", "forecast", d30, {"horizon", "method"})) == []
    assert check_claim(reg, Claim("forecast.balance.d30", "forecast", d30 + 5e6, {"horizon", "method"}))[0].startswith("VALUE")
    assert check_claim(reg, Claim("forecast.balance.d180", "forecast", 1.0, {"horizon", "method"}))[0].startswith("NO_VALUE")
    over = Claim("rec.saving", "recommendation", None, {"conditions"}, amount=9e6)  # accelerated is 5M + 0
    assert check_claim(reg, over)[0].startswith("OVER_CAPACITY")
    over.mentions.add("assumptions")
    assert check_claim(reg, over) == []


def test_envelope_requires_receipt_backed_read():
    rows = months_rows([20e6] * 5, [10e6] * 5)
    good = {"status": "SUCCESS", "tool": "get_financial_overview", "data": {"analysis": payload(rows)},
            "evidence": {"version": "finai-evidence-v1", "sourceClosure": "finai-report-sources-v1", "receipt": "r.sig",
                         "observedAt": "2026-12-18T10:00:00Z"}}
    assert analyze_envelope(good).provenance["receipt"] == "r.sig"
    for broken in ({**good, "evidence": {**good["evidence"], "receipt": None}},
                   {**good, "evidence": {**good["evidence"], "sourceClosure": "x"}},
                   {**good, "tool": "get_goals"}):
        with pytest.raises(EnvelopeError):
            analyze_envelope(broken)


def test_gemini_cannot_request_the_analysis_section():
    from pydantic import ValidationError
    from finai.agent.action_agent import GetFinancialOverviewArgs
    with pytest.raises(ValidationError):
        GetFinancialOverviewArgs(sections=["analysis"])


def test_modules_compute_only_what_is_needed_and_selection_is_bounded():
    rows = months_rows([20e6] * 5, [10e6] * 5)
    reg = analyze(payload(rows), modules=["budget"]).registry
    assert not any(i.id.startswith(("forecast.", "rec.saving", "goal.plan", "debt.strategy")) for i in reg)
    full = analyze(payload(rows)).registry
    chosen = select(full, "forecast")
    assert 0 < len(chosen) <= 30 and all(i.startswith(("forecast.", "obligations.", "risk.", "backtest.", "balance.liquid", "limit."))
                                         for i in chosen)


def test_core_is_fast_on_a_large_payload():
    cats = [f"c{i}" for i in range(60)]
    rows = [cm(m, "EXPENSE", 1e5 * (i + 1), c, count=5) for m in ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12")
            for i, c in enumerate(cats)] + [cm(m, "INCOME", 50e6, SAL) for m in ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11")]
    recent = [((date(2026, 12, 18) - timedelta(days=i % 119)).isoformat(), "EXPENSE", cats[i % 60], 1e5 + i, False, "REGULAR")
              for i in range(600)]
    p = payload(rows, recent=recent, schedules=[sched(i, f"2027-0{1 + i % 6}-10", 1e5) for i in range(60)])
    start = time.perf_counter()
    analyze(p)
    assert (time.perf_counter() - start) * 1000 < 200
