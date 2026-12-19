"""Authorized analytic inputs and output contract for the existing Advisor turn."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import re

from finai.conversation.finai_intent_context import fold
from finai.security.finai_evidence import at
from finai.security.finai_read_safety import safe_label


_OVERVIEW = re.compile(
    r"\b(?:danh gia|tinh hinh|suc khoe|buc tranh|on khong|nhu the nao|ra sao|on chua)\b"
)
_HABITS = re.compile(r"\b(?:thoi quen|co van de gi|chi co hop ly|chi tieu co hop ly|chi tieu co on|dang tieu the nao)\b")
_TREND = re.compile(r"\b(?:xu huong|cai thien|chi tieu nhieu hon|tieu nhieu hon|tieu it hon|chi nhieu hon|chi it hon|"
                    r"bien dong|tang hay giam)\b")
_FOLLOW_UP = re.compile(r"^(?:the |vay |roi )?(?:(?:toi|minh|tui) )?(?:con |thi sao|nen bat dau|nen dieu chinh|tai sao|vi sao|giai thich them|cu the hon)\b")


_BUDGET_TOPIC = re.compile(r"\b(?:ngan sach|han muc)\b")
_BUDGET_EVALUATION = re.compile(r"\b(?:the nao|ra sao|nhu nao|on khong|on chua|co on|danh gia|tinh hinh)\b")


def topic(question, history=()):
    """The Advisor topic of a turn already routed to Advisor. Routing itself
    keeps using purpose(): a budget lookup ("Ngân sách nào đang vượt?") stays READ."""
    if _BUDGET_TOPIC.search(fold(question)) and _BUDGET_EVALUATION.search(fold(question)):
        # "Ngân sách tháng này thế nào?": the user's budgets, not the month's cashflow.
        return "budget"
    return purpose(question, history)


def purpose(question, history=()):
    words = fold(question)
    if _TREND.search(words) and re.search(r"\b(?:tieu|chi|tai chinh|thang|tuan|dong tien)\b", words):
        return "trend"
    if _HABITS.search(words) and re.search(r"\b(?:chi|tieu|tai chinh)\b", words):
        return "habits"
    if _OVERVIEW.search(words) and re.search(r"\b(?:tai chinh|dong tien)\b", words):
        if re.search(r"\b(?:hien tai|hien nay|cua toi|cua minh|cua tui|thang nay)\b", words):
            return "overview"
    if not _FOLLOW_UP.search(words) or not history:
        return None
    # Follow only the most recent user turn. The history supplies intent,
    # never amounts, period evidence or a tool authorization.
    for previous in reversed(history[-6:]):
        if previous.get("role") == "user":
            prior = str(previous.get("content", ""))
            if result := purpose(prior):
                return result
            if not _FOLLOW_UP.search(fold(prior)):
                break
    return None


def _decimal(value):
    try:
        parsed = Decimal(str(value))
        return parsed if parsed.is_finite() else None
    except (ValueError, InvalidOperation):
        return None


def _month_before(first):
    return (first - timedelta(days=1)).replace(day=1)


def request_window(intent, today, current_start, comparison_end, explicit=None):
    if explicit:
        return tuple(date.fromisoformat(value) for value in explicit)
    if intent == "trend":
        first = current_start
        for _ in range(3):
            first = _month_before(first)
        return first, today
    return (current_start, today if intent in {"overview", "habits", "budget"} else today.replace(day=comparison_end.day))


def _authorized(facets, name):
    return next((f for f in facets if f.profile == name and f.authorization_receipt
                 and f.scope == "PRINCIPAL" and f.outcome == "OK" and not f.resource_id), None)


_BUDGET_ALERTS = {"WARNING": "sắp hết hạn mức", "CRITICAL": "đã vượt hạn mức"}


def build_metrics(data, facets, intent, budget_plans, scenarios):
    """Only publish derived amounts from this turn's authorized READ."""
    metrics = {}

    def metric(key, title, value, unit="VND", period=None, scope="PERSONAL_RECOGNIZED", count=None):
        number = _decimal(value)
        if number is not None:
            metrics[key] = {"label": title, "value": number, "unit": unit, "period": period,
                            "scope": scope, "coverage": "RECORDED", "sampleCount": count}

    snapshot = data.get("snapshot")
    if not _authorized(facets, "snapshot") or not isinstance(snapshot, dict) or snapshot.get("currency") != "VND":
        return metrics
    if snapshot.get("scope") != "PERSONAL_RECOGNIZED":
        return metrics
    current = at(snapshot, "cashflow.currentMonth") or {}
    closed = at(snapshot, "cashflow.last3CompleteMonths") or {}
    requested = at(snapshot, "cashflow.requested") or {}
    comparison = at(snapshot, "cashflow.comparison") or {}
    focus = _authorized(facets, "cashflow")
    period = focus.period if focus else None
    current_window = at(current, "window") or {}
    current_period = (current_window.get("fromDate"), current_window.get("toDate"))
    closed_window = at(closed, "window") or {}
    trend_period = (closed_window.get("fromDate"), current_window.get("toDate"))
    def window(flow):
        return (at(flow, "window.fromDate"), at(flow, "window.toDate"))

    def totals(prefix, label, flow, window):
        count = (flow.get("incomeCount") or 0) + (flow.get("expenseCount") or 0)
        if count:
            for key, name in (("income", "Thu ghi nhận"), ("expense", "Chi ghi nhận"), ("net", "Chênh lệch thu chi")):
                metric(prefix + "." + key, f"{name} {label}", flow.get(key), period=window, count=count)

    if requested and window(requested) != current_period:
        totals("requested", "kỳ được hỏi", requested, window(requested))
    if not requested or window(requested) == current_period or (
            intent == "trend" and window(requested)[1] == current_period[1]):
        totals("current", "tháng hiện tại", current, current_period)
        current_income = _decimal(current.get("income"))
        current_net = _decimal(current.get("net"))
        if current.get("incomeCount") and current_income and current_income > 0 and current_net is not None:
            metric("current.surplusRate", "Tỷ lệ chênh lệch thu chi ghi nhận đến ngày chốt",
                   current_net * 100 / current_income, "%", current_period)
    if intent == "allocation_rule":
        selected = requested or current
        if selected.get("incomeCount") and (income_amount := _decimal(selected.get("income"))) is not None:
            for rate, label in ((50, "Nhu cầu thiết yếu"), (30, "Chi linh hoạt"), (20, "Mục tiêu tài chính")):
                metric(f"allocation.{rate}", f"Phân bổ tham khảo {rate}% cho {label}",
                       income_amount * rate / 100, period=window(selected), scope="HYPOTHETICAL")
    if intent == "trend":
        totals("closed", "ba tháng đã đóng", closed, (closed_window.get("fromDate"), closed_window.get("toDate")))
    if intent in {"trend", "overview"}:
        compare_period = window(comparison)
        if (all((*current_period, *compare_period)) and (not requested or window(requested)[1] == current_period[1])
                and current.get("expenseCount") and comparison.get("expenseCount")):
            current_days = (date.fromisoformat(current_period[1]) - date.fromisoformat(current_period[0])).days + 1
            previous_days = (date.fromisoformat(compare_period[1]) - date.fromisoformat(compare_period[0])).days + 1
            current_expense, previous_expense = (_decimal(record.get("expense")) for record in (current, comparison))
            if current_expense is not None and previous_expense is not None:
                bench = (compare_period, current_period)
                if current_days == previous_days:
                    totals("previous", "tháng trước cùng số ngày", comparison, compare_period)
                    metric("change.expense", "Thay đổi chi so với cùng kỳ", current_expense - previous_expense, period=bench)
                    if previous_expense > 0:
                        metric("change.share", "Tỷ lệ thay đổi chi so với cùng kỳ",
                               (current_expense - previous_expense) * 100 / previous_expense, "%", bench)
                elif intent == "trend":
                    metric("current.daily", "Chi bình quân ngày kỳ hiện tại", current_expense / current_days, period=current_period)
                    metric("previous.daily", "Chi bình quân ngày kỳ so sánh", previous_expense / previous_days, period=compare_period)

    flow = data.get("cashflow") or {}
    summary = flow.get("summary") or {}
    income, expense = (_decimal(summary.get(key)) for key in ("totalIncome", "totalExpense"))
    # The existing overview aggregate is not currency-filtered. Use its
    # breakdown only when both sides reconcile to the VND snapshot.
    reconciled = False
    if period == window(requested) and period and all(period):
        reconciled = (income, expense) == (_decimal(requested.get("income")), _decimal(requested.get("expense")))
    elif period == current_period and all(current_period):
        reconciled = (income, expense) == (_decimal(current.get("income")), _decimal(current.get("expense")))
    if period == trend_period and all(trend_period):
        amounts = [_decimal(record.get(key)) for key in ("income", "expense") for record in (closed, current)]
        if all(value is not None for value in amounts):
            reconciled = (income, expense) == (amounts[0] + amounts[1], amounts[2] + amounts[3])

    if reconciled and intent in {"habits", "overview", "scenario"} and expense and expense > 0:
        categories = []
        for row in flow.get("byCategory") or ():
            label, amount = safe_label(row.get("categoryName")), _decimal(row.get("totalAmount"))
            if label and amount is not None and amount > 0:
                categories.append((label, amount))
        if sum(amount for _, amount in categories) == expense:
            for index, (label, amount) in enumerate(sorted(categories, key=lambda row: -row[1])[:5], 1):
                metric(f"category.{index}.expense", f"Chi {label}", amount, period=period)
                metric(f"category.{index}.share", f"Tỷ trọng chi {label}", amount * 100 / expense, "%", period)

    if reconciled and intent == "trend":
        months = flow.get("byPeriod") or ()
        values = [(_decimal(row.get("income")), _decimal(row.get("expense"))) for row in months]
        dates = [row.get("date") for row in months]
        if (months and len(dates) == len(set(dates))
                and all(re.fullmatch(r"\d{4}-\d{2}", label or "") for label in dates)
                and all(a is not None and b is not None for a, b in values)
                and (sum(a for a, _ in values), sum(b for _, b in values)) == (income, expense)):
            for row, (_, spent) in zip(months, values):
                month = row["date"]
                if period[0][:7] <= month <= period[1][:7] and row.get("transactionCount"):
                    label = f"Chi tháng {month}" + (" đến ngày chốt" if month == period[1][:7] else "")
                    metric(f"month.{month}.expense", label, spent, period=month, count=row["transactionCount"])

    show_budgets = intent in {"overview", "scenario", "budget"} and (not requested or window(requested) == current_period)
    for index, plan in enumerate(budget_plans if show_budgets else (), 1):
        window = (plan["startDate"], plan["endDate"])
        for key, title in (("spentVnd", "Đã chi"), ("limitVnd", "Hạn mức"), ("remainingVnd", "Còn lại")):
            # A plan's name can read like a category ("Ngân sách ăn uống"): its
            # totals are labelled as the whole plan, never as one category.
            metric(f"budget.{index}.{key}", f"{title} toàn kế hoạch · {plan['name']}", plan[key], period=window,
                   scope="BUDGET_PLAN")
        if plan.get("usedPercent") is not None:
            metric(f"budget.{index}.usedPercent", f"Tỷ lệ đã dùng toàn kế hoạch · {plan['name']}", plan["usedPercent"],
                   "%", period=window, scope="BUDGET_PLAN")
        for position, row in enumerate(plan.get("categories") or (), 1):
            # A category close to or over its limit is shown in every budget-aware answer, so the
            # Advisor can lead with it; other categories only when the question is about budgets.
            alert = _BUDGET_ALERTS.get(row.get("alertLevel"))
            if alert and row.get("alertLevel") == "WARNING" and (row.get("usedPercent") or 0) >= 100:
                alert = "đã dùng hết hạn mức"
            if intent != "budget" and not alert:
                continue
            suffix = f" ({alert})" if alert else ""
            for key, title in (("spentVnd", "Đã chi"), ("limitVnd", "Hạn mức"), ("remainingVnd", "Còn lại")):
                metric(f"budget.{index}.category.{position}.{key}",
                       f"{title} danh mục {row['name']}{suffix} · trong kế hoạch {plan['name']}", row[key],
                       period=window, scope="BUDGET_CATEGORY")
            if row.get("usedPercent") is not None:
                metric(f"budget.{index}.category.{position}.usedPercent",
                       f"Tỷ lệ đã dùng hạn mức danh mục {row['name']}{suffix} · trong kế hoạch {plan['name']}",
                       row["usedPercent"], "%", period=window, scope="BUDGET_CATEGORY")
        if intent == "scenario":
            metric(f"budget.{index}.averageRemainingPerDayVnd", f"Hạn mức còn lại chia đều theo ngày · {plan['name']}",
                   plan["averageRemainingPerDayVnd"], period=window, scope="HYPOTHETICAL")
    # Goal aggregates already read in this turn (GoalService summary): without them the
    # Advisor would only see cashflow and could tell a user with goals that none are recorded.
    goal_summary = (data.get("goals") or {}).get("summary") if isinstance(data.get("goals"), dict) else None
    if (intent in {"overview", "scenario"} and isinstance(goal_summary, dict) and _authorized(facets, "goals")
            and (goal_summary.get("totalGoals") or 0) > 0):
        total = goal_summary.get("totalGoals")
        metric("goals.count", "Số mục tiêu tiết kiệm", total, unit="COUNT", scope="PERSONAL_GOALS")
        metric("goals.inProgress", "Số mục tiêu đang thực hiện", goal_summary.get("inProgress"), unit="COUNT",
               scope="PERSONAL_GOALS")
        metric("goals.completed", "Số mục tiêu đã hoàn thành", goal_summary.get("completed"), unit="COUNT",
               scope="PERSONAL_GOALS")
        metric("goals.totalSaved", "Tổng số tiền đã tích lũy cho các mục tiêu", goal_summary.get("totalSaved"),
               scope="PERSONAL_GOALS", count=total)
        metric("goals.totalTarget", "Tổng số tiền mục tiêu", goal_summary.get("totalTargetAmount"),
               scope="PERSONAL_GOALS", count=total)
        metric("goals.overallProgress", "Tiến độ chung của các mục tiêu", goal_summary.get("overallProgress"), "%",
               scope="PERSONAL_GOALS", count=total)
    # Obligations and assets already read in this turn: an assessment names them only from these.
    debts = data.get("debts") if isinstance(data.get("debts"), dict) else None
    if debts and _authorized(facets, "debts"):
        for side, label in (("borrowing", "phải trả"), ("lending", "phải thu")):
            record = debts.get(side) if isinstance(debts.get(side), dict) else {}
            prefix = "debts.payable" if side == "borrowing" else "debts.receivable"
            metric(prefix + ".remaining", f"Dư nợ {label} còn lại", record.get("total_remaining"), scope="PERSONAL_DEBTS")
            metric(prefix + ".activeCount", f"Số khoản {label} đang theo dõi", record.get("active_count"), unit="COUNT",
                   scope="PERSONAL_DEBTS")
            metric(prefix + ".overdue", f"Dư nợ {label} quá hạn", record.get("overdue_remaining"), scope="PERSONAL_DEBTS")
            if side == "borrowing":
                metric("debts.payable.monthlyPayment", "Khoản trả nợ định kỳ mỗi tháng", record.get("monthly_payment"),
                       scope="PERSONAL_DEBTS")
    accounts = data.get("accounts") if isinstance(data.get("accounts"), dict) else None
    if accounts and _authorized(facets, "accounts"):
        summary = accounts.get("summary") if isinstance(accounts.get("summary"), dict) else {}
        metric("assets.totalAssets", "Tổng tài sản ghi nhận", summary.get("totalAssets"), scope="PERSONAL_ASSETS")
        metric("assets.totalLiabilities", "Tổng nợ phải trả trên ví/thẻ", summary.get("totalLiabilities"),
               scope="PERSONAL_ASSETS")
        metric("assets.netWorth", "Tài sản ròng ghi nhận", summary.get("netWorth"), scope="PERSONAL_ASSETS")
    for key, scenario in scenarios.items():
        labels = {
            "recordedAverageMonthlyExpenseVnd": "Bình quân chi ghi nhận ba tháng đã đóng",
            "trialMonthlyExpenseVnd": "Mức chi thử mỗi tháng",
            "projectedMonthlyReductionVnd": "Mức giảm dự kiến mỗi tháng",
            "monthlySavingVnd": "Mức cần dành mỗi tháng nếu chưa có khoản dành riêng",
            "simulatedReductionVnd": "Khoản giảm theo giả định",
            "simulatedExpenseVnd": "Mức chi theo giả định",
            "assumedExpense": "Khoản chi giả định của người dùng",
            "recordedBalanceAfterExpense": "Số dư ghi sổ nếu thực hiện khoản chi giả định",
        }
        for field, title in labels.items():
            metric(f"{key}.{field}", title, scenario.get(field), scope="HYPOTHETICAL")
    return metrics

