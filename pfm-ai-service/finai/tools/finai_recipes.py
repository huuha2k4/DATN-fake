"""Conservative, single-READ compilation from trusted turn descriptors."""
import re
from dataclasses import dataclass

from finai.conversation.finai_intent_context import Operation, fold
from finai.security.finai_read_safety import mapping, safe_label


DAY = r"(?:\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"
PERIOD = (rf"(?:thang (?:nay|truoc|\d{{1,2}}/\d{{4}})|tuan (?:nay|truoc)|hom (?:nay|qua)|"
          rf"quy nay|nam nay|tu {DAY} (?:den|toi) {DAY}|tu \d{{1,2}} (?:den|toi) \d{{1,2}}/\d{{1,2}}/\d{{4}})")
CATEGORY = r"(?:an uong|tien an|nha o|di lai|tien xe|giao duc)"
CASHFLOW = re.compile(
    rf"(?:xem |cho xem |cho toi biet )?(?P<metric>tong thu chi|tong quan tai chinh|tong chi tieu|tong chi|chi tieu|tong thu|thu nhap)"
    rf"(?: danh muc (?P<category>{CATEGORY}))? (?P<period>{PERIOD})"
    rf"(?: cua toi)?(?: la bao nhieu| bao nhieu| het may tien roi| het bao nhieu)?"
)
TWO_MONTHS = re.compile(r"so sanh (chi tieu|tong thu chi) thang nay (?:voi|so voi) thang truoc")
FOLLOWUP = re.compile(rf"(?:con (?:ky truoc|thang truoc|tuan truoc)|khong,? {PERIOD}|(?:vay )?con {CATEGORY})")
DEBT = re.compile(r"(?:toi con |xem |cho xem )?(?:tong )?no (phai tra|phai thu|rong)"
                  r"(?: hien tai)?(?: cua toi)?(?: bang bao nhieu| la bao nhieu| bao nhieu)?")
ACCOUNTS = re.compile(r"(?:xem |cho xem )?so du vi (momo|zalopay|tien mat)(?: cua toi)?(?: la bao nhieu| bao nhieu)?")
ASSETS = re.compile(r"(?:xem |cho xem )?tong tai san(?: hien tai)?(?: cua toi)?(?: la bao nhieu| bao nhieu)?")


@dataclass(frozen=True)
class Recipe:
    key: str
    tool: str
    args: dict
    claims: int
    wallet: str | None = None

    def accepts(self, data):
        if self.wallet is None:
            return True
        rows = mapping(data).get("accounts")
        if not isinstance(rows, list):
            return False
        matches = [row for row in rows if isinstance(row, dict) and row.get("id") and safe_label(row.get("name"))
                   and (row.get("accountType") == "CASH" if self.wallet == "tien mat"
                        else fold(row["name"]) in {self.wallet, "vi " + self.wallet})]
        return len(matches) == 1 and matches[0].get("currencyCode") == "VND"


def compile_read(intent, question, merged, selectors, route, clock, parse_period):
    if route.request_type not in {"simple_read", "multi_read", "uncertain"} or len(intent.clauses) != 1:
        return None
    clause = intent.clauses[0]
    if clause.polarity != "AFFIRM" or clause.act not in {"READ", "CLARIFY"}:
        return None
    if any(item.scopeRef != "PERSONAL" for item in clause.obligations):
        return None
    text = fold(question).strip().rstrip("?!. ")
    if debt := DEBT.fullmatch(text):
        if clause.operation == Operation.DEBTS and "get_debts" in route.available_tools:
            return Recipe("net_debt" if debt[1] == "rong" else "debt_direction", "get_debts", {"summaryOnly": True}, 1)
        return None
    if "get_accounts" in route.available_tools and clause.operation == Operation.ACCOUNTS:
        if ASSETS.fullmatch(text):
            return Recipe("total_assets", "get_accounts", {"summaryOnly": True}, 1)
        if wallet := ACCOUNTS.fullmatch(text):
            args = {"summaryOnly": False, "includeInactive": False}
            if wallet[1] == "tien mat":
                args["accountType"] = "CASH"
            return Recipe("wallet_balance", "get_accounts", args, 1, wallet[1])
    if "get_financial_overview" not in route.available_tools:
        return None
    args = {"sections": ["cashflow"], "timezone": clock.timezone}
    if merged and FOLLOWUP.fullmatch(text) and merged[0] == Operation.OVERVIEW and not merged[5]:
        period, category = merged[3], selectors.get("category")
        if period and category and set(selectors) == {"category"}:
            return Recipe("category_followup", "get_financial_overview",
                          {**args, "categoryName": category, "fromDate": period.start.isoformat(),
                           "toDate": period.end.isoformat()}, 1)
        return None
    if merged or clause.act != "READ":
        return None
    if comparison := TWO_MONTHS.fullmatch(text):
        return Recipe("month_comparison", "get_financial_overview", {
            **args, "fromDate": clock.currentMonthStart, "toDate": clock.currentDate,
            "comparisonFromDate": clock.previousMonthStart, "comparisonToDate": clock.previousMonthEnd,
        }, 3 if comparison[1] == "chi tieu" else 6)
    if match := CASHFLOW.fullmatch(text):
        category = selectors.get("category")
        if match["category"] and (not category or match["metric"] not in {"chi tieu", "tong chi"}):
            return None
        bounds = parse_period(match["period"], clock)
        if not bounds or bounds[0] > bounds[1]:
            return None
        return Recipe("category_expense" if category else "period_cashflow", "get_financial_overview",
                      {**args, "fromDate": bounds[0], "toDate": bounds[1], **({"categoryName": category} if category else {})},
                      2 if match["metric"] in {"tong thu chi", "tong quan tai chinh"} else 1)
    return None
