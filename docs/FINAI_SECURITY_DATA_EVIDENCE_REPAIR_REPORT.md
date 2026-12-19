# FinAI – Security, Data Accuracy & Evidence Repair

Ngày: 18/12/2026. Baseline 1116: `finora-finai-local:1116-phase6.1` (`2e3317a9190a`) và backend đang chạy trên 1116 lúc bắt đầu (xem mục 17).
Phạm vi đúng theo yêu cầu:
- không thêm Agent, LLM judge hay tool mới;
- không đổi STT/TTS, UI, cơ chế Proposal/Confirm/Cancel/Receipt/Final Authorization;
- không sửa dữ liệu thật;
- không commit, push hay deploy.

Thư mục bằng chứng: `test-results/finai-security-repair/`. Gồm:
- `backup/`: source gốc, jar baseline, hash;
- `baseline/`: kết quả trước sửa;
- `final/`: kết quả cuối;
- `clone/`: harness `secrepro.py`, `d4replay.py`, `capture12.py`, `livesec` cùng kết quả `repro-*.json`, `d4-*.json`, live trace;
- `release/`: cấu hình 1116 và rollback.

Môi trường kiểm thử:
- clone `finsec`, DB copy từ volume `finbrief16530_db` sang `finsec_fixture-db`, cổng 16571;
- backend chạy jar build từ bản sao `work/backend`;
- Python mount read-only từ repo.

Mã repo `backend/src` **không bị sửa trong lúc làm việc**, vì backend 1116 lúc đó chạy `mvn spring-boot:run` trên chính thư mục này (mục 17). Chỉ sau khi backend 1116 chuyển sang jar release, 23 file Spring (16 file main, 1 file main mới, 6 file test) mới được chép vào repo, giữ nguyên byte và kiểu xuống dòng (`test-results/finai-security-repair/work/copied-to-repo.txt`; `diff -rq` work ↔ repo: trùng).

---

## 1. Trạng thái các phát hiện P0/P1

Ký hiệu:
- **FV** = FIXED & VERIFIED: tái hiện trước sửa và kiểm chứng sau sửa trên clone hoặc runtime;
- **FO** = FIXED – OFFLINE ONLY;
- **NR** = NOT REPRODUCED;
- **BL** = BLOCKED;
- **DF** = DEFERRED.

| # | Phát hiện (nguồn audit) | Mức | Trạng thái | Bằng chứng |
|---|---|---|---|---|
| A1 | Mọi thành viên nhóm, kể cả trẻ khác, thấy mọi ví trẻ kèm DOB, `userId`, `childUsername`, `allowanceAccountId` (P0-1; Phụ lục C mục 7.7) | P0 | **FV** | `clone/repro-before.json` → `repro-after.json`, mục 5 |
| A1b | Thu hồi quyền giữa READ và publication vẫn publish số dư ví trẻ | P0 | **FV** | Chat có giữ lượt: trước 200 có số dư; sau 403, không publish |
| A1c | Phân trang `child_wallets` bị bỏ qua | P1 | **FV** | `ChildWalletService.getWallets` dùng `Pageable` thật |
| A2 | DOB, tọa độ GPS và địa chỉ (`location`), login, avatar, liên kết tài khoản gửi tới Gemini (P0-1, Phụ lục C mục 7.13) | P0 | **FV** | Spring không còn gửi (`childWalletsForModel`); Python chặn lần hai (`NO_MODEL_FIELDS`); test payload ở chế độ conversation |
| A2b | `allowanceAccountId` lọt nguyên UUID tới model khi Spring gửi dạng cũ (**phát hiện mới**) | P0 | **FV** | `test_old_child_wallet_shape_never_reaches_the_model` |
| B1 | `total_remaining` bỏ OVERDUE (P0-3) | P0 | **FV** | mai_mother: API 0 so với SQL 6.333.334 → API 6.333.334 |
| B1b | `total_count` luôn 0 (so sánh `= NULL`) | P0 | **FV** | Trước 0; sau 2, 2, 1 (khớp SQL) |
| B1c | OVERDUE không bao giờ được gán | P0 | **FV** | Trạng thái hiệu lực `getEffectiveStatus()` (mục 6) |
| B1d | Trả một phần làm khoản OVERDUE quay về ACTIVE (**phát hiện mới**) | P1 | **FV** | Trước ACTIVE; sau OVERDUE |
| B1e | Snapshot/Advisor dùng cột legacy `remaining_amount` (**phát hiện mới**) | P1 | **FO** | Công thức chung `principal-(paid-interest)`; fixture không có cột lệch |
| B2 | `calculateNextPaymentDue` lỗi với ngày 29–31 (P0-2) | P0 | **FO** | Test tham số và test duyệt 2 năm; runtime tháng 12 không tái hiện được (tháng 12 và 1 đủ 31 ngày) |
| B3 | Tổng tài sản cộng lẫn nhiều tiền tệ (**phát hiện mới**) | P1 | **FV** | 117.227.344 (có 120 USD) → 117.227.224 (VND, khớp SQL) |
| B3b | Verifier chấp nhận "tổng mọi dòng" (gồm thẻ âm, ví loại trừ, ví ngừng) thay công thức Spring; số Spring ở chế độ danh sách không phải evidence (P1-1) | P1 | **FV** | Profile `assets` trong danh sách; Python bỏ tổng dòng khi có công thức Spring |
| B4 | Summary `get_transactions` bỏ qua bộ lọc (P1-2) | P1 | **FV** | Lọc danh mục: 60 GD / 17.290.448 → 18 GD / 5.392.000 (khớp SQL) |
| B4b | `groupBy=week/year` trả nhãn tháng (P1-3) | P1 | **FV** | week: thứ Hai `2026-09-28`…; year: `2026` |
| B4c | Nhãn `YYYY-MM` bị projection xóa (P1-3) | P1 | **FV** | `PERIOD_FIELDS`, test projection |
| B4d | Hai tổng chi khác nhau trong cùng một READ: list summary gồm giao dịch "không tính báo cáo" (Phụ lục A 5.3, **xác minh mới**) | P1 | **FV** | 17.290.448 so với 17.050.448: tách nghĩa `listed_expense` |
| B5 | `trends` là stub 0%/STABLE (P1-6) | P1 | **FV** | `trends` không còn trong response |
| C | Aggregate Spring chưa là evidence: `byCurrency`, `percentage`, `averageAmount`, `byPeriod`, % ngân sách, nợ đã trả, thiếu hụt quỹ, số dư thành viên, hạn mức ví trẻ (P1-4) | P1 | **FV** | Mục 10–12; replay D4 |
| C2 | Khóa người trong dữ liệu nhóm không alias, lộ UUID (Phụ lục C 7.1, P1-5) | P1 | **FV** | `RESOURCE_FIELDS`; test payload không còn UUID |
| C3 | Số tiền dạng chuỗi của lịch định kỳ bị xóa (Phụ lục C 7.3) | P1 | **FV** | `MONEY_STRING_FIELDS` |
| D | Verifier chỉ so giá trị, không so nghĩa, kỳ, đối tượng, phạm vi, tiền tệ (D2) | P1 | **FV** | `semantic_binding_error`, mục 12 |
| D4 | "Tôi nên giảm khoản chi nào?" bị chặn `unsupported_budget_scope` | P1 | **NR** (chặn nhầm) | Replay 8 biến thể: chỉ chặn khi tổng chi cả tháng bị gán cho một kế hoạch, tức chặn đúng (mục 12.3, 15) |
| D1b | `get_debts` có khoảng ngày (chế độ lịch) gửi `debts` + `summary` cho Gemini nhưng chỉ khai báo evidence `debtCalendar`, nên câu đúng 6.333.334 bị chặn (**phát hiện từ live L02**) | P1 | **FV** | Envelope clone có `debtCalendar` + `debtList` + `debtSummary`; replay đúng text Gemini: trước bị chặn → sau publish (`clone/l02replay.jsonl`) |
| C4 | Advisor không nhận aggregate mục tiêu đã đọc, nên nói "chưa ghi nhận mục tiêu" với người có 2 mục tiêu (**phát hiện từ live L08**) | P1 | **FO** (replay qua Advisor thật; chưa chạy live lại vì hết ngân sách) | Metric `goals.*`; câu "không có mục tiêu" bị chặn `unsupported_absence_claim` (`clone/l08replay.jsonl`) |
| A5 | Rủi ro receipt > 6144 ký tự | P1 | **DF** | Đo: khoảng 90 ký tự/ref, vượt từ khoảng 60 danh mục; sửa phải đổi cơ chế receipt (§2 cấm) |
| B7 | `status=EXCEEDED` bị COMPLETED che; lọc `year/month` theo `startDate` | P1 | **DF** | Đổi sẽ ảnh hưởng màn hình ngân sách Web; dữ liệu vẫn có `alertLevel=CRITICAL` và `percentageUsed>100` |
| C5 | Lịch nợ sinh kỳ cho khoản PAID_OFF | P1 | **NR** (không phải lỗi dữ liệu) | Mỗi kỳ mang `status`; Web cũng hiển thị như vậy ("COMPLETED"). P2 cho verifier |

## 2. Nguyên nhân gốc

1. **Ví trẻ em.**
   - `ChildWalletService.getWallets/getWallet` và `ChildManagementService.getSpendRequests/getChores` chỉ kiểm "là thành viên nhóm".
   - `privacy_level` được lưu nhưng không được áp dụng ở đâu.
   - Tool FinAI và Final Authorization (SQL `GROUP_CHILD_WALLET`) dùng cùng điều kiện "là thành viên".
   - DTO `ChildWalletResponse` (DOB, login, liên kết tài khoản) được đưa nguyên cho tool.
2. **Python projection.**
   - DOB là chuỗi ISO hợp lệ và tọa độ là số, nên đều lọt qua bộ lọc kiểu.
   - `allowanceAccountId` và `location.address` không nằm trong danh sách chặn hay alias.
3. **Nợ.**
   - Repository so `status = :status` với `null` nên `total_count` luôn 0.
   - Tổng còn lại chỉ tính `ACTIVE`.
   - `isOverdue()` yêu cầu `ACTIVE`, nên `updateStatus()` sau khi trả đặt lại thành ACTIVE.
   - Không có job gán OVERDUE.
   - Snapshot đọc cột legacy.
4. **Tài sản.**
   - JPQL tổng không lọc tiền tệ.
   - FinAI chỉ coi `summary.totalAssets` là evidence ở chế độ `summaryOnly`.
   - Verifier tự cộng mọi dòng theo công thức riêng.
5. **Giao dịch.**
   - `calculateSummary` gọi query tổng chỉ theo ngày và tài khoản, mặc định tháng hiện tại.
   - `groupBy` chỉ có day/month.
6. **Ngân sách.** `calculateTrends` là stub.
7. **Evidence/Verifier.**
   - Registry chỉ biết vài metric, nên mọi số hợp lệ khác đều bị chặn.
   - Kiểm tra số chỉ là "giá trị có xuất hiện trong dữ liệu", không gắn nghĩa, dòng, kỳ, phạm vi hay tiền tệ.
   - Chế độ lịch của `get_debts` gửi lại toàn bộ `DebtListResponse` nhưng descriptor chỉ khai báo `debtCalendar`.
8. **Advisor.** `build_metrics` chỉ dựng metric dòng tiền, ngân sách và kịch bản. Section `goals` đã được Spring đọc (có receipt) nhưng không bao giờ tới model, và verifier Advisor chỉ kiểm số nên không bắt được câu "không có mục tiêu".

## 3. Cách tái hiện

- Harness `clone/secrepro.py` chạy trong `finsec-finai-1`:
  1. Thêm fixture **chỉ trên clone**, tiền tố `SEC `:
     - `bao_dev` vào nhóm gia đình với vai trò MEMBER;
     - ví USD 120;
     - thẻ tín dụng −2.500.000 có `payment_due_day=31`;
     - ví loại trừ khỏi tổng và ví ngừng hoạt động;
     - khoản nợ ACTIVE đã quá hạn.
  2. Đăng nhập 6 vai trò.
  3. Ký context token nội bộ bằng secret fixture.
  4. Gọi REST, tool nội bộ, Chat và Voice (model có kịch bản).
  5. Đối soát SQL.
- **Trước sửa:** `FINSEC_JAR=backup/baseline-from-src.jar` (build từ source chưa sửa) và `FINSEC_PY=baseline-py` (Python từ `backup/pfm-ai-service-py.tgz`). Kết quả: `repro-before.json`.
- **Sau sửa:** jar mới và Python repo. Kết quả: `repro-after.json` và `repro-final.json`.
- Mỗi lượt reset DB clone từ volume nguồn.
- Thu hồi quyền giữa chừng: model kịch bản dừng tại `waiting-revoke` sau khi READ xong. Harness hạ `mai_mother` từ ADMIN xuống MEMBER rồi cho chạy tiếp tới publication.
- D4: `clone/d4replay.py` cho Advisor thật nhận 8 câu trả lời kịch bản.
- B2: không tái hiện runtime được vì hôm nay là 18/12 (tháng 12 và tháng 1 đều 31 ngày). Unit test chứng minh `DateTimeException` với hàm cũ.

## 4. File, hàm, dòng đã sửa

Spring nằm ở bản sao `test-results/finai-security-repair/work/backend`; số dòng là dòng thật, không tính khác biệt kiểu xuống dòng. Python nằm ở `pfm-ai-service`.

| File | Hàm / vị trí | Thay đổi |
|---|---|---|
| `group/service/ChildWalletAccess.java` (mới) | `isGuardian` L24, `canView` L29 | Một chính sách dùng chung: trẻ chỉ thấy ví mình; OWNER/ADMIN của nhóm thấy ví do nhóm quản lý |
| `group/service/ChildWalletService.java` | `getWallets` L189, `getWallet` L210–222, `deposit` L329/458 | Lọc theo `canView`; ví không được xem trả 404; phân trang thật; người nạp không có quyền xem chỉ nhận phản hồi tối thiểu |
| `group/service/ChildManagementService.java` | `getSpendRequests` L248–260, `getChores` L595–607 | Kiểm `canView` (chỉ phần đọc) |
| `finai/tool/FinAiToolExecutor.java` | `childWalletsForModel` L700; `verifyPreviewAccess` L146 | Ví trẻ cho model không có DOB, login, avatar, liên kết tài khoản; preview kiểm `canView` |
| `finai/security/FinAiFinalAuthorization.java` | SQL `GROUP_CHILD_WALLET` L178 | Thêm `AND (w.user_id=m.user_id OR m.role IN ('OWNER','ADMIN'))` |
| `debt/entity/Debt.java` | `isOverdue` L313, `isOpen` L321, `getEffectiveStatus` L329 | OVERDUE suy ra từ hạn và số còn lại; trả một phần không xóa OVERDUE |
| `debt/repository/DebtRepository.java` | `countByType` L113, `overdueByType` L132, `calculateTotalRemainingByTypeAndStatusIn`, `countByTypeAndStatusIn`; `calculateTotalMonthlyPayment`, `findUpcomingPayments` | Đếm đúng; tổng còn lại gồm OVERDUE; thêm nợ quá hạn |
| `debt/service/DebtService.java` | `getDebts` L133, `calculateTypeSummary` L571 | Lọc theo trạng thái hiệu lực; ACTIVE = mọi khoản còn mở; thêm `overdue_count`/`overdue_remaining` |
| `debt/dto/response/SummaryResponse.java` | `DebtTypeSummary` | 2 trường mới `overdue_count`, `overdue_remaining` |
| `analytics/service/FinancialSnapshotService.java` | L73–79 | Bỏ cột legacy `remaining_amount`, dùng công thức chung |
| `account/service/AccountService.java` | `nextPaymentDue` L702; tổng L236, L411 | Kẹp ngày theo độ dài tháng; tổng theo một tiền tệ |
| `account/repository/AccountRepository.java` | `calculateTotalAssets` L85 và các tổng liên quan | Thêm điều kiện `currencyCode` |
| `transaction/repository/TransactionRepository.java` | `getFilteredSummary` L163 | Tổng theo đúng bộ lọc của danh sách |
| `transaction/service/TransactionService.java` | `calculateSummary` L1306; nhóm `byPeriod` | Áp mọi bộ lọc; thêm `fromDate`/`toDate`; `groupBy` day/week/month/year |
| `transaction/dto/response/TransactionListResponse.java` | `SummaryDto` | Thêm `fromDate`, `toDate` |
| `budget/service/BudgetService.java` | `calculateTrends` L919 | Trả `null` (DTO NON_NULL nên không gửi) |
| `finai/tool/FinAiReadEvidence.java` | L41, L65, L73; nhánh `get_debts` L106–115 | Profile `assets` ở chế độ danh sách; `transactionSummary`, `transactionReport`; chế độ lịch nợ khai báo thêm `debtList` + `debtSummary` cho đúng phần dữ liệu đã gửi |
| `pfm-ai-service/finai_advisor.py` | `build_metrics`, khối `goal_summary` | Aggregate mục tiêu của GoalService (đếm, đã tích lũy, tổng mục tiêu, tiến độ chung) thành metric Advisor khi section `goals` có receipt và intent là `overview`/`scenario` |
| `pfm-ai-service/finai_read_safety.py` | `NO_MODEL_FIELDS` L36, `PERIOD_FIELDS` L44, `MONEY_STRING_FIELDS` L47, `RESOURCE_FIELDS` L94 | Chặn DOB, GPS, `location`, login, avatar, liên kết; giữ nhãn kỳ; số tiền dạng chuỗi; alias khóa người |
| `pfm-ai-service/finai_evidence.py` | `DEBT_TYPE_TOTALS` L10, `EXTRA_ROWS` L14, `VOID_ROW_STATUS` L31, `ADAPTERS` L36, `ROWS` L110, `unit_of` L182, `_KIND_BY_NAME` L337, `metric_kind` L380 | Metric mới (mục 10) và nghĩa của từng metric |
| `pfm-ai-service/finai_conversation.py` | `semantic_binding_error` L870 (cùng `_semantic_candidates`, `_period_cues`), gọi ở L696; `numeric_evidence` L1128; `_GOALS_ABSENT` + `advisor_reply_issues` | Kiểm tra nghĩa, dòng, kỳ, phạm vi, tiền tệ; bỏ "tổng dòng" khi có công thức Spring; ghép theo `(collection,row)`; Advisor không được nói "chưa có/ghi nhận mục tiêu" khi lượt này đã đọc mục tiêu (`unsupported_absence_claim`) |
| `pfm-ai-service/finai_typed_reply.py` | `TOTAL_LABELS` L86+ | Nhãn cho aggregate mới, không mang cue sai nghĩa |
| `pfm-ai-service/action_agent.py` | danh sách lỗi được repair L5158 | Thêm 5 mã lỗi ngữ nghĩa (repair 1 lần, rồi `UNBOUND_FINANCIAL_REPLY`) |

Số dòng thật:
- Spring 17 file (16 file sửa, 1 file mới), khoảng 385 dòng;
- Python: `finai_conversation` khoảng 235, `finai_evidence` 212, `finai_read_safety` 24, `finai_typed_reply` 20, `finai_advisor` 19, `action_agent` 4.

Test mới:
- Spring 6 lớp, gồm `ChildWalletAccessTest`, `ChildWalletServiceVisibilityTest`, `DebtEffectiveStatusTest`, `DebtServiceStatusFilterTest`, `AccountServiceNextPaymentDueTest`, `FinAiReadEvidenceRepairTest` (gồm test lịch nợ);
- Python 2 file: `test_finai_security_repair.py` (34 test, gồm test mục tiêu của Advisor), `test_finai_security_conversation.py` (23 test, chế độ conversation).

## 5. Ma trận quyền ví trẻ em

Nhóm "Gia đình Minh - Mai":
- `minh_father` OWNER, `mai_mother` ADMIN;
- `bin_kid` và `bong_kid` là MEMBER, mỗi trẻ có ví;
- `bao_dev` là MEMBER thường (fixture);
- `an_new` là người ngoài nhóm;
- "đã thu hồi" là `mai_mother` bị hạ xuống MEMBER.

Mỗi ô ghi: trước sửa → sau sửa. "DOB" nghĩa là có ngày sinh trong dữ liệu tool gửi FinAI.

| Vai trò | REST danh sách | REST ví Bin | REST ví Bông | REST yêu cầu chi / việc nhà (Bin) | Tool `child_wallets` | Chat "ví bé Bin" |
|---|---|---|---|---|---|---|
| OWNER (người giám hộ) | 2 ví → 2 ví | 200 → 200 | 200 → 200 | 200 → 200 | 2 ví + DOB → 2 ví, **không DOB** | publish → publish |
| ADMIN (người giám hộ) | 2 → 2 | 200 → 200 | 200 → 200 | 200 → 200 | 2 + DOB → 2, không DOB | – |
| Trẻ là chủ ví (Bin) | 2 → **1 (ví mình)** | 200 → 200 | 200 → **404** | 200 → 200 | 2 + DOB → **1** | publish → publish |
| Trẻ khác (Bông) | 2 → **1** | 200 → **404** | 200 → 200 | 200 → **404** | 2 + DOB → **1** | **publish số dư Bin → không publish** |
| Thành viên thường | 2 → **0** | 200 → **404** | 200 → **404** | 200 → **404** | 2 + DOB → **0** | **publish → không publish** |
| Người ngoài | 404 → 404 | 404 → 404 | 404 → 404 | 404 → 404 | 403 → 403 | – |
| Người giám hộ đã thu hồi | 2 → **0** | 200 → **404** | 200 → **404** | 200 → **404** | 2 + DOB → **0** | – |
| Thu hồi **giữa READ và publication** | – | – | – | – | – | **200 publish → 403, không publish** |

Đường truy cập khác:
- ID trực tiếp: preview FinAI theo `walletId` (`verifyPreviewAccess`) và Final Authorization dùng cùng chính sách.
- Qua nhóm: `get_group_finances` các section `overview` và `members` chỉ có **tên thành viên** (đã có trước đây, cùng mức như danh sách thành viên) và `childWalletCount` (chỉ đếm). Không có số dư ví hay DOB.
- `get_child_wallet_info` chỉ đọc ví của chính trẻ (scope CHILD_SELF), không đổi.
- Snapshot/Advisor: không chứa dữ liệu ví trẻ (đã đọc code `FinancialSnapshotService`).
- Câu hỏi tổng hợp: tool trả 0 ví cho người không có quyền nên không có số để tổng hợp.
- Voice: xem mục 13.

**Xung đột với hành vi sản phẩm hiện có (đã ghi nhận, không mở rộng quyền):**
1. Phần **ghi** vẫn theo mã cũ: mọi thành viên được nạp tiền, duyệt hoặc từ chối yêu cầu chi, tạo việc nhà. Comment trong mã ghi rõ ý đồ "mọi thành viên trong gia đình…". Mình không đổi vì đó là quyết định sản phẩm. Người nạp không có quyền xem chỉ nhận phản hồi tối thiểu (`id`, `groupId`, `childName`, `currency`), không có số dư.
2. Màn hình nhóm trên Web/Mobile của thành viên thường không còn thấy danh sách ví trẻ (đếm hoặc tổng bằng 0).
3. `privacy_level` (FULL_ACCESS / PARENT_SUPERVISED / VIEW_ONLY) và `group_members.can_view_family_expenses` vẫn **không được áp dụng ở đâu** trong mã. Chưa có định nghĩa sản phẩm cho từng mức, nên mình không tự gán nghĩa. Cơ chế chia sẻ giao dịch chi tiết của trẻ (`child_data_sharing_requests`) giữ nguyên; FinAI không đọc giao dịch của trẻ cho phụ huynh.

## 6. Sửa phía Spring (tóm tắt nghiệp vụ)

- **Ví trẻ em:** `ChildWalletAccess` là nguồn quyết định duy nhất, dùng chung cho REST, tool nội bộ, preview và Final Authorization (SQL tương đương).
- **Nợ:**
  - Trạng thái hiệu lực: OVERDUE khi khoản còn mở, đã quá hạn và còn dư. Không thêm scheduler: không có job sẵn có nào làm việc này, và trạng thái suy ra không cần ghi DB.
  - Công thức chung: còn lại = `principal − (paid − interest_paid)`. Dùng ở Debt summary, Snapshot/Advisor và FinAI (Dashboard và Report đọc qua các service này).
  - Phải trả và phải thu luôn tách riêng; `net_debt` giữ nguyên.
  - Bộ lọc danh sách: ACTIVE = mọi khoản còn mở (Web không có lựa chọn OVERDUE); OVERDUE = khoản quá hạn.
- **Tài sản:** tổng chỉ cộng một tiền tệ. Danh sách và FinAI dùng VND; summary dùng `baseCurrency`, mặc định VND. `byCurrency` giữ từng tiền tệ, không quy đổi. Định nghĩa không đổi: chỉ số dư dương, đang hoạt động, được tính vào tổng.
- **Giao dịch:**
  - Summary đi theo mọi bộ lọc của danh sách và có trả kỳ.
  - Không có ngày thì vẫn mặc định tháng hiện tại như cũ.
  - Nhãn: `groupBy` week dùng thứ Hai (YYYY-MM-DD, giống ledger ví trẻ), year dùng YYYY, month dùng YYYY-MM.
- **Ngân sách:** bỏ `trends` stub (không trả dữ liệu giả). Không có màn hình Web nào dùng `trends`.
- **Thẻ tín dụng:** `nextPaymentDue` kẹp ngày 29–31 theo độ dài tháng. Một thẻ lỗi không còn làm hỏng `get_accounts`.

## 7. Trước/sau cho từng READ tool

| Tool | Trước | Sau |
|---|---|---|
| `get_categories` | Không có metric | Không đổi (chỉ có nhãn); receipt khoảng 90 ký tự/ref (mục 19) |
| `get_spending_profile` | Tổng thu/chi, 50/30/20 | Không đổi; câu trả lời ở chế độ conversation được publish nguyên văn (test) |
| `get_transactions` | Summary sai khi có lọc; `analysis` không phải evidence; nhãn kỳ bị xóa | Summary đúng lọc (`transactionSummary`, nghĩa "danh sách"); `analysis` → `transactionReport` (tổng, trung bình ngày, số GD, lớn nhất, theo danh mục, theo kỳ) |
| `get_accounts` | Tổng tài sản trộn tiền tệ; ở chế độ danh sách không có evidence; verifier tự cộng dòng | Tổng VND theo công thức Spring là evidence (`assets`: tổng, nợ âm, tài sản ròng); hạn mức, đã dùng, còn lại của thẻ; `byType`, `byCurrency` |
| `get_child_wallet_info` | Số dư, tiền tiêu vặt | Không đổi (chỉ ví chính mình) |
| `get_financial_overview` | Cashflow tổng; danh mục, ngân sách, mục tiêu, nợ phần lớn không verify được | Theo danh mục (tổng, %, số GD, trung bình), theo kỳ, ngân sách (còn lại, % đã dùng), mục tiêu (%, số lượng), nợ (đủ bộ số kể cả quá hạn) |
| `get_budgets` | Tổng hạn mức/đã chi/còn lại; % không verify được; `trends` giả | Thêm `percentageUsed`, theo danh mục (hạn mức, đã chi, %); bỏ `trends` |
| `get_goals` | Số tiền mục tiêu | Thêm `percentageComplete`, tổng tiến độ, đếm theo trạng thái |
| `get_debts` | `total_remaining` sai, `total_count` = 0; chế độ lịch gửi danh sách và tổng không kèm evidence | Đúng SQL; thêm quá hạn (số khoản, số tiền), gốc, đã trả, lãi, kỳ trả; chế độ lịch có evidence cho danh sách và tổng |
| `get_schedules` | Số tiền dạng chuỗi bị xóa | Giữ số tiền (`amount`) làm evidence |
| `get_groups` | Danh sách nhóm | Không đổi |
| `get_group_finances` | Ví trẻ cho mọi thành viên kèm DOB; khóa người lộ UUID; quỹ, đóng góp, số dư thành viên không verify được | Quyền ví trẻ (mục 5); alias khóa người; metric quỹ, thiếu hụt, đóng góp (bỏ khoản REJECTED/CANCELLED), số dư và nợ thành viên gắn với tên thành viên |

## 8. Trường được bổ sung hoặc khôi phục

- **Projection:**
  - nhãn kỳ `period`/`label`/`month`/`year` dạng YYYY hoặc YYYY-MM;
  - `amount`/`totalAmount` dạng chuỗi số được đổi sang số;
  - khóa người (`paidByUserId`, `fromUserId`, `toUserId`, `contributorUserId`, `beneficiaryUserId`, `ownerId`, `createdByUserId`, `expenseId`, `authorizedAccountId`) được alias thay vì gửi UUID.
- **Evidence:** toàn bộ danh sách ở mục 10.
- **Đánh dấu phạm vi:** mọi aggregate mang `coverage`. Hàng top-N như `recentExpenses` và `byCategory` của overview mang coverage của profile cha. Verifier ghép số với nhãn dòng nên không coi top-N là toàn bộ.
- **DTO Spring:** `overdue_count`, `overdue_remaining`; `SummaryDto.fromDate/toDate`.

## 9. Trường nhạy cảm đã loại khỏi dữ liệu gửi Gemini

| Trường | Loại ở Spring | Loại ở Python |
|---|---|---|
| `dateOfBirth` / `birthDate` / `date_of_birth` | ✓ (`childWalletsForModel`) | ✓ |
| `latitude`, `longitude`, `lat`, `lng`, cả object `location` (kèm `address`) | – | ✓ |
| `username`, `childUsername` | ✓ | ✓ |
| `avatarKey`, `avatarUrl` | ✓ | ✓ |
| `allowanceAccountId`, `linkedChildWalletId`, `settings` của ví trẻ | ✓ | ✓ (2 trường đầu) |
| `userId` của ví trẻ | ✓ | alias |
| email, fullName, số điện thoại, số tài khoản, 4 số thẻ, `note`, `description` | (sẵn có) | ✓ (sẵn có) |

Các nơi khác đã rà:
- **JWT/refresh/API key/secret:** không đi qua payload tool. Context token và receipt chỉ ở header hoặc tầng nội bộ, không vào prompt (test kiểm payload không có UUID thô).
- **Lịch sử chat:** chỉ là lời người dùng và FinAI, không thêm dữ liệu.
- **Trace P0:** tắt trên 1116.
- **Log Spring:** chỉ ghi ID.
- **Receipt:** chỉ ref ID, gửi về Spring.

Không xóa dữ liệu thật hay lịch sử nào.

## 10. Aggregate Spring được tái sử dụng (không tính lại trong Python)

- `AccountService`: `totalAssets`, `totalLiabilities`, `netWorth`, `byType` (tổng, %, số ví), `byCurrency` (tổng, số ví, tiền tệ của dòng), hạn mức, đã dùng, còn lại, % dùng của thẻ.
- `TransactionService`: list summary (thu, chi, ròng, số GD theo lọc); report (tổng, trung bình ngày, số GD, lớn nhất, `byCategory` gồm tổng, %, số GD, trung bình, `byPeriod` gồm thu, chi, ròng, số GD).
- `BudgetService`: `currentPeriod.totalBudgeted/Spent/Remaining/percentageUsed`, `byCategory`. Overview thêm `totalRemaining`, `percentageUsed`.
- `GoalService`: `percentageComplete`, `overallProgress`, `totalGoals`, `inProgress`, `completed`.
- `DebtService`: theo phải trả và phải thu — tổng gốc, đã trả, lãi đã trả, còn lại, kỳ trả hằng tháng, quá hạn (số tiền, số khoản), số khoản còn mở, tổng số khoản, `net_debt`.
- Nhóm: `monthlyStatistics` (thu, chi, còn lại, số dư quỹ, số GD, theo danh mục), số dư và nợ thành viên (`balances`, `simplifiedDebts`), kỳ đóng góp (đã xác nhận, cần đóng, mục tiêu, chờ, còn thiếu, dư, % tiến độ, số thành viên đủ/thiếu), hoàn tiền, hạn mức ví trẻ.

Advisor dùng **Snapshot sẵn có** (`get_financial_overview` section `snapshot`); không tạo hệ snapshot song song. Section `goals` đã đọc trong cùng lượt (GoalService summary) nay cũng được đưa thành metric Advisor (mục 1, C4).

## 11. Ánh xạ dữ liệu Gemini ↔ Evidence

Mọi số gửi Gemini đi qua `read_packet`: dữ liệu đã chiếu, fact có nhãn và `coverage`. Evidence của số mang:
- tool;
- metric (đường dẫn);
- giá trị và đơn vị (MONEY/PERCENT/COUNT);
- tiền tệ;
- phạm vi (`PRINCIPAL` / `GROUP` / `CHILD_SELF` …) và `resourceId`;
- kỳ;
- bộ lọc hiệu lực;
- `observedAt`;
- `coverage`;
- receipt Spring.

Registry dùng chung `ADAPTERS`/`ROWS`/`EXTRA_ROWS` (không có registry song song).

`metric_kind` gán nghĩa:

| Nhóm nghĩa | Ví dụ metric |
|---|---|
| Tài sản | `assets_total` (`summary.totalAssets`), `net_worth`, `liabilities`, `wallet_balance`, `balance_by_currency`, `type_share` |
| Dòng tiền | `income`, `expense` (report/overview), `net_cash_flow`, `listed_income/expense/net` (tổng của danh sách), `category_expense`, `category_share`, `average_*` |
| Ngân sách | `budget_limit`, `budget_spent`, `budget_remaining`, `budget_usage` (%) |
| Mục tiêu | `goal_target`, `goal_saved`, `goal_remaining`, `goal_progress` |
| Nợ | `debt_remaining`, `debt_overdue`, `debt_paid`, `debt_principal`, `debt_interest`, `debt_installment`, `debt_due` |
| Nhóm | `fund_balance`, `fund_shortfall`, `fund_required`, `fund_progress`, `contribution`, `member_balance`, `member_debt`, `reimbursement_total` |
| Khác | `scheduled_amount`, `transaction_amount`, `count` |

Fact có nhãn mới (`TOTAL_LABELS`) cho tài sản ròng, nợ âm, nợ quá hạn, đếm nợ, mục tiêu, nhóm và tổng của danh sách. Nhãn được chọn sao cho khi trích nguyên văn vẫn qua verifier (test bất biến mục 12.2).

## 12. Verifier: ca đúng và ca sai

### 12.1 Kiểm tra ngữ nghĩa mới (`semantic_binding_error`)

Chạy sau kiểm tra số và ví. Không áp cho Advisor; Advisor có verifier riêng.

Một số trong câu phải:
1. **Đúng nghĩa:** cue đứng ngay trước số như "tổng tài sản", "tài sản ròng", "dòng tiền ròng", "nợ quá hạn", "tổng thu", "tổng chi", "tiết kiệm được", "chiếm", "đã dùng", "tiến độ". Nếu số trùng một metric **khác nghĩa** thì chặn. Số không trùng metric nào là số suy ra mà kiểm tra số đã chấp nhận, nên không bị chặn nhầm.
2. **Đúng dòng:** tên danh mục, ví, trẻ hoặc thành viên đứng cạnh số phải là của dòng đó.
3. **Đúng kỳ:** "tháng này", "tháng trước", "tháng M/YYYY".
4. **Đúng phạm vi:** cụm từ nhóm hoặc cá nhân (chỉ cụm tài chính nhóm; "nhóm Tiền mặt" là loại ví, không phải phạm vi nhóm).
5. **Đúng tiền tệ:** USD/EUR phải có metric cùng tiền tệ.

Thất bại thì repair 1 lần (instruction tiếng Việt cho từng mã), sau đó dùng câu dự phòng `UNBOUND_FINANCIAL_REPLY`. Văn bản hợp lệ được publish **nguyên văn**, không dùng template.

### 12.2 Ma trận D5

Trong `test_finai_security_repair.py`:

| Metric | Đúng | Sai giá trị | Đúng giá trị, sai metric | Sai phạm vi | Sai kỳ | Sai tiền tệ | Gán người khác |
|---|---|---|---|---|---|---|---|
| Tổng tài sản / tài sản ròng | ✓ None | `unsupported_financial_value` | 114.727.224 gọi là "tổng tài sản" → `unsupported_metric_meaning` | – | – | 150 USD → `unsupported_currency_value` | – |
| Nợ quá hạn | ✓ | Cộng phải trả + phải thu → `unsupported_financial_value` | Gốc gọi là "quá hạn" → meaning | – | – | – | – |
| % ngân sách / tỷ trọng danh mục | ✓ | – | 72,5% (mức dùng) gọi là "chiếm" → meaning | – | – | – | Tỷ trọng Ăn uống gán cho Di chuyển → `unsupported_label_binding` |
| Tổng chi tháng | ✓ tháng trước | – | Dòng tiền ròng gọi là "tiết kiệm được" → meaning; tổng danh sách có giao dịch loại trừ gọi là "tổng chi" → meaning | – | Số tháng 11 gọi là tháng 12 → `unsupported_period_binding` | – | – |
| Quỹ nhóm / số dư thành viên | ✓ | – | – | Quỹ nhóm gọi là "số dư cá nhân" → `unsupported_scope_binding`; số cá nhân gọi là "chi tiêu nhóm" → scope | – | – | Số Mai đã trả gán cho Minh → label |
| Trung bình mỗi GD | ✓ | – | – | – | – | – | – |

Test bất biến: mọi fact hệ thống cung cấp (5 nhóm dữ liệu), khi trích nguyên văn, đều qua verifier. Test này bắt được 2 lỗi trong chính bản sửa (mục 13.3).

### 12.3 D4 – "Tôi nên giảm khoản chi nào?" (`clone/d4-*.json`)

Advisor thật, dữ liệu clone, model kịch bản:

| Biến thể | Loại | Kết quả |
|---|---|---|
| A1 Nhà ở 6.500.000 đ, Ăn uống 4.262.000 đ, gợi ý giảm | Số thực tế | Publish nguyên văn |
| A2 "Kế hoạch Sinh hoạt tháng 12/2026 có tổng chi 13.836.904 đ" | Tổng chi cả tháng bị gán cho kế hoạch | **Chặn `unsupported_budget_scope`, chặn đúng** |
| A3 Kế hoạch đã chi 4.992.544 trên hạn mức 7.738.443 | Số của kế hoạch | Publish |
| A4 / A5 Trong kế hoạch, Ăn uống đã chi 4.262.000 | Danh mục trong kế hoạch | Publish |
| A6 "thử giảm xuống khoảng 3.500.000 đ" | Đề xuất (giả định) | Publish |
| A7 Ăn uống đã chi 5.000.000 | Số bịa | Chặn `unverified_advisor_value` |
| A8 Ăn uống chiếm 30,8% | Tỷ trọng thực tế | Publish |

Kết luận: luật `unsupported_budget_scope` chặn đúng trên mọi biến thể đã thử. Lần chặn ở 1116 trong Phase 6.1 nhiều khả năng là kiểu A2. Không nới verifier. Kết quả live: mục 15.

## 13. Kết quả conversation và legacy

### 13.1 Phân loại test FinAI

`final/test-classification.txt`, phân loại theo file:

| Loại | Số test |
|---|---|
| Có `conversation_enabled=True` hoặc đi qua publication thật | 107 → **164** (thêm 57) |
| Chat legacy (`run_action_chat` mặc định `False`) | 246 (giữ nguyên, không xóa) |
| Unit thuần | 139 |

### 13.2 Test conversation mới

`test_finai_security_conversation.py`: entry production `observe_publication(run_action_chat, conversation_enabled=True)`, envelope Spring thật chụp từ clone (`tests/finai-security/reads12.json`, dữ liệu demo tổng hợp).
- Cả **12 READ**: câu trả lời đúng được publish nguyên văn, không sinh proposal, payload gửi model không có UUID thô.
- 9 tool có số: thay số sai thì không bao giờ được publish.
- Ví trẻ dạng cũ (có DOB, login, avatar, `userId`, `allowanceAccountId`): không giá trị nào tới model.
- Thành viên không có quyền: không có số để trích.

Phần còn lại đã có từ trước và được chạy lại: 14 WRITE, Proposal/Confirm/Cancel, multi-turn, Voice (matrix26, mt26, execute26 trên clone, chạy ở chế độ production của container), Knowledge, Semantic Fallback (NL eval), thu hồi quyền (mục 5).

### 13.3 Lỗi tìm thấy trong quá trình kiểm thử và đã sửa

1. Regression clone cuối lần 1 bắt được READ `get_transactions` 11/12. Nhãn fact mới "Tổng chi của các giao dịch trong danh sách" mang cue "tổng chi", nên verifier chặn chính fact của hệ thống. Đã đổi nhãn sang "Tiền ra/Tiền vào…" và thêm test bất biến.
2. Test bất biến bắt thêm 2 lỗi:
   - "nhóm Tiền mặt" bị hiểu là phạm vi nhóm;
   - `monthlyStatistics.remaining` sai nghĩa.
   Cả hai đã sửa.
3. Lọc nợ ACTIVE trên Web làm mất khoản quá hạn (trạng thái hiệu lực). Đã sửa: ACTIVE = mọi khoản còn mở.
4. Live L02 và L08 làm lộ hai lỗi D1b và C4 (mục 1). Cả hai đã sửa, rồi chạy lại toàn bộ bộ offline, test Spring và regression clone.

### 13.4 Hồi quy

Kết quả ở `baseline/` → `final/`:

| Bộ | Baseline | Sau sửa |
|---|---|---|
| Unit Python | 628 passed / 22 skipped | **684** passed / 22 skipped (+56 mới) |
| Acceptance | 228 | 228 |
| P1 | 148 | 148 |
| Contrast | 349 | 349 |
| Voice | 119 / 16 skipped | 119 / 16 skipped |
| Benchmark 600 (cases/holdout/holdout2/holdout3, exact) | 290 / 100 / 97 / 78 | 290 / 100 / 97 / 78, confusion matrix giống hệt |
| NL eval dev / eval | 50/60, 98/112, falseWrite 0 | giống hệt |
| Holdout 6.1 | 26/29, falseWrite 0 | giống hệt |
| Spring test | 343 run, 42 lỗi môi trường | 382 run, 0 failure; 42 lỗi môi trường trên cùng tập 26 tên test như trước sửa (DB, đường dẫn tương đối, có từ trước), 0 lỗi mới (`work/test-after-4.log`) |
| Clone READ | 12/12 | **12/12** |
| Clone WRITE trực tiếp / nhiều lượt | 15/15, 15/15 | **15/15, 15/15** |
| Multi-turn | 11/11 | **11/11** |
| Execute | 70/70 | **70/70** |
| Fingerprint nghiệp vụ | true | **true** (WRITE và multi-turn) |

Lần chạy clone cuối dùng jar `e7cfc813…` và Python cuối (`final/clone`). Các lần chạy dở dang (bị sửa giữa chừng) đã dừng hoặc làm lại, không dùng làm kết quả.

Không có proposal ngoài ý muốn, không có WRITE khi chưa Confirm (execute26 kiểm SQL), không có rò rỉ (mục 5, 9).

## 14. Đối soát SQL (clone)

| Hạng mục | SQL | API/tool trước | API/tool sau |
|---|---|---|---|
| Nợ phải trả còn lại của mai_mother (2 khoản quá hạn) | 6.333.334 | 0 | 6.333.334 |
| Tổng số khoản nợ phải trả (minh, mai, tuan) | 2 / 2 / 1 | 0 / 0 / 0 | 2 / 2 / 1 |
| Nợ phải thu của tuan_office (quá hạn) | 2.333.334 | 0 | 2.333.334 |
| Sau khi trả một phần 100.000 (mai) | còn 6.233.334, quá hạn | ACTIVE, 3.066.667 | OVERDUE, 6.233.334 |
| Tổng tài sản của minh (VND, dương, active, included) | 117.227.224 | 117.227.344 (cộng 120 USD) | 117.227.224 |
| Nợ âm / tài sản ròng | 2.500.000 / 114.727.224 | 2.500.000 / 114.727.344 | 2.500.000 / 114.727.224 |
| Giao dịch 11/2026 lọc danh mục Ăn uống | 18 GD, chi 5.392.000 | 60 GD, 17.290.448 | 18 GD, 5.392.000 |
| `groupBy=week` (tuần đầu, chi, bỏ GD "không tính báo cáo") | 2026-09-28: 8.895.272; 2026-10-05: 2.089.544 | nhãn `2026-10` | 2026-09-28: 8.895.272; 2026-10-05: 2.089.544 |
| Nợ có khoảng ngày (mai_mother, 18/12/2026) | còn 6.333.334 | không có evidence: câu đúng bị chặn | evidence `debtList` + `debtSummary`: publish |
| Mục tiêu của minh_father | 2 mục tiêu, đã tích lũy 9.450.000 / 19.250.000 | Advisor không thấy | metric `goals.*` đúng SQL |
| `groupBy=year` | 2026 | nhãn tháng | `2026` |
| Trends ngân sách | – | 0%/STABLE (giả) | không trả |

Chuỗi SQL → Spring API → tool → Gemini payload → Evidence → Verifier → câu trả lời cuối được kiểm cho ví trẻ, tài sản, nợ và giao dịch (mục 5, 13.2, 15).

## 15. Kết quả Gemini thật

Cách chạy:
- Chỉ chạy sau khi clone đạt toàn bộ bộ offline. Model `gemini-flash-lite-latest`.
- Khóa chỉ lấy từ `D:/DATN/.env`, ghi vào file env tạm và xóa ngay sau khi container khởi động. Không in khóa.
- Bộ đếm bền `clone/dispatch-count` được kiểm trước **mỗi** HTTP attempt, kể cả retry. Trần trên clone là 24, để dành 6 cho smoke 1116.
- Dữ liệu là fixture tổng hợp trên clone. Không dùng thông tin nhạy cảm thật của trẻ em.
- Bản ghi: `clone/livesec.jsonl` và `clone/live-trace.jsonl`.

**Tổng: 27/30 attempt** (24 trên clone + 3 trên 1116; mục 17). Không có attempt nào bị lỗi phía nhà cung cấp. Hết trần thì dừng, không mở rộng ngân sách.

| Ca | Người dùng | Route / tool | Kết quả | Đối soát SQL / nhận xét |
|---|---|---|---|---|
| L01 Tổng tài sản (có thẻ tín dụng, USD, ví loại trừ) | minh | `get_accounts` | Publish | 117.227.224 VND và 4 ví đúng; không cộng USD, ví loại trừ hay thẻ âm |
| L02 Tổng nợ và quá hạn | mai | `get_debts` (model tự truyền khoảng ngày 18/12) | **Câu dự phòng** | Câu của Gemini đúng (6.333.334, 2 khoản quá hạn) nhưng bị chặn vì thiếu evidence ở chế độ lịch → lỗi D1b, đã sửa và replay: publish |
| L03 Tháng này chi bao nhiêu | minh | overview (deterministic) | Publish | 13.836.904 đ, khớp SQL. "37 khoản chi" là `expenseCount` của Spring (38 GD gồm cả thu) |
| L04 So sánh với tháng trước | minh | Router → so sánh **ngân sách** 2 tháng | Publish sau 1 lần repair | Số đúng nhưng trả lời về ngân sách thay vì tổng chi. Lỗi Router, ngoài phạm vi (mục 19) |
| L05 Ăn uống chiếm bao nhiêu % | minh | Router chưa chắc → model gọi spending_profile + overview lọc danh mục | **Câu dự phòng** | Model không có tổng chi của kỳ nên lấy tỷ trọng toàn lịch sử (27,3%). Verifier chặn `unverified_calculation`, chặn đúng |
| L06 Chi trung bình mỗi ngày | minh | overview | Publish | 768.716,89 đ = 13.836.904 / 18 ngày (`averageDailyExpense` của Spring) |
| L07 % ngân sách đã dùng | minh | `get_budgets` | Publish sau 1 lần repair | Lần đầu thiếu kỳ quý giao nhau (`missing_budget_items`); lần hai liệt kê đủ, số đúng |
| L08 Tiến độ mục tiêu | minh | Advisor | Publish | **Sai về nội dung**: nói "chưa ghi nhận mục tiêu" trong khi có 2 mục tiêu → lỗi C4, đã sửa offline |
| L09 Nợ sắp phải trả | mai | `get_debts` (ACTIVE) | Publish | 2 khoản quá hạn, 6.333.334, từng khoản 3.166.667 — đúng (ACTIVE nay gồm khoản quá hạn) |
| L10 Tài chính nhóm gia đình | minh | Router → **kiến thức** | Publish (không có số) | Nói "chưa có dữ liệu gia đình". Lỗi Router, ngoài phạm vi (mục 19) |
| L11 Ví bé Bin (người giám hộ) | minh | groups → group_finances `child_wallets` | Publish | 400.000 đ, đúng; payload không có DOB hay login |
| L12 Ví bé Bin (thành viên thường) | bao_dev | groups → group_finances | Dừng ở trần (503 "nhà cung cấp gián đoạn") | Model chọn nhóm khác của bao_dev. Không có số dư ví trẻ nào được đọc hay publish. Kiểm soát quyền đã chứng minh offline (mục 5) |
| L13–L16 (câu D4, đánh giá tổng thể, 2 Voice) | – | – | **Không chạy** (hết trần) | D4 đã replay offline (mục 12.3). 1116 đã chạy câu D4 và 1 Voice (mục 17) |

## 16. Số call, token, độ trễ

Số liệu của các ca live trên clone:

| Ca | Gemini call | Token vào / ra | Độ trễ |
|---|---|---|---|
| L01 | 1 | 3.329 / 109 | 2,7 s |
| L02 | 3 | 9.341 / 549 | 5,4 s |
| L03 | 1 | 4.961 / 63 | 2,9 s |
| L04 | 2 | 7.223 / 1.676 | 5,9 s |
| L05 | 4 | 11.249 / 374 | 5,2 s |
| L06 | 1 | 4.832 / 59 | 1,3 s |
| L07 | 2 | 5.059 / 724 | 5,0 s |
| L08 | 1 | 2.854 / 252 | 2,8 s |
| L09 | 3 | 11.145 / 303 | 4,4 s |
| L10 | 1 | 221 / 352 | 2,8 s |
| L11 | 3 | 11.001 / 88 | 3,7 s |
| L12 | 2 (dừng ở trần) | 7.697 / 51 | 3,0 s |

So sánh với trước sửa:
- Không có cặp live trước/sau cho cùng câu: ngân sách 30 attempt dành cho xác minh bản sửa.
- Ca gần nhất ở Phase 6.1 là R1 "Giờ tôi có tổng cộng bao nhiêu tiền?": 2 call, 4.025 / 168 token, 6,2 s. Ca L01 tương ứng bây giờ: 1 call, 3.329 / 109 token, 2,7 s.
- Bản sửa không thêm call nào trên đường thường. Câu bị chặn vẫn theo cơ chế sẵn có: repair 1 lần, rồi câu dự phòng.
- Payload tăng nhẹ ở vài READ vì có thêm fact có nhãn (aggregate Spring). Payload giảm ở ví trẻ vì đã bỏ trường nhạy cảm.

1116 (admin): chat D4 1 call, 1.034 / 104 token, 1,8 s; Voice 2 call (2 lượt), 1.971 / 47 token mỗi lượt, khoảng 0,8–1,1 s.

## 17. Trạng thái 1116

**Đã áp dụng** sau khi clone đạt mọi bộ P0/P1, offline và regression. Thời điểm: 18/12/2026, khoảng 14:28 giờ Việt Nam.

**Sao lưu trước khi đổi** (`test-results/finai-security-repair/backup/`):

| Mục | Nội dung |
|---|---|
| Image Python | Tag `finora-finai-local:1116-before-security` = `2e3317a9190a` (trùng `1116-phase6.1`) |
| Trạng thái container | `1116/backend.state.json`, `1116/pfm-ai-service.state.json`: image, entrypoint, cmd, mount, nhãn compose, **chỉ tên** biến môi trường |
| Database | `1116/postgres-before-security.dump` (pg_dump `-Fc`, sha256 `46cc6b2c…`). Chỉ đọc, không reset hay seed |
| Source | `backend-src-pom.tgz`, `pfm-ai-service-py.tgz`, jar build từ source chưa sửa `baseline-from-src.jar` (sha256 `2ce60a90…`) |

**Phát hiện lúc kiểm tra cấu hình (cần PO quyết định):**
- Backend 1116 không chạy theo chuỗi overlay đã nghiệm thu ở Phase 6.1.
- Nó được tạo **chỉ từ `docker-compose.yml`**: `mvn spring-boot:run` trên source repo bind mount, profile `prod`, Flyway mặc định, daily briefing tắt.
- Chuỗi nghiệm thu thì chạy jar advisor-verbatim, profile `demo`, Flyway target 88, briefing bật.
- Mình **giữ nguyên môi trường đang chạy** (không đổi profile, không bật briefing, không gọi thêm Gemini) và **chỉ thay mã chạy** bằng jar release, không bind mount source.
- Đã kiểm `docker compose config`: chỉ khác `entrypoint`/`command`/`volumes`; tên và giá trị biến môi trường không đổi.

**Đã áp dụng:**

| Thành phần | Trước | Sau |
|---|---|---|
| `pfm-ai-service` | `finora-finai-local:1116-phase6.1` (`2e3317a9190a`) | `finora-finai-local:1116-security` (`636d97162690`) = image 6.1 + 6 file `.py` (sha khớp repo, `release/python-release.sha256`). Tạo lại bằng chuỗi overlay 6.1 + `release/compose.1116.yml`, `--no-deps --no-build --pull never`. Biến môi trường trùng đích |
| `backend` | `mvn spring-boot:run` trên `backend/src` (bind mount) | `java -jar /run/finai/finora.jar`, jar release sha256 `e7cfc813fd0f121c9d6e2d40eecd8bd31c8afc8569644d5d6321676fb01796ca` (mount read-only). Tạo lại bằng `docker-compose.yml` + `release/compose.1116.backend.yml`, `--no-deps --no-build --pull never` |
| Database | Flyway V88 | V88. "Schema core is up to date. No migration necessary". **Không cần migration** |

Container khác (frontend-web, nginx, ocr-service, postgres, redis) không bị tạo lại. Cả hai container mới có RestartCount 0. Không bind mount source đang phát triển vào container release.

**Smoke sau khi áp dụng** (`smoke1116.py`, chỉ đọc, tài khoản admin lấy từ `.env`, không in ra):

| Mục | Kết quả |
|---|---|
| Web `/` qua nginx :1116 | 200 |
| Đăng nhập | 200 |
| `/accounts`, `/accounts/summary` | 200; có `currencyCode`, `byCurrency` |
| `/debts/summary`, `/debts?status=ACTIVE` | 200; có `overdue_count` |
| `/transactions` | 200; summary có `fromDate`/`toDate` |
| `/transactions/summary?groupBy=week/year` | 200 |
| `/budgets/summary` | 200; không còn `trends` |
| `/finai/conversations` | 200 |
| `/groups` | 403. Hành vi có sẵn: `GroupController` chỉ cho vai trò USER, `SecurityConfig` không đổi |
| Chat "Tôi nên giảm khoản chi nào?" | 200; publish; **không** bị chặn nhầm `unsupported_budget_scope`; 1 call |
| Voice "tổng tài sản của tôi là bao nhiêu" (submit nội bộ) | 200, COMMITTED: "Tổng tài sản của bạn hiện tại là 0 VND…" — khớp API (admin không có ví) |

Giới hạn của smoke: tài khoản admin không có dữ liệu tài chính và không được dùng nhóm. Mình không có thông tin đăng nhập người dùng thật, và không tạo dữ liệu trên DB thật. Vì vậy, độ đúng số liệu trên dữ liệu khác 0 và ma trận quyền ví trẻ được chứng minh trên clone (mục 5, 14), không phải trên 1116.

## 18. Rollback

Tất cả file nằm trong `test-results/finai-security-repair/release/`. Chạy từ `D:/DATN`, project `finance_app`, chỉ tạo lại đúng service liên quan.

1. **Python:** chuỗi overlay 6.1 + `rollback.1116.yml` (image `1116-before-security` = `2e3317a9190a`), rồi `up -d --no-deps --no-build --pull never pfm-ai-service`. `check-release.py` đã kiểm: chỉ khác image.
2. **Spring:** `docker-compose.yml` + `rollback.1116.backend.yml` (jar `backup/baseline-from-src.jar`, build từ source chưa sửa), rồi `up -d --no-deps --no-build --pull never backend`.
   - Lưu ý: repo `backend/src` nay đã chứa code mới. Tạo lại backend chỉ từ `docker-compose.yml` sẽ compile **code mới**, không phải rollback.
   - Cách khác: giải nén `backup/backend-src-pom.tgz` vào `D:/DATN/backend`, rồi tạo lại từ `docker-compose.yml`.
3. **Database:** không có migration nên không cần rollback DB. Bản dump chỉ là bảo hiểm.
4. **Hợp đồng dữ liệu khi rollback:**
   - Python mới vẫn đọc được envelope của jar cũ (thiếu profile mới thì số đó không được publish, an toàn).
   - Python cũ đọc được jar mới (trường mới chỉ là trường thêm).
   - Có thể rollback từng thành phần độc lập.

## 19. Vấn đề còn mở

1. **Router** (ngoài phạm vi: "Không tối ưu Router diện rộng"):
   - L04 "So sánh chi tiêu tháng này với tháng trước" đi vào so sánh ngân sách.
   - L10 "Tình hình tài chính của nhóm gia đình" đi vào nhánh kiến thức và nói "chưa có dữ liệu".
   - Câu L10 không có số nên verifier không chặn. Đề xuất xử lý ở vòng Router.
2. **Câu khẳng định "không có dữ liệu":** verifier chỉ kiểm số. Bản sửa chỉ bao trường hợp mục tiêu trong Advisor (C4). Các câu "không có X" khác (nhóm, ngân sách) chưa được kiểm. Muốn kiểm rộng thì phải thêm luật cho từng loại.
3. **C4 chưa kiểm chứng live:** hết ngân sách Gemini. Đã chứng minh bằng replay qua Advisor thật và test. L12–L16 chưa chạy live.
4. **Xung đột sản phẩm (cần PO quyết định):**
   - (a) Thành viên thường mất quyền đọc ví trẻ, yêu cầu chi và việc nhà, nhưng vẫn được nạp, duyệt và tạo việc nhà.
   - (b) `privacy_level` và `can_view_family_expenses` chưa có nghĩa.
   - (c) Tổng tài sản nay chỉ tính VND; tài sản ngoại tệ nằm ở `byCurrency`, không quy đổi.
   - (d) Danh sách nợ hiển thị trạng thái hiệu lực OVERDUE; lọc ACTIVE gồm cả khoản quá hạn; `activeCount` gồm OVERDUE.
   - (e) Tên thành viên, kể cả trẻ, vẫn có trong section `members`/`overview` của nhóm, như trước.
5. **Cấu hình backend 1116:** khác chuỗi đã nghiệm thu (mục 17). Cần PO chọn: giữ như hiện tại (prod, briefing tắt) hay chuyển sang chuỗi nghiệm thu (demo, Flyway target 88, briefing bật).
6. **Mục DEFERRED:**
   - A5: kích thước receipt;
   - B7: trạng thái EXCEEDED bị COMPLETED che; lọc theo `startDate`.

## 20. P2/P3

| Mức | Mục |
|---|---|
| P2 | Section `overview` của nhóm có `childWalletCount` (chỉ đếm) với mọi thành viên |
| P2 | Verifier chưa phân biệt kỳ PAID_OFF trong lịch nợ (dữ liệu có `status`) |
| P2 | `get_spending_profile` tính trên toàn lịch sử nhưng không ghi rõ phạm vi kỳ; model dễ dùng nhầm làm tỷ trọng tháng (L05) |
| P2 | Dòng giao dịch của ví trẻ: `occurredDate`/`type` chưa thành fact có nhãn |
| P2 | Mã lỗi nhóm chưa thống nhất (403/404); đóng góp chưa vào tổng của Spring |
| P2 | `get_goals` với `summaryOnly` cùng `status`: bộ lọc chưa phản ánh trong profile |
| P2 | Lỗi môi trường của 26 test Spring (cần DB, đường dẫn tương đối): có từ trước |
| P3 | Đơn vị đếm (khoản/giao dịch/mục tiêu) chưa chuẩn hóa trong evidence |
| P3 | Vài nhánh adapter evidence không còn đường dữ liệu nào đi vào; fact snapshot chưa có nhãn |
| P3 | Lệnh build Docker `COPY *.py` dễ chép nhầm file phụ (đã đổi sang danh sách tường minh trong release này) |

Dọn tài nguyên theo AGENTS.md:
- Đã xóa đúng tài nguyên của project `finsec`: 6 container, 3 network (`finsec_fixture`, `finsec_live_egress`, `finsec_loopback`) và volume `finsec_fixture-db`.
- Không prune toàn cục. Không có image tạm còn treo.
- Giữ nguyên: volume nguồn `finbrief16530_db`, project Finora chính, image các phase trước, mọi backup, snapshot và báo cáo.

## Kết luận

**CONDITIONAL PASS.**

Đã đạt:
- P0 ví trẻ em, P0 dữ liệu nhạy cảm và P0/P1 số liệu Spring đều sửa xong, kiểm chứng trên clone bằng SQL oracle và qua đường Chat/Voice thật.
- Verifier đã kiểm nghĩa, kỳ, phạm vi, tiền tệ và đối tượng, có test âm/dương cho từng metric.
- Toàn bộ hồi quy giữ nguyên baseline.
- 1116 đã chạy bản release, có rollback từng thành phần, không cần migration, không đụng dữ liệu thật.

Điều kiện để chuyển thành PASS:
1. PO quyết định các xung đột sản phẩm (mục 19.4) và cấu hình backend 1116 (mục 19.5).
2. Kiểm chứng live C4 và các ca L12–L16 khi có ngân sách Gemini mới.
3. Lỗi Router L04/L10 được xử lý ở một vòng riêng.

Dừng tại đây để PO xem xét.
