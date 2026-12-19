"""Bounded, deterministic transformations for Vietnamese speech."""
from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata
from finai.agent.action_dialog import fold

ONES = dict(zip("khong mot hai ba bon nam sau bay tam chin".split(), range(10)))
ONES.update(tu=4, lam=5)
WORD = "(?:" + "|".join([*ONES, "muoi", "tram", "linh", "le"]) + ")"
VALUE = rf"(?:\d+(?:[.,]\d+)*|{WORD}(?: +{WORD}){{0,6}})"
SCALE = {"dong": 1, "vnd": 1, "d": 1, "nghin": 1000, "ngan": 1000, "k": 1000,
         "trieu": 1000000, "tr": 1000000, "cu": 1000000, "lit": 100000, "xi": 100000,
         "ty": 1000000000, "ti": 1000000000, "toi": 1000000000}
MONEY = re.compile(
    rf"(?<![\w/.,-])(?P<value>{VALUE}) *(?P<unit>{'|'.join(SCALE)})"
    rf"(?:\b(?: +(?P<lower>{VALUE}) +trieu\b| +(?P<tail>ruoi|\d{{1,3}}|{WORD})(?![\w/-]|[.,]\d))?"
    rf"|(?<=tr)(?P<compact>[0-9])(?![\w/-]|[.,]\d))"
)
MONEY_RANGE = re.compile(
    r"\d+(?:[.,]\d+)?(?:\s*(?:ty|ti|toi|trieu|tr|cu|nghin|ngan|k))?"
    r"\s+(?:den|toi|hoac)\s+\d+(?:[.,]\d+)?\s*(?:ty|ti|toi|trieu|tr|cu|nghin|ngan|k)\b"
)
BARE = re.compile(rf"(?<![\w/.,%-]){VALUE}(?![\w/.,%-])")
FOREIGN = re.compile(r"\b(?:usd|eur|sgd|jpy|krw|aud|ngoai te|do la|dollar|nhan dan te|yen)\b")
CUE = re.compile(r"\b(?:so tien|het|ton|gia|chi|thu|tra|nap|chuyen|gop|han muc|phi|ngan sach|ban dau|muc tieu|ghi|them|tao)\b")
CASH = re.compile(r"\b(?:het|ton|so tien|phi|gia|nap|gop|tra no|chuyen khoan)\b")
CONFIRM = re.compile(r"^(?:vang |da |toi |minh )?(?:dong y|ok|okay|xac nhan|duyet|chap nhan)(?: di| luon| nhe| roi| giao dich| de xuat)*[.!? ]*$")
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”')


# A spoken date part is not an amount: "tháng mười hai năm hai nghìn không
# trăm hai mươi tám" is 12/2028, never "2000 đồng" plus an unresolved number.
SPOKEN_YEAR = re.compile(rf"\bnam (hai nghin(?: {WORD}){{0,5}})(?!\w)")
SPOKEN_MONTH = re.compile(rf"\bthang ({WORD}(?: {WORD})?)(?!\w)")


def _date_words(folded):
    """(start, end, replacement) for spoken months and years, longest reading first."""
    edits = []
    for hit in SPOKEN_YEAR.finditer(folded):
        words = hit[1].split()[2:]
        while words:
            rest = words[1:] if words[0] in ("linh", "le") else words
            value = number(" ".join(rest)) if rest else None
            if value is not None and 0 < value < 100:
                edits.append((hit.start(1), hit.start(1) + len(" ".join(["hai", "nghin", *words])),
                              str(2000 + int(value))))
                break
            words = words[:-1]
        else:
            edits.append((hit.start(1), hit.start(1) + len("hai nghin"), "2000"))
    for hit in SPOKEN_MONTH.finditer(folded):
        words = hit[1].split()
        for size in (2, 1):
            if len(words) >= size and (value := number(" ".join(words[:size]))) is not None and 1 <= value <= 12:
                end = hit.start(1) + len(" ".join(words[:size]))
                if not any(start < end and hit.start(1) < stop for start, stop, _ in edits):
                    edits.append((hit.start(1), end, str(int(value))))
                break
    return edits


@dataclass(frozen=True)
class NormalizedVoice:
    text: str
    unresolved: bool
    acknowledgement: bool
    ambiguous_money: bool = False


def number(raw):
    if raw[0].isdigit():
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+|\d{1,3}(?:,\d{3}){2,}", raw):
            return Decimal(raw.replace(".", "").replace(",", ""))
        if re.fullmatch(r"\d{1,3},\d{3}", raw):
            return None
        if raw.count(".") + raw.count(",") <= 1:
            return Decimal(raw.replace(",", "."))
        return None
    words = raw.split()
    value = 0
    if len(words) >= 2 and words[0] in ONES and words[1] == "tram":
        value = ONES[words[0]] * 100
        words = words[2:]
        if words and words[0] in ("linh", "le"):
            words = words[1:]
    if not words:
        return Decimal(value)
    if words[0] == "muoi":
        if len(words) == 1:
            return Decimal(value + 10)
        if len(words) == 2 and words[1] in ONES:
            return Decimal(value + 10 + ONES[words[1]])
    if len(words) == 1 and words[0] in ONES:
        return Decimal(value + ONES[words[0]])
    if words[0] in ONES and (words[1] == "muoi" or len(words) == 2 and words[1] in ONES):
        tail = words[-1] if words[-1] != "muoi" else "khong"
        if len(words) <= 3 and tail in ONES:
            return Decimal(value + ONES[words[0]] * 10 + ONES[tail])
    return None


def normalize_voice(raw):
    text = unicodedata.normalize("NFC", raw)
    folded = fold(text)
    ack = bool(CONFIRM.fullmatch(folded.strip()))
    if len(folded) != len(text):
        return NormalizedVoice(raw, bool(BARE.search(folded)), ack)
    quotes = tuple(m.span() for m in QUOTED.finditer(text))

    def protected(a, b):
        return any(a < end and b > start for start, end in quotes)

    edits = [edit for edit in _date_words(folded) if not protected(edit[0], edit[1])]
    covered = [(start, end) for start, end, _ in edits]
    ambiguous_money = bool(MONEY_RANGE.search(folded))
    unresolved = bool(re.search(r"(?<![\w/])[−-]\s*\d+(?:[.,]\d+)*(?:\s*(?:k|dong|vnd|nghin|ngan|trieu|cu|ty|ti|toi)\b)", folded))
    for hit in MONEY.finditer(folded):
        start, end = hit.span()
        unit, tail, lower = hit["unit"], hit["tail"] or hit["compact"], hit["lower"]
        if protected(start, end) or any(start < b and end > a for a, b in covered):
            continue
        if unit == "toi" and text[slice(*hit.span("unit"))].casefold() != "tỏi":
            continue  # “tới” may introduce a range.
        if lower and SCALE[unit] != 10**9:
            lower, end = None, hit.end("unit")
        if tail and not (tail == "ruoi" and SCALE[unit] > 1 or
                         (SCALE[unit] >= 10**6 and (tail in ONES or tail.isdigit()))):
            tail, end = None, hit.end("unit")
        if (tail and hit["tail"] and tail in ONES
                and re.match(r"\s+(?:\d|thang\b|tuan\b|nam\b|ngay\b|nua\b)", folded[hit.end("tail"):])):
            # "300 triệu sau 6 tháng": "sau" (after) introduces a period, it is not the spoken "sáu".
            tail, end = None, hit.end("unit")
        covered.append((start, end))
        if unit in {"lit", "xi"} and (not CASH.search(folded[max(0, start-32):start])
                                     or re.match(r"\s*(?:xang|dau|nuoc|sua|bia|ruou)\b", folded[end:])):
            unresolved |= unit == "xi"
            continue
        value = number(hit["value"])
        if (value is None or FOREIGN.search(folded) or len(hit["value"]) > 30
                or re.search(r"(?:^|[\s:])[-−]$", folded[:start])
                or re.match(r"\s*(?:%|phan tram\b)", folded[end:])):
            unresolved = True
            ambiguous_money = True
            continue
        multiplier = SCALE[unit]
        if (tail and (value != value.to_integral_value() or tail.isdigit() and len(tail) != 1)
                or lower and value != value.to_integral_value()):
            unresolved = True
            ambiguous_money = True
            continue
        value *= multiplier
        if tail:
            carry = Decimal(".5") if tail == "ruoi" else number(tail) / 10
            value += multiplier * carry
        if lower:
            part = number(lower)
            if part is None or not 0 < part < 1000:
                unresolved = True
                ambiguous_money = True
                continue
            value += part * 10**6
        currency_suffix = re.match(r"\s+(?:dong|vnd)\b", folded[end:])
        if currency_suffix and unit not in {"dong", "vnd", "d"}:
            end += currency_suffix.end()
        if value != value.to_integral_value() or value > 10**14:
            unresolved = True
            ambiguous_money = True
        else:
            edits.append((start, end, f"{int(value)} đồng"))
    for hit in BARE.finditer(folded):
        start, end = hit.span()
        if protected(start, end) or any(start < b and end > a for a, b in covered):
            continue
        if (re.match(r"\s*(?:%|(?:ngay|thang|nam|tuan|gio|phut|giay|lan|nguoi|mon|phan|cai|ky)\b)", folded[end:])
                or re.search(r"(?:ngay|thang|nam|tuan|ky|hang|vi|nhom|muc) +$", folded[:start])):
            continue
        prefix = folded[:start]
        value = hit[0]
        # "từ ví" and "đi từ" are prepositions, even though folding
        # Vietnamese accents makes them look like the digit "tư".
        if not value[0].isdigit():
            if value == "tu" or (prefix.strip() and not any(
                    match.end() == len(prefix.rstrip()) for match in CUE.finditer(prefix))):
                continue
        if CUE.search(prefix[-35:]) or not prefix.strip():
            unresolved = True
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start] + value + text[end:]
    return NormalizedVoice(text, unresolved or ambiguous_money, ack, ambiguous_money)
