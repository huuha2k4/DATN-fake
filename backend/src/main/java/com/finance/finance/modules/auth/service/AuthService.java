package com.finance.finance.modules.auth.service;

import com.finance.finance.common.enums.SystemRole;
import com.finance.finance.common.enums.SubscriptionTier;
import com.finance.finance.common.enums.UserStatus;
import com.finance.finance.common.exception.BusinessException;
import com.finance.finance.common.security.JwtTokenProvider;
import com.finance.finance.common.service.EmailService;
import com.finance.finance.modules.audit.model.*;
import com.finance.finance.modules.audit.sanitizer.AuditDataSanitizer;
import com.finance.finance.modules.audit.service.AuditEventRequest;
import com.finance.finance.modules.audit.service.SystemAuditService;
import com.finance.finance.modules.auth.dto.request.*;
import com.finance.finance.modules.auth.dto.response.AuthResponse;
import com.finance.finance.modules.auth.dto.response.MessageResponse;
import com.finance.finance.modules.auth.entity.AuthToken;
import com.finance.finance.modules.auth.entity.RefreshToken;
import com.finance.finance.modules.auth.exception.*;
import com.finance.finance.modules.auth.repository.AuthTokenRepository;
import com.finance.finance.modules.user.entity.User;
import com.finance.finance.modules.user.dto.response.UserResponse;
import com.finance.finance.modules.user.exception.UserNotFoundException;
import com.finance.finance.modules.user.mapper.UserMapper;
import com.finance.finance.modules.user.repository.UserRepository;
import com.finance.finance.modules.group.repository.ChildWalletRepository;

import jakarta.servlet.http.HttpServletRequest;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

/**
 * Service for authentication operations
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AuthService {

    private final UserRepository userRepository;
    private final AuthTokenRepository authTokenRepository;
    private final TokenService tokenService;
    private final SystemAuditService systemAuditService;
    private final AuditDataSanitizer auditDataSanitizer;

    @Transactional(readOnly = true)
    public List<Map<String, Object>> getActiveDevices(User user) {
        return tokenService.getActiveSessions(user.getId()).stream()
                .filter(rt -> !rt.isExpired())
                .map(rt -> {
                    Map<String, Object> map = new HashMap<>();
                    map.put("id", rt.getId());
                    map.put("deviceId", rt.getDeviceId());
                    map.put("deviceName", rt.getDeviceName());
                    map.put("createdAt", rt.getCreatedAt());
                    map.put("expiresAt", rt.getExpiresAt());
                    return map;
                })
                .collect(Collectors.toList());
    }
    private final PasswordEncoder passwordEncoder;
    private final JwtTokenProvider jwtTokenProvider;
    private final org.springframework.context.ApplicationEventPublisher events;
    private final EmailService emailService;
    private final UserMapper userMapper;
    private final com.finance.finance.modules.admin.service.SystemConfigService systemConfigService;
    private final ChildWalletRepository childWalletRepository;
    private final com.finance.finance.modules.notification.service.NotificationService notificationService;
    private final com.finance.finance.modules.auth.repository.OAuthAccountRepository oauthAccountRepository;
    private final javax.sql.DataSource dataSource;

    @org.springframework.beans.factory.annotation.Autowired(required = false)
    private com.finance.finance.modules.admin.repository.NotificationTemplateRepository notificationTemplateRepository;

    @Value("${app.oauth2.google.client-id:}")
    private String googleClientId;

    @Value("${app.oauth2.google.ios-client-id:}")
    private String googleIosClientId;

    @Value("${app.oauth2.google.android-client-id:}")
    private String googleAndroidClientId;

    @Value("${app.security.max-login-attempts:5}")
    private int maxLoginAttempts;

    @Value("${app.security.lockout-duration-minutes:15}")
    private int lockoutDurationMinutes;

    private static final String PASSWORD_PATTERN = "^(?=.*[a-z])(?=.*[A-Z])(?=.*\\d)(?=.*[@$!%*?&])[A-Za-z\\d@$!%*?&]{8,}$";

    /**
     * Send email verification OTP before registering
     */
    @Transactional
    public MessageResponse sendRegistrationOtp(String email) {
        systemConfigService.requireRegistrationAllowed();
        String cleanEmail = email.trim().toLowerCase();
        log.info("Sending registration OTP to email: {}", cleanEmail);

        if (userRepository.existsByEmailAndDeletedAtIsNull(cleanEmail)) {
            throw new EmailAlreadyExistsException("Email này đã được sử dụng. Vui lòng đăng nhập hoặc dùng email khác.");
        }

        // Invalidate old tokens for this email
        authTokenRepository.invalidateTokensByEmailAndType(cleanEmail, com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION, Instant.now());

        // Generate 6-digit OTP
        int randomNum = new java.security.SecureRandom().nextInt(900000) + 100000;
        String otp = String.valueOf(randomNum);
        Instant expiresAt = Instant.now().plus(10, ChronoUnit.MINUTES);

        AuthToken authToken = new AuthToken();
        authToken.setEmail(cleanEmail);
        authToken.setToken(otp);
        authToken.setTokenType(com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION);
        authToken.setExpiresAt(expiresAt);
        authToken.setUsed(false);

        authTokenRepository.save(authToken);

        // Send email
        emailService.sendVerificationOtpEmail(cleanEmail, "bạn", otp);

        return new MessageResponse("Mã xác thực OTP đã được gửi đến email " + cleanEmail);
    }

    /**
     * Verify email OTP before completing registration (does not consume token yet)
     */
    @Transactional(readOnly = true)
    public MessageResponse verifyRegistrationOtp(String email, String otp) {
        String cleanEmail = email.trim().toLowerCase();
        String cleanOtp = otp.trim();

        AuthToken authToken = authTokenRepository.findByEmailAndTokenAndTokenType(
                cleanEmail, cleanOtp, com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION
        ).orElseThrow(() -> new BusinessException("Mã OTP xác thực email không đúng hoặc đã hết hạn"));

        if (authToken.getExpiresAt().isBefore(Instant.now())) {
            throw new BusinessException("Mã OTP đã hết hạn. Vui lòng nhấn gửi lại mã.");
        }
        if (authToken.isUsed()) {
            throw new BusinessException("Mã OTP này đã được sử dụng.");
        }

        return new MessageResponse("Email đã được xác nhận thành công!");
    }

    /**
     * Register a new user
     */
    @Transactional
    public AuthResponse register(RegisterRequest request) {
        // Kiểm tra cấu hình hệ thống: Cho phép đăng ký mới
        systemConfigService.requireRegistrationAllowed();

        String cleanEmail = request.getEmail().trim().toLowerCase();
        log.info("Registering new user: {}", cleanEmail);

        // Check if email already exists
        if (userRepository.existsByEmailAndDeletedAtIsNull(cleanEmail)) {
            throw new EmailAlreadyExistsException("Email đã được sử dụng");
        }

        // Validate OTP if provided or required
        if (request.getOtp() != null && !request.getOtp().isBlank()) {
            String otp = request.getOtp().trim();
            AuthToken authToken = authTokenRepository.findByEmailAndTokenAndTokenType(
                    cleanEmail, otp, com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION
            ).orElseThrow(() -> new BusinessException("Mã OTP xác thực email không đúng hoặc đã hết hạn"));

            if (authToken.getExpiresAt().isBefore(Instant.now())) {
                throw new BusinessException("Mã OTP đã hết hạn. Vui lòng nhấn gửi lại mã.");
            }
            if (authToken.isUsed()) {
                throw new BusinessException("Mã OTP này đã được sử dụng.");
            }

            authToken.setUsed(true);
            authToken.setUsedAt(Instant.now());
            authTokenRepository.save(authToken);
        } else {
            throw new BusinessException("Vui lòng nhấn 'Gửi mã' và nhập mã OTP 6 số để xác thực email");
        }
        
        // Check if username already exists (if provided)
        if (request.getUsername() != null && !request.getUsername().isEmpty()) {
            if (userRepository.existsByUsernameAndDeletedAtIsNull(request.getUsername())) {
                throw new BusinessException("Username đã được sử dụng");
            }
        }

        // Validate password
        validatePassword(request.getPassword());

        // Create new user (Đã xác thực email thành công ngay khi đăng ký)
        User user = new User();
        user.setEmail(cleanEmail);
        user.setUsername(request.getUsername());
        user.setPasswordHash(passwordEncoder.encode(request.getPassword()));
        user.setFullName(request.getFullName());
        user.setPhone(request.getPhone());
        user.setDateOfBirth(request.getDateOfBirth());
        // Currency fixed to VND for Vietnam market - no need to set
        // user.setPreferredCurrency("VND"); // Already default in entity
        user.setTimezone(request.getTimezone() != null ? request.getTimezone() : "Asia/Ho_Chi_Minh");
        user.setLanguage(request.getLanguage() != null ? request.getLanguage() : "vi-VN");
        user.setAvatarUrl("/default-avatar.png");
        user.setSystemRole(SystemRole.USER);
        user.setSubscriptionTier(SubscriptionTier.FREE);
        user.setUserStatus(UserStatus.ACTIVE);
        user.setEmailVerified(true);
        user.setEmailVerifiedAt(Instant.now());
        user.setMfaEnabled(false);
        user.setFailedLoginAttempts(0);

        user = userRepository.save(user);
        log.info("User registered successfully: {}", user.getId());
        systemAuditService.record(AuditEventRequest.builder()
                .eventType(AuditEventType.AUTH_REGISTER_SUCCESS)
                .actorId(user.getId())
                .actorType(AuditActorType.USER)
                .subjectUserId(user.getId())
                .resourceType("USER")
                .resourceId(user.getId())
                .build());

        // Send automatic welcome notification
        sendWelcomeNotification(
                user,
                "Chào mừng bạn đến với Finora!",
                "Chào mừng {user_name} gia nhập Finora. Khám phá ngay các tính năng lập ngân sách và trợ lý tài chính thông minh nhé!"
        );

        // Generate auth tokens
        RefreshToken refreshToken = tokenService.createRefreshToken(user, null, null);
        String accessToken = jwtTokenProvider.generateAccessToken(user, refreshToken.getSessionId());

        // Build response
        UserResponse userResponse = withChildWalletContext(userMapper.toResponse(user), user.getId());
        
        return AuthResponse.builder()
                .user(userResponse)
                .accessToken(accessToken)
                .refreshToken(refreshToken.getToken())
                .tokenType("Bearer")
                .expiresIn(jwtTokenProvider.getAccessTokenExpiration() / 1000) // Convert to seconds
                .message("Đăng ký tài khoản thành công")
                .build();
    }

    /**
     * Login with email and password
     */
    @Transactional(noRollbackFor = InvalidCredentialsException.class)
    public AuthResponse login(LoginRequest request, HttpServletRequest httpRequest) {
        log.info("User login attempt: {}", request.getLogin());


        // Find user by email or username
        User user = userRepository.lockByLogin(request.getLogin())
                .orElseThrow(() -> {
                    systemAuditService.record(AuditEventRequest.builder()
                            .eventType(AuditEventType.AUTH_LOGIN_FAILURE)
                            .outcome(AuditOutcome.FAILURE)
                            .severity(AuditSeverity.WARNING)
                            .actorType(AuditActorType.ANONYMOUS)
                            .reasonCode("INVALID_CREDENTIALS")
                            .errorCode("INVALID_CREDENTIALS")
                            .metadata(Map.of("loginHmac", String.valueOf(auditDataSanitizer.hmacIdentifier(request.getLogin()))))
                            .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                            .build());
                    return new InvalidCredentialsException("Email/Username hoặc mật khẩu không đúng");
                });

        systemConfigService.requireApplicationAccess(user);

        if (!user.isEnabled() || user.getUserStatus() == UserStatus.LOCKED) {
            throw new InvalidCredentialsException("Tài khoản không thể đăng nhập");
        }

        // Check if account is locked
        if (user.getLockedUntil() != null && user.getLockedUntil().isAfter(Instant.now())) {
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.AUTH_LOGIN_FAILURE)
                    .outcome(AuditOutcome.DENIED)
                    .severity(AuditSeverity.HIGH)
                    .actorId(user.getId())
                    .actorType(AuditActorType.USER)
                    .subjectUserId(user.getId())
                    .resourceType("USER")
                    .resourceId(user.getId())
                    .reasonCode("ACCOUNT_LOCKED")
                    .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                    .build());
            throw new AccountLockedException("Tài khoản đã bị khóa do đăng nhập sai nhiều lần", user.getLockedUntil());
        }

        // Reset lock if lockout period has passed
        if (user.getLockedUntil() != null && user.getLockedUntil().isBefore(Instant.now())) {
            user.setLockedUntil(null);
            user.setFailedLoginAttempts(0);
            userRepository.save(user);
        }

        // Verify password
        if (!passwordEncoder.matches(request.getPassword(), user.getPasswordHash())) {
            handleFailedLogin(user);
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.AUTH_LOGIN_FAILURE)
                    .outcome(AuditOutcome.FAILURE)
                    .severity(AuditSeverity.WARNING)
                    .actorId(user.getId())
                    .actorType(AuditActorType.USER)
                    .subjectUserId(user.getId())
                    .resourceType("USER")
                    .resourceId(user.getId())
                    .reasonCode("INVALID_PASSWORD")
                    .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                    .build());
            throw new InvalidCredentialsException("Email/Username hoặc mật khẩu không đúng");
        }

        // Reset failed attempts on successful login
        if (user.getFailedLoginAttempts() > 0) {
            user.setFailedLoginAttempts(0);
            userRepository.save(user);
        }


        // Get device info
        String deviceId = request.getDeviceId();
        String deviceName = request.getDeviceName();

        // Check if MFA / 2FA is enabled
        if (user.isMfaEnabled()) {
            if (request.getOtp() == null || request.getOtp().isBlank()) {
                // Generate and send 2FA OTP via email
                String otp = generate6DigitOtp(user, com.finance.finance.common.enums.TokenType.PASSWORD_RESET);
                try {
                    emailService.sendVerificationOtpEmail(user.getEmail(), user.getFullName() != null ? user.getFullName() : "bạn", otp);
                } catch (Exception e) {
                    log.error("Failed to send 2FA OTP email", e);
                }
                return AuthResponse.builder()
                        .requires2fa(true)
                        .message("Mã xác thực 2 bước (2FA) đã được gửi đến email của bạn")
                        .build();
            } else {
                // Verify provided 2FA OTP
                String inputOtp = request.getOtp().trim();
                AuthToken authToken = authTokenRepository.findByEmailAndTokenAndTokenType(
                                user.getEmail().trim().toLowerCase(),
                                inputOtp,
                                com.finance.finance.common.enums.TokenType.PASSWORD_RESET
                        )
                        .filter(t -> !t.isUsed() && t.getExpiresAt().isAfter(Instant.now()))
                        .orElse(null);

                if (authToken == null) {
                    // Try finding by user ID
                    authToken = authTokenRepository.findByTokenAndTokenType(inputOtp, com.finance.finance.common.enums.TokenType.PASSWORD_RESET)
                            .filter(t -> t.getUser() != null && t.getUser().getId().equals(user.getId()) && !t.isUsed() && t.getExpiresAt().isAfter(Instant.now()))
                            .orElseThrow(() -> {
                                systemAuditService.record(AuditEventRequest.builder()
                                        .eventType(AuditEventType.AUTH_2FA_VERIFY_FAILURE)
                                        .outcome(AuditOutcome.FAILURE)
                                        .severity(AuditSeverity.HIGH)
                                        .actorId(user.getId())
                                        .actorType(AuditActorType.USER)
                                        .subjectUserId(user.getId())
                                        .resourceType("USER")
                                        .resourceId(user.getId())
                                        .reasonCode("INVALID_2FA_OTP")
                                        .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                                        .build());
                                return new BusinessException("Mã xác thực 2FA không đúng hoặc đã hết hạn");
                            });
                }
                authToken.setUsed(true);
                authTokenRepository.save(authToken);
                systemAuditService.record(AuditEventRequest.builder()
                        .eventType(AuditEventType.AUTH_2FA_VERIFY_SUCCESS)
                        .actorId(user.getId())
                        .actorType(AuditActorType.USER)
                        .subjectUserId(user.getId())
                        .resourceType("USER")
                        .resourceId(user.getId())
                        .build());
            }
        }

        user.setLastLoginAt(Instant.now());
        // Generate auth tokens only after successful password and, when enabled, MFA.
        RefreshToken refreshToken = tokenService.createRefreshToken(user, deviceId, deviceName);
        String accessToken = jwtTokenProvider.generateAccessToken(user, refreshToken.getSessionId());

        // Send login alert email if new device
        // TODO: Implement device tracking and send alert for new devices

        log.info("User logged in successfully: {}", user.getId());
        systemAuditService.record(AuditEventRequest.builder()
                .eventType(AuditEventType.AUTH_LOGIN_SUCCESS)
                .actorId(user.getId())
                .actorType(user.getSystemRole() == SystemRole.ADMIN ? AuditActorType.ADMIN : AuditActorType.USER)
                .subjectUserId(user.getId())
                .resourceType("USER")
                .resourceId(user.getId())
                .metadata(Map.of("mfaEnabled", user.isMfaEnabled()))
                .build());

        // Build response
        UserResponse userResponse = withChildWalletContext(userMapper.toResponse(user), user.getId());
        
        return AuthResponse.builder()
                .user(userResponse)
                .accessToken(accessToken)
                .refreshToken(refreshToken.getToken())
                .tokenType("Bearer")
                .expiresIn(jwtTokenProvider.getAccessTokenExpiration() / 1000)
                .build();
    }

    /**
     * Logout user
     */
    @Transactional
    public MessageResponse logout(User user, UUID sessionId, boolean allDevices) {
        log.info("User logout: userId={}, allDevices={}", user.getId(), allDevices);

        User lockedUser = userRepository.lockActiveRecord(user.getId())
                .orElseThrow(() -> new InvalidTokenException("Account is unavailable"));
        if (lockedUser.getSessionVersion() != user.getSessionVersion()) {
            throw new InvalidTokenException("Session is no longer active");
        }
        if (allDevices) {
            lockedUser.setSessionVersion(lockedUser.getSessionVersion() + 1);
            tokenService.revokeAllUserTokens(user.getId());
            events.publishEvent(new AuthSessionLoggedOut(user.getId(), null));
        } else {
            tokenService.revokeSession(user.getId(), sessionId);
        }

        systemAuditService.record(AuditEventRequest.builder()
                .eventType(AuditEventType.AUTH_LOGOUT)
                .actorId(user.getId())
                .actorType(user.getSystemRole() == SystemRole.ADMIN ? AuditActorType.ADMIN : AuditActorType.USER)
                .subjectUserId(user.getId())
                .resourceType("USER")
                .resourceId(user.getId())
                .metadata(Map.of("allDevices", allDevices))
                .build());

        return new MessageResponse("Đăng xuất thành công");
    }

    /**
     * Refresh access token
     */
    @Transactional(noRollbackFor = RefreshTokenReuseException.class)
    public AuthResponse refreshToken(RefreshTokenRequest request, HttpServletRequest httpRequest) {
        return refreshToken(request, httpRequest, false);
    }

    @Transactional(noRollbackFor = RefreshTokenReuseException.class)
    public AuthResponse refreshToken(RefreshTokenRequest request, HttpServletRequest httpRequest, boolean includeUser) {
        log.info("Refreshing access token");

        String refreshTokenStr = request.getRefreshToken();

        // Rotate refresh token and get new tokens
        RefreshToken newRefreshToken = tokenService.rotateRefreshToken(refreshTokenStr);
        User user = newRefreshToken.getUser();

        // Generate new access token
        String accessToken = jwtTokenProvider.generateAccessToken(user, newRefreshToken.getSessionId());

        log.info("Access token refreshed successfully for user: {}", user.getId());

        return AuthResponse.builder()
                .accessToken(accessToken)
                .refreshToken(newRefreshToken.getToken())
                .user(includeUser ? withChildWalletContext(userMapper.toResponse(user), user.getId()) : null)
                .tokenType("Bearer")
                .expiresIn(jwtTokenProvider.getAccessTokenExpiration() / 1000)
                .build();
    }

    /**
     * Forgot password - send reset OTP email
     */
    @Transactional
    public MessageResponse forgotPassword(ForgotPasswordRequest request) {
        String email = request.getEmail().trim().toLowerCase();
        log.info("Forgot password request for email: {}", email);

        // Find user by email
        userRepository.findByEmailAndDeletedAtIsNull(email).ifPresent(user -> {
            // Invalidate old password reset tokens
            authTokenRepository.invalidateUserTokensByType(user.getId(), com.finance.finance.common.enums.TokenType.PASSWORD_RESET, Instant.now());

            // Generate 6-digit OTP
            String resetOtp = generate6DigitOtp(user, com.finance.finance.common.enums.TokenType.PASSWORD_RESET);
            
            // Send reset OTP email
            emailService.sendPasswordResetOtpEmail(user.getEmail(), user.getFullName(), resetOtp);
            
            log.info("Password reset OTP email sent to: {}", email);
        });

        // Always return success message
        return new MessageResponse("Mã xác thực 6 số đã được gửi đến email của bạn. Vui lòng kiểm tra hộp thư.");
    }

    /**
     * Verify password reset OTP
     */
    @Transactional(readOnly = true)
    public MessageResponse verifyPasswordResetOtp(String email, String token) {
        log.info("Verifying password reset OTP for email: {}", email);
        String cleanToken = token.trim();
        AuthToken authToken = null;

        if (email != null && !email.isBlank()) {
            User user = userRepository.findByEmailAndDeletedAtIsNull(email.trim().toLowerCase()).orElse(null);
            if (user != null) {
                authToken = authTokenRepository.findByUserIdAndTokenAndTokenType(
                        user.getId(), cleanToken, com.finance.finance.common.enums.TokenType.PASSWORD_RESET
                ).orElse(null);
            }
        }

        if (authToken == null) {
            authToken = authTokenRepository.findByTokenAndTokenType(
                    cleanToken, com.finance.finance.common.enums.TokenType.PASSWORD_RESET
            ).orElseThrow(() -> new InvalidTokenException("Mã OTP không chính xác hoặc không tồn tại"));
        }

        if (authToken.getExpiresAt().isBefore(Instant.now())) {
            throw new TokenExpiredException("Mã xác thực OTP đã hết hạn. Vui lòng yêu cầu mã mới.");
        }

        if (authToken.isUsed()) {
            throw new InvalidTokenException("Mã xác thực OTP này đã được sử dụng");
        }

        return new MessageResponse("Mã xác thực OTP hợp lệ");
    }

    /**
     * Reset password with token/OTP
     */
    @Transactional
    public MessageResponse resetPassword(ResetPasswordRequest request) {
        log.info("Resetting password with OTP/token");

        String token = request.getToken().trim();
        AuthToken authToken = null;

        if (request.getEmail() != null && !request.getEmail().isBlank()) {
            User user = userRepository.findByEmailAndDeletedAtIsNull(request.getEmail().trim().toLowerCase()).orElse(null);
            if (user != null) {
                authToken = authTokenRepository.findByUserIdAndTokenAndTokenType(
                        user.getId(), token, com.finance.finance.common.enums.TokenType.PASSWORD_RESET
                ).orElse(null);
            }
        }

        if (authToken == null) {
            authToken = authTokenRepository.findByTokenAndTokenType(
                    token, com.finance.finance.common.enums.TokenType.PASSWORD_RESET
            ).orElseThrow(() -> new InvalidTokenException("Mã OTP hoặc token không hợp lệ hoặc đã hết hạn"));
        }

        // Check if token is expired
        if (authToken.getExpiresAt().isBefore(Instant.now())) {
            throw new TokenExpiredException("Mã xác thực đã hết hạn. Vui lòng yêu cầu mã mới.");
        }

        // Check if token is already used
        if (authToken.isUsed()) {
            throw new InvalidTokenException("Mã xác thực này đã được sử dụng");
        }

        // Validate new password
        validatePassword(request.getNewPassword());

        // Update user password
        User user = authToken.getUser();
        user.setPasswordHash(passwordEncoder.encode(request.getNewPassword()));
        user.setPasswordChangedAt(Instant.now());
        userRepository.save(user);

        // Mark token as used
        authToken.setUsed(true);
        authToken.setUsedAt(Instant.now());
        authTokenRepository.save(authToken);

        // Revoke all refresh tokens for security
        tokenService.revokeAllUserTokens(user.getId());

        systemAuditService.record(AuditEventRequest.builder()
                .eventType(AuditEventType.AUTH_PASSWORD_RESET_COMPLETED)
                .actorId(user.getId())
                .actorType(AuditActorType.USER)
                .subjectUserId(user.getId())
                .resourceType("USER")
                .resourceId(user.getId())
                .build());

        log.info("Password reset successfully for user: {}", user.getId());

        return new MessageResponse("Mật khẩu đã được đặt lại thành công");
    }

    /**
     * Verify email with token/OTP
     */
    @Transactional
    public MessageResponse verifyEmail(VerifyEmailRequest request) {
        log.info("Verifying email with OTP/token");

        String token = request.getToken().trim();
        AuthToken authToken = null;

        if (request.getEmail() != null && !request.getEmail().isBlank()) {
            User user = userRepository.findByEmailAndDeletedAtIsNull(request.getEmail().trim().toLowerCase()).orElse(null);
            if (user != null) {
                authToken = authTokenRepository.findByUserIdAndTokenAndTokenType(
                        user.getId(), token, com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION
                ).orElse(null);
            }
        }

        if (authToken == null) {
            authToken = authTokenRepository.findByTokenAndTokenType(
                    token, com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION
            ).orElseThrow(() -> new InvalidTokenException("Mã xác thực OTP không chính xác hoặc đã hết hạn"));
        }

        // Check if token is expired
        if (authToken.getExpiresAt().isBefore(Instant.now())) {
            throw new TokenExpiredException("Mã xác thực đã hết hạn. Vui lòng nhấn gửi lại mã.");
        }

        // Check if token is already used
        if (authToken.isUsed()) {
            throw new InvalidTokenException("Mã xác thực đã được sử dụng");
        }

        // Update user email verification status
        User user = authToken.getUser();
        user.setEmailVerified(true);
        user.setEmailVerifiedAt(Instant.now());
        userRepository.save(user);

        // Mark token as used
        authToken.setUsed(true);
        authToken.setUsedAt(Instant.now());
        authTokenRepository.save(authToken);

        log.info("Email verified successfully for user: {}", user.getId());

        return new MessageResponse("Email đã được xác thực thành công");
    }

    /**
     * Resend verification email (OTP)
     */
    @Transactional
    public MessageResponse resendVerification(String email) {
        log.info("Resending verification OTP email to: {}", email);

        User user = userRepository.findByEmailAndDeletedAtIsNull(email.trim().toLowerCase())
                .orElseThrow(() -> new UserNotFoundException("Không tìm thấy người dùng với email này"));

        // Check if already verified
        if (user.isEmailVerified()) {
            throw new BusinessException("Email này đã được xác thực trước đó");
        }

        // Invalidate old verification tokens
        authTokenRepository.invalidateUserTokensByType(user.getId(), com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION, Instant.now());

        // Generate new 6-digit OTP
        String verificationOtp = generate6DigitOtp(user, com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION);
        
        // Send verification OTP email
        emailService.sendVerificationOtpEmail(user.getEmail(), user.getFullName(), verificationOtp);

        log.info("Verification OTP email resent to: {}", email);

        return new MessageResponse("Mã xác thực 6 số mới đã được gửi vào email của bạn");
    }

    // Helper methods

    /**
     * A child login is intentionally a reduced product surface.  Keep that fact in
     * the authentication payload so the client can enforce the same scope even on
     * a direct URL, rather than relying on a hidden menu item.
     */
    private UserResponse withChildWalletContext(UserResponse response, UUID userId) {
        childWalletRepository.findByUserId(userId).ifPresentOrElse(wallet -> {
            response.setChildAccount(true);
            response.setChildWalletId(wallet.getId());
            response.setChildWalletGroupId(wallet.getGroupId());
            response.setChildWalletName(wallet.getChildName());
        }, () -> response.setChildAccount(false));
        return response;
    }

    /**
     * Handle failed login attempt
     */
    private void handleFailedLogin(User user) {
        int attempts = user.getFailedLoginAttempts() + 1;
        user.setFailedLoginAttempts(attempts);

        if (attempts >= maxLoginAttempts) {
            // Lock account
            Instant lockedUntil = Instant.now().plus(lockoutDurationMinutes, ChronoUnit.MINUTES);
            user.setLockedUntil(lockedUntil);
            
            // Send lock notification email
            emailService.sendAccountLockedEmail(
                user.getEmail(), 
                user.getFullName(), 
                lockedUntil.toString()
            );
            
            log.warn("Account locked due to too many failed attempts: {}", user.getEmail());
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.AUTH_ACCOUNT_LOCKED)
                    .outcome(AuditOutcome.DENIED)
                    .severity(AuditSeverity.HIGH)
                    .actorId(user.getId())
                    .actorType(AuditActorType.USER)
                    .subjectUserId(user.getId())
                    .resourceType("USER")
                    .resourceId(user.getId())
                    .reasonCode("MAX_LOGIN_ATTEMPTS_EXCEEDED")
                    .metadata(Map.of("attempts", attempts))
                    .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                    .build());
        }

        userRepository.save(user);
    }

    /**
     * Validate password strength
     */
    private void validatePassword(String password) {
        if (password == null || password.length() < 8) {
            throw new BusinessException("Mật khẩu phải có ít nhất 8 ký tự");
        }

        if (!password.matches(PASSWORD_PATTERN)) {
            throw new BusinessException(
                "Mật khẩu phải chứa ít nhất một chữ hoa, một chữ thường, một số và một ký tự đặc biệt"
            );
        }
    }

    /**
     * Generate 6-digit numeric OTP for email verification or password reset (valid for 10 minutes)
     */
    private String generate6DigitOtp(User user, com.finance.finance.common.enums.TokenType tokenType) {
        int randomNum = new java.security.SecureRandom().nextInt(900000) + 100000;
        String otp = String.valueOf(randomNum);
        Instant expiresAt = Instant.now().plus(10, ChronoUnit.MINUTES);

        AuthToken authToken = new AuthToken();
        authToken.setUser(user);
        authToken.setToken(otp);
        authToken.setTokenType(tokenType);
        authToken.setExpiresAt(expiresAt);
        authToken.setUsed(false);

        authTokenRepository.save(authToken);
        return otp;
    }

    /**
     * Generate email verification token
     */
    private String generateVerificationToken(User user) {
        String token = UUID.randomUUID().toString();
        Instant expiresAt = Instant.now().plus(24, ChronoUnit.HOURS);

        AuthToken authToken = new AuthToken();
        authToken.setUser(user);
        authToken.setToken(token);
        authToken.setTokenType(com.finance.finance.common.enums.TokenType.EMAIL_VERIFICATION);
        authToken.setExpiresAt(expiresAt);
        authToken.setUsed(false);

        authTokenRepository.save(authToken);
        return token;
    }

    /**
     * Generate password reset token
     */
    private String generatePasswordResetToken(User user) {
        String token = UUID.randomUUID().toString();
        Instant expiresAt = Instant.now().plus(1, ChronoUnit.HOURS);

        // Invalidate old password reset tokens
        authTokenRepository.invalidateUserTokensByType(user.getId(), com.finance.finance.common.enums.TokenType.PASSWORD_RESET, Instant.now());

        AuthToken authToken = new AuthToken();
        authToken.setUser(user);
        authToken.setToken(token);
        authToken.setTokenType(com.finance.finance.common.enums.TokenType.PASSWORD_RESET);
        authToken.setExpiresAt(expiresAt);
        authToken.setUsed(false);

        authTokenRepository.save(authToken);
        return token;
    }

    /**
     * Authenticate with Google ID Token
     */
    @Transactional
    public AuthResponse authenticateWithGoogle(com.finance.finance.modules.auth.dto.request.GoogleAuthRequest request, HttpServletRequest httpRequest) {
        log.info("Processing Google authentication");

        var payload = verifyGoogleIdToken(request.getIdToken());
        String googleUserId = payload.getSubject();
        String email = payload.getEmail();
        boolean emailVerified = Boolean.TRUE.equals(payload.getEmailVerified());
        String name = (String) payload.get("name");
        String pictureUrl = (String) payload.get("picture");

        if (email == null || email.isBlank()) {
            throw new com.finance.finance.common.exception.BusinessException("Không thể lấy email từ tài khoản Google");
        }

        // Tìm user theo email hoặc theo OAuth account
        if (!emailVerified) {
            throw new InvalidCredentialsException("Email Google chưa được xác thực");
        }
        var googleAccount = oauthAccountRepository.findByProviderAndProviderUserId("GOOGLE", googleUserId);
        User user = googleAccount.isPresent()
                ? userRepository.lockActiveRecord(googleAccount.get().getUserId())
                        .orElseThrow(() -> new InvalidCredentialsException("Tài khoản không thể đăng nhập"))
                : userRepository.lockByEmail(email).orElse(null);
        if (user != null && (!user.isEnabled() || !user.isAccountNonLocked())) {
            throw new InvalidCredentialsException("Tài khoản không thể đăng nhập");
        }
        if (user == null) {
            systemConfigService.requireRegistrationAllowed();
        } else {
            systemConfigService.requireApplicationAccess(user);
        }
        boolean isNewRegistration = false;

        if (user == null) {
            isNewRegistration = true;
            // Đăng ký mới qua Google
            String usernameCandidate = email.split("@")[0].replaceAll("[^a-zA-Z0-9_]", "");
            if (usernameCandidate.length() < 3) usernameCandidate = "user" + System.currentTimeMillis() % 10000;
            String uniqueUsername = usernameCandidate;
            int counter = 1;
            while (userRepository.findActiveUserByUsername(uniqueUsername).isPresent()
                    || userRepository.existsByUsername(uniqueUsername)) {
                uniqueUsername = usernameCandidate + counter++;
            }

            user = User.builder()
                    .email(email)
                    .username(uniqueUsername)
                    .fullName(name != null && !name.isBlank() ? name : uniqueUsername)
                    .avatarUrl(pictureUrl)
                    .emailVerified(emailVerified)
                    .emailVerifiedAt(emailVerified ? Instant.now() : null)
                    .userStatus(com.finance.finance.common.enums.UserStatus.ACTIVE)
                    .systemRole(com.finance.finance.common.enums.SystemRole.USER)
                    .subscriptionTier(com.finance.finance.common.enums.SubscriptionTier.FREE)
                    .preferredCurrency("VND")
                    .timezone("Asia/Ho_Chi_Minh")
                    .language("vi-VN")
                    .failedLoginAttempts(0)
                    .lastLoginAt(Instant.now())
                    .build();

            user = userRepository.save(user);
            log.info("New user created via Google login: {}", user.getId());

            sendWelcomeNotification(
                    user,
                    "Chào mừng bạn đến với Finora!",
                    "Chào mừng {user_name} gia nhập Finora. Khám phá ngay các tính năng lập ngân sách và trợ lý tài chính thông minh nhé!"
            );
        } else {
            // Cập nhật thông tin nếu có
            if (user.getAvatarUrl() == null && pictureUrl != null) {
                user.setAvatarUrl(pictureUrl);
            }
            if (!user.isEmailVerified() && emailVerified) {
                user.setEmailVerified(true);
                user.setEmailVerifiedAt(Instant.now());
            }
            user.setLastLoginAt(Instant.now());
            user.setFailedLoginAttempts(0);
            user = userRepository.save(user);
        }

        // Lưu / Cập nhật liên kết OAuth Account
        final UUID currentUserId = user.getId();
        oauthAccountRepository.findByProviderAndProviderUserId("GOOGLE", googleUserId)
                .orElseGet(() -> oauthAccountRepository.save(
                        com.finance.finance.modules.auth.entity.OAuthAccount.builder()
                                .userId(currentUserId)
                                .provider("GOOGLE")
                                .providerUserId(googleUserId)
                                .emailAtProvider(email)
                                .build()
                ));

        String deviceId = httpRequest != null ? httpRequest.getHeader("X-Device-Id") : null;
        String deviceName = httpRequest != null ? httpRequest.getHeader("X-Device-Name") : null;

        RefreshToken refreshToken = tokenService.createRefreshToken(user, deviceId, deviceName);
        String accessToken = jwtTokenProvider.generateAccessToken(user, refreshToken.getSessionId());

        systemAuditService.record(AuditEventRequest.builder()
                .eventType(AuditEventType.AUTH_GOOGLE_LOGIN_SUCCESS)
                .actorId(user.getId())
                .actorType(user.getSystemRole() == SystemRole.ADMIN ? AuditActorType.ADMIN : AuditActorType.USER)
                .subjectUserId(user.getId())
                .resourceType("USER")
                .resourceId(user.getId())
                .metadata(Map.of("isNewUser", isNewRegistration))
                .build());

        UserResponse userResponse = withChildWalletContext(userMapper.toResponse(user), user.getId());

        return AuthResponse.builder()
                .user(userResponse)
                .accessToken(accessToken)
                .refreshToken(refreshToken.getToken())
                .tokenType("Bearer")
                .expiresIn(jwtTokenProvider.getAccessTokenExpiration() / 1000)
                .isNewUser(isNewRegistration)
                .message("Đăng nhập bằng Google thành công")
                .build();
    }

    com.google.api.client.googleapis.auth.oauth2.GoogleIdToken.Payload verifyGoogleIdToken(String rawToken) {
        java.util.List<String> validAudiences = new java.util.ArrayList<>();
        if (googleClientId != null && !googleClientId.isBlank()) validAudiences.add(googleClientId.trim());
        if (googleIosClientId != null && !googleIosClientId.isBlank()) validAudiences.add(googleIosClientId.trim());
        if (googleAndroidClientId != null && !googleAndroidClientId.isBlank()) validAudiences.add(googleAndroidClientId.trim());

        log.info("Processing Google authentication with validAudiences: {}", validAudiences);

        com.google.api.client.googleapis.auth.oauth2.GoogleIdTokenVerifier verifier =
                new com.google.api.client.googleapis.auth.oauth2.GoogleIdTokenVerifier.Builder(
                        new com.google.api.client.http.javanet.NetHttpTransport(),
                        new com.google.api.client.json.gson.GsonFactory()
                )
                .setAudience(validAudiences)
                .build();

        com.google.api.client.googleapis.auth.oauth2.GoogleIdToken idToken;
        try {
            idToken = verifier.verify(rawToken);
        } catch (Exception e) {
            log.warn("Google ID token verification failed");
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.AUTH_GOOGLE_LOGIN_FAILURE)
                    .outcome(AuditOutcome.FAILURE)
                    .severity(AuditSeverity.WARNING)
                    .actorType(AuditActorType.ANONYMOUS)
                    .reasonCode("INVALID_GOOGLE_TOKEN")
                    .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                    .build());
            throw new com.finance.finance.common.exception.BusinessException("Token Google không hợp lệ hoặc đã hết hạn");
        }

        if (idToken == null) {
            log.warn("GoogleIdToken is null after verifier.verify for token length={}", rawToken != null ? rawToken.length() : 0);
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.AUTH_GOOGLE_LOGIN_FAILURE)
                    .outcome(AuditOutcome.FAILURE)
                    .severity(AuditSeverity.WARNING)
                    .actorType(AuditActorType.ANONYMOUS)
                    .reasonCode("GOOGLE_TOKEN_AUDIENCE_MISMATCH")
                    .policyOverride(AuditFailurePolicy.MANDATORY_REQUIRES_NEW)
                    .build());
            throw new com.finance.finance.common.exception.BusinessException("Xác thực Google thất bại (Token không khớp audience hoặc không hợp lệ)");
        }

        return idToken.getPayload();
    }

    private void sendWelcomeNotification(User user, String fallbackTitle, String fallbackBody) {
        try {
            var template = notificationTemplateRepository != null
                    ? notificationTemplateRepository.lockByCode("AUTO_WELCOME").orElse(null)
                    : null;
            if (template != null && Boolean.FALSE.equals(template.getIsActive())) {
                return;
            }

            String userName = user.getFullName() != null && !user.getFullName().isBlank()
                    ? user.getFullName()
                    : (user.getUsername() != null ? user.getUsername() : "bạn");
            String titleTemplate = template != null && template.getTitle() != null
                    ? template.getTitle()
                    : fallbackTitle;
            String bodyTemplate = template != null && template.getBodyTemplate() != null
                    ? template.getBodyTemplate()
                    : fallbackBody;

            com.finance.finance.common.enums.NotificationPriority priority =
                    com.finance.finance.common.enums.NotificationPriority.NORMAL;
            if (template != null && template.getPriority() != null) {
                try {
                    priority = com.finance.finance.common.enums.NotificationPriority.valueOf(
                            template.getPriority().trim().toUpperCase(java.util.Locale.ROOT));
                } catch (IllegalArgumentException ignored) {}
            }

            notificationService.createNotification(
                    user.getId(),
                    com.finance.finance.common.enums.NotificationType.SYSTEM,
                    priority,
                    titleTemplate.replace("{user_name}", userName),
                    bodyTemplate.replace("{user_name}", userName),
                    "/dashboard",
                    "Khám phá ngay"
            );

            if (template != null && notificationTemplateRepository != null) {
                template.setTotalDispatched((template.getTotalDispatched() != null ? template.getTotalDispatched() : 0L) + 1L);
                template.setLastDispatchedAt(Instant.now());
                notificationTemplateRepository.save(template);
            }
        } catch (Exception ex) {
            log.warn("Failed to create welcome notification for user {}: {}", user.getId(), ex.getMessage());
        }
    }
}
