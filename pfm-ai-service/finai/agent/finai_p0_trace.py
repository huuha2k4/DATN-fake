"""Opt-in diagnostic spans for FinAI Chat. Never serialize argument values."""
import json
import logging
import os
import re
import time
from contextvars import ContextVar
from uuid import uuid4

HEADER = "X-FinAI-P0-Trace"
TOOL_HEADER = "X-FinAI-P0-Tool"
_active = ContextVar("finai_p0_trace", default=None)
_log = logging.getLogger("uvicorn.error.finora.finai.p0")
_uuid = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_GATEWAY_OUTCOMES = frozenset(("success", "rate", "busy", "daily", "billing", "timeout",
                              "network", "store", "model", "invalid", "credential", "provider", "other"))
_MAX_DETAIL = 96


class Trace:
    def __init__(self, parent):
        self.id = parent if _uuid.fullmatch(parent or "") else str(uuid4())
        self.count = 0
        self.model_round = None


def begin(parent):
    if os.getenv("FINAI_P0_TRACE") != "true":
        return None
    from gateway.gateway_ops import diagnostic_sink
    return _active.set(Trace(parent)), diagnostic_sink.set(gateway)


def end(token):
    if token is not None:
        from gateway.gateway_ops import diagnostic_sink
        trace_token, sink_token = token
        diagnostic_sink.reset(sink_token)
        _active.reset(trace_token)


def trace_id():
    trace = _active.get()
    return trace.id if trace is not None else None


def set_round(number):
    trace = _active.get()
    if trace is not None:
        trace.model_round = number


def elapsed(started):
    return round((time.monotonic() - started) * 1000, 3)


def event(stage, **metadata):
    # Callers supply only fixed codes, registry names, numeric timings and allowlisted shapes.
    trace = _active.get()
    if trace is None:
        return
    try:
        if stage != "python_request":
            trace.count += 1
            if trace.count > _MAX_DETAIL:
                return
        else:
            metadata["dropped"] = max(0, trace.count - _MAX_DETAIL)
        _log.info("FINAI_P0 %s", json.dumps(dict(version=1, traceId=trace.id, stage=stage, **metadata),
                                           separators=(",", ":")))
    except Exception:
        # Telemetry must not break request handling, including on a bad logging sink.
        pass


def _known_tool(name):
    from finai.agent.action_agent import TOOLS
    return TOOLS.get(name)


def arguments(stage, name, raw, *, model_round=None, ordinal=None, started=None, span=None):
    if _active.get() is None:
        return
    try:
        spec = _known_tool(name)
        if spec is None:
            return
        fields = {}
        unknown = 0
        if type(raw) is dict:
            for field, value in raw.items():
                if field not in spec.args_model.model_fields:
                    unknown += 1
                    continue
                # Only type/presence, even for enum, dates, identifiers, text and amounts.
                fields[field] = {
                    str: "string", bool: "boolean", int: "integer", float: "number",
                    list: "array", dict: "object", type(None): "null",
                }.get(type(value), "other")
        event(stage, tool=spec.name, round=model_round, toolOrdinal=ordinal, toolSpan=span,
              argumentType="object" if type(raw) is dict else "other",
              fields=fields, unknownFields=unknown,
              durationMs=elapsed(started) if started is not None else None)
    except Exception:
        pass


def gateway(payload):
    trace = _active.get()
    if trace is None:
        return
    kind = payload.get("kind")
    if kind not in ("ADMISSION_REJECTED", "PROVIDER_ATTEMPT"):
        return
    outcome = payload.get("outcome")
    attempt = payload.get("attempt")
    # These fields are bounded and redacted before Gateway publishes the event.
    provider = {}
    if kind == "PROVIDER_ATTEMPT":
        provider = {field: payload[field] for field in (
            "callId", "model", "quotaModel", "credential", "group", "endpoint", "status", "fallbackFrom",
            "errorCode", "errorStatus", "errorReason", "providerMessage", "failureClass",
        ) if field in payload}
    event("gateway_admission" if kind == "ADMISSION_REJECTED" else "provider_attempt",
          outcome=outcome if outcome in _GATEWAY_OUTCOMES else "other",
          component="Gateway" if kind == "ADMISSION_REJECTED" else "Gemini",
          round=trace.model_round, attempt=attempt, retry=attempt > 1 if type(attempt) is int else False,
          queueMs=payload.get("queueMs"), admissionMs=payload.get("admissionMs"),
          durationMs=payload.get("providerMs"), inputTokens=payload.get("inputTokens"),
          outputTokens=payload.get("outputTokens"), **provider)
