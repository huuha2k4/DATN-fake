package com.finance.finance.modules.debt.entity;

import com.finance.finance.common.enums.DebtStatus;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DebtEffectiveStatusTest {

    private static Debt debt(DebtStatus status, LocalDate due, String principal, String paid) {
        Debt debt = new Debt();
        debt.setStatus(status);
        debt.setDueDate(due);
        debt.setPrincipalAmount(new BigDecimal(principal));
        debt.setPaidAmount(new BigDecimal(paid));
        debt.setInterestPaid(BigDecimal.ZERO);
        return debt;
    }

    @Test
    void storedActivePastDueIsOverdue() {
        Debt debt = debt(DebtStatus.ACTIVE, LocalDate.now().minusDays(1), "1000", "0");
        assertTrue(debt.isOverdue());
        assertEquals(DebtStatus.OVERDUE, debt.getEffectiveStatus());
    }

    @Test
    void storedOverdueStaysOverdueAfterPartialPayment() {
        // Former isOverdue() required ACTIVE, so a partial payment flipped OVERDUE back to ACTIVE.
        Debt debt = debt(DebtStatus.OVERDUE, LocalDate.now().minusDays(10), "1000", "0");
        debt.recordPayment(new BigDecimal("300"), new BigDecimal("300"), BigDecimal.ZERO);
        assertEquals(DebtStatus.OVERDUE, debt.getStatus());
        assertEquals(0, new BigDecimal("700").compareTo(debt.getRemainingAmount()));
    }

    @Test
    void fullPaymentOfOverdueDebtIsPaidOff() {
        Debt debt = debt(DebtStatus.OVERDUE, LocalDate.now().minusDays(10), "1000", "0");
        debt.recordPayment(new BigDecimal("1000"), new BigDecimal("1000"), BigDecimal.ZERO);
        assertEquals(DebtStatus.PAID_OFF, debt.getStatus());
        assertEquals(DebtStatus.PAID_OFF, debt.getEffectiveStatus());
    }

    @Test
    void notYetDueOrClosedDebtsAreNotOverdue() {
        assertEquals(DebtStatus.ACTIVE, debt(DebtStatus.ACTIVE, LocalDate.now().plusDays(3), "1000", "0").getEffectiveStatus());
        assertEquals(DebtStatus.ACTIVE, debt(DebtStatus.ACTIVE, LocalDate.now(), "1000", "0").getEffectiveStatus());
        assertEquals(DebtStatus.ACTIVE, debt(DebtStatus.ACTIVE, null, "1000", "0").getEffectiveStatus());
        assertEquals(DebtStatus.PAID_OFF, debt(DebtStatus.PAID_OFF, LocalDate.now().minusDays(3), "1000", "1000").getEffectiveStatus());
        assertEquals(DebtStatus.CANCELLED, debt(DebtStatus.CANCELLED, LocalDate.now().minusDays(3), "1000", "0").getEffectiveStatus());
        // Stored OVERDUE whose due date was moved later is no longer overdue.
        assertEquals(DebtStatus.ACTIVE, debt(DebtStatus.OVERDUE, LocalDate.now().plusDays(5), "1000", "0").getEffectiveStatus());
        assertFalse(debt(DebtStatus.ACTIVE, LocalDate.now().minusDays(3), "1000", "1000").isOverdue());
    }
}
