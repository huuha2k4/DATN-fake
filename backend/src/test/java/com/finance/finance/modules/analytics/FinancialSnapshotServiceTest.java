package com.finance.finance.modules.analytics;

import com.finance.finance.modules.analytics.service.FinancialSnapshotService;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

class FinancialSnapshotServiceTest {
    @Test
    void separatesClosedDatesFromTheCurrentMonthAtYearBoundary() {
        var windows = FinancialSnapshotService.windows(LocalDate.of(2027, 1, 1));
        assertThat(windows.get("yesterday").toDate()).isEqualTo(LocalDate.of(2026, 12, 31));
        assertThat(windows.get("last7Days").fromDate()).isEqualTo(LocalDate.of(2026, 12, 25));
        assertThat(windows.get("last3CompleteMonths").fromDate()).isEqualTo(LocalDate.of(2026, 10, 1));
        assertThat(windows.get("previousMonth").closed()).isTrue();
        assertThat(windows.get("currentMonth").closed()).isFalse();
    }

    @Test
    void scenarioCalculatesBalanceWithoutDecidingAffordability() {
        var service = new FinancialSnapshotService(null, null);
        var scenario = service.simulate(List.of(
                new FinancialSnapshotService.LiquidWallet(UUID.randomUUID(), new BigDecimal("1500")),
                new FinancialSnapshotService.LiquidWallet(UUID.randomUUID(), new BigDecimal("500"))),
                new BigDecimal("2500"));
        assertThat(scenario.recordedBalanceAfterExpense()).isEqualByComparingTo("-500");
        assertThat(scenario.affordability()).startsWith("UNKNOWN");
    }
}
