package com.finance.finance.modules.finai.controller;

import com.finance.finance.modules.finai.observability.FinAiP0Trace;
import com.finance.finance.modules.finai.dto.InternalToolRequest;
import com.finance.finance.modules.finai.security.FinAiContextTokenService;
import com.finance.finance.modules.finai.security.FinAiReadReceiptService;
import com.finance.finance.modules.finai.security.FinAiReadResourceRefs;
import com.finance.finance.modules.finai.tool.FinAiToolExecutor;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/internal/v1/finai/tools")
@RequiredArgsConstructor
@Slf4j
public class FinAiInternalToolController {
    private final FinAiContextTokenService tokens;
    private final FinAiToolExecutor executor;
    private final FinAiReadResourceRefs readResources;
    private final FinAiReadReceiptService receipts;
    @PostMapping("/{toolName}")
    public ResponseEntity<Object> execute(@PathVariable String toolName, @Valid @RequestBody InternalToolRequest request,
            @RequestHeader(name = FinAiP0Trace.HEADER, required = false) String traceId,
            @RequestHeader(name = FinAiP0Trace.TOOL_HEADER, required = false) String toolSpan) {
        long started = System.nanoTime();
        try (var trace = FinAiP0Trace.join(traceId)) {
            String outcome = "error";
            try {
                var capability = tokens.verify(request.getContextToken());
                try {
                    executor.verifyReadScope(capability);
                    executor.verifyReadResource(capability.userId(), toolName, request.getArguments());
                    var data = executor.executeRead(capability.userId(), toolName, request.getArguments());
                    tokens.verify(request.getContextToken());
                    executor.verifyReadScope(capability);
                    executor.verifyReadResource(capability.userId(), toolName, request.getArguments());
                    tokens.verify(request.getContextToken());
                    data = readResources.withReceipt(data, toolName, request.getContextToken(), capability, receipts);
                    var result = ResponseEntity.ok(data);
                    outcome = "success";
                    return result;
                } finally {
                    log.info("[FINAI_PIPELINE] stage=spring_tool_including_database durationMs={}",
                            (System.nanoTime() - started) / 1_000_000);
                }
            } catch (RuntimeException error) {
                outcome = FinAiP0Trace.failure(error, "error");
                throw error;
            } finally {
                FinAiP0Trace.tool(toolSpan, outcome, started);
            }
        }
    }
}
