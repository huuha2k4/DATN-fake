import json
import time
from datetime import date, timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from finai.advisor.daily_briefing import BriefingSnapshot, analyze
from gateway.ai_gateway import GatewayError
from gateway.gemini_models import model_admission, model_attempts


TODAY = "2026-12-18"


def snapshot(*, empty=False, balance=5000000, spent=None, goals=None, obligations=None):
    def period(start, end, closed, income=0, expense=0, income_count=0, expense_count=0):
        return {"window": {"fromDate": start, "toDate": end, "closed": closed}, "income": income,
                "expense": expense, "net": income - expense, "incomeCount": income_count, "expenseCount": expense_count}

    cashflow = {
        "yesterday": period("2026-12-17", "2026-12-17", True),
        "last7Days": period("2026-12-11", "2026-12-17", True, *(() if empty else (2500000, 120000, 1, 2))),
        "currentMonth": period("2026-12-01", TODAY, False, *(() if empty else (9000000, 3000000, 2, 10))),
        "last3CompleteMonths": period("2026-09-01", "2026-11-30", True),
    }
    return BriefingSnapshot.model_validate({
        "snapshot": {"version": 1, "asOf": f"{TODAY}T07:00:00+07:00", "timezone": "Asia/Ho_Chi_Minh",
                     "currency": "VND", "scope": "PERSONAL_DIRECT", "cashflow": cashflow,
                     "liquidityStatus": "UNKNOWN_RESERVATIONS_NOT_RECONCILED"},
        "recordedLiquidBalanceVnd": balance, "recordedLiquidWalletCount": 1,
        "activeBudgetPlans": [] if spent is None else [{
            "start_date": "2026-12-01", "end_date": "2026-12-31", "plan_limit_vnd": 1000000,
            "covered_categories_spent_vnd": spent, "covered_categories_over_plan_limit": spent > 1000000,
        }], "activeGoals": goals or {}, "obligations": obligations or {},
        "topDirectExpenseCategoriesThisMonth": [],
    })


def facts(*, rows=(), recent=(), accounts=(), debts=(), goals=(), schedules=(), contrib=(), first="2026-07-01"):
    return {"version": 1, "currency": "VND", "today": TODAY, "history": {"fromDate": "2026-06-01", "toDate": TODAY},
            "recentWindow": {"fromDate": "2026-08-21", "toDate": TODAY},
            "categoryMonths": list(rows), "recentRows": {
                "columns": ["date", "type", "categoryId", "amount", "groupShare", "kind"],
                "rows": list(recent), "truncated": False},
            "coverage": {"firstEverDate": first, "firstDate": first}, "accounts": list(accounts),
            "goals": list(goals), "debts": list(debts), "scheduleOccurrences": list(schedules),
            "goalContributions": list(contrib)}


SCHEDULE = {"scheduleId": "private-schedule-id", "scheduleType": "TRANSACTION", "transactionType": "EXPENSE",
            "date": "2026-12-21", "currency": "VND", "amount": 750000, "categoryId": "rent"}
DEBT = {"id": "private-debt-id", "debtType": "BORROWING", "status": "ACTIVE", "currency": "VND",
        "remaining": 7000000, "nextPaymentDate": "2026-12-20", "dueDate": "2027-01-20"}
GOAL = {"id": "private-goal-id", "name": "PRIVATE_LABEL", "status": "IN_PROGRESS", "currency": "VND",
        "currentAmount": 500000, "targetAmount": 5000000, "createdDate": "2026-07-01",
        "targetDate": "2027-02-01", "priority": "NORMAL"}
RENT = {"type": "EXPENSE", "categoryId": "rent", "categoryCode": "HOUSING",
        "categoryName": "PRIVATE_LABEL", "essential": True, "groupShare": False, "kind": "REGULAR"}
MONTHS = ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11")
MONTHLY = [{**RENT, "month": m, "amount": 3000000, "count": 10} for m in MONTHS]
CONTRIB = [{"goalId": GOAL["id"], "month": m, "amount": 100000, "count": 1} for m in MONTHS]
RECENT = [[(date(2026, 12, 17) - timedelta(days=i + 2)).isoformat(), "EXPENSE", "rent", 100000, False, "REGULAR"]
          for i in range(12)]
LARGE = ["2026-12-17", "EXPENSE", "rent", 1200000, False, "REGULAR"]


def cases():
    return (
        ("stable", snapshot(), facts(rows=MONTHLY), "Đối chiếu giao dịch mới", False),
        ("budget_near", snapshot(spent=950000), facts(), "còn 50.000 ₫", False),
        ("budget_over", snapshot(spent=1120000), facts(), "đã vượt hạn mức", True),
        ("outlier", snapshot(), facts(rows=MONTHLY, recent=[*RECENT, LARGE]), "trung vị của danh mục", False),
        ("debt", snapshot(), facts(debts=[DEBT]), "20/12/2026", False),
        ("schedule", snapshot(), facts(schedules=[SCHEDULE]), "750.000 ₫", False),
        ("goal", snapshot(), facts(rows=MONTHLY, goals=[GOAL], contrib=CONTRIB), "100.000 ₫/tháng", False),
        ("low", snapshot(balance=200000), facts(schedules=[SCHEDULE]), "200.000 ₫", True),
        ("empty", snapshot(empty=True), facts(), "Chưa có giao dịch", False),
        ("thin_history", snapshot(), facts(first="2026-12-01", rows=[MONTHLY[-1]]), "7 ngày đã khép lại", False),
        ("scope", snapshot(), facts(recent=[*RECENT, [*LARGE[:4], True, "REGULAR"]], schedules=[
            {**SCHEDULE, "amount": 9999999, "currency": "USD"}, {**SCHEDULE, "transactionType": "TRANSFER"}
        ]), "thu cá nhân VND", False),
        ("reserve", snapshot(balance=5000000), facts(rows=MONTHLY, accounts=[{
            "id": "private-wallet", "accountType": "BANK_ACCOUNT", "balance": 5000000, "currency": "VND",
            "includedInTotal": True}]), "ước tính tham khảo", False),
    )


class DailyBriefingTest(TestCase):
    def test_synthetic_financial_profiles(self):
        for name, data, analysis, expected, alert in cases():
            with self.subTest(name=name), patch("finai.advisor.daily_briefing.pooled_model",
                                                side_effect=GatewayError("quota", upstream_status=429)):
                result = analyze(data, "briefing-quality", analysis)
                actual = " ".join(filter(None, result.values()))
                self.assertIn(expected, actual)
                self.assertEqual(alert, bool(result["alert"]))
                self.assertNotIn("PRIVATE_LABEL", actual)
                self.assertNotIn("9.999.999", actual)
                self.assertIsNone(result["suggestedSpendVnd"])
                self.assertLessEqual(len(result["suggestion"].splitlines()), 3)

    def test_one_attempt_and_private_fields_are_not_sent(self):
        def invoke(messages, **kwargs):
            self.assertEqual(model_attempts.get(), 1)
            self.assertGreater(model_admission.get()[0] - time.monotonic(), 18)
            payload = json.loads(messages[1].content)
            self.assertEqual([s["signal"] for s in payload], ["schedule"])
            self.assertIn("750.000", payload[0]["fact"])
            self.assertNotIn("private-schedule-id", messages[1].content)
            return SimpleNamespace(content=[
                {"type": "reasoning", "text": "not user-facing"},
                {"type": "text", "text": '{"recommendations":[{"signal":"schedule","action":"plan"}]}'},
            ])

        with patch.dict("os.environ", {"FINAI_MODEL_TIMEOUT_SECONDS": "18"}), \
                patch("finai.advisor.daily_briefing.pooled_model", return_value=SimpleNamespace(invoke=invoke)) as model:
            result = analyze(snapshot(), "briefing-test", facts(schedules=[SCHEDULE]))
            self.assertIn("Chuẩn bị nguồn thanh toán", result["suggestion"])
            model.assert_called_once()
        self.assertIsNone(model_attempts.get())

    def test_gateway_errors_and_unverifiable_output_use_the_same_fallback(self):
        malformed = (
            '{"recommendations":[{"signal":"made_up","action":"check"}]}',
            '{"recommendations":[{"signal":"budget","action":"plan","amount":1}]}',
            '{"recommendations":[{"signal":"budget","action":"plan"},{"signal":"budget","action":"check"}]}',
            '{"recommendations":[]}',
            '{"recommendations":[{"signal":"schedule","action":"plan"}]}',
        )
        with patch("finai.advisor.daily_briefing.pooled_model") as model:
            invoke = model.return_value.invoke
            expected = None
            for error in (GatewayError("unavailable", upstream_status=503),
                          GatewayError("quota", upstream_status=429), TimeoutError()):
                invoke.side_effect = error
                result = analyze(snapshot(spent=1200000), "briefing-fallback", facts(schedules=[SCHEDULE]))
                self.assertIn("đã vượt hạn mức", result["alert"])
                if expected is not None:
                    self.assertEqual(result, expected)
                expected = result
            invoke.side_effect = None
            for content in malformed:
                invoke.return_value = SimpleNamespace(content=content)
                self.assertEqual(analyze(snapshot(spent=1200000), "briefing-invalid", facts(schedules=[SCHEDULE])),
                                 expected)
        self.assertIsNone(model_attempts.get())

