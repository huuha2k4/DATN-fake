package com.finance.finance.modules.finai.client;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class FinAiIntentContextTest {
    private final ObjectMapper json = new ObjectMapper();
    private final Instant now = Instant.parse("2026-12-15T08:00:00Z");

    @Test
    void onlyLatestUnexpiredRevisionCanResume() throws Exception {
        var delta = json.readTree("""
                {"schemaVersion":1,"baseRevision":"previous","focus":{
                  "operation":"overview","scopeRef":"PERSONAL","filters":{"category":"Ăn uống"},
                  "timeSpec":{"start":"2026-12-01","end":"2026-12-15"},
                  "previousTimeSpec":null,"slots":{},"turnRef":"fixture-turn"}}
                """);
        var state = FinAiIntentContext.published(delta, "previous", now);
        assertNotNull(state);
        var stored = json.valueToTree(state);
        assertNotNull(FinAiIntentContext.request(now.toString(), stored, now.plusSeconds(5)).state());
        assertNull(FinAiIntentContext.request("another", stored, now.plusSeconds(5)).state());
        assertNull(FinAiIntentContext.request(now.toString(), stored, now.plusSeconds(1800)).state());
        assertNull(FinAiIntentContext.published(delta, "another", now));
    }

    @Test
    void partialOutcomeSurvivesWithoutStoringFinancialValues() throws Exception {
        var delta = json.readTree("""
                {"schemaVersion":1,"baseRevision":"previous","focus":{
                  "operation":"overview","scopeRef":"PERSONAL","filters":{},"slots":{},
                  "turnRef":"fixture-turn","answered":["expense_total"],"unanswered":["category_rank"]}}
                """);
        var state = FinAiIntentContext.published(delta, "previous", now);
        assertNotNull(state);
        var value = json.valueToTree(state);
        assertNotNull(FinAiIntentContext.request(now.toString(), value, now.plusSeconds(1)).state());
        assertNull(FinAiIntentContext.published(json.readTree(delta.toString().replace(
                "category_rank", "budget_count")), "previous", now));
    }

    @Test
    void rejectsOldMajorAndValuesOutsideThePrivateFilterContract() throws Exception {
        var delta = json.readTree("""
                {"schemaVersion":1,"baseRevision":"previous","focus":{
                  "operation":"overview","scopeRef":"PERSONAL","filters":{"accountId":"test"},
                  "slots":{},"turnRef":"fixture-turn"}}
                """);
        assertNull(FinAiIntentContext.published(delta, "previous", now));
        var unsupported = json.readTree("{\"schemaVersion\":2}");
        assertNull(FinAiIntentContext.request(now.toString(), unsupported, now).state());
    }
}
