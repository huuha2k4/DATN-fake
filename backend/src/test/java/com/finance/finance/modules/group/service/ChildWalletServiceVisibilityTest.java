package com.finance.finance.modules.group.service;

import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.modules.group.dto.request.DepositWalletRequest;
import com.finance.finance.modules.group.dto.response.ChildWalletResponse;
import com.finance.finance.modules.group.entity.ChildWallet;
import com.finance.finance.modules.group.exception.ResourceNotFoundException;
import com.finance.finance.modules.group.repository.ChildSpendRequestRepository;
import com.finance.finance.modules.group.repository.ChildWalletRepository;
import com.finance.finance.modules.group.repository.GroupMemberRepository;
import com.finance.finance.modules.user.repository.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.test.util.ReflectionTestUtils;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

/** Child wallet REST views: full for the child and guardians, identity only for other adult members. */
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class ChildWalletServiceVisibilityTest {
    @Mock ChildWalletRepository walletRepository;
    @Mock ChildSpendRequestRepository spendRequestRepository;
    @Mock GroupMemberRepository groupMemberRepository;
    @Mock UserRepository userRepository;
    @InjectMocks ChildWalletService service;

    final UUID group = UUID.randomUUID();
    final UUID bin = UUID.randomUUID();
    final UUID bong = UUID.randomUUID();
    final UUID guardian = UUID.randomUUID();
    final UUID member = UUID.randomUUID();
    final UUID outsider = UUID.randomUUID();

    @BeforeEach
    void policy() {
        ReflectionTestUtils.setField(service, "childWalletAccess", new ChildWalletAccess(groupMemberRepository, walletRepository));
        for (UUID user : new UUID[]{bin, bong, guardian, member}) {
            when(groupMemberRepository.existsByGroup_IdAndUser_Id(group, user)).thenReturn(true);
        }
        when(groupMemberRepository.existsByGroup_IdAndUser_IdAndRoleIn(group, guardian, ChildWalletAccess.GUARDIAN_ROLES))
                .thenReturn(true);
        when(walletRepository.findByUserId(bin)).thenReturn(Optional.of(wallet(bin, "Bin")));
        when(walletRepository.findByUserId(bong)).thenReturn(Optional.of(wallet(bong, "Bông")));
    }

    ChildWallet wallet(UUID owner, String name) {
        return ChildWallet.builder().id(UUID.randomUUID()).groupId(group).userId(owner).childName(name)
                .dateOfBirth(LocalDate.parse("2016-05-01")).balance(new BigDecimal("400000")).currency("VND").build();
    }

    @Test
    void guardianListsEveryWalletInFullWithPaging() {
        when(walletRepository.findByGroupId(group)).thenReturn(List.of(wallet(bin, "Bin"), wallet(bong, "Bông"), wallet(null, "Na")));
        Page<ChildWalletResponse> first = service.getWallets(group, PageRequest.of(0, 2), guardian);
        assertEquals(3, first.getTotalElements());
        assertEquals(List.of("Bin", "Bông"), first.getContent().stream().map(ChildWalletResponse::getChildName).toList());
        assertEquals(new BigDecimal("400000"), first.getContent().get(0).getBalance());
        assertEquals("GUARDIAN", first.getContent().get(0).getAccess());
        Page<ChildWalletResponse> second = service.getWallets(group, PageRequest.of(1, 2), guardian);
        assertEquals(List.of("Na"), second.getContent().stream().map(ChildWalletResponse::getChildName).toList());
    }

    @Test
    void childListsOnlyOwnWallet() {
        when(walletRepository.findByGroupId(group)).thenReturn(List.of(wallet(bin, "Bin"), wallet(bong, "Bông")));
        Page<ChildWalletResponse> page = service.getWallets(group, PageRequest.of(0, 20), bin);
        assertEquals(1, page.getTotalElements());
        assertEquals("Bin", page.getContent().get(0).getChildName());
        assertEquals("CHILD", page.getContent().get(0).getAccess());
    }

    @Test
    void ordinaryMemberListsDepositTargetsWithoutMoneyOrPersonalData() {
        when(walletRepository.findByGroupId(group)).thenReturn(List.of(wallet(bin, "Bin"), wallet(bong, "Bông")));
        var rows = service.getWallets(group, PageRequest.of(0, 20), member).getContent();
        assertEquals(List.of("Bin", "Bông"), rows.stream().map(ChildWalletResponse::getChildName).toList());
        for (ChildWalletResponse row : rows) {
            assertEquals("DEPOSIT_ONLY", row.getAccess());
            assertNull(row.getBalance());
            assertNull(row.getDateOfBirth());
            assertNull(row.getUserId());
            assertNull(row.getChildUsername());
            assertNull(row.getAllowanceAccountId());
            assertNull(row.getStats());
        }
    }

    @Test
    void outsiderIsRejected() {
        assertThrows(ResourceNotFoundException.class, () -> service.getWallets(group, PageRequest.of(0, 20), outsider));
    }

    @Test
    void walletDetailFollowsThePolicy() {
        ChildWallet sibling = wallet(bong, "Bông");
        when(walletRepository.findByIdAndNotDeleted(sibling.getId())).thenReturn(Optional.of(sibling));
        // another child: not even the identity
        assertThrows(ResourceNotFoundException.class, () -> service.getWallet(group, sibling.getId(), bin));
        assertEquals(new BigDecimal("400000"), service.getWallet(group, sibling.getId(), bong).getBalance());
        assertEquals(new BigDecimal("400000"), service.getWallet(group, sibling.getId(), guardian).getBalance());
        assertNull(service.getWallet(group, sibling.getId(), member).getBalance());
    }

    @Test
    void childAccountCannotTopUpAWallet() {
        ChildWallet sibling = wallet(bong, "Bông");
        when(walletRepository.findById(sibling.getId())).thenReturn(Optional.of(sibling));
        when(groupMemberRepository.existsByGroup_IdAndUser_Id(group, bin)).thenReturn(true);
        var request = new DepositWalletRequest();
        request.setAmount(new BigDecimal("50000"));
        // Bin may not see Bông's wallet at all: 404, not a hint that the wallet exists.
        assertThrows(ResourceNotFoundException.class, () -> service.deposit(group, sibling.getId(), request, bin));
        // Bông sees its own wallet but tops it up through its guardians: 403.
        assertThrows(BusinessException.class, () -> service.deposit(group, sibling.getId(), request, bong));
    }
}
