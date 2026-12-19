"""Financial Analysis Core (Phase 2). Pure Python: no DB, no network, no Gemini.

Input: the `analysis` section of get_financial_overview, read by Spring under the user's authority and
carried with a READ receipt. Output: a Registry of typed indicators. Nothing here writes anywhere.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import timedelta

from .budget import add_budgets
from .forecast import add_forecast, simulate
from .foundation import DAYS_PER_MONTH, Ledger, add_foundation, build_ledger
from .health import add_health
from .model import DataState, Indicator, Kind, Registry
from .risk import add_risks
from .select import modules_for, select
from .spending import add_spending
from .strategy import add_debt, add_goals, add_saving

ALL = ("health", "spending", "budget", "forecast", "saving", "goals", "debt", "risk")
DEPENDS = {"spending": ("health",), "budget": ("spending",), "forecast": ("health",),
           "saving": ("spending", "forecast"), "goals": ("saving",), "debt": ("saving", "goals"),
           "risk": ("health", "forecast")}
READ_CONTRACT = "finai-evidence-v1"   # same constant as finai_evidence.READ_CONTRACT
SOURCE_CLOSURE = "finai-report-sources-v1"


@dataclass
class AnalysisResult:
    registry: Registry
    ledger: Ledger
    context: dict = field(default_factory=dict)
    timings_ms: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)

    def select(self, intent: str) -> list[dict]:
        return self.registry.to_list(select(self.registry, intent))


def resolve(modules) -> list[str]:
    wanted = set(ALL if modules is None else modules)
    changed = True
    while changed:
        changed = False
        for name in list(wanted):
            for dep in DEPENDS.get(name, ()):
                if dep not in wanted:
                    wanted.add(dep)
                    changed = True
    return [m for m in ALL if m in wanted]


def analyze(analysis: dict, modules=None) -> AnalysisResult:
    t0 = time.perf_counter()
    led = build_ledger(analysis)
    reg = Registry()
    add_foundation(reg, led)
    res = AnalysisResult(reg, led)
    timings = {"foundation": time.perf_counter() - t0}
    plan = resolve(modules)
    classes: dict = {}

    def step(name, fn):
        start = time.perf_counter()
        out = fn()
        timings[name] = time.perf_counter() - start
        return out

    if "health" in plan:
        step("health", lambda: add_health(reg, led))
    if "spending" in plan:
        classes = step("spending", lambda: add_spending(reg, led))
    if "budget" in plan:
        step("budget", lambda: add_budgets(reg, led, classes))
    if "forecast" in plan:
        res.context["forecast"] = step("forecast", lambda: add_forecast(reg, led))
    base = (res.context.get("forecast") or {}).get("base")

    def saving_check(amount: float) -> dict:
        extra = [{"date": led.today + timedelta(days=round((k + 1) * DAYS_PER_MONTH) - 1), "amount": -amount,
                  "label": "tiết kiệm"} for k in range(3)]
        return simulate(led, reg.value("balance.liquid"), 90, base, extra)

    if "saving" in plan:
        res.context["saving"] = step("saving", lambda: add_saving(reg, led, saving_check)) or {}
    saving = res.context.get("saving") or {}
    capacity = saving.get("balanced")
    remainder = 0.0
    if "goals" in plan:
        remainder = step("goals", lambda: add_goals(reg, led, capacity))
        res.context["debtExtra"] = remainder
    if "debt" in plan:
        step("debt", lambda: add_debt(reg, led, remainder, capacity))
    if "risk" in plan:
        step("risk", lambda: add_risks(reg, led))
    _limitations(reg, led)
    res.timings_ms = {k: round(v * 1000, 2) for k, v in timings.items()}
    res.timings_ms["total"] = round((time.perf_counter() - t0) * 1000, 2)
    return res


def _limitations(reg: Registry, led: Ledger) -> None:
    reg.add(Indicator("limit.scope", Kind.LIMITATION, None, "text", "Phạm vi: dữ liệu cá nhân bằng VND",
                      method="theo READ analysis", state=DataState.NOT_PERMITTED,
                      details={"statement": "Không gồm ví con, quỹ/ nghĩa vụ nhóm ngoài phần chia của người dùng"},
                      limits=("Giao dịch ngoại tệ chưa có tỷ giá quy đổi nên không được cộng",
                              "Không có loại giao dịch hoàn tiền riêng: hoàn tiền ghi là thu nhập sẽ làm tăng thu nhập")))
    if led.recent_truncated:
        reg.add(Indicator("limit.recentTruncated", Kind.LIMITATION, None, "text", "Giao dịch gần đây bị cắt bớt",
                          method="recentRows.truncated", state=DataState.PARTIAL,
                          coverage={"missing": ["giao dịch cũ hơn trong cửa sổ 120 ngày"]}))


class EnvelopeError(ValueError):
    pass


def analyze_envelope(envelope: dict, modules=None) -> AnalysisResult:
    """Accept only a receipt-backed get_financial_overview envelope carrying the analysis section."""
    descriptor = envelope.get("evidence") if isinstance(envelope, dict) else None
    if (not isinstance(descriptor, dict) or descriptor.get("version") != READ_CONTRACT
            or descriptor.get("sourceClosure") != SOURCE_CLOSURE or not isinstance(descriptor.get("receipt"), str)):
        raise EnvelopeError("analysis needs a receipt-backed READ envelope")
    if envelope.get("tool") not in (None, "get_financial_overview") or envelope.get("status") not in (None, "SUCCESS"):
        raise EnvelopeError("not a successful get_financial_overview READ")
    analysis = (envelope.get("data") or {}).get("analysis")
    res = analyze(analysis, modules)
    res.provenance = {"receipt": descriptor["receipt"], "observedAt": descriptor.get("observedAt"),
                      "sourceClosure": descriptor.get("sourceClosure")}
    return res


__all__ = ["analyze", "analyze_envelope", "AnalysisResult", "modules_for", "select", "EnvelopeError"]
