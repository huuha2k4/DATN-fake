from unittest import TestCase
from unittest.mock import patch
from unittest.mock import Mock
import json

from finai.conversation import finai_conversation as conversation
from finai.agent.action_agent import _route_tools, run_action_chat
from finai.conversation.finai_publication import observe_publication
from langchain_core.messages import AIMessage
from tests import test_action_agent
from decimal import Decimal
from finai.security.finai_evidence import EvidenceRegistry
from types import SimpleNamespace


class AdvisorPlanningTest(TestCase):
    def test_live_report_questions_use_one_authorized_read_and_one_generation(self):
        questions = (
            ("Tình hình tài chính hiện tại của tôi như thế nào?", "overview"),
            ("Thói quen chi tiêu của tôi có vấn đề gì không?", "habits"),
            ("Trong ba tháng gần đây, tôi đang cải thiện hay chi tiêu nhiều hơn?", "trend"),
            ("Tài chính của mình dạo này ổn không?", "overview"),
            ("Chi tiêu của tôi đang có xu hướng thế nào?", "trend"),
        )
        clock = test_action_agent.ActionAgentSchemaTests.temporal.model_dump()
        current = {"fromDate": "2026-11-01", "toDate": "2026-11-19"}
        history = [{"role": "user", "content": questions[0][0]}, {"role": "assistant", "content": "Hãy xem dòng tiền."}]

        from tests.test_finai_analysis_core import months_rows, payload as analysis_payload

        def read(name, args, deadline):
            self.assertEqual("get_financial_overview", name)
            if args["sections"] == ["analysis"]:
                # Phase 3: the trusted-code analysis READ (its rows never reach Gemini).
                self.assertEqual({"sections", "timezone"}, set(args))
                body = analysis_payload(months_rows([20e6] * 5, [10e6] * 5), today="2026-11-19")
                return {"tool": name, "status": "SUCCESS", "data": {"analysis": body}, "evidence": {
                    "version": "finai-evidence-v1", "sourceClosure": "finai-report-sources-v1",
                    "receipt": "fixture-analysis", "observedAt": "2026-11-19T00:00:00Z", "profiles": [
                        {"name": "analysis", "root": "analysis", "scope": "PRINCIPAL", "coverage": "AGGREGATE",
                         "currency": "VND", "filters": {}, "period": body["history"]}]}}
            self.assertIn("snapshot", args["sections"])
            period = {"fromDate": args["fromDate"], "toDate": args["toDate"]}
            totals = {"income": 2000, "expense": 500, "net": 1500, "incomeCount": 1, "expenseCount": 2}
            detail = {"summary": {"totalIncome": 2000, "totalExpense": 500},
                      "byCategory": [{"categoryName": "Ăn uống", "totalAmount": 500}]}
            data = {"snapshot": {"currency": "VND", "scope": "PERSONAL_RECOGNIZED", "cashflow": {
                "currentMonth": {"window": current, **totals}, "requested": {"window": period, **totals}}},
                "cashflow": detail}
            return {"tool": name, "status": "SUCCESS", "data": data, "evidence": {
                "version": "finai-evidence-v1", "sourceClosure": "finai-report-sources-v1",
                "receipt": "fixture-receipt", "observedAt": "2026-11-19T00:00:00Z", "profiles": [
                    {"name": key, "root": key, "scope": "PRINCIPAL", "coverage": "AGGREGATE",
                     "currency": "VND", "filters": {}, "period": period if key == "cashflow" else None}
                    for key in data
                ]}}

        for question, purpose in (*questions, ("Thế còn tháng trước?", "overview")):
            with (
                self.subTest(question=question),
                patch("finai.agent.action_agent.BackendToolClient") as backend,
                patch("finai.agent.action_agent._model", return_value=Mock()) as model,
                patch("finai.agent.action_agent._conversation_invoke") as invoke,
            ):
                backend.return_value.execute_read.side_effect = read

                from finai.advisor import finai_advice
                analysed = finai_advice.analysis_need(
                    question, history if question.startswith("Thế còn") else []) is not None

                def respond(model, messages, deadline, request_id, exchange):
                    self.assertEqual(conversation.ADVISOR_ANALYSIS_PROMPT if analysed else conversation.ADVISOR_PROMPT,
                                     messages[0].content)
                    self.assertNotIn("categoryMonths", messages[1].content)   # raw analysis rows never sent
                    packet = json.loads(messages[1].content)["preliminary"]
                    self.assertEqual(purpose, packet["advisorIntent"])
                    self.assertIn("Chi ghi nhận", json.dumps(packet["duLieuTuVan"], ensure_ascii=False))
                    self.assertNotIn("current.expense", messages[1].content)
                    return AIMessage(
                        content="  Bạn đã chi 500 đ.\n\nCó thể xem lại các khoản linh hoạt.\n",
                        tool_calls=([{"name": "create_transaction", "id": "injected", "args": {}}]
                                    if question == questions[-1][0] else []))

                invoke.side_effect = respond
                result, descriptor = observe_publication(run_action_chat, {
                    "message": question, "context_token": "ctx", "temporal_context": clock,
                    "history": history if question.startswith("Thế còn") else [],
                    "conversation_enabled": True,
                })
                # Phase 3 contract: a question that needs the core adds exactly one analysis READ.
                self.assertEqual(2 if analysed else 1, backend.return_value.execute_read.call_count)
                self.assertEqual(1, invoke.call_count, (result, descriptor))
                model.assert_called_once_with(())
                self.assertEqual("  Bạn đã chi 500 đ.\n\nCó thể xem lại các khoản linh hoạt.\n", result["message"])
                self.assertEqual([], result["proposals"])
                # the analysis READ's receipt also backs the published answer
                self.assertEqual([0, 1] if analysed else [0], json.loads(descriptor)["parts"][0]["proofs"])
                if question.startswith("Thế còn"):
                    args = backend.return_value.execute_read.call_args_list[0].args[1]   # the snapshot READ
                    self.assertEqual(("2026-10-01", "2026-10-31"), (args["fromDate"], args["toDate"]))

    def test_advisor_validates_without_returning_edited_text(self):
        metrics = {
            "current.expense": {"value": Decimal("1234567"), "unit": "VND"},
            "current.income": {"value": Decimal("2000000"), "unit": "VND"},
            "change.share": {"value": Decimal("12.456"), "unit": "%"},
        }
        candidate = "**Chi tiêu đang tăng.** Bạn đã chi khoảng 1,23 triệu đồng, tăng 12,46% so với cùng kỳ."
        self.assertEqual({}, conversation.advisor_reply_issues(candidate, metrics))
        for other, issue in (
            ("Tổng thu là 1.234.567 đồng tháng này.", "advisor_value_conflict"),
            ("Mã current.income phải hiện ra.", "unsafe_output"),
            ("Bạn có đủ tiền mua xe.", "unsupported_advisor_feasibility"),
            ("Bạn đã chi 9 triệu đồng.", "unverified_advisor_value"),
        ):
            with self.subTest(issue=issue):
                self.assertEqual({issue: 1}, conversation.advisor_reply_issues(candidate + " " + other, metrics))
        self.assertEqual({"invalid_output_shape": 1}, conversation.advisor_reply_issues('{"metrics":[]}', metrics))

    def test_savings_target_is_evaluated_as_a_conditional_reduction(self):
        snapshot = {"scope": "PERSONAL_RECOGNIZED", "cashflow": {"last3CompleteMonths": {
            "window": {"closed": True}, "expense": 9_000_000, "expenseCount": 30}}}
        possible = conversation.savings_scenario(snapshot, 2_000_000)
        self.assertEqual(1_000_000, possible["trialMonthlyExpenseVnd"])
        self.assertEqual(2_000_000, possible["projectedMonthlyReductionVnd"])
        self.assertTrue(possible["targetMetInScenario"])
        self.assertEqual("UNKNOWN", possible["feasibility"])
        impossible = conversation.savings_scenario(snapshot, 4_000_000)
        self.assertEqual(0, impossible["trialMonthlyExpenseVnd"])
        self.assertFalse(impossible["targetMetInScenario"])
        self.assertNotIn("targetMetInScenario", conversation.savings_scenario({}, 2_000_000))

    def test_planning_questions_route_to_advice(self):
        for text in (
            "Với tình hình tài chính hiện tại, mỗi ngày tôi nên tiêu bao nhiêu?",
            "Hãy phân bổ tiền chi tiêu theo từng danh mục cho phần còn lại của tháng.",
            "Nếu muốn tiết kiệm thêm 2 triệu mỗi tháng thì nên điều chỉnh khoản nào?",
            "So với tháng trước, tôi nên thay đổi thói quen chi tiêu như thế nào?",
            "Tôi nên chuẩn bị tài chính như thế nào để mua laptop?",
            "Nếu tháng này tôi giảm chi mua sắm 30% thì có thể tiết kiệm thêm bao nhiêu?",
            "Tôi muốn mua laptop giá 20 triệu trong 5 tháng tới, hãy giúp tôi lập kế hoạch.",
        ):
            with self.subTest(text=text):
                self.assertEqual("personal_advice", _route_tools(text).reason)

    def test_only_explicit_advisor_assumptions_and_recommendations_are_exempt(self):
        with patch.object(conversation, "numeric_evidence", return_value=({Decimal("250000")}, set(), set())):
            suggestion = "Mức đề xuất: dành 60.000 đồng/ngày cho ăn trưa."
            assumptions = "Giả định: mục tiêu để dành 2.000.000 đồng mỗi tháng."
            actual = "Hôm qua bạn đã chi 250.000 đồng."
            self.assertIsNone(conversation.numeric_text_error("\n".join((actual, suggestion, assumptions)), [], [], advisor=True))
            self.assertIsNone(conversation.numeric_text_error(
                "Bạn có thể thử giới hạn chi ở 60.000 đồng mỗi ngày. Theo phương án này, dự kiến để dành 120.000 đồng mỗi tuần.",
                [], [], advisor=True))
            self.assertIsNone(conversation.numeric_text_error(
                "Nếu chia đều khoản còn lại cho 14 ngày, bạn có thể thử chi 34.974 đồng/ngày. "
                "Nếu giữ mức thử cho ăn uống, dự kiến chi 32.453 đồng/ngày để bám sát hạn mức đã đề ra.",
                [], [], advisor=True))
            self.assertEqual("unsupported_financial_value", conversation.numeric_text_error(suggestion, [], []))
            for mixed in ("Mức đề xuất: bạn đã chi 60.000 đồng hôm qua.",
                          "Mức đề xuất: bạn chắc chắn đủ tiền chi 60.000 đồng.",
                          "Bạn có thể thử tiết kiệm vì bạn đã chi 60.000 đồng hôm qua.",
                          "Nếu chia đều, bạn có thể thử giảm vì đã tiết kiệm 60.000 đồng.",
                          "Hôm qua bạn đã chi 60.000 VNĐ.",
                          "Hôm qua bạn đã chi 60.000 đồng."):
                with self.subTest(mixed=mixed):
                    self.assertIn(conversation.numeric_text_error(mixed, [], [], advisor=True),
                                  {"unsupported_financial_value", "unverified_calculation"})

    def test_verified_average_and_remaining_budget_support_real_claims(self):
        envelope = {
            "data": {"cashflow": {"summary": {"averageDailyExpense": 422737.76}},
                     "advisorBudgets": {"budgets": [{"remaining": 489647,
                                                     "categoryLimits": [{"totalAmount": 122684, "spentAmount": 108570,
                                                                         "remaining": 14114}]}]}},
            "evidence": {"version": "finai-evidence-v1", "receipt": "test-receipt",
                         "sourceClosure": "finai-report-sources-v1", "observedAt": "2026-12-17T10:00:00Z",
                         "profiles": [{"name": name, "root": name, "scope": "PRINCIPAL", "coverage": "AGGREGATE",
                                       "currency": "VND", "filters": {}} for name in ("cashflow", "advisorBudgets")]},
        }
        tool = "get_financial_overview"
        facets = EvidenceRegistry().ingest(tool, envelope)
        entry = SimpleNamespace(tool=tool, facets=facets, data=envelope["data"])
        self.assertIsNone(conversation.financial_text_error(
            "Bình quân đã chi 422.737,76 VND/ngày và ngân sách còn 489.647 VNĐ. Mua sắm còn 14.114 VNĐ.",
            [entry], advisor=True))

    def test_user_savings_target_is_not_an_observed_amount(self):
        with patch.object(conversation, "numeric_evidence", return_value=(set(), set(), set())):
            self.assertIsNone(conversation.numeric_text_error("Để tiết kiệm thêm 2.000.000 đồng, cần xem xét mức chi.",
                              [], [], advisor=True, savings_target=2000000))
            self.assertEqual("unsupported_financial_value", conversation.numeric_text_error(
                "Mức mục tiêu tiết kiệm thêm là 2.000.000 đồng vì bạn đã chi 2.000.000 đồng.",
                [], [], advisor=True, savings_target=2000000))

    def test_advisor_budget_arithmetic_validates_receipt_and_plan_scope(self):
        period = {"fromDate": "2026-06-01", "toDate": "2026-06-20"}
        data = {"snapshot": {"cashflow": {"currentMonth": {
            "window": period, "expense": 32_000, "income": 40_000}}},
            "cashflow": {"summary": {"totalExpense": 32_000},
                         "byCategory": [{"categoryName": "Mua sắm", "totalAmount": 9000}]},
            "advisorBudgets": {"budgets": [{
                "name": "Sinh hoạt tháng 6", "startDate": "2026-06-01", "endDate": "2026-06-30",
                "totalAmount": 11_000, "spentAmount": 9001, "remaining": 1999,
                "categoryLimits": [{"categoryName": "Mua sắm", "totalAmount": 10_000,
                                    "spentAmount": 9000, "remaining": 1000}],
            }]}}
        tool = "get_financial_overview"
        envelope = {"data": data, "evidence": {
            "version": "finai-evidence-v1", "sourceClosure": "finai-report-sources-v1",
            "receipt": "fixture", "observedAt": "2026-06-20T01:00:00Z",
            "profiles": [{"name": name, "root": name, "period": period if name == "cashflow" else None,
                          "scope": "PRINCIPAL", "coverage": "AGGREGATE", "filters": {}, "currency": "VND"}
                         for name in data]}}
        facets = EvidenceRegistry().ingest(tool, envelope)
        entry = SimpleNamespace(tool=tool, facets=facets, data=data, arguments={})
        plan, = conversation.advisor_budget_arithmetic(data, facets)
        self.assertEqual(10, plan["daysRemaining"])
        self.assertEqual(199, plan["averageRemainingPerDayVnd"])
        self.assertEqual([], conversation.advisor_budget_arithmetic(data, ()))
        self.assertIsNone(conversation.financial_text_error(
            "Tổng chi toàn tháng là 32.000 đồng. Riêng Sinh hoạt tháng 6, đã chi 9.001 đồng "
            "và đã dùng 81,83%. Với khoản còn lại, mức chi bình quân khoảng 199 đồng mỗi ngày.",
            [entry], advisor=True))
        self.assertEqual("unsupported_budget_scope", conversation.financial_text_error(
            "Sinh hoạt tháng 6 có tổng chi tiêu là 32.000 đồng, hạn mức 11.000 đồng.",
            [entry], advisor=True))
        self.assertEqual("unverified_calculation", conversation.financial_text_error(
            "Sinh hoạt tháng 6 đã dùng 25%.", [entry], advisor=True))
        scenario = conversation.category_reduction_scenario("Nếu giảm Mua sắm 30% thì sao?", data, facets)
        self.assertEqual(2700, scenario["simulatedReductionVnd"])
        self.assertEqual(6300, scenario["simulatedExpenseVnd"])
        self.assertIsNone(conversation.category_reduction_scenario("Nếu giảm 30% thì sao?", data, facets))
        self.assertIsNone(conversation.category_reduction_scenario(
            "Nếu giảm Mua sắm 30% trong tháng trước thì sao?", data, facets))
        self.assertIsNone(conversation.financial_text_error(
            "Nếu giảm Mua sắm 30%, bạn có thể tiết kiệm thêm 2.700 đồng.",
            [entry], advisor=True, category_reduction=scenario))
        self.assertEqual("unverified_calculation", conversation.financial_text_error(
            "Nếu giảm Mua sắm 30%, bạn có thể tiết kiệm thêm 6.300 đồng.",
            [entry], advisor=True, category_reduction=scenario))

    def test_bound_savings_and_purchase_values_are_conditional(self):
        snapshot = {"scope": "PERSONAL_RECOGNIZED", "cashflow": {"last3CompleteMonths": {
            "window": {"closed": True}, "expense": 32_949_715, "expenseCount": 90}}}
        scenario = conversation.savings_scenario(snapshot, 2_000_000)
        text = ("Bình quân ba tháng đã kết thúc là 10.983.238 đồng, mức chi thử là 8.983.238 đồng "
                "và phần giảm dự kiến là 2.000.000 đồng.")
        self.assertIsNone(conversation.numeric_text_error(text, [], [], advisor=True, savings_scenario=scenario))
        self.assertEqual("unverified_calculation", conversation.numeric_text_error(
            text.replace("8.983.238", "2.000.000"), [], [], advisor=True, savings_scenario=scenario))
        purchase = conversation.purchase_savings_scenario("Lập kế hoạch mua laptop trong 5 tháng tới", 20_000_000)
        self.assertEqual(4_000_000, purchase["monthlySavingVnd"])
        self.assertIsNone(conversation.numeric_text_error(
            "Với giá 20 triệu đồng, nếu chưa có khoản dành riêng thì cần để dành 4 triệu đồng mỗi tháng.",
            [], [], advisor=True, purchase_savings=purchase))
        self.assertEqual("unsupported_advisor_feasibility", conversation.numeric_text_error(
            "Bạn chắc chắn sẽ đạt mục tiêu nếu để dành 4 triệu đồng mỗi tháng.",
            [], [], advisor=True, purchase_savings=purchase))
