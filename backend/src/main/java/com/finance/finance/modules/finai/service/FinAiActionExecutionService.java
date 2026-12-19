package com.finance.finance.modules.finai.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.audit.model.*;
import com.finance.finance.modules.audit.service.AuditEventRequest;
import com.finance.finance.modules.audit.service.SystemAuditService;
import com.finance.finance.modules.finai.entity.*;
import com.finance.finance.modules.finai.repository.*;
import com.finance.finance.modules.finai.tool.FinAiToolExecutor;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;
import java.time.Instant;
import java.util.*;

@Service
@RequiredArgsConstructor
public class FinAiActionExecutionService {
    private final FinAiPendingActionRepository actions;
    private final FinAiActionAuditRepository audits;
    private final FinAiToolExecutor executor;
    private final ObjectMapper objectMapper;

    @org.springframework.beans.factory.annotation.Autowired(required = false)
    private SystemAuditService systemAuditService;

    /** Business write and COMPLETED status commit in the same database transaction. */
    @Transactional
    public void execute(UUID userId, UUID actionId) {
        FinAiPendingAction action = actions.findOwnedForUpdate(actionId, userId)
                .orElseThrow(() -> new BusinessException("Action not found", "FINAI_ACTION_NOT_FOUND", HttpStatus.NOT_FOUND));
        if (Set.of(FinAiActionStatus.COMPLETED, FinAiActionStatus.CANCELLED, FinAiActionStatus.EXPIRED,
                FinAiActionStatus.FAILED, FinAiActionStatus.EXECUTING).contains(action.getStatus())) return;
        if (action.getStatus() != FinAiActionStatus.PENDING)
            throw new BusinessException("Action cannot be confirmed from status " + action.getStatus(), "FINAI_ACTION_STATE_INVALID", HttpStatus.CONFLICT);
        if (!action.getExpiresAt().isAfter(Instant.now())) {
            action.setStatus(FinAiActionStatus.EXPIRED); action.setError("Confirmation window expired");
            audit(action, "EXPIRED", action.getError()); return;
        }
        action.setStatus(FinAiActionStatus.CONFIRMED); action.setConfirmedAt(Instant.now());
        audit(action, "CONFIRMED", "Confirmed by authenticated user");
        action.setStatus(FinAiActionStatus.EXECUTING);
        try {
            Object result = executeAction(userId, action);
            action.setResultJson(objectMapper.writeValueAsString(result)); action.setExecutedAt(Instant.now());
            action.setStatus(FinAiActionStatus.COMPLETED); audit(action, "EXECUTED", "Business service completed");
            if (systemAuditService != null) {
                systemAuditService.record(AuditEventRequest.builder()
                        .eventId(UUID.nameUUIDFromBytes(("finai_exec:" + action.getId()).getBytes(java.nio.charset.StandardCharsets.UTF_8)))
                        .eventType(AuditEventType.FINAI_ACTION_EXECUTED)
                        .actorId(userId)
                        .subjectUserId(userId)
                        .source(AuditSource.FINAI)
                        .correlationId("finai-" + action.getId())
                        .resourceType("FINAI_ACTION")
                        .resourceId(action.getId())
                        .metadata(Map.of("toolName", action.getToolName()))
                        .build());
            }
        } catch (Exception ex) {
            throw new FinAiExecutionException(failureCode(ex), ex);
        }
    }

    /** Runs after the write transaction rolled back, so FAILED is durable without partial business data. */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markFailed(UUID userId, UUID actionId, String failureCode) {
        FinAiPendingAction action = actions.findOwnedForUpdate(actionId, userId)
                .orElseThrow(() -> new BusinessException("Action not found", "FINAI_ACTION_NOT_FOUND", HttpStatus.NOT_FOUND));
        if (action.getStatus() != FinAiActionStatus.PENDING) return;
        action.setStatus(FinAiActionStatus.FAILED);
        action.setExecutedAt(null);
        Failure failure = Arrays.stream(Failure.values())
                .filter(value -> value.name().equals(failureCode))
                .findFirst().orElse(Failure.FINAI_EXECUTION_FAILED);
        action.setError(failure.message);
        audit(action, "FAILED", failure.name() + " " + failure.message);
        if (systemAuditService != null) {
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.FINAI_ACTION_EXECUTION_FAILED)
                    .outcome(AuditOutcome.FAILURE)
                    .severity(AuditSeverity.WARNING)
                    .actorId(userId)
                    .subjectUserId(userId)
                    .source(AuditSource.FINAI)
                    .correlationId("finai-" + action.getId())
                    .resourceType("FINAI_ACTION")
                    .resourceId(action.getId())
                    .reasonCode(failure.name())
                    .metadata(Map.of("toolName", action.getToolName()))
                    .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                    .build());
        }
    }

    private void audit(FinAiPendingAction action, String event, String detail) {
        actions.save(action);
        audits.save(FinAiActionAuditLog.builder().actionId(action.getId()).userId(action.getUserId())
                .toolName(action.getToolName()).event(event).status(action.getStatus().name()).detail(detail).build());
    }
    private Object executeAction(UUID userId, FinAiPendingAction action) throws com.fasterxml.jackson.core.JsonProcessingException {
        var args = arguments(action);
        if ("create_budget".equals(action.getToolName())) {
            var preview = objectMapper.readTree(action.getPreviewJson()).path("preview");
            if (preview.path("allocationRevision").isTextual()) {
                return executor.executeMonthlyBudgetProposal(userId, args, preview.path("allocationRevision").asText());
            }
            if ("MERGE".equals(preview.path("budgetOperation").asText())) {
                return executor.executeBudgetProposal(userId, args, UUID.fromString(preview.path("targetBudgetId").asText()));
            }
            if ("CREATE".equals(preview.path("budgetOperation").asText())) {
                return executor.executeBudgetProposal(userId, args, null);
            }
        }
        return executor.executeWrite(userId, action.getToolName(), args);
    }

    private Map<String, Object> arguments(FinAiPendingAction action) {
        try { return objectMapper.readValue(action.getArgumentsJson(), new TypeReference<>() {}); }
        catch (Exception e) { throw new FinAiExecutionException("Invalid stored action", e); }
    }
    private String failureCode(Exception exception) {
        if (exception instanceof BusinessException business) {
            return switch (business.getStatus()) {
                case UNAUTHORIZED, FORBIDDEN, NOT_FOUND -> Failure.FINAI_EXECUTION_ACCESS_DENIED.name();
                case CONFLICT -> Failure.FINAI_EXECUTION_CONFLICT.name();
                case BAD_REQUEST, UNPROCESSABLE_ENTITY -> Failure.FINAI_EXECUTION_REJECTED.name();
                default -> Failure.FINAI_EXECUTION_FAILED.name();
            };
        }
        return Failure.FINAI_EXECUTION_FAILED.name();
    }

    private enum Failure {
        FINAI_EXECUTION_ACCESS_DENIED("Access to the resource was denied."),
        FINAI_EXECUTION_CONFLICT("Resource state changed before execution."),
        FINAI_EXECUTION_REJECTED("The business operation was rejected."),
        FINAI_EXECUTION_FAILED("The operation could not be completed.");

        private final String message;

        Failure(String message) {
            this.message = message;
        }
    }
}

