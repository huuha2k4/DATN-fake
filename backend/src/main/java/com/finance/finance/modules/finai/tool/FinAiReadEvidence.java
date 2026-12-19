package com.finance.finance.modules.finai.tool;

import com.finance.finance.modules.group.entity.ChildWallet;
import com.finance.finance.modules.group.dto.response.GroupMonthlyStatisticsResponse;

import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.util.*;

/** The effective query modes of the FinAI READ executors, not the provider declaration. */
final class FinAiReadEvidence {
    private static final DateTimeFormatter WIRE_INSTANT = new DateTimeFormatterBuilder().appendInstant(6).toFormatter();
    private FinAiReadEvidence() {}

    static Map<String, Object> describe(String tool, Map<String, Object> args, Object data, ChildWallet child,
                                        String groupCurrency) {
        var profiles = new ArrayList<Map<String, Object>>();
        var personal = new Scope("PRINCIPAL", null);
        var ledger = child == null ? personal : new Scope("CHILD_SELF", child.getId());
        var scopedLedger = child == null && args.get("accountId") != null
                ? new Scope("OWNED_ACCOUNT", args.get("accountId")) : ledger;
        var payload = data instanceof Map<?, ?> map ? map : Map.of();
        Object period = payload.get("period");
        boolean summary = Boolean.TRUE.equals(args.get("summaryOnly"));
        if ("get_budgets".equals(tool) && List.of("year", "month", "fromDate", "toDate", "periodType", "status", "categoryName")
                .stream().anyMatch(key -> args.get(key) != null)) summary = false;
        if ("get_debts".equals(tool) && (args.get("debtType") != null || args.get("status") != null)) summary = false;
        switch (tool) {
            case "get_categories" -> add(profiles, "categories", null, personal, "EXHAUSTIVE", null, null,
                    pick(args, "kind"));
            case "get_groups" -> add(profiles, "groups", null, new Scope("VISIBLE_GROUPS", null),
                    Boolean.TRUE.equals(args.get("countOnly")) ? "EXHAUSTIVE" : "PAGE", null, null,
                    Boolean.TRUE.equals(args.get("countOnly")) ? pick(args, "countOnly") : page(args));
            case "get_accounts" -> {
                add(profiles, summary ? "assets" : "accounts", null, ledger,
                        summary ? "AGGREGATE" : "EXHAUSTIVE", null, "VND",
                        summary && child == null ? Map.of() : pick(args, "accountType", "includeInactive"));
                // The list's summary is AccountService's own total over every account included in
                // totals, whatever the list filters: publish it as that aggregate, unfiltered.
                if (!summary) add(profiles, "assets", null, ledger, "AGGREGATE", null, "VND", Map.of());
            }
            case "get_child_wallet_info" -> {
                if (child != null && Boolean.TRUE.equals(payload.get("hasChildWallet"))) {
                    add(profiles, "childWallet", null, ledger, "EXACT_RESOURCE", period, child.getCurrency(),
                            pick(args, "timezone"));
                }
            }
            case "get_spending_profile" -> add(profiles, child == null ? "profile" : "childProfile", null, ledger,
                    "AGGREGATE", period, "VND", Map.of());
            case "get_transactions" -> {
                Object list = payload.get("transactions");
                String root = list instanceof List<?> ? null : list == null ? null : "transactions";
                add(profiles, "transactions", root, scopedLedger, "PAGE", period == null ? range(args) : period,
                        child == null ? null : child.getCurrency(),
                        pick(args, "accountId", "categoryId", "transactionType", "minAmount", "maxAmount", "search",
                                "page", "pageSize", child == null ? "transactionType" : "timezone"));
                if (child == null) {
                    var listed = data instanceof com.finance.finance.modules.transaction.dto.response.TransactionListResponse direct
                            ? direct : payload.get("transactions") instanceof
                            com.finance.finance.modules.transaction.dto.response.TransactionListResponse nested ? nested : null;
                    if (listed != null && listed.getSummary() != null) {
                        var totals = listed.getSummary();
                        // Totals of every listed transaction over the summary's own period, same filters as the list.
                        add(profiles, "transactionSummary", root == null ? "summary" : root + ".summary", scopedLedger,
                                "AGGREGATE", totals.getFromDate() != null && totals.getToDate() != null
                                        ? Map.of("fromDate", totals.getFromDate(), "toDate", totals.getToDate()) : null,
                                "VND", pick(args, "accountId", "categoryId", "transactionType", "minAmount",
                                        "maxAmount", "search"));
                    }
                    if (payload.get("analysis") != null) {
                        // Report-basis analysis (personal_report_entries), not the list's own rows.
                        add(profiles, "transactionReport", "analysis", scopedLedger, "AGGREGATE", range(args), "VND",
                                pick(args, "accountId"));
                    }
                }
            }
            case "get_financial_overview" -> {
                for (String section : List.of("cashflow", "comparisonCashflow", "categoryExpense", "comparisonCategoryExpense",
                        "accounts", "budgets", "goals", "debts", "snapshot", "advisorBudgets", "scenario", "analysis")) {
                    if (!payload.containsKey(section)) continue;
                    boolean cash = section.toLowerCase(Locale.ROOT).contains("cashflow");
                    boolean category = section.toLowerCase(Locale.ROOT).contains("categoryexpense");
                    boolean datesApply = cash || category;
                    Object observedPeriod = datesApply
                            ? section.startsWith("comparison") ? payload.get("comparisonPeriod") : period
                            : "analysis".equals(section) && payload.get(section) instanceof Map<?, ?> analysis
                            ? analysis.get("history") : null;
                    var filters = cash ? pick(args, "timezone", "groupBy", "accountId")
                            : category ? pick(args, "categoryName", "accountId") : Map.<String, Object>of();
                    add(profiles, section, section, datesApply ? scopedLedger : "accounts".equals(section) ? ledger : personal,
                            "AGGREGATE", observedPeriod, "VND", filters);
                }
            }
            case "get_budgets" -> {
                var filters = summary ? Map.<String, Object>of("period", "current")
                        : pick(args, "periodType", "year", "month", "status", "categoryName");
                if (args.get("categoryName") == null) {
                    add(profiles, summary ? "budgetSummary" : "budgetList", null, personal,
                            summary ? "AGGREGATE" : "EXHAUSTIVE", range(args), "VND", filters);
                }
                if (!summary && payload.containsKey("budgetItems")) {
                    add(profiles, "budgetItems", "budgetItems", personal, "EXHAUSTIVE", range(args), null, filters);
                }
            }
            case "get_goals" -> add(profiles, summary ? "goalSummary" : "goalList", null, personal,
                    summary ? "AGGREGATE" : "EXHAUSTIVE", null, "VND", summary ? Map.of() : pick(args, "status"));
            case "get_debts" -> {
                if (period != null) {
                    add(profiles, "debtCalendar", null, personal, "EXHAUSTIVE", period, "VND",
                            pick(args, "debtType", "status"));
                }
                // The calendar payload also carries the same debts and summary as the list, so both are evidence.
                if (period != null || !summary) add(profiles, "debtList", null, personal, "EXHAUSTIVE", null, "VND",
                        pick(args, "debtType", "status"));
                // DebtService's summary is principal-wide, including on a filtered DebtListResponse.
                add(profiles, "debtSummary", null, personal, "AGGREGATE", null, "VND", Map.of());
            }
            case "get_schedules" -> {
                var filters = new LinkedHashMap<>(page(args));
                if (period != null) filters.put("status", "ACTIVE");
                else filters.putAll(pick(args, "status", "scheduleType", "search"));
                add(profiles, "schedules", null, personal, "PAGE", period, null, filters);
                if ("ACTIVE_SCHEDULES_FOR_PERIOD".equals(payload.get("countSource"))) {
                    add(profiles, "scheduleCount", null, personal, "AGGREGATE", period, null, Map.of("status", "ACTIVE"));
                }
            }
            case "get_group_finances" -> {
                String section = String.valueOf(args.get("section"));
                var group = new Scope("GROUP", args.get("groupId"));
                switch (section) {
                    case "overview" -> {
                        var groupDetail = payload.get("group");
                        String currency = groupDetail instanceof com.finance.finance.modules.group.dto.response.GroupDetailResponse detail
                                ? detail.getBaseCurrency() : null;
                        Object stats = payload.get("monthlyStatistics");
                        Map<String, Object> filters = stats instanceof GroupMonthlyStatisticsResponse months
                                ? Map.of("year", months.getYear(), "month", months.getMonth()) : Map.of();
                        add(profiles, section, null, group, "AGGREGATE", null, currency, filters);
                    }
                    case "fund" -> {
                        String currency = payload.get("fund") instanceof com.finance.finance.modules.group.dto.response.GroupFundResponse fund
                                ? fund.getCurrency() : null;
                        add(profiles, section, null, group, "EXACT_RESOURCE", null, currency, Map.of());
                        add(profiles, "contributions", null, group, "EXHAUSTIVE", null, currency, Map.of());
                    }
                    case "balances" -> add(profiles, section, null, group, "AGGREGATE", null, groupCurrency, Map.of());
                    case "members" -> add(profiles, section, null, group, "EXHAUSTIVE", null, null, Map.of());
                    case "settlements", "expenses", "contribution_periods", "reimbursements", "child_wallets" -> {
                        var filters = new LinkedHashMap<>(page(args));
                        if ("settlements".equals(section)) filters.putAll(pick(args, "status"));
                        add(profiles, section, null, group, "PAGE", null,
                                "child_wallets".equals(section) ? null : groupCurrency, filters);
                    }
                    default -> { }
                }
            }
            default -> { }
        }
        return Map.of("version", "finai-evidence-v1", "observedAt", WIRE_INSTANT.format(Instant.now()), "profiles", profiles);
    }

    private record Scope(String type, Object resource) {}

    private static void add(List<Map<String, Object>> result, String name, String root, Scope scope, String coverage,
                            Object period, String currency, Map<String, Object> filters) {
        var profile = new LinkedHashMap<String, Object>();
        profile.put("name", name);
        profile.put("scope", scope.type());
        profile.put("coverage", coverage);
        profile.put("filters", filters);
        if (root != null) profile.put("root", root);
        if (scope.resource() != null) profile.put("resourceId", scope.resource());
        if (period != null) profile.put("period", period);
        if (currency != null) profile.put("currency", currency);
        result.add(profile);
    }

    private static Map<String, Object> pick(Map<String, Object> args, String... fields) {
        var result = new LinkedHashMap<String, Object>();
        for (String field : fields) if (args.get(field) != null) result.put(field, args.get(field));
        return result;
    }

    private static Map<String, Object> page(Map<String, Object> args) {
        return Map.of("page", Objects.requireNonNullElse(args.get("page"), 1),
                "pageSize", Objects.requireNonNullElse(args.get("pageSize"), 20));
    }

    private static Map<String, Object> range(Map<String, Object> args) {
        return args.get("fromDate") != null && args.get("toDate") != null ? pick(args, "fromDate", "toDate") : null;
    }
}
