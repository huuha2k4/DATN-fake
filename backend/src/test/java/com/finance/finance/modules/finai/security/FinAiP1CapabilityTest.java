package com.finance.finance.modules.finai.security;

import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.common.exception.GlobalExceptionHandler;
import com.finance.finance.modules.auth.repository.RefreshTokenRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import com.finance.finance.modules.finai.controller.FinAiInternalToolController;
import com.finance.finance.modules.finai.dto.InternalToolRequest;
import com.finance.finance.modules.finai.tool.FinAiToolExecutor;
import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class FinAiP1CapabilityTest {
    private final UUID session = UUID.randomUUID();
    private final RefreshTokenRepository sessions = mock(RefreshTokenRepository.class);
    private final UUID user = UUID.randomUUID();
    private final Instant now = Instant.parse("2026-12-15T00:00:00Z");
    private final String fixture = UUID.randomUUID().toString();

    private FinAiContextTokenService at(int seconds) {
        return new FinAiContextTokenService(fixture, Clock.fixed(now.plusSeconds(seconds), ZoneOffset.UTC), sessions);
    }

    @Test void accessExpiryCapsCapability() {
        var scope = FinAiContextTokenService.Scope.CHILD_SELF;
        var token = at(0).issue(user, scope, now.plusSeconds(5), session);
        activeSession();
        assertEquals(new FinAiContextTokenService.ReadCapability(user, scope, session), at(4).verify(token));
        assertThrows(BusinessException.class, () -> at(5).verify(token));
        assertThrows(BusinessException.class, () -> at(-1).verify(token));
        assertThrows(BusinessException.class, () -> at(0).issue(user, scope, now, session));
        assertThrows(BusinessException.class, () -> new FinAiContextTokenService(
                UUID.randomUUID().toString(), Clock.fixed(now, ZoneOffset.UTC), sessions).verify(token));
    }

    @Test void expiresEvenWithLongAccess() {
        var token = at(0).issue(user, FinAiContextTokenService.Scope.PERSONAL, now.plusSeconds(900), session);
        activeSession();
        assertEquals(user, at(119).verify(token).userId());
        assertThrows(BusinessException.class, () -> at(120).verify(token));
    }

    @Test void lateResultCannotLeaveController() {
        var tokens = mock(FinAiContextTokenService.class);
        var executor = mock(FinAiToolExecutor.class);
        var cap = new FinAiContextTokenService.ReadCapability(user, FinAiContextTokenService.Scope.PERSONAL, session);
        when(tokens.verify("fixture")).thenReturn(cap).thenThrow(BusinessException.class);
        var request = new InternalToolRequest();
        request.setContextToken("fixture");
        request.setArguments(Map.of());
        var controller = controller(tokens, executor);
        assertThrows(BusinessException.class, () -> controller.execute("get_accounts", request, null, null));
        verify(executor).verifyReadScope(cap);
        verify(executor).executeRead(user, "get_accounts", Map.of());
    }

    private void activeSession() {
        when(sessions.existsByUserIdAndSessionIdAndRevokedFalseAndExpiresAtAfter(
                eq(user), eq(session), any(Instant.class))).thenReturn(true);
    }

    private int readAt(FinAiContextTokenService verifier, FinAiToolExecutor executor, String token) throws Exception {
        var mvc = MockMvcBuilders.standaloneSetup(controller(verifier, executor))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
        return mvc.perform(post("/api/internal/v1/finai/tools/get_accounts")
                .contentType("application/json")
                .content(new ObjectMapper().writeValueAsBytes(Map.of("contextToken", token, "arguments", Map.of()))))
                .andReturn().getResponse().getStatus();
    }

    private FinAiInternalToolController controller(FinAiContextTokenService tokens, FinAiToolExecutor executor) {
        var mapper = new ObjectMapper();
        return new FinAiInternalToolController(tokens, executor, new FinAiReadResourceRefs(mapper),
                new FinAiReadReceiptService(mapper, fixture, Clock.fixed(now, ZoneOffset.UTC)));
    }

    @Test void httpRejectsExpiryAndFutureIssuedBeforeRead() throws Exception {
        var executor = mock(FinAiToolExecutor.class);
        var token = at(0).issue(user, FinAiContextTokenService.Scope.PERSONAL, now.plusSeconds(5), session);
        activeSession();
        assertEquals(401, readAt(at(-1), executor, token));
        assertEquals(401, readAt(at(5), executor, token));
        verifyNoInteractions(executor);
        assertEquals(200, readAt(at(4), executor, token));
        verify(executor).executeRead(user, "get_accounts", Map.of());
    }

    @Test void httpDiscardsReadWhenLogoutOccursDuringExecution() throws Exception {
        var executor = mock(FinAiToolExecutor.class);
        var token = at(0).issue(user, FinAiContextTokenService.Scope.PERSONAL, now.plusSeconds(5), session);
        when(sessions.existsByUserIdAndSessionIdAndRevokedFalseAndExpiresAtAfter(
                eq(user), eq(session), any(Instant.class))).thenReturn(true, false);
        assertEquals(401, readAt(at(1), executor, token));
        verify(executor).executeRead(user, "get_accounts", Map.of());
    }

    @Test void oldCapabilityCannotFallBackToSessionlessAccess() throws Exception {
        var executor = mock(FinAiToolExecutor.class);
        var encoding = java.nio.charset.StandardCharsets.UTF_8;
        var mac = javax.crypto.Mac.getInstance("HmacSHA256");
        mac.init(new javax.crypto.spec.SecretKeySpec(fixture.getBytes(encoding), "HmacSHA256"));
        var b64 = Base64.getUrlEncoder().withoutPadding();
        String legacy = "finai-read-v2|" + user + "|PERSONAL|" + now.getEpochSecond()
                + "|" + now.plusSeconds(10).getEpochSecond() + "|" + UUID.randomUUID();
        String token = b64.encodeToString(legacy.getBytes(encoding)) + "."
                + b64.encodeToString(mac.doFinal(legacy.getBytes(encoding)));
        assertEquals(401, readAt(at(1), executor, token));
        verifyNoInteractions(executor);
    }
}
