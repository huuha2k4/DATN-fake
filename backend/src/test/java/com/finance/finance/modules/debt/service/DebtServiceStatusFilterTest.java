package com.finance.finance.modules.debt.service;

import com.finance.finance.common.enums.DebtStatus;
import com.finance.finance.common.enums.DebtType;
import com.finance.finance.modules.debt.entity.Debt;
import com.finance.finance.modules.debt.repository.DebtRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

/** The list filter uses today's status; ACTIVE keeps meaning every open debt (the web has no OVERDUE filter). */
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class DebtServiceStatusFilterTest {

    @Mock DebtRepository debtRepository;
    @InjectMocks DebtService debtService;

    private final UUID user = UUID.randomUUID();

    private static Debt debt(String name, DebtStatus status, LocalDate due, String paid) {
        Debt debt = new Debt();
        debt.setId(UUID.randomUUID());
        debt.setDebtType(DebtType.BORROWING);
        debt.setCreditorName(name);
        debt.setStatus(status);
        debt.setDueDate(due);
        debt.setPrincipalAmount(new BigDecimal("1000"));
        debt.setPaidAmount(new BigDecimal(paid));
        debt.setInterestPaid(BigDecimal.ZERO);
        return debt;
    }

    private List<String> names(DebtStatus status) {
        LocalDate today = LocalDate.now();
        when(debtRepository.findAllByUserId(user)).thenReturn(List.of(
                debt("open", DebtStatus.ACTIVE, today.plusDays(10), "0"),
                debt("past-due stored active", DebtStatus.ACTIVE, today.minusDays(3), "100"),
                debt("stored overdue", DebtStatus.OVERDUE, today.minusDays(30), "0"),
                debt("paid", DebtStatus.PAID_OFF, today.minusDays(30), "1000")));
        when(debtRepository.calculateTotalRemainingByTypeAndStatusIn(eq(user), any(), any())).thenReturn(BigDecimal.ZERO);
        return debtService.getDebts(user, null, status).getDebts().stream().map(item -> item.getCreditorName()).toList();
    }

    @Test
    void activeFilterListsEveryOpenDebt() {
        assertEquals(List.of("open", "past-due stored active", "stored overdue"), names(DebtStatus.ACTIVE));
    }

    @Test
    void overdueFilterListsOnlyDebtsPastTheirDueDate() {
        assertEquals(List.of("past-due stored active", "stored overdue"), names(DebtStatus.OVERDUE));
    }

    @Test
    void paidFilterIsUnchanged() {
        assertEquals(List.of("paid"), names(DebtStatus.PAID_OFF));
    }
}
