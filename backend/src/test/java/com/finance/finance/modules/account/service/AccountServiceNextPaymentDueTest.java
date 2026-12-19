package com.finance.finance.modules.account.service;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.time.DateTimeException;
import java.time.LocalDate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

/** Credit card due dates: one card with a due day of 29-31 must never break the account list. */
class AccountServiceNextPaymentDueTest {

    @Test
    void formerFormulaThrowsInShortMonths() {
        // The former code built LocalDate.of(year, month, dueDay) for the current month.
        assertThrows(DateTimeException.class, () -> LocalDate.of(2027, 2, 31));
        assertThrows(DateTimeException.class, () -> LocalDate.of(2027, 4, 31));
        assertThrows(DateTimeException.class, () -> LocalDate.of(2027, 2, 29));
    }

    @ParameterizedTest(name = "due day {0} on {1} -> {2}")
    @CsvSource({
            // short February, non-leap and leap
            "31, 2027-02-10, 2027-02-28",
            "29, 2027-02-10, 2027-02-28",
            "30, 2028-02-10, 2028-02-29",
            "29, 2028-02-29, 2028-02-29",
            // 30-day months
            "31, 2027-04-05, 2027-04-30",
            "31, 2027-06-30, 2027-06-30",
            // already passed this month: next month, clamped
            "31, 2027-01-31, 2027-01-31",
            "30, 2027-01-31, 2027-02-28",
            "29, 2027-01-30, 2027-02-28",
            "30, 2027-03-31, 2027-04-30",
            "15, 2027-03-16, 2027-04-15",
            // year rollover
            "15, 2026-12-31, 2027-01-15",
            "31, 2026-12-31, 2026-12-31",
            "1, 2026-12-02, 2027-01-01",
            // ordinary
            "10, 2027-05-03, 2027-05-10",
            "10, 2027-05-10, 2027-05-10"
    })
    void nextDueIsAlwaysAValidDate(int dueDay, String today, String expected) {
        assertEquals(LocalDate.parse(expected), AccountService.nextPaymentDue(dueDay, LocalDate.parse(today)));
    }

    @Test
    void missingOrInvalidDueDayHasNoDueDate() {
        LocalDate today = LocalDate.parse("2027-02-10");
        assertNull(AccountService.nextPaymentDue(null, today));
        assertNull(AccountService.nextPaymentDue(0, today));
        assertNull(AccountService.nextPaymentDue(32, today));
    }

    @Test
    void everyDayOfTwoYearsWorksForEveryDueDay() {
        for (LocalDate day = LocalDate.parse("2027-01-01"); day.isBefore(LocalDate.parse("2029-01-01")); day = day.plusDays(1)) {
            for (int due = 1; due <= 31; due++) {
                LocalDate next = AccountService.nextPaymentDue(due, day);
                assertEquals(false, next.isBefore(day));
                assertEquals(true, next.isBefore(day.plusMonths(1).plusDays(1)));
            }
        }
    }
}
