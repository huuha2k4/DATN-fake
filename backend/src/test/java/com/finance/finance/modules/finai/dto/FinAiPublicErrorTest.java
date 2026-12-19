package com.finance.finance.modules.finai.dto;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.common.exception.GlobalExceptionHandler;
import com.finance.finance.modules.audit.context.AuditContext;
import com.finance.finance.modules.audit.context.AuditContextHolder;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;

import static org.assertj.core.api.Assertions.assertThat;

class FinAiPublicErrorTest {
    private static final String PRIVATE = "P01_SYNTHETIC_PRIVATE";

    @Test
    void sanitizesPublicFinAiErrorsWithoutChangingStatusCodeOrRetryMetadata() throws Exception {
        var handler = new GlobalExceptionHandler();
        AuditContextHolder.set(AuditContext.builder().endpoint("/api/v1/finai/chat").requestId("p01-test").build());
        try {
            for (var status : new HttpStatus[]{HttpStatus.BAD_REQUEST, HttpStatus.CONFLICT,
                    HttpStatus.UNPROCESSABLE_ENTITY, HttpStatus.TOO_MANY_REQUESTS, HttpStatus.BAD_GATEWAY}) {
                String detail = "provider internal http://provider.internal/" + PRIVATE
                        + " authorization=Bearer " + PRIVATE + "\nTypeError stack " + PRIVATE;
                String code = status == HttpStatus.TOO_MANY_REQUESTS ? "AI_RATE_LIMITED" : "FINAI_SCHEMA_INVALID";
                var response = handler.handleBusinessException(new BusinessException(detail, code, status, 15));
                assertThat(response.getStatusCode()).isEqualTo(status);
                assertThat(response.getHeaders().getFirst("Retry-After")).isEqualTo("15");
                assertThat(response.getBody().getErrorCode()).isEqualTo(code);
                assertThat(response.getBody().getRequestId()).isEqualTo("p01-test");
                assertThat(new ObjectMapper().findAndRegisterModules().writeValueAsString(response.getBody()))
                        .doesNotContain(PRIVATE, "provider.internal", "TypeError");
            }
            assertThat(handler.handleIllegalArgumentException(new IllegalArgumentException(PRIVATE))
                    .getBody().getMessage()).doesNotContain(PRIVATE);
        } finally {
            AuditContextHolder.clear();
        }
    }

    @Test
    void preservesAllowlistedMessagesAndDoesNotChangeNonFinAiRoutes() {
        String allowed = "Mã yêu cầu FinAI không hợp lệ.";
        assertThat(FinAiPublicError.message(400, allowed)).isEqualTo(allowed);
        assertThat(FinAiPublicError.actionMessage("Confirmation window expired")).isEqualTo("Confirmation window expired");
        assertThat(FinAiPublicError.actionMessage(PRIVATE)).doesNotContain(PRIVATE);
        AuditContextHolder.set(AuditContext.builder().endpoint("/api/v1/budgets").build());
        try {
            assertThat(new GlobalExceptionHandler().handleIllegalArgumentException(new IllegalArgumentException(PRIVATE))
                    .getBody().getMessage()).isEqualTo(PRIVATE);
        } finally {
            AuditContextHolder.clear();
        }
    }
}
