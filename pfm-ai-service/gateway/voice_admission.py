"""Provider-specific admission policies of the shared AI Gateway."""
from __future__ import annotations

import asyncio
import logging
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import uuid4

from gateway.ai_gateway import Credential, GatewayError, StateStore


class VoiceError(RuntimeError):
    """Stable provider failure code. Never stores a raw exception or response."""

    def __init__(self, code: str, status: int | None = None, retry_after: float = 0,
                 remaining: int | None = None, reset_after: float | None = None):
        super().__init__(code)
        self.code, self.status, self.retry_after = code, status, retry_after
        self.remaining, self.reset_after = remaining, reset_after


@dataclass(frozen=True)
class VoiceCapacity:
    rpm: int
    rpd: int
    ash: int
    asd: int
    concurrency: int


@dataclass
class VoiceLease:
    id: str
    credential: Credential
    minute: int
    second: int
    audio_ms: int
    queue_ms: int = 0
    sent: bool = False
    observed_ms: int | None = None
    remaining: int | None = None
    reset_after: float | None = None


class VoiceTelemetry:
    def __init__(self, service, enabled):
        self.events = queue.Queue(maxsize=128)
        self.logger = logging.getLogger(f"uvicorn.error.finora.voice.{service}")
        self.worker = None
        if enabled:
            self.worker = threading.Thread(target=self._write, daemon=True, name=f"finai-{service}-metrics")
            self.worker.start()

    def _write(self):
        for event in iter(self.events.get, None):
            try:
                self.logger.info("voice_provider %s", event)
            except Exception:
                pass

    def emit(self, **values):
        if self.worker is not None:
            try:
                self.events.put_nowait(values)
            except queue.Full:
                pass

    def close(self):
        if self.worker is not None:
            # Shutdown must not block on a full queue or on a logging sink.
            while True:
                try:
                    self.events.put_nowait(None)
                    break
                except queue.Full:
                    try:
                        self.events.get_nowait()
                    except queue.Empty:
                        pass


class VoiceAdmission:
    """One profile, one namespace. Gemini continues using Gateway.generate."""

    def __init__(self, service, namespace, credentials, capacities, store: StateStore,
                 *, concurrency, waiters, queue_timeout, workers, failures, cooldown,
                 telemetry=True, require_initialized=False, dispatch_interval=0):
        self.service, self.namespace, self.store = service, namespace, store
        self.credentials, self.capacities = tuple(credentials), capacities
        self.concurrency, self.waiters, self.queue_timeout = concurrency, waiters, queue_timeout
        self.failures, self.cooldown = failures, cooldown
        self.require_initialized = require_initialized
        self.dispatch_interval = dispatch_interval
        self._local_active = self._waiting = 0
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=f"finai-{service}-state")
        self._ops = asyncio.Semaphore(workers)
        self.metrics = VoiceTelemetry(service, telemetry)

    @property
    def key(self):
        return self.namespace + ":admission"

    async def _update(self, change):
        async with self._ops:
            loop = asyncio.get_running_loop()
            task = loop.run_in_executor(self._executor, self.store.update, self.key, change)
            try:
                return await asyncio.shield(task)
            except asyncio.CancelledError:
                # A synchronous Redis transaction may already have committed.
                result = await task
                if isinstance(result, VoiceLease):
                    await loop.run_in_executor(self._executor, self.store.update, self.key,
                                               lambda state, now: self.finish(state, now, result, None))
                raise
            except GatewayError:
                raise VoiceError("store") from None

    async def initialize_empty_namespace(self):
        """Explicit first-use operation. Never resets existing reservations or quotas."""
        def initialize(state, _):
            if state.get("initialized"):
                return False, False
            if state:
                raise VoiceError("store_uninitialized")
            state["initialized"] = True
            return True, True
        return await self._update(initialize)

    def reserve(self, state, now, audio_ms, lease_seconds, identifier, only=None):
        if self.require_initialized and not state.get("initialized"):
            raise VoiceError("store_uninitialized")
        groups, keys = state.setdefault("groups", {}), state.setdefault("keys", {})
        second, minute = int(now), int(now // 60)
        service_breaker = state.setdefault("breaker", {})
        if service_breaker.get("until", 0) > now:
            return VoiceError("circuit_open"), False
        active_count = 0
        for group in groups.values():
            group["active"] = {k: v for k, v in group["active"].items() if v[0] > now}
            active_count += len(group["active"])
        if active_count >= self.concurrency:
            return VoiceError("busy"), False
        if service_breaker.get("failures", 0) >= self.failures and active_count:
            return VoiceError("busy"), False

        eligible, blocked = [], []
        for credential in self.credentials:
            if only and credential.name != only:
                continue
            group = groups.setdefault(credential.group, {"active": {}, "seconds": {}, "minutes": {}})
            key = keys.setdefault(credential.name, {})
            if key.get("until", 0) > now:
                blocked.append(VoiceError(key["code"], retry_after=key["until"] - now))
                continue
            if group.get("until", 0) > now:
                blocked.append(VoiceError(group["code"], retry_after=group["until"] - now))
                continue
            cap = self.capacities[credential.group]
            remote = group.get("remote_rpd")
            if remote is not None and remote[0] > now and remote[1] <= 0:
                blocked.append(VoiceError("quota", retry_after=remote[0] - now))
                continue
            active = group["active"]
            if len(active) >= cap.concurrency:
                blocked.append(VoiceError("busy"))
                continue
            if self.dispatch_interval and now < group.get("last_reserved", 0) + self.dispatch_interval:
                blocked.append(VoiceError("busy"))
                continue
            seconds = {k: n for k, n in group["seconds"].items() if int(k) >= second - 60}
            minutes = {k: n for k, n in group["minutes"].items() if int(k) >= minute - 1440}
            rpm = sum(seconds.values())
            rpd = sum(n[0] for n in minutes.values())
            ash = sum(n[1] for k, n in minutes.items() if int(k) >= minute - 60)
            asd = sum(n[1] for n in minutes.values())
            if rpm >= cap.rpm or (cap.rpd and rpd >= cap.rpd):
                blocked.append(VoiceError("quota"))
                continue
            if (cap.ash and ash + audio_ms > cap.ash * 1000) or (cap.asd and asd + audio_ms > cap.asd * 1000):
                blocked.append(VoiceError("quota"))
                continue
            pressure = max(rpm / cap.rpm, rpd / cap.rpd if cap.rpd else 0,
                           ash / (cap.ash * 1000) if cap.ash else 0,
                           asd / (cap.asd * 1000) if cap.asd else 0,
                           len(active) / cap.concurrency)
            key_load = sum(v[1] == credential.name for v in active.values())
            score = (pressure, key_load, key.get("error", 0), key.get("last", 0), credential.name)
            eligible.append((score, credential, group, key, seconds, minutes))
        if not eligible:
            busy = next((error for error in blocked if error.code == "busy"), None)
            return busy or min(blocked, key=lambda e: e.retry_after, default=VoiceError("no_credential")), False
        _, credential, group, key, seconds, minutes = min(eligible, key=lambda v: v[0])
        seconds[str(second)] = seconds.get(str(second), 0) + 1
        daily = minutes.setdefault(str(minute), [0, 0])
        daily[0] += 1
        daily[1] += audio_ms
        group.update(seconds=seconds, minutes=minutes)
        if self.dispatch_interval:
            group["last_reserved"] = now
        remote = group.get("remote_rpd")
        if remote is not None and remote[0] > now:
            remote[1] -= 1
        elif remote is not None:
            group.pop("remote_rpd", None)
        group["active"][identifier] = [now + lease_seconds + 5, credential.name]
        state["serial"] = key["last"] = state.get("serial", 0) + 1
        return VoiceLease(identifier, credential, minute, second, audio_ms), True

    def finish(self, state, now, lease, error, observed_ms=None):
        group = state.get("groups", {}).get(lease.credential.group)
        if not group or group["active"].pop(lease.id, None) is None:
            return None, False
        daily = group["minutes"].get(str(lease.minute))
        if not lease.sent:
            second = str(lease.second)
            if second in group["seconds"]:
                group["seconds"][second] -= 1
            if daily is not None:
                daily[0] -= 1
                daily[1] -= lease.audio_ms
            if error is None or error.code != "connect":
                return None, True
        remaining = lease.remaining if error is None else error.remaining
        reset_after = lease.reset_after if error is None else error.reset_after
        if lease.sent and remaining is not None and reset_after is not None:
            # Out-of-order headers only tighten the last known allowance.
            remote = group.get("remote_rpd")
            if remote is not None and remote[0] > now:
                remaining = min(remaining, remote[1])
                reset_after = max(reset_after, remote[0] - now)
            group["remote_rpd"] = [now + reset_after, remaining]
        if daily is not None and observed_ms is not None:
            daily[1] += max(0, observed_ms - lease.audio_ms)
        key = state["keys"][lease.credential.name]
        breaker = state.setdefault("breaker", {})
        if error is None:
            key["error"] = max(0, key.get("error", 0) - 1)
            # Older, in-flight successes cannot undo a more recent circuit open.
            if breaker.get("until", 0) <= now and lease.second >= breaker.get("opened_at", -1):
                breaker.clear()
            return None, True
        key["error"] = min(10, key.get("error", 0) + 1)
        if error.code == "authentication":
            key.update(code=error.code, until=max(key.get("until", 0), now + 300))
        elif error.code in {"rate", "forbidden"}:
            hold = max(1, error.retry_after) if error.code == "rate" else self.cooldown
            if error.remaining == 0 and error.reset_after is not None:
                hold = max(hold, error.reset_after)
            if now + hold >= group.get("until", 0):
                group.update(code=error.code, until=now + hold)
        elif error.code in {"connect", "network", "timeout", "provider", "invalid_response", "partial"}:
            count = breaker.get("failures", 0) + 1
            breaker["failures"] = count
            if count >= self.failures:
                breaker.update(until=max(breaker.get("until", 0), now + self.cooldown), opened_at=now)
        return None, True

    @asynccontextmanager
    async def lease(self, deadline, audio_ms=0, only=None):
        started = time.monotonic()
        if self._local_active + self._waiting >= self.concurrency + self.waiters:
            raise VoiceError("busy")
        self._waiting += 1
        lease = None
        try:
            end = min(deadline, started + self.queue_timeout)
            while True:
                if time.monotonic() >= deadline:
                    raise VoiceError("timeout")
                if self._local_active < self.concurrency:
                    lease_or_error = await self._update(lambda state, now: self.reserve(
                        state, now, audio_ms, max(0, deadline - time.monotonic()), uuid4().hex, only))
                    if isinstance(lease_or_error, VoiceLease):
                        lease = lease_or_error
                        self._local_active += 1
                        break
                    if lease_or_error.code != "busy":
                        raise lease_or_error
                left = end - time.monotonic()
                if left <= 0:
                    raise VoiceError("busy")
                await asyncio.sleep(min(0.04, left))
        except VoiceError as error:
            self.metrics.emit(event="admission_rejected", code=error.code,
                              queue_ms=round((time.monotonic() - started) * 1000))
            raise
        finally:
            self._waiting -= 1

        lease.queue_ms = round((time.monotonic() - started) * 1000)
        if self.service == "tts":
            self.metrics.emit(event="lease_acquired", local_inflight=self._local_active, queue_ms=lease.queue_ms)
        error = None
        try:
            if time.monotonic() >= deadline:
                raise VoiceError("timeout")
            yield lease
        except VoiceError as failure:
            error = failure
            raise
        except (asyncio.CancelledError, GeneratorExit):
            error = VoiceError("cancelled")
            raise
        finally:
            released = False
            try:
                await self._update(lambda state, now: self.finish(
                    state, now, lease, error, lease.observed_ms))
                released = True
            except VoiceError:
                self.metrics.emit(event="lease_release_failed")
            finally:
                self._local_active -= 1
                if self.service == "tts":
                    self.metrics.emit(event="lease_finished", local_inflight=self._local_active, store_completed=released)

    def close(self):
        self.metrics.close()
        self._executor.shutdown(wait=False, cancel_futures=True)
        if self.require_initialized and self.store.client is not None:
            self.store.client.close()
