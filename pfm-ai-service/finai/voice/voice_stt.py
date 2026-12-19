"""Groq Whisper transcription. These methods are internal and have no HTTP routes."""
from __future__ import annotations

import asyncio
import math
import struct
import time
from dataclasses import dataclass

import httpx

from gateway.ai_gateway import voice_gateway
from gateway.voice_admission import VoiceError
from finai.voice.voice_settings import MODEL, integer, profile, require_enabled, stt_prompt

ENDPOINT = "https://api.groq.com/openai/v1/audio/transcriptions"


def wav_duration_ms(audio: bytes, limit_bytes: int, limit_seconds: int) -> int:
    """Validate the RIFF bounds and derive duration from actual PCM frames."""
    if not isinstance(audio, bytes) or not 44 <= len(audio) <= limit_bytes:
        raise VoiceError("invalid_audio")
    if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE" or struct.unpack_from("<I", audio, 4)[0] != len(audio) - 8:
        raise VoiceError("invalid_audio")
    fmt = frames = None
    offset, chunks = 12, 0
    while offset + 8 <= len(audio):
        name, size = struct.unpack_from("<4sI", audio, offset)
        start = offset + 8
        offset = start + size + (size & 1)
        chunks += 1
        if offset > len(audio) or chunks > 64:
            raise VoiceError("invalid_audio")
        if name == b"fmt ":
            if fmt is not None or size < 16:
                raise VoiceError("invalid_audio")
            fmt = struct.unpack_from("<HHIIHH", audio, start)
        elif name == b"data":
            if frames is not None or fmt is None or not size or size % 2:
                raise VoiceError("invalid_audio")
            frames = size // 2
    if offset != len(audio) or fmt != (1, 1, 16000, 32000, 2, 16) or not frames or frames > limit_seconds * 16000:
        raise VoiceError("invalid_audio")
    return (frames * 1000 + 15999) // 16000


def _retry_after(response):
    try:
        value = float(response.headers.get("retry-after", "0"))
        return min(86400, max(0, value)) if math.isfinite(value) else 0
    except ValueError:
        return 0


def request_quota(response):
    """Groq requests headers describe RPD. Do not interpret token headers as audio."""
    import re
    raw = response.headers.get("x-ratelimit-remaining-requests", "")
    remaining = int(raw) if re.fullmatch(r"\d{1,8}", raw) else None
    reset = response.headers.get("x-ratelimit-reset-requests", "")
    parts = re.fullmatch(r"(?:(\d{1,3})h)?(?:(\d{1,4})m)?(?:(\d{1,6}(?:\.\d{1,3})?)s)?", reset)
    seconds = (int(parts[1] or 0) * 3600 + int(parts[2] or 0) * 60 + float(parts[3] or 0)) if parts else None
    return remaining, min(seconds, 86400) if seconds else None


def response_error(response):
    status = response.status_code
    code = {401: "authentication", 403: "forbidden", 429: "rate", 408: "timeout", 504: "timeout"}.get(
        status, "provider" if status >= 500 else "request_rejected")
    remaining, reset = request_quota(response)
    return VoiceError(code, status, _retry_after(response), remaining, reset)


@dataclass(frozen=True)
class Transcription:
    text: str
    audio_ms: int
    provider_audio_ms: int | None
    elapsed_ms: int


class GroqSTT:
    def __init__(self, admission, settings, prompt, client, *, max_bytes, max_seconds, attempt_timeout):
        self.admission, self.settings, self.prompt, self.client = admission, settings, prompt, client
        self.max_bytes, self.max_seconds, self.attempt_timeout = max_bytes, max_seconds, attempt_timeout

    @classmethod
    def from_env(cls):
        require_enabled("stt")
        settings = profile("stt")
        prompt = stt_prompt()
        max_bytes = integer("FINAI_STT_MAX_AUDIO_BYTES", 1048576, 44, 1048576)
        max_seconds = integer("FINAI_STT_MAX_AUDIO_SECONDS", 30, 1, 30)
        attempt_timeout = integer("FINAI_STT_ATTEMPT_TIMEOUT_MS", 12000, 100, 15000) / 1000
        admission = voice_gateway("stt", settings)
        client = httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=0, limits=httpx.Limits(
                max_connections=settings.concurrency, max_keepalive_connections=settings.concurrency)),
            follow_redirects=False, timeout=httpx.Timeout(attempt_timeout, connect=settings.connect_timeout))
        return cls(admission, settings, prompt, client, max_bytes=max_bytes, max_seconds=max_seconds,
                   attempt_timeout=attempt_timeout)

    async def transcribe(self, audio: bytes, *, deadline: float | None = None, only: str | None = None):
        started = time.monotonic()
        deadline = min(deadline if deadline is not None else math.inf, started + self.settings.deadline)
        audio_ms = wav_duration_ms(audio, self.max_bytes, self.max_seconds)
        for attempt in range(1, self.settings.attempts + 1):
            try:
                async with self.admission.lease(deadline, max(audio_ms, 10000), only) as lease:
                    sent = time.monotonic()
                    remaining = min(self.attempt_timeout, deadline - sent)
                    if remaining <= 0:
                        raise VoiceError("timeout")
                    outcome = "success"
                    lease.sent = True
                    try:
                        response = await asyncio.wait_for(self.client.post(
                            ENDPOINT,
                            headers={"Authorization": f"Bearer {lease.credential.secret}"},
                            data={"model": MODEL, "language": "vi", "temperature": "0",
                                  "prompt": self.prompt, "response_format": "verbose_json"},
                            files={"file": ("utterance.wav", audio, "audio/wav")},
                        ), timeout=remaining)
                        if not response.is_success:
                            raise response_error(response)
                        lease.remaining, lease.reset_after = request_quota(response)
                        try:
                            body = response.json()
                            text, duration = body["text"], body.get("duration")
                            if not isinstance(text, str):
                                raise ValueError
                        except (ValueError, TypeError, KeyError, AttributeError):
                            raise VoiceError("invalid_response") from None
                        provider_ms = (math.ceil(duration * 1000)
                                       if type(duration) in (int, float) and 0 < duration <= self.max_seconds else None)
                        lease.observed_ms = provider_ms
                        return Transcription(text, audio_ms, provider_ms, round((time.monotonic() - started) * 1000))
                    except (httpx.ConnectError, httpx.ConnectTimeout):
                        outcome = "connect"
                        lease.sent = False
                        raise VoiceError(outcome) from None
                    except (asyncio.TimeoutError, httpx.TimeoutException):
                        outcome = "timeout"
                        raise VoiceError(outcome) from None
                    except httpx.RequestError:
                        outcome = "network"
                        raise VoiceError(outcome) from None
                    except VoiceError as error:
                        outcome = error.code
                        raise
                    except asyncio.CancelledError:
                        outcome = "cancelled"
                        raise
                    finally:
                        self.admission.metrics.emit(event="attempt", provider="groq", attempt=attempt, code=outcome,
                                                    group=lease.credential.group, alias=lease.credential.name,
                                                    audio_ms=audio_ms, queue_ms=lease.queue_ms,
                                                    provider_ms=round((time.monotonic() - sent) * 1000))
            except VoiceError as error:
                if error.code != "connect" or attempt >= self.settings.attempts:
                    raise

    async def aclose(self):
        try:
            await self.client.aclose()
        finally:
            self.admission.close()
