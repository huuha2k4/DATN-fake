package com.finance.finance.common.upload;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import java.util.UUID;

@Component
public class AttachmentUrlSigner {

    private final byte[] secret;
    private final long ttlSeconds;

    public AttachmentUrlSigner(
            @Value("${app.jwt.secret}") String jwtSecret,
            @Value("${app.attachments.url-signing-secret:}") String signingSecret,
            @Value("${app.attachments.url-ttl-seconds:300}") long ttlSeconds) {
        String keyMaterial = signingSecret.isBlank() ? jwtSecret : signingSecret;
        if (keyMaterial.length() < 32) {
            throw new IllegalArgumentException("Attachment signing secret must contain at least 32 characters");
        }
        if (ttlSeconds < 30 || ttlSeconds > 3600) {
            throw new IllegalArgumentException("Attachment URL TTL must be between 30 and 3600 seconds");
        }
        this.secret = hmac(keyMaterial.getBytes(StandardCharsets.UTF_8), "finora:media-url-signing:v1");
        this.ttlSeconds = ttlSeconds;
    }

    public String createUrl(UUID groupId, UUID attachmentId, UUID viewerId) {
        long expires = Instant.now().getEpochSecond() + ttlSeconds;
        String signature = signGroupAttachment(groupId, attachmentId, viewerId, expires);
        return "/api/v1/groups/" + groupId + "/messages/attachments/" + attachmentId
                + "?viewer=" + viewerId + "&expires=" + expires + "&signature=" + signature;
    }

    public boolean isValid(UUID groupId, UUID attachmentId, UUID viewerId, long expires, String signature) {
        if (signature == null || signature.length() != 64 || expires <= Instant.now().getEpochSecond()) {
            return false;
        }
        byte[] expected = signGroupAttachment(groupId, attachmentId, viewerId, expires).getBytes(StandardCharsets.US_ASCII);
        byte[] actual = signature.getBytes(StandardCharsets.US_ASCII);
        return MessageDigest.isEqual(expected, actual);
    }

    public String createReceiptUrl(String storedReceiptUrl, UUID ownerUserId) {
        if (storedReceiptUrl == null || storedReceiptUrl.isBlank() || ownerUserId == null) {
            return storedReceiptUrl;
        }
        if (storedReceiptUrl.startsWith("http://") || storedReceiptUrl.startsWith("https://")) {
            return storedReceiptUrl;
        }
        String canonical = stripQuery(storedReceiptUrl);
        int idx = canonical.lastIndexOf('/');
        String filename = idx >= 0 ? canonical.substring(idx + 1) : canonical;
        if (filename.isBlank()) {
            return storedReceiptUrl;
        }
        long expires = Instant.now().getEpochSecond() + ttlSeconds;
        String signature = signPayload("receipt:" + filename + ":" + ownerUserId + ":" + expires);
        return "/uploads/receipts/" + filename
                + "?uid=" + ownerUserId
                + "&expires=" + expires
                + "&signature=" + signature;
    }

    public boolean isValidReceipt(String filename, UUID ownerUserId, long expires, String signature) {
        if (filename == null || filename.isBlank() || ownerUserId == null
                || signature == null || signature.length() != 64
                || expires <= Instant.now().getEpochSecond()) {
            return false;
        }
        byte[] expected = signPayload("receipt:" + filename + ":" + ownerUserId + ":" + expires)
                .getBytes(StandardCharsets.US_ASCII);
        byte[] actual = signature.getBytes(StandardCharsets.US_ASCII);
        return MessageDigest.isEqual(expected, actual);
    }

    public static String stripQuery(String url) {
        if (url == null) return null;
        int q = url.indexOf('?');
        return q >= 0 ? url.substring(0, q) : url;
    }

    private String signGroupAttachment(UUID groupId, UUID attachmentId, UUID viewerId, long expires) {
        // Legacy capabilities can only be redeemed by an authenticated current member.
        return viewerId == null ? signPayload(groupId + ":" + attachmentId + ":" + expires)
                : signPayload("group-attachment:" + groupId + ":" + attachmentId + ":" + viewerId + ":" + expires);
    }

    private String signPayload(String payload) {
        return HexFormat.of().formatHex(hmac(secret, payload));
    }

    private static byte[] hmac(byte[] key, String payload) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return mac.doFinal(payload.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("Cannot sign attachment URL", e);
        }
    }
}
