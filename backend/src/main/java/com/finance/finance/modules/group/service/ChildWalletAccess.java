package com.finance.finance.modules.group.service;

import com.finance.finance.common.enums.MemberRole;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.group.exception.ResourceNotFoundException;
import com.finance.finance.modules.group.entity.ChildWallet;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.group.repository.GroupMemberRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.UUID;

/**
 * The child-wallet policy, shared by REST, FinAI READ/WRITE, proposals and confirmation.
 * <ul>
 *   <li>The child sees and uses its own wallet (it must still be a member of the wallet's group).</li>
 *   <li>A guardian (OWNER or ADMIN of the wallet's group) sees the group's wallets and manages them:
 *       approves or rejects spend requests, creates and reviews chores, sets limits.</li>
 *   <li>Any other adult member may only top up a wallet: it learns the wallet's identity (child name)
 *       but never its balance, transactions, requests or chores.</li>
 *   <li>Nobody approves their own request: a child who is also an admin cannot manage its own wallet.</li>
 * </ul>
 */
@Component
@RequiredArgsConstructor
public class ChildWalletAccess {
    public static final List<MemberRole> GUARDIAN_ROLES = List.of(MemberRole.OWNER, MemberRole.ADMIN);
    public static final String ACCESS_CHILD = "CHILD";
    public static final String ACCESS_GUARDIAN = "GUARDIAN";
    public static final String ACCESS_DEPOSIT_ONLY = "DEPOSIT_ONLY";

    private final GroupMemberRepository members;
    private final ChildWalletRepository wallets;

    public boolean isGuardian(UUID groupId, UUID viewer) {
        return groupId != null && viewer != null
                && members.existsByGroup_IdAndUser_IdAndRoleIn(groupId, viewer, GUARDIAN_ROLES);
    }

    private boolean live(ChildWallet wallet, UUID user) {
        return wallet != null && user != null && wallet.getDeletedAt() == null;
    }

    /** The wallet's own child, still a member of the wallet's group. */
    public boolean isOwnChild(ChildWallet wallet, UUID user) {
        return live(wallet, user) && user.equals(wallet.getUserId())
                && members.existsByGroup_IdAndUser_Id(wallet.getGroupId(), user);
    }

    /** Balance, transactions, requests and chores. */
    public boolean canView(ChildWallet wallet, UUID viewer) {
        if (!live(wallet, viewer)) return false;
        if (viewer.equals(wallet.getUserId())) return isOwnChild(wallet, viewer);
        return isGuardian(wallet.getGroupId(), viewer);
    }

    /** Approve/reject requests, chores, limits. Never on one's own wallet. */
    public boolean canManage(ChildWallet wallet, UUID actor) {
        return live(wallet, actor) && !actor.equals(wallet.getUserId()) && isGuardian(wallet.getGroupId(), actor);
    }

    /** Spend from, record in, or ask money for the wallet: its child or a guardian. */
    public boolean canTransact(ChildWallet wallet, UUID actor) {
        return isOwnChild(wallet, actor) || canManage(wallet, actor);
    }

    /** Top up: any adult member of the wallet's group (child accounts use their own wallet instead). */
    public boolean canDeposit(ChildWallet wallet, UUID actor) {
        return live(wallet, actor) && !actor.equals(wallet.getUserId())
                && members.existsByGroup_IdAndUser_Id(wallet.getGroupId(), actor)
                && wallets.findByUserId(actor).isEmpty();
    }

    /** CHILD, GUARDIAN, DEPOSIT_ONLY, or null when the user may not even know the wallet. */
    public String access(ChildWallet wallet, UUID user) {
        if (canView(wallet, user)) return user.equals(wallet.getUserId()) ? ACCESS_CHILD : ACCESS_GUARDIAN;
        return canDeposit(wallet, user) ? ACCESS_DEPOSIT_ONLY : null;
    }

    /** 404 when the wallet is not even visible; 403 when visible but the action is not allowed. */
    public void require(boolean allowed, ChildWallet wallet, UUID user, String action) {
        if (allowed) return;
        if (access(wallet, user) == null) throw new ResourceNotFoundException("Child wallet not found");
        throw new BusinessException("Bạn không có quyền " + action + " cho ví của bé", "CHILD_WALLET_FORBIDDEN",
                HttpStatus.FORBIDDEN);
    }
}
