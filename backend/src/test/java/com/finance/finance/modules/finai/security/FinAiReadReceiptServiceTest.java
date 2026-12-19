package com.finance.finance.modules.finai.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.exception.BusinessException;
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class FinAiReadReceiptServiceTest {
    private final Instant now = Instant.parse("2026-12-15T08:00:00Z");
    private final String fixture = UUID.randomUUID().toString();
    private final FinAiContextTokenService.ReadCapability capability = new FinAiContextTokenService.ReadCapability(
            UUID.randomUUID(), FinAiContextTokenService.Scope.PERSONAL, UUID.randomUUID());

    private FinAiReadReceiptService service(int advance) {
        return new FinAiReadReceiptService(new ObjectMapper(), fixture,
                Clock.fixed(now.plusSeconds(advance), ZoneOffset.UTC));
    }

    @Test void receiptBindsTurnSessionScopeAndResources() {
        var id = new FinAiReadReceiptService.ResourceRef(FinAiReadReceiptService.ResourceKind.GROUP, UUID.randomUUID());
        String receipt = service(0).issue("turn-a", capability, "get_groups", List.of(id), Map.of("page", 1));
        var proof = service(1).verify(receipt, "turn-a", capability);
        assertEquals(List.of(id), proof.resources());
        assertEquals("get_groups", proof.tool());
        assertThrows(BusinessException.class, () -> service(1).verify(receipt, "turn-b", capability));
        var foreign = new FinAiContextTokenService.ReadCapability(capability.userId(), capability.scope(), UUID.randomUUID());
        assertThrows(BusinessException.class, () -> service(1).verify(receipt, "turn-a", foreign));
        var wrongScope = new FinAiContextTokenService.ReadCapability(capability.userId(),
                FinAiContextTokenService.Scope.CHILD_SELF, capability.sessionId());
        assertThrows(BusinessException.class, () -> service(1).verify(receipt, "turn-a", wrongScope));
        assertThrows(BusinessException.class, () -> service(120).verify(receipt, "turn-a", capability));
        assertThrows(BusinessException.class, () -> service(-1).verify(receipt, "turn-a", capability));
        assertThrows(BusinessException.class, () -> service(1).verify(receipt.replaceFirst("^[^.]+", "Zm9yZ2Vk"), "turn-a", capability));
    }

    @Test void verifierRejectsSignedFixtureWithDifferentPurpose() throws Exception {
        var mapper = new ObjectMapper();
        // Same wire shape the service signs; only the purpose differs.
        var proof = new java.util.LinkedHashMap<String, Object>();
        proof.put("purpose", "other-fixture"); proof.put("turn", "unused");
        proof.put("principal", capability.userId()); proof.put("session", capability.sessionId());
        proof.put("tool", "get_accounts"); proof.put("scope", capability.scope().name()); proof.put("r", List.of());
        proof.put("queryDigest", "unused"); proof.put("issued", now.getEpochSecond());
        proof.put("expires", now.plusSeconds(120).getEpochSecond());
        byte[] json = mapper.writeValueAsBytes(proof);
        var utf8 = java.nio.charset.StandardCharsets.UTF_8;
        var mac = javax.crypto.Mac.getInstance("HmacSHA256");
        mac.init(new javax.crypto.spec.SecretKeySpec(fixture.getBytes(utf8), "HmacSHA256"));
        byte[] key = mac.doFinal("finora/finai/read-receipt/v1".getBytes(utf8));
        mac.init(new javax.crypto.spec.SecretKeySpec(key, "HmacSHA256"));
        var encoder = Base64.getUrlEncoder().withoutPadding();
        String receipt = encoder.encodeToString(json) + "." + encoder.encodeToString(mac.doFinal(json));
        assertThrows(BusinessException.class, () -> service(1).verify(receipt, "turn-a", capability));
    }

    @Test void compactReceiptCarriesManyResourcesWithParents() {
        var kinds = FinAiReadReceiptService.ResourceKind.values();
        var refs = new java.util.ArrayList<FinAiReadReceiptService.ResourceRef>();
        for (int index = 0; index < 300; index++) {
            refs.add(new FinAiReadReceiptService.ResourceRef(kinds[index % kinds.length], UUID.randomUUID(),
                    index % 7 == 0 ? UUID.randomUUID() : null));
        }
        // Reproduces E3: the previous JSON form passed 6144 characters at about 60 resources (HTTP 401).
        String receipt = service(0).issue("turn-a", capability, "get_financial_overview", refs, Map.of());
        assertTrue(receipt.length() > 6144);
        assertEquals(refs, service(1).verify(receipt, "turn-a", capability).resources());
    }

    @Test void receiptBeyondTheBoundIsReportedAsTooLarge() {
        var refs = new java.util.ArrayList<FinAiReadReceiptService.ResourceRef>();
        for (int index = 0; index < 600; index++) {
            refs.add(new FinAiReadReceiptService.ResourceRef(FinAiReadReceiptService.ResourceKind.CATEGORY, UUID.randomUUID()));
        }
        assertThrows(FinAiReadReceiptService.ReceiptTooLarge.class,
                () -> service(0).issue("turn-a", capability, "get_categories", refs, Map.of()));
    }
}
