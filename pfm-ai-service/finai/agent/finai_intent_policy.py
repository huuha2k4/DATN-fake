"""Purpose-first intent policy shared by Chat and Voice routing.

The Router decides *why* the user is writing before it decides *which* module
or tool applies.  This module is deterministic and performs no I/O and no model
call.  It only answers three purpose questions for a single clause:

* ``KNOWLEDGE``: explanation, definition, example or hypothetical arithmetic that
  needs no personal data.
* ``ADVISOR``: evaluation, advice or simulation anchored on the user's own data.
* ``None``: no purpose override; module routing decides READ, WRITE or UNCERTAIN.

An explicit, affirmative write command always wins over KNOWLEDGE and ADVISOR so
that a command is never answered as advice, and a question, hypothesis or
negated action is never promoted to WRITE by this module.
"""
from __future__ import annotations

import re
import unicodedata

from finai.conversation.finai_intent_context import NEGATED_WRITE, fold

KNOWLEDGE = "KNOWLEDGE"
ADVISOR = "ADVISOR"

# Topic-change and filler prefixes carry no purpose of their own.
# Folded "gia dinh" is both "gia dinh" (family) and "gia dinh" (assume). The
# accented text decides; unaccented text needs an assumption cue after it.
_ASSUME_UNACCENTED = re.compile(r"\bgia dinh(?=\s+(?:thu nhap|luong|moi|neu|la\b|rang\b|\d|ban co|co \d))")
_TOPIC_SWITCH = re.compile(
    r"^(?:(?:doi|chuyen)(?: sang)? chu de(?: khac)?|dung (?:viec|cai) do(?: lai)?|tam dung(?: viec do)?|"
    r"bo qua(?: viec do)?|thoi(?: (?:khong|chua) \w+(?: \w+)? nua)?|(?:khong|chua) (?:tao|ghi|nap|lap) nua|"
    r"thoi khong (?:can|lam) nua)(?: di| nhe| nha)?\s*[,.;:!-]*\s*")
_LEAD = re.compile(r"^(?:(?:vay|the(?! nao)|roi|gio|bay gio|a|u|oi|ok|uh)\s+)+")
_POLITE = r"(?:(?:hay|vui long|lam on|giup (?:toi|minh|tui|em)|nho|ban|finai|cho (?:toi|minh|tui|em))\s+)*"
_WRITE_VERB = (r"(?:ghi(?: nhan| lai| chep)?|tao|them|lap(?! ke hoach)|dat(?! cau)|mo(?! phong)|nap|nop|gop|dong gop|bo sung|"
               r"tra(?: no| gop| goc| tien)?|thanh toan|chuyen(?! sang (?:xem|ky|chu de))|nang|tang|giam|"
               r"doi(?! sang (?:xem|ky|chu de))|sua|cap nhat|chinh|nhac|cap|thu lai|thu hoi|rut|xoa)")
_IMPERATIVE = re.compile(rf"^{_POLITE}{_WRITE_VERB}\b")
_POLITE_COMMAND_END = re.compile(r"\b(?:duoc khong|dc khong|dc ko|duoc ko|duoc k|giup (?:toi|minh)|nhe|nha|di)\W*$")
_QUESTION = re.compile(
    r"\b(?:co nen|nen khong|co on|on khong|on ko|hop ly|the nao|ra sao|nhu nao|bao lau|neu|gia su|"
    r"co du|du khong|tai sao|vi sao|la gi|nghia la)\b|\bthi\b.*\b(?:bao nhieu|sao|the nao|duoc gi)\b|\b(?:khong|ko|chua|nao|sao|gi|nhi)\W*$")

# The user's own data, not merely a first-person pronoun.
_DATA_ANCHOR = re.compile(
    r"\b(?:cua (?:toi|minh|tui|em|tao|bo|me)\b|thuc te|da ghi(?: nhan)?|so lieu (?:cua|that|thuc|da)|"
    r"du lieu (?:cua|that|thuc)|so du (?:that|thuc)|voi so du|tien luong|thu nhap (?:hien co|da|thang nay|that)|"
    r"cac khoan (?:toi|minh|tui)|theo muc (?:toi|minh|tui)|muc chi (?:thuc te|cua|hien tai)|dao nay|gan day|"
    r"(?:nhieu|it) (?:nhu )?the nay|"
    r"(?:nen|co the) (?:dieu chinh|giam|cat|bot|thay doi)\b.{0,30}\b(?:khoan|muc|danh muc|cai) nao|"
    r"(?:dieu chinh|cat giam|giam bot|toi uu|sap xep) (?:lai )?(?:cac|nhung) (?:khoan|muc) (?:chi|thu)|"
    r"(?:toi|minh|tui) (?:dang|da|van) (?:vay|no|chi|tieu|co)|my (?:spending|income|budget|finances?)|"
    r"(?:voi|theo|bang|dua tren) (?:muc |so )?(?:luong|thu nhap|tien|so du)(?: \w+)? (?:hien tai|hien co|dang co|bay gio|gio)|"
    r"(?:luong|thu nhap|so du|vi) (?:hien tai|hien co|bay gio) (?:cua )?(?:toi|minh|tui)|"
    r"tien (?:toi|minh|tui) (?:dang )?co|vi (?:toi|minh|tui)\b|(?:no|chi tieu) (?:nhieu|it) the nay|"
    # Manual acceptance: the user's own finances named without "của".
    r"tai chinh (?:cua )?(?:toi|minh|tui) (?:hien (?:tai|nay) |thang nay )?(?:sao|the nao|ra sao|on)|"
    r"(?:toi|minh|tui) (?:tiet kiem them|phan bo thu nhap)\b.{0,20}\b(?:moi thang|hang thang|thang nay|thang toi)|"
    r"phan bo thu nhap (?:cua |hien tai cua )?(?:toi|minh|tui))")
_SUBJECT_ANCHOR = re.compile(
    r"\b(?:toi|minh|tui|em) (?:co )?nen\b|\b(?:toi|minh|tui) (?:muon|can|dinh) (?:tiet kiem|giam|cat|mua|tra|danh|de danh)\b"
    r"|\b(?:toi|minh|tui) (?:chi|tieu) (?:nhieu|it|co)\b|\b(?:toi|minh|tui) co (?:the|du)\b"
    r"|\b(?:goi y|de xuat|khuyen|tu van) (?:cho |giup )?(?:toi|minh|tui|em)\b"
    r"|\bap dung (?:cho|vao|voi) (?:toi|minh|tui)\b|\b(?:toi|minh|tui) (?:co |dang )?(?:lam|chi|tieu|theo) dung\b"
    r"|\b(?:danh gia|phan tich|nhan xet) (?:giup|cho) (?:toi|minh|tui)\b"
    r"|\b(?:toi|minh|tui) (?:co )?(?:dang )?(?:chi|tieu|xai) (?:qua tay|qua muc|nhieu (?:qua|khong)|lo tay)\b"
    r"|\b(?:lap|len|xay dung) ke hoach (?:tai chinh|chi tieu)\b.{0,30}\b(?:giup|cho) (?:toi|minh|tui)\b")
_STRONG_ADVICE = re.compile(
    r"\b(?:danh gia|phan tich|nhan xet|tu van|uu tien|hop ly|(?:co )?on (?:khong|ko|k|chua|ha)|on ko|"
    r"co du|du (?:de|tien|kha nang|suc)|kha nang|tiem luc|mo phong|lap ke hoach|ke hoach chi|phan bo|ap dung|"
    r"dua (?:vao|tren|theo)|theo (?:du lieu|so lieu|cach)|lay so lieu|(?:dung|su dung) (?:thu|chi|so|tien|thu nhap|du lieu)\w*|"
    r"dang lo|co van de|van de gi|xu huong|(?:nhieu|it) hon hay|tang hay giam|cai thien|xau di|bien dong|xu ly|"
    r"dieu chinh|nghi cach|tinh hinh|buc tranh|tong the|giam|cat(?: bot| giam)?|tiet kiem them|de danh|chua (?:lai|ra)|"
    r"anh huong|bay di|nen|co the giam|bat thuong|qua tay|vung tay|(?:lam|chi|tieu|dang|theo) dung (?:chua|khong|ko|k)|dung (?:ti le|ty le|quy tac|nguyen tac)|hoang phi|lang phi|(?:tieu|chi) (?:co )?lo|lo tay|bot lai|bot di|sao roi)\b")
_HOW_TO = re.compile(r"\b(?:the nao|nhu the nao|nhu nao|ra sao|cach|lam sao|lam the nao)\b")
_WEAK_ADVICE = re.compile(r"\b(?:the nao|ra sao|thi sao|nhu nao)\b")
_READ_CUE = re.compile(
    r"\b(?:xem|liet ke|cho xem|cho coi|coi|bao nhieu|con (?:lai|may|nhieu|nhieu)|so du|tong (?:thu|chi|so)|"
    r"danh sach|may khoan|ai dang|gom gi|co gi)\b")
_FEASIBILITY = re.compile(
    r"\b(?:chi|tieu|mua|sam|tang|giam|vay|tra|de danh|tiet kiem|di|nghi viec|song|ganh|chiu|kham)\b.*\b(?:co on|on khong|on ko|co nen|nen khong|"
    r"co du|du (?:khong|ko|k)|hop ly khong|co sao khong|(?:co )?(?:ganh |chiu |kham )?noi (?:khong|ko|k)|co noi|ganh noi|"
    r"chiu noi|kham noi|tru (?:duoc|noi)|song (?:duoc|noi)|(?:co )?duoc (?:khong|ko|k)\W*$)")
# Recording verbs keep "... được không?" a polite command; consumption verbs make it a question.
_RECORD_VERB = re.compile(r"\b(?:ghi|tao|lap|nap|nhap|them (?:khoan|giao dich|vao)|chuyen|dat|sua|cap nhat|gop|bo them)\b")

_KNOWLEDGE_ASK = re.compile(
    r"\b(?:la gi|la (?:khoan|loai|cai|phi) gi|nghia la (?:gi|sao)|la sao|giai thich|dinh nghia|khac(?: nhau)?(?: nhu)? (?:the nao|nao|ra sao|nhu nao|gi)|"
    r"khac .{1,40}(?:the nao|ra sao|nhu nao)|khac .{0,40}\bo (?:diem|cho) nao|co can (?:nhieu|mot|phai|thiet)|su khac nhau|phan biet|so sanh .{1,60}\b(?:va|voi)\b|tai sao|vi sao|ly do|"
    r"hoat dong|the nao|ra sao|nhu nao|lam sao|lam the nao|cach|nguyen tac|quy tac|co tac dung|dung de|de lam gi|"
    r"co nhat thiet|anh huong|dau hieu|nhan biet|minh hoa|vi du(?! lich)|(?:muon|can) hieu|hieu (?:ve|ro)|noi (?:ro|them)|"
    r"meo|kinh nghiem|loi khuyen|nen (?:giu|co|de|chia|lam)|co nen)\b")
_FINANCE_TOPIC = re.compile(
    r"\b(?:no|vay(?!\W*$)|cong no|lai suat|lai kep|lai don|tien lai|lai vay|lai ngan hang|tien|quy|ngan sach|han muc|phong bi|tiet kiem|de danh|"
    r"dau tu|co phieu|trai phieu|etf|chung khoan|lam phat|suc mua|danh nghia|gia tri thuc|mat gia|thu nhap|luong|"
    r"chi tieu|chi phi|tai chinh|lua dao|chuyen tien|bao hiem|the tin dung|tra gop|dong tien|thanh khoan|"
    r"tai san|tich luy|ty gia|thue|tin dung|tin chap|the chap|diem tin dung|du no|phi thuong nien|khau hao|"
    r"chi phi co hoi|nhan tho|vi dien tu|ngan hang|the ghi no|the atm|(?:nhieu|cac|mot) vi|"
    r"50(?:\s*[/\-]\s*|\s+)30(?:\s*[/\-]\s*|\s+)20)\b")
# "Vay 20 triệu … thì mỗi tháng trả bao nhiêu", "thu nhập 8 triệu … thì có ổn không":
# a conditional on stated figures is a worked example, not a read of the user's data.
_HYPOTHETICAL = re.compile(r"\b(?:gia su|vi du(?! lich)|minh hoa|neu|tinh thu|thu tinh|mot (?:chiec|cai|can|mon|khoan vay|nguoi)"
                           r"|thi (?:moi|hang) (?:thang|nam|ngay|ky)|thi co (?:on|du|hop ly|nen|duoc|sao))\b")
_STRONG_HYPOTHETICAL = re.compile(r"\b(?:gia su|vi du(?! lich)|minh hoa)\b")
_AMOUNT = re.compile(r"\d|\b(?:mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi|tram|nghin|ngan|trieu|cu|xi|lit)\b")
_PERIOD = re.compile(r"\b(?:(?:thang|tuan|quy|nam|ky) (?:nay|truoc|qua|toi|sau)|hom (?:nay|qua|kia)|thang \d{1,2})\b")
_RESOURCE = re.compile(r"\b(?:vi (?:tien mat|ngan hang|cua|tre|con|be|momo|zalo)|tai khoan cua|giao dich|danh muc (?:chi|thu)|quy (?:mua|hoc|du lich|cuoi|xay|sua|di))\b")


def core(text: str) -> str:
    """Folded clause without topic-change and filler prefixes."""
    raw = re.sub(r"giả\s+định", "giả sử", unicodedata.normalize("NFC", text).casefold())
    # "lãi" (interest) and "lại" (again) fold to the same word: keep the
    # interest sense explicit while the accent is still available.
    raw = re.sub(r"\blãi\b(?!\s+(?:suất|kép|đơn|vay|ngân hàng))", "lãi suất", raw)
    # The particle "vậy" folds to "vay" (borrow); it carries no finance topic.
    raw = re.sub(r"\bvậy\b", " ", raw)
    words = fold(raw).strip()
    if words == raw.strip():
        words = _ASSUME_UNACCENTED.sub("gia su", words)
    previous = None
    while previous != words:
        previous = words
        words = _TOPIC_SWITCH.sub("", words, count=1).strip()
        words = _LEAD.sub("", words, count=1).strip()
    return words


def affordability(text: str) -> bool:
    """'Tiêu thêm 2 củ được không?', 'mua xe 25 triệu có nổi không': a question about
    whether the user can afford something, never a command to record it."""
    words = core(text)
    capacity = re.search(r"\b(?:ganh|kham|chiu|tru) noi\b|\bco (?:du|noi)\b.{0,60}\b(?:khong|ko|k)\W*$", words)
    return bool((_FEASIBILITY.search(words) or capacity) and not _RECORD_VERB.search(words))


def imperative_write(text: str) -> bool:
    """An affirmative command to perform a business operation, not a question about it."""
    words = core(text)
    if not words or NEGATED_WRITE.match(words) or not _IMPERATIVE.match(words):
        return False
    if affordability(text) or _PLAN_DOCUMENT.match(words) or _EFFECT_QUESTION.search(words):
        return False
    if _POLITE_COMMAND_END.search(words):
        return True
    return not (words.endswith("?") or _QUESTION.search(words))


# --- WRITE Intent Gate -------------------------------------------------------
# Naming a business operation ("trả nợ", "góp", "ngân sách") says WHICH module
# the turn is about; it never says the user asked to PERFORM it.  The gate
# decides the second question for a turn the module router routed to WRITE.
AUTHORIZED_INTENT = "AUTHORIZED_INTENT"
NON_WRITE_INTENT = "NON_WRITE_INTENT"
UNCERTAIN_INTENT = "UNCERTAIN"

_FILLER = re.compile(r"^(?:(?:o|a|u|um|uhm|uh|e|ok|oke|thi|the|vay|roi|gio|nay|oi|alo)\b[\s,.]*)+")
# A request marker turns a question-shaped sentence into a polite command:
# "Có thể ghi giúp mình…không?", "Bạn tạo giùm mình…được không?".
# Folded "nhỏ" (small) is also "nhờ" (please): only a leading "nhờ" asks.
_REQUEST_MARKER = re.compile(r"\b(?:giup|gium|dum|ho) (?:toi|minh|tui|em|tao)\b|\b(?:co the|lam on|vui long)\b|^(?:ban )?nho\b")
_REQUEST_VERB = re.compile(
    r"\b(?:ghi(?: nhan| lai| chep)?|tao|them|lap|dat|nap|nop|gop|dong gop|bo sung|tra(?: no| gop| tien)|thanh toan|"
    r"chuyen(?: tien| khoan)?|tang|giam|nang|doi|sua|cap nhat|chinh|nhac|cap|thu hoi|rut|mo)\b")
# "Tôi vừa trả nợ anh Nam 2 triệu": a past business event reported with an amount.
_REPORTED_EVENT = re.compile(
    r"^(?:(?:hom nay|hom qua|(?:sang|trua|chieu|toi|dem) (?:nay|qua)|vua nay|luc nay|ban nay)\s+)?"
    r"(?:(?:toi|minh|tui|em|tao|vo|chong|be \w+|con)\s+)?"
    r"(?:(?:vua|da|moi|vua moi|hom nay|hom qua|moi vua)\s+)*"
    r"(?:chi|tieu|mua|tra|nap|gop|nhan|duoc|vay|muon|cho \w+ (?:vay|muon)|cho vay|ban|thu|dong|nop|an|do xang|"
    r"chuyen|rut|lanh|linh|bi tru)\b")
# "Tôi muốn mua máy ảnh": the existing purchase-goal flow (a PENDING goal proposal).
_DESIRE = re.compile(r"^(?:(?:toi|minh|tui|em|con)\s+)?(?:muon|dinh|can|se)\s+(?:mua|sam|tiet kiem|de danh|tich luy|danh dum|gom)\b")
_AMOUNT_TOKEN = re.compile(r"\d|\b(?:k|nghin|ngan|trieu|tr|cu|lit|xi|chuc|tram|dong|vnd)\b")
_ASKS = re.compile(
    # Folded "máy" (machine) is also "mấy" (how many): only counted forms ask.
    r"\b(?:bao nhieu|bn|may (?:cai|khoan|lan|thang|ngay|tuan|tien|dong|muc|vi|nguoi)|(?:con|het|duoc|co|tieu|chi) may|"
    r"gi|nao|sao|khi nao|o dau|ai|co kip|co bi|co phai|co nen|nen khong|tai sao|vi sao|"
    r"la gi|nghia la|the nao|ra sao|nhu nao|thi sao|hay khong|duoc gi|co (?:\w+ ){0,8}(?:khong|ko|k|chua))\b"
    r"|\b(?:khong|ko|chua|nhi|ha|a)\W*$")
# "Lập cho tôi kế hoạch tiết kiệm": the object is a written plan, which is advice.
# Finora's budget entity is itself called "kế hoạch ngân sách" and stays a WRITE object.
_PLAN_DOCUMENT = re.compile(
    r"^" + _POLITE + r"(?:lap|tao|lam|xay dung|len|dua ra|soan)(?: (?:cho|giup|gium|ho) (?:toi|minh|tui|em))?"
    r"(?: (?:mot|1|cai))? (?:ke hoach|phuong an|lo trinh|chien luoc)\b(?! ngan sach)")
# "Lập ngân sách có giúp tiết kiệm được không?": the action is the topic of a
# question about its effect, not a request to perform it.
_EFFECT_QUESTION = re.compile(
    r"\bco (?:thuc su |that su |that )?(?:giup|tot|loi|ich|hieu qua|tac dung|can thiet|lam (?:giam|tang))\b"
    r".*\b(?:khong|ko|k|chua)\W*$")
_LOOKUP = re.compile(
    r"\b(?:xem|coi|liet ke|chi tiet|kiem tra|tra cuu|thong ke|bao cao|tong hop|lich su|danh sach|cho (?:toi|minh|tui|em) "
    r"(?:biet|xem|coi)|con (?:lai|bao nhieu|nhieu)|da (?:\w+ ){1,4}chua)\b")


def _gate_text(text: str) -> str:
    words = core(text)
    previous = None
    while previous != words:
        previous = words
        words = _FILLER.sub("", words, count=1).strip()
    # "số dư bằng không", "không đồng": the number zero, not a question particle.
    return re.sub(r"\b(?:bang|tu|ve) khong\b|\bkhong (?=dong\b)", lambda m: m.group(0).replace("khong", "0"), words)


def _clause_authorizes(clause: str) -> bool:
    words = _gate_text(clause)
    if (not words or NEGATED_WRITE.match(words) or affordability(clause)
            or _PLAN_DOCUMENT.match(words) or _EFFECT_QUESTION.search(words)):
        return False
    asks = words.endswith("?") or bool(_ASKS.search(words))
    if _IMPERATIVE.match(words):
        # A command, or a polite command in question form ("…được không?").
        return (not asks or bool(_POLITE_COMMAND_END.search(words))
                or bool(_REQUEST_MARKER.search(words) and _REQUEST_VERB.search(words)))
    if _REQUEST_MARKER.search(words) and _REQUEST_VERB.search(words) and not _LOOKUP.search(words):
        # "Có thể ghi giúp mình khoản chi 50k không?": a request, not a question.
        return True
    if asks or _LOOKUP.search(words):
        return False
    if _DESIRE.match(words):
        return True
    # A reported event or a bare amount statement ("Ăn trưa 50k") keeps the
    # existing proposal flow; the amount is the evidence of a record request.
    return bool(_AMOUNT_TOKEN.search(words)) and bool(_REPORTED_EVENT.match(words) or not _KNOWLEDGE_ASK.search(words))


# "… hết/mất/tốn 80 nghìn": the amount a past event cost.
_SPENT_AMOUNT = re.compile(r"\b(?:het|mat|ton)\s+(?:khoang\s+|tam\s+)?\d")


def reported_transaction(text: str) -> bool:
    """A past money event told with its amount ("Hôm qua đổ xăng hết 80 nghìn",
    "Nhận lương 18 triệu vào Vietcombank"): the record flow of the transaction
    module, which still ends in a PENDING proposal and its own Confirm."""
    words = _gate_text(text)
    if (not words or words.endswith("?") or _ASKS.search(words) or _LOOKUP.search(words)
            or NEGATED_WRITE.search(words) or _hypothetical(words) or affordability(text)):
        return False
    return bool(_AMOUNT_TOKEN.search(words) and (_REPORTED_EVENT.match(words) or _SPENT_AMOUNT.search(words)))


def write_intent(text: str) -> str:
    """AUTHORIZED_INTENT, NON_WRITE_INTENT or UNCERTAIN for a turn routed to WRITE.

    AUTHORIZED_INTENT only confirms the conversational purpose; ownership and
    execution rights stay with the PENDING proposal, Confirm and Spring Boot."""
    from finai.conversation.finai_intent_context import parts
    words = _gate_text(text)
    if not words:
        return UNCERTAIN_INTENT
    if NEGATED_WRITE.match(words) or _PLAN_DOCUMENT.match(words) or _EFFECT_QUESTION.search(words):
        return NON_WRITE_INTENT
    clauses = [text[start:end] for start, end in parts(text)] or [text]
    if any(_clause_authorizes(clause) for clause in clauses):
        return AUTHORIZED_INTENT
    if (words.endswith("?") or _ASKS.search(words) or _LOOKUP.search(words) or affordability(text)
            or NEGATED_WRITE.search(words) or _hypothetical(words)):
        return NON_WRITE_INTENT
    if _IMPERATIVE.match(words) or _REQUEST_VERB.search(words):
        # An operation verb without a question or an amount: the module flow
        # already asks for the missing amount, which is the existing clarification.
        return AUTHORIZED_INTENT
    return UNCERTAIN_INTENT


def non_write_purpose(text: str) -> str:
    """For a NON_WRITE turn: NEGATED, KNOWLEDGE, ADVISOR or READ."""
    words = _gate_text(text)
    if NEGATED_WRITE.match(words):
        return "NEGATED"
    if general_question(text) or knowledge_purpose(text):
        return KNOWLEDGE
    if _LOOKUP.search(words) or re.search(r"\b(?:bao nhieu|bn|gi|nao|khi nao|o dau|ai)\b", words):
        return "READ"
    if (not personal_anchor(text) and not _PERIOD.search(words)
            and re.search(r"\b(?:khac nhau|phuong phap|cach|nen .{1,40} hay|snowball|avalanche)\b", words)):
        return KNOWLEDGE
    # An opinion about the user's own situation is Advisor; without any
    # personal anchor ("Tạo ví có mất phí không?") it is a general question.
    if (personal_anchor(text) or _PERIOD.search(words)
            or re.search(r"\b(?:toi|minh|tui|em|nha minh|cua toi|cua minh|vi (?:con|be|tre)|cua (?:con|be))\b", words)):
        return ADVISOR
    return KNOWLEDGE


def personal_anchor(text: str) -> bool:
    words = core(text)
    return bool(_DATA_ANCHOR.search(words) or _SUBJECT_ANCHOR.search(words))


def advisor_purpose(text: str) -> bool:
    words = core(text)
    if not words or imperative_write(text):
        return False
    if affordability(text):
        return True
    if not personal_anchor(text):
        return False
    if not _DATA_ANCHOR.search(words) and _HOW_TO.search(words):
        # "Toi nen ... the nao" without the user's data is a method question:
        # leave it to the existing advice rules, never force Advisor here.
        return False
    if _STRONG_ADVICE.search(words):
        return True
    rule = re.search(r"\b(?:quy tac|nguyen tac|phuong phap|cach (?:chia|nay|do)|\d+\s*/\s*\d+\s*/\s*\d+)\b", words)
    if rule and (_KNOWLEDGE_ASK.search(words) or re.search(r"\b(?:bang|vao|voi)\b", words)):
        return True
    return bool(_WEAK_ADVICE.search(words) and not _READ_CUE.search(words))


def _quantity(words: str) -> bool:
    # The article of an indefinite example ("một cái", "một chiếc") is not an amount.
    return bool(_AMOUNT.search(re.sub(r"\bmot (?=chiec|cai|can|mon|khoan vay|nguoi)", "", words)))


def _hypothetical(words: str) -> bool:
    # "một cái/chiếc …" is an example only together with a quantity ("một cái xe 500 triệu").
    return bool(_HYPOTHETICAL.search(re.sub(r"\bmot (?=chiec|cai|can|mon|khoan vay|nguoi)", "", words))
                or _HYPOTHETICAL.search(words) and _quantity(words))


def knowledge_purpose(text: str) -> bool:
    words = core(text)
    if not words or imperative_write(text) or personal_anchor(text):
        return False
    if _STRONG_HYPOTHETICAL.search(words) and _AMOUNT.search(words) and _FINANCE_TOPIC.search(words):
        return True
    if _PERIOD.search(words) or _RESOURCE.search(words) and not re.search(r"\b(?:la gi|nghia la)\b", words):
        return False
    if not _FINANCE_TOPIC.search(words) and not (_HYPOTHETICAL.search(words) and _quantity(words)):
        return False
    if _HYPOTHETICAL.search(words) and _quantity(words):
        return True
    if _READ_CUE.search(words):
        return False
    return bool(_KNOWLEDGE_ASK.search(words))


def classify(text: str, *, child: bool = False) -> str | None:
    """Return KNOWLEDGE, ADVISOR or None for one clause. Never authorizes a tool."""
    if imperative_write(text):
        return None
    if not child and advisor_purpose(text):
        return ADVISOR
    if knowledge_purpose(text):
        return KNOWLEDGE
    return None


_REFERENT = re.compile(
    r"\b(?:(?:cai|khoan|muc|mon|vu|nhom|vi|thu)(?: \w+)? (?:do|kia|nay|ay|cu)|cai gan day(?: nhat)?|"
    r"(?:nhu|giong)(?: \w+)? (?:luc nay|vua roi|hom truoc|lan truoc|truoc)|the con|con cai)\b")


def referential(text: str) -> bool:
    """The turn points at something unnamed: answerable only after clarification."""
    return bool(_REFERENT.search(core(text)))
_CHANGE = re.compile(r"\b(?:thay doi|sua|doi|bo|xoa|tao|ghi|them|nap|chuyen|huy)\b")


def general_question(text: str) -> bool:
    """A finance question with no personal anchor, referent or operation verb."""
    words = core(text)
    asks = words.endswith("?") or bool(re.search(r"\b(?:khong|ko|sao|gi|nao|nhi|chua)\W*$", words))
    return bool(asks and _FINANCE_TOPIC.search(words) and not personal_anchor(text)
                and not _REFERENT.search(words) and not _CHANGE.search(words) and not _READ_CUE.search(words)
                and not _PERIOD.search(words))


_FINANCIAL_CUE = re.compile(
    r"\b(?:(?:thang|quy|ky|nam) (?:nay|truoc|sau|toi|\d{1,2})|thang (?:mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi)\w*|"
    r"du lieu|so lieu|ty le|ti le|ap dung|cua (?:toi|minh|tui)|"
    r"(?:them|ghi|tao|lap|nap|gop|tra|vay|muon|chuyen|rut)\b.*(?:\d|k\b|nghin|ngan|trieu|cu\b)|"
    r"phi|the (?:tin dung|ngan hang|atm)|tin dung|khoan)\b")


def lacks_scope_evidence(text: str) -> bool:
    """Out-of-scope refusal needs positive evidence; a turn with a financial
    cue (period, own data, money operation) is clarified instead of refused."""
    return not _FINANCIAL_CUE.search(core(text)) and not referential(text)
