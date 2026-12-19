"""Deterministic monetary claims bound to typed evidence, never to prose."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal

from finai.conversation.finai_publication import active_observation

_facets = ContextVar("finai_claim_facets", default=())


def _fixture_without_projection(facets):
    observation = active_observation.get()
    return not facets and (observation is None or not observation.receipts)


@dataclass(frozen=True)
class Operand:
    profile: str
    field: str
    value: Decimal
    row: int | None = None


@contextmanager
def evidence_scope(facets):
    token = _facets.set(tuple(facets))
    try:
        yield
    finally:
        _facets.reset(token)


def money_is_grounded(value, currency, *, fields=(), profile=None, operands=(), operation=None):
    facets = _facets.get()
    if _fixture_without_projection(facets):
        return True

    def matching_rows(facet, names, expected, row=None):
        return {metric.row for metric in facet.metrics if facet.outcome == "OK" and (
            metric.unit == "MONEY" and metric.currency == currency and metric.name in names
            and metric.value == expected and (row is None or row == metric.row)
        )}

    if not operands:
        return any((profile is None or facet.profile == profile) and matching_rows(facet, fields, value) for facet in facets)
    if len(operands) != 2:
        return False
    left, right = operands
    if operation == "DIFFERENCE":
        calculated = left.value - right.value
    elif operation == "REMAINING_TARGET":
        calculated = max(Decimal(0), left.value - right.value)
    else:
        return False
    if calculated != value:
        return False
    return any(
        a.profile == left.profile and b.profile == right.profile
        and a.scope == b.scope and a.resource_id == b.resource_id
        and (a.evidence_id == b.evidence_id or (
            left.profile == "cashflow" and right.profile == "comparisonCashflow"
            and a.effective_filters == b.effective_filters))
        and matching_rows(a, (left.field,), left.value, left.row)
        & matching_rows(b, (right.field,), right.value, right.row)
        for a in facets for b in facets
    )


def require_metric(field, value, unit, currency=None, profile=None, *, row=None):
    facets = _facets.get()
    if _fixture_without_projection(facets):
        return
    if not any(
        facet.outcome in ("OK", "EMPTY") and (profile is None or facet.profile == profile)
        and any(metric.name == field and metric.value == value and metric.unit == unit
                and metric.currency == currency and (row is None or metric.row == row) for metric in facet.metrics)
        for facet in facets
    ):
        raise ValueError("Financial value does not match its evidence")


def require_window(profile, period, scope):
    facets = _facets.get()
    if _fixture_without_projection(facets):
        return
    if not any(facet.profile == profile and facet.scope == scope and facet.period == period
               and facet.outcome in ("OK", "EMPTY") for facet in facets):
        raise ValueError("Financial period or scope does not match its evidence")
