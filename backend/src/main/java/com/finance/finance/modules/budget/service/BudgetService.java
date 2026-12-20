package com.finance.finance.modules.budget.service;

import com.finance.finance.common.enums.AlertLevel;
import com.finance.finance.common.enums.BudgetPeriodType;
import com.finance.finance.common.enums.BudgetStatus;
import com.finance.finance.common.enums.CategoryKind;
import com.finance.finance.modules.audit.model.AuditEventType;
import com.finance.finance.modules.audit.service.AuditEventRequest;
import com.finance.finance.modules.audit.service.SystemAuditService;
import com.finance.finance.modules.budget.dto.request.*;
import com.finance.finance.modules.budget.dto.response.*;
import com.finance.finance.modules.budget.entity.Budget;
import com.finance.finance.modules.budget.entity.BudgetItem;
import com.finance.finance.modules.budget.exception.BudgetNotFoundException;
import com.finance.finance.modules.budget.exception.DuplicateCategoryInBudgetException;
import com.finance.finance.modules.budget.exception.OverlappingBudgetException;
import com.finance.finance.modules.budget.repository.BudgetItemRepository;
import com.finance.finance.modules.budget.repository.BudgetRepository;
import com.finance.finance.modules.category.entity.Category;
import com.finance.finance.modules.category.repository.CategoryRepository;
import com.finance.finance.modules.transaction.repository.TransactionRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;
import java.util.*;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
@Slf4j
public class BudgetService {

    private final BudgetRepository budgetRepository;
    private final BudgetItemRepository budgetItemRepository;
    private final com.finance.finance.modules.notification.engine.BudgetAlerts budgetAlerts;
    private final CategoryRepository categoryRepository;
    private final TransactionRepository transactionRepository;

    @Autowired(required = false)
    private SystemAuditService systemAuditService;

    /**
     * Tạo budget mới
     */
    @Transactional
    public BudgetResponse createBudget(UUID userId, CreateBudgetRequest request) {
        budgetRepository.lockBudgetWrites(userId);
        log.info("Creating budget for user: {}, name: {}", userId, request.getName());

        // Validate dates
        if (request.getEndDate().isBefore(request.getStartDate())) {
            throw new IllegalArgumentException("Ngày kết thúc phải sau ngày bắt đầu");
        }

        if (request.getPeriodType() == BudgetPeriodType.MONTHLY) {
            YearMonth month = YearMonth.from(request.getStartDate());
            request.setName(monthlyBudgetName(month));
            request.setStartDate(month.atDay(1));
            request.setEndDate(month.atEndOfMonth());
        } else if (request.getName() == null || request.getName().isBlank()) {
            throw new IllegalArgumentException("Tên ngân sách không được để trống");
        }

        // Check overlapping budgets (auto-clean empty 0đ shells that have no items)
        List<Budget> overlapping = budgetRepository.findOverlappingBudgets(userId, request.getPeriodType(),
                request.getStartDate(), request.getEndDate(), null);
        for (Budget existing : overlapping) {
            boolean isEmptyShell = (existing.getTotalAmount() == null || existing.getTotalAmount().signum() <= 0)
                    && budgetItemRepository.findAllByBudgetId(existing.getId()).isEmpty();
            if (isEmptyShell) {
                existing.setDeletedAt(LocalDateTime.now());
                budgetRepository.save(existing);
            } else {
                throw new OverlappingBudgetException("Đã tồn tại ngân sách cho khoảng thời gian này");
            }
        }

        // Validate total amount matches sum of items
        if (request.getItems() != null && !request.getItems().isEmpty()) {
            BigDecimal itemsSum = request.getItems().stream()
                    .map(CreateBudgetRequest.BudgetItemRequest::getAmount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            
            if (itemsSum.compareTo(request.getTotalAmount()) != 0) {
                throw new IllegalArgumentException(
                        "Tổng số tiền của các danh mục phải bằng tổng ngân sách");
            }
        }

        // Create budget
        Budget budget = Budget.builder()
                .userId(userId)
                .name(request.getName())
                .periodType(request.getPeriodType())
                .startDate(request.getStartDate())
                .endDate(request.getEndDate())
                .totalAmount(request.getTotalAmount())
                .currencyCode(request.getCurrencyCode())
                .rolloverEnabled(Boolean.TRUE.equals(request.getRolloverEnabled()))
                .alertThresholdPercentage(Objects.requireNonNullElse(request.getAlertThresholdPercentage(), 80))
                .spentAmount(BigDecimal.ZERO)
                .status(BudgetStatus.ON_TRACK)
                .build();

        budget = budgetRepository.save(budget);

        // Create budget items
        if (request.getItems() != null) {
            for (CreateBudgetRequest.BudgetItemRequest itemRequest : request.getItems()) {
                // Validate category exists
                categoryRepository.findByIdAndUserIdOrSystem(itemRequest.getCategoryId(), userId)
                        .orElseThrow(() -> new IllegalArgumentException("Danh mục không tồn tại"));

                BudgetItem item = BudgetItem.builder()
                        .budget(budget)
                        .categoryId(itemRequest.getCategoryId())
                        .amount(itemRequest.getAmount())
                        .alertThresholdPercentage(Objects.requireNonNullElse(itemRequest.getAlertThresholdPercentage(), 80))
                        .spentAmount(BigDecimal.ZERO)
                        .alertLevel(AlertLevel.OK)
                        .transactionCount(0)
                        .build();
                
                budget.addItem(item);
            }
            budgetRepository.save(budget);
        }

        recalculateBudget(budget);

        log.info("Budget created successfully: {}", budget.getId());
        if (systemAuditService != null) {
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.BUDGET_CREATED)
                    .actorId(userId)
                    .subjectUserId(userId)
                    .resourceType("BUDGET")
                    .resourceId(budget.getId())
                    .newValues(Map.of("totalAmount", budget.getTotalAmount()))
                    .build());
        }
        budgetAlerts.evaluate(userId);
        return mapToResponse(budget, false);
    }

    /**
     * Kiểm tra xung đột cho FinAI create_budget:
     * - Bỏ qua ngân sách rỗng (0 đ, 0 danh mục)
     * - Nếu đã có ngân sách trong kỳ nhưng chưa có danh mục người dùng muốn tạo -> cho phép gộp thêm vào ngân sách đó
     * - Chỉ báo lỗi nếu danh mục đó đã tồn tại trong ngân sách kỳ này
     */
    @Transactional(readOnly = true)
    public Optional<String> findFinAiBudgetConflictMessage(UUID userId, CreateBudgetRequest request) {
        List<Budget> overlapping = budgetRepository.findOverlappingBudgets(
                userId, request.getPeriodType(), request.getStartDate(), request.getEndDate(), null);
        for (Budget existing : overlapping) {
            List<BudgetItem> existingItems = budgetItemRepository.findAllByBudgetId(existing.getId());
            boolean isEmptyShell = (existing.getTotalAmount() == null || existing.getTotalAmount().signum() <= 0)
                    && existingItems.isEmpty();
            if (isEmptyShell) continue;

            if (request.getItems() != null) {
                for (CreateBudgetRequest.BudgetItemRequest itemReq : request.getItems()) {
                    boolean dup = existingItems.stream()
                            .anyMatch(ei -> ei.getCategoryId().equals(itemReq.getCategoryId()));
                    if (dup) {
                        String catName = categoryRepository.findByIdAndUserIdOrSystem(itemReq.getCategoryId(), userId)
                                .map(Category::getName)
                                .orElse("danh mục này");
                        return Optional.of("Danh mục " + catName + " đã có hạn mức trong " + existing.getName()
                                + " rồi. Bạn có thể yêu cầu mình cập nhật hạn mức mới hoặc kiểm tra trong mục Quản lý Ngân sách!");
                    }
                }
            }
        }
        return Optional.empty();
    }

    /**
     * Tạo ngân sách mới hoặc gộp thêm danh mục vào ngân sách cùng kỳ đã có (dùng cho FinAI).
     */
    @Transactional
    public BudgetResponse createOrMergeBudget(UUID userId, CreateBudgetRequest request) {
        return createOrMergeBudget(userId, request, false, null);
    }

    @Transactional(readOnly = true)
    public Optional<Budget> findFinAiBudgetMergeTarget(UUID userId, CreateBudgetRequest request) {
        return budgetRepository.findOverlappingBudgets(
                userId, request.getPeriodType(), request.getStartDate(), request.getEndDate(), null)
                .stream().filter(budget -> !isEmptyBudget(budget)).findFirst();
    }

    private boolean isEmptyBudget(Budget budget) {
        return (budget.getTotalAmount() == null || budget.getTotalAmount().signum() <= 0)
                && budgetItemRepository.findAllByBudgetId(budget.getId()).isEmpty();
    }

    public static String monthlyBudgetName(YearMonth month) {
        return String.format(Locale.ROOT, "Ngân sách tháng %02d/%d", month.getMonthValue(), month.getYear());
    }

    private Optional<Budget> monthlyBudget(UUID userId, YearMonth month) {
        var plans = budgetRepository.findBudgetForMonth(userId, month.getYear(), month.getMonthValue());
        if (plans.size() > 1) throw new OverlappingBudgetException("Có nhiều kế hoạch tháng. Hãy kiểm tra trong Quản lý ngân sách.");
        return plans.stream().findFirst();
    }

    public enum AllocationOperation { ADD, SET, INCREASE }

    public record AllocationChange(UUID categoryId, Integer itemVersion, BigDecimal before, BigDecimal after) {}

    public record MonthlyAllocationPlan(UUID budgetId, Integer version, String name, LocalDate start, LocalDate end,
                                        BigDecimal afterTotal, List<AllocationChange> changes) {
        public String revision() {
            return UUID.nameUUIDFromBytes(toString().getBytes(StandardCharsets.UTF_8)).toString();
        }
    }

    @Transactional(readOnly = true)
    public MonthlyAllocationPlan previewMonthlyAllocation(UUID userId, CreateBudgetRequest request,
                                                           AllocationOperation operation) {
        YearMonth month = YearMonth.from(request.getStartDate());
        Budget budget = monthlyBudget(userId, month).orElse(null);
        var changes = new ArrayList<AllocationChange>();
        BigDecimal total = budget == null ? BigDecimal.ZERO : budget.getTotalAmount();
        for (var item : request.getItems()) {
            var existing = budget == null ? Optional.<BudgetItem>empty() : budget.getItems().stream()
                    .filter(row -> row.getCategoryId().equals(item.getCategoryId())).findFirst();
            if (operation == AllocationOperation.ADD && existing.isPresent()) {
                throw new DuplicateCategoryInBudgetException("Danh mục đã có hạn mức. Bạn muốn đặt thành số tiền mới hay cộng thêm?");
            }
            if (operation != AllocationOperation.ADD && existing.isEmpty()) {
                throw new DuplicateCategoryInBudgetException("Danh mục chưa có hạn mức trong tháng này. Hãy yêu cầu thêm khoản mới.");
            }
            BigDecimal before = existing.map(BudgetItem::getAmount).orElse(BigDecimal.ZERO);
            BigDecimal after = operation == AllocationOperation.INCREASE ? before.add(item.getAmount()) : item.getAmount();
            changes.add(new AllocationChange(item.getCategoryId(), existing.map(BudgetItem::getVersion).orElse(null), before, after));
            total = total.add(after.subtract(before));
        }
        return new MonthlyAllocationPlan(budget == null ? null : budget.getId(), budget == null ? null : budget.getVersion(),
                budget == null ? monthlyBudgetName(month) : budget.getName(),
                budget == null ? month.atDay(1) : budget.getStartDate(), budget == null ? month.atEndOfMonth() : budget.getEndDate(),
                total, List.copyOf(changes));
    }

    @Transactional
    public BudgetResponse applyMonthlyAllocation(UUID userId, CreateBudgetRequest request, AllocationOperation operation,
                                                  String expectedRevision) {
        budgetRepository.lockBudgetWrites(userId);
        var current = previewMonthlyAllocation(userId, request, operation);
        if (!current.revision().equals(expectedRevision)) {
            throw new OverlappingBudgetException("Hạn mức hoặc kế hoạch đích đã thay đổi. Hãy tạo lại đề xuất.");
        }
        if (current.budgetId() == null) return createBudget(userId, request);
        Budget budget = budgetRepository.findByIdAndUserId(current.budgetId(), userId).orElseThrow();
        for (int index = 0; index < request.getItems().size(); index++) {
            var item = request.getItems().get(index);
            var change = current.changes().get(index);
            if (operation == AllocationOperation.ADD) {
                addBudgetItem(userId, budget.getId(), BudgetItemRequest.builder().categoryId(item.getCategoryId())
                        .amount(change.after()).alertThresholdPercentage(item.getAlertThresholdPercentage()).build());
            } else {
                var existing = budget.getItems().stream().filter(row -> row.getCategoryId().equals(item.getCategoryId()))
                        .findFirst().orElseThrow();
                updateBudgetItem(userId, budget.getId(), existing.getId(), UpdateBudgetItemRequest.builder()
                        .amount(change.after()).version(change.itemVersion()).build());
            }
        }
        return getBudgetById(userId, budget.getId());
    }

    @Transactional
    public BudgetResponse createOrMergeBudget(UUID userId, CreateBudgetRequest request, boolean verifyTarget,
                                               UUID expectedBudgetId) {
        budgetRepository.lockBudgetWrites(userId);
        List<Budget> overlapping = budgetRepository.findOverlappingBudgets(
                userId, request.getPeriodType(), request.getStartDate(), request.getEndDate(), null);
        List<Budget> empty = overlapping.stream().filter(this::isEmptyBudget).toList();
        Budget nonEmptyExisting = overlapping.stream().filter(existing -> !empty.contains(existing)).findFirst().orElse(null);
        UUID actualBudgetId = nonEmptyExisting == null ? null : nonEmptyExisting.getId();
        if (verifyTarget && !Objects.equals(expectedBudgetId, actualBudgetId)) {
            throw new com.finance.finance.common.exception.BusinessException(
                    "Ngân sách đích đã thay đổi. Hãy tạo lại đề xuất.",
                    "FINAI_STALE_PROPOSAL", org.springframework.http.HttpStatus.CONFLICT);
        }
        for (Budget existing : empty) {
            existing.setDeletedAt(LocalDateTime.now());
            budgetRepository.save(existing);
        }

        if (nonEmptyExisting == null) {
            return createBudget(userId, request);
        }

        if (request.getItems() != null) {
            for (CreateBudgetRequest.BudgetItemRequest itemReq : request.getItems()) {
                BudgetItemRequest addReq = BudgetItemRequest.builder()
                        .categoryId(itemReq.getCategoryId())
                        .amount(itemReq.getAmount())
                        .alertThresholdPercentage(itemReq.getAlertThresholdPercentage() != null
                                ? itemReq.getAlertThresholdPercentage() : 80)
                        .build();
                addBudgetItem(userId, nonEmptyExisting.getId(), addReq);
            }
        }
        return getBudgetById(userId, nonEmptyExisting.getId());
    }

    /**
     * Thêm hạn mức danh mục cho tháng đã chọn (Tự động tạo hoặc lấy Budget tháng đó và thêm item)
     */
    @Transactional
    public BudgetResponse.BudgetItemResponse addCategoryBudgetForMonth(
            UUID userId,
            Integer year,
            Integer month,
            BudgetItemRequest request) {
        log.info("Adding category budget for month {}/{} user: {}", month, year, userId);

        budgetRepository.lockBudgetWrites(userId);
        var period = YearMonth.of(year, month);
        var budget = monthlyBudget(userId, period).orElseGet(() -> createMonthlyBudgetShell(userId, period));
        return addBudgetItem(userId, budget.getId(), request);
    }

    public record TemplateApplication(int added, int skipped) {}

    @Transactional
    public TemplateApplication addMissingTemplateItems(UUID userId, int year, int month,
                                                        List<BudgetItemRequest> requests) {
        var period = YearMonth.of(year, month);
        budgetRepository.lockBudgetWrites(userId);

        var categoryIds = new HashSet<UUID>();
        for (var item : requests) {
            if (!categoryIds.add(item.getCategoryId())) {
                throw new DuplicateCategoryInBudgetException("Mẫu ngân sách chứa danh mục trùng lặp");
            }
            categoryRepository.findByIdAndUserIdOrSystem(item.getCategoryId(), userId)
                    .filter(category -> category.getKind() == CategoryKind.EXPENSE)
                    .orElseThrow(() -> new IllegalArgumentException("Danh mục chi tiêu không tồn tại"));
        }

        var budget = monthlyBudget(userId, period).orElseGet(() -> createMonthlyBudgetShell(userId, period));
        int added = 0;
        for (var item : requests) {
            if (!budgetItemRepository.existsByBudgetIdAndCategoryId(budget.getId(), item.getCategoryId(), null)) {
                addBudgetItem(userId, budget.getId(), item);
                added++;
            }
        }
        return new TemplateApplication(added, requests.size() - added);
    }

    private Budget createMonthlyBudgetShell(UUID userId, YearMonth month) {
        return budgetRepository.save(Budget.builder()
                .userId(userId)
                .name(monthlyBudgetName(month))
                .periodType(BudgetPeriodType.MONTHLY)
                .startDate(month.atDay(1))
                .endDate(month.atEndOfMonth())
                .totalAmount(BigDecimal.ZERO)
                .currencyCode("VND")
                .rolloverEnabled(false)
                .alertThresholdPercentage(80)
                .spentAmount(BigDecimal.ZERO)
                .status(BudgetStatus.ON_TRACK)
                .build());
    }

    /**
     * Lấy danh sách budgets
     */
    @Transactional(readOnly = true)
    public BudgetListResponse getBudgets(UUID userId, BudgetStatus status, 
                                        BudgetPeriodType periodType, Integer year, Integer month) {
        return getBudgets(userId, status, periodType, year, month, false);
    }

    @Transactional(readOnly = true)
    public BudgetListResponse getBudgets(UUID userId, BudgetStatus status,
                                        BudgetPeriodType periodType, Integer year, Integer month,
                                        boolean filterStatusWithPeriod) {
        log.info("Getting budgets for user: {}", userId);

        List<Budget> budgets;
        if (year != null) {
            budgets = budgetRepository.findByPeriod(userId, periodType, year, month);
        } else {
            budgets = budgetRepository.findByUserIdWithFilters(userId, null, periodType);
        }

        return summarizeBudgets(budgets, status, filterStatusWithPeriod || year == null, filterStatusWithPeriod);
    }

    @Transactional(readOnly = true)
    public BudgetListResponse getFinAiBudgetsInWindow(UUID userId, BudgetStatus status,
                                                     BudgetPeriodType periodType, LocalDate from, LocalDate to) {
        var budgets = budgetRepository.findFinAiBudgetsInWindow(userId, periodType, from, to);
        return summarizeBudgets(budgets, status, true, true);
    }

    private BudgetListResponse summarizeBudgets(List<Budget> budgets, BudgetStatus status,
                                                boolean filterStatus, boolean includeCategoryLimits) {
        List<BudgetListResponse.BudgetSummaryItem> summaryItems = budgets.stream()
                .map(budget -> mapToSummaryItem(budget, includeCategoryLimits))
                .filter(item -> status == null || !filterStatus || item.getStatus() == status)
                .collect(Collectors.toList());

        // Calculate summary
        BudgetListResponse.Summary summary = calculateListSummary(summaryItems);

        return BudgetListResponse.builder()
                .budgets(summaryItems)
                .summary(summary)
                .build();
    }

    /**
     * Lấy chi tiết budget
     */
    @Transactional(readOnly = true)
    public BudgetResponse getBudgetById(UUID userId, UUID budgetId) {
        log.info("Getting budget detail: {}", budgetId);

        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        return mapToResponse(budget, true);
    }

    /**
     * Cập nhật budget
     */
    @Transactional
    public BudgetResponse updateBudget(UUID userId, UUID budgetId, UpdateBudgetRequest request) {
        budgetRepository.lockBudgetWrites(userId);
        log.info("Updating budget: {}", budgetId);

        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        // Check version
        if (!budget.getVersion().equals(request.getVersion())) {
            throw new IllegalStateException("Dữ liệu đã bị thay đổi bởi người khác. Vui lòng tải lại.");
        }

        // Update fields
        if (request.getName() != null) {
            budget.setName(request.getName());
        }
        if (request.getTotalAmount() != null) {
            budget.setTotalAmount(request.getTotalAmount());
        }
        if (request.getAlertThresholdPercentage() != null) {
            budget.setAlertThresholdPercentage(request.getAlertThresholdPercentage());
        }
        if (request.getRolloverEnabled() != null) {
            budget.setRolloverEnabled(request.getRolloverEnabled());
        }

        budget = budgetRepository.save(budget);
        recalculateBudget(budget);

        log.info("Budget updated successfully: {}", budgetId);
        if (systemAuditService != null) {
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.BUDGET_UPDATED)
                    .actorId(userId)
                    .subjectUserId(userId)
                    .resourceType("BUDGET")
                    .resourceId(budgetId)
                    .newValues(Map.of("totalAmount", budget.getTotalAmount()))
                    .build());
        }
        budgetAlerts.evaluate(userId);
        return mapToResponse(budget, false);
    }

    /**
     * Xóa budget
     */
    @Transactional
    public void deleteBudget(UUID userId, UUID budgetId, Integer version) {
        budgetRepository.lockBudgetWrites(userId);
        log.info("Deleting budget: {}", budgetId);

        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        if (!budget.getVersion().equals(version)) {
            throw new IllegalStateException("Dữ liệu đã bị thay đổi bởi người khác. Vui lòng tải lại.");
        }

        budget.softDelete();
        budgetRepository.save(budget);
        log.info("Budget deleted successfully: {}", budgetId);
        if (systemAuditService != null) {
            systemAuditService.record(AuditEventRequest.builder()
                    .eventType(AuditEventType.BUDGET_DELETED)
                    .actorId(userId)
                    .subjectUserId(userId)
                    .resourceType("BUDGET")
                    .resourceId(budgetId)
                    .build());
        }
    }

    /**
     * Lấy trạng thái chi tiêu hiện tại
     */
    @Transactional(readOnly = true)
    public BudgetStatusResponse getBudgetStatus(UUID userId, UUID budgetId) {
        log.info("Getting budget status: {}", budgetId);

        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        // Calculate projections
        long totalDays = ChronoUnit.DAYS.between(budget.getStartDate(), budget.getEndDate()) + 1;
        long elapsedDays = ChronoUnit.DAYS.between(budget.getStartDate(), LocalDate.now()) + 1;
        long remainingDays = ChronoUnit.DAYS.between(LocalDate.now(), budget.getEndDate());

        BigDecimal dailyBudget = budget.getTotalAmount()
                .divide(BigDecimal.valueOf(totalDays), 2, RoundingMode.HALF_UP);
        BigDecimal dailyBudgetRemaining = remainingDays > 0 ?
                budget.getRemainingAmount().divide(BigDecimal.valueOf(remainingDays), 2, RoundingMode.HALF_UP) :
                BigDecimal.ZERO;

        BigDecimal projectedSpending = budget.getSpentAmount()
                .divide(BigDecimal.valueOf(elapsedDays), 2, RoundingMode.HALF_UP)
                .multiply(BigDecimal.valueOf(totalDays));

        BigDecimal projectedOverspend = projectedSpending.compareTo(budget.getTotalAmount()) > 0 ?
                projectedSpending.subtract(budget.getTotalAmount()) : BigDecimal.ZERO;

        // Get categories at risk
        List<BudgetItem> itemsAtRisk = budgetItemRepository.findItemsAtRisk(budgetId);
        List<BudgetStatusResponse.CategoryAtRisk> categoriesAtRisk = itemsAtRisk.stream()
                .map(item -> BudgetStatusResponse.CategoryAtRisk.builder()
                        .categoryId(item.getCategoryId())
                        .categoryName(getCategoryName(item.getCategoryId()))
                        .percentageUsed(item.getPercentageUsed())
                        .alertLevel(item.getAlertLevel())
                        .build())
                .collect(Collectors.toList());

        // Generate recommendations
        List<String> recommendations = generateRecommendations(budget, dailyBudgetRemaining, 
                projectedOverspend, remainingDays);

        return BudgetStatusResponse.builder()
                .budgetId(budgetId)
                .status(budget.getStatus())
                .alertLevel(calculateAlertLevel(budget))
                .totalAmount(budget.getTotalAmount())
                .spentAmount(budget.getSpentAmount())
                .remaining(budget.getRemainingAmount())
                .percentageUsed(budget.getPercentageUsed())
                .daysRemaining((int) remainingDays)
                .dailyBudgetRemaining(dailyBudgetRemaining)
                .projectedSpending(projectedSpending)
                .projectedOverspend(projectedOverspend)
                .categoriesAtRisk(categoriesAtRisk)
                .recommendations(recommendations)
                .build();
    }

    /**
     * Thêm budget item
     */
    @Transactional
    public BudgetResponse.BudgetItemResponse addBudgetItem(UUID userId, UUID budgetId, 
                                                          BudgetItemRequest request) {
        budgetRepository.lockBudgetWrites(userId);
        log.info("Adding budget item to budget: {}", budgetId);

        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        // Check if category already exists in budget
        if (budgetItemRepository.existsByBudgetIdAndCategoryId(budgetId, request.getCategoryId(), null)) {
            throw new DuplicateCategoryInBudgetException("Danh mục đã tồn tại trong ngân sách");
        }

        // Validate category exists
        categoryRepository.findByIdAndUserIdOrSystem(request.getCategoryId(), userId)
                .orElseThrow(() -> new IllegalArgumentException("Danh mục không tồn tại"));

        BudgetItem item = BudgetItem.builder()
                .budget(budget)
                .categoryId(request.getCategoryId())
                .name(request.getName())
                .amount(request.getAmount())
                .alertThresholdPercentage(Objects.requireNonNullElse(request.getAlertThresholdPercentage(), 80))
                .spentAmount(BigDecimal.ZERO)
                .alertLevel(AlertLevel.OK)
                .transactionCount(0)
                .build();

        item = budgetItemRepository.save(item);

        // Update budget total amount
        budget.setTotalAmount(budget.getTotalAmount().add(request.getAmount()));
        budget.addItem(item);
        recalculateBudgetItem(item, budget);
        item = budgetItemRepository.save(item);

        log.info("Budget item added successfully: {}", item.getId());

        budgetAlerts.evaluate(userId, item.getCategoryId());
        return mapItemToResponse(item);
    }

    /**
     * Cập nhật budget item
     */
    @Transactional
    public BudgetResponse.BudgetItemResponse updateBudgetItem(UUID userId, UUID budgetId, 
                                                             UUID itemId, UpdateBudgetItemRequest request) {
        budgetRepository.lockBudgetWrites(userId);
        log.info("Updating budget item: {}", itemId);

        BudgetItem item = budgetItemRepository.findByIdAndBudgetId(itemId, budgetId)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy budget item"));

        // Verify budget ownership
        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        // Check version if provided
        if (request.getVersion() != null && !item.getVersion().equals(request.getVersion())) {
            throw new IllegalStateException("Dữ liệu đã bị thay đổi bởi người khác. Vui lòng tải lại.");
        }

        if (request.getName() != null) {
            item.setName(request.getName().trim());
        }

        if (request.getAmount() != null) {
            BigDecimal diff = request.getAmount().subtract(item.getAmount());
            item.setAmount(request.getAmount());
            budget.setTotalAmount(budget.getTotalAmount().add(diff).max(BigDecimal.ZERO));
        }
        if (request.getAlertThresholdPercentage() != null) {
            item.setAlertThresholdPercentage(request.getAlertThresholdPercentage());
        }

        recalculateBudgetItem(item, budget);

        log.info("Budget item updated successfully: {}", itemId);
        budgetAlerts.evaluate(userId, item.getCategoryId());
        return mapItemToResponse(item);
    }

    /**
     * Xóa budget item
     */
    @Transactional
    public void deleteBudgetItem(UUID userId, UUID budgetId, UUID itemId) {
        budgetRepository.lockBudgetWrites(userId);
        log.info("Deleting budget item: {}", itemId);

        // Verify budget ownership
        Budget budget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        BudgetItem item = budgetItemRepository.findByIdAndBudgetId(itemId, budgetId)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy budget item"));

        budget.setTotalAmount(budget.getTotalAmount().subtract(item.getAmount()).max(BigDecimal.ZERO));
        budget.removeItem(item);
        budgetItemRepository.delete(item);

        recalculateBudget(budget);
        budgetRepository.save(budget);

        log.info("Budget item deleted successfully: {}", itemId);
    }

    /**
     * Lấy tổng quan tất cả budgets
     */
    @Transactional(readOnly = true)
    public BudgetSummaryResponse getBudgetsSummary(UUID userId, String period) {
        log.info("Getting budgets summary for user: {}", userId);

        // Get current period budget
        Budget currentBudget = budgetRepository.findCurrentMonthBudget(userId, LocalDate.now())
                .orElse(null);

        BudgetSummaryResponse.CurrentPeriod currentPeriod = null;
        List<BudgetSummaryResponse.ByCategory> byCategory = List.of();
        if (currentBudget != null) {
            long daysRemaining = ChronoUnit.DAYS.between(LocalDate.now(), currentBudget.getEndDate());
            Map<UUID, BigDecimal> spending = actualSpendingByCategory(currentBudget);
            BigDecimal spent = totalBudgetSpending(currentBudget, spending);
            double percentage = budgetPercentage(spent, currentBudget.getTotalAmount());
            
            currentPeriod = BudgetSummaryResponse.CurrentPeriod.builder()
                    .name(currentBudget.getName())
                    .startDate(currentBudget.getStartDate())
                    .endDate(currentBudget.getEndDate())
                    .totalBudgeted(currentBudget.getTotalAmount())
                    .totalSpent(spent)
                    .totalRemaining(currentBudget.getTotalAmount().subtract(spent))
                    .percentageUsed(percentage)
                    .status(budgetStatus(currentBudget, calculateAlertLevel(currentBudget, percentage)))
                    .daysRemaining((int) daysRemaining)
                    .build();
            byCategory = currentBudget.getItems().stream()
                    .map(item -> {
                        BigDecimal itemSpent = spending.getOrDefault(item.getCategoryId(), BigDecimal.ZERO);
                        return BudgetSummaryResponse.ByCategory.builder()
                                .category(getCategoryName(item.getCategoryId()))
                                .budgeted(item.getAmount())
                                .spent(itemSpent)
                                .percentage(budgetPercentage(itemSpent, item.getAmount()))
                                .status(itemSpent.compareTo(item.getAmount()) > 0
                                        ? BudgetStatus.EXCEEDED : BudgetStatus.ON_TRACK)
                                .build();
                    })
                    .collect(Collectors.toList());
        }

        // Calculate performance (last 6 months)
        LocalDate fromDate = LocalDate.now().minusMonths(6);
        LocalDate toDate = LocalDate.now();
        Object[] perfData = budgetRepository.getPerformanceStatistics(userId, fromDate, toDate);
        if (perfData != null && perfData.length == 1 && perfData[0] instanceof Object[] nested) {
            perfData = nested;
        }
        Number totalPeriods = statistic(perfData, 0);
        Number onTrackPeriods = statistic(perfData, 1);
        Number exceededPeriods = statistic(perfData, 2);
        Number averageUtilization = statistic(perfData, 3);

        BudgetSummaryResponse.Performance performance = BudgetSummaryResponse.Performance.builder()
                .monthsOnTrack(onTrackPeriods.intValue())
                .monthsExceeded(exceededPeriods.intValue())
                .successRate(totalPeriods.longValue() > 0 ?
                        onTrackPeriods.doubleValue() / totalPeriods.doubleValue() * 100 : 0.0)
                .averageUtilization(averageUtilization.doubleValue())
                .build();

        // Get spending trends
        BudgetSummaryResponse.Trends trends = calculateTrends(userId);

        return BudgetSummaryResponse.builder()
                .currentPeriod(currentPeriod)
                .byCategory(byCategory)
                .performance(performance)
                .trends(trends)
                .build();
    }

    /**
     * Duplicate budget sang kỳ khác
     */
    @Transactional
    public BudgetResponse duplicateBudget(UUID userId, UUID budgetId, DuplicateBudgetRequest request) {
        log.info("Duplicating budget: {}", budgetId);

        Budget sourceBudget = budgetRepository.findByIdAndUserId(budgetId, userId)
                .orElseThrow(() -> new BudgetNotFoundException("Không tìm thấy ngân sách"));

        // Check overlapping
        if (budgetRepository.existsOverlappingBudget(userId, sourceBudget.getPeriodType(),
                request.getStartDate(), request.getEndDate(), null)) {
            throw new OverlappingBudgetException("Đã tồn tại ngân sách cho khoảng thời gian này");
        }

        // Calculate adjusted amounts
        BigDecimal adjustmentMultiplier = BigDecimal.ONE;
        if (request.getAdjustAmounts() != null && request.getAdjustAmounts().getPercentage() != null) {
            adjustmentMultiplier = BigDecimal.ONE.add(
                    BigDecimal.valueOf(request.getAdjustAmounts().getPercentage())
                            .divide(BigDecimal.valueOf(100), 4, RoundingMode.HALF_UP));
        }

        BigDecimal newTotalAmount = sourceBudget.getTotalAmount().multiply(adjustmentMultiplier)
                .setScale(2, RoundingMode.HALF_UP);

        // Create new budget
        Budget newBudget = Budget.builder()
                .userId(userId)
                .name(request.getName())
                .periodType(sourceBudget.getPeriodType())
                .startDate(request.getStartDate())
                .endDate(request.getEndDate())
                .totalAmount(newTotalAmount)
                .currencyCode(sourceBudget.getCurrencyCode())
                .rolloverEnabled(sourceBudget.getRolloverEnabled())
                .alertThresholdPercentage(sourceBudget.getAlertThresholdPercentage())
                .spentAmount(BigDecimal.ZERO)
                .status(BudgetStatus.ON_TRACK)
                .build();

        newBudget = budgetRepository.save(newBudget);

        // Copy budget items
        for (BudgetItem sourceItem : sourceBudget.getItems()) {
            BigDecimal newAmount = sourceItem.getAmount().multiply(adjustmentMultiplier)
                    .setScale(2, RoundingMode.HALF_UP);

            BudgetItem newItem = BudgetItem.builder()
                    .budget(newBudget)
                    .categoryId(sourceItem.getCategoryId())
                    .amount(newAmount)
                    .alertThresholdPercentage(sourceItem.getAlertThresholdPercentage())
                    .spentAmount(BigDecimal.ZERO)
                    .alertLevel(AlertLevel.OK)
                    .transactionCount(0)
                    .build();

            newBudget.addItem(newItem);
        }

        newBudget = budgetRepository.save(newBudget);
        log.info("Budget duplicated successfully: {}", newBudget.getId());

        budgetAlerts.evaluate(userId);
        return mapToResponse(newBudget, false);
    }

    // ===== Private helper methods =====

    private Number statistic(Object[] values, int index) {
        if (values == null || index < 0 || index >= values.length || !(values[index] instanceof Number number)) {
            return BigDecimal.ZERO;
        }
        return number;
    }

    private void recalculateBudgetIfNeeded(Budget budget) {
        // Recalculate directly to guarantee real-time balance with user transactions
        recalculateBudget(budget);
    }

    private void recalculateBudget(Budget budget) {
        // Recalculate each item from actual transactions first
        BigDecimal totalSpent = BigDecimal.ZERO;
        for (BudgetItem item : budget.getItems()) {
            recalculateBudgetItem(item, budget);
            if (item.getSpentAmount() != null) {
                totalSpent = totalSpent.add(item.getSpentAmount());
            }
        }

        budget.setSpentAmount(totalSpent);
        // Update budget status
        budget.calculateAndUpdateStatus();
    }

    private void recalculateBudgetItem(BudgetItem item, Budget budget) {
        BigDecimal actualSpent = transactionRepository.sumSpentByUserIdAndCategoryAndDateRange(
                budget.getUserId(),
                item.getCategoryId(),
                budget.getStartDate(),
                budget.getEndDate()
        );
        long txCount = transactionRepository.countTransactionsByUserIdAndCategoryAndDateRange(
                budget.getUserId(),
                item.getCategoryId(),
                budget.getStartDate(),
                budget.getEndDate()
        );
        item.setSpentAmount(actualSpent != null ? actualSpent : BigDecimal.ZERO);
        item.setTransactionCount((int) txCount);
        item.calculateAndUpdateStatus();
    }

    private AlertLevel calculateAlertLevel(Budget budget) {
        if (budget.getPercentageUsed() == null) return AlertLevel.OK;
        return calculateAlertLevel(budget, budget.getPercentageUsed());
    }

    private AlertLevel calculateAlertLevel(Budget budget, double percentage) {
        if (percentage > 100) return AlertLevel.CRITICAL;
        if (percentage >= budget.getAlertThresholdPercentage()) return AlertLevel.WARNING;
        return AlertLevel.OK;
    }

    private BudgetStatus budgetStatus(Budget budget, AlertLevel alert) {
        if (budget.isPast()) return BudgetStatus.COMPLETED;
        return switch (alert) {
            case CRITICAL -> BudgetStatus.EXCEEDED;
            case WARNING -> BudgetStatus.WARNING;
            default -> BudgetStatus.ON_TRACK;
        };
    }

    private double budgetPercentage(BigDecimal spent, BigDecimal limit) {
        return limit.signum() > 0
                ? spent.divide(limit, 4, RoundingMode.HALF_UP).multiply(BigDecimal.valueOf(100)).doubleValue()
                : 0.0;
    }

    private Map<UUID, BigDecimal> actualSpendingByCategory(Budget budget) {
        if (budget.getItems().isEmpty()) return Map.of();
        return transactionRepository.getRecognizedCategories(
                        budget.getUserId(), budget.getStartDate(), budget.getEndDate(), null).stream()
                .collect(Collectors.toMap(row -> (UUID) row[0], row -> (BigDecimal) row[1]));
    }

    private BigDecimal totalBudgetSpending(Budget budget, Map<UUID, BigDecimal> spending) {
        return budget.getItems().stream()
                .map(item -> spending.getOrDefault(item.getCategoryId(), BigDecimal.ZERO))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private List<String> generateRecommendations(Budget budget, BigDecimal dailyBudgetRemaining,
                                                 BigDecimal projectedOverspend, long remainingDays) {
        List<String> recommendations = new ArrayList<>();

        if (projectedOverspend.compareTo(BigDecimal.ZERO) > 0) {
            recommendations.add(String.format("Dự kiến vượt ngân sách %.0f đồng. " +
                    "Hãy giảm chi tiêu để không vượt quá.", projectedOverspend.doubleValue()));
        }

        if (remainingDays > 0) {
            recommendations.add(String.format("Còn %d ngày, nên chi tối đa %.0f đồng/ngày",
                    remainingDays, dailyBudgetRemaining.doubleValue()));
        }

        return recommendations;
    }

    private BudgetSummaryResponse.Trends calculateTrends(UUID userId) {
        // No trend calculation exists; report no data instead of a constant 0% / STABLE.
        return null;
    }

    private BudgetListResponse.Summary calculateListSummary(List<BudgetListResponse.BudgetSummaryItem> budgets) {
        LocalDate today = LocalDate.now();
        int total = budgets.size();
        int active = (int) budgets.stream()
                .filter(b -> !today.isBefore(b.getStartDate()) && !today.isAfter(b.getEndDate())).count();
        int onTrack = (int) budgets.stream().filter(b -> b.getStatus() == BudgetStatus.ON_TRACK).count();
        int warning = (int) budgets.stream().filter(b -> b.getStatus() == BudgetStatus.WARNING).count();
        int exceeded = (int) budgets.stream().filter(b -> b.getStatus() == BudgetStatus.EXCEEDED).count();

        return BudgetListResponse.Summary.builder()
                .totalBudgets(total)
                .activeBudgets(active)
                .onTrack(onTrack)
                .warning(warning)
                .exceeded(exceeded)
                .build();
    }

    private BudgetListResponse.BudgetSummaryItem mapToSummaryItem(Budget budget, boolean includeCategoryLimits) {
        long daysRemaining = ChronoUnit.DAYS.between(LocalDate.now(), budget.getEndDate());
        Map<UUID, BigDecimal> spending = actualSpendingByCategory(budget);
        BigDecimal spent = totalBudgetSpending(budget, spending);
        double percentage = budgetPercentage(spent, budget.getTotalAmount());
        AlertLevel alert = calculateAlertLevel(budget, percentage);
        List<String> exceededCategories = budget.getItems().stream()
                .filter(item -> spending.getOrDefault(item.getCategoryId(), BigDecimal.ZERO)
                        .compareTo(item.getAmount()) > 0)
                .map(item -> getCategoryName(item.getCategoryId()))
                .toList();

        return BudgetListResponse.BudgetSummaryItem.builder()
                .id(budget.getId())
                .name(budget.getName())
                .periodType(budget.getPeriodType())
                .startDate(budget.getStartDate())
                .endDate(budget.getEndDate())
                .totalAmount(budget.getTotalAmount())
                .spentAmount(spent)
                .remaining(budget.getTotalAmount().subtract(spent))
                .percentageUsed(percentage)
                .status(budgetStatus(budget, alert))
                .alertLevel(alert)
                .overLimit(spent.compareTo(budget.getTotalAmount()) > 0)
                .daysRemaining((int) daysRemaining)
                .itemsCount(budget.getItems().size())
                .categoriesExceeded(exceededCategories.size())
                .exceededCategories(exceededCategories)
                .categoryLimits(includeCategoryLimits ? budget.getItems().stream().map(item -> {
                    BigDecimal actual = spending.getOrDefault(item.getCategoryId(), BigDecimal.ZERO);
                    return new BudgetListResponse.CategoryLimit(item.getId(), getCategoryName(item.getCategoryId()),
                            item.getAmount(), actual, item.getAmount().subtract(actual), itemAlert(item, actual), item.getCategoryId());
                }).toList() : null)
                .build();
    }

    private AlertLevel itemAlert(BudgetItem item, BigDecimal spent) {
        double percentage = budgetPercentage(spent, item.getAmount());
        if (percentage > 100) return AlertLevel.CRITICAL;
        return percentage >= item.getAlertThresholdPercentage() ? AlertLevel.WARNING : AlertLevel.OK;
    }

    private BudgetResponse mapToResponse(Budget budget, boolean includeDetails) {
        long totalDays = ChronoUnit.DAYS.between(budget.getStartDate(), budget.getEndDate()) + 1;
        long elapsedDays = ChronoUnit.DAYS.between(budget.getStartDate(), LocalDate.now()) + 1;
        long remainingDays = ChronoUnit.DAYS.between(LocalDate.now(), budget.getEndDate());

        List<BudgetResponse.BudgetItemResponse> items = budget.getItems().stream()
                .map(this::mapItemToResponse)
                .collect(Collectors.toList());

        BigDecimal calculatedSpent = items.stream()
                .map(i -> i.getSpentAmount() != null ? i.getSpentAmount() : BigDecimal.ZERO)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal remainingAmount = budget.getTotalAmount().subtract(calculatedSpent);
        double percentageUsed = budgetPercentage(calculatedSpent, budget.getTotalAmount());
        AlertLevel alert = calculateAlertLevel(budget, percentageUsed);

        BudgetStatus currentStatus = BudgetStatus.ON_TRACK;
        if (percentageUsed > 100) {
            currentStatus = BudgetStatus.EXCEEDED;
        } else if (percentageUsed >= budget.getAlertThresholdPercentage()) {
            currentStatus = BudgetStatus.WARNING;
        }

        BigDecimal dailyBudgetRemaining = remainingDays > 0 ?
                remainingAmount.divide(BigDecimal.valueOf(remainingDays), 2, RoundingMode.HALF_UP) :
                BigDecimal.ZERO;

        BigDecimal projectedSpending = elapsedDays > 0 && elapsedDays <= totalDays ?
                calculatedSpent.divide(BigDecimal.valueOf(elapsedDays), 2, RoundingMode.HALF_UP)
                        .multiply(BigDecimal.valueOf(totalDays)) :
                calculatedSpent;

        return BudgetResponse.builder()
                .id(budget.getId())
                .name(budget.getName())
                .periodType(budget.getPeriodType())
                .startDate(budget.getStartDate())
                .endDate(budget.getEndDate())
                .totalAmount(budget.getTotalAmount())
                .spentAmount(calculatedSpent)
                .remaining(remainingAmount)
                .percentageUsed(percentageUsed)
                .currencyCode(budget.getCurrencyCode())
                .status(currentStatus)
                .alertLevel(alert)
                .rolloverEnabled(budget.getRolloverEnabled())
                .alertThresholdPercentage(budget.getAlertThresholdPercentage())
                .daysTotal((int) totalDays)
                .daysElapsed((int) elapsedDays)
                .daysRemaining((int) remainingDays)
                .dailyBudgetRemaining(dailyBudgetRemaining)
                .projectedSpending(projectedSpending)
                .items(items)
                .itemsCount(items.size())
                .categoriesExceeded((int) items.stream().filter(item -> item.getRemaining().signum() < 0).count())
                .createdAt(budget.getCreatedAt())
                .updatedAt(budget.getUpdatedAt())
                .version(budget.getVersion())
                .build();
    }

    private BudgetResponse.BudgetItemResponse mapItemToResponse(BudgetItem item) {
        long totalDays = ChronoUnit.DAYS.between(item.getBudget().getStartDate(), 
                item.getBudget().getEndDate()) + 1;
        long elapsedDays = ChronoUnit.DAYS.between(item.getBudget().getStartDate(), LocalDate.now()) + 1;

        BigDecimal actualSpent = transactionRepository.sumSpentByUserIdAndCategoryAndDateRange(
                item.getBudget().getUserId(),
                item.getCategoryId(),
                item.getBudget().getStartDate(),
                item.getBudget().getEndDate()
        );
        BigDecimal itemSpent = actualSpent != null ? actualSpent : BigDecimal.ZERO;
        long txCount = transactionRepository.countTransactionsByUserIdAndCategoryAndDateRange(
                item.getBudget().getUserId(),
                item.getCategoryId(),
                item.getBudget().getStartDate(),
                item.getBudget().getEndDate()
        );

        BigDecimal itemRemaining = item.getAmount() != null ? item.getAmount().subtract(itemSpent) : BigDecimal.ZERO;
        Double itemPercentage = (item.getAmount() != null && item.getAmount().compareTo(BigDecimal.ZERO) > 0)
                ? itemSpent.divide(item.getAmount(), 4, RoundingMode.HALF_UP).multiply(BigDecimal.valueOf(100)).doubleValue()
                : 0.0;

        AlertLevel alertLevel = item.getAmount() == null ? AlertLevel.OK : itemAlert(item, itemSpent);

        BigDecimal dailyAverage = elapsedDays > 0 ?
                itemSpent.divide(BigDecimal.valueOf(elapsedDays), 2, RoundingMode.HALF_UP) :
                BigDecimal.ZERO;

        BigDecimal projectedTotal = dailyAverage.multiply(BigDecimal.valueOf(totalDays));
        Boolean onTrack = item.getAmount() != null && projectedTotal.compareTo(item.getAmount()) <= 0;

        com.finance.finance.modules.category.entity.Category cat = categoryRepository
                .findById(item.getCategoryId()).orElse(null);

        String catName = cat != null ? cat.getName() : "Danh mục";
        String catIcon = cat != null && cat.getIcon() != null ? cat.getIcon() : "wallet";
        String catColor = cat != null && cat.getColor() != null ? cat.getColor() : "#07543f";

        return BudgetResponse.BudgetItemResponse.builder()
                .id(item.getId())
                .name(item.getName())
                .category(BudgetResponse.CategoryInfo.builder()
                        .id(item.getCategoryId())
                        .name(catName)
                        .icon(catIcon)
                        .color(catColor)
                        .build())
                .amount(item.getAmount())
                .spentAmount(itemSpent)
                .remaining(itemRemaining)
                .percentageUsed(itemPercentage)
                .alertLevel(alertLevel)
                .alertThresholdPercentage(item.getAlertThresholdPercentage())
                .dailyAverage(dailyAverage)
                .projectedTotal(projectedTotal)
                .onTrack(onTrack)
                .transactionCount((int) txCount)
                .build();
    }

    private String getCategoryName(UUID categoryId) {
        return categoryRepository.findById(categoryId)
                .map(com.finance.finance.modules.category.entity.Category::getName)
                .orElse("Danh mục");
    }
}
