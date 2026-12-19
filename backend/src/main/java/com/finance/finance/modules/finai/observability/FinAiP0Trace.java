package com.finance.finance.modules.finai.observability;

import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.audit.context.AuditContextHolder;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import java.util.UUID;
import java.util.regex.Pattern;

/** Opt-in diagnostics independent of caller-supplied request IDs and business payloads. */
public final class FinAiP0Trace implements AutoCloseable {
    public static final String HEADER = "X-FinAI-P0-Trace";
    public static final String TOOL_HEADER = "X-FinAI-P0-Tool";
    private static final Logger LOG = LoggerFactory.getLogger(FinAiP0Trace.class);
    private static final Pattern UUID_V4 = Pattern.compile(
            "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}");
    private static final ThreadLocal<String> TRACE = new ThreadLocal<>();

    private final String previous;

    private FinAiP0Trace(String id) {
        previous = TRACE.get();
        if (id == null) TRACE.remove();
        else TRACE.set(id);
    }

    public static FinAiP0Trace start() {
        return new FinAiP0Trace(enabled() ? UUID.randomUUID().toString() : null);
    }

    public static FinAiP0Trace join(String id) {
        return new FinAiP0Trace(enabled() ? validId(id) : null);
    }

    static String validId(String id) {
        return id != null && UUID_V4.matcher(id).matches() ? id : null;
    }

    public static String id() {
        return TRACE.get();
    }

    public static void stage(String stage, String outcome, long started) {
        String trace = id();
        if (trace == null) return;
        write("FINAI_P0 version=1 traceId={} stage={} outcome={} durationUs={}",
                trace, stage, outcome, (System.nanoTime() - started) / 1_000);
    }

    public static void tool(String span, String outcome, long started) {
        String trace = id();
        if (trace == null) return;
        write("FINAI_P0 version=1 traceId={} stage=spring_tool toolSpan={} outcome={} durationUs={}",
                trace, validId(span), outcome, (System.nanoTime() - started) / 1_000);
    }

    public static String failure(RuntimeException error, String fallback) {
        if (!(error instanceof BusinessException business) || business.getErrorCode() == null) return fallback;
        return switch (business.getErrorCode()) {
            case "AI_DRAFT_STALE", "FINAI_CONVERSATION_NOT_FOUND" -> "context_stale";
            case "FINAI_CONTEXT_EXPIRED", "FINAI_CONTEXT_INVALID", "FINAI_RESOURCE_FORBIDDEN" -> "context_denied";
            case "FINAI_SCHEMA_INVALID", "FINAI_TOOL_MODE_INVALID", "FINAI_TOOL_NOT_ALLOWED" -> "tool_schema_rejected";
            case "FINAI_STALE_PROPOSAL", "FINAI_STATE_CONFLICT" -> "resource_conflict";
            default -> fallback;
        };
    }

    private static void write(String format, Object... values) {
        // Global logging layout includes these MDC fields, which can originate with the client.
        String requestKey = AuditContextHolder.MDC_REQUEST_ID;
        String correlationKey = AuditContextHolder.MDC_CORRELATION_ID;
        String request = MDC.get(requestKey);
        String correlation = MDC.get(correlationKey);
        try {
            MDC.remove(requestKey);
            MDC.remove(correlationKey);
            LOG.info(format, values);
        } catch (RuntimeException ignored) {
            // Diagnostics are optional.
        } finally {
            if (request != null) MDC.put(requestKey, request);
            if (correlation != null) MDC.put(correlationKey, correlation);
        }
    }

    private static boolean enabled() {
        return "true".equals(System.getenv("FINAI_P0_TRACE"));
    }

    @Override
    public void close() {
        if (previous == null) TRACE.remove();
        else TRACE.set(previous);
    }
}
