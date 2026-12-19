package com.finance.finance.modules.finai.tool;

import com.finance.finance.modules.account.dto.response.AccountListResponse;
import com.finance.finance.modules.transaction.dto.response.TransactionListResponse;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FinAiReadEvidenceRepairTest {

    @SuppressWarnings("unchecked")
    static List<Map<String, Object>> profiles(Map<String, Object> descriptor) {
        return (List<Map<String, Object>>) descriptor.get("profiles");
    }

    static Map<String, Object> named(Map<String, Object> descriptor, String name) {
        return profiles(descriptor).stream().filter(p -> name.equals(p.get("name"))).findFirst().orElse(null);
    }

    @Test
    void accountListAlsoPublishesSpringTotalsAsUnfilteredAggregate() {
        var data = AccountListResponse.builder().accounts(List.of()).summary(AccountListResponse.AccountSummary.builder()
                .totalAssets(new BigDecimal("100")).build()).build();
        var descriptor = FinAiReadEvidence.describe("get_accounts", Map.of("accountType", "CASH"), data, null, null);
        assertEquals("EXHAUSTIVE", named(descriptor, "accounts").get("coverage"));
        var assets = named(descriptor, "assets");
        assertEquals("AGGREGATE", assets.get("coverage"));
        assertEquals(Map.of(), assets.get("filters"));
        assertEquals("VND", assets.get("currency"));
    }

    @Test
    void transactionSummaryCarriesItsPeriodAndListFilters() {
        var list = TransactionListResponse.builder().transactions(List.of())
                .summary(TransactionListResponse.SummaryDto.builder().totalIncome(BigDecimal.ZERO)
                        .totalExpense(new BigDecimal("50")).netCashFlow(new BigDecimal("-50")).transactionCount(1)
                        .fromDate(LocalDate.parse("2026-11-01")).toDate(LocalDate.parse("2026-11-30")).build())
                .build();
        var descriptor = FinAiReadEvidence.describe("get_transactions",
                Map.of("transactionType", "EXPENSE", "fromDate", "2026-11-01", "toDate", "2026-11-30"), list, null, null);
        var summary = named(descriptor, "transactionSummary");
        assertEquals("summary", summary.get("root"));
        assertEquals(Map.of("fromDate", LocalDate.parse("2026-11-01"), "toDate", LocalDate.parse("2026-11-30")), summary.get("period"));
        assertEquals(Map.of("transactionType", "EXPENSE"), summary.get("filters"));

        var nested = FinAiReadEvidence.describe("get_transactions", Map.of("fromDate", "2026-11-01", "toDate", "2026-11-30"),
                Map.of("transactions", list, "analysis", Map.of()), null, null);
        assertEquals("transactions.summary", named(nested, "transactionSummary").get("root"));
        assertEquals("analysis", named(nested, "transactionReport").get("root"));
        assertTrue(profiles(nested).stream().anyMatch(p -> "transactions".equals(p.get("name"))));
    }

    @Test
    void debtCalendarAlsoPublishesTheDebtsAndSummaryItCarries() {
        var payload = Map.<String, Object>of("period", Map.of(), "debts", List.of(), "summary", Map.of(),
                "calendarOccurrences", List.of(), "calendarOccurrenceCount", 0);
        var descriptor = FinAiReadEvidence.describe("get_debts",
                Map.of("debtType", "BORROWING", "fromDate", "2026-12-18", "toDate", "2026-12-18"), payload, null, null);
        assertEquals("EXHAUSTIVE", named(descriptor, "debtCalendar").get("coverage"));
        assertEquals(Map.of("debtType", "BORROWING"), named(descriptor, "debtList").get("filters"));
        assertEquals("AGGREGATE", named(descriptor, "debtSummary").get("coverage"));
        assertEquals(null, named(descriptor, "debtList").get("period"));
    }
}
