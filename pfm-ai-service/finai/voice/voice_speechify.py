"""Speechify streaming in the existing Voice TTS admission profile."""
import asyncio
import os
import time
from contextlib import AsyncExitStack
from dataclasses import replace

import httpx

from gateway.ai_gateway import voice_gateway
from gateway.voice_admission import VoiceError
from finai.voice.voice_settings import integer, profile, require_enabled

ENDPOINT = "https://api.speechify.ai/v1/audio/stream"
AUDIO_FORMATS = {"mp3": ("audio/mpeg", "mp3_24000_128"), "pcm": ("audio/pcm", "pcm_24000")}


def provider_error(response):
    status = response.status_code
    code = {401: "authentication", 402: "forbidden", 403: "forbidden", 429: "rate",
            408: "timeout", 504: "timeout"}.get(status, "provider" if status >= 500 else "request_rejected")
    retry = response.headers.get("retry-after", "")
    return VoiceError(code, status, retry_after=min(int(retry), 86400) if retry.isascii() and
                      retry.isdigit() and len(retry) <= 6 else 0)


class SpeechifyTTS:
    supports_pcm = True

    def __init__(self, admission, settings, client, *, model, voice, language,
                 max_chars, max_bytes, first_timeout, idle_timeout):
        self.admission = admission
        self.settings = settings
        self.client = client
        self.model, self.voice, self.language = model, voice, language
        self.max_chars, self.max_bytes = max_chars, max_bytes
        self.first_timeout, self.idle_timeout = first_timeout, idle_timeout

    @classmethod
    def from_env(cls):
        require_enabled("tts")
        key = os.getenv("SPEECHIFY_API_KEY", "").strip()
        if not key:
            raise VoiceError("configuration")
        settings = profile("tts")
        settings = replace(settings, namespace=settings.namespace + ":speechify",
                           concurrency=min(settings.concurrency, 3), queue_timeout=max(settings.queue_timeout, 1.1))
        max_chars = integer("SPEECHIFY_TTS_MAX_TEXT_CHARS", 1800, 1, 4000)
        max_bytes = integer("SPEECHIFY_TTS_MAX_AUDIO_BYTES", 2880000, 4096, 2880000)
        first_timeout = integer("FINAI_TTS_FIRST_AUDIO_TIMEOUT_MS", 6000, 100, 15000) / 1000
        idle_timeout = integer("FINAI_TTS_IDLE_TIMEOUT_MS", 4000, 100, 15000) / 1000
        admission = voice_gateway("tts", settings, speechify_key=key)
        limits = httpx.Limits(max_connections=settings.concurrency, max_keepalive_connections=settings.concurrency)
        client = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(retries=0, limits=limits),
                                   follow_redirects=False, trust_env=False,
                                   timeout=httpx.Timeout(idle_timeout, connect=settings.connect_timeout))
        return cls(admission, settings, client, model="simba-3.5", voice="an-nhien", language="vi-VN",
                   max_chars=max_chars, max_bytes=max_bytes, first_timeout=first_timeout, idle_timeout=idle_timeout)

    async def synthesize(self, text, *, deadline=None, audio_format="mp3"):
        if not isinstance(text, str) or not text.strip() or len(text) > self.max_chars:
            raise VoiceError("invalid_text")
        if audio_format not in AUDIO_FORMATS:
            raise VoiceError("invalid_response")
        accept, output = AUDIO_FORMATS[audio_format]
        started = time.monotonic()
        deadline = min(started + self.settings.deadline, deadline if deadline is not None else float("inf"))
        async with self.admission.lease(deadline) as lease:
            first = status = None
            total = 0
            carry = b""
            outcome = "success"
            sent = time.monotonic()
            try:
                async with AsyncExitStack() as stack:
                    lease.sent = True
                    response = await asyncio.wait_for(stack.enter_async_context(self.client.stream(
                        "POST", ENDPOINT,
                        headers={"Authorization": "Bearer " + lease.credential.secret, "Accept": accept,
                                 "Accept-Encoding": "identity"},
                        json={"input": text, "model": self.model, "voice_id": self.voice,
                              "language": self.language, "output_format": output})),
                        timeout=max(0, min(deadline - sent, self.first_timeout)))
                    status = response.status_code
                    if status != 200:
                        raise provider_error(response)
                    mime, *parameters = response.headers.get("content-type", "").lower().split(";")
                    options = dict(value.strip().split("=", 1) for value in parameters if "=" in value)
                    if (mime.strip() not in ({"audio/l16", "audio/pcm"} if audio_format == "pcm" else {accept})
                            or options.get("rate", "24000") != "24000" or options.get("channels", "1") != "1"):
                        raise VoiceError("invalid_response", status)
                    stream = response.aiter_bytes()
                    while True:
                        now = time.monotonic()
                        boundary = sent + self.first_timeout if first is None else now + self.idle_timeout
                        try:
                            chunk = await asyncio.wait_for(anext(stream), max(0, min(deadline, boundary) - now))
                        except StopAsyncIteration:
                            break
                        if not chunk:
                            continue
                        limit = self.max_bytes if audio_format == "pcm" else min(self.max_bytes, 1048576)
                        if total + len(chunk) > limit:
                            raise VoiceError("partial" if first is not None else "output_limit", status)
                        total += len(chunk)
                        if first is None:
                            first = time.monotonic()
                        if audio_format == "pcm":
                            data = carry + chunk
                            offset = len(data) - len(data) % 2
                            chunk, carry = data[:offset], data[offset:]
                        if chunk:
                            yield chunk
                    length = response.headers.get("content-length")
                    if not total or carry or (length is not None and length != str(total)):
                        raise VoiceError("partial" if total else "invalid_response", status)
            except (asyncio.CancelledError, GeneratorExit):
                outcome = "cancelled"
                raise
            except VoiceError as error:
                outcome = error.code
                raise
            except (httpx.HTTPError, asyncio.TimeoutError) as error:
                outcome = ("partial" if first is not None else "timeout"
                           if isinstance(error, (httpx.TimeoutException, asyncio.TimeoutError)) else "network")
                raise VoiceError(outcome, status) from None
            finally:
                self.admission.metrics.emit(event="stream", provider="speechify", format=audio_format, voice=self.voice,
                                            code=outcome, completed=outcome == "success", audio_bytes=total,
                                            http_status=status, queue_ms=lease.queue_ms,
                                            first_audio_ms=None if first is None else round((first - started) * 1000),
                                            provider_first_audio_ms=None if first is None else round((first - sent) * 1000),
                                            total_ms=round((time.monotonic() - started) * 1000))

    async def aclose(self):
        try:
            await self.client.aclose()
        finally:
            self.admission.close()
