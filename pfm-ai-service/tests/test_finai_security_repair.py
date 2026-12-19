"""Security, data accuracy and evidence repair (2026-12-18).

Each test names the rule it protects. Numbers mirror the finsec clone fixture
(credit card -2.500.000 VND, a 120 USD account, two overdue debts, family group).
D5 matrix per metric family: correct / wrong value / right value wrong metric /
wrong scope / wrong period / wrong currency / attributed to someone else."""
from datetime import date

import pytest

from finai.conversation import finai_conversation as conversation
from finai.security.finai_evidence import EvidenceRegistry, metric_kind
from finai.security.finai_read_safety import ReadMemo, tool_projection

TODAY = date(2026, 12, 18)


def descriptor(name, coverage, *, scope="PRINCIPAL", resource=None, period=None, root=None, currency="VND", filters=None):
    out = {"name": name, "scope": scope, "coverage": coverage, "filters": filters or {}, "currency": currency}
    if resource:
        out["resourceId"] = resource
    if period:
        out["period"] = {"fromDate": period[0], "toDate": period[1]}
    if root:
        out["root"] = root
    return out


def read(tool, args, data, *profiles, memo=None):
    memo = memo or ReadMemo()
    evidence = {"version": "finai-evidence-v1", "observedAt": "2026-12-18T03:00:00Z", "profiles": list(profiles),
                "receipt": "receipt-" + tool, "sourceClosure": "finai-report-sources-v1"}
    memo.call(tool, args, lambda: {"status": "SUCCESS", "tool": tool, "data": data, "evidence": evidence})
    return memo


def entries(memo):
    return list(memo.evidence.values())


def check(text, memo):
    return conversation.financial_text_error(text, entries(memo))


def semantic(text, memo):
    return conversation.semantic_binding_error(text, entries(memo), today=TODAY)


def account(name, kind, balance, currency="VND", included=True, active=True):
    return {"id": name, "name": name, "accountType": kind, "currencyCode": currency, "balance": balance,
            "isIncludedInTotal": included, "isActive": active}


ROWS = [account("Vietcombank Priority", "BANK_ACCOUNT", 78366228.0), account("Ví tiền mặt", "CASH", 14464998.0),
        account("Ví MoMo", "E_WALLET", 15995998.0), account("Tài khoản dự phòng", "BANK_ACCOUNT", 8400000.0),
        account("SEC Thẻ tín dụng", "CREDIT_CARD", -2500000.0)]
SUMMARY = {"totalAssets": 117227224.0, "totalLiabilities": 2500000.0, "netWorth": 114727224.0, "currencyCode": "VND"}


def accounts_memo(rows=ROWS, summary=SUMMARY, with_assets=True):
    profiles = [descriptor("accounts", "EXHAUSTIVE")]
    if with_assets:
        profiles.append(descriptor("assets", "AGGREGATE"))
    return read("get_accounts", {}, {"accounts": rows, "summary": summary}, *profiles)


# --- B3: total assets is Spring's figure ------------------------------------------------

def test_spring_total_assets_with_credit_card_is_accepted():
    assert check("Tổng tài sản của bạn là 117.227.224 VND.", accounts_memo()) is None


def test_liabilities_and_net_worth_are_spring_metrics():
    memo = accounts_memo()
    assert check("Bạn đang có khoản nợ thẻ 2.500.000 VND, tài sản ròng 114.727.224 VND.", memo) is None


def test_row_sum_including_negative_card_is_not_total_assets():
    # 114.727.224 is the net worth; calling it total assets is a wrong meaning.
    assert check("Tổng tài sản của bạn là 114.727.224 VND.", accounts_memo()) == "unsupported_metric_meaning"


def test_total_assets_wrong_value_is_rejected():
    assert check("Tổng tài sản của bạn là 120.000.000 VND.", accounts_memo()) == "unsupported_financial_value"


def test_row_sum_with_excluded_wallet_is_not_offered_as_a_total():
    rows = ROWS[:4] + [account("SEC Ví loại trừ", "CASH", 3000000.0, included=False)]
    memo = accounts_memo(rows, with_assets=False)
    amounts, _, _ = conversation.numeric_evidence(entries(memo), [])
    assert sum(r["balance"] for r in rows) not in amounts


def test_plain_rows_still_offer_their_sum_without_spring_total():
    memo = accounts_memo(ROWS[:4], with_assets=False)
    amounts, _, _ = conversation.numeric_evidence(entries(memo), [])
    assert 117227224 in amounts


def test_foreign_currency_amount_needs_a_foreign_metric():
    rows = ROWS + [account("SEC USD", "BANK_ACCOUNT", 120.0, currency="USD")]
    memo = read("get_accounts", {}, {"accounts": rows, "summary": SUMMARY},
                descriptor("accounts", "EXHAUSTIVE", currency=None), descriptor("assets", "AGGREGATE"))
    assert semantic("Tài khoản SEC USD có 150 USD.", memo) == "unsupported_currency_value"


# --- B1: debts ----------------------------------------------------------------------------

DEBTS = {"borrowing": {"total_count": 2, "active_count": 2, "total_principal": 9500000.0, "total_paid": 3266666.0,
                       "total_remaining": 6233334.0, "monthly_payment": 0, "total_interest_paid": 0.0,
                       "overdue_count": 2, "overdue_remaining": 6233334.0},
         "lending": {"total_count": 1, "active_count": 1, "total_principal": 1000000.0, "total_paid": 0,
                     "total_remaining": 1000000.0, "monthly_payment": None, "total_interest_paid": 0,
                     "overdue_count": 0, "overdue_remaining": 0},
         "net_position": {"net_debt": 5233334.0}, "upcoming_payments": []}


def debts_memo():
    return read("get_debts", {"summaryOnly": True}, DEBTS, descriptor("debtSummary", "AGGREGATE"))


def test_overdue_debt_total_is_evidence():
    assert check("Bạn còn 2 khoản nợ quá hạn, tổng còn phải trả 6.233.334 đ.", debts_memo()) is None


def test_payable_plus_receivable_is_not_a_total():
    assert check("Tổng nợ của bạn là 7.233.334 đ.", debts_memo()) == "unsupported_financial_value"


def test_principal_is_not_the_overdue_amount():
    assert check("Nợ quá hạn của bạn là 9.500.000 đ.", debts_memo()) == "unsupported_metric_meaning"


def test_overdue_metrics_are_counted_and_typed():
    facet = entries(debts_memo())[0].facets[0]
    names = {m.name: m for m in facet.metrics}
    assert names["borrowing.overdue_count"].unit == "COUNT"
    assert metric_kind("get_debts", "debtSummary", names["borrowing.overdue_remaining"]) == "debt_overdue"


# --- B5/D2: budget usage is not a category share --------------------------------------------

def budget_and_cashflow():
    memo = read("get_budgets", {"summaryOnly": True},
                {"currentPeriod": {"startDate": "2026-12-01", "endDate": "2026-12-31", "totalBudgeted": 10000000.0,
                                   "totalSpent": 7250000.0, "totalRemaining": 2750000.0, "percentageUsed": 72.5},
                 "byCategory": [{"category": "Ăn uống", "budgeted": 4000000.0, "spent": 3600000.0, "percentage": 90.0}]},
                descriptor("budgetSummary", "AGGREGATE", period=("2026-12-01", "2026-12-31")))
    data = {"cashflow": {"summary": {"totalIncome": 28000000.0, "totalExpense": 13836904.0, "netCashFlow": 14163096.0},
                         "byCategory": [{"categoryName": "Ăn uống", "totalAmount": 4317000.0, "percentage": 31.2,
                                         "transactionCount": 20, "averageAmount": 215850.0},
                                        {"categoryName": "Di chuyển", "totalAmount": 2767381.0, "percentage": 20.0,
                                         "transactionCount": 9, "averageAmount": 307487.0}]},
            "comparisonCashflow": {"summary": {"totalIncome": 28000000.0, "totalExpense": 17290448.0,
                                               "netCashFlow": 10709552.0}, "byCategory": []}}
    return read("get_financial_overview", {"fromDate": "2026-12-01", "toDate": "2026-12-18"}, data,
                descriptor("cashflow", "AGGREGATE", period=("2026-12-01", "2026-12-18"), root="cashflow"),
                descriptor("comparisonCashflow", "AGGREGATE", period=("2026-11-01", "2026-11-30"), root="comparisonCashflow"),
                memo=memo)


def test_budget_usage_percent_is_evidence():
    assert check("Bạn đã dùng 72,5% tổng ngân sách tháng này.", budget_and_cashflow()) is None


def test_budget_usage_is_not_a_category_share():
    assert check("Ăn uống chiếm 72,5% chi tiêu.", budget_and_cashflow()) == "unsupported_metric_meaning"


def test_category_share_is_evidence():
    assert check("Ăn uống chiếm 31,2% tổng chi tiêu.", budget_and_cashflow()) is None


def test_share_of_another_category_is_rejected():
    assert check("Di chuyển chiếm 31,2% tổng chi tiêu.", budget_and_cashflow()) == "unsupported_label_binding"


def test_average_amount_is_evidence():
    assert check("Mỗi giao dịch ăn uống trung bình 215.850 đ.", budget_and_cashflow()) is None


def test_last_month_total_is_not_this_month():
    memo = budget_and_cashflow()
    assert check("Tháng trước bạn tổng chi 17.290.448 đ.", memo) is None
    assert semantic("Tháng 12/2026 bạn tổng chi 17.290.448 đ.", memo) == "unsupported_period_binding"


def test_net_cash_flow_is_not_savings():
    assert check("Tháng này bạn đã tiết kiệm được 14.163.096 đ.", budget_and_cashflow()) == "unsupported_metric_meaning"
    assert check("Dòng tiền ròng tháng này là 14.163.096 đ.", budget_and_cashflow()) is None


# --- Group scope and people -----------------------------------------------------------------

GROUP = "group-family"


def group_memo():
    memo = read("get_group_finances", {"groupId": GROUP, "section": "overview"},
                {"monthlyStatistics": {"totalIncome": 6000000.0, "totalExpense": 1080000.0, "remaining": 4920000.0,
                                       "fundBalance": 5000000.0}},
                descriptor("overview", "AGGREGATE", scope="GROUP", resource=GROUP))
    read("get_group_finances", {"groupId": GROUP, "section": "members"},
         [{"userId": "u-mai", "name": "Mai", "role": "ADMIN"}, {"userId": "u-minh", "name": "Minh", "role": "OWNER"}],
         descriptor("members", "EXHAUSTIVE", scope="GROUP", resource=GROUP, currency=None), memo=memo)
    read("get_group_finances", {"groupId": GROUP, "section": "balances"},
         {"totalGroupExpenses": 1080000.0,
          "balances": [{"userId": "u-mai", "balance": 300000.0, "totalPaid": 840000.0, "totalOwed": 540000.0},
                       {"userId": "u-minh", "balance": -300000.0, "totalPaid": 240000.0, "totalOwed": 540000.0}]},
         descriptor("balances", "AGGREGATE", scope="GROUP", resource=GROUP), memo=memo)
    return memo


def test_group_fund_balance_is_evidence():
    assert check("Quỹ nhóm hiện còn 5.000.000 đ.", group_memo()) is None


def test_group_figure_is_not_personal():
    assert semantic("Số dư cá nhân của bạn là 5.000.000 đ.", group_memo()) == "unsupported_scope_binding"


def test_member_balance_belongs_to_its_member():
    memo = group_memo()
    assert semantic("Mai đã trả 840.000 đ cho nhóm.", memo) is None
    assert semantic("Minh đã trả 840.000 đ cho nhóm.", memo) == "unsupported_label_binding"


# --- A2: what reaches Gemini ----------------------------------------------------------------

def test_child_and_location_fields_never_reach_the_model():
    payload = {"content": [{"childName": "Bé A", "dateOfBirth": "2014-05-12", "balance": 400000.0,
                            "childUsername": "kid_a", "avatarKey": "a.png", "userId": "u-1"}],
               "transactions": [{"amount": 50000.0, "latitude": 21.02, "longitude": 105.8, "date": "2026-12-01",
                                 "location": {"latitude": 21.03, "longitude": 105.85, "address": "12 Ngõ Trạm"}},
                                {"amount": 70000.0, "location": {"lat": 21.04, "lng": 105.86, "address": "Số 5 phố Huế"}}]}
    projected = tool_projection(payload, complete=True)
    text = repr(projected)
    for leaked in ("2014-05-12", "kid_a", "a.png", "21.02", "105.8", "21.03", "12 Ngõ Trạm", "21.04", "phố Huế"):
        assert leaked not in text
    assert "400000" in text


def test_month_labels_survive_projection():
    projected = tool_projection({"byPeriod": [{"period": "2026-11", "income": 1.0, "expense": 2.0}]}, complete=True)
    assert "2026-11" in repr(projected)


@pytest.mark.parametrize("text", ["Tháng 13/2026 bạn tổng chi 17.290.448 đ."])
def test_invalid_month_cue_is_ignored(text):
    assert conversation._period_cues(conversation.fold(text), TODAY) == []


# --- B4: the list's totals are not the period report -----------------------------------------

def transactions_memo():
    data = {"transactions": {"content": [], "summary": {"totalIncome": 28000000.0, "totalExpense": 17290448.0,
                                                        "netCashFlow": 10709552.0, "transactionCount": 60,
                                                        "fromDate": "2026-11-01", "toDate": "2026-11-30"}},
            "analysis": {"summary": {"totalIncome": 28000000.0, "totalExpense": 17050448.0, "netCashFlow": 10949552.0,
                                     "transactionCount": 56}}}
    period = ("2026-11-01", "2026-11-30")
    return read("get_transactions", {"fromDate": period[0], "toDate": period[1]}, data,
                descriptor("transactions", "PAGE", root="transactions", period=period),
                descriptor("transactionSummary", "AGGREGATE", root="transactions.summary", period=period),
                descriptor("transactionReport", "AGGREGATE", root="analysis", period=period))


def test_report_expense_is_the_month_total():
    assert check("Tháng 11/2026 bạn tổng chi 17.050.448 đ.", transactions_memo()) is None


def test_listed_total_with_excluded_rows_is_not_the_month_expense():
    # 17.290.448 includes a report-excluded 240.000 đ expense: it is the list's total, not spending.
    assert check("Tháng 11/2026 bạn tổng chi 17.290.448 đ.", transactions_memo()) == "unsupported_metric_meaning"
    assert check("60 giao dịch trong danh sách có tổng tiền ra 17.290.448 đ.", transactions_memo()) is None


# --- Facts the system offers must survive the verifier when quoted verbatim ----------------------

@pytest.mark.parametrize("memo_factory", [accounts_memo, debts_memo, budget_and_cashflow, group_memo, transactions_memo],
                         ids=["accounts", "debts", "budgets+cashflow", "group", "transactions"])
def test_every_offered_fact_quoted_verbatim_passes(memo_factory):
    # The round-5 fixture model echoes each fact as "label: value."; a label must never carry a
    # meaning (cue) that the verifier then refuses for its own value.
    memo = memo_factory()
    items = entries(memo)
    lines = [f"{fact.label}: {fact.value}." for entry in items
             for fact in conversation.offered_facts(entry.data, entry.facets).values()]
    assert lines
    text = "Mình xem được các thông tin sau:\n" + "\n".join(lines)
    assert conversation.financial_text_error(text, items) is None, text


def test_personal_figure_is_not_the_group_spending():
    memo = group_memo()
    read("get_accounts", {}, {"accounts": ROWS[:4], "summary": SUMMARY},
         descriptor("accounts", "EXHAUSTIVE"), descriptor("assets", "AGGREGATE"), memo=memo)
    assert semantic("Chi tiêu nhóm tháng này là 15.995.998 đ.", memo) == "unsupported_scope_binding"
    assert semantic("Tổng số dư nhóm Ví điện tử là 15.995.998 đ.", memo) is None


def test_advisor_sees_the_goal_aggregates_it_read():
    """Live L08: with goals recorded, the Advisor had no goal figures and said none existed."""
    from types import SimpleNamespace
    from finai.advisor import finai_advisor as advisor
    from finai.conversation.finai_conversation import advisor_reply_issues
    facets = [SimpleNamespace(profile=name, authorization_receipt="r", scope="PRINCIPAL", outcome="OK", resource_id=None)
              for name in ("snapshot", "goals")]
    snapshot = {"currency": "VND", "scope": "PERSONAL_RECOGNIZED", "cashflow": {"currentMonth": {
        "window": {"fromDate": "2026-12-01", "toDate": "2026-12-18"}}}}
    goals = {"summary": {"totalGoals": 2, "inProgress": 1, "completed": 1, "totalTargetAmount": 19250000,
                         "totalSaved": 9450000, "overallProgress": 49.09}}
    metrics = advisor.build_metrics({"snapshot": snapshot, "goals": goals}, facets, "scenario", [], {})
    assert metrics["goals.count"]["value"] == 2 and metrics["goals.totalSaved"]["value"] == 9450000
    assert advisor_reply_issues("Bạn có 2 mục tiêu, đã tích lũy 9.450.000 đ trên tổng 19.250.000 đ, "
                                "tiến độ chung khoảng 49,09%.", metrics) == {}
    assert advisor_reply_issues("Bạn đã tích lũy 9.500.000 đ cho các mục tiêu.", metrics)
    assert advisor_reply_issues("Dữ liệu hiện tại chưa ghi nhận thông tin về các mục tiêu tiết kiệm của bạn.",
                                metrics) == {"unsupported_absence_claim": 1}
    assert advisor_reply_issues("Bạn chưa đạt mục tiêu Quỹ dự phòng, hãy tiếp tục.", metrics) == {}
    # Without the goals receipt nothing is offered.
    assert not any(key.startswith("goals.") for key in advisor.build_metrics(
        {"snapshot": snapshot, "goals": goals}, facets[:1], "scenario", [], {}))
    # Budget and trend answers keep their own metric set.
    assert not any(key.startswith("goals.") for key in advisor.build_metrics(
        {"snapshot": snapshot, "goals": goals}, facets, "budget", [], {}))
