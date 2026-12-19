"""Resolve model-selected facts against the receipt-backed evidence of one turn."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from finai.security.finai_evidence import ROWS, at
from finai.conversation.finai_intent_context import fold
from finai.security.finai_read_safety import safe_label


class FactBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refs: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(min_length=1, max_length=32)
    style: Literal["list", "paragraph", "prose"] = "list"
    lead: str | None = None
    followUp: str | None = None

    @field_validator("style", mode="before")
    @classmethod
    def safe_style(cls, value):
        return value if value in ("list", "paragraph", "prose") else "prose"

    @field_validator("lead", "followUp", mode="before")
    @classmethod
    def safe_transition(cls, value):
        return value if isinstance(value, str) and value in PROSE_LEADS | PROSE_FOLLOWUPS else None


class FactValidationError(ValueError):
    """A fixed validation code safe to report without logging reference values."""

    def __init__(self, code, parts=()):
        super().__init__(code)
        self.parts = parts


@dataclass(frozen=True)
class Fact:
    label: str
    value: str
    receipt: str
    scope: str
    period: tuple | None
    resource: str | None
    profile: str
    public_subject: str | None = None
    filters: tuple = ()
    coverage: str | None = None
    row_identity: str | None = None


ROW_LABELS = {
    "balance": "Số dư", "amount": "Số tiền", "totalAmount": "Hạn mức",
    "spentAmount": "Đã chi", "remaining": "Còn lại", "targetAmount": "Mục tiêu",
    "currentAmount": "Đã góp", "principalAmount": "Gốc ban đầu",
    "remainingAmount": "Dư nợ", "categoriesExceeded": "Số danh mục vượt hạn mức",
    "transactionCount": "Số khoản chi",
}
TOTAL_LABELS = {
    "balance": "Số dư ví trẻ", "allowanceReceived": "Tiền tiêu vặt đã nhận",
    "fund.balance": "Số dư quỹ nhóm", "summary.totalExpense": "Tổng chi",
    "summary.totalIncome": "Tổng thu", "summary.expenseCount": "Số khoản chi",
    "summary.transactionCount": "Số giao dịch cả thu và chi",
    "summary.total_income": "Tổng thu nhập", "summary.total_expense": "Tổng chi",
    "summary.totalAssets": "Tổng tài sản (ví VND)", "totalElements": "Số bản ghi",
    "summary.totalBudgets": "Số kế hoạch ngân sách", "summary.activeBudgets": "Số kế hoạch ngân sách đang hiệu lực",
    "budgetItemCount": "Số ngân sách theo danh mục", "activeBudgetItemCount": "Số ngân sách theo danh mục đang hiệu lực",
    "currentPeriod.totalBudgeted": "Tổng hạn mức", "currentPeriod.totalSpent": "Đã chi",
    "currentPeriod.totalRemaining": "Còn lại", "summary.totalSaved": "Tổng đã góp",
    "summary.totalTargetAmount": "Tổng mục tiêu", "summary.totalTarget": "Tổng mục tiêu",
    "borrowing.total_remaining": "Nợ phải trả còn lại",
    "lending.total_remaining": "Nợ phải thu còn lại", "net_position.net_debt": "Nợ ròng",
    "monthlyStatistics.totalIncome": "Tổng thu nhóm", "monthlyStatistics.totalExpense": "Tổng chi nhóm",
    "totalGroupExpenses": "Tổng chi nhóm", "calendarOccurrenceCount": "Số kỳ đến hạn",
    "amount": "Chi theo danh mục", "value": "Chi theo danh mục",
    "summary.net_debt": "Nợ ròng", "summary.total_borrowing": "Nợ phải trả",
    "summary.total_lending": "Nợ phải thu", "summary.totalWalletOutflow": "Dòng tiền ra của ví",
    "summary.totalGoalDeposits": "Tiền góp vào mục tiêu",
    "summary.netCashFlow": "Dòng tiền ròng trong kỳ (tổng thu trừ tổng chi; không phải số dư hay tiền đã tiết kiệm)",
    "summary.largestExpense.amount": "Giao dịch chi đơn lẻ lớn nhất trong kỳ",
    # Spring aggregates added to evidence by the security/data repair (one currency, Spring's formulas).
    "summary.totalLiabilities": "Tổng số dư âm (nợ thẻ tín dụng, ví VND)",
    "summary.netWorth": "Tài sản ròng (ví VND, đã trừ số dư âm)",
    "borrowing.overdue_remaining": "Nợ phải trả quá hạn còn lại",
    "borrowing.overdue_count": "Số khoản nợ phải trả quá hạn",
    "lending.overdue_remaining": "Nợ phải thu quá hạn còn lại",
    "lending.overdue_count": "Số khoản nợ phải thu quá hạn",
    "borrowing.active_count": "Số khoản nợ phải trả chưa tất toán",
    "lending.active_count": "Số khoản nợ phải thu chưa tất toán",
    "borrowing.total_count": "Tổng số khoản nợ phải trả", "lending.total_count": "Tổng số khoản nợ phải thu",
    "borrowing.total_principal": "Tổng gốc nợ phải trả", "lending.total_principal": "Tổng gốc nợ phải thu",
    "borrowing.total_paid": "Đã trả cho các khoản nợ phải trả", "lending.total_paid": "Đã thu từ các khoản nợ phải thu",
    "summary.totalGoals": "Số mục tiêu", "summary.inProgress": "Số mục tiêu đang thực hiện",
    "summary.completed": "Số mục tiêu đã hoàn thành",
    "monthlyStatistics.fundBalance": "Số dư quỹ nhóm", "monthlyStatistics.remaining": "Thu trừ chi của nhóm trong tháng",
    "monthlyStatistics.transactionCount": "Số giao dịch của nhóm trong tháng",
    "totalIncome": "Tiền vào của các giao dịch trong danh sách (gồm cả giao dịch không tính vào báo cáo)",
    "totalExpense": "Tiền ra của các giao dịch trong danh sách (gồm cả giao dịch không tính vào báo cáo)",
    "netCashFlow": "Chênh lệch tiền vào và tiền ra của các giao dịch trong danh sách",
    "transactionCount": "Số giao dịch trong danh sách",
}
ACCOUNT_TYPES = {
    "CASH": "Tiền mặt", "BANK_ACCOUNT": "Tài khoản ngân hàng", "E_WALLET": "Ví điện tử",
    "DEBIT_CARD": "Thẻ ghi nợ", "CREDIT_CARD": "Thẻ tín dụng", "INVESTMENT": "Tài khoản đầu tư", "CRYPTO": "Tiền mã hóa",
}
ENUMS = {
    "EXPENSE": "Chi tiêu", "INCOME": "Thu nhập", "TRANSFER": "Chuyển tiền",
    "BORROWING": "Nợ phải trả", "LENDING": "Nợ phải thu", "ACTIVE": "Đang hoạt động",
    "ACHIEVED": "Đã đạt", "IN_PROGRESS": "Đang thực hiện", "PAID_OFF": "Đã tất toán",
    "OVERDUE": "Quá hạn", "CANCELLED": "Đã hủy", "MONTHLY": "Theo tháng",
    "QUARTERLY": "Theo quý", "CUSTOM": "Kỳ tùy chỉnh",
    "DAILY": "Theo ngày", "WEEKLY": "Theo tuần", "YEARLY": "Theo năm",
    "ON_TRACK": "Trong hạn mức", "EXCEEDED": "Vượt hạn mức",
    "OK": "Trong hạn mức", "WARNING": "Gần chạm hạn mức", "CRITICAL": "Vượt hạn mức",
}
COLLECTION_LABELS = {
    "accounts": "Số ví", "categories": "Số danh mục", "transactions": "Số giao dịch",
    "goalList": "Số mục tiêu", "debtList": "Số khoản nợ", "schedules": "Số lịch",
    "groups": "Số nhóm", "members": "Số thành viên", "child_wallets": "Số ví trẻ",
    "expenses": "Số khoản chi nhóm", "settlements": "Số khoản quyết toán",
    "contributions": "Số khoản đóng góp", "contribution_periods": "Số kỳ đóng góp",
    "reimbursements": "Số khoản hoàn trả",
}


def display_number(value):
    whole, dot, fraction = format(value, ",f").partition(".")
    fraction = fraction.rstrip("0")
    return whole.replace(",", ".") + ("," + fraction if dot and fraction else "")


def display_day(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value).strftime("%d/%m/%Y")
    except ValueError:
        return None


def source_for(data, facet):
    # Spring's descriptor supplies the exact root. Old fixtures can still use
    # the root-level shape they were originally built with.
    root = getattr(facet, "root", None)
    return at(data, root) if root else data


def row_subject(profile, row, index):
    name = safe_label(at(row, "name") or at(row, "categoryName"))
    direction = ENUMS.get(at(row, "debt_type") or at(row, "debtType"))
    if profile == "debtList" and direction:
        return f"{direction} {index + 1}"
    return name or f"Mục {index + 1}"


def collect_facts(data, facet):
    if not facet.authorization_receipt or facet.outcome not in {"OK", "EMPTY"}:
        return {}
    source = source_for(data, facet)
    prefix = "e" + facet.evidence_id
    facts = {}
    scope = facet.scope
    period = facet.period
    row_ids = {}

    def add(ref, label, value, public_subject=None):
        if value is not None:
            facts[f"{prefix}.{ref}"] = Fact(label, value, facet.authorization_receipt, scope, period,
                                             facet.resource_id, facet.profile, public_subject,
                                             facet.effective_filters, facet.coverage, row_ids.get(ref.split(".", 1)[0]))

    def money(value, currency):
        return f"{display_number(value)} {currency}" if currency in {"VND", "USD", "EUR", "JPY", "GBP", "AUD", "SGD", "KRW", "CNY", "THB"} else None

    aggregate = {m.name: m for m in facet.metrics if m.row is None}
    for field, metric in aggregate.items():
        label = TOTAL_LABELS.get(field)
        if field == "totalElements":
            label = COLLECTION_LABELS.get(facet.profile, label)
        if label and metric.unit in {"MONEY", "COUNT"}:
            add(field, label, money(metric.value, metric.currency) if metric.unit == "MONEY" else display_number(metric.value))

    if facet.profile == "profile" and facet.outcome == "OK" and facet.scope == "PRINCIPAL" and facet.coverage == "AGGREGATE":
        income, expense = aggregate.get("summary.total_income"), aggregate.get("summary.total_expense")
        known = {"rule_50_30_20.needs_pct", "rule_50_30_20.wants_pct", "metrics.unclassified_expense"}
        if (isinstance(source, dict) and source.get("status") == "SUCCESS" and income and expense
                and income.currency == expense.currency == "VND" and income.value > 0 and expense.value >= 0
                and known <= aggregate.keys()):
            balance = income.value - expense.value
            add("incomeExpenseGap", "Chênh lệch thu chi", money(balance, "VND"))
            add("savingsCaveat", "Giới hạn phân tích",
                "Chênh lệch thu chi chưa phản ánh số tiền đã tiết kiệm.")
            if aggregate["metrics.unclassified_expense"].value == 0:
                target = income.value / 5
                if target > balance:
                    add("spendingAdjustment", "Mức cần cải thiện để đạt mục tiêu tham khảo",
                        money(target - balance, "VND"))
                else:
                    add("spendingAdjustment", "Mức có thể cân nhắc phân bổ",
                        money(target, "VND"))
            else:
                add("spendingAdjustment", "Gợi ý điều chỉnh chi tiêu",
                    "Nên phân loại khoản chi chưa rõ trước khi đối chiếu tỷ lệ.")

    profile = facet.profile
    if profile in ROWS:
        paths, _ = ROWS[profile]
        rows = source if isinstance(source, list) else next(
            (at(source, path) for path in paths if isinstance(at(source, path), list)), [])
    elif profile in {"cashflow", "comparisonCashflow", "childProfile"}:
        rows = at(source, "byCategory") or []
    else:
        rows = []
    if profile in COLLECTION_LABELS and facet.coverage == "EXHAUSTIVE" and isinstance(rows, list):
        label = COLLECTION_LABELS[profile]
        if profile == "categories":
            label = {"INCOME": "Số danh mục thu", "EXPENSE": "Số danh mục chi"}.get(
                dict(facet.effective_filters).get("kind"), label)
        if profile == "debtList":
            label = {"BORROWING": "Số khoản phải trả", "LENDING": "Số khoản phải thu"}.get(
                dict(facet.effective_filters).get("debtType"), label)
        add("recordCount", label, display_number(len(rows)))
        if profile == "groups" and dict(facet.effective_filters).get("countOnly"):
            counts_by_role = [(at(row, "myRole"), at(row, "childWalletCount")) for row in rows]
            if all(isinstance(role, str) and type(count) is int and count >= 0 for role, count in counts_by_role):
                managed = sum(count for role, count in counts_by_role if role in {"OWNER", "ADMIN"})
                add("managedChildCount", "Số ví trẻ trong các nhóm bạn quản lý", display_number(managed))
        if profile == "debtList" and not dict(facet.effective_filters).get("debtType"):
            for direction, field, label in (("BORROWING", "payableCount", "Số khoản phải trả"),
                                            ("LENDING", "receivableCount", "Số khoản phải thu")):
                directions = [at(row, "debtType") or at(row, "debt_type") for row in rows]
                if all(kind in {"BORROWING", "LENDING"} for kind in directions):
                    add(field, label, display_number(directions.count(direction)))
    if profile == "accounts" and facet.coverage == "EXHAUSTIVE" and facet.outcome == "OK" and isinstance(rows, list):
        # Deterministic subtotals by account type over the wallets counted in total
        # assets. One currency only; child wallets and excluded wallets stay out.
        balances = {m.row: m for m in facet.metrics if m.name == "balance" and m.row is not None and m.unit == "MONEY"}
        groups, currencies, complete = {}, set(), True
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or at(row, "isChildWallet") or at(row, "isActive") is False or at(row, "isIncludedInTotal") is False:
                continue
            metric, kind = balances.get(index), at(row, "accountType")
            if metric is None or kind not in ACCOUNT_TYPES:
                complete = False
                break
            currencies.add(metric.currency)
            groups.setdefault(kind, []).append(metric.value)
        if complete and len(currencies) == 1 and len(groups) > 1:
            currency = currencies.pop()
            for kind, values in groups.items():
                add(f"accountType.{kind}.total", f"Tổng số dư nhóm {ACCOUNT_TYPES[kind]} ({len(values)} ví)",
                    money(sum(values, Decimal(0)), currency))
                add(f"accountType.{kind}.recordCount", f"Số ví nhóm {ACCOUNT_TYPES[kind]}", display_number(len(values)))
    if facet.outcome == "EMPTY":
        detail = ("Trang đã đọc không có bản ghi phù hợp" if facet.coverage == "PAGE"
                  else "Không có bản ghi phù hợp trong phạm vi đã đọc")
        add("empty", "Kết quả", detail)
        return facts

    totals = {"currentAmount": Decimal(0), "targetAmount": Decimal(0)}
    currencies = set()
    category_rows = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        ref = f"r{index}"
        identity = at(row, "id") or at(row, "transactionId") or at(row, "goalId") or at(row, "debtId")
        if isinstance(identity, (str, int)):
            row_ids[ref] = str(identity)
        subject = row_subject(profile, row, index)
        party = None
        if profile == "budgetItems":
            party = safe_label(at(row, "name"))
            start, end = (display_day(at(row, key)) for key in ("startDate", "endDate"))
            kind = ENUMS.get(at(row, "periodType"))
            if not (party and start and end and kind):
                continue
            subject = f"{party} ({kind}, {start}–{end})"
        if profile == "debtList":
            direction = at(row, "debt_type") or at(row, "debtType")
            if direction in {"BORROWING", "LENDING"}:
                role = "creditor_name" if direction == "BORROWING" else "debtor_name"
                party = safe_label(at(row, role) or at(row, "counterparty_name")) or None
        row_metrics = {m.name: m for m in facet.metrics if m.row == index}
        if profile == "budgetItems":
            amounts = [row_metrics.get(field) for field in ("totalAmount", "spentAmount", "remaining")]
            if (not all(amounts) or len({amount.currency for amount in amounts}) != 1
                    or amounts[0].value - amounts[1].value != amounts[2].value
                    or at(row, "status") not in {"OK", "WARNING", "CRITICAL"}):
                continue
        if profile == "debtList":
            for field, canonical in (("principal_amount", "principalAmount"), ("remaining", "remainingAmount")):
                if field in row_metrics:
                    row_metrics[canonical] = row_metrics.pop(field)
        if profile in {"cashflow", "comparisonCashflow", "childProfile"}:
            # A facet also contains recent transactions. Use only metrics
            # whose field belongs to byCategory and never their row amounts.
            row_metrics = {key: value for key, value in row_metrics.items()
                           if key in {"totalAmount", "transactionCount"}}
        for field, metric in row_metrics.items():
            label = ROW_LABELS.get(field)
            if profile in {"cashflow", "comparisonCashflow", "childProfile"} and field == "totalAmount":
                label = "Chi theo danh mục"
            if label and metric.unit in {"MONEY", "COUNT"}:
                value = money(metric.value, metric.currency) if metric.unit == "MONEY" else display_number(metric.value)
                add(f"{ref}.{field}", f"{subject} · {label}", value, party)
        names = {"name": "Tên", "category.name": "Danh mục", "accountName": "Ví",
                 "transactionDate": "Ngày giao dịch", "targetDate": "Hạn mục tiêu",
                 "dueDate": "Ngày đáo hạn", "startDate": "Bắt đầu", "endDate": "Kết thúc",
                 "nextOccurrenceDate": "Ngày đến hạn tiếp theo", "status": "Trạng thái",
                 "debtType": "Chiều nợ", "transactionType": "Loại giao dịch"}
        debt_wire_fields = {"debtType":"debt_type", "startDate":"start_date", "dueDate":"due_date"}
        child_ledger_fields = {"transactionDate": "occurredDate", "transactionType": "type",
                               "category.name": "categoryName"}
        for field, label in names.items():
            raw = at(row, field)
            if raw is None and profile == "debtList" and field in debt_wire_fields:
                raw = at(row, debt_wire_fields[field])
            if raw is None and field in child_ledger_fields and "occurredDate" in row:
                # Child wallet ledger rows name the same facts occurredDate/type/categoryName.
                raw = at(row, child_ledger_fields[field])
            value = ENUMS.get(raw) if isinstance(raw, str) else None
            if field.lower().endswith("date"):
                value = display_day(raw)
            if field in {"name", "category.name", "accountName"}:
                value = safe_label(raw)
            add(f"{ref}.{field}", f"{subject} · {label}", value or None, party if profile == "budgetItems" else None)

        ratios = {"budgetList": ("spentAmount", "totalAmount", "Tỷ lệ đã chi"),
                  "goalList": ("currentAmount", "targetAmount", "Tiến độ"),
                  "debtList": ("principalAmount", "remainingAmount", "Tỷ lệ gốc đã trả")}
        if profile in ratios:
            first, second, label = ratios[profile]
            left, right = row_metrics.get(first), row_metrics.get(second)
            if left and right and left.currency and left.currency == right.currency:
                numerator, denominator = left.value, right.value
                if profile == "debtList":
                    numerator, denominator = left.value - right.value, left.value
                    add(f"{ref}.principalPaid", f"{subject} · Gốc đã trả", money(numerator, left.currency))
                if profile == "budgetList":
                    add(f"{ref}.remainingDerived", f"{subject} · Còn lại", money(right.value - left.value, right.currency))
                if denominator > 0:
                    ratio = (numerator * 100 / denominator).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
                    add(f"{ref}.ratio", f"{subject} · {label}", f"{ratio:.2f}".replace(".", ",") + "%")
        if profile == "budgetList":
            exceeded = at(row, "exceededCategories")
            if isinstance(exceeded, list) and all(safe_label(label) for label in exceeded):
                count = row_metrics.get("categoriesExceeded")
                if count and count.value == len(exceeded):
                    add(f"{ref}.overageNames", f"{subject} · Danh mục vượt hạn mức",
                        ", ".join(safe_label(label) for label in exceeded) or "Không có")
            limits = at(row, "categoryLimits")
            if isinstance(limits, list):
                for item_index, item in enumerate(limits):
                    label = safe_label(at(item, "name"))
                    if not label:
                        continue
                    for field, heading in (("totalAmount", "Hạn mức"), ("spentAmount", "Đã chi"), ("remaining", "Còn lại")):
                        raw = at(item, field)
                        if type(raw) in (int, float, Decimal) and Decimal(str(raw)).is_finite():
                            add(f"{ref}.i{item_index}.{field}", f"{subject} · {label} · {heading}",
                                money(Decimal(str(raw)), at(row, "currencyCode") or "VND"), label)
        if profile == "goalList":
            for field in totals:
                item = row_metrics.get(field)
                if item:
                    totals[field] += item.value
                    currencies.add(item.currency)
        if profile in {"cashflow", "comparisonCashflow", "childProfile"} and "totalAmount" in row_metrics:
            category_rows.append((subject, row_metrics["totalAmount"]))

    if profile == "goalList" and facet.coverage == "EXHAUSTIVE" and rows and len(currencies) == 1:
        currency = next(iter(currencies))
        for field, label in (("currentAmount", "Tổng đã góp"), ("targetAmount", "Tổng mục tiêu")):
            if all(f"{prefix}.r{i}.{field}" in facts for i in range(len(rows))):
                add(f"all.{field}", label, money(totals[field], currency))
    if profile == "budgetItems" and facet.coverage == "EXHAUSTIVE" and all(
            f"{prefix}.r{i}.remaining" in facts for i in range(len(rows))):
        add("budgetItemOverCount", "Số khoản ngân sách theo danh mục vượt hạn mức",
            str(sum(at(row, "remaining") < 0 for row in rows)))
        categories = defaultdict(list)
        for row in rows:
            categories[fold(safe_label(at(row, "name")))].append(row)
        for index, allocations in enumerate(categories.values()):
            name = safe_label(at(allocations[0], "name"))
            add(f"category{index}.budgetItemCount", f"Số ngân sách theo danh mục {name}", str(len(allocations)), name)
            add(f"category{index}.activeBudgetItemCount", f"Số ngân sách đang hiệu lực theo danh mục {name}",
                str(sum(at(row, "effective") for row in allocations)), name)
    expense = aggregate.get("summary.totalExpense")
    if expense and expense.value > 0 and category_rows and len(category_rows) == len(rows) and all(
        amount.currency == expense.currency for _, amount in category_rows
    ) and sum((amount.value for _, amount in category_rows), Decimal(0)) == expense.value:
        highest = max(amount.value for _, amount in category_rows)
        names = Counter(fold(subject) for subject, _ in category_rows)
        for index, (subject, amount) in enumerate(category_rows):
            share = (amount.value * 100 / expense.value).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            add(f"r{index}.share", f"{subject} · Tỷ trọng chi", f"{share:.2f}".replace(".", ",") + "%")
            if names[fold(subject)] == 1 and safe_label(at(rows[index], "categoryName")):
                add(f"r{index}.excludeExpense", f"Tổng chi trừ {subject}", money(expense.value - amount.value, expense.currency),
                    subject)
            if amount.value == highest:
                add(f"r{index}.highest", f"{subject} · Mức chi cao nhất", money(highest, amount.currency))
    return facts


def offered_facts(data, facets):
    facts = {ref: fact for facet in facets for ref, fact in collect_facts(data, facet).items()}
    paired = [facet for facet in facets if facet.profile in {"cashflow", "comparisonCashflow"}
              and facet.period and facet.outcome == "OK" and facet.coverage == "AGGREGATE"]
    if len(paired) != 2:
        return facts
    earlier, later = sorted(paired, key=lambda facet: facet.period)
    if (earlier.profile == later.profile or earlier.period[1] >= later.period[0]
            or not earlier.authorization_receipt or earlier.authorization_receipt != later.authorization_receipt
            or (earlier.scope, earlier.resource_id, earlier.effective_filters)
               != (later.scope, later.resource_id, later.effective_filters)):
        return facts

    def breakdown(facet):
        rows = at(source_for(data, facet), "byCategory")
        total = next((metric for metric in facet.metrics if metric.row is None
                      and metric.name == "summary.totalExpense" and metric.currency == "VND"), None)
        amounts = {metric.row: metric.value for metric in facet.metrics if metric.name == "totalAmount"
                   and metric.row is not None and metric.currency == "VND"}
        if not isinstance(rows, list) or not total or set(amounts) != set(range(len(rows))) or sum(amounts.values()) != total.value:
            return None
        items = {}
        for index, row in enumerate(rows):
            label = safe_label(at(row, "categoryName") or at(row, "name"))
            if not label:
                return None
            key = at(row, "categoryId") or label.casefold()
            if not isinstance(key, str) or key in items:
                return None
            items[key] = label, amounts[index]
        return total.value, items

    old, new = breakdown(earlier), breakdown(later)
    if old is None or new is None:
        return facts
    prefix = f"e{later.evidence_id}.comparison"
    date_label = (f"{display_day(earlier.period[0])}–{display_day(earlier.period[1])} và "
                  f"{display_day(later.period[0])}–{display_day(later.period[1])}")

    def comparison_fact(label, value):
        return Fact(label, value, later.authorization_receipt, later.scope, later.period, later.resource_id, later.profile)

    facts[f"{prefix}.expenseChange"] = comparison_fact(
        f"Thay đổi tổng chi giữa {date_label}", f"{display_number(new[0] - old[0])} VND")
    facts[f"{prefix}.causeLimit"] = comparison_fact(
        "Giới hạn phân tích", "Các khoản chi cho thấy mức thay đổi. Dữ liệu hiện có chưa xác định nguyên nhân thực tế.")
    changes = []
    for key in sorted(old[1].keys() | new[1].keys()):
        old_label, old_value = old[1].get(key, ("", Decimal(0)))
        new_label, new_value = new[1].get(key, ("", Decimal(0)))
        changes.append((new_label or old_label, old_value, new_value))
    highest = max((after - before for _, before, after in changes), default=Decimal(0))
    for index, (label, before, after) in enumerate(changes):
        value = after - before
        field = "highestGrowth" if value == highest and highest > 0 else "categoryChange"
        facts[f"{prefix}.r{index}.{field}"] = comparison_fact(
            f"{label} · {('Mức tăng cao nhất' if field == 'highestGrowth' else 'Thay đổi')} giữa {date_label}",
            f"{display_number(value)} VND")
        if field == "highestGrowth":
            facts[f"{prefix}.r{index}.highestGrowthDetail"] = comparison_fact(
                f"{label} · Chi theo hai kỳ {date_label}",
                f"{display_number(before)} → {display_number(after)} VND (tăng {display_number(value)} VND)")
    if highest <= 0:
        facts[f"{prefix}.highestGrowth"] = comparison_fact("Biến động danh mục", "Không có danh mục tăng chi.")
    return facts


# Optional literal transitions carry no account, amount, period, or business assertion.
# Keeping them exact avoids treating a model-written predicate as proof for a reference.
PROSE_LEADS = {"Tóm lại,", "Cụ thể,", "Về phần chi tiết,"}
PROSE_FOLLOWUPS = {"Bạn muốn mình xem chi tiết phần nào?", "Bạn muốn xem thêm chi tiết không?"}


def _spoken_value(value):
    value = re.sub(r"(?<=\d) (?:VND|đ)(?=\s|[),.;]|$)", " đồng", value)
    value = re.sub(r"(\d+),0+(?=%)", r"\1", value)
    value = re.sub(r"(?<=\d)%(?!\w)", " phần trăm", value)
    return re.sub(r"^([\d.,-]+) → ([\d.,-]+) đồng", r"từ \1 đến \2 đồng", value)


def _sentence(text):
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?", "!")) else ".")


def _prose_parts(items, lead):
    def group_key(item):
        ref, fact, _ = item
        # Rows, comparison subjects and aggregates cannot borrow each other's labels.
        segments = ref.split(".")
        row = segments[1] if len(segments) > 2 and re.fullmatch(r"r\d+", segments[1]) else ref if ".comparison." in ref else ""
        if row and len(segments) > 3 and re.fullmatch(r"i\d+", segments[2]):
            row += "." + segments[2]
        return (segments[0], row, fact.receipt, fact.period, fact.scope, fact.resource)

    groups = {}
    for item in items:
        groups.setdefault(group_key(item), []).append(item)
    parts = []
    for rows in groups.values():
        first_ref, first, _ = rows[0]
        period = ""
        labels = [label for _, _, label in rows]
        if first.period and not (first.profile == "budgetItems" and re.search(r"\.r\d+\.", first_ref)) and not any(
                all(display_day(day) in label for day in first.period) for label in labels):
            start, end = map(display_day, first.period)
            if start and end:
                period = f" trong kỳ từ {start} đến {end}"
        subject = ""
        if re.search(r"\.r\d+\.", first_ref):
            columns = [fact.label.rpartition(" · ") for _, fact, _ in rows]
            if all(separator and prefix == columns[0][0] for prefix, separator, _ in columns):
                subject = columns[0][0]
                labels = [label.rpartition(" · ")[2] or column[2] for label, column in zip(labels, columns)]
                if first.profile == "debtList":
                    party = next((fact.public_subject for _, fact, _ in rows if fact.public_subject), None)
                    if party:
                        direction = re.sub(r" \d+$", "", subject).lower()
                        subject = f"Khoản {direction} với {party}"
                if re.fullmatch(r"Mục \d+", subject):
                    subject = "Giao dịch" if first.profile == "transactions" else "" if len(rows) == 1 else subject
        clauses = []
        for (ref, fact, _), label in zip(rows, labels):
            value = _spoken_value(fact.value)
            if ref.endswith((".spendingAdjustment", ".empty", ".causeLimit")) or label == "Biến động danh mục":
                clauses.append(value)
            elif ref.endswith(".name") and (label == "Tên" or fact.value == subject):
                if len(rows) == 1:
                    clauses.append(value)
                    subject = ""
            elif ref.endswith((".recordCount", ".totalElements", ".payableCount", ".receivableCount",
                               ".summary.totalBudgets", ".summary.activeBudgets", ".budgetItemCount",
                               ".activeBudgetItemCount", ".budgetItemOverCount")) and label.startswith("Số "):
                clauses.append(f"có {value} {label[3:].lower()}")
            elif label.startswith(("Đã ", "Còn ", "Gốc đã trả")):
                clauses.append(f"{label.lower()} {value}")
            elif label == "Ngày giao dịch":
                clauses.append(f"ghi nhận ngày {value}")
            elif label == "Danh mục":
                clauses.append(f"thuộc danh mục {value}")
            elif label == "Ví":
                clauses.append(f"từ ví {value}")
            else:
                field = label[:1].lower() + label[1:] if subject or clauses else label
                clauses.append(f"{field} là {value}")
        if not clauses:
            continue
        text = ", ".join(clauses) if len(clauses) < 3 else ", ".join(clauses[:-1]) + " và " + clauses[-1]
        text = f"{subject} có {text}" if subject and not text.startswith(("có ", "đã ", "còn ", "ghi nhận ")) else (
            f"{subject} {text}" if subject else text)
        if "\n" not in text:
            text = text.rstrip(".") + period
        parts.append((_sentence(text), frozenset({first.receipt})))
    if parts and lead in PROSE_LEADS:
        text, proof = parts[0]
        parts[0] = (f"{lead} {text}", proof)
    return parts


def validate_references(refs, entries, **requirements):
    return _resolve_references((FactBlock(refs=[ref]) for ref in refs), entries, verify_only=True, **requirements)


def render_blocks(blocks, entries, **requirements):
    """Historical presentation for offline replay and renderer regression."""
    return _resolve_references(blocks, entries, **requirements)


def _resolve_references(blocks, entries, *, receipts, scope=None, periods=(), resource=None, obligations=(), offered=None,
                  count_profile=None, count_filters=None, category=None, list_profile=None, budget_months=(),
                  budget_item_months=(), only_profile=None, excluded_category=None, verify_only=False):
    available = {ref: fact for entry in entries for ref, fact in offered_facts(entry.data, entry.facets).items()}
    used = set()
    result = []
    counts = []
    seen = set()
    count_suffixes = (".recordCount", ".totalElements", ".summary.totalBudgets", ".summary.activeBudgets",
                      ".budgetItemCount", ".activeBudgetItemCount")
    follow_up = None
    for block in blocks:
        prose, prose_counts = [], []
        for ref in block.refs:
            fact = available.get(ref)
            if not fact or ref in used or offered is not None and ref not in offered:
                raise FactValidationError("invalid_fact_reference")
            if fact.receipt not in receipts or scope and fact.scope not in scope or resource and fact.resource != resource:
                raise FactValidationError("fact_access_denied")
            if periods and fact.period and fact.period not in periods:
                raise FactValidationError("wrong_fact_period")
            if only_profile and fact.profile != only_profile:
                if verify_only:
                    raise FactValidationError("wrong_fact_filter")
                continue
            if excluded_category and (not ref.endswith(".excludeExpense") or not fact.public_subject
                                      or fold(fact.public_subject) != fold(excluded_category)):
                raise FactValidationError("wrong_fact_filter")
            if ref.endswith(".excludeExpense") and not excluded_category:
                raise FactValidationError("wrong_fact_filter")
            if (count_profile and fact.profile == count_profile and ref.endswith(count_suffixes)
                    and any(dict(fact.filters).get(key) != value for key, value in (count_filters or {}).items())):
                raise FactValidationError("wrong_fact_filter")
            if category and fact.profile in {"budgetList", "budgetSummary", "budgetItems"} and not (
                    fact.profile == "budgetItems" and ref.endswith(".empty")) and (
                    not fact.public_subject or fold(fact.public_subject) != fold(category)):
                raise FactValidationError("wrong_fact_filter")
            if not category and fact.profile == "budgetItems" and fact.public_subject and ref.endswith(count_suffixes):
                raise FactValidationError("wrong_fact_filter")
            used.add(ref)
            if verify_only:
                continue
            item_row = fact.profile == "budgetItems" and bool(re.search(r"\.r\d+\.", ref))
            period = f" ({display_day(fact.period[0])}–{display_day(fact.period[1])})" if fact.period and not item_row else ""
            lead = "- " if block.style == "list" else ""
            label = (f"{fact.public_subject} · {fact.label}" if fact.public_subject
                     and not item_row and f" · {fact.public_subject} · " not in fact.label
                     and not ref.endswith(".excludeExpense") else fact.label)
            if ref.endswith(".name") and label == f"{fact.value} · Tên":
                label = "Tên"
            if "category_rank" in obligations and ref.endswith(".totalAmount"):
                highest_ref = ref.removesuffix(".totalAmount") + ".highest"
                if highest_ref in available and (offered is None or highest_ref in offered):
                    label = available[highest_ref].label
            signature = (label, fact.period, fact.value, fact.resource, fact.row_identity)
            if signature not in seen:
                seen.add(signature)
                item = (f"{lead}{label}{period}: {fact.value}", frozenset({fact.receipt}))
                is_count = (count_profile or any("count" in obligation or obligation == "budget_active"
                             for obligation in obligations)) and ref.endswith((*count_suffixes, ".payableCount", ".receivableCount"))
                if block.style == "prose":
                    (prose_counts if is_count else prose).append((ref, fact, label))
                elif is_count:
                    counts.append(item)
                else:
                    result.append(item)
        if not verify_only and block.style == "prose":
            counts.extend(_prose_parts(prose_counts, None))
            result.extend(_prose_parts(prose, block.lead))
            if block.followUp in PROSE_FOLLOWUPS:
                follow_up = block.followUp
    result = counts + result
    if count_profile and not any(
            available[ref].profile == count_profile and ref.endswith(count_suffixes)
            and all(dict(available[ref].filters).get(key) == value for key, value in (count_filters or {}).items())
            for ref in used):
        raise FactValidationError("missing_required_fact")
    if list_profile:
        def row_key(ref):
            return ".".join(ref.split(".")[:2])
        matching = {ref for ref, fact in available.items() if fact.profile == list_profile
                    and fact.receipt in receipts and (not scope or fact.scope in scope)
                    and (not periods or not fact.period or fact.period in periods)}
        rows = {row_key(ref) for ref in matching if ref.split(".")[1].startswith("r")
                and ref.split(".")[1][1:].isdigit()}
        if (rows and not rows.issubset({row_key(ref) for ref in used})
                or not rows and not any(ref.endswith(".empty") and ref in matching for ref in used)):
            raise FactValidationError("missing_required_fact", result)
        pages = {}
        for ref in matching:
            fact = available[ref]
            if fact.coverage != "PAGE":
                continue
            dataset = (fact.scope, fact.resource, fact.period,
                       tuple((key, value) for key, value in fact.filters if key not in {"page", "pageSize"}))
            page = pages.setdefault(dataset, {"sources": set(), "totals": set(), "rows": {}})
            page["sources"].add(ref.split(".", 1)[0])
            if ref.endswith(".totalElements"):
                page["totals"].add(fact.value)
            if row_key(ref) in rows:
                page["rows"][row_key(ref)] = fact.row_identity
        for page in pages.values():
            identities = set(page["rows"].values())
            if len(page["sources"]) > 1 and None in identities:
                raise FactValidationError("missing_required_fact", result)
            count = len(identities) if None not in identities else len(page["rows"])
            if page["totals"] != {display_number(count)}:
                raise FactValidationError("missing_required_fact", result)
    if budget_months:
        month_rows = []
        for year, month in budget_months:
            subset = {ref for ref, fact in available.items() if fact.profile == "budgetList"
                      and dict(fact.filters).get("year") == year and dict(fact.filters).get("month") == month
                      and dict(fact.filters).get("periodType") == "MONTHLY"}
            sources = {ref.rsplit(".", 1)[0] for ref in subset if ref.endswith(".remainingDerived")}
            if (sources and not all({f"{row}.totalAmount", f"{row}.spentAmount", f"{row}.remainingDerived"} <= used
                                    for row in sources)
                    or not sources and not any(ref.endswith(".empty") for ref in subset & used)):
                raise FactValidationError("missing_required_fact", result)
            month_rows.append(((year, month), sources))
        if not verify_only and len(month_rows) == 2 and all(len(sources) == 1 for _, sources in month_rows):
            older, newer = sorted(month_rows)
            for field, title in (("totalAmount", "Hạn mức"), ("spentAmount", "Đã chi"), ("remainingDerived", "Còn lại")):
                old = available[f"{next(iter(older[1]))}.{field}"]
                new = available[f"{next(iter(newer[1]))}.{field}"]
                old_value, _, currency = old.value.partition(" ")
                new_value, _, new_currency = new.value.partition(" ")
                if currency and currency == new_currency:
                    difference = (Decimal(new_value.replace(".", "").replace(",", "."))
                                  - Decimal(old_value.replace(".", "").replace(",", ".")))
                    result.append((f"- {title} tháng {newer[0][1]:02d}/{newer[0][0]} so với tháng "
                                   f"{older[0][1]:02d}/{older[0][0]}: {display_number(difference)} {currency}",
                                   frozenset({old.receipt, new.receipt})))
    required = {
        "expense_total": (".summary.totalExpense", ".amount"),
        "category_rank": (".highest",),
        "category_share": (".share",),
        "budget_count": (".summary.totalBudgets",),
        "budget_active": (".summary.activeBudgets",),
        "budget_item_count": (".budgetItemCount",),
        "budget_item_active_count": (".activeBudgetItemCount",),
        "budget_balance": (".remaining", ".remainingDerived", ".currentPeriod.totalRemaining"),
        "budget_over": (".overageNames",),
        "budget_status": (".remaining", ".remainingDerived"),
        "group_fund_balance": (".fund.balance",),
        "category_growth_detail": (".highestGrowthDetail",),
        "debt_direction_counts": (".payableCount", ".receivableCount"),
        "category_kind_counts": (".recordCount",),
        "managed_child_count": (".managedChildCount",),
        "category_growth": (".highestGrowth",),
        "cause_limit": (".causeLimit",),
        "spending_adjustment": (".spendingAdjustment",),
    }
    for obligation in obligations:
        if obligation in {"budget_item_list", "budget_item_over"}:
            matching = {ref for ref, fact in available.items() if fact.profile == "budgetItems"
                        and fact.receipt in receipts and (not scope or fact.scope in scope)
                        and (not periods or not fact.period or fact.period in periods)
                        and (not category or ref.endswith(".empty") or fact.public_subject
                             and fold(fact.public_subject) == fold(category))}
            rows = {ref.rsplit(".", 1)[0] for ref in matching if ref.endswith(".remaining")}
            if obligation == "budget_item_over":
                rows = {row for row in rows if available[f"{row}.remaining"].value.startswith("-")}
                if not rows and not category and any(ref.endswith(".budgetItemOverCount") and available[ref].value == "0"
                                                     for ref in used & matching):
                    continue
            if rows:
                if not all({f"{row}.{field}" for field in ("totalAmount", "spentAmount", "remaining", "status")} <= used
                           for row in rows):
                    raise FactValidationError("missing_required_fact", result)
            elif not any(ref.endswith(".empty") for ref in used & matching):
                raise FactValidationError("missing_required_fact", result)
            for year, month in budget_item_months:
                if not any(dict(available[ref].filters).get("year") == year
                           and dict(available[ref].filters).get("month") == month
                           and dict(available[ref].filters).get("periodType") == "MONTHLY"
                           and ref.endswith((".remaining", ".empty")) for ref in used & matching):
                    raise FactValidationError("missing_required_fact", result)
            continue
        if obligation in {"debt_direction_counts", "category_kind_counts"}:
            if obligation == "debt_direction_counts":
                missing = any(not any(ref.endswith(suffix) and not dict(available[ref].filters).get("debtType")
                                      for ref in used) for suffix in required[obligation])
            else:
                kinds = {dict(available[ref].filters).get("kind") for ref in used
                         if available[ref].profile == "categories" and ref.endswith(".recordCount")}
                missing = not {"INCOME", "EXPENSE"} <= kinds
            if missing:
                raise FactValidationError("missing_required_fact")
            continue
        if obligation == "compare_expense_totals":
            covered_periods = {available[ref].period for ref in used if ref.endswith(".summary.totalExpense")}
            if len(periods) != 2 or not set(periods) <= covered_periods:
                raise FactValidationError("missing_required_fact")
            continue
        if obligation == "budget_status":
            matching = {ref for ref, fact in available.items() if fact.profile == "budgetList"
                        and fact.receipt in receipts and (not category or fact.public_subject
                                                          and fold(fact.public_subject) == fold(category))}
            rows = {ref.rsplit(".", 1)[0] for ref in matching
                    if ref.endswith(".remaining" if category else ".remainingDerived")}
            remaining = "remaining" if category else "remainingDerived"
            if (rows and not all({f"{row}.totalAmount", f"{row}.spentAmount", f"{row}.{remaining}"} <= used
                                 for row in rows)
                    or not rows and not any(ref.endswith(".empty") for ref in used & matching)):
                raise FactValidationError("missing_required_fact", result)
            continue
        if obligation == "goal_progress_list":
            goals = {ref for ref, fact in available.items() if fact.profile == "goalList" and ref.endswith(".targetAmount")
                     and ".r" in ref and (offered is None or ref in offered)}
            if goals and not all({ref, ref.removesuffix(".targetAmount") + ".currentAmount",
                                  ref.removesuffix(".targetAmount") + ".ratio"} <= used for ref in goals):
                raise FactValidationError("missing_required_fact")
            if goals or any(available[ref].profile == "goalList" and ref.endswith(".empty") for ref in used):
                continue
            raise FactValidationError("missing_required_fact")
        if obligation == "spending_adjustment":
            for suffix in (".summary.total_income", ".summary.total_expense", ".incomeExpenseGap",
                           ".savingsCaveat", ".spendingAdjustment"):
                if not any(ref.endswith(suffix) and available[ref].profile == "profile" for ref in used):
                    raise FactValidationError("missing_required_fact")
            continue
        suffixes = required[obligation]
        if obligation in {"budget_balance", "budget_over", "category_growth_detail"}:
            applicable = {ref for ref, fact in available.items()
                          if ref.endswith(".remainingDerived" if obligation == "budget_balance" and not category
                                          else suffixes)
                          and fact.receipt in receipts and (not category or fact.public_subject
                                                            and fold(fact.public_subject) == fold(category))}
            if obligation == "budget_balance" and category:
                applicable = {ref for ref in applicable if available[ref].profile == "budgetList"}
            def equivalent(ref):
                return ref in used or ref.endswith(".remainingDerived") and ref.removesuffix("Derived") in used
            if applicable and not all(equivalent(ref) for ref in applicable):
                raise FactValidationError("missing_required_fact", result)
        if obligation == "category_rank":
            # An amount identifies a top row only when the same facet proves
            # that row's rank and all tied leaders are represented.
            for period in periods or (None,):
                highest = {ref for ref, fact in available.items() if ref.endswith(".highest")
                           and (period is None or fact.period == period)
                           and (offered is None or ref in offered)}
                if not highest or not all(ref in used or not verify_only and ref.removesuffix(".highest") + ".totalAmount" in used
                                          for ref in highest):
                    raise FactValidationError("missing_required_fact")
            continue
        if not any(ref.endswith(suffixes) or ref.endswith(".empty") and available[ref].profile
                   in {"budgetList"} and obligation.startswith("budget_") for ref in used):
            raise FactValidationError("missing_required_fact")
    if verify_only:
        return {ref: available[ref] for ref in used}
    if result and follow_up:
        text, proofs = result[-1]
        result[-1] = (f"{text}\n{follow_up}", proofs)
    return result
