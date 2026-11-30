package com.finance.finance.modules.auth.repository;

import com.finance.finance.modules.auth.entity.RefreshToken;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Set;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface RefreshTokenRepository extends JpaRepository<RefreshToken, UUID> {
    
    Optional<RefreshToken> findByToken(String token);

    @Query("SELECT rt.user.id FROM RefreshToken rt WHERE rt.token = :token")
    Optional<UUID> findOwnerId(@Param("token") String token);
    
    List<RefreshToken> findByUserIdAndRevokedFalse(UUID userId);
    
    boolean existsByUserIdAndSessionIdAndRevokedFalseAndExpiresAtAfter(UUID userId, UUID sessionId, Instant now);

    @Query("SELECT DISTINCT rt.sessionId FROM RefreshToken rt WHERE rt.sessionId IN :ids AND rt.revoked = false AND rt.expiresAt > :now")
    Set<UUID> findActiveSessionIds(@Param("ids") Collection<UUID> ids, @Param("now") Instant now);

    @Modifying
    @Query("UPDATE RefreshToken rt SET rt.revoked = true, rt.revokedAt = :revokedAt WHERE rt.user.id = :userId AND rt.revoked = false")
    void revokeAllByUserId(@Param("userId") UUID userId, @Param("revokedAt") Instant revokedAt);
    
    @Modifying
    @Query("UPDATE RefreshToken rt SET rt.revoked = true, rt.revokedAt = :revokedAt WHERE rt.user.id = :userId AND rt.sessionId = :sessionId AND rt.revoked = false")
    void revokeSession(@Param("userId") UUID userId, @Param("sessionId") UUID sessionId, @Param("revokedAt") Instant revokedAt);
    
    @Modifying
    @Query("DELETE FROM RefreshToken rt WHERE rt.expiresAt < :now")
    void deleteExpiredTokens(@Param("now") Instant now);
}
