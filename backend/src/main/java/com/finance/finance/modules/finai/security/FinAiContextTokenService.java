package com.finance.finance.modules.finai.security;

import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.auth.repository.RefreshTokenRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import java.util.UUID;

@Service
public class FinAiContextTokenService {
    private static final String AUDIENCE = "finai-read-v3";
    private static final long TTL_SECONDS = 120;
    private final byte[] secret;
    private final Clock clock;
    private final RefreshTokenRepository sessions;

    public enum Scope { PERSONAL, CHILD_SELF }

    public record ReadCapability(UUID userId, Scope scope, UUID sessionId) {}

    @Autowired
    public FinAiContextTokenService(@Value("${app.finai.internal-secret}") String secret,
            RefreshTokenRepository sessions) {
        this(secret, Clock.systemUTC(), sessions);
    }

    FinAiContextTokenService(String secret, Clock clock, RefreshTokenRepository sessions) {
        if (secret == null || secret.length() < 32) throw new IllegalStateException("FINAI_INTERNAL_SECRET must contain at least 32 characters");
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
        this.sessions = sessions;
    }

    public String issue(UUID userId, Scope scope, Instant accessExpiry, UUID sessionId) {
        if (accessExpiry == null || sessionId == null) throw expired();
        long issued = clock.instant().getEpochSecond();
        long expires = Math.min(issued + TTL_SECONDS, accessExpiry.getEpochSecond());
        if (expires <= issued) throw expired();
        String payload = AUDIENCE + "|" + userId + "|" + scope + "|" + issued + "|" + expires + "|" + sessionId + "|" + UUID.randomUUID();
        return b64(payload.getBytes(StandardCharsets.UTF_8)) + "." + b64(sign(payload));
    }

    public ReadCapability verify(String token) {
        try {
            if (token == null || token.length() > 512) throw new IllegalArgumentException();
            String[] parts = token.split("\\.", -1);
            if (parts.length != 2) throw new IllegalArgumentException();
            String payload = new String(Base64.getUrlDecoder().decode(parts[0]), StandardCharsets.UTF_8);
            byte[] supplied = Base64.getUrlDecoder().decode(parts[1]);
            if (!MessageDigest.isEqual(sign(payload), supplied)) throw new IllegalArgumentException();
            String[] values = payload.split("\\|", -1);
            if (values.length != 7 || !AUDIENCE.equals(values[0])) throw new IllegalArgumentException();
            long issued = Long.parseLong(values[3]);
            long expires = Long.parseLong(values[4]);
            long now = clock.instant().getEpochSecond();
            if (issued > now || expires <= issued || expires - issued > TTL_SECONDS) throw new IllegalArgumentException();
            if (now >= expires) throw expired();
            UUID.fromString(values[6]);
            var capability = new ReadCapability(UUID.fromString(values[1]), Scope.valueOf(values[2]),
                    UUID.fromString(values[5]));
            if (!sessions.existsByUserIdAndSessionIdAndRevokedFalseAndExpiresAtAfter(
                    capability.userId(), capability.sessionId(), clock.instant())) {
                throw new BusinessException("Internal context session inactive", "FINAI_CONTEXT_INVALID", HttpStatus.UNAUTHORIZED);
            }
            return capability;
        } catch (BusinessException e) {
            throw e;
        } catch (RuntimeException e) {
            throw new BusinessException("Invalid internal context", "FINAI_CONTEXT_INVALID", HttpStatus.UNAUTHORIZED);
        }
    }

    private static BusinessException expired() {
        return new BusinessException("Internal context expired", "FINAI_CONTEXT_EXPIRED", HttpStatus.UNAUTHORIZED);
    }

    private byte[] sign(String value) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
        } catch (java.security.GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String b64(byte[] value) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(value);
    }
}
