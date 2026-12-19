package com.finance.finance.modules.analytics.service;

import com.finance.finance.common.enums.NotificationPriority;
import com.finance.finance.common.enums.NotificationType;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.analytics.client.AiAnalyticsClient;
import com.finance.finance.modules.notification.engine.NotificationInbox;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.HttpStatus;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.text.NumberFormat;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

@Service
@Slf4j
@RequiredArgsConstructor
@ConditionalOnProperty(name = "app.analytics.daily-briefing-enabled", havingValue = "true")
public class DailyBriefingService {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactions;
    private final FinancialSnapshotService snapshots;
    private final FinancialAnalysisDataService analysis;
    private final AiAnalyticsClient ai;
    private final NotificationInbox inbox;
    private final ObjectMapper json;

    private record Job(UUID id, UUID user, LocalDate date, String timezone) {}
    private record Published(UUID id, LocalDate localDate, String focus, boolean dismissed, String insight) {}
    public record Preferences(boolean enabled, boolean notifyAtEight) {}
    public record Insight(String observation, String alert, String suggestion, Long suggestedSpendVnd) {}
    public record Briefing(UUID id, LocalDate localDate, String focus, boolean dismissed,
                           FinancialSnapshotService.Cashflow yesterday, Insight insight) {}

    @Scheduled(scheduler = "briefingGenerationScheduler",
            fixedDelayString = "${app.analytics.daily-briefing-worker-delay-ms:15000}")
    public void generate() {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                UPDATE core.daily_financial_briefings SET status='FAILED',cooldown_until=now()+interval '15 minutes'
                WHERE status='GENERATING' AND started_at < now()-interval '5 minutes'
                """);
        try {
            var jobs = jdbc.query("""
                INSERT INTO core.daily_financial_briefings AS previous(id,user_id,local_date,timezone,notify_at,status)
                SELECT ?,u.id,local.observed::date,u.timezone,
                       (local.observed::date + time '08:00') AT TIME ZONE u.timezone,'GENERATING'
                FROM core.financial_briefing_preferences p
                JOIN core.users u ON u.id=p.user_id
                JOIN pg_timezone_names tz ON tz.name=u.timezone
                CROSS JOIN LATERAL (SELECT now() AT TIME ZONE tz.name AS observed) local
                WHERE p.enabled AND u.deleted_at IS NULL AND u.user_status='ACTIVE'
                  AND local.observed::time >= time '05:00'
                  AND NOT EXISTS (SELECT 1 FROM core.child_wallets w WHERE w.user_id=u.id AND w.deleted_at IS NULL)
                  AND NOT EXISTS (SELECT 1 FROM core.daily_financial_briefings b
                      WHERE b.user_id=u.id AND b.local_date=local.observed::date
                        AND (b.status<>'FAILED' OR b.cooldown_until>now()))
                  AND NOT EXISTS (SELECT 1 FROM core.daily_financial_briefings b
                      WHERE b.status='GENERATING' OR b.started_at > now()-interval '15 seconds')
                ORDER BY local.observed::time DESC,u.id LIMIT 1
                ON CONFLICT (user_id,local_date) DO UPDATE
                    SET id=EXCLUDED.id,timezone=EXCLUDED.timezone,notify_at=EXCLUDED.notify_at,
                        status='GENERATING',started_at=clock_timestamp(),cooldown_until=NULL
                    WHERE previous.status='FAILED'
                      AND (previous.cooldown_until IS NULL OR previous.cooldown_until<=now())
                RETURNING id,user_id,local_date,timezone
                """, (rs, row) -> new Job(rs.getObject("id", UUID.class), rs.getObject("user_id", UUID.class),
                rs.getObject("local_date", LocalDate.class), rs.getString("timezone")), id);
            if (!jobs.isEmpty()) complete(jobs.getFirst(), false);
        } catch (DuplicateKeyException conflict) {
            // A second instance won the existing unique in-flight worker index.
            log.debug("daily_briefing_worker_already_claimed");
        }
    }

    public Briefing generateForDevelopment(UUID principal, ZoneId timezone) {
        var jobs = jdbc.query("""
                INSERT INTO core.daily_financial_briefings(id,user_id,local_date,timezone,notify_at,status)
                SELECT ?,u.id,(now() AT TIME ZONE tz.name)::date,tz.name,now(),'GENERATING'
                FROM core.financial_briefing_preferences p JOIN core.users u ON u.id=p.user_id
                JOIN pg_timezone_names tz ON tz.name=u.timezone
                WHERE u.id=? AND p.enabled AND u.user_status='ACTIVE' AND u.deleted_at IS NULL
                  AND NOT EXISTS (SELECT 1 FROM core.child_wallets w WHERE w.user_id=u.id AND w.deleted_at IS NULL)
                  AND NOT EXISTS (SELECT 1 FROM core.daily_financial_briefings b
                      WHERE b.status='GENERATING'
                        OR b.started_at>now()-interval '15 seconds')
                ON CONFLICT DO NOTHING
                RETURNING id,user_id,local_date,timezone
                """, (rs, row) -> new Job(rs.getObject("id", UUID.class), rs.getObject("user_id", UUID.class),
                rs.getObject("local_date", LocalDate.class), rs.getString("timezone")), UUID.randomUUID(), principal);
        if (!jobs.isEmpty()) complete(jobs.getFirst(), true);
        var current = today(principal, timezone);
        if (current == null) {
            throw new BusinessException("Chưa tạo được bản tin thử. Kiểm tra cài đặt và trạng thái bản tin hôm nay.",
                    "BRIEFING_NOT_READY", HttpStatus.CONFLICT);
        }
        sendDue();
        return current;
    }

    private void complete(Job job, boolean interactive) {
        try {
            var snapshot = snapshots.forBriefing(job.user(), ZoneId.of(job.timezone()), Instant.now());
            if (!snapshot.snapshot().cashflow().get("currentMonth").window().toDate().equals(job.date())) {
                fail(job, false);
                return;
            }
            var insight = generateInsight(job, snapshot);
            jdbc.update("""
                    UPDATE core.daily_financial_briefings SET status='READY',insight=CAST(? AS jsonb)
                    WHERE id=? AND status='GENERATING'
                    """, json.writeValueAsString(insight), job.id());
        } catch (RuntimeException | JsonProcessingException error) {
            fail(job, true);
            log.warn("daily_briefing_generation_failed category={}", error.getClass().getSimpleName());
            if (interactive) {
                if (error instanceof BusinessException business) throw business;
                throw new BusinessException("Bản tin chưa tạo được do lỗi xử lý.",
                        "BRIEFING_PROCESSING_FAILED", HttpStatus.BAD_GATEWAY);
            }
        }
    }

    private Insight generateInsight(Job job, FinancialSnapshotService.BriefingSnapshot snapshot) {
        Map<String, Object> request = new HashMap<>();
        request.put("snapshot", snapshot);
        try {
            request.put("analysis", analysis.read(job.user(), job.date()));
        } catch (RuntimeException error) {
            log.warn("daily_briefing_core_unavailable category={}", error.getClass().getSimpleName());
        }
        try {
            var insight = json.convertValue(ai.post("/api/internal/daily-briefing", job.user(), request), Insight.class);
            if (insight != null && insight.observation() != null && !insight.observation().isBlank()
                    && insight.suggestion() != null && !insight.suggestion().isBlank()) return insight;
        } catch (BusinessException | IllegalArgumentException error) {
            log.warn("daily_briefing_service_fallback category={}", error.getClass().getSimpleName());
        }
        var week = snapshot.snapshot().cashflow().get("last7Days");
        if (week.incomeCount() + week.expenseCount() == 0) {
            return new Insight("Chưa ghi nhận thu chi cá nhân VND trong 7 ngày đã khép lại.", null,
                    "Ghi các khoản thu chi còn thiếu để có dữ liệu so sánh.", null);
        }
        var format = NumberFormat.getIntegerInstance(Locale.forLanguageTag("vi-VN"));
        return new Insight("Trong 7 ngày đã khép lại, thu cá nhân VND ghi " + format.format(week.income())
                + " ₫ và chi " + format.format(week.expense()) + " ₫.", null,
                "Đối chiếu giao dịch mới với sao kê để giữ dữ liệu thu chi chính xác.", null);
    }

    private void fail(Job job, boolean backoff) {
        jdbc.update("""
                UPDATE core.daily_financial_briefings SET status='FAILED',
                    cooldown_until=CASE WHEN ? THEN now()+interval '15 minutes' END
                WHERE id=? AND status='GENERATING'
                """, backoff, job.id());
    }

    @Scheduled(fixedDelayString = "${app.analytics.daily-briefing-notify-delay-ms:5000}")
    public void sendDue() {
        transactions.executeWithoutResult(status -> {
            var due = jdbc.query("""
                    SELECT b.id,b.user_id,b.local_date,b.timezone FROM core.daily_financial_briefings b
                    JOIN core.financial_briefing_preferences p ON p.user_id=b.user_id
                    JOIN core.users u ON u.id=b.user_id
                    WHERE p.enabled AND p.notify_at_eight AND u.deleted_at IS NULL AND u.user_status='ACTIVE'
                      AND u.timezone=b.timezone AND b.status='READY' AND b.notified_at IS NULL
                      AND b.notify_at <= now() AND b.local_date=(now() AT TIME ZONE b.timezone)::date
                      AND NOT EXISTS (SELECT 1 FROM core.child_wallets w WHERE w.user_id=u.id AND w.deleted_at IS NULL)
                    ORDER BY b.notify_at,b.id LIMIT 50 FOR UPDATE OF b,p,u SKIP LOCKED
                    """, (rs, row) -> new Job(rs.getObject("id", UUID.class), rs.getObject("user_id", UUID.class),
                    rs.getObject("local_date", LocalDate.class), rs.getString("timezone")));
            for (Job job : due) {
                inbox.write(new NotificationInbox.Draft(job.user(), NotificationType.INSIGHT_GENERATED,
                        NotificationPriority.NORMAL, "Bản tin tài chính hôm nay",
                        "Mở Finora để xem gợi ý hôm nay.", "/dashboard?briefing=today", "Xem bản tin",
                        null, "daily-financial-briefing:" + job.date()), null);
                jdbc.update("UPDATE core.daily_financial_briefings SET notified_at=now() WHERE id=?", job.id());
            }
        });
    }

    public Briefing today(UUID user, ZoneId timezone) {
        var rows = jdbc.query("""
                SELECT b.id,b.local_date,b.focus,b.dismissed_at IS NOT NULL AS dismissed,b.insight::text AS insight
                FROM core.daily_financial_briefings b
                JOIN core.financial_briefing_preferences p ON p.user_id=b.user_id
                WHERE b.user_id=? AND b.local_date=? AND b.timezone=? AND p.enabled AND b.status='READY'
                  AND NOT EXISTS (SELECT 1 FROM core.child_wallets w WHERE w.user_id=b.user_id AND w.deleted_at IS NULL)
                """, (rs, row) -> new Published(rs.getObject("id", UUID.class),
                rs.getObject("local_date", LocalDate.class), rs.getString("focus"), rs.getBoolean("dismissed"),
                rs.getString("insight")),
                user, LocalDate.now(timezone), timezone.getId());
        if (rows.isEmpty()) return null;
        var row = rows.getFirst();
        return new Briefing(row.id(), row.localDate(), row.focus(), row.dismissed(),
                snapshots.yesterday(user, row.localDate()), readInsight(row.insight()));
    }

    private Insight readInsight(String content) {
        if (content == null) return null;
        try {
            return json.readValue(content, Insight.class);
        } catch (JsonProcessingException error) {
            throw new IllegalStateException("Invalid stored briefing content", error);
        }
    }

    public void dismiss(UUID user, UUID briefing, ZoneId timezone) {
        int updated = jdbc.update("""
                UPDATE core.daily_financial_briefings SET dismissed_at=coalesce(dismissed_at,now())
                WHERE id=? AND user_id=? AND local_date=? AND timezone=? AND status='READY'
                """, briefing, user, LocalDate.now(timezone), timezone.getId());
        if (updated == 0) throw new BusinessException("Không tìm thấy bản tin.", "BRIEFING_NOT_FOUND", HttpStatus.NOT_FOUND);
    }

    public Preferences preferences(UUID user) {
        return jdbc.query("SELECT enabled,notify_at_eight FROM core.financial_briefing_preferences WHERE user_id=?",
                (rs, row) -> new Preferences(rs.getBoolean(1), rs.getBoolean(2)), user).stream()
                .findFirst().orElseGet(() -> new Preferences(false, false));
    }

    public Preferences updatePreferences(UUID user, Preferences preferences) {
        boolean notify = preferences.enabled() && preferences.notifyAtEight();
        jdbc.update("""
                INSERT INTO core.financial_briefing_preferences(user_id,enabled,notify_at_eight) VALUES (?,?,?)
                ON CONFLICT(user_id) DO UPDATE SET enabled=EXCLUDED.enabled,notify_at_eight=EXCLUDED.notify_at_eight
                """, user, preferences.enabled(), notify);
        return new Preferences(preferences.enabled(), notify);
    }
}
