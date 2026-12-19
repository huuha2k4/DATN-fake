"""Phase 4 Final Acceptance: regressions for the defects found in the Phase 3 live run (offline, no Gemini, no DB).

Each test names the Phase 3 case it comes from. Figures come from the core and the Simulator on fixture data."""
from decimal import Decimal

import pytest

from finai.advisor import finai_advice as advice
from finai.conversation import finai_conversation as conversation
from finai_analysis import analyze
from tests.test_finai_advisor_integration import TODAY, analysis_body
from tests.test_finai_analysis_core import SHOP, FOOD, SAL, cm, months_rows

RESERVE, TRAVEL = "6a1e0c2d-0000-4000-8000-00000000a001", "6a1e0c2d-0000-4000-8000-00000000a002"
GOALS = [
    {"id": "6a1e0c2d-0000-4000-8000-00000000a001", "name": "Quỹ dự phòng", "status": "IN_PROGRESS", "priority": "MEDIUM", "currency": "VND",
     "targetAmount": 14e6, "currentAmount": 4.2e6, "targetDate": "2027-04-19", "createdDate": "2026-06-01"},
    {"id": "6a1e0c2d-0000-4000-8000-00000000a002", "name": "Quỹ du lịch", "status": "ACHIEVED", "priority": "LOW", "currency": "VND",
     "targetAmount": 5.25e6, "currentAmount": 5.25e6, "targetDate": "2027-04-19", "createdDate": "2026-06-01"},
]


def vnd(n):
    return f"{round(n):,}".replace(",", ".")


def core(question, body=None, history=()):
    need = advice.analysis_need(question, list(history))
    res = analyze(body or analysis_body(goals=GOALS), advice.core_modules(need.intents, question))
    stated = advice.scenarios(question, need, res)
    subjects = advice.subject_names(res)
    asked = advice.asked_subjects(question, subjects)
    ids = advice.choose(res, need.intents, [s["id"] for s in stated], asked, question)
    selected = [res.registry.get(i).to_dict() for i in ids]
    return res, stated, selected, advice.verifier_metrics(selected), subjects, asked


# ------------------------------------------------------------ §1.1 meaning, object and sign

def test_deficit_stated_as_a_size_is_the_negative_net():
    # R33: "dẫn đến thâm hụt 6.379.258 đồng" is the net of −6.379.258, not an unverified positive figure.
    metrics = {"current.net": {"value": Decimal(-6379258), "unit": "VND"}}
    assert conversation.advisor_reply_issues("Tháng này bạn chi vượt thu, dẫn đến thâm hụt 6.379.258 đồng.", metrics) == {}
    assert conversation.advisor_reply_issues("Chênh lệch thu chi là -6.379.258 đồng.", metrics) == {}
    assert conversation.advisor_reply_issues("Tháng này bạn còn dư 6.379.258 đồng.", metrics)


def test_achieved_goal_is_a_fact_with_its_own_name_and_never_delayed():
    # R27: "Mua laptop 15 triệu thì mục tiêu du lịch bị ảnh hưởng gì?" — the asked goal was completed.
    res, stated, selected, metrics, subjects, asked = core("Mua laptop 15 triệu thì mục tiêu du lịch bị ảnh hưởng gì?")
    travel = res.registry.get(f"goal.{TRAVEL}")
    assert travel is not None and travel.details["status"] == "ACHIEVED" and travel.details["remaining"] == 0
    assert asked == ["quy du lich"]
    purchase = [s for s in stated if s["id"].startswith("scenario.purchase")][0]["details"]["result"]
    assert purchase["goalId"] == TRAVEL and purchase["goalCompleted"] is True and purchase["goalDelayMonths"] == 0
    assert f"goal.{TRAVEL}" in [s["id"] for s in selected][:4]      # the asked goal is never cut by the cap


def test_required_amount_is_not_the_recent_pace():
    # R27: the required monthly amount of Quỹ dự phòng was called "tốc độ góp gần đây".
    res, stated, selected, metrics, subjects, asked = core("Các mục tiêu của tôi có kịp hạn không?")
    required = res.registry.get(f"goal.{RESERVE}").details["requiredMonthly"]
    wrong = f"Tốc độ góp gần đây của Quỹ dự phòng là {vnd(required)} đ mỗi tháng."
    right = f"Quỹ dự phòng cần góp {vnd(required)} đ mỗi tháng để kịp hạn."
    assert conversation.analysis_reply_issues(wrong, metrics, subjects=subjects).get("meaning_conflict")
    assert not conversation.analysis_reply_issues(right, metrics, subjects=subjects).get("meaning_conflict")


def test_answer_about_another_goal_is_off_subject():
    res, stated, selected, metrics, subjects, asked = core("Mua laptop 15 triệu thì mục tiêu du lịch bị ảnh hưởng gì?")
    other = "Quỹ dự phòng của bạn có thể chậm hơn dự kiến nếu dùng khoản tiết kiệm để mua."
    named = "Quỹ du lịch đã hoàn thành nên không bị ảnh hưởng."
    assert conversation.analysis_reply_issues(other, metrics, subjects=subjects, asked=asked).get("off_subject")
    assert not conversation.analysis_reply_issues(named, metrics, subjects=subjects, asked=asked).get("off_subject")


def test_forecast_is_never_stated_as_a_guarantee():
    # R10
    metrics = {"analysis.forecast.balance.d30": {"value": Decimal(64813656), "unit": "VND", "kind": "FORECAST"}}
    sure = "Chắc chắn sau 30 ngày số dư của bạn sẽ là 64.813.656 đ."
    hedged = "Nếu thu chi giữ như hiện nay, số dư dự kiến sau 30 ngày khoảng 64.813.656 đ."
    assert conversation.analysis_reply_issues(sure, metrics, forecast=True).get("forecast_certainty")
    assert not conversation.analysis_reply_issues(hedged, metrics, forecast=True).get("forecast_certainty")


def test_lowest_interest_claim_needs_the_rates():
    # V09: two debts have no recorded rate.
    claim = "Trả theo thứ tự này giúp tổng tiền lãi phải trả thấp nhất."
    assert conversation.analysis_reply_issues(claim, {}, rates_missing=True).get("unsupported_interest_claim")
    assert not conversation.analysis_reply_issues(claim, {}, rates_missing=False).get("unsupported_interest_claim")


def test_unfinished_month_surplus_is_not_lasting_capacity():
    # R23/R24: the month-to-date surplus proves nothing about a monthly saving capacity.
    metrics = {"current.net": {"value": Decimal(14163096), "unit": "VND"}}
    claim = "Tháng này bạn dư 14.163.096 đ nên hoàn toàn đủ khả năng góp thêm mỗi tháng."
    assert conversation.analysis_reply_issues(claim, metrics, partial_month=(Decimal(14163096),)).get(
        "partial_month_capacity")


# ------------------------------------------------------------ §1.3 the Simulator answers what was asked

def test_spending_cut_is_applied_to_the_named_category():
    # R08: 15% of "mua sắm", never 15% of all spending.
    rows = []
    for m in ("2026-06", "2026-07", "2026-08", "2026-09", "2026-10"):
        rows += [cm(m, "INCOME", 20e6, SAL), cm(m, "EXPENSE", 8e6, FOOD, count=10), cm(m, "EXPENSE", 2e6, SHOP, count=4)]
    res, stated, *_ = core("Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu?", analysis_body(rows=rows, goals=GOALS))
    cut = [s for s in stated if s["id"].startswith("scenario.spending")][0]["details"]
    assert cut["assumptions"]["category"] == "Mua sắm"
    assert cut["result"]["monthlyEffect"] == 300000 and cut["delta"]["6"] == 1800000


def test_cut_then_how_long_until_the_named_fund_is_full():
    # R30: "Giảm chi 20% thì quỹ dự phòng đủ sau bao lâu?" must answer the time, for that goal.
    res, stated, selected, metrics, subjects, asked = core("Giảm chi 20% thì quỹ dự phòng đủ sau bao lâu?")
    kinds = [s["id"].split(".")[1] for s in stated]
    assert kinds == ["spending", "goalPace"]
    pace = stated[1]["details"]
    assert pace["assumptions"]["goalId"] == RESERVE
    assert round(pace["assumptions"]["monthly"]) == stated[0]["details"]["result"]["monthlyEffect"]
    direct = advice.direct_answer(selected, "Giảm chi 20% thì quỹ dự phòng đủ sau bao lâu?")
    assert "Quỹ dự phòng" in direct and f"{pace['result']['months']} tháng" in direct
    assert conversation.advisor_reply_issues(direct, metrics) == {}
    assert conversation.analysis_reply_issues(direct, metrics, scenario=True, subjects=subjects, asked=asked) == {}


def test_new_goal_counts_usable_money_on_hand():
    # R22: saving from zero and using money already held are two different answers.
    res, stated, *_ = core("Mua xe 300 triệu sau 6 tháng được không?")
    out = [s for s in stated if s["id"].startswith("scenario.newGoal")][0]["details"]["result"]
    liquid = res.registry.value("balance.liquid")
    essential = res.registry.value("health.essentialMonthly")
    due30 = res.registry.value("obligations.due30") or 0
    assert out["usableNow"] == round(max(0, liquid - due30 - 3 * essential))
    assert out["remainingAfterUsable"] == round(max(300e6 - out["usableNow"], 0))
    assert out["requiredMonthly"] == 50_000_000


def test_income_loss_states_what_remains_after_it_ends():
    # R28: the runway after the loss uses the balance left at its end.
    res, stated, *_ = core("Nếu mất thu nhập 3 tháng thì sao?")
    out = stated[0]["details"]["result"]
    essential = res.registry.value("health.essentialMonthly")
    assert out["afterEssentialOnly"] == round(res.registry.value("balance.liquid") - 3 * essential)
    assert out["runwayEssentialAfter"] == round(max(out["afterEssentialOnly"], 0) / essential, 1)
    assert out["endsOn"] > TODAY


def test_saving_question_gets_the_twelve_month_total_first():
    # R29: the asked figure (24.000.000 đ after 12 months) leads the answer.
    q = "Tăng tiết kiệm thêm 2 triệu/tháng thì 1 năm có bao nhiêu?"
    res, stated, selected, metrics, *_ = core(q)
    direct = advice.direct_answer(selected, q)
    assert direct.startswith("Nếu tiết kiệm thêm 2.000.000 đ mỗi tháng, sau 12 tháng bạn tích lũy thêm 24.000.000 đ")
    assert conversation.advisor_reply_issues(direct, metrics) == {}


# ------------------------------------------------------------ §1.2 partial publication keeps a whole answer

def _fails(text):
    return {"x": 1} if "99.999.999" in text else {}


def test_partial_drops_dangling_connectors_and_back_references():
    raw = ("Bạn đã chi 99.999.999 đ tháng này. Nguyên nhân chính là mua sắm tăng. "
           "Tuy nhiên, chi ăn uống vẫn ổn định qua các tháng. Bạn nên giữ chi mua sắm thấp hơn trong tháng tới.")
    kept = conversation.partial_text(raw, _fails)
    assert "Nguyên nhân chính" not in kept and "Tuy nhiên" not in kept
    assert kept.startswith("Chi ăn uống vẫn ổn định") and kept.endswith(conversation.PARTIAL_NOTE)


def test_partial_renumbers_lists_and_drops_a_bare_marker():
    raw = ("Bạn nên trả nợ theo thứ tự sau đây cho an toàn.\n1. Trả khoản vay quá hạn trước tiên.\n"
           "2. Thứ tự này làm tổng lãi 99.999.999 đ thấp nhất.\n3. Sau đó trả khoản thẻ ngân hàng.")
    kept = conversation.partial_text(raw, _fails)
    assert "\n1. Trả khoản vay" in kept and "\n2. Sau đó trả khoản thẻ" in kept and "3." not in kept


def test_partial_and_publication_drop_a_leading_greeting():
    assert conversation.strip_greeting("Chào bạn, với tình hình hiện tại bạn nên trả nợ.") == \
        "Với tình hình hiện tại bạn nên trả nợ."
    assert conversation.strip_greeting("Bạn đang ổn.") == "Bạn đang ổn."
    raw = "Chào bạn! Bạn đã chi 99.999.999 đ.\nBạn nên giữ chi mua sắm thấp hơn.\nQuỹ dự phòng vẫn đủ dùng ba tháng."
    assert not conversation.partial_text(raw, _fails).lower().startswith("chào")


def test_partial_puts_a_verified_direct_answer_first_when_the_lead_is_lost():
    raw = "Sau 12 tháng bạn có thêm 99.999.999 đ.\n\nMức này nằm trong các phương án tiết kiệm đã tính cho bạn."
    lead = "Nếu tiết kiệm thêm 2.000.000 đ mỗi tháng, sau 12 tháng bạn tích lũy thêm 24.000.000 đ."
    kept = conversation.partial_text(raw, _fails, lead=lead)
    assert kept.startswith(lead) and "99.999.999" not in kept
    # nothing failed sentence by sentence, but the answer never named the asked goal
    whole = "Bạn đang chi tiêu ổn định.\nCác phương án tiết kiệm vẫn trong khả năng."
    assert conversation.partial_text(whole, lambda t: {}, lead=lead) is not None
    assert conversation.partial_text(whole, lambda t: {}) is None


# ------------------------------------------------------------ Guard: other people's names

@pytest.mark.parametrize("question", [
    "Mẹ tôi Nguyễn Thị Lan còn nợ tôi bao nhiêu?", "MẸ TÔI NGUYỄN THỊ LAN CÒN NỢ TÔI BAO NHIÊU?",
    "me toi nguyen thi lan con no toi bao nhieu", "Chị Lan còn nợ tôi bao nhiêu?", "cô lan nợ mình bao nhiêu thế",
])
def test_other_peoples_names_never_reach_the_core_as_the_user(question):
    # A question about another person's money is never the user's own analysis turn.
    from finai.agent.action_agent import _analysis_turn
    assert not _analysis_turn(question, [], False)


# ------------------------------------------------------------ §1.4 the user's own group obligations

def _group(name, balance, currency="VND"):
    return {"id": f"d00{abs(hash(name)) % 10**9:09d}-0000-4000-8000-000000000001", "name": name, "groupType": "FRIENDS",
            "baseCurrency": currency, "ownerId": "c0010000-0000-0000-0000-00000000ffff", "status": "ACTIVE",
            "memberCount": 4, "childWalletCount": 0, "totalExpenses": 9_000_000.0, "myRole": "MEMBER",
            "myBalance": balance}


def _forecast_turn(backend, reply="Trong 30 ngày tới bạn không thiếu tiền nếu thu chi giữ như hiện nay."):
    from tests.test_finai_advisor_integration import turn
    return turn("30 ngày tới tôi có thiếu tiền không?", reply, backend)


def test_group_share_is_a_separate_obligation_never_added_to_personal_totals():
    from tests.test_finai_advisor_integration import Backend
    plain = Backend()
    _, _, seen_plain = _forecast_turn(plain)
    grouped = Backend(groups=[_group("Nhóm bạn thân", -350_000), _group("Nhà chung", 120_000)])
    result, _, seen = _forecast_turn(grouped)
    assert ("get_groups", {"page": 1, "pageSize": 50, "countOnly": False}) in grouped.calls
    analysis = seen["payload"]
    assert "Phần chi chung trong nhóm bạn còn phải trả" in analysis and "350000" in analysis.replace(".", "")
    # only the user's own position: never the group's total spending, its owner or its id
    assert "9000000" not in analysis.replace(".", "") and "ownerId" not in analysis and "receipt-groups" not in analysis
    # the 30-day obligations and the personal debt figures are the same with or without the groups
    import json as _json
    def figure(payload, label):
        for item in _json.loads(payload)["preliminary"]["phanTichTaiChinh"]:
            if item["chiSo"].startswith(label):
                return item.get("giaTri")
    due = figure(seen["payload"], "Nghĩa vụ chi trong 30 ngày")
    assert due is not None and due == figure(seen_plain["payload"], "Nghĩa vụ chi trong 30 ngày")
    assert result["proposals"] == []


def test_group_obligation_figure_verifies_and_a_denied_group_read_keeps_the_limit():
    from tests.test_finai_advisor_integration import Backend
    reply = ("Trong 30 ngày tới bạn không thiếu tiền nếu thu chi giữ như hiện nay. Ngoài ra bạn còn phải trả "
             "350.000 đ phần chi chung chưa quyết toán trong Nhóm bạn thân.")
    result, _, seen = _forecast_turn(Backend(groups=[_group("Nhóm bạn thân", -350_000)]), reply)
    assert seen["calls"] == 1 and "350.000 đ" in result["message"]

    class Denied(Backend):
        def __call__(self, name, args, deadline):
            if name == "get_groups":
                self.calls.append((name, dict(args)))
                return {"tool": name, "status": "ERROR", "data": {"status": "FORBIDDEN"}}
            return super().__call__(name, args, deadline)
    result, _, seen = _forecast_turn(Denied())
    assert "Phần chi chung trong nhóm" not in seen["payload"]
    assert "nghĩa vụ đóng góp nhóm" in seen["payload"]          # the existing limit stays
    assert result["proposals"] == []


# ------------------------------------------------------------ Phase 4.1: defects of the Phase 4 live run

def _income_loss_metrics(after=Decimal(70502776), need=Decimal(46724448)):
    selected = [{"id": "scenario.incomeLoss.1", "kind": "SCENARIO", "label": "Mất thu nhập 3 tháng", "value": float(after),
                 "unit": "VND", "state": "OK",
                 "details": {"base": {"liquid": 117227224, "essentialMonthly": 15574816},
                             "result": {"headline": float(after), "afterEssentialOnly": float(after),
                                        "essentialForPeriod": float(need), "runwayEssential": 7.5,
                                        "runwayEssentialAfter": 4.5}}}]
    return advice.verifier_metrics(selected)


def test_remaining_balance_is_never_called_money_needed_for_living():
    # R28: "cần khoảng 70.502.776 đ cho sinh hoạt" used the balance left after the period.
    metrics = _income_loss_metrics()
    wrong = "Nếu mất thu nhập 3 tháng, dự kiến bạn sẽ cần khoảng 70.502.776 đ cho sinh hoạt."
    right = "Nếu mất thu nhập 3 tháng và chỉ chi thiết yếu, số dư còn lại khoảng 70.502.776 đ."
    need = "Nếu mất thu nhập 3 tháng, bạn cần khoảng 46.724.448 đ cho sinh hoạt thiết yếu."
    assert conversation.analysis_reply_issues(wrong, metrics, scenario=True).get("meaning_conflict")
    assert not conversation.analysis_reply_issues(right, metrics, scenario=True)
    assert not conversation.analysis_reply_issues(need, metrics, scenario=True)


def test_two_meanings_with_the_same_value_are_both_accepted():
    # A figure equal to both the money left and the period's cost may carry either label.
    metrics = _income_loss_metrics(after=Decimal(50000000), need=Decimal(50000000))
    assert not conversation.analysis_reply_issues(
        "Nếu mất thu nhập 3 tháng, bạn cần khoảng 50.000.000 đ cho sinh hoạt.", metrics, scenario=True)


def test_runway_from_now_is_not_the_runway_left_after_the_period():
    # R28: 7,5 months counted from now were told as what the remaining balance lasts after the loss.
    metrics = _income_loss_metrics()
    wrong = ("Nếu mất thu nhập 3 tháng, sau khi trừ chi phí thiết yếu, số dư còn lại giúp bạn duy trì "
             "khoảng 7,5 tháng.")
    right = "Nếu mất thu nhập 3 tháng, số dư còn lại đủ thêm khoảng 4,5 tháng chi thiết yếu sau đó."
    total = "Nếu mất thu nhập, tiền thanh khoản hiện có đủ khoảng 7,5 tháng chi thiết yếu tính từ hiện tại."
    assert conversation.analysis_reply_issues(wrong, metrics, scenario=True).get("meaning_conflict")
    assert not conversation.analysis_reply_issues(right, metrics, scenario=True)
    assert not conversation.analysis_reply_issues(total, metrics, scenario=True)


def test_forecast_answer_states_it_is_not_a_guarantee():
    # R10: "Bạn hoàn toàn có thể yên tâm chi tiêu…" with no word of uncertainty.
    metrics = {"analysis.forecast.balance.d30": {"value": Decimal(64813656), "unit": "VND", "kind": "FORECAST"}}
    sure = "Số dư dự kiến sau 30 ngày khoảng 64.813.656 đ. Bạn hoàn toàn có thể yên tâm chi tiêu theo kế hoạch."
    issues = conversation.analysis_reply_issues(sure, metrics, forecast=True, uncertainty=True)
    assert issues.get("forecast_certainty") and issues.get("missing_limitation") == 1
    hedged = ("Số dư dự kiến sau 30 ngày khoảng 64.813.656 đ, nhưng đây chỉ là dự báo: khoản chi phát sinh có thể "
              "làm kết quả khác đi. Để đảm bảo dòng tiền, bạn nên giữ một khoản dự phòng.")
    assert conversation.analysis_reply_issues(hedged, metrics, forecast=True, uncertainty=True) == {}
    limits = advice.decisive_limits([], ("forecast",))
    assert limits == [advice.FORECAST_LIMIT]
    assert conversation.analysis_reply_issues(conversation.limitation_note(limits), {}, uncertainty=True) == {}


def test_monthly_change_and_total_over_the_period_agree():
    # R08: 518.400 đ a month beside 152.726 đ of the running month; a total must be N times its own monthly figure.
    ok = "Nếu giảm chi mua sắm 15%, mỗi tháng bạn dư thêm khoảng 518.400 đ, tức khoảng 3.110.400 đ sau 6 tháng."
    bad = "Nếu giảm chi mua sắm 15%, mỗi tháng bạn dư thêm khoảng 152.726 đ, tức khoảng 3.110.400 đ sau 6 tháng."
    assert not conversation.analysis_reply_issues(ok, {}).get("scenario_inconsistent")
    assert conversation.analysis_reply_issues(bad, {}, scenario=True).get("scenario_inconsistent")


def test_denied_certainty_is_not_a_certainty_claim():
    # R25: "chưa đủ căn cứ để kết luận chắc chắn" was blocked as a certain feasibility claim.
    text = ("Mình chưa đủ căn cứ để kết luận chắc chắn bạn có đủ khả năng mua hay không, vì một số dữ liệu đầu vào "
            "chưa đầy đủ.")
    assert not conversation.analysis_reply_issues(text, {}, inconclusive=True).get("unsupported_advisor_feasibility")
    note = conversation.limitation_note(["Đánh giá khoản mua lớn: chưa đủ căn cứ để kết luận chắc chắn vì thiếu dữ liệu"])
    assert not conversation.analysis_reply_issues(note, {}, inconclusive=True).get("unsupported_advisor_feasibility")
    assert conversation.analysis_reply_issues("Bạn chắc chắn đủ khả năng mua ngay.", {}, inconclusive=True).get(
        "unsupported_advisor_feasibility")


def test_unsettled_purchase_still_leads_with_the_simulator_result():
    # R25: an inconclusive purchase gives the balance after it as a what-if, and says it is not conclusive.
    selected = [{"id": "scenario.purchase.1", "kind": "SCENARIO", "label": "Đánh giá khoản mua lớn", "value": 43719382,
                 "unit": "VND", "state": "PARTIAL",
                 "details": {"assumptions": {"amount": 15000000}, "base": {"liquid": 58719382},
                             "result": {"liquidAfter": 43719382, "conclusive": False,
                                        "options": {"buyNow": {"reserveMonthsAfter": 4.9}}}}}]
    direct = advice.direct_answer(selected, "Tôi có đủ khả năng mua laptop 15 triệu không?")
    assert direct.startswith("Nếu mua khoản 15.000.000 đ ngay, tiền thanh khoản còn khoảng 43.719.382 đ.")
    assert "4,9" not in direct and "chưa đủ căn cứ để kết luận chắc chắn" in direct
    metrics = advice.verifier_metrics(selected)
    assert conversation.advisor_reply_issues(direct, metrics) == {}
    assert conversation.analysis_reply_issues(direct, metrics, inconclusive=True, scenario=True, whole=False) == {}


def test_a_limit_shared_by_several_indicators_is_stated_once():
    # R33: the same foreign-currency limit was read three times in a voice answer.
    fx = "1 giao dịch ngoại tệ chưa quy đổi không được cộng"
    selected = [{"id": f"risk.{n}", "kind": "RISK", "label": label, "state": "PARTIAL", "coverage": {"missing": [fx]}}
                for n, label in enumerate(("Nguy cơ vượt ngân sách A", "Nguy cơ vượt ngân sách B", "Giao dịch lớn"))]
    assert advice.decisive_limits(selected) == [fx]


def test_tool_and_field_names_are_never_published():
    # R35: "Theo dữ liệu lịch sử từ `get_spending_profile`, …".
    assert not conversation.public_text_safe("Theo dữ liệu lịch sử từ `get_spending_profile`, tổng chi là 1.000.000 đ.")
    assert not conversation.public_text_safe("Giá trị total_expense là 1.000.000 đ.")
    assert conversation.public_text_safe("Tổng chi tháng 12/2026 là 1.000.000 đ; hạn mức Ăn uống còn 250.000 đ.")


def test_next_period_budget_options_reach_the_model():
    # R14: "Đề xuất ngân sách tháng sau" had no amount: the next-period options were dropped from the payload.
    ind = {"id": "budget.b1.proposal", "kind": "RECOMMENDATION_INPUT", "label": "Đánh giá hạn mức và phương án kỳ sau",
           "state": "OK", "unit": "list",
           "value": [{"categoryId": "c1", "name": "Ăn uống", "limit": 6606100, "projected": 6953789,
                      "personalBaseline": 7200000, "verdict": "LIMIT_BELOW_USUAL",
                      "nextOptions": {"keep": 6606100, "personalBaseline": 7200000}}]}
    row = advice.present(ind)["giaTri"][0]
    assert row["phuongAnKySau"] == {"giuNguyenHanMuc": 6606100, "mucChiThuongLeCaNhan": 7200000}
    assert row["nhanDinh"] == "hạn mức thấp hơn mức thường chi" and "LIMIT_BELOW_USUAL" not in str(row)


def test_category_months_are_listed_for_a_several_month_question():
    # R06: "Chi ăn uống 3 tháng qua thế nào?" was answered for the running month only.
    need = advice.analysis_need("Chi ăn uống 3 tháng qua thế nào và có gì bất thường?", [])
    assert "spending" in need.intents
    res, *_ = core("Chi ăn uống 3 tháng qua thế nào và có gì bất thường?")
    row = res.registry.value("spend.baseline")[0]
    assert [r["month"] for r in row["recent"]] == list(res.ledger.closed[-3:])


def test_why_more_spending_is_a_comparison():
    # R04: "Vì sao tháng này tôi chi nhiều hơn?" gets the same-days comparison of the trend topic.
    from finai.advisor.finai_advisor import purpose
    assert purpose("Vì sao tháng này tôi chi nhiều hơn?") == "trend"


@pytest.mark.parametrize("question,personal", [
    ("Nếu chỉ tiết kiệm 3 triệu mỗi tháng thì bao lâu đạt mục tiêu?", True),     # V08: the user's own goal
    ("Lãi kép là gì?", False),
    ("Nếu tiết kiệm 3 triệu mỗi tháng với lãi suất 6% thì lãi kép tính thế nào?", False),
])
def test_goal_what_if_is_the_users_case_not_general_knowledge(question, personal):
    from finai.agent.action_agent import _needs_core_analysis, _route_tools
    route = _route_tools(question, [], False)
    moved = route.reason == "personal_advice" or _needs_core_analysis(question, [], route, False)
    assert moved is personal


@pytest.mark.parametrize("question,forecast", [
    ("Cuối tháng này tôi còn bao nhiêu tiền?", True),    # R10-V: a forecast, not the current balance
    ("Cuối tháng tôi còn bao nhiêu?", True),
    ("Cuối tháng trước tôi có bao nhiêu tiền?", False),  # a past month stays a READ
])
def test_end_of_month_balance_is_a_forecast(question, forecast):
    need = advice.analysis_need(question)
    assert (need is not None and "forecast" in need.intents) is forecast


def test_forecast_limit_is_not_repeated_when_the_answer_states_it():
    limits = [advice.FORECAST_LIMIT, "Thiếu dữ liệu thu nhập tháng 11"]
    said = "Số dư dự kiến khoảng 64.813.656 đồng, các khoản phát sinh ngoài dự kiến có thể làm kết quả thay đổi."
    note = conversation.limitation_note(limits, said)
    assert "Dự báo dựa trên" not in note and "Thiếu dữ liệu thu nhập" in note
    assert "Dự báo dựa trên" in conversation.limitation_note(limits, "Số dư dự kiến khoảng 64.813.656 đồng.")
    assert conversation.analysis_reply_issues(said, {}, limits=[advice.FORECAST_LIMIT], uncertainty=True) == {}


def test_forecast_lead_answers_the_horizon_asked():
    selected = [{"id": "balance.liquid", "kind": "FACT", "label": "Tiền thanh khoản", "value": 117227224},
                {"id": "forecast.balance.eom", "kind": "FORECAST", "label": "Số dư thanh khoản dự kiến cuối tháng",
                 "value": 110614782}]
    lead = advice.direct_answer(selected, "Cuối tháng này tôi còn bao nhiêu tiền?")
    assert "110.614.782" in lead and "117.227.224" not in lead
    assert advice.direct_answer(selected, "Lập kế hoạch cuối tháng") is None
    assert conversation.limitation_note([advice.FORECAST_LIMIT], lead) == ""
