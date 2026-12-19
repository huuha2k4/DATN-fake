"""Typed indicators for the Financial Analysis Core (Phase 2.1).

Pure data structures: no DB, no network, no Gemini. Every indicator says what it is (kind), where its
value comes from (source for a FACT, method + inputs for anything derived), which period and scope it
covers, how complete its inputs were (coverage) and why its confidence is what it is. The Registry
refuses an indicator that does not carry what its kind needs, so the verifier foundation (verify.py)
can rely on these invariants.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Iterable


class Kind(str, Enum):
    FACT = "FACT"
    DERIVED = "DERIVED"
    TREND = "TREND"
    RISK = "RISK"
    FORECAST = "FORECAST"
    ASSUMPTION = "ASSUMPTION"
    SCENARIO = "SCENARIO"
    RECOMMENDATION_INPUT = "RECOMMENDATION_INPUT"
    LIMITATION = "LIMITATION"


class DataState(str, Enum):
    """Why a value is (or is not) there. Never collapse a missing value into 0."""
    OK = "OK"
    PARTIAL = "PARTIAL"              # computed from part of the inputs; the rest is named in coverage
    NO_DATA = "NO_DATA"              # the user has no records of this kind
    NOT_RETRIEVED = "NOT_RETRIEVED"  # the data exists elsewhere but was not part of this READ
    INSUFFICIENT = "INSUFFICIENT"    # records exist but fewer than this method needs
    NOT_PERMITTED = "NOT_PERMITTED"  # outside the authorised scope of this request
    UNRECONCILED = "UNRECONCILED"    # sources disagree and cannot be reconciled from the data


class Confidence(str, Enum):
    """Justified, ordinal confidence. It is never a probability; ``basis`` says why."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


VALUE_STATES = {DataState.OK, DataState.PARTIAL}
UNITS = {"VND", "%", "ratio", "months", "days", "count", "date", "text", "VND/month", "VND/day", "list"}


@dataclass(frozen=True)
class Indicator:
    id: str
    kind: Kind
    value: Any
    unit: str
    label: str
    period: dict | None = None            # {"fromDate", "toDate"} or {"asOf"}; horizons for forecasts
    scope: str = "PERSONAL"
    source: tuple[str, ...] = ()          # payload sections a FACT is read from
    method: str | None = None             # formula / algorithm for non-FACT kinds
    inputs: tuple[str, ...] = ()          # indicator ids this one is computed from
    coverage: dict = field(default_factory=dict)
    confidence: Confidence | None = None
    confidence_basis: str | None = None
    priority: int | None = None           # RISK only: 1 = most urgent (rule table in risk.py)
    limits: tuple[str, ...] = ()          # where the value stops being valid
    state: DataState = DataState.OK
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        out = {"id": self.id, "kind": self.kind.value, "label": self.label, "value": self.value,
               "unit": self.unit, "state": self.state.value, "scope": self.scope}
        for key, value in (("period", self.period), ("source", list(self.source)), ("method", self.method),
                           ("inputs", list(self.inputs)), ("coverage", self.coverage),
                           ("priority", self.priority), ("limits", list(self.limits)), ("details", self.details)):
            if value:
                out[key] = value
        if self.confidence is not None:
            out["confidence"] = {"level": self.confidence.value, "basis": self.confidence_basis}
        return out


class IndicatorError(ValueError):
    pass


def _require(ind: Indicator, ok: bool, what: str) -> None:
    if not ok:
        raise IndicatorError(f"{ind.id} ({ind.kind.value}): {what}")


def validate(ind: Indicator, known: set[str]) -> None:
    """Kind invariants (Phase 2 §10). Raised at registration, so an invalid indicator never exists."""
    _require(ind, bool(ind.id) and bool(ind.label), "id and label are required")
    _require(ind, ind.unit in UNITS, f"unknown unit {ind.unit!r}")
    _require(ind, ind.scope in {"PERSONAL", "GROUP", "CHILD"}, "unknown scope")
    has_value = ind.value is not None
    _require(ind, has_value == (ind.state in VALUE_STATES) or ind.kind == Kind.LIMITATION,
             "a value is present exactly when state is OK/PARTIAL")
    _require(ind, all(name in known for name in ind.inputs), f"unknown inputs {set(ind.inputs) - known}")
    if ind.state == DataState.PARTIAL:
        _require(ind, bool(ind.coverage.get("missing")), "PARTIAL must name what is missing")
    if ind.kind == Kind.FACT:
        _require(ind, bool(ind.source), "FACT needs a source")
        _require(ind, bool(ind.period), "FACT needs a period or asOf")
        _require(ind, not ind.inputs, "FACT has no indicator inputs")
    else:
        _require(ind, ind.kind == Kind.LIMITATION or bool(ind.method), "non-FACT needs a method")
    if ind.kind in {Kind.DERIVED, Kind.TREND, Kind.FORECAST, Kind.RECOMMENDATION_INPUT, Kind.SCENARIO, Kind.RISK}:
        _require(ind, bool(ind.inputs) or ind.state not in VALUE_STATES, "needs input indicators")
    if ind.kind == Kind.TREND and has_value:
        _require(ind, len(ind.details.get("periods", ())) >= 2, "TREND needs the compared periods")
    if ind.kind == Kind.FORECAST and has_value:
        _require(ind, bool(ind.details.get("horizon")) and bool(ind.limits), "FORECAST needs horizon and limits")
    if ind.kind == Kind.SCENARIO:
        _require(ind, "assumptions" in ind.details and "result" in ind.details and "base" in ind.details,
                 "SCENARIO needs base, assumptions and result")
    if ind.kind == Kind.RISK:
        _require(ind, bool(ind.details.get("trigger")) and ind.priority is not None, "RISK needs trigger and priority")
    if ind.kind == Kind.RECOMMENDATION_INPUT and has_value:
        _require(ind, "feasibility" in ind.details and "capacity" in ind.details,
                 "RECOMMENDATION_INPUT needs feasibility and the capacity it was checked against")
    if ind.kind == Kind.ASSUMPTION:
        _require(ind, bool(ind.details.get("statement")), "ASSUMPTION needs its statement")
    if ind.confidence is not None:
        _require(ind, bool(ind.confidence_basis), "confidence needs a basis")


class Registry:
    """Ordered, append-only set of indicators with trace-back to FACTs."""

    def __init__(self) -> None:
        self._items: dict[str, Indicator] = {}

    def add(self, ind: Indicator) -> Indicator:
        if ind.id in self._items:
            raise IndicatorError(f"duplicate indicator {ind.id}")
        validate(ind, set(self._items))
        ind = self._inherit_partial(ind)
        self._items[ind.id] = ind
        return ind

    def _inherit_partial(self, ind: Indicator) -> Indicator:
        """A value computed from a PARTIAL input is itself PARTIAL, carrying what is missing."""
        if ind.state != DataState.OK or ind.kind == Kind.LIMITATION:
            return ind
        missing = []
        for name in ind.inputs:
            source = self._items[name]
            if source.state == DataState.PARTIAL:
                missing.extend(m for m in source.coverage.get("missing", ()) if m not in missing)
        if not missing:
            return ind
        return replace(ind, state=DataState.PARTIAL, coverage={**ind.coverage, "missing": missing})

    def get(self, ident: str) -> Indicator | None:
        return self._items.get(ident)

    def value(self, ident: str) -> Any:
        ind = self._items.get(ident)
        return None if ind is None else ind.value

    def ok(self, ident: str) -> bool:
        ind = self._items.get(ident)
        return ind is not None and ind.state in VALUE_STATES and ind.value is not None

    def __contains__(self, ident: str) -> bool:
        return ident in self._items

    def __iter__(self):
        return iter(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def by_kind(self, kind: Kind) -> list[Indicator]:
        return [ind for ind in self._items.values() if ind.kind == kind]

    def with_prefix(self, *prefixes: str) -> list[Indicator]:
        return [ind for ind in self._items.values() if ind.id.startswith(prefixes)]

    def facts_behind(self, ident: str) -> set[str]:
        """The FACT ids an indicator rests on (transitively). Empty for an unknown id."""
        seen, stack, facts = set(), [ident], set()
        while stack:
            current = stack.pop()
            if current in seen or current not in self._items:
                continue
            seen.add(current)
            ind = self._items[current]
            if ind.kind == Kind.FACT:
                facts.add(current)
            stack.extend(ind.inputs)
        return facts

    def to_list(self, ids: Iterable[str] | None = None) -> list[dict]:
        chosen = self._items.values() if ids is None else (self._items[i] for i in ids if i in self._items)
        return [ind.to_dict() for ind in chosen]
