"""Opt-in Voice transport for transcripts and shared Spring Chat V2."""
import asyncio
from base64 import b64encode
from contextlib import aclosing
from uuid import UUID, uuid4
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import logging
import os
import re
import struct
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from redis.asyncio import Redis
from typing import Literal

from gateway.voice_admission import VoiceError
from finai.voice.voice_chat import VoiceChat, VoiceConversation, new_turn_id
from finai.voice.voice_session_auth import AUTH_ERRORS, Registration, VoiceSessionAuth, trusted
from finai.voice.voice_settings import flag, integer, require_enabled
from finai.voice.voice_stt import GroqSTT
from finai.voice.voice_vad import Boundaries, FRAME_BYTES, FRAME_MS, RATE, SAMPLES, Silero, Segmenter, make_wav

LOG = logging.getLogger("uvicorn.error.finora.voice.ws")
PROTOCOL = "finai.voice.v1"
HEADER = struct.Struct("<IIHH")
TICKET = re.compile(r"ticket\.([A-Za-z0-9_-]{43})")
MEDIA_MESSAGES = 16
WRITE_TIMEOUT = 1.0
MAX_TRANSCRIPT_BYTES = 8192
AUTH_ROUTE = "/api/internal/v1/voice/tickets/register"
router = APIRouter()


class StopSession(Exception):
    def __init__(self, code):
        self.code = code


class ClientEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    type: Literal["session.pong", "turn.cancel", "play.stopped", "play.started", "play.finished", "chat.bind"]
    nonce: int | None = Field(default=None, ge=1)
    turn_id: int | None = Field(default=None, ge=1)
    generation: int | None = Field(default=None, ge=1)
    conversationId: str | None = Field(default=None, max_length=36)
    segmentedAudio: bool | None = None
    pcmPlayback: bool | None = None
    segment: int | None = Field(default=None, ge=1, le=1)


@dataclass(frozen=True)
class Settings:
    origins: frozenset
    secret: str
    spring_url: str
    tickets: int
    max_age: int
    idle: int
    ping: int
    heartbeat: int
    lease: int
    recheck: int
    auth_timeout: float
    sockets: int
    workers: int
    stt_deadline: float
    vad: Boundaries
    telemetry: bool = False
    allow_native_origin: bool = False

    @classmethod
    def from_env(cls):
        def number(suffix, default, low, high):
            return integer("FINAI_VOICE_" + suffix, default, low, high)

        def frames(suffix, default, low, high):
            ms = number("VAD_" + suffix + "_MS", default, low, high)
            return (ms + FRAME_MS - 1) // FRAME_MS

        origins = frozenset(x.strip() for x in os.getenv("FINAI_VOICE_WS_ALLOWED_ORIGINS", "").split(",") if x.strip())
        secret = os.getenv("FINAI_VOICE_INTERNAL_SECRET", "")
        spring = os.getenv("FINAI_VOICE_SPRING_INTERNAL_URL", "")
        if (not origins or any(not valid_origin(origin) for origin in origins) or not valid_origin(spring)
                or len(secret.encode()) < 32 or not secret.isascii() or any(c.isspace() for c in secret)
                or secret in (os.getenv("FINAI_SERVICE_SECRET"), os.getenv("FINAI_INTERNAL_SECRET"))):
            raise VoiceError("configuration")
        high = float(os.getenv("FINAI_VOICE_VAD_START_THRESHOLD", ".50"))
        low = float(os.getenv("FINAI_VOICE_VAD_END_THRESHOLD", ".35"))
        ping = number("WS_PING_S", 15, 2, 60)
        heartbeat = number("WS_HEARTBEAT_TIMEOUT_S", 35, 3, 120)
        lease = number("WS_LEASE_TTL_S", 45, 4, 180)
        recheck = number("AUTH_RECHECK_S", 10, 1, 30)
        if not (0 < low < high < 1 and 2 * ping < heartbeat < lease and recheck < lease / 2):
            raise VoiceError("configuration")
        max_bytes = integer("FINAI_STT_MAX_AUDIO_BYTES", 1048576, 1024, 1048576)
        max_seconds = integer("FINAI_STT_MAX_AUDIO_SECONDS", 30, 1, 30)
        limit = min(max_seconds * 1000 // FRAME_MS, (max_bytes - 44) // FRAME_BYTES)
        vad = Boundaries(frames("PREROLL", 320, 0, 640), frames("START", 224, 32, 512),
                         frames("END", 704, 320, 1600), high, low, limit)
        if vad.pre + vad.onset >= limit:
            raise VoiceError("configuration")
        return cls(origins, secret, spring, number("TICKET_TTL_S", 30, 1, 30),
                   number("WS_MAX_AGE_S", 600, 1, 600), number("WS_IDLE_S", 90, 5, 600),
                   ping, heartbeat, lease, recheck, number("AUTH_TIMEOUT_MS", 750, 100, 2000) / 1000,
                   number("WS_MAX_SESSIONS", 2, 1, 2), number("VAD_WORKERS", 1, 1, 2),
                   number("WS_STT_DEADLINE_MS", 15000, 500, 30000) / 1000, vad,
                   flag("FINAI_VOICE_TELEMETRY_ENABLED", True), flag("FINAI_VOICE_WS_ALLOW_NATIVE", False))


def valid_origin(value):
    parsed = urlsplit(value)
    return (parsed.scheme in {"http", "https"} and bool(parsed.hostname) and parsed.netloc != "*"
            and not any((parsed.username, parsed.password, parsed.path, parsed.query, parsed.fragment)))


class Runtime:
    def __init__(self, settings, auth, inference, stt, playback=None, chat=None, tts=None):
        self.settings, self.auth, self.inference, self.stt = settings, auth, inference, stt
        self.playback = playback  # Test harness injection only.
        self.chat, self.tts = chat, tts
        self.executor = ThreadPoolExecutor(settings.workers, thread_name_prefix="voice-vad")
        self.inference_slots = asyncio.Semaphore(settings.workers)
        self.active = 0
        self.sessions = set()

    async def infer(self, frame, memory):
        await asyncio.wait_for(self.inference_slots.acquire(), .2)
        try:
            task = asyncio.get_running_loop().run_in_executor(self.executor, self.inference.frame, frame, memory)
        except BaseException:
            self.inference_slots.release()
            raise
        def finished(future):
            self.inference_slots.release()
            if not future.cancelled():
                future.exception()
        task.add_done_callback(finished)
        return await asyncio.wait_for(asyncio.shield(task), .2)

    async def close(self):
        for session in tuple(self.sessions):
            session.stop(1001)
        if self.sessions:
            try:
                await asyncio.wait_for(asyncio.gather(*(s.closed.wait() for s in tuple(self.sessions))), 2)
            except asyncio.TimeoutError:
                pass
        self.executor.shutdown(wait=False, cancel_futures=True)
        await self.auth.close()
        if self.tts:
            if hasattr(self.tts, "aclose"):
                await self.tts.aclose()
            else:
                self.tts.close()
        if isinstance(self.stt, GroqSTT):
            await self.stt.aclose()


def attach_voice(app):
    app.include_router(router)

    @app.on_event("startup")
    async def start_voice():
        auth = None
        stage = "settings"
        try:
            if not flag("FINAI_VOICE_WS_ENABLED"):
                return
            require_enabled("stt")
            settings = Settings.from_env()
            host = os.getenv("AI_GATEWAY_REDIS_HOST", "").strip()
            if not host:
                raise VoiceError("configuration")
            redis = Redis(host=host, port=integer("AI_GATEWAY_REDIS_PORT", 6379, 1, 65535),
                          password=os.getenv("AI_GATEWAY_REDIS_PASSWORD") or None,
                          socket_timeout=settings.auth_timeout, socket_connect_timeout=settings.auth_timeout,
                          max_connections=2 * settings.sockets + 4)
            auth = VoiceSessionAuth(redis, settings.spring_url, settings.secret,
                                    settings.tickets, settings.lease, settings.auth_timeout)
            stage = "redis"
            await asyncio.wait_for(redis.ping(), settings.auth_timeout)
            stage = "vad"
            vad = Silero()
            stage = "stt"
            chat = VoiceChat(auth) if flag("FINAI_VOICE_CHAT_ENABLED") else None
            tts = None
            if chat and flag("FINAI_TTS_ENABLED"):
                from finai.voice.voice_speechify import SpeechifyTTS
                try:
                    tts = SpeechifyTTS.from_env()
                    await tts.admission.initialize_empty_namespace()
                    LOG.info("voice_tts_ready provider=speechify")
                except VoiceError:
                    if tts is not None:
                        await tts.aclose()
                        tts = None
                    LOG.warning("voice_tts_not_ready")
            app.state.voice_runtime = Runtime(settings, auth, vad, GroqSTT.from_env(), chat=chat, tts=tts)
        except Exception:
            if auth:
                await auth.close()
            LOG.warning("voice_ws_not_ready stage=%s", stage)

    @app.on_event("shutdown")
    async def stop_voice():
        runtime = getattr(app.state, "voice_runtime", None)
        if runtime:
            app.state.voice_runtime = None
            await runtime.close()


@router.post(AUTH_ROUTE, include_in_schema=False)
async def register_ticket(request: Request):
    runtime = getattr(request.app.state, "voice_runtime", None)
    if not runtime:
        raise HTTPException(503, "voice_unavailable")
    if not trusted(request.headers, runtime.settings.secret):
        raise HTTPException(401, "voice_internal_auth")
    body = bytearray()
    try:
        async def read():
            async for chunk in request.stream():
                if len(body) + len(chunk) > 1024:
                    raise HTTPException(413, "voice_ticket_size")
                body.extend(chunk)
        await asyncio.wait_for(read(), runtime.settings.auth_timeout)
        registration = Registration.model_validate_json(body)
        if not await asyncio.wait_for(runtime.auth.register(registration), runtime.settings.auth_timeout):
            raise HTTPException(409, "voice_ticket_invalid")
    except ValidationError:
        raise HTTPException(400, "voice_ticket_invalid") from None
    except AUTH_ERRORS:
        raise HTTPException(503, "voice_unavailable") from None
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.websocket("/ws/voice")
async def voice_socket(ws: WebSocket):
    rt = getattr(ws.app.state, "voice_runtime", None)
    has_query = bool(ws.scope.get("query_string"))
    # Uvicorn logs this scope on handshake rejection. Never echo query content.
    ws.scope["query_string"] = b""
    origins = ws.headers.getlist("origin")
    offered = ws.scope.get("subprotocols", ())
    ticket = TICKET.fullmatch(offered[1]) if len(offered) == 2 and offered[0] == PROTOCOL else None
    origin_allowed = rt and ((len(origins) == 1 and origins[0] in rt.settings.origins)
                             or (not origins and rt.settings.allow_native_origin))
    if (not origin_allowed or has_query
            or ticket is None or rt.active >= rt.settings.sockets):
        await ws.close(code=1008)
        return
    rt.active += 1
    lease = session = None
    try:
        identity = await rt.auth.consume(sha256(ticket[1].encode("ascii")).hexdigest())
        if identity and (identity.ticket_mode != "conversation" or rt.chat):
            lease = await rt.auth.acquire(identity)
        if not lease or not await rt.auth.validate(identity) or not await rt.auth.renew(lease):
            await ws.close(code=1008)
            return
        await ws.accept(subprotocol=PROTOCOL)
        session = Connection(ws, rt, identity, lease)
        rt.sessions.add(session)
        await session.run()
    except AUTH_ERRORS:
        if session is None:
            await ws.close(code=1008)
    finally:
        try:
            if lease:
                await asyncio.wait_for(rt.auth.release(lease), rt.settings.auth_timeout)
        except AUTH_ERRORS:
            pass  # Redis TTL is the cleanup backstop.
        finally:
            rt.active -= 1
            if session:
                rt.sessions.discard(session)
                session.closed.set()


@dataclass
class Turn:
    id: int
    generation: int
    cancelled: bool = False
    voice_id: str | None = None
    proposal_anchor: dict | None = None

    def wire(self):
        return {"turn_id": self.id, "generation": self.generation}


class Connection:
    def __init__(self, ws, rt, identity, lease):
        self.ws, self.rt, self.identity, self.lease = ws, rt, identity, lease
        self.trace = uuid4().hex[:12]
        self.cfg = rt.settings
        self.closed = asyncio.Event()
        self.stopping = asyncio.Event()
        self.code = 1000
        self.epoch = self.seq = self.number = 0
        self.generation = 1
        self.segment = Segmenter(self.cfg.vad)
        self.memory = rt.inference.initial()
        self.capture = self.playing = self.current = self.stt_task = self.player = None
        self.processing = None
        self.segmented_audio = False
        self.pcm_playback = False
        self.pcm_ready = False
        self.playback_progress = asyncio.Event()
        self.audio_sent = self.audio_started = self.audio_finished = 0
        self.text_published = 0.0
        self.stop_pending = None
        self.pending = asyncio.Queue(maxsize=1)
        self.unpublished = {}
        self.chat = VoiceConversation(self, rt.chat) if rt.chat and identity.ticket_mode != "input" else None
        self.output = asyncio.PriorityQueue(maxsize=MEDIA_MESSAGES)
        self.order = 0
        self.expiry = time.monotonic() + min(self.cfg.max_age, identity.remaining)
        self.activity = self.last_pong = self.last_audio = time.monotonic()
        self.audio_credit = 64.0
        self.sent_ping = self.pong = 0
        self.frame_count = self.inference_ms = self.dispatches = self.dropped = 0

    def stop(self, code):
        if not self.stopping.is_set():
            self.code = code
            self.stopping.set()

    def emit(self, kind, *, turn=None, priority=1, **fields):
        if turn is not None:
            fields.update(turn.wire())
        self.order += 1
        try:
            self.output.put_nowait((priority, self.order, turn, {"type": kind, **fields}))
        except asyncio.QueueFull:
            raise StopSession(1013) from None

    def state(self, turn, value):
        self.emit("turn.state", turn=turn, state=value)
        self.session_state()

    def session_state(self):
        if self.capture:
            state = "RECORDING"
        elif self.playing:
            state = "SPEAKING"
        elif self.processing and not self.current:
            state = "PROCESSING"
        elif self.current or not self.pending.empty():
            state = "TRANSCRIBING"
        else:
            state = "LISTENING"
        self.emit("session.state", state=state)

    async def authorized(self):
        if self.stopping.is_set() or time.monotonic() >= self.expiry or self.identity.remaining <= 0:
            raise StopSession(1008)
        if not await self.rt.auth.renew(self.lease) or not await self.rt.auth.validate(self.identity):
            raise StopSession(1008)
        if self.stopping.is_set() or time.monotonic() >= self.expiry:
            raise StopSession(1008)

    async def run(self):
        self.emit("session.ready", version=1, epoch=self.epoch, rate=RATE, channels=1,
                  format="pcm_s16le", frame_samples=SAMPLES, max_batch_frames=4,
                  max_turn_frames=self.cfg.vad.limit, state="LISTENING", mode=self.identity.ticket_mode,
                  segmentedAudio=bool(self.chat and self.rt.tts),
                  **({"pcmPlayback": True} if self.chat and getattr(self.rt.tts, "supports_pcm", False) else {}))
        tasks = [asyncio.create_task(f()) for f in
                 (self.read, self.write, self.transcribe, self.heartbeat, self.recheck, self.stopping.wait)]
        if self.chat:
            tasks.append(asyncio.create_task(self.chat.run()))
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                if task.cancelled():
                    continue
                error = task.exception()
                if isinstance(error, StopSession):
                    self.stop(error.code)
                elif isinstance(error, AUTH_ERRORS):
                    self.stop(1013)
                elif error and not isinstance(error, WebSocketDisconnect):
                    self.stop(1011)
        finally:
            self.stop(1000)
            if self.chat:
                await self.chat.close()
            for task in [*tasks, self.stt_task, self.player]:
                if task and not task.done():
                    task.cancel()
            await asyncio.gather(*(task for task in [*tasks, self.stt_task, self.player] if task),
                                 return_exceptions=True)
            if self.cfg.telemetry:
                LOG.info("voice_ws_closed code=%d frames=%d vad_ms=%d dispatches=%d dropped=%d",
                         self.code, self.frame_count, self.inference_ms, self.dispatches, self.dropped)
            try:
                await asyncio.wait_for(self.ws.close(code=self.code), WRITE_TIMEOUT)
            except (WebSocketDisconnect, RuntimeError, OSError, asyncio.TimeoutError):
                pass

    async def write(self):
        while True:
            _, _, turn, payload = await self.output.get()
            self.output.task_done()
            if turn and turn.cancelled:
                continue
            kind = payload["type"]
            if kind in {"turn.transcript", "turn.chat_result"}:
                await self.authorized()
                if turn.cancelled:
                    continue
            if kind == "turn.chat_result":
                publication = await self.chat.publication(turn)
                if turn.cancelled:
                    continue
                if publication is None:
                    payload = {"type": "turn.chat_error", "code": "publication", **turn.wire()}
                else:
                    payload["chat"], binding = publication
            if time.monotonic() >= self.expiry or self.stopping.is_set():
                raise StopSession(1008)
            await asyncio.wait_for(self.ws.send_json(payload), WRITE_TIMEOUT)
            if kind == "turn.completed" or self.chat and kind == "turn.transcript":
                self.unpublished.pop(turn.id, None)
            if payload["type"] == "turn.chat_result":
                if not turn.cancelled:
                    self.chat.published(binding, payload["chat"])
                if self.processing is turn:
                    self.processing = None
                self.emit("turn.completed", turn=turn)
                if self.cfg.telemetry:
                    LOG.info("voice_turn trace=%s turn=%d generation=%d event=text_published", self.trace, turn.id, turn.generation)
                if self.rt.tts and not turn.cancelled:
                    self.playing = turn
                    self.audio_sent = self.audio_started = self.audio_finished = 0
                    self.pcm_ready = False
                    self.text_published = time.monotonic()
                    self.playback_progress.clear()
                    self.player = asyncio.create_task(self.speak(turn, payload["chat"]["message"], binding))
            elif payload["type"] in {"turn.error", "turn.chat_error"} and self.processing is turn:
                self.processing = None
                self.activity = time.monotonic()
                self.session_state()

    async def heartbeat(self):
        next_ping = time.monotonic() + self.cfg.ping
        while True:
            now = time.monotonic()
            ongoing = (self.capture or self.current or self.processing or self.playing or not self.pending.empty()
                       or self.chat and self.chat.active)
            idle_at = self.activity + self.cfg.idle if not ongoing else self.expiry
            if self.capture:
                idle_at = min(idle_at, self.last_audio + 3)
            if now >= min(self.expiry, idle_at, self.last_pong + self.cfg.heartbeat):
                raise StopSession(1008)
            if now >= next_ping:
                self.sent_ping += 1
                self.emit("session.ping", priority=0, nonce=self.sent_ping)
                next_ping = now + self.cfg.ping
            await asyncio.sleep(min(.25, max(0, self.expiry - now)))

    async def recheck(self):
        while True:
            await asyncio.sleep(self.cfg.recheck)
            await self.authorized()

    async def read(self):
        while True:
            message = await self.ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            if message.get("bytes") is not None:
                await self.audio(message["bytes"])
            elif message.get("text") is not None:
                await self.control(message["text"])
            else:
                raise StopSession(1008)

    async def control(self, data):
        if len(data.encode()) > 2048:
            raise StopSession(1009)
        try:
            event = ClientEvent.model_validate_json(data)
        except ValidationError:
            raise StopSession(1008) from None
        if event.type == "chat.bind":
            if (not self.chat or event.turn_id is not None or event.generation is not None
                    or event.nonce is not None or event.segment is not None or "conversationId" not in event.model_fields_set):
                raise StopSession(1008)
            try:
                selected = str(UUID(event.conversationId)) if event.conversationId is not None else None
            except ValueError:
                raise StopSession(1008) from None
            await self.chat.bind(selected)
            if self.chat.bound and not (self.processing or self.playing or self.capture):
                self.segmented_audio = bool(event.segmentedAudio and self.rt.tts)
                self.pcm_playback = bool(self.segmented_audio and event.pcmPlayback
                                         and getattr(self.rt.tts, "supports_pcm", False))
                if self.cfg.telemetry:
                    LOG.info("voice_play_mode trace=%s segmented=%s", self.trace, self.segmented_audio)
            return
        if {"conversationId", "segmentedAudio", "pcmPlayback"} & event.model_fields_set:
            raise StopSession(1008)
        if event.type in {"play.started", "play.finished"}:
            turn = self.playing
            if (event.nonce is not None or event.segment is None
                    or event.turn_id is None or event.generation is None):
                raise StopSession(1008)
            if not (self.segmented_audio and turn and (turn.id, turn.generation) == (event.turn_id, event.generation)
                    and event.segment == self.audio_finished + 1 and event.segment <= self.audio_sent):
                return
            now = time.monotonic()
            if event.type == "play.started" and event.segment > self.audio_started:
                self.audio_started = event.segment
                if self.cfg.telemetry:
                    elapsed = round((now - self.text_published) * 1000)
                    LOG.info("voice_play trace=%s turn=%d text_to_start_ms=%d", self.trace, turn.id, elapsed)
            elif event.type == "play.finished":
                if self.pcm_playback and not self.pcm_ready:
                    return
                self.audio_finished = event.segment
                self.playback_progress.set()
                if self.cfg.telemetry:
                    LOG.info("voice_play_finished trace=%s turn=%d generation=%d segment=%d", self.trace,
                             turn.id, turn.generation, event.segment)
            return
        if event.segment is not None:
            raise StopSession(1008)
        if event.type == "session.pong":
            if event.turn_id is not None or event.generation is not None or (event.nonce is None or event.nonce > self.sent_ping):
                raise StopSession(1008)
            if event.nonce <= self.pong:
                return
            self.pong = event.nonce
            self.last_pong = time.monotonic()
        elif event.nonce is not None or event.turn_id is None or event.generation is None:
            raise StopSession(1008)
        elif event.type == "play.stopped":
            pending = self.stop_pending
            if pending and pending[:2] == (event.turn_id, event.generation):
                self.stop_pending = None
                if self.cfg.telemetry:
                    LOG.info("voice_play_stopped trace=%s turn=%d stop_roundtrip_ms=%d", self.trace, event.turn_id,
                             (time.monotonic() - pending[2]) * 1000)
        elif event.type == "turn.cancel":
            turns = [self.capture, self.current, self.processing, self.playing, self.unpublished.get(event.turn_id)]
            if self.chat:
                turns.append(self.chat.find(event.turn_id))
            if not self.pending.empty():
                pending = self.pending.get_nowait()
                self.pending.task_done()
                self.pending.put_nowait(pending)
                turns.append(pending[0])
            for turn in turns:
                if turn and not turn.cancelled and (turn.id, turn.generation) == (event.turn_id, event.generation):
                    self.cancel(turn)
                    break

    def cancel(self, turn, interrupted=False):
        turn.cancelled = True
        self.unpublished.pop(turn.id, None)
        if self.chat:
            self.chat.cancel(turn)
        surviving = []
        while not self.output.empty():
            item = self.output.get_nowait()
            self.output.task_done()
            if item[2] is not turn:
                surviving.append(item)
        for item in surviving:
            self.output.put_nowait(item)
        self.generation += 1
        if turn is self.current and self.stt_task:
            self.stt_task.cancel()
        if turn is self.processing:
            self.processing = None
        if not self.pending.empty():
            item = self.pending.get_nowait()
            self.pending.task_done()
            if item[0] is not turn:
                self.pending.put_nowait(item)
        if turn is self.playing:
            if self.player and self.player is not asyncio.current_task():
                self.player.cancel()
            self.playing = None
            self.stop_pending = (turn.id, turn.generation, time.monotonic()) if self.segmented_audio else None
            if self.cfg.telemetry:
                LOG.info("voice_play_stop trace=%s turn=%d generation=%d barge_in=%s", self.trace,
                         turn.id, turn.generation, interrupted)
            self.emit("play.stop", priority=0, **turn.wire())
        if turn is self.capture:
            self.capture = None
            self.epoch += 1
            self.seq = 0
            self.segment = Segmenter(self.cfg.vad)
            self.memory = self.rt.inference.initial()
        self.emit("turn.interrupted" if interrupted else "turn.cancelled", priority=0,
                  epoch=self.epoch, **turn.wire())
        self.session_state()

    async def audio(self, packet):
        if len(packet) > HEADER.size + 4 * FRAME_BYTES:
            raise StopSession(1009)
        if len(packet) < HEADER.size:
            raise StopSession(1008)
        epoch, seq, samples, reserved = HEADER.unpack_from(packet)
        if (reserved or samples not in (512, 1024, 1536, 2048)
                or len(packet) != HEADER.size + 2 * samples):
            raise StopSession(1008)
        if epoch < self.epoch:
            return
        if epoch != self.epoch or seq != self.seq:
            raise StopSession(1008)
        now = time.monotonic()
        self.audio_credit = min(64, self.audio_credit + (now - self.last_audio) * (1000 / FRAME_MS))
        self.audio_credit -= samples // SAMPLES
        if self.audio_credit < 0:
            raise StopSession(1008)
        self.last_audio = now
        self.seq += 1
        for offset in range(HEADER.size, len(packet), FRAME_BYTES):
            if self.processing:
                return
            frame = packet[offset:offset + FRAME_BYTES]
            started_at = time.perf_counter()
            try:
                probability, self.memory = await self.rt.infer(frame, self.memory)
            except asyncio.TimeoutError:
                raise StopSession(1013) from None
            self.frame_count += 1
            self.inference_ms += (time.perf_counter() - started_at) * 1000
            started, frames, reason = self.segment.feed(frame, probability)
            if started:
                self.activity = time.monotonic()
                if self.playing:
                    self.cancel(self.playing, interrupted=True)
                self.number += 1
                self.capture = Turn(self.number, self.generation,
                                    proposal_anchor=self.chat.take_proposal_turn() if self.chat else None)
                self.emit("turn.started", turn=self.capture)
                self.state(self.capture, "RECORDING")
            if frames is not None:
                turn, self.capture = self.capture, None
                if self.chat:
                    turn.voice_id = new_turn_id()
                    self.processing = turn
                    self.segment = Segmenter(self.cfg.vad)
                    self.memory = self.rt.inference.initial()
                self.activity = time.monotonic()
                if self.cfg.telemetry:
                    LOG.info("voice_turn trace=%s turn=%d event=vad_end reason=%s", self.trace, turn.id, reason)
                self.emit("turn.ended", turn=turn, reason=reason)
                deadline = min(self.expiry, self.activity + self.cfg.stt_deadline)
                try:
                    self.pending.put_nowait((turn, frames, deadline))
                except asyncio.QueueFull:
                    self.processing = None
                    self.dropped += 1
                    self.emit("turn.dropped", turn=turn, code="busy")
                else:
                    self.state(turn, "TRANSCRIBING")

    async def transcribe(self):
        while True:
            turn, frames, deadline = await self.pending.get()
            self.pending.task_done()
            self.current = turn
            self.stt_task = asyncio.create_task(self.dispatch(turn, frames, deadline))
            try:
                await asyncio.shield(self.stt_task)
            except asyncio.CancelledError:
                if not turn.cancelled or self.stopping.is_set():
                    self.stt_task.cancel()
                    await asyncio.gather(self.stt_task, return_exceptions=True)
                    raise
            finally:
                self.current = self.stt_task = None
            self.activity = time.monotonic()
            self.session_state()

    async def dispatch(self, turn, frames, deadline):
        try:
            await asyncio.wait_for(self.authorized(), max(0, deadline - time.monotonic()))
            audio = make_wav(frames)
            frames.clear()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise asyncio.TimeoutError
            self.dispatches += 1
            result = await asyncio.wait_for(self.rt.stt.transcribe(audio, deadline=deadline), remaining)
        except asyncio.TimeoutError:
            self.emit("turn.error", turn=turn, code="stt_timeout")
            return
        except VoiceError as error:
            self.emit("turn.error", turn=turn, code="stt_timeout" if error.code == "timeout" else "stt_unavailable")
            return
        if len(result.text.encode()) > MAX_TRANSCRIPT_BYTES:
            self.emit("turn.error", turn=turn, code="transcript_too_large")
            return
        self.unpublished[turn.id] = turn
        if self.cfg.telemetry:
            LOG.info("voice_stt trace=%s turn=%d elapsed_ms=%d", self.trace, turn.id, getattr(result, "elapsed_ms", 0))
        if self.chat:
            self.emit("turn.transcript", turn=turn, text=result.text, voiceTurnId=turn.voice_id)
            self.chat.submit(turn, result.text)
            return
        self.emit("turn.transcript", turn=turn, text=result.text)
        self.emit("turn.completed", turn=turn)
        if self.identity.ticket_mode != "input" and self.rt.playback and not self.capture and self.pending.empty() and not self.playing:
            self.emit("turn.state", turn=turn, state="PROCESSING")
            self.playing = turn
            self.player = asyncio.create_task(self.play(turn))

    async def speak(self, turn, text, binding):
        async def current_permission():
            await self.authorized()
            return await self.chat.playback_allowed(binding, text) and not turn.cancelled

        started = time.monotonic()
        deadline = min(self.expiry, started + 60)
        outcome = "cancelled"
        audio_bytes = 0
        first_audio = None
        audio_format = "pcm" if self.pcm_playback else "mp3"
        fields = {"segment": 1} if self.segmented_audio else {}

        async def finish_playback():
            if not await current_permission():
                self.cancel(turn, interrupted=True)
                return False
            if not self.segmented_audio:
                return True
            self.audio_sent = 1
            self.pcm_ready = self.pcm_playback
            self.emit("play.segment_ready", turn=turn, segment=1)
            while not self.audio_finished:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise VoiceError("playback_timeout")
                try:
                    await asyncio.wait_for(self.playback_progress.wait(), min(remaining, 1))
                except asyncio.TimeoutError:
                    if not await current_permission():
                        self.cancel(turn, interrupted=True)
                        return False
                self.playback_progress.clear()
            return not turn.cancelled

        try:
            if not await current_permission():
                self.cancel(turn, interrupted=True)
                return
            self.state(turn, "SPEAKING")
            next_check = started + 1
            async with aclosing(self.rt.tts.synthesize(text, audio_format=audio_format, deadline=deadline)) as stream:
                async for chunk in stream:
                    now = time.monotonic()
                    if first_audio is None:
                        first_audio = now
                        if self.pcm_playback:
                            self.audio_sent = 1
                    if now >= next_check:
                        if not await current_permission():
                            self.cancel(turn, interrupted=True)
                            return
                        next_check = now + 1
                    audio_bytes += len(chunk)
                    for offset in range(0, len(chunk), 3072):
                        if turn.cancelled or self.stopping.is_set():
                            return
                        while self.output.qsize() >= MEDIA_MESSAGES // 2:
                            await asyncio.sleep(.01)
                        self.emit("play.audio", turn=turn, format=audio_format, **fields,
                                  data=b64encode(chunk[offset:offset + 3072]).decode("ascii"))
            if await finish_playback():
                outcome = "success"
                self.emit("play.completed", turn=turn)
        except (VoiceError, OSError, asyncio.TimeoutError) as error:
            outcome = error.code if isinstance(error, VoiceError) else type(error).__name__
            try:
                if outcome == "playback_timeout":
                    self.cancel(turn)
                elif self.pcm_playback and audio_bytes:
                    if await finish_playback():
                        self.emit("play.unavailable", turn=turn, code="tts_partial")
                else:
                    self.emit("play.unavailable", turn=turn, code="tts_unavailable")
            except StopSession as error:
                self.stop(error.code)
            except VoiceError:
                self.cancel(turn)
        except StopSession as error:
            self.stop(error.code)
        finally:
            if self.cfg.telemetry:
                LOG.info("voice_tts_end trace=%s turn=%d generation=%d format=%s audio_bytes=%d first_ms=%s outcome=%s total_ms=%d", self.trace,
                         turn.id, turn.generation, audio_format, audio_bytes,
                         None if first_audio is None else round((first_audio - started) * 1000),
                         outcome, (time.monotonic() - started) * 1000)
            if self.playing is turn:
                self.playing = None
                self.activity = time.monotonic()
                if not self.stopping.is_set():
                    self.session_state()

    async def play(self, turn):
        self.state(turn, "SPEAKING")
        try:
            async for chunk in self.rt.playback(turn):
                self.emit("play.mock", turn=turn, data=chunk)
        except StopSession as error:
            self.stop(error.code)
        except Exception:
            self.stop(1011)
        finally:
            if self.playing is turn:
                self.playing = None
                if not self.stopping.is_set():
                    try:
                        self.session_state()
                    except StopSession as error:
                        self.stop(error.code)
