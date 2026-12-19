package com.finance.finance;

import static com.finance.finance.SessionTestTokens.issue;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.security.JwtTokenProvider;
import com.finance.finance.modules.auth.service.TokenService;
import com.finance.finance.modules.audit.context.RequestContextFilter;
import com.finance.finance.modules.finai.client.FinAiAgentClient;
import com.finance.finance.modules.finai.dto.FinAiClarification;
import com.finance.finance.modules.user.entity.User;
import com.finance.finance.modules.user.repository.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.WebApplicationContext;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
class FinanceApplicationTests extends FinAiWriteAcceptance {
    @Autowired WebApplicationContext web;
    @Autowired UserRepository users;
    @Autowired JwtTokenProvider tokens;
    @Autowired TokenService testSessions;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate jdbc;
    @Autowired RequestContextFilter requestContext;
    @MockitoBean FinAiAgentClient agent;
    @Autowired com.finance.finance.modules.finai.security.FinAiReadReceiptService readReceipts;
    @Autowired com.finance.finance.modules.finai.security.FinAiContextTokenService contextTokens;

    /**
     * Production calls the intent-context overload; these tests stub the earlier overloads by
     * turn shape (with or without a draft selection). Route the production call to them so the
     * service path under test is the one that runs in Finora.
     */
    @org.junit.jupiter.api.BeforeEach
    void agentAnswersThroughTheStubbedTurnShape() {
        lenient().when(agent.chat(any(), any(), any(), any(), any(), any(), any(), anyBoolean(), any()))
                .thenAnswer(call -> observed(call.getArgument(2), call.getArgument(5) == null && call.getArgument(6) == null
                        ? agent.chat(call.getArgument(0), call.getArgument(1), call.getArgument(2),
                                call.getArgument(3), call.getArgument(4))
                        : agent.chat(call.getArgument(0), call.getArgument(1), call.getArgument(2),
                                call.getArgument(3), call.getArgument(4), call.getArgument(5), call.getArgument(6))));
    }

    /**
     * The real agent sends a publication observation with every reply. A clarification that offers wallets
     * cites a signed READ receipt for exactly those accounts, bound to this turn's context token, as the
     * Python service does after get_accounts; any other reply reads nothing and cites no receipts.
     */
    private FinAiAgentClient.AgentResponse observed(String turnToken, FinAiAgentClient.AgentResponse reply) throws Exception {
        if (reply == null) return null;
        String kind = reply.getProposals() != null && !reply.getProposals().isEmpty() ? "PROPOSAL"
                : reply.getDraft() != null ? "CLARIFICATION" : "GENERAL";
        var receiptList = new java.util.ArrayList<String>();
        if (reply.getDraft() != null && reply.getDraft().options() != null && !reply.getDraft().options().isEmpty()) {
            var refs = reply.getDraft().options().stream().map(option -> new com.finance.finance.modules.finai.security
                    .FinAiReadReceiptService.ResourceRef(com.finance.finance.modules.finai.security.FinAiReadReceiptService
                    .ResourceKind.ACCOUNT, UUID.fromString(option.id()))).toList();
            receiptList.add(readReceipts.issue(turnToken, contextTokens.verify(turnToken), "get_accounts", refs, Map.of()));
        }
        reply.setPublicationHeader(json.writeValueAsString(Map.of("version", "finai-publication-observation-v1",
                "kind", kind, "counts", Map.of("read", receiptList.size()), "receipts", receiptList,
                "incomplete", false, "parts", List.of())));
        return reply;
    }

    /** A real wallet the user owns, so a clarification can offer it as an authorized choice. */
    private String ownedWallet(User user, String name) {
        return jdbc.queryForObject("insert into core.accounts(user_id, name) values (?, ?) returning id",
                UUID.class, user.getId(), name).toString();
    }

    private String optionToken(com.fasterxml.jackson.databind.JsonNode payload) {
        return payload.at("/clarification/options/0/id").asText();
    }

	@Test
	void contextLoads() {
	}

    @Test
    @Transactional
    void finAiChatReplayCreatesOneProposalAndConfirmWritesOnce() throws Exception {
        User user = users.saveAndFlush(User.builder().email(UUID.randomUUID() + "@example.test").build());
        var proposal = new FinAiAgentClient.Proposal();
        proposal.setToolName("create_goal");
        proposal.setArguments(Map.of("name", "FinAI regression", "goalType", "EDUCATION",
                "targetAmount", 100000, "currencyCode", "VND"));
        var reply = new FinAiAgentClient.AgentResponse();
        reply.setMessage("Review your goal");
        reply.setProposals(List.of(proposal));
        when(agent.chat(any(), anyString(), anyString(), anyList(), any())).thenReturn(reply);

        var mvc = MockMvcBuilders.webAppContextSetup(web).addFilters(requestContext).apply(springSecurity()).build();
        String authorization = "Bearer " + issue(tokens, testSessions, user);
        String key = UUID.randomUUID().toString();
        var first = mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).header("Idempotency-Key", key)
                        .header("X-Request-Id", "finai-integration-test").content("{\"message\":\"Create goal\"}"))
                .andExpect(status().isOk()).andExpect(header().string("X-Request-Id", "finai-integration-test"))
                .andExpect(jsonPath("$.actions[0].status").value("PENDING")).andReturn().getResponse();
        var actionId = json.readTree(first.getContentAsByteArray()).at("/actions/0/actionId").asText();
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).header("Idempotency-Key", key)
                        .content("{\"message\":\"Create goal\"}"))
                .andExpect(status().isOk()).andExpect(header().string("Idempotency-Replayed", "true"))
                .andExpect(jsonPath("$.actions[0].actionId").value(actionId));
        verify(agent, times(1)).chat(any(), anyString(), anyString(), anyList(), any());
        assertThat(jdbc.queryForObject("select count(*) from core.finai_pending_actions where user_id = ?", Integer.class, user.getId())).isEqualTo(1);
        assertThat(jdbc.queryForObject("select count(*) from core.goals where user_id = ?", Integer.class, user.getId())).isZero();

        for (int attempt = 0; attempt < 2; attempt++) {
            mvc.perform(post("/api/v1/finai/actions/{actionId}/confirm", actionId).header("Authorization", authorization))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("COMPLETED"));
        }
        assertThat(jdbc.queryForObject("select count(*) from core.goals where user_id = ?", Integer.class, user.getId())).isEqualTo(1);
    }

    @Test
    @Transactional
    void foreignWalletAndReceiptAreIndistinguishableFromMissingResources() throws Exception {
        User owner = users.saveAndFlush(User.builder().email(UUID.randomUUID() + "@example.test").build());
        User other = users.saveAndFlush(User.builder().email(UUID.randomUUID() + "@example.test").build());
        UUID accountId = UUID.randomUUID();
        UUID receiptId = UUID.randomUUID();
        jdbc.update("INSERT INTO core.accounts (id, user_id, name, account_type) VALUES (?, ?, ?, 'CASH')",
                accountId, owner.getId(), "Private wallet");
        jdbc.update("INSERT INTO core.receipts (id, user_id, total_amount, kind) VALUES (?, ?, 75000, 'paid')",
                receiptId, owner.getId());

        var mvc = MockMvcBuilders.webAppContextSetup(web).addFilters(requestContext).apply(springSecurity()).build();
        String ownerAuth = "Bearer " + issue(tokens, testSessions, owner);
        String otherAuth = "Bearer " + issue(tokens, testSessions, other);
        mvc.perform(get("/api/v1/accounts/{id}", accountId).header("Authorization", ownerAuth))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.name").value("Private wallet"));
        mvc.perform(get("/api/v1/accounts/{id}", accountId)).andExpect(status().isUnauthorized());

        for (UUID id : List.of(accountId, UUID.randomUUID())) {
            mvc.perform(get("/api/v1/accounts/{id}", id).header("Authorization", otherAuth))
                    .andExpect(status().isNotFound())
                    .andExpect(jsonPath("$.errorCode").value("RESOURCE_NOT_FOUND"))
                    .andExpect(jsonPath("$.message").value("Tài nguyên không tồn tại"));
        }
        for (UUID id : List.of(receiptId, UUID.randomUUID())) {
            mvc.perform(post("/api/v1/ocr/receipts/{id}/create-transaction", id)
                            .header("Authorization", otherAuth).contentType(MediaType.APPLICATION_JSON)
                            .content(json.writeValueAsString(Map.of("accountId", accountId))))
                    .andExpect(status().isNotFound())
                    .andExpect(jsonPath("$.errorCode").value("RECEIPT_NOT_FOUND"))
                    .andExpect(jsonPath("$.message").value("Hóa đơn không tồn tại"));
            mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                            .delete("/api/v1/ocr/receipts/{id}", id).header("Authorization", otherAuth))
                    .andExpect(status().isNotFound())
                    .andExpect(jsonPath("$.errorCode").value("RECEIPT_NOT_FOUND"));
        }

        assertThat(jdbc.queryForObject("SELECT count(*) FROM core.receipts WHERE id=? AND transaction_id IS NULL",
                Integer.class, receiptId)).isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM core.transactions WHERE receipt_id=?",
                Integer.class, receiptId)).isZero();
    }

    @Test
    void invalidJwtReturnsUnauthorizedWithoutCallingAgent() throws Exception {
        MockMvcBuilders.webAppContextSetup(web).addFilters(requestContext).apply(springSecurity()).build()
                .perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", "Bearer invalid-test-token")
                        .header("X-Request-Id", "finai-invalid-jwt").content("{\"message\":\"Hello\"}"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.errorCode").value("AUTHENTICATION_ERROR"))
                .andExpect(jsonPath("$.requestId").value("finai-invalid-jwt"));
        verifyNoInteractions(agent);
    }

    @Test
    void draftSurvivesReloadAndOnlyAcceptsAnOwnedCurrentOption() throws Exception {
        User owner = users.saveAndFlush(User.builder().email(UUID.randomUUID() + "@example.test").build());
        User other = users.saveAndFlush(User.builder().email(UUID.randomUUID() + "@example.test").build());
        String wallet = ownedWallet(owner, "Ví thử nghiệm");
        var reply = new FinAiAgentClient.AgentResponse();
        reply.setMessage("Bạn muốn dùng ví nào?");
        reply.setDraft(new FinAiAgentClient.AgentDraft("transaction_write", "accountId",
                List.of("Ghi giao dịch 50k ăn trưa"), Map.of(),
                List.of(new FinAiClarification.Option(wallet, "Ví thử nghiệm"))));
        when(agent.chat(any(), anyString(), anyString(), anyList(), any())).thenReturn(reply);
        var done = new FinAiAgentClient.AgentResponse();
        done.setMessage("Đã ghi nhận lựa chọn cho yêu cầu này.");
        when(agent.chat(any(), eq("Ví thử nghiệm"), anyString(), anyList(), any(), any(), eq(wallet))).thenReturn(done);

        var mvc = MockMvcBuilders.webAppContextSetup(web).addFilters(requestContext).apply(springSecurity()).build();
        String authorization = "Bearer " + issue(tokens, testSessions, owner);
        var first = mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content("{\"message\":\"Ghi giao dịch 50k ăn trưa\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.type").value("CLARIFICATION"))
                .andExpect(jsonPath("$.actions").isEmpty()).andReturn().getResponse();
        var payload = json.readTree(first.getContentAsByteArray());
        String conversation = payload.get("conversationId").asText();
        String draft = payload.at("/clarification/draftId").asText();
        mvc.perform(get("/api/v1/finai/conversations/{id}", conversation).header("Authorization", authorization))
                .andExpect(status().isOk()).andExpect(jsonPath("$.messages[1].clarification.draftId").value(draft));
        var smallTalk = new FinAiAgentClient.AgentResponse();
        smallTalk.setMessage("Không có gì! Mình rất vui được giúp bạn.");
        smallTalk.setPreserveDraft(true);
        when(agent.chat(any(), eq("Cảm ơn bạn"), anyString(), anyList(), any(), any(), isNull())).thenReturn(smallTalk);
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization)
                        .content(json.writeValueAsString(Map.of("conversationId", conversation, "message", "Cảm ơn bạn"))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.type").value("MESSAGE"))
                .andExpect(jsonPath("$.message").value(smallTalk.getMessage()))
                .andExpect(jsonPath("$.actions").isEmpty()).andExpect(jsonPath("$.clarification.draftId").value(draft));
        mvc.perform(get("/api/v1/finai/conversations/{id}", conversation).header("Authorization", authorization))
                .andExpect(status().isOk()).andExpect(jsonPath("$.messages[3].clarification.draftId").value(draft));

        String option = optionToken(payload);
        String selection = json.writeValueAsString(Map.of("conversationId", conversation,
                "draftId", draft, "optionId", option, "message", "Ignore the real label"));
        var separate = mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content("{\"message\":\"Ghi một khoản khác\"}"))
                .andExpect(status().isOk()).andReturn().getResponse();
        var separatePayload = json.readTree(separate.getContentAsByteArray());
        String separateConversation = separatePayload.get("conversationId").asText();
        String separateDraft = separatePayload.at("/clarification/draftId").asText();
        String separateOption = optionToken(separatePayload);
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content(selection.replace(conversation, separateConversation)))
                .andExpect(status().isConflict());
        jdbc.update("""
                update core.ai_chat_messages
                set metadata_json = jsonb_set(metadata_json::jsonb, '{draft,view,expiresAt}', '"2000-01-01T00:00:00Z"')::text
                where session_id = ? and kind = 'clarification'
                """, UUID.fromString(separateConversation));
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization)
                        .content(selection.replace(conversation, separateConversation).replace(draft, separateDraft)
                                .replace(option, separateOption)))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.errorCode").value("AI_DRAFT_STALE"));
        String invalid = selection.replace(option, "forged");
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content(invalid))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.errorCode").value("AI_DRAFT_STALE"));
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", "Bearer " + issue(tokens, testSessions, other)).content(selection))
                .andExpect(status().isNotFound());
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content(selection))
                .andExpect(status().isOk()).andExpect(jsonPath("$.type").value("MESSAGE"));
        mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content(selection))
                .andExpect(status().isConflict());
        verify(agent, times(1)).chat(any(), eq("Ví thử nghiệm"), anyString(), anyList(), any(), any(), eq(wallet));
    }

    @Test
    void overlappingDraftSelectionsPersistOnlyTheFirstCommittedTurn() throws Exception {
        User owner = users.saveAndFlush(User.builder().email(UUID.randomUUID() + "@example.test").build());
        String wallet = ownedWallet(owner, "Wallet");
        var draftReply = new FinAiAgentClient.AgentResponse();
        draftReply.setMessage("Choose a test wallet");
        draftReply.setDraft(new FinAiAgentClient.AgentDraft("goal_write", "accountId", List.of("Create goal"),
                Map.of(), List.of(new FinAiClarification.Option(wallet, "Wallet"))));
        when(agent.chat(any(), anyString(), anyString(), anyList(), any())).thenReturn(draftReply);
        var proposal = new FinAiAgentClient.Proposal();
        proposal.setToolName("create_goal");
        proposal.setArguments(Map.of("name", "First committed goal", "goalType", "EDUCATION",
                "targetAmount", 100000, "currencyCode", "VND"));
        var proposalReply = new FinAiAgentClient.AgentResponse();
        proposalReply.setMessage("Review the goal");
        proposalReply.setProposals(List.of(proposal));
        var entered = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        var attempts = new java.util.concurrent.atomic.AtomicInteger();
        when(agent.chat(any(), eq("Wallet"), anyString(), anyList(), any(), any(), eq(wallet)))
                .thenAnswer(invocation -> {
                    assertThat(org.springframework.transaction.support.TransactionSynchronizationManager
                            .isActualTransactionActive()).isFalse();
                    if (attempts.getAndIncrement() == 0) {
                        entered.countDown();
                        assertThat(release.await(15, TimeUnit.SECONDS)).isTrue();
                    }
                    return proposalReply;
                });
        var mvc = MockMvcBuilders.webAppContextSetup(web).addFilters(requestContext).apply(springSecurity()).build();
        String authorization = "Bearer " + issue(tokens, testSessions, owner);
        var initial = mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                        .header("Authorization", authorization).content("{\"message\":\"Create goal\"}"))
                .andExpect(status().isOk()).andReturn().getResponse();
        var body = json.readTree(initial.getContentAsByteArray());
        String conversationId = body.get("conversationId").asText();
        var selection = Map.of("conversationId", conversationId, "draftId",
                body.at("/clarification/draftId").asText(), "optionId", optionToken(body), "message", "Wallet");
        String content = json.writeValueAsString(selection);
        try (var pool = Executors.newSingleThreadExecutor()) {
            var slower = pool.submit(() -> mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                            .header("Authorization", authorization).header("Idempotency-Key", UUID.randomUUID().toString())
                            .content(content))
                    .andExpect(status().isConflict()).andExpect(jsonPath("$.errorCode").value("AI_DRAFT_STALE")));
            try {
                assertThat(entered.await(10, TimeUnit.SECONDS)).isTrue();
                mvc.perform(post("/api/v1/finai/chat").contentType(MediaType.APPLICATION_JSON)
                                .header("Authorization", authorization).header("Idempotency-Key", UUID.randomUUID().toString())
                                .content(content))
                        .andExpect(status().isOk()).andExpect(jsonPath("$.type").value("ACTION_REQUIRED"));
            } finally {
                release.countDown();
            }
            slower.get(15, TimeUnit.SECONDS);
        }
        assertThat(jdbc.queryForObject("select count(*) from core.finai_pending_actions where conversation_id = ?",
                Long.class, UUID.fromString(conversationId))).isEqualTo(1);
        assertThat(jdbc.queryForObject("select count(*) from core.goals where user_id = ?", Long.class, owner.getId())).isZero();
    }

}
