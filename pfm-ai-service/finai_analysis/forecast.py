"""Phase 2.4 obligations and cash forecast; rolling-origin backtest of simple baselines.

balance(t) = liquid + expected income − obligations − expected flexible spending, day by day.
Scheduled items are taken from the schedules; the historical baseline of a category is reduced by its
scheduled monthly equivalent so the same money is not counted twice. No model fitting, no Monte Carlo.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from statistics import median

from .foundation import DAYS_PER_MONTH, MIN_BASELINE_MONTHS, Ledger, month_of
from .health import flow_inputs
from .model import Confidence, DataState, Indicator, Kind, Registry
from .spending import cat_series

HORIZONS = (("eom", None), ("d30", 30), ("d90", 90), ("d180", 180))
MIN_INTERVAL_MONTHS = 6


def _scheduled_monthly(led: Ledger, direction: str) -> dict[str, float]:
    horizon_days = 180
    out: dict[str, float] = {}
    for s in led.schedules:
        if s["transactionType"] == direction and not s.get("overdue"):
            key = str(s.get("categoryId") or "UNCATEGORIZED")
            out[key] = out.get(key, 0.0) + s["amount"]
    return {k: v / (horizon_days / DAYS_PER_MONTH) for k, v in out.items()}


def _income_day(led: Ledger) -> int:
    rows = [r for r in led.rows if r["type"] == "INCOME" and r["kind"] == "REGULAR"
            and month_of(r["date"]) in led.closed]
    if not rows:
        return 1
    rows.sort(key=lambda r: r["date"].day)
    half, acc = sum(r["amount"] for r in rows) / 2, 0.0
    for r in rows:
        acc += r["amount"]
        if acc >= half:
            return r["date"].day
    return rows[-1]["date"].day


def baselines(led: Ledger) -> dict:
    closed = led.closed
    sched_exp, sched_inc = _scheduled_monthly(led, "EXPENSE"), _scheduled_monthly(led, "INCOME")
    flex = 0.0
    # Loan repayments enter the path through the debt schedule; the same money logged as an ordinary
    # "Trả nợ" expense must not also enter as flexible spending.
    skip = led.debt_category_ids() if any(o["direction"] == "EXPENSE" and o["status"] in ("DUE", "OVERDUE")
                                          for o in led.debt_occurrences) else set()
    for cid, cat in led.categories.items():
        if cid in skip:
            continue
        flex += max(0.0, median(cat_series(cat, closed)) - sched_exp.get(cid, 0.0))
    income = 0.0
    for cid, cat in led.income_categories.items():
        income += max(0.0, median(cat_series(cat, closed)) - sched_inc.get(cid, 0.0))
    return {"flexMonthly": flex, "incomeMonthly": income, "incomeDay": _income_day(led),
            "scheduledExpenseMonthly": sum(sched_exp.values()), "scheduledIncomeMonthly": sum(sched_inc.values()),
            "debtCategoryExcluded": bool(skip & set(led.categories))}


def simulate(led: Ledger, start_balance: float, days: int, base: dict | None, extra: list[dict] = ()) -> dict:
    """Daily path for `days` days after today. extra: [{date, amount(+in/−out), label}] for scenarios."""
    today = led.today
    events: dict[date, float] = {}
    labels: list[dict] = []

    def put(day: date, amount: float, label: str) -> None:
        day = max(day, today)
        events[day] = events.get(day, 0.0) + amount
        if abs(amount) >= 1:
            labels.append({"date": day.isoformat(), "amount": round(amount), "label": label})

    end = today + timedelta(days=days)
    for s in led.schedules:
        if s["date"] <= end:
            sign = 1 if s["transactionType"] == "INCOME" else -1
            put(s["date"], sign * s["amount"], f"lịch #{s['scheduleId']}" + (" (quá hạn)" if s.get("overdue") else ""))
    for o in led.debt_occurrences:
        if o["direction"] == "EXPENSE" and o["status"] in ("DUE", "OVERDUE") and o["dueDate"] <= end:
            put(o["dueDate"], -o["amount"], "trả nợ" + (" (quá hạn)" if o["status"] == "OVERDUE" else ""))
    for e in extra:
        put(e["date"], e["amount"], e["label"])
    flex_daily = base["flexMonthly"] / DAYS_PER_MONTH if base else 0.0
    if base and base["incomeMonthly"] > 0:
        received = led.flows[led.current]["income"]
        month_start = date(today.year, today.month, 1)
        cursor = month_start
        while cursor <= end:
            day = min(base["incomeDay"], monthrange(cursor.year, cursor.month)[1])
            pay = date(cursor.year, cursor.month, day)
            if cursor == month_start:
                remaining = max(0.0, base["incomeMonthly"] - received)
                if pay > today and remaining > 0:
                    put(pay, remaining, "thu nhập dự kiến (phần còn lại tháng này)")
            elif pay <= end:
                put(pay, base["incomeMonthly"], "thu nhập dự kiến")
            cursor = date(cursor.year + cursor.month // 12, cursor.month % 12 + 1, 1)
    balance = start_balance + events.get(today, 0.0)
    path, low, low_day, short = [], balance, today, (today if balance < 0 else None)
    for i in range(1, days + 1):
        day = today + timedelta(days=i)
        balance += events.get(day, 0.0) - flex_daily
        path.append((day, balance))
        if balance < low:
            low, low_day = balance, day
        if balance < 0 and short is None:
            short = day
    return {"path": path, "start": start_balance, "min": low, "minDate": low_day, "shortfall": short,
            "events": sorted(labels, key=lambda e: e["date"])}


def add_forecast(reg: Registry, led: Ledger) -> dict | None:
    n = len(led.closed)
    liquid = reg.value("balance.liquid")
    base = baselines(led) if n >= MIN_BASELINE_MONTHS else None
    sim = simulate(led, liquid, 180, base)
    eom = date(led.today.year, led.today.month, monthrange(led.today.year, led.today.month)[1])
    state = DataState.OK if base else DataState.PARTIAL
    cov = {"closedMonths": n}
    if not base:
        cov["missing"] = [f"mức nền thu/chi (cần ≥ {MIN_BASELINE_MONTHS} tháng đã khép lại, có {n})"]
    if reg.get("balance.liquid").state == DataState.PARTIAL:
        state = DataState.PARTIAL
        cov["missing"] = cov.get("missing", []) + reg.get("balance.liquid").coverage["missing"]
    if base:
        reg.add(Indicator("forecast.baseline", Kind.DERIVED, round(base["flexMonthly"]), "VND/month",
                          "Chi linh hoạt dự kiến mỗi tháng (đã trừ phần có lịch)", led.closed_period(),
                          method="Σ_danh mục max(0, trung vị tháng − lịch chi quy theo tháng)",
                          inputs=flow_inputs(led, "consumption") + ("fact.scheduleOccurrences",),
                          details={k: round(v) if isinstance(v, float) else v for k, v in base.items()}))
    conf = Confidence.MEDIUM if n >= 6 else Confidence.LOW
    basis = f"{n} tháng lịch sử đã khép lại; mức nền theo trung vị, không mô hình mùa vụ"
    supported = 30 * max(n, 1)
    interval_ok = n >= MIN_INTERVAL_MONTHS and base is not None
    net = [led.flows[m]["income"] - led.flows[m]["consumption"] for m in led.closed]
    for key, days in HORIZONS:
        horizon_day = eom if days is None else led.today + timedelta(days=days)
        span = (horizon_day - led.today).days
        ident = f"forecast.balance.{key}"
        label = "Số dư thanh khoản dự kiến " + ("cuối tháng" if days is None else f"sau {days} ngày")
        if span > supported:
            reg.add(Indicator(ident, Kind.FORECAST, None, "VND", label, method="lịch + mức nền",
                              inputs=("balance.liquid",), state=DataState.INSUFFICIENT,
                              coverage={"closedMonths": n, "supportedDays": supported},
                              limits=(f"Tầm {span} ngày vượt 30 × số tháng lịch sử ({supported} ngày)",)))
            continue
        window = [b for d, b in sim["path"] if d <= horizon_day] or [sim["start"]]
        end_balance = window[-1]
        low = min([sim["start"], *window])
        low_day = next((d for d, b in sim["path"] if d <= horizon_day and b == low), led.today)
        short = sim["shortfall"] if sim["shortfall"] and sim["shortfall"] <= horizon_day else None
        details = {"horizon": horizon_day.isoformat(), "endBalance": round(end_balance), "minBalance": round(low),
                   "minDate": low_day.isoformat(), "shortfallDate": short.isoformat() if short else None,
                   "mainEvents": [e for e in sim["events"] if e["date"] <= horizon_day.isoformat()][:8]}
        if interval_ok:
            months = span / DAYS_PER_MONTH
            mid = median(net)
            details["historicalRange"] = {"low": round(end_balance + months * (min(net) - mid)),
                                          "high": round(end_balance + months * (max(net) - mid)),
                                          "basis": "tháng ròng thấp nhất/cao nhất lịch sử, không phải xác suất"}
        reg.add(Indicator(ident, Kind.FORECAST, round(end_balance), "VND", label,
                          {"fromDate": led.today.isoformat(), "toDate": horizon_day.isoformat()},
                          method="balance.liquid + thu dự kiến − lịch chi − kỳ trả nợ − chi linh hoạt/ngày",
                          inputs=("balance.liquid", "fact.scheduleOccurrences", "fact.debtOccurrences")
                                 + (("forecast.baseline",) if base else ()),
                          state=state, coverage=cov, confidence=conf, confidence_basis=basis, details=details,
                          limits=("Không gồm góp mục tiêu tự nguyện và khoản cho vay chưa thu",
                                  "Thu nhập không theo lịch đặt vào ngày nhận thường lệ",
                                  "Không phải cam kết; chi tiêu thực tế có thể khác")))
    if sim["shortfall"]:
        reg.add(Indicator("risk.liquidity.shortfall", Kind.RISK, sim["shortfall"].isoformat(), "date",
                          "Ngày số dư thanh khoản dự kiến xuống dưới 0",
                          {"fromDate": led.today.isoformat(), "toDate": (led.today + timedelta(days=180)).isoformat()},
                          method="ngày đầu tiên đường số dư dự kiến < 0", inputs=("forecast.balance.d30",)
                          if reg.ok("forecast.balance.d30") else ("balance.liquid",), priority=1,
                          details={"trigger": "số dư dự kiến < 0", "minBalance": round(sim["min"])}))
    _backtest(reg, led)
    return {"base": base, "sim": sim}


def _rolling(series: list[float], method: str, t: int) -> float | None:
    train = series[:t]
    if method == "naive":
        return train[-1] if train else None
    if method == "movingAverage3":
        return sum(train[-3:]) / 3 if len(train) >= 3 else None
    if method == "historicalMedian":
        return median(train) if train else None
    if method == "seasonalNaive":
        return train[-12] if len(train) >= 12 else None
    return None


def backtest(series: list[float], min_train: int = 2) -> dict:
    """Each forecast uses only series[:t] (no look-ahead). The MASE denominator is the in-sample naive error of
    the whole evaluated series (Hyndman's scale), so it is a normalisation constant, not a forecast input."""
    n = len(series)
    diffs = [abs(series[i] - series[i - 1]) for i in range(1, n)]
    scale = sum(diffs) / len(diffs) if diffs else 0.0
    out = {}
    for method in ("naive", "seasonalNaive", "movingAverage3", "historicalMedian"):
        errors = []
        for t in range(min_train, n):
            guess = _rolling(series, method, t)
            if guess is not None:
                errors.append(abs(series[t] - guess))
        if not errors:
            out[method] = {"origins": 0, "mae": None, "mase": None,
                           "reason": "không đủ dữ liệu huấn luyện" + (" (cần ≥ 13 tháng)" if method == "seasonalNaive" else "")}
            continue
        mae = sum(errors) / len(errors)
        mase = mae / scale if scale > 0 and n >= 3 else None
        out[method] = {"origins": len(errors), "mae": round(mae), "mase": round(mase, 3) if mase is not None else None}
        if mase is None:
            out[method]["maseReason"] = "mẫu số MASE (sai số naive trong mẫu) bằng 0 hoặc quá ít điểm"
    out["scheduleBased"] = {"origins": 0, "mae": None, "mase": None,
                            "reason": "lịch giao dịch chỉ có trạng thái hiện tại, không dựng lại được quá khứ"}
    return out


def _backtest(reg: Registry, led: Ledger) -> None:
    n = len(led.closed)
    for bucket, label in (("consumption", "chi tiêu tháng"), ("income", "thu nhập tháng")):
        if n < 3:
            reg.add(Indicator(f"backtest.{bucket}", Kind.DERIVED, None, "list", f"Kiểm định dự báo {label}",
                              method="rolling-origin, cần ≥ 3 tháng đã khép lại", state=DataState.INSUFFICIENT,
                              coverage={"closedMonths": n}))
            continue
        result = backtest(led.series(bucket))
        ranked = sorted((m for m, r in result.items() if r.get("mae") is not None), key=lambda m: result[m]["mae"])
        reg.add(Indicator(f"backtest.{bucket}", Kind.DERIVED, result, "list", f"Kiểm định dự báo {label} (rolling-origin)",
                          led.closed_period(), method="dự báo 1 tháng tới từ các tháng trước; MAE, MASE (chuẩn hóa theo naive trong mẫu)",
                          inputs=flow_inputs(led, bucket), details={"best": ranked[0] if ranked else None,
                                                                    "series": [round(v) for v in led.series(bucket)]},
                          limits=(f"Chỉ {n} tháng: ít điểm kiểm định, kết luận yếu",) if n < 12 else ()))
