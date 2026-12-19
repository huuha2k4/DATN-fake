package com.finance.finance.modules.analytics.service;

import com.finance.finance.modules.debt.entity.Debt;
import com.finance.finance.modules.debt.repository.DebtRepository;
import com.finance.finance.modules.goal.entity.Goal;
import com.finance.finance.modules.goal.repository.GoalRepository;
import com.finance.finance.modules.schedule.entity.Schedule;
import com.finance.finance.modules.schedule.repository.ScheduleRepository;
import com.finance.finance.modules.schedule.service.RecurrenceService;
import com.finance.finance.common.enums.ScheduleStatus;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.*;

/**
 * Read-only inputs of the FinAI Financial Analysis Core (Phase 2).
 *
 * Each figure keeps the source the business already uses for it:
 * - income and expense history: core.personal_report_entries with the VND rule of
 *   FinancialSnapshotService (transaction currency VND, or the group expense currency VND for a
 *   member split), so analysis and the Advisor snapshot add up the same rows;
 * - balances: core.accounts (AccountService's own fields);
 * - debts: the Debt entity (remaining = principal - (paid - interestPaid), as Debt.getRemainingAmount);
 * - goals: the Goal entity; schedules: Schedule + RecurrenceService.
 *
 * Rows of the report that are not consumption keep their kind instead of being dropped, so the
 * existing reports are never changed: GOAL_TRANSFER / GOAL_WITHDRAWAL (core.goal_contributions),
 * DEBT_PAYMENT / DEBT_COLLECTION (core.debt_payments) and BALANCE_ADJUSTMENT (AccountService's
 * uncategorised "Điều chỉnh số dư" transaction). Nothing here writes.
 */
@Service
@RequiredArgsConstructor
public class FinancialAnalysisDataService {
    public static final int VERSION = 1;
    public static final int HISTORY_MONTHS = 6;
    public static final int RECENT_DAYS = 120;
    public static final int RECENT_LIMIT = 600;
    public static final int HORIZON_DAYS = 180;

    private final NamedParameterJdbcTemplate jdbc;
    private final DebtRepository debts;
    private final GoalRepository goals;
    private final ScheduleRepository schedules;
    private final RecurrenceService recurrence;

    private static final String REPORT_ROWS = """
            FROM core.personal_report_entries r
            LEFT JOIN core.transactions t ON t.id=r.id AND t.user_id=r.user_id
            LEFT JOIN core.group_expense_splits s ON s.id=r.id AND s.user_id=r.user_id AND t.id IS NULL
            LEFT JOIN core.group_expenses e ON e.id=s.expense_id
            LEFT JOIN core.categories c ON c.id=r.category_id
            WHERE r.user_id=:principal AND r.occurred_date BETWEEN :start AND :end
            """;
    private static final String VND = " AND (t.currency_code='VND' OR (t.id IS NULL AND e.currency='VND')) ";
    private static final String KIND = """
            CASE WHEN t.id IS NULL THEN 'REGULAR'
                 WHEN EXISTS (SELECT 1 FROM core.goal_contributions g WHERE g.transaction_id=t.id)
                      THEN CASE WHEN r.type='EXPENSE' THEN 'GOAL_TRANSFER' ELSE 'GOAL_WITHDRAWAL' END
                 WHEN EXISTS (SELECT 1 FROM core.debt_payments d WHERE d.transaction_id=t.id)
                      THEN CASE WHEN r.type='EXPENSE' THEN 'DEBT_PAYMENT' ELSE 'DEBT_COLLECTION' END
                 WHEN r.category_id IS NULL AND t.description_raw='Điều chỉnh số dư' THEN 'BALANCE_ADJUSTMENT'
                 ELSE 'REGULAR' END
            """;

    public record Window(LocalDate fromDate, LocalDate toDate) {}

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Map<String, Object> read(UUID principal, LocalDate today) {
        // Small aggregates over the report view, whose planner cost estimate crosses the JIT threshold:
        // compiling costs far more than running (measured 70-100 ms vs 16 ms on 5k rows). The same view
        // behind a server-prepared statement falls back to a generic plan that is ~10x slower than the
        // custom one (75 ms vs 6 ms). Both settings are transaction-local (is_local=true): they end with
        // the surrounding read-only transaction, so no other query, connection or report is affected.
        jdbc.queryForList("SELECT set_config('jit','off',true), set_config('plan_cache_mode','force_custom_plan',true)",
                Map.of());
        YearMonth current = YearMonth.from(today);
        LocalDate start = current.minusMonths(HISTORY_MONTHS).atDay(1);
        LocalDate recentStart = today.minusDays(RECENT_DAYS - 1L);
        LocalDate horizonEnd = today.plusDays(HORIZON_DAYS);
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("version", VERSION);
        out.put("currency", "VND");
        out.put("today", today);
        out.put("history", new Window(start, today));
        out.put("recentWindow", new Window(recentStart, today));
        out.put("horizon", new Window(today, horizonEnd));
        out.put("categoryMonths", categoryMonths(principal, start, today));
        out.put("recentRows", recentRows(principal, recentStart, today));
        out.put("coverage", coverage(principal, start, today));
        out.put("accounts", accounts(principal));
        out.put("debts", debtRows(principal));
        out.put("goals", goalRows(principal));
        out.put("goalContributions", goalContributions(principal, start, today));
        out.put("scheduleOccurrences", scheduleOccurrences(principal, today, horizonEnd));
        return out;
    }

    /** Month x type x category x kind totals, one aggregate query (no N+1). */
    private List<Map<String, Object>> categoryMonths(UUID principal, LocalDate start, LocalDate end) {
        return jdbc.queryForList("""
                SELECT to_char(r.occurred_date,'YYYY-MM') AS "month", r.type AS "type",
                       r.category_id AS "categoryId", c.code AS "categoryCode", c.name AS "categoryName",
                       c.is_essential AS "essential", (t.id IS NULL) AS "groupShare",
                       """ + KIND + """
                        AS "kind", sum(coalesce(t.amount,s.amount)) AS "amount", count(*) AS "count"
                """ + REPORT_ROWS + VND + """
                GROUP BY 1,2,3,4,5,6,7,8 ORDER BY 1,2,9 DESC
                """, Map.of("principal", principal, "start", start, "end", end));
    }

    public static final List<String> RECENT_COLUMNS = List.of("date", "type", "categoryId", "amount", "groupShare", "kind");

    /**
     * Recent rows for robust outlier screening and day-of-month patterns, columnar (one header, then
     * tuples in RECENT_COLUMNS order) to keep the payload small. Dates are the stored local date (yyyy-MM-dd).
     */
    private Map<String, Object> recentRows(UUID principal, LocalDate start, LocalDate end) {
        List<List<Object>> rows = jdbc.query("""
                SELECT to_char(r.occurred_date,'YYYY-MM-DD') AS "date", r.type AS "type", r.category_id AS "categoryId",
                       coalesce(t.amount,s.amount) AS "amount", (t.id IS NULL) AS "groupShare",
                       """ + KIND + """
                        AS "kind"
                """ + REPORT_ROWS + VND + """
                ORDER BY r.occurred_date DESC, r.id LIMIT :limit
                """, Map.of("principal", principal, "start", start, "end", end, "limit", RECENT_LIMIT + 1),
                (rs, i) -> {
                    List<Object> row = new ArrayList<>(RECENT_COLUMNS.size());
                    for (String column : RECENT_COLUMNS) row.add(rs.getObject(column));
                    return row;
                });
        boolean truncated = rows.size() > RECENT_LIMIT;
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("columns", RECENT_COLUMNS);
        out.put("rows", truncated ? rows.subList(0, RECENT_LIMIT) : rows);
        out.put("truncated", truncated);
        return out;
    }

    /** What the VND rule leaves out, so the core can say so instead of treating it as zero. */
    private Map<String, Object> coverage(UUID principal, LocalDate start, LocalDate end) {
        return jdbc.queryForMap("""
                SELECT count(*) FILTER (WHERE NOT (t.currency_code='VND' OR (t.id IS NULL AND e.currency='VND')))
                         AS "nonVndRows",
                       count(*) FILTER (WHERE r.category_id IS NULL AND r.type='EXPENSE') AS "uncategorizedExpenseRows",
                       to_char(min(r.occurred_date),'YYYY-MM-DD') AS "firstDate",
                       to_char(max(r.occurred_date),'YYYY-MM-DD') AS "lastDate",
                       (SELECT to_char(min(x.occurred_date),'YYYY-MM-DD') FROM core.personal_report_entries x WHERE x.user_id=:principal)
                         AS "firstEverDate",
                       (SELECT count(*) FROM core.transactions x WHERE x.user_id=:principal AND x.deleted_at IS NULL
                          AND x.is_excluded_from_report AND x.occurred_date BETWEEN :start AND :end) AS "excludedRows",
                       (SELECT count(*) FROM core.transactions x WHERE x.user_id=:principal AND x.deleted_at IS NULL
                          AND x.type='TRANSFER' AND x.occurred_date BETWEEN :start AND :end) AS "transferRows"
                """ + REPORT_ROWS, Map.of("principal", principal, "start", start, "end", end));
    }

    private List<Map<String, Object>> accounts(UUID principal) {
        return jdbc.queryForList("""
                SELECT a.id AS "id", a.account_type AS "accountType", a.balance AS "balance",
                       a.currency_code AS "currency", a.is_included_in_total AS "includedInTotal",
                       a.credit_limit AS "creditLimit"
                FROM core.accounts a
                WHERE a.user_id=:principal AND a.deleted_at IS NULL AND a.is_active
                ORDER BY a.account_type, a.id
                """, Map.of("principal", principal));
    }

    private List<Map<String, Object>> debtRows(UUID principal) {
        List<Map<String, Object>> rows = new ArrayList<>();
        for (Debt debt : debts.findAllByUserId(principal)) {
            if (debt.getDeletedAt() != null) continue;
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("id", debt.getId());
            row.put("debtType", debt.getDebtType());
            row.put("status", debt.getStatus());
            row.put("currency", debt.getCurrencyCode());
            row.put("principal", debt.getPrincipalAmount());
            row.put("paid", debt.getPaidAmount());
            row.put("interestPaid", debt.getInterestPaid());
            row.put("remaining", debt.getRemainingAmount());
            row.put("interestRate", debt.getInterestRate());
            row.put("interestType", debt.getInterestType());
            row.put("paymentFrequency", debt.getPaymentFrequency());
            row.put("paymentAmount", debt.getPaymentAmount());
            row.put("nextPaymentDate", debt.getNextPaymentDate());
            row.put("startDate", debt.getStartDate());
            row.put("dueDate", debt.getDueDate());
            row.put("accountId", debt.getAccountId());
            rows.add(row);
        }
        rows.sort(Comparator.comparing(row -> String.valueOf(row.get("id"))));
        return rows;
    }

    /**
     * Net monthly contribution per goal (withdrawals are stored negative), one aggregate query over the
     * same goals goalRows lists. contributed_at is a local timestamp, so its month is the local month.
     */
    private List<Map<String, Object>> goalContributions(UUID principal, LocalDate start, LocalDate end) {
        return jdbc.queryForList("""
                SELECT gc.goal_id AS "goalId", to_char(gc.contributed_at,'YYYY-MM') AS "month",
                       sum(gc.amount) AS "amount", count(*) AS "count"
                FROM core.goal_contributions gc JOIN core.goals g ON g.id=gc.goal_id
                WHERE g.user_id=:principal AND g.deleted_at IS NULL
                  AND gc.contributed_at >= :start AND gc.contributed_at < :endExclusive
                GROUP BY 1,2 ORDER BY 2,1
                """, Map.of("principal", principal, "start", start.atStartOfDay(),
                        "endExclusive", end.plusDays(1).atStartOfDay()));
    }

    private List<Map<String, Object>> goalRows(UUID principal) {
        List<Map<String, Object>> rows = new ArrayList<>();
        for (Goal goal : goals.findAllByUserId(principal)) {
            if (goal.getDeletedAt() != null) continue;
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("id", goal.getId());
            row.put("name", goal.getName());
            row.put("status", goal.getStatus());
            row.put("goalType", goal.getGoalType());
            row.put("priority", goal.getPriority());
            row.put("currency", goal.getCurrencyCode());
            row.put("targetAmount", goal.getTargetAmount());
            row.put("currentAmount", goal.getCurrentAmount());
            row.put("targetDate", goal.getTargetDate());
            row.put("createdDate", goal.getCreatedAt() == null ? null : goal.getCreatedAt().toLocalDate());
            row.put("autoSaveEnabled", goal.getAutoSaveEnabled());
            row.put("autoSaveAmount", goal.getAutoSaveAmount());
            row.put("autoSaveFrequency", goal.getAutoSaveFrequency());
            rows.add(row);
        }
        rows.sort(Comparator.comparing(row -> String.valueOf(row.get("id"))));
        return rows;
    }

    /**
     * Dated occurrences of the principal's ACTIVE schedules inside [today, end], from the schedule's
     * own next occurrence and RecurrenceService (the same rule engine the scheduler uses).
     */
    private List<Map<String, Object>> scheduleOccurrences(UUID principal, LocalDate today, LocalDate end) {
        List<Map<String, Object>> out = new ArrayList<>();
        for (Schedule schedule : schedules.findByUserIdAndStatus(principal, ScheduleStatus.ACTIVE,
                org.springframework.data.domain.Pageable.unpaged()).getContent()) {
            if (schedule.getDeletedAt() != null || schedule.getNextOccurrenceDate() == null) continue;
            List<LocalDate> dates = new ArrayList<>();
            LocalDate next = schedule.getNextOccurrenceDate();
            if (!next.isAfter(end)) dates.add(next);
            if (!next.isAfter(end)) {
                try {
                    for (LocalDate date : recurrence.calculateNextOccurrences(
                            schedule.getRecurrenceRule(), next, schedule.getStartDate(), 400)) {
                        if (date.isAfter(end)) break;
                        if (date.isAfter(next)) dates.add(date);
                    }
                } catch (RuntimeException invalidRule) {
                    // The first occurrence stays; later ones are unknown rather than guessed.
                }
            }
            for (LocalDate date : dates) {
                if (schedule.getEndDate() != null && date.isAfter(schedule.getEndDate())) break;
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("scheduleId", schedule.getId());
                row.put("scheduleType", schedule.getScheduleType());
                row.put("date", date);
                row.put("overdue", date.isBefore(today));
                row.put("transactionType", schedule.getTemplateTransactionType());
                row.put("amount", schedule.getTemplateAmount());
                row.put("currency", schedule.getTemplateCurrencyCode());
                row.put("categoryId", schedule.getTemplateCategoryId());
                row.put("accountId", schedule.getTemplateAccountId());
                row.put("toAccountId", schedule.getTemplateToAccountId());
                row.put("autoExecute", schedule.getAutoExecute());
                out.add(row);
            }
        }
        out.sort(Comparator.comparing(row -> (LocalDate) row.get("date")));
        return out;
    }
}
