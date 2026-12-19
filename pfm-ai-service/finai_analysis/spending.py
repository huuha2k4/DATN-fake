"""Phase 2.2 spending analysis: arithmetic causes only, personal baselines, no psychology."""
from __future__ import annotations

from statistics import median

from .foundation import Ledger, add_months, consumption_rows, month_of, months_confidence
from .health import flow_inputs
from .model import DataState, Indicator, Kind, Registry
from .robust import cv

MIN_BASELINE_MONTHS = 3
# Classification rule (definition, documented): present in every closed month and
# CV ≤ 0.05 with ≤ 2 payments a month → FIXED; CV ≤ 0.25 → SEMI_FIXED; else VARIABLE.
FIXED_CV, SEMI_CV, FIXED_MAX_COUNT = 0.05, 0.25, 2


def cat_series(cat: dict, months: list[str]) -> list[float]:
    return [cat["months"].get(m, {}).get("amount", 0.0) for m in months]


def cat_counts(cat: dict, months: list[str]) -> list[int]:
    return [cat["months"].get(m, {}).get("count", 0) for m in months]


def classify(cat: dict, months: list[str]) -> tuple[str, float | None]:
    if len(months) < MIN_BASELINE_MONTHS:
        return "INSUFFICIENT", None
    amounts, counts = cat_series(cat, months), cat_counts(cat, months)
    variation = cv(amounts)
    if min(amounts) <= 0 or variation is None:
        return "VARIABLE", variation
    if variation <= FIXED_CV and median(counts) <= FIXED_MAX_COUNT:
        return "FIXED", variation
    return ("SEMI_FIXED" if variation <= SEMI_CV else "VARIABLE"), variation


def add_spending(reg: Registry, led: Ledger) -> dict:
    """Returns {categoryId: classification} for budget/forecast reuse."""
    closed, n = led.closed, len(led.closed)
    classes = {cid: classify(cat, closed)[0] for cid, cat in led.categories.items()}
    if n < 2:
        reg.add(Indicator("spend.change.latest", Kind.TREND, None, "VND", "Thay đổi chi tiêu tháng gần nhất",
                          method="so sánh 2 tháng đã khép lại", state=DataState.INSUFFICIENT,
                          coverage={"closedMonths": n}))
    else:
        _latest_change(reg, led)
    _same_period(reg, led)
    _categories(reg, led, classes)
    return classes


def _latest_change(reg: Registry, led: Ledger) -> None:
    last, prev = led.closed[-1], led.closed[-2]
    total_delta = led.flows[last]["consumption"] - led.flows[prev]["consumption"]
    parts = []
    for cid, cat in led.categories.items():
        a1, a0 = (cat["months"].get(m, {"amount": 0.0, "count": 0}) for m in (last, prev))
        delta = a1["amount"] - a0["amount"]
        if abs(delta) < 1:
            continue
        item = {"categoryId": cid, "name": cat["name"], "delta": round(delta),
                "from": round(a0["amount"]), "to": round(a1["amount"]), "countFrom": a0["count"], "countTo": a1["count"]}
        if a0["count"] and a1["count"]:
            avg0, avg1 = a0["amount"] / a0["count"], a1["amount"] / a1["count"]
            # Exact split: Δ = (n1 − n0)·avg0 + n1·(avg1 − avg0)
            item["frequencyEffect"] = round((a1["count"] - a0["count"]) * avg0)
            item["valueEffect"] = round(a1["count"] * (avg1 - avg0))
        else:
            item["frequencyEffect"], item["valueEffect"] = round(delta), 0
            item["note"] = "danh mục mới phát sinh" if not a0["count"] else "danh mục không còn phát sinh"
        parts.append(item)
    parts.sort(key=lambda i: -abs(i["delta"]))
    residual = round(total_delta - sum(p["delta"] for p in parts))
    conf, basis = months_confidence(2, 2)
    reg.add(Indicator("spend.change.latest", Kind.TREND, round(total_delta), "VND",
                      f"Thay đổi chi tiêu {last} so với {prev}",
                      {"fromDate": led.month_period(prev)["fromDate"], "toDate": led.month_period(last)["toDate"]},
                      method="Δ tổng = Σ Δ danh mục; Δ danh mục = (n1 − n0)·bq0 + n1·(bq1 − bq0)",
                      inputs=(f"flow.consumption.{last}", f"flow.consumption.{prev}"),
                      confidence=conf, confidence_basis=basis,
                      details={"periods": [prev, last], "byCategory": parts[:10], "residual": residual,
                               "categoriesChanged": len(parts)},
                      limits=("Nguyên nhân số học (số lần × giá trị), không suy ra lý do tâm lý",)))


def _same_period(reg: Registry, led: Ledger) -> None:
    """Month-to-date of the open month vs the same days of earlier months fully inside the recent window."""
    rows = consumption_rows(led)
    day = led.today.day
    covered = []
    for k in (1, 2, 3):
        m = add_months(led.current, -k)
        first = f"{m}-01"
        if led.month_state.get(m) == "CLOSED" and led.recent[0].isoformat() <= first and not led.recent_truncated:
            covered.append(m)
    current = sum(r["amount"] for r in rows if month_of(r["date"]) == led.current)
    if not covered:
        reg.add(Indicator("spend.monthToDate", Kind.TREND, None, "VND", "Chi tiêu từ đầu tháng so với cùng kỳ",
                          method="cùng số ngày của các tháng trước", state=DataState.INSUFFICIENT,
                          coverage={"recentWindow": led.recent[0].isoformat(), "truncated": led.recent_truncated}))
        return
    earlier = {m: sum(r["amount"] for r in rows if month_of(r["date"]) == m and r["date"].day <= day) for m in covered}
    ref = sum(earlier.values()) / len(earlier)
    reg.add(Indicator("spend.monthToDate", Kind.TREND, round(current), "VND",
                      f"Chi tiêu 1–{day} tháng này (so với trung bình cùng kỳ {len(covered)} tháng trước)",
                      {"fromDate": f"{led.current}-01", "toDate": led.today.isoformat()},
                      method="Σ chi tiêu ngày 1..D tháng này vs trung bình Σ ngày 1..D các tháng trước",
                      inputs=(f"flow.consumption.{led.current}",) + tuple(f"flow.consumption.{m}" for m in covered),
                      details={"periods": [*reversed(covered), led.current], "sameDays": day,
                               "earlier": {m: round(v) for m, v in earlier.items()}, "earlierAverage": round(ref),
                               "delta": round(current - ref)},
                      limits=("Chỉ so ngày 1..D; khoản cố định đầu tháng làm lệch nửa đầu tháng",)))


def _categories(reg: Registry, led: Ledger, classes: dict) -> None:
    closed, n = led.closed, len(led.closed)
    if n < MIN_BASELINE_MONTHS:
        reg.add(Indicator("spend.baseline", Kind.DERIVED, None, "list", "Mức chi cá nhân theo danh mục",
                          method=f"trung vị, cần ≥ {MIN_BASELINE_MONTHS} tháng đã khép lại", state=DataState.INSUFFICIENT,
                          coverage={"closedMonths": n}))
        return
    conf, basis = months_confidence(n, MIN_BASELINE_MONTHS)
    last, before = closed[-1], closed[:-1]
    rows, increased, options = [], [], []
    for cid, cat in sorted(led.categories.items(), key=lambda kv: -sum(cat_series(kv[1], closed))):
        series, counts = cat_series(cat, closed), cat_counts(cat, closed)
        base = median(series)
        base_prev = median(cat_series(cat, before)) if len(before) >= 2 else None
        latest = series[-1]
        nature = led.nature(cid)
        entry = {"categoryId": cid, "name": cat["name"], "essential": cat.get("essential"), "nature": nature,
                 "class": classes[cid], "baseline": round(base), "latest": round(latest),
                 "avgCount": round(sum(counts) / n, 1),
                 "avgValue": round(sum(series) / sum(counts)) if sum(counts) else None,
                 "share": round(100 * latest / led.flows[last]["consumption"], 1) if led.flows[last]["consumption"] else None,
                 # Phase 4.1: each of the last three closed months, so "3 tháng qua" is answered month by month.
                 "recent": [{"month": m, "spent": round(v)} for m, v in zip(closed[-3:], series[-3:])]}
        rows.append(entry)
        if base_prev is not None and latest > base_prev:
            increased.append({"categoryId": cid, "name": cat["name"], "latest": round(latest),
                              "previousBaseline": round(base_prev), "delta": round(latest - base_prev)})
        if classes[cid] in ("VARIABLE", "SEMI_FIXED") and latest > base and base > 0 and nature in (
                "DISCRETIONARY", "ESSENTIAL"):
            saving = latest - base
            achieved = sum(1 for v in series if v <= base)
            options.append({"categoryId": cid, "name": cat["name"], "essential": cat.get("essential"), "nature": nature,
                            "from": round(latest), "to": round(base), "monthlySaving": round(saving),
                            "impact": {"3": round(3 * saving), "6": round(6 * saving), "12": round(12 * saving)},
                            "basis": f"trung vị cá nhân {n} tháng; đã chi ≤ mức này trong {achieved}/{n} tháng",
                            "achievedMonths": achieved})
    reg.add(Indicator("spend.baseline", Kind.DERIVED, rows[:15], "list", "Mức chi cá nhân theo danh mục",
                      led.closed_period(), method="trung vị theo tháng đã khép lại; tháng không phát sinh tính 0",
                      inputs=flow_inputs(led, "consumption"), confidence=conf, confidence_basis=basis,
                      details={"categories": len(rows), "classRule": "FIXED: đủ mọi tháng, CV ≤ 0,05, ≤ 2 lần/tháng; "
                                                                      "SEMI_FIXED: CV ≤ 0,25; còn lại VARIABLE"},
                      limits=("Tỷ trọng cao không có nghĩa là chi quá mức",)))
    increased.sort(key=lambda i: -i["delta"])
    if len(before) >= 2:
        reg.add(Indicator("spend.increasedCategories", Kind.TREND, increased[:8], "list",
                          f"Danh mục chi {last} cao hơn mức trung vị các tháng trước",
                          led.closed_period(), method="latest > median(các tháng đã khép lại trước đó)",
                          inputs=flow_inputs(led, "consumption"), confidence=conf, confidence_basis=basis,
                          details={"periods": [before[0], before[-1], last]}))
    # Discretionary categories first; essential ones only for the rise above the user's own median.
    options.sort(key=lambda o: (o["nature"] != "DISCRETIONARY", -o["monthlySaving"]))
    kept_out = sorted({e["name"] for e in rows if e["nature"] in ("OBLIGATION", "PROTECTED")})
    capacity = sum(o["monthlySaving"] for o in options)
    reg.add(Indicator("rec.spendingOptions", Kind.RECOMMENDATION_INPUT, options[:6], "list",
                      "Phương án đưa danh mục chi linh hoạt về mức cá nhân thường đạt", led.closed_period(),
                      method="tháng gần nhất − trung vị cá nhân (chỉ danh mục VARIABLE/SEMI_FIXED đang cao hơn trung vị, "
                             "không gồm nghĩa vụ bắt buộc và chi sức khỏe)",
                      inputs=("spend.baseline",), confidence=conf, confidence_basis=basis,
                      details={"feasibility": "mỗi mức đích là mức người dùng đã đạt trong ít nhất một nửa số tháng",
                               "capacity": {"totalMonthlySaving": round(capacity)},
                               "excludedObligations": kept_out,
                               "conditions": "giữ nguyên các khoản khác; danh mục thiết yếu chỉ điều chỉnh phần tăng "
                                             "không bắt buộc"},
                      limits=("Không áp tỷ lệ cắt cố định", "Không suy ra nguyên nhân tâm lý",
                              "Không đề xuất cắt nghĩa vụ bắt buộc (nhà ở, điện nước, học phí, bảo hiểm, trả nợ, "
                              "khoản có lịch chi) và chi sức khỏe")))
