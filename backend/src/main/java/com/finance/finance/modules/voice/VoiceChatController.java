package com.finance.finance.modules.voice;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.entity.IdempotencyKey;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.common.repository.IdempotencyKeyRepository;
import com.finance.finance.modules.auth.repository.RefreshTokenRepository;
import com.finance.finance.modules.finai.dto.FinAiChatRequest;
import com.finance.finance.modules.finai.dto.FinAiChatResponse;
import com.finance.finance.modules.finai.service.FinAiChatService;
import com.finance.finance.modules.finai.service.FinAiVoiceDecision;
import com.finance.finance.modules.finai.repository.AiChatSessionRepository;
import com.finance.finance.modules.user.entity.User;
import com.finance.finance.modules.user.repository.UserRepository;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.UUID;

@RestController
@ConditionalOnProperty(name = "FINAI_VOICE_CHAT_ENABLED", havingValue = "true")
public class VoiceChatController {
    public static final String ROOT = "/api/internal/v1/voice/chat";
    private static final String CANCELLED = "VOICE_CANCELLED";
    private final UserRepository users;
    private final RefreshTokenRepository sessions;
    private final IdempotencyKeyRepository keys;
    private final FinAiChatService chat;
    private final AiChatSessionRepository conversations;
    private final TransactionTemplate transaction;
    private final ObjectMapper json;
    private final String secret;
    private final boolean enabled;
    private final long budgetMs;

    public VoiceChatController(UserRepository users, RefreshTokenRepository sessions,
                               IdempotencyKeyRepository keys, FinAiChatService chat, AiChatSessionRepository conversations,
                               PlatformTransactionManager transactions, ObjectMapper json,
                               @Value("${FINAI_VOICE_INTERNAL_SECRET:}") String secret,
                               @Value("${app.finai.service-secret}") String chatSecret,
                               @Value("${FINAI_VOICE_WS_ENABLED:false}") boolean ws,
                               @Value("${FINAI_VOICE_CHAT_DEADLINE_MS:30000}") long budgetMs) {
        this.users = users;
        this.sessions = sessions;
        this.keys = keys;
        this.chat = chat;
        this.conversations = conversations;
        this.transaction = new TransactionTemplate(transactions);
        this.transaction.setTimeout(3);
        this.json = json;
        this.secret = secret;
        this.enabled = ws && secret.length() >= 32 && !secret.equals(chatSecret)
                && secret.chars().allMatch(c -> c > 32 && c < 127);
        this.budgetMs = Math.clamp(budgetMs, 1_000L, 60_000L);
    }

    @PostMapping(ROOT + "/bind")
    public ResponseEntity<Result> bind(@RequestHeader(value = VoiceTicketController.HEADER, required = false) String supplied,
                                       @RequestBody Conversation request) {
        authenticate(supplied);
        var user = authorizeIdentity(request == null ? null : request.identity());
        if (request.conversationId() != null
                && conversations.findByIdAndUserId(request.conversationId(), user.getId()).isEmpty()) throw unauthorized();
        return noStore(new Result("BOUND", null, chat.voiceProposalAtBind(user.getId(), request.conversationId())));
    }

    @PostMapping(ROOT + "/submit")
    public ResponseEntity<Result> submit(@RequestHeader(value = VoiceTicketController.HEADER, required = false) String supplied,
                                         @RequestBody Turn request) {
        authenticate(supplied);
        var binding = request == null ? null : request.binding();
        var user = authorize(binding);
        var message = request.rawTranscript();
        if (message == null || message.isBlank() || message.length() > 4000) throw invalid();
        var key = key(binding);
        var hash = fingerprint(request);
        boolean claimed = Boolean.TRUE.equals(transaction.execute(status -> {
            deadline(binding);
            return keys.insertVoice(key, user.getId(), ROOT, hash, "PROCESSING", null) == 1;
        }));
        if (!claimed) return noStore(read(binding, hash));

        try {
            var chatRequest = new FinAiChatRequest();
            chatRequest.setConversationId(request.conversationId());
            chatRequest.setMessage(message);
            var prior = FinAiVoiceDecision.parse(message) == null ? null : previousProposal(request, user.getId());
            chat.chatVoice(user.getId(), user.getTimezone(), chatRequest, key, binding.identity().sessionId(),
                    Instant.ofEpochMilli(binding.identity().accessExpiresAtMs()), binding.voiceTurnId(),
                    Instant.ofEpochMilli(binding.deadlineMs()), () -> {
                        authorize(binding);
                        deadline(binding);
                        var row = locked(key, user.getId(), hash);
                        if (row.getStatus() != IdempotencyKey.IdempotencyStatus.PROCESSING) throw conflict();
                    }, prior);
            return noStore(read(binding, hash));
        } catch (RuntimeException error) {
            transaction.executeWithoutResult(status -> {
                var row = locked(key, user.getId(), hash);
                if (row.getStatus() == IdempotencyKey.IdempotencyStatus.PROCESSING) {
                    String code = error instanceof BusinessException business ? advisorError(business.getErrorCode()) : null;
                    row.markFailed(code == null ? "VOICE_FAILED" : code);
                }
            });
            if (error instanceof BusinessException business) throw business;
            throw new BusinessException("Không thể xử lý lượt thoại.", "VOICE_ERROR", HttpStatus.BAD_GATEWAY);
        }
    }

    private FinAiVoiceDecision.Proposal previousProposal(Turn turn, UUID userId) {
        var previous = turn.previousProposalTurnId();
        if (turn.conversationId() == null) return null;
        if (previous == null) {
            // A bind snapshot travels only on the authenticated internal transport.
            // Spring still checks its contents against the locked conversation and action.
            var bound = turn.boundProposal();
            return bound != null && turn.conversationId().equals(bound.conversationId())
                    && bound.revision() != null && bound.actionId() != null ? bound : null;
        }
        if (previous.equals(turn.binding().voiceTurnId()) || turn.boundProposal() != null) return null;
        return keys.findByIdempotencyKeyAndUserId(key(turn.binding().identity().sessionId(), previous), userId)
                .filter(row -> ROOT.equals(row.getEndpoint())
                        && row.getStatus() == IdempotencyKey.IdempotencyStatus.COMPLETED)
                .map(row -> chat.previousVoiceProposal(row.getResponseBody()))
                .filter(proposal -> turn.conversationId().equals(proposal.conversationId())).orElse(null);
    }

    @PostMapping(ROOT + "/status")
    public ResponseEntity<Result> status(@RequestHeader(value = VoiceTicketController.HEADER, required = false) String supplied,
                                         @RequestBody Binding binding) {
        authenticate(supplied);
        return noStore(read(binding, null));
    }

    @PostMapping(ROOT + "/cancel")
    public ResponseEntity<Result> cancel(@RequestHeader(value = VoiceTicketController.HEADER, required = false) String supplied,
                                         @RequestBody Binding binding) {
        authenticate(supplied);
        var user = authorize(binding);
        var key = key(binding);
        var status = transaction.execute(tx -> {
            keys.insertVoice(key, user.getId(), ROOT, null, "FAILED", CANCELLED);
            var row = locked(key, user.getId(), null);
            if (row.getStatus() == IdempotencyKey.IdempotencyStatus.PROCESSING) row.markFailed(CANCELLED);
            return state(row);
        });
        return noStore(new Result(status, null));
    }

    private Result read(Binding binding, String hash) {
        var user = authorize(binding);
        var row = keys.findByIdempotencyKeyAndUserId(key(binding), user.getId()).orElse(null);
        if (row == null) return new Result("UNKNOWN", null);
        check(row, hash);
        if (row.getStatus() != IdempotencyKey.IdempotencyStatus.COMPLETED) {
            return new Result(state(row), null, null, advisorError(row.getErrorMessage()));
        }
        try {
            return new Result("COMMITTED", chat.replay(user.getId(), row.getResponseBody()));
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            throw new BusinessException("Không thể đọc lại lượt thoại.", "VOICE_ERROR", HttpStatus.BAD_GATEWAY);
        }
    }

    private IdempotencyKey locked(String key, UUID user, String hash) {
        var row = keys.findLockedByIdempotencyKeyAndUserId(key, user).orElseThrow(VoiceChatController::conflict);
        check(row, hash);
        return row;
    }

    private static void check(IdempotencyKey row, String hash) {
        if (!ROOT.equals(row.getEndpoint()) || (hash != null && !CANCELLED.equals(row.getErrorMessage())
                && !hash.equals(row.getRequestHash()))) throw conflict();
    }

    private static String state(IdempotencyKey row) {
        return switch (row.getStatus()) {
            case COMPLETED -> "COMMITTED";
            case FAILED -> CANCELLED.equals(row.getErrorMessage()) ? "CANCELLED" : "FAILED";
            case PROCESSING -> "PROCESSING";
        };
    }

    private void authenticate(String supplied) {
        if (!enabled || supplied == null || !MessageDigest.isEqual(secret.getBytes(StandardCharsets.UTF_8),
                supplied.getBytes(StandardCharsets.UTF_8))) throw unauthorized();
    }

    private User authorize(Binding binding) {
        if (binding == null || binding.version() != 1 || binding.voiceTurnId() == null || binding.identity() == null)
            throw invalid();
        return authorizeIdentity(binding.identity());
    }

    private User authorizeIdentity(VoiceTicketController.Identity id) {
        if (id == null) throw unauthorized();
        var now = Instant.now();
        if (id.version() != 1 || !"voice_ws".equals(id.purpose()) || id.userId() == null || id.sessionId() == null
                || id.accessExpiresAtMs() <= now.toEpochMilli()) throw unauthorized();
        var user = users.findById(id.userId()).filter(value -> value.isEnabled() && value.isAccountNonLocked()
                && value.getSessionVersion() == id.sessionVersion()).orElseThrow(VoiceChatController::unauthorized);
        if (!sessions.existsByUserIdAndSessionIdAndRevokedFalseAndExpiresAtAfter(user.getId(), id.sessionId(), now))
            throw unauthorized();
        return user;
    }

    private void deadline(Binding binding) {
        long now = System.currentTimeMillis();
        if (binding.deadlineMs() <= now) {
            throw new BusinessException("Lượt thoại đã hết thời gian.", "VOICE_TIMEOUT", HttpStatus.REQUEST_TIMEOUT);
        }
        if (binding.deadlineMs() > now + budgetMs + 1000
                || binding.deadlineMs() > binding.identity().accessExpiresAtMs()) throw invalid();
    }

    private String fingerprint(Turn turn) {
        try {
            return digest(json.writeValueAsString(turn));
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            throw invalid();
        }
    }

    private static String key(Binding binding) {
        return key(binding.identity().sessionId(), binding.voiceTurnId());
    }

    private static String key(UUID sessionId, UUID turnId) {
        return "voice:v1:" + digest(sessionId + ":" + turnId);
    }

    private static String digest(String text) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static BusinessException unauthorized() {
        return new BusinessException("Phiên thoại không hợp lệ.", "AUTHENTICATION_ERROR", HttpStatus.UNAUTHORIZED);
    }
    private static BusinessException invalid() {
        return new BusinessException("Yêu cầu thoại không hợp lệ.", "INVALID_REQUEST", HttpStatus.BAD_REQUEST);
    }
    private static BusinessException conflict() {
        return new BusinessException("Lượt thoại đã thay đổi.", "VOICE_CONFLICT", HttpStatus.CONFLICT);
    }
    private static ResponseEntity<Result> noStore(Result result) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(result);
    }

    record Binding(int version, UUID voiceTurnId, VoiceTicketController.Identity identity, long deadlineMs) {}
    record Turn(Binding binding, UUID conversationId, String rawTranscript, UUID previousProposalTurnId,
                FinAiVoiceDecision.Proposal boundProposal) {}
    record Conversation(VoiceTicketController.Identity identity, UUID conversationId) {}
    private static String advisorError(String code) {
        if (code == null) return null;
        return switch (code) {
            case "AI_ADVISOR_UNSAFE_RESPONSE", "AI_ADVISOR_FACT_CONFLICT",
                 "AI_ADVISOR_UNVERIFIED", "AI_ADVISOR_INVALID_RESPONSE" -> code;
            default -> null;
        };
    }

    record Result(String state, FinAiChatResponse chat,
                  @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL)
                  FinAiVoiceDecision.Proposal boundProposal,
                  @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL)
                  String errorCode) {
        Result(String state, FinAiChatResponse chat, FinAiVoiceDecision.Proposal proposal) {
            this(state, chat, proposal, null);
        }
        Result(String state, FinAiChatResponse chat) { this(state, chat, null); }
    }
}
