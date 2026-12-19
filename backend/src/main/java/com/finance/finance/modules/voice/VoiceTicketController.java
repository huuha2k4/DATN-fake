package com.finance.finance.modules.voice;

import com.finance.finance.common.security.JwtAuthenticationFilter;
import com.finance.finance.modules.auth.repository.RefreshTokenRepository;
import com.finance.finance.modules.user.entity.User;
import com.finance.finance.modules.user.repository.UserRepository;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.UUID;

@RestController
@ConditionalOnProperty(name = "FINAI_VOICE_WS_ENABLED", havingValue = "true")
public class VoiceTicketController {
    static final String HEADER = "X-FinAI-Voice-Secret";
    static final String VALIDATE = "/api/internal/v1/voice/session/validate";
    private static final String REGISTER = "/api/internal/v1/voice/tickets/register";
    private static final com.fasterxml.jackson.databind.ObjectReader IDENTITY_READER =
            new com.fasterxml.jackson.databind.ObjectMapper()
                    .readerFor(Identity.class)
                    .with(com.fasterxml.jackson.databind.DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    private final SecureRandom random = new SecureRandom();
    private final RefreshTokenRepository sessions;
    private final UserRepository users;
    private final RestClient service;
    private final String secret;
    private final String serviceSecret;
    private final boolean voiceChatEnabled;

    public VoiceTicketController(RefreshTokenRepository sessions, UserRepository users,
                                 @Value("${app.finai.service-url}") String serviceUrl,
                                 @Value("${app.finai.service-secret}") String serviceSecret,
                                 @Value("${FINAI_VOICE_INTERNAL_SECRET:}") String secret,
                                 @Value("${FINAI_VOICE_AUTH_TIMEOUT_MS:750}") int timeoutMs,
                                 @Value("${FINAI_VOICE_CHAT_ENABLED:false}") boolean voiceChatEnabled) {
        this.sessions = sessions;
        this.users = users;
        this.secret = secret;
        this.serviceSecret = serviceSecret;
        this.voiceChatEnabled = voiceChatEnabled;
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Math.clamp(timeoutMs, 100, 2000));
        factory.setReadTimeout(Math.clamp(timeoutMs, 100, 2000));
        service = RestClient.builder().baseUrl(serviceUrl).requestFactory(factory).build();
    }

    @PostMapping("/api/v1/finai/voice/tickets")
    public ResponseEntity<Ticket> issue(@AuthenticationPrincipal User user, HttpServletRequest request,
                                         @RequestParam(name = "mode", defaultValue = "compat") String mode) {
        if (user == null || !(request.getAttribute(JwtAuthenticationFilter.AUTH_SESSION_ID) instanceof UUID sid)
                || !(request.getAttribute(JwtAuthenticationFilter.AUTH_ACCESS_EXPIRY) instanceof Instant expiry)
                || !expiry.isAfter(Instant.now())) {
            return reply(HttpStatus.UNAUTHORIZED);
        }
        if (!java.util.Set.of("compat", "input", "conversation").contains(mode)) return reply(HttpStatus.BAD_REQUEST);
        if (!configured() || ("conversation".equals(mode) && !voiceChatEnabled)) {
            return reply(HttpStatus.SERVICE_UNAVAILABLE);
        }
        var bytes = new byte[32];
        random.nextBytes(bytes);
        var ticket = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        var identity = new Identity(1, "voice_ws", user.getId(), sid, user.getSessionVersion(), expiry.toEpochMilli());
        try {
            var registration = service.post().uri(REGISTER)
                    .header(HEADER, secret).header("X-FinAI-Service-Secret", serviceSecret)
                    .body(new Registration(digest(ticket), identity, mode)).retrieve().toBodilessEntity();
            if (registration.getStatusCode() != HttpStatus.NO_CONTENT) {
                return reply(HttpStatus.SERVICE_UNAVAILABLE);
            }
        } catch (RestClientException ex) {
            return reply(HttpStatus.SERVICE_UNAVAILABLE);
        }
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(new Ticket(ticket));
    }

    @PostMapping(VALIDATE)
    public ResponseEntity<Void> validate(@RequestHeader(value = HEADER, required = false) String supplied,
                                         HttpServletRequest request) {
        if (!configured() || supplied == null || !MessageDigest.isEqual(
                secret.getBytes(StandardCharsets.UTF_8), supplied.getBytes(StandardCharsets.UTF_8))) {
            return reply(HttpStatus.UNAUTHORIZED);
        }
        Identity identity;
        try {
            byte[] payload = request.getInputStream().readNBytes(1025);
            if (payload.length > 1024) {
                return reply(HttpStatus.PAYLOAD_TOO_LARGE);
            }
            identity = IDENTITY_READER.readValue(payload);
        } catch (java.io.IOException ex) {
            return reply(HttpStatus.BAD_REQUEST);
        }
        var now = Instant.now();
        if (identity == null || identity.version() != 1 || !"voice_ws".equals(identity.purpose())
                || identity.userId() == null || identity.sessionId() == null || identity.sessionVersion() < 0
                || identity.accessExpiresAtMs() <= now.toEpochMilli()) {
            return reply(HttpStatus.UNAUTHORIZED);
        }
        var validUser = users.findById(identity.userId())
                .filter(user -> user.isEnabled() && user.isAccountNonLocked()
                        && user.getSessionVersion() == identity.sessionVersion()).isPresent();
        if (!validUser || !sessions.existsByUserIdAndSessionIdAndRevokedFalseAndExpiresAtAfter(
                identity.userId(), identity.sessionId(), now)) {
            return reply(HttpStatus.UNAUTHORIZED);
        }
        return reply(HttpStatus.NO_CONTENT);
    }

    private boolean configured() {
        return secret.length() >= 32 && secret.chars().allMatch(c -> c > 32 && c < 127)
                && !secret.equals(serviceSecret);
    }

    private static <T> ResponseEntity<T> reply(HttpStatus status) {
        return ResponseEntity.status(status).cacheControl(CacheControl.noStore()).build();
    }

    private static String digest(String ticket) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(ticket.getBytes(StandardCharsets.US_ASCII)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    record Identity(int version, String purpose, UUID userId, UUID sessionId,
                    long sessionVersion, long accessExpiresAtMs) {}
    record Registration(String digest, Identity identity, String mode) {}
    record Ticket(String ticket) {}
}
