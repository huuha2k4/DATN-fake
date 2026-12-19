"""Ordered Voice-to-Chat transport using the Spring Chat V2 boundary."""
import asyncio
import logging
import time
from dataclasses import dataclass
from uuid import uuid4

import httpx
from redis.exceptions import RedisError

from finai.voice.voice_session_auth import NAMESPACE, SECRET_HEADER
from finai.voice.voice_settings import integer

LOG = logging.getLogger("uvicorn.error.finora.voice.chat")
ROOT = "/api/internal/v1/voice/chat"
ADVISOR_ERRORS = {
    "AI_ADVISOR_UNSAFE_RESPONSE",
    "AI_ADVISOR_FACT_CONFLICT",
    "AI_ADVISOR_UNVERIFIED",
    "AI_ADVISOR_INVALID_RESPONSE",
}


def cancel_key(voice_turn_id):
    return f"{NAMESPACE}:chat:cancel:{voice_turn_id}"


@dataclass
class ChatTurn:
    turn: object
    text: str
    deadline: float
    binding: dict
    queued: float
    request_started: bool = False


class VoiceChat:
    def __init__(self, auth):
        self.auth = auth
        self.base = auth.url.removesuffix("/api/internal/v1/voice/session/validate") + ROOT
        self.timeout = integer("FINAI_VOICE_CHAT_DEADLINE_MS", 30000, 1000, 60000) / 1000

    async def request(self, operation, payload, timeout):
        try:
            response = await asyncio.wait_for(self.auth.http.post(
                self.base + "/" + operation, json=payload, headers={SECRET_HEADER: self.auth.secret},
                timeout=max(.05, timeout)), timeout=max(.05, timeout))
            if response.status_code == 200:
                result = response.json()
                if isinstance(result, dict):
                    return result
            if response.status_code == 502 and operation == "submit":
                body = response.json()
                code = body.get("errorCode") if isinstance(body, dict) else None
                if isinstance(code, str) and code in ADVISOR_ERRORS:
                    return {"state": "FAILED", "errorCode": code}
            if response.status_code in (401, 403):
                return {"state": "DENIED"}
            if response.status_code in (400, 404, 409, 422):
                return {"state": "CONFLICT"}
            if response.status_code == 408:
                return {"state": "TIMEOUT"}
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError):
            pass
        return {"state": "UNKNOWN"}

    async def cancel(self, item):
        try:
            await asyncio.wait_for(self.auth.redis.set(cancel_key(item.binding["voiceTurnId"]), "1", ex=120),
                                   self.auth.timeout)
        except (RedisError, asyncio.TimeoutError):
            # The PostgreSQL gate is still authoritative.
            pass
        return await self.request("cancel", item.binding, self.auth.timeout)


class VoiceConversation:
    def __init__(self, connection, service):
        self.connection, self.service = connection, service
        self.conversation_id = None
        self.bound = False
        self.proposal_anchor = None
        self.queue = asyncio.Queue(maxsize=1)
        self.active = None
        self.publishing = {}
        self.cancellations = set()

    async def bind(self, conversation_id):
        socket = self.connection
        if (self.active or not self.queue.empty() or self.publishing or socket.capture
                or socket.current or not socket.pending.empty() or socket.playing):
            socket.emit("chat.bind_rejected", code="busy")
            return
        await socket.authorized()
        result = await self.service.request("bind", {"identity": socket.identity.model_dump(),
                                            "conversationId": conversation_id}, self.service.auth.timeout)
        if result.get("state") != "BOUND":
            socket.emit("chat.bind_rejected", code="unavailable")
            return
        self.bound = True
        self.conversation_id = conversation_id
        bound = result.get("boundProposal")
        self.proposal_anchor = {"boundProposal": bound} if isinstance(bound, dict) else None
        socket.emit("chat.bound", conversationId=conversation_id)

    def take_proposal_turn(self):
        previous = self.proposal_anchor
        self.proposal_anchor = None
        return previous

    def published(self, binding, chat):
        actions = chat.get("actions") or []
        self.proposal_anchor = (
            {"previousProposalTurnId": binding["voiceTurnId"]} if chat.get("type") == "ACTION_REQUIRED" and len(actions) == 1
            and actions[0].get("status") == "PENDING" else None
        )

    def submit(self, turn, text):
        socket = self.connection
        if turn.cancelled:
            return
        if not self.bound:
            socket.emit("turn.chat_error", turn=turn, code="conversation_required")
            return
        if not text.strip() or len(text.encode("utf-16-le")) // 2 > 4000:
            socket.emit("turn.chat_error", turn=turn, code="invalid_transcript")
            return
        now = time.monotonic()
        deadline = min(socket.expiry, now + self.service.timeout)
        binding = {"version": 1, "voiceTurnId": turn.voice_id, "identity": socket.identity.model_dump(),
                   "deadlineMs": min(socket.identity.accessExpiresAtMs, round((time.time() + deadline - now) * 1000))}
        try:
            self.queue.put_nowait(ChatTurn(turn, text, deadline, binding, now))
        except asyncio.QueueFull:
            socket.emit("turn.chat_error", turn=turn, code="busy")

    def find(self, turn_id):
        if self.active and self.active.turn.id == turn_id:
            return self.active.turn
        if turn_id in self.publishing:
            return self.publishing[turn_id].turn
        if not self.queue.empty():
            item = self.queue.get_nowait()
            self.queue.task_done()
            self.queue.put_nowait(item)
            if item.turn.id == turn_id:
                return item.turn
        return None

    def cancel(self, turn):
        self.publishing.pop(turn.id, None)
        if self.active and self.active.turn is turn and self.active.request_started:
            task = asyncio.create_task(self.service.cancel(self.active))
            self.cancellations.add(task)
            task.add_done_callback(self.cancellations.discard)

    async def close(self):
        if self.active and not self.active.turn.cancelled:
            self.active.turn.cancelled = True
            self.cancel(self.active.turn)
        if self.cancellations:
            try:
                await asyncio.wait_for(asyncio.gather(*self.cancellations, return_exceptions=True), 1.75)
            except asyncio.TimeoutError:
                pass

    async def run(self):
        while True:
            item = await self.queue.get()
            self.queue.task_done()
            if item.turn.cancelled:
                continue
            self.active = item
            try:
                await self.process(item)
            finally:
                # Keep the active reference for connection shutdown to fence an in-flight HTTP request.
                if not self.connection.stopping.is_set():
                    self.active = None

    async def process(self, item):
        socket = self.connection
        start = time.monotonic()
        if not self.bound or start >= item.deadline:
            socket.emit("turn.chat_error", turn=item.turn, code="conversation_required" if not self.bound else "timeout")
            return
        await socket.authorized()
        if item.turn.cancelled:
            return
        item.request_started = True
        payload = {"binding": item.binding, "conversationId": self.conversation_id, "rawTranscript": item.text}
        payload.update(item.turn.proposal_anchor or {})
        result = await self.service.request("submit", payload, item.deadline - time.monotonic())
        while result.get("state") in {"UNKNOWN", "PROCESSING"} and time.monotonic() < item.deadline:
            await asyncio.sleep(.1)
            result = await self.service.request("status", item.binding,
                                                min(item.deadline - time.monotonic(), self.service.auth.timeout))
        state = result.get("state")
        if socket.cfg.telemetry:
            LOG.info("voice_chat trace=%s turn=%d state=%s queue_ms=%d chat_ms=%d", socket.trace, item.turn.id, state if state in
                     {"UNKNOWN", "PROCESSING", "DENIED", "TIMEOUT", "FAILED", "CONFLICT", "CANCELLED", "COMMITTED"}
                     else "INVALID", (start - item.queued) * 1000, (time.monotonic() - start) * 1000)
        if state == "COMMITTED" and isinstance(result.get("chat"), dict):
            self.conversation_id = result["chat"].get("conversationId")
            if not self.conversation_id:
                self.bound = False
            if not item.turn.cancelled and self.bound and time.monotonic() < item.deadline:
                self.publishing[item.turn.id] = item
                socket.emit("turn.chat_result", turn=item.turn, voiceTurnId=item.binding["voiceTurnId"])
            return
        if state in {"UNKNOWN", "PROCESSING"}:
            self.bound = False
        if not item.turn.cancelled:
            code = result.get("errorCode")
            if state != "FAILED" or not isinstance(code, str) or code not in ADVISOR_ERRORS:
                code = {"DENIED": "authorization", "TIMEOUT": "timeout", "CANCELLED": "cancelled",
                        "CONFLICT": "conflict"}.get(state, "unavailable")
            socket.emit("turn.chat_error", turn=item.turn, code=code)

    async def publication(self, turn):
        item = self.publishing.get(turn.id)
        if item is None or turn.cancelled or time.monotonic() >= item.deadline:
            self.publishing.pop(turn.id, None)
            return None
        start = time.monotonic()
        try:
            result = await self.service.request("status", item.binding,
                                                min(item.deadline - start, self.service.auth.timeout))
        finally:
            self.publishing.pop(turn.id, None)
        if self.connection.cfg.telemetry:
            LOG.info("voice_chat trace=%s turn=%d publication_ms=%d", self.connection.trace, turn.id,
                     (time.monotonic() - start) * 1000)
        if turn.cancelled or time.monotonic() >= item.deadline:
            return None
        chat = result.get("chat")
        return (chat, item.binding) if result.get("state") == "COMMITTED" and isinstance(chat, dict) else None

    async def playback_allowed(self, binding, text):
        result = await self.service.request("status", binding, self.service.auth.timeout)
        chat = result.get("chat")
        return result.get("state") == "COMMITTED" and isinstance(chat, dict) and chat.get("message") == text


def new_turn_id():
    return str(uuid4())
