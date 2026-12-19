package com.finance.finance.modules.budget.service;

import com.finance.finance.common.enums.BudgetPeriodType;
import com.finance.finance.common.enums.BudgetStatus;
import com.finance.finance.modules.budget.entity.Budget;
import com.finance.finance.modules.budget.entity.BudgetItem;
import com.finance.finance.modules.budget.repository.BudgetItemRepository;
import com.finance.finance.modules.budget.repository.BudgetRepository;
import com.finance.finance.modules.budget.dto.request.CreateBudgetRequest;
import com.finance.finance.modules.budget.exception.DuplicateCategoryInBudgetException;
import com.finance.finance.modules.budget.exception.OverlappingBudgetException;
import com.finance.finance.modules.category.entity.Category;
import com.finance.finance.modules.category.repository.CategoryRepository;
import com.finance.finance.modules.notification.engine.BudgetAlerts;
import com.finance.finance.modules.transaction.repository.TransactionRepository;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class BudgetServiceTest {
    @Test
    void monthlyAllocationPreviewDistinguishesAddingReplacingAndIncreasing() {
        var budgets = mock(BudgetRepository.class);
        var service = new BudgetService(budgets, mock(BudgetItemRepository.class), mock(BudgetAlerts.class),
                mock(CategoryRepository.class), mock(TransactionRepository.class));
        UUID user = UUID.randomUUID(), food = UUID.randomUUID();
        YearMonth month = YearMonth.of(2031, 1);
        var request = CreateBudgetRequest.builder().periodType(BudgetPeriodType.MONTHLY)
                .name("Tên đưa từ model").startDate(month.atDay(1)).endDate(month.atEndOfMonth())
                .items(List.of(CreateBudgetRequest.BudgetItemRequest.builder().categoryId(food)
                        .amount(new BigDecimal("2000000")).build())).build();
        var create = service.previewMonthlyAllocation(user, request, BudgetService.AllocationOperation.ADD);
        assertThat(create.name()).isEqualTo("Ngân sách tháng 01/2031");
        assertThat(create.budgetId()).isNull();
        var existing = Budget.builder().id(UUID.randomUUID()).name("Tên lịch sử").version(3)
                .startDate(month.atDay(1)).endDate(month.atEndOfMonth()).totalAmount(new BigDecimal("5000000")).build();
        var item = BudgetItem.builder().categoryId(food).version(1).amount(new BigDecimal("1000000")).build();
        existing.addItem(item);
        when(budgets.findBudgetForMonth(user, 2031, 1)).thenReturn(List.of(existing));
        assertThatThrownBy(() -> service.previewMonthlyAllocation(user, request, BudgetService.AllocationOperation.ADD))
                .isInstanceOf(DuplicateCategoryInBudgetException.class);
        var replace = service.previewMonthlyAllocation(user, request, BudgetService.AllocationOperation.SET);
        assertThat(replace.name()).isEqualTo("Tên lịch sử");
        assertThat(replace.afterTotal()).isEqualByComparingTo("6000000");
        var increase = service.previewMonthlyAllocation(user, request, BudgetService.AllocationOperation.INCREASE);
        assertThat(increase.changes().getFirst().after()).isEqualByComparingTo("3000000");
        assertThat(increase.afterTotal()).isEqualByComparingTo("7000000");
        item.setAmount(new BigDecimal("1500000"));
        assertThatThrownBy(() -> service.applyMonthlyAllocation(user, request, BudgetService.AllocationOperation.INCREASE,
                increase.revision())).isInstanceOf(OverlappingBudgetException.class);
    }

    @Test
    void mergeCannotChangeTheTargetShownInTheProposal() {
        var budgets = mock(BudgetRepository.class);
        var items = mock(BudgetItemRepository.class);
        var service = new BudgetService(budgets, items, mock(BudgetAlerts.class),
                mock(CategoryRepository.class), mock(TransactionRepository.class));
        var user = UUID.randomUUID();
        var begin = LocalDate.of(2031, 2, 1);
        var end = begin.plusMonths(1).minusDays(1);
        var target = Budget.builder().id(UUID.randomUUID()).totalAmount(BigDecimal.TEN).build();
        var request = com.finance.finance.modules.budget.dto.request.CreateBudgetRequest.builder()
                .periodType(BudgetPeriodType.MONTHLY).startDate(begin).endDate(end).build();
        when(budgets.findOverlappingBudgets(user, BudgetPeriodType.MONTHLY, begin, end, null))
                .thenReturn(List.of(target));
        assertThat(service.findFinAiBudgetMergeTarget(user, request)).contains(target);
        assertThatThrownBy(() -> service.createOrMergeBudget(user, request, true, UUID.randomUUID()))
                .isInstanceOf(com.finance.finance.common.exception.BusinessException.class)
                .hasMessageContaining("Ngân sách đích đã thay đổi");
        verifyNoInteractions(items);
    }

    @Test
    void listAndCurrentSummaryUseRecognizedExpensesInsteadOfStoredTotals() {
        var budgets = mock(BudgetRepository.class);
        var categories = mock(CategoryRepository.class);
        var transactions = mock(TransactionRepository.class);
        var service = new BudgetService(budgets, mock(BudgetItemRepository.class), mock(BudgetAlerts.class),
                categories, transactions);
        UUID userId = UUID.randomUUID();
        UUID foodId = UUID.randomUUID();
        UUID unbudgetedId = UUID.randomUUID();
        LocalDate today = LocalDate.now();
        LocalDate start = today.withDayOfMonth(1);
        LocalDate end = today.withDayOfMonth(today.lengthOfMonth());
        Budget budget = Budget.builder()
                .id(UUID.randomUUID())
                .userId(userId)
                .periodType(BudgetPeriodType.MONTHLY)
                .startDate(start)
                .endDate(end)
                .totalAmount(new BigDecimal("5250000"))
                .spentAmount(BigDecimal.ZERO)
                .build();
        budget.addItem(BudgetItem.builder()
                .categoryId(foodId)
                .amount(new BigDecimal("1500000"))
                .spentAmount(BigDecimal.ZERO)
                .build());
        when(budgets.findByPeriod(userId, BudgetPeriodType.MONTHLY, today.getYear(), today.getMonthValue()))
                .thenReturn(List.of(budget));
        when(budgets.findCurrentMonthBudget(userId, today)).thenReturn(Optional.of(budget));
        when(categories.findById(foodId)).thenReturn(Optional.of(Category.builder().name("Ăn uống").build()));
        when(transactions.getRecognizedCategories(userId, start, end, null)).thenReturn(List.of(
                new Object[]{foodId, new BigDecimal("1606564"), 3L, BigDecimal.ZERO},
                new Object[]{unbudgetedId, new BigDecimal("499999"), 1L, BigDecimal.ZERO}
        ));

        var list = service.getBudgets(userId, null, BudgetPeriodType.MONTHLY, today.getYear(), today.getMonthValue());
        assertThat(list.getBudgets()).singleElement().satisfies(item -> {
            assertThat(item.getSpentAmount()).isEqualByComparingTo("1606564");
            assertThat(item.getRemaining()).isEqualByComparingTo("3643436");
            assertThat(item.getCategoriesExceeded()).isEqualTo(1);
            assertThat(item.getExceededCategories()).containsExactly("Ăn uống");
            assertThat(item.getCategoryLimits()).isNull();
        });
        var finAiList = service.getBudgets(userId, null, BudgetPeriodType.MONTHLY,
                today.getYear(), today.getMonthValue(), true);
        assertThat(finAiList.getBudgets().getFirst().getCategoryLimits()).singleElement().satisfies(item -> {
            assertThat(item.name()).isEqualTo("Ăn uống");
            assertThat(item.totalAmount()).isEqualByComparingTo("1500000");
            assertThat(item.spentAmount()).isEqualByComparingTo("1606564");
            assertThat(item.remaining()).isEqualByComparingTo("-106564");
        });

        var summary = service.getBudgetsSummary(userId, "current");
        assertThat(summary.getCurrentPeriod().getTotalSpent()).isEqualByComparingTo("1606564");
        assertThat(summary.getCurrentPeriod().getTotalRemaining()).isEqualByComparingTo("3643436");
        assertThat(summary.getByCategory()).singleElement().satisfies(item -> {
            assertThat(item.getSpent()).isEqualByComparingTo("1606564");
            assertThat(item.getStatus()).isEqualTo(BudgetStatus.EXCEEDED);
        });
        assertThat(budget.getSpentAmount()).isEqualByComparingTo(BigDecimal.ZERO);

        var legacy = service.getBudgets(userId, BudgetStatus.EXCEEDED, BudgetPeriodType.MONTHLY,
                today.getYear(), today.getMonthValue());
        var finAi = service.getBudgets(userId, BudgetStatus.EXCEEDED, BudgetPeriodType.MONTHLY,
                today.getYear(), today.getMonthValue(), true);
        assertThat(legacy.getBudgets()).hasSize(1);
        assertThat(finAi.getBudgets()).isEmpty();
        assertThat(finAi.getSummary().getTotalBudgets()).isZero();
    }
}
