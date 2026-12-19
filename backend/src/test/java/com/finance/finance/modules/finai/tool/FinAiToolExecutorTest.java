package com.finance.finance.modules.finai.tool;

import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.account.repository.AccountRepository;
import com.finance.finance.modules.account.service.AccountService;
import com.finance.finance.modules.budget.repository.BudgetRepository;
import com.finance.finance.modules.budget.dto.response.BudgetListResponse;
import com.finance.finance.modules.budget.service.BudgetService;
import com.finance.finance.modules.category.repository.CategoryRepository;
import com.finance.finance.modules.category.entity.Category;
import com.finance.finance.modules.debt.service.DebtService;
import com.finance.finance.modules.debt.dto.response.DebtListResponse;
import com.finance.finance.common.enums.*;
import com.finance.finance.modules.goal.service.GoalService;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.group.service.*;
import com.finance.finance.modules.schedule.service.ScheduleService;
import com.finance.finance.modules.schedule.service.RecurrenceService;
import com.finance.finance.modules.transaction.service.TransactionService;
import jakarta.validation.Validator;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.lenient;
import static org.mockito.ArgumentMatchers.any;

@ExtendWith(MockitoExtension.class)
class FinAiToolExecutorTest {
    @Mock com.finance.finance.modules.transaction.repository.TransactionRepository transactionRepository;
    @Mock com.finance.finance.modules.goal.repository.GoalRepository goalRepository;
    @Mock com.finance.finance.modules.debt.repository.DebtRepository debtRepository;
    @Mock TransactionService transactions;
    @Mock AccountService accounts;
    @Mock BudgetService budgets;
    @Mock GoalService goals;
    @Mock DebtService debts;
    @Mock ScheduleService schedules;
    @Mock RecurrenceService recurrence;
    @Mock GroupService groups;
    @Mock GroupExpenseService groupExpenses;
    @Mock GroupFundService groupFunds;
    @Mock com.finance.finance.modules.group.service.GroupFinanceConfigService groupFinanceConfigService;
    @Mock GroupSettlementService settlements;
    @Mock ChildWalletService childWallets;
    @Mock ChildWalletRepository childWalletRepository;
    @Mock com.finance.finance.modules.group.service.ChildWalletAccess childWalletAccess;
    @Mock AccountRepository accountRepository;
    @Mock CategoryRepository categoryRepository;
    @Mock BudgetRepository budgetRepository;
    @Mock Validator validator;
    @Mock FinAiToolRegistry registry;
    @Mock com.finance.finance.modules.analytics.service.FinancialAnalysisDataService financialAnalysis;
    @Spy ObjectMapper json = new ObjectMapper().findAndRegisterModules();
    @InjectMocks FinAiToolExecutor executor;

    @BeforeEach
    void validDtos() {
        lenient().doReturn(java.util.Collections.emptySet()).when(validator).validate(any());
    }

    @Test
    void protectedPreviewChecksNestedCategoriesAndRemovedChildWithoutPreparingAWrite() {
        UUID principal = UUID.randomUUID();
        UUID category = UUID.randomUUID();
        UUID group = UUID.randomUUID();
        UUID child = UUID.randomUUID();
        assertThrows(BusinessException.class, () -> executor.verifyPreviewAccess(principal, "create_budget",
                Map.of("items", List.of(Map.of("categoryId", category.toString())))));
        assertThrows(BusinessException.class, () -> executor.verifyPreviewAccess(principal, "deposit_child_wallet",
                Map.of("groupId", group.toString(), "walletId", child.toString())));
        verify(categoryRepository).findByIdAndUserIdOrSystem(category, principal);
        verify(childWalletRepository).findByIdAndNotDeleted(child);
        verifyNoInteractions(transactions, childWallets, budgets);
    }

    @Test
    void accountReadUsesOnlyTrustedUserIdentity() {
        UUID trustedUser = UUID.randomUUID();
        executor.executeRead(trustedUser, "get_accounts", Map.of("summaryOnly", true));
        verify(registry).validate("get_accounts", Map.of("summaryOnly", true), FinAiToolMode.READ);
        verify(accounts).getAccountsSummary(trustedUser, "VND");
    }

    @Test
    void budgetReadSeparatesPlanAndAllocationCountsAndPreservesOverlappingDates() {
        UUID user = UUID.randomUUID();
        LocalDate start = LocalDate.now().withDayOfMonth(1);
        var items = java.util.stream.IntStream.range(0, 6).mapToObj(index -> new BudgetListResponse.CategoryLimit(
                UUID.randomUUID(), "Danh mục " + index, BigDecimal.TEN, BigDecimal.ONE, BigDecimal.valueOf(9), AlertLevel.OK)).toList();
        var monthly = BudgetListResponse.BudgetSummaryItem.builder().id(UUID.randomUUID())
                .startDate(start).endDate(start.plusMonths(1).minusDays(1)).periodType(BudgetPeriodType.MONTHLY)
                .itemsCount(6).categoryLimits(items).build();
        var custom = BudgetListResponse.BudgetSummaryItem.builder().id(UUID.randomUUID())
                .startDate(start.minusDays(5)).endDate(start.plusMonths(1)).periodType(BudgetPeriodType.CUSTOM)
                .itemsCount(1).categoryLimits(List.of(new BudgetListResponse.CategoryLimit(UUID.randomUUID(),
                        "Danh mục 0", BigDecimal.TEN, BigDecimal.TEN, BigDecimal.ZERO, AlertLevel.WARNING))).build();
        when(budgets.getFinAiBudgetsInWindow(user, null, null, start, start.plusMonths(1))).thenReturn(
                BudgetListResponse.builder().budgets(List.of(monthly, custom))
                        .summary(BudgetListResponse.Summary.builder().totalBudgets(2).activeBudgets(2).build()).build());

        var envelope = (Map<?, ?>) executor.executeRead(user, "get_budgets",
                Map.of("fromDate", start.toString(), "toDate", start.plusMonths(1).toString()));
        var result = (Map<?, ?>) envelope.get("data");
        var itemsResult = (Map<?, ?>) result.get("budgetItems");
        assertEquals(2, ((BudgetListResponse.Summary) result.get("summary")).getTotalBudgets());
        assertEquals(7, itemsResult.get("budgetItemCount"));
        assertEquals(7L, itemsResult.get("activeBudgetItemCount"));
        var rows = (List<?>) itemsResult.get("items");
        assertEquals(start, ((Map<?, ?>) rows.getFirst()).get("startDate"));
        assertEquals(start.minusDays(5), ((Map<?, ?>) rows.getLast()).get("startDate"));
        assertEquals(AlertLevel.WARNING, ((Map<?, ?>) rows.getLast()).get("status"));
        var profiles = (List<?>) ((Map<?, ?>) envelope.get("evidence")).get("profiles");
        assertEquals(List.of("budgetList", "budgetItems"), profiles.stream().map(profile -> ((Map<?, ?>) profile).get("name")).toList());
    }

    @Test
    void groupReadDelegatesMembershipEnforcementToBusinessService() {
        UUID trustedUser = UUID.randomUUID();
        UUID groupId = UUID.randomUUID();
        executor.executeRead(trustedUser, "get_group_finances",
                Map.of("groupId", groupId.toString(), "section", "balances"));
        verify(groupExpenses).getBalances(groupId, trustedUser);
    }

    @Test
    void analysisRefusesFiltersAndChildContextBeforeReadingAnything() {
        UUID user = UUID.randomUUID();
        for (Map<String, Object> args : List.<Map<String, Object>>of(
                Map.of("sections", List.of("analysis"), "accountId", UUID.randomUUID().toString()),
                Map.of("sections", List.of("analysis"), "categoryName", "Ăn uống"),
                Map.of("sections", List.of("analysis", "budgets"), "comparisonFromDate", "2026-10-01",
                        "comparisonToDate", "2026-10-31"))) {
            assertThrows(BusinessException.class, () -> executor.executeRead(user, "get_financial_overview", args));
        }
        verifyNoInteractions(financialAnalysis, budgets, debts, transactions, transactionRepository);
    }

    @Test
    @SuppressWarnings("unchecked")
    void analysisReadsOnlyTheTrustedPrincipalAndBindsEveryResourceItReturns() {
        UUID user = UUID.randomUUID();
        UUID goal = UUID.randomUUID();
        UUID debt = UUID.randomUUID();
        UUID card = UUID.randomUUID();
        UUID category = UUID.randomUUID();
        LocalDate today = LocalDate.now(java.time.ZoneId.of("Asia/Ho_Chi_Minh"));
        var window = new com.finance.finance.modules.analytics.service.FinancialAnalysisDataService.Window(
                today.withDayOfMonth(1).minusMonths(6), today);
        var horizon = new com.finance.finance.modules.analytics.service.FinancialAnalysisDataService.Window(
                today, today.plusDays(180));
        Map<String, Object> data = new java.util.LinkedHashMap<>();
        data.put("history", window);
        data.put("horizon", horizon);
        data.put("categoryMonths", List.of(Map.of("categoryId", category)));
        data.put("accounts", List.of(Map.of("id", card)));
        data.put("debts", List.of(Map.of("id", debt, "accountId", card)));
        data.put("goals", List.of(Map.of("id", goal)));
        data.put("scheduleOccurrences", List.of(Map.of("scheduleId", 7L, "categoryId", category)));
        when(financialAnalysis.read(any(), any())).thenReturn(data);
        when(debts.getDebts(user, null, null)).thenReturn(
                com.finance.finance.modules.debt.dto.response.DebtListResponse.builder().debts(List.of()).build());
        when(accountRepository.findByIdAndUserId(card, user)).thenReturn(
                java.util.Optional.of(org.mockito.Mockito.mock(com.finance.finance.modules.account.entity.Account.class)));

        var envelope = (Map<String, Object>) executor.executeRead(user, "get_financial_overview",
                Map.of("sections", List.of("analysis")));
        verify(financialAnalysis).read(user, today);
        verifyNoInteractions(transactions);  // no period cashflow when only analysis is asked
        var evidence = (Map<String, Object>) envelope.get("evidence");
        assertEquals(List.of(goal), evidence.get("reportGoalIds"));
        assertEquals(List.of(debt), evidence.get("reportDebtIds"));
        assertEquals(List.of(7L), evidence.get("reportScheduleIds"));
        assertTrue(((Collection<?>) evidence.get("reportAccountIds")).contains(card));
        assertTrue(((Collection<?>) evidence.get("reportCategoryIds")).contains(category));
    }

    @Test
    void analysisFailsClosedWhenItWouldBindAnAccountThePrincipalDoesNotOwn() {
        UUID user = UUID.randomUUID();
        LocalDate today = LocalDate.now(java.time.ZoneId.of("Asia/Ho_Chi_Minh"));
        var window = new com.finance.finance.modules.analytics.service.FinancialAnalysisDataService.Window(today, today);
        Map<String, Object> data = new java.util.LinkedHashMap<>();
        data.put("history", window);
        data.put("horizon", window);
        data.put("categoryMonths", List.of());
        data.put("accounts", List.of(Map.of("id", UUID.randomUUID())));
        data.put("debts", List.of());
        data.put("goals", List.of());
        data.put("scheduleOccurrences", List.of());
        when(financialAnalysis.read(any(), any())).thenReturn(data);
        when(debts.getDebts(user, null, null)).thenReturn(
                com.finance.finance.modules.debt.dto.response.DebtListResponse.builder().debts(List.of()).build());
        assertThrows(BusinessException.class, () -> executor.executeRead(user, "get_financial_overview",
                Map.of("sections", List.of("analysis"))));
    }

    @Test
    void rejectsReversedOverviewRangeBeforeQueryingServices() {
        assertThrows(BusinessException.class, () -> executor.executeRead(UUID.randomUUID(),
                "get_financial_overview", Map.of("fromDate", "2026-11-20", "toDate", "2026-11-01")));
    }

    @Test
    void rejectsUnboundedPageSize() {
        assertThrows(BusinessException.class, () -> executor.executeRead(UUID.randomUUID(),
                "get_groups", Map.of("pageSize", 500)));
    }

    @Test
    void groupCountReadsBeyondTheFirstPageAndFailsClosedOnInconsistentMembership() {
        UUID user = UUID.randomUUID();
        var sort = org.springframework.data.domain.Sort.by("createdAt", "id");
        var first = org.springframework.data.domain.PageRequest.of(0, 50, sort);
        var second = org.springframework.data.domain.PageRequest.of(1, 50, sort);
        var rows = java.util.stream.IntStream.range(0, 52)
                .mapToObj(index -> com.finance.finance.modules.group.dto.response.GroupResponse.builder()
                        .id(new UUID(0, index + 1)).name("Nhóm thử " + index).build()).toList();
        when(groups.getGroups(first, user)).thenReturn(new org.springframework.data.domain.PageImpl<>(rows.subList(0, 50), first, 52));
        when(groups.getGroups(second, user)).thenReturn(new org.springframework.data.domain.PageImpl<>(rows.subList(50, 52), second, 52))
                .thenReturn(new org.springframework.data.domain.PageImpl<>(List.of(rows.get(0), rows.get(51)), second, 52));

        var result = (Map<?, ?>) executor.executeRead(user, "get_groups", Map.of("countOnly", true));
        var data = (Map<?, ?>) result.get("data");
        assertEquals(52L, data.get("totalElements"));
        assertEquals(52, ((List<?>) data.get("content")).size());
        assertThrows(BusinessException.class, () -> executor.executeRead(user, "get_groups", Map.of("countOnly", true)));
    }

    @Test
    void overviewComparisonQueriesBothPeriodsWithoutRawHistory() {
        UUID user = UUID.randomUUID();
        executor.executeRead(user, "get_financial_overview", Map.of(
                "fromDate", "2026-11-01", "toDate", "2026-11-19",
                "comparisonFromDate", "2026-10-01", "comparisonToDate", "2026-10-31"));
        verify(transactions).getTransactionSummary(user,
                java.time.LocalDate.parse("2026-11-01"), java.time.LocalDate.parse("2026-11-19"), "day", null);
        verify(transactions).getTransactionSummary(user,
                java.time.LocalDate.parse("2026-10-01"), java.time.LocalDate.parse("2026-10-31"), "day", null);
        verifyNoInteractions(accounts, budgets, goals, debts);
    }

    @Test
    void categoryExpenseUsesCanonicalCategoryAndOnlyTheRequestedAccountAndDates() {
        UUID user = UUID.randomUUID();
        UUID account = UUID.randomUUID();
        UUID categoryId = UUID.randomUUID();
        LocalDate from = LocalDate.parse("2026-12-01");
        LocalDate to = LocalDate.parse("2026-12-11");
        Category food = Category.builder().id(categoryId).name("Ăn uống").build();
        when(categoryRepository.findByUserIdOrSystemAndKind(user, CategoryKind.EXPENSE)).thenReturn(List.of(food));
        when(transactions.getCategoryExpense(user, from, to, account, categoryId)).thenReturn(BigDecimal.ZERO);

        Map<?, ?> envelope = (Map<?, ?>) executor.executeRead(user, "get_financial_overview", Map.of(
                "fromDate", from.toString(), "toDate", to.toString(), "accountId", account.toString(),
                "categoryName", "an uong", "timezone", "Asia/Ho_Chi_Minh"));
        Map<?, ?> result = (Map<?, ?>) envelope.get("data");

        assertEquals(Map.of("status", "FOUND", "categoryId", categoryId, "categoryName", "Ăn uống",
                "transactionType", TransactionType.EXPENSE, "amount", BigDecimal.ZERO), result.get("categoryExpense"));
        assertFalse(result.containsKey("cashflow"));
    }

    @Test
    void missingCategoryDoesNotFallBackToAllCategories() {
        UUID user = UUID.randomUUID();
        when(categoryRepository.findByUserIdOrSystemAndKind(user, CategoryKind.EXPENSE)).thenReturn(List.of());

        Map<?, ?> envelope = (Map<?, ?>) executor.executeRead(user, "get_financial_overview",
                Map.of("categoryName", "Unknown"));
        Map<?, ?> result = (Map<?, ?>) envelope.get("data");

        assertEquals(Map.of("status", "NOT_FOUND"), result.get("categoryExpense"));
        assertFalse(result.containsKey("cashflow"));
        verifyNoInteractions(transactions);
    }

    @Test
    void scheduleRangeUsesOwnedUpcomingQuery() {
        UUID user = UUID.randomUUID();
        when(schedules.getUpcomingSchedules(
                org.mockito.ArgumentMatchers.eq(user), any(), any(), any()))
                .thenReturn(org.springframework.data.domain.Page.empty());
        executor.executeRead(user, "get_schedules", Map.of(
                "fromDate", "2026-11-23", "toDate", "2026-11-29", "pageSize", 10));
        verify(schedules).getUpcomingSchedules(
                org.mockito.ArgumentMatchers.eq(user),
                org.mockito.ArgumentMatchers.eq(java.time.LocalDate.parse("2026-11-23")),
                org.mockito.ArgumentMatchers.eq(java.time.LocalDate.parse("2026-11-29")),
                org.mockito.ArgumentMatchers.any());
    }

    @Test
    void debtCalendarRangeExpandsPeriodicDebtOccurrences() {
        UUID user = UUID.randomUUID();
        DebtListResponse.DebtSummaryItem debt = DebtListResponse.DebtSummaryItem.builder()
                .id(UUID.randomUUID()).debtType(DebtType.BORROWING).creditorName("Bank")
                .principalAmount(new java.math.BigDecimal("3000000"))
                .remaining(new java.math.BigDecimal("3000000"))
                .monthlyPayment(new java.math.BigDecimal("1000000"))
                .paymentFrequency(PaymentFrequency.MONTHLY)
                .nextPaymentDate(java.time.LocalDate.parse("2026-11-05"))
                .dueDate(java.time.LocalDate.parse("2027-01-05"))
                .status(DebtStatus.ACTIVE).build();
        when(debts.getDebts(user, null, null)).thenReturn(DebtListResponse.builder()
                .debts(java.util.List.of(debt)).summary(DebtListResponse.Summary.builder().build()).build());

        Object raw = executor.executeRead(user, "get_debts", Map.of(
                "fromDate", "2026-11-01", "toDate", "2026-11-30"));

        Map<?, ?> envelope = (Map<?, ?>) raw;
        Map<?, ?> data = (Map<?, ?>) envelope.get("data");
        assertEquals(1, data.get("calendarOccurrenceCount"));
        Map<?, ?> occurrence = (Map<?, ?>) ((java.util.List<?>) data.get("calendarOccurrences")).get(0);
        assertEquals("2026-11-05", occurrence.get("dueDate").toString());
        assertEquals("DEBT", occurrence.get("source"));
    }

    @Test
    void debtCalendarSeparatesPaidInstallmentsFromWhatIsStillDue() {
        UUID user = UUID.randomUUID();
        DebtListResponse.DebtSummaryItem open = DebtListResponse.DebtSummaryItem.builder()
                .id(UUID.randomUUID()).debtType(DebtType.BORROWING).creditorName("Bank")
                .principalAmount(new java.math.BigDecimal("3000000")).remaining(new java.math.BigDecimal("2000000"))
                .monthlyPayment(new java.math.BigDecimal("1000000")).paymentFrequency(PaymentFrequency.MONTHLY)
                .startDate(java.time.LocalDate.parse("2026-10-05"))
                .nextPaymentDate(java.time.LocalDate.parse("2026-11-05"))
                .dueDate(java.time.LocalDate.parse("2027-12-05"))
                .status(DebtStatus.ACTIVE).build();
        DebtListResponse.DebtSummaryItem settled = DebtListResponse.DebtSummaryItem.builder()
                .id(UUID.randomUUID()).debtType(DebtType.LENDING).debtorName("An")
                .principalAmount(new java.math.BigDecimal("500000")).remaining(java.math.BigDecimal.ZERO)
                .paymentFrequency(PaymentFrequency.ONE_TIME).dueDate(java.time.LocalDate.parse("2026-10-20"))
                .status(DebtStatus.PAID_OFF).build();
        when(debts.getDebts(user, null, null)).thenReturn(DebtListResponse.builder()
                .debts(java.util.List.of(open, settled)).summary(DebtListResponse.Summary.builder().build()).build());

        Map<?, ?> data = (Map<?, ?>) ((Map<?, ?>) executor.executeRead(user, "get_debts", Map.of(
                "fromDate", "2026-10-01", "toDate", "2026-11-30"))).get("data");

        // The paid-off loan stays on the calendar as paid; the Nov 5 installment is still owed.
        java.util.List<?> rows = (java.util.List<?>) data.get("calendarOccurrences");
        Map<String, String> status = new java.util.HashMap<>();
        for (Object row : rows) status.put(((Map<?, ?>) row).get("dueDate").toString(), (String) ((Map<?, ?>) row).get("status"));
        assertEquals("PAID", status.get("2026-10-20"));
        assertTrue(java.util.Set.of("DUE", "OVERDUE").contains(status.get("2026-11-05")));
        assertEquals(2, data.get("calendarOccurrenceCount"));
        assertEquals(1, data.get("dueOccurrenceCount"));
        assertEquals(1, data.get("paidOccurrenceCount"));
        assertEquals(0, new java.math.BigDecimal("1000000").compareTo((java.math.BigDecimal) data.get("dueAmountTotal")));
    }

    @Test
    void goalSummaryWithAStatusFilterReadsTheFilteredGoals() {
        UUID user = UUID.randomUUID();
        when(goals.getGoals(user, GoalStatus.IN_PROGRESS)).thenReturn(
                com.finance.finance.modules.goal.dto.response.GoalListResponse.builder().goals(java.util.List.of()).build());
        executor.executeRead(user, "get_goals", Map.of("summaryOnly", true, "status", "IN_PROGRESS"));
        verify(goals).getGoals(user, GoalStatus.IN_PROGRESS);
        verify(goals, org.mockito.Mockito.never()).getGoalsSummary(user);
    }

    @Test
    void preparesAndExecutesCreateGoalThroughBusinessService() {
        UUID user = UUID.randomUUID();
        Map<String, Object> args = Map.of("name", "Mua xe", "goalType", "PURCHASE",
                "targetAmount", 30_000_000, "currencyCode", "VND", "targetDate", "2027-11-20");
        var prepared = executor.prepareWrite(user, "create_goal", args);
        assertEquals(false, prepared.preview().get("balanceImpact"));

        executor.executeWrite(user, "create_goal", args);
        verify(goals).createGoal(org.mockito.ArgumentMatchers.eq(user), any());
    }

    @Test
    void goalContributionPreviewShowsNoWalletImpactWithoutAccount() {
        UUID user = UUID.randomUUID();
        UUID goalId = UUID.randomUUID();
        when(goals.getGoalById(user, goalId)).thenReturn(com.finance.finance.modules.goal.dto.response.GoalResponse.builder()
                .id(goalId).name("Mua xe").currencyCode("VND")
                .status(GoalStatus.IN_PROGRESS)
                .currentAmount(new java.math.BigDecimal("1000000")).build());

        var prepared = executor.prepareWrite(user, "contribute_to_goal",
                Map.of("goalId", goalId.toString(), "amount", 500_000));

        assertEquals(false, prepared.preview().get("balanceImpact"));
        assertEquals(new java.math.BigDecimal("1500000"), prepared.preview().get("afterAmount"));
    }

    @Test
    void preparesDebtWithoutMutatingBalance() {
        UUID user = UUID.randomUUID();
        var prepared = executor.prepareWrite(user, "create_debt", Map.of(
                "debtType", "LENDING", "counterpartyName", "Minh", "principalAmount", 2_000_000,
                "currencyCode", "VND", "startDate", "2026-11-20"));
        assertEquals(false, prepared.preview().get("balanceImpact"));
        assertEquals("Minh", prepared.preview().get("entityName"));
    }

    @Test
    void debtInstallmentPreviewShowsFirstAndFinalPaymentDates() {
        UUID user = UUID.randomUUID();
        var prepared = executor.prepareWrite(user, "create_debt", Map.of(
                "debtType", "BORROWING", "counterpartyName", "Mua ô tô", "principalAmount", 6_000_000,
                "currencyCode", "VND", "paymentFrequency", "MONTHLY", "paymentAmount", 2_000_000,
                "startDate", "2026-11-20", "nextPaymentDate", "2026-12-05", "dueDate", "2027-02-05"));
        assertEquals(java.time.LocalDate.of(2026, 12, 5), prepared.preview().get("nextPaymentDate"));
        assertEquals(java.time.LocalDate.of(2027, 2, 5), prepared.preview().get("dueDate"));
    }

    @Test
    void rejectsDebtPrincipalPaymentAboveOwnedDebtRemaining() {
        UUID user = UUID.randomUUID();
        UUID debtId = UUID.randomUUID();
        when(debts.getDebtById(user, debtId)).thenReturn(com.finance.finance.modules.debt.dto.response.DebtDetailResponse.builder()
                .id(debtId).debtType(DebtType.BORROWING).creditorName("Minh").currencyCode("VND")
                .status(DebtStatus.ACTIVE)
                .remainingAmount(new java.math.BigDecimal("400000")).build());
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "record_debt_payment", Map.of(
                "debtId", debtId.toString(), "amount", 500_000, "paymentDate", "2026-11-20")));
    }

    @Test
    void budgetUpdateRequiresCurrentOwnedVersion() {
        UUID user = UUID.randomUUID();
        UUID budgetId = UUID.randomUUID();
        when(budgets.getBudgetById(user, budgetId)).thenReturn(com.finance.finance.modules.budget.dto.response.BudgetResponse.builder()
                .id(budgetId).name("Ăn uống").totalAmount(new java.math.BigDecimal("2000000"))
                .currencyCode("VND").alertThresholdPercentage(80).version(4).build());

        var prepared = executor.prepareWrite(user, "update_budget", Map.of(
                "budgetId", budgetId.toString(), "totalAmount", 3_000_000, "version", 4));
        assertEquals(new java.math.BigDecimal("2000000"), prepared.preview().get("beforeAmount"));
        assertEquals(new java.math.BigDecimal("3000000"), prepared.preview().get("afterAmount"));
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "update_budget", Map.of(
                "budgetId", budgetId.toString(), "totalAmount", 3_000_000, "version", 3)));
    }

    @Test
    void preparesReminderScheduleWithoutImmediateBalanceImpact() {
        UUID user = UUID.randomUUID();
        var prepared = executor.prepareWrite(user, "create_schedule", Map.of(
                "scheduleType", "REMINDER", "name", "Tiền nhà", "recurrenceRule", "FREQ=MONTHLY;BYMONTHDAY=5",
                "startDate", "2026-12-05", "reminderMessage", "Đến hạn đóng tiền nhà"));
        assertEquals(false, prepared.preview().get("balanceImpact"));
        assertEquals("REMINDER", prepared.preview().get("scheduleType"));
        verify(recurrence).generateRecurrenceText("FREQ=MONTHLY;BYMONTHDAY=5");
    }

    @Test
    void scheduleUpdateRevalidatesOwnedScheduleAndEndDate() {
        UUID user = UUID.randomUUID();
        when(schedules.getScheduleById(12L, user)).thenReturn(
                com.finance.finance.modules.schedule.dto.response.ScheduleDetailResponse.builder()
                        .id(12L).name("Tiền nhà").startDate(java.time.LocalDate.of(2026, 12, 1)).build());
        var prepared = executor.prepareWrite(user, "update_schedule", Map.of(
                "scheduleId", 12, "endDate", "2027-12-01"));
        assertEquals(12L, prepared.preview().get("scheduleId"));
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "update_schedule", Map.of(
                "scheduleId", 12, "endDate", "2026-11-01")));
    }

    @Test
    void accountPreviewExplainsInitialBalanceSemanticsAndDelegatesExecution() {
        UUID user = UUID.randomUUID();
        Map<String, Object> args = Map.of("name", "Tiền mặt test", "accountType", "CASH", "initialBalance", 500_000);
        var prepared = executor.prepareWrite(user, "create_account", args);
        assertEquals(true, prepared.preview().get("balanceImpact"));
        executor.executeWrite(user, "create_account", args);
        verify(accounts).createAccount(org.mockito.ArgumentMatchers.eq(user), any());
    }

    @Test
    void groupExpenseValidatesMembershipAndExactSplitBeforeProposal() {
        UUID user = UUID.randomUUID();
        UUID groupId = UUID.randomUUID();
        UUID categoryId = UUID.randomUUID();
        when(groups.getGroupDetail(groupId, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupDetailResponse.builder().id(groupId).name("Nhóm test").build());
        when(groupFinanceConfigService.get(groupId, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupFinanceConfigResponse.builder().useSharedFund(true).build());
        when(categoryRepository.findByIdAndUserIdOrSystem(categoryId, user)).thenReturn(java.util.Optional.of(
                com.finance.finance.modules.category.entity.Category.builder().id(categoryId).name("Khác")
                        .kind(com.finance.finance.common.enums.CategoryKind.EXPENSE).build()));
        when(groupFunds.getFund(groupId, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupFundResponse.builder()
                        .groupId(groupId).currency("VND").balance(new java.math.BigDecimal("5000")).build());
        Map<String, Object> args = new java.util.HashMap<>();
        args.put("groupId", groupId.toString()); args.put("description", "Chi test"); args.put("amount", 1000);
        args.put("paymentSource", "GROUP_FUND"); args.put("categoryId", categoryId.toString());
        args.put("splitMethod", "EXACT"); args.put("expenseDate", "2026-11-20");
        args.put("splits", java.util.List.of(Map.of("userId", user.toString(), "amount", 1000)));
        var prepared = executor.prepareWrite(user, "create_group_transaction", args);
        assertEquals("Nhóm test", prepared.preview().get("entityName"));
        assertEquals("GROUP_FUND", prepared.preview().get("paymentSource"));
        assertEquals("Khác", prepared.preview().get("categoryName"));
        assertEquals(true, prepared.preview().get("balanceImpact"));
    }

    @Test
    void groupFundContributionPreviewsAtomicWalletAndFundEffect() {
        UUID user = UUID.randomUUID();
        UUID groupId = UUID.randomUUID();
        UUID accountId = UUID.randomUUID();
        when(groups.getGroupDetail(groupId, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupDetailResponse.builder().id(groupId).name("Nhóm test").build());
        when(groupFinanceConfigService.get(groupId, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupFinanceConfigResponse.builder().useSharedFund(true).build());
        when(groupFunds.getFund(groupId, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupFundResponse.builder()
                        .groupId(groupId).currency("VND").balance(java.math.BigDecimal.ZERO).build());
        when(accountRepository.findByIdAndUserId(accountId, user)).thenReturn(java.util.Optional.of(
                com.finance.finance.modules.account.entity.Account.builder().id(accountId).name("Tiền mặt")
                        .currencyCode("VND").build()));
        var prepared = executor.prepareWrite(user, "contribute_group_fund", Map.of(
                "groupId", groupId.toString(), "sourceAccountId", accountId.toString(),
                "amount", 1000, "contributedAt", "2026-11-20"));
        assertEquals(true, prepared.preview().get("balanceImpact"));
        assertEquals("Tiền mặt", prepared.preview().get("accountName"));
    }

    @Test
    void expiredChildRelationRejectsReadScope() {
        var cap = new com.finance.finance.modules.finai.security.FinAiContextTokenService.ReadCapability(
                UUID.randomUUID(), com.finance.finance.modules.finai.security.FinAiContextTokenService.Scope.CHILD_SELF, UUID.randomUUID());
        assertThrows(BusinessException.class, () -> executor.verifyReadScope(cap));
        verifyNoInteractions(accounts);
    }

    @Test
    void groupPermissionFailureStopsFundReadAndPreview() {
        UUID user = UUID.randomUUID(), group = UUID.randomUUID();
        when(groups.getGroupDetail(group, user)).thenThrow(BusinessException.class);
        assertThrows(BusinessException.class, () -> executor.executeRead(user, "get_group_finances",
                Map.of("groupId", group.toString(), "section", "fund")));
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "deposit_child_wallet",
                Map.of("groupId", group.toString(), "walletId", UUID.randomUUID().toString(),
                        "amount", 50000, "source", "GROUP_FUND")));
        verifyNoInteractions(groupFunds, childWallets);
    }

    @Test
    void previewRequiresSpecificAuthorizedSource() {
        UUID user = UUID.randomUUID(), group = UUID.randomUUID(), wallet = UUID.randomUUID(), account = UUID.randomUUID();
        when(groups.getGroupDetail(group, user)).thenReturn(
                com.finance.finance.modules.group.dto.response.GroupDetailResponse.builder().id(group).name("Nhóm gia đình").build());
        var args = new java.util.HashMap<String, Object>();
        args.put("groupId", group.toString());
        args.put("walletId", wallet.toString());
        args.put("amount", 50000);
        var child = org.mockito.Mockito.mock(com.finance.finance.modules.group.dto.response.ChildWalletResponse.class);
        when(childWallets.getWallet(group, wallet, user)).thenReturn(child);
        // The depositor is an adult member of the wallet's group (ChildWalletAccess.canDeposit).
        var entity = com.finance.finance.modules.group.entity.ChildWallet.builder().id(wallet).groupId(group).build();
        lenient().when(childWalletRepository.findByIdAndNotDeleted(wallet)).thenReturn(java.util.Optional.of(entity));
        lenient().when(childWalletRepository.findById(wallet)).thenReturn(java.util.Optional.of(entity));
        lenient().when(childWalletAccess.canDeposit(entity, user)).thenReturn(true);
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "deposit_child_wallet", args));
        args.put("source", "GROUP_FUND");
        args.put("sourceAccountId", account.toString());
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "deposit_child_wallet", args));
        args.put("source", "PERSONAL_ACCOUNT");
        assertThrows(BusinessException.class, () -> executor.prepareWrite(user, "deposit_child_wallet", args));
        var owned = org.mockito.Mockito.mock(com.finance.finance.modules.account.entity.Account.class);
        when(owned.getName()).thenReturn("Cash");
        when(owned.getBalance()).thenReturn(BigDecimal.valueOf(70000));
        when(accountRepository.findByIdAndUserId(account, user)).thenReturn(java.util.Optional.of(owned));
        var personal = executor.prepareWrite(user, "deposit_child_wallet", args).preview();
        assertEquals("PERSONAL_ACCOUNT", personal.get("source"));
        assertEquals(account, personal.get("sourceAccountId"));
        assertEquals("Nhóm gia đình", personal.get("groupName"));
        assertEquals("Cash", personal.get("sourceAccountName"));
        args.remove("sourceAccountId");
        args.put("source", "GROUP_FUND");
        var fund = org.mockito.Mockito.mock(com.finance.finance.modules.group.dto.response.GroupFundResponse.class);
        when(fund.getBalance()).thenReturn(BigDecimal.valueOf(70000));
        when(groupFunds.getFund(group, user)).thenReturn(fund);
        var pooled = executor.prepareWrite(user, "deposit_child_wallet", args).preview();
        assertEquals("GROUP_FUND", pooled.get("source"));
        assertEquals("Nhóm gia đình", pooled.get("groupName"));
        assertEquals("Quỹ nhóm", pooled.get("sourceAccountName"));
        assertFalse(pooled.containsKey("sourceAccountId"));
    }
}
