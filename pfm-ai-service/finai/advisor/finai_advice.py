"""Phase 3: the Financial Analysis Core inside the existing Advisor turn.

Trusted code decides whether a question needs analysis, which core modules answer it, which what-if
scenarios the user stated, and which indicators Gemini sees. Gemini never requests the analysis READ,
never sees its raw rows and never computes what the core already computed. Nothing here writes data
or keeps state between turns: every turn re-reads under the user's own authority.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from finai.conversation.finai_intent_context import fold

# ------------------------------------------------------------------ 1. does the question need analysis?

_CUES = {
    # intent: folded-text cue (the topic); the advisory cue below decides whether it is analysis at all
    "forecast": r"(?:du bao|du doan) (?:\w+ ){0,3}(?:tien|so du|chi|thu|tai chinh|dong tien|ngan sach)|"
                r"(?:du bao|du doan) (?:\d+|mot|hai|ba|sau) (?:ngay|tuan|thang)|cuoi thang (?!truoc)(?:\w+ ){0,2}(?:con|se|du|co)|(?:\d+|mot|hai|ba) (?:ngay|tuan|thang) toi|"
                r"thang (?:toi|sau) (?:con|co du|co thieu|co bi)|thieu tien|het tien|can tien|so du (?:se|du kien)",
    "debt": r"tra no|khoan no|khoan vay|tra truoc|no (?:nao|cua toi|cua minh)|nghia vu no|dang no",
    "goal": r"muc tieu|kip han|doi han|lui han|gia han|dat duoc",
    "saving": r"tiet kiem|de danh|quy du phong|du phong|danh ra",
    "budget": r"ngan sach|han muc",
    "purchase": r"\bmua\b(?! sam)|du kha nang (?:mua|chi tra)|sam (?:mot|cai|chiec)",
    "spending": r"cat giam|giam chi|cat bot|chi (?:qua )?nhieu|chi tang|thoi quen|tai sao (?:toi |minh )?(?:chi|tieu)|"
                r"vi sao (?:toi |minh )?(?:chi|tieu)|khoan (?:chi )?nao|chi (?:vao|cho) (?:dau|gi)|tieu nhieu|"
                r"giam (?:\w+ ){0,3}\d+(?:[.,]\d+)? ?(?:%|phan tram)|"
                r"chi (?:\w+ ){0,3}(?:\d+|hai|ba|sau) thang (?:qua|gan day|vua qua)",
    "risk": r"rui ro|bat thuong|can (?:chu y|luu y)|nguy co|lo ngai|dang lo|mat thu nhap|mat viec|diem yeu|"
            r"dang lo ngai|dang quan ngai",
    "overview": r"suc khoe tai chinh|tinh hinh tai chinh|tai chinh (?:\w+ ){0,4}(?:on|the nao|ra sao)|"
                r"danh gia (?:tai chinh|tong quan|tinh hinh)|diem manh|buc tranh tai chinh",
    "plan": r"ke hoach(?! (?:chi tieu|ngan sach) (?:nao|gi))|lo trinh|nen lam gi|bat dau tu dau|nen (?:uu tien|lam) (?:gi|viec gi)|"
            r"uu tien (?:viec|gi|lam gi|khoan nao)",
}
_CUE_RE = {k: re.compile(rf"(?:{v})") for k, v in _CUES.items()}
# A question asks for judgement, a forecast or a what-if, not only a recorded figure.
_ADVISORY = re.compile(
    r"\b(?:nen|co nen|lam sao|lam the nao|the nao|ra sao|co kip|kip khong|co du|du khong|co on|on khong|"
    r"danh gia|de xuat|goi y|tu van|ke hoach|uu tien|phuong an|lua chon|neu|gia su|thi sao|tai sao|vi sao|"
    r"kha nang|bao lau|khi nao|bao gio|co bi|co thieu|duoc khong|anh huong|co van de|"
    r"(?:moi|hang|mot) thang (?:\w+ ){0,3}duoc bao nhieu|duoc bao nhieu (?:moi|mot|hang) thang|"
    r"cach nao|cach khac|hop ly|dang lo|du bao|du kien|tu dau|"
    r"co gi|nhu the nao|co dang|thoi quen (?:\w+ ){0,2}gi|thoi quen nao)\b")
# Pure lookups stay on the existing READ path.
_LOOKUP = re.compile(r"^(?:liet ke|xem|cho (?:toi|minh|tui) xem|hien thi|mo|tim)\b|\bnhung (?:\w+ ){0,3}nao\b(?!.*\bnen\b)")
_FOLLOW_UP = re.compile(
    r"^(?:vay |the |con |roi |nhung |neu |tai sao|vi sao|sao |tuc la|phuong an|cach |chi |gio |thay vao do)|"
    r"\b(?:thi sao|con cach|phuong an khac|cach khac|lua chon khac|tai sao uu tien|vi sao uu tien|"
    r"thang sau|doi han|lui han|thay vi|con gi nua)\b")
PLAN_INTENTS = ("overview", "saving", "goal", "debt", "forecast")


@dataclass
class Need:
    intents: tuple[str, ...]
    follow_up: bool = False
    voice_like: bool = False
    source_question: str = ""
    previous_questions: tuple[str, ...] = field(default_factory=tuple)


def _intents(words: str) -> list[str]:
    found = [k for k, rx in _CUE_RE.items() if rx.search(words)]
    if "plan" in found:
        found = [i for i in found if i != "plan"] + [i for i in PLAN_INTENTS if i not in found]
    return found


def _own(question: str) -> Need | None:
    words = fold(question)
    if _LOOKUP.search(words) and not _ADVISORY.search(words):
        return None
    intents = _intents(words)
    if not intents:
        return None
    strong = {"forecast", "risk", "overview"} & set(intents) or re.search(r"\bke hoach|lo trinh\b", words)
    conditional = re.search(r"\bthi\b", words) and re.search(r"\b(?:bao nhieu|bao lau)\b", words)
    if not (_ADVISORY.search(words) or strong or conditional):
        return None
    # "Ngân sách tháng này có vượt không?" is a lookup of the recorded budget, not a projection.
    if intents == ["budget"] and not re.search(r"\b(?:de xuat|goi y|nen|chuyen|du kien|ke hoach|on khong|hop ly)\b", words):
        return None
    return Need(tuple(intents), source_question=question)


def analysis_need(question: str, history=()) -> Need | None:
    """Core intents for this turn, or None for a simple READ. History supplies intent and the user's own
    stated assumptions (an amount, a goal), never data and never an authorization."""
    prior = [str(h.get("content", "")) for h in (history or ())[-8:] if h.get("role") == "user"]
    own = _own(question)
    words = fold(question)
    short = len(words.split()) <= 14
    previous = None
    if short and (_FOLLOW_UP.search(words) or own is None):
        for text in reversed(prior[-3:]):
            if (found := _own(text)) is not None:
                previous = found
                break
    if own is None and previous is None:
        return None
    if own is None:
        # A follow-up needs its own advisory or scenario cue: "cảm ơn" after an analysis is not one.
        if not (_FOLLOW_UP.search(words) or _ADVISORY.search(words) or _intents(words)):
            return None
        return Need(tuple(dict.fromkeys(previous.intents + tuple(_intents(words)))), follow_up=True,
                    source_question=previous.source_question, previous_questions=tuple(prior[-3:]))
    if previous is not None and _FOLLOW_UP.search(words):
        return Need(tuple(dict.fromkeys(own.intents + previous.intents)), follow_up=True,
                    source_question=question, previous_questions=tuple(prior[-3:]))
    return own


def asks_for_group_obligations(need: Need) -> bool:
    words = fold(need.source_question)
    # A broad improvement plan selects debt and forecast implicitly.
    return bool(_CUE_RE["debt"].search(words) or _CUE_RE["forecast"].search(words)
                or re.search(r"\b(?:nghia vu|quyet toan|chia chi)\b", words))


def asks_for_improvement_plan(question: str) -> bool:
    return bool(_CUE_RE["plan"].search(fold(question)))


def asks_for_forecast(need: Need) -> bool:
    return bool(_CUE_RE["forecast"].search(fold(need.source_question)))


def core_modules(intents, question: str = "") -> tuple[str, ...]:
    from finai_analysis.select import modules_for
    out: list[str] = []
    for intent in intents:
        for m in modules_for(intent if intent != "plan" else "overview"):
            if m not in out:
                out.append(m)
    # A question that names a goal or a fund ("quỹ dự phòng đủ sau bao lâu") needs the goal rows even when its
    # topic is saving or spending: the answer must be about that goal.
    if ("goal" in intents or re.search(r"\b(?:muc tieu|quy)\b", fold(question))) and "goals" not in out:
        out.append("goals")
    return tuple(out)


# ------------------------------------------------------------------ 2. the user's stated what-if assumptions

_MONEY = re.compile(r"(?<![\d.,])([1-9]\d{0,14})\s+đồng\b")


def _amounts(text: str) -> list[int]:
    from finai.voice.voice_normalization import normalize_voice
    normalized = normalize_voice(text)
    if normalized.unresolved:
        return []
    return [int(a) for a in _MONEY.findall(normalized.text)]


# Obligations and protected spending never appear as something to cut (PO decision, Phase 2 re-check).
_PROTECTED_WORDS = ("nha o", "tien nha", "thue nha", "hoa don", "tien ich", "dien nuoc", "giao duc", "hoc phi",
                    "bao hiem", "suc khoe", "y te")


def protected_names(result) -> list[str]:
    """Folded names of the user's obligation and health categories, plus the generic words for them."""
    rows = result.registry.value("spend.baseline") if result.registry.ok("spend.baseline") else []
    names = {fold(str(row["name"])) for row in rows or ()
             if row.get("nature") in ("OBLIGATION", "PROTECTED") and row.get("name")}
    return sorted(names | set(_PROTECTED_WORDS))


_GENERIC_NAMES = {"khac", "chung", "khac nhau", "tong", "chi", "thu", "no", "vay"}


def subject_names(result) -> dict[str, list[str]]:
    """Folded names of the user's goals, debts and spending categories: the objects a figure can belong to."""
    from finai_analysis.strategy import debt_names
    led, reg = result.ledger, result.registry
    goals = [fold(str(g.get("name"))) for g in led.goals if g.get("name")]
    debts = [fold(name) for name in debt_names(led).values()]
    rows = reg.value("spend.baseline") if reg.ok("spend.baseline") else []
    cats = [fold(str(r["name"])) for r in rows or () if r.get("name")]
    clean = lambda names: sorted({n for n in names if len(n) >= 4 and n not in _GENERIC_NAMES})
    return {"goal": clean(goals), "debt": clean(debts), "category": clean(cats)}


def asked_subjects(question: str, subjects: dict[str, list[str]]) -> list[str]:
    """Goals or debts the question names ("mục tiêu du lịch", "khoản Vay tiêu dùng"): the answer must address them.
    A goal is matched by its name or by the words after "Quỹ"/"mục tiêu" ("mục tiêu du lịch" → "Quỹ du lịch")."""
    words = fold(question)
    out = []
    for name in subjects.get("goal", []) + subjects.get("debt", []):
        core = re.sub(r"^(?:quy|muc tieu|khoan|tien)\s+", "", name)
        if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", words) or (
                len(core) >= 4 and core != name and re.search(r"\b(?:muc tieu|quy|khoan)\s+" + re.escape(core) + r"(?!\w)", words)):
            out.append(name)
    return out


def stated_amounts(question: str, need: Need) -> list[int]:
    """Amounts the user stated (this turn, or the analysis turn it follows): free in a what-if answer."""
    found = _amounts(question)
    if need.follow_up:
        for text in need.previous_questions:
            found += _amounts(text)
    return sorted(set(found))


def _months(words: str, pattern: str) -> int | None:
    hit = re.search(pattern, words)
    if not hit:
        return None
    raw = hit.group(1)
    spoken = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6, "bay": 7, "tam": 8, "chin": 9, "muoi": 10,
              "muoi hai": 12}
    return int(raw) if raw.isdigit() else spoken.get(raw)


def _add_months(day: date, n: int) -> date:
    y, m = divmod(day.month - 1 + n, 12)
    year, month = day.year + y, m + 1
    last = (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day.day, last))


def spoken_percent(words: str) -> str:
    """Voice: "mười lăm phần trăm" (folded) becomes "15%"; written percents are unchanged."""
    from finai.voice.voice_normalization import WORD, number

    def to_digits(hit):
        value = number(hit.group(1))
        return f"{value}%" if value is not None else hit.group(0)
    return re.sub(rf"\b({WORD}(?: +{WORD}){{0,3}}) +phan tram\b", to_digits, words)


def _match_name(words: str, rows: list[dict], key: str = "name") -> dict | None:
    hits = [r for r in rows if r.get(key) and re.search(r"(?<!\w)" + re.escape(fold(str(r[key]))) + r"(?!\w)", words)]
    if not hits:
        # "mục tiêu du lịch" names the goal "Quỹ du lịch": its distinctive words after "Quỹ"/"Mục tiêu".
        hits = [r for r in rows if r.get(key) and len(core := re.sub(r"^(?:quy|muc tieu)\s+", "", fold(str(r[key])))) >= 4
                and core != fold(str(r[key])) and re.search(r"\b(?:muc tieu|quy)\s+" + re.escape(core) + r"(?!\w)", words)]
    return hits[0] if len(hits) == 1 else None


def scenarios(question: str, need: Need, result) -> list[dict]:
    """Run the deterministic Simulator for what the user stated. Returns scenario indicators (dicts)."""
    from finai_analysis.scenario import Simulator
    words = spoken_percent(fold(question))
    sources = [question] + ([need.source_question] if need.follow_up and need.source_question != question else [])
    sim, reg, led, out = Simulator(result), result.registry, result.ledger, []
    today = led.today

    def run(fn, *args, **kwargs):
        try:
            out.append(fn(*args, **kwargs))
        except (ValueError, KeyError, TypeError, ZeroDivisionError):
            pass

    # amounts the user stated in this turn, else in the analysis turn it follows
    amounts = _amounts(question)
    inherited = not amounts and need.follow_up
    if inherited:
        for text in reversed(need.previous_questions):
            if amounts := _amounts(text):
                break
    folded_all = " ".join(fold(s) for s in sources)
    goals = [{"goalId": i.id.split(".", 1)[1], "name": (i.details or {}).get("name"), **(i.details or {})}
             for i in reg if i.id.startswith("goal.") and i.id not in ("goal.plan", "goal.savedRecorded")
             and (i.details or {}).get("name")]
    named_goal = _match_name(words, goals) or (_match_name(folded_all, goals) if need.follow_up else None)

    # spending change: "giảm (chi) <danh mục> 15%" or "giảm 15% <danh mục>"
    pct_raw = subject = None
    before = re.search(r"\b(?:giam|cat|bot)\s+(?:chi\s+)?(?:tieu\s+)?([^\d%]{0,30}?)\s*(\d+(?:[.,]\d+)?)\s*(?:%|phan tram)", words)
    after = re.search(r"\b(?:giam|cat|bot)\s+(\d+(?:[.,]\d+)?)\s*(?:%|phan tram)\s*(?:chi\s+)?(?:tieu\s+)?([^\d,.?]{0,30})", words)
    if before and before.group(1).strip():
        subject, pct_raw = before.group(1), before.group(2)
    elif after:                       # "giảm 15% mua sắm": the category follows the percent
        pct_raw, subject = after.group(1), after.group(2)
    elif before:
        subject, pct_raw = "", before.group(2)
    if pct_raw:
        pct = float(pct_raw.replace(",", "."))
        rows = reg.value("spend.baseline") if reg.ok("spend.baseline") else []
        cat = _match_name(fold(subject or ""), rows or [])
        # Total spending only when no category was named: "giảm 15% cà phê" with no such category is not
        # silently applied to all spending.
        rest = re.sub(r"\b(?:thi|moi thang|hang thang|mot thang|tong|chi|tieu|phi|cua|toi|minh|lai|di|nua|duoc|"
                      r"tiet kiem|bao nhieu|sau|thang|nam|tuan)\b", " ", fold(subject or "")).strip()
        base = cat["baseline"] if cat else (reg.value("health.medianConsumption") if not rest else None)
        if base and 0 < pct < 100:
            run(sim.spending_change, -pct / 100 * base, cat["name"] if cat else None)
            # "Giảm chi 20% thì quỹ dự phòng đủ sau bao lâu?": the time question is about the named goal, at the
            # monthly amount the cut frees (the Simulator states that assumption).
            if named_goal and out and re.search(r"\b(?:bao lau|khi nao|bao gio|kip|du sau|dat)\b", words):
                freed = (out[-1]["details"]["result"] or {}).get("monthlyEffect")
                if freed and freed > 0:
                    run(sim.goal_pace, named_goal["goalId"], float(freed))
    # income loss: "mất thu nhập 3 tháng"
    if (n := _months(words, r"\bmat (?:thu nhap|viec|nguon thu)(?: trong)? (\d+|mot|hai|ba|bon|nam|sau) thang")):
        run(sim.income_loss, n)
    elif re.search(r"\bmat (?:thu nhap|viec)\b", words):
        run(sim.income_loss, 3)
    # higher saving / saving at a pace
    pace = re.search(r"\b(?:tiet kiem|de danh|gop|danh ra)\s+(?:them\s+)?(?:duoc\s+)?([1-9]\d{0,14}) dong", fold(
        _normalized(question)))
    if pace:
        monthly = int(pace.group(1))
        if re.search(r"\bthem\b", words):
            run(sim.higher_saving, monthly)
        target = named_goal or _first_at_risk(reg, goals)
        if target and re.search(r"\b(?:bao lau|khi nao|bao gio|kip|dat)\b", words):
            run(sim.goal_pace, target["goalId"], monthly)
        elif re.search(r"\bmuc tieu\b", words) and len(goals) > 1:
            pass   # several goals and none named or at risk: the answer asks which one, no guessed goal
        elif not re.search(r"\bthem\b", words):
            run(sim.higher_saving, monthly)
    # goal deadline: "dời hạn 3 tháng"
    if (n := _months(words, r"\b(?:doi|lui|gia|keo dai)\s+(?:han|thoi han|muc tieu)?\s*(?:them\s+)?(?:ra\s+)?(\d+|mot|hai|ba|bon|nam|sau) thang")):
        targets = [named_goal] if named_goal else [g for g in goals if g["goalId"] in _at_risk_ids(reg)][:2]
        for g in targets:
            if g and g.get("targetDate"):
                run(sim.goal_deadline, g["goalId"], _add_months(date.fromisoformat(g["targetDate"]), n))
    # purchase or a new goal: "mua laptop 15 triệu", "mua xe 300 triệu sau 6 tháng", "mua vào tháng sau"
    if "purchase" in need.intents and amounts and len(amounts) == 1 and re.search(r"\bmua\b|du kha nang|chi tra|sam\b", folded_all):
        price = amounts[0]
        later = _months(words, r"\b(?:sau|trong|vong)\s+(\d+|mot|hai|ba|bon|nam|sau|muoi|muoi hai) thang")
        if later and later >= 2 and not re.search(r"\bthang sau\b", words):
            run(sim.new_goal, float(price), later)
        else:
            on = _add_months(today.replace(day=1), 1) if re.search(r"\bthang (?:sau|toi)\b", words) else None
            cat = None
            run(sim.purchase, float(price), on, cat, named_goal["goalId"] if named_goal else None)
    # early debt payoff: "trả trước 5 triệu"
    if re.search(r"\btra (?:no )?truoc(?: han)?\b", words) and amounts:
        debts = [i for i in reg if re.fullmatch(r"debt\.[0-9a-f-]{8,}", i.id)]
        chosen = _match_name(words, [{"id": d.id[5:], "name": (d.details or {}).get("name")} for d in debts])
        if chosen is None and len(debts) == 1:
            chosen = {"id": debts[0].id[5:]}
        if chosen:
            run(sim.early_debt_payoff, chosen["id"], float(amounts[0]))
    return out


def _normalized(text: str) -> str:
    from finai.voice.voice_normalization import normalize_voice
    return normalize_voice(text).text


def _at_risk_ids(reg) -> set[str]:
    risk = reg.get("risk.goals")
    return {i.split(".", 1)[1] for i in (risk.inputs if risk else ())}


def _first_at_risk(reg, goals):
    ids = _at_risk_ids(reg)
    return next((g for g in goals if g["goalId"] in ids), goals[0] if len(goals) == 1 else None)


# ------------------------------------------------------------------ 3. what Gemini sees

SOFT_CAP, HARD_CAP = 30, 45
KIND_VI = {"FACT": "số liệu ghi nhận", "DERIVED": "chỉ số tính từ dữ liệu", "TREND": "xu hướng",
           "FORECAST": "dự báo", "SCENARIO": "kịch bản giả định", "RISK": "rủi ro",
           "RECOMMENDATION_INPUT": "căn cứ cho khuyến nghị", "LIMITATION": "giới hạn dữ liệu"}
STATE_VI = {"OK": "đủ dữ liệu", "PARTIAL": "thiếu một phần dữ liệu", "NO_DATA": "không có dữ liệu",
            "INSUFFICIENT": "chưa đủ lịch sử", "UNRECONCILED": "chưa đối soát được", "NOT_PERMITTED": "ngoài phạm vi"}
UNIT_VI = {"VND": "đồng", "VND/month": "đồng/tháng", "%": "%", "months": "tháng", "count": None,
           "date": "ngày", "list": "danh sách", "text": "ghi chú", "ratio": "hệ số"}
_CODE_LIKE = re.compile(r"[a-z]\.[a-zA-Z]|\b[A-Z][A-Z_]{2,}\b|[a-z][A-Z]")
CONF_VI = {"HIGH": "cao", "MEDIUM": "trung bình", "LOW": "thấp"}
NATURE_VI = {"OBLIGATION": "nghĩa vụ bắt buộc", "PROTECTED": "chi sức khỏe (không cắt)", "ESSENTIAL": "thiết yếu",
             "DISCRETIONARY": "linh hoạt"}
CLASS_VI = {"FIXED": "cố định", "SEMI_FIXED": "bán cố định", "VARIABLE": "biến động", "INSUFFICIENT": "chưa đủ dữ liệu"}
OPTION_VI = {"conservative": "thận trọng", "balanced": "cân bằng", "accelerated": "tăng tốc"}
VERDICT_VI = {"LIMIT_BELOW_USUAL": "hạn mức thấp hơn mức thường chi", "SPENDING_ABOVE_USUAL": "kỳ này chi cao hơn mức thường chi",
              "WITHIN": "trong hạn mức"}
USE_VI = {"OVERDUE_OBLIGATIONS": "nghĩa vụ quá hạn", "GOAL": "mục tiêu", "DEBT_EXTRA_OR_RESERVE": "trả nợ thêm hoặc dự phòng"}
# Detail keys Gemini may read, in Vietnamese; anything else (ids, internals) is dropped.
KEY_VI = {
    "name": "ten", "baseline": "mucThuongLe", "latest": "thangGanNhat", "share": "tyTrongPhanTram",
    "avgCount": "soLanTrungBinh", "avgValue": "giaTriTrungBinhMoiLan", "nature": "tinhChat", "class": "dangChi",
    "from": "tu", "to": "ve", "monthlySaving": "tietKiemMoiThang", "impact": "tacDongTheoSoThang", "basis": "canCu",
    "achievedMonths": "soThangDaDat", "delta": "chenhLech", "previousBaseline": "mucThuongLeTruoc",
    "option": "phuongAn", "monthly": "moiThang", "condition": "dieuKien", "keepsBalancePositive90d": "giuSoDuDuong90Ngay",
    "min90d": "soDuThapNhat90Ngay", "capacity": "khaNang", "feasibility": "tinhKhaThi", "conditions": "dieuKien",
    "excludedObligations": "khongDeXuatCat", "freeCashflow": "dongTienTuDoTungThang",
    "currentlySaving": "dangDeDanhTungThang", "spendingAdjustment": "phanDieuChinhChiTieu", "totalMonthlySaving": "tongTietKiemMoiThang",
    "availableMonthly": "dongTienTuDoTrungVi", "reservedMonthly": "dangDeDanhTrungVi", "additionalMonthly": "coTheTietKiemThem",
    "horizon": "denNgay", "endBalance": "soDuCuoiKy", "minBalance": "soDuThapNhat", "minDate": "ngaySoDuThapNhat",
    "shortfallDate": "ngayCoTheThieuTien", "mainEvents": "khoanChinh", "historicalRange": "khoangLichSu",
    "low": "thap", "high": "cao", "date": "ngay", "amount": "soTien", "label": "noiDung",
    "remaining": "conLai", "targetDate": "han", "pace": "tocDoGopGanDay", "monthsLeft": "soThangConLai",
    "requiredMonthly": "canGopMoiThang", "pastDue": "daQuaHan", "deadlineOptions": "neuDoiHan",
    "expectedCompletion": "duKienHoanThanh", "onTime": "kipHan", "priority": "uuTien", "use": "dungCho",
    "allocated": "phanBo", "required": "canThiet", "covered": "duDap", "unallocated": "conLaiChuaPhanBo",
    "balancedMonthly": "khaNangCanBang", "trigger": "dieuKienKichHoat", "goals": "mucTieu",
    "assumptions": "giaDinh", "result": "ketQua", "shortTerm": "nganHan", "longTerm": "daiHan", "risks": "ruiRo",
    "base": "hienTrang", "liquid": "tienThanhKhoan", "monthlyIncome": "thuNhapTrungVi",
    "monthlyConsumption": "chiTieuTrungVi", "essentialMonthly": "chiThietYeuMoiThang", "obligations30": "nghiaVu30Ngay",
    "freeCashflowMedian": "dongTienTuDoTrungVi", "min90": "soDuThapNhat90Ngay", "headline": "ketQuaChinh",
    "liquidAfter": "tienThanhKhoanSau", "conclusive": "duCanCuKetLuan", "unsettledInputs": "dauVaoChuaChac",
    "afterPurchaseAndKnownObligations": "tienConSauKhiMuaVaTraNghiaVuDaGhiNhan",
    "purchaseSharePercent": "tyTrongGiaMuaTrenTienThanhKhoan", "knownObligations": "nghiaVuDaGhiNhan",
    "closedMonths": "soThangDaKhepLaiCoDuLieu", "usedPercent": "tyLeDaDungHanMuc",
    "budgetLeftAfter": "nganSachConSau", "goalDelayMonths": "soThangMucTieuCham", "options": "phuongAn",
    "buyNow": "muaNgay", "delay": "hoanLai", "saveFirst": "deDanhTruoc", "months": "soThang", "ok": "anToan",
    "reserveMonthsAfter": "soThangDuPhongConLai", "monthlyEffect": "tacDongMoiThang",
    "monthsToEmergencyLow": "soThangDenQuyDuPhongToiThieu", "afterEssentialOnly": "soDuConLaiCuoiGiaiDoanNeuChiThietYeu",
    "afterUsualSpending": "soDuConLaiCuoiGiaiDoanNeuChiNhuThuongLe",
    "runwayEssential": "tongSoThangTruDuocTinhTuHienTaiNeuChiThietYeu",
    "runwayUsual": "tongSoThangTruDuocTinhTuHienTaiNeuChiThuongLe",
    "essentialForPeriod": "tongChiThietYeuTrongGiaiDoan", "goalsPaused": "mucTieuTamDung", "requiredBefore": "canGopTruoc",
    "requiredAfter": "canGopSau", "feasible": "khaThi", "monthsBefore": "soThangTruoc", "monthsAfter": "soThangSau",
    "interestBefore": "laiTruoc", "interestAfter": "laiSau", "interestSaved": "laiTietKiem",
    "monthsSaved": "soThangSomHon", "depositInterestInstead": "laiGuiNeuKhongTra", "payNow": "traNgay",
    "interestAvoided": "laiTranhDuoc", "earlyPayoff": "traSom", "minimumOnly": "chiTraToiThieu",
    "overdueFirst": "uuTienQuaHan", "avalanche": "laiCaoTruoc", "snowball": "duNoNhoTruoc",
    "alternativeAllCapacity": "dungToanBoKhaNang", "extraMonthly": "traThemMoiThang", "interestRate": "laiSuatNam",
    "monthlyMinimum": "traToiThieuMoiThang", "dueDate": "hanTra", "nextPaymentDate": "kyTraTiepTheo",
    "monthsVsDeadline": "soThangSoVoiHan",
    "capacityBalanced": "khaNangCanBang", "shareOfCapacity": "tyLeSoVoiKhaNang", "monthsAtBalancedCapacity": "soThangVoiKhaNang",
    "newMonthlyIncome": "thuNhapMoi", "withinOptions": "namTrongPhuongAn", "limitBefore": "hanMucTruoc",
    "limitAfter": "hanMucSau", "projected": "duKien", "overrunBefore": "vuotTruoc", "overrunAfter": "vuotSau",
    "periods": "cacKy", "byCategory": "theoDanhMuc", "frequencyEffect": "doSoLan", "valueEffect": "doGiaTri",
    "countFrom": "soLanTruoc", "countTo": "soLanSau", "note": "ghiChu", "earlier": "cacThangTruoc",
    "earlierAverage": "trungBinhCungKy", "sameDays": "soNgay", "min": "thapNhat", "max": "caoNhat", "band": "muc",
    "strategies": "chienLuoc", "order": "thuTu", "interest": "tienLai", "finish": "thangHetNo",
    "essentialMedian": "chiThietYeuTrungVi", "debtMinimum": "traNoToiThieu", "items": "khoan", "overdue": "quaHan",
    "debtExtra": "traThem", "statement": "noiDung", "gapMonths": "thangThieuDuLieu", "pctOfIncome": "phanTramThuNhap",
    "plan": "keHoach", "categories": "danhMuc", "spent": "daChi", "limit": "hanMuc", "daysLeft": "soNgayCon",
    "dailyAllowance": "duocChiMoiNgay", "proposed": "deXuat", "reason": "lyDo", "noDoubleAllocation": "khongPhanBoHaiLan",
    "monthlyDelta": "thayDoiMoiThang", "category": "danhMuc", "newDate": "hanMoi", "amountVnd": "soTien",
    "3": "sau3Thang", "6": "sau6Thang", "12": "sau12Thang",
    # Phase 4
    "status": "trangThaiMucTieu", "saved": "daGop", "target": "dich", "goalCompleted": "mucTieuDaHoanThanh",
    "usableNow": "dungDuocTuTienHienCo", "reserveKept": "giuLaiLamDuPhong", "reserveMonths": "soThangDuPhongGiuLai",
    "remainingAfterUsable": "conThieuSauKhiDungTienHienCo", "requiredMonthlyAfterUsable": "canGopMoiThangSauKhiDungTienHienCo",
    "feasibleWithUsable": "khaThiKhiDungTienHienCo", "monthsWithUsable": "soThangKhiDungTienHienCo",
    "endsOn": "ketThucGiaDinhNgay", "runwayEssentialAfter": "soThangTruDuocSauDoNeuChiThietYeu",
    "runwayUsualAfter": "soThangTruDuocSauDoNeuChiThuongLe", "headroom": "conDuDenCuoiKyDuKien",
    # Phase 4.1: a budget's next-period options reach Gemini (without them "đề xuất ngân sách" had no amount).
    "recent": "cacThangDaKhepGanNhat", "month": "thang",
    "personalBaseline": "mucChiThuongLeCaNhan", "verdict": "nhanDinh", "pastPeriods": "soKyTruoc",
    "pastOverruns": "soKyVuotHanMuc", "nextOptions": "phuongAnKySau", "keep": "giuNguyenHanMuc",
    "transfer": "dieuChuyenTrongKy", "needed": "canThem", "sources": "nguonCoThe", "available": "conDu",
    "owed": "soTien", "group": "nhom", "toWhom": "choAi", "youOwe": "banConPhaiTra", "owedToYou": "thanhVienConNoBan",
    "foreignCurrencyGroups": "nhomNgoaiTeChuaTinh", "groups": "soNhom",
}
STATUS_VI = {"ACHIEVED": "đã hoàn thành", "IN_PROGRESS": "đang thực hiện", "CANCELLED": "đã hủy", "FAILED": "quá hạn chưa đạt"}
_DROP = re.compile(r"(?:^|[a-z])(?:Id|Ids|id|ids)$|^(?:source|inputs|writesData|debtsWithoutPlan|linkedDebts|"
                   r"debtCategoryExcluded|classRule|best|series|residual|categoriesChanged|paceMonths|"
                   r"buckets|scheduleItems|debtItems|groupObligations|monthState|accounts|cards|openDebts)$")


def _vi(value, depth=0, names=None):
    names = names or {}
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if depth > 4:
                continue
            key = names.get(str(k)) or (None if _DROP.search(str(k)) else KEY_VI.get(str(k)))
            if key is None:
                continue
            item = _vi(v, depth + 1, names)
            if item not in ({}, [], None, ""):
                out[key] = item
        return out
    if isinstance(value, (list, tuple)):
        return [_vi(v, depth + 1, names) for v in list(value)[:8]]
    if isinstance(value, str):
        if value in names:
            return names[value]
        if re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", value):
            return "một khoản"   # never an internal id
        value = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", ".", value)          # 43,719,382 đ → 43.719.382 đ
        value = re.sub(r"lịch #\d+", "khoản chi theo lịch", value)
        return (OPTION_VI.get(value) or NATURE_VI.get(value) or STATUS_VI.get(value) or CLASS_VI.get(value) or USE_VI.get(value)
                or CONF_VI.get(value) or STATE_VI.get(value) or VERDICT_VI.get(value) or value)
    if isinstance(value, float):
        return round(value, 1) if abs(value) < 1000 else round(value)
    return value


def resource_names(result) -> dict[str, str]:
    """Readable names for ids that appear inside indicator details (debts, goals, categories)."""
    from finai.security.finai_read_safety import safe_label
    from finai_analysis.strategy import debt_names
    led, names = result.ledger, {}
    for cid, cat in led.categories.items():
        names[cid] = cat.get("name")
    for g in led.goals:
        names[str(g["id"])] = g.get("name")
    names.update(debt_names(led))
    out = {k: label for k, v in names.items() if v and (label := safe_label(str(v)))}
    out.update({i.id: i.label for i in result.registry})   # "dauVaoChuaChac": labels, never indicator ids
    return out


def present(ind: dict, names=None) -> dict:
    """One indicator as Gemini sees it: Vietnamese labels, no ids, no enums, no raw rows."""
    entry = {"chiSo": ind["label"], "loai": KIND_VI.get(ind["kind"], ind["kind"]),
             "trangThai": STATE_VI.get(ind["state"], ind["state"])}
    if ind.get("value") is not None:
        entry["giaTri"] = _vi(ind["value"], 0, names)
        if (unit := UNIT_VI.get(ind["unit"], ind["unit"])) is not None:
            entry["donVi"] = unit   # a count carries no unit word ("0 số lượng" read unnaturally)
    if ind.get("period"):
        entry["ky"] = ind["period"]
    method = ind.get("method")
    if method and ind["kind"] in ("DERIVED", "FORECAST", "SCENARIO", "TREND", "RECOMMENDATION_INPUT") \
            and not _CODE_LIKE.search(method):
        entry["cachTinh"] = ("mô phỏng theo giả định của câu hỏi" if method.startswith("mô phỏng xác định")
                             else method)   # only a method written in words: formulas over internal ids stay out
    if conf := ind.get("confidence"):
        entry["doTinCay"] = {"muc": CONF_VI.get(conf.get("level"), conf.get("level")), "canCu": conf.get("basis")}
    details = _vi(ind.get("details") or {}, 0, names)
    if details:
        entry["chiTiet"] = details
    missing = (ind.get("coverage") or {}).get("missing")
    limits = list(ind.get("limits") or ()) + list(missing or ())
    if limits:
        entry["gioiHan"] = limits[:4]
    return entry


def choose(result, intents, scenario_ids=(), asked=(), question: str = "") -> list[str]:
    """Union of each intent's selection, scenarios first; soft cap 30, hard cap 45 for compound questions.
    The goals the question names, and the emergency-fund guide when it asks about a reserve, come right after
    the scenarios so the cap never drops the object of the question."""
    from finai_analysis.select import select
    reg = result.registry
    chosen: list[str] = list(scenario_ids)
    for ind in reg:
        if _GOAL_ID.match(ind.id) and fold(str((ind.details or {}).get("name") or "")) in asked:
            chosen.append(ind.id)
    if any(_GOAL_ID.match(i) for i in chosen) and "goal.plan" in reg and reg.ok("goal.plan"):
        chosen.append("goal.plan")
    if re.search(r"\bdu phong\b", fold(question)) and "rec.emergencyFund" in reg:
        chosen.append("rec.emergencyFund")
    pinned = len(chosen)
    for intent in intents:
        for i in select(result.registry, intent if intent != "plan" else "overview"):
            if i not in chosen:
                chosen.append(i)
    if "saving" in intents and "saving.additional" in result.registry and "saving.additional" not in chosen:
        chosen.insert(pinned, "saving.additional")
    cap = SOFT_CAP if len(intents) <= 1 else HARD_CAP
    return chosen[:cap]


# ------------------------------------------------------------------ 4. what the verifier checks

_MEANING = (  # registry id pattern → the verifier's existing meaning keys
    (re.compile(r"(?:^|\.)(?:medianIncome|income)(?:\.|$)|^flow\.income"), ".income"),
    (re.compile(r"consumption|Consumption|^spend\.|essential|^flow\.recordedExpense"), ".expense"),
    (re.compile(r"surplus|freeCashflow"), ".net"),
    (re.compile(r"^goal\.savedRecorded$"), "goals.totalSaved"),
    (re.compile(r"^debt\.borrowingRemaining$"), "debts.payable."),
    (re.compile(r"^debt\.lendingRemaining$"), "debts.receivable."),
    (re.compile(r"^networth\.assets$"), "assets.totalAssets"),
    (re.compile(r"^networth\.value$"), "assets.netWorth"),
)
HYPOTHETICAL_KINDS = {"FORECAST", "SCENARIO", "RECOMMENDATION_INPUT"}
_PERCENT_KEYS = re.compile(r"share|Share|Rate|rate|Ratio|ratio|Percent|percent|pct|Coverage|coverage")


# Phase 4: what a figure means and whom it belongs to, so the verifier can tell "tốc độ góp gần đây" from
# "cần góp mỗi tháng", a balance today from a forecast, a debt from an instalment, a category from the total.
_GOAL_ID = re.compile(r"^goal\.[0-9a-f-]{8,}$")
_DEBT_ID = re.compile(r"^debt\.[0-9a-f-]{8,}$")
_LEAF_SEM = {"pace": "pace", "requiredMonthly": "required", "required": "required", "remaining": "remaining",
             "allocated": "allocated", "saved": "saved", "monthlyMinimum": "debt_due", "nextPayment": "debt_due"}


def _semantics(ind: dict, path: str) -> tuple[str | None, str | None]:
    """(meaning, subject) of one number of an indicator: path is "" for the value, else the leaf path."""
    iid, kind, details = ind["id"], ind["kind"], ind.get("details") or {}
    leaf = path.rsplit(".", 1)[-1] if path else ""
    if _GOAL_ID.match(iid):
        subject = details.get("name")
        if not path:
            return ("saved" if details.get("status") == "ACHIEVED" else "required"), subject
        if path.startswith("details.deadlineOptions"):
            return "required_option", subject
        return _LEAF_SEM.get(leaf), subject
    if iid == "goal.plan" and path.startswith("value."):
        row = (ind.get("value") or [])[int(path.split(".")[1])] if path.split(".")[1].isdigit() else {}
        return _LEAF_SEM.get(leaf), (row or {}).get("name") if isinstance(row, dict) else None
    if iid == "goal.savedRecorded" and not path:
        return "saved", None
    if kind == "SCENARIO":
        # Phase 4.1: a what-if's start balance, what is left after it, what the period costs and how long the
        # money lasts (from now, or from the end of the period) are different meanings of close figures.
        if leaf == "liquid":
            return "balance_now", None
        if leaf in ("liquidAfter", "afterPurchaseAndKnownObligations", "afterEssentialOnly", "afterUsualSpending") or (
                iid.startswith(("scenario.incomeLoss.", "scenario.purchase.")) and leaf in ("", "headline")):
            return "balance_after", None
        if leaf in ("essentialForPeriod", "balanceChange"):
            return "spend_need", None
        if leaf in ("knownObligations", "obligations30"):
            return "due", None
        if leaf in ("essentialMonthly", "monthlyConsumption"):
            return "spend_total", None
        if leaf in ("runwayEssential", "runwayUsual"):
            return "runway_total", None
        if leaf in ("runwayEssentialAfter", "runwayUsualAfter"):
            return "runway_after", None
    if iid in ("balance.liquid", "balance.recordedTotal") and not path:
        return "balance_now", None
    if iid.startswith("forecast.balance.") and (not path or leaf in ("endBalance", "minBalance")):
        return "balance_forecast", None
    if _DEBT_ID.match(iid):
        if not path:
            return "debt_remaining", details.get("name")
        return _LEAF_SEM.get(leaf), details.get("name")
    if iid == "debt.borrowingRemaining" and not path:
        return "debt_remaining", None
    if iid == "obligations.due30" and not path:
        return "due", None
    if iid in ("health.medianConsumption", "spend.monthToDate") and not path:
        return "spend_total", None
    if iid == "spend.baseline" and path.startswith("value."):
        parts = path.split(".")
        rows = ind.get("value") or []
        row = rows[int(parts[1])] if parts[1].isdigit() and int(parts[1]) < len(rows) else {}
        if leaf in ("baseline", "latest"):
            return "spend_category", row.get("name") if isinstance(row, dict) else None
    return None, None


def verifier_metrics(selected: list[dict]) -> dict:
    """Every number Gemini was shown, as metrics the existing Advisor verifier understands. Scope ANALYSIS for
    recorded/derived figures and HYPOTHETICAL for forecasts, scenarios and recommendation inputs, so a forecast
    stated as something that happened is still caught."""
    metrics: dict = {}

    def put(key, value, unit, ind, tagged, path=""):
        try:
            number = Decimal(str(value))
        except Exception:  # noqa: BLE001 - non-numeric leaves are skipped
            return
        if not number.is_finite():
            return
        recorded_budget = (ind["id"].startswith("budget.") and ind["id"].endswith(".proposal")
                           and re.fullmatch(r"value\.\d+\.(?:limit|spent|usedPercent)", path))
        kind = "FACT" if recorded_budget else ind["kind"]
        scope = "HYPOTHETICAL" if kind in HYPOTHETICAL_KINDS else "ANALYSIS"
        meanings = tuple(tag for rx, tag in _MEANING if rx.search(ind["id"])) if tagged else ()
        sem, subject = _semantics(ind, path) if unit == "VND" else (None, None)
        metrics[key] = {"label": ind["label"], "value": number, "unit": unit, "period": ind.get("period"),
                        "scope": scope, "coverage": "RECORDED", "sampleCount": None, "kind": kind,
                        "meanings": meanings, "neutral": not meanings, "indicator": ind["id"],
                        "sem": sem, "subject": subject}

    def walk(prefix, value, ind, unit_hint):
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, (int, float)):
            leaf = prefix.rsplit(".", 1)[-1]
            path = prefix[len("analysis." + ind["id"]) + 1:]
            if leaf in {"closedMonths", "pastPeriods", "pastOverruns"}:
                return
            if leaf in {"purchaseSharePercent", "usedPercent"}:
                put(prefix + "#pct", value, "%", ind, False, path)
                return
            if unit_hint == "%" or _PERCENT_KEYS.search(leaf):
                put(prefix + "#pct", value, "%", ind, False)
                if abs(value) <= 5 and _PERCENT_KEYS.search(leaf):
                    put(prefix + "#pct100", round(value * 100, 1), "%", ind, False)
            if unit_hint != "%":
                put(prefix, value, "VND", ind, False, path)
            return
        if isinstance(value, dict):
            for k, v in value.items():
                walk(f"{prefix}.{k}", v, ind, unit_hint)
        elif isinstance(value, (list, tuple)):
            for n, v in enumerate(value[:20]):
                walk(f"{prefix}.{n}", v, ind, unit_hint)

    for ind in selected:
        base = f"analysis.{ind['id']}"
        value, unit = ind.get("value"), ind.get("unit")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if unit == "%":
                put(base, value, "%", ind, True)
            elif unit in ("VND", "VND/month"):
                put(base, value, "VND", ind, True)
        elif isinstance(value, (dict, list)):
            walk(base + ".value", value, ind, "%" if unit == "%" else None)
        walk(base + ".details", ind.get("details") or {}, ind, None)
    return metrics


FORECAST_LIMIT = ("Dự báo dựa trên thu chi thường lệ và các khoản đã ghi nhận đến hôm nay, không phải bảo đảm: "
                  "khoản thu hoặc chi phát sinh ngoài dự kiến có thể làm kết quả khác đi")


def decisive_limits(selected: list[dict], intents=()) -> list[str]:
    """Vietnamese statements of the limits that affect a conclusion: a decisive input that is partial,
    unreconciled or insufficient, or a scenario that cannot conclude. A question about the future also
    carries the forecast's own limit: it is never a guarantee."""
    short_history = next(((ind.get("coverage") or {}).get("closedMonths") for ind in selected
                          if ind["kind"] == "FORECAST" and any(
                              str(item).startswith("mức nền thu/chi") for item in
                              (ind.get("coverage") or {}).get("missing", ()))), None)
    out: list[str] = [FORECAST_LIMIT] if "forecast" in intents and short_history is None else []
    if "forecast" in intents and short_history is not None:
        out.append(f"Dự báo dựa trên các khoản đã ghi lịch hoặc đến hạn. Với {short_history} tháng đã khép lại "
                   "có dữ liệu, chưa đủ căn cứ ước tính thu chi thường lệ hoặc các khoản phát sinh mới")
    for ind in selected:
        if ind["kind"] == "LIMITATION":
            continue
        result = (ind.get("details") or {}).get("result") or {}
        if ind["kind"] == "SCENARIO" and result.get("conclusive") is False:
            out.append(f"{ind['label']}: chưa đủ căn cứ để kết luận chắc chắn vì một số dữ liệu đầu vào chưa đầy đủ")
        elif ind.get("state") in ("PARTIAL", "UNRECONCILED"):
            missing = (ind.get("coverage") or {}).get("missing") or list(ind.get("limits") or ())[:1]
            if "forecast" in intents and short_history is not None and ind["kind"] == "FORECAST":
                missing = [reason for reason in missing if not str(reason).startswith("mức nền thu/chi")]
                if not missing:
                    continue
            out.append(f"{ind['label']}: " + ("; ".join(missing[:2]) if missing else STATE_VI[ind["state"]]))
    # One limit shared by several indicators ("1 giao dịch ngoại tệ chưa quy đổi …") is stated once.
    shared: dict[str, list[str]] = {}
    for item in dict.fromkeys(out):
        label, _, statement = item.partition(": ")
        shared.setdefault(statement or label, []).append(label)
    out = [statement if len(labels) > 1 or statement == labels[0] else f"{labels[0]}: {statement}"
           for statement, labels in shared.items()]
    return out[:4]


def capacity_ceiling(selected: list[dict]) -> Decimal | None:
    """The highest monthly saving the core found feasible (accelerated option)."""
    for ind in selected:
        if ind["id"] == "rec.saving" and isinstance(ind.get("value"), list):
            values = [o.get("monthly") for o in ind["value"] if isinstance(o, dict) and o.get("monthly") is not None]
            return Decimal(str(max(values))) if values else None
    return None


def inconclusive(selected: list[dict]) -> bool:
    return any(ind["kind"] == "SCENARIO" and ((ind.get("details") or {}).get("result") or {}).get("conclusive") is False
               for ind in selected)


# ------------------------------------------------------------------ 5. a direct answer when publication is partial

def _d(n) -> str:
    return f"{round(n):,}".replace(",", ".") + " đ"


def _day(iso) -> str:
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(iso)


def _num(x) -> str:
    return (f"{x:g}" if isinstance(x, float) else str(x)).replace(".", ",")


def assessment_lead(metrics: dict, selected: list[dict], question: str, intent: str | None) -> str | None:
    """Minimum personal assessment when the model's advisor draft cannot be published."""
    plan = asks_for_improvement_plan(question)
    if not plan and intent not in {"overview", "trend"}:
        return None
    def value(key):
        return (metrics.get(key) or {}).get("value")

    net, rate = value("current.net"), value("current.surplusRate")
    if net is None:
        return None
    if net > 0:
        lines = [f"Đến ngày chốt tháng này, thu ghi nhận đang cao hơn chi ghi nhận, chênh lệch thu chi {_d(net)}"
                 + (f", khoảng {_num(round(float(rate), 1))}% thu ghi nhận." if rate is not None else ".")
                 + " Khoản chênh lệch trên sổ này chưa phải tiền đã tiết kiệm."]
    elif net < 0:
        lines = [f"Đến ngày chốt tháng này, thu ghi nhận chưa bù chi ghi nhận. Chênh lệch thu chi {_d(net)}."]
    else:
        lines = ["Đến ngày chốt tháng này, thu và chi ghi nhận đang cân bằng."]
    comparisons = []
    for field, label in (("income", "thu"), ("expense", "chi")):
        now, prev = metrics.get(f"current.{field}"), metrics.get(f"previous.{field}")
        if now and prev:
            change = "tăng" if now["value"] > prev["value"] else "giảm" if now["value"] < prev["value"] else "không đổi"
            comparisons.append(f"{label} {change}")
    if comparisons:
        lines.append("So với cùng kỳ tháng trước, " + ", ".join(comparisons) + ".")
    by_id = {item["id"]: item for item in selected if item.get("state") == "OK"}
    positive = by_id.get("balance.liquid", {}).get("value")
    if positive is not None:
        lines.append(f"Số dư thanh khoản hiện tại là {_d(positive)}.")
    saved, target = value("goals.totalSaved"), value("goals.totalTarget")
    if saved is not None and target is not None and target > 0:
        progress = value("goals.overallProgress")
        lines.append(f"Tổng đã góp vào mục tiêu là {_d(saved)} trên tổng đích {_d(target)}"
                     + (f", khoảng {_num(round(float(progress), 1))}%." if progress is not None else "."))
    due = by_id.get("obligations.due30", {}).get("value")
    actions = []
    if due is not None and due > 0:
        actions.append("Để riêng tiền cho khoản sắp đến hạn để khỏi phải rút từ phần dành cho sinh hoạt.")
    actions.append("Đối chiếu các khoản chi linh hoạt với hạn mức đang đặt để tìm khoản có thể điều chỉnh.")
    if positive is not None and positive > 0:
        actions.append("Tách phần dự phòng khỏi tiền có thể chi để tránh dùng nhầm khi phát sinh khoản bất ngờ.")
    if target is not None and saved is not None and target > saved:
        actions.append("Xếp mục tiêu theo hạn và chỉ tăng mức góp sau khi đã dành đủ cho các khoản đến hạn.")
    if len(actions) < 3:
        actions.append("Chốt thu chi cuối tháng trước khi chọn mức góp định kỳ, vì kỳ này vẫn đang diễn ra.")
    if plan:
        lines.extend(f"{index}. {action}" for index, action in enumerate(actions, 1))
    else:
        lines.append(actions[0])
    return "\n".join(lines)


def direct_answer(selected: list[dict], question: str = "") -> str | None:
    """One or two plain sentences answering the stated what-if from the Simulator's own result.

    Used only when Gemini's answer lost its lead after verification (§1.2): the figures are the Simulator's,
    the wording states the assumption, and the result is verified like any other text before publication."""
    words = fold(question)
    goal_names = {(ind.get("details") or {}).get("goalId"): (ind.get("details") or {}).get("name")
                  for ind in selected if _GOAL_ID.match(ind["id"])}
    scenarios = [ind for ind in selected if ind.get("kind") == "SCENARIO"]
    if not scenarios:
        if re.search(r"\b(?:de xuat|goi y|nen|lap)\b", words) and "ngan sach" in words:
            proposal = next((ind for ind in selected if ind["id"].startswith("budget.")
                             and ind["id"].endswith(".proposal") and ind.get("value")), None)
            if proposal:
                lines = ["Mức gợi ý cho kỳ sau dựa trên từng danh mục, cần xem lại khi chốt kỳ này."]
                for row in proposal["value"][:8]:
                    option = row["nextOptions"]
                    risk = " Nhịp chi hiện tại có nguy cơ vượt hạn mức kỳ này." if row["projected"] > row["limit"] else ""
                    lines.append(f"- {row['name']}: kỳ này đã chi {_d(row['spent'])}, hạn mức {_d(row['limit'])}. "
                                 f"Kỳ sau tham khảo {_d(option['proposed'])}. {option['reason']}.{risk}")
                return "\n".join(lines)
        # "Cuối tháng này tôi còn bao nhiêu?" (R10-V): the forecast for the horizon asked, never today's balance.
        asked = re.search(r"\b(?:con|du|thieu|so du|het tien|bao nhieu tien)\b", words)
        horizon = asked and next((iid for cue, iid in _FORECAST_HORIZON if re.search(cue, words)), None)
        ind = next((ind for ind in selected if ind["id"] == horizon and isinstance(ind.get("value"), (int, float))), None)
        return (f"Theo dự báo, số dư thanh khoản của bạn {ind['label'].split('dự kiến ', 1)[-1]} khoảng {_d(ind['value'])}; "
                "đây là ước tính, không phải bảo đảm.") if ind else None
    unsettled = [ind for ind in scenarios if ind.get("details", {}).get("result", {}).get("conclusive") is False]
    if unsettled:
        # A purchase the core cannot settle still has its arithmetic (§1.2): the balance after it, stated as a
        # what-if, then plainly that the answer is not conclusive. Other unsettled what-ifs give no lead.
        if len(scenarios) != 1:
            return None
        kind = scenarios[0]["id"].split(".")[1]
        if kind == "incomeLoss":
            return _scenario_sentence(scenarios[0], words, goal_names, firm=False)
        if kind != "purchase":
            return None
        text = _scenario_sentence(scenarios[0], words, goal_names, firm=False)
        return (text + " Mình chưa đủ căn cứ để kết luận chắc chắn bạn có đủ khả năng hay không, vì một số dữ liệu "
                       "đầu vào chưa đầy đủ.") if text else None
    # A goal's time or amount answers "bao lâu"/"kịp không" before the cut that funds it; at most two sentences.
    kinds = {ind["id"].split(".")[1]: ind for ind in scenarios}
    if "spending" in kinds and "goalPace" in kinds:
        # "Giảm chi 20% thì quỹ dự phòng đủ sau bao lâu?": the cut, then the goal it funds.
        cut, pace = kinds["spending"], kinds["goalPace"]
        freed = cut["details"]["result"].get("monthlyEffect")
        if freed and round(pace["details"]["assumptions"]["monthly"]) == freed:
            text = _scenario_sentence(pace, words, goal_names) or ""
            lead = f"Nếu giảm chi như bạn nêu, mỗi tháng bạn dư thêm khoảng {_d(freed)}. "
            return lead + text.replace(f"Nếu góp {_d(freed)} mỗi tháng cho", "Nếu dồn khoản này cho", 1) if text else None
    scenarios.sort(key=lambda ind: ind["id"].split(".")[1] not in ("goalPace", "goalDeadline"))
    out = [text for ind in scenarios[:2] if (text := _scenario_sentence(ind, words, goal_names))]
    return " ".join(out) or None


def missing_decision_basis(raw: str, selected: list[dict], metrics: dict, question: str, intent: str) -> str | None:
    """Restore a decisive, authorized figure omitted from an otherwise verified answer."""
    words = fold(raw)
    if purchase := next((item for item in selected if item["id"].startswith("scenario.purchase.")), None):
        result = purchase["details"]["result"]
        if result.get("conclusive") is False and result.get("liquidAfter", -1) >= 0:
            lead = []
            after = _d(result["liquidAfter"])
            if after.split()[0] not in raw:
                lead.append(f"Nếu mua ngay, số dư thanh khoản sau mua là {after}.")
            if result.get("purchaseSharePercent") is not None and not re.search(r"\b(?:ty trong|chiem)\b", words):
                lead.append(f"Nếu mua ngay, giá mua chiếm khoảng {_num(result['purchaseSharePercent'])}% thanh khoản.")
            if result.get("afterPurchaseAndKnownObligations") is not None:
                balance = _d(result["afterPurchaseAndKnownObligations"])
                if balance.split()[0] not in raw:
                    due = _d(result["obligations30"])
                    lead.append(f"Nếu mua ngay và dành trước {due} cho các khoản chi đã ghi nhận trong 30 ngày, "
                                f"còn {balance} trước các chi phí sinh hoạt khác.")
            return " ".join(lead) or None
    budget_question = _CUE_RE["budget"].search(fold(question))
    if budget_question and "da chi" not in words:
        rows = [row for item in selected if item["id"].startswith("budget.") and item["id"].endswith(".proposal")
                for row in (item.get("value") or ()) if row.get("limit") and row.get("name")]
        named = [row for row in rows if re.search(r"(?<!\w)" + re.escape(fold(row["name"])) + r"(?!\w)", fold(question))]
        if rows:
            row = max(named or rows, key=lambda item: item["projected"] / item["limit"])
            risk = " Nhịp chi hiện tại có nguy cơ vượt hạn mức trước cuối kỳ." if row["projected"] > row["limit"] else ""
            return (f"Đến ngày chốt kỳ này, {row['name']} đã chi {_d(row['spent'])} "
                    f"trên hạn mức {_d(row['limit'])}, dùng khoảng {_num(row['usedPercent'])}%.{risk}")
    if (intent == "overview" and re.search(r"\b(?:chenh lech thu chi|thang du)\b", words)
            and (rate := metrics.get("current.surplusRate")) and rate["value"] > 0):
        percentage = _num(round(float(rate["value"]), 1))
        if percentage not in raw:
            return (f"Chênh lệch thu chi đến ngày chốt chiếm khoảng {percentage}% thu ghi nhận. "
                    "Khoản chênh lệch trên sổ này chưa phải tiền đã tiết kiệm.")
    return None


_FORECAST_HORIZON = ((r"\bcuoi thang\b", "forecast.balance.eom"), (r"\b(?:30 ngay|1 thang|mot thang)\b", "forecast.balance.d30"),
                     (r"\b(?:90 ngay|3 thang|ba thang)\b", "forecast.balance.d90"))


def _scenario_sentence(ind: dict, words: str, goal_names: dict, firm: bool = True) -> str | None:
    det = ind.get("details") or {}
    res, asm, delta = det.get("result") or {}, det.get("assumptions") or {}, det.get("delta") or {}
    if firm and res.get("conclusive") is False:
        return None
    kind = ind["id"].split(".")[1]
    if kind == "goalPace" and res.get("months") is not None:
        name = (ind.get("label") or "").replace("Góp đều cho mục tiêu ", "")
        text = (f"Nếu góp {_d(asm['monthly'])} mỗi tháng cho {name}, cần khoảng {res['months']} tháng để đủ, "
                f"dự kiến xong khoảng {_day(res['expectedCompletion'])}")
        if res.get("targetDate"):
            text += (", kịp hạn " if res.get("onTime") else ", chậm hơn hạn ") + _day(res["targetDate"])
        return text + "."
    if kind == "spending" and res.get("monthlyEffect"):
        n = next((m for m in ("3", "6", "12") if re.search(rf"\b{m} thang\b", words)), "12")
        where = f" chi {asm['category'].lower()}" if asm.get("category") else " chi tiêu"
        return (f"Nếu giảm{where} như bạn nêu, mỗi tháng bạn dư thêm khoảng {_d(res['monthlyEffect'])}, "
                f"tức khoảng {_d(delta[n])} sau {n} tháng, với giả định các khoản khác không đổi.")
    if kind == "saving" and res.get("headline") is not None:
        return (f"Nếu tiết kiệm thêm {_d(asm['monthly'])} mỗi tháng, sau 12 tháng bạn tích lũy thêm "
                f"{_d(res['headline'])}, với giả định thu chi giữ mức hiện nay.")
    if kind == "incomeLoss" and res.get("afterEssentialOnly") is not None:
        months = asm.get("months")
        if res["afterEssentialOnly"] < 0:
            return (f"Nếu mất thu nhập {months} tháng, tiền thanh khoản hiện có không đủ cho {months} tháng "
                    f"kể cả khi chỉ chi thiết yếu.")
        return (f"Nếu mất thu nhập {months} tháng và chỉ chi thiết yếu, tiền thanh khoản còn khoảng "
                f"{_d(res['afterEssentialOnly'])}, đủ thêm khoảng {_num(res['runwayEssentialAfter'])} tháng chi thiết yếu "
                f"sau đó.")
    if kind == "incomeLoss" and res.get("knownObligations") is not None:
        return (f"Nếu mất thu nhập {asm['months']} tháng, các khoản đã ghi lịch hoặc đến hạn trong giai đoạn là "
                f"{_d(res['knownObligations'])}. Con số này chưa gồm chi phí sinh hoạt chưa có lịch. "
                "Mức chi trong lịch sử chưa đủ đại diện để ước tính số dư cuối kỳ hoặc thời gian cầm cự.")
    if kind == "purchase" and res.get("liquidAfter") is not None:
        after = res["liquidAfter"]
        if after < 0:
            return f"Nếu mua ngay với giá {_d(asm['amount'])}, số dư thanh khoản sau mua là {_d(after)}."
        share = res.get("purchaseSharePercent")
        text = f"Nếu mua khoản {_d(asm['amount'])} ngay, tiền thanh khoản còn khoảng {_d(after)}"
        reserve = (res.get("options") or {}).get("buyNow", {}).get("reserveMonthsAfter")
        if reserve is not None and firm:   # months of reserve rest on the unsettled essential spending
            text += f", tương đương khoảng {_num(reserve)} tháng chi thiết yếu"
        text += "."
        if share is not None:
            text += f" Số tiền mua chiếm khoảng {_num(share)}% thanh khoản trước khi mua."
        if "balance.liquid" not in res.get("unsettledInputs", ()) and share is not None:
            text += " Tiền hiện có đủ để thanh toán giá mua."
        if res.get("obligations30") is not None:
            text += (f" Nếu dành trước {_d(res['obligations30'])} cho các khoản chi đã ghi nhận trong 30 ngày tới, "
                     f"phần còn lại là {_d(res['afterPurchaseAndKnownObligations'])} trước chi phí sinh hoạt khác."
                     if res.get("afterPurchaseAndKnownObligations") is not None else "")
        goal = goal_names.get(res.get("goalId")) or "bạn hỏi"
        if res.get("goalCompleted"):
            text += f" Mục tiêu {goal} đã hoàn thành nên không bị ảnh hưởng."
        elif res.get("goalDelayMonths") and res.get("goalId"):
            text += (f" Nếu lấy từ phần đang góp cho {goal}, mục tiêu này có thể chậm khoảng "
                     f"{_num(res['goalDelayMonths'])} tháng.")
        return text
    if kind == "newGoal" and res.get("requiredMonthly") is not None:
        text = (f"Để có {_d(asm['amount'])} sau {asm['months']} tháng, bạn cần góp khoảng "
                f"{_d(res['requiredMonthly'])} mỗi tháng nếu bắt đầu từ đầu.")
        if res.get("usableNow"):
            text += (f" Nếu dùng {_d(res['usableNow'])} từ tiền hiện có mà vẫn giữ {_d(res['reserveKept'])} dự phòng "
                     f"và các khoản phải trả trong 30 ngày, mỗi tháng còn cần góp khoảng "
                     f"{_d(res['requiredMonthlyAfterUsable'])}.")
        return text
    if kind == "goalDeadline" and res.get("requiredAfter") is not None:
        return (f"Nếu dời hạn sang {_day(asm['newDate'])}, mức cần góp là khoảng {_d(res['requiredAfter'])} "
                f"mỗi tháng.")
    if kind == "earlyDebtPayoff" and res.get("headline") is not None:
        return f"Nếu trả trước {_d(asm['amount'])}, dư nợ còn khoảng {_d(res['headline'])}."
    return None
