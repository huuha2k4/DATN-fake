"""Answer quality: Vietnamese labels instead of enums, budget alerts with evidence, answer-style hints."""
from datetime import date
from decimal import Decimal
import json
from types import SimpleNamespace
import unittest

from finai.agent import action_agent as agent
from finai.advisor import finai_advisor as advisor
from finai.conversation import finai_conversation as conversation


class EnumLabelTest(unittest.TestCase):
    def test_read_view_uses_vietnamese_labels(self):
        rows = {"budgets": [{"name": "Sinh hoạt", "status": "ON_TRACK", "alertLevel": "WARNING", "spentAmount": 8,
                             "totalAmount": 10, "categoryLimits": [{"name": "Ăn uống", "alertLevel": "CRITICAL",
                                                                    "spentAmount": 12, "totalAmount": 10}]}],
                "debts": [{"debtType": "BORROWING", "status": "PAID_OFF", "principalAmount": 5}],
                "goals": [{"goalType": "EMERGENCY_FUND", "status": "IN_PROGRESS", "targetAmount": 9}],
                "filters": {"status": "ACTIVE"}}
        view = json.dumps(conversation.localize_enums(rows), ensure_ascii=False)
        for code in ("ON_TRACK", "WARNING", "CRITICAL", "BORROWING", "PAID_OFF", "EMERGENCY_FUND", "IN_PROGRESS"):
            self.assertNotIn(f'"{code}"', view)
        for label in ("trong kế hoạch", "sắp hết hạn mức", "đã vượt hạn mức", "đã trả hết", "quỹ khẩn cấp"):
            self.assertIn(label, view)
        self.assertIn('"filters": {"status": "ACTIVE"}', view)  # tool arguments keep their enum

    def test_used_up_limit_is_not_called_almost_used(self):
        view = conversation.localize_enums({"name": "Đi lại", "status": "WARNING", "spentAmount": 10, "totalAmount": 10})
        self.assertEqual(view["status"], "đã dùng hết hạn mức")

    def test_written_enum_becomes_label(self):
        text = conversation.humanize_enums("Kế hoạch ở trạng thái ON_TRACK, khoản Ăn uống (OK), nợ PAID_OFF.")
        self.assertNotRegex(text, r"\b(?:ON_TRACK|OK|PAID_OFF)\b")
        self.assertIn("trong kế hoạch", text)

    def test_ordinary_text_is_untouched(self):
        text = "Bạn đã chi 1.250.000 đ cho Ăn uống, OK nhé."
        self.assertEqual(conversation.humanize_enums(text), text)


class BudgetAlertMetricTest(unittest.TestCase):
    PLAN = {"name": "Sinh hoạt tháng 12/2026", "startDate": "2026-12-01", "endDate": "2026-12-31",
            "limitVnd": Decimal(10_000_000), "spentVnd": Decimal(6_000_000), "remainingVnd": Decimal(4_000_000),
            "averageRemainingPerDayVnd": 300000, "usedPercent": Decimal("60.00"), "daysRemaining": 13,
            "categories": [
                {"name": "Đi lại", "alertLevel": "WARNING", "limitVnd": Decimal(1_000_000), "spentVnd": Decimal(850_000),
                 "remainingVnd": Decimal(150_000), "usedPercent": Decimal("85.00"), "averageRemainingPerDayVnd": 1},
                {"name": "Ăn uống", "alertLevel": "OK", "limitVnd": Decimal(4_000_000), "spentVnd": Decimal(1_000_000),
                 "remainingVnd": Decimal(3_000_000), "usedPercent": Decimal("25.00"), "averageRemainingPerDayVnd": 1}]}

    def metrics(self, intent, monkey):
        original = advisor._authorized
        advisor._authorized = lambda facets, profile: SimpleNamespace(period=None)
        try:
            data = {"snapshot": {"currency": "VND", "scope": "PERSONAL_RECOGNIZED", "cashflow": {
                "currentMonth": {"window": {"fromDate": "2026-12-01", "toDate": "2026-12-18"}}}}}
            return advisor.build_metrics(data, (), intent, [monkey], {})
        finally:
            advisor._authorized = original

    def test_overview_carries_only_the_alerted_category_with_its_percent(self):
        metrics = self.metrics("overview", self.PLAN)
        labels = [item["label"] for item in metrics.values()]
        self.assertTrue(any("Đi lại (sắp hết hạn mức)" in label for label in labels))
        self.assertFalse(any("Ăn uống" in label for label in labels))
        self.assertEqual(metrics["budget.1.category.1.usedPercent"]["value"], Decimal("85.00"))
        self.assertEqual(metrics["budget.1.usedPercent"]["unit"], "%")

    def test_budget_intent_carries_every_category(self):
        metrics = self.metrics("budget", self.PLAN)
        self.assertIn("budget.1.category.2.spentVnd", metrics)
        self.assertNotIn("sắp hết", metrics["budget.1.category.2.spentVnd"]["label"])

    def test_alert_percent_is_verified_evidence(self):
        metrics = self.metrics("overview", self.PLAN)
        ok = "Danh mục Đi lại sắp hết hạn mức: đã chi 850.000 đ trên 1.000.000 đ, đã dùng 85% hạn mức."
        self.assertNotIn("unverified_calculation", conversation.advisor_reply_issues(ok, metrics))

    def test_backend_alert_level_reaches_the_plan_category(self):
        data = {"snapshot": {"cashflow": {"currentMonth": {"window": {"toDate": "2026-12-18"}}}},
                "advisorBudgets": {"budgets": [{"name": "Sinh hoạt", "startDate": "2026-12-01", "endDate": "2026-12-31",
                                                "totalAmount": 10, "spentAmount": 9, "remaining": 1, "categoryLimits": [
                                                    {"categoryName": "Đi lại", "totalAmount": 4, "spentAmount": 5,
                                                     "remaining": -1, "alertLevel": "CRITICAL"}]}]}}
        original = conversation._principal_profile
        conversation._principal_profile = lambda facets, profile: True
        try:
            plans = conversation.advisor_budget_arithmetic(data, ())
        finally:
            conversation._principal_profile = original
        self.assertEqual(plans[0]["categories"][0]["alertLevel"], "CRITICAL")


class AnswerStyleTest(unittest.TestCase):
    def test_styles(self):
        self.assertEqual(agent.answer_style({}), {"kieuTraLoi": "ngắn gọn"})
        self.assertEqual(agent.answer_style({"requested_parts": [1, 2]})["kieuTraLoi"], "từng phần")
        self.assertEqual(agent.answer_style({"advisor": True, "requested_parts": [1, 2]})["kieuTraLoi"], "phân tích")
        self.assertEqual(agent.answer_style({"knowledge": True})["kieuTraLoi"], "giải thích")
        self.assertEqual(agent.answer_style({"voice": True})["kenh"], "giọng nói")
        self.assertNotIn("kenh", agent.answer_style({"voice": False}))

    def test_knowledge_payload_carries_the_voice_hint(self):
        messages = conversation.knowledge_messages("Quỹ khẩn cấp là gì?", [], style={"kenh": "giọng nói"})
        self.assertEqual(json.loads(messages[1].content)["context"]["kenh"], "giọng nói")
        self.assertNotIn("context", json.loads(conversation.knowledge_messages("Quỹ khẩn cấp là gì?", [])[1].content))

    def test_prompts_carry_the_answer_rules(self):
        for prompt in (conversation.PROMPT, conversation.ADVISOR_PROMPT, conversation.KNOWLEDGE_PROMPT):
            self.assertIn("giọng nói", prompt)
        self.assertIn("ON_TRACK", conversation.PROMPT)
        self.assertIn("sắp hết hạn mức", conversation.ADVISOR_PROMPT)


if __name__ == "__main__":
    unittest.main()
