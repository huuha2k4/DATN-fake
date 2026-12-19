package com.finance.finance.modules.finai.tool;

import com.finance.finance.modules.finai.dto.FinAiTemporalContext;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.type.TypeReference;
import com.finance.finance.modules.finai.security.FinAiContextTokenService;
import com.finance.finance.common.enums.*;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.analytics.client.AiAnalyticsClient;
import com.finance.finance.modules.account.dto.response.AccountListResponse;
import com.finance.finance.modules.account.dto.response.AccountResponse;
import com.finance.finance.modules.account.dto.response.AccountSummaryResponse;
import com.finance.finance.modules.account.entity.Account;
import com.finance.finance.modules.account.dto.request.CreateAccountRequest;
import com.finance.finance.modules.account.repository.AccountRepository;
import com.finance.finance.modules.account.service.AccountService;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.group.entity.ChildWallet;
import com.finance.finance.modules.budget.dto.request.CreateBudgetRequest;
import com.finance.finance.modules.budget.dto.request.UpdateBudgetRequest;
import com.finance.finance.modules.budget.dto.response.BudgetResponse;
import com.finance.finance.modules.budget.repository.BudgetRepository;
import com.finance.finance.modules.budget.service.BudgetService;
import com.finance.finance.modules.debt.service.DebtService;
import com.finance.finance.modules.debt.repository.DebtRepository;
import com.finance.finance.modules.debt.dto.response.DebtListResponse;
import com.finance.finance.modules.debt.dto.response.DebtDetailResponse;
import com.finance.finance.modules.debt.dto.request.CreateDebtRequest;
import com.finance.finance.modules.debt.dto.request.RecordPaymentRequest;
import com.finance.finance.modules.goal.service.GoalService;
import com.finance.finance.modules.goal.repository.GoalRepository;
import com.finance.finance.modules.goal.dto.request.CreateGoalRequest;
import com.finance.finance.modules.goal.dto.request.ContributeRequest;
import com.finance.finance.modules.goal.dto.response.GoalResponse;
import com.finance.finance.modules.group.service.*;
import com.finance.finance.modules.group.dto.request.CreateExpenseRequest;
import com.finance.finance.modules.group.dto.request.ContributeGroupFundRequest;
import com.finance.finance.modules.group.dto.request.CreateSpendRequestRequest;
import com.finance.finance.modules.group.dto.request.DepositWalletRequest;
import com.finance.finance.modules.group.dto.response.MemberResponse;
import com.finance.finance.modules.schedule.service.ScheduleService;
import com.finance.finance.modules.schedule.service.RecurrenceService;
import com.finance.finance.modules.schedule.dto.TransactionTemplate;
import com.finance.finance.modules.schedule.dto.request.CreateScheduleRequest;
import com.finance.finance.modules.schedule.dto.request.UpdateScheduleRequest;
import com.finance.finance.modules.schedule.dto.response.ScheduleDetailResponse;
import com.finance.finance.modules.category.entity.Category;
import com.finance.finance.modules.category.repository.CategoryRepository;
import com.finance.finance.modules.transaction.dto.request.*;
import com.finance.finance.modules.transaction.service.TransactionService;
import com.finance.finance.modules.transaction.repository.TransactionRepository;
import jakarta.validation.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.*;
import java.util.*;

@Service
@RequiredArgsConstructor
@Slf4j
public class FinAiToolExecutor {
    private final FinAiToolRegistry registry;
    private final TransactionService transactionService;
    private final TransactionRepository transactionRepository;
    private final AccountService accountService;
    private final BudgetService budgetService;
    private final GoalService goalService;
    private final GoalRepository goalRepository;
    private final DebtService debtService;
    private final DebtRepository debtRepository;
    private final ScheduleService scheduleService;
    private final RecurrenceService recurrenceService;
    private final GroupService groupService;
    private final GroupExpenseService groupExpenseService;
    private final GroupFundService groupFundService;
    private final GroupSettlementService groupSettlementService;
    private final ContributionPeriodService contributionPeriodService;
    private final FundReimbursementService fundReimbursementService;
    private final GroupFinanceConfigService groupFinanceConfigService;
    private final ChildWalletService childWalletService;
    private final ChildManagementService childManagementService;
    private final ChildWalletRepository childWalletRepository;
    private final com.finance.finance.modules.group.service.ChildWalletAccess childWalletAccess;
    private final FinAiChildWalletLedger childWalletLedger;
    private final AccountRepository accountRepository;
    private final CategoryRepository categoryRepository;
    private final BudgetRepository budgetRepository;
    private final Validator validator;
    private final AiAnalyticsClient analyticsClient;
    private final ObjectMapper json;
    private final com.finance.finance.modules.analytics.service.FinancialSnapshotService financialSnapshot;
    private final com.finance.finance.modules.analytics.service.FinancialAnalysisDataService financialAnalysis;

    public record PreparedAction(String title, String description, Map<String, Object> preview) {}

    public void verifyReadScope(FinAiContextTokenService.ReadCapability capability) {
        boolean hasChildWallet = childWalletRepository.findByUserId(capability.userId()).isPresent();
        if (hasChildWallet != (capability.scope() == FinAiContextTokenService.Scope.CHILD_SELF))
            throw new BusinessException("Internal context scope changed", "FINAI_CONTEXT_INVALID", HttpStatus.UNAUTHORIZED);
    }

    public void verifyReadResource(UUID userId, String toolName, Map<String, Object> args) {
        if ("get_group_finances".equals(toolName)) {
            groupService.getGroupDetail(uuid(args, "groupId", true), userId);
        }
        if (Set.of("get_transactions", "get_financial_overview").contains(toolName)) {
            UUID accountId = uuid(args, "accountId", false);
            if (accountId != null && childWalletRepository.findByUserId(userId).isEmpty()) {
                ownedAccount(userId, accountId, "accountId");
            }
        }
    }

    /** Recheck preview access without rerunning funds, version, quota, or WRITE preparation. */
    @Transactional(readOnly = true, propagation = Propagation.REQUIRES_NEW)
    public void verifyPreviewAccess(UUID userId, String toolName, Map<String, Object> args) {
        UUID group = uuid(args, "groupId", false);
        UUID child = uuid(args, "walletId", false);
        if (group != null) {
            groupService.getGroupDetail(group, userId);
            UUID period = uuid(args, "periodId", false);
            if (period != null) contributionPeriodService.get(group, period, userId);
            if (args.get("splits") instanceof List<?> splits && !splits.isEmpty()) {
                var members = groupService.getMembers(group, userId).stream()
                        .map(MemberResponse::getUserId).collect(java.util.stream.Collectors.toSet());
                for (Object split : splits) {
                    if (!(split instanceof Map<?, ?> row) || members.stream()
                            .noneMatch(member -> member.toString().equals(String.valueOf(row.get("userId"))))) {
                        throw forbiddenResource("splits.userId");
                    }
                }
            }
        }
        if (child != null) {
            // Same policy as Spring REST: a deposit needs adult membership; anything else on a child wallet
            // needs its child or a guardian.
            if (group == null || childWalletRepository.findByIdAndNotDeleted(child)
                    .filter(wallet -> group.equals(wallet.getGroupId()))
                    .filter(wallet -> "deposit_child_wallet".equals(toolName)
                            ? childWalletAccess.canDeposit(wallet, userId)
                            : childWalletAccess.canTransact(wallet, userId)).isEmpty()) throw forbiddenResource("walletId");
            requireChildTarget(userId, group, child);
        }
        for (String field : List.of("accountId", "toAccountId", "sourceAccountId", "paymentAccountId")) {
            UUID account = uuid(args, field, false);
            if (account == null) continue;
            if ("contribute_to_goal".equals(toolName) && "sourceAccountId".equals(field)) {
                contributionRequest(userId, args);
            } else {
                ownedAccount(userId, account, field);
            }
        }
        UUID goal = uuid(args, "goalId", false);
        if (goal != null) goalService.getGoalById(userId, goal);
        UUID debt = uuid(args, "debtId", false);
        if (debt != null) debtService.getDebtById(userId, debt);
        UUID budget = uuid(args, "budgetId", false);
        if (budget != null) budgetService.getBudgetById(userId, budget);
        verifyPreviewCategory(userId, args.get("categoryId"));
        if (args.get("items") instanceof List<?> items) {
            for (Object item : items) {
                if (!(item instanceof Map<?, ?> row)) throw schema("Each item must be an object");
                verifyPreviewCategory(userId, row.get("categoryId"));
            }
        }
        if (args.get("scheduleId") != null) scheduleService.getScheduleById(longValue(args, "scheduleId", true), userId);
    }

    private void verifyPreviewCategory(UUID userId, Object category) {
        if (category != null && categoryRepository.findByIdAndUserIdOrSystem(
                uuid(Map.of("categoryId", category), "categoryId", true), userId).isEmpty()) {
            throw forbiddenResource("categoryId");
        }
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Object executeRead(UUID userId, String toolName, Map<String, Object> args) {
        registry.validate(toolName, args, FinAiToolMode.READ);
        ChildWallet evidenceChild = switch (toolName) {
            case "get_spending_profile", "get_transactions", "get_accounts",
                    "get_child_wallet_info", "get_financial_overview" -> childWalletRepository.findByUserId(userId).orElse(null);
            default -> null;
        };
        var evidenceGroup = "get_group_finances".equals(toolName)
                ? groupService.getGroupDetail(uuid(args, "groupId", true), userId) : null;
        Object data = switch (toolName) {
            case "get_categories" -> categoryRepository.findByUserIdOrSystemAndKind(
                    userId, enumValue(args, "kind", CategoryKind.class, null)).stream()
                    .map(category -> Map.of("id", category.getId(), "name", category.getName())).toList();
            case "get_spending_profile" -> spendingProfile(userId, evidenceChild);
            case "get_transactions" -> readTransactions(userId, args, evidenceChild);
            case "get_accounts" -> readAccounts(userId, args, evidenceChild);
            case "get_child_wallet_info" -> readOwnChildWallet(userId, args, evidenceChild);
            case "get_financial_overview" -> readOverview(userId, args, evidenceChild);
            case "get_budgets" -> readBudgets(userId, args);
            // A status filter narrows the goals: the all-goals summary would ignore it.
            case "get_goals" -> bool(args, "summaryOnly", false) && args.get("status") == null
                    ? goalService.getGoalsSummary(userId)
                    : readGoalList(userId, enumValue(args, "status", GoalStatus.class, null));
            case "get_debts" -> readDebts(userId, args);
            case "get_schedules" -> readSchedules(userId, args);
            case "get_groups" -> readGroups(userId, args);
            case "get_group_finances" -> readGroupFinances(userId, args, evidenceGroup);
            default -> throw notAllowed();
        };
        Map<String, Object> envelope = new LinkedHashMap<>();
        envelope.put("status", "SUCCESS");
        envelope.put("tool", toolName);
        envelope.put("data", data);
        var descriptor = new LinkedHashMap<>(FinAiReadEvidence.describe(toolName, args, data, evidenceChild,
                evidenceGroup == null ? null : evidenceGroup.getBaseCurrency()));
        if (evidenceChild == null && ("get_accounts".equals(toolName)
                || ("get_financial_overview".equals(toolName) && data instanceof Map<?, ?> overview
                    && overview.containsKey("accounts")))) {
            descriptor.put("accountAggregateIds", accountRepository.findActiveAccountsByUserId(userId).stream()
                    .filter(account -> Boolean.TRUE.equals(account.getIsIncludedInTotal()))
                    .map(Account::getId).toList());
        }
        if (evidenceChild == null) addReportSourceEvidence(userId, toolName, args, data, descriptor);
        if (("get_goals".equals(toolName) && Boolean.TRUE.equals(args.get("summaryOnly")) && args.get("status") == null)
                || (data instanceof Map<?, ?> overview && "get_financial_overview".equals(toolName) && overview.containsKey("goals"))) {
            descriptor.put("reportGoalIds", goalRepository.findAllByUserId(userId).stream()
                    .map(com.finance.finance.modules.goal.entity.Goal::getId).toList());
        }
        if (("get_debts".equals(toolName) && args.get("fromDate") == null && args.get("toDate") == null)
                || (data instanceof Map<?, ?> overview && "get_financial_overview".equals(toolName) && overview.containsKey("debts"))) {
            descriptor.put("reportDebtIds", debtRepository.findAllByUserId(userId).stream()
                    .map(com.finance.finance.modules.debt.entity.Debt::getId).toList());
        }
        if (evidenceChild == null && "get_spending_profile".equals(toolName) && data instanceof Map<?, ?> profile
                && profile.get("finaiProvenance") instanceof Map<?, ?> sources) {
            var accounts = analyticsSourceIds(sources, "accounts");
            var categories = analyticsSourceIds(sources, "categories");
            for (UUID account : accounts) ownedAccount(userId, account, "accountId");
            for (UUID category : categories) verifyPreviewCategory(userId, category);
            descriptor.put("reportAccountIds", accounts);
            descriptor.put("reportCategoryIds", categories);
            profile.remove("finaiProvenance");
        }
        if (Set.of("get_financial_overview", "get_budgets", "get_spending_profile", "get_goals", "get_debts").contains(toolName)) {
            descriptor.put("sourceClosure", "finai-report-sources-v1");
        }
        envelope.put("evidence", descriptor);
        return envelope;
    }

    private Map<String, Object> readGoalList(UUID userId, GoalStatus status) {
        var list = goalService.getGoals(userId, status);
        Map<UUID, String> currencies = new HashMap<>();
        for (var goal : goalRepository.findAllByUserId(userId)) {
            if (goal.getCurrencyCode() != null) currencies.put(goal.getId(), goal.getCurrencyCode());
        }
        Map<String, Object> response = json.convertValue(list, new TypeReference<>() {});
        response.put("goals", list.getGoals().stream().map(goal -> {
            Map<String, Object> row = json.convertValue(goal, new TypeReference<>() {});
            String currency = currencies.get(goal.getId());
            if (currency != null) row.put("currencyCode", currency);
            return row;
        }).toList());
        return response;
    }

    private List<UUID> analyticsSourceIds(Map<?, ?> sources, String key) {
        if (!(sources.get(key) instanceof List<?> ids)) throw analyticsUnavailable();
        return ids.stream().map(value -> {
            try {
                return UUID.fromString(String.valueOf(value));
            } catch (IllegalArgumentException invalid) {
                throw analyticsUnavailable();
            }
        }).toList();
    }

    private void addReportSourceEvidence(UUID userId, String toolName, Map<String, Object> args, Object data,
                                         Map<String, Object> descriptor) {
        Set<UUID> accounts = new LinkedHashSet<>();
        Set<UUID> groups = new LinkedHashSet<>();
        Set<UUID> categories = new LinkedHashSet<>();
        if ("get_financial_overview".equals(toolName) && data instanceof Map<?, ?> overview) {
            if (overview.get("snapshot") instanceof
                    com.finance.finance.modules.analytics.service.FinancialSnapshotService.Snapshot snapshot) {
                for (var source : financialSnapshot.reportSources(userId, snapshot)) {
                    if (source.getAccountId() != null) accounts.add(source.getAccountId());
                    if (source.getGroupId() != null) groups.add(source.getGroupId());
                }
            }
            if (overview.containsKey("scenario")) {
                financialSnapshot.liquidVndWallets(userId).forEach(wallet -> accounts.add(wallet.id()));
            }
            if (overview.get("advisorBudgets") instanceof
                    com.finance.finance.modules.budget.dto.response.BudgetListResponse budgets) {
                var ids = budgets.getBudgets().stream().map(row -> row.getId()).toList();
                descriptor.put("reportBudgetIds", ids);
                for (var budget : budgetRepository.findAllById(ids)) {
                    addBudgetSources(userId, budget, accounts, groups);
                    for (var item : budget.getItems()) categories.add(item.getCategoryId());
                }
            }
            Map<?, ?> category = overview.get("categoryExpense") instanceof Map<?, ?> categoryData ? categoryData : Map.of();
            UUID categoryId = category.get("categoryId") instanceof UUID id ? id : null;
            if (categoryId != null) categories.add(categoryId);
            if (overview.containsKey("cashflow") || overview.containsKey("snapshot") || categoryId != null) {
                UUID account = uuid(args, "accountId", false);
                for (String periodKey : List.of("period", "comparisonPeriod")) {
                    if (overview.get(periodKey) instanceof Map<?, ?> period
                            && period.get("fromDate") instanceof LocalDate from && period.get("toDate") instanceof LocalDate to) {
                        addReportSources(userId, from, to, account, categoryId == null ? null : Set.of(categoryId), accounts, groups);
                    }
                }
            }
        }
        if ("get_financial_overview".equals(toolName) && data instanceof Map<?, ?> overview
                && overview.get("analysis") instanceof Map<?, ?> analysis) {
            addAnalysisEvidence(userId, analysis, descriptor, accounts, groups, categories);
        }
        if (("get_financial_overview".equals(toolName) && data instanceof Map<?, ?> overview && overview.containsKey("budgets"))
                || ("get_budgets".equals(toolName) && Boolean.TRUE.equals(args.get("summaryOnly")))) {
            budgetRepository.findCurrentMonthBudget(userId, LocalDate.now())
                    .ifPresent(budget -> {
                        descriptor.put("reportBudgetIds", List.of(budget.getId()));
                        addBudgetSources(userId, budget, accounts, groups);
                    });
        } else if ("get_budgets".equals(toolName) && data instanceof Map<?, ?> budgets
                && budgets.get("budgets") instanceof List<?> rows) {
            var ids = rows.stream().filter(Map.class::isInstance).map(Map.class::cast)
                    .map(row -> String.valueOf(row.get("id"))).map(UUID::fromString).collect(java.util.stream.Collectors.toSet());
            budgetRepository.findAllByUserId(userId).stream().filter(budget -> ids.contains(budget.getId()))
                    .forEach(budget -> addBudgetSources(userId, budget, accounts, groups));
        }
        for (UUID group : groups) groupService.getGroupDetail(group, userId);
        for (UUID account : accounts) ownedAccount(userId, account, "accountId");
        if (!accounts.isEmpty()) descriptor.put("reportAccountIds", accounts);
        if (!groups.isEmpty()) descriptor.put("reportGroupIds", groups);
        if (!categories.isEmpty()) descriptor.put("reportCategoryIds", categories);
    }

    /** Every resource the analysis section reads, so its receipt covers each of them. */
    @SuppressWarnings("unchecked")
    private void addAnalysisEvidence(UUID userId, Map<?, ?> analysis, Map<String, Object> descriptor,
                                     Set<UUID> accounts, Set<UUID> groups, Set<UUID> categories) {
        var history = (com.finance.finance.modules.analytics.service.FinancialAnalysisDataService.Window) analysis.get("history");
        LocalDate sourcesFrom = history.fromDate();
        LocalDate sourcesTo = history.toDate();
        for (Map<String, Object> row : (List<Map<String, Object>>) analysis.get("accounts")) accounts.add((UUID) row.get("id"));
        for (Map<String, Object> row : (List<Map<String, Object>>) analysis.get("categoryMonths")) {
            if (row.get("categoryId") instanceof UUID id) categories.add(id);
        }
        Set<Object> goals = new LinkedHashSet<>();
        for (Map<String, Object> row : (List<Map<String, Object>>) analysis.get("goals")) goals.add(row.get("id"));
        Set<Object> debts = new LinkedHashSet<>();
        for (Map<String, Object> row : (List<Map<String, Object>>) analysis.get("debts")) {
            debts.add(row.get("id"));
            if (row.get("accountId") instanceof UUID account) accounts.add(account);
        }
        Set<Object> schedules = new LinkedHashSet<>();
        for (Map<String, Object> row : (List<Map<String, Object>>) analysis.get("scheduleOccurrences")) {
            schedules.add(row.get("scheduleId"));
            if (row.get("categoryId") instanceof UUID category) categories.add(category);
            for (String key : List.of("accountId", "toAccountId")) if (row.get(key) instanceof UUID account) accounts.add(account);
        }
        Set<Object> budgets = new LinkedHashSet<>();
        if (descriptor.get("reportBudgetIds") instanceof Collection<?> known) budgets.addAll(known);
        if (analysis.get("budgets") instanceof com.finance.finance.modules.budget.dto.response.BudgetListResponse list) {
            var ids = list.getBudgets().stream().map(row -> row.getId()).toList();
            budgets.addAll(ids);
            for (var budget : budgetRepository.findAllById(ids)) {
                for (var item : budget.getItems()) categories.add(item.getCategoryId());
                if (budget.getStartDate().isBefore(sourcesFrom)) sourcesFrom = budget.getStartDate();
                if (budget.getEndDate().isAfter(sourcesTo)) sourcesTo = budget.getEndDate();
            }
        }
        // One report-source read over the history window widened to every budget window: a superset of
        // what a per-budget, per-category read would bind (that was one query per budget).
        addReportSources(userId, sourcesFrom, sourcesTo, null, null, accounts, groups);
        descriptor.put("reportGoalIds", List.copyOf(goals));
        descriptor.put("reportDebtIds", List.copyOf(debts));
        descriptor.put("reportBudgetIds", List.copyOf(budgets));
        descriptor.put("reportScheduleIds", List.copyOf(schedules));
    }

    private void addBudgetSources(UUID userId, com.finance.finance.modules.budget.entity.Budget budget,
                                  Set<UUID> accounts, Set<UUID> groups) {
        var categories = budget.getItems().stream().map(item -> item.getCategoryId()).collect(java.util.stream.Collectors.toSet());
        if (!categories.isEmpty()) {
            addReportSources(userId, budget.getStartDate(), budget.getEndDate(), null, categories, accounts, groups);
        }
    }

    private void addReportSources(UUID userId, LocalDate from, LocalDate to, UUID account, Set<UUID> categories,
                                  Set<UUID> accounts, Set<UUID> groups) {
        for (var source : transactionRepository.findFinAiReportSources(userId, from, to, account, categories != null)) {
            if (categories != null && !categories.contains(source.getCategoryId())) continue;
            if (source.getAccountId() != null) accounts.add(source.getAccountId());
            if (source.getGroupId() != null) groups.add(source.getGroupId());
        }
    }

    private Object readBudgets(UUID userId, Map<String, Object> args) {
        LocalDate from = date(args, "fromDate", null);
        LocalDate to = date(args, "toDate", null);
        Integer year = nullableInteger(args, "year", 2000, 2100);
        Integer month = nullableInteger(args, "month", 1, 12);
        var status = enumValue(args, "status", BudgetStatus.class, null);
        var type = enumValue(args, "periodType", BudgetPeriodType.class, null);
        String categoryName = string(args, "categoryName", null, 100);
        if ((from == null) != (to == null) || from != null && (to.isBefore(from) || year != null || month != null)) {
            throw schema("Provide one valid budget period or date window");
        }
        if (bool(args, "summaryOnly", false) && from == null && year == null && month == null
                && type == null && status == null && categoryName == null) {
            return budgetService.getBudgetsSummary(userId, "current");
        }
        var list = from == null ? budgetService.getBudgets(userId, status, type, year, month, true)
                : budgetService.getFinAiBudgetsInWindow(userId, status, type, from, to);
        var ids = list.getBudgets().stream().map(item -> item.getId()).toList();
        var stamps = new HashMap<UUID, BudgetRepository.VersionStamp>();
        if (!ids.isEmpty()) budgetRepository.findFinAiVersions(userId, ids).forEach(stamp -> stamps.put(stamp.getId(), stamp));
        var rows = list.getBudgets().stream().map(item -> {
            Map<String, Object> row = json.convertValue(item, new TypeReference<>() {});
            var stamp = stamps.get(item.getId());
            if (stamp != null && stamp.getVersion() != null) row.put("version", stamp.getVersion());
            if (stamp != null && stamp.getCurrencyCode() != null) row.put("currencyCode", stamp.getCurrencyCode());
            return row;
        }).toList();
        if (list.getBudgets().stream().anyMatch(budget -> budget.getCategoryLimits() == null
                || !Objects.equals(budget.getItemsCount(), budget.getCategoryLimits().size()))) {
            return Map.of("budgets", rows, "summary", list.getSummary());
        }
        LocalDate today = LocalDate.now();
        Set<UUID> matchingCategories = new HashSet<>();
        if (categoryName != null) {
            list.getBudgets().stream().flatMap(budget -> budget.getCategoryLimits().stream())
                    .filter(item -> normalize(item.name()).equals(normalize(categoryName)))
                    .map(com.finance.finance.modules.budget.dto.response.BudgetListResponse.CategoryLimit::categoryId)
                    .forEach(matchingCategories::add);
            if (matchingCategories.size() > 1) throw schema("Danh mục ngân sách trùng tên. Hãy xác định danh mục cụ thể.");
        }
        var items = list.getBudgets().stream().flatMap(budget -> {
            var stamp = stamps.get(budget.getId());
            String currency = stamp != null && stamp.getCurrencyCode() != null ? stamp.getCurrencyCode() : "VND";
            boolean effective = !today.isBefore(budget.getStartDate()) && !today.isAfter(budget.getEndDate());
            return budget.getCategoryLimits().stream()
                    .filter(item -> categoryName == null || matchingCategories.contains(item.categoryId()))
                    .map(item -> Map.<String, Object>ofEntries(
                    Map.entry("id", item.id()), Map.entry("name", item.name()),
                    Map.entry("startDate", budget.getStartDate()), Map.entry("endDate", budget.getEndDate()),
                    Map.entry("periodType", budget.getPeriodType()), Map.entry("effective", effective),
                    Map.entry("totalAmount", item.totalAmount()), Map.entry("spentAmount", item.spentAmount()),
                    Map.entry("remaining", item.remaining()), Map.entry("status", item.alertLevel()),
                    Map.entry("currencyCode", currency)));
        }).toList();
        return Map.of("budgets", rows, "summary", list.getSummary(), "budgetItems",
                Map.of("items", items, "budgetItemCount", items.size(), "activeBudgetItemCount",
                        items.stream().filter(item -> Boolean.TRUE.equals(item.get("effective"))).count()));
    }

    private Object readGroups(UUID userId, Map<String, Object> args) {
        if (!bool(args, "countOnly", false)) return groupService.getGroups(page(args, "createdAt"), userId);
        // The receipt must cover every group that contributes to the count.
        var sort = Sort.by("createdAt", "id");
        var first = groupService.getGroups(PageRequest.of(0, 50, sort), userId);
        long total = first.getTotalElements();
        if (total > 60) throw schema("The full group count exceeds the verified read limit");
        var rows = new ArrayList<>(first.getContent());
        if (first.hasNext()) {
            var second = groupService.getGroups(PageRequest.of(1, 50, sort), userId);
            if (second.getTotalElements() != total) throw conflict("Danh sách nhóm đã thay đổi trong lúc đọc");
            rows.addAll(second.getContent());
        }
        if (rows.stream().map(row -> row.getId()).distinct().count() != total || rows.size() != total) {
            throw conflict("Danh sách nhóm đã thay đổi trong lúc đọc");
        }
        return Map.of("content", rows, "totalElements", total);
    }

    private Map<String, Object> readOwnChildWallet(UUID userId, Map<String, Object> args, ChildWallet wallet) {
        LocalDate from = date(args, "fromDate", null);
        LocalDate to = date(args, "toDate", null);
        if ((from == null) != (to == null) || (from != null && to.isBefore(from))) {
            throw schema("fromDate and toDate must form a valid date range");
        }

        if (wallet == null) return Map.of("hasChildWallet", false);
        if (from == null) return Map.of("hasChildWallet", true, "balance", wallet.getBalance(),
                "walletId", wallet.getId(), "groupId", wallet.getGroupId());

        ZoneId requestZone = readZone(args);
        Instant fromInclusive = from.atStartOfDay(requestZone).toInstant();
        Instant toExclusive = to.plusDays(1).atStartOfDay(requestZone).toInstant();
        return childWalletRepository.findAllowanceSummary(userId, wallet.getId(), fromInclusive, toExclusive)
                .map(summary -> Map.<String, Object>of("hasChildWallet", true, "balance", summary.getBalance(),
                        "allowanceReceived", summary.getAllowanceReceived(), "period", Map.of("fromDate", from, "toDate", to)))
                .orElseGet(() -> Map.of("hasChildWallet", false));
    }

    private ZoneId readZone(Map<String, Object> args) {
        try {
            return ZoneId.of(string(args, "timezone", "Asia/Ho_Chi_Minh", 64));
        } catch (DateTimeException exception) {
            throw schema("timezone must be a valid time zone");
        }
    }

    private Map<String, Object> spendingProfile(UUID userId, ChildWallet wallet) {
        if (wallet != null) {
            ZoneId zone = readZone(Map.of());
            LocalDate today = LocalDate.now(zone);
            return childCashflow(wallet, today.withDayOfMonth(1), today, zone, null, "day");
        }
        Object profile = analyticsClient.get("/api/behavior/profile", userId, Map.of("finai_provenance", true));
        if (!(profile instanceof Map<?, ?> data) || data.get("status") == null || "ERROR".equals(data.get("status"))
                || !(data.get("finaiProvenance") instanceof Map<?, ?>)) {
            throw analyticsUnavailable();
        }
        Map<String, Object> result = new LinkedHashMap<>();
        for (String field : List.of("status", "summary", "rule_50_30_20", "top_categories", "metrics", "findings", "finaiProvenance")) {
            if (data.containsKey(field)) result.put(field, data.get(field));
        }
        return result;
    }

    private BusinessException analyticsUnavailable() {
        return new BusinessException("Chưa thể lấy dữ liệu phân tích chi tiêu.",
                "AI_PROVIDER_UNAVAILABLE", HttpStatus.SERVICE_UNAVAILABLE);
    }

    private Object readTransactions(UUID userId, Map<String, Object> args, ChildWallet wallet) {
        TransactionFilter filter = TransactionFilter.builder()
                .fromDate(date(args, "fromDate", null)).toDate(date(args, "toDate", null))
                .accountId(uuid(args, "accountId", false)).categoryId(uuid(args, "categoryId", false))
                .transactionType(enumValue(args, "transactionType", TransactionType.class, null))
                .minAmount(decimal(args, "minAmount", null)).maxAmount(decimal(args, "maxAmount", null))
                .search(string(args, "search", null, 200))
                .page(integer(args, "page", 1, 1, 100000))
                .pageSize(integer(args, "pageSize", 20, 1, 50)).build();
        if (filter.getFromDate() != null && filter.getToDate() != null && filter.getToDate().isBefore(filter.getFromDate()))
            throw schema("toDate must not be before fromDate");
        log.info("FinAI READ get_transactions range={}..{}, type={}, page={}, pageSize={}",
                filter.getFromDate(), filter.getToDate(), filter.getTransactionType(), filter.getPage(), filter.getPageSize());
        if (wallet != null) {
            ZoneId zone = readZone(args);
            LocalDate to = Objects.requireNonNullElse(filter.getToDate(), LocalDate.now(zone));
            LocalDate from = Objects.requireNonNullElse(filter.getFromDate(), to.minusDays(29));
            validateChildPeriod(from, to);
            var report = childWalletLedger.read(wallet.getId(), from, to, zone, filter, "day");
            Map<String, Object> transactions = Map.of("content", report.content(), "totalElements", report.totalElements(),
                    "page", filter.getPage(), "pageSize", filter.getPageSize());
            return Map.of("source", "CHILD_WALLET", "period", Map.of("fromDate", from, "toDate", to),
                    "transactions", transactions, "content", report.content(), "totalElements", report.totalElements(),
                    "analysis", Map.of("summary", report.summary(), "byCategory", report.byCategory()));
        }
        Object transactions = transactionService.listTransactions(userId, filter);
        if (filter.getFromDate() != null && filter.getToDate() != null && filter.getCategoryId() == null
                && filter.getTransactionType() == null && filter.getMinAmount() == null
                && filter.getMaxAmount() == null && filter.getSearch() == null) {
            Object analysis = transactionService.getTransactionSummary(userId, filter.getFromDate(),
                    filter.getToDate(), "day", filter.getAccountId());
            return Map.of("transactions", transactions, "analysis", analysis);
        }
        return transactions;
    }

    private Object readAccounts(UUID userId, Map<String, Object> args, ChildWallet wallet) {
        boolean summaryOnly = bool(args, "summaryOnly", false);
        AccountType type = enumValue(args, "accountType", AccountType.class, null);
        if (wallet == null) {
            return summaryOnly ? accountService.getAccountsSummary(userId, "VND")
                    : accountService.getAccounts(userId, bool(args, "includeInactive", false), type, "VND");
        }
        boolean matches = type == null || type == AccountType.CASH;
        BigDecimal balance = matches ? wallet.getBalance() : BigDecimal.ZERO;
        if (summaryOnly) {
            return AccountSummaryResponse.builder()
                    .summary(AccountSummaryResponse.Summary.builder()
                            .totalAssets(balance).totalLiabilities(BigDecimal.ZERO).netWorth(balance).currencyCode("VND").build())
                    .byType(matches ? List.of(AccountSummaryResponse.ByType.builder()
                            .accountType(AccountType.CASH).count(1).totalBalance(balance).percentage(100.0).build()) : List.of())
                    .build();
        }
        return AccountListResponse.builder()
                .accounts(matches ? List.of(AccountResponse.builder().id(wallet.getId()).name("Ví bé " + wallet.getChildName())
                        .accountType(AccountType.CASH).currencyCode("VND").balance(balance)
                        .displayBalance(formatVndDisplay(balance)).build()) : List.of())
                .summary(AccountListResponse.AccountSummary.builder()
                        .totalAssets(balance).totalLiabilities(BigDecimal.ZERO).netWorth(balance).currencyCode("VND").build())
                .build();
    }

    private void validateChildPeriod(LocalDate from, LocalDate to) {
        if (to.isBefore(from)) throw schema("toDate must not be before fromDate");
        if (java.time.temporal.ChronoUnit.DAYS.between(from, to) > 3660) throw schema("date range is too large");
    }

    private Map<String, Object> childCashflow(ChildWallet wallet, LocalDate from, LocalDate to, ZoneId zone,
                                               UUID accountId, String groupBy) {
        var report = childWalletLedger.read(wallet.getId(), from, to, zone,
                TransactionFilter.builder().accountId(accountId).build(), groupBy);
        return Map.of("source", "CHILD_WALLET", "period", Map.of("fromDate", from, "toDate", to),
                "summary", report.summary(), "byCategory", report.byCategory(), "byPeriod", report.byPeriod(),
                "recentExpenses", report.recentExpenses(), "recentWalletOutflows", report.recentWalletOutflows());
    }

    private String formatVndDisplay(BigDecimal amount) {
        if (amount == null) return "0 ₫";
        return String.format("%,d ₫", amount.longValue());
    }

    private Object readOverview(UUID userId, Map<String, Object> args, ChildWallet child) {
        ZoneId zone = readZone(args);
        LocalDate to = date(args, "toDate", LocalDate.now(zone));
        LocalDate from = date(args, "fromDate", to.withDayOfMonth(1));
        if (to.isBefore(from)) throw schema("toDate must not be before fromDate");
        if (java.time.temporal.ChronoUnit.DAYS.between(from, to) > 3660) throw schema("date range is too large");
        String groupBy = string(args, "groupBy", "day", 10);
        if (!Set.of("day", "week", "month", "year").contains(groupBy)) throw schema("groupBy is unsupported");
        UUID accountId = uuid(args, "accountId", false);
        Set<String> sections = stringSet(args, "sections", Set.of("cashflow"),
                Set.of("cashflow", "accounts", "budgets", "goals", "debts", "snapshot", "analysis"), 7);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("period", Map.of("fromDate", from, "toDate", to));
        BigDecimal scenarioExpense = decimal(args, "scenarioExpenseVnd", null);
        if (scenarioExpense != null && (!sections.contains("snapshot") || scenarioExpense.signum() <= 0
                || scenarioExpense.stripTrailingZeros().scale() > 0
                || scenarioExpense.compareTo(new BigDecimal("100000000000000")) > 0)) {
            throw schema("scenarioExpenseVnd requires snapshot and a positive whole VND amount");
        }
        String categoryName = string(args, "categoryName", null, 200);
        LocalDate comparisonFrom = date(args, "comparisonFromDate", null);
        LocalDate comparisonTo = date(args, "comparisonToDate", null);
        // Analysis is the principal's own unfiltered finances over its own windows; checked before any read.
        if (sections.contains("analysis") && (child != null || accountId != null || categoryName != null
                || comparisonFrom != null || comparisonTo != null)) {
            throw schema("analysis is only available for unfiltered personal finances");
        }
        if ((comparisonFrom == null) != (comparisonTo == null))
            throw schema("comparisonFromDate and comparisonToDate must be provided together");
        if (comparisonFrom != null) {
            if (comparisonTo.isBefore(comparisonFrom)) throw schema("comparisonToDate must not be before comparisonFromDate");
            if (java.time.temporal.ChronoUnit.DAYS.between(comparisonFrom, comparisonTo) > 3660)
                throw schema("comparison date range is too large");
            result.put("comparisonPeriod", Map.of("fromDate", comparisonFrom, "toDate", comparisonTo));
        }
        if (categoryName != null) {
            if (child != null) throw schema("categoryName is only supported for personal accounts");
            return readCategoryExpense(userId, accountId, categoryName, from, to, comparisonFrom, comparisonTo, result);
        }
        if (sections.contains("snapshot")) {
            if (child != null || accountId != null) throw schema("snapshot is only available for unfiltered personal finances");
            var snapshot = financialSnapshot.forAdvisor(userId, zone, Instant.now(), from, to,
                    comparisonFrom, comparisonTo);
            result.put("snapshot", snapshot);
            if (scenarioExpense != null) {
                result.put("scenario", financialSnapshot.simulate(financialSnapshot.liquidVndWallets(userId), scenarioExpense));
            }
            if (sections.contains("budgets")) {
                var today = snapshot.cashflow().get("currentMonth").window().toDate();
                result.put("advisorBudgets", budgetService.getFinAiBudgetsInWindow(userId, null, null, today, today));
            }
        }
        if (sections.contains("analysis")) {
            result.put("analysis", readAnalysis(userId, LocalDate.now(zone)));
        }
        // Snapshot and analysis carry their own windows: the period cashflow is read only when asked.
        if (!Set.of("snapshot", "analysis").containsAll(sections) || comparisonFrom != null)
            result.put("cashflow", child == null ? transactionService.getTransactionSummary(userId, from, to, groupBy, accountId)
                : childCashflow(child, from, to, zone, accountId, groupBy));
        if (comparisonFrom != null) {
            result.put("comparisonCashflow", child == null ? transactionService.getTransactionSummary(
                    userId, comparisonFrom, comparisonTo, groupBy, accountId)
                    : childCashflow(child, comparisonFrom, comparisonTo, zone, accountId, groupBy));
        }
        if (sections.contains("accounts")) result.put("accounts", readAccounts(userId, Map.of("summaryOnly", true), child));
        if (sections.contains("budgets") && !sections.contains("snapshot"))
            result.put("budgets", budgetService.getBudgetsSummary(userId, "current"));
        if (sections.contains("goals")) result.put("goals", goalService.getGoalsSummary(userId));
        if (sections.contains("debts")) result.put("debts", debtService.getSummary(userId));
        return result;
    }

    /**
     * Analysis inputs (Phase 2): FinancialAnalysisDataService, plus the debt calendar this executor
     * already builds for get_debts and the budgets BudgetService evaluates for the history window.
     */
    private Map<String, Object> readAnalysis(UUID userId, LocalDate today) {
        var analysis = new LinkedHashMap<>(financialAnalysis.read(userId, today));
        var history = (com.finance.finance.modules.analytics.service.FinancialAnalysisDataService.Window) analysis.get("history");
        var horizon = (com.finance.finance.modules.analytics.service.FinancialAnalysisDataService.Window) analysis.get("horizon");
        // Installments from 90 days back, so an unpaid past one shows as OVERDUE.
        analysis.put("debtOccurrences", debtCalendarOccurrences(debtService.getDebts(userId, null, null).getDebts(),
                today.minusDays(90), horizon.toDate()));
        analysis.put("budgets", budgetService.getFinAiBudgetsInWindow(userId, null, null, history.fromDate(), today));
        return analysis;
    }

    private Map<String, Object> readCategoryExpense(UUID userId, UUID accountId, String categoryName,
                                                    LocalDate from, LocalDate to, LocalDate comparisonFrom,
                                                    LocalDate comparisonTo, Map<String, Object> result) {
        List<Category> categories = categoryRepository.findByUserIdOrSystemAndKind(userId, CategoryKind.EXPENSE);
        List<Category> matches = categories.stream()
                .filter(category -> category.getName().equalsIgnoreCase(categoryName)).toList();
        if (matches.isEmpty()) {
            String normalized = normalize(categoryName);
            matches = categories.stream()
                    .filter(category -> !normalized.isEmpty() && normalize(category.getName()).equals(normalized)).toList();
        }
        if (matches.size() != 1) {
            result.put("categoryExpense", Map.of("status", matches.isEmpty() ? "NOT_FOUND" : "AMBIGUOUS"));
            return result;
        }

        Category category = matches.getFirst();
        result.put("categoryExpense", Map.of("status", "FOUND", "categoryId", category.getId(),
                "categoryName", category.getName(), "transactionType", TransactionType.EXPENSE,
                "amount", transactionService.getCategoryExpense(userId, from, to, accountId, category.getId())));
        if (comparisonFrom != null) {
            result.put("comparisonCategoryExpense",
                    transactionService.getCategoryExpense(userId, comparisonFrom, comparisonTo, accountId, category.getId()));
        }
        return result;
    }

    private Object readGroupFinances(UUID userId, Map<String, Object> args,
                                     com.finance.finance.modules.group.dto.response.GroupDetailResponse group) {
        UUID groupId = uuid(args, "groupId", true);
        String section = string(args, "section", null, 30);
        var pageable = page(args, "createdAt");
        return switch (section) {
            case "overview" -> {
                int year = integer(args, "year", LocalDate.now().getYear(), 2000, 2100);
                int month = integer(args, "month", LocalDate.now().getMonthValue(), 1, 12);
                Map<String, Object> result = new LinkedHashMap<>();
                result.put("group", group);
                result.put("balances", groupExpenseService.getBalances(groupId, userId));
                result.put("monthlyStatistics", groupFundService.getMonthlyStatistics(groupId, year, month, userId));
                result.put("financeConfig", groupFinanceConfigService.get(groupId, userId));
                result.put("activeContributionPeriod", contributionPeriodService.getActive(groupId, userId));
                yield result;
            }
            case "expenses" -> groupExpenseService.getExpenses(groupId, pageable, userId);
            case "members" -> groupService.getMembers(groupId, userId).stream().map(member -> {
                Map<String, Object> safe = new LinkedHashMap<>();
                safe.put("userId", member.getUserId());
                safe.put("role", member.getRole());
                safe.put("childProfile", member.isChildProfile());
                if (member.getUser() != null) {
                    var u = member.getUser();
                    String displayName = u.getDisplayName() != null && !u.getDisplayName().isBlank() ? u.getDisplayName() : null;
                    String fullName = u.getFullName() != null && !u.getFullName().isBlank() ? u.getFullName() : null;
                    String resolvedName = displayName != null ? displayName : (fullName != null ? fullName : u.getEmail());
                    safe.put("name", resolvedName);
                    if (fullName != null) safe.put("fullName", fullName);
                }
                return safe;
            }).toList();
            case "balances" -> groupExpenseService.getBalances(groupId, userId);
            case "fund" -> Map.of("fund", groupFundService.getFund(groupId, userId),
                    "contributions", groupFundService.getContributions(groupId, userId));
            case "settlements" -> groupSettlementService.getSettlements(groupId,
                    string(args, "status", null, 30), pageable, userId);
            case "contribution_periods" -> contributionPeriodService.list(groupId, pageable, userId);
            case "reimbursements" -> fundReimbursementService.list(groupId, pageable, userId);
            case "child_wallets" -> childWalletsForModel(childWalletService.getWallets(groupId, pageable, userId));
            default -> throw schema("section is unsupported");
        };
    }

    /** Child wallets as FinAI may use them: no date of birth, login name, avatar or account links. */
    private static Map<String, Object> childWalletsForModel(
            org.springframework.data.domain.Page<com.finance.finance.modules.group.dto.response.ChildWalletResponse> page) {
        List<Map<String, Object>> rows = page.getContent().stream().map(wallet -> {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("id", wallet.getId());
            row.put("childName", wallet.getChildName());
            row.put("access", wallet.getAccess());
            if (com.finance.finance.modules.group.service.ChildWalletAccess.ACCESS_DEPOSIT_ONLY.equals(wallet.getAccess())) {
                // A depositor learns which wallets it can top up, nothing about their money.
                row.put("currency", wallet.getCurrency());
                return row;
            }
            row.put("age", wallet.getAge());
            row.put("currency", wallet.getCurrency());
            row.put("balance", wallet.getBalance());
            row.put("weeklyAllowance", wallet.getWeeklyAllowance());
            row.put("nextAllowanceDate", wallet.getNextAllowanceDate());
            row.put("spendLimitDaily", wallet.getSpendLimitDaily());
            row.put("spendLimitWeekly", wallet.getSpendLimitWeekly());
            row.put("requireApprovalAbove", wallet.getRequireApprovalAbove());
            row.put("privacyLevel", wallet.getPrivacyLevel());
            row.put("pendingRequestCount", wallet.getStats() == null ? null : wallet.getStats().getPendingRequestCount());
            return row;
        }).toList();
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("content", rows);
        result.put("totalElements", page.getTotalElements());
        result.put("number", page.getNumber());
        result.put("size", page.getSize());
        return result;
    }

    private Object readSchedules(UUID userId, Map<String, Object> args) {
        LocalDate from = date(args, "fromDate", null);
        LocalDate to = date(args, "toDate", null);
        if ((from == null) != (to == null)) throw schema("fromDate and toDate must be provided together");
        if (from != null) {
            if (to.isBefore(from)) throw schema("toDate must not be before fromDate");
            if (java.time.temporal.ChronoUnit.DAYS.between(from, to) > 366)
                throw schema("schedule date range is too large");
            var result = scheduleService.getUpcomingSchedules(userId, from, to, page(args, "nextOccurrenceDate"));
            return Map.of("period", Map.of("fromDate", from, "toDate", to),
                    "content", result.getContent(), "totalElements", result.getTotalElements(),
                    "number", result.getNumber(), "size", result.getSize(),
                    "countSource", "ACTIVE_SCHEDULES_FOR_PERIOD");
        }
        return scheduleService.getSchedules(userId, string(args, "status", null, 30),
                string(args, "scheduleType", null, 30), string(args, "search", null, 200), page(args, "createdAt"));
    }

    private Object readDebts(UUID userId, Map<String, Object> args) {
        LocalDate from = date(args, "fromDate", null);
        LocalDate to = date(args, "toDate", null);
        if ((from == null) != (to == null)) throw schema("fromDate and toDate must be provided together");
        if (from != null) {
            if (to.isBefore(from)) throw schema("toDate must not be before fromDate");
            if (java.time.temporal.ChronoUnit.DAYS.between(from, to) > 366)
                throw schema("debt calendar date range is too large");
        }
        if (bool(args, "summaryOnly", false) && from == null
                && args.get("debtType") == null && args.get("status") == null) return debtService.getSummary(userId);

        DebtListResponse response = debtService.getDebts(userId,
                enumValue(args, "debtType", DebtType.class, null),
                enumValue(args, "status", DebtStatus.class, null));
        if (from == null) {
            Map<UUID, String> currencies = new HashMap<>();
            for (var debt : debtRepository.findAllByUserId(userId)) {
                if (debt.getCurrencyCode() != null) currencies.put(debt.getId(), debt.getCurrencyCode());
            }
            Map<String, Object> result = json.convertValue(response, new TypeReference<>() {});
            result.put("debts", response.getDebts().stream().map(debt -> {
                Map<String, Object> row = json.convertValue(debt, new TypeReference<>() {});
                String currency = currencies.get(debt.getId());
                if (currency != null) row.put("currencyCode", currency);
                return row;
            }).toList());
            return result;
        }

        List<Map<String, Object>> occurrences = debtCalendarOccurrences(response.getDebts(), from, to);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("period", Map.of("fromDate", from, "toDate", to));
        result.put("debts", response.getDebts());
        result.put("summary", response.getSummary());
        result.put("calendarOccurrences", occurrences);
        result.put("calendarOccurrenceCount", occurrences.size());
        // Paid installments stay on the calendar, but only the open ones are still due.
        var open = occurrences.stream().filter(item -> !"PAID".equals(item.get("status"))).toList();
        result.put("dueOccurrenceCount", open.size());
        result.put("paidOccurrenceCount", occurrences.size() - open.size());
        result.put("dueAmountTotal", open.stream().map(item -> (BigDecimal) item.get("amount"))
                .filter(java.util.Objects::nonNull).reduce(BigDecimal.ZERO, BigDecimal::add));
        return result;
    }

    /** Mirrors the debt events rendered by the web/mobile financial calendar. */
    private List<Map<String, Object>> debtCalendarOccurrences(
            List<DebtListResponse.DebtSummaryItem> debts, LocalDate from, LocalDate to) {
        List<Map<String, Object>> result = new ArrayList<>();
        for (DebtListResponse.DebtSummaryItem debt : debts) {
            PaymentFrequency frequency = debt.getPaymentFrequency() == null
                    ? PaymentFrequency.ONE_TIME : debt.getPaymentFrequency();
            boolean periodic = frequency != PaymentFrequency.ONE_TIME;
            BigDecimal amount = firstAmount(debt.getMonthlyPayment(), debt.getPaymentAmount(),
                    debt.getNextPaymentAmount(), debt.getRemaining(), debt.getPrincipalAmount());
            LocalDate firstDate = periodic
                    ? firstDate(debt.getNextPaymentDate(), debt.getStartDate(), debt.getDueDate())
                    : firstDate(debt.getDueDate(), debt.getNextPaymentDate(), debt.getStartDate());
            if (firstDate == null) continue;

            if (!periodic) {
                if (!firstDate.isBefore(from) && !firstDate.isAfter(to))
                    result.add(debtOccurrence(debt, firstDate, amount, 1));
                continue;
            }

            int maxPeriods = 60;
            BigDecimal basis = debt.getPrincipalAmount() != null ? debt.getPrincipalAmount() : debt.getRemaining();
            if (amount.signum() > 0 && basis != null) {
                maxPeriods = Math.max(1, basis.divide(amount, 0, java.math.RoundingMode.HALF_UP).intValue());
            }
            LocalDate occurrenceDate = firstDate;
            for (int index = 0; index < maxPeriods; index++) {
                if (debt.getDueDate() != null && occurrenceDate.isAfter(debt.getDueDate())) break;
                if (occurrenceDate.isAfter(to)) break;
                if (!occurrenceDate.isBefore(from))
                    result.add(debtOccurrence(debt, occurrenceDate, amount, index + 1));
                occurrenceDate = advance(occurrenceDate, frequency);
                if (debt.getDueDate() == null && index + 1 >= 12) break;
            }
        }
        result.sort(Comparator.comparing(item -> LocalDate.parse(String.valueOf(item.get("dueDate")))));
        return result;
    }

    private Map<String, Object> debtOccurrence(DebtListResponse.DebtSummaryItem debt,
                                                LocalDate dueDate, BigDecimal amount, int occurrenceNumber) {
        // An installment is paid when the whole debt is paid off, or when it falls before
        // the next payment the debt still expects; an open one past today is overdue.
        boolean paid = debt.getStatus() == DebtStatus.PAID_OFF
                || (debt.getNextPaymentDate() != null && dueDate.isBefore(debt.getNextPaymentDate()));
        String occurrenceStatus = paid ? "PAID"
                : dueDate.isBefore(LocalDate.now(java.time.ZoneId.of("Asia/Ho_Chi_Minh"))) ? "OVERDUE" : "DUE";
        boolean collection = debt.getDebtType() == DebtType.LENDING;
        String partner = collection ? debt.getDebtorName() : debt.getCreditorName();
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("source", "DEBT");
        item.put("debtId", debt.getId());
        item.put("debtType", debt.getDebtType());
        item.put("title", (collection ? "Thu nợ" : "Trả nợ") + ": "
                + (partner == null || partner.isBlank() ? "Khoản nợ" : partner));
        item.put("dueDate", dueDate);
        item.put("amount", amount);
        item.put("direction", collection ? "INCOME" : "EXPENSE");
        item.put("status", occurrenceStatus);
        item.put("debtStatus", debt.getStatus());
        item.put("occurrenceNumber", occurrenceNumber);
        return item;
    }

    private LocalDate advance(LocalDate date, PaymentFrequency frequency) {
        return switch (frequency) {
            case WEEKLY -> date.plusWeeks(1);
            case BIWEEKLY -> date.plusWeeks(2);
            case MONTHLY -> date.plusMonths(1);
            case QUARTERLY -> date.plusMonths(3);
            case YEARLY -> date.plusYears(1);
            case ONE_TIME -> date;
        };
    }

    private LocalDate firstDate(LocalDate... dates) {
        for (LocalDate value : dates) if (value != null) return value;
        return null;
    }

    private BigDecimal firstAmount(BigDecimal... amounts) {
        for (BigDecimal value : amounts) if (value != null && value.signum() > 0) return value;
        return BigDecimal.ZERO;
    }

    private PageRequest page(Map<String, Object> args, String sortField) {
        int number = integer(args, "page", 1, 1, 100000) - 1;
        int size = integer(args, "pageSize", 20, 1, 50);
        return PageRequest.of(number, size, Sort.by(Sort.Direction.DESC, sortField));
    }

    public PreparedAction prepareWrite(UUID userId, String toolName, Map<String, Object> args) {
        registry.validate(toolName, args, FinAiToolMode.WRITE);
        return switch (toolName) {
            case "create_transaction" -> prepareTransaction(userId, args);
            case "create_budget" -> prepareBudget(userId, args);
            case "create_goal" -> prepareGoal(userId, args);
            case "contribute_to_goal" -> prepareGoalContribution(userId, args);
            case "create_debt" -> prepareDebt(userId, args);
            case "record_debt_payment" -> prepareDebtPayment(userId, args);
            case "update_budget" -> prepareBudgetUpdate(userId, args);
            case "create_schedule" -> prepareSchedule(userId, args);
            case "update_schedule" -> prepareScheduleUpdate(userId, args);
            case "create_account" -> prepareAccount(args);
            case "create_group_transaction" -> prepareGroupExpense(userId, args);
            case "contribute_group_fund" -> prepareGroupFundContribution(userId, args);
            case "create_child_spend" -> prepareChildSpend(userId, args);
            case "deposit_child_wallet" -> prepareChildDeposit(userId, args);
            default -> throw notAllowed();
        };
    }

    public Object executeBudgetProposal(UUID userId, Map<String, Object> args, UUID expectedBudgetId) {
        prepareWrite(userId, "create_budget", args);
        return budgetService.createOrMergeBudget(userId, budgetRequest(userId, args), true, expectedBudgetId);
    }

    public Object executeMonthlyBudgetProposal(UUID userId, Map<String, Object> args, String expectedRevision) {
        registry.validate("create_budget", args, FinAiToolMode.WRITE);
        var request = budgetRequest(userId, args);
        if (request.getPeriodType() != BudgetPeriodType.MONTHLY) throw schema("Expected a monthly budget");
        return budgetService.applyMonthlyAllocation(userId, request, allocationOperation(args), expectedRevision);
    }

    private BudgetService.AllocationOperation allocationOperation(Map<String, Object> args) {
        return enumValue(args, "allocationOperation", BudgetService.AllocationOperation.class, BudgetService.AllocationOperation.ADD);
    }

    public Object executeWrite(UUID userId, String toolName, Map<String, Object> args) {
        prepareWrite(userId, toolName, args); // full ownership and stale-condition revalidation
        return switch (toolName) {
            case "create_transaction" -> {
                requirePersonalAccount(userId);
                yield transactionService.createTransaction(userId, transactionRequest(userId, args));
            }
            case "create_budget" -> budgetService.createOrMergeBudget(userId, budgetRequest(userId, args));
            case "create_goal" -> goalService.createGoal(userId, goalRequest(userId, args));
            case "contribute_to_goal" -> goalService.contribute(userId, uuid(args, "goalId", true), contributionRequest(userId, args));
            case "create_debt" -> debtService.createDebt(userId, debtRequest(userId, args));
            case "record_debt_payment" -> debtService.recordPayment(userId, uuid(args, "debtId", true), debtPaymentRequest(userId, args));
            case "update_budget" -> budgetService.updateBudget(userId, uuid(args, "budgetId", true), budgetUpdateRequest(args));
            case "create_schedule" -> scheduleService.createSchedule(scheduleRequest(userId, args), userId);
            case "update_schedule" -> scheduleService.updateSchedule(longValue(args, "scheduleId", true), scheduleUpdateRequest(args), userId);
            case "create_account" -> accountService.createAccount(userId, accountRequest(args));
            case "create_group_transaction" -> groupExpenseService.createExpense(uuid(args, "groupId", true), groupExpenseRequest(userId, args), userId);
            case "contribute_group_fund" -> groupFundService.contribute(uuid(args, "groupId", true), groupFundContributionRequest(userId, args), userId);
            case "create_child_spend" -> {
                UUID groupId = uuid(args, "groupId", true);
                UUID walletId = uuid(args, "walletId", true);
                requireChildTarget(userId, groupId, walletId);
                yield childManagementService.createDirectChildSpend(groupId, walletId, childSpendRequest(userId, args), userId);
            }
            case "deposit_child_wallet" -> {
                requirePersonalAccount(userId);
                yield childWalletService.deposit(uuid(args, "groupId", true), uuid(args, "walletId", true),
                        childDepositRequest(userId, args), userId);
            }
            default -> throw notAllowed();
        };
    }

    private PreparedAction prepareTransaction(UUID userId, Map<String, Object> args) {
        requirePersonalAccount(userId);
        CreateTransactionRequest request = transactionRequest(userId, args);
        validateBean(request);
        Account source = accountRepository.findByIdAndUserId(request.getAccountId(), userId)
                .orElseThrow(() -> forbiddenResource("accountId"));
        Account destination = null;
        Category category = null;
        if (request.getTransactionType() == TransactionType.TRANSFER) {
            if (request.getToAccountId() == null || request.getToAccountId().equals(request.getAccountId()))
                throw schema("A distinct toAccountId is required for TRANSFER");
            destination = accountRepository.findByIdAndUserId(request.getToAccountId(), userId)
                    .orElseThrow(() -> forbiddenResource("toAccountId"));
            if (request.getCategoryId() != null) throw schema("categoryId must be absent for TRANSFER");
        } else {
            if (request.getCategoryId() == null) throw schema("categoryId is required for income/expense");
            category = categoryRepository.findByIdAndUserIdOrSystem(request.getCategoryId(), userId)
                    .orElseThrow(() -> forbiddenResource("categoryId"));
        }
        if (request.getTransactionDate().isAfter(LocalDate.now())) throw schema("transactionDate cannot be in the future");
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("type", request.getTransactionType().name());
        preview.put("transactionType", request.getTransactionType().name());
        preview.put("amount", request.getAmount());
        preview.put("currency", request.getCurrencyCode());
        preview.put("currencyCode", request.getCurrencyCode());
        preview.put("accountId", request.getAccountId().toString());
        preview.put("account", source.getName());
        preview.put("accountName", source.getName());
        if (destination != null) {
            preview.put("toAccountId", request.getToAccountId().toString());
            preview.put("toAccount", destination.getName());
            preview.put("toAccountName", destination.getName());
        }
        if (category != null) {
            preview.put("categoryId", request.getCategoryId().toString());
            preview.put("category", category.getName());
            preview.put("categoryName", category.getName());
        }
        preview.put("date", request.getTransactionDate().toString());
        preview.put("transactionDate", request.getTransactionDate().toString());
        preview.put("description", request.getDescription());
        preview.put("note", request.getNote() != null ? request.getNote() : request.getDescription());
        return new PreparedAction("Tạo giao dịch " + request.getTransactionType().name().toLowerCase(Locale.ROOT),
                request.getAmount().toPlainString() + " " + request.getCurrencyCode() + " · " + source.getName(), preview);
    }

    private PreparedAction prepareBudget(UUID userId, Map<String, Object> args) {
        CreateBudgetRequest request = budgetRequest(userId, args);
        validateBean(request);
        if (request.getEndDate().isBefore(request.getStartDate())) throw schema("endDate must not be before startDate");
        BigDecimal sum = BigDecimal.ZERO;
        List<Map<String, Object>> itemPreview = new ArrayList<>();
        Set<UUID> seen = new HashSet<>();
        for (CreateBudgetRequest.BudgetItemRequest item : request.getItems()) {
            if (!seen.add(item.getCategoryId())) throw schema("Duplicate category in budget");
            Category category = categoryRepository.findByIdAndUserIdOrSystem(item.getCategoryId(), userId)
                    .orElseThrow(() -> forbiddenResource("items.categoryId"));
            sum = sum.add(item.getAmount());
            itemPreview.add(Map.of("categoryId", category.getId(), "category", category.getName(), "amount", item.getAmount()));
        }
        if (sum.compareTo(request.getTotalAmount()) != 0) throw schema("Sum of item amounts must equal totalAmount");
        if (request.getPeriodType() == BudgetPeriodType.MONTHLY) {
            var operation = allocationOperation(args);
            var plan = budgetService.previewMonthlyAllocation(userId, request, operation);
            for (int i = 0; i < plan.changes().size(); i++) {
                var change = plan.changes().get(i);
                var row = new LinkedHashMap<>(itemPreview.get(i));
                row.put("amount", change.after());
                if (operation != BudgetService.AllocationOperation.ADD) row.put("beforeAmount", change.before());
                itemPreview.set(i, row);
            }
            Map<String, Object> preview = new LinkedHashMap<>();
            preview.put("name", plan.name()); preview.put("periodType", request.getPeriodType());
            preview.put("startDate", plan.start()); preview.put("endDate", plan.end());
            preview.put("totalAmount", request.getTotalAmount()); preview.put("afterTotalAmount", plan.afterTotal());
            preview.put("currency", request.getCurrencyCode());
            preview.put("items", itemPreview); preview.put("allocationRevision", plan.revision());
            preview.put("budgetOperation", plan.budgetId() == null ? "CREATE"
                    : operation == BudgetService.AllocationOperation.ADD ? "MERGE" : operation.name());
            if (plan.budgetId() != null) preview.put("targetBudgetId", plan.budgetId());
            String title = switch (operation) {
                case SET -> "Đặt lại hạn mức trong ";
                case INCREASE -> "Cộng thêm hạn mức trong ";
                case ADD -> plan.budgetId() == null ? "Tạo " : "Thêm danh mục vào ";
            };
            return new PreparedAction(title + plan.name(), plan.start() + " – " + plan.end(), preview);
        }
        if (allocationOperation(args) != BudgetService.AllocationOperation.ADD) throw schema("Allocation updates require a monthly budget");
        Optional<String> conflictMessage = budgetService.findFinAiBudgetConflictMessage(userId, request);
        if (conflictMessage.isPresent())
            throw new BusinessException("Danh mục này đã có hạn mức trong kỳ. Bạn có muốn cập nhật hạn mức hiện có không?",
                    "FINAI_STALE_PROPOSAL", HttpStatus.CONFLICT);
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("name", request.getName()); preview.put("periodType", request.getPeriodType());
        preview.put("startDate", request.getStartDate()); preview.put("endDate", request.getEndDate());
        preview.put("totalAmount", request.getTotalAmount()); preview.put("currency", request.getCurrencyCode());
        preview.put("items", itemPreview);
        var target = budgetService.findFinAiBudgetMergeTarget(userId, request);
        preview.put("budgetOperation", target.isPresent() ? "MERGE" : "CREATE");
        if (target.isPresent()) {
            var budget = target.get();
            preview.put("targetBudgetId", budget.getId());
            preview.put("name", budget.getName());
            preview.put("startDate", budget.getStartDate());
            preview.put("endDate", budget.getEndDate());
            return new PreparedAction("Thêm danh mục vào ngân sách " + budget.getName(),
                    budget.getStartDate() + " – " + budget.getEndDate(), preview);
        }
        return new PreparedAction("Tạo ngân sách " + request.getName(),
                request.getStartDate() + " – " + request.getEndDate(), preview);
    }

    private PreparedAction prepareGoal(UUID userId, Map<String, Object> args) {
        CreateGoalRequest request = goalRequest(userId, args);
        validateBean(request);
        if (request.getTargetAmount() == null || request.getTargetAmount().signum() <= 0)
            throw schema("targetAmount must be greater than 0");
        if (request.getTargetDate() != null && request.getTargetDate().isBefore(LocalDate.now()))
            throw schema("targetDate cannot be in the past");
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "GOAL"); preview.put("name", request.getName());
        preview.put("goalType", request.getGoalType()); preview.put("targetAmount", request.getTargetAmount());
        preview.put("amount", request.getTargetAmount()); preview.put("currency", request.getCurrencyCode());
        preview.put("targetDate", request.getTargetDate()); preview.put("priority", request.getPriority());
        if (request.getAccountId() != null) {
            preview.put("accountName", ownedAccount(userId, request.getAccountId(), "accountId").getName());
        }
        preview.put("description", request.getDescription()); preview.put("balanceImpact", false);
        return new PreparedAction("Tạo mục tiêu " + request.getName(),
                "Mục tiêu " + request.getTargetAmount().toPlainString() + " " + request.getCurrencyCode(), preview);
    }

    private PreparedAction prepareGoalContribution(UUID userId, Map<String, Object> args) {
        UUID goalId = uuid(args, "goalId", true);
        GoalResponse goal = goalService.getGoalById(userId, goalId);
        if (goal.getStatus() != GoalStatus.IN_PROGRESS)
            throw conflict("Goal is no longer accepting contributions");
        ContributeRequest request = contributionRequest(userId, args);
        validateBean(request);
        ChildWallet child = childWalletRepository.findByUserId(userId).orElse(null);
        Account account = child == null && request.getSourceAccountId() != null
                ? ownedAccount(userId, request.getSourceAccountId(), "sourceAccountId") : null;
        if (child != null && child.getBalance().compareTo(request.getAmount()) < 0) {
            throw schema("Số dư Ví của em không đủ để đóng góp");
        }
        boolean usesWallet = child != null || account != null;
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "GOAL_CONTRIBUTION"); preview.put("goalId", goalId);
        preview.put("entityName", goal.getName()); preview.put("amount", request.getAmount());
        preview.put("currency", goal.getCurrencyCode()); preview.put("beforeAmount", goal.getCurrentAmount());
        preview.put("afterAmount", goal.getCurrentAmount().add(request.getAmount()));
        preview.put("accountId", request.getSourceAccountId());
        preview.put("accountName", child != null ? "Ví của em" : account == null ? null : account.getName());
        preview.put("balanceImpact", usesWallet);
        preview.put("warning", usesWallet ? "Số tiền sẽ được trừ khỏi ví khi xác nhận."
                : "Không chọn ví: nghiệp vụ chỉ ghi nhận đóng góp và không thay đổi số dư ví.");
        preview.put("note", request.getNote());
        return new PreparedAction("Đóng góp mục tiêu " + goal.getName(),
                request.getAmount().toPlainString() + " " + goal.getCurrencyCode(), preview);
    }

    private PreparedAction prepareDebt(UUID userId, Map<String, Object> args) {
        CreateDebtRequest request = debtRequest(userId, args);
        validateBean(request);
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "DEBT"); preview.put("debtType", request.getDebtType());
        preview.put("entityName", request.getDebtType().equals("BORROWING") ? request.getCreditorName() : request.getDebtorName());
        preview.put("amount", request.getPrincipalAmount()); preview.put("currency", request.getCurrencyCode());
        preview.put("startDate", request.getStartDate()); preview.put("nextPaymentDate", request.getNextPaymentDate());
        preview.put("dueDate", request.getDueDate());
        preview.put("paymentFrequency", request.getPaymentFrequency()); preview.put("paymentAmount", request.getMonthlyPayment());
        preview.put("interestRate", request.getInterestRate()); preview.put("balanceImpact", false);
        if (request.getAccountId() != null) {
            preview.put("accountName", ownedAccount(userId, request.getAccountId(), "accountId").getName());
        }
        preview.put("warning", "Tạo khoản nợ chỉ ghi nhận công nợ, không tự thay đổi số dư ví.");
        preview.put("note", request.getNote());
        return new PreparedAction(request.getDebtType().equals("BORROWING") ? "Tạo khoản đi vay" : "Tạo khoản cho vay",
                request.getPrincipalAmount().toPlainString() + " " + request.getCurrencyCode(), preview);
    }

    private PreparedAction prepareDebtPayment(UUID userId, Map<String, Object> args) {
        UUID debtId = uuid(args, "debtId", true);
        DebtDetailResponse debt = debtService.getDebtById(userId, debtId);
        if (debt.getStatus() != DebtStatus.ACTIVE && debt.getStatus() != DebtStatus.OVERDUE)
            throw conflict("Debt is no longer accepting payments");
        RecordPaymentRequest request = debtPaymentRequest(userId, args);
        validateBean(request);
        BigDecimal principal = request.getPrincipalPaid() == null ? request.getAmount() : request.getPrincipalPaid();
        if (debt.getRemainingAmount() != null && principal.compareTo(debt.getRemainingAmount()) > 0)
            throw schema("principalPaid cannot exceed remaining debt");
        Account account = request.getAccountId() == null ? null : ownedAccount(userId, request.getAccountId(), "accountId");
        String party = debt.getDebtType() == DebtType.BORROWING ? debt.getCreditorName() : debt.getDebtorName();
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "DEBT_PAYMENT"); preview.put("debtId", debtId);
        preview.put("entityName", party); preview.put("debtType", debt.getDebtType());
        preview.put("amount", request.getAmount()); preview.put("currency", debt.getCurrencyCode());
        preview.put("principalPaid", principal);
        preview.put("interestPaid", request.getInterestPaid());
        preview.put("beforeAmount", debt.getRemainingAmount());
        preview.put("afterAmount", debt.getRemainingAmount() == null ? null : debt.getRemainingAmount().subtract(principal));
        preview.put("date", request.getPaymentDate()); preview.put("accountId", request.getAccountId());
        preview.put("accountName", account == null ? null : account.getName()); preview.put("balanceImpact", account != null);
        preview.put("warning", account == null ? "Không chọn ví: chỉ ghi nhận thanh toán, không tạo giao dịch và không đổi số dư ví." :
                (debt.getDebtType() == DebtType.BORROWING ? "Số tiền sẽ được trừ khỏi ví khi xác nhận." : "Số tiền sẽ được cộng vào ví khi xác nhận."));
        preview.put("note", request.getNote());
        return new PreparedAction(debt.getDebtType() == DebtType.BORROWING ? "Ghi nhận trả nợ" : "Ghi nhận thu nợ",
                request.getAmount().toPlainString() + " " + debt.getCurrencyCode() + " · " + party, preview);
    }

    private PreparedAction prepareBudgetUpdate(UUID userId, Map<String, Object> args) {
        UUID budgetId = uuid(args, "budgetId", true);
        BudgetResponse budget = budgetService.getBudgetById(userId, budgetId);
        UpdateBudgetRequest request = budgetUpdateRequest(args);
        validateBean(request);
        if (!Objects.equals(budget.getVersion(), request.getVersion()))
            throw new BusinessException("Budget changed since it was read", "FINAI_STALE_PROPOSAL", HttpStatus.CONFLICT);
        if (request.getName() == null && request.getTotalAmount() == null && request.getAlertThresholdPercentage() == null && request.getRolloverEnabled() == null)
            throw schema("At least one budget field must be updated");
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "BUDGET_UPDATE"); preview.put("budgetId", budgetId);
        preview.put("entityName", request.getName() == null ? budget.getName() : request.getName());
        preview.put("beforeAmount", budget.getTotalAmount());
        preview.put("afterAmount", request.getTotalAmount() == null ? budget.getTotalAmount() : request.getTotalAmount());
        preview.put("currency", budget.getCurrencyCode()); preview.put("version", request.getVersion());
        preview.put("beforeAlertThreshold", budget.getAlertThresholdPercentage());
        preview.put("afterAlertThreshold", request.getAlertThresholdPercentage() == null ? budget.getAlertThresholdPercentage() : request.getAlertThresholdPercentage());
        preview.put("beforeRolloverEnabled", budget.getRolloverEnabled());
        preview.put("afterRolloverEnabled", request.getRolloverEnabled() == null ? budget.getRolloverEnabled() : request.getRolloverEnabled());
        preview.put("balanceImpact", false);
        return new PreparedAction("Cập nhật ngân sách " + budget.getName(),
                "Hạn mức " + preview.get("beforeAmount") + " → " + preview.get("afterAmount"), preview);
    }

    private PreparedAction prepareSchedule(UUID userId, Map<String, Object> args) {
        CreateScheduleRequest request = scheduleRequest(userId, args);
        validateBean(request);
        String recurrenceText = recurrenceService.generateRecurrenceText(request.getRecurrenceRule());
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "SCHEDULE"); preview.put("entityName", request.getName());
        preview.put("scheduleType", request.getScheduleType()); preview.put("startDate", request.getStartDate());
        preview.put("endDate", request.getEndDate()); preview.put("recurrenceRule", request.getRecurrenceRule());
        preview.put("recurrenceText", recurrenceText);
        preview.put("autoExecute", request.getAutoExecute()); preview.put("balanceImpact", false);
        if (request.isTransaction()) {
            TransactionTemplate template = request.getTransactionTemplate();
            preview.put("transactionType", template.getTransactionType()); preview.put("amount", template.getAmount());
            preview.put("currency", template.getCurrencyCode());
            preview.put("accountName", ownedAccount(userId, template.getAccountId(), "accountId").getName());
            if (template.getToAccountId() != null) {
                preview.put("toAccountName", ownedAccount(userId, template.getToAccountId(), "toAccountId").getName());
            }
            if (template.getCategoryId() != null) {
                categoryRepository.findByIdAndUserIdOrSystem(template.getCategoryId(), userId)
                        .ifPresent(category -> preview.put("categoryName", category.getName()));
            }
            preview.put("warning", Boolean.TRUE.equals(request.getAutoExecute())
                    ? "Lịch này có thể tự động tạo giao dịch và thay đổi số dư ở các kỳ đến hạn."
                    : "Tạo lịch không đổi số dư ngay; mỗi kỳ vẫn cần thực hiện giao dịch.");
        } else {
            preview.put("note", request.getReminderMessage());
        }
        return new PreparedAction("Tạo lịch " + request.getName(), request.getRecurrenceRule(), preview);
    }

    private PreparedAction prepareScheduleUpdate(UUID userId, Map<String, Object> args) {
        Long scheduleId = longValue(args, "scheduleId", true);
        ScheduleDetailResponse schedule = scheduleService.getScheduleById(scheduleId, userId);
        UpdateScheduleRequest request = scheduleUpdateRequest(args);
        validateBean(request);
        if (!request.hasUpdates()) throw schema("At least one schedule field must change");
        String recurrenceText = request.getRecurrenceRule() == null ? null
                : recurrenceService.generateRecurrenceText(request.getRecurrenceRule());
        if (request.getEndDate() != null && !request.getEndDate().isAfter(schedule.getStartDate()))
            throw schema("endDate must be after the schedule startDate");
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "SCHEDULE_UPDATE"); preview.put("scheduleId", scheduleId);
        preview.put("entityName", schedule.getName()); preview.put("beforeName", schedule.getName());
        preview.put("afterName", request.getName() == null ? schedule.getName() : request.getName());
        preview.put("beforeDate", schedule.getEndDate());
        preview.put("afterDate", request.getEndDate() == null ? schedule.getEndDate() : request.getEndDate());
        preview.put("recurrenceRule", request.getRecurrenceRule()); preview.put("balanceImpact", false);
        preview.put("beforeRecurrenceRule", schedule.getRecurrenceRule());
        preview.put("afterRecurrenceRule", request.getRecurrenceRule() == null ? schedule.getRecurrenceRule() : request.getRecurrenceRule());
        preview.put("beforeRecurrenceText", schedule.getRecurrenceText());
        preview.put("recurrenceText", recurrenceText);
        return new PreparedAction("Cập nhật lịch " + schedule.getName(), "Thay đổi cài đặt lịch tài chính", preview);
    }

    private PreparedAction prepareAccount(Map<String, Object> args) {
        CreateAccountRequest request = accountRequest(args);
        validateBean(request);
        if (request.getAccountType() == AccountType.CREDIT_CARD
                && (request.getCreditLimit() == null || request.getCreditLimit().signum() <= 0))
            throw schema("creditLimit must be greater than 0 for CREDIT_CARD");
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "ACCOUNT"); preview.put("entityName", request.getName());
        preview.put("accountType", request.getAccountType()); preview.put("amount", request.getInitialBalance());
        if (request.getCreditLimit() != null) preview.put("creditLimit", request.getCreditLimit());
        preview.put("currency", "VND"); preview.put("balanceImpact", true);
        preview.put("warning", "Số dư ban đầu sẽ được tính vào tổng tài sản nhưng không tạo giao dịch lịch sử.");
        preview.put("note", request.getDescription());
        return new PreparedAction("Tạo tài khoản " + request.getName(),
                "Số dư ban đầu " + request.getInitialBalance().toPlainString() + " VND", preview);
    }

    private PreparedAction prepareGroupExpense(UUID userId, Map<String, Object> args) {
        UUID groupId = uuid(args, "groupId", true);
        var group = groupService.getGroupDetail(groupId, userId); // membership check
        CreateExpenseRequest request = groupExpenseRequest(userId, args);
        validateBean(request);
        var config = groupFinanceConfigService.get(groupId, userId);
        if (("FUND_EXPENSE".equals(request.getFinancialPurpose()) && !config.isUseSharedFund())
                || ("MEMBER_SPLIT".equals(request.getFinancialPurpose()) && !config.isAllowMemberSplits())
                || ("FUND_REIMBURSEMENT".equals(request.getFinancialPurpose()) && !config.isAllowFundReimbursements())) {
            throw conflict("Nhóm chưa bật nghiệp vụ tài chính đã chọn");
        }
        if (request.getExpenseDate().isAfter(LocalDate.parse(FinAiTemporalContext.now(null).currentDate())))
            throw schema("expenseDate cannot be in the future");
        Category category = categoryRepository.findByIdAndUserIdOrSystem(request.getCategoryId(), userId)
                .filter(c -> c.getKind() == CategoryKind.EXPENSE)
                .orElseThrow(() -> forbiddenResource("categoryId"));
        if ("MEMBER_SPLIT".equals(request.getFinancialPurpose())) {
            Set<UUID> memberIds = groupService.getMembers(groupId, userId).stream()
                    .filter(member -> !member.isChildProfile())
                    .map(MemberResponse::getUserId).collect(java.util.stream.Collectors.toSet());
            Set<UUID> splitIds = new HashSet<>();
            BigDecimal splitTotal = BigDecimal.ZERO;
            for (CreateExpenseRequest.ExpenseSplitDto split : request.getSplits()) {
                if (!memberIds.contains(split.getUserId())) throw forbiddenResource("splits.userId");
                if (!splitIds.add(split.getUserId())) throw schema("Duplicate member in splits");
                splitTotal = splitTotal.add(split.getAmount());
            }
            if (splitTotal.compareTo(request.getAmount()) != 0) throw schema("Split amounts must equal expense amount");
            if ("EQUAL".equals(request.getSplitMethod())) {
                var shares = request.getSplits().stream().map(CreateExpenseRequest.ExpenseSplitDto::getAmount)
                        .sorted().toList();
                if (shares.getLast().subtract(shares.getFirst()).compareTo(BigDecimal.ONE) > 0)
                    throw schema("Equal split amounts may only differ by rounding");
            }
        }
        String sourceName;
        if ("PERSONAL_ACCOUNT".equals(request.getPaymentSource())) {
            if (request.getSourceAccountId() == null) throw schema("sourceAccountId is required for PERSONAL_ACCOUNT");
            sourceName = ownedAccount(userId, request.getSourceAccountId(), "sourceAccountId").getName();
        } else {
            if (request.getSourceAccountId() != null) throw schema("sourceAccountId must be absent for GROUP_FUND");
            var fund = groupFundService.getFund(groupId, userId);
            if (fund.getBalance().compareTo(request.getAmount()) < 0) throw conflict("Group fund balance is insufficient");
            sourceName = "Quỹ nhóm";
        }
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "GROUP_EXPENSE"); preview.put("entityName", group.getName());
        preview.put("groupId", groupId); preview.put("amount", request.getAmount()); preview.put("currency", "VND");
        preview.put("accountName", sourceName); preview.put("date", request.getExpenseDate());
        preview.put("paymentSource", request.getPaymentSource()); preview.put("categoryName", category.getName());
        preview.put("financialPurpose", request.getFinancialPurpose());
        preview.put("splitMethod", request.getSplitMethod()); preview.put("splitCount", request.getSplits().size());
        preview.put("balanceImpact", true); preview.put("note", request.getDescription());
        return new PreparedAction("Tạo khoản chi nhóm " + group.getName(), request.getDescription(), preview);
    }

    private PreparedAction prepareGroupFundContribution(UUID userId, Map<String, Object> args) {
        UUID groupId = uuid(args, "groupId", true);
        var group = groupService.getGroupDetail(groupId, userId); // membership check
        var fund = groupFundService.getFund(groupId, userId);
        ContributeGroupFundRequest request = groupFundContributionRequest(userId, args);
        validateBean(request);
        if (!groupFinanceConfigService.get(groupId, userId).isUseSharedFund()) throw conflict("Nhóm đã tắt quỹ chung");
        String periodName = null;
        if (request.getPeriodId() != null) {
            var period = contributionPeriodService.get(groupId, request.getPeriodId(), userId);
            periodName = period.getName();
            if (!"ACTIVE".equals(period.getStatus())) throw conflict("Kỳ này đã kết thúc");
            if (period.getMembers().stream().noneMatch(member -> member.getUserId().equals(userId))
                    && !"VOLUNTARY".equals(period.getAllocationMethod())) throw forbiddenResource("periodId");
        }
        if (request.getContributedAt().isAfter(LocalDate.now())) throw schema("contributedAt cannot be in the future");
        Account account = ownedAccount(userId, request.getSourceAccountId(), "sourceAccountId");
        if (!fund.getCurrency().equalsIgnoreCase(account.getCurrencyCode()))
            throw schema("Source account currency must match group fund currency");
        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "GROUP_FUND_CONTRIBUTION"); preview.put("entityName", group.getName());
        preview.put("groupId", groupId); preview.put("amount", request.getAmount());
        preview.put("currency", fund.getCurrency()); preview.put("accountName", account.getName());
        preview.put("date", request.getContributedAt()); preview.put("balanceImpact", true);
        preview.put("periodId", request.getPeriodId());
        preview.put("periodName", periodName);
        preview.put("warning", "Xác nhận sẽ trừ ví nguồn và tăng số dư quỹ nhóm trong cùng giao dịch.");
        preview.put("note", request.getNote());
        return new PreparedAction("Nộp quỹ nhóm " + group.getName(), request.getAmount().toPlainString() + " " + fund.getCurrency(), preview);
    }

    private PreparedAction prepareChildSpend(UUID userId, Map<String, Object> args) {
        UUID groupId = uuid(args, "groupId", true);
        UUID walletId = uuid(args, "walletId", true);
        requireChildTarget(userId, groupId, walletId);
        if (childWalletRepository.findByIdAndNotDeleted(walletId).filter(w -> groupId.equals(w.getGroupId()))
                .filter(w -> childWalletAccess.canTransact(w, userId)).isEmpty()) throw forbiddenResource("walletId");
        var wallet = childWalletService.getWallet(groupId, walletId, userId);
        CreateSpendRequestRequest request = childSpendRequest(userId, args);
        validateBean(request);

        boolean isIncome = request.getDescription() != null && (
                request.getDescription().startsWith("[INCOME_DEPOSIT] ")
                || request.getDescription().startsWith("[INCOME_GIFT] ")
                || request.getDescription().startsWith("[INCOME_CHORE] ")
                || request.getDescription().startsWith("[MONEY_REQUEST] ")
        );

        if (!isIncome && wallet.getBalance().compareTo(request.getAmount()) < 0) {
            throw schema("Số dư ví của bé không đủ để chi tiêu");
        }

        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "CHILD_WALLET_TRANSACTION");
        preview.put("entityName", "Ví bé " + wallet.getChildName());
        preview.put("accountName", "Ví bé " + wallet.getChildName());
        preview.put("groupId", groupId);
        preview.put("walletId", walletId);
        preview.put("amount", request.getAmount());
        preview.put("currency", "VND");
        preview.put("isIncome", isIncome);
        preview.put("transactionType", isIncome ? "INCOME" : "EXPENSE");
        if (request.getCategoryId() != null) {
            categoryRepository.findById(request.getCategoryId())
                    .ifPresent(c -> preview.put("categoryName", c.getName()));
        }
        preview.put("balanceImpact", true);
        preview.put("note", request.getDescription());
        preview.put("description", request.getDescription());
        return new PreparedAction((isIncome ? "Cộng tiền ví bé " : "Chi tiêu ví bé ") + wallet.getChildName(),
                request.getAmount().toPlainString() + " VND", preview);
    }

    private void requireChildTarget(UUID userId, UUID groupId, UUID walletId) {
        childWalletRepository.findByUserId(userId).ifPresent(wallet -> {
            if (!wallet.getId().equals(walletId) || !wallet.getGroupId().equals(groupId)) {
                throw forbiddenResource("walletId");
            }
        });
    }

    private void requirePersonalAccount(UUID userId) {
        if (childWalletRepository.findByUserId(userId).isPresent()) {
            throw schema("Tài khoản trẻ em cần sử dụng ví của em cho giao dịch này");
        }
    }

    private PreparedAction prepareChildDeposit(UUID userId, Map<String, Object> args) {
        requirePersonalAccount(userId);
        UUID groupId = uuid(args, "groupId", true);
        UUID walletId = uuid(args, "walletId", true);
        var group = groupService.getGroupDetail(groupId, userId);
        if (childWalletRepository.findByIdAndNotDeleted(walletId).filter(w -> groupId.equals(w.getGroupId()))
                .filter(w -> childWalletAccess.canDeposit(w, userId)).isEmpty()) throw forbiddenResource("walletId");
        // A depositor who is not a guardian sees only the wallet's identity (child name), never its balance.
        var wallet = childWalletService.getWallet(groupId, walletId, userId);
        DepositWalletRequest request = childDepositRequest(userId, args);
        validateBean(request);

        String source = request.getSource();
        String sourceName = "Quỹ nhóm";
        if ("GROUP_FUND".equalsIgnoreCase(source)) {
            var fund = groupFundService.getFund(groupId, userId);
            if (fund.getBalance().compareTo(request.getAmount()) < 0) {
                throw schema("Số dư quỹ nhóm không đủ để cấp cho bé");
            }
        } else if ("PERSONAL_ACCOUNT".equalsIgnoreCase(source) || request.getSourceAccountId() != null) {
            if (request.getSourceAccountId() == null) {
                throw schema("Vui lòng chọn ví cá nhân để trừ tiền nạp cho bé");
            }
            Account parentAccount = ownedAccount(userId, request.getSourceAccountId(), "sourceAccountId");
            sourceName = parentAccount.getName();
            if (parentAccount.getBalance().compareTo(request.getAmount()) < 0) {
                throw schema("Số dư ví cá nhân không đủ để nạp cho bé");
            }
        }

        Map<String, Object> preview = new LinkedHashMap<>();
        preview.put("entityType", "CHILD_WALLET_DEPOSIT");
        preview.put("entityName", "Cấp tiền ví bé " + wallet.getChildName());
        preview.put("groupName", group.getName());
        preview.put("accountName", "Ví bé " + wallet.getChildName());
        preview.put("groupId", groupId);
        preview.put("walletId", walletId);
        preview.put("amount", request.getAmount());
        preview.put("currency", "VND");
        preview.put("source", source);
        preview.put("sourceAccountName", sourceName);
        if (request.getSourceAccountId() != null) preview.put("sourceAccountId", request.getSourceAccountId());
        preview.put("isIncome", true);
        preview.put("transactionType", "INCOME");
        preview.put("balanceImpact", true);
        preview.put("note", request.getDescription());
        preview.put("description", request.getDescription());
        return new PreparedAction("Cấp tiền cho bé " + wallet.getChildName(),
                request.getAmount().toPlainString() + " VND", preview);
    }

    private CreateTransactionRequest transactionRequest(UUID userId, Map<String, Object> a) {
        UUID accountId = resolveAccount(userId, a.get("accountId"), true);
        UUID toAccountId = resolveAccount(userId, a.get("toAccountId"), false);
        UUID categoryId = resolveCategory(userId, a.get("categoryId"), false);

        return CreateTransactionRequest.builder()
                .transactionType(enumValue(a, "transactionType", TransactionType.class, null))
                .accountId(accountId).toAccountId(toAccountId)
                .amount(decimal(a, "amount", null)).currencyCode(string(a, "currencyCode", null, 3))
                .description(string(a, "description", null, 500)).transactionDate(date(a, "transactionDate", null))
                .transactionTime(time(a, "transactionTime")).categoryId(categoryId)
                .note(string(a, "note", null, 1000)).transferFee(decimal(a, "transferFee", null)).build();
    }

    private UUID resolveAccount(UUID userId, Object raw, boolean required) {
        if (raw == null) {
            if (!required) return null;
            // Fallback lấy ví đầu tiên của user nếu chưa truyền
            List<Account> accounts = accountRepository.findAllByUserId(userId);
            if (!accounts.isEmpty()) return accounts.get(0).getId();
            throw schema("accountId is required");
        }
        String str = String.valueOf(raw).trim();
        try {
            return UUID.fromString(str);
        } catch (IllegalArgumentException e) {
            // Khớp theo tên ví (ví dụ: vietcombank, tiền mặt,...)
            List<Account> accounts = accountRepository.findAllByUserId(userId);
            String norm = normalize(str);
            for (Account acc : accounts) {
                if (normalize(acc.getName()).contains(norm) || norm.contains(normalize(acc.getName()))) {
                    return acc.getId();
                }
            }
            if (!accounts.isEmpty()) return accounts.get(0).getId();
            throw schema("Không tìm thấy ví phù hợp cho: " + str);
        }
    }

    private UUID resolveCategoryWithDescription(UUID userId, Object raw, String description, boolean required) {
        String descNorm = normalize(description);
        // Ưu tiên khớp mô tả giao dịch với danh mục giáo dục (bút, thước, sách, vở, học phí,...)
        if (descNorm.contains("but") || descNorm.contains("thuoc") || descNorm.contains("sach") || descNorm.contains("vo")
                || descNorm.contains("hoc") || descNorm.contains("truong") || descNorm.contains("lop")) {
            List<Category> categories = categoryRepository.findAllByUserIdOrSystem(userId);
            for (Category c : categories) {
                if (normalize(c.getName()).contains("giaoduc") || normalize(c.getName()).contains("hoc")) {
                    return c.getId();
                }
            }
        }
        if (descNorm.contains("an") || descNorm.contains("uong") || descNorm.contains("com") || descNorm.contains("trua")
                || descNorm.contains("sang") || descNorm.contains("toi") || descNorm.contains("tra") || descNorm.contains("banh")) {
            List<Category> categories = categoryRepository.findAllByUserIdOrSystem(userId);
            for (Category c : categories) {
                if (normalize(c.getName()).contains("anuong")) {
                    return c.getId();
                }
            }
        }
        return resolveCategory(userId, raw, required);
    }

    private UUID resolveCategory(UUID userId, Object raw, boolean required) {
        if (raw == null) {
            if (!required) return null;
            throw schema("categoryId is required");
        }
        String str = String.valueOf(raw).trim();
        try {
            return UUID.fromString(str);
        } catch (IllegalArgumentException e) {
            List<Category> categories = categoryRepository.findAllByUserIdOrSystem(userId);
            String norm = normalize(str);
            for (Category c : categories) {
                if (normalize(c.getName()).contains(norm) || norm.contains(normalize(c.getName()))) {
                    return c.getId();
                }
            }
            // Mặc định danh mục 'Khác' nếu không khớp
            for (Category c : categories) {
                if (c.getName().contains("Khác") || c.getName().contains("khác")) return c.getId();
            }
            if (!categories.isEmpty()) return categories.get(0).getId();
            throw schema("Không tìm thấy danh mục: " + str);
        }
    }

    private static String normalize(String s) {
        if (s == null) return "";
        return java.text.Normalizer.normalize(s, java.text.Normalizer.Form.NFD)
                .replaceAll("\\p{InCombiningDiacriticalMarks}+", "")
                .toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9]", "");
    }

    @SuppressWarnings("unchecked")
    private CreateBudgetRequest budgetRequest(UUID userId, Map<String, Object> a) {
        Object rawItems = a.get("items");
        if (!(rawItems instanceof List<?> list) || list.isEmpty()) throw schema("items must be a non-empty array");
        List<CreateBudgetRequest.BudgetItemRequest> items = new ArrayList<>();
        for (Object raw : list) {
            if (!(raw instanceof Map<?, ?> map)) throw schema("Each budget item must be an object");
            Set<String> keys = new HashSet<>(); map.keySet().forEach(k -> keys.add(String.valueOf(k)));
            if (!Set.of("categoryId", "amount", "alertThresholdPercentage").containsAll(keys)) throw schema("Unknown budget item argument");
            Map<String, Object> item = (Map<String, Object>) map;
            UUID catId = resolveCategory(userId, item.get("categoryId"), true);
            items.add(CreateBudgetRequest.BudgetItemRequest.builder().categoryId(catId)
                    .amount(decimal(item, "amount", null)).alertThresholdPercentage(integer(item, "alertThresholdPercentage", 80, 0, 100)).build());
        }
        var type = enumValue(a, "periodType", BudgetPeriodType.class, null);
        LocalDate start = date(a, "startDate", null), end = date(a, "endDate", null);
        boolean monthly = type == BudgetPeriodType.MONTHLY && start != null && end != null && !end.isBefore(start);
        String name = monthly ? BudgetService.monthlyBudgetName(YearMonth.from(start)) : string(a, "name", null, 100);
        if (name == null || name.isBlank()) throw schema("name is required for a non-monthly budget");
        return CreateBudgetRequest.builder().name(name).periodType(type)
                .startDate(monthly ? YearMonth.from(start).atDay(1) : start)
                .endDate(monthly ? YearMonth.from(start).atEndOfMonth() : end)
                .totalAmount(decimal(a, "totalAmount", null)).currencyCode(string(a, "currencyCode", null, 3))
                .rolloverEnabled(bool(a, "rolloverEnabled", false))
                .alertThresholdPercentage(integer(a, "alertThresholdPercentage", 80, 0, 100)).items(items).build();
    }

    private CreateGoalRequest goalRequest(UUID userId, Map<String, Object> a) {
        UUID accountId = uuid(a, "accountId", false);
        if (accountId != null) ownedAccount(userId, accountId, "accountId");
        return CreateGoalRequest.builder()
                .name(string(a, "name", null, 200))
                .goalType(enumValue(a, "goalType", GoalType.class, null))
                .targetAmount(decimal(a, "targetAmount", null)).currentAmount(BigDecimal.ZERO)
                .currencyCode(string(a, "currencyCode", "VND", 3))
                .targetDate(date(a, "targetDate", null))
                .priority(enumValue(a, "priority", GoalPriority.class, GoalPriority.MEDIUM))
                .description(string(a, "description", null, 1000))
                .autoSaveEnabled(false).accountId(accountId).build();
    }

    private ContributeRequest contributionRequest(UUID userId, Map<String, Object> a) {
        UUID accountId = uuid(a, "sourceAccountId", false);
        Optional<ChildWallet> child = childWalletRepository.findByUserId(userId);
        if (child.isPresent()) {
            if (!child.get().getId().equals(accountId)) {
                throw schema("Xác nhận góp tiền từ Ví của em trước khi tiếp tục");
            }
        } else if (accountId != null) {
            ownedAccount(userId, accountId, "sourceAccountId");
        }
        return ContributeRequest.builder().amount(decimal(a, "amount", null))
                .note(string(a, "note", null, 500)).sourceAccountId(accountId).build();
    }

    private CreateDebtRequest debtRequest(UUID userId, Map<String, Object> a) {
        String debtType = string(a, "debtType", null, 20);
        String party = string(a, "counterpartyName", null, 255);
        UUID accountId = uuid(a, "accountId", false);
        UUID categoryId = uuid(a, "categoryId", false);
        if (accountId != null) ownedAccount(userId, accountId, "accountId");
        if (categoryId != null && categoryRepository.findByIdAndUserIdOrSystem(categoryId, userId).isEmpty())
            throw forbiddenResource("categoryId");
        return CreateDebtRequest.builder()
                .debtType(debtType)
                .creditorName("BORROWING".equals(debtType) ? party : null)
                .debtorName("LENDING".equals(debtType) ? party : null)
                .principalAmount(decimal(a, "principalAmount", null))
                .currencyCode(string(a, "currencyCode", "VND", 3))
                .interestRate(decimal(a, "interestRate", null))
                .interestType(enumValue(a, "interestType", InterestType.class, null))
                .paymentFrequency(enumValue(a, "paymentFrequency", PaymentFrequency.class, null))
                .monthlyPayment(decimal(a, "paymentAmount", null))
                .nextPaymentDate(date(a, "nextPaymentDate", null))
                .startDate(date(a, "startDate", null)).dueDate(date(a, "dueDate", null))
                .accountId(accountId).categoryId(categoryId)
                .reminderEnabled(bool(a, "reminderEnabled", false))
                .reminderDaysBefore(nullableInteger(a, "reminderDaysBefore", 0, 365))
                .description(string(a, "description", null, 5000)).note(string(a, "note", null, 1000)).build();
    }

    private RecordPaymentRequest debtPaymentRequest(UUID userId, Map<String, Object> a) {
        UUID accountId = uuid(a, "accountId", false);
        if (accountId != null) ownedAccount(userId, accountId, "accountId");
        return RecordPaymentRequest.builder().amount(decimal(a, "amount", null))
                .principalPaid(decimal(a, "principalPaid", null)).interestPaid(decimal(a, "interestPaid", null))
                .paymentDate(date(a, "paymentDate", null)).paymentMethod(string(a, "paymentMethod", null, 50))
                .accountId(accountId).note(string(a, "note", null, 1000))
                .createTransaction(accountId != null).build();
    }

    private UpdateBudgetRequest budgetUpdateRequest(Map<String, Object> a) {
        return UpdateBudgetRequest.builder().name(string(a, "name", null, 100))
                .totalAmount(decimal(a, "totalAmount", null))
                .alertThresholdPercentage(nullableInteger(a, "alertThresholdPercentage", 0, 100))
                .rolloverEnabled(a.containsKey("rolloverEnabled") ? bool(a, "rolloverEnabled", false) : null)
                .version(integer(a, "version", -1, 0, Integer.MAX_VALUE)).build();
    }

    private CreateScheduleRequest scheduleRequest(UUID userId, Map<String, Object> a) {
        String scheduleType = string(a, "scheduleType", null, 20);
        TransactionTemplate template = null;
        if ("TRANSACTION".equals(scheduleType)) {
            String transactionType = string(a, "transactionType", null, 20);
            UUID accountId = uuid(a, "accountId", true);
            UUID toAccountId = uuid(a, "toAccountId", false);
            UUID categoryId = uuid(a, "categoryId", false);
            ownedAccount(userId, accountId, "accountId");
            if ("TRANSFER".equals(transactionType)) {
                if (toAccountId == null || toAccountId.equals(accountId))
                    throw schema("A distinct toAccountId is required for TRANSFER schedule");
                ownedAccount(userId, toAccountId, "toAccountId");
                if (categoryId != null) throw schema("categoryId must be absent for TRANSFER schedule");
            } else {
                if (categoryId == null) throw schema("categoryId is required for income/expense schedule");
                if (categoryRepository.findByIdAndUserIdOrSystem(categoryId, userId).isEmpty())
                    throw forbiddenResource("categoryId");
            }
            template = TransactionTemplate.builder().transactionType(transactionType).accountId(accountId)
                    .toAccountId(toAccountId).amount(decimal(a, "amount", null))
                    .currencyCode(string(a, "currencyCode", "VND", 3)).categoryId(categoryId)
                    .description(string(a, "description", null, 500)).note(string(a, "note", null, 1000)).build();
        } else if (Boolean.TRUE.equals(a.get("autoExecute"))) {
            throw schema("autoExecute is only supported for TRANSACTION schedules");
        }
        return CreateScheduleRequest.builder().scheduleType(scheduleType)
                .name(string(a, "name", null, 255)).recurrenceRule(string(a, "recurrenceRule", null, 500))
                .startDate(date(a, "startDate", null)).endDate(date(a, "endDate", null))
                .transactionTemplate(template).reminderMessage(string(a, "reminderMessage", null, 1000))
                .autoExecute(bool(a, "autoExecute", false)).notificationEnabled(bool(a, "notificationEnabled", true))
                .notificationTimeBeforeMinutes(nullableInteger(a, "notificationTimeBeforeMinutes", 0, 10080))
                .notificationChannels(enumList(a, "notificationChannels", NotificationChannel.class)).build();
    }

    private UpdateScheduleRequest scheduleUpdateRequest(Map<String, Object> a) {
        return UpdateScheduleRequest.builder().name(string(a, "name", null, 255))
                .recurrenceRule(string(a, "recurrenceRule", null, 500)).endDate(date(a, "endDate", null))
                .reminderMessage(string(a, "reminderMessage", null, 1000))
                .autoExecute(a.containsKey("autoExecute") ? bool(a, "autoExecute", false) : null)
                .notificationEnabled(a.containsKey("notificationEnabled") ? bool(a, "notificationEnabled", true) : null)
                .notificationTimeBeforeMinutes(nullableInteger(a, "notificationTimeBeforeMinutes", 0, 10080))
                .notificationChannels(enumList(a, "notificationChannels", NotificationChannel.class)).build();
    }

    private CreateAccountRequest accountRequest(Map<String, Object> a) {
        return CreateAccountRequest.builder().name(string(a, "name", null, 100))
                .accountType(enumValue(a, "accountType", AccountType.class, null))
                .initialBalance(signedDecimal(a, "initialBalance", null))
                .bankId(string(a, "bankId", null, 36)).accountNumber(string(a, "accountNumber", null, 100))
                .phoneNumber(string(a, "phoneNumber", null, 16)).cardNumberLast4(string(a, "cardNumberLast4", null, 4))
                .creditLimit(decimal(a, "creditLimit", null))
                .billingCycleDay(nullableInteger(a, "billingCycleDay", 1, 31))
                .paymentDueDay(nullableInteger(a, "paymentDueDay", 1, 31))
                .icon(string(a, "icon", null, 10)).color(string(a, "color", null, 7))
                .description(string(a, "description", null, 500))
                .isIncludedInTotal(a.containsKey("isIncludedInTotal") ? bool(a, "isIncludedInTotal", true) : true).build();
    }

    @SuppressWarnings("unchecked")
    private CreateExpenseRequest groupExpenseRequest(UUID userId, Map<String, Object> a) {
        String paymentSource = string(a, "paymentSource", null, 30);
        String financialPurpose = string(a, "financialPurpose",
                "GROUP_FUND".equals(paymentSource) ? "FUND_EXPENSE" : "MEMBER_SPLIT", 32);
        Object rawSplits = a.get("splits");
        List<?> list = rawSplits instanceof List<?> values ? values : List.of();
        if ("MEMBER_SPLIT".equals(financialPurpose) && list.isEmpty()) throw schema("MEMBER_SPLIT requires splits");
        List<CreateExpenseRequest.ExpenseSplitDto> splits = new ArrayList<>();
        for (Object raw : list) {
            if (!(raw instanceof Map<?, ?> map)) throw schema("Each split must be an object");
            Set<String> keys = new HashSet<>(); map.keySet().forEach(k -> keys.add(String.valueOf(k)));
            if (!Set.of("userId", "amount").containsAll(keys)) throw schema("Unknown split argument");
            Map<String, Object> split = (Map<String, Object>) map;
            splits.add(new CreateExpenseRequest.ExpenseSplitDto(
                    uuid(split, "userId", true), decimal(split, "amount", null), null, null));
        }
        CreateExpenseRequest request = new CreateExpenseRequest();
        request.setDescription(string(a, "description", null, 300)); request.setAmount(decimal(a, "amount", null));
        request.setPaidByUserId(userId); request.setPaymentSource(paymentSource);
        request.setFinancialPurpose(financialPurpose);
        request.setSourceAccountId(uuid(a, "sourceAccountId", false)); request.setCategoryId(uuid(a, "categoryId", true));
        request.setSplitMethod(string(a, "splitMethod", null, 20)); request.setExpenseDate(date(a, "expenseDate", null));
        request.setNotes(string(a, "notes", null, 1000));
        request.setSplits("MEMBER_SPLIT".equals(request.getFinancialPurpose()) ? splits : List.of());
        return request;
    }

    private ContributeGroupFundRequest groupFundContributionRequest(UUID userId, Map<String, Object> a) {
        UUID accountId = uuid(a, "sourceAccountId", true);
        ownedAccount(userId, accountId, "sourceAccountId");
        ContributeGroupFundRequest request = new ContributeGroupFundRequest();
        request.setPeriodId(uuid(a, "periodId", false));
        request.setSourceAccountId(accountId); request.setAmount(decimal(a, "amount", null));
        request.setContributedAt(date(a, "contributedAt", null)); request.setNote(string(a, "note", null, 1000));
        return request;
    }

    private CreateSpendRequestRequest childSpendRequest(UUID userId, Map<String, Object> a) {
        String description = string(a, "description", null, 300);
        Object rawCategory = a.get("categoryId");
        UUID categoryId;
        try {
            categoryId = rawCategory == null ? null : UUID.fromString(rawCategory.toString());
        } catch (IllegalArgumentException ignored) {
            categoryId = null;
        }
        if (categoryId == null) categoryId = resolveCategoryWithDescription(userId, rawCategory, description, true);
        Category category = categoryRepository.findByIdAndUserIdOrSystem(categoryId, userId)
                .orElseThrow(() -> forbiddenResource("categoryId"));
        String transactionType = string(a, "transactionType", null, 10);
        if (transactionType != null) {
            if (!Set.of("INCOME", "EXPENSE").contains(transactionType)
                    || !category.getKind().name().equals(transactionType)) {
                throw schema("Danh mục phải phù hợp với loại giao dịch");
            }
            if (description.stripLeading().matches("(?s)^\\[(?:INCOME_|MONEY_REQUEST|GOAL_|SAVINGS_|INVESTMENT_).*")) {
                throw schema("Mô tả giao dịch chứa mã phân loại dành riêng cho hệ thống");
            }
            if ("INCOME".equals(transactionType)) {
                description = "[INCOME_GIFT] " + description;
            }
        }
        CreateSpendRequestRequest request = new CreateSpendRequestRequest();
        request.setAmount(decimal(a, "amount", null));
        request.setCategoryId(categoryId);
        request.setDescription(description);
        request.setNotes(string(a, "notes", null, 1000));
        return request;
    }

    private DepositWalletRequest childDepositRequest(UUID userId, Map<String, Object> a) {
        String source = string(a, "source", null, 30);
        UUID sourceAccountId = uuid(a, "sourceAccountId", false);
        if (source == null || !Set.of("PERSONAL_ACCOUNT", "GROUP_FUND").contains(source)) {
            throw schema("Cần chọn ví cá nhân hoặc quỹ nhóm để cấp tiền");
        }
        if ("PERSONAL_ACCOUNT".equals(source) && sourceAccountId == null) {
            throw schema("Vui lòng chọn ví cá nhân để trừ tiền nạp cho bé");
        }
        if ("GROUP_FUND".equals(source) && sourceAccountId != null) {
            throw schema("Nguồn quỹ nhóm không được đi kèm ví cá nhân");
        }
        if (sourceAccountId != null) {
            ownedAccount(userId, sourceAccountId, "sourceAccountId");
        }
        DepositWalletRequest request = new DepositWalletRequest();
        request.setAmount(decimal(a, "amount", null));
        request.setSource(source);
        request.setSourceAccountId(sourceAccountId);
        request.setDescription(string(a, "description", null, 300));
        return request;
    }

    private Account ownedAccount(UUID userId, UUID accountId, String field) {
        return accountRepository.findByIdAndUserId(accountId, userId).orElseThrow(() -> forbiddenResource(field));
    }

    private void validateBean(Object value) {
        Set<ConstraintViolation<Object>> errors = validator.validate(value);
        if (!errors.isEmpty()) throw schema(errors.iterator().next().getPropertyPath() + ": " + errors.iterator().next().getMessage());
    }
    private UUID uuid(Map<String, Object> a, String key, boolean required) {
        Object v = a.get(key); if (v == null) { if (required) throw schema(key + " is required"); return null; }
        try { return UUID.fromString(String.valueOf(v)); } catch (Exception e) { throw schema(key + " must be a UUID"); }
    }
    private BigDecimal decimal(Map<String, Object> a, String key, BigDecimal fallback) {
        Object v = a.get(key); if (v == null) return fallback;
        try { BigDecimal n = new BigDecimal(String.valueOf(v)); if (n.signum() < 0) throw new NumberFormatException(); return n; }
        catch (Exception e) { throw schema(key + " must be a non-negative number"); }
    }
    private BigDecimal signedDecimal(Map<String, Object> a, String key, BigDecimal fallback) {
        Object v = a.get(key); if (v == null) return fallback;
        try { return new BigDecimal(String.valueOf(v)); }
        catch (Exception e) { throw schema(key + " must be a number"); }
    }
    private Long longValue(Map<String, Object> a, String key, boolean required) {
        Object v = a.get(key); if (v == null) { if (required) throw schema(key + " is required"); return null; }
        try { long n = Long.parseLong(String.valueOf(v)); if (n < 1) throw new NumberFormatException(); return n; }
        catch (Exception e) { throw schema(key + " must be a positive integer"); }
    }
    private LocalDate date(Map<String, Object> a, String key, LocalDate fallback) {
        Object v = a.get(key); if (v == null) return fallback; try { return LocalDate.parse(String.valueOf(v)); } catch (Exception e) { throw schema(key + " must be ISO date"); }
    }
    private LocalTime time(Map<String, Object> a, String key) {
        Object v = a.get(key); if (v == null) return null; try { return LocalTime.parse(String.valueOf(v)); } catch (Exception e) { throw schema(key + " must be ISO time"); }
    }
    private String string(Map<String, Object> a, String key, String fallback, int max) {
        Object v = a.get(key); if (v == null) return fallback; String s = String.valueOf(v).trim(); if (s.length() > max) throw schema(key + " is too long"); return s;
    }
    private Integer integer(Map<String, Object> a, String key, int fallback, int min, int max) {
        Object v = a.get(key); if (v == null) return fallback; try { int n = Integer.parseInt(String.valueOf(v)); if (n < min || n > max) throw new NumberFormatException(); return n; } catch (Exception e) { throw schema(key + " is out of range"); }
    }
    private Integer nullableInteger(Map<String, Object> a, String key, int min, int max) {
        return a.get(key) == null ? null : integer(a, key, min, min, max);
    }
    private Boolean bool(Map<String, Object> a, String key, boolean fallback) {
        Object v = a.get(key); if (v == null) return fallback; if (v instanceof Boolean b) return b; if ("true".equals(v) || "false".equals(v)) return Boolean.valueOf(String.valueOf(v)); throw schema(key + " must be boolean");
    }
    private Set<String> stringSet(Map<String, Object> a, String key, Set<String> fallback,
                                  Set<String> allowed, int maxSize) {
        Object raw = a.get(key);
        if (raw == null) return fallback;
        if (!(raw instanceof List<?> list) || list.isEmpty() || list.size() > maxSize)
            throw schema(key + " must be a non-empty bounded array");
        Set<String> values = new LinkedHashSet<>();
        for (Object value : list) {
            String item = String.valueOf(value);
            if (!allowed.contains(item) || !values.add(item)) throw schema(key + " contains an unsupported or duplicate value");
        }
        return values;
    }
    private <E extends Enum<E>> E enumValue(Map<String, Object> a, String key, Class<E> type, E fallback) {
        Object v = a.get(key); if (v == null) return fallback; try { return Enum.valueOf(type, String.valueOf(v).toUpperCase(Locale.ROOT)); } catch (Exception e) { throw schema(key + " has an unsupported value"); }
    }
    private <E extends Enum<E>> List<E> enumList(Map<String, Object> a, String key, Class<E> type) {
        Object raw = a.get(key); if (raw == null) return null;
        if (!(raw instanceof List<?> list)) throw schema(key + " must be an array");
        List<E> result = new ArrayList<>();
        for (Object item : list) {
            try { result.add(Enum.valueOf(type, String.valueOf(item).toUpperCase(Locale.ROOT))); }
            catch (Exception e) { throw schema(key + " has an unsupported value"); }
        }
        if (new HashSet<>(result).size() != result.size()) throw schema(key + " contains duplicate values");
        return result;
    }
    private BusinessException schema(String message) { return new BusinessException(message, "FINAI_SCHEMA_INVALID", HttpStatus.BAD_REQUEST); }
    private BusinessException conflict(String message) { return new BusinessException(message, "FINAI_STATE_CONFLICT", HttpStatus.CONFLICT); }
    private BusinessException forbiddenResource(String field) { return new BusinessException("Resource is unavailable: " + field, "FINAI_RESOURCE_FORBIDDEN", HttpStatus.FORBIDDEN); }
    private BusinessException notAllowed() { return new BusinessException("Tool is not executable", "FINAI_TOOL_NOT_ALLOWED", HttpStatus.BAD_REQUEST); }
}
