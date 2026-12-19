package com.finance.finance.modules.finai.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.exception.BusinessException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.List;
import java.util.UUID;

/** Spring-only receipt. The Python service credential is never used to sign one. */
@Service
public class FinAiReadReceiptService {
    private static final String PURPOSE = "finora/finai/read-receipt/v1";
    // Compact wire form (about 35 characters per resource) keeps ~340 resources under this bound.
    private static final int MAX_TOKEN = 12288;
    private final ObjectMapper json;
    private final Clock clock;
    private final byte[] key;

    public enum ResourceKind { ACCOUNT, GROUP, CHILD_WALLET, GROUP_CHILD_WALLET, CATEGORY, GOAL, DEBT, BUDGET, SCHEDULE }
    public record ResourceRef(ResourceKind kind, UUID id,
                              @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL)
                              UUID parent) {
        public ResourceRef(ResourceKind kind, UUID id) { this(kind, id, null); }
    }
    public record Proof(String purpose, String turn, UUID principal, UUID session, String tool, String scope,
                        List<ResourceRef> resources, String queryDigest, long issued, long expires) {}
    /** Signed form of a Proof: each resource is its kind letter and base64url UUID (".parent" when present). */
    private record Wire(String purpose, String turn, UUID principal, UUID session, String tool, String scope,
                        List<String> r, String queryDigest, long issued, long expires) {}

    /** A READ whose resources do not fit in one receipt. The READ is returned without a receipt. */
    public static final class ReceiptTooLarge extends RuntimeException {
        ReceiptTooLarge(int length) { super("FinAI read receipt too large: " + length + " characters"); }
    }

    @Autowired
    public FinAiReadReceiptService(ObjectMapper json, @Value("${app.jwt.secret}") String springSecret) {
        this(json, springSecret, Clock.systemUTC());
    }

    FinAiReadReceiptService(ObjectMapper json, String springSecret, Clock clock) {
        this.json = json;
        this.clock = clock;
        this.key = mac(springSecret.getBytes(StandardCharsets.UTF_8), PURPOSE.getBytes(StandardCharsets.UTF_8));
    }

    public String issue(String turnToken, FinAiContextTokenService.ReadCapability capability, String tool,
                        List<ResourceRef> resources, Object effectiveFilters) {
        try {
            long now = clock.instant().getEpochSecond();
            var wire = new Wire(PURPOSE, digest(turnToken.getBytes(StandardCharsets.UTF_8)), capability.userId(),
                    capability.sessionId(), tool, capability.scope().name(),
                    resources.stream().map(FinAiReadReceiptService::encode).toList(),
                    digest(json.writeValueAsBytes(effectiveFilters)), now, now + 120);
            byte[] payload = json.writeValueAsBytes(wire);
            String receipt = b64(payload) + "." + b64(mac(key, payload));
            if (receipt.length() > MAX_TOKEN) throw new ReceiptTooLarge(receipt.length());
            return receipt;
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            throw invalid();
        }
    }

    public Proof verify(String receipt, String turnToken, FinAiContextTokenService.ReadCapability capability) {
        try {
            if (receipt == null || receipt.length() > MAX_TOKEN) throw invalid();
            String[] parts = receipt.split("\\.", -1);
            if (parts.length != 2) throw invalid();
            var decoder = Base64.getUrlDecoder();
            byte[] payload = decoder.decode(parts[0]);
            if (!MessageDigest.isEqual(mac(key, payload), decoder.decode(parts[1]))) throw invalid();
            Wire wire = json.readValue(payload, Wire.class);
            if (wire.r() == null) throw invalid();
            Proof proof = new Proof(wire.purpose(), wire.turn(), wire.principal(), wire.session(), wire.tool(),
                    wire.scope(), wire.r().stream().map(FinAiReadReceiptService::decode).toList(),
                    wire.queryDigest(), wire.issued(), wire.expires());
            long now = clock.instant().getEpochSecond();
            if (!PURPOSE.equals(proof.purpose()) || !capability.userId().equals(proof.principal())
                    || !capability.sessionId().equals(proof.session()) || !capability.scope().name().equals(proof.scope())
                    || !digest(turnToken.getBytes(StandardCharsets.UTF_8)).equals(proof.turn())
                    || now < proof.issued() || now >= proof.expires() || proof.expires() - proof.issued() > 120) {
                throw invalid();
            }
            return proof;
        } catch (java.io.IOException | IllegalArgumentException e) {
            throw invalid();
        }
    }

    private static BusinessException invalid() {
        return new BusinessException("Invalid FinAI publication evidence", "FINAI_CONTEXT_INVALID", HttpStatus.UNAUTHORIZED);
    }

    private static String encode(ResourceRef ref) {
        String head = (char) ('A' + ref.kind().ordinal()) + uuid(ref.id());
        return ref.parent() == null ? head : head + "." + uuid(ref.parent());
    }

    private static ResourceRef decode(String value) {
        if (value == null || value.length() < 23) throw new IllegalArgumentException("resource");
        int kind = value.charAt(0) - 'A';
        if (kind < 0 || kind >= ResourceKind.values().length) throw new IllegalArgumentException("resource kind");
        String[] ids = value.substring(1).split("\\.", -1);
        if (ids.length > 2) throw new IllegalArgumentException("resource");
        return new ResourceRef(ResourceKind.values()[kind], uuid(ids[0]), ids.length == 2 ? uuid(ids[1]) : null);
    }

    private static String uuid(UUID id) {
        var bytes = java.nio.ByteBuffer.allocate(16).putLong(id.getMostSignificantBits()).putLong(id.getLeastSignificantBits());
        return b64(bytes.array());
    }

    private static UUID uuid(String value) {
        byte[] bytes = Base64.getUrlDecoder().decode(value);
        if (bytes.length != 16) throw new IllegalArgumentException("resource id");
        var buffer = java.nio.ByteBuffer.wrap(bytes);
        return new UUID(buffer.getLong(), buffer.getLong());
    }

    private static String digest(byte[] data) {
        try {
            return b64(MessageDigest.getInstance("SHA-256").digest(data));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String b64(byte[] data) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(data);
    }

    private static byte[] mac(byte[] key, byte[] data) {
        try {
            var hmac = Mac.getInstance("HmacSHA256");
            hmac.init(new SecretKeySpec(key, "HmacSHA256"));
            return hmac.doFinal(data);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
}
