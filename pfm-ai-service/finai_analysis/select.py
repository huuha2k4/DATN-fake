"""Per-question selection (Phase 3 integration point): compute only the modules an intent needs and hand
Gemini only the indicators that answer it, never the whole registry."""
from __future__ import annotations

from .model import Kind, Registry

MAX_SELECTED = 30

INTENTS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    # intent: (modules, indicator id prefixes)
    "overview": (("health", "spending", "forecast", "risk"),
                 ("health.", "balance.liquid", "balance.recordedTotal", "networth.", "obligations.", "trend.",
                  "forecast.balance.eom", "spend.change.latest")),
    "spending": (("spending", "risk"), ("spend.", "rec.spendingOptions", "trend.consumption", "risk.spending",
                                        "risk.transactions", "health.medianConsumption")),
    "budget": (("spending", "budget"), ("budget.", "risk.budget", "limit.budgetOverlap")),
    "forecast": (("forecast",), ("forecast.", "obligations.", "risk.liquidity", "backtest.", "balance.liquid")),
    "saving": (("saving",), ("rec.saving", "rec.spendingOptions", "health.surplusRate", "health.goalSavingRate",
                             "health.medianIncome")),
    "debt": (("debt",), ("debt.", "risk.debt", "health.debtServiceRatio", "liquid.afterObligations30")),
    "goal": (("goals",), ("goal.", "risk.goals", "rec.saving", "health.goalCoverage")),
    "purchase": (("saving", "risk"), ("scenario.purchase", "balance.liquid", "obligations.due30",
                                      "health.incomeLossRunway", "forecast.balance.d90", "rec.saving")),
    "risk": (("risk", "budget", "debt", "goals"), ("risk.",)),
}


def modules_for(intent: str) -> tuple[str, ...]:
    return INTENTS.get(intent, INTENTS["overview"])[0]


def select(reg: Registry, intent: str) -> list[str]:
    prefixes = INTENTS.get(intent, INTENTS["overview"])[1]
    chosen = [i.id for i in reg if i.id.startswith(prefixes)]
    urgent = [i.id for i in reg.by_kind(Kind.RISK) if (i.priority or 9) <= 2 and i.id not in chosen]
    limits = [i.id for i in reg.by_kind(Kind.LIMITATION) if i.id not in chosen]
    return (chosen + urgent + limits)[:MAX_SELECTED]
