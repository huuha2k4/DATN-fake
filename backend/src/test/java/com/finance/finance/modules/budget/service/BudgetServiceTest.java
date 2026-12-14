package com.finance.finance.modules.budget.service;

import com.finance.finance.common.enums.BudgetPeriodType;
import com.finance.finance.common.enums.BudgetStatus;
import com.finance.finance.modules.budget.entity.Budget;
import com.finance.finance.modules.budget.entity.BudgetItem;
import com.finance.finance.modules.budget.repository.BudgetItemRepository;
import com.finance.finance.modules.budget.repository.BudgetRepository;
import com.finance.finance.modules.category.entity.Category;
import com.finance.finance.modules.category.repository.CategoryRepository;
import com.finance.finance.modules.notification.engine.BudgetAlerts;
import com.finance.finance.modules.transaction.repository.TransactionRepository;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class BudgetServiceTest {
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
        });

        var summary = service.getBudgetsSummary(userId, "current");
        assertThat(summary.getCurrentPeriod().getTotalSpent()).isEqualByComparingTo("1606564");
        assertThat(summary.getCurrentPeriod().getTotalRemaining()).isEqualByComparingTo("3643436");
        assertThat(summary.getByCategory()).singleElement().satisfies(item -> {
            assertThat(item.getSpent()).isEqualByComparingTo("1606564");
            assertThat(item.getStatus()).isEqualTo(BudgetStatus.EXCEEDED);
        });
        assertThat(budget.getSpentAmount()).isEqualByComparingTo(BigDecimal.ZERO);
    }
}
