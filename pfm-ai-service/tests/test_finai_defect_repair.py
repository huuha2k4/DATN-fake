"""Manual acceptance defect repair: Advisor proposals, group counts, multi-part completeness."""
from decimal import Decimal
from types import SimpleNamespace
import unittest

from finai.agent import action_agent as agent
from finai.conversation import finai_conversation as conversation


METRICS = {"category.1.expense": {"label": "Chi Ăn uống", "value": Decimal("4562000"), "unit": "VND"},
           "current.expense": {"label": "Chi", "value": Decimal("14136904"), "unit": "VND"}}


class AdvisorProposalTest(unittest.TestCase):
    def test_valid_derived_proposal_is_not_blocked(self):
        text = ("Đề xuất: bạn có thể thử giảm 10% chi Ăn uống, tương đương khoảng 456.200 VND mỗi tháng, "
                "và chuyển phần này vào mục tiêu đang thực hiện.")
        self.assertEqual(conversation.advisor_reply_issues(text, METRICS), {})

    def test_wrong_derived_amount_is_still_verified(self):
        text = "Đề xuất: bạn có thể thử giảm 10% chi Ăn uống, tương đương khoảng 900.000 VND mỗi tháng."
        self.assertIn("unverified_calculation", conversation.advisor_reply_issues(text, METRICS))

    def test_recommended_limit_stays_a_free_proposal(self):
        self.assertEqual(conversation.advisor_reply_issues("Gợi ý: đặt hạn mức Ăn uống 4 triệu đồng cho tháng tới.", METRICS), {})


class AdvisorLiveFindingsTest(unittest.TestCase):
    PLAN = {"budget.1.spentVnd": {"label": "Đã chi toàn kế hoạch · Sinh hoạt tháng 12/2026", "value": Decimal("5292544"), "unit": "VND"},
            "budget.1.limitVnd": {"label": "Hạn mức toàn kế hoạch · Sinh hoạt tháng 12/2026", "value": Decimal("7738443"), "unit": "VND"},
            **METRICS}

    def test_plan_spending_is_the_plan_metric(self):
        text = "Trong kế hoạch Sinh hoạt tháng 12/2026, bạn đã chi 5.292.544 VND trên tổng hạn mức 7.738.443 VND."
        self.assertEqual(conversation.advisor_reply_issues(text, self.PLAN), {})

    def test_month_spending_still_needs_the_month_total(self):
        self.assertIn("advisor_value_conflict",
                      conversation.advisor_reply_issues("Tháng này bạn đã chi 5.292.544 VND.", self.PLAN))

    def test_internal_scope_codes_are_never_published(self):
        text = "Dữ liệu phạm vi `PERSONAL_RECOGNIZED` cho thấy bạn đã chi 14.136.904 VND."
        self.assertIn("unsafe_output", conversation.advisor_reply_issues(text, self.PLAN))


class KnowledgeWithDataTest(unittest.TestCase):
    def test_gemini_sees_only_the_general_clause(self):
        for question, expected in (("Lãi kép là gì và tôi đang tiết kiệm được bao nhiêu?", "Lãi kép là gì?"),
                                   ("Nợ xấu là gì? Tôi còn nợ bao nhiêu?", "Nợ xấu là gì?"),
                                   ("Lãi đơn và lãi kép khác nhau thế nào và tôi đang có bao nhiêu tiền trong ví?",
                                    "Lãi đơn và lãi kép khác nhau thế nào?")):
            parts = agent._requested_parts(question, knowledge=True)
            self.assertEqual(agent._knowledge_clauses(question, parts), expected)


class CompletenessTest(unittest.TestCase):
    QUESTION = "Quỹ gia đình còn bao nhiêu và tháng này tôi chi bao nhiêu?"
    ENTRIES = [SimpleNamespace(tool="get_group_finances", data={"monthlyStatistics": {"totalExpense": 780000.0}}),
               SimpleNamespace(tool="get_financial_overview", data={"cashflow": {"summary": {"totalExpense": 14136904.0}}})]
    GROUP = "Tháng 12/2026, nhóm chi 780.000 VND, quỹ nhóm còn 1.800.000 VND. Chi theo danh mục: Ăn uống 780.000 VND."

    def test_group_figures_never_answer_the_personal_part(self):
        parts = agent._requested_parts(self.QUESTION)
        self.assertEqual(agent._missing_parts(self.GROUP, parts, self.ENTRIES), ["thu chi"])

    def test_exact_or_rounded_source_figure_answers_the_part(self):
        parts = agent._requested_parts(self.QUESTION)
        for extra in (" Tháng này bạn chi 14.136.904 VND.", " Tháng này bạn chi khoảng 14,1 triệu đồng."):
            self.assertEqual(agent._missing_parts(self.GROUP + extra, parts, self.ENTRIES), [])

    def test_child_wallet_and_fund_read_both_sections(self):
        self.assertEqual(agent._group_overview_section("Số dư ví của bé Bin bao nhiêu và quỹ gia đình còn bao nhiêu?"),
                         "child_wallets+overview")
        self.assertEqual(agent._group_overview_section("Ví của bé Bin còn bao nhiêu?"), "child_wallets")


if __name__ == "__main__":
    unittest.main()
