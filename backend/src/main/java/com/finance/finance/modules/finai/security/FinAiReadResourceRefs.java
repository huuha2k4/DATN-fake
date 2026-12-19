package com.finance.finance.modules.finai.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.modules.finai.security.FinAiReadReceiptService.ResourceKind;
import com.finance.finance.modules.finai.security.FinAiReadReceiptService.ResourceRef;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.util.*;

@Component
@RequiredArgsConstructor
public class FinAiReadResourceRefs {
    private final ObjectMapper json;

    public Object withReceipt(Object result, String tool, String turn,
                              FinAiContextTokenService.ReadCapability capability,
                              FinAiReadReceiptService receipts) {
        if (!(result instanceof Map<?, ?> envelope) || !(envelope.get("evidence") instanceof Map<?, ?> evidence)) {
            return result;
        }
        JsonNode data = json.valueToTree(envelope.get("data"));
        JsonNode profiles = json.valueToTree(evidence.get("profiles"));
        Set<ResourceRef> refs = new LinkedHashSet<>();
        for (JsonNode profile : profiles) {
            switch (profile.path("scope").asText()) {
                case "OWNED_ACCOUNT" -> add(refs, ResourceKind.ACCOUNT, profile.path("resourceId"));
                case "GROUP" -> add(refs, ResourceKind.GROUP, profile.path("resourceId"));
                case "CHILD_SELF" -> add(refs, ResourceKind.CHILD_WALLET, profile.path("resourceId"));
                default -> { }
            }
            if ("child_wallets".equals(profile.path("name").asText()) && profile.path("resourceId").isTextual()) {
                UUID group = UUID.fromString(profile.path("resourceId").asText());
                for (JsonNode wallet : data.path("content")) {
                    // A deposit-only row carries the wallet's identity, which group membership already
                    // covers (the GROUP ref of this profile); only rows with the wallet's details need the
                    // child-or-guardian check of GROUP_CHILD_WALLET.
                    if ("DEPOSIT_ONLY".equals(wallet.path("access").asText())) continue;
                    if (wallet.path("id").isTextual()) refs.add(new ResourceRef(ResourceKind.GROUP_CHILD_WALLET,
                            UUID.fromString(wallet.path("id").asText()), group));
                }
            }
        }
        if ("get_groups".equals(tool)) {
            for (JsonNode group : data.path("content")) add(refs, ResourceKind.GROUP, group.path("id"));
        }
        if ("get_categories".equals(tool)) {
            for (JsonNode category : data) add(refs, ResourceKind.CATEGORY, category.path("id"));
        }
        switch (tool) {
            case "get_goals" -> addRows(refs, data, "goals", "goalId", ResourceKind.GOAL);
            case "get_debts" -> {
                addRows(refs, data, "debts", "debtId", ResourceKind.DEBT);
                addRows(refs, data, "calendarOccurrences", "debtId", ResourceKind.DEBT);
            }
            case "get_budgets" -> addRows(refs, data, "budgets", "budgetId", ResourceKind.BUDGET);
            case "get_schedules" -> {
                for (JsonNode row : data.path("content")) {
                    JsonNode id = row.path("id");
                    if (id.isIntegralNumber() && id.canConvertToLong() && id.asLong() > 0) {
                        refs.add(new ResourceRef(ResourceKind.SCHEDULE, new UUID(0, id.asLong())));
                    }
                }
            }
            default -> { }
        }
        for (JsonNode id : json.valueToTree(evidence.get("reportGoalIds"))) add(refs, ResourceKind.GOAL, id);
        for (JsonNode id : json.valueToTree(evidence.get("reportDebtIds"))) add(refs, ResourceKind.DEBT, id);
        for (JsonNode id : json.valueToTree(evidence.get("reportBudgetIds"))) add(refs, ResourceKind.BUDGET, id);
        // Analysis reads the principal's schedules by their numeric id, as get_schedules rows do.
        for (JsonNode id : json.valueToTree(evidence.get("reportScheduleIds"))) {
            if (id.isIntegralNumber() && id.canConvertToLong() && id.asLong() > 0) {
                refs.add(new ResourceRef(ResourceKind.SCHEDULE, new UUID(0, id.asLong())));
            }
        }
        if (capability.scope() == FinAiContextTokenService.Scope.PERSONAL) {
            for (JsonNode id : json.valueToTree(evidence.get("accountAggregateIds"))) add(refs, ResourceKind.ACCOUNT, id);
            for (JsonNode id : json.valueToTree(evidence.get("reportAccountIds"))) add(refs, ResourceKind.ACCOUNT, id);
            for (JsonNode id : json.valueToTree(evidence.get("reportGroupIds"))) add(refs, ResourceKind.GROUP, id);
            for (JsonNode id : json.valueToTree(evidence.get("reportCategoryIds"))) add(refs, ResourceKind.CATEGORY, id);
            if ("get_accounts".equals(tool)) {
                for (JsonNode row : data.path("accounts")) add(refs, ResourceKind.ACCOUNT, row.path("id"));
            } else if ("get_transactions".equals(tool)) {
                JsonNode transactions = data.path("transactions");
                if (!transactions.isArray()) transactions = transactions.path("transactions");
                for (JsonNode row : transactions) {
                    add(refs, ResourceKind.ACCOUNT, row.path("accountId"));
                    add(refs, ResourceKind.ACCOUNT, row.path("toAccountId"));
                }
            }
        }
        var copy = new LinkedHashMap<Object, Object>(evidence);
        try {
            copy.put("receipt", receipts.issue(turn, capability, tool, List.copyOf(refs), profiles));
        } catch (FinAiReadReceiptService.ReceiptTooLarge tooLarge) {
            // Without a receipt the READ still answers; its figures are simply not publishable as facts.
            org.slf4j.LoggerFactory.getLogger(FinAiReadResourceRefs.class)
                    .warn("FinAI READ {} returned without receipt: {} resources", tool, refs.size());
        }
        var output = new LinkedHashMap<Object, Object>(envelope);
        output.put("evidence", copy);
        return output;
    }

    private static void add(Set<ResourceRef> refs, ResourceKind kind, JsonNode id) {
        if (id.isTextual() && !id.asText().isBlank()) refs.add(new ResourceRef(kind, UUID.fromString(id.asText())));
    }

    private static void addRows(Set<ResourceRef> refs, JsonNode data, String field, String idAlias, ResourceKind kind) {
        for (JsonNode row : data.isArray() ? data : data.path(field)) {
            add(refs, kind, row.hasNonNull("id") ? row.path("id") : row.path(idAlias));
        }
    }
}
