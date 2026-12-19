"""Typed verifier foundation for Phase 3 (Phase 2 §10). Not wired into the chat pipeline yet.

A claim is structured, not keyword-matched: Phase 3 will produce it from the answer. Each kind has its
own obligations: a FORECAST must be framed as a forecast with its horizon and method, a SCENARIO with
its assumptions, a TREND with the compared periods, a RISK with its trigger, and an amount recommended
above the established capacity needs an explicit assumption. This adds checks; it loosens nothing.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .model import Kind, Registry, VALUE_STATES

NEEDS = {
    Kind.FORECAST: ("horizon", "method"),
    Kind.SCENARIO: ("assumptions",),
    Kind.TREND: ("periods",),
    Kind.RISK: ("trigger",),
    Kind.RECOMMENDATION_INPUT: ("conditions",),
}
FRAMING = {Kind.FACT: {"fact"}, Kind.DERIVED: {"fact", "derived"}, Kind.TREND: {"trend"},
           Kind.FORECAST: {"forecast"}, Kind.SCENARIO: {"scenario"}, Kind.RISK: {"risk"},
           Kind.RECOMMENDATION_INPUT: {"recommendation"}, Kind.ASSUMPTION: {"assumption"},
           Kind.LIMITATION: {"limitation"}}


@dataclass
class Claim:
    indicator: str
    framing: str
    value: float | None = None
    mentions: set[str] = field(default_factory=set)  # horizon, method, assumptions, periods, trigger, conditions, coverage
    amount: float | None = None                       # an amount the answer recommends


def check_registry(reg: Registry) -> list[str]:
    problems = []
    for ind in reg:
        if ind.kind in (Kind.FACT, Kind.LIMITATION, Kind.ASSUMPTION) or ind.state not in VALUE_STATES:
            continue
        if not reg.facts_behind(ind.id):
            problems.append(f"{ind.id}: does not trace back to any FACT")
    return problems


def tolerance(unit: str, value: float) -> float:
    if unit.startswith("VND"):
        return max(0.005 * abs(value), 50_000 if abs(value) >= 1_000_000 else 1_000)
    if unit == "%":
        return 0.5
    return max(0.01 * abs(value), 0.05)


def capacity(reg: Registry, ident: str) -> float | None:
    ind = reg.get(ident)
    if ind is None or ind.value is None:
        return None
    if ident == "rec.saving":
        return max(o["monthly"] for o in ind.value)
    if ident == "rec.spendingOptions":
        return ind.details["capacity"]["totalMonthlySaving"]
    if ident == "debt.strategy":
        return ind.details["capacity"]["extraMonthly"]
    if ident == "goal.plan":
        return ind.details["capacity"]["balancedMonthly"]
    return None


def check_claim(reg: Registry, claim: Claim) -> list[str]:
    ind = reg.get(claim.indicator)
    if ind is None:
        return [f"UNKNOWN_INDICATOR {claim.indicator}"]
    errors = []
    if ind.state not in VALUE_STATES and claim.value is not None:
        errors.append(f"NO_VALUE {ind.id}: state {ind.state.value} must be stated, not given a number")
    if claim.framing not in FRAMING[ind.kind]:
        errors.append(f"FRAMING {ind.id}: {ind.kind.value} presented as {claim.framing}")
    for need in NEEDS.get(ind.kind, ()):
        if need not in claim.mentions:
            errors.append(f"MISSING_{need.upper()} {ind.id}")
    if ind.state.value == "PARTIAL" and "coverage" not in claim.mentions:
        errors.append(f"MISSING_COVERAGE {ind.id}: partial value needs its limitation")
    if claim.value is not None and isinstance(ind.value, (int, float)) and ind.state in VALUE_STATES:
        if abs(claim.value - ind.value) > tolerance(ind.unit, ind.value):
            errors.append(f"VALUE {ind.id}: {claim.value} vs {ind.value}")
    if claim.amount is not None:
        cap = capacity(reg, ind.id)
        if cap is None:
            errors.append(f"NO_CAPACITY {ind.id}: amount recommended without an established capacity")
        elif claim.amount > cap + tolerance("VND", cap) and "assumptions" not in claim.mentions:
            errors.append(f"OVER_CAPACITY {ind.id}: {claim.amount} > {cap} without a stated assumption")
    return errors
