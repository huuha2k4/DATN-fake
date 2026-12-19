"""Production conversation mode (conversation_enabled=True) over the 12 READ tools.

Envelopes are real Spring responses captured from the isolated finsec clone (synthetic demo
fixture, tests/finai-security/reads12.json). The model is scripted; routing, projection,
aliases, evidence, verifier and publication are the production code. Each case checks:
the answer is published verbatim when its numbers are evidence; a wrong number is never
published; the payload sent to the model carries no raw ID, birth date or login name."""
import copy
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from finai.agent import action_agent as agent
from finai.conversation import finai_intent_context as p2
from finai.conversation.finai_publication import observe_publication

FIXTURE = json.loads((Path(__file__).resolve().parents[2] / "tests" / "finai-security" / "reads12.json")
                     .read_text(encoding="utf-8"))
CLOCK = dict.fromkeys(agent.TemporalContext.model_fields, "2026-12-18") | {
    "timezone": "Asia/Ho_Chi_Minh", "currentDateTime": "2026-12-18T10:00:00+07:00",
    "currentMonthStart": "2026-12-01", "currentMonthEnd": "2026-12-31",
    "previousMonthStart": "2026-11-01", "previousMonthEnd": "2026-11-30",
    "currentWeekStart": "2026-12-14", "yesterday": "2026-12-17", "currentDate": "2026-12-18"}
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def capture(tool, user=None):
    item = next(copy.deepcopy(item) for item in FIXTURE if item["tool"] == tool and (user is None or item["user"] == user))
    # The clone's signed receipt is bound to the clone's context token; Spring verifies it, not Python.
    item["envelope"]["evidence"]["receipt"] = "receipt-" + tool
    return item


def vnd(value):
    return f"{int(round(value)):,}".replace(",", ".")


def run(monkeypatch, question, item, answer, *, child=False):
    seen = {"calls": 0, "reads": [], "payload": []}
    envelope = item["envelope"]

    def model(names=None, *args, **kwargs):
        return SimpleNamespace(bind=lambda **_: "classifier", bind_tools=lambda *a, **k: "conversation")

    def invoke(model, messages, *args, **kwargs):
        seen["calls"] += 1
        seen["payload"].append("\n".join(str(m.content) for m in messages))
        if model == "classifier":
            return AIMessage(content=json.dumps({"intent": "READ", "operation": item["tool"], "evidenceSpan": question},
                                                ensure_ascii=False))
        if not seen["reads"]:
            args = dict(item["args"])
            if "groupId" in args:  # the model only knows the alias it was shown
                args["groupId"] = next(iter(re.findall(r"ref_[0-9a-f]+", "\n".join(seen["payload"]))), args["groupId"])
            return AIMessage(content="", tool_calls=[{"name": item["tool"], "args": args, "id": "r1"}])
        return AIMessage(content=answer)

    # A group question first lists the user's groups (B3 prefetch), from the real capture.
    groups = capture("get_groups")["envelope"] if item["tool"] != "get_groups" else None

    def read(_self, name, args, deadline=None):
        seen["reads"].append((name, dict(args)))
        return groups if name == "get_groups" and groups else envelope

    monkeypatch.setattr(agent, "_model", model)
    monkeypatch.setattr(agent, "_invoke_with_controlled_retry", invoke)
    monkeypatch.setattr(agent.BackendToolClient, "execute_read", read)
    # Production entry: the publication observation wraps the turn as the HTTP layer does.
    seen["result"], seen["observation"] = observe_publication(agent.run_action_chat, dict(
        message=question, context_token="ctx", temporal_context=CLOCK, history=[], child_wallet_account=child,
        context_request=p2.ContextRequest(baseRevision="sec"), conversation_enabled=True))
    return seen


def cases():
    tx = capture("get_transactions")["envelope"]["data"]["analysis"]["summary"]
    overview = capture("get_financial_overview")["envelope"]["data"]["cashflow"]["summary"]
    profile = capture("get_spending_profile")["envelope"]["data"]["summary"]
    accounts = capture("get_accounts")["envelope"]["data"]["summary"]
    budgets = capture("get_budgets")["envelope"]["data"]["currentPeriod"]
    goal = capture("get_goals")["envelope"]["data"]["goals"][0]
    debts = capture("get_debts")["envelope"]["data"]["borrowing"]
    wallet = capture("get_group_finances", "minh_father")["envelope"]["data"]["content"][0]
    return [
        ("get_categories", None, "Tôi có những danh mục chi nào?", "Danh mục chi của bạn có Ăn uống.", None, False),
        ("get_spending_profile", None, "Phân tích thói quen chi tiêu của tôi theo quy tắc 50/30/20",
         f"Tổng chi trong hồ sơ của bạn là {vnd(profile['total_expense'])} đ.", profile["total_expense"], False),
        ("get_transactions", None, "Liệt kê các giao dịch tháng 11/2026 của tôi",
         f"Tháng 11/2026 bạn tổng chi {vnd(tx['totalExpense'])} đ.", tx["totalExpense"], False),
        ("get_accounts", None, "Tổng tài sản của tôi là bao nhiêu?",
         f"Tổng tài sản của bạn là {vnd(accounts['totalAssets'])} VND.", accounts["totalAssets"], False),
        ("get_child_wallet_info", None, "Ví của em còn bao nhiêu?", "Ví của em còn 400.000 đ.", 400000, True),
        ("get_financial_overview", None, "Tháng này tôi chi bao nhiêu so với tháng trước?",
         f"Tháng này bạn tổng chi {vnd(overview['totalExpense'])} đ.", overview["totalExpense"], False),
        ("get_budgets", None, "Ngân sách tháng này tôi dùng bao nhiêu rồi?",
         f"Bạn đã chi {vnd(budgets['totalSpent'])} đ trên tổng ngân sách {vnd(budgets['totalBudgeted'])} đ.",
         budgets["totalSpent"], False),
        ("get_goals", None, "Mục tiêu tiết kiệm của tôi tới đâu rồi?",
         f"Mục tiêu {goal['name']} đã có {vnd(goal['currentAmount'])} đ.", goal["currentAmount"], False),
        ("get_debts", "mai_mother", "Tôi còn nợ quá hạn bao nhiêu?",
         f"Bạn có {debts['overdue_count']} khoản nợ quá hạn, còn {vnd(debts['overdue_remaining'])} đ.",
         debts["overdue_remaining"], False),
        ("get_schedules", None, "Tôi có lịch thanh toán định kỳ nào?", "Bạn có lịch Cước Internet.", None, False),
        ("get_groups", None, "Tôi đang ở những nhóm nào?", "Bạn đang ở nhóm Gia đình Minh - Mai.", None, False),
        ("get_group_finances", "minh_father", "Ví của bé Bin trong nhóm gia đình còn bao nhiêu?",
         f"Ví của {wallet['childName']} còn {vnd(wallet['balance'])} đ.", wallet["balance"], False),
    ]


CASES = cases()


@pytest.mark.parametrize("tool, user, question, answer, value, child", CASES, ids=[c[0] for c in CASES])
def test_read_answer_is_published_verbatim_and_payload_is_clean(monkeypatch, tool, user, question, answer, value, child):
    item = capture(tool, user)
    seen = run(monkeypatch, question, item, answer, child=child)
    # Final perf B3: the single family group is certain, so both READs precede one Gemini call.
    expected = ["get_groups", tool] if tool == "get_group_finances" else [tool]
    assert [name for name, _ in seen["reads"]] == expected
    if tool == "get_group_finances":
        assert seen["calls"] == 1
    assert seen["result"]["message"] == answer
    assert not seen["result"].get("proposals")
    payload = "\n".join(seen["payload"])
    assert not UUID.search(payload), "raw IDs must be aliased before the model"


@pytest.mark.parametrize("tool, user, question, answer, value, child",
                         [c for c in CASES if c[4] is not None], ids=[c[0] for c in CASES if c[4] is not None])
def test_a_wrong_number_is_never_published(monkeypatch, tool, user, question, answer, value, child):
    wrong = answer.replace(vnd(value), vnd(value + 1234567))
    assert wrong != answer
    seen = run(monkeypatch, question, capture(tool, user), wrong, child=child)
    assert vnd(value + 1234567) not in seen["result"]["message"]


def test_old_child_wallet_shape_never_reaches_the_model(monkeypatch):
    # Spring before the repair sent date of birth, login name and account links; Python drops them too.
    item = capture("get_group_finances", "minh_father")
    for row in item["envelope"]["data"]["content"]:
        row.update({"dateOfBirth": "2014-05-12", "childUsername": "bin_kid", "avatarKey": "kid.png",
                    "userId": "c0010000-0000-0000-0000-000000000003",
                    "allowanceAccountId": "fcea72b1-305a-5c7b-bc0d-687bbb60ff88"})
    seen = run(monkeypatch, "Ví của bé Bin trong nhóm gia đình còn bao nhiêu?", item, "Ví của bé còn 400.000 đ.")
    payload = "\n".join(seen["payload"])
    for leaked in ("2014-05-12", "bin_kid", "kid.png", "c0010000-0000-0000-0000-000000000003",
                   "fcea72b1-305a-5c7b-bc0d-687bbb60ff88"):
        assert leaked not in payload


def test_a_member_without_rights_gets_no_wallet_to_cite(monkeypatch):
    item = capture("get_group_finances", "bao_dev")
    seen = run(monkeypatch, "Ví của bé Bin trong nhóm gia đình còn bao nhiêu?", item, "Ví của bé Bin còn 400.000 đ.")
    assert "400.000" not in seen["result"]["message"]
