package com.finance.finance.modules.finai.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.common.service.IdempotencyService;
import com.finance.finance.modules.finai.client.FinAiAgentClient;
import com.finance.finance.modules.finai.client.FinAiIntentContext;
import com.finance.finance.modules.finai.dto.*;
import com.finance.finance.modules.finai.entity.*;
import com.finance.finance.modules.finai.repository.*;
import com.finance.finance.modules.finai.security.FinAiContextTokenService;
import com.finance.finance.modules.finai.security.FinAiFinalAuthorization;
import com.finance.finance.common.security.JwtAuthenticationFilter;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.finai.observability.FinAiP0Trace;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.time.Duration;
import java.text.Normalizer;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

@Slf4j
@Service
@RequiredArgsConstructor
public class FinAiChatService {
    private static final Duration DRAFT_TTL = Duration.ofMinutes(30);
    private record StoredDraft(FinAiClarification view, FinAiAgentClient.AgentDraft state) {}
    private final AiChatSessionRepository sessions;
    private final AiChatMessageRepository messages;
    private final FinAiActionService actionService;
    private final FinAiContextTokenService contextTokens;
    private final FinAiAgentClient agentClient;
    private final ObjectMapper objectMapper;
    private final PlatformTransactionManager transactionManager;
    private final IdempotencyService idempotencyService;
    private final ChildWalletRepository childWallets;
    private final FinAiFinalAuthorization publication;
    @Value("${app.finai.intent-context-enabled:true}")
    private boolean intentContextEnabled;
    private record ReplayRecord(FinAiChatResponse response, FinAiFinalAuthorization.Entitlement entitlement, String revision) {}

    public FinAiChatResponse chat(UUID userId, String timezone, FinAiChatRequest request) {
        return chat(userId, timezone, request, null);
    }

    public FinAiChatResponse chat(UUID userId, String timezone, FinAiChatRequest request, String idempotencyKey) {
        var attributes = RequestContextHolder.getRequestAttributes();
        var servletRequest = attributes instanceof ServletRequestAttributes servlet ? servlet.getRequest() : null;
        Instant accessExpiry = servletRequest == null ? null
                : (Instant) servletRequest.getAttribute(JwtAuthenticationFilter.AUTH_ACCESS_EXPIRY);
        UUID sessionId = servletRequest == null ? null
                : (UUID) servletRequest.getAttribute(JwtAuthenticationFilter.AUTH_SESSION_ID);
        return chatTurn(userId, timezone, request, idempotencyKey, sessionId, accessExpiry, null, null);
    }

    public FinAiChatResponse chatVoice(UUID userId, String timezone, FinAiChatRequest request, String key,
                                      UUID sessionId, Instant expiry, UUID voiceTurn, Instant deadline, Runnable commitGate,
                                      FinAiVoiceDecision.Proposal proposal) {
        var decision = FinAiVoiceDecision.parse(request.getMessage());
        if (decision != null) return voiceDecision(userId, sessionId, request, key, deadline, commitGate, decision, proposal);
        return chatTurn(userId, timezone, request, key, sessionId, expiry,
                new FinAiAgentClient.VoiceInput(1, voiceTurn, deadline.toEpochMilli()), commitGate);
    }

    public FinAiVoiceDecision.Proposal previousVoiceProposal(String storedJson) {
        try {
            var node = objectMapper.readTree(storedJson);
            if (node == null || !node.path("revision").isTextual() || !node.hasNonNull("response")) return null;
            var response = objectMapper.treeToValue(node.get("response"), FinAiChatResponse.class);
            if (!"ACTION_REQUIRED".equals(response.getType()) || response.getConversationId() == null
                    || response.getActions() == null || response.getActions().size() != 1) return null;
            var action = response.getActions().getFirst();
            return action != null && action.getStatus() == FinAiActionStatus.PENDING && action.getActionId() != null
                    ? new FinAiVoiceDecision.Proposal(response.getConversationId(), action.getActionId(),
                            node.get("revision").asText()) : null;
        } catch (com.fasterxml.jackson.core.JsonProcessingException | IllegalArgumentException ignored) {
            return null;
        }
    }

    @Transactional
    public FinAiVoiceDecision.Proposal voiceProposalAtBind(UUID userId, UUID conversationId) {
        if (conversationId == null) return null;
        var session = sessions.findByIdAndUserId(conversationId, userId).orElseThrow(FinAiChatService::staleDraft);
        var latest = messages.findTop20BySessionIdOrderByCreatedAtDesc(conversationId).stream().findFirst().orElse(null);
        if (latest == null || !"action_required".equals(latest.getKind()) || !canView(userId, latest, "entitlement")) return null;
        return actionService.byConversation(userId, conversationId).stream()
                .filter(action -> action.getStatus() == FinAiActionStatus.PENDING && action.getExpiresAt().isAfter(Instant.now())
                        && matchesVoiceProposal(latest, session, action.getActionId()))
                .map(action -> new FinAiVoiceDecision.Proposal(conversationId, action.getActionId(),
                        FinAiIntentContext.revision(session.getUpdatedAt())))
                .findFirst().orElse(null);
    }

    private FinAiChatResponse voiceDecision(UUID userId, UUID sessionId, FinAiChatRequest request, String key,
                                           Instant deadline, Runnable commitGate, FinAiVoiceDecision decision,
                                           FinAiVoiceDecision.Proposal proposal) {
        var transaction = new TransactionTemplate(transactionManager);
        transaction.setTimeout((int) Math.max(1, (Duration.between(Instant.now(), deadline).toMillis() + 999) / 1000));
        return transaction.execute(status -> {
            var conversationId = request.getConversationId();
            var saved = conversationId == null ? sessions.save(resolveSession(userId, request))
                    : sessions.findOwnedForUpdate(conversationId, userId).orElseThrow(FinAiChatService::staleDraft);
            var entitlement = publication.authorizeVoiceDecision(userId, sessionId);
            commitGate.run();
            var latest = messages.findTop20BySessionIdOrderByCreatedAtDesc(saved.getId()).stream().findFirst().orElse(null);
            var result = new FinAiAgentClient.AgentResponse();
            FinAiActionResponse action = null;
            if (proposal != null && proposal.conversationId().equals(saved.getId())
                    && proposal.revision().equals(FinAiIntentContext.revision(saved.getUpdatedAt()))
                    && matchesVoiceProposal(latest, saved, proposal.actionId()) && canView(userId, latest, "entitlement")) {
                action = actionService.decideByVoice(userId, saved.getId(), proposal.actionId(), decision);
            }
            result.setMessage(action == null ? "Lượt trước không có một đề xuất có thể xử lý bằng giọng nói. Bạn hãy kiểm tra thẻ đề xuất."
                    : action.getStatus() == FinAiActionStatus.COMPLETED && decision == FinAiVoiceDecision.CONFIRM
                        ? "Đề xuất đã được xác nhận và thực hiện."
                    : action.getStatus() == FinAiActionStatus.CANCELLED && decision == FinAiVoiceDecision.CANCEL
                        ? "Đề xuất đã được hủy."
                    : "Đề xuất không còn ở trạng thái có thể xử lý bằng giọng nói. Bạn hãy kiểm tra thẻ đề xuất.");
            var response = persistTurn(userId, request.getMessage(), saved, result, null, entitlement, null, null);
            if (action != null) {
                response.setType("ACTION_UPDATED");
                response.setActions(List.of(action));
            }
            commitGate.run();
            idempotencyService.completeFinAiChat(key, userId, new ReplayRecord(response, entitlement,
                    FinAiIntentContext.revision(saved.getUpdatedAt())), saved.getId());
            return response;
        });
    }

    private boolean matchesVoiceProposal(AiChatMessage latest, AiChatSession saved, UUID actionId) {
        if (latest == null || !"assistant".equals(latest.getAuthor()) || !"action_required".equals(latest.getKind())
                || !saved.getUpdatedAt().equals(latest.getCreatedAt()) || latest.getMetadataJson() == null) return false;
        try {
            var ids = objectMapper.readTree(latest.getMetadataJson()).path("actionIds");
            return ids.isArray() && ids.size() == 1 && actionId.toString().equals(ids.get(0).asText());
        } catch (com.fasterxml.jackson.core.JsonProcessingException ignored) {
            return false;
        }
    }

    private FinAiChatResponse chatTurn(UUID userId, String timezone, FinAiChatRequest request, String idempotencyKey,
                                       UUID sessionId, Instant accessExpiry, FinAiAgentClient.VoiceInput voice, Runnable commitGate) {
        long readStarted = System.nanoTime();
        AiChatSession session = resolveSession(userId, request);
        List<AiChatMessage> existing = request.getConversationId() == null ? List.of()
                : messages.findTop20BySessionIdOrderByCreatedAtDesc(session.getId()).reversed();
        List<FinAiAgentClient.HistoryItem> history = existing.stream()
                .map(m -> new FinAiAgentClient.HistoryItem(m.getAuthor(), visibleText(userId, m))).toList();
        StoredDraft activeDraft = existing.isEmpty() ? null : activeDraft(userId, existing.getLast());
        String submittedMessage = request.getMessage();
        String selectedResource = null;
        if (request.getDraftId() != null || request.getOptionId() != null) {
            if (activeDraft == null || !activeDraft.view().draftId().equals(request.getDraftId())) throw staleDraft();
            var draftId = activeDraft.view().draftId();
            var selected = activeDraft.view().options().stream()
                    .filter(option -> optionToken(draftId, option.id()).equals(request.getOptionId()))
                    .findFirst().orElseThrow(FinAiChatService::staleDraft);
            submittedMessage = selected.label();
            selectedResource = selected.id();
        }
        log.info("[FINAI_PIPELINE] stage=conversation_db_read durationMs={}", (System.nanoTime() - readStarted) / 1_000_000);
        UUID conversationId = session.getId() == null ? UUID.randomUUID() : session.getId();
        Instant expectedVersion = session.getUpdatedAt();
        FinAiP0Trace.stage("spring_context", "loaded", readStarted);
        boolean childWalletAccount = childWallets.findByUserId(userId).isPresent();
        var scope = childWalletAccount ? FinAiContextTokenService.Scope.CHILD_SELF : FinAiContextTokenService.Scope.PERSONAL;
        String contextToken = contextTokens.issue(userId, scope, accessExpiry, sessionId);
        FinAiTemporalContext temporalContext = FinAiTemporalContext.now(timezone);
        String baseRevision = FinAiIntentContext.revision(expectedVersion);
        var intentContext = intentContextEnabled
                ? FinAiIntentContext.request(baseRevision, existing.isEmpty() ? null : readableContext(userId, existing.getLast()),
                    Instant.now()) : null;
        FinAiAgentClient.AgentResponse ai = voice != null
                ? agentClient.chat(conversationId, submittedMessage, contextToken, history, temporalContext,
                        activeDraft == null ? null : activeDraft.state(), selectedResource, childWalletAccount, intentContext, voice)
                : intentContext != null
                ? agentClient.chat(conversationId, submittedMessage, contextToken, history, temporalContext,
                        activeDraft == null ? null : activeDraft.state(), selectedResource, childWalletAccount, intentContext)
                : childWalletAccount
                ? agentClient.chat(conversationId, submittedMessage, contextToken, history, temporalContext,
                        activeDraft == null ? null : activeDraft.state(), selectedResource, true)
                : activeDraft == null
                ? agentClient.chat(conversationId, submittedMessage, contextToken, history, temporalContext)
                : agentClient.chat(conversationId, submittedMessage, contextToken, history, temporalContext,
                        activeDraft.state(), selectedResource);
        long outputStarted = System.nanoTime();
        boolean outputAccepted = false;
        try {
            verifyScope(request, activeDraft, ai);
            outputAccepted = true;
        } finally {
            FinAiP0Trace.stage("spring_output_validation", outputAccepted ? "accepted" : "rejected", outputStarted);
        }
        String acceptedMessage = submittedMessage;
        String acceptedResource = selectedResource;
        StoredDraft draftAtStart = activeDraft;
        long writeStarted = System.nanoTime();
        String persistenceOutcome = "failed";
        try {
            var transaction = new TransactionTemplate(transactionManager);
            if (voice != null) {
                long remaining = voice.deadlineMs() - System.currentTimeMillis();
                if (remaining <= 0) throw new BusinessException("L??t tho?i ?? h?t th?i gian.",
                        "VOICE_TIMEOUT", HttpStatus.REQUEST_TIMEOUT);
                transaction.setTimeout((int) Math.max(1, (remaining + 999) / 1000));
            }
            FinAiChatResponse savedResponse = transaction.execute(status -> {
                AiChatSession saved = request.getConversationId() == null ? sessions.save(session)
                        : sessions.findOwnedForUpdate(conversationId, userId).orElseThrow(FinAiChatService::staleDraft);
                if (expectedVersion != null && !expectedVersion.equals(saved.getUpdatedAt())) throw staleDraft();
                if (accessExpiry != null && !Instant.now().isBefore(accessExpiry))
                    throw new BusinessException("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
                            "AUTHENTICATION_ERROR", HttpStatus.UNAUTHORIZED);
                var verified = contextTokens.verify(contextToken);
                if (!userId.equals(verified.userId()) || !sessionId.equals(verified.sessionId()) || verified.scope() != scope
                        || childWallets.findByUserId(userId).isPresent() != childWalletAccount)
                    throw new BusinessException("Phiên truy cập đã thay đổi.", "AUTHENTICATION_ERROR", HttpStatus.UNAUTHORIZED);
                long authorizationStarted = System.nanoTime();
                FinAiFinalAuthorization.Entitlement entitlement;
                String authorizationOutcome = "failed";
                try {
                    entitlement = publication.authorize(ai, contextToken, verified);
                    authorizationOutcome = "authorized";
                } finally {
                    FinAiP0Trace.stage("spring_final_authorization", authorizationOutcome, authorizationStarted);
                }
                if (request.getDraftId() != null && (!draftAtStart.view().expiresAt().isAfter(Instant.now())
                        || !publication.canViewChoice(userId, entitlementOf(existing.getLast(), "draftEntitlement"),
                        draftAtStart.view().field(), acceptedResource))) throw staleDraft();
                var previousDraftEntitlement = draftAtStart == null ? null : entitlementOf(existing.getLast(), "draftEntitlement");
                if (commitGate != null) commitGate.run();
                FinAiChatResponse response = persistTurn(userId, acceptedMessage, saved, ai, draftAtStart,
                        entitlement, previousDraftEntitlement, intentContext == null ? null : baseRevision);
                if (commitGate != null) commitGate.run();
                idempotencyService.completeFinAiChat(idempotencyKey, userId, new ReplayRecord(response, entitlement,
                        FinAiIntentContext.revision(saved.getUpdatedAt())), response.getConversationId());
                // A transaction waiting on a permission or persistence lock can outlive the turn.
                contextTokens.verify(contextToken);
                return response;
            });
            persistenceOutcome = "committed";
            log.info("[FINAI_PIPELINE] stage=conversation_db_write durationMs={}", (System.nanoTime() - writeStarted) / 1_000_000);
            return savedResponse;
        } catch (RuntimeException error) {
            persistenceOutcome = FinAiP0Trace.failure(error, "failed");
            throw error;
        } finally {
            FinAiP0Trace.stage("spring_persistence", persistenceOutcome, writeStarted);
        }
    }

    private FinAiChatResponse persistTurn(UUID userId, String userMessage, AiChatSession session,
                                          FinAiAgentClient.AgentResponse ai, StoredDraft previousDraft,
                                          FinAiFinalAuthorization.Entitlement entitlement,
                                          FinAiFinalAuthorization.Entitlement previousDraftEntitlement,
                                          String baseRevision) {
        if (ai.getMessage() == null || ai.getMessage().isBlank()) throw invalidAgentResponse();
        if (ai.getDraft() != null && ai.getProposals() != null && !ai.getProposals().isEmpty()) throw invalidAgentResponse();
        Instant now = Instant.now().truncatedTo(java.time.temporal.ChronoUnit.MICROS);
        Instant previous = session.getUpdatedAt().truncatedTo(java.time.temporal.ChronoUnit.MICROS);
        Instant userCreatedAt = now.isAfter(previous) ? now : previous.plusNanos(1_000);
        Instant assistantCreatedAt = userCreatedAt.plusNanos(1_000);
        messages.save(AiChatMessage.builder().sessionId(session.getId()).author("user").text(userMessage)
                .kind("normal").createdAt(userCreatedAt).build());
        List<FinAiActionResponse> pending = new ArrayList<>();
        if (ai.getProposals() != null) {
            if (ai.getProposals().size() > 5) throw new BusinessException("Too many proposed actions", "FINAI_TOOL_LIMIT", HttpStatus.BAD_REQUEST);
            for (FinAiAgentClient.Proposal proposal : ai.getProposals()) {
                if (proposal.getArguments() == null) throw new BusinessException("Missing proposal arguments", "FINAI_SCHEMA_INVALID", HttpStatus.BAD_REQUEST);
                pending.add(actionService.createPending(userId, session.getId(), proposal.getPlanId(), proposal.getToolName(), proposal.getArguments()));
            }
        }
        StoredDraft draft = filterDraft(userId, storedDraft(ai.getDraft()), entitlement);
        StoredDraft survivingDraft = ai.isPreserveDraft() && draft == null && pending.isEmpty()
                ? filterDraft(userId, previousDraft, previousDraftEntitlement) : null;
        boolean interrupted = survivingDraft != null;
        if (interrupted) draft = survivingDraft;
        String type = draft != null && !interrupted ? "CLARIFICATION" : pending.isEmpty() ? "MESSAGE"
                : pending.size() == 1 ? "ACTION_REQUIRED" : "MULTI_ACTION_REQUIRED";
        Map<String, Object> metadata = new LinkedHashMap<>();
        if (draft != null) {
            metadata.put("draft", draft);
            metadata.put("draftEntitlement", interrupted ? previousDraftEntitlement : entitlement);
        }
        metadata.put("entitlement", entitlement);
        if (baseRevision != null && draft == null && pending.isEmpty()) {
            var state = FinAiIntentContext.published(objectMapper.valueToTree(ai.getContextDelta()), baseRevision,
                    assistantCreatedAt);
            if (state != null) metadata.put(FinAiIntentContext.METADATA_KEY, state);
        }
        if (!pending.isEmpty()) {
            metadata.put("actionIds", pending.stream().map(FinAiActionResponse::getActionId).toList());
        }
        String metaJson;
        try {
            metaJson = metadata.isEmpty() ? null : objectMapper.writeValueAsString(metadata);
        } catch (com.fasterxml.jackson.core.JsonProcessingException error) {
            throw invalidAgentResponse();
        }

        messages.save(AiChatMessage.builder()
                .sessionId(session.getId())
                .author("assistant")
                .text(ai.getMessage())
                .kind(draft != null ? "clarification" : pending.isEmpty() ? "normal" : "action_required")
                .createdAt(assistantCreatedAt)
                .metadataJson(metaJson)
                .build());
        session.setUpdatedAt(assistantCreatedAt);
        sessions.save(session);
        return FinAiChatResponse.builder().type(type).conversationId(session.getId()).message(ai.getMessage())
                .clarification(draft == null ? null : publicChoices(draft.view())).actions(pending).build();
    }

    private String visibleText(UUID userId, AiChatMessage message) {
        return !"assistant".equals(message.getAuthor()) ? message.getText()
                : publication.visibleMessage(userId, entitlementOf(message, "entitlement"), message.getText());
    }

    private com.fasterxml.jackson.databind.JsonNode readableContext(UUID userId, AiChatMessage message) {
        if (!"assistant".equals(message.getAuthor()) || message.getMetadataJson() == null
                || !canView(userId, message, "entitlement")) return null;
        try {
            return objectMapper.readTree(message.getMetadataJson()).get(FinAiIntentContext.METADATA_KEY);
        } catch (com.fasterxml.jackson.core.JsonProcessingException invalid) {
            return null;
        }
    }

    private boolean canView(UUID userId, AiChatMessage message, String key) {
        return publication.canView(userId, entitlementOf(message, key));
    }

    private FinAiFinalAuthorization.Entitlement entitlementOf(AiChatMessage message, String key) {
        try {
            if (message.getMetadataJson() == null) return null;
            var node = objectMapper.readTree(message.getMetadataJson()).get(key);
            return node == null ? null : objectMapper.treeToValue(node, FinAiFinalAuthorization.Entitlement.class);
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            return null;
        }
    }

    @Transactional
    public FinAiChatResponse replay(UUID userId, String storedJson) throws com.fasterxml.jackson.core.JsonProcessingException {
        var node = objectMapper.readTree(storedJson);
        boolean versioned = node.hasNonNull("response");
        var old = objectMapper.treeToValue(versioned ? node.get("response") : node, FinAiChatResponse.class);
        var entitlement = versioned && node.hasNonNull("entitlement")
                ? objectMapper.treeToValue(node.get("entitlement"), FinAiFinalAuthorization.Entitlement.class) : null;
        String visibleMessage = publication.visibleMessage(userId, entitlement, old.getMessage());
        old.setMessage(visibleMessage);
        if (old.getClarification() != null) {
            var filtered = sessions.findByIdAndUserId(old.getConversationId(), userId)
                    .flatMap(session -> messages.findTop20BySessionIdOrderByCreatedAtDesc(session.getId()).stream().findFirst())
                    .map(message -> activeDraft(userId, message))
                    .filter(draft -> draft.view().draftId().equals(old.getClarification().draftId()))
                    .map(draft -> publicChoices(draft.view())).orElse(null);
            old.setClarification(filtered);
            if (filtered == null) old.setType("MESSAGE");
        }
        if (old.getActions() != null && !old.getActions().isEmpty()) {
            var visible = actionService.byConversation(userId, old.getConversationId()).stream()
                    .map(FinAiActionResponse::getActionId).collect(Collectors.toSet());
            var allowed = old.getActions().stream().filter(action -> visible.contains(action.getActionId())).toList();
            if (allowed.size() != old.getActions().size()) {
                old.setActions(allowed);
                old.setType(allowed.isEmpty() ? "MESSAGE" : allowed.size() == 1 ? "ACTION_REQUIRED" : "MULTI_ACTION_REQUIRED");
            }
        }
        return old;
    }

    private StoredDraft storedDraft(FinAiAgentClient.AgentDraft state) {
        if (state == null) return null;
        if (state.route() == null || state.field() == null || !state.field().matches("[A-Za-z][A-Za-z0-9_]{0,59}")
                || state.turns() == null || state.turns().isEmpty() || state.turns().size() > 8
                || state.turns().stream().anyMatch(turn -> turn == null || turn.length() > 4000)) {
            throw invalidAgentResponse();
        }
        List<FinAiClarification.Option> choices = state.options() == null ? List.of() : state.options().stream()
                .filter(option -> option != null && option.id() != null && option.id().matches("[A-Za-z0-9_-]{1,64}")
                        && option.label() != null && !option.label().isBlank() && option.label().length() <= 200)
                .distinct().limit(24).toList();
        return new StoredDraft(new FinAiClarification(UUID.randomUUID(), state.field(), Instant.now().plus(DRAFT_TTL), choices),
                new FinAiAgentClient.AgentDraft(state.route(), state.field(), state.turns(),
                        state.slots() == null ? Map.of() : state.slots(), choices));
    }

    private StoredDraft activeDraft(AiChatMessage message) {
        if (!"clarification".equals(message.getKind()) || message.getMetadataJson() == null) return null;
        try {
            StoredDraft draft = objectMapper.treeToValue(objectMapper.readTree(message.getMetadataJson()).get("draft"), StoredDraft.class);
            return draft != null && draft.view() != null && draft.view().expiresAt().isAfter(Instant.now()) ? draft : null;
        } catch (Exception error) {
            return null;
        }
    }

    private StoredDraft activeDraft(UUID userId, AiChatMessage message) {
        return filterDraft(userId, activeDraft(message), entitlementOf(message, "draftEntitlement"));
    }

    private StoredDraft filterDraft(UUID userId, StoredDraft draft, FinAiFinalAuthorization.Entitlement entitlement) {
        if (draft == null) return null;
        var visible = visibleChoices(userId, draft.view(), entitlement);
        if (visible == null) return null;
        var state = draft.state();
        return new StoredDraft(visible, new FinAiAgentClient.AgentDraft(
                state.route(), state.field(), state.turns(), state.slots(), visible.options()));
    }

    private FinAiClarification visibleChoices(UUID userId, FinAiClarification view,
                                              FinAiFinalAuthorization.Entitlement entitlement) {
        if (!view.expiresAt().isAfter(Instant.now())) return null;
        if (view.options().isEmpty()) return publication.canView(userId, entitlement) ? view : null;
        var options = view.options().stream()
                .filter(option -> publication.canViewChoice(userId, entitlement, view.field(), option.id())).toList();
        return options.isEmpty() ? null : new FinAiClarification(view.draftId(), view.field(), view.expiresAt(), options);
    }

    private static FinAiClarification publicChoices(FinAiClarification view) {
        var options = view.options().stream()
                .map(option -> new FinAiClarification.Option(optionToken(view.draftId(), option.id()),
                        option.label().replaceFirst("\\s+· mã [A-Za-z0-9_-]+$", ""))).toList();
        return new FinAiClarification(view.draftId(), view.field(), view.expiresAt(), options);
    }

    private static String optionToken(UUID draft, String resource) {
        byte[] material = (draft + ":" + resource).getBytes(java.nio.charset.StandardCharsets.UTF_8);
        return "opt_" + UUID.nameUUIDFromBytes(material).toString().replace("-", "");
    }

    private static void verifyScope(FinAiChatRequest request, StoredDraft draft, FinAiAgentClient.AgentResponse ai) {
        if (ai.getProposals() == null || ai.getProposals().isEmpty()) return;
        String evidence = request.getDraftId() == null ? request.getMessage()
                : String.join(" ", draft.state().turns());
        String folded = Normalizer.normalize(evidence.toLowerCase(Locale.ROOT), Normalizer.Form.NFD)
                .replaceAll("\\p{M}", "").replace('đ', 'd');
        boolean groupExpense = folded.matches("(?s).*\\b(?:chi tieu nhom|chi nhom|giao dich nhom|"
                + "quy (?:cua )?(?:nhom|chung|phong tro|gia dinh)|tien quy|chi ho|ca phong|"
                + "ghi vao nhom|group (?:expense|fund))\\b.*");
        for (var proposal : ai.getProposals()) {
            if (groupExpense && "create_transaction".equals(proposal.getToolName())) throw invalidAgentResponse();
        }
    }

    private static BusinessException invalidAgentResponse() {
        return new BusinessException("FinAI trả về phản hồi không hợp lệ.", "AI_INTERNAL_ERROR", HttpStatus.BAD_GATEWAY);
    }

    private static BusinessException staleDraft() {
        return new BusinessException("Hội thoại đã thay đổi hoặc lựa chọn đã hết hạn. Vui lòng tải lại hội thoại.",
                "AI_DRAFT_STALE", HttpStatus.CONFLICT);
    }

    @Transactional
    public FinAiConversationResponse getConversation(UUID userId, UUID conversationId) {
        AiChatSession session = sessions.findByIdAndUserId(conversationId, userId)
                .orElseThrow(() -> new BusinessException("Conversation not found", "FINAI_CONVERSATION_NOT_FOUND", HttpStatus.NOT_FOUND));

        List<FinAiActionResponse> allActions = actionService.byConversation(userId, conversationId);
        Map<UUID, FinAiActionResponse> actionMap = allActions.stream()
                .collect(Collectors.toMap(FinAiActionResponse::getActionId, Function.identity(), (a, b) -> a));

        List<AiChatMessage> rawMsgs = messages.findBySessionIdOrderByCreatedAtAsc(conversationId);
        Set<UUID> assignedActionIds = new HashSet<>();

        List<FinAiConversationResponse.Message> history = new ArrayList<>();
        for (AiChatMessage m : rawMsgs) {
            List<UUID> msgActionIds = new ArrayList<>();
            List<FinAiActionResponse> msgActions = new ArrayList<>();

            if (m.getMetadataJson() != null && !m.getMetadataJson().isBlank()) {
                try {
                    Map<String, Object> meta = objectMapper.readValue(m.getMetadataJson(), new TypeReference<>() {});
                    if (meta.containsKey("actionIds")) {
                        Object idsObj = meta.get("actionIds");
                        if (idsObj instanceof List<?> list) {
                            for (Object item : list) {
                                if (item != null) {
                                    UUID actId = UUID.fromString(item.toString());
                                    FinAiActionResponse act = actionMap.get(actId);
                                    if (act != null) {
                                        msgActionIds.add(actId);
                                        msgActions.add(act);
                                        assignedActionIds.add(actId);
                                    }
                                }
                            }
                        }
                    }
                } catch (Exception e) {
                    log.debug("Error parsing metadataJson for message {}", m.getId());
                }
            }

            StoredDraft draft = m == rawMsgs.getLast() ? activeDraft(userId, m) : null;
            history.add(FinAiConversationResponse.Message.builder()
                    .id(m.getId())
                    .author(m.getAuthor())
                    .text(visibleText(userId, m))
                    .kind(m.getKind())
                    .createdAt(m.getCreatedAt())
                    .actionIds(msgActionIds.isEmpty() ? null : msgActionIds)
                    .actions(msgActions.isEmpty() ? null : msgActions)
                    .clarification(draft == null ? null : publicChoices(draft.view()))
                    .build());
        }

        // Tương thích ngược với các tin nhắn cũ chưa có metadataJson
        List<FinAiActionResponse> unassigned = allActions.stream()
                .filter(a -> !assignedActionIds.contains(a.getActionId()))
                .toList();

        if (!unassigned.isEmpty()) {
            for (int i = history.size() - 1; i >= 0; i--) {
                FinAiConversationResponse.Message m = history.get(i);
                if ("assistant".equalsIgnoreCase(m.getAuthor())) {
                    List<FinAiActionResponse> existingActions = m.getActions() != null ? new ArrayList<>(m.getActions()) : new ArrayList<>();
                    existingActions.addAll(unassigned);
                    m.setActions(existingActions);
                    break;
                }
            }
        }

        return FinAiConversationResponse.builder()
                .conversationId(session.getId())
                .title(session.getTitle())
                .createdAt(session.getCreatedAt())
                .updatedAt(session.getUpdatedAt())
                .messages(history)
                .actions(allActions)
                .build();
    }

    public List<AiChatSession> listSessions(UUID userId) {
        return sessions.findByUserIdOrderByUpdatedAtDesc(userId);
    }

    public List<AiChatMessage> legacyMessages(UUID userId, UUID conversationId) {
        sessions.findByIdAndUserId(conversationId, userId)
                .orElseThrow(() -> new BusinessException("Conversation not found", "FINAI_CONVERSATION_NOT_FOUND", HttpStatus.NOT_FOUND));
        return messages.findBySessionIdOrderByCreatedAtAsc(conversationId);
    }

    public FinAiConversationSummaryResponse renameConversation(UUID userId, UUID conversationId, String rawTitle) {
        AiChatSession session = sessions.findByIdAndUserId(conversationId, userId)
                .orElseThrow(() -> new BusinessException("Conversation not found", "FINAI_CONVERSATION_NOT_FOUND", HttpStatus.NOT_FOUND));
        String title = rawTitle == null ? "" : rawTitle.trim();
        if (title.isEmpty()) {
            throw new BusinessException("Tiêu đề hội thoại không được để trống.", "INVALID_REQUEST", HttpStatus.BAD_REQUEST);
        }
        if (title.length() > 80) title = title.substring(0, 80);
        session.setTitle(title);
        AiChatSession saved = sessions.save(session);
        return FinAiConversationSummaryResponse.builder()
                .conversationId(saved.getId())
                .title(saved.getTitle())
                .createdAt(saved.getCreatedAt())
                .updatedAt(saved.getUpdatedAt())
                .build();
    }

    public void deleteConversation(UUID userId, UUID conversationId) {
        AiChatSession session = sessions.findByIdAndUserId(conversationId, userId)
                .orElseThrow(() -> new BusinessException("Conversation not found", "FINAI_CONVERSATION_NOT_FOUND", HttpStatus.NOT_FOUND));
        sessions.delete(session);
    }

    private AiChatSession resolveSession(UUID userId, FinAiChatRequest request) {
        if (request.getConversationId() != null) return sessions.findByIdAndUserId(request.getConversationId(), userId)
                .orElseThrow(() -> new BusinessException("Conversation not found", "FINAI_CONVERSATION_NOT_FOUND", HttpStatus.NOT_FOUND));
        String title = request.getMessage().trim(); if (title.length() > 80) title = title.substring(0, 80);
        return AiChatSession.builder().userId(userId).title(title).build();
    }
}

