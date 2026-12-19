"""Round 5 (26 tools): plan totals in the budget packet, the monthly-name disclosure,
the budget name kept apart from the category name, and no unrequested goal wallet link."""
import re
import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage

from finai.agent import action_agent
from tests import test_action_agent

from finai.agent.action_agent import _budget_category_texts, _monthly_budget_name_dropped
from finai.agent.action_dialog import choose
from finai.conversation.finai_conversation import _budget_allocation_projection


def _projection():
    plan_month = {"name": "Sinh hoạt tháng 12/2026", "status": "ON_TRACK", "alertLevel": "OK",
                  "totalAmount": 7738443, "spentAmount": 4992544, "remaining": 2745899, "currencyCode": "VND",
                  "categoryLimits": [{"id": "m1"}, {"id": "m2"}]}
    plan_quarter = {"name": "Sinh hoạt quý 4/2026", "status": "ON_TRACK", "totalAmount": 29650508,
                    "spentAmount": 19129360, "remaining": 10521148, "currencyCode": "VND",
                    "categoryLimits": [{"id": "q1"}]}
    month = {"periodType": "MONTHLY", "startDate": "2026-12-01", "endDate": "2026-12-31"}
    quarter = {"periodType": "QUARTERLY", "startDate": "2026-10-01", "endDate": "2026-12-31"}
    return {"budgets": [plan_month, plan_quarter], "budgetItems": {"items": [
        {"id": "m1", "name": "Ăn uống", "totalAmount": 6606100, "spentAmount": 4262000, "remaining": 2344100,
         "status": "OK", **month},
        {"id": "m2", "name": "Mua sắm", "totalAmount": 1132343, "spentAmount": 730544, "remaining": 401799,
         "status": "CRITICAL", **month},
        {"id": "q1", "name": "Ăn uống", "totalAmount": 23153900, "spentAmount": 14938000, "remaining": 8215900,
         "status": "OK", **quarter},
    ]}}


class BudgetPlanTotalsTests(unittest.TestCase):
    def test_each_period_carries_its_plan_totals_once(self):
        packet = _budget_allocation_projection(_projection(), exceeded_only=False)
        month, quarter = packet["periods"]
        self.assertEqual([{"name": "Sinh hoạt tháng 12/2026", "status": "ON_TRACK", "alertLevel": "OK",
                           "totalAmount": 7738443, "spentAmount": 4992544, "remaining": 2745899,
                           "currencyCode": "VND"}], month["plans"])
        self.assertEqual(["Sinh hoạt quý 4/2026"], [plan["name"] for plan in quarter["plans"]])
        self.assertEqual(2, month["rowCount"])
        self.assertEqual(3, packet["rowCount"])

    def test_exceeded_view_keeps_only_plans_of_exceeded_rows(self):
        packet = _budget_allocation_projection(_projection(), exceeded_only=True)
        self.assertEqual(1, len(packet["periods"]))
        self.assertEqual(["Mua sắm"], [item["name"] for item in packet["periods"][0]["items"]])
        self.assertEqual(["Sinh hoạt tháng 12/2026"], [plan["name"] for plan in packet["periods"][0]["plans"]])


class MonthlyBudgetNameTests(unittest.TestCase):
    monthly = [{"toolName": "create_budget", "arguments": {"periodType": "MONTHLY", "startDate": "2027-03-01"}}]

    def test_a_given_name_for_a_monthly_budget_is_disclosed(self):
        self.assertTrue(_monthly_budget_name_dropped(self.monthly, "Tạo ngân sách tháng 3/2027 tên Ngân sách demo, 1 triệu ăn uống"))
        self.assertTrue(_monthly_budget_name_dropped(self.monthly, "Tạo ngân sách tháng 3 đặt tên là “Chi tiêu nhà”"))

    def test_no_name_or_no_monthly_budget_needs_no_note(self):
        self.assertFalse(_monthly_budget_name_dropped(self.monthly, "Tạo ngân sách tháng 3/2027 ăn uống 1 triệu"))
        custom = [{"toolName": "create_budget", "arguments": {"periodType": "CUSTOM", "name": "Du lịch hè"}}]
        self.assertFalse(_monthly_budget_name_dropped(custom, "Tạo ngân sách tên Du lịch hè từ 01/06 đến 31/08"))
        self.assertFalse(_monthly_budget_name_dropped([], "tên Ngân sách demo"))


class BudgetNameIsNotCategoryTests(unittest.TestCase):
    categories = [{"id": "food", "label": "Ăn uống"}, {"id": "travel", "label": "Du lịch"}]

    def pick(self, message):
        return next(filter(None, (choose(text, self.categories)
                                  for text in _budget_category_texts(message, message))), None)

    def test_category_cue_wins_over_a_budget_name_naming_another_category(self):
        self.assertEqual("food", self.pick(
            "Tạo ngân sách tên Du lịch hè từ 01/03/2027 đến 15/05/2027, một triệu đồng cho danh mục Ăn uống."))
        self.assertEqual("food", self.pick("Tạo ngân sách tháng 3/2027 tên Du lịch hè, một triệu đồng cho Ăn uống"))

    def test_plain_category_mention_still_resolves(self):
        self.assertEqual("travel", self.pick("Tạo ngân sách du lịch tháng 6 năm triệu"))
        self.assertEqual("food", self.pick("Tạo ngân sách ăn uống tháng 3, 2 triệu"))

    def test_a_name_that_is_only_a_category_word_is_not_a_category_choice(self):
        # "tên Du lịch" names the budget; with no other category mention the dialog asks.
        self.assertIsNone(self.pick("Tạo ngân sách tháng 3 tên Du lịch, 2 triệu"))


class GoalWalletLinkTests(unittest.TestCase):
    account = "c730da22-68e3-5bcb-aae2-fcd4b834f998"

    def propose(self, text):
        rounds = {"n": 0}

        def model_turn(messages, *args, **kwargs):
            rounds["n"] += 1
            if rounds["n"] == 1:
                return AIMessage(content="", tool_calls=[{"name": "get_accounts", "id": "read", "args": {}}])
            # The model links the only wallet it was shown, by its alias.
            refs = [ref for message in messages for ref in re.findall(r"ref_[0-9a-f]+", str(message.content))]
            return AIMessage(content="", tool_calls=[{"name": "create_goal", "id": "goal", "args": {
                "name": "mua xe", "goalType": "PURCHASE", "targetAmount": 50000000,
                "targetDate": "2028-12-31", "accountId": refs[0]}}])

        with patch("finai.agent.action_agent._model") as model, patch("finai.agent.action_agent.BackendToolClient") as backend:
            model.return_value.invoke.side_effect = model_turn
            backend.return_value.execute_read.side_effect = lambda tool, args, deadline: {
                "status": "SUCCESS", "tool": tool,
                "data": {"accounts": [{"id": self.account, "name": "Ví tiền mặt", "balance": 1000}]}}
            result = action_agent.run_action_chat(text, "context", test_action_agent.ActionAgentSchemaTests.temporal.model_dump(),
                                                  conversation_enabled=True)
        self.assertEqual(1, len(result["proposals"]))
        return result["proposals"][0]["arguments"]

    def test_the_only_wallet_is_not_linked_unless_asked(self):
        arguments = self.propose("tạo mục tiêu tiết kiệm tên mua xe 50000000 đồng hạn chót 31/12/2028")
        self.assertNotIn("accountId", arguments)

    def test_an_asked_wallet_is_linked(self):
        arguments = self.propose("tạo mục tiêu tiết kiệm tên mua xe 50000000 đồng hạn chót 31/12/2028, liên kết ví tiền mặt")
        self.assertEqual(self.account, arguments["accountId"])


if __name__ == "__main__":
    unittest.main()
