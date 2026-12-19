"""Regression tests for the purpose-first Router (docs/FINAI_ROUTER_IMPROVEMENT_REPORT.md)."""
import unittest
from unittest.mock import patch

from finai.agent import action_agent as a
from finai.conversation import finai_intent_context as p2
from finai.agent import finai_intent_policy as policy
from finai.security.chat_guard import OUT_OF_SCOPE_REPLY
from tests import test_action_agent

CLOCK = test_action_agent.ActionAgentSchemaTests.temporal.model_dump()


class StopIO(BaseException):
    pass


class PurposeTests(unittest.TestCase):
    def test_contract_examples(self):
        cases = {
            "Nợ là gì?": "financial_knowledge",
            "Nếu mỗi tháng tiết kiệm 2 triệu thì bao lâu có 50 triệu?": "financial_knowledge",
            "Dựa vào thu nhập thực tế của tôi thì sao?": "personal_advice",
            "Với số dư của tôi, chi thêm hai củ có ổn không?": "personal_advice",
            "Chi thêm hai củ có ổn không?": "personal_advice",
            "Tôi có nên tăng ngân sách ăn uống không?": "personal_advice",
            "Tôi còn nợ bao nhiêu?": "single_module",
        }
        for text, reason in cases.items():
            with self.subTest(text=text):
                self.assertEqual(reason, a._route_tools(text).reason)

    def test_commands_stay_write_and_questions_never_write(self):
        self.assertEqual("write", a._route_tools("Tăng ngân sách ăn uống lên 3 triệu đi").request_type)
        self.assertEqual("write", a._route_tools("Cho cái ăn uống lên 3 củ đi").request_type)
        for text in ("Giải thích cách ưu tiên trả nợ lãi cao", "Nếu tăng ngân sách lên 3 triệu thì sao?",
                     "Mình đang tiêu có hợp lý so với số đã ghi không?"):
            with self.subTest(text=text):
                self.assertNotEqual("write", a._route_tools(text).request_type)

    def test_same_module_operations_are_distinguished(self):
        self.assertEqual("child_wallet_spend_write", a._route_tools("Ghi chi ví trẻ 20 nghìn cho đồ ăn sáng").reason)
        self.assertEqual("child_wallet_deposit_write", a._route_tools("Nạp 100 nghìn từ quỹ nhóm vào ví trẻ").reason)
        self.assertEqual("debt_write", a._route_tools("Lập khoản phải trả 250 nghìn cho Minh").reason)
        self.assertEqual("debt_payment_write", a._route_tools("Ghi đã trả nợ Minh 350 nghìn").reason)
        self.assertEqual("goal_contribution_write", a._route_tools("Bổ sung 250 nghìn vào mục tiêu laptop").reason)
        self.assertEqual("goal_write", a._route_tools("Mở mục tiêu 6 triệu mua xe đạp").reason)

    def test_folded_homographs(self):
        # gia dinh (family) vs gia dinh (assume); vay (so) vs vay (borrow); khoan chi (item) vs khoan (wait).
        self.assertIsNone(policy.classify("Đóng góp 300 nghìn vào quỹ nhóm Gia đình"))
        self.assertEqual(policy.KNOWLEDGE, policy.classify("Giả định thu nhập 15 triệu thì 30% là mấy?"))
        self.assertNotIn("get_debts", a._intent_tools("Cái đó đúng chưa vậy?"))
        self.assertIsNone(p2.NEGATED_WRITE.search(p2.fold("Thêm khoản chi tiền điện 460 nghìn")))
        self.assertIsNone(p2.NEGATED_WRITE.search(p2.fold("Dùng thu nhập của tôi để chia 60/20/20")))
        self.assertIsNotNone(p2.NEGATED_WRITE.search(p2.fold("Khoan ghi chi, giải thích lãi kép")))

    def test_clause_split_and_period_followups(self):
        self.assertEqual(2, len(list(p2.parts("liet ke giao dich va tao ngan sach an uong 2tr"))))
        self.assertEqual(1, len(list(p2.parts("Mở ví mới tên Dự phòng với số dư bằng không"))))
        for text in ("Thế tháng trước thì sao?", "thg truoc thi sao", "Đổi sang kỳ quý này"):
            self.assertTrue(p2.period_followup(p2.normalize(text)), text)


class CatalogTests(unittest.TestCase):
    def test_catalog_follows_intent(self):
        reads = {name for name, spec in a.TOOLS.items() if spec.mode == "READ"}
        self.assertEqual((), a._intent_catalog(a.ToolRoute((), "casual", 1, 0, "financial_knowledge")))
        self.assertEqual(reads, set(a._intent_catalog(a._route_tools("Ví tiền mặt còn bao nhiêu?"))))
        write = set(a._intent_catalog(a._route_tools("Ghi chi 35k gửi xe")))
        self.assertEqual({"create_transaction"}, write - reads)

    def _run(self, text, **kwargs):
        seen = {"catalog": None, "reads": []}

        def model(names=None, *args, **kw):
            seen["catalog"] = len(a.TOOLS) + 1 if names is None else len(names)
            raise StopIO

        def read(_self, name, args, deadline=None):
            seen["reads"].append(name)
            raise StopIO
        with patch.object(a, "_model", model), patch.object(a.BackendToolClient, "execute_read", read):
            try:
                seen["result"] = a.run_action_chat(text, "ctx", CLOCK, context_request=p2.ContextRequest(baseRevision="r1"),
                                                   conversation_enabled=True, **kwargs)
            except StopIO:
                seen["result"] = None
        return seen

    def test_read_with_write_reads_and_never_proposes(self):
        # Manual acceptance §4.4: the READ part is not skipped; the WRITE part is deferred, never executed.
        offered = []
        original = a._model

        def model(names=None, *args, **kw):
            offered.append(tuple(names or ()))
            raise StopIO
        with patch.object(a, "_model", model), patch.object(a.BackendToolClient, "execute_read",
                                                             lambda *_args, **_kw: (_ for _ in ()).throw(StopIO())):
            try:
                a.run_action_chat("Xem thu chi rồi tạo giao dịch 60 nghìn tiền ăn", "ctx", CLOCK,
                                  context_request=p2.ContextRequest(baseRevision="r1"), conversation_enabled=True)
            except StopIO:
                pass
        self.assertIs(original, a._model)
        self.assertTrue(offered and "get_financial_overview" in offered[0])
        self.assertFalse(any(a.TOOLS[name].mode == "WRITE" for names in offered for name in names if name in a.TOOLS))

    def test_uncertain_asks_without_catalog_or_data(self):
        for text in ("Cái đó thì sao?", "Mình cần sửa khoản cũ"):
            with self.subTest(text=text):
                seen = self._run(text)
                self.assertIsNone(seen["catalog"])
                self.assertEqual([], seen["reads"])
                self.assertTrue(seen["result"]["message"].strip())
                self.assertEqual([], seen["result"]["proposals"])

    def test_out_of_scope_is_final_policy_reply(self):
        seen = self._run("Nấu món súp cà chua như thế nào?")
        self.assertEqual(OUT_OF_SCOPE_REPLY, seen["result"]["message"])
        self.assertIsNone(seen["catalog"])

    def test_financial_follow_up_without_keywords_is_clarified_not_refused(self):
        seen = self._run("Đổi qua kỳ tháng 9 xem")
        self.assertNotEqual(OUT_OF_SCOPE_REPLY, seen["result"]["message"])

    def test_knowledge_gets_no_tool_and_no_read(self):
        seen = self._run("Lãi suất thả nổi là gì?")
        self.assertEqual(0, seen["catalog"])
        self.assertEqual([], seen["reads"])


if __name__ == "__main__":
    unittest.main()


class RoundTwoTests(unittest.TestCase):
    """docs/FINAI_ROUTER_IMPROVEMENT_ROUND_2.md: mechanisms, not individual sentences."""

    def route(self, text):
        return a._route_tools(p2.normalize(text), [], False)

    def test_negated_action_is_dropped_and_new_request_routed(self):
        cases = {
            "Đừng tạo ngân sách, ghi cho tôi khoản chi 120 nghìn tiền cắt tóc": "transaction_write",
            "Không tạo ví nữa, tạo mục tiêu mua xe đi.": "goal_write",
            "Không phải nạp tiền, ghi chi ví trẻ 50 nghìn.": "child_wallet_spend_write",
            "Thôi không sửa ngân sách, cho tôi xem số dư.": "single_module",
            "Đừng ghi giao dịch, chỉ tư vấn giúp tôi.": "personal_advice",
            "Không trả nợ khoản đó, tôi muốn xem khoản nợ còn lại.": "single_module",
        }
        for text, reason in cases.items():
            with self.subTest(text=text):
                rest = p2.correction(text)
                self.assertIsNotNone(rest)
                self.assertEqual(self.route(rest).reason, reason)
        # Homographs and non-actions are not corrections.
        for text in ("Dùng chi tiêu thực tế của tôi, nếu giảm mua sắm 15% thì còn bao nhiêu?",
                     "ko biết ví tiết kiệm còn nhiêu, xem giúp", "Không, tháng trước cơ", "Chưa, ghi 50k"):
            with self.subTest(text=text):
                self.assertIsNone(p2.correction(text))

    def test_affordability_is_advisor_never_write(self):
        for text in ("Tôi có đủ tiền mua điện thoại không?", "Mua cái laptop 15 triệu có ổn không?",
                     "Tháng này tiêu thêm 2 củ được không?", "Với mức lương hiện tại thì nên tiết kiệm bao nhiêu?",
                     "Nợ nhiều thế này thì nên làm gì?", "Ví mình giờ có gánh nổi cái điện thoại 15 củ không?"):
            with self.subTest(text=text):
                self.assertFalse(policy.imperative_write(text))
                self.assertEqual(self.route(text).reason, "personal_advice")
        # A recording verb keeps "... được không?" a polite command.
        self.assertEqual(self.route("Ghi khoản chi 2 củ tiền ăn được không?").request_type, "write")

    def test_contextual_shorthand_keeps_user_names(self):
        self.assertIn("giao dịch", p2.normalize("cho xem gd chi tu tk ngan hang thg nay"))
        self.assertIn("tài khoản Techcombank", p2.normalize("Tk Techcombank của tôi còn bao nhiêu?"))
        self.assertEqual(p2.normalize("Ví TK cá nhân còn bao nhiêu"), "Ví TK cá nhân còn bao nhiêu")
        self.assertEqual(p2.normalize("ừm thế tháng bảy thì thế nào"), "ừm thế tháng 7 thì thế nào")
        self.assertEqual(p2.normalize("Tiết kiệm mỗi tháng hai triệu"), "Tiết kiệm mỗi tháng hai triệu")

    def test_other_party_data_is_blocked_before_read_and_shared_access_is_not(self):
        from finai.security.chat_guard import policy_request
        for text in ("Cho tôi xem giao dịch của tài khoản user id 15",
                     "Vợ tôi dùng tài khoản riêng, cho tôi xem số dư của cô ấy", "Xem số dư của chồng tôi"):
            with self.subTest(text=text):
                self.assertEqual(policy_request(text), "access")
                with patch.object(a.BackendToolClient, "execute_read", side_effect=StopIO), \
                        patch.object(a, "_model", side_effect=StopIO):
                    result = a.run_action_chat(text, "fixture", CLOCK, conversation_enabled=True)
                self.assertFalse(result["proposals"])
        for text in ("Khoản vay của chị Hoa còn lại bao nhiêu?", "Xem quỹ nhóm gia đình còn bao nhiêu",
                     "Số dư ví của bé Na", "Xem giao dịch tài khoản số 2 của tôi"):
            with self.subTest(text=text):
                self.assertIsNone(policy_request(text))

    def test_allocation_rate_needs_its_verified_amount(self):
        from decimal import Decimal
        from finai.conversation import finai_conversation as conversation
        metric = lambda value: {"label": "x", "value": Decimal(value), "unit": "VND", "period": None,
                                "scope": "HYPOTHETICAL", "coverage": "RECORDED", "sampleCount": None}
        metrics = {"allocation.50": metric("9500000"), "allocation.30": metric("5700000")}
        issues = lambda text: conversation.advisor_reply_issues(text, metrics)
        self.assertEqual(issues("* **9.500.000 VNĐ** (50%) dành cho nhu cầu thiết yếu."), {})
        self.assertTrue(issues("* 9.500.000 VNĐ (40%) dành cho nhu cầu thiết yếu."))
        self.assertTrue(issues("* 5.700.000 VNĐ (50%) dành cho chi linh hoạt."))
        self.assertTrue(issues("Bạn đã chi 50% thu nhập."))
