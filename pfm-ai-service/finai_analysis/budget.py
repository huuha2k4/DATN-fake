"""Phase 2.3 budgets: pace, projections that respect fixed costs, overrun history. Simulation only."""
from __future__ import annotations

import math
from datetime import timedelta
from statistics import median

from .foundation import DAYS_PER_MONTH, Ledger, as_date, consumption_rows
from .model import DataState, Indicator, Kind, Registry
from .robust import one_off_flags
from .spending import cat_series

PAID_SHARE = 0.9  # a FIXED item counts as already paid when ≥ 90% of its usual monthly amount is spent


def _item_projection(item: dict, cls: str, base: float | None, elapsed: int, left: int, scale: float,
                     one_off: float = 0.0) -> dict:
    """one_off: spending this period from extreme, non-recurring transactions; it stays in `spent` but is
    not extrapolated over the remaining days."""
    spent, limit = float(item.get("spentAmount") or 0), float(item.get("totalAmount") or 0)
    run_rate = max(spent - one_off, 0.0) / elapsed if elapsed > 0 else 0.0
    linear = spent + run_rate * left
    out = {"categoryId": str(item.get("categoryId")), "name": item.get("name"), "limit": round(limit),
           "spent": round(spent), "class": cls, "linear": round(linear)}
    if cls == "FIXED" and base:
        usual = base * max(1, round(scale))  # a fixed monthly cost repeats per month, not per day
        paid = spent >= PAID_SHARE * usual
        out.update(projected=round(spent if paid else max(spent, usual)), method="FIXED",
                   fixedStatus="đã chi khoản cố định kỳ này" if paid else "khoản cố định chưa phát sinh",
                   pendingFixed=0 if paid else round(max(usual - spent, 0)), dailyRate=0)
    else:
        history = spent + base / DAYS_PER_MONTH * left if base else None
        out.update(projected=round(linear), method="RUN_RATE", dailyRate=round(run_rate), pendingFixed=0,
                   oneOffExcluded=round(one_off))
        if history is not None:
            out["historyBased"] = round(history)
    if base is not None:
        out["personalBaseline"] = round(base * (max(1, round(scale)) if cls == "FIXED" else scale))
    # Room a category is projected to leave unused at the end of the period: the only amount that could be
    # moved to another category's limit without this one running over (a projection, not a promise).
    out["headroom"] = max(0, round(limit - out["projected"])) if limit else 0
    return out


def add_budgets(reg: Registry, led: Ledger, classes: dict) -> None:
    today = led.today
    active = [b for b in led.budgets if as_date(b["startDate"]) <= today <= as_date(b["endDate"])]
    past = [b for b in led.budgets if as_date(b["endDate"]) < today]
    if not led.budgets:
        reg.add(Indicator("limit.noBudget", Kind.LIMITATION, None, "text", "Không có ngân sách trong 6 tháng",
                          state=DataState.NO_DATA, method="analysis.budgets rỗng"))
        return
    reg.add(Indicator("fact.budgets", Kind.FACT, len(led.budgets), "count", "Số ngân sách trong cửa sổ phân tích",
                      led.window, source=("analysis.budgets",),
                      details={"active": len(active), "past": len(past)}))
    closed = led.closed
    rows = consumption_rows(led)
    for b in active:
        start_d, end_d = as_date(b["startDate"]), as_date(b["endDate"])
        one_offs: dict[str, float] = {}
        by_cat: dict[str, list[dict]] = {}
        for r in rows:
            by_cat.setdefault(str(r.get("categoryId")), []).append(r)
        for cid, items_ in by_cat.items():
            for r, flagged in zip(items_, one_off_flags([x["amount"] for x in items_])):
                if flagged and start_d <= r["date"] <= min(end_d, today):
                    one_offs[cid] = one_offs.get(cid, 0.0) + r["amount"]
        start, end = as_date(b["startDate"]), as_date(b["endDate"])
        total_days = (end - start).days + 1
        elapsed = (today - start).days + 1
        left = (end - today).days  # BudgetService.remainingDays (today excluded)
        scale = total_days / DAYS_PER_MONTH
        limit, spent = float(b["totalAmount"] or 0), float(b["spentAmount"] or 0)
        items = []
        for item in b.get("categoryLimits") or ():
            cid = str(item.get("categoryId"))
            cat = led.categories.get(cid)
            base = median(cat_series(cat, closed)) if cat and len(closed) >= 3 else None
            items.append(_item_projection(item, classes.get(cid, "INSUFFICIENT"), base, elapsed, left, scale,
                                          one_offs.get(cid, 0.0)))
        projected = sum(i["projected"] for i in items) if items else spent / elapsed * total_days
        spring_linear = spent / elapsed * total_days  # BudgetService.projectedSpending
        used = 100 * spent / limit if limit else None
        pace = (used / (100 * elapsed / total_days)) if used is not None else None
        variable_rate = sum(i["dailyRate"] for i in items) if items else spent / elapsed
        pending = sum(i["pendingFixed"] for i in items)
        hit = None
        if limit and spent + pending >= limit:
            hit = today
        elif limit and variable_rate > 0:
            days = math.ceil((limit - spent - pending) / variable_rate)
            hit = today + timedelta(days=days) if today + timedelta(days=days) <= end else None
        bid = f"budget.{b['id']}"
        common = {"fromDate": b["startDate"], "toDate": b["endDate"]}
        reg.add(Indicator(f"{bid}.fact", Kind.FACT, round(spent), "VND", f"Đã chi trong ngân sách {b['name']}",
                          common, source=("analysis.budgets",),
                          details={"limit": round(limit), "remaining": round(limit - spent),
                                   "alertLevel": b.get("alertLevel"), "periodType": b.get("periodType")}))
        reg.add(Indicator(f"{bid}.pace", Kind.DERIVED, round(pace, 2) if pace is not None else None, "ratio",
                          f"Chỉ số nhịp chi {b['name']} (1 = đúng nhịp thời gian)", common,
                          method="(spent/limit) / (elapsedDays/totalDays)", inputs=(f"{bid}.fact",),
                          state=DataState.OK if pace is not None else DataState.NO_DATA,
                          details={"usedPercent": round(used, 1) if used is not None else None,
                                   "elapsedPercent": round(100 * elapsed / total_days, 1),
                                   "elapsedDays": elapsed, "totalDays": total_days, "daysRemaining": left}))
        reg.add(Indicator(f"{bid}.projection", Kind.FORECAST, round(projected), "VND",
                          f"Dự kiến chi cuối kỳ {b['name']}", common,
                          method="khoản cố định: max(đã chi, mức cố định thường lệ); khoản khác: đã chi + nhịp chi/ngày "
                                 "× ngày còn lại, nhịp chi không gồm giao dịch lớn một lần",
                          inputs=(f"{bid}.fact", "spend.baseline") if "spend.baseline" in reg else (f"{bid}.fact",),
                          details={"horizon": b["endDate"], "linearReference": round(spring_linear),
                                   "items": items, "limit": round(limit),
                                   "overrun": round(max(projected - limit, 0))},
                          limits=("Giả định nhịp chi các ngày còn lại như từ đầu kỳ",
                                  "Không tuyến tính hóa khoản cố định đã chi đầu kỳ")))
        allowance = (limit - spent) / left if left > 0 else None
        reg.add(Indicator(f"{bid}.dailyAllowance", Kind.DERIVED,
                          round(allowance) if allowance is not None and allowance > 0 else (0 if allowance is not None else None),
                          "VND/day", f"Mức chi mỗi ngày còn lại để không vượt {b['name']}", common,
                          method="(limit − spent) / daysRemaining (như BudgetService.dailyBudgetRemaining)",
                          inputs=(f"{bid}.fact",), state=DataState.OK if allowance is not None else DataState.INSUFFICIENT,
                          details={"pendingFixed": pending}))
        if projected > limit > 0:
            reg.add(Indicator(f"risk.budget.{b['id']}", Kind.RISK, round(projected - limit), "VND",
                              f"Nguy cơ vượt ngân sách {b['name']}", common,
                              method="budget.projection − limit", inputs=(f"{bid}.projection",), priority=2,
                              details={"trigger": "dự kiến cuối kỳ > hạn mức",
                                       "hitDate": hit.isoformat() if hit else None,
                                       "categories": [i["name"] for i in items if i["projected"] > i["limit"]]}))
        _proposal(reg, led, b, items, past, bid, common)
    _overlaps(reg, active)


def _proposal(reg, led, b, items, past, bid, common) -> None:
    rows = []
    for item in items:
        hist = []
        for p in past:
            for x in p.get("categoryLimits") or ():
                if str(x.get("categoryId")) == item["categoryId"]:
                    hist.append({"budget": p["name"], "limit": round(float(x["totalAmount"] or 0)),
                                 "spent": round(float(x["spentAmount"] or 0))})
        over = [h for h in hist if h["spent"] > h["limit"]]
        baseline = item.get("personalBaseline")
        if baseline is None:
            verdict = "INSUFFICIENT"
        elif item["limit"] < 0.95 * baseline and (len(over) * 2 >= len(hist) or item["projected"] > item["limit"]):
            verdict = "LIMIT_BELOW_USUAL"      # the limit sits below what the user steadily spends
        elif item["projected"] > item["limit"]:
            verdict = "SPENDING_ABOVE_USUAL"   # the limit covers the usual level; this period is higher
        else:
            verdict = "WITHIN"
        if verdict == "LIMIT_BELOW_USUAL":
            suggested, reason = baseline, "Mức chi các tháng đã khép thường cao hơn hạn mức hiện tại"
        elif verdict == "SPENDING_ABOVE_USUAL":
            suggested, reason = item["limit"], "Rà soát phần chi tăng kỳ này trước khi nâng hạn mức kỳ sau"
        elif verdict == "INSUFFICIENT":
            suggested, reason = item["limit"], "Giữ tạm làm mốc vì chưa đủ lịch sử chi"
        else:
            suggested, reason = item["limit"], "Mức chi thường lệ và dự kiến kỳ này đều nằm trong hạn mức"
        rows.append({"categoryId": item["categoryId"], "name": item["name"], "limit": item["limit"],
                     "spent": item["spent"],
                     "usedPercent": round(item["spent"] * 100 / item["limit"], 1) if item["limit"] else None,
                     "projected": item["projected"], "personalBaseline": baseline, "pastPeriods": len(hist),
                     "pastOverruns": len(over), "verdict": verdict,
                     "nextOptions": {"keep": item["limit"], "personalBaseline": baseline,
                                     "proposed": suggested, "reason": reason}})
    short = [r for r in rows if r["projected"] > r["limit"]]
    spare = [{"categoryId": i["categoryId"], "name": i["name"], "available": i["limit"] - i["projected"]}
             for i in items if i["categoryId"] in led.categories and i["class"] != "FIXED"
             and led.nature(i["categoryId"]) not in {"OBLIGATION", "PROTECTED"}
             and i["projected"] < i["limit"]]
    spare.sort(key=lambda s: -s["available"])
    reg.add(Indicator(f"{bid}.proposal", Kind.RECOMMENDATION_INPUT, rows, "list",
                      f"Đánh giá hạn mức và phương án kỳ sau cho {b['name']}", common,
                      method="so hạn mức với mức chi cá nhân (trung vị) và lịch sử vượt hạn mức các kỳ trước",
                      inputs=(f"{bid}.projection",),
                      details={"feasibility": ("Mức thường chi lấy từ các tháng đã khép lại có dữ liệu"
                                                if any(r["personalBaseline"] is not None for r in rows)
                                                else "Chưa đủ lịch sử để suy ra mức chi thường lệ; hạn mức giữ nguyên chỉ là mốc tham khảo"),
                               "closedMonths": len(led.closed),
                               "capacity": {"limitTotal": sum(r["limit"] for r in rows)},
                               "rule": "LIMIT_BELOW_USUAL: hạn mức < 95% mức thường chi và vượt ở ≥ 1/2 kỳ trước "
                                       "hoặc dự kiến vượt; SPENDING_ABOVE_USUAL: hạn mức đủ cho mức thường chi nhưng kỳ này cao hơn",
                               "simulationOnly": True,
                               "transfer": {"needed": [{"name": r["name"], "amount": r["projected"] - r["limit"]} for r in short],
                                            "sources": spare[:3],
                                            "rule": "nguồn = danh mục không cố định có dự kiến < hạn mức; tổng hạn mức giữ nguyên"}},
                      limits=("Chỉ mô phỏng, không thay đổi ngân sách",)))


def _overlaps(reg: Registry, active: list[dict]) -> None:
    seen, overlaps = {}, []
    for b in active:
        for item in b.get("categoryLimits") or ():
            cid = str(item.get("categoryId"))
            if cid in seen and seen[cid] != b["name"]:
                overlaps.append({"category": item.get("name"), "budgets": [seen[cid], b["name"]]})
            seen.setdefault(cid, b["name"])
    if overlaps:
        reg.add(Indicator("limit.budgetOverlap", Kind.LIMITATION, overlaps, "list",
                          "Một danh mục nằm trong nhiều ngân sách đang chạy", method="so khớp categoryId giữa các ngân sách",
                          limits=("Không cộng dồn các ngân sách chồng lấn khi đánh giá",)))
