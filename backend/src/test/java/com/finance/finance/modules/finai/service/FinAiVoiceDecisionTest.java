package com.finance.finance.modules.finai.service;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.assertj.core.api.Assertions.assertThat;

class FinAiVoiceDecisionTest {
    @ParameterizedTest
    @ValueSource(strings = {"Xác nhận đề xuất này.", "Tôi muốn xác nhận giao dịch này", "Hãy xác nhận đề xuất này!"})
    void acceptsExplicitConfirmation(String transcript) {
        assertThat(FinAiVoiceDecision.parse(transcript)).isEqualTo(FinAiVoiceDecision.CONFIRM);
    }

    @ParameterizedTest
    @ValueSource(strings = {"Hủy đề xuất này.", "Tôi muốn hủy bỏ giao dịch này"})
    void acceptsExplicitCancellation(String transcript) {
        assertThat(FinAiVoiceDecision.parse(transcript)).isEqualTo(FinAiVoiceDecision.CANCEL);
    }

    @ParameterizedTest
    @ValueSource(strings = {"Đồng ý", "Xác nhận", "Không xác nhận đề xuất này",
            "Tôi muốn sửa số tiền rồi xác nhận đề xuất này", "Xác nhận đề xuất này?",
            "Xác nhận đề xuất này, à không", "Hủy đề xuất này rồi tạo giao dịch mới",
            "“Xác nhận đề xuất này”", "Nút xác nhận đề xuất này có ý nghĩa gì?"})
    void rejectsAmbiguousOrNonAtomicSpeech(String transcript) {
        assertThat(FinAiVoiceDecision.parse(transcript)).isNull();
    }
}
