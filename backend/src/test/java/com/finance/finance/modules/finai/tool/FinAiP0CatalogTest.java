package com.finance.finance.modules.finai.tool;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.TreeMap;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FinAiP0CatalogTest {
    @Test
    void springRegistryMatchesTheApprovedBaseline() throws Exception {
        var mapper = new ObjectMapper();
        var snapshot = new TreeMap<String, Object>();
        for (var tool : new FinAiToolRegistry().all()) {
            var definition = new LinkedHashMap<String, Object>();
            definition.put("mode", tool.mode());
            definition.put("allowed", tool.allowedArguments().stream().sorted().toList());
            definition.put("required", tool.requiredArguments().stream().sorted().toList());
            definition.put("input", tool.inputSchema());
            definition.put("output", tool.outputSchema());
            definition.put("permission", tool.permission());
            definition.put("timeoutMs", Math.toIntExact(tool.timeout().toMillis()));
            snapshot.put(tool.name(), definition);
        }
        JsonNode actual = mapper.valueToTree(snapshot);
        normalizeRequired(actual);
        var export = System.getProperty("finai.p0.catalog.export");
        if (export != null) {
            Files.writeString(Path.of(export), mapper.writerWithDefaultPrettyPrinter().writeValueAsString(actual) + "\n");
        } else {
            var expected = mapper.readTree(Files.readString(Path.of("../tests/finai-p0/spring-catalog.json")));
            normalizeRequired(expected);
            assertEquals(expected.size(), actual.size());
            for (String name : snapshot.keySet()) {
                assertEquals(expected.get(name), actual.get(name), name);
            }
        }
    }

    private static void normalizeRequired(JsonNode node) {
        if (node.get("required") instanceof ArrayNode required) {
            var fields = new ArrayList<String>();
            required.forEach(field -> fields.add(field.asText()));
            required.removeAll();
            fields.stream().sorted().forEach(required::add);
        }
        node.forEach(FinAiP0CatalogTest::normalizeRequired);
    }
}
