package com.finance.finance.modules.group.service;

import com.finance.finance.common.enums.ChoreStatus;
import com.finance.finance.common.enums.SpendRequestStatus;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.group.dto.request.ApproveSpendRequestRequest;
import com.finance.finance.modules.group.dto.request.CompleteChoreRequest;
import com.finance.finance.modules.group.dto.request.CreateChoreRequest;
import com.finance.finance.modules.group.dto.request.RejectChoreRequest;
import com.finance.finance.modules.group.dto.request.RejectSpendRequestRequest;
import com.finance.finance.modules.group.entity.ChildChore;
import com.finance.finance.modules.group.entity.ChildSpendRequest;
import com.finance.finance.modules.group.entity.ChildWallet;
import com.finance.finance.modules.group.exception.ResourceNotFoundException;
import com.finance.finance.modules.group.repository.ChildChoreRepository;
import com.finance.finance.modules.group.repository.ChildSpendRequestRepository;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.group.repository.GroupMemberRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;
import org.springframework.test.util.ReflectionTestUtils;

import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * Child wallet writes: only a guardian approves, rejects, assigns or reviews chores; never on its own wallet;
 * an ordinary member cannot act on a wallet it may not see; a wallet of another group is never reachable
 * through this group's URL. Every refusal happens before any state is saved.
 */
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class ChildManagementPolicyTest {
    @Mock ChildSpendRequestRepository spendRequestRepository;
    @Mock ChildChoreRepository choreRepository;
    @Mock ChildWalletRepository walletRepository;
    @Mock GroupMemberRepository groupMemberRepository;
    @InjectMocks ChildManagementService service;

    final UUID group = UUID.randomUUID();
    final UUID otherGroup = UUID.randomUUID();
    final UUID child = UUID.randomUUID();
    final UUID guardian = UUID.randomUUID();
    final UUID member = UUID.randomUUID();
    final UUID adminChild = UUID.randomUUID();
    ChildWallet wallet;
    ChildWallet adminChildWallet;
    ChildWallet foreign;
    ChildSpendRequest pending;
    ChildChore submitted;

    @BeforeEach
    void setUp() {
        ReflectionTestUtils.setField(service, "childWalletAccess", new ChildWalletAccess(groupMemberRepository, walletRepository));
        wallet = ChildWallet.builder().id(UUID.randomUUID()).groupId(group).userId(child).childName("Bin")
                .balance(new BigDecimal("400000")).build();
        adminChildWallet = ChildWallet.builder().id(UUID.randomUUID()).groupId(group).userId(adminChild).childName("Na")
                .balance(new BigDecimal("100000")).build();
        foreign = ChildWallet.builder().id(UUID.randomUUID()).groupId(otherGroup).userId(UUID.randomUUID()).childName("X")
                .balance(BigDecimal.TEN).build();
        for (UUID user : new UUID[]{child, guardian, member, adminChild}) {
            when(groupMemberRepository.existsByGroup_IdAndUser_Id(group, user)).thenReturn(true);
        }
        for (UUID user : new UUID[]{guardian, adminChild}) {
            when(groupMemberRepository.existsByGroup_IdAndUser_IdAndRoleIn(group, user, ChildWalletAccess.GUARDIAN_ROLES)).thenReturn(true);
        }
        when(walletRepository.findByUserId(child)).thenReturn(Optional.of(wallet));
        when(walletRepository.findByUserId(adminChild)).thenReturn(Optional.of(adminChildWallet));
        for (ChildWallet w : new ChildWallet[]{wallet, adminChildWallet, foreign}) {
            when(walletRepository.findById(w.getId())).thenReturn(Optional.of(w));
        }
        pending = ChildSpendRequest.builder().id(UUID.randomUUID()).walletId(wallet.getId()).amount(new BigDecimal("50000"))
                .description("[MONEY_REQUEST] sách").status(SpendRequestStatus.PENDING).build();
        when(spendRequestRepository.findById(pending.getId())).thenReturn(Optional.of(pending));
        submitted = ChildChore.builder().id(UUID.randomUUID()).walletId(wallet.getId()).title("Rửa bát")
                .rewardAmount(new BigDecimal("20000")).status(ChoreStatus.SUBMITTED).build();
        when(choreRepository.findById(submitted.getId())).thenReturn(Optional.of(submitted));
    }

    @Test
    void ordinaryMemberCannotApproveRejectOrAssign() {
        // The member knows the wallet (it may top it up), so the refusal is 403, not 404.
        var approve = new ApproveSpendRequestRequest();
        assertThrows(BusinessException.class,
                () -> service.approveSpendRequest(group, wallet.getId(), pending.getId(), approve, member));
        assertThrows(BusinessException.class,
                () -> service.rejectSpendRequest(group, wallet.getId(), pending.getId(), new RejectSpendRequestRequest(), member));
        assertThrows(BusinessException.class,
                () -> service.createChore(group, wallet.getId(), new CreateChoreRequest(), member));
        assertThrows(BusinessException.class,
                () -> service.approveChore(group, wallet.getId(), submitted.getId(), null, member));
        assertThrows(BusinessException.class,
                () -> service.rejectChore(group, wallet.getId(), submitted.getId(), new RejectChoreRequest(), member));
        assertThrows(BusinessException.class,
                () -> service.deleteChore(group, wallet.getId(), submitted.getId(), member));
        assertThrows(BusinessException.class,
                () -> service.cancelSpendRequest(group, wallet.getId(), pending.getId(), member));
        assertThrows(BusinessException.class,
                () -> service.deleteChildTransaction(group, wallet.getId(), pending.getId(), member));
        verify(spendRequestRepository, never()).save(any());
        verify(choreRepository, never()).save(any());
        verify(choreRepository, never()).delete(any());
    }

    @Test
    void childCannotApproveItsOwnRequestEvenAsAdmin() {
        assertThrows(BusinessException.class, () -> service.approveSpendRequest(group, wallet.getId(), pending.getId(),
                new ApproveSpendRequestRequest(), child));
        ChildSpendRequest own = ChildSpendRequest.builder().id(UUID.randomUUID()).walletId(adminChildWallet.getId())
                .amount(BigDecimal.ONE).description("[MONEY_REQUEST] x").status(SpendRequestStatus.PENDING).build();
        when(spendRequestRepository.findById(own.getId())).thenReturn(Optional.of(own));
        assertThrows(BusinessException.class, () -> service.approveSpendRequest(group, adminChildWallet.getId(), own.getId(),
                new ApproveSpendRequestRequest(), adminChild));
        assertThrows(BusinessException.class, () -> service.createChore(group, wallet.getId(), new CreateChoreRequest(), child));
        verify(spendRequestRepository, never()).save(any());
    }

    @Test
    void onlyTheChildSubmitsItsChore() {
        assertThrows(BusinessException.class,
                () -> service.completeChore(group, wallet.getId(), submitted.getId(), new CompleteChoreRequest(), guardian));
        assertThrows(BusinessException.class,
                () -> service.completeChore(group, wallet.getId(), submitted.getId(), new CompleteChoreRequest(), member));
        verify(choreRepository, never()).save(any());
    }

    @Test
    void walletOfAnotherGroupIsNeverReachedThroughThisGroup() {
        ChildChore foreignChore = ChildChore.builder().id(UUID.randomUUID()).walletId(foreign.getId())
                .status(ChoreStatus.SUBMITTED).rewardAmount(BigDecimal.ONE).build();
        when(choreRepository.findById(foreignChore.getId())).thenReturn(Optional.of(foreignChore));
        assertThrows(ResourceNotFoundException.class,
                () -> service.approveChore(group, foreign.getId(), foreignChore.getId(), null, guardian));
        assertThrows(ResourceNotFoundException.class,
                () -> service.deleteChore(group, foreign.getId(), foreignChore.getId(), guardian));
        assertThrows(ResourceNotFoundException.class,
                () -> service.completeChore(group, foreign.getId(), foreignChore.getId(), new CompleteChoreRequest(), guardian));
        verify(choreRepository, never()).delete(any());
    }
}
