"""Settings for the two opt-in Voice profiles. Imported lazily from AI Gateway."""
from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

from gateway.ai_gateway import Credential, IDENTIFIER
from gateway.voice_admission import VoiceCapacity, VoiceError

PROMPT_HASH = "4a14cfdebaee922e25d78f90489e28adfcf94ad8dbb2bffe6b4283d33bfe6a20"
MODEL = "whisper-large-v3"


def flag(name, default=False):
    value = os.getenv(name, str(default)).lower()
    if value not in {"true", "false"}:
        raise VoiceError("configuration")
    return value == "true"


def integer(name, default, low, high):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise VoiceError("configuration") from None
    if not low <= value <= high:
        raise VoiceError("configuration")
    return value


@dataclass(frozen=True)
class Profile:
    namespace: str
    concurrency: int
    waiters: int
    queue_timeout: float
    connect_timeout: float
    deadline: float
    attempts: int
    breaker_failures: int
    breaker_cooldown: int
    workers: int
    telemetry: bool


def profile(service):
    name = service.upper()
    prefix = "FINAI_" + name
    namespace = os.getenv(prefix + "_REDIS_NAMESPACE", f"finora:voice:{service}:v1")
    other = "tts" if service == "stt" else "stt"
    reserved = {os.getenv(f"FINAI_{other.upper()}_REDIS_NAMESPACE", f"finora:voice:{other}:v1"),
                os.getenv("AI_GATEWAY_REDIS_NAMESPACE", "finora:gemini:v1")}
    if (not namespace.startswith("finora:voice:") or len(namespace) > 80 or
            any(not IDENTIFIER.fullmatch(segment) for segment in namespace.split(":")) or
            any(namespace == n or namespace.startswith(n + ":") or n.startswith(namespace + ":") for n in reserved)):
        raise VoiceError("configuration")
    return Profile(namespace, integer(prefix + "_MAX_CONCURRENT", 2, 1, 8),
                   integer(prefix + "_MAX_WAITERS", 2, 0, 16),
                   integer(prefix + "_QUEUE_TIMEOUT_MS", 350, 0, 2000) / 1000,
                   integer(prefix + "_CONNECT_TIMEOUT_MS", 3000, 100, 10000) / 1000,
                   integer(prefix + "_DEADLINE_MS", 15000, 100, 30000) / 1000,
                   integer(prefix + "_MAX_ATTEMPTS", 1, 1, 2) if service == "stt" else 1,
                   integer(prefix + "_BREAKER_FAILURES", 3, 1, 10),
                   integer(prefix + "_BREAKER_COOLDOWN_SECONDS", 30, 1, 300),
                   integer("FINAI_VOICE_STATE_WORKERS", 2, 1, 4),
                   flag("FINAI_VOICE_TELEMETRY_ENABLED", True))


def require_enabled(service):
    if not flag("FINAI_VOICE_ENABLED") or not flag(f"FINAI_{service.upper()}_ENABLED"):
        raise VoiceError("disabled")


def stt_credentials():
    try:
        mapping = json.loads(os.getenv("GROQ_STT_KEY_GROUPS") or "{}")
        configured = json.loads(os.getenv("GROQ_STT_QUOTAS") or "{}")
        if not isinstance(mapping, dict) or not isinstance(configured, dict):
            raise ValueError
        aliases = {f"key_{i}": os.getenv(f"GROQ_API_KEY_{i}", "").strip() for i in range(1, 6)}
        if set(mapping) - aliases.keys() or any(not isinstance(g, str) or not IDENTIFIER.fullmatch(g)
                                                for g in mapping.values()):
            raise ValueError
        used = {alias: secret for alias, secret in aliases.items() if secret}
        if not used or not used.keys() <= mapping.keys() or len(set(used.values())) != len(used):
            raise ValueError
        if any(not secret.isascii() or any(ch.isspace() for ch in secret) for secret in used.values()):
            raise ValueError
        groups = {mapping[alias] for alias in used}
        if not groups <= configured.keys():
            raise ValueError
        caps = {}
        for group in groups:
            data = configured[group]
            if (not isinstance(data, dict) or set(data) != {"verified", "rpm", "rpd", "ash", "asd", "concurrency"}
                    or data["verified"] is not True):
                raise ValueError
            limits = {k: v for k, v in data.items() if k != "verified"}
            if any(type(v) is not int or not 0 < v <= 10_000_000 for v in limits.values()):
                raise ValueError
            caps[group] = VoiceCapacity(**limits)
        return [Credential(alias, mapping[alias], secret) for alias, secret in used.items()], caps
    except (ValueError, TypeError, KeyError):
        raise VoiceError("quota_configuration") from None


def stt_prompt():
    try:
        model = os.getenv("FINAI_STT_MODEL", MODEL)
        language = os.getenv("FINAI_STT_LANGUAGE", "vi")
        temperature = float(os.getenv("FINAI_STT_TEMPERATURE", "0"))
        if model != MODEL or language != "vi" or not math.isfinite(temperature) or temperature != 0:
            raise ValueError
        path = Path(os.getenv("FINAI_STT_PROMPT_FILE", "/run/finai/voice/stt-prompt.txt"))
        with path.open("rb") as source:
            value = source.read(4097)
        if hashlib.sha256(value).hexdigest() != PROMPT_HASH:
            raise ValueError
        return value.decode("utf-8")
    except (OSError, ValueError):
        raise VoiceError("prompt_configuration") from None
