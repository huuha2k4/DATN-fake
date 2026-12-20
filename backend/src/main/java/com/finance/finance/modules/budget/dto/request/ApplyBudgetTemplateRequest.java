package com.finance.finance.modules.budget.dto.request;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;

public record ApplyBudgetTemplateRequest(
        @NotEmpty @Size(max = 50) List<@NotNull @Valid BudgetItemRequest> items) {
}
