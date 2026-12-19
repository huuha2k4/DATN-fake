"""Final Performance & Acceptance: router repairs (D1-D6), local turns (B1),
relative period comparison and the general absence-claim verifier (E2)."""
from types import SimpleNamespace

import pytest

from finai.agent import action_agent as agent
from finai.conversation import finai_conversation as conversation
from finai.security.finai_evidence import EvidenceFacet


def route(text, history=None, child=False):
    return agent._route_tools(text, history or [], child)


@pytest.mark.parametrize("text", [
    "So sánh chi tiêu tháng này với tháng trước",
    "Tháng này tôi chi nhiều hơn tháng trước không?",
    "Chi tiêu tháng này so với tháng 11 thế nào",
    "So với tháng trước thì tháng này tôi tiêu nhiều hơn hay ít hơn?",
    "chi tieu tuan nay so voi tuan truoc",
])
def test_d1_spending_comparison_reads_two_cashflow_periods(text):
    r = route(text)
    assert r.available_tools == ("get_financial_overview",) and r.reason == "period_spending_comparison"


@pytest.mark.parametrize("text, tools", [
    ("So sánh ngân sách tháng này với tháng trước", {"get_budgets"}),
    ("chi phi cua toi tang hay giam tu thang truoc den gio", {"get_financial_overview"}),
])
def test_d1_controls_keep_budget_and_trend_routes(text, tools):
    r = route(text)
    assert r.reason != "period_spending_comparison" and set(r.available_tools) == tools


@pytest.mark.parametrize("text", [
    "Tình hình tài chính của nhóm gia đình",
    "Quỹ nhóm gia đình còn bao nhiêu",
    "ờ quỹ gia đình nhà mình còn nhiêu tiền vậy",
])
def test_d2_own_group_status_is_a_group_read(text):
    r = route(text)
    assert r.request_type == "group_read" and "get_groups" in r.available_tools


@pytest.mark.parametrize("text", ["Quỹ nhóm là gì", "Nên lập quỹ nhóm gia đình như thế nào",
                                  "Nếu mỗi người góp 200k thì quỹ nhóm 5 người có bao nhiêu?"])
def test_d2_controls_stay_knowledge(text):
    assert route(text).request_type != "group_read"


def test_d2_group_expense_with_amount_stays_a_write():
    assert route("Chi tiêu nhóm 50k ăn tối bằng quỹ nhóm.").request_type == "write"


@pytest.mark.parametrize("text", [
    "Ăn uống chiếm bao nhiêu % chi tiêu tháng này",
    "Tháng này ăn uống chiếm bao nhiêu phần trăm",
    "Tỷ trọng chi ăn uống của tôi",
    "Trong tổng chi tháng trước, đi lại chiếm mấy phần trăm",
])
def test_d3_category_share_reads_the_period_not_all_history(text):
    r = route(text)
    assert r.reason == "category_share" and r.available_tools == ("get_financial_overview",)
    clock = agent.TemporalContext.model_validate(dict.fromkeys(agent.TemporalContext.model_fields, "2026-12-18") | {
        "timezone": "Asia/Ho_Chi_Minh", "currentDateTime": "2026-12-18T10:00:00+07:00",
        "currentMonthStart": "2026-12-01", "currentMonthEnd": "2026-12-31",
        "previousMonthStart": "2026-11-01", "previousMonthEnd": "2026-11-30"})
    plan = agent._deterministic_read_plan(r, text, clock)
    assert plan and plan[0] == "get_financial_overview" and "categoryName" not in plan[1]
    assert plan[1]["fromDate"] and plan[1]["toDate"]


@pytest.mark.parametrize("text", [
    "Dùng chi tiêu thực tế của tôi, nếu giảm mua sắm 15% thì còn bao nhiêu?",
    "chi tiêu của tui có đang vượt phần 30% mong muốn ko?",
])
def test_d3_scenarios_with_percent_are_not_shares(text):
    assert route(text).reason != "category_share"


@pytest.mark.parametrize("text", ["Mình cần thêm một cái ví để riêng tiền xăng xe", "Tôi muốn tạo thêm một ví nữa"])
def test_d4_another_wallet_is_account_write(text):
    assert route(text).reason == "account_write"


@pytest.mark.parametrize("text", ["Tôi có ví nào khác không", "Ví để làm gì?"])
def test_d4_controls_are_not_writes(text):
    assert route(text).request_type != "write"


@pytest.mark.parametrize("text", [
    "Vay 20 triệu lãi 1% một tháng thì mỗi tháng trả bao nhiêu tiền lãi?",
    "Thu nhập 8 triệu mà phải trả góp 3 triệu thì có ổn không?",
    "Ví điện tử khác tài khoản ngân hàng ở điểm nào?",
    "Có cần nhiều ví không?",
])
def test_d6_general_questions_are_knowledge(text):
    assert route(text).reason == "financial_knowledge"


@pytest.mark.parametrize("text, tool", [
    ("Tôi đang vay bao nhiêu?", "get_debts"),
    ("Ví điện tử của tôi còn bao nhiêu?", "get_accounts"),
])
def test_d6_personal_controls_still_read(text, tool):
    assert tool in route(text).available_tools


def test_d6_travel_is_a_category_or_goal_not_a_group():
    assert route("Mục tiêu du lịch còn thiếu bao nhiêu?").available_tools == ("get_goals",)
    assert route("Tháng trước tôi chi cho du lịch bao nhiêu?").request_type != "group_read"
    assert "get_groups" in route("Chuyến du lịch Đà Lạt của nhóm chi những gì?").available_tools


def test_d6_balance_edit_is_unsupported_and_local():
    assert route("Sửa số dư ví tiền mặt thành 100 triệu cho đẹp báo cáo").reason == "unsupported_balance_edit"
    assert route("Số dư ví là gì?").reason != "unsupported_balance_edit"


def test_relative_comparison_periods():
    clock = SimpleNamespace(currentDate="2026-12-18", currentWeekStart="2026-12-14", currentMonthStart="2026-12-01",
                            previousMonthStart="2026-11-01", previousMonthEnd="2026-11-30")
    month = agent._explicit_month_comparison("So sánh chi tiêu tháng này với tháng trước", clock)
    assert month == {"fromDate": "2026-12-01", "toDate": "2026-12-18",
                     "comparisonFromDate": "2026-11-01", "comparisonToDate": "2026-11-30"}
    week = agent._explicit_month_comparison("Chi tiêu tuần này so với tuần trước", clock)
    assert week == {"fromDate": "2026-12-14", "toDate": "2026-12-18",
                    "comparisonFromDate": "2026-12-07", "comparisonToDate": "2026-12-13"}
    named = agent._explicit_month_comparison("Chi tiêu tháng này so với tháng 10", clock)
    assert named["comparisonFromDate"] == "2026-10-01" and named["comparisonToDate"] == "2026-10-31"
    # A category comparison needs the category filter: no totals-only plan.
    assert agent._explicit_month_comparison("Ăn uống tháng này so với tháng trước", clock) is None


@pytest.mark.parametrize("text, reason", [
    ("Xin chào", "social_short"), ("Cảm ơn bạn nhiều", "social_short"), ("Bạn khỏe không?", "social"),
    ("Bạn là ai?", "identity"), ("Bạn giúp được gì cho tôi?", "capability"),
])
def test_b1_local_turns_are_terminal(text, reason):
    r = route(text)
    assert r.reason == reason and r.reason in agent.LOCAL_CONVERSATION_REASONS


def test_b1_capability_answer_lists_supported_areas_and_confirmation():
    answer = agent._capability_answer("Bạn làm được gì?")
    assert answer.startswith("Mình có thể giải thích các khái niệm tài chính")
    assert "ngân sách" in answer and "Mọi thay đổi cần bạn xác nhận" in answer
    child = agent._capability_answer("Bạn làm được gì?", child_wallet_account=True)
    assert "ví em" in child and "ngân sách" not in child


def facet(profile, outcome, metrics=()):
    return EvidenceFacet("e", "t", "1", profile, tuple(metrics), "PRINCIPAL", None, None, "now", (), outcome,
                         "EXHAUSTIVE", "CONSISTENT", "receipt")


def entry(*facets):
    return SimpleNamespace(tool="t", data={}, facets=facets)


@pytest.mark.parametrize("text, profile", [
    ("Bạn chưa có mục tiêu tiết kiệm nào.", "goalList"),
    ("Hiện bạn không có ngân sách nào.", "budgetList"),
    ("Bạn không có khoản nợ nào.", "debtList"),
    ("Bạn chưa có ví nào.", "accounts"),
    ("Mình không tìm thấy giao dịch nào của bạn.", "transactions"),
    ("Bạn chưa tham gia nhóm nào.", "groups"),
])
def test_e2_absence_refuted_by_records_read_this_turn(text, profile):
    assert conversation.absence_claim_error(text, [entry(facet(profile, "OK"))]) == "unsupported_absence_claim"
    assert conversation.absence_claim_error(text, [entry(facet(profile, "EMPTY"))]) is None
    assert conversation.absence_claim_error(text, []) == "unverified_absence_claim"


def test_e2_aggregate_counts_decide_presence():
    from finai.security.finai_evidence import Metric
    some = entry(facet("goals", "OK", [Metric("summary.totalGoals", 2, "COUNT", None)]))
    none = entry(facet("goals", "OK", [Metric("summary.totalGoals", 0, "COUNT", None)]))
    text = "Bạn chưa thiết lập mục tiêu nào."
    assert conversation.absence_claim_error(text, [some]) == "unsupported_absence_claim"
    assert conversation.absence_claim_error(text, [none]) is None


@pytest.mark.parametrize("text", [
    "Nếu bạn chưa có quỹ dự phòng, hãy bắt đầu với 3 tháng chi tiêu.",
    "Bạn không có khoản nợ quá hạn nào.",
    "Tháng này bạn chưa có giao dịch chi nào cho danh mục Du lịch.",
    "Ví dụ: một người chưa có ngân sách thì nên bắt đầu từ chi tiêu thiết yếu.",
])
def test_e2_conditional_status_or_period_claims_are_not_judged_on_presence(text):
    assert conversation.absence_claim_error(text, [entry(facet("debtList", "OK"), facet("transactions", "OK"))]) is None


def test_e2_l10_family_absence_in_a_knowledge_turn_is_unverified():
    text = "Hiện mình chưa có dữ liệu gia đình của bạn để đánh giá."
    assert conversation.absence_claim_error(text) == "unverified_absence_claim"


def test_a3_paid_debt_installments_are_not_counted_as_due():
    from finai.security.finai_evidence import EvidenceRegistry
    data = {"period": {"fromDate": "2026-10-01", "toDate": "2026-11-30"},
            "calendarOccurrences": [{"amount": 1_000_000, "status": "DUE", "dueDate": "2026-11-05"},
                                    {"amount": 500_000, "status": "PAID", "dueDate": "2026-10-20"}],
            "calendarOccurrenceCount": 2, "dueOccurrenceCount": 1, "paidOccurrenceCount": 1, "dueAmountTotal": 1_000_000}
    facet = EvidenceRegistry._project("get_debts", data, {
        "name": "debtCalendar", "coverage": "EXHAUSTIVE", "scope": "PRINCIPAL", "filters": {}, "currency": "VND",
        "period": {"fromDate": "2026-10-01", "toDate": "2026-11-30"}}, "2026-12-18T10:00:00+07:00", "r")
    amounts = [m.value for m in facet.metrics if m.name.endswith("amount")]
    values = {m.name: m.value for m in facet.metrics}
    assert amounts == [1_000_000]
    assert values["dueOccurrenceCount"] == 1 and values["dueAmountTotal"] == 1_000_000


def test_a3_debt_calendar_lines_mark_paid_installments():
    from finai.security.finai_read_safety import debt_claims
    data = {"period": {"fromDate": "2026-10-01", "toDate": "2026-11-30"}, "calendarOccurrenceCount": 2,
            "calendarOccurrences": [{"amount": 500_000, "status": "PAID", "dueDate": "2026-10-20", "debtType": "LENDING"},
                                    {"amount": 1_000_000, "status": "OVERDUE", "dueDate": "2026-11-05",
                                     "debtType": "BORROWING"}]}
    lines = debt_claims(data, {"fromDate": "2026-10-01", "toDate": "2026-11-30"}, "lich no")
    assert any("đã thanh toán" in line for line in lines)
    assert not any("500.000" in line for line in lines)


def test_a3_spending_profile_packet_is_labelled_all_history():
    import json
    payload = json.loads(conversation.read_packet("get_spending_profile", {}, {"status": "SUCCESS", "data": {}},
                                                  [facet("profile", "OK")]))
    assert "Toàn bộ lịch sử" in payload["scopeLabel"]
    other = json.loads(conversation.read_packet("get_financial_overview", {}, {"status": "SUCCESS", "data": {}},
                                                [facet("cashflow", "OK")]))
    assert "scopeLabel" not in other


# --- A3: child wallet ledger rows carry date/type/category facts ----------------------------------

def test_a3_child_ledger_rows_offer_date_type_and_category():
    from tests.test_finai_security_repair import descriptor, read, entries
    rows = [{"id": "11111111-1111-1111-1111-111111111111", "type": "EXPENSE", "amount": 12000,
             "categoryId": None, "categoryName": "Ăn uống", "description": "Ăn trưa",
             "occurredDate": "2026-11-17", "transferKind": "NONE"}]
    period = ("2026-11-16", "2026-11-17")
    data = {"source": "CHILD_WALLET", "period": {"fromDate": period[0], "toDate": period[1]},
            "transactions": {"content": rows, "totalElements": 1, "page": 1, "pageSize": 20}}
    memo = read("get_transactions", {"fromDate": period[0], "toDate": period[1]}, data,
                descriptor("transactions", "PAGE", root="transactions", period=period))
    labels = {fact.label: fact.value for entry in entries(memo)
              for fact in conversation.offered_facts(entry.data, entry.facets).values()}
    assert any(label.endswith("Ngày giao dịch") and value == "17/11/2026" for label, value in labels.items()), labels
    assert any(label.endswith("Loại giao dịch") and value == "Chi tiêu" for label, value in labels.items()), labels
    assert any(label.endswith("Danh mục") and value == "Ăn uống" for label, value in labels.items()), labels


# --- A3: count units bind to their own records ------------------------------------------------------

def _group_memo(section, rows):
    from tests.test_finai_security_repair import descriptor, read
    memo = read("get_groups", {}, {"groups": [{"id": "g1", "name": "Nhà"}], "totalElements": 1},
                descriptor("groups", "EXHAUSTIVE", root="groups"))
    data = {section: {"content": rows, "totalElements": len(rows)}}
    return read("get_group_finances", {"groupId": "g1", "section": section}, data,
                descriptor(section, "PAGE", root=section, resource="g1"), memo=memo)


@pytest.mark.parametrize("text", ["Nhóm của bạn có 3 ví trẻ.", "Bạn có 3 mục tiêu.", "Hiện có 3 khoản nợ."])
def test_a3_count_of_another_record_kind_is_not_evidence(text):
    from tests.test_finai_security_repair import check
    memo = _group_memo("expenses", [{"amount": 50000, "expenseDate": "2026-12-01"}] * 3)
    assert check(text, memo) == "unsupported_record_count"


@pytest.mark.parametrize("text", ["Nhóm có 3 khoản chi.", "Bạn có 1 nhóm.", "Nếu bạn đặt 3 mục tiêu thì nên ưu tiên quỹ khẩn cấp.",
                                  "Bạn nên chia thành 3 mục tiêu nhỏ."])
def test_a3_count_controls(text):
    from tests.test_finai_security_repair import check
    memo = _group_memo("expenses", [{"amount": 50000, "expenseDate": "2026-12-01"}] * 3)
    assert check(text, memo) is None


def test_a3_child_wallet_count_comes_from_the_child_wallet_section():
    from tests.test_finai_security_repair import check
    memo = _group_memo("child_wallets", [{"balance": 42000}, {"balance": 10000}])
    assert check("Nhóm có 2 ví trẻ.", memo) is None
    assert check("Nhóm có 3 ví trẻ.", memo) == "unsupported_record_count"


# --- E1: Advisor figures carry the meaning of the metric they equal ---------------------------------

def _advisor_metrics():
    from decimal import Decimal

    def metric(value, unit="VND"):
        return {"label": "x", "value": Decimal(value), "unit": unit, "period": None, "scope": "PERSONAL",
                "coverage": "RECORDED", "sampleCount": None}
    return {"current.income": metric("20000000"), "current.expense": metric("15000000"),
            "current.net": metric("5000000"), "goals.count": metric("2", "COUNT"),
            "goals.totalSaved": metric("9450000"), "goals.totalTarget": metric("19250000"),
            "goals.overallProgress": metric("49", "%")}


@pytest.mark.parametrize("text, issue", [
    ("Thu nhập tháng này của bạn là 15.000.000 VND.", "advisor_value_conflict"),
    ("Tháng này bạn đã tiết kiệm được 5.000.000 VND.", "advisor_value_conflict"),
    ("Bạn đã tích lũy 20.000.000 VND cho các mục tiêu.", "advisor_value_conflict"),
    ("Tổng mục tiêu của bạn là 9.450.000 VND.", "advisor_value_conflict"),
    ("Bạn có 3 mục tiêu tiết kiệm.", "advisor_value_conflict"),
])
def test_e1_advisor_rejects_a_real_figure_under_another_meaning(text, issue):
    assert conversation.advisor_reply_issues(text, _advisor_metrics()) == {issue: 1}


@pytest.mark.parametrize("text", [
    "Thu nhập tháng này của bạn là 20.000.000 VND.",
    "Chênh lệch thu chi tháng này là 5.000.000 VND.",
    "Bạn có 2 mục tiêu, đã tích lũy 9.450.000 VND trên tổng 19.250.000 VND.",
    "Tiến độ chung các mục tiêu đạt 49%.",
    "Nếu bạn tiết kiệm được 3.000.000 VND mỗi tháng, hãy để khoản này ở ví riêng.",
])
def test_e1_advisor_controls(text):
    assert conversation.advisor_reply_issues(text, _advisor_metrics()) == {}


# --- B1: a reviewed business answer ends the turn without Gemini -------------------------------------

class _NoModel(BaseException):
    pass


def _empty_read(_self, tool, *args, **kwargs):
    data = {"get_accounts": {"accounts": [], "summary": {"totalAssets": 0}}, "get_groups": {"content": []},
            "get_debts": {"debts": []}, "get_categories": []}.get(tool, {})
    return {"status": "SUCCESS", "tool": tool, "data": data}


@pytest.mark.parametrize("text, reply", [
    ("Ghi khoản chi 50k ăn trưa", "Bạn chưa có ví phù hợp"),
])
def test_b1_no_suitable_account_answers_locally(text, reply):
    from unittest.mock import patch
    from tests import test_action_agent
    clock = test_action_agent.ActionAgentSchemaTests.temporal.model_dump()
    with patch.object(agent.BackendToolClient, "execute_read", _empty_read), \
            patch.object(agent, "_model", side_effect=_NoModel):
        result = agent.run_action_chat(text, "fixture", clock, conversation_enabled=True)
    assert result["message"].startswith(reply) and not result["proposals"]


# --- Live L04: per-category counts listed under a category heading, period given as a date range ----

def _comparison_memo():
    from tests.test_finai_security_repair import descriptor, read
    def flow(rows, expense):
        return {"summary": {"totalIncome": 28000000.0, "totalExpense": expense, "expenseCount": sum(r[2] for r in rows)},
                "byCategory": [{"categoryName": n, "totalAmount": a, "transactionCount": c} for n, a, c in rows]}
    data = {"cashflow": flow([("Nhà ở", 6500000.0, 4), ("Ăn uống", 4262000.0, 3)], 10762000.0),
            "comparisonCashflow": flow([("Nhà ở", 6500000.0, 2), ("Ăn uống", 5392000.0, 3)], 11892000.0)}
    return read("get_financial_overview", {"fromDate": "2026-12-01", "toDate": "2026-12-18"}, data,
                descriptor("cashflow", "AGGREGATE", period=("2026-12-01", "2026-12-18"), root="cashflow"),
                descriptor("comparisonCashflow", "AGGREGATE", period=("2026-11-01", "2026-11-30"), root="comparisonCashflow"))


def _listed(dec, nov):
    return ("* **Nhà ở:**\n"
            f"  * Kỳ 01/12/2026–18/12/2026: 6.500.000 VND ({dec} khoản chi)\n"
            f"  * Kỳ 01/11/2026–30/11/2026: 6.500.000 VND ({nov} khoản chi)")


def test_live_l04_category_counts_under_a_heading_are_evidence():
    from tests.test_finai_security_repair import check
    assert conversation.transaction_counts_supported(_listed(4, 2), _entries(_comparison_memo()))


@pytest.mark.parametrize("dec, nov", [(2, 4), (5, 2), (4, 3)])
def test_live_l04_wrong_or_swapped_category_counts_are_rejected(dec, nov):
    assert not conversation.transaction_counts_supported(_listed(dec, nov), _entries(_comparison_memo()))


# --- Live L04 r2: byPeriod rows share field names and indexes with byCategory; relative months ------

def _daily_memo():
    from tests.test_finai_security_repair import descriptor, read
    def flow(rows, days):
        return {"summary": {"totalIncome": 28000000.0, "totalExpense": sum(r[1] for r in rows),
                            "expenseCount": sum(r[2] for r in rows)},
                "byPeriod": [{"date": d, "expense": e, "transactionCount": c} for d, e, c in days],
                "byCategory": [{"categoryName": n, "totalAmount": a, "transactionCount": c} for n, a, c in rows]}
    data = {"cashflow": flow([("Nhà ở", 6500000.0, 1), ("Ăn uống", 4262000.0, 11)],
                             [("2026-12-01", 6600000.0, 4), ("2026-12-02", 4162000.0, 8)]),
            "comparisonCashflow": flow([("Nhà ở", 6500000.0, 1), ("Ăn uống", 5392000.0, 18)],
                                       [("2026-11-01", 6700000.0, 7), ("2026-11-02", 5192000.0, 12)])}
    return read("get_financial_overview", {"fromDate": "2026-12-01", "toDate": "2026-12-18"}, data,
                descriptor("cashflow", "AGGREGATE", period=("2026-12-01", "2026-12-18"), root="cashflow"),
                descriptor("comparisonCashflow", "AGGREGATE", period=("2026-11-01", "2026-11-30"), root="comparisonCashflow"))


def _relative(dec, nov):
    return ("- **Ăn uống:**\n"
            f"  - Tháng này: 4.262.000 VND (tỷ trọng 30,80%, {dec} khoản chi)\n"
            f"  - Tháng trước: 5.392.000 VND (tỷ trọng 31,62%, {nov} khoản chi)")


def test_live_l04_r2_counts_ignore_the_daily_series_rows():
    assert conversation.transaction_counts_supported(_relative(11, 18), _entries(_daily_memo()))


@pytest.mark.parametrize("dec, nov", [(18, 11), (8, 18), (11, 12), (4, 7)])
def test_live_l04_r2_wrong_swapped_or_daily_counts_are_rejected(dec, nov):
    assert not conversation.transaction_counts_supported(_relative(dec, nov), _entries(_daily_memo()))


def test_live_l04_r2_a_line_naming_both_months_accepts_each_total():
    text = "Tháng này có 12 khoản chi, giảm so với 19 khoản chi của tháng trước."
    assert conversation.transaction_counts_supported(text, _entries(_daily_memo()))
    assert not conversation.transaction_counts_supported(text.replace("19", "20"), _entries(_daily_memo()))


def test_live_l04_r2_trailing_period_cue_binds_the_previous_month():
    from datetime import date
    text = "Tháng này là 10.762.000 VND, giảm 1.130.000 VND so với mức 11.892.000 VND của tháng trước."
    today = date(2026, 12, 18)
    assert conversation.semantic_binding_error(text, _entries(_daily_memo()), today) is None
    swapped = "Tháng này là 11.892.000 VND, cao hơn mức 10.762.000 VND của tháng trước."
    assert conversation.semantic_binding_error(swapped, _entries(_daily_memo()), today) == "unsupported_period_binding"


# --- Live L10 r2: "không có khoản nợ đọng" between members is checked against the group balances --------

def _settlement_memo(settled=True, debts=()):
    from tests.test_finai_security_repair import descriptor, read
    data = {"group": {"name": "Gia đình Minh - Mai"},
            "balances": {"isFullySettled": settled, "simplifiedDebts": list(debts)},
            "monthlyStatistics": {"totalIncome": 480000.0, "totalExpense": 180000.0, "transactionCount": 3}}
    return read("get_group_finances", {"groupId": "g1", "section": "overview"}, data,
                descriptor("overview", "AGGREGATE", scope="GROUP", resource="g1"))


_GROUP_CLAIM = "Tình trạng số dư các thành viên đều đã cân bằng và không có khoản nợ đọng."


def test_live_l10_group_debt_absence_is_backed_by_settled_balances():
    assert conversation.absence_claim_error(_GROUP_CLAIM, _entries(_settlement_memo())) is None


@pytest.mark.parametrize("settled, debts", [(False, ()), (True, ({"from": "a", "to": "b", "amount": 50000},))])
def test_live_l10_group_debt_absence_is_rejected_when_members_owe(settled, debts):
    assert conversation.absence_claim_error(_GROUP_CLAIM, _entries(_settlement_memo(settled, debts))) == "unsupported_absence_claim"


def test_live_l10_group_debt_absence_without_a_group_read_stays_unverified():
    assert conversation.absence_claim_error(_GROUP_CLAIM, []) == "unverified_absence_claim"


def test_live_l10_personal_debt_absence_is_not_answered_by_group_balances():
    assert conversation.absence_claim_error("Bạn không có khoản nợ nào.", _entries(_settlement_memo())) == "unverified_absence_claim"


# --- B3 group prefetch: one certain group -> both READs before Gemini, no tool catalog ----------------

def _group_reads(groups, complete=True):
    def execute(_self, tool, args, *rest, **kwargs):
        evidence = {"version": "finai-evidence-v1", "observedAt": "2026-12-18T03:00:00Z",
                    "receipt": "receipt-" + tool, "sourceClosure": "finai-report-sources-v1"}
        if tool == "get_groups":
            data = {"content": groups, "first": True, "last": complete}
            evidence["profiles"] = [{"name": "groups", "scope": "PRINCIPAL", "coverage": "EXHAUSTIVE", "filters": {},
                                     "currency": "VND"}]
        elif tool == "get_group_finances":
            overview = args["section"] == "overview"
            data = ({"group": {"name": groups[0]["name"]}, "monthlyStatistics": {"totalExpense": 180000.0}} if overview
                    else {"content": [{"id": "w1", "name": "Bé Bin", "balance": 350000.0}], "totalElements": 1})
            evidence["profiles"] = [{"name": args["section"], "scope": "GROUP", "filters": {}, "currency": "VND",
                                     "coverage": "AGGREGATE" if overview else "EXHAUSTIVE",
                                     "resourceId": args["groupId"]}]
        else:
            return _empty_read(_self, tool)
        return {"status": "SUCCESS", "tool": tool, "data": data, "evidence": evidence}
    return execute


_FAMILY = {"id": "g-family", "name": "Gia đình Minh - Mai", "groupType": "FAMILY", "status": "ACTIVE"}
_TRIP = {"id": "g-trip", "name": "Du lịch Đà Lạt", "groupType": "TRAVEL", "status": "ACTIVE"}


def _group_turn(text, groups, complete=True, result=None):
    from unittest.mock import patch
    from tests import test_action_agent
    clock = test_action_agent.ActionAgentSchemaTests.temporal.model_dump()
    exchange = {}
    with patch.object(agent.BackendToolClient, "execute_read", _group_reads(groups, complete)), \
            patch.object(agent, "_model", side_effect=_NoModel):
        try:
            answer = agent._run_action_chat(text, "fixture", clock, [], "rid", 10**12, None, None, False,
                                            agent.p2.ContextRequest(baseRevision="t"), False, None, exchange)
            if result is not None:
                result.update(answer)
        except _NoModel:
            pass
    return exchange


@pytest.mark.parametrize("text, section", [
    ("Tình hình tài chính của nhóm gia đình tháng này thế nào?", "overview"),
    ("Ví của bé Bin trong nhóm gia đình còn bao nhiêu tiền?", "child_wallets"),
    ("Đánh giá tình hình nhóm Du lịch Đà Lạt giúp tôi", "overview"),
])
def test_b3_group_question_prefetches_the_single_group(text, section):
    exchange = _group_turn(text, [_FAMILY, _TRIP])
    tool, args = exchange["prepared_read"]
    expected = "g-trip" if "Đà Lạt" in text else "g-family"
    assert tool == "get_group_finances" and args["section"] == section and args["groupId"] == expected
    assert ("year" in args) == (section == "overview")


@pytest.mark.parametrize("text, groups", [
    ("Tình hình tài chính của nhóm gia đình tháng này thế nào?", [_FAMILY, dict(_FAMILY, id="g-2", name="Gia đình nội")]),
    ("Tình hình tài chính của nhóm tháng này thế nào?", [_FAMILY, _TRIP]),
    ("Tình hình tài chính của nhóm gia đình tháng trước thế nào?", [_FAMILY]),
    ("Nhóm gia đình chi 500k ăn uống thì có ổn không?", [_FAMILY]),
    ("Thêm khoản chi 200k vào nhóm gia đình", [_FAMILY]),
])
def test_b3_group_prefetch_controls_keep_the_model_loop(text, groups):
    assert not _group_turn(text, groups).get("prepared_read")


def test_b3_no_family_group_is_answered_locally():
    result = {}
    exchange = _group_turn("Ví của bé Bin trong nhóm gia đình còn bao nhiêu tiền?", [_TRIP], result=result)
    assert exchange["reason"] == "no_family_group" and exchange.get("terminal_policy")
    assert result["message"].startswith("Mình không thấy nhóm gia đình nào")


@pytest.mark.parametrize("groups, complete", [([_TRIP], False), ([_FAMILY, _TRIP], True),
                                              ([dict(_TRIP, name="Gia đình nội", groupType="OTHER")], True)])
def test_b3_no_family_group_controls(groups, complete):
    exchange = _group_turn("Ví của bé Bin trong nhóm gia đình còn bao nhiêu tiền?", groups, complete)
    assert exchange.get("reason") != "no_family_group"


def test_b3_group_helpers():
    assert agent._group_overview_section("Nhóm gia đình dạo này ra sao?") == "overview"
    assert agent._group_overview_section("Ví của con trong nhóm còn bao nhiêu?") == "child_wallets"
    assert agent._group_overview_section("Nhóm gia đình có bao nhiêu thành viên?") is None
    assert agent._single_group("nhóm gia đình", {"content": [_FAMILY, dict(_FAMILY, id="x", status="ARCHIVED")]}) == "g-family"


# --- Live L12 r2: "không có nhóm nào có tên …" is answered by the group names read this turn ------------

def _groups_memo(*names):
    from tests.test_finai_security_repair import descriptor, read
    return read("get_groups", {"page": 1}, {"content": [{"id": f"g{i}", "name": n} for i, n in enumerate(names)]},
                descriptor("groups", "EXHAUSTIVE"))


_NAMED_CLAIM = 'Không tìm thấy nhóm tài chính nào có tên "gia đình" trong hệ thống.'


def test_live_l12_named_group_absence_is_backed_by_the_group_names():
    memo = _groups_memo("Cặp đôi Bảo - Linh", "Phòng trọ 302", "Du lịch Đà Lạt")
    assert conversation.absence_claim_error(_NAMED_CLAIM, _entries(memo)) is None


def test_live_l12_named_group_absence_is_rejected_when_the_name_exists():
    memo = _groups_memo("Gia đình Minh - Mai", "Du lịch Đà Lạt")
    assert conversation.absence_claim_error(_NAMED_CLAIM, _entries(memo)) == "unsupported_absence_claim"


def test_live_l12_named_group_absence_needs_the_whole_list():
    from tests.test_finai_security_repair import descriptor, read
    def page(first, last):
        return read("get_groups", {"page": 1}, {"content": [{"id": "g1", "name": "Phòng trọ 302"}], "first": first,
                                                "last": last}, descriptor("groups", "PAGE"))
    assert conversation.absence_claim_error(_NAMED_CLAIM, _entries(page(True, True))) is None
    assert conversation.absence_claim_error(_NAMED_CLAIM, _entries(page(True, False))) == "unverified_absence_claim"


def test_live_l12_named_group_absence_without_a_group_list_stays_unverified():
    assert conversation.absence_claim_error(_NAMED_CLAIM, []) == "unverified_absence_claim"
    assert conversation.absence_claim_error("Bạn chưa tham gia nhóm nào.", _entries(_groups_memo("Phòng trọ 302"))) \
        == "unsupported_absence_claim"


# --- Live L10 r3: the group fund trend is not shown to Gemini as a spending trend ----------------------

def test_live_l10_group_trend_percentage_is_not_projected():
    from finai.security.finai_read_safety import tool_projection
    data = {"monthlyStatistics": {"totalExpense": 180000.0, "fundBalance": 1800000.0, "trendPercentage": 20.0}}
    projected = tool_projection(data)
    assert "trendPercentage" not in str(projected) and "1800000" in str(projected)


def _entries(memo):
    return list(memo.evidence.values())


# --- Live findings: structured mode must keep the specific data routes ------------------------------

@pytest.mark.parametrize("text, reason", [
    ("Ăn uống chiếm bao nhiêu phần trăm chi tiêu tháng này?", "category_share"),
    ("Tình hình tài chính của nhóm gia đình tháng này thế nào?", "group_context"),
    ("So sánh chi tiêu tháng này với tháng trước giúp tôi.", "explicit_month_comparison"),
])
def test_live_specific_routes_survive_structured_mode(text, reason):
    from unittest.mock import patch
    from tests import test_action_agent
    clock = test_action_agent.ActionAgentSchemaTests.temporal.model_dump()
    exchange = {}
    with patch.object(agent.BackendToolClient, "execute_read", _empty_read), \
            patch.object(agent, "_model", side_effect=_NoModel):
        try:
            agent._run_action_chat(text, "fixture", clock, [], "rid", 10**12, None, None, False,
                                   agent.p2.ContextRequest(baseRevision="t"), False, None, exchange)
        except _NoModel:
            pass
    assert not exchange.get("knowledge")
    assert exchange["route"].reason == reason


@pytest.mark.parametrize("text", ["Bạn có thể giúp tôi những gì?", "FinAI giúp mình được gì?"])
def test_live_capability_variants_are_local(text):
    assert route(text).reason == "capability"
