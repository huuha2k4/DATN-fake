package com.finance.finance.modules.finai.service;

import com.finance.finance.modules.finai.dto.FinAiClarification;
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

class FinAiDraftChoiceTest {
    @Test
    void publicChoiceIsStableForTheDraftAndDoesNotExposeTheResource() throws Exception {
        var resource = UUID.randomUUID().toString();
        var option = new FinAiClarification.Option(resource, "Ví tiền mặt · mã " + resource.substring(24));
        var first = new FinAiClarification(UUID.randomUUID(), "accountId", Instant.now().plusSeconds(60), List.of(option));
        var second = new FinAiClarification(UUID.randomUUID(), "accountId", first.expiresAt(), List.of(option));
        var method = FinAiChatService.class.getDeclaredMethod("publicChoices", FinAiClarification.class);
        method.setAccessible(true);
        var published = (FinAiClarification) method.invoke(null, first);
        var replayed = (FinAiClarification) method.invoke(null, first);
        var other = (FinAiClarification) method.invoke(null, second);

        assertThat(published.options()).isEqualTo(replayed.options());
        assertThat(published.options().getFirst().label()).isEqualTo("Ví tiền mặt");
        assertThat(published.options().getFirst().id()).startsWith("opt_").doesNotContain(resource)
                .isNotEqualTo(other.options().getFirst().id());
        assertThat(first.options().getFirst().id()).isEqualTo(resource);
    }
}
