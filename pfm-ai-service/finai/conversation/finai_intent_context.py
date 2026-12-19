"""Versioned interpretation and read-only conversation focus for FinAI Chat."""
from __future__ import annotations

from calendar import monthrange
from datetime import date
from enum import Enum
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Operation(str, Enum):
    TRANSACTIONS = "transactions"
    ACCOUNTS = "accounts"
    OVERVIEW = "overview"
    BUDGETS = "budgets"
    GOALS = "goals"
    DEBTS = "debts"
    SCHEDULES = "schedules"
    CATEGORIES = "categories"
    GROUPS = "groups"
    CHILD_WALLET = "child_wallet"
    PROFILE = "profile"


class ReadMetric(str, Enum):
    EXPENSE_TOTAL = "expense_total"
    CATEGORY_RANK = "category_rank"
    CATEGORY_SHARE = "category_share"
    BUDGET_BALANCE = "budget_balance"
    BUDGET_OVER = "budget_over"
    BUDGET_COUNT = "budget_count"
    BUDGET_ACTIVE = "budget_active"
    BUDGET_ITEM_COUNT = "budget_item_count"
    BUDGET_ITEM_ACTIVE = "budget_item_active_count"
    BUDGET_ITEM_LIST = "budget_item_list"


METRIC_OPERATION = {
    metric: Operation.BUDGETS if metric.value.startswith("budget_") else Operation.OVERVIEW
    for metric in ReadMetric
}


ToolScope = Literal["PERSONAL", "GROUP", "CHILD_SELF", "CHILD_GUARDIAN", "UNRESOLVED"]
SlotKey = Literal["period", "comparison", "wallet", "category", "subject", "debtDirection", "amount", "scope"]
Origin = Literal["EXPLICIT_TEXT", "INHERITED", "USER_SELECTION", "BACKEND_READ", "POLICY_DEFAULT", "MODEL_CANDIDATE"]
Act = Literal["READ", "PROPOSE_WRITE", "KNOWLEDGE", "CAPABILITY", "CLARIFY", "NONE"]
TOOL_OPERATION = {
    "get_transactions": Operation.TRANSACTIONS, "get_accounts": Operation.ACCOUNTS,
    "get_financial_overview": Operation.OVERVIEW, "get_budgets": Operation.BUDGETS,
    "get_goals": Operation.GOALS, "get_debts": Operation.DEBTS, "get_schedules": Operation.SCHEDULES,
    "get_categories": Operation.CATEGORIES, "get_group_finances": Operation.GROUPS,
    "get_groups": Operation.GROUPS, "get_child_wallet_info": Operation.CHILD_WALLET,
    "get_spending_profile": Operation.PROFILE,
    "create_transaction": Operation.TRANSACTIONS, "create_account": Operation.ACCOUNTS,
    "create_budget": Operation.BUDGETS, "update_budget": Operation.BUDGETS,
    "create_goal": Operation.GOALS, "contribute_to_goal": Operation.GOALS,
    "create_debt": Operation.DEBTS, "record_debt_payment": Operation.DEBTS,
    "create_schedule": Operation.SCHEDULES, "update_schedule": Operation.SCHEDULES,
    "create_group_transaction": Operation.GROUPS, "contribute_group_fund": Operation.GROUPS,
    "create_child_spend": Operation.CHILD_WALLET, "deposit_child_wallet": Operation.CHILD_WALLET,
}
READ_TOOL = {operation: tool for tool, operation in TOOL_OPERATION.items() if tool.startswith("get_")}


class Period(Contract):
    start: date
    end: date

    @model_validator(mode="after")
    def ordered(self):
        if self.start > self.end:
            raise ValueError("Invalid period")
        return self


class SlotReference(Contract):
    turnRef: str | None = Field(default=None, max_length=160)
    span: tuple[int, int] | None = None
    parentSlotRef: SlotKey | None = None
    optionRef: str | None = None
    evidenceRef: str | None = None
    ruleId: str | None = None


class Slot(Contract):
    value: str | Period | None
    status: Literal["RESOLVED", "CANDIDATE", "MISSING", "CONFLICT", "CLEARED"]
    origin: Origin
    ref: SlotReference
    verifiedBy: Literal["PARSER", "SPRING_SELECTION", "TOOL_RESULT", "POLICY"] | None = None


class DataObligation(Contract):
    obligationId: str
    clauseId: str
    metricOrDataset: Operation
    scopeRef: ToolScope
    timeSpec: Period | None = None
    effectiveFilters: dict[SlotKey, str] = Field(default_factory=dict)
    required: bool = True
    coverage: Literal["AGGREGATE", "EXHAUSTIVE", "PAGE", "EXACT_RESOURCE"]
    measure: ReadMetric | None = None


class IntentClause(Contract):
    clauseId: str
    span: tuple[int, int]
    domain: Literal["FINANCIAL", "SOCIAL", "OUT_OF_DOMAIN", "UNCERTAIN"]
    act: Act
    operation: Operation | None
    polarity: Literal["AFFIRM", "NEGATE", "UNCERTAIN"]
    scopeRequest: ToolScope
    slots: dict[SlotKey, Slot] = Field(default_factory=dict)
    ambiguityCodes: list[Literal["MIXED_ACTS", "MISSING_FOCUS", "AMBIGUOUS_LANGUAGE"]] = Field(default_factory=list)
    obligations: list[DataObligation] = Field(default_factory=list)


class IntentEnvelopeV1(Contract):
    schemaVersion: Literal[1] = 1
    turnRef: str
    clauses: list[IntentClause] = Field(min_length=1, max_length=6)


class QueryFocus(Contract):
    operation: Operation
    scopeRef: ToolScope
    filters: dict[Literal["wallet", "category", "debtDirection", "subject"], str] = Field(default_factory=dict)
    timeSpec: Period | None = None
    previousTimeSpec: Period | None = None
    slots: dict[SlotKey, Slot] = Field(default_factory=dict)
    turnRef: str = Field(max_length=160)
    answered: list[ReadMetric] = Field(default_factory=list, max_length=7)
    unanswered: list[ReadMetric] = Field(default_factory=list, max_length=7)


class Unresolved(Contract):
    clauseId: str
    slotKeys: list[SlotKey] = Field(max_length=8)
    draftRef: str | None = None


class ContextStateV1(Contract):
    schemaVersion: Literal[1] = 1
    baseRevision: str = Field(max_length=160)
    stateRevision: str = Field(max_length=160)
    updatedAt: str
    expiresAt: str
    focus: QueryFocus | None
    unresolved: list[Unresolved] = Field(default_factory=list, max_length=6)
    lastSuccessfulQuery: QueryFocus | None = None


class ContextDelta(Contract):
    schemaVersion: Literal[1] = 1
    baseRevision: str = Field(max_length=160)
    focus: QueryFocus | None


class ContextRequest(Contract):
    schemaVersion: Literal[1] = 1
    baseRevision: str = Field(max_length=160)
    state: ContextStateV1 | None = None


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\b(?:k|ko|kh)\s+(?:ohair|phai)\b", "không phải", text, flags=re.IGNORECASE)
    fixes = {"thnag": "thang", "thagn": "thang", "tke": "thống kê", "bn": "bao nhiêu",
             "gdich": "giao dịch", "xeng": "tiền", "nhiu": "nhiêu", "thg": "tháng"}
    text = re.sub(r"\b(?:thnag|thagn|tke|bn|gdich|xeng|nhiu|thg)\b",
                  lambda match: fixes[match[0].casefold()], text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:hũ học phí|hu hoc phi)\b", "mục tiêu học phí", text, flags=re.IGNORECASE)
    return _expand_shorthand(text)


_MONTH_WORDS = {"một": 1, "mot": 1, "giêng": 1, "gieng": 1, "hai": 2, "ba": 3, "tư": 4, "tu": 4, "bốn": 4, "bon": 4,
                "năm": 5, "nam": 5, "sáu": 6, "sau": 6, "bảy": 7, "bay": 7, "tám": 8, "tam": 8, "chín": 9, "chin": 9,
                "mười": 10, "muoi": 10, "mười một": 11, "muoi mot": 11, "mười hai": 12, "muoi hai": 12, "chạp": 12, "chap": 12}
_MONEY_AFTER = r"(?:triệu|trieu|tr|nghìn|nghin|ngàn|ngan|trăm|tram|củ|cu|lít|lit|xị|xi|k|đồng|dong|tỷ|ty|rưỡi|ruoi|mươi|muoi)"
# Spelled months only where they cannot be an amount ("mỗi tháng hai triệu") or a
# count ("hai tháng"); "sau" (after) and "nam" are kept only when unaccented text
# leaves no other reading after "tháng".
_MONTH = re.compile(
    r"(?<!\bmỗi )(?<!\bmoi )(?<!\bhàng )(?<!\bhang )\b(th[aá]ng)\s+"
    r"(mười một|muoi mot|mười hai|muoi hai|một|mot|giêng|gieng|hai|ba|tư|bốn|bon|năm|sáu|bảy|bay|tám|chín|chin|mười|chạp|chap)"
    r"\b(?!\s+(?:" + _MONEY_AFTER + r"|ngày|ngay|tháng|thang|lần|lan|tuần|tuan)\b"
    r"|\s+(?:năm|nam)\b(?!\s+(?:nay|ngoái|ngoai|trước|truoc|sau|tới|toi|\d)))", re.IGNORECASE)
# "gd"/"tk" are shorthand only in an account/transaction position, never inside a
# wallet or goal name the user chose ("Ví TK cá nhân" keeps its letters).
_TK_BEFORE = re.compile(r"\b(?:từ|tu|vào|vao|trong|các|cac|mấy|may|số dư|so du|xem|check)\s+$", re.IGNORECASE)
_TK_AFTER = re.compile(r"^\s+(?:(?:ngân hàng|ngan hang|tiết kiệm|tiet kiem|chính|chinh|của|cua)\b|[A-ZĐ]\w+)")


def _tk(match: re.Match) -> str:
    text = match.string
    if _TK_BEFORE.search(text[:match.start()]) or _TK_AFTER.match(text[match.end():]):
        return "tài khoản"
    return match[0]


def _expand_shorthand(text: str) -> str:
    text = re.sub(r"(?i)\bgd\b", "giao dịch", text)
    text = re.sub(r"(?i)\btk\b", _tk, text)
    return _MONTH.sub(lambda m: f"{m[1]} {_MONTH_WORDS[m[2].casefold()]}", text)


_CORRECTION = re.compile(
    r"^\s*(?:(?:u|uh|um|o|a|thoi|vay)\W+)*"
    r"(?:thoi\s+)?(?:dung|dung co|khong(?:\s+(?:can|phai|muon|duoc))?|ko(?:\s+phai)?|chua(?:\s+can)?|khoi)\s+"
    r"(?P<negated>[^,;.!?]{2,80}?)(?:\s+(?:nua|dau|nhe|nha))*\s*[,;.!?]+\s*"
    r"(?:(?:ma|ma la|la|chi|chi can|chi la|thay vao do|thay vao)\s+)*(?=\S)")
_CORRECTION_NEGATION = re.compile(r"^(?:dung|khong|ko|chua|thoi khong|khoi)\b")


def correction(text: str) -> str | None:
    """'Đừng X, Y' / 'Không phải X, là Y': the negated action is dropped and only
    the new request Y is routed. None when the turn is not such a correction."""
    text = unicodedata.normalize("NFC", text)
    folded = fold(text)
    if len(folded) != len(text):
        return None
    match = _CORRECTION.match(folded)
    if not match:
        return None
    negator = re.search(r"\b(?:dung|khong|ko|chua|khoi)\b", folded[:match.start("negated")])
    if negator and folded[negator.start():negator.end()] == "dung" and text[negator.start():negator.end()].casefold() not in {"đừng", "dung"}:
        return None  # "dùng"/"đúng", not "đừng"
    negated = match["negated"]
    phai = bool(re.search(r"\bphai\s*$", folded[:match.start("negated")]))
    if not phai and not re.match(rf"(?:{WRITE}|xem|coi|kiem tra|tra cuu|doc|bao cao|tu van|phan tich|lap|tao|sua|xoa|huy)\b", negated):
        return None  # "không biết, ..." negates no action
    if negator and folded[negator.start():negator.end()] == "dung" and re.match(r"(?:thu|chi|tien|so|du)\b", negated):
        return None
    rest = text[match.end():].strip()
    rest_folded = folded[match.end():].strip()
    if len(rest_folded) < 3 or _CORRECTION_NEGATION.match(rest_folded):
        return None
    if re.match(r"(?:khoan|mot khoan)\s+(?:chi|thu)\b", rest_folded) and re.search(
            r"\d|\b(?:k|nghin|ngan|trieu|tr|cu|lit|xi|dong)\b", rest_folded):
        # "không phải khoản thu, là khoản chi 200k": the correction names the record.
        rest = "Ghi " + rest
    return rest


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)).replace("đ", "d")


WRITE = r"(?:ghi|tao|them|cong them|tang han muc|lap|dat|chuyen|tra no|thu hoi|nap|gop|dong gop|sua|doi|mo|nhac|cap|chi|thu|rut)"
READ_CUE = r"(?:cho xem|xem|liet ke|bao nhieu|nhi[e]?u|thong ke|kiem tra|doc|tinh|tong|so du)"
# Folded "dung" is also "dung" (use) and "khoan" is also "khoan" (an item): only
# treat them as negation when no noun reading ("dung thu nhap", "khoan chi") fits.
# "Còn ai chưa đóng góp?" asks who has not contributed: a question about a person is not a refusal.
NEGATED_WRITE = re.compile(rf"(?<!\bai )(?<!\bnguoi nao )(?<!\bthanh vien nao )\b(?:chua|khong|khong can|khong muon|chua can)\s+{WRITE}\b"
                           rf"|\bdung\s+(?!(?:thu|chi|tien|so|du)\b){WRITE}\b"
                           rf"|(?:^|[,;.!?]\s*|\bthoi\s+)khoan\s+(?!(?:chi|thu|vay|no|tra|nap|gop)\b){WRITE}\b")
WRITE_COMMAND = re.compile(rf"^(?:(?:hay|vui long|giup toi|cho toi|toi muon|minh muon)\s+)?{WRITE}\b")
INFORMATION_REQUEST = re.compile(r"\b(?:bao nhieu|may (?:cai|khoan|muc)|liet ke|danh sach|thong ke|kiem tra|xem|da .* chua)\b")
PERIOD_FOLLOWUP = re.compile(r"^(?:(?:the |vay )?con )?(?:"
                             r"(?:thang|tuan|quy|nam) (?:nay|truoc(?: nua)?|sau|\d{1,4}(?:/\d{4})?)|"
                             r"hom (?:nay|qua|kia))(?: thi sao)?[?!. ]*$")
PERIOD_PAIR = re.compile(r"\b(?:so sanh|chenh lech)\s+(?:giua\s+)?(?:hai|2)\s+(?:thang|ky|quy)\s+(?:do|nay|vua roi)\b")
FOLLOW = re.compile(r"^(?:con\b|vay con\b|vay\b|chi rieng\b|chi vi\b|bo loc\b|khong[, ]+(?:tu|phai)\b|chenh\b|cai\b)")
DEPENDENT = re.compile(r"\b(?:ky truoc(?: do)?|vi kia|vi do|cai thu|cai khoan do|nhom do|khoan do|lam luon(?! (?:mot )?(?:ngan sach|muc tieu|vi|lich|giao dich)))\b")
DETAIL_REQUEST = re.compile(r"^(?:(?:xem|cho xem|noi) )?chi tiet(?: hon)?(?: di| voi)?[.!? ]*$")
COMPARISON_FOLLOWUP = re.compile(
    r"^(?:danh muc nao (?:tang|giam)|(?:tai sao|vi sao|sao lai) (?:lai )?(?:tang|giam))\b"
)
CLAUSE_BREAK = re.compile(
    r"[.!?;]+\s+|\s+(?:r\u1ed3i|roi|sau \u0111\u00f3|sau do)\s+"
    r"(?=(?:n\u00f3i|noi|cho bi\u1ebft|cho biet)\s+(?:th\u00eam|them)\b)|"
    r"\s+(?:ch\u1ee9|chu)\s+(?=(?:kh\u00f4ng|khong)\b)|"
    r",?\s+(?:r\u1ed3i|roi|sau \u0111\u00f3|sau do|v\u1edbi|voi)\s+"
    r"(?=(?:h\u00e3y\s+)?(?:xem|t\u1ea1o|tao|ghi|\u0111\u1eb7t|dat|l\u1eadp|lap|th\u00eam|them|x\u00f3a|xo\u00e1|xoa|s\u1eeda|sua|"
    r"(?:s\u1ed1 d\u01b0|so du)(?!\s+(?:ban \u0111\u1ea7u|ban dau|b\u1eb1ng|bang|l\u00e0|la|kh\u1edfi t\u1ea1o|khoi tao|\d)))\b)|"
    # "and"/"while" joins two operations only when an operation verb follows.
    r",?\s+(?:v\u00e0|va|v\u1eeba|vua)\s+"
    r"(?=(?:h\u00e3y\s+)?(?:xem|t\u1ea1o|tao|ghi|l\u1eadp|lap|n\u1ea1p|nap|li\u1ec7t k\u00ea|liet ke|"
    r"th\u00eam|them|g\u00f3p|gop|tr\u1ea3 n\u1ee3|tra no)\b)", re.I)
OPERATING = re.compile(r"\b(?:thu chi|chi tieu|giao dich|ngan sach|muc tieu|no|vi|quy nhom|lich|tai chinh)\b")
DEBT_QUESTION = re.compile(r"\b(?:bao nhieu|nhi[e]?u)\s+khoan\s+(?:di vay|cho vay|no)\b")
CHILD_SPENDING = re.compile(r"\b(?:tien tieu|tien da tieu|chi tieu|da tieu)\b.*\b(?:tuan|thang|hom|ngay)\b")
COUNT_REQUEST = re.compile(r"\b(?:dem|so luong|bao nhieu|may)\s+(?:(?:cai|ban ghi|khoan|chiec)\s+)?"
                           r"(?:vi|tai khoan|giao dich|danh muc|ngan sach|muc tieu|no|phai tra|phai thu|lich|nhom)\b")
ALL_RESOURCES = re.compile(r"\b(?:tat ca|toan bo|moi)\s+(?:cac\s+)?"
                           r"(?:vi|tai khoan|danh muc|ngan sach|muc tieu|khoan no|lich|nhom|giao dich)\b")
RESET_FILTER = re.compile(r"\b(?:bo|xoa|huy)\s+(?:bo\s+)?loc(?:\s+(vi|danh muc))?\b")
EXCLUDED_SELECTOR = re.compile(r"\b(?:khong phai(?: la)?|khong chi|tru)\s+(?:moi\s+|rieng\s+)?"
                               r"[^,;.!?]+?(?=\s+(?:ma la|ma con|thi|con)\b|[,;.!?]|$)")


_PERIOD_CORE = (r"(?:(?:thang|tuan|quy|nam) (?:nay|truoc(?: nua)?|sau|toi|\d{1,4}(?:/\d{4})?)|"
                r"hom (?:nay|qua|kia)|ky (?:nay|truoc))")
_PERIOD_LEAD = re.compile(r"^(?:(?:u|um|uhm|o|a|ah|uh|the|vay|con|roi|gio|xem lai|coi lai|coi|xem|cho (?:toi |tui |minh )?(?:xem|coi)(?: lai)?|"
                          r"(?:doi|chuyen) (?:sang|qua)|qua|(?:cai|khoan|muc|so) (?:do|nay|ay)(?: cho| trong| vao)?|cho|"
                          r"cung (?:cau|cai|khoan) (?:do|ay) nhung|nhung|ky)\s+)+")
_PERIOD_TAIL = re.compile(r"(?:\s+(?:thi sao|thi the nao|the nao|thi ra sao|ra sao|giup (?:toi|tui|minh)|di|nhe|nha|voi|"
                          r"duoc khong|nao|xem|nua|a|ha))+$")


def period_followup(text: str) -> bool:
    """A follow-up whose only new content is a period, e.g. "the thang truoc thi sao"."""
    words = fold(text).strip(" ?!.,")
    words = _PERIOD_TAIL.sub("", _PERIOD_LEAD.sub("", words)).strip()
    words = re.sub(r"^ky\s+", "", words)
    return bool(re.fullmatch(_PERIOD_CORE, words))


def requested_metrics(message: str, operation: Operation | None = None) -> tuple[ReadMetric, ...]:
    text = fold(message)
    if operation == Operation.BUDGETS or re.search(r"\b(ngan sach|budget|han muc)\b", text):
        count = re.search(r"\b(?:dem|so luong|(?:may|bao nhieu) (?:(?:cai |ban ghi |khoan |ke hoach )?ngan sach|ban ghi|danh muc))\b", text)
        parent = budget_plan_requested(text)
        active = bool(re.search(r"\b(?:dang (?:con |co )?hieu luc|dang ap dung|dang hoat dong|active)\b", text))
        result = []
        if count:
            result.append((ReadMetric.BUDGET_ACTIVE if active else ReadMetric.BUDGET_COUNT) if parent
                          else (ReadMetric.BUDGET_ITEM_ACTIVE if active else ReadMetric.BUDGET_ITEM_COUNT))
        if (not count and re.search(r"\bcon(?: lai)? bao nhieu\b", text)
                or re.search(r"\b(?:con lai|da (?:chi|dung)|tong han muc)\b", text)):
            result.append(ReadMetric.BUDGET_BALANCE if parent else ReadMetric.BUDGET_ITEM_LIST)
        if re.search(r"\b(?:vuot|qua han muc|overspent)\b", text):
            result.append(ReadMetric.BUDGET_OVER)
        if not parent and (ALL_RESOURCES.search(text) or re.search(r"\b(?:liet ke|danh sach|xem (?:cac |nhung )?ngan sach)\b", text)):
            result.append(ReadMetric.BUDGET_ITEM_LIST)
        return tuple(dict.fromkeys(result))
    if operation not in (None, Operation.OVERVIEW):
        return ()
    category_dimension = re.search(r"\b(?:danh muc|muc nao|khoan nao|cai nao)\b", text)
    result = []
    if category_dimension and re.search(r"\b(?:nhieu nhat|cao nhat|lon nhat|ton nhat|hang dau)\b", text):
        result.append(ReadMetric.CATEGORY_RANK)
    if category_dimension and re.search(r"\b(?:ty trong|ty le|phan tram|phan tren tram)\b", text):
        result.append(ReadMetric.CATEGORY_SHARE)
    if result and re.search(r"\b(?:tong (?:tien )?(?:da )?chi|chi tieu (?:het )?bao nhieu|da chi (?:het )?bao nhieu)\b", text):
        result.insert(0, ReadMetric.EXPENSE_TOTAL)
    return tuple(result)


def budget_plan_requested(text: str) -> bool:
    if re.search(r"\b(?:ban ghi ngan sach|ngan sach cha)\b|\bngan sach\b.*\bbao nhieu ban ghi\b", text):
        return True
    return bool(re.search(r"\b(?:ke hoach ngan sach|ngan sach tong the|tong ngan sach|tong han muc)\b", text)
                and not re.search(r"\b(?:tung|moi|theo) danh muc\b", text))


def explanation_followup(message: str) -> bool:
    text = fold(message)
    return bool(re.search(r"\b(?:tai sao|vi sao|ly do|la sao|giai thich)\b", text)
                and re.search(r"\b(?:thieu|(?:chua|khong|k|ko) du|phan nao)\b", text))


def parts(text: str):
    start = 0
    for match in CLAUSE_BREAK.finditer(text):
        if text[start:match.start()].strip():
            yield start, match.start()
        start = match.end()
    if text[start:].strip():
        yield start, len(text)


def operation_of(route) -> Operation | None:
    tools = route.available_tools
    return next((TOOL_OPERATION[tool] for tool in reversed(tools) if tool in TOOL_OPERATION), None)


def interpret(text, turn, route_for, child=False):
    clauses = []
    for index, (start, end) in enumerate(list(parts(text))[:6]):
        raw = text[start:end]
        normalized = normalize(raw)
        words = fold(normalized).strip()
        route = route_for(normalized)
        op = operation_of(route)
        polarity = "NEGATE" if NEGATED_WRITE.search(words) else "AFFIRM"
        scope = ("CHILD_SELF" if child else "CHILD_GUARDIAN" if re.search(r"\bvi (?:tre|be|con)\b", words)
                 else "GROUP" if op == Operation.GROUPS and re.search(r"\b(nhom|quy chung)\b", words) else "PERSONAL")
        if DEBT_QUESTION.search(words):
            act, domain, op, polarity = "READ", "FINANCIAL", Operation.DEBTS, "AFFIRM"
        elif child and CHILD_SPENDING.search(words) and not WRITE_COMMAND.match(words):
            act, domain, op = "READ", "FINANCIAL", Operation.OVERVIEW
        elif (NEGATED_WRITE.match(words) or re.match(r"khong xin cap\b", words)) and not re.search(READ_CUE, words):
            act, domain = "NONE", "FINANCIAL"
            polarity = "NEGATE"
        elif route.reason in {"social", "social_short", "identity", "conversation_ack"}:
            act, domain = "NONE", "SOCIAL"
        elif route.reason in {"financial_knowledge", "financial_advice"} or re.search(r"\bmomo la gi\b", words):
            act, domain = "KNOWLEDGE", "FINANCIAL"
        elif route.reason in {"capability", "write_capability_question"} or re.search(
                r"\b(?:lam cai do ra sao|cach (?:ghi|tao)|co the (?:ghi|tao).*(?:khong|duoc))\b", words):
            act, domain = "CAPABILITY", "FINANCIAL"
        elif re.search(r"\bfinai\b.*\b(?:ra sao|the nao|lam gi)\b", words):
            act, domain = "CAPABILITY", "FINANCIAL"
        elif (route.request_type == "write" or (WRITE_COMMAND.match(words) and "xem de xuat truoc" in words
                and "muc tieu" in words)) and polarity == "AFFIRM":
            act, domain = "PROPOSE_WRITE", "FINANCIAL"
            if op is None and "muc tieu" in words:
                op = Operation.GOALS
        elif (route.request_type != "casual" and route.request_type != "write") or (
                polarity == "NEGATE" and re.search(READ_CUE, words) and op):
            act, domain = "READ", "FINANCIAL"
        elif selectors(normalized).get("category") and re.search(r"\b(?:nhi[e]?u|het|thang|tuan|ky)\b", words):
            act, domain, op = "READ", "FINANCIAL", Operation.OVERVIEW
        elif polarity == "NEGATE":
            act, domain = "NONE", "FINANCIAL"
        elif FOLLOW.search(words) or DEPENDENT.search(words):
            act, domain = "CLARIFY", "UNCERTAIN"
        else:
            act, domain = "NONE", "UNCERTAIN" if OPERATING.search(words) else "OUT_OF_DOMAIN"
        cid = str(index + 1)
        slots = {}
        for key, expression in (
            ("wallet", r"\b(?:momo|tiền mặt|tien mat|zalopay)\b"),
            ("category", r"\b(?:ăn uống|an uong|tiền ăn|tien an|nhà ở|nha o|đi lại|di lai|tiền xe|tien xe)\b"),
            ("debtDirection", r"\b(?:phải thu|phai thu|phải trả|phai tra|đi vay|di vay|cho vay)\b"),
            ("amount", r"\b\d+(?:[.,]\d+)?\s*(?:k|củ|cu|triệu|trieu|nghìn|nghin|đồng|dong)\b"),
        ):
            match = re.search(expression, raw, re.I)
            if not match:
                continue
            if key == "amount":
                from finai.agent.action_dialog import amounts
                parsed = amounts(match[0])
                value = str(parsed[0]) if len(parsed) == 1 else None
            else:
                value = selectors(match[0]).get(key)
            if value is not None:
                slots[key] = Slot(value=value, status="CANDIDATE" if key in {"wallet", "category"} else "RESOLVED",
                                  origin="EXPLICIT_TEXT", ref=SlotReference(turnRef=turn, span=(start+match.start(), start+match.end())),
                                  verifiedBy="PARSER")
        coverage = "PAGE" if op in {Operation.TRANSACTIONS, Operation.SCHEDULES} else "AGGREGATE"
        metrics = requested_metrics(normalized, op)
        obligations = [DataObligation(obligationId=f"{cid}-read-{index}", clauseId=cid, metricOrDataset=op,
                                      scopeRef=scope, coverage=coverage, measure=metric)
                       for index, metric in enumerate(metrics or (None,))] if act == "READ" and op else []
        clauses.append(IntentClause(clauseId=cid, span=(start, end), domain=domain, act=act, operation=op,
                                    polarity=polarity, scopeRequest=scope, slots=slots, obligations=obligations))
    if not clauses:
        clauses = [IntentClause(clauseId="1", span=(0, len(text)), domain="UNCERTAIN", act="CLARIFY",
                                operation=None, polarity="UNCERTAIN", scopeRequest="UNRESOLVED")]
    return IntentEnvelopeV1(turnRef=turn, clauses=clauses)


def period_from_args(args, prefix=""):
    start, end = ("comparisonFromDate", "comparisonToDate") if prefix else ("fromDate", "toDate")
    if not args.get(start) or not args.get(end):
        return None
    return Period(start=args[start], end=args[end])


def prior_month(anchor: Period) -> Period:
    year, month = (anchor.start.year, anchor.start.month - 1) if anchor.start.month > 1 else (anchor.start.year - 1, 12)
    return Period(start=date(year, month, 1), end=date(year, month, monthrange(year, month)[1]))


def descriptor_label(value):
    if not isinstance(value, str) or len(value) > 80 or not re.fullmatch(r"[\w .&-]+", value):
        return None
    if sum(ch.isdigit() for ch in value) >= 6 or value[0].isdigit():
        return None
    from finai.security.finai_read_safety import safe_label
    return safe_label(value) or None


def informational_request(message):
    text = fold(message).strip()
    return bool(INFORMATION_REQUEST.search(text) and not any(
        WRITE_COMMAND.match(clause.strip())
        for clause in re.split(r"[;.!?]+|\b(?:va|roi|sau do)\s+", text)
    ))


def merge_focus(message, focus, child):
    text = fold(message)
    if not focus or focus.scopeRef != ("CHILD_SELF" if child else "PERSONAL"):
        return None
    if DETAIL_REQUEST.fullmatch(text):
        return focus
    if focus.operation == Operation.ACCOUNTS and FOLLOW.search(text) and selectors(message).get("wallet"):
        if not re.search(r"\b(?:nhom|vi (?:be|con|tre))\b", text) and not WRITE_COMMAND.match(text):
            return focus
    if focus.operation == Operation.OVERVIEW and focus.previousTimeSpec and (
            COMPARISON_FOLLOWUP.search(text) or PERIOD_PAIR.search(text)):
        return focus
    if focus.operation in {Operation.OVERVIEW, Operation.BUDGETS} and focus.timeSpec and (
            (focus.operation == Operation.OVERVIEW and re.match(r"^(?:danh muc|muc nao|cai nao)\b", text)
             and requested_metrics(message, Operation.OVERVIEW))
            or PERIOD_FOLLOWUP.fullmatch(text) and (
                text.startswith(("con ", "the con ", "vay con ")) or "thi sao" in text
                or re.fullmatch(r"(?:thang|tuan|quy) \d{1,2}(?:/\d{4})?[?!. ]*", text))
            or period_followup(text)):
        if not re.search(r"\b(?:nhom|vi (?:be|con|tre))\b", text):
            return focus
    if not FOLLOW.search(text) and not DEPENDENT.search(text):
        return None
    if re.search(r"\b(?:nhom|vi (?:be|con|tre))\b", text):
        return None
    if re.search(r"\b(?:ky truoc|bo loc vi|chi rieng|chi vi|khong[, ]+tu|chenh|thang truoc|do|kia)\b", text):
        return focus
    if re.match(r"^(?:vay )?con\s+", text) and len(text.split()) <= 5:
        return focus
    return None


def selectors(message):
    result = {}
    text = EXCLUDED_SELECTOR.sub(" ", fold(message))
    for token, label in (("an uong", "Ăn uống"), ("tien an", "Ăn uống"), ("nha o", "Nhà ở"),
                         ("di lai", "Đi lại"), ("tien xe", "Đi lại"), ("giao duc", "Giáo dục")):
        if re.search(r"\b" + token + r"\b", text):
            result["category"] = label
            break
    for token, label in (("momo", "MoMo"), ("tien mat", "Tiền mặt"), ("zalopay", "ZaloPay")):
        if re.search(r"\b" + token + r"\b", text):
            result["wallet"] = label
            break
    lending = re.search(r"\b(?:phai thu|nguoi khac no|cho vay)\b", text)
    borrowing = re.search(r"\b(?:phai tra|di vay|toi no)\b", text)
    if lending and borrowing:
        return result
    if lending:
        result["debtDirection"] = "LENDING"
    elif borrowing:
        result["debtDirection"] = "BORROWING"
    return result


def excluded_selectors(message):
    return {key: value for match in EXCLUDED_SELECTOR.finditer(fold(message))
            if match[0].startswith("tru ") for key, value in selectors(match[0][4:]).items()}


def scope_for(operation, child):
    if operation == Operation.GROUPS:
        return "GROUP"
    return "CHILD_SELF" if child else "PERSONAL"


def allowed_focus(request, child):
    state = request.state if request else None
    focus = state.focus if state and state.stateRevision == request.baseRevision else None
    if not focus or focus.scopeRef not in {"PERSONAL", "CHILD_SELF", "GROUP"}:
        return None
    if child and focus.scopeRef == "PERSONAL" or not child and focus.scopeRef == "CHILD_SELF":
        return None
    return focus


def contextual_read(message, focus, child, relative_period, locale, *, semantic_reference=False):
    text = fold(message)
    if (focus and focus.operation == Operation.GROUPS and focus.scopeRef == "GROUP" and not child
            and descriptor_label(focus.filters.get("subject")) and re.search(r"\bnhom do\b", text)):
        label = focus.filters["subject"]
        section = "Danh sách ví trẻ" if re.search(r"\bvi (?:tre|be|cua con)\b", text) else "Số dư quỹ"
        return Operation.GROUPS, f"{section} của nhóm {label}", {"subject": label}, None, None, None
    inherited = merge_focus(message, focus, child)
    if (inherited is None and semantic_reference and focus and focus.scopeRef == ("CHILD_SELF" if child else "PERSONAL")
            and focus.operation in (Operation.OVERVIEW, Operation.BUDGETS)):
        inherited = focus
    if inherited is None:
        return None
    actual_period = inherited.timeSpec
    comparable = None
    if "ky truoc" in text and actual_period:
        comparable, actual_period = actual_period, prior_month(actual_period)
    elif (re.search(r"\bchenh\b", text) or COMPARISON_FOLLOWUP.search(text) or PERIOD_PAIR.search(text)
          or DETAIL_REQUEST.fullmatch(text)) and inherited.previousTimeSpec and actual_period:
        comparable = inherited.previousTimeSpec
    else:
        replacement = re.split(r"\b(?:là|la|mà là|ma la)\b", message, flags=re.IGNORECASE)[-1] if "khong phai" in text else message
        explicit = (relative_period(replacement, locale) if re.search(
            r"\b(?:thang|tuan|hom|ngay|quy|nam|tu \d)|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}", text)
            else None)
        if explicit:
            previous = actual_period
            actual_period = Period(start=explicit[0], end=explicit[1])
            if previous != actual_period:
                comparable = previous
    filters = {**inherited.filters, **selectors(message)}
    reset = list(RESET_FILTER.finditer(text))
    if ALL_RESOURCES.search(text) or any(match[1] is None for match in reset):
        filters = selectors(message)
    else:
        for match in reset:
            filters.pop("wallet" if match[1] == "vi" else "category", None)
    for excluded in EXCLUDED_SELECTOR.findall(text):
        for key, value in tuple(filters.items()):
            if fold(value) in excluded:
                filters.pop(key)
    if re.search(r"\b(?:lich|no den han|khoan no den han)\b", text) and inherited.operation == Operation.SCHEDULES:
        operation = Operation.DEBTS
        filters = {}
    else:
        operation = inherited.operation
    prompt = {
        Operation.OVERVIEW: "Xem chi tiêu",
        Operation.TRANSACTIONS: "Liệt kê giao dịch",
        Operation.ACCOUNTS: "Xem số dư ví",
        Operation.BUDGETS: "Xem ngân sách",
        Operation.GOALS: "Xem mục tiêu",
        Operation.DEBTS: "Xem nợ",
        Operation.SCHEDULES: "Xem lịch tài chính",
        Operation.CHILD_WALLET: "Xem số dư ví của con",
    }.get(operation)
    if not prompt:
        return None
    if filters.get("category"):
        prompt += " danh mục " + filters["category"]
    if filters.get("wallet"):
        prompt += " ví " + filters["wallet"]
    if filters.get("debtDirection"):
        prompt += " phải thu" if filters["debtDirection"] == "LENDING" else " phải trả"
    if actual_period:
        prompt += f" từ {actual_period.start} đến {actual_period.end}"
    comparing = comparable if (re.search(r"\bchenh\b", text) or COMPARISON_FOLLOWUP.search(text) or PERIOD_PAIR.search(text)
                               or DETAIL_REQUEST.fullmatch(text)) else None
    if comparing:
        prompt += " và so sánh chênh lệch hai kỳ"
    return operation, prompt, filters, actual_period, comparable, comparing


class SemanticCandidate(Contract):
    act: Literal["READ", "KNOWLEDGE", "CAPABILITY", "NONE"]
    operation: Operation | None
    span: tuple[int, int]
    metrics: list[ReadMetric] = Field(default_factory=list, max_length=4)


def parse_semantic(content, original, *, reference_operation=None):
    candidate = SemanticCandidate.model_validate_json(content)
    start, end = candidate.span
    if not 0 <= start < end <= len(original):
        raise ValueError("Invalid semantic span")
    from finai.security.chat_guard import is_in_scope_question
    phrase = original[start:end]
    semantic_finance = (OPERATING.search(fold(phrase)) or is_in_scope_question(phrase)
                        or reference_operation is not None and candidate.operation == reference_operation)
    if candidate.act == "READ" and (candidate.operation is None or not semantic_finance):
        raise ValueError("Missing financial reference")
    if candidate.metrics and (candidate.act != "READ" or
            any(METRIC_OPERATION[metric] != candidate.operation for metric in candidate.metrics)):
        raise ValueError("Incompatible semantic metrics")
    return candidate


SEMANTIC_INTENTS = ("KNOWLEDGE", "ADVISOR", "READ", "WRITE", "CONVERSATION", "CLARIFICATION", "OUT_OF_SCOPE")


class SemanticTurn(BaseModel):
    """Structured output of the conversation-mode Semantic Fallback.

    It names a purpose and, at most, one catalog operation. It never carries a
    tool argument, resource id, principal or permission: the Router, the WRITE
    gate, PENDING/Confirm and Spring Boot keep every one of those decisions."""
    model_config = ConfigDict(extra="ignore")
    intent: Literal["KNOWLEDGE", "ADVISOR", "READ", "WRITE", "CONVERSATION", "CLARIFICATION", "OUT_OF_SCOPE"]
    operation: str | None = None
    evidenceSpan: str | None = Field(default=None, max_length=300)
    contextReference: bool | str | None = None
    missingInformation: list[str] = Field(default_factory=list, max_length=4)
    responseText: str | None = Field(default=None, max_length=4000)


def _span_key(text: str) -> str:
    return re.sub(r"\s+", " ", fold(text)).strip(" .,!?;:\"'“”")


def parse_semantic_turn(content: str, original: str, *, read_operations, write_operations) -> SemanticTurn:
    """Validate the classifier output against the current turn before any use.

    READ/WRITE operations must come from the given catalogs; a WRITE needs an
    evidence span copied from the user's own current message, never from the
    history or the model's wording. Texts are only accepted for the no-data
    intents and are checked again by the Knowledge publication verifier."""
    raw = content.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    turn = SemanticTurn.model_validate_json(raw)
    if turn.intent == "READ":
        if turn.operation not in read_operations:
            raise ValueError("Semantic READ outside the READ catalog")
    elif turn.intent == "WRITE":
        if turn.operation not in write_operations:
            raise ValueError("Semantic WRITE outside the WRITE catalog")
        span = _span_key(turn.evidenceSpan or "")
        if len(span) < 3 or span not in _span_key(original):
            raise ValueError("WRITE evidence is not in the user's current message")
    else:
        turn = turn.model_copy(update={"operation": None})
    if turn.intent in ("KNOWLEDGE", "CONVERSATION", "CLARIFICATION"):
        if not (turn.responseText or "").strip() and turn.intent != "KNOWLEDGE":
            raise ValueError("Missing response text")
    else:
        turn = turn.model_copy(update={"responseText": None})
    return turn
