package com.finance.finance.modules.analytics.service;

import com.finance.finance.modules.transaction.repository.TransactionRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneId;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class FinancialSnapshotService {
    private final NamedParameterJdbcTemplate jdbc;
    private final TransactionRepository transactions;

    private static final String DIRECT_ACTIVITY = """
                AND NOT EXISTS (SELECT 1 FROM core.goal_contributions g WHERE g.transaction_id=t.id)
                AND NOT EXISTS (SELECT 1 FROM core.debt_payments d WHERE d.transaction_id=t.id)
                AND NOT (r.category_id IS NULL AND coalesce(t.description_raw,'')='Điều chỉnh số dư')
            """;

    public record Window(LocalDate fromDate, LocalDate toDate, boolean closed) {}
    public record Cashflow(Window window, BigDecimal income, BigDecimal expense, BigDecimal net,
                           long incomeCount, long expenseCount) {}
    public record Snapshot(int version, Instant asOf, String timezone, String scope, String currency,
                           Map<String, Cashflow> cashflow, String liquidityStatus) {}
    public record Scenario(String currency, BigDecimal assumedExpense, BigDecimal recordedLiquidBalance,
                           BigDecimal recordedBalanceAfterExpense, String affordability) {}
    public record LiquidWallet(UUID id, BigDecimal balance) {}
    public record BriefingSnapshot(Snapshot snapshot, BigDecimal recordedLiquidBalanceVnd,
                                   java.util.List<Map<String, Object>> activeBudgetPlans,
                                   Map<String, Object> activeGoals, Map<String, Object> obligations,
                                   java.util.List<Map<String, Object>> topDirectExpenseCategoriesThisMonth,
                                   int recordedLiquidWalletCount) {}

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public BriefingSnapshot forBriefing(UUID principal, ZoneId zone, Instant asOf) {
        var snapshot = read(principal, zone, asOf, false, true);
        var today = asOf.atZone(zone).toLocalDate();
        var args = Map.of("principal", principal, "today", today, "monthStart", today.withDayOfMonth(1),
                "through", today.plusDays(7));
        var wallets = liquidVndWallets(principal);
        var balance = wallets.stream().map(LiquidWallet::balance)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        var plans = jdbc.queryForList("""
                SELECT b.period_type, b.start_date::text AS start_date, b.end_date::text AS end_date,
                       b.total_amount AS plan_limit_vnd,
                       covered.spent AS covered_categories_spent_vnd,
                       covered.spent > b.total_amount AS covered_categories_over_plan_limit
                FROM core.budgets b
                LEFT JOIN LATERAL (
                    SELECT coalesce(sum(t.amount),0) AS spent
                    FROM core.personal_report_entries r
                    JOIN core.transactions t ON t.id=r.id AND t.user_id=r.user_id
                    WHERE r.user_id=b.user_id AND r.type='EXPENSE' AND t.currency_code='VND'
                      AND r.occurred_date BETWEEN b.start_date AND least(b.end_date,:today)
                """ + DIRECT_ACTIVITY + """
                      AND EXISTS (SELECT 1 FROM core.budget_items bi
                                  WHERE bi.budget_id=b.id AND bi.category_id=r.category_id)
                ) covered ON EXISTS (SELECT 1 FROM core.budget_items bi WHERE bi.budget_id=b.id)
                WHERE b.user_id=:principal AND b.group_id IS NULL AND b.deleted_at IS NULL AND b.currency_code='VND'
                  AND :today BETWEEN b.start_date AND b.end_date
                ORDER BY covered.spent > b.total_amount DESC NULLS LAST,
                         covered.spent / nullif(b.total_amount,0) DESC NULLS LAST,b.end_date,b.id LIMIT 8
                """, args);
        var goals = jdbc.queryForMap("""
                SELECT count(*) AS active_count, coalesce(sum(current_amount),0) AS recorded_saved_vnd,
                       coalesce(string_agg(id::text,','),'') AS personal_goal_ids,
                       coalesce(sum(greatest(target_amount-current_amount,0)),0) AS remaining_target_vnd
                FROM core.goals WHERE user_id=:principal AND group_id IS NULL AND deleted_at IS NULL
                 AND currency_code='VND' AND status='IN_PROGRESS'
                """, args);
        var obligations = jdbc.queryForMap("""
                SELECT count(*) AS borrowing_count_with_due_date_through_next_seven_days,
                       coalesce(sum(principal_amount-(paid_amount-interest_paid)),0) AS remaining_principal_on_those_borrowings_vnd,
                       (SELECT count(*) FROM core.schedules s WHERE s.user_id=:principal AND s.deleted_at IS NULL
                         AND s.status='ACTIVE' AND s.schedule_type='TRANSACTION'
                         AND s.template_transaction_type='EXPENSE' AND s.template_currency_code='VND'
                         AND s.next_occurrence_date BETWEEN :today AND :through)
                           AS scheduled_items_with_next_occurrence_in_window
                FROM core.debts WHERE user_id=:principal AND deleted_at IS NULL AND currency_code='VND'
                  AND debt_type='BORROWING' AND status IN ('ACTIVE','OVERDUE') AND due_date <= :through
                  AND principal_amount-(paid_amount-interest_paid) > 0
                """, args);
        var categories = jdbc.queryForList("""
                SELECT left(COALESCE(c.name,'Chưa phân loại'),100) AS category, sum(t.amount) AS spent_vnd
                FROM core.personal_report_entries r JOIN core.transactions t ON t.id=r.id AND t.user_id=r.user_id
                LEFT JOIN core.categories c ON c.id=r.category_id AND (c.user_id=:principal OR c.user_id IS NULL)
                WHERE r.user_id=:principal AND t.currency_code='VND' AND r.type='EXPENSE'
                  AND r.occurred_date BETWEEN :monthStart AND :today
                """ + DIRECT_ACTIVITY + """
                GROUP BY c.id,c.name ORDER BY sum(t.amount) DESC,c.id LIMIT 5
                """, args);
        return new BriefingSnapshot(snapshot, balance, plans, goals, obligations, categories, wallets.size());
    }

    public static Map<String, Window> windows(LocalDate today) {
        var month = YearMonth.from(today);
        var yesterday = today.minusDays(1);
        Map<String, Window> windows = new LinkedHashMap<>();
        windows.put("yesterday", new Window(yesterday, yesterday, true));
        windows.put("last7Days", new Window(today.minusDays(7), yesterday, true));
        windows.put("currentMonth", new Window(month.atDay(1), today, false));
        windows.put("previousMonth", new Window(month.minusMonths(1).atDay(1), month.atDay(1).minusDays(1), true));
        windows.put("last3CompleteMonths", new Window(month.minusMonths(3).atDay(1), month.atDay(1).minusDays(1), true));
        return windows;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Snapshot read(UUID principal, ZoneId zone, Instant asOf, boolean includeGroupShares) {
        return read(principal, zone, asOf, includeGroupShares, false);
    }

    private Snapshot read(UUID principal, ZoneId zone, Instant asOf, boolean includeGroupShares,
                          boolean briefingActivity) {
        var windows = windows(asOf.atZone(zone).toLocalDate());
        Map<String, Cashflow> cashflow = new LinkedHashMap<>();
        windows.forEach((name, window) -> cashflow.put(name, readWindow(principal, window, includeGroupShares,
                briefingActivity)));
        return new Snapshot(1, asOf, zone.getId(),
                includeGroupShares ? "PERSONAL_RECOGNIZED" : "PERSONAL_DIRECT", "VND", cashflow,
                "UNKNOWN_RESERVATIONS_NOT_RECONCILED");
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Snapshot forAdvisor(UUID principal, ZoneId zone, Instant asOf, LocalDate from, LocalDate to,
                               LocalDate comparisonFrom, LocalDate comparisonTo) {
        var snapshot = read(principal, zone, asOf, true);
        var today = asOf.atZone(zone).toLocalDate();
        var windows = new LinkedHashMap<>(snapshot.cashflow());
        windows.put("requested", readWindow(principal, new Window(from, to, to.isBefore(today)), true));
        if (comparisonFrom != null && comparisonTo != null) {
            windows.put("comparison", readWindow(principal,
                    new Window(comparisonFrom, comparisonTo, comparisonTo.isBefore(today)), true));
        }
        return new Snapshot(snapshot.version(), snapshot.asOf(), snapshot.timezone(), snapshot.scope(),
                snapshot.currency(), windows, snapshot.liquidityStatus());
    }

    public java.util.List<TransactionRepository.ReportSource> reportSources(UUID principal, Snapshot snapshot) {
        var start = snapshot.cashflow().get("last3CompleteMonths").window().fromDate();
        var end = snapshot.cashflow().get("currentMonth").window().toDate();
        return transactions.findFinAiReportSources(principal, start, end, null, false);
    }

    public Cashflow yesterday(UUID principal, LocalDate localDate) {
        return readWindow(principal, windows(localDate).get("yesterday"), false, true);
    }

    public java.util.List<LiquidWallet> liquidVndWallets(UUID principal) {
        return jdbc.query("""
                SELECT a.id,a.balance FROM core.accounts a
                WHERE a.user_id=:principal AND a.deleted_at IS NULL AND a.is_active
                  AND a.is_included_in_total AND a.currency_code='VND'
                  AND a.account_type IN ('CASH','BANK_ACCOUNT','E_WALLET','DEBIT_CARD')
                """, Map.of("principal", principal),
                (rs, row) -> new LiquidWallet(rs.getObject("id", UUID.class), rs.getBigDecimal("balance")));
    }

    public Scenario simulate(java.util.List<LiquidWallet> wallets, BigDecimal expense) {
        var balance = wallets.stream().map(LiquidWallet::balance).reduce(BigDecimal.ZERO, BigDecimal::add);
        return new Scenario("VND", expense, balance, balance.subtract(expense), "UNKNOWN_RESERVED_FUNDS_AND_DUE_OBLIGATIONS");
    }

    private Cashflow readWindow(UUID principal, Window window, boolean includeGroupShares) {
        return readWindow(principal, window, includeGroupShares, false);
    }

    private Cashflow readWindow(UUID principal, Window window, boolean includeGroupShares, boolean briefingActivity) {
        return jdbc.queryForObject("""
                SELECT coalesce(sum(coalesce(t.amount,s.amount)) FILTER (WHERE r.type='INCOME'),0) AS income,
                       coalesce(sum(coalesce(t.amount,s.amount)) FILTER (WHERE r.type='EXPENSE'),0) AS expense,
                       count(*) FILTER (WHERE r.type='INCOME') AS income_count,
                       count(*) FILTER (WHERE r.type='EXPENSE') AS expense_count
                FROM core.personal_report_entries r
                LEFT JOIN core.transactions t ON t.id=r.id AND t.user_id=r.user_id
                LEFT JOIN core.group_expense_splits s ON s.id=r.id AND s.user_id=r.user_id AND t.id IS NULL
                LEFT JOIN core.group_expenses e ON e.id=s.expense_id
                WHERE r.user_id=:principal AND r.occurred_date BETWEEN :start AND :end
                  AND (t.currency_code='VND' OR (:includeGroupShares AND e.currency='VND'))
                """ + (briefingActivity ? DIRECT_ACTIVITY : ""),
                Map.of("principal", principal, "start", window.fromDate(), "end", window.toDate(),
                "includeGroupShares", includeGroupShares), (rs, row) -> {
            var income = rs.getBigDecimal("income");
            var expense = rs.getBigDecimal("expense");
            return new Cashflow(window, income, expense, income.subtract(expense),
                    rs.getLong("income_count"), rs.getLong("expense_count"));
        });
    }
}
