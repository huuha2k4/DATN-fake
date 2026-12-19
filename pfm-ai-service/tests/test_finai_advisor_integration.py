"""Phase 3 Intelligent Advisor Integration: offline tests (no Gemini, no DB)."""
import json
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
from langchain_core.messages import AIMessage

from finai.advisor import finai_advice as advice
from finai.conversation import finai_conversation as conversation
from finai.agent.action_agent import _route_tools, run_action_chat
from finai_analysis import analyze
from finai.conversation.finai_publication import observe_publication
from tests.test_finai_analysis_core import FOOD, SAL, SHOP, cm, debt, months_rows, payload
from tests import test_action_agent

CLOCK = test_action_agent.ActionAgentSchemaTests.temporal.model_dump()
TODAY = "2026-11-19"


def analysis_body(**kw):
    rows = kw.pop("rows", None) or months_rows([20e6] * 5, [10e6] * 5,
                                                start=("2026-06", "2026-07", "2026-08", "2026-09", "2026-10"))
    return payload(rows, today=TODAY, first="2026-06-01", **kw)


def envelope(name, data, sections, receipt="fixture-receipt", period=None):
    return {"tool": name, "status": "SUCCESS", "data": data, "evidence": {
        "version": "finai-evidence-v1", "sourceClosure": "finai-report-sources-v1", "receipt": receipt,
        "observedAt": "2026-11-19T00:00:00Z", "profiles": [
            {"name": key, "root": key, "scope": "PRINCIPAL", "coverage": "AGGREGATE", "currency": "VND",
             "filters": {}, "period": period} for key in sections]}}


class Backend:
    """A fake Spring: the snapshot READ and the analysis READ, each with its own receipt."""

    def __init__(self, body=None, deny_analysis=False, groups=()):
        self.body, self.deny, self.calls, self.groups = body or analysis_body(), deny_analysis, [], list(groups)

    def __call__(self, name, args, deadline):
        self.calls.append((name, dict(args)))
        if name == "get_groups":
            # Phase 4 §1.4: an obligation question also reads the user's own group positions.
            return {"tool": name, "status": "SUCCESS", "data": {"content": self.groups, "last": True},
                    "evidence": {"version": "finai-evidence-v1", "receipt": "receipt-groups",
                                 "observedAt": "2026-11-19T00:00:00Z",
                                 "profiles": [{"name": "groups", "scope": "VISIBLE_GROUPS", "coverage": "PAGE",
                                               "filters": {"page": 1, "pageSize": 50}}]}}
        assert name == "get_financial_overview"
        if args["sections"] == ["analysis"]:
            if self.deny:
                return {"tool": name, "status": "ERROR", "data": {"status": "FORBIDDEN"}}
            return envelope(name, {"analysis": self.body}, ["analysis"], "receipt-analysis", self.body["history"])
        current = {"fromDate": "2026-11-01", "toDate": TODAY}
        totals = {"income": 20000000, "expense": 6000000, "net": 14000000, "incomeCount": 1, "expenseCount": 12}
        data = {"snapshot": {"currency": "VND", "scope": "PERSONAL_RECOGNIZED", "cashflow": {
            "currentMonth": {"window": current, **totals}, "requested": {"window": current, **totals}}}}
        return envelope(name, data, ["snapshot"], "receipt-snapshot")


def turn(question, reply, backend, history=(), voice=False):
    seen = {}
    with (patch("finai.agent.action_agent.BackendToolClient") as client, patch("finai.agent.action_agent._model", return_value=Mock()),
          patch("finai.agent.action_agent._conversation_invoke") as invoke):
        client.return_value.execute_read.side_effect = backend
        client.return_value.execute_write.side_effect = AssertionError("an Advisor turn never writes")

        def respond(model, messages, deadline, request_id, exchange):
            seen["system"], seen["payload"] = messages[0].content, messages[1].content
            seen["calls"] = seen.get("calls", 0) + 1
            return AIMessage(content=reply(seen["calls"]) if callable(reply) else reply)

        invoke.side_effect = respond
        payload_ = {"message": question, "context_token": "ctx", "temporal_context": CLOCK, "history": list(history),
                    "conversation_enabled": True}
        if voice:
            payload_["voice_turn"] = True
        result, descriptor = observe_publication(run_action_chat, payload_)
    return result, json.loads(descriptor), seen


def test_improvement_plan_survives_failed_repair_without_group_discovery():
    backend = Backend(groups=[{"id": "a-group", "name": "Nhóm ngoài phạm vi", "myBalance": -80000}])
    result, _, seen = turn("Tôi nên làm gì để cải thiện sức khỏe tài chính của mình?",
                           "Bạn có thể dành 99.781.642 đ mỗi tháng.", backend)
    reply = result["message"]
    assert seen["calls"] == 2 and result["proposals"] == []
    assert "99.781.642" not in reply and "Nhóm ngoài phạm vi" not in reply
    assert all(name != "get_groups" for name, _ in backend.calls)
    assert "Chênh lệch" in reply or "chênh lệch" in reply
    assert all(f"{n}. " in reply for n in range(1, 4))


@pytest.mark.parametrize("voice", [False, True])
def test_short_history_income_loss_keeps_known_obligations_and_blocks_runway(voice):
    rows = months_rows([8e6, 9e6], [4e5, 1.2e6], start=("2026-10", "2026-11"))
    records = [{"scheduleId": "rent", "scheduleType": "TRANSACTION", "transactionType": "EXPENSE",
                "date": "2027-01-10", "amount": 1_100_000, "currency": "VND"}]
    body = payload(rows, first="2020-08-10", today="2026-12-19", schedules=records)
    question = "Nếu tôi mất thu nhập trong ba tháng thì sao?"
    backend = Backend(body)
    result, _, seen = turn(question, "Tiền hiện có đủ để duy trì sinh hoạt 54 tháng.", backend, voice=voice)
    assert seen["calls"] == 2 and result["proposals"] == []
    assert "54 tháng" not in result["message"]
    assert "1.100.000 đ" in result["message"] and "chưa đủ đại diện" in result["message"]


def test_general_overview_does_not_use_short_history_as_runway():
    rows = months_rows([8e6, 9e6], [4e5, 1.2e6], start=("2026-10", "2026-11"))
    body = payload(rows, first="2020-08-10", today="2026-12-19")
    registry = analyze(body).registry
    assert registry.value("health.incomeLossRunway") is None
    assert registry.value("health.liquidityMonths") is None
    result, _, seen = turn("Tổng quan tài chính của tôi hiện tại ra sao?",
                           "Tài chính rất an toàn. Bạn đủ sức duy trì sinh hoạt 50 tháng.", Backend(body))
    assert seen["calls"] == 2
    assert "50 tháng" not in result["message"] and "rất an toàn" not in result["message"]


def test_budget_next_period_separates_actual_spend_from_reference_limit():
    from tests.test_finai_analysis_core import RENT, budget
    items = [{"categoryId": FOOD, "name": "Ăn uống", "totalAmount": 2_000_000, "spentAmount": 900_000},
             {"categoryId": RENT, "name": "Nhà ở", "totalAmount": 4_000_000, "spentAmount": 1_200_000}]
    rows = months_rows([9e6] * 2, [1e6] * 2, start=("2026-10", "2026-11"))
    rows += [cm("2026-11", "EXPENSE", 1_200_000, RENT)]
    body = payload(rows, budgets=[budget(items)], today="2026-12-19")
    registered = analyze(body).registry.get("budget.b1.proposal")
    proposal = registered.value[0]
    assert proposal["spent"] == 900_000 and proposal["usedPercent"] == 45
    assert proposal["nextOptions"]["proposed"] == 2_000_000
    assert "chưa đủ lịch sử" in proposal["nextOptions"]["reason"]
    assert not any(row["categoryId"] == RENT for row in registered.details["transfer"]["sources"])
    metrics = advice.verifier_metrics([registered.to_dict()])
    assert metrics["analysis.budget.b1.proposal.value.0.spent"]["scope"] == "ANALYSIS"
    assert metrics["analysis.budget.b1.proposal.value.0.nextOptions.proposed"]["scope"] == "HYPOTHETICAL"
    result, _, seen = turn("Hãy đề xuất ngân sách chi tiêu cho tháng sau",
                           "Tháng sau bạn có thể giữ hạn mức Ăn uống ở mức 2.000.000 đ làm mốc tham khảo.",
                           Backend(body))
    assert seen["calls"] == 1
    assert "đã chi 900.000 đ" in result["message"] and "45" in result["message"]
    assert conversation.analysis_reply_issues(
        "Bạn có thể chuyển phần hạn mức còn trống từ Mua sắm hoặc Sức khỏe sang Ăn uống.",
        {}, protected=("suc khoe",)) == {"obligation_cut": 1}
    assert not conversation.analysis_reply_issues(
        "Bạn có thể chuyển hạn mức từ Mua sắm sang Sức khỏe.", {}, protected=("suc khoe",))


def test_forecast_tells_short_history_limit_once_without_changing_amounts():
    original = "mức nền thu/chi (cần ≥ 3 tháng đã khép lại, có 2)"
    partial = {"id": "forecast.balance.eom", "label": "Số dư cuối tháng", "kind": "FORECAST",
               "state": "PARTIAL", "coverage": {"missing": [original], "closedMonths": 2}}
    limits = advice.decisive_limits([partial], ["forecast"])
    assert "các khoản đã ghi lịch hoặc đến hạn" in conversation.limitation_note(limits, "Đây là ước tính.")
    assert not conversation.limitation_note(
        limits, "Đây chỉ là ước tính theo lịch. Chưa đủ 2 tháng đã khép lại để dự báo chi thường lệ.")


# ------------------------------------------------------------ 1. analysis intent vs simple READ

@pytest.mark.parametrize("question", [
    "Tôi nên cắt giảm khoản nào?", "30 ngày tới tôi có thiếu tiền không?", "Nên trả khoản nợ nào trước?",
    "Các mục tiêu của tôi có kịp hạn không?", "Tôi có đủ khả năng mua laptop 15 triệu không?",
    "Lập kế hoạch tài chính 30 ngày cho tôi", "Nếu mất thu nhập 3 tháng thì sao?",
])
def test_analysis_questions_route_to_advisor_with_core(question):
    assert _route_tools(question, [], False).reason == "personal_advice"
    assert advice.analysis_need(question, []) is not None


@pytest.mark.parametrize("question", [
    "Số dư ví của tôi là bao nhiêu?", "Liệt kê các mục tiêu của tôi", "Tháng này tôi chi bao nhiêu?",
    "Tôi có những khoản nợ nào?", "Ngân sách tháng này có vượt không?", "Khoản nợ anh Nam còn bao nhiêu?",
    "Dự báo thời tiết?", "Lãi kép là gì?", "Tôi nên lập ngân sách ăn uống thế nào?",
])
def test_simple_reads_and_knowledge_do_not_go_through_the_core(question):
    assert advice.analysis_need(question, []) is None or _route_tools(question, [], False).reason != "personal_advice"


@pytest.mark.parametrize("question,previous", [
    ("Còn cách nào khác?", "Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu?"),
    ("Còn phương án nào khác không?", "Thế mua vào tháng sau thì sao?"),
    ("Nếu dời hạn 3 tháng thì sao?", "Các mục tiêu của tôi có kịp hạn không?"),
    ("Tại sao ưu tiên khoản nợ đó?", "Nên trả khoản nợ nào trước?"),
])
def test_short_follow_ups_continue_the_analysis(question, previous):
    from finai.agent.action_agent import _analysis_turn
    history = [{"role": "user", "content": previous}, {"role": "assistant", "content": "..."}]
    assert _analysis_turn(question, history, False)
    assert not _analysis_turn("Cảm ơn nhé", history, False)


def test_voice_percent_and_own_purchase_reach_the_core():
    from finai.agent.action_agent import _analysis_turn
    assert advice.spoken_percent("giam chi an uong muoi lam phan tram") == "giam chi an uong 15%"
    assert _analysis_turn("giảm chi ăn uống mười lăm phần trăm thì mỗi tháng dư thêm bao nhiêu", [], False)
    assert _analysis_turn("tôi có nên mua điện thoại 8000000 đồng", [], False)
    assert _analysis_turn("Chi tiêu của tôi có thói quen gì?", [], False)
    assert not _analysis_turn("Nếu giảm chi 10% thì sao?", [], False)   # nobody's case: Knowledge


def test_group_and_child_questions_keep_their_reads():
    for question in ("Tình hình tài chính nhóm gia đình tháng này thế nào?",
                     "Số dư ví của bé Bin bao nhiêu và quỹ gia đình còn bao nhiêu?"):
        assert _route_tools(question, [], False).reason != "personal_advice"
    assert _route_tools("Tôi nên tiết kiệm bao nhiêu?", [], True).reason != "personal_advice"


# ------------------------------------------------------------ 2. compound questions and selection

def test_compound_plan_uses_several_modules_with_bounded_selection():
    need = advice.analysis_need("Lập kế hoạch tài chính 6 tháng cho tôi", [])
    assert {"overview", "saving", "goal", "debt", "forecast"} <= set(need.intents)
    res = analyze(analysis_body(), advice.core_modules(need.intents))
    ids = advice.choose(res, need.intents)
    assert len(ids) <= advice.HARD_CAP and len(ids) < len(list(res.registry))
    single = advice.choose(res, ("forecast",))
    assert len(single) <= advice.SOFT_CAP


def test_presentation_has_no_ids_enums_or_raw_rows():
    body = analysis_body(debts=[debt("11111111-2222-3333-4444-555555555555", 5e6, 12, "FIXED", 1e6, "MONTHLY")])
    res = analyze(body)
    names = advice.resource_names(res)
    text = json.dumps([advice.present(i.to_dict(), names) for i in res.registry], ensure_ascii=False)
    assert "11111111-2222" not in text and "categoryMonths" not in text
    assert not any(word in text for word in ('"FORECAST"', '"PARTIAL"', '"DISCRETIONARY"', "health.", "rec.saving"))


# ------------------------------------------------------------ 3. scenarios and follow-ups

def scenario_kinds(question, history=(), body=None):
    need = advice.analysis_need(question, list(history))
    res = analyze(body or analysis_body(), advice.core_modules(need.intents))
    return [s["id"].split(".")[1] for s in advice.scenarios(question, need, res)], res


def test_scenario_extraction_from_the_question():
    assert scenario_kinds("Giảm 15% ăn uống thì 6 tháng tiết kiệm được bao nhiêu?")[0] == ["spending"]
    assert scenario_kinds("Nếu mất thu nhập 3 tháng thì sao?")[0] == ["incomeLoss"]
    assert scenario_kinds("Tôi có đủ khả năng mua laptop 15 triệu không?")[0] == ["purchase"]
    assert scenario_kinds("Mua xe 300 triệu sau 6 tháng được không?")[0] == ["newGoal"]
    assert scenario_kinds("Tăng tiết kiệm thêm 2 triệu/tháng thì 1 năm có bao nhiêu?")[0] == ["saving"]


def test_spending_cut_applies_to_the_named_category_only():
    # Phase 3 live R08: "giảm 15% mua sắm" was applied to all spending.
    question = "Giảm 15% ăn uống thì 6 tháng tiết kiệm được bao nhiêu?"
    need = advice.analysis_need(question, [])
    res = analyze(analysis_body(), advice.core_modules(need.intents))
    food = [row for row in res.registry.value("spend.baseline") if row["name"] == "Ăn uống"][0]
    out = advice.scenarios(question, need, res)[0]
    assert out["details"]["assumptions"] == {"monthlyDelta": pytest.approx(-0.15 * food["baseline"]), "category": "Ăn uống"}
    # the fixture has no "Mua sắm" category: never silently all spending
    shop = "Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu?"
    assert advice.scenarios(shop, advice.analysis_need(shop, []), res) == []
    total = advice.scenarios("Giảm chi tiêu 10% thì mỗi tháng dư bao nhiêu?",
                             advice.analysis_need("Giảm chi tiêu 10% thì mỗi tháng dư bao nhiêu?", []), res)[0]
    assert total["details"]["assumptions"]["category"] is None and total["details"]["assumptions"]["monthlyDelta"] == pytest.approx(
        -0.10 * res.registry.value("health.medianConsumption"))
    assert advice.scenarios("Giảm 15% cà phê thì sao?", advice.analysis_need("Giảm 15% cà phê thì sao?", []), res) == []


def test_scenario_amounts_and_assumptions_are_the_users():
    kinds, res = scenario_kinds("Mua xe 300 triệu sau 6 tháng được không?")
    out = [i for i in res.registry if i.id.startswith("scenario.newGoal")][0]
    assert out.details["assumptions"] == {"amount": 300_000_000.0, "months": 6, "already": 0.0}
    assert out.details["writesData"] is False


def test_follow_up_inherits_intent_and_the_users_own_amount_not_data():
    history = [{"role": "user", "content": "Tôi có đủ khả năng mua laptop 15 triệu không?"},
               {"role": "assistant", "content": "Bạn còn 20.000.000 đ."}]
    need = advice.analysis_need("Thế mua vào tháng sau thì sao?", history)
    assert need.follow_up and "purchase" in need.intents
    kinds, res = scenario_kinds("Thế mua vào tháng sau thì sao?", history)
    purchase = [i for i in res.registry if i.id.startswith("scenario.purchase")][0]
    assert purchase.details["assumptions"]["amount"] == 15_000_000          # from the user's turn
    assert purchase.details["assumptions"]["date"] == "2026-12-01"          # next month
    # the assistant's figure is never reused
    assert all(v != 20_000_000 for v in purchase.details["assumptions"].values())
    assert advice.analysis_need("Cảm ơn bạn", history) is None


def test_deadline_follow_up_changes_the_goal_deadline():
    goals = [{"id": "g1", "name": "Du lịch", "status": "IN_PROGRESS", "priority": "HIGH", "currency": "VND",
              "targetAmount": 50e6, "currentAmount": 0.0, "targetDate": "2027-02-19", "createdDate": "2026-05-30"}]
    body = analysis_body(goals=goals)
    history = [{"role": "user", "content": "Các mục tiêu của tôi có kịp hạn không?"}]
    kinds, res = scenario_kinds("Nếu dời hạn 3 tháng thì sao?", history, body)
    assert kinds == ["goalDeadline"]
    out = [i for i in res.registry if i.id.startswith("scenario.goalDeadline")][0]
    assert out.details["assumptions"]["newDate"] == "2027-05-19"


# ------------------------------------------------------------ 4. typed verifier

def metrics_for(question, body=None):
    need = advice.analysis_need(question, [])
    res = analyze(body or analysis_body(), advice.core_modules(need.intents))
    stated = advice.scenarios(question, need, res)
    selected = [res.registry.get(i).to_dict() for i in advice.choose(res, need.intents, [s["id"] for s in stated])]
    return selected, advice.verifier_metrics(selected)


def money(value):
    return f"{int(value):,}".replace(",", ".") + " đ"


def test_claim_that_does_not_match_the_answer_is_rejected():
    selected, metrics = metrics_for("30 ngày tới tôi có thiếu tiền không?")
    d30 = next(i for i in selected if i["id"] == "forecast.balance.d30")["value"]
    good = f"Dự kiến sau 30 ngày bạn còn khoảng {money(d30)}."
    assert conversation.advisor_reply_issues(good, metrics) == {}
    assert conversation.analysis_reply_issues(good, metrics) == {}
    wrong = f"Dự kiến sau 30 ngày bạn còn khoảng {money(d30 + 7_000_000)}."
    assert conversation.advisor_reply_issues(wrong, metrics) == {"unverified_advisor_value": 1}


def test_forecast_stated_as_fact_is_caught():
    selected, metrics = metrics_for("30 ngày tới tôi có thiếu tiền không?")
    d30 = next(i for i in selected if i["id"] == "forecast.balance.d30")["value"]
    assert conversation.analysis_reply_issues(f"Số dư của bạn là {money(d30)}.", metrics) == {"forecast_as_fact": 1}


def test_scenario_result_needs_its_assumption():
    selected, metrics = metrics_for("Tăng tiết kiệm thêm 2 triệu/tháng thì 1 năm có bao nhiêu?")
    assert conversation.analysis_reply_issues("Bạn sẽ có 24.000.000 đ.", metrics) == {"scenario_without_assumption": 1}
    assert conversation.analysis_reply_issues(
        "Nếu tiết kiệm thêm 2.000.000 đ mỗi tháng, sau 1 năm bạn có 24.000.000 đ.", metrics) == {}


def test_recommendation_over_capacity_is_caught():
    selected, metrics = metrics_for("Tôi nên tiết kiệm bao nhiêu mỗi tháng?")
    ceiling = advice.capacity_ceiling(selected)
    assert ceiling is not None
    over = f"Bạn nên tiết kiệm {money(ceiling + 5_000_000)} mỗi tháng."
    assert conversation.analysis_reply_issues(over, metrics, ceiling=ceiling)["recommendation_over_capacity"] == 1
    within = f"Bạn nên tiết kiệm {money(ceiling)} mỗi tháng."
    assert "recommendation_over_capacity" not in conversation.analysis_reply_issues(within, metrics, ceiling=ceiling)


def test_partial_data_requires_a_limitation_and_forbids_certainty():
    body = analysis_body(debts=[debt("x", 3e6)])            # a loan without an instalment plan → PARTIAL
    selected, metrics = metrics_for("Tôi có đủ khả năng mua laptop 15 triệu không?", body)
    limits = advice.decisive_limits(selected)
    assert limits and advice.inconclusive(selected)
    plain = "Bạn có thể mua laptop này."
    assert conversation.analysis_reply_issues(plain, metrics, limits=limits) == {"missing_limitation": 1}
    sure = "Bạn chắc chắn đủ khả năng mua laptop này, dù dữ liệu chưa đầy đủ."
    assert conversation.analysis_reply_issues(sure, metrics, limits=limits, inconclusive=True) == {
        "unsupported_advisor_feasibility": 1}
    live = "Bạn hoàn toàn có đủ khả năng mua chiếc laptop 15.000.000 đ."   # Phase 3 live R25
    assert conversation.analysis_reply_issues(live, metrics, limits=limits, inconclusive=True).get(
        "unsupported_advisor_feasibility") == 1
    hedged = "Mình chưa chắc chắn bạn đủ khả năng vì dữ liệu nợ chưa đầy đủ."
    assert conversation.analysis_reply_issues(hedged, metrics, limits=limits, inconclusive=True) == {}


def test_qualitative_judgement_is_not_blocked():
    selected, metrics = metrics_for("Đánh giá sức khỏe tài chính của tôi")
    text = ("Tình hình của bạn khá vững: thu nhập ổn định và chi tiêu thấp hơn nhiều so với thu nhập. "
            "Điểm nên ưu tiên là xây quỹ dự phòng trước khi tăng chi tiêu linh hoạt.")
    assert conversation.advisor_reply_issues(text, metrics) == {}
    assert conversation.analysis_reply_issues(text, metrics) == {}


def test_internal_codes_are_unsafe():
    for leak in ("Chỉ số health.medianIncome cho thấy…", "Trạng thái PARTIAL.", "Theo phanTichTaiChinh thì…"):
        assert conversation.advisor_reply_issues(leak, {}) == {"unsafe_output": 1}


def test_partial_publication_keeps_verified_lines():
    lines = "Bạn đang chi tiêu ổn định và còn dư mỗi tháng.\nĐiểm cần làm là giữ quỹ dự phòng đủ dùng.\nBạn đã chi 99.999.999 đ."
    kept = conversation.partial_text(lines, lambda line: {"x": 1} if "99.999.999" in line else {})
    assert "99.999.999" not in kept and kept.endswith(conversation.PARTIAL_NOTE)
    assert conversation.partial_text("Bạn đã chi 99.999.999 đ.", lambda line: {"x": 1}) is None
    # one paragraph: only the failing sentence is dropped
    paragraph = ("Tháng này bạn đã chi 99.999.999 đ, cao hơn thu nhập. Nguyên nhân chính là mua sắm tăng mạnh. "
                 "Bạn nên giữ chi mua sắm thấp hơn trong tháng tới để cân đối dòng tiền.")
    kept = conversation.partial_text(paragraph, lambda text: {"x": 1} if "99.999.999" in text else {})
    # Phase 4 §1.2 (changed expectation): "Nguyên nhân chính là …" lost its subject with the dropped sentence, so it
    # goes too; one sentence alone is not published as an answer (Phase 3 kept it as the opening sentence).
    assert kept is None
    longer = paragraph + " Chi ăn uống của bạn vẫn ổn định qua các tháng gần đây."
    kept = conversation.partial_text(longer, lambda text: {"x": 1} if "99.999.999" in text else {})
    assert kept.startswith("Bạn nên giữ chi mua sắm") and "Nguyên nhân chính" not in kept


def test_scenario_result_must_be_the_simulators():
    # Phase 3 live R08: a what-if result Gemini wrote itself, phrased as "nếu bạn …", passed as a free proposal.
    metrics = {"analysis.scenario.spending.1": {"value": Decimal(6220800), "unit": "VND", "kind": "SCENARIO"},
               "analysis.scenario.spending.1[6]": {"value": Decimal(3110400), "unit": "VND", "kind": "SCENARIO"}}
    wrong = "Nếu bạn giảm 15% chi mua sắm, số tiền tích lũy thêm sẽ là 77.354.150 đ sau 6 tháng."
    right = "Nếu bạn giảm 15% chi mua sắm, số tiền tích lũy thêm sẽ là 3.110.400 đ sau 6 tháng."
    own = "Nếu bạn để dành 3.000.000 đ mỗi tháng thì quỹ sẽ tăng đều."
    check = lambda text: conversation.analysis_reply_issues(text, metrics, scenario=True, stated=(3000000,))
    assert check(wrong) == {"unverified_scenario_value": 1}
    assert check(right) == {} and check(own) == {}
    assert conversation.analysis_reply_issues(wrong, metrics) == {}       # no what-if this turn: not judged here


def test_advice_to_cut_obligations_is_caught():
    # Phase 3 live R09: "ưu tiên rà soát lại các khoản chi lớn như nhà ở và ăn uống".
    check = lambda text: conversation.analysis_reply_issues(text, {}, protected=("nha o", "giao duc", "tra no"))
    assert check("Bạn nên ưu tiên rà soát lại các khoản chi lớn như nhà ở và ăn uống.") == {"obligation_cut": 1}
    assert check("Bạn có thể giảm chi giải trí 1.330.912 đ mỗi tháng.") == {}
    assert check("Các khoản nghĩa vụ như nhà ở, giáo dục không nên cắt giảm.") == {}
    assert check("Hãy giữ nguyên tiền nhà ở và tiếp tục trả nợ đúng hạn.") == {}
    assert check("Tỷ trọng chi nhà ở giảm từ 47% xuống 40% trong tháng này.") == {}   # a fact, not advice
    assert check("Bạn nên lưu ý không cắt giảm các khoản nghĩa vụ bắt buộc như nhà ở.") == {}   # live PO-D01


def test_malformed_figure_is_unverified_not_an_error():
    issues = conversation.advisor_reply_issues("Bạn đã dùng 4.992.544 đ trên hạn mức 7.38.443 đ.", {})
    assert issues.get("unverified_advisor_value") == 1
    assert conversation.analysis_reply_issues("Hạn mức tháng tới là 7.38.443 đ.", {}) == {}


def test_answer_saying_your_income_is_stable_is_not_about_another_person():
    from finai.security.chat_guard import named_owner
    assert not named_owner("Thu nhập điển hình của bạn ổn định ở mức 28.000.000 đồng.")
    assert named_owner("Số dư của Minh là bao nhiêu?") and named_owner("tiền của bạn Hùng còn bao nhiêu")


# ------------------------------------------------------------ 5. full turns (fake Spring, fake Gemini)

def test_full_turn_one_generation_analysis_prompt_and_no_raw_rows():
    backend = Backend()
    result, descriptor, seen = turn("Đánh giá sức khỏe tài chính của tôi",
                                    "Tài chính của bạn khá ổn: thu nhập đều và chi tiêu thấp hơn thu nhập.", backend)
    assert seen["calls"] == 1 and seen["system"] == conversation.ADVISOR_ANALYSIS_PROMPT
    assert [args["sections"] for _, args in backend.calls][-1] == ["analysis"]
    assert "phanTichTaiChinh" in seen["payload"] and "categoryMonths" not in seen["payload"]
    assert "recentRows" not in seen["payload"] and "receipt-analysis" not in seen["payload"]
    assert result["proposals"] == [] and result["message"].startswith("Tài chính của bạn khá ổn")
    assert descriptor["parts"][0]["proofs"] == [0, 1]


def test_simple_read_does_not_call_the_analysis_read():
    backend = Backend()
    _route = _route_tools("Tháng này tôi chi bao nhiêu?", [], False)
    assert _route.reason != "personal_advice"


def test_missing_limitation_is_added_without_a_second_call():
    backend = Backend(analysis_body(debts=[debt("x", 3e6)]))
    result, _, seen = turn("Tôi có đủ khả năng mua laptop 15 triệu không?",
                           "Bạn có thể cân nhắc mua sau khi giữ đủ quỹ dự phòng.", backend)
    assert seen["calls"] == 1
    assert "Lưu ý về dữ liệu:" in result["message"]


def test_wrong_number_gets_one_repair_then_partial_or_fallback_never_publishes_it():
    backend = Backend()
    replies = {1: "Bạn đang ổn.\nThu nhập của bạn là 77.777.777 đ.\nHãy giữ thói quen chi tiêu hiện tại.",
               2: "Bạn đang ổn.\nThu nhập của bạn là 77.777.777 đ.\nHãy giữ thói quen chi tiêu hiện tại."}
    result, _, seen = turn("Đánh giá sức khỏe tài chính của tôi", lambda n: replies[n], backend)
    assert seen["calls"] == 2                      # at most one repair
    assert "77.777.777" not in result["message"]


def test_each_turn_rereads_and_a_revoked_analysis_is_not_reused():
    first = Backend()
    turn("Đánh giá sức khỏe tài chính của tôi", "Tài chính của bạn khá ổn.", first)
    second = Backend(deny_analysis=True)
    history = [{"role": "user", "content": "Đánh giá sức khỏe tài chính của tôi"},
               {"role": "assistant", "content": "Tài chính của bạn khá ổn."}]
    result, _, seen = turn("Vậy điểm yếu lớn nhất là gì?", "Điểm cần chú ý là quỹ dự phòng.", second, history)
    assert ["analysis"] in [args["sections"] for _, args in second.calls]        # read again this turn
    assert seen["system"] != conversation.ADVISOR_ANALYSIS_PROMPT               # nothing from the old turn
    assert "phanTichTaiChinh" not in seen["payload"]


def test_simulation_turn_never_writes_or_proposes():
    backend = Backend()
    result, _, _ = turn("Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu?",
                        "Nếu giảm chi, bạn sẽ có thêm tiền để dành.", backend)
    assert result["proposals"] == [] and not result.get("draft")


def test_voice_turn_uses_the_same_data_and_checks():
    backend = Backend()
    result, _, seen = turn("Tài chính tôi ổn không?", "Tài chính của bạn khá ổn. Bạn nên giữ quỹ dự phòng.",
                           backend, voice=True)
    assert seen["system"] == conversation.ADVISOR_ANALYSIS_PROMPT
    assert "phanTichTaiChinh" in seen["payload"]
