"""Turn-local projections for Spring's versioned READ contract."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4
import re


READ_CONTRACT = "finai-evidence-v1"
DEBT_TYPE_TOTALS = tuple(f"{kind}.{field}" for kind in ("borrowing", "lending") for field in (
    "total_principal", "total_paid", "total_interest_paid", "monthly_payment", "overdue_remaining",
    "overdue_count", "active_count", "total_count"))
# Further row collections of an aggregate profile: (path under the profile root, fields).
EXTRA_ROWS = {
    **{profile: (("byCategory", ("totalAmount", "transactionCount", "percentage", "averageAmount")),
                 ("recentExpenses", ("amount",)), ("recentWalletOutflows", ("amount",)),
                 ("byPeriod", ("income", "expense", "net", "transactionCount")))
       for profile in ("cashflow", "comparisonCashflow", "childProfile", "transactionReport")},
    "assets": (("byType", ("totalBalance", "percentage", "count")), ("byCurrency", ("totalBalance", "accountCount"))),
    "accounts": (("byType", ("totalBalance", "percentage", "count")),),
    "budgetSummary": (("byCategory", ("budgeted", "spent", "percentage")),),
    "budgets": (("byCategory", ("budgeted", "spent", "percentage")),),
    "goalSummary": (("byType", ("totalTarget", "totalSaved", "count")),),
    "goals": (("byType", ("totalTarget", "totalSaved", "count")),),
    # The group overview also carries the member balances, the debts between members and the open
    # contribution period it shows the model: each row keeps the meaning of its own section.
    "overview": (("monthlyStatistics.categoryStats", ("amount", "percentage", "count")),
                 ("balances.balances", ("balance", "totalPaid", "totalOwed", "personalExpensePaid", "fundContribution",
                                        "fundReserveShare")),
                 ("balances.simplifiedDebts", ("amount",)),
                 ("activeContributionPeriod.members", ("requiredAmount", "confirmedAmount", "pendingAmount",
                                                        "outstandingAmount", "excessAmount"))),
    "balances": (("balances", ("balance", "totalPaid", "totalOwed", "personalExpensePaid", "fundContribution",
                               "fundReserveShare")),
                 ("simplifiedDebts", ("amount",))),
}
# Rows whose amounts are not (or no longer) money of the subject: never evidence.
# Rows that carry no amount owed: a paid debt installment stays on the calendar but is not due.
VOID_ROW_STATUS = {"contributions": {"REJECTED", "CANCELLED"}, "reimbursements": {"CANCELLED"}, "debtCalendar": {"PAID"}}
COUNT_NAMES = {"totalElements", "totalItems", "totalBudgets", "activeBudgets", "categoriesExceeded", "observation_days",
               "totalGoals", "inProgress", "completed", "count", "completedMembers", "incompleteMembers"}
STRING_MONEY = frozenset(("amount", "totalAmount"))
REPORT_SOURCE_TOOLS = {"get_financial_overview", "get_budgets", "get_spending_profile", "get_goals", "get_debts"}
ADAPTERS = {
    "get_categories": {"categories": ("COLLECTION", ())},
    "get_spending_profile": {
        "profile": ("AGGREGATE", ("summary.total_income", "summary.total_expense", "metrics.observation_days",
                                   "metrics.unclassified_expense", "rule_50_30_20.needs_pct", "rule_50_30_20.wants_pct")),
        "childProfile": ("AGGREGATE", ("summary.totalIncome", "summary.totalExpense",
                                        "summary.totalWalletOutflow", "summary.totalGoalDeposits", "summary.totalOtherDeposits",
                                        "summary.expenseCount", "summary.walletOutflowCount")),
    },
    "get_transactions": {
        "transactions": ("COLLECTION", ()),
        # Totals of the listed transactions over the summary's own period and the list's filters.
        "transactionSummary": ("AGGREGATE", ("totalIncome", "totalExpense", "netCashFlow", "transactionCount")),
        # Report-basis analysis of the same dates (personal_report_entries), as the overview cashflow.
        "transactionReport": ("AGGREGATE", ("summary.totalIncome", "summary.totalExpense", "summary.averageDailyExpense",
                                            "summary.transactionCount", "summary.incomeCount", "summary.expenseCount",
                                            "summary.netCashFlow", "summary.largestExpense.amount")),
    },
    "get_accounts": {"accounts": ("COLLECTION", ()),
                     "assets": ("AGGREGATE", ("summary.totalAssets", "summary.totalLiabilities", "summary.netWorth"))},
    "get_child_wallet_info": {"childWallet": ("EXACT_RESOURCE", ("balance", "allowanceReceived"))},
    "get_financial_overview": {
        "cashflow": ("AGGREGATE", ("summary.totalIncome", "summary.totalExpense", "summary.averageDailyExpense", "summary.transactionCount", "summary.incomeCount", "summary.totalWalletOutflow",
                                  "summary.totalGoalDeposits", "summary.totalOtherDeposits", "summary.expenseCount", "summary.walletOutflowCount",
                                  "summary.netCashFlow", "summary.largestExpense.amount")),
        "comparisonCashflow": ("AGGREGATE", ("summary.totalIncome", "summary.totalExpense", "summary.averageDailyExpense", "summary.transactionCount", "summary.incomeCount", "summary.expenseCount", "summary.totalWalletOutflow",
                                            "summary.totalGoalDeposits", "summary.totalOtherDeposits", "summary.netCashFlow",
                                            "summary.largestExpense.amount")),
        "categoryExpense": ("AGGREGATE", ("amount",)),
        "comparisonCategoryExpense": ("AGGREGATE", ("value",)),
        "accounts": ("AGGREGATE", ("summary.totalAssets", "summary.totalLiabilities", "summary.netWorth")),
        "budgets": ("AGGREGATE", ("currentPeriod.totalBudgeted", "currentPeriod.totalSpent",
                                  "currentPeriod.totalRemaining", "currentPeriod.percentageUsed")),
        "advisorBudgets": ("AGGREGATE", ("summary.totalBudgets", "summary.activeBudgets")),
        # Phase 3: the raw analysis payload is read only by trusted code (finai_analysis); its receipt
        # authorizes publication, its rows are never offered to Gemini.
        "analysis": ("AGGREGATE", ()),
        "scenario": ("AGGREGATE", ("assumedExpense", "recordedLiquidBalance", "recordedBalanceAfterExpense")),
        "snapshot": ("AGGREGATE", tuple(
            f"cashflow.{period}.{metric}"
            for period in ("yesterday", "last7Days", "currentMonth", "previousMonth", "last3CompleteMonths")
            for metric in ("income", "expense", "net", "incomeCount", "expenseCount")
        )),
        "goals": ("AGGREGATE", ("summary.totalSaved", "summary.totalTargetAmount", "summary.totalTarget",
                                "summary.overallProgress", "summary.totalGoals", "summary.inProgress", "summary.completed")),
        "debts": ("AGGREGATE", ("borrowing.total_remaining", "lending.total_remaining", "net_position.net_debt",
                               "summary.total_borrowing", "summary.total_lending") + DEBT_TYPE_TOTALS),
    },
    "get_budgets": {"budgetList": ("COLLECTION", ("summary.totalBudgets", "summary.activeBudgets")),
                    "budgetItems": ("COLLECTION", ("budgetItemCount", "activeBudgetItemCount")),
                    "budgetSummary": ("AGGREGATE", ("currentPeriod.totalBudgeted", "currentPeriod.totalSpent",
                                                    "currentPeriod.totalRemaining", "currentPeriod.percentageUsed"))},
    "get_goals": {"goalList": ("COLLECTION", ()),
                  "goalSummary": ("AGGREGATE", ("summary.totalSaved", "summary.totalTargetAmount", "summary.totalTarget",
                                                "summary.overallProgress", "summary.totalGoals", "summary.inProgress",
                                                "summary.completed"))},
    "get_debts": {
        "debtList": ("COLLECTION", ()),
        "debtSummary": ("AGGREGATE", ("summary.total_borrowing", "summary.total_lending", "summary.net_debt",
                                      "borrowing.total_remaining", "lending.total_remaining", "net_position.net_debt")
                        + DEBT_TYPE_TOTALS),
        "debtCalendar": ("COLLECTION", ("calendarOccurrenceCount", "dueOccurrenceCount", "paidOccurrenceCount",
                                        "dueAmountTotal")),
    },
    "get_schedules": {"schedules": ("COLLECTION", ()), "scheduleCount": ("AGGREGATE", ("totalElements",))},
    "get_groups": {"groups": ("COLLECTION", ())},
    "get_group_finances": {
        "overview": ("AGGREGATE", ("monthlyStatistics.totalIncome", "monthlyStatistics.totalExpense",
                                   "monthlyStatistics.remaining", "monthlyStatistics.fundBalance",
                                   "monthlyStatistics.transactionCount", "balances.totalGroupExpenses",
                                   "group.totalExpenses", "group.myBalance", "group.childWalletCount",
                                   *("activeContributionPeriod." + name for name in (
                                       "requiredTotal", "fundraisingTarget", "confirmedAmount", "pendingAmount",
                                       "outstandingAmount", "excessAmount", "obligationProgressPercent",
                                       "fundraisingProgressPercent", "completedMembers", "incompleteMembers")))),
        "fund": ("EXACT_RESOURCE", ("fund.balance",)),
        "contributions": ("COLLECTION", ()),
        "balances": ("AGGREGATE", ("totalGroupExpenses",)),
        **{section: ("COLLECTION", ()) for section in
           ("expenses", "members", "settlements", "contribution_periods", "reimbursements", "child_wallets")},
    },
}

ROWS = {
    "categories": ((), ()), "groups": (("content",), ()),
    "transactions": (("transactions", "content"), ("amount",)),
    "accounts": (("accounts",), ("balance", "creditLimit", "creditUsed", "creditAvailable", "utilizationPercentage")),
    "budgetList": (("budgets",), ("totalAmount", "spentAmount", "remaining", "categoriesExceeded", "percentageUsed")),
    "advisorBudgets": (("budgets",), ("totalAmount", "spentAmount", "remaining", "categoriesExceeded")),
    "budgetItems": (("items",), ("totalAmount", "spentAmount", "remaining")),
    "goalList": (("goals",), ("targetAmount", "currentAmount", "remaining", "percentageComplete")),
    "debtList": (("debts",), ("principal_amount", "principalAmount", "remainingAmount", "remaining",
                              "paid_amount", "paidAmount", "percentage_paid", "percentagePaid",
                              "monthly_payment", "payment_amount")),
    "debtCalendar": (("calendarOccurrences",), ("amount",)), "schedules": (("content",), ("amount",)),
    "contributions": (("contributions",), ("amount",)), "members": ((), ()),
    **{section: (("content",), fields) for section, fields in {
        "expenses": ("amount",), "settlements": ("amount",),
        "contribution_periods": ("confirmedAmount", "requiredTotal", "fundraisingTarget", "pendingAmount",
                                 "outstandingAmount", "excessAmount", "obligationProgressPercent",
                                 "fundraisingProgressPercent", "completedMembers", "incompleteMembers"),
        "reimbursements": ("remainingAmount", "totalAmount", "reimbursedAmount"),
        "child_wallets": ("balance", "weeklyAllowance", "spendLimitDaily", "spendLimitWeekly", "requireApprovalAbove"),
    }.items()},
}


@dataclass(frozen=True)
class Metric:
    name: str
    value: Decimal
    unit: str
    currency: str | None
    row: int | None = None
    # The row collection (path under the facet root) a row metric belongs to.
    collection: str | None = None


@dataclass(frozen=True)
class EvidenceFacet:
    evidence_id: str
    tool: str
    version: str
    profile: str
    metrics: tuple[Metric, ...]
    scope: str
    resource_id: str | None
    period: tuple[str, str] | None
    as_of: str
    effective_filters: tuple[tuple[str, object], ...]
    outcome: str
    coverage: str
    consistency: str
    authorization_receipt: str | None
    root: str | None = None


def at(value, path):
    for key in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def span(value):
    if not isinstance(value, dict):
        return None
    start, end = value.get("fromDate"), value.get("toDate")
    try:
        return (start, end) if date.fromisoformat(start) <= date.fromisoformat(end) else None
    except (ValueError, TypeError):
        return None


def unit_of(path):
    name = path.rsplit(".", 1)[-1]
    if name.endswith(("Count", "_count")) or name in COUNT_NAMES:
        return "COUNT"
    if name.endswith("_pct") or "percent" in name.lower() or name in {"overallProgress"}:
        return "PERCENT"
    return "MONEY"


def metrics_for(source, paths, currency, row=None, collection=None):
    for path in paths:
        raw = at(source, path)
        if (isinstance(raw, str) and path.rsplit(".", 1)[-1] in STRING_MONEY
                and re.fullmatch(r"-?\d{1,15}(?:\.\d{1,4})?", raw)):
            raw = Decimal(raw)
        if type(raw) not in (int, float, Decimal):
            continue
        try:
            number = Decimal(str(raw))
        except InvalidOperation:
            continue
        unit = unit_of(path)
        if (number.is_finite() and abs(number) <= Decimal("1e18") and (unit != "MONEY" or currency)
                and (unit != "COUNT" or number >= 0 and number == number.to_integral_value())):
            yield Metric(path, number, unit, currency if unit == "MONEY" else None, row, collection)


class EvidenceRegistry:
    """Do not derive authority from model arguments or retain values across turns."""

    def __init__(self):
        self.facets = {}

    def ingest(self, tool, envelope):
        descriptor = envelope.get("evidence")
        if not isinstance(descriptor, dict) or descriptor.get("version") != READ_CONTRACT:
            return ()
        if (tool in REPORT_SOURCE_TOOLS and descriptor.get("receipt")
                and descriptor.get("sourceClosure") != "finai-report-sources-v1"):
            return ()
        observed = descriptor.get("observedAt")
        try:
            if datetime.fromisoformat(observed.replace("Z", "+00:00")).utcoffset() is None:
                return ()
        except (AttributeError, ValueError, TypeError):
            return ()
        profiles = descriptor.get("profiles")
        if not isinstance(profiles, list):
            return ()
        data = envelope.get("data")
        facets = []
        for profile in profiles:
            facet = self._project(tool, data, profile, observed, descriptor.get("receipt"))
            if facet is not None:
                self.facets[facet.evidence_id] = facet
                facets.append(facet)
        return tuple(facets)

    @staticmethod
    def _project(tool, data, descriptor, observed, receipt):
        if not isinstance(descriptor, dict):
            return None
        profile = descriptor.get("name")
        expected = ADAPTERS.get(tool, {}).get(profile)
        coverage = descriptor.get("coverage")
        scope = descriptor.get("scope")
        if (expected is None or scope not in {"PRINCIPAL", "OWNED_ACCOUNT", "CHILD_SELF", "GROUP", "VISIBLE_GROUPS"}
                or (coverage not in {"PAGE", "EXHAUSTIVE"} if expected[0] == "COLLECTION" else coverage != expected[0])):
            return None
        resource = descriptor.get("resourceId")
        if scope in {"OWNED_ACCOUNT", "CHILD_SELF", "GROUP"} and not isinstance(resource, str):
            return None
        filters = descriptor.get("filters")
        if not isinstance(filters, dict) or any(type(value) not in (type(None), bool, int, float, str)
                                               for value in filters.values()):
            return None
        period = span(descriptor.get("period"))
        if descriptor.get("period") is not None and period is None:
            return None
        root = descriptor.get("root")
        source = at(data, root) if root else data
        if type(source) in (int, float, Decimal):
            source = {"value": source}
        currency = descriptor.get("currency")
        result = list(metrics_for(source, expected[1], currency))
        if profile in {"cashflow", "comparisonCashflow"}:
            # Spring's net cash flow is published only when it reconciles with the
            # income and expense totals of the same summary.
            values = {metric.name: metric.value for metric in result}
            net = values.get("summary.netCashFlow")
            if net is not None and net != values.get("summary.totalIncome", net + 1) - values.get("summary.totalExpense", 0):
                result = [metric for metric in result if metric.name != "summary.netCashFlow"]
        for key, fields in EXTRA_ROWS.get(profile, ()):
            rows = at(source, key)
            for index, row in enumerate(rows if isinstance(rows, list) else []):
                row_currency = (at(row, "currencyCode") if key == "byCurrency" else None) or currency
                result.extend(metrics_for(row, fields, row_currency, index, key))
        if expected[0] == "COLLECTION" and coverage == "PAGE":
            if profile != "groups" or scope != "VISIBLE_GROUPS" or len(at(source, "content") or []) == at(source, "totalElements"):
                result.extend(metrics_for(source, ("totalElements",), None))
            if profile == "transactions" and not any(metric.name == "totalElements" for metric in result):
                result.extend(Metric("totalElements", metric.value, "COUNT", None)
                              for metric in metrics_for(source, ("pagination.totalItems",), None))
        outcome = "OK"
        if isinstance(source, dict) and source.get("status") in {"NOT_FOUND", "AMBIGUOUS", "INSUFFICIENT_DATA"}:
            outcome = "INSUFFICIENT"
        if profile in ROWS:
            paths, fields = ROWS[profile]
            rows = source if isinstance(source, list) else next(
                (at(source, path) for path in paths if isinstance(at(source, path), list)), None)
            if profile == "budgetItems" and rows is not None:
                ids = [at(row, "id") for row in rows]
                flags = [at(row, "effective") for row in rows]
                if (scope != "PRINCIPAL" or coverage != "EXHAUSTIVE" or root != "budgetItems"
                        or not all(isinstance(identity, str) and identity for identity in ids)
                        or len(set(ids)) != len(rows) or not all(type(flag) is bool for flag in flags)
                        or {metric.name: metric.value for metric in result} != {
                            "budgetItemCount": len(rows), "activeBudgetItemCount": sum(flags)}):
                    return None
                for row in rows:
                    row_values = {metric.name: metric.value for metric in metrics_for(row, fields, at(row, "currencyCode"))}
                    if (set(row_values) != set(fields)
                            or row_values["totalAmount"] - row_values["spentAmount"] != row_values["remaining"]
                            or span({"fromDate": at(row, "startDate"), "toDate": at(row, "endDate")}) is None
                            or at(row, "periodType") not in {"DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY", "CUSTOM"}
                            or at(row, "status") not in {"OK", "WARNING", "CRITICAL"}):
                        return None
            if rows is None:
                outcome = "INSUFFICIENT"
            elif not rows:
                outcome = "EMPTY"
            else:
                collection = next((path for path in paths if at(source, path) is rows), None)
                for index, row in enumerate(rows):
                    if at(row, "status") in VOID_ROW_STATUS.get(profile, ()):
                        continue
                    row_currency = at(row, "currencyCode") or at(row, "currency") or currency
                    result.extend(metrics_for(row, fields, row_currency, index, collection))
                if profile == "advisorBudgets":
                    categories = (item for row in rows for item in (at(row, "categoryLimits") or ()))
                    item_fields = ("totalAmount", "spentAmount", "remaining")
                    for index, item in enumerate(categories, start=len(rows)):
                        metrics = list(metrics_for(item, item_fields, currency, index))
                        values = {metric.name: metric.value for metric in metrics}
                        if (set(values) == set(item_fields)
                                and values["totalAmount"] - values["spentAmount"] == values["remaining"]):
                            result.extend(metrics)
        if outcome == "OK" and expected[1] and not result:
            outcome = "INSUFFICIENT"
        return EvidenceFacet(uuid4().hex, tool, READ_CONTRACT, profile, tuple(result), scope, resource, period,
                             observed, tuple(sorted(filters.items())), outcome, coverage,
                             "ONE_READ", receipt if isinstance(receipt, str) else None, root)


# What a metric means, for binding a number in a reply to its metric (not only to its value).
_KIND_BY_NAME = (
    ({"summary.totalAssets"}, "assets_total"),
    ({"summary.totalLiabilities"}, "liabilities"),
    ({"summary.netWorth"}, "net_worth"),
    ({"creditLimit"}, "credit_limit"), ({"creditUsed"}, "credit_used"), ({"creditAvailable"}, "credit_available"),
    ({"utilizationPercentage"}, "credit_utilization"),
    ({"overdue_remaining"}, "debt_overdue"),
    ({"total_remaining", "summary.total_borrowing", "summary.total_lending", "remainingAmount"}, "debt_remaining"),
    ({"net_debt"}, "net_debt"),
    ({"total_paid", "paid_amount", "paidAmount"}, "debt_paid"),
    ({"total_principal", "principal_amount", "principalAmount"}, "debt_principal"),
    ({"total_interest_paid"}, "debt_interest"),
    ({"monthly_payment", "payment_amount"}, "debt_installment"),
    ({"percentage_paid", "percentagePaid"}, "debt_progress"),
    ({"summary.totalIncome", "totalIncome", "summary.total_income", "income", "monthlyStatistics.totalIncome"}, "income"),
    ({"summary.totalExpense", "totalExpense", "summary.total_expense", "expense", "summary.totalWalletOutflow",
      "monthlyStatistics.totalExpense", "totalGroupExpenses"}, "expense"),
    ({"summary.netCashFlow", "netCashFlow", "net"}, "net_cash_flow"),
    ({"summary.averageDailyExpense"}, "average_daily_expense"),
    ({"averageAmount"}, "average_transaction"),
    ({"summary.largestExpense.amount"}, "transaction_amount"),
    ({"currentPeriod.totalBudgeted", "budgeted"}, "budget_limit"),
    ({"currentPeriod.totalSpent", "spentAmount", "spent"}, "budget_spent"),
    ({"currentPeriod.totalRemaining"}, "budget_remaining"),
    ({"percentageUsed", "currentPeriod.percentageUsed"}, "budget_usage"),
    ({"targetAmount", "summary.totalTargetAmount", "summary.totalTarget", "totalTarget"}, "goal_target"),
    ({"currentAmount", "summary.totalSaved", "totalSaved"}, "goal_saved"),
    ({"percentageComplete", "summary.overallProgress"}, "goal_progress"),
    ({"fund.balance", "monthlyStatistics.fundBalance"}, "fund_balance"),
    ({"monthlyStatistics.remaining"}, "net_cash_flow"),  # the group month's income minus expense
    ({"outstandingAmount"}, "fund_shortfall"),
    ({"requiredTotal", "fundraisingTarget", "requiredAmount"}, "fund_required"),
    ({"confirmedAmount", "pendingAmount", "excessAmount"}, "contribution"),
    ({"obligationProgressPercent", "fundraisingProgressPercent"}, "fund_progress"),
    ({"totalPaid"}, "member_paid"), ({"totalOwed"}, "member_owed"),
    ({"personalExpensePaid", "fundContribution", "fundReserveShare"}, "member_balance"),
    ({"reimbursedAmount"}, "reimbursement_paid"),
    ({"allowanceReceived", "weeklyAllowance"}, "allowance"),
    ({"spendLimitDaily", "spendLimitWeekly", "requireApprovalAbove"}, "spend_limit"),
    ({"totalBalance"}, "balance_by_type"),
)


def metric_kind(tool, profile, metric):
    """The meaning of a registered metric: the profile and row collection decide shared names."""
    name, collection = metric.name, metric.collection
    last = name.rsplit(".", 1)[-1]
    if collection == "byCurrency":
        return "balance_by_currency" if last == "totalBalance" else "count"
    if collection in {"byCategory", "monthlyStatistics.categoryStats"}:
        if last in {"totalAmount", "amount"}:
            return "category_expense"
        if last == "percentage":
            return "budget_usage" if profile in {"budgetSummary", "budgets"} else "category_share"
    if collection == "byType" and last == "percentage":
        return "type_share"
    if collection == "byPeriod" and last in {"income", "expense", "net"}:
        return {"income": "income", "expense": "expense", "net": "net_cash_flow"}[last]
    if collection in {"simplifiedDebts", "balances.simplifiedDebts"}:
        return "member_debt"
    if name in {"balances.totalGroupExpenses", "group.totalExpenses"}:
        # Every expense since the group was created, not the month of the overview.
        return "group_lifetime_expense"
    if name == "group.myBalance" or collection == "balances.balances" and last == "balance":
        return "member_balance"
    if profile == "transactionSummary" and last in {"totalIncome", "totalExpense", "netCashFlow"}:
        # Totals of the listed rows (report-excluded rows included), not the period's report figures.
        return {"totalIncome": "listed_income", "totalExpense": "listed_expense", "netCashFlow": "listed_net"}[last]
    if profile == "balances" and last == "balance":
        return "member_balance"
    if profile in {"categoryExpense", "comparisonCategoryExpense"}:
        return "category_expense"
    if last == "balance" or name == "balance":
        return "fund_balance" if name == "fund.balance" else "wallet_balance"
    if last == "remaining" and name != "monthlyStatistics.remaining":
        return {"budgetList": "budget_remaining", "advisorBudgets": "budget_remaining", "budgetItems": "budget_remaining",
                "goalList": "goal_remaining", "debtList": "debt_remaining"}.get(profile, "remaining")
    if last in {"totalAmount", "amount"}:
        if profile in {"budgetList", "advisorBudgets", "budgetItems"}:
            return "budget_limit"
        if profile == "reimbursements":
            return "reimbursement_total"
        if profile == "debtCalendar":
            return "debt_due"
        if profile == "schedules":
            return "scheduled_amount"
        if profile == "contributions":
            return "contribution"
        if profile in {"expenses", "transactions"} or collection in {"recentExpenses", "recentWalletOutflows"}:
            return "transaction_amount"
        if profile == "settlements":
            return "member_debt"
    if metric.unit == "COUNT":
        return "count"
    for names, kind in _KIND_BY_NAME:
        if name in names or last in names:
            return kind
    return "other"
