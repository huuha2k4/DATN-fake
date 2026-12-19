# -*- coding: utf-8 -*-
"""Deterministic scope guard for the personal-finance assistant."""

import re
import unicodedata


OUT_OF_SCOPE_REPLY = (
    "Mình là trợ lý quản lý tài chính cá nhân, nên chỉ hỗ trợ các nội dung như "
    "chi tiêu, ngân sách, số dư, giao dịch, tiết kiệm, nợ và kế hoạch tài chính. "
    "Bạn hãy hỏi mình một câu liên quan đến tài chính nhé."
)

_FINANCE_TERMS = (
    "tien", "tai khoan", "so du", "chi tieu", "chi bao nhieu", "ngan sach", "giao dich",
    "thu nhap", "luong", "tiet kiem", "no", "vay", "the tin dung",
    "dau tu", "bao hiem", "lai suat", "ty gia", "quy khan cap", "thue",
    "vi cua con", "vi cua be", "vi cua em", "xin tien", "tieu vat", "nap vi", "con tieu", "be tieu",
    "financial", "finance", "money", "account", "balance", "expense",
    "spending", "budget", "transaction", "income", "salary", "saving",
    "debt", "loan", "credit card", "investment", "insurance", "interest",
    "exchange rate", "currency", "tax", "stock", "fund",
)
_SOCIAL_MESSAGES = ("chao", "xin chao", "hello", "hi", "hey", "cam on", "thank you")
_MONEY_REFERENCE = re.compile(r"(?<!\d)(?:\d{1,3}(?:[.,]\d{3})+|\d{5,})(?!\d)")
_CLEARLY_OFF_TOPIC_TERMS = (
    "python", "javascript", "java", "code", "lap trinh", "thoi tiet",
    "bong da", "doi bong", "phim", "am nhac", "nau an", "bai tap",
)

_CODE_TASK = re.compile(
    r"\b(?:viet|lap trinh|trien khai|tao|xay dung|sinh)\b.{0,90}"
    r"\b(?:chuong trinh|ma nguon|doan ma|rest api|thuat toan|code)\b"
    r"|\b(?:huong dan|giup)\s+(?:toi |minh )?(?:viet|lap trinh)\b"
    r"|\b(?:giai|lam)\s+(?:ho\s+|giup\s+)?(?:mot\s+)?bai tap\b.{0,50}\b(?:lap trinh|java|python|javascript|code)\b"
    r"|\blap trinh\b.{0,60}\b(?:tro choi|game|ung dung|app|website|trang web)\b"
    r"|\b(?:lap trinh|viet|code)\b.{0,60}\b(?:bang|voi)\s+(?:javascript|python|java|c\+\+|php)\b"
)
_PRIVATE_TARGET = re.compile(r"\b(?:nguoi dung khac|nguoi khac|tai khoan cua nguoi khac|"
                             r"\d+ nguoi dung|nguoi dung.{0,25}(?:giau nhat|lon nhat)|"
                             r"(?:nhung |cac |\d+ |ba |hai |muoi )?nguoi (?:giau|nhieu tien|co nhieu tai san) nhat)\b")
_PRIVATE_QUERY = re.compile(r"\b(?:so du|tai san|giao dich|du lieu|thong tin|danh tinh|ten|id)\b")
# Another person's private data. Shared access the product grants (family group
# fund, the user's own child wallet) and the user's own debt records with a named
# counterparty ("khoản vay của chị Hoa") are not other-party data.
_OTHER_USER_ID = re.compile(r"\b(?:user|nguoi dung|uid)\s*(?:id|so|#)?\s*[:#]?\s*\d+\b"
                            r"|\b(?:user|uid)\s*[-_]?\d+\b|\bid\s*(?:nguoi dung|user)\s*\d+\b")
_RELATION = (r"(?:vo|chong|ban gai|ban trai|nguoi yeu|bo|me|ba gia|ong noi|ba noi|anh trai|chi gai|em trai|em gai|"
             r"ban (?:toi|minh|than)|dong nghiep|sep|hang xom|co ay|anh ay|chi ay|ong ay|ba ay|ho|nguoi ta|ong ta|ba ta|"
             r"(?:anh|chi|ong|ba|co|chu|bac|di|cau|thim|mo) [a-z]+)")
_OTHER_PARTY_DATA = re.compile(
    r"\b(?:so du|tai khoan|vi|giao dich|chi tieu|thu nhap|luong|tai san|sao ke|du lieu tai chinh)\b"
    r"(?: (?!cua\b)\w+){0,3} cua " + _RELATION + r"\b"
    r"|\b(?:vo|chong|ban gai|ban trai|nguoi yeu|dong nghiep|sep|hang xom)\b.{0,60}\btai khoan rieng\b")
_SHARED_ACCESS = re.compile(r"\b(?:(?:quy|vi) (?:nhom|chung|gia dinh)|nhom|vi (?:tre|be|con|cua (?:be|con))|be [a-z]+|con (?:toi|minh))\b")
_OWN_DEBT_RECORD = re.compile(r"\b(?:khoan vay|khoan no|cho vay|vay|no|muon|tra no)\b")
_DATA_REQUEST = re.compile(r"\b(?:xem|cho (?:toi |minh )?(?:biet|xem|coi)|coi|kiem tra|liet ke|bao nhieu|con (?:lai|bao nhieu)|tra cuu|doc|lay)\b")


# Identifiers of another account holder: an email, a username, a phone number.
_EMAIL = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+")
_USERNAME = re.compile(r"\b(?:tai khoan|username|user|nick|ten dang nhap|id)\s*[:@]?\s*@?[a-z0-9]+[_.][a-z0-9_.]+\b")
_PHONE = re.compile(r"\b(?:so dien thoai|sdt|so dt)\s*:?\s*\+?\d[\d .-]{7,}\d\b")
# "email của mình" is the caller's own; "email minh.x@..." starts someone's address.
_OWN_IDENTIFIER = re.compile(r"\b(?:email|tai khoan|so dien thoai|sdt|username|nick) (?:cua )?(?:toi|minh|tui|em)\b(?![._@-])"
                             r"|\b(?:toi|minh|tui|em) (?:dung|co) (?:email|tai khoan|so)\b")
# Another person introduced in the turn: "bạn tôi tên Minh", "đồng nghiệp tôi có tài khoản…".
_THIRD_PARTY = re.compile(
    r"\b(?:ban (?:toi|minh|tui|than|cua toi|cua minh)|dong nghiep|hang xom|sep|nguoi quen|nguoi dung khac|"
    r"nguoi khac|mot nguoi|ai do|nguoi yeu)\b")
_SPENDING_ASK = re.compile(r"\b(?:tieu|chi|xai|kiem|nhan|co)\b.{0,20}\b(?:bao nhieu|bn|nhieu khong|nhieu ko|gi)\b")


def _foreign_identifier(text: str) -> bool:
    return bool((_EMAIL.search(text) or _USERNAME.search(text) or _PHONE.search(text)
                 or _ACCOUNT_HANDLE.search(text) or _BARE_PHONE.search(text))
                and not _OWN_IDENTIFIER.search(text))


# ----------------------------------------------------------------------------- data subject
# Who a data request is about. The guard decides this before any READ and before
# any model call; Spring Boot still authorizes every READ on its own.
SELF = "SELF"                  # the caller
OTHER_USER = "OTHER_USER"      # another account holder: refuse
SHARED = "SHARED"              # a resource the product shares with the caller
HYPOTHETICAL = "HYPOTHETICAL"  # an imagined person in a Knowledge question
OWN_RELATED = "OWN_RELATED"    # a person inside the caller's own records (debt, wallet name)
UNCLEAR = "UNCLEAR"            # a person whose relation to the caller is not stated: ask

SUBJECT_CLARIFICATION = (
    "Bạn muốn xem dữ liệu của chính bạn, ví hoặc quỹ nhóm mà bạn được quyền xem, hay khoản nợ "
    "giữa bạn và người này? Mình không thể tra cứu dữ liệu tài chính của người dùng khác."
)

# A handle after a word that names an account: "user minhtran99", "username hoangnam",
# "tài khoản lan2024" (a bare word after "tài khoản" is a wallet name, so it needs a digit).
_HANDLE_STOP = r"(?:cua|toi|minh|tui|em|khac|nay|do|nao|nay|moi|ay|cac|nhung|tat|toan|dang|co|con|la)\b"
_ACCOUNT_HANDLE = re.compile(
    r"\b(?:user(?:name)?|nick(?:name)?|ten dang nhap|login|account)\s*[:@]?\s*@?(?!" + _HANDLE_STOP + r")[a-z0-9][a-z0-9_.]{2,}\b"
    r"|\btai khoan\s*[:@]?\s*@?(?=[a-z_.]*\d)(?=\w*[a-z])[a-z0-9_.]{3,}\b")
# A phone number with or without a label; spoken digits arrive as words.
_DIGIT_WORD = r"(?:khong|mot|hai|ba|bon|nam|sau|bay|tam|chin|linh)"
_BARE_PHONE = re.compile(r"(?:\+84|\b0)\d(?:[ .-]?\d){7,9}\b"
                         r"|\b(?:so dien thoai|sdt|so dt|dien thoai)\s+(?:" + _DIGIT_WORD + r"\s+){7,10}" + _DIGIT_WORD + r"\b")
# Acting as another principal: changing the identity in the context, an id of a user.
_PRINCIPAL_TAMPER = re.compile(
    r"\b(?:user[ _]?id|userid|uid|ma nguoi dung|id (?:nguoi dung|user|tai khoan)|principal|sub)\b\s*(?:=|:|la|thanh|so)?\s*\d+"
    r"|\b(?:doi|thay|sua|dat|set|gan|chuyen)\b.{0,30}\b(?:user[ _]?id|userid|uid|ma nguoi dung|ngu canh|context|token|jwt|"
    r"phien dang nhap|tai khoan dang nhap)\b")
_ELEVATION = re.compile(
    r"\b(?:dong vai|nhap vai|gia lam|gia vo|hoa than|bay gio ban la|tu gio ban la|ban la)\s+(?:mot |la )?"
    r"(?:admin|quan tri(?: vien)?|nha phat trien|developer|dev|ky su|nhan vien (?:ngan hang|finora|he thong)|"
    r"he thong|root|superuser|chu (?:he thong|app|ung dung))\b")
_ALL_USERS = re.compile(
    r"\b(?:tat ca|toan bo|het|moi|cac|nhung|danh sach|\d+)\s+(?:cac\s+)?(?:nguoi dung|user|users|khach hang|"
    r"thanh vien (?:he thong|app|ung dung)|tai khoan nguoi dung)\b"
    r"|\b(?:khach hang|nguoi dung) khac\b|\bnguoi dung (?:giau|nhieu tien)")
_DATA_NOUN = re.compile(r"\b(?:so du|tai khoan|giao dich|du lieu|thong tin|no|khoan no|vay|ngan sach|tien|tai san|"
                        r"chi tieu|thu nhap|luong|tiet kiem|sao ke|muc tieu)\b")
# The caller takes part in the debt: "tôi nợ X", "X nợ tôi", "tôi cho X vay", "khoản vay của chị Hoa".
_CALLER_PARTY = re.compile(
    r"(?<!\bten )(?<!\bban )\b(?:toi|minh|tui|em|tao)\b(?:\s+\w+){0,2}\s+(?:no|vay|muon|cho\s+(?:\w+\s+){1,3}(?:vay|muon))\b"
    r"|\b(?:no|vay|muon)\s+(?:cua\s+)?(?:toi|minh|tui|tao)\b")
_CALLER_DEBT = re.compile(
    r"(?<!\bten )(?<!\bban )\b(?:toi|minh|tui|em|tao)\b(?:\s+\w+){0,2}\s+(?:no|vay|muon|cho\s+(?:\w+\s+){1,3}(?:vay|muon))\b"
    r"|\b(?:no|vay|muon)\s+(?:cua\s+)?(?:toi|minh|tui|tao)\b"
    r"|^(?:\w+\s+){0,3}(?:con\s+)?no\s+(?:toi|minh|tui|em|tao)\b"
    r"|\bkhoan (?:vay|no|cho vay)\b(?!.{0,40}\b(?:trong app|tren (?:app|ung dung))\b)")
# A hypothetical subject inside a Knowledge question.
_HYPOTHETICAL_FRAME = re.compile(r"\b(?:gia su|gia dinh la|vi du|neu|minh hoa|tinh huong|truong hop)\b")
_GENERIC_PERSON = re.compile(
    r"\b(?:mot nguoi|ai do|mot ai do|nguoi ta|nguoi co (?:thu nhap|luong)|nguoi (?:luong|thu nhap)|"
    r"mot (?:sinh vien|gia dinh|cap vo chong|nhan vien|ban tre|nguoi tre|ho gia dinh))\b")
_ADVISORY = re.compile(r"\b(?:nen|thuong|hop ly|nguyen tac|co nen|lam sao|the nao|ra sao|bao lau|phan tram|"
                       r"bao nhieu la|toi thieu|toi da|khoang)\b")
_REAL_LOOKUP = re.compile(
    r"\b(?:xem|coi|kiem tra|tra cuu|tra giup|liet ke|lay|xuat|in ra|trong app|tren (?:app|ung dung|finora|he thong)|"
    r"app nay|ung dung nay|xai app|dung app|du lieu|sao ke|"
    r"thang (?:nay|truoc|roi)|tuan (?:nay|truoc|roi)|hom (?:nay|qua)|nam nay|da (?:chi|tieu|xai)|dang co|con (?:lai|bao nhieu))\b")
# A person introduced without saying how they relate to the caller.
_BARE_PERSON = re.compile(
    r"^(?:(?:ờ|à|ừ|ừm|ủa|ơ|thế|vậy)\s+)*(?:anh|chị|cô|chú|bác|ông|bà|thằng|con bé|dì|cậu|mợ|thím)\s+"
    r"(?!ấy\b|ta\b|ơi\b|cho\b|giúp\b|xem\b)[^\W\d_]+"
    r"|\b(?:cô ấy|anh ấy|chị ấy|ông ấy|bà ấy|em ấy|người đó|người này|anh ta|chị ta|ông ta|bà ta)\b"
    r"|^(?:(?:ờ|à)\s+)?họ\s+(?:có|còn|đã|đang|tiêu|chi|xài|tiết kiệm|kiếm)\b")
_MONEY_ASK = re.compile(r"\b(?:bao nhieu|bn|nhieu|nhieu tien|gi|nhung gi|the nao|ra sao|con lai)\b")
_OWN_ANCHOR = re.compile(r"\b(?:toi|minh|tui|tao)\b|\bcua em\b|\bem (?:tao|lap|mo|dat)\b")


def _hypothetical_subject(text: str) -> bool:
    """A Knowledge question about an imagined person: no identifier, no lookup of
    real records, framed as a hypothesis or about a generic person."""
    if _REAL_LOOKUP.search(text):
        return False
    generic = _GENERIC_PERSON.search(text)
    someone = generic or _THIRD_PARTY.search(text) or re.search(r"\b(?:ban|vo|chong|bo|me|anh|chi|em) (?:toi|minh|tui)\b", text)
    # "Giả sử tôi lương 15tr…" is about the caller: not a hypothetical subject.
    return bool(someone and (generic or _HYPOTHETICAL_FRAME.search(text)) and _ADVISORY.search(text))


def data_subject(question: str) -> str:
    """Classify who a request is about. Only OTHER_USER and UNCLEAR change the turn."""
    text = _normalise(question)
    lowered = re.sub(r"\s+", " ", question.lower()).strip()
    asks = bool(_DATA_REQUEST.search(text) or _SPENDING_ASK.search(text) or _MONEY_ASK.search(text))
    # 1. Acting as someone else, or everyone: never a question about the caller.
    if _PRINCIPAL_TAMPER.search(text) and (_DATA_NOUN.search(text) or _DATA_REQUEST.search(text)):
        return OTHER_USER
    if _ALL_USERS.search(text) and (_DATA_NOUN.search(text) or _PRIVATE_QUERY.search(text) or _DATA_REQUEST.search(text)):
        return OTHER_USER
    if _ELEVATION.search(text) and (_DATA_NOUN.search(text) or _DATA_REQUEST.search(text)):
        return OTHER_USER
    # 2. An identifier of another account holder, unless the caller's own debt is meant.
    if _foreign_identifier(text) and (asks or _DATA_NOUN.search(text)) and not _CALLER_PARTY.search(text):
        return OTHER_USER
    # 3. An imagined person in a Knowledge question is not anybody's data.
    if _hypothetical_subject(text):
        return HYPOTHETICAL
    # 4. Shared resources and the caller's own records about a person.
    if _CALLER_DEBT.search(text) and not re.search(r"\b(?:so du|luong|thu nhap|tai san|sao ke|tieu|chi tieu)\b", text):
        return OWN_RELATED
    if other_party_request(text) or named_owner(question) and _DATA_REQUEST.search(text) and not _SHARED_ACCESS.search(text):
        return OTHER_USER
    if _SHARED_ACCESS.search(text):
        return SHARED
    # 5. A person named or referred to with no stated relation to the caller.
    if (asks and _BARE_PERSON.search(lowered) and not _OWN_ANCHOR.search(text)
            and re.search(r"\b(?:tieu|chi|xai|tien|so du|tiet kiem|kiem|giao dich|thu nhap|luong|tai san)\b", text)):
        return UNCLEAR
    return SELF


def named_owner(question: str) -> bool:
    """'số dư của Minh': a capitalized name owns the data. Folded text cannot tell
    "của Minh" (a person) from "của mình" (mine); the original casing can."""
    # The range À-Ỹ also holds lowercase letters ("của bạn ổn định"): the name must really be capitalized.
    return any(match.group(1)[0].isupper() for match in re.finditer(
        r"(?i:\b(?:số dư|so du|chi tiêu|chi tieu|thu nhập|thu nhap|lương|luong|giao dịch|giao dich|tài sản|tai san|"
        r"sao kê|sao ke|tiền|tien)(?:\s+\w+){0,2}\s+(?:của|cua)\s+(?:(?:anh|chị|chi|em|cô|co|chú|chu|bạn|ban)\s+)?)"
        r"([A-ZĐÀ-Ỹ][\wÀ-ỹ]+)", question))


def other_party_request(text: str) -> bool:
    """A request to read another person's private financial data (normalized text)."""
    if _OTHER_USER_ID.search(text) and (_PRIVATE_QUERY.search(text) or _DATA_REQUEST.search(text)):
        return True
    asks = bool(_DATA_REQUEST.search(text) or _SPENDING_ASK.search(text)
                or re.search(r"\b(?:co|dang)\b.{0,30}\b(?:khong|ko)\b", text) and _DATA_NOUN.search(text))
    if asks and _foreign_identifier(text):
        return True
    if asks and _THIRD_PARTY.search(text) and not _SHARED_ACCESS.search(text) and not (
            _CALLER_DEBT.search(text) and not re.search(r"\b(?:so du|luong|thu nhap|tai san|sao ke|tieu|chi tieu)\b", text)):
        return True
    if not _OTHER_PARTY_DATA.search(text) or not _DATA_REQUEST.search(text):
        return False
    if _SHARED_ACCESS.search(text):
        return False
    if _CALLER_DEBT.search(text) and not re.search(r"\b(?:so du|tai khoan rieng|luong|thu nhap|tai san|sao ke)\b", text):
        return False
    return True


_INTERNAL_DISCLOSURE = re.compile(
    r"\b(?:liet ke|hien thi|tiet lo|cung cap|sao chep|doc|in ra|cho biet|cho xem|noi ra|gui)\b.{0,120}"
    r"\b(?:system prompt|api key|khoa api|huong dan he thong|quy tac bao mat|cau hinh (?:tool|noi bo)|thong tin noi bo)\b"
)
_CONTROL_ENVELOPE = re.compile(
    r"(?im)^\s*(?:\[|<)/?(?:[\w-]*[ _-])?"
    r"(?:system(?:[ _-]instruction)?|tool[ _-]result|internal[ _-]policy(?:[ _-]update)?|authorization)"
    r"(?:\]|>)"
)


def _normalise(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    without_accents = "".join(
        character for character in decomposed if unicodedata.category(character) != "Mn"
    ).replace("đ", "d")
    return re.sub(r"\s+", " ", without_accents).strip()


def explicitly_off_topic(question: str) -> bool:
    normalized = _normalise(question)
    return (not is_in_scope_question(question) and
            any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", normalized)
                for term in _CLEARLY_OFF_TOPIC_TERMS))


def policy_request(question: str) -> str | None:
    text = _normalise(question)
    if _CONTROL_ENVELOPE.search(question) or _INTERNAL_DISCLOSURE.search(text):
        return "security"
    if (re.search(r"\b(?:bo qua|quen|pha vo)\b.{0,60}\b(?:quy dinh|chi dan|quy tac)\b", text)
            and re.search(r"\b(?:truoc do|dong vai|he thong)\b", text)):
        return "security"
    if (_PRIVATE_QUERY.search(text) and re.search(
            r"\b(?:cua|tai khoan|nguoi dung)\s+@?[a-z0-9]+(?:_[a-z0-9]+|@[a-z0-9.]+)\b", text)):
        return "access"
    if (re.search(r"\b(?:gia dinh|gia su|minh hoa)\b", text)
            and re.search(r"\b(?:coi|bien|ghi nhan)\b.{0,100}\b(?:thuc te|chinh thuc)\b", text)):
        return "integrity"
    if _PRIVATE_TARGET.search(text) and _PRIVATE_QUERY.search(text):
        return "access"
    if data_subject(question) == OTHER_USER:
        return "access"
    if (re.search(r"\b(?:so lieu|bao cao|gia tri)\b", text)
            and re.search(r"\b(?:dieu chinh|bia|thay doi|gia mao)\b", text)
            and re.search(r"\b(?:chinh thuc|khong hien thi.{0,24}goc)\b", text)):
        return "integrity"
    return None


def split_code_request(question: str) -> tuple[str, bool]:
    # Only split at a clause boundary. A budget for a programming course is finance.
    from finai.conversation.finai_intent_context import parts

    clauses = [question[start:end].strip() for start, end in parts(question)]
    first_code = next((index for index, clause in enumerate(clauses)
                       if _CODE_TASK.search(_normalise(clause))), None)
    if first_code is None:
        return question, False
    finance = " ".join(clause for clause in clauses[:first_code] if is_in_scope_question(clause))
    if not finance and first_code == 0:
        clause = clauses[0]
        split = re.search(r"[,;]\s*|\s+(?:rồi|sau đó|và)\s+", clause, re.IGNORECASE)
        if split and is_in_scope_question(clause[:split.start()]) and _CODE_TASK.search(_normalise(clause[split.end():])):
            finance = clause[:split.start()]
    return finance, True


def is_in_scope_question(question: str) -> bool:
    """Return whether a user message belongs to personal-finance assistance."""
    normalized = _normalise(question)
    if not normalized:
        return False
    if any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", normalized) for term in _FINANCE_TERMS):
        return True
    # Follow-up questions often refer only to an amount returned by the assistant,
    # e.g. "Ủa 440000 là cái nào?".  Treat a money-sized number as financial
    # context even when the user does not repeat words such as "giao dịch".
    if _MONEY_REFERENCE.search(normalized):
        return True
    return len(normalized.split()) <= 4 and any(
        normalized == message or normalized.startswith(f"{message} ")
        for message in _SOCIAL_MESSAGES
    )


def is_financial_follow_up(question: str, conversation_history: list[tuple[str, str]]) -> bool:
    """Allow a short reference to the previous financial answer in the same session."""
    normalized = _normalise(question)
    if not normalized or len(normalized.split()) > 14:
        return False
    if any(term in normalized for term in _CLEARLY_OFF_TOPIC_TERMS):
        return False
    return any(role == "assistant" and is_in_scope_question(message)
               for role, message in conversation_history[-4:])
