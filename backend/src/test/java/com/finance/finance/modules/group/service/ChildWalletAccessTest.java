package com.finance.finance.modules.group.service;

import com.finance.finance.modules.group.entity.ChildWallet;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.group.repository.GroupMemberRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import java.time.LocalDateTime;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.when;

/**
 * Child wallet policy (PO decision, final FinAI round): the child sees and uses its own wallet; a guardian
 * (group OWNER/ADMIN) sees and manages the group's wallets but never its own; another adult member only tops up.
 */
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class ChildWalletAccessTest {
    @Mock GroupMemberRepository members;
    @Mock ChildWalletRepository wallets;
    @InjectMocks ChildWalletAccess access;

    final UUID group = UUID.randomUUID();
    final UUID child = UUID.randomUUID();
    final UUID sibling = UUID.randomUUID();
    final UUID guardian = UUID.randomUUID();
    final UUID member = UUID.randomUUID();
    final UUID outsider = UUID.randomUUID();
    final UUID adminChild = UUID.randomUUID();

    ChildWallet wallet(UUID owner) {
        return ChildWallet.builder().id(UUID.randomUUID()).groupId(group).userId(owner).childName("Bé").build();
    }

    void roles() {
        for (UUID user : new UUID[]{child, sibling, guardian, member, adminChild}) {
            when(members.existsByGroup_IdAndUser_Id(group, user)).thenReturn(true);
        }
        for (UUID user : new UUID[]{guardian, adminChild}) {
            when(members.existsByGroup_IdAndUser_IdAndRoleIn(group, user, ChildWalletAccess.GUARDIAN_ROLES)).thenReturn(true);
        }
        for (UUID user : new UUID[]{child, sibling, adminChild}) {
            when(wallets.findByUserId(user)).thenReturn(Optional.of(wallet(user)));
        }
    }

    @Test
    void childSeesAndUsesOnlyOwnWallet() {
        roles();
        assertTrue(access.canView(wallet(child), child));
        assertTrue(access.canTransact(wallet(child), child));
        assertFalse(access.canView(wallet(sibling), child));
        assertFalse(access.canTransact(wallet(sibling), child));
        assertEquals("CHILD", access.access(wallet(child), child));
        assertNull(access.access(wallet(sibling), child));
    }

    @Test
    void childNeverApprovesOrTopsUpItself() {
        roles();
        assertFalse(access.canManage(wallet(child), child));
        assertFalse(access.canDeposit(wallet(child), child));
        // even a child who is an ADMIN of the group
        assertFalse(access.canManage(wallet(adminChild), adminChild));
        assertTrue(access.canView(wallet(adminChild), adminChild));
    }

    @Test
    void guardianSeesAndManagesWalletsOfTheGroup() {
        roles();
        assertTrue(access.canView(wallet(child), guardian));
        assertTrue(access.canView(wallet(null), guardian));
        assertTrue(access.canManage(wallet(child), guardian));
        assertTrue(access.canTransact(wallet(null), guardian));
        assertTrue(access.canDeposit(wallet(child), guardian));
        assertEquals("GUARDIAN", access.access(wallet(child), guardian));
    }

    @Test
    void ordinaryMemberOnlyTopsUp() {
        roles();
        assertFalse(access.canView(wallet(child), member));
        assertFalse(access.canManage(wallet(child), member));
        assertFalse(access.canTransact(wallet(child), member));
        assertTrue(access.canDeposit(wallet(child), member));
        assertEquals("DEPOSIT_ONLY", access.access(wallet(child), member));
        assertFalse(access.isGuardian(group, member));
    }

    @Test
    void outsiderGetsNothing() {
        roles();
        assertFalse(access.canView(wallet(child), outsider));
        assertFalse(access.canDeposit(wallet(child), outsider));
        assertNull(access.access(wallet(child), outsider));
    }

    @Test
    void revokedGuardianOrRemovedChildLosesAccess() {
        roles();
        when(members.existsByGroup_IdAndUser_IdAndRoleIn(group, guardian, ChildWalletAccess.GUARDIAN_ROLES)).thenReturn(false);
        assertFalse(access.canView(wallet(child), guardian));
        assertFalse(access.canManage(wallet(child), guardian));
        assertEquals("DEPOSIT_ONLY", access.access(wallet(child), guardian));
        when(members.existsByGroup_IdAndUser_Id(group, child)).thenReturn(false);
        assertFalse(access.canView(wallet(child), child));
        assertFalse(access.canTransact(wallet(child), child));
    }

    @Test
    void deletedWalletIsNeverVisible() {
        roles();
        ChildWallet deleted = wallet(child);
        deleted.setDeletedAt(LocalDateTime.now());
        assertFalse(access.canView(deleted, child));
        assertFalse(access.canView(deleted, guardian));
        assertFalse(access.canDeposit(deleted, member));
        assertNull(access.access(deleted, guardian));
    }
}
