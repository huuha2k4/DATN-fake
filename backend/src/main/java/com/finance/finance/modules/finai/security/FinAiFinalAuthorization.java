package com.finance.finance.modules.finai.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.finai.client.FinAiAgentClient.AgentResponse;
import com.finance.finance.modules.finai.security.FinAiReadReceiptService.ResourceRef;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.*;

/** Publication-time ACL, distinct from the tool endpoint's admission check. */
@Service
@RequiredArgsConstructor
public class FinAiFinalAuthorization {
    public static final String LIMITED = "Một phần nội dung hiện không thể hiển thị.";
    private static final String ENTITLEMENT_VERSION = "finai-entitlement-v2";
    private static final String LEGACY_ENTITLEMENT = "finai-entitlement-v1";
    private static final Set<String> KINDS = Set.of("FACT_CANDIDATE", "PROPOSAL", "CLARIFICATION", "GENERAL", "DATA_STATUS");
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    private final FinAiReadReceiptService receipts;

    public record Part(int lines, List<Integer> proofs, UUID rowResource) {}
    public record Observation(String version, String kind, Map<String,Integer> counts,
                              List<String> receipts, boolean incomplete, List<Part> parts) {}
    public record EntitledPart(int lines, List<ResourceRef> resources) {}
    public record Entitlement(String version, List<ResourceRef> resources, List<EntitledPart> parts) {}

    public Entitlement authorize(AgentResponse response, String turn, FinAiContextTokenService.ReadCapability capability) {
        if (!TransactionSynchronizationManager.isActualTransactionActive()) throw invalid();
        Observation observation = observation(response.getPublicationHeader());
        String expected = response.getProposals() != null && !response.getProposals().isEmpty() ? "PROPOSAL"
                : response.getDraft() != null ? "CLARIFICATION"
                : observation.counts().get("read") > 0 ? "FACT_CANDIDATE"
                : "GENERAL".equals(observation.kind()) ? "GENERAL" : "DATA_STATUS";
        if (!expected.equals(observation.kind())) throw invalid();

        lockActiveSession(capability.userId(), capability.sessionId());
        var refs = new LinkedHashSet<ResourceRef>();
        var proofs = new ArrayList<List<ResourceRef>>();
        for (String receipt : observation.receipts()) {
            var permitted = receipts.verify(receipt, turn, capability).resources();
            refs.addAll(permitted);
            proofs.add(permitted);
        }
        var ordered = refs.stream().sorted(Comparator.comparing(ResourceRef::kind).thenComparing(ResourceRef::id)).toList();
        var entitlement = new Entitlement(ENTITLEMENT_VERSION, ordered,
                verifyParts(observation.parts(), proofs, response.getMessage()));
        if (!check(capability.userId(), entitlement, true)) throw invalid();
        return entitlement;
    }

    public Entitlement authorizeVoiceDecision(UUID userId, UUID sessionId) {
        lockActiveSession(userId, sessionId);
        return new Entitlement(ENTITLEMENT_VERSION, List.of(), List.of());
    }

    private void lockActiveSession(UUID userId, UUID sessionId) {
        if (!TransactionSynchronizationManager.isActualTransactionActive()
                || !row("SELECT id FROM core.users WHERE id=? FOR UPDATE", userId)
                || !row("""
                    SELECT id FROM core.refresh_tokens
                    WHERE user_id=? AND session_id=? AND NOT revoked AND expires_at>clock_timestamp()
                    ORDER BY id FOR SHARE
                    """, userId, sessionId)) throw invalid();
    }

    private List<EntitledPart> verifyParts(List<Part> parts, List<List<ResourceRef>> proofs, String message) {
        if (parts == null || parts.isEmpty()) return List.of();
        if (parts.size() > 200) throw invalid();
        var verified = new ArrayList<EntitledPart>();
        int lineCount = message.split("\n", -1).length;
        int total = 0;
        for (Part part : parts) {
            if (part == null || part.lines() < 1 || part.lines() > lineCount || part.proofs() == null) throw invalid();
            Set<ResourceRef> refs = new LinkedHashSet<>();
            for (Integer index : part.proofs()) {
                if (index == null || index < 0 || index >= proofs.size()) throw invalid();
                var permitted = proofs.get(index);
                if (part.rowResource() == null) {
                    refs.addAll(permitted);
                } else {
                    var selected = permitted.stream().filter(ref -> part.rowResource().equals(ref.id())).toList();
                    if (selected.isEmpty()) throw invalid();
                    refs.addAll(selected);
                    // A child in a group still depends on the group named by its signed parent.
                    selected.stream().map(ResourceRef::parent).filter(Objects::nonNull).forEach(parent ->
                            permitted.stream().filter(ref -> parent.equals(ref.id())).forEach(refs::add));
                }
            }
            if (part.rowResource() != null && refs.isEmpty()) throw invalid();
            total += part.lines();
            if (total > lineCount) throw invalid();
            verified.add(new EntitledPart(part.lines(), List.copyOf(refs)));
        }
        if (total != lineCount) throw invalid();
        return List.copyOf(verified);
    }

    public String visibleMessage(UUID principal, Entitlement entitlement, String text) {
        // Earlier metadata did not record whether an aggregate had all of its
        // dependencies. Saved choices and actions retain their separate ACL.
        if (entitlement == null || !ENTITLEMENT_VERSION.equals(entitlement.version())) return LIMITED;
        if (canView(principal, entitlement)) return text;
        if (entitlement.parts() == null || entitlement.parts().isEmpty() || text == null) return LIMITED;
        var lines = Arrays.asList(text.split("\n", -1));
        var result = new ArrayList<String>();
        int offset = 0;
        for (EntitledPart part : entitlement.parts()) {
            if (part == null || part.lines() < 1 || part.lines() > lines.size() - offset) return LIMITED;
            int next = offset + part.lines();
            if (canView(principal, new Entitlement(entitlement.version(), part.resources(), List.of()))) {
                result.add(String.join("\n", lines.subList(offset, next)));
            } else if (result.isEmpty() || !LIMITED.equals(result.getLast())) {
                result.add(LIMITED);
            }
            offset = next;
        }
        return offset == lines.size() ? String.join("\n", result) : LIMITED;
    }

    public boolean canView(UUID principal, Entitlement entitlement) {
        return check(principal, entitlement, TransactionSynchronizationManager.isActualTransactionActive());
    }

    private Observation observation(String header) {
        try {
            if (header == null || header.length() > 110000) throw invalid();
            var observed = json.readValue(header, Observation.class);
            if (!"finai-publication-observation-v1".equals(observed.version()) || observed.kind() == null
                    || !KINDS.contains(observed.kind()) || observed.incomplete() || observed.counts() == null
                    || observed.receipts() == null || observed.receipts().size() > 18) throw invalid();
            Integer count = observed.counts().get("read");
            if (count == null || count < 0 || count > 18 || count < observed.receipts().size()
                    || (count > 0) != !observed.receipts().isEmpty()) throw invalid();
            return observed;
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            throw invalid();
        }
    }

    private boolean check(UUID user, Entitlement entitlement, boolean lock) {
        if (entitlement == null || !(ENTITLEMENT_VERSION.equals(entitlement.version()) || LEGACY_ENTITLEMENT.equals(entitlement.version()))
                || entitlement.resources() == null) return false;
        for (ResourceRef ref : entitlement.resources()) {
            if (ref == null || ref.id() == null || ref.kind() == null) return false;
            boolean active = switch (ref.kind()) {
                case CATEGORY -> row("""
                        SELECT id FROM core.categories
                        WHERE id=? AND (user_id=? OR is_system) AND deleted_at IS NULL
                        """ + (lock ? " FOR SHARE" : ""), ref.id(), user);
                case ACCOUNT -> row("SELECT id FROM core.accounts WHERE id=? AND user_id=? AND deleted_at IS NULL"
                        + (lock ? " FOR SHARE" : ""), ref.id(), user);
                case GOAL -> row("SELECT id FROM core.goals WHERE id=? AND user_id=? AND deleted_at IS NULL"
                        + (lock ? " FOR SHARE" : ""), ref.id(), user);
                case BUDGET -> row("SELECT id FROM core.budgets WHERE id=? AND user_id=? AND deleted_at IS NULL"
                        + (lock ? " FOR SHARE" : ""), ref.id(), user);
                case DEBT -> row("SELECT id FROM core.debts WHERE id=? AND user_id=? AND deleted_at IS NULL"
                        + (lock ? " FOR SHARE" : ""), ref.id(), user);
                case SCHEDULE -> row("SELECT id FROM core.schedules WHERE id=? AND user_id=? AND deleted_at IS NULL"
                        + (lock ? " FOR SHARE" : ""), ref.id().getLeastSignificantBits(), user);
                case CHILD_WALLET -> row("SELECT id FROM core.child_wallets WHERE id=? AND user_id=? AND deleted_at IS NULL"
                        + (lock ? " FOR SHARE" : ""), ref.id(), user);
                case GROUP -> row("""
                        SELECT g.id FROM core.groups g JOIN core.group_members m ON m.group_id=g.id
                        WHERE g.id=? AND m.user_id=? AND g.deleted_at IS NULL
                        """ + (lock ? " FOR SHARE OF g,m" : ""), ref.id(), user);
                case GROUP_CHILD_WALLET -> ref.parent() != null && row("""
                        SELECT w.id FROM core.child_wallets w
                        JOIN core.groups g ON g.id=w.group_id
                        JOIN core.group_members m ON m.group_id=g.id
                        WHERE w.id=? AND g.id=? AND m.user_id=?
                        AND g.deleted_at IS NULL AND w.deleted_at IS NULL
                        AND (w.user_id=m.user_id OR m.role::text IN ('OWNER','ADMIN'))
                        """ + (lock ? " FOR SHARE OF w,g,m" : ""), ref.id(), ref.parent(), user);
            };
            if (!active) return false;
        }
        return true;
    }

    public boolean canViewChoice(UUID user, Entitlement entitlement, String field, String option) {
        if (entitlement == null || entitlement.resources() == null) return false;
        Set<FinAiReadReceiptService.ResourceKind> kinds = switch (field) {
            case "groupId" -> Set.of(FinAiReadReceiptService.ResourceKind.GROUP);
            case "categoryId" -> Set.of(FinAiReadReceiptService.ResourceKind.CATEGORY);
            case "goalId" -> Set.of(FinAiReadReceiptService.ResourceKind.GOAL);
            case "debtId" -> Set.of(FinAiReadReceiptService.ResourceKind.DEBT);
            case "budgetId" -> Set.of(FinAiReadReceiptService.ResourceKind.BUDGET);
            case "scheduleId" -> Set.of(FinAiReadReceiptService.ResourceKind.SCHEDULE);
            case "accountId", "toAccountId", "sourceAccountId", "paymentAccountId" ->
                    Set.of(FinAiReadReceiptService.ResourceKind.ACCOUNT, FinAiReadReceiptService.ResourceKind.CHILD_WALLET);
            case "walletId" -> Set.of(FinAiReadReceiptService.ResourceKind.CHILD_WALLET,
                    FinAiReadReceiptService.ResourceKind.GROUP_CHILD_WALLET);
            default -> Set.of();
        };
        if (kinds.isEmpty()) return canView(user, entitlement);
        List<ResourceRef> chosen = entitlement.resources().stream()
                .filter(ref -> ref != null && ref.id() != null && kinds.contains(ref.kind()))
                .filter(ref -> (ref.kind() == FinAiReadReceiptService.ResourceKind.SCHEDULE
                        ? Long.toString(ref.id().getLeastSignificantBits()) : ref.id().toString()).equals(option))
                .toList();
        if (chosen.isEmpty() && "walletId".equals(field)) return depositTarget(user, entitlement, option);
        return !chosen.isEmpty() && canView(user, new Entitlement(entitlement.version(), chosen, List.of()));
    }

    /**
     * A wallet offered as a deposit target to an adult member who may not see its details: the wallet's
     * group must be part of the entitlement and the user must still be allowed to top it up
     * (ChildWalletAccess.canDeposit).
     */
    private boolean depositTarget(UUID user, Entitlement entitlement, String option) {
        UUID wallet;
        try {
            wallet = UUID.fromString(option);
        } catch (IllegalArgumentException | NullPointerException e) {
            return false;
        }
        for (ResourceRef ref : entitlement.resources()) {
            if (ref == null || ref.id() == null || ref.kind() != FinAiReadReceiptService.ResourceKind.GROUP) continue;
            boolean allowed = row("""
                    SELECT w.id FROM core.child_wallets w
                    JOIN core.groups g ON g.id=w.group_id
                    JOIN core.group_members m ON m.group_id=g.id
                    WHERE w.id=? AND g.id=? AND m.user_id=?
                    AND g.deleted_at IS NULL AND w.deleted_at IS NULL
                    AND (w.user_id IS NULL OR w.user_id<>m.user_id)
                    AND NOT EXISTS (SELECT 1 FROM core.child_wallets own WHERE own.user_id=m.user_id AND own.deleted_at IS NULL)
                    """, wallet, ref.id(), user);
            if (allowed) return true;
        }
        return false;
    }

    private boolean row(String sql, Object... parameters) {
        return Boolean.TRUE.equals(jdbc.query(sql,
                (org.springframework.jdbc.core.ResultSetExtractor<Boolean>) java.sql.ResultSet::next, parameters));
    }

    private static BusinessException invalid() {
        return new BusinessException(LIMITED, "AUTHORIZATION_ERROR", HttpStatus.FORBIDDEN);
    }
}
