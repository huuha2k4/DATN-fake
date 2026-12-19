package com.finance.finance.modules.finai.service;

import java.text.Normalizer;
import java.util.Locale;
import java.util.UUID;
import java.util.regex.Pattern;

/** Interprets only complete, explicit decisions directed at the preceding proposal. */
public enum FinAiVoiceDecision {
    CONFIRM, CANCEL;

    private static final Pattern COMMAND = Pattern.compile(
            "(?:(?:tôi|mình|em) (?:muốn )?|(?:hãy|xin) )?"
                    + "(xác nhận|hủy|huỷ|hủy bỏ|huỷ bỏ) (?:đề xuất|giao dịch) này[.!]?");

    public static FinAiVoiceDecision parse(String transcript) {
        String normalized = Normalizer.normalize(transcript, Normalizer.Form.NFC)
                .toLowerCase(Locale.ROOT).strip().replaceAll("[\\p{Zs}\\t]+", " ");
        var command = COMMAND.matcher(normalized);
        if (!command.matches()) return null;
        return "xác nhận".equals(command.group(1)) ? CONFIRM : CANCEL;
    }

    public record Proposal(UUID conversationId, UUID actionId, String revision) {}
}
