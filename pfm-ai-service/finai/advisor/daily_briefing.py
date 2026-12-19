"""Write one daily briefing using aggregate data authorized by Spring."""
import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from dataclasses import dataclass
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field
from finai_analysis import analyze as analyze_core
from finai_analysis.model import DataState
from finai_analysis.verify import check_registry
from gateway.ai_gateway import GatewayError

from gateway.gateway_ops import context, operation
from gateway.gemini_models import model_admission, model_attempts, pooled_model


class Window(BaseModel):
    fromDate: date
    toDate: date
    closed: bool


class Cashflow(BaseModel):
    window: Window
    income: Decimal
    expense: Decimal
    net: Decimal
    incomeCount: int = Field(ge=0)
    expenseCount: int = Field(ge=0)


Period = Literal["yesterday", "last7Days", "currentMonth", "previousMonth", "last3CompleteMonths"]


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    asOf: datetime
    timezone: str = Field(max_length=64)
    scope: Literal["PERSONAL_DIRECT"]
    currency: Literal["VND"]
    cashflow: dict[Period, Cashflow]
    liquidityStatus: Literal["UNKNOWN_RESERVATIONS_NOT_RECONCILED"]


class BriefingSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot: Snapshot
    recordedLiquidBalanceVnd: Decimal
    activeBudgetPlans: list[dict] = Field(max_length=8)
    activeGoals: dict
    obligations: dict
    recordedLiquidWalletCount: int = 0
    topDirectExpenseCategoriesThisMonth: list[dict] = Field(max_length=5)


@dataclass(frozen=True)
class Signal:
    id: str
    fact: str
    actions: tuple[str, str]
    urgent: bool = False


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    signal: str
    action: Literal["check", "plan"]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    recommendations: list[Recommendation] = Field(min_length=1, max_length=3)


log = logging.getLogger(__name__)
PROMPT = """Bạn biên tập bản tin Finora. Chọn tối đa ba tín hiệu theo thứ tự quan trọng hôm nay.
Mỗi tín hiệu đã có dữ kiện và hai việc có thể làm. Chọn cách kiểm tra (check) hoặc chuẩn bị (plan).
Giữ mọi tín hiệu urgent. Không chọn lại một tín hiệu. Không viết thêm văn bản hoặc số liệu.
Trả JSON duy nhất dạng {"recommendations":[{"signal":"mã tín hiệu","action":"check"}]}."""


def money(n):
    return f"{n:,.0f}".replace(",", ".") + " ₫"


def day_text(day):
    return day.strftime("%d/%m/%Y")


def number(n):
    return Decimal(str(n)) if n is not None else Decimal(0)


def budget_signal(snapshot, today):
    candidates = []
    for plan in snapshot.activeBudgetPlans:
        limit = number(plan.get("plan_limit_vnd"))
        spent = number(plan.get("covered_categories_spent_vnd"))
        if not limit or spent <= 0:
            continue
        start = date.fromisoformat(plan["start_date"])
        end = date.fromisoformat(plan["end_date"])
        over = plan.get("covered_categories_over_plan_limit") is True and spent > limit
        near = spent <= limit and spent * 10 >= limit * 9 and today < end
        if over or near:
            candidates.append((over, spent / limit, start, end, spent, limit))
    if candidates:
        over, _, start, end, spent, limit = max(candidates)
        return Signal("budget", f"Ngân sách {day_text(start)}–{day_text(end)} đã ghi chi "
                      f"{money(spent)} trên hạn mức {money(limit)}" + (", đã vượt hạn mức." if over else
                      f", còn {money(limit - spent)} trước khi hết kỳ."),
                      ("Rà soát các giao dịch thuộc ngân sách để kiểm tra khoản nào đã dùng hết phần lớn hạn mức.",
                       "Xem lại các khoản linh hoạt còn dự định chi trong kỳ để tránh tăng phần vượt hạn mức."
                       if over else "So các khoản linh hoạt định chi với phần hạn mức còn lại trước khi quyết định."),
                      over)
    return None


def core_signals(analysis, today, snapshot):
    if not analysis or analysis.get("version") != 1 or analysis.get("today") != today.isoformat():
        return []
    # Use the same classifier and robust screening as Financial Analysis Core. For this
    # briefing the model's evidence is personal/direct, so group shares are excluded here.
    recent = analysis.get("recentRows") or {}
    columns = recent.get("columns") or []
    if "groupShare" in columns:
        group_col = columns.index("groupShare")
        recent = {**recent, "rows": [r for r in recent.get("rows", []) if r[group_col] is False]}
    personal_ids = snapshot.activeGoals.get("personal_goal_ids")
    goals = analysis.get("goals") or []
    if personal_ids is not None:
        verified_ids = set(personal_ids.split(","))
        goals = [goal for goal in goals if str(goal.get("id")) in verified_ids]
    core = analyze_core({**analysis, "goals": goals, "recentRows": recent, "categoryMonths": [
        r for r in analysis.get("categoryMonths", []) if r.get("groupShare") is False
    ]}, ("risk", "goals"))
    reg = core.registry
    if check_registry(reg):
        return []
    result = []
    due = today + timedelta(days=7)
    debts = core.ledger.debts
    debt_candidates = []
    for debt in debts:
        if debt["debtType"] != "BORROWING" or debt.get("status") not in ("ACTIVE", "OVERDUE"):
            continue
        if (debt.get("remaining") or 0) <= 0:
            continue
        dates = [date.fromisoformat(debt[key]) for key in ("nextPaymentDate", "dueDate") if debt.get(key)]
        when = min(dates, default=None)
        if when and when <= due:
            debt_candidates.append(when)
    if debt_candidates:
        when = min(debt_candidates)
        result.append(Signal("debt", f"Hồ sơ nợ có mốc trả ngày {day_text(when)}.",
                             ("Mở khoản nợ để đối chiếu số tiền kỳ này và trạng thái thanh toán.",
                              "Kiểm tra kỳ trả và chuẩn bị nguồn thanh toán theo điều khoản đã ghi."), when <= today))
    scheduled = [s for s in core.ledger.schedules if s["transactionType"] == "EXPENSE"
                 and today <= s["date"] <= due and s["amount"] > 0
                 and "DEBT" not in str(s.get("scheduleType", ""))
                 and str(s.get("categoryId")) not in core.ledger.debt_category_ids()]
    if scheduled:
        item = min(scheduled, key=lambda s: (s["date"], -s["amount"]))
        balance = snapshot.recordedLiquidBalanceVnd
        low = snapshot.recordedLiquidWalletCount > 0 and balance < number(item["amount"])
        fact = f"Lịch chi ngày {day_text(item['date'])} ghi {money(item['amount'])}."
        if low:
            fact += f" Số dư ví thanh khoản VND được tính vào tổng đang ghi {money(balance)}."
        result.append(Signal("schedule", fact, (
            "Đối chiếu lịch chi với ví thanh toán để biết còn thiếu phần nào." if low
            else "Kiểm tra trạng thái lịch chi và ví sẽ dùng để thanh toán.",
            "Chuẩn bị nguồn thanh toán cho khoản chi theo lịch sau khi đối chiếu số dư dành riêng.",
        ), low or item["date"] == today))

    large = reg.get("risk.transactions.large")
    if large and large.state == DataState.OK and not recent.get("truncated"):
        for item in large.details["transactions"]:
            when = date.fromisoformat(item["date"])
            if today - timedelta(days=2) <= when <= today:
                result.append(Signal("unusual", f"Khoản chi ngày {day_text(when)} là {money(item['amount'])}; "
                                     f"trung vị của danh mục là {money(item['categoryMedian'])}.",
                                     ("Đối chiếu khoản chi với hóa đơn để xác nhận số tiền và danh mục.",
                                      "Đánh dấu khoản chi nếu đây là mua sắm một lần để dễ theo dõi sau này.")))
                break

    for goal in core.ledger.goals:
        indicator = reg.get(f"goal.{goal['id']}")
        if indicator and indicator.state == DataState.OK:
            row = indicator.details
            if (row.get("requiredMonthly") or 0) > 0 and row.get("pace") is not None \
                    and len(row.get("paceMonths", [])) >= 3 and row["pace"] < row["requiredMonthly"]:
                result.append(Signal("goal", f"Một mục tiêu ghi mức góp trung bình {money(row['pace'])}/tháng; "
                                     f"tiến độ cần khoảng {money(row['requiredMonthly'])}/tháng.",
                                     ("Mở mục tiêu để so các lần góp đã ghi với kế hoạch.",
                                      "Xem lại mốc hoàn thành và mức góp sau khi chừa tiền cho các khoản bắt buộc.")))
                break

    reserve = reg.get("health.incomeLossRunway")
    if (reserve and reserve.state == DataState.OK and 0 <= reserve.value < 3 and not core.ledger.debts
            and not core.ledger.excluded["accounts"] and not snapshot.activeGoals.get("active_count")
            and reserve.value > 0 and len(core.ledger.closed) >= 4
            and snapshot.recordedLiquidWalletCount and reg.value("balance.liquid") == round(
                snapshot.recordedLiquidBalanceVnd)):
        months = str(reserve.value).replace(".", ",")
        result.append(Signal("buffer", f"Theo số dư ghi nhận và mức chi thiết yếu của các tháng đã khép lại, "
                             f"ước tính tham khảo là {months} tháng nếu không có thu nhập.",
                             ("Đối chiếu khoản đã dành riêng cho dự phòng để biết phần thực sự có thể dùng.",
                              "Rà lại nhóm chi thiết yếu trước khi đặt mốc dự phòng phù hợp với mình.")))
    return result


def pick_signals(snapshot, analysis):
    today = snapshot.snapshot.cashflow["currentMonth"].window.toDate
    week = snapshot.snapshot.cashflow["last7Days"]
    yesterday = snapshot.snapshot.cashflow["yesterday"]
    month = snapshot.snapshot.cashflow["currentMonth"]
    old = snapshot.snapshot.cashflow["last3CompleteMonths"]
    if week.incomeCount + week.expenseCount:
        observation = f"Trong 7 ngày đã khép lại, thu cá nhân VND ghi {money(week.income)} và chi {money(week.expense)}."
    elif not (month.incomeCount + month.expenseCount + old.incomeCount + old.expenseCount):
        observation = "Chưa có giao dịch thu chi cá nhân VND được ghi trong tháng này và ba tháng đã khép lại."
    else:
        observation = "Chưa ghi nhận thu chi cá nhân VND trong 7 ngày đã khép lại."
    try:
        signals = core_signals(analysis, today, snapshot)
    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        log.warning("daily_briefing_core_fallback category=%s", type(error).__name__)
        signals = []
    budget = budget_signal(snapshot, today)
    if budget:
        signals.append(budget)
    if not any(s.id == "debt" for s in signals):
        count = snapshot.obligations.get("borrowing_count_with_due_date_through_next_seven_days", 0)
        if count:
            signals.append(Signal("debt", f"Có {count} khoản vay VND còn dư nợ đến hạn trong 7 ngày tới hoặc đã quá hạn.",
                                  ("Đối chiếu ngày và kỳ trả trong hồ sơ khoản vay.",
                                   "Kiểm tra kỳ trả và xác nhận nguồn thanh toán trước hạn.")))
    if not any(s.id == "goal" for s in signals):
        goals = snapshot.activeGoals
        if goals.get("active_count") and number(goals.get("remaining_target_vnd")) > 0:
            signals.append(Signal("goal_review", f"Các mục tiêu VND đang thực hiện còn "
                                  f"{money(number(goals['remaining_target_vnd']))} so với mức đích.",
                                  ("Đối chiếu các khoản đã góp trong trang mục tiêu.",
                                   "Xem mốc hoàn thành trong trang mục tiêu trước khi lên kế hoạch góp tiếp.")))

    # Closing a day makes its amount comparable with the preceding six closed days.
    earlier = week.expense - yesterday.expense
    if (not any(s.id == "unusual" for s in signals) and yesterday.expenseCount > 0
            and week.expenseCount - yesterday.expenseCount >= 4 and earlier > 0
            and yesterday.expense * 6 >= 2 * earlier):
        signals.append(Signal("daily_change", f"Ngày {day_text(yesterday.window.toDate)} ghi chi "
                              f"{money(yesterday.expense)}, cao hơn mức bình quân của sáu ngày liền trước "
                              f"({money(earlier / 6)} mỗi ngày).",
                              ("Soát các khoản chi hôm qua để nhận diện khoản phát sinh một lần.",
                               "Đối chiếu các khoản chi lớn hôm qua với kế hoạch trong ngân sách.")))
    if not signals:
        action = ("Ghi các khoản thu chi còn thiếu để có đủ dữ liệu so sánh."
                  if not week.incomeCount + week.expenseCount
                  else "Đối chiếu giao dịch mới với sao kê để giữ dữ liệu thu chi chính xác.")
        signals.append(Signal("review", "", (action, action)))
    priority = ("debt", "schedule", "budget", "unusual", "daily_change", "goal", "buffer", "goal_review", "review")
    return observation, sorted(signals, key=lambda s: (not s.urgent, priority.index(s.id)))[:3]


def for_storage(observation, signals, selected):
    urgent = [s.fact for s in signals if s.urgent]
    actions = []
    for choice in selected:
        signal = next(s for s in signals if s.id == choice.signal)
        prefix = signal.fact + " " if signal.fact and not signal.urgent else ""
        actions.append(prefix + signal.actions[choice.action == "plan"])
    return {"observation": observation, "alert": " ".join(urgent) or None,
            "suggestion": "\n".join(actions), "suggestedSpendVnd": None}


def analyze(snapshot: BriefingSnapshot, request_id: str, analysis: dict | None = None) -> dict:
    observation, signals = pick_signals(snapshot, analysis)
    defaults = [Recommendation(signal=s.id, action="check") for s in signals]
    op = context.set(operation("FINAI", request_id))
    model_timeout = float(os.getenv("FINAI_MODEL_TIMEOUT_SECONDS", "18"))
    admission = model_admission.set((time.monotonic() + min(32, model_timeout + 3), None))
    attempts = model_attempts.set(1)
    try:
        model = pooled_model(os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest"), 0.2)
        response = model.invoke([
            SystemMessage(content=PROMPT),
            HumanMessage(content=json.dumps([{"signal": s.id, "fact": s.fact, "urgent": s.urgent,
                                              "check": s.actions[0], "plan": s.actions[1]}
                                             for s in signals], ensure_ascii=False)),
        ], response_mime_type="application/json")
        content = response.content
        if isinstance(content, list):
            content = "".join(block["text"] for block in content
                              if isinstance(block, dict) and block.get("type") == "text"
                              and isinstance(block.get("text"), str))
        if not isinstance(content, str) or len(content) > 1200:
            raise ValueError("invalid briefing response")
        selected = Selection.model_validate_json(content).recommendations
        ids = {choice.signal for choice in selected}
        if len(ids) != len(selected) or ids - {s.id for s in signals} or {s.id for s in signals if s.urgent} - ids:
            raise ValueError("unverified briefing selection")
        return for_storage(observation, signals, selected)
    except (GatewayError, TimeoutError, ValueError) as error:
        log.warning("daily_briefing_fallback category=%s", type(error).__name__)
        return for_storage(observation, signals, defaults)
    finally:
        model_attempts.reset(attempts)
        model_admission.reset(admission)
        context.reset(op)


