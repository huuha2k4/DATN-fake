package com.finance.finance.modules.finai.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.time.Instant;
import java.time.LocalDate;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Private Chat metadata. References describe a query and never grant resource access. */
public final class FinAiIntentContext {
    public static final String METADATA_KEY = "intentContextV1";
    public static final String INITIAL = "initial";
    private static final Set<String> OPS = Set.of("transactions", "accounts", "overview", "budgets", "goals",
            "debts", "schedules", "categories", "groups", "child_wallet", "profile");
    private static final Set<String> SCOPES = Set.of("PERSONAL", "GROUP", "CHILD_SELF", "CHILD_GUARDIAN", "UNRESOLVED");
    private static final Set<String> SLOT_KEYS = Set.of("period", "comparison", "wallet", "category", "subject", "debtDirection");

    private static final Set<String> OVERVIEW_METRICS = Set.of("expense_total", "category_rank", "category_share");
    private static final Set<String> BUDGET_METRICS = Set.of("budget_balance", "budget_over", "budget_count", "budget_active",
            "budget_item_count", "budget_item_active_count", "budget_item_list");

    private FinAiIntentContext() {}

    private static final ObjectMapper PRIVATE_JSON = new ObjectMapper();

    public record Request(int schemaVersion, String baseRevision, Map<String, Object> state) {}
    public record State(int schemaVersion, String baseRevision, String stateRevision, String updatedAt,
                        String expiresAt, JsonNode focus, List<?> unresolved, JsonNode lastSuccessfulQuery) {}

    public static String revision(Instant updatedAt) {
        return updatedAt == null ? INITIAL : updatedAt.toString();
    }

    public static State published(JsonNode delta, String base, Instant publishedAt) {
        if (!fields(delta, Set.of("schemaVersion", "baseRevision", "focus"))
                || !version(delta) || !delta.path("baseRevision").isTextual()
                || !base.equals(delta.path("baseRevision").textValue()) || !focus(delta.path("focus"))) {
            return null;
        }
        JsonNode query = delta.path("focus");
        return new State(1, base, revision(publishedAt), publishedAt.toString(),
                publishedAt.plusSeconds(1800).toString(), query, List.of(), query);
    }

    public static Request request(String revision, JsonNode state, Instant now) {
        if (!fields(state, Set.of("schemaVersion", "baseRevision", "stateRevision", "updatedAt", "expiresAt",
                "focus", "unresolved", "lastSuccessfulQuery"))
                || !version(state) || !revision.equals(state.path("stateRevision").textValue())
                || !focus(state.path("focus")) || !state.path("focus").equals(state.path("lastSuccessfulQuery"))
                || !state.path("unresolved").isArray() || !state.path("unresolved").isEmpty()) {
            return new Request(1, revision, null);
        }
        try {
            Instant updated = Instant.parse(state.path("updatedAt").textValue());
            Instant expiry = Instant.parse(state.path("expiresAt").textValue());
            if (updated.isAfter(now) || !expiry.equals(updated.plusSeconds(1800)) || !expiry.isAfter(now)) {
                return new Request(1, revision, null);
            }
        } catch (RuntimeException invalid) {
            return new Request(1, revision, null);
        }
        return new Request(1, revision, PRIVATE_JSON.convertValue(state, new TypeReference<>() {}));
    }

    private static boolean focus(JsonNode query) {
        if (!fields(query, Set.of("operation", "scopeRef", "filters", "timeSpec", "previousTimeSpec", "slots", "turnRef", "answered", "unanswered"))
                || !enumValue(query.path("operation"), OPS) || !enumValue(query.path("scopeRef"), SCOPES)
                || !token(query.path("turnRef")) || !period(query.path("timeSpec")) || !period(query.path("previousTimeSpec"))) {
            return false;
        }
        Set<String> metrics = switch (query.path("operation").textValue()) {
            case "overview" -> OVERVIEW_METRICS;
            case "budgets" -> BUDGET_METRICS;
            default -> Set.of();
        };
        Set<String> recorded = new HashSet<>();
        for (String key : List.of("answered", "unanswered")) {
            var values = query.path(key);
            if (values.isMissingNode()) continue;
            if (!values.isArray() || values.size() > metrics.size()) return false;
            for (JsonNode value : values) {
                if (!enumValue(value, metrics) || !recorded.add(value.textValue())) return false;
            }
        }
        var filters = query.path("filters");
        if (!fields(filters, Set.of("wallet", "category", "debtDirection", "subject"))) return false;
        for (JsonNode label : filters) {
            if (!label.isTextual() || !label.textValue().matches("[\\p{L}\\p{N}_ .&-]{1,80}")
                    || label.textValue().chars().filter(Character::isDigit).count() >= 6) return false;
        }
        var slots = query.path("slots");
        if (!fields(slots, SLOT_KEYS)) return false;
        var keys = slots.fieldNames();
        while (keys.hasNext()) {
            String key = keys.next();
            JsonNode slot = slots.path(key);
            JsonNode expected = "period".equals(key) ? query.path("timeSpec") : filters.path(key);
            if (expected.isMissingNode() || !fields(slot, Set.of("value", "status", "origin", "ref", "verifiedBy"))
                    || !slot.path("value").equals(expected) || !"RESOLVED".equals(slot.path("status").textValue())
                    || !enumValue(slot.path("origin"), Set.of("INHERITED", "BACKEND_READ"))
                    || !"TOOL_RESULT".equals(slot.path("verifiedBy").textValue())) return false;
            var ref = slot.path("ref");
            if (!fields(ref, Set.of("turnRef", "span", "parentSlotRef", "optionRef", "evidenceRef", "ruleId"))
                    || !token(ref.path("turnRef")) || !(ref.path("parentSlotRef").isNull()
                    || enumValue(ref.path("parentSlotRef"), SLOT_KEYS))
                    || !ref.path("span").isNull() || !ref.path("optionRef").isNull()
                    || !ref.path("evidenceRef").isNull() || !ref.path("ruleId").isNull()) return false;
        }
        return true;
    }

    private static boolean period(JsonNode value) {
        if (value.isNull() || value.isMissingNode()) return true;
        if (!fields(value, Set.of("start", "end"))) return false;
        try {
            return !LocalDate.parse(value.path("start").textValue()).isAfter(LocalDate.parse(value.path("end").textValue()));
        } catch (RuntimeException invalid) {
            return false;
        }
    }

    private static boolean token(JsonNode value) {
        return value.isTextual() && value.textValue().matches("[A-Za-z0-9_-]{1,64}");
    }

    private static boolean enumValue(JsonNode value, Set<String> allowed) {
        return value.isTextual() && allowed.contains(value.textValue());
    }

    private static boolean fields(JsonNode value, Set<String> allowed) {
        if (value == null || !value.isObject()) return false;
        var keys = new HashSet<String>();
        value.fieldNames().forEachRemaining(keys::add);
        return allowed.containsAll(keys);
    }

    private static boolean version(JsonNode value) {
        return value.path("schemaVersion").isIntegralNumber() && value.path("schemaVersion").asInt() == 1;
    }
}
