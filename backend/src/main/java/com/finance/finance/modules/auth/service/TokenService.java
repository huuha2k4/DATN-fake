package com.finance.finance.modules.auth.service;

import com.finance.finance.modules.auth.entity.RefreshToken;
import com.finance.finance.modules.user.entity.User;
import com.finance.finance.modules.auth.exception.InvalidTokenException;
import com.finance.finance.modules.auth.exception.TokenExpiredException;
import com.finance.finance.modules.auth.exception.RefreshTokenReuseException;
import com.finance.finance.modules.auth.repository.RefreshTokenRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class TokenService {
    
    private final RefreshTokenRepository refreshTokenRepository;
    private final org.springframework.context.ApplicationEventPublisher events;
    private final com.finance.finance.modules.user.repository.UserRepository userRepository;
    private final com.finance.finance.modules.admin.service.SystemConfigService systemConfigService;
    private final SecureRandom secureRandom = new SecureRandom();
    
    @Value("${app.jwt.refresh-token-expiration}")
    private long refreshTokenExpiration;
    
    /**
     * Create a new refresh token
     */
    @Transactional
    public RefreshToken createRefreshToken(User user, String deviceId, String deviceName) {
        String token = generateSecureToken();
        
        RefreshToken refreshToken = RefreshToken.builder()
                .user(user)
                .token(token)
                .sessionId(UUID.randomUUID())
                .deviceId(deviceId != null ? deviceId : "unknown")
                .deviceName(deviceName != null ? deviceName : "Unknown Device")
                .expiresAt(Instant.now().plusMillis(refreshTokenExpiration))
                .revoked(false)
                .build();
        
        refreshTokenRepository.save(refreshToken);
        log.debug("Created refresh token for user: {}, device: {}", user.getId(), deviceName);
        
        return refreshToken;
    }
    
    /**
     * Rotate refresh token (invalidate old one, create new one)
     * Implements refresh token rotation for security
     */
    @Transactional(noRollbackFor = RefreshTokenReuseException.class)
    public RefreshToken rotateRefreshToken(String oldTokenValue) {
        UUID ownerId = refreshTokenRepository.findOwnerId(oldTokenValue)
                .orElseThrow(() -> new InvalidTokenException("Invalid refresh token"));
        User owner = userRepository.lockActiveRecord(ownerId)
                .orElseThrow(() -> new InvalidTokenException("Invalid refresh token"));
        if (!owner.isEnabled() || !owner.isAccountNonLocked()) {
            throw new InvalidTokenException("Account is unavailable");
        }
        systemConfigService.requireApplicationAccess(owner);
        // Find and validate old token
        RefreshToken oldToken = refreshTokenRepository.findByToken(oldTokenValue)
                .orElseThrow(() -> new InvalidTokenException("Refresh token không tồn tại"));
        
        if (oldToken.isExpired()) {
            throw new TokenExpiredException("Refresh token expired");
        }
        if (oldToken.isRevoked()) {
            if (oldToken.getReplacedById() == null) {
                throw new InvalidTokenException("Refresh token revoked");
            }
            revokeSession(ownerId, oldToken.getSessionId());
            log.warn("Refresh token reuse detected for user {}", ownerId);
            throw new RefreshTokenReuseException();
        }

        // Revoke old token
        oldToken.setRevoked(true);
        oldToken.setRevokedAt(Instant.now());
        refreshTokenRepository.save(oldToken);
        
        // Create new token
        String newTokenValue = generateSecureToken();
        
        RefreshToken newToken = RefreshToken.builder()
                .user(oldToken.getUser())
                .token(newTokenValue)
                .sessionId(oldToken.getSessionId())
                .deviceId(oldToken.getDeviceId())
                .deviceName(oldToken.getDeviceName())
                .expiresAt(Instant.now().plusMillis(refreshTokenExpiration))
                .revoked(false)
                .build();
        
        refreshTokenRepository.save(newToken);
        
        // Link old token to new token for theft detection
        oldToken.setReplacedById(newToken.getId());
        refreshTokenRepository.save(oldToken);
        
        log.debug("Rotated refresh token for user: {}", oldToken.getUser().getId());
        
        return newToken;
    }
    
    /**
     * Revoke all refresh tokens for a user
     */
    @Transactional
    public void revokeAllUserTokens(UUID userId) {
        refreshTokenRepository.revokeAllByUserId(userId, Instant.now());
        log.info("Revoked all refresh tokens for user: {}", userId);
    }
    
    @Transactional
    public void revokeSession(UUID userId, UUID sessionId) {
        refreshTokenRepository.revokeSession(userId, sessionId, Instant.now());
        events.publishEvent(new AuthSessionLoggedOut(userId, sessionId));
    }

    @Transactional(readOnly = true)
    public java.util.List<RefreshToken> getActiveSessions(UUID userId) {
        return refreshTokenRepository.findByUserIdAndRevokedFalse(userId);
    }

    /**
     * Generate a cryptographically secure random token
     */
    private String generateSecureToken() {
        byte[] randomBytes = new byte[32];
        secureRandom.nextBytes(randomBytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(randomBytes);
    }
}
