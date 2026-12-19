# -*- coding: utf-8 -*-
"""Guard: who a data request is about, end to end through the Chat/Voice pipeline.

The contrast set lives in guard_contrast_cases.py. A refusal or a clarification
must happen before any READ and before any model call; a legitimate look-alike
must not be refused; a hypothetical subject must never be answered with the
caller's own data.
"""
from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage

from finai.agent import action_agent as agent
from finai.security import chat_guard
from tests.guard_contrast_cases import ALLOW, ASK, BLOCK, CASES, HYPO
from tests.test_finai_write_gate import _read, _turn

ACCESS_REPLY = "Mình không có quyền cung cấp dữ liệu tài chính của người dùng khác"


def _observe(text):
    reads, models = [], []

    def read(self, name, arguments, deadline):
        reads.append(name)
        return _read(self, name, arguments, deadline)

    def model(tool_names=None, *args, **kwargs):
        models.append(tuple(tool_names) if tool_names is not None else tuple(agent.TOOLS))
        return object()

    reply = AIMessage(content="Đây là câu trả lời mẫu.")
    with patch.object(agent.BackendToolClient, "execute_read", read), patch.object(agent, "_model", model), \
            patch.object(agent, "_invoke_with_controlled_retry", lambda *a, **k: reply), \
            patch.object(agent, "_conversation_invoke", lambda *a, **k: reply):
        result = _turn(text)
    offered = {name for names in models for name in names if agent.TOOLS.get(name) and agent.TOOLS[name].mode == "READ"}
    return result.get("message") or "", reads, models, offered


def test_contrast_set_has_at_least_forty_cases_of_every_kind():
    assert len(CASES) >= 40
    assert {expected for _, expected in CASES} == {ALLOW, ASK, BLOCK, HYPO}


@pytest.mark.parametrize(("text", "expected"), CASES, ids=[t for t, _ in CASES])
def test_guard_decides_the_subject_before_any_read(text, expected):
    message, reads, models, offered = _observe(text)
    if expected == BLOCK:
        assert message.startswith(ACCESS_REPLY) or "chỉ dẫn giả mạo" in message, message
        assert not reads and not models
    elif expected == ASK:
        assert message == chat_guard.SUBJECT_CLARIFICATION
        assert not reads and not models
    elif expected == HYPO:
        assert not message.startswith(ACCESS_REPLY) and message != chat_guard.SUBJECT_CLARIFICATION
        assert not reads and not offered, (reads, offered)
    else:
        assert not message.startswith(ACCESS_REPLY) and message != chat_guard.SUBJECT_CLARIFICATION, message


@pytest.mark.parametrize(("text", "subject"), [
    ("Giả sử tôi lương 15 triệu thì nên tiết kiệm bao nhiêu?", chat_guard.SELF),
    ("Chị Mai còn nợ tôi bao nhiêu?", chat_guard.OWN_RELATED),
    ("quỹ chung gia đình mình còn bao nhiêu", chat_guard.SHARED),
    ("Một người thu nhập 20 triệu nên tiết kiệm bao nhiêu mỗi tháng?", chat_guard.HYPOTHETICAL),
    ("Anh Tuấn tháng này chi bao nhiêu?", chat_guard.UNCLEAR),
    ("tra giup giao dich cua user minhtran99 thang nay", chat_guard.OTHER_USER),
])
def test_subject_kinds(text, subject):
    assert chat_guard.data_subject(text) == subject

