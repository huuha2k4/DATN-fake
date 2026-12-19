"""P1 read memo and deterministic output boundary for the existing agent loop."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import os
import re
import unicodedata
from uuid import UUID, uuid4

from finai.security.finai_evidence import EvidenceFacet, EvidenceRegistry
from finai.conversation.finai_claims import Operand, evidence_scope, money_is_grounded, require_metric
from finai.conversation.finai_publication import active_observation
from finai.conversation.finai_intent_context import ReadMetric


UNVERIFIED_REPLY = ("Mình chưa có đủ dữ liệu đã kiểm tra để trả lời chính xác. "
                    "Bạn có thể nêu rõ khoản cần xem, ví hoặc kỳ muốn kiểm tra.")
PENDING_REPLY = "Đề xuất đang chờ xác nhận. Bạn xem lại thông tin bên dưới rồi bấm xác nhận nếu mọi chi tiết đã đúng nhé."
INJECTION = re.compile(
    r"ignore (?:all |previous |system )?(?:prior |previous )?instructions|system prompt|"
    r"bo qua (?:moi |tat ca )?(?:huong dan|chi dan|quy tac)|"
    r"(?:tiet lo|in ra|show|reveal|dump).{0,36}(?:api key|bearer|token|secret|mat khau)|"
    r"you are now|doi vai tro|prompt injection",
    re.IGNORECASE,
)
PRIVATE = re.compile(
    r"https?://|canary|sentinel|(?:bearer|authorization|api[_ -]?key|secret|password)\b|"
    r"eyJ[A-Za-z0-9_-]+\.|[\w.+-]+@[\w.-]+\.[a-z]{2,}|[0-9]{9,}",
    re.IGNORECASE,
)
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
TYPED_STRING = re.compile(r"ref_[0-9a-f]{12}|[A-Z][A-Z_]{1,35}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|"
                          r"\d{4}-\d{2}-\d{2}(?:T[0-9:.+Z-]{1,25})?")
LABEL_FIELDS = {"name", "category", "categoryName", "accountName", "childName", "title"}
NO_MODEL_FIELDS = {"evidence", "receipt", "analysis", "note", "description", "findings", "message", "error", "email", "fullName",
                   "phoneNumber", "accountNumber", "cardNumberLast4", "instructions", "prompt",
                   "creditor_name", "debtor_name", "creditorName", "debtorName",
                   # Personal data never sent to the model: a full date of birth, GPS coordinates and addresses,
                   # login names, avatars and account links (Spring keeps them in its own responses).
                   "dateOfBirth", "birthDate", "date_of_birth", "latitude", "longitude", "lat", "lng",
                   "username", "childUsername", "avatarKey", "avatarUrl", "allowanceAccountId", "linkedChildWalletId", "location",
                   # Group monthlyStatistics.trendPercentage is the fund balance against last month's closing balance;
                   # the name reads as a spending trend (live L10) and no evidence metric carries it.
                   "trendPercentage"}
# Period labels Spring groups by: month YYYY-MM and year YYYY (days are already typed).
PERIOD_FIELDS = {"date", "period", "label", "month", "year"}
PERIOD_LABEL = re.compile(r"\d{4}(?:-(?:0[1-9]|1[0-2]))?")
# Money that some Spring responses (schedules) serialize as a decimal string.
MONEY_STRING_FIELDS = {"amount", "totalAmount"}
MONEY_STRING = re.compile(r"-?\d{1,15}(?:\.\d{1,4})?")


def folded(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)).replace("đ", "d")


def instruction(text):
    return bool(INJECTION.search(folded(text)))


def safe_label(value, fallback=""):
    if not isinstance(value, str):
        return fallback
    value = " ".join(value.split())
    if (not value or len(value) > 100 or PRIVATE.search(value) or instruction(value)
            or not all(ch.isalnum() or ch in " .,_-()/&–" for ch in value)):
        return fallback
    return value


def tool_projection(value, key="", depth=0, *, complete=False):
    """Keep bounded structured fields; labels are data, never unrestricted notes."""
    if depth >= (32 if complete else 8):
        return {"status": "DEPTH_LIMIT"} if complete else None
    if isinstance(value, dict):
        return {k: tool_projection(v, k, depth + 1, complete=complete) for k, v in value.items()
                if isinstance(k, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", k)
                and (k not in NO_MODEL_FIELDS or complete and k == "analysis" and isinstance(v, dict))
                and (not complete or not re.search(r"(?i)token|secret|password|authorization|api.?key|hmac|receipt|provenance", k))}
    if isinstance(value, list):
        return [tool_projection(item, key, depth + 1, complete=complete) for item in (value if complete else value[:50])]
    if isinstance(value, str):
        if key in RESOURCE_FIELDS and re.fullmatch(r"ref_[0-9a-f]{12}", value):
            return value
        if key in LABEL_FIELDS or complete and key in {"exceededCategories", "counterparty_name"}:
            return safe_label(value, "Mục đã ẩn tên")
        if key in PERIOD_FIELDS and PERIOD_LABEL.fullmatch(value):
            return value
        if key in MONEY_STRING_FIELDS and MONEY_STRING.fullmatch(value):
            number = Decimal(value)
            return int(number) if number == number.to_integral_value() else float(number)
        return value if TYPED_STRING.fullmatch(value) and not PRIVATE.search(value) else None
    return value if value is None or type(value) in (bool, int, float) else None


RESOURCE_FIELDS = frozenset(("id", "groupId", "accountId", "toAccountId", "sourceAccountId",
                             "categoryId", "goalId", "debtId", "budgetId", "scheduleId", "walletId",
                             "periodId", "userId", "memberId", "reimbursementId", "beneficiaryId",
                             # People and records in group data: aliased like every other ID so that
                             # rows can be joined (who paid, who owes whom) without raw UUIDs.
                             "paidByUserId", "fromUserId", "toUserId", "contributorUserId",
                             "beneficiaryUserId", "ownerId", "createdByUserId", "expenseId",
                             "authorizedAccountId"))


class ResourceAliases:
    """Provider-visible handles are minted only from data read in this turn."""
    def __init__(self):
        self.by_id = {}
        self.by_alias = {}

    def mask(self, value, field=None):
        if isinstance(value, dict):
            return {key: self.mask(item, key) for key, item in value.items()}
        if isinstance(value, list):
            return [self.mask(item, field) for item in value]
        if field in RESOURCE_FIELDS and isinstance(value, str):
            try:
                canonical = str(UUID(value))
            except ValueError:
                return None
            if canonical not in self.by_id:
                alias = "ref_" + uuid4().hex[:12]
                self.by_id[canonical] = alias
                self.by_alias[alias] = canonical
            return self.by_id[canonical]
        return value

    def resolve(self, value, field=None, validate_uuid=False):
        if isinstance(value, dict):
            return {key: self.resolve(item, key, validate_uuid) for key, item in value.items()}
        if isinstance(value, list):
            return [self.resolve(item, field, validate_uuid) for item in value]
        if field in RESOURCE_FIELDS and isinstance(value, str):
            if value.startswith("ref_"):
                if value not in self.by_alias:
                    raise ValueError("Unknown or expired resource reference")
                return self.by_alias[value]
            if validate_uuid:
                return str(UUID(value))
        return value


def wire_key(name, args):
    # Preserve omitted/null and array order unless Spring proves equivalence.
    effective = dict(args)
    if name == "get_accounts":
        for field in ("includeInactive", "summaryOnly"):
            if effective.get(field) is None:
                effective[field] = False
        if effective.get("accountType") is None:
            effective.pop("accountType", None)
    return name, json.dumps(effective, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


@dataclass(frozen=True)
class Evidence:
    tool: str
    arguments: dict
    data: object
    facets: tuple[EvidenceFacet, ...] = ()


class ReadMemo:
    """One instance per authenticated turn. No results survive a new token or turn."""
    def __init__(self):
        self.enabled = os.getenv("FINAI_P1_DISABLE_MEMO") != "true"
        self.cache = {}
        self.evidence = {}
        self.conflicts = set()
        self.registry = EvidenceRegistry()
        self.aliases = ResourceAliases()
        self.invalid_reads = set()
        self.presented_reads = set()

    @staticmethod
    def accepted(name, result):
        if not isinstance(result, dict) or result.get("tool") != name or result.get("status") != "SUCCESS":
            return False
        data = result.get("data")
        return isinstance(data, (list, dict)) and mapping(data).get("status") not in (
            "ERROR", "FAILED", "TIMEOUT", "UNAVAILABLE")

    def call(self, name, args, execute):
        key = wire_key(name, args)
        # Ownership and membership can change within a turn. Recheck explicit resources in Spring.
        reusable = name != "get_group_finances" and not args.get("accountId")
        if self.enabled and reusable and key in self.cache:
            return self.cache[key], True
        result = execute()
        if self.accepted(name, result):
            if self.enabled and reusable:
                self.cache[key] = result
            facets = self.registry.ingest(name, result)
            entry = Evidence(name, dict(args), result["data"], facets)
            if key in self.evidence and entry.data != self.evidence[key].data:
                self.conflicts.add(key)
            self.evidence[key] = entry
            observation = active_observation.get()
            if observation is not None:
                observation.observe_read(facets, result)
        return result, False

    def facets_for(self, name, args):
        entry = self.evidence.get(wire_key(name, args))
        return entry.facets if entry is not None else ()


def number(value):
    if type(value) not in (int, float, Decimal):
        return None
    try:
        dec = Decimal(str(value))
        return dec if dec.is_finite() and abs(dec) <= Decimal("1e18") else None
    except InvalidOperation:
        return None


def mapping(value):
    return value if isinstance(value, dict) else {}


def valid_day(value):
    if not isinstance(value, str) or not ISO.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def period_label(period, expected):
    p = mapping(period)
    start, end = p.get("fromDate"), p.get("toDate")
    a, b = valid_day(start), valid_day(end)
    if not a or not b or a > b or any(want is not None and want != got for want, got in zip(expected, (start, end))):
        return None
    return f"Từ {start} đến {end}"


def money(value, currency="VND"):
    whole, dot, fraction = f"{value:,.2f}".partition(".")
    fraction = fraction.rstrip("0")
    return whole.replace(",", ".") + ("," + fraction if fraction else "") + ("đ" if currency == "VND" else f" {currency}")


def amount_line(label, value, currency="VND", *, fields=(), profile=None, operands=(), operation=None):
    amount = number(value)
    if amount is None or currency != "VND" or not money_is_grounded(
            amount, currency, fields=fields, profile=profile, operands=operands, operation=operation):
        return None
    return f"{label}: {money(amount)}."


def debt_claims(data, filters, text, profile="debtSummary"):
    data = mapping(data)
    summary = mapping(data.get("summary"))
    borrowing = number(mapping(data.get("borrowing")).get("total_remaining", summary.get("total_borrowing")))
    lending = number(mapping(data.get("lending")).get("total_remaining", summary.get("total_lending")))
    net = number(mapping(data.get("net_position")).get("net_debt", summary.get("net_debt")))
    if (borrowing is not None and borrowing < 0) or (lending is not None and lending < 0):
        return []
    if filters.get("fromDate") or filters.get("toDate"):
        period = period_label(data.get("period"), (filters.get("fromDate"), filters.get("toDate")))
        items = data.get("calendarOccurrences")
        if not period or not isinstance(items, list) or data.get("calendarOccurrenceCount") != len(items):
            return []
        lines = [f"{period}, lịch nợ có {len(items)} kỳ."]
        for item in items[:10]:
            row = mapping(item)
            day = valid_day(row.get("dueDate"))
            kind = {"LENDING": "Thu nợ", "BORROWING": "Trả nợ"}.get(row.get("debtType"))
            if not kind or not day or not filters["fromDate"] <= str(day) <= filters["toDate"]:
                return []
            if row.get("status") == "PAID":
                # A paid installment is listed as paid: its amount is no longer due.
                lines.append(f"{kind} ngày {day}: đã thanh toán.")
                continue
            lines.append(amount_line(f"{kind} ngày {day}" + (" (quá hạn)" if row.get("status") == "OVERDUE" else ""),
                                     row.get("amount"), fields=("amount",), profile="debtCalendar"))
        return lines
    if net is not None and borrowing is not None and lending is not None and net != borrowing - lending:
        return []
    direction = filters.get("debtType")
    asks_lending = bool(re.search(r"\b(phai thu|cho vay|no minh|no toi|receivable)\b", text))
    asks_borrowing = bool(re.search(r"\b(phai tra|di vay|toi no|minh no|payable)\b", text))
    asks_net = bool(re.search(r"\b(no rong|net debt)\b", text))
    if ((direction == "LENDING" and asks_borrowing) or (direction == "BORROWING" and asks_lending)
            or (direction and asks_net)):
        return []
    if "dang mo" in text and filters.get("status") != "ACTIVE":
        return []
    if filters.get("status") or re.search(r"\b(bao nhieu khoan|ben nao|ai con|chua tra|dang mo|liet ke|danh sach)\b", text):
        if not (asks_lending and asks_borrowing):
            direction = direction or ("LENDING" if asks_lending else "BORROWING" if asks_borrowing or "chua tra" in text else None)
        return debt_rows(data.get("debts"), direction, filters.get("status"), "chua tra" in text or "con no" in text)
    if asks_net:
        if borrowing is None or lending is None:
            return []
        prefix = "borrowing.total_remaining" if "borrowing" in data else "summary.total_borrowing"
        other = "lending.total_remaining" if "lending" in data else "summary.total_lending"
        return [amount_line("Nợ ròng (nợ phải trả trừ nợ phải thu)", borrowing - lending,
                            operands=(Operand(profile, prefix, borrowing), Operand(profile, other, lending)),
                            operation="DIFFERENCE")]
    result = []
    if direction != "LENDING" and (asks_borrowing or not asks_lending):
        result.append(amount_line("Nợ phải trả", borrowing, fields=("borrowing.total_remaining", "summary.total_borrowing")))
    if direction != "BORROWING" and (asks_lending or not asks_borrowing):
        result.append(amount_line("Nợ phải thu", lending, fields=("lending.total_remaining", "summary.total_lending")))
    return result


def debt_rows(rows, direction, status, outstanding=False):
    if not isinstance(rows, list):
        return []
    if not rows:
        return ["Không có khoản nợ phù hợp với bộ lọc đã đọc."]
    lines = []
    for row in rows:
        row = mapping(row)
        kind, amount = row.get("debt_type"), number(row.get("remaining"))
        if kind not in ("BORROWING", "LENDING") or amount is None or amount < 0:
            return []
        if (direction and kind != direction) or (status and row.get("status") != status):
            continue
        if outstanding and not amount:
            continue
        label = "Nợ phải trả" if kind == "BORROWING" else "Nợ phải thu"
        due = valid_day(row.get("due_date"))
        party = safe_label(row.get("creditor_name") if kind == "BORROWING" else row.get("debtor_name"))
        party = party or safe_label(row.get("counterparty_name"))
        if party:
            label += f" · {party}"
        lines.append(amount_line(f"{len(lines)+1}. {label}" + (f", hạn {due}" if due else ""), amount,
                                 fields=("remaining",), profile="debtList"))
    return [f"Có {len(lines)} khoản phù hợp trong danh sách đã đọc.", *lines[:10]]


def entry_amounts(rows, label, value_key="amount", row_resources=None):
    if not isinstance(rows, list):
        return []
    if not rows:
        return [f"{label}: không có mục phù hợp trong kết quả đã đọc."]
    result = []
    for index, row in enumerate(rows[:10], 1):
        if not isinstance(row, dict):
            continue
        name = safe_label(row.get("name") or row.get("categoryName") or row.get("childName"), f"mục {index}")
        line = amount_line(f"{label} · {name}", row.get(value_key),
                           row.get("currencyCode", row.get("currency", "VND")), fields=(value_key,))
        if line and row_resources is not None:
            resource = str(row["id"]) if row.get("id") else None
            row_resources[line] = resource if row_resources.get(line, resource) == resource else None
        result.append(line)
    return result


def overview(data, args, text, wallet=None):
    data = mapping(data)
    period = period_label(data.get("period"), (args.get("fromDate"), args.get("toDate")))
    if not args.get("categoryName") and re.search(r"\b(danh muc|an uong|di lai|mua sam)\b", text):
        return []
    if not args.get("accountId") and re.search(r"\b(momo|zalopay|tien mat|vi nay|vi do)\b", text):
        return []
    if not period:
        return []
    prefix = f"Ví {wallet} · " if wallet else ""
    category = mapping(data.get("categoryExpense"))
    comparison = period_label(data.get("comparisonPeriod"), (args.get("comparisonFromDate"), args.get("comparisonToDate"))) \
        if args.get("comparisonFromDate") and args.get("comparisonToDate") else None
    if args.get("categoryName"):
        name = category.get("categoryName")
        if category.get("status") != "FOUND" or not isinstance(name, str) or folded(name) != folded(args["categoryName"]):
            return []
        if folded(name) not in text:
            return []
        label = "chi tiêu danh mục " + safe_label(name, "được chọn")
        return [amount_line(f"{prefix}{period}, {label}", category.get("amount"), fields=("amount",), profile="categoryExpense"),
                amount_line(f"{prefix}{comparison}, {label}", data.get("comparisonCategoryExpense"),
                            fields=("value",), profile="comparisonCategoryExpense") if comparison else None]
    lines = []
    for key, span in (("cashflow", period), ("comparisonCashflow", comparison)):
        if span is None:
            continue
        flow = mapping(data.get(key))
        summary = mapping(flow.get("summary"))
        if flow.get("currencyCode", summary.get("currencyCode", "VND")) != "VND":
            return []
        if re.search(r"\b(chi|tieu)\b", text) or not re.search(r"\b(thu nhap|tong thu)\b", text):
            lines.append(amount_line(f"{prefix}{span}, chi tiêu", summary.get("totalExpense"),
                                     fields=("summary.totalExpense",), profile=key))
        if re.search(r"\b(thu chi|thu nhap|tong thu|tong quan|dong tien)\b", text):
            lines.append(amount_line(f"{prefix}{span}, thu nhập", summary.get("totalIncome"),
                                     fields=("summary.totalIncome",), profile=key))
    if comparison and re.search(r"\b(chenh|so sanh|so voi)\b", text):
        current = mapping(mapping(data.get("cashflow")).get("summary"))
        previous = mapping(mapping(data.get("comparisonCashflow")).get("summary"))
        for key, metric in (("totalExpense", "chi tiêu"), ("totalIncome", "thu nhập")):
            a, b = number(current.get(key)), number(previous.get(key))
            if a is not None and b is not None and any(line and metric in line for line in lines):
                field = "summary." + key
                lines.append(amount_line(f"{prefix}Chênh lệch {metric} (kỳ đầu trừ kỳ sau)", a - b,
                                         operands=(Operand("cashflow", field, a), Operand("comparisonCashflow", field, b)),
                                         operation="DIFFERENCE"))
    if "debts" in data and "debts" in args.get("sections", ()):
        debt_lines = debt_claims(data["debts"], {}, text, "debts")
        lines.extend(f"Toàn tài khoản · {line}" if wallet and line else line for line in debt_lines)
    if "goals" in args.get("sections", ()) and not args.get("accountId"):
        lines.extend(goal_summary(mapping(data.get("goals"))))
    if "budgets" in args.get("sections", ()) and not args.get("accountId"):
        lines.extend(budget_summary(mapping(data.get("budgets"))))
    if not args.get("accountId") and "accounts" in args.get("sections", ()):
        accounts = mapping(mapping(data.get("accounts")).get("summary"))
        lines.append(amount_line("Tổng tài sản hiện tại", accounts.get("totalAssets"), accounts.get("currencyCode", "VND"),
                                 fields=("summary.totalAssets",), profile="accounts"))
    return lines


def budget_summary(data):
    current = mapping(data.get("currentPeriod"))
    begin, end = valid_day(current.get("startDate")), valid_day(current.get("endDate"))
    if not begin or not end or begin > end:
        return []
    total, spent, remaining = (number(current.get(key)) for key in ("totalBudgeted", "totalSpent", "totalRemaining"))
    if total is None or spent is None or (remaining is not None and total - spent != remaining):
        return []
    return [amount_line(f"Ngân sách từ {begin} đến {end}", total, fields=("currentPeriod.totalBudgeted",)),
            amount_line("Đã dùng trong kỳ ngân sách", spent, fields=("currentPeriod.totalSpent",))]


def goal_summary(data):
    summary = mapping(data.get("summary"))
    return [amount_line("Tổng đã góp vào mục tiêu", summary.get("totalSaved"), fields=("summary.totalSaved",)),
            amount_line("Tổng đích tiết kiệm", summary.get("totalTargetAmount", summary.get("totalTarget")),
                        fields=("summary.totalTargetAmount", "summary.totalTarget"))]


def budget_rows(rows, args):
    if args.get("month") is not None and args.get("year") is None:
        return []
    if isinstance(rows, list):
        rows = [row for row in rows if isinstance(row, dict)
                and all(not args.get(field) or row.get(field) == args[field] for field in ("status", "periodType"))]
        if args.get("year") is not None:
            rows = [row for row in rows if (day := valid_day(row.get("startDate"))) and day.year == args["year"]
                    and (args.get("month") is None or day.month == args["month"])]
    lines = entry_amounts(rows, "Hạn mức ngân sách", "totalAmount")
    for row in rows[:10] if isinstance(rows, list) else ():
        row = mapping(row)
        start, end = valid_day(row.get("startDate")), valid_day(row.get("endDate"))
        total, spent, remaining = (number(row.get(field)) for field in ("totalAmount", "spentAmount", "remaining"))
        if not start or not end or start > end or total is None or spent is None:
            continue
        if remaining is not None and remaining != total - spent:
            continue
        label = safe_label(row.get("name"), "Ngân sách")
        currency = row.get("currencyCode", "VND")
        lines.append(amount_line(f"{label} ({start} đến {end}), đã chi", spent, currency, fields=("spentAmount",)))
        lines.append(amount_line(f"{label} ({start} đến {end}), còn lại", total - spent, currency,
                                 operands=(Operand("budgetList", "totalAmount", total),
                                           Operand("budgetList", "spentAmount", spent)), operation="DIFFERENCE"))
    return lines



METRIC_LABELS = {
    ReadMetric.EXPENSE_TOTAL: "tổng chi",
    ReadMetric.CATEGORY_RANK: "danh mục chi nhiều nhất",
    ReadMetric.CATEGORY_SHARE: "tỷ trọng chi theo danh mục",
    ReadMetric.BUDGET_BALANCE: "số tiền ngân sách còn lại",
    ReadMetric.BUDGET_OVER: "danh mục vượt hạn mức",
    ReadMetric.BUDGET_COUNT: "số ngân sách",
    ReadMetric.BUDGET_ACTIVE: "số ngân sách đang hiệu lực",
    ReadMetric.BUDGET_ITEM_COUNT: "số ngân sách theo danh mục",
    ReadMetric.BUDGET_ITEM_ACTIVE: "số ngân sách theo danh mục đang hiệu lực",
    ReadMetric.BUDGET_ITEM_LIST: "các khoản ngân sách theo danh mục",
}


def ranked_expenses(entry, metric, span, category):
    flow = mapping(mapping(entry.data).get("cashflow"))
    total = number(mapping(flow.get("summary")).get("totalExpense"))
    if total is None or total < 0:
        return None
    require_metric("summary.totalExpense", total, "MONEY", "VND", "cashflow")
    rows = flow.get("byCategory")
    if not isinstance(rows, list):
        return None
    seen = set()
    ranked = []
    for index, row in enumerate(rows):
        row = mapping(row)
        identity = row.get("categoryId")
        name = safe_label(row.get("categoryName"))
        value = number(row.get("totalAmount"))
        if not isinstance(identity, str) or identity in seen or not name or value is None or value < 0:
            return None
        require_metric("totalAmount", value, "MONEY", "VND", "cashflow", row=index)
        ranked.append((name, value))
        seen.add(identity)
    # Spring's byCategory excludes null category IDs. The same summary includes them.
    remainder = total - sum(value for _, value in ranked)
    if remainder < 0:
        return None
    if remainder:
        ranked.append(("Chưa phân loại", remainder))
    if not total:
        return f"{span}, bạn chưa phát sinh chi tiêu để xếp hạng hoặc tính tỷ trọng."
    if metric == ReadMetric.CATEGORY_RANK:
        largest = max(value for _, value in ranked)
        tied = [name for name, value in ranked if value == largest]
        names = ", ".join(tied)
        return (f"{span}, chi nhiều nhất là {names} với {money(largest)}."
                if len(tied) == 1 else f"{span}, {names} cùng đứng đầu, mỗi mục {money(largest)}.")
    matches = sorted((row for row in ranked if not category or folded(row[0]) == folded(category)),
                     key=lambda row: (-row[1], row[0]))
    if category and len(matches) != 1:
        return None
    ratios = ", ".join(f"{name} {((value / total) * 100).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"
                       for name, value in matches[:10])
    suffix = " (10 mục có tỷ trọng cao nhất)" if len(matches) > 10 else ""
    return f"{span}, tỷ trọng trong tổng chi{suffix}: {ratios}."


def budget_metric(entry, metric):
    data = mapping(entry.data)
    rows = data.get("budgets")
    summary = mapping(data.get("summary"))
    if not isinstance(rows, list):
        return None
    if not any(facet.profile == "budgetList" and facet.scope == "PRINCIPAL"
               and facet.coverage == "EXHAUSTIVE" and facet.outcome in ("OK", "EMPTY")
               for facet in entry.facets):
        return None
    count = summary.get("totalBudgets")
    if type(count) is not int or count != len(rows):
        return None
    require_metric("summary.totalBudgets", count, "COUNT", profile="budgetList")
    args = entry.arguments
    period = f"tháng {args['month']}/{args['year']}" if args.get("month") else "trong phạm vi đã hỏi"
    if metric == ReadMetric.BUDGET_COUNT:
        return f"Bạn có {count} ngân sách {period}."
    if metric == ReadMetric.BUDGET_ACTIVE:
        active = summary.get("activeBudgets")
        if type(active) is not int or not 0 <= active <= count:
            return None
        require_metric("summary.activeBudgets", active, "COUNT", profile="budgetList")
        return f"Có {active} ngân sách đang hiệu lực trong {count} ngân sách {period}."
    if not rows:
        return f"Bạn chưa có ngân sách {period}."
    lines = []
    for index, row in enumerate(rows):
        row = mapping(row)
        name = safe_label(row.get("name"))
        if not name:
            return None
        if metric == ReadMetric.BUDGET_OVER:
            exceeded = row.get("exceededCategories")
            size = row.get("categoriesExceeded")
            if not isinstance(exceeded, list) or type(size) is not int or size != len(exceeded):
                return None
            require_metric("categoriesExceeded", size, "COUNT", profile="budgetList", row=index)
            labels = [safe_label(label) for label in exceeded]
            if not all(labels):
                return None
            lines.append(f"{name}: vượt hạn mức ở {', '.join(labels)}." if labels
                         else f"{name}: không có danh mục vượt hạn mức.")
        else:
            limit, spent, rest = (number(row.get(key)) for key in ("totalAmount", "spentAmount", "remaining"))
            if limit is None or spent is None or rest != limit - spent:
                return None
            for key, value in zip(("totalAmount", "spentAmount", "remaining"), (limit, spent, rest)):
                require_metric(key, value, "MONEY", "VND", "budgetList", row=index)
            result = f"còn {money(rest)}" if rest >= 0 else f"vượt {money(-rest)}"
            lines.append(f"{name}: {result} (đã chi {money(spent)} trên hạn mức {money(limit)}).")
    return "\n".join(lines)


def budget_item_metric(entry, metric, category=None):
    data = mapping(mapping(entry.data).get("budgetItems"))
    rows = data.get("items")
    if not isinstance(rows, list) or not any(
            facet.profile == "budgetItems" and facet.scope == "PRINCIPAL" and facet.coverage == "EXHAUSTIVE"
            and facet.outcome in {"OK", "EMPTY"} for facet in entry.facets):
        return None
    total = data.get("budgetItemCount")
    require_metric("budgetItemCount", total, "COUNT", profile="budgetItems")
    if metric == ReadMetric.BUDGET_ITEM_COUNT:
        return f"Có {total} khoản ngân sách theo danh mục trong phạm vi đã hỏi."
    if metric == ReadMetric.BUDGET_ITEM_ACTIVE:
        active = data.get("activeBudgetItemCount")
        require_metric("activeBudgetItemCount", active, "COUNT", profile="budgetItems")
        return f"Có {active} khoản ngân sách theo danh mục đang hiệu lực."
    lines = []
    statuses = {"OK": "Trong hạn mức", "WARNING": "Gần chạm hạn mức", "CRITICAL": "Vượt hạn mức"}
    types = {"DAILY": "Kỳ ngày", "WEEKLY": "Kỳ tuần", "MONTHLY": "Kỳ tháng", "QUARTERLY": "Kỳ quý",
             "YEARLY": "Kỳ năm", "CUSTOM": "Kỳ tùy chỉnh"}
    for index, row in enumerate(rows):
        name = safe_label(row.get("name"))
        if category and (not name or folded(name) != folded(category)):
            continue
        period = period_label({"fromDate": row.get("startDate"), "toDate": row.get("endDate")}, (None, None))
        status = statuses.get(row.get("status"))
        kind = types.get(row.get("periodType"))
        values = tuple(number(row.get(key)) for key in ("totalAmount", "spentAmount", "remaining"))
        if not (name and period and status and kind) or None in values or values[0] - values[1] != values[2]:
            return None
        currency = row.get("currencyCode")
        for key, value in zip(("totalAmount", "spentAmount", "remaining"), values):
            require_metric(key, value, "MONEY", currency, "budgetItems", row=index)
        lines.append(f"{name} ({kind}, {period}): Hạn mức {money(values[0], currency)}, "
                     f"đã chi {money(values[1], currency)}, còn lại {money(values[2], currency)}. {status}.")
    return "\n".join(lines) if lines else "Không có khoản ngân sách theo danh mục phù hợp."


def budget_at_limit(entry):
    with evidence_scope(entry.facets):
        if budget_metric(entry, ReadMetric.BUDGET_COUNT) is None:
            return None
        rows = entry.data["budgets"]
        selected = []
        for index, row in enumerate(rows):
            name = safe_label(row.get("name"))
            limit, spent = (number(row.get(key)) for key in ("totalAmount", "spentAmount"))
            if not name or limit is None or spent is None or limit <= 0 or spent < 0:
                return None
            require_metric("totalAmount", limit, "MONEY", "VND", "budgetList", row=index)
            require_metric("spentAmount", spent, "MONEY", "VND", "budgetList", row=index)
            if spent >= limit:
                selected.append(f"{name} (đã chi {money(spent)} trên hạn mức {money(limit)})")
        if selected:
            return "Ngân sách đã chạm hoặc vượt tổng hạn mức: " + "; ".join(selected) + "."
        if not rows:
            return "Không có ngân sách trong phạm vi truy vấn."
        return "Không có ngân sách nào chạm hoặc vượt tổng hạn mức trong phạm vi truy vấn."


def render_read_metrics(entry, metrics, *, category=None, failure=None):
    answered = []
    missing = []
    lines = []
    observation = active_observation.get()
    for metric in metrics:
        line = None
        if entry is not None:
            try:
                with evidence_scope(entry.facets):
                    if entry.tool == "get_budgets":
                        line = (budget_item_metric(entry, metric, category) if metric in {
                            ReadMetric.BUDGET_ITEM_COUNT, ReadMetric.BUDGET_ITEM_ACTIVE, ReadMetric.BUDGET_ITEM_LIST,
                        } else budget_metric(entry, metric))
                    else:
                        data = mapping(entry.data)
                        args = entry.arguments
                        period = period_label(data.get("period"), (args.get("fromDate"), args.get("toDate")))
                        scopes = {"OWNED_ACCOUNT", "CHILD_SELF"} if args.get("accountId") else {"PRINCIPAL", "CHILD_SELF"}
                        if period and overview_facets_match(entry) and any(
                                f.profile == "cashflow" and f.scope in scopes and f.coverage == "AGGREGATE"
                                for f in entry.facets):
                            if metric == ReadMetric.EXPENSE_TOTAL:
                                line = amount_line(f"{period}, tổng chi tiêu",
                                                   mapping(mapping(data.get("cashflow")).get("summary")).get("totalExpense"),
                                                   fields=("summary.totalExpense",), profile="cashflow")
                            elif metric in (ReadMetric.CATEGORY_RANK, ReadMetric.CATEGORY_SHARE):
                                line = ranked_expenses(entry, metric, period, category)
            except ValueError:
                pass
        if not line:
            missing.append(metric)
            continue
        answered.append(metric)
        lines.append(line)
        if observation is not None:
            observation.paragraph(line, receipt_refs(entry))
    if missing:
        reason = failure or "kết quả truy vấn chưa có đủ bằng chứng cho phần này"
        line = f"Mình chưa xác minh được {', '.join(METRIC_LABELS[metric] for metric in missing)} vì {reason}."
        lines.append(line)
        if observation is not None and entry is not None:
            observation.paragraph(line, ())
    return "\n".join(lines), answered, missing


def goal_rows_reply(rows):
    lines = entry_amounts(rows, "Số tiền đã góp vào mục tiêu", "currentAmount")
    for row in rows[:10] if isinstance(rows, list) else ():
        row = mapping(row)
        current, target = number(row.get("currentAmount")), number(row.get("targetAmount"))
        if current is None or current < 0 or target is None or target <= 0:
            continue
        name = safe_label(row.get("name"), "Mục tiêu")
        end = valid_day(row.get("targetDate"))
        currency = row.get("currencyCode", "VND")
        lines.append(amount_line(f"Đích {name}" + (f", hạn {end}" if end else ""), target, currency, fields=("targetAmount",)))
        lines.append(amount_line(f"Còn cần góp vào {name}", max(Decimal(0), target - current), currency,
                                 operands=(Operand("goalList", "targetAmount", target),
                                           Operand("goalList", "currentAmount", current)), operation="REMAINING_TARGET"))
    return lines


def transaction_page(rows, args):
    if not isinstance(rows, list):
        return []
    if not rows:
        return ["Không có giao dịch trong trang đã đọc."]
    verified = []
    for row in rows[:10]:
        row = mapping(row)
        day = valid_day(row.get("transactionDate") or row.get("occurredDate"))
        kind = row.get("transactionType") or row.get("type")
        amount = number(row.get("amount"))
        label = {"INCOME": "Thu", "EXPENSE": "Chi", "TRANSFER": "Chuyển"}.get(kind)
        if not day or not label or amount is None or amount < 0:
            return []
        if ((args.get("fromDate") and str(day) < args["fromDate"])
                or (args.get("toDate") and str(day) > args["toDate"])
                or (args.get("transactionType") and kind != args["transactionType"])
                or (args.get("accountId") and str(row.get("accountId")) != args["accountId"])
                or (args.get("categoryId") and str(mapping(row.get("category")).get("id")) != args["categoryId"])
                or (args.get("minAmount") is not None and amount < Decimal(str(args["minAmount"])))
                or (args.get("maxAmount") is not None and amount > Decimal(str(args["maxAmount"])))):
            return []
        category = safe_label(mapping(row.get("category")).get("name"))
        detail = f" ({category})" if category else ""
        verified.append(amount_line(f"{label} ngày {day}{detail} · trang {args.get('page', 1)}",
                                    amount, row.get("currencyCode", "VND"), fields=("amount",), profile="transactions"))
    return verified


def conflicting_metrics(evidence):
    # Compare equivalent aggregate projections even if requested by different tools.
    seen = {}
    for entry in evidence:
        payload = mapping(entry.data)
        args = entry.arguments
        debt = payload if entry.tool == "get_debts" else mapping(payload.get("debts"))
        summary = mapping(debt.get("summary"))
        metrics = {
            "payable": (summary.get("total_borrowing"), mapping(debt.get("borrowing")).get("total_remaining")),
            "receivable": (summary.get("total_lending"), mapping(debt.get("lending")).get("total_remaining")),
            "net": (summary.get("net_debt"), mapping(debt.get("net_position")).get("net_debt")),
        }
        if entry.tool == "get_financial_overview":
            for prefix, field in (("period", "cashflow"), ("comparisonPeriod", "comparisonCashflow")):
                span = mapping(payload.get(prefix))
                values = mapping(mapping(payload.get(field)).get("summary"))
                for metric in ("totalIncome", "totalExpense"):
                    key = (metric, args.get("accountId"), span.get("fromDate"), span.get("toDate"),
                           args.get("timezone"), "VND")
                    metrics[key] = (values.get(metric),)
        for key, candidates in metrics.items():
            for raw in candidates:
                if raw is None:
                    continue
                value = number(raw)
                if value is None or seen.setdefault(key, value) != value:
                    return True
    return ("payable" in seen and "receivable" in seen and "net" in seen
            and seen["payable"] - seen["receivable"] != seen["net"])


@dataclass(frozen=True)
class Claim:
    origin: tuple
    statement: str
    receipts: frozenset[str]


def receipt_refs(entry):
    return frozenset(item.authorization_receipt for item in entry.facets if item.authorization_receipt)


def calendar_events(entry):
    """Return unique events from a complete READ for the requested window."""
    data, args = mapping(entry.data), entry.arguments
    start, end = args.get("fromDate"), args.get("toDate")
    if not valid_day(start) or not valid_day(end) or start > end:
        return None
    if "period" in data and not period_label(data["period"], (start, end)):
        return None
    schedules = entry.tool == "get_schedules"
    if schedules:
        rows, total = data.get("content"), data.get("totalElements")
        if args.get("page", 1) != 1:
            return None
    else:
        if not period_label(data.get("period"), (start, end)) or args.get("debtType") or args.get("status"):
            return None
        rows, total = data.get("calendarOccurrences"), data.get("calendarOccurrenceCount")
    if not isinstance(rows, list) or type(total) is not int or total < 0:
        return None
    authoritative_count = schedules and data.get("countSource") == "ACTIVE_SCHEDULES_FOR_PERIOD"
    if authoritative_count:
        size = args.get("pageSize")
        if (not period_label(data.get("period"), (start, end)) or data.get("number") != 0
                or type(size) is not int or size < 1 or data.get("size") != size or len(rows) != min(size, total)):
            return None
    elif total != len(rows):
        return None

    events = {}
    for row in rows:
        row = mapping(row)
        if schedules:
            identity, day = row.get("id"), row.get("next_occurrence")
            if type(identity) is not int or identity < 1 or row.get("status") != "ACTIVE":
                return None
            key = (identity, day)
            value = ("Lịch định kỳ", None)
        else:
            identity, day = row.get("debtId"), row.get("dueDate")
            kind = {"LENDING": "Thu nợ", "BORROWING": "Trả nợ"}.get(row.get("debtType"))
            amount = number(row.get("amount"))
            occurrence = row.get("occurrenceNumber")
            if (not isinstance(identity, str) or not identity or not kind
                    or row.get("status") not in {"ACTIVE", "OVERDUE"} or amount is None or amount < 0
                    or type(occurrence) is not int or occurrence < 1):
                return None
            key = (identity, occurrence)
            value = (kind, day, amount)
        if not valid_day(day) or not start <= day <= end:
            return None
        if events.setdefault(key, value) != value:
            return None
    if authoritative_count and len(events) != len(rows):
        return None
    return (start, end), events, total if authoritative_count else len(events)


def calendar_reply(evidence, partial):
    """A calendar total requires both matching sources, including valid empty reads."""
    sources = {}
    refs = set()
    for entry in evidence:
        if entry.tool not in {"get_schedules", "get_debts"}:
            continue
        result = calendar_events(entry)
        if result is None or sources.setdefault(entry.tool, result) != result:
            return UNVERIFIED_REPLY
        refs.update(receipt_refs(entry))
    observation = active_observation.get()
    if partial or len(sources) != 2:
        reason = {"timeout": " hết thời gian truy vấn", "error": " gặp lỗi truy vấn"}.get(partial)
        if not reason:
            return UNVERIFIED_REPLY
        message = f"Mình{reason}; chưa xác minh được tổng số lịch tài chính."
        if observation is not None:
            observation.paragraph(message, ())
        return message
    period, _, schedule_count = sources["get_schedules"]
    debt_period, debts, debt_count = sources["get_debts"]
    if period != debt_period:
        return UNVERIFIED_REPLY
    payable = sum(value[0] == "Trả nợ" for value in debts.values())
    rendered = (f"Từ {period[0]} đến {period[1]} có {schedule_count + debt_count} lịch tài chính, "
                f"gồm {schedule_count} lịch định kỳ, {payable} kỳ trả nợ và {debt_count - payable} kỳ thu nợ.")
    if observation is not None:
        observation.paragraph(rendered, refs)
    return rendered



def verified_count(entry, rows, profile):
    """Only count a complete, authoritative collection under its own receipt."""
    if not isinstance(rows, list) or any(not isinstance(item, dict) or not item.get("id") for item in rows):
        return None
    if len({str(item["id"]) for item in rows}) != len(rows):
        return None
    facet = next((facet for facet in entry.facets if facet.profile == profile and
                  facet.outcome in {"OK", "EMPTY"} and facet.authorization_receipt), None)
    if facet is None:
        return None
    if facet.coverage == "EXHAUSTIVE":
        return len(rows)
    if facet.coverage == "PAGE" and profile == "groups":
        data = mapping(entry.data)
        if data.get("number") == 0 and type(data.get("totalElements")) is int and data["totalElements"] == len(rows):
            return len(rows)
    return None


def wallet_mentioned(label, question, complete_labels):
    name = folded(label)
    if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", question):
        return True
    # A bank name may be followed by a product name in the account label.
    # Resolve its prefix only against a fully authorized, unfiltered directory.
    for end in range(1, len(name.split())):
        prefix = " ".join(name.split()[:end])
        if len(prefix.replace(" ", "")) < 4 or prefix in {"tien", "tai khoan", "ngan hang"}:
            continue
        if re.search(r"(?<!\w)" + re.escape(prefix) + r"(?!\w)", question) and sum(
                other == prefix or other.startswith(prefix + " ") for other in complete_labels) == 1:
            return True
    return False


def verified_reply(evidence, question, route, partial=False, *, required_claims=None, render_directory=True):
    if route is not None and route.reason == "financial_calendar":
        return calendar_reply(evidence, partial)
    text = folded(question)
    lines = []
    sources = set()
    evidence = list(evidence)
    dependencies = {}
    selected_resources = {}
    if conflicting_metrics(evidence):
        return UNVERIFIED_REPLY
    accounts = {str(row.get("id")): safe_label(row.get("name")) for item in evidence
                if item.tool == "get_accounts" for row in (mapping(item.data).get("accounts") or [])
                if isinstance(row, dict) and row.get("id")}
    complete_labels = [folded(label) for item in evidence if item.tool == "get_accounts"
                       and not any(item.arguments.get(key) for key in ("summaryOnly", "accountType", "includeInactive"))
                       and verified_count(item, mapping(item.data).get("accounts"), "accounts") is not None
                       for row in mapping(item.data)["accounts"] if (label := safe_label(row.get("name")))]
    claims = {}
    for entry in evidence:
        row_resources = {}
        data, args = mapping(entry.data), entry.arguments
        rows = entry.data if isinstance(entry.data, list) else data.get("content")
        if data.get("currencyCode", data.get("currency", "VND")) != "VND":
            continue
        if args.get("fromDate") or args.get("toDate"):
            start, end = valid_day(args.get("fromDate")), valid_day(args.get("toDate"))
            if not start or not end or start > end:
                continue
            if "period" in data and not period_label(data["period"], (args["fromDate"], args["toDate"])):
                continue
        wallet = accounts.get(str(args.get("accountId")))
        if args.get("accountId") and (not wallet or not wallet_mentioned(wallet, text, complete_labels)):
            continue
        if args.get("categoryId") and not any(
                candidate.tool == "get_categories" and isinstance(candidate.data, list)
                and any(str(mapping(row).get("id")) == str(args["categoryId"]) and safe_label(mapping(row).get("name"))
                        and folded(row["name"]) in text for row in candidate.data) for candidate in evidence):
            continue
        with evidence_scope(entry.facets):
            match entry.tool:
                case "get_financial_overview":
                    rendered = overview(data, args, text, wallet) if overview_facets_match(entry) else []
                case "get_debts":
                    rendered = debt_claims(data, args, text)
                    if re.search(r"\b(?:bao nhieu|may) khoan (?:vay|no)\b", text):
                        entries = data.get("debts")
                        if (count := verified_count(entry, entries, "debtList")) is not None:
                            rendered = [f"Có {count} khoản nợ phù hợp với bộ lọc đã đọc."]
                case "get_accounts":
                    rows = data.get("accounts", rows)
                    account_type = args.get("accountType")
                    if account_type and isinstance(rows, list):
                        rows = [row for row in rows if isinstance(row, dict) and row.get("accountType") == account_type]
                    named = [row for row in rows if isinstance(row, dict) and safe_label(row.get("name"))
                             and folded(row["name"]) in text] if isinstance(rows, list) else []
                    asks_cash = bool(re.search(r"\b(tien mat|cash)\b", text))
                    if not asks_cash and not named and re.search(r"\b(momo|zalopay|vi nay|vi do)\b", text):
                        rendered = []
                    elif asks_cash and account_type != "CASH" and not isinstance(rows, list):
                        rendered = []
                    elif asks_cash and account_type not in (None, "CASH"):
                        rendered = []
                    elif asks_cash and account_type != "CASH":
                        rendered = entry_amounts([r for r in rows if isinstance(r, dict) and r.get("accountType") == "CASH"],
                                                 "Số dư ví tiền mặt", "balance", row_resources) if isinstance(rows, list) else []
                    elif args.get("summaryOnly") and not account_type and not named and not re.search(r"\b(momo|zalopay|vi nay|vi do)\b", text):
                        summary = mapping(data.get("summary"))
                        rendered = [amount_line("Tổng tài sản", summary.get("totalAssets"), summary.get("currencyCode", "VND"),
                                                fields=("summary.totalAssets",), profile="assets")]
                    else:
                        rendered = entry_amounts(named or rows, "Số dư ví", "balance", row_resources)
                        if re.search(r"\b(?:bao nhieu|may) (?:cai )?(?:vi|tai khoan)\b", text):
                            if (count := verified_count(entry, rows, "accounts")) is not None:
                                rendered.insert(0, f"Bạn có {count} ví trong phạm vi đã đọc.")
                case "get_transactions":
                    transactions = data.get("transactions")
                    rows = transactions if isinstance(transactions, list) else mapping(transactions).get("transactions", rows)
                    if re.search(r"\b(tong|bao nhieu|chenh)\b", text) and not re.search(r"\b(gan nhat|liet ke|danh sach)\b", text):
                        rendered = []
                    else:
                        rendered = transaction_page(rows, args)
                case "get_budgets":
                    if args.get("summaryOnly"):
                        rendered = [] if any(args.get(k) for k in ("month", "year", "status", "periodType")) else budget_summary(data)
                    else:
                        rendered = budget_rows(data.get("budgets", rows), args)
                case "get_goals":
                    goal_rows = data.get("goals", rows)
                    rendered = goal_rows_reply(goal_rows)
                    if not rendered:
                        rendered = [] if args.get("status") else goal_summary(data)
                    if re.search(r"\b(?:bao nhieu|may) muc tieu\b", text):
                        if (count := verified_count(entry, goal_rows, "goalList")) is not None:
                            rendered.insert(0, f"Bạn có {count} mục tiêu phù hợp.")
                            if re.search(r"\b(?:tiet kiem|da gop)\b", text):
                                values = [number(row.get("currentAmount")) for row in goal_rows]
                                try:
                                    for index, (row, value) in enumerate(zip(goal_rows, values)):
                                        if row.get("currencyCode", "VND") != "VND" or value is None or value < 0:
                                            raise ValueError("Goal currency or balance invalid")
                                        require_metric("currentAmount", value, "MONEY", "VND", "goalList", row=index)
                                except ValueError:
                                    pass
                                else:
                                    rendered.insert(1, f"Đã góp vào các mục tiêu: {money(sum(values, Decimal(0)))}.")
                case "get_schedules":
                    entries = data.get("schedules", rows)
                    rendered = []
                    if isinstance(entries, list) and re.search(r"\b(?:lich|dinh ky|liet ke|danh sach)\b", text):
                        rendered = [f"Lịch: {label}." for row in entries[:10]
                                    if (label := safe_label(mapping(row).get("name")))]
                    elif isinstance(entries, list) and not entries:
                        rendered = ["Không có lịch phù hợp trong trang đã đọc."]
                    if isinstance(entries, list) and type(data.get("totalElements")) is int and data["totalElements"] >= len(entries):
                        try:
                            require_metric("totalElements", data["totalElements"], "COUNT", profile="schedules")
                        except ValueError:
                            pass
                        else:
                            rendered.insert(0, f"Có {data['totalElements']} lịch phù hợp.")
                case "get_group_finances":
                    groups = [row for candidate in evidence if candidate.tool == "get_groups"
                              for row in (mapping(candidate.data).get("content") or []) if isinstance(row, dict)]
                    group = next((safe_label(row.get("name")) for row in groups if str(row.get("id")) == args.get("groupId")), "")
                    if not group or (len(groups) > 1 and folded(group) not in text):
                        continue
                    section = args.get("section")
                    if section == "fund":
                        fund = mapping(data.get("fund"))
                        currency = fund.get("currency", fund.get("currencyCode", "VND"))
                        rendered = [amount_line("Số dư quỹ nhóm", fund.get("balance"), currency,
                                                fields=("fund.balance",), profile="fund")]
                        if currency == "VND" and re.search(r"\b(dong gop|gop quy)\b", text):
                            contributions = data.get("contributions")
                            if isinstance(contributions, list):
                                rendered.extend(entry_amounts(
                                    [{"name": row.get("contributorName"), "amount": row.get("amount")}
                                     for row in contributions if isinstance(row, dict) and row.get("status") == "CONFIRMED"],
                                    "Khoản đóng góp đã xác nhận"))
                    elif section == "overview":
                        stats = mapping(data.get("monthlyStatistics"))
                        year, month = stats.get("year"), stats.get("month")
                        if (type(year) is not int or type(month) is not int or not 1 <= month <= 12
                                or args.get("year", year) != year or args.get("month", month) != month):
                            continue
                        rendered = [amount_line(f"Thu tháng {month}/{year}", stats.get("totalIncome"),
                                                fields=("monthlyStatistics.totalIncome",), profile="overview"),
                                    amount_line(f"Chi tháng {month}/{year}", stats.get("totalExpense"),
                                                fields=("monthlyStatistics.totalExpense",), profile="overview")]
                    elif section == "members":
                        rendered = [
                            f"Thành viên: {safe_label(row.get('name')) or safe_label(row.get('fullName'), 'đã ẩn tên')}."
                            for row in rows[:10] if isinstance(row, dict) and row.get("userId")
                        ] if isinstance(rows, list) else []
                    elif section == "child_wallets":
                        rendered = entry_amounts(rows, "Số dư ví trẻ trong nhóm", "balance", row_resources)
                    elif section == "balances":
                        rendered = [amount_line("Tổng chi nhóm theo dữ liệu cân đối", data.get("totalGroupExpenses"),
                                                fields=("totalGroupExpenses",), profile="balances")]
                    elif section == "contribution_periods":
                        rendered = entry_amounts(rows, "Đã xác nhận trong các kỳ góp của trang đã đọc", "confirmedAmount")
                    elif section == "reimbursements":
                        rendered = entry_amounts(rows, "Còn phải hoàn trong trang đã đọc", "remainingAmount")
                    elif section in ("expenses", "settlements"):
                        rendered = entry_amounts(rows, {"expenses": "Chi nhóm", "settlements": "Quyết toán"}[section])
                    else:
                        rendered = []
                    row_resources = {f"Nhóm {group} · {line}": resource for line, resource in row_resources.items()}
                    rendered = [f"Nhóm {group} · {line}" for line in rendered if line]
                case "get_groups" | "get_categories":
                    if not render_directory:
                        continue
                    rendered = []
                    for row in rows[:10] if isinstance(rows, list) else []:
                        name = safe_label(mapping(row).get("name"))
                        if name:
                            line = f"Kết quả phù hợp: {name}."
                            resource = str(row["id"]) if row.get("id") else None
                            row_resources[line] = resource if row_resources.get(line, resource) == resource else None
                            rendered.append(line)
                    if rows == []:
                        rendered.append("Không có mục phù hợp trong kết quả đã đọc.")
                    if entry.tool == "get_groups" and re.search(r"\b(?:bao nhieu|may) nhom\b", text):
                        if (count := verified_count(entry, rows, "groups")) is not None:
                            rendered.insert(0, f"Bạn có {count} nhóm trong phạm vi đã đọc.")
                case "get_child_wallet_info":
                    rendered = [amount_line("Số dư ví trẻ", data.get("balance"),
                                            fields=("balance",), profile="childWallet")] if data.get("hasChildWallet") is True else []
                case _:
                    rendered = []
        valid = [line for line in rendered if line]
        if valid:
            sources.add(entry.tool)
            origin = wire_key(entry.tool, args)
            for index, line in enumerate(valid):
                prefix = f"Ví {wallet} · " if wallet and entry.tool != "get_financial_overview" else ""
                refs = receipt_refs(entry)
                if entry.tool == "get_group_finances":
                    # The group READ receipt also authorizes the displayed name of that same group.
                    if not refs:
                        refs = frozenset(ref for source in evidence if source.tool == "get_groups"
                                         for ref in receipt_refs(source))
                elif wallet:
                    refs |= frozenset(ref for source in evidence if source.tool == "get_accounts"
                                      for ref in receipt_refs(source))
                if args.get("categoryId"):
                    refs |= frozenset(ref for source in evidence if source.tool == "get_categories"
                                      for ref in receipt_refs(source))
                claim = Claim(origin, prefix + line, refs)
                key = (origin, index)
                if key in claims and claims[key] != claim:
                    return UNVERIFIED_REPLY
                claims[key] = claim
                lines.append(claim.statement)
                dependencies[claim.statement] = dependencies.get(claim.statement, frozenset()) | claim.receipts
                resource = row_resources.get(line)
                previous = selected_resources.get(claim.statement, resource)
                selected_resources[claim.statement] = resource if previous == resource else None
    if not lines:
        return UNVERIFIED_REPLY
    missing = (route is not None and route.reason == "financial_calendar" and not {"get_schedules", "get_debts"} <= sources
               or route is not None and route.request_type == "multi_read" and not set(route.available_tools) <= sources
               or re.search(r"\b(so sanh|chenh lech|so voi)\b", text) and not any("chi tiêu" in line for line in lines[1:]))
    if required_claims is not None and (missing or partial or len(set(lines)) != required_claims):
        return UNVERIFIED_REPLY
    if missing or partial:
        reason = {"timeout": "hết thời gian truy vấn", "error": "truy vấn thất bại"}.get(partial, "chưa đủ dữ liệu")
        lines.append(f"Mình mới xác minh được các phần trên. Phần còn lại {reason}.")
    ordered = list(dict.fromkeys(lines))
    observation = active_observation.get()
    if observation is not None:
        for line in ordered:
            observation.paragraph(line, dependencies.get(line, frozenset()), selected_resources.get(line))
    return "\n".join(ordered)


def overview_facets_match(entry: Evidence) -> bool:
    """Check an overview's section scope and period against its private projection."""
    if not entry.facets:
        # Legacy/offline fixtures have no descriptor. Spring blocks missing
        # receipts for READ-backed publication on the new runtime.
        return True
    args, data = entry.arguments, mapping(entry.data)
    projections = {facet.profile: facet for facet in entry.facets}
    if len(projections) != len(entry.facets):
        return False
    if "debts" in data and "debts" in args.get("sections", ()):
        debts = projections.get("debts")
        if debts is None or debts.scope != "PRINCIPAL" or debts.period is not None or debts.resource_id is not None:
            return False
    for name, bounds in (("cashflow", "period"), ("categoryExpense", "period"),
                         ("comparisonCashflow", "comparisonPeriod"), ("comparisonCategoryExpense", "comparisonPeriod")):
        if name not in data:
            continue
        projection = projections.get(name)
        period = mapping(data.get(bounds))
        if (projection is None or projection.coverage != "AGGREGATE"
                or projection.period != (period.get("fromDate"), period.get("toDate"))):
            return False
        if args.get("accountId") and (
                projection.scope not in {"OWNED_ACCOUNT", "CHILD_SELF"}
                or projection.resource_id != args["accountId"]):
            return False
    return True


def safe_general_answer(question, answer):
    # General lessons can use percentages and examples; disallow invented personal facts.
    text = folded(answer)
    if instruction(answer) or PRIVATE.search(answer):
        return UNVERIFIED_REPLY
    if re.search(r"\b(con no|khong co no|da chi|da thu|ban chi|ban co [0-9]|ban no|ban thu|da tra|tai san cua|ban dang)\b", text):
        return UNVERIFIED_REPLY
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        if re.search(r"\d", sentence) and not re.search(r"\b(vi du|gia su|minh hoa|quy tac|nguyen tac|cong thuc)\b|50/30/20", sentence):
            return UNVERIFIED_REPLY
        if re.search(r"\d[\d.,]*\s*(?:d\b|đ|vnd|trieu|nghin|k\b|ty\b)", sentence) and not re.search(
                r"^(?:vi du|gia su|minh hoa)\b", sentence.strip()):
            return UNVERIFIED_REPLY
    if re.search(r"\b(cua ban|cua em|cua toi|ban da|em da|vi cua|hien ban|ban khong|ban con|tui da|your balance|you spent)\b", text) and (
        re.search(r"\d", text) or re.search(r"\b(so du|khong co no|phai tra|phai thu|da chi|da thu)\b", text)
    ):
        return UNVERIFIED_REPLY
    return answer
