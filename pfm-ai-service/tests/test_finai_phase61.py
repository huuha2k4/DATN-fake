"""Phase 6.1: READ evidence for totals, net cash flow and the largest expense; one-call
deterministic READ; repeated READ stall; WRITE gate for written plans and effect
questions; reported transactions and other natural phrasings.

Mechanisms, not sentences: each test states the rule it protects."""
import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from finai.agent import action_agent as agent
from finai.conversation import finai_conversation as conversation
from finai.conversation import finai_intent_context as p2
from finai.agent import finai_intent_policy as policy
from finai.security.finai_read_safety import ReadMemo

CLOCK = dict.fromkeys(agent.TemporalContext.model_fields, "2026-12-18") | {
    "timezone": "Asia/Ho_Chi_Minh", "currentDateTime": "2026-12-18T10:00:00+07:00",
    "currentMonthStart": "2026-12-01", "currentMonthEnd": "2026-12-31",
    "previousMonthStart": "2026-11-01", "previousMonthEnd": "2026-11-30",
    "currentWeekStart": "2026-12-14", "yesterday": "2026-12-17", "currentDate": "2026-12-18"}
CONTEXT = agent.TemporalContext.model_validate(CLOCK)


def envelope(tool, data, profile, coverage, *, period=None, root=None, currency="VND"):
    descriptor = {"name": profile, "scope": "PRINCIPAL", "coverage": coverage, "filters": {}, "currency": currency}
    if period:
        descriptor["period"] = {"fromDate": period[0], "toDate": period[1]}
    if root:
        descriptor["root"] = root
    evidence = {"version": "finai-evidence-v1", "observedAt": "2026-12-18T03:00:00Z", "profiles": [descriptor],
                "receipt": "receipt-" + tool, "sourceClosure": "finai-report-sources-v1"}
    return {"status": "SUCCESS", "tool": tool, "data": data, "evidence": evidence}


def account(name, kind, balance, currency="VND", **extra):
    return {"id": name, "name": name, "accountType": kind, "currencyCode": currency, "balance": balance,
            "isIncludedInTotal": True, "isActive": True, **extra}


def accounts_entries(rows, total=None):
    memo = ReadMemo()
    data = {"accounts": rows, "summary": {"totalAssets": total if total is not None else sum(r["balance"] for r in rows),
                                          "currencyCode": "VND"}}
    memo.call("get_accounts", {}, lambda: envelope("get_accounts", data, "accounts", "EXHAUSTIVE"))
    return list(memo.evidence.values())


def cashflow_entries(income=28000000.0, expense=13836904.0, net=None, largest=6500000.0):
    memo = ReadMemo()
    summary = {"totalIncome": income, "totalExpense": expense, "netCashFlow": income - expense if net is None else net,
               "transactionCount": 38, "incomeCount": 1, "expenseCount": 37,
               "largestExpense": {"amount": largest, "date": "2026-12-03"}}
    data = {"period": {"fromDate": "2026-12-01", "toDate": "2026-12-18"},
            "cashflow": {"summary": summary, "byCategory": [], "currencyCode": "VND"}}
    args = {"fromDate": "2026-12-01", "toDate": "2026-12-18"}
    memo.call("get_financial_overview", args, lambda: envelope(
        "get_financial_overview", data, "cashflow", "AGGREGATE", period=("2026-12-01", "2026-12-18"), root="cashflow"))
    return list(memo.evidence.values())


ACCOUNTS = [account("Vietcombank Priority", "BANK_ACCOUNT", 78366228.0), account("Ví tiền mặt", "CASH", 14464998.0),
            account("Ví MoMo", "E_WALLET", 15995998.0), account("Tài khoản dự phòng", "BANK_ACCOUNT", 8400000.0)]


# --- READ evidence -----------------------------------------------------------------

def test_account_type_subtotals_are_offered_evidence():
    text = ("Tổng tài sản của bạn là 117.227.224 VND. Tài khoản ngân hàng: 86.766.228 VND (2 ví); "
            "ví điện tử: 15.995.998 VND; tiền mặt: 14.464.998 VND.")
    assert conversation.financial_text_error(text, accounts_entries(ACCOUNTS)) is None


def test_live_r1_percentages_are_still_unsupported():
    # The exact live answer: shares the data does not provide stay blocked.
    text = ("Tổng tài sản của bạn hiện có là **117.227.224 VND**.\n"
            "- **Tài khoản ngân hàng:** 86.766.228 VND (2 tài khoản, chiếm 74,02%)")
    assert conversation.financial_text_error(text, accounts_entries(ACCOUNTS)) == "unsupported_financial_value"


@pytest.mark.parametrize("rows", [
    [account("A", "BANK_ACCOUNT", 1000000.0), account("B", "BANK_ACCOUNT", 2000000.0, currency="USD"),
     account("C", "CASH", 500000.0)],
    [account("A", "BANK_ACCOUNT", 1000000.0), account("B", "BANK_ACCOUNT", 2000000.0, isIncludedInTotal=False),
     account("C", "CASH", 500000.0)],
    [account("A", "BANK_ACCOUNT", 1000000.0), account("B", "BANK_ACCOUNT", 2000000.0, isChildWallet=True),
     account("C", "CASH", 500000.0)],
])
def test_subtotals_never_mix_currencies_or_count_excluded_wallets(rows):
    text = "Nhóm tài khoản ngân hàng có 3.000.000 VND."
    assert conversation.financial_text_error(text, accounts_entries(rows, total=3500000.0)) == "unsupported_financial_value"


def test_wrong_balance_is_blocked():
    text = "Tổng tài sản của bạn là 118.000.000 VND."
    assert conversation.financial_text_error(text, accounts_entries(ACCOUNTS)) == "unsupported_financial_value"


def test_live_e081_net_cash_flow_is_evidence():
    text = ("Dòng tiền tháng này của bạn (tính từ ngày 01/12/2026 đến ngày 18/12/2026) **không âm** mà đang dương.\n"
            "- **Tổng thu:** 28.000.000 VND\n- **Tổng chi:** 13.836.904 VND\n- **Dòng tiền thuần:** +14.163.096 VND")
    assert conversation.financial_text_error(text, cashflow_entries()) is None


def test_net_cash_flow_that_does_not_reconcile_is_not_evidence():
    text = "Dòng tiền ròng tháng này là 14.163.096 VND."
    assert conversation.financial_text_error(text, cashflow_entries(net=15000000.0)) == "unsupported_financial_value"


def test_largest_single_expense_is_evidence_and_a_wrong_period_is_not():
    entries = cashflow_entries()
    assert conversation.financial_text_error("Giao dịch chi lớn nhất là 6.500.000 VND.", entries) is None
    wrong = "Từ ngày 01/11/2026 đến ngày 18/12/2026, giao dịch chi lớn nhất là 6.500.000 VND."
    assert conversation.financial_text_error(wrong, entries) == "unsupported_date_range"


def test_net_cash_flow_label_separates_it_from_balance_and_savings():
    facts = conversation.offered_facts(cashflow_entries()[0].data, cashflow_entries()[0].facets)
    label = next(fact.label for key, fact in facts.items() if key.endswith("summary.netCashFlow"))
    assert "không phải số dư" in label and "tiết kiệm" in label


def test_an_unconfirmed_write_claim_is_never_public():
    assert not conversation.public_text_safe("Mình đã tạo giao dịch 5.000.000 VND cho bạn.")


# --- one-call deterministic READ ---------------------------------------------------

def route(tool, kind="simple_read"):
    return agent.ToolRoute((tool,), kind, 2, 1, "semantic_intent")


@pytest.mark.parametrize("question, tool, expected", [
    ("Giờ tôi có tổng cộng bao nhiêu tiền?", "get_accounts", ("get_accounts", {"includeInactive": False, "summaryOnly": False})),
    ("Dòng tiền tháng này của tôi có âm không?", "get_financial_overview", "get_financial_overview"),
    ("Khoản chi lớn nhất tháng này là gì?", "get_spending_profile", "get_financial_overview"),
    ("Giao dịch chi tiêu lớn nhất của tôi tháng này là gì?", "get_transactions", "get_financial_overview"),
    ("Cơ cấu chi tiêu của tôi thế nào?", "get_spending_profile", ("get_spending_profile", {})),
])
def test_one_read_follows_from_the_question(question, tool, expected):
    plan = agent._deterministic_read_plan(route(tool), question, CONTEXT)
    if isinstance(expected, tuple):
        assert plan == expected
    else:
        assert plan[0] == expected and plan[1]["fromDate"] == "2026-12-01" and plan[1]["toDate"] == "2026-12-18"
        assert plan[1]["sections"] == ["cashflow"]


@pytest.mark.parametrize("question, tool", [
    ("Số dư tháng trước của ví tiền mặt là bao nhiêu?", "get_accounts"),   # a period needs history
    ("Liệt kê giao dịch tháng này", "get_transactions"),                     # a page, not one read
    ("Dòng tiền của tôi có âm không?", "get_financial_overview"),            # no period stated
])
def test_questions_needing_filters_keep_the_model_loop(question, tool):
    assert agent._deterministic_read_plan(route(tool), question, CONTEXT) is None


def test_largest_expense_is_read_back_by_its_exact_amount():
    data = {"cashflow": {"summary": {"largestExpense": {"amount": 6500000.0, "date": "2026-12-03"}}}}
    lookup = agent._largest_expense_lookup("Khoản chi lớn nhất tháng này?", data,
                                           {"fromDate": "2026-12-01", "toDate": "2026-12-18"}, CONTEXT)
    assert lookup["minAmount"] == 6500000.0 and lookup["transactionType"] == "EXPENSE"
    assert agent._largest_expense_lookup("Dòng tiền tháng này?", data, {"fromDate": "a", "toDate": "b"}, CONTEXT) is None


def conversation_run(monkeypatch, text, replies, reads):
    seen = {"catalogs": [], "calls": 0, "reads": []}

    def model(names=None, *args, **kwargs):
        seen["catalogs"].append(tuple(names or ()))
        return SimpleNamespace(bind=lambda **_: "classifier", bind_tools=lambda *a, **k: "conversation")

    def invoke(model, messages, *args, **kwargs):
        reply = replies[min(seen["calls"], len(replies) - 1)]
        seen["calls"] += 1
        if isinstance(reply, AIMessage):
            return reply
        return AIMessage(content=reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False))

    def read(_self, name, args, deadline=None):
        seen["reads"].append((name, dict(args)))
        return reads[name]

    monkeypatch.setattr(agent, "_model", model)
    monkeypatch.setattr(agent, "_invoke_with_controlled_retry", invoke)
    monkeypatch.setattr(agent.BackendToolClient, "execute_read", read)
    seen["result"] = agent.run_action_chat(text, "ctx", CLOCK, history=[],
                                           context_request=p2.ContextRequest(baseRevision="r61"),
                                           conversation_enabled=True)
    return seen


def accounts_envelope():
    data = {"accounts": ACCOUNTS, "summary": {"totalAssets": 117227224.0, "currencyCode": "VND"}}
    return envelope("get_accounts", data, "accounts", "EXHAUSTIVE")


def test_semantic_read_answers_in_one_call_after_classification(monkeypatch):
    answer = "Tổng tài sản của bạn là 117.227.224 VND, gồm 4 ví."
    seen = conversation_run(monkeypatch, "Giờ tôi có tổng cộng bao nhiêu tiền?", [
        {"intent": "READ", "operation": "get_accounts", "evidenceSpan": "tổng cộng bao nhiêu tiền"}, answer],
        {"get_accounts": accounts_envelope()})
    # Classification + one answer call; the read runs before the answer and no catalog is bound.
    assert seen["calls"] == 2 and seen["catalogs"] == [(), ()]
    assert [name for name, _ in seen["reads"]] == ["get_accounts"]


def test_a_repeated_read_makes_the_next_round_answer_without_tools(monkeypatch):
    call = {"name": "get_accounts", "args": {}, "id": "c1"}
    again = {"name": "get_accounts", "args": {}, "id": "c2"}
    answer = "Tổng tài sản của bạn là 117.227.224 VND."
    replies = [AIMessage(content="", tool_calls=[call]), AIMessage(content="", tool_calls=[again]), answer]
    # A wallet question with a qualifier keeps the model loop (no deterministic read).
    seen = conversation_run(monkeypatch, "Ví nào đang ẩn khỏi tổng tài sản?", replies,
                            {"get_accounts": accounts_envelope()})
    assert seen["calls"] == 3
    assert seen["catalogs"][-1] == ()           # the third round has no tool catalog
    assert len(seen["reads"]) == 1


# --- WRITE gate ---------------------------------------------------------------------

@pytest.mark.parametrize("text", ["Lập cho tôi kế hoạch tiết kiệm để mua xe.", "Tôi nên lập ngân sách như thế nào?",
                                  "Lập ngân sách có giúp tiết kiệm được không?",
                                  "Làm giúp tôi kế hoạch trả nợ trong 6 tháng", "Đặt mục tiêu có thực sự hiệu quả không?"])
def test_written_plans_and_effect_questions_are_never_write(text):
    assert agent._route_tools(text, [], False).request_type != "write"
    assert policy.write_intent(text) != policy.AUTHORIZED_INTENT


@pytest.mark.parametrize("text, reason", [
    ("Tạo cho tôi mục tiêu tiết kiệm mua xe 50 triệu.", "goal_write"),
    ("Thêm ngân sách ăn uống 2 triệu tháng sau.", "budget_write"),
    ("Lập kế hoạch ngân sách ăn uống 3 triệu tháng sau", "budget_write"),
    ("Lập giúp tôi ngân sách ăn uống 2 triệu được không?", "budget_write"),
])
def test_real_creation_requests_stay_write(text, reason):
    assert agent._route_tools(text, [], False).reason == reason


# --- natural phrasings ------------------------------------------------------------------

@pytest.mark.parametrize("text", ["Hôm qua đổ xăng hết 80 nghìn", "Tối qua đi siêu thị mất 350 nghìn",
                                  "Nhận lương 18 triệu vào Vietcombank", "Được thưởng 5 triệu vào ví MoMo"])
def test_a_told_money_event_opens_the_transaction_record_flow(text):
    assert agent._route_tools(text, [], False).reason == "transaction_write"


@pytest.mark.parametrize("text", ["Hôm qua đổ xăng hết bao nhiêu?", "Nếu ăn sáng hết 30k mỗi ngày thì một tháng bao nhiêu?",
                                  "Hôm qua đổ xăng", "Đổ xăng hết 80k có đắt không?", "Đừng ghi khoản đổ xăng 80k"])
def test_questions_hypotheses_and_events_without_amount_are_not_records(text):
    assert agent._route_tools(text, [], False).request_type != "write"


@pytest.mark.parametrize("text", ["Bỏ 300 nghìn vào mục tiêu du lịch", "Để dành 500k cho mục tiêu mua xe"])
def test_moving_an_amount_into_a_goal_is_a_contribution(text):
    assert agent._route_tools(text, [], False).reason == "goal_contribution_write"


def test_a_wish_for_another_wallet_is_a_wallet_creation_but_a_question_is_not():
    assert agent._route_tools("Mình cần thêm một cái ví", [], False).reason == "account_write"
    assert agent._route_tools("Mình cần ví nào để tiết kiệm?", [], False).request_type != "write"
    # The article of an example is not a quantity; a real quantity still is.
    assert policy.knowledge_purpose("Nếu mua một cái xe 500 triệu thì sao?")


@pytest.mark.parametrize("text, reason", [("Cảm ơn bạn nhiều", "social_short"), ("Cảm ơn nha", "social_short"),
                                          ("Ok cảm ơn bạn nhiều", "conversation_ack"),
                                          ("Bạn giúp được gì cho tôi?", "capability")])
def test_gratitude_and_capability_phrasings(text, reason):
    assert agent._conversation_intent(agent._fold_text(text).strip(" ?!.")) == reason


def test_wallet_comparison_is_knowledge():
    assert agent._route_tools("Ví điện tử khác tài khoản ngân hàng thế nào?", [], False).reason == "financial_knowledge"


@pytest.mark.parametrize("text", ["Ví MoMo có số dư 14.464.998 VND.",
                                  "Ví tiền mặt có 15.995.998 VND và Ví MoMo có 14.464.998 VND."])
def test_an_amount_attributed_to_the_wrong_wallet_is_blocked(text):
    assert conversation.financial_text_error(text, accounts_entries(ACCOUNTS)) == "unsupported_wallet_scope"


@pytest.mark.parametrize("text", ["- **Ví MoMo:** 15.995.998 VND\n- **Ví tiền mặt:** 14.464.998 VND",
                                  "Ví MoMo: khoảng 16 triệu đồng.",
                                  "Tổng tài sản 117.227.224 VND, trong đó Vietcombank Priority 78.366.228 VND."])
def test_each_wallet_with_its_own_balance_is_accepted(text):
    assert conversation.financial_text_error(text, accounts_entries(ACCOUNTS)) is None


def test_advisor_without_purchase_scenario_blocks_invented_saving_instead_of_crashing():
    # Live 6.1 P4: "Lập cho tôi kế hoạch tiết kiệm để mua xe." had no price, so no purchase scenario;
    # the advisor's placeholder {"feasibility": "UNKNOWN"} raised KeyError -> HTTP 502 "unexpected".
    issues = conversation.advisor_reply_issues("Để mua xe, bạn có thể tiết kiệm 5.000.000 VND mỗi tháng.", {}, plans=[])
    assert issues and "unverified_advisor_value" in issues
    assert conversation.advisor_reply_issues("Giá xe là 500.000.000 VND.", {}, plans=[])


@pytest.mark.parametrize("text, expected", [
    ("Bạn giúp được gì cho tôi?", "Mình có thể giải thích các khái niệm tài chính"),
    ("Bạn có thể tạo khoản chi tiêu không?", "Có. Mình có thể tạo đề xuất khoản chi tiêu"),
])
def test_a_rejected_capability_rewrite_keeps_the_reviewed_local_answer(monkeypatch, text, expected):
    # 1116 smoke 6.1: Gemini's numbered list failed safe_general_answer and the user got the missing-data reply.
    rewrite = "Mình có thể giúp bạn:\n1. Theo dõi thu chi\n2. Quản lý ngân sách"
    seen = conversation_run(monkeypatch, text, [rewrite], {})
    message = seen["result"]["message"]
    assert message.startswith(expected) and message != agent.UNVERIFIED_REPLY
    assert seen["reads"] == [] and not seen["result"].get("proposals")
