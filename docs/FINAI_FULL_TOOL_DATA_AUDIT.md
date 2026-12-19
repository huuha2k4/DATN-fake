# FinAI – Full Tool & Data Flow Audit

Ngày 18/12/2026. **Audit chỉ đọc:**
- Không sửa source, database, cấu hình, container hay prompt.
- Không gọi Gemini.
- Không commit, push, deploy.
- Ngoại lệ duy nhất: điền 1 ô bỏ trống trong báo cáo Phase 6.1 (mục 12).

**Đối tượng audit là đúng mã đang chạy trên localhost:1116 (Phase 6.1):**
- Python: hash SHA-256 của 73 file `.py` trong container `pfm-ai-service` trùng 100% với `D:/DATN/pfm-ai-service`.
- Spring: container `backend` chạy `mvn spring-boot:run` trên `backend/src` được bind mount. Bản build lúc 10:05–10:08 ngày 18/12; từ đó không có file nào trong `backend/src/main` thay đổi.
- Chế độ chạy: `FINAI_GEMINI_CONVERSATION_ENABLED` không được đặt, nên mặc định `true` (`pfm-ai-service/main.py:920`). Mọi lượt chat HTTP đi luồng conversation (`exchange` khác `None`).

**Cách làm:**
- Đọc toàn bộ implementation theo 5 nhánh song song: READ nhóm A, B, C; WRITE; code dư thừa.
- Các phát hiện quan trọng được kiểm chéo lại trực tiếp trên source. Mục 11 ghi rõ những điểm đã kiểm chéo.
- Chỉ chạy `\d core.<table>` để xem schema; không SELECT dữ liệu người dùng trên DB chính.
- Bảng đối chiếu từng trường nằm ở **Phụ lục A–C** (READ) và **Phụ lục D** (WRITE). **Phụ lục E** là kiểm kê code dư thừa.

Viết tắt dùng trong báo cáo:
- `AA` = `pfm-ai-service/action_agent.py`
- `CV` = `finai_conversation.py`, `RS` = `finai_read_safety.py`, `EV` = `finai_evidence.py`, `TR` = `finai_typed_reply.py`
- `EXE` = `backend/.../modules/finai/tool/FinAiToolExecutor.java`
- `FA` = `.../finai/security/FinAiFinalAuthorization.java`
- Các phụ lục có bảng viết tắt riêng.

---

## 1. Catalog 26 tool

### 1.1 READ (12)

| Tool | Chức năng | Tham số chính | Nguồn Spring | Metric trong Evidence Registry |
|---|---|---|---|---|
| `get_accounts` | Danh sách ví/tài khoản, số dư | `accountType`, `includeInactive`, `summaryOnly` | AccountService | `accounts[].balance`; `summary.totalAssets` (chỉ khi `summaryOnly`) |
| `get_transactions` | Giao dịch có lọc, phân trang | kỳ, `accountId`, `categoryId`/tên, `transactionType`, `min/maxAmount`, `search`, `page`, `pageSize` ≤ 50 | TransactionService + view `personal_report_entries` (khi có `analysis`) | `transactions[].amount`, `totalElements` |
| `get_financial_overview` | Tổng hợp theo kỳ: các section cashflow, comparison, categoryExpense, accounts, budgets, goals, debts, snapshot, scenario, advisorBudgets | kỳ, kỳ so sánh, `sections`, `groupBy`, `categoryName`, `scenarioExpenseVnd` | TransactionService, BudgetService, GoalService, DebtService, FinancialSnapshotService | cashflow (tổng thu, tổng chi, số giao dịch, byCategory, + `netCashFlow`/`largestExpense.amount` từ 6.1), budgets 2, goals 2, debts 3, snapshot 25 |
| `get_budgets` | Ngân sách, đã chi, còn lại, vượt | kỳ hoặc `year`/`month`, `status`, `categoryName`, `summaryOnly` | BudgetService | 4 metric/plan + 3/item + 4 count |
| `get_goals` | Mục tiêu, tiến độ | `status`, `summaryOnly` | GoalService | current/target từng dòng, tổng |
| `get_debts` | Khoản vay/cho vay, tổng hợp | `debtType`, `status`, kỳ, `summaryOnly` | DebtService | tổng còn lại theo loại, dòng |
| `get_schedules` | Lịch định kỳ/nhắc | kỳ, `status`, `page` | ScheduleService | lịch (ngày) |
| `get_categories` | Danh mục thu/chi được chọn | `kind` | CategoryService | **không có metric** |
| `get_spending_profile` | Hồ sơ chi tiêu, tỷ lệ 50/30/20 | — | behavior/profile service | 6 metric |
| `get_groups` | Nhóm tài chính user tham gia | — | GroupService | count |
| `get_group_finances` | Quỹ, nghĩa vụ đóng góp, chi nhóm, hoàn ứng, số dư thành viên, quyết toán, ví trẻ | `groupId`, `section`, kỳ, `page` | Group*Service, ChildWalletService | một phần (quỹ, chi) |
| `get_child_wallet_info` | Ví của chính trẻ (scope CHILD_SELF) | kỳ | FinAiChildWalletLedger | `balance`, `allowanceReceived` |

### 1.2 WRITE (14)

Mọi WRITE đều chỉ tạo **proposal PENDING**, chỉ thực thi qua Confirm.

| Tool | Route Python |
|---|---|
| `create_transaction` | `transaction_write` |
| `create_budget` | `budget_write` |
| `update_budget` | `budget_update_write` |
| `create_goal` | `goal_write` |
| `contribute_to_goal` | `goal_contribution_write`, `child_goal_contribution_write` |
| `create_debt` | `debt_write` |
| `record_debt_payment` | `debt_payment_write` |
| `create_schedule` | `schedule_write` |
| `update_schedule` | `schedule_update_write` |
| `create_account` | `account_write` |
| `create_group_transaction` | `group_expense_write` |
| `contribute_group_fund` | `group_fund_write` |
| `create_child_spend` | `child_wallet_spend_write` (người giám hộ), `own_child_wallet_write` (trẻ) |
| `deposit_child_wallet` | `child_wallet_deposit_write` |

Schema chính thức nằm ở `FinAiToolRegistry.java` (READ: dòng 15–90, WRITE: dòng 92–330). Chi tiết từng tool ở Phụ lục D.

---

## 2. Sơ đồ luồng dữ liệu hiện tại

```
Người dùng (Web/App/Voice)
  │  POST /api/v1/finai/chat  (Spring FinAiChatService: JWT, context token, idempotency)
  ▼
Python main.py /api/v1/agent/chat ── run_action_chat(conversation_enabled=True)
  │
  ├─ Router (rule) _route_tools → [Semantic Fallback: +1 Gemini nếu không có rule]
  │
  ├─ Chuẩn bị tất định (0 Gemini):
  │    deterministic_read (6.1) │ personal_advice → overview(snapshot,budgets,debts,cashflow,goals)
  │    business_recipe/read_metrics │ complex plan P4 (regex, tuần tự) │ preflight WRITE (accounts/categories/goals/…)
  │
  ├─ READ tool:  BackendToolClient → POST /api/internal/v1/finai/tools/{name}
  │     Spring: verify token → scope → resource → FinAiToolExecutor (@Transactional readOnly, REPEATABLE_READ)
  │             → Service → Repository → PostgreSQL (core.*, view personal_report_entries)
  │             → envelope {data, evidence{profiles, refs}, receipt HMAC TTL 120 s, ≤ 6144 ký tự}
  │     Python: ReadMemo (cache theo wire_key) → EvidenceRegistry.ingest (ADAPTERS → EvidenceFacet.metrics)
  │             → aliases.mask (UUID → ref_…) → tool_projection(complete=True) → read_packet (≤ 50 KB/lượt)
  │             → collect_facts (nhãn TOTAL_LABELS/ROW_LABELS) → "facts"
  │
  ├─ Gemini (conversation): system prompt CV + authorized_read_data + preliminary (+ catalog READ nếu cần)
  │     vòng model ≤ 6 (FINAI_MAX_MODEL_ROUNDS), ≤ 8 READ (FINAI_MAX_TOOL_CALLS)
  │
  ├─ Verifier: financial_text_error (numeric / wallet scope / count / date range / budget scope)
  │            | advisor_reply_issues | knowledge_text_safe | safe_general_answer → tối đa 1 repair
  │
  └─ Publication → Spring Final Authorization (FA: verify receipt, khóa phiên, re-check từng ResourceRef FOR SHARE)
        → phản hồi; WRITE: FinAiPendingAction (PENDING) → Confirm/Cancel → FinAiActionExecutionService
```

**Đặc điểm quan trọng:**
1. **Có hai cách chiếu dữ liệu.**
   - Luồng conversation dùng `tool_projection(complete=True)`: giữ `analysis`, độ sâu tối đa 32, không cắt danh sách (`RS:59-76`, `CV:146`).
   - Luồng legacy (`exchange is None`) bỏ `analysis`, độ sâu tối đa 8, cắt danh sách còn 50 dòng.
2. **READ song song mặc định tắt.**
   - Có cơ chế chạy 2 READ song song (`finai_planning.py:167, 211`), nhưng chỉ cho plan P4 khớp regex và cần `FINAI_P4_PARALLEL_READ=true`. Biến này mặc định `false` và 1116 không đặt.
   - Trên thực tế mọi READ chạy tuần tự.
3. **Final Authorization chỉ kiểm quyền, không kiểm giá trị.** Nó kiểm tài nguyên còn tồn tại và thuộc user (`FA:146-183`); tính đúng của con số do Python verifier đảm nhận.

---

## 3. Bảng đối chiếu từng trường của 12 READ tool

Bảng đầy đủ theo từng trường (cột DB, Spring trả, Python nhận, Python bỏ, gửi Gemini, Evidence, Verifier) nằm ở:
- **Phụ lục A:** `get_accounts`, `get_transactions`, `get_categories`, `get_child_wallet_info`.
- **Phụ lục B:** `get_financial_overview` (từng section), `get_spending_profile`, `get_budgets`, Financial Snapshot và Advisor.
- **Phụ lục C:** `get_goals`, `get_debts`, `get_schedules`, `get_groups`, `get_group_finances` (từng section).

**Tổng hợp mức độ "Gemini thấy" so với "kiểm chứng được"** (luồng conversation):

| Tool / section | Số trường Gemini thấy (ước) | Có metric Evidence | Có fact (nhãn) |
|---|---|---|---|
| get_accounts (danh sách) | ~20/ví + summary, byType, byCurrency | 1/ví (+ tổng khi `summaryOnly`) | số dư từng ví, tổng theo loại ví (6.1) |
| get_transactions | ~25/dòng + summary + analysis | amount, totalElements | amount từng dòng |
| get_categories | tên, loại | 0 | 0 |
| get_child_wallet_info | balance, allowance, giao dịch | 2 | 2 (dòng thiếu ngày/loại) |
| overview.cashflow | ~25 | 9 tổng + 2/dòng | 7 (+ net, largest từ 6.1) |
| overview.accounts | 11+ | 1 | 1 |
| overview.budgets | ~20 | 2 | 2 |
| overview.goals | 12 | 2 | 2 |
| overview.debts | ~20 | 3 | 3 |
| overview.snapshot | 37 | 25 | 0 (chỉ Advisor dùng) |
| get_spending_profile | ~18 | 6 | 2 + 3 dẫn xuất |
| get_budgets (danh sách) | ~19/plan + item | 4/plan + 3/item + 4 count | nhiều |
| get_goals / get_debts / get_schedules | nhiều | một phần (xem Phụ lục C) | một phần |
| get_group_finances | nhiều section | quỹ, chi | thiếu số dư thành viên, nghĩa vụ |

---

## 4. Phân tích 14 WRITE tool

Chi tiết từng tool ở Phụ lục D: schema, trường bắt buộc/tùy chọn, READ cần để xác định đối tượng, các bước thu thập, validation, proposal, Confirm/Cancel/hết hạn, quyền, idempotency, kiểm tra thay đổi, bảng bị ghi.

**Kết luận chính:**
1. **Không route WRITE nào tạo proposal mà không gọi Gemini.** Proposal chỉ được thêm trong vòng model (`AA:4790-4794`). Các kết quả 0 Gemini chỉ là câu hỏi làm rõ hoặc từ chối.

2. **Số vòng Gemini tối thiểu khi đã đủ thông tin:**

   | Số vòng | Route |
   |---|---|
   | 1 | `deposit_child_wallet`, `create_child_spend` (trẻ tự ghi), `contribute_to_goal` (trẻ), `create_goal`, `create_debt`, `create_budget` |
   | ≥ 2 (thường) | `create_transaction` thu/chi (danh mục không preflight), `update_budget`, `update_schedule`, `create_schedule`, `contribute_group_fund`, `create_child_spend` (giám hộ) |
   | 2 (thường) | `create_account` |

   Đi qua Semantic Fallback thì cộng thêm 1 lần gọi.

3. **WRITE tốn Gemini dù thông tin đã có sẵn:**

   - **`account_write` không có tên ví:**
     - Không có trích slot local. Model đọc `get_accounts` rồi mới hỏi tên, tức 2 call (1116 smoke 6.1: đúng 2 call).
     - Lần đọc này không tăng an toàn: kiểm trùng tên chỉ diễn ra lúc Confirm.

   - **`transaction_write` thu/chi:**
     - Chỉ preflight `get_accounts` (`AA:4197`), nên model phải tốn 1 vòng đọc `get_categories`.
     - Sau đó `categoryId` vẫn bị ghi đè local (`AA:4577-4597`).
     - Nếu model bỏ qua bước đọc danh mục, người dùng nhận câu hỏi danh mục **không có lựa chọn nào**.

   - **Kết quả local không có draft vẫn qua Gemini:**
     - Ở conversation mode, kết quả local không có draft/proposal (ví dụ `no_account`) vẫn bị chuyển sang `_continue_prepared_turn` (`AA:5520-5522`).
     - Vòng này gắn catalog READ, nên Gemini đọc lại `get_accounts` (cache hit) rồi diễn đạt lại.
     - Bằng chứng: log 1116, requestId `295a4923…`. Router dừng `no_account` ở modelRound 0, sau đó `conversation_complete` modelRound 2, 4.973 token vào. Tức 2 call cho một câu từ chối.

   - **Hai cơ chế giới hạn bị bỏ qua ở exchange mode:**
     - Giới hạn vòng theo route bị bỏ qua (`AA:4405`).
     - Hướng dẫn theo route `_route_guidance` bị bỏ qua (`AA:4380`).
     - `preliminary` chỉ chứa **tên** slot, không có giá trị (`AA:4381`), nên model có xu hướng đọc lại.

   - **Chặn đọc lặp không áp dụng cho WRITE:** cơ chế "đọc lặp thì bỏ catalog" loại trừ route WRITE (`AA:4842-4850`).

4. **Điểm an toàn đáng lưu ý** (không đề xuất đổi nghiệp vụ):
   - Spring tự ánh xạ `accountId`/`categoryId` không phải UUID sang tài nguyên trùng tên, hoặc sang "ví đầu tiên"/"Khác" (`EXE:1420-1492`). Python thường chặn trước, nhưng riêng Spring thì không.
   - `update_schedule` không mang version, nên sửa đổi xảy ra giữa lúc tạo proposal và lúc Confirm sẽ bị ghi đè.
   - Xung đột optimistic lock lúc Confirm làm action FAILED vĩnh viễn. Hết hạn chỉ được xử lý khi action được đọc hoặc Confirm (lazy).
   - Spring không chặn tài khoản trẻ tạo budget/debt/schedule; chỉ router Python làm việc này.
   - Lỗi `prepareWrite` trong `createPending` rollback cả lượt chat sau khi đã tốn Gemini (`FinAiChatService.java:285`).

---

## 5. Dữ liệu đang bị bỏ phí

**Có trong DB hoặc Spring trả về, nhưng không tới Gemini hoặc Evidence:**

| Tool | Dữ liệu | Lý do |
|---|---|---|
| get_categories | `is_essential`, `default_budget_ratio`, `parent_id`, `is_system` | Spring không trả (`EXE:190-192`) |
| get_child_wallet_info | `weekly_allowance`, `next_allowance_date`, hạn mức chi, ngưỡng duyệt | Spring không trả |
| get_transactions | `toAccountName`, `transactionTime`; note/description (cố ý chặn) | projection xóa chuỗi không thuộc `TYPED_STRING` (`RS:33-34, 75`) |
| overview.cashflow `byPeriod` | nhãn tháng `YYYY-MM` | projection xóa nhãn, nên Gemini thấy các dòng tháng **không có tên tháng**; không có metric |
| get_spending_profile | persona, dining, temporal, radar; `findings` | Spring lọc (`EXE:467`); Python bỏ `findings` |
| get_schedules | số tiền mẫu (kiểu String), recurrence text/rule; bảng occurrences không được đọc | projection xóa String; không đọc occurrences |
| Advisor | `debts`, `goals`, `comparisonCashflow` đã đọc; `usedPercent`, `daysRemaining`, `recordedLiquidBalance` đã tính | không metric/nhãn nào dùng; Gemini chỉ thấy `duLieuTuVan` |
| get_group_finances | tên người (`fullName`, `contributorName`) | bị bỏ, trong khi ID người không được alias (mục 8) |

**Spring đã tính nhưng không thành Evidence (Gemini thấy nhưng nêu ra là bị chặn):**
- accounts: `netWorth`, `totalLiabilities`, `byType`, `byCurrency`.
- cashflow: `walletCashIn/Out`, `byCategory.averageAmount/percentage`.
- overview.budgets: `totalRemaining`, `percentageUsed`, `byCategory`.
- debts: `total_principal`, `monthly_payment`, `paid_amount`, tổng lãi.
- goals: `byType`.
- groups: `outstandingAmount` (thiếu đóng quỹ), số dư thành viên, `myBalance`, gợi ý quyết toán.
- child wallet: hạn mức.

---

## 6. Dữ liệu Gemini đang phải tự tính

Prompt cấm tự tính (`CV:39-40`). Vì vậy với các phép tính dưới đây, Gemini chỉ có thể (a) từ chối hoặc (b) tự tính rồi bị verifier chặn, trừ vài phép hiệu mà verifier chấp nhận.

| Nhu cầu | Có sẵn ở đâu | Trạng thái |
|---|---|---|
| Tổng số dư theo loại tiền | `summary.byCurrency` (Spring) | chưa có metric |
| Tổng số dư theo loại ví | Python 6.1 (fact) | **đã có** |
| Tổng thu, tổng chi, dòng tiền ròng | cashflow | **đã có** (net từ 6.1) |
| Giao dịch lớn nhất | `largestExpense` | **đã có** (6.1) |
| Giao dịch nhỏ nhất, trung bình | `averageAmount` theo danh mục (Spring) | chưa có metric; chưa có giao dịch nhỏ nhất |
| Danh mục cao nhất, tỷ trọng | `byCategory.percentage` | thứ hạng có fact; `percentage` chưa có metric |
| So sánh ngày/tuần/tháng/quý/năm | comparison (2 kỳ), `byPeriod` | chỉ có tháng hoặc ngày; `groupBy=week/year` không được thực thi (`TransactionService.java:1078-1080`); `byPeriod` không có metric |
| Ngân sách đã dùng %, còn lại, vượt | get_budgets | còn lại/vượt có; `usedPercent` Advisor không publish; "vượt X đ" (số dương) bị chặn |
| Tiến độ mục tiêu, còn thiếu | current/target | verifier chấp nhận hiệu target − current nhưng không có fact "còn thiếu" |
| Dư nợ gốc/lãi/đã trả, khoản phải thu | debts summary | chỉ phần dư còn lại; `total_remaining` bỏ OVERDUE |
| Lịch sắp tới, quá hạn | schedules + debts calendar | không có số tiền; OVERDUE không bao giờ được gán |
| Thu chi và đóng góp quỹ nhóm | group sections | không có metric cho thiếu hụt hoặc số dư thành viên |
| Ví trẻ: số dư, hạn mức | ledger | số dư có; hạn mức không trả |
| Dùng hạn mức thẻ tín dụng | credit fields | không có |

**Python đã tính nhưng không tới Gemini/Verifier:**
- Advisor: `usedPercent`, `daysRemaining`, `averageRemainingPerDayVnd` (chỉ intent scenario).
- Hàm `budget_at_limit` không được gọi ở đâu (Phụ lục E).

**Tính trùng ở nhiều tầng:**
- Python tính lại `remaining`, `usedPercent`, `incomeExpenseGap` và tỷ lệ mục tiêu, dù Spring đã có.
- `percentageUsed` của Spring không được dùng, nên làm tròn có thể lệch với UI.

---

## 7. Nguyên nhân gọi lại tool hoặc tốn vòng Gemini

| # | Nguyên nhân | Bằng chứng | Ảnh hưởng |
|---|---|---|---|
| R1 | Catalog WRITE vẫn chứa READ đã preflight; cơ chế "đọc lặp thì bỏ catalog" loại trừ WRITE | `AA:4842-4850`, `AA:5446-5461` | `ALREADY_PROVIDED` lặp tới 6 vòng |
| R2 | Vòng `_continue_prepared_turn` không có cơ chế chặn đọc lặp (chỉ vòng chính có) | `AA:5304-5440` so với `AA:4768, 4850` | tương tự R1 khi lượt prepared còn bind catalog |
| R3 | Kết quả local không có draft vẫn chuyển cho Gemini kèm catalog | `AA:5520-5522`; log 1116 `295a4923…` | 2 call cho câu từ chối hoặc xã giao |
| R4 | Exchange mode bỏ `_route_guidance` và giới hạn vòng theo route; `preliminary` chỉ có tên slot | `AA:4380-4381, 4405` | model đọc thăm dò |
| R5 | Không preflight READ để chọn ID (categories cho giao dịch, budgets/schedules/accounts cho route update/nhóm) | Phụ lục D §2.2 | +1 vòng mỗi lượt |
| R6 | `get_transactions` không có tham số sắp xếp và phân trang ≤ 50 | `FinAiToolRegistry.java:22-37` | model lật trang (E063 Phase 6: 7 call) — 6.1 đã xử lý riêng câu "lớn nhất" |
| R7 | `ReadMemo` không cache khi có `accountId` | `RS:142-184` | đọc lại cùng ví |
| R8 | Vượt `PAYLOAD_LIMIT` 50 KB làm `data` thành `null` | `CV:180-183` | model có thể gọi lại với bộ lọc khác |
| R9 | Số đúng nhưng không có metric, bị verifier chặn và phải repair | mục 5–6 | +1 Gemini (repair) |
| R10 | Semantic Fallback đứng trước mọi câu không có rule | `AA:2827-2925` | +1 Gemini |

---

## 8. Điểm không đồng nhất giữa Spring, Python, Evidence và Verifier

1. **`totalAssets`:**
   - Spring chỉ cộng ví đang hoạt động, có tính vào tổng và số dư > 0 (`AccountRepository.java:81-85`, đã kiểm chéo).
   - Verifier chỉ chấp nhận tổng tất cả `balance` của các dòng, kể cả âm, ngừng hoạt động hay không tính vào tổng (`CV:910-915`).
   - Hệ quả: khi có thẻ tín dụng âm hoặc ví bị loại khỏi tổng, con số đúng của Spring bị chặn.

2. **`summary` của `get_transactions` sai khi có bộ lọc:**
   - Bỏ qua bộ lọc danh mục/loại/từ khóa/số tiền, tính cả giao dịch bị loại khỏi báo cáo.
   - Khi không có ngày, summary lấy tháng hiện tại trong khi danh sách lấy toàn thời gian (`TransactionService.java:1287-1318`).
   - Vẫn gửi cho Gemini.

3. **Hai nguồn trong một payload:** danh sách đọc từ `core.transactions`, còn `analysis` đọc từ view `personal_report_entries`, view này bỏ chuyển khoản/quỹ nhóm và thêm phần chia chi nhóm (`V74__personal_group_cost_projection.sql`).

4. **Phạm vi `get_spending_profile` khác overview:** dùng `amount` gốc chưa quy đổi, toàn thời gian, không loại giao dịch bị loại khỏi báo cáo.

5. **Dư nợ:**
   - `total_remaining` chỉ tính ACTIVE (`DebtService.java:566, 576`, đã kiểm chéo).
   - `total_count` = `countByTypeAndStatus(.., null)` với JPQL `d.status = :status`, nên luôn bằng 0 (`DebtService.java:570`, `DebtRepository.java:102-104`, đã kiểm chéo mã; chưa chạy).
   - `findDebtsToUpdateToOverdue` không được gọi ở đâu, nên trạng thái OVERDUE không bao giờ được gán (đã kiểm chéo).

6. **`BudgetSummaryResponse.trends` là stub** luôn trả 0%/STABLE (`BudgetService.java:917-930`, đã kiểm chéo), nhưng vẫn được gửi cho Gemini.

7. **Ngân sách:**
   - Ngân sách đã qua kỳ luôn hiện COMPLETED kể cả khi đã vượt, nên lọc `status=EXCEEDED` bỏ sót.
   - `year`/`month` lọc theo `startDate`, không theo phần giao kỳ.
   - Budget summary chỉ xét MONTHLY.
   - Advisor plan dùng `t.amount` VND, còn cashflow dùng `base_amount` mọi loại tiền.

8. **Cùng con số, adapter khác nhau:** `totalRemaining` kiểm chứng được qua `get_budgets summaryOnly` nhưng không kiểm chứng được qua `overview.budgets`.

9. **Evidence adapter:**
   - Thiếu `snapshot.cashflow.requested/comparison`.
   - Có đường chết: `summary.totalTarget` (goals), `summary.total_borrowing/lending/net_debt` (debts).

10. **Prompt và verifier mâu thuẫn:**
    - Prompt cấm tự trừ, nhưng verifier chấp nhận hiệu target − current và borrowing − lending.
    - Verifier chỉ kiểm con số có xuất hiện trong evidence, không kiểm nó thuộc mục tiêu, khoản nợ hay thành viên nào.
    - "N ví trẻ" được so với bất kỳ count nào của nhóm.

11. **Số âm:** chỉ kiểm chứng được ở dạng có dấu. Câu tự nhiên "vượt X đ" hoặc "chi vượt thu X đ" (X dương) bị chặn.

12. **Dữ liệu nhóm:**
    - ID người (`paidByUserId`, `fromUserId`/`toUserId`, `contributorUserId`, `beneficiaryUserId`, `ownerId`, `expenseId`, `debt_id`) không được alias, nên Gemini nhận UUID thô.
    - Tên người bị bỏ, nên Gemini không trả lời được "ai nợ ai" dù route guidance yêu cầu (`RS:36-38, 79-81`; `AA:2392-2395`).

13. **Quyền riêng tư ví trẻ:**
    - `get_group_finances section=child_wallets` cho **mọi thành viên** (kể cả trẻ) thấy mọi ví trẻ, kèm **ngày sinh** và số dư.
    - Không áp dụng privacy, bỏ qua phân trang (`ChildWalletService.java:188-200`, đã kiểm chéo).
    - `dateOfBirth` không có trong `NO_MODEL_FIELDS`, nên được gửi cho Gemini (đã kiểm chéo).
    - Tọa độ GPS của chi nhóm cũng được gửi cho Gemini.
    - Đây là phát hiện **ưu tiên cao về dữ liệu cá nhân**.

14. **Lỗi có thể làm hỏng cả lượt:**
    - `calculateNextPaymentDue` dùng `LocalDate.of(year, month, paymentDueDay)`, nên ném lỗi khi ngày đến hạn là 29–31 trong tháng ngắn (`AccountService.java:696`, đã kiểm chéo mã; chưa tái hiện bằng dữ liệu).
    - Receipt > 6144 ký tự gây 401.
    - Giao dịch còn sống trên ví đã xóa mềm gây 403.
    - Nhóm đã rời gây 403.
    - Mã lỗi nhóm không thống nhất (500 so với 403).

15. **Dữ liệu ví trẻ:**
    - Dòng giao dịch ví trẻ không có fact ngày/loại, vì key là `occurredDate`/`type` (`TR:319-329`); nội dung còn bị lặp 2 lần trong payload.
    - `get_child_wallet_info` luôn trả `hasChildWallet:false` cho phụ huynh, nhưng route WRITE của phụ huynh vẫn gọi tool này.

16. **Lọc `categoryName` của `get_financial_overview`** trả về sớm và lặng lẽ bỏ mọi section khác (`EXE:587-590`).

17. **Đóng góp quỹ:** tính cả khoản PENDING/REJECTED; hoàn ứng đã hủy vẫn còn `remainingAmount`.

18. **Lịch nợ:** sinh lịch cho khoản PAID_OFF/CANCELLED, trong khi verifier lịch từ chối mọi mục không ACTIVE, nên câu trả lời lịch có thể bị đánh UNVERIFIED (suy từ mã, chưa chạy).

---

## 9. Code nghi ngờ dư thừa

Chi tiết và bằng chứng ở Phụ lục E. **Không xóa gì.**

| Phân loại | Mục |
|---|---|
| **Chắc chắn không sử dụng** | `RS.budget_at_limit` (:590); `CV.parse_write_intent` (:482) và `WriteIntentDecision` (:477); `finai_intent_context.SEMANTIC_INTENTS` (:654). Grep toàn repo: chỉ có dòng định nghĩa (đã kiểm chéo). Thêm: 4 hàm chat cũ trong `frontend-web aiApi.ts:169-205`; `frontend-app aiChatApi.ts`; nhánh `unsupported_budget_scope`/`unsupported_advisor_feasibility` và `exchange.get("advisor")` trong `_publish_conversation` (`AA:5124-5179`), vì nhánh advisor luôn return/raise trước; các nhánh `advisor=True` của `numeric_text_error` (`CV:1044-1049, 1070-1104`) |
| **Có khả năng không còn sử dụng** | Chuỗi legacy `/api/chat` + `HTML_CHAT_UI` → `agent.py` → `tools.py` (13 tool đọc DB trực tiếp; trang HTML không gửi secret nên luôn 401); `FinAiLegacyController` (bản mobile cũ có thể còn gọi); `live_read_tool_selection.py`; 19 nhánh `exchange is None` và các renderer tất định (`verified_reply`, `render_read_metrics`, khoảng 550 dòng trong RS, `finai_planning.render_plan`, `_simple_read_fast_path`, …); cụm `render_blocks`/`validate_references`/`FactBlock` (chỉ test dùng); nhánh P4 song song và tắt memo (tắt theo cấu hình) |
| **Chưa đủ căn cứ** | Hậu tố "template ID" của `CONVERSATION_PROMPT` (`AA:4344-4349`): chỉ legacy dùng, có thể bị publish nguyên văn ở conversation mode, cần replay offline để xác nhận; trường `inputSchema`/`outputSchema`/`permission`/`timeout` của `FinAiToolDefinition` (chỉ contract test đọc); P0 trace |
| **Chắc chắn đang sử dụng** | Luồng conversation, Router, preflight, `finai_evidence`, `finai_typed_reply.collect_facts`, verifier CV, Final Authorization, `FinAiReadEvidence` (là nửa còn lại của hợp đồng `finai-evidence-v1`, bắt buộc giữ) |

**Lưu ý về test:**
- `run_action_chat` mặc định `conversation_enabled=False` (`AA:5496`), trong khi môi trường chạy mặc định là `true`.
- Chỉ 7 file test truyền `True` (đã kiểm chéo). Phần lớn test P1/P3/P4 vì vậy kiểm luồng legacy, không phải luồng production.

---

## 10. Đề xuất tối ưu theo mức ưu tiên

Chỉ là đề xuất, không triển khai. Thứ tự: An toàn/riêng tư → Đúng dữ liệu → Giảm call/token → Dọn dẹp.

| # | Đề xuất | Lợi ích | Chi phí | Rủi ro |
|---|---|---|---|---|
| P0-1 | Không gửi `dateOfBirth`, tọa độ GPS cho Gemini; áp privacy và quyền xem cho `child_wallets` trong nhóm | Bảo vệ dữ liệu trẻ em | Thấp | Thấp; cần quyết định sản phẩm về ai được xem ví trẻ |
| P0-2 | Sửa `calculateNextPaymentDue` cho ngày 29–31 | Tránh hỏng cả `get_accounts` | Rất thấp | Thấp |
| P0-3 | Sửa `total_count` (status NULL), `total_remaining` bỏ OVERDUE, gán OVERDUE định kỳ | Số nợ đúng | Thấp–TB | TB: ảnh hưởng màn hình nợ hiện có, cần test |
| P1-1 | Thống nhất ngữ nghĩa `totalAssets` giữa Spring và verifier (nhận số Spring làm metric) | Hết chặn nhầm tổng tài sản | Thấp | Thấp |
| P1-2 | `summary` của `get_transactions`: áp đúng bộ lọc, hoặc không gửi Gemini khi có lọc | Hết số sai ngữ cảnh | TB | Thấp |
| P1-3 | Giữ nhãn tháng `YYYY-MM` trong projection, thêm metric `byPeriod`; thực thi hoặc gỡ `groupBy=week/year` | Trả lời xu hướng theo tháng | Thấp | Thấp |
| P1-4 | Đưa các aggregate Spring đã tính vào Evidence kèm nhãn: `byCurrency`, `percentage`, `averageAmount`, `budgets.totalRemaining/percentageUsed`, nợ đã trả/lãi, thiếu hụt quỹ, số dư thành viên, hạn mức ví trẻ, `usedPercent` Advisor | Gemini nêu được số đúng, ít repair | TB (từng adapter, kèm đối soát như `netCashFlow` 6.1) | Thấp–TB: mỗi metric cần quy tắc đối soát |
| P1-5 | Alias ID người trong dữ liệu nhóm và cho phép nhãn tên thành viên (đã có quyền) | Trả lời "ai nợ ai" | TB | TB: quyền riêng tư giữa thành viên |
| P1-6 | Bỏ stub `trends` khỏi dữ liệu gửi Gemini | Tránh thông tin giả | Rất thấp | Thấp |
| P2-1 | Kết quả local không có draft (từ chối, xã giao, năng lực) trả thẳng hoặc chỉ diễn đạt **không kèm catalog** | −1 đến 2 call/lượt | Thấp | Thấp: chỉ đổi cách diễn đạt |
| P2-2 | Mở rộng cơ chế "đọc lặp thì bỏ catalog" cho WRITE và `_continue_prepared_turn`; bỏ khỏi catalog các READ đã preflight | −1 đến 5 vòng ở ca xấu | Thấp | TB: model vẫn cần đọc phạm vi khác |
| P2-3 | Preflight `get_categories` cho `transaction_write`, budgets/schedules/accounts cho các route chọn ID; trích slot local cho `account_write` | −1 call/lượt WRITE phổ biến | Thấp–TB | Thấp (cùng READ, cùng receipt) |
| P2-4 | Áp `min(route.max_model_rounds, cap)` và hướng dẫn route gọn ở exchange mode; đưa giá trị slot (alias) vào `preliminary` | Chặn trần ca xấu, ít đọc thăm dò | Thấp | Thấp–TB |
| P2-5 | Bật READ song song cho các READ độc lập của Advisor/plan (`FINAI_P4_PARALLEL_READ`, đã có cơ chế 2 luồng) | Giảm độ trễ tool | Thấp (cấu hình) | TB: tải backend, cần đo |
| P2-6 | Thêm sắp xếp theo số tiền cho `get_transactions` (top-N) | Bỏ phân trang cho câu xếp hạng | TB | Thấp |
| P3-1 | Test mặc định `conversation_enabled=True` (hoặc chạy cả hai chế độ) | Test phản ánh production | TB | Thấp |
| P3-2 | Dọn code "chắc chắn không sử dụng" sau khi chủ sản phẩm duyệt; giữ luồng legacy làm kill switch cho tới khi có quyết định | Giảm bảo trì | Thấp | Thấp |
| P3-3 | Đồng bộ phạm vi `get_spending_profile` với overview (base_amount, loại giao dịch bị loại khỏi báo cáo) | Nhất quán số liệu | TB | TB |

**Nguyên tắc áp dụng:**
- Không gửi toàn bộ lịch sử khi câu hỏi chỉ cần aggregate.
- Không tính một metric ở nhiều tầng khi đã có nguồn chính xác: ưu tiên metric Spring, Python chỉ đối soát.
- Không mở rộng quyền.

---

## 11. File, hàm, dòng làm bằng chứng

**Đã kiểm chéo trực tiếp trên source trong audit này:**

| Phát hiện | Bằng chứng |
|---|---|
| groupBy chỉ ngày/tháng | `backend/.../transaction/service/TransactionService.java:1074-1082` |
| Trends stub | `backend/.../budget/service/BudgetService.java:917-930` |
| Dư nợ chỉ ACTIVE | `backend/.../debt/service/DebtService.java:566, 576` |
| `total_count` dùng status null | `DebtService.java:570`, `DebtRepository.java:102-104` |
| OVERDUE không được gán | `DebtRepository.java:198` (khai báo, không có lời gọi) |
| `categoryName` trả về sớm | `FinAiToolExecutor.java:585-590` |
| `totalAssets` | `account/repository/AccountRepository.java:80-85` |
| Ngày đến hạn 29–31 | `account/service/AccountService.java:692-697` |
| Ví trẻ trong nhóm | `group/service/ChildWalletService.java:188-200`; `ChildWalletResponse.java:25` (`dateOfBirth`); `pfm-ai-service/finai_read_safety.py:35-38` (`NO_MODEL_FIELDS` không có `dateOfBirth`) |
| Hai chế độ projection | `finai_read_safety.py:59-76`; `finai_conversation.py:146`; `action_agent.py:4765` |
| Repeat guard chỉ ở vòng chính | `action_agent.py:4768, 4842-4850` so với `5304-5440` |
| Local result vẫn qua Gemini | `action_agent.py:5515-5522`; `action_agent.py:4203-4204`; log `pfm-ai-service` requestId `295a4923…` |
| READ song song mặc định tắt | `finai_planning.py:22, 167, 211`; `action_agent.py:3876-3884` |
| Code không dùng | grep `budget_at_limit`, `parse_write_intent`, `SEMANTIC_INTENTS` → 1 tham chiếu (định nghĩa) |
| Test mặc định legacy | `action_agent.py:5496`; 7 file test truyền `conversation_enabled=True` |

Toàn bộ trích dẫn path:line khác nằm trong Phụ lục A–E. Mục ghi "chưa xác minh" là suy ra từ mã, chưa chạy bằng dữ liệu thật hay Gemini.

**Hạn chế của audit:**
- Không chạy endpoint, không gọi Gemini, không đọc dữ liệu thật.
- Các nhận định về hành vi Gemini khi bị verifier chặn, ngưỡng receipt/payload, shape JSON thực tế của `Page` và lỗi phụ thuộc dữ liệu cần replay offline trên clone để xác nhận.

## 12. Báo cáo hồi quy Phase 6.1

- Ô "Op đúng" của Phase 6 trong `docs/FINAI_PHASE_6_1_FINAL_REPAIR_REPORT.md` (mục 5.2) trước đây để trống. Đã điền **40/44** từ `test-results/finai-phase6/final/nl-eval-summary.json`.
- Các mục hồi quy khác (5.1, 11) đã có số liệu từ trước.
- Đây là thay đổi duy nhất trong repo của đợt này.

---

## Phụ lục A – Audit READ tools (nhóm A): get_accounts, get_transactions, get_categories, get_child_wallet_info

Phạm vi: chỉ đọc mã nguồn (D:\DATN), `\d core.<table>` (schema-only) trên DB chính, `printenv` cho vài biến FINAI_* không bí mật. Không sửa file repo/DB/container, không gọi Gemini.
Ghi chú môi trường: backend chạy `mvn spring-boot:run` từ source bind-mount; Python container byte-identical với `D:/DATN/pfm-ai-service/*.py` (theo brief) ⇒ source = code đang chạy.
Biến chạy thật (container `pfm-ai-service`): `FINAI_MAX_TOOL_CALLS=8`, `FINAI_MAX_MODEL_ROUNDS=6`, `FINAI_TOOL_TIMEOUT_SECONDS=8`, `FINAI_GEMINI_CONVERSATION_ENABLED` không đặt ⇒ mặc định `true` (`pfm-ai-service/main.py:920`) ⇒ luồng "exchange"/`read_packet(..., complete=True)` là luồng đang dùng.

Viết tắt đường dẫn:
- `EXE` = `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java`
- `REG` = `.../finai/tool/FinAiToolRegistry.java`, `EVD` = `.../finai/tool/FinAiReadEvidence.java`, `LED` = `.../finai/tool/FinAiChildWalletLedger.java`
- `REFS` = `.../finai/security/FinAiReadResourceRefs.java`, `RCPT` = `.../finai/security/FinAiReadReceiptService.java`, `FA` = `.../finai/security/FinAiFinalAuthorization.java`, `CTL` = `.../finai/controller/FinAiInternalToolController.java`
- `AA` = `pfm-ai-service/action_agent.py`, `RS` = `finai_read_safety.py`, `EV` = `finai_evidence.py`, `TR` = `finai_typed_reply.py`, `CV` = `finai_conversation.py`

---

### 0. Pipeline chung (áp dụng cho cả 4 tool)

| Bước | Nội dung | Bằng chứng |
|---|---|---|
| Python gọi | `BackendToolClient._send_read` POST `/api/internal/v1/finai/tools/{name}` body `{contextToken, arguments}`; 401/403/404 ⇒ `ToolAccessError` (hủy cả lượt), 400 ⇒ `InvalidToolArguments`, ≥500 ⇒ `ToolExecutionError` | `AA:1885-1947` (1938-1943) |
| Spring admission | `tokens.verify` → `verifyReadScope` (scope token PERSONAL/CHILD_SELF phải khớp việc user có child wallet) → `verifyReadResource` → `executeRead` → verify lại token/scope/resource → `withReceipt` | `CTL:24-44`, `EXE:104-120` |
| Validate args | Spring chỉ kiểm tra tên tham số lạ / thiếu tham số bắt buộc; ràng buộc kiểu/giá trị nằm trong helper (`integer`, `decimal`, `enumValue`, `string`...) | `REG:359-368`, `EXE:1762-1814` |
| Envelope | `{status:"SUCCESS", tool, data, evidence:{version:"finai-evidence-v1", observedAt, profiles[...], (accountAggregateIds...), receipt}}` | `EXE:208-246`, `EVD:134`, `REFS:83-87` |
| Receipt | HMAC (khóa dẫn xuất từ `app.jwt.secret`), TTL 120s, gắn turn/principal/session/scope/tool, danh sách `ResourceRef`, digest của profiles; **giới hạn 6144 ký tự** (vượt ⇒ 401 `FINAI_CONTEXT_INVALID`) | `RCPT:24, 49-63, 65-85` |
| Memo/Evidence | `ReadMemo.call` cache theo `wire_key` (không cache khi có `accountId`), `EvidenceRegistry.ingest` tạo `EvidenceFacet` theo `ADAPTERS` | `RS:142-184`, `EV:146-175` |
| Projection | `aliases.mask` (UUID trong `RESOURCE_FIELDS` → `ref_xxxxxxxxxxxx`) rồi `tool_projection(complete=True)` | `CV:144-146`, `RS:59-119` |
| Gemini | Packet `{tool, filters, status, coverage[], data(projection), facts{ref:[label,value]}, projection-note}` trong `authorized_read_data` (lượt đầu) hoặc `ToolMessage` (vòng tool); tổng ngân sách **50.000 byte/lượt**, vượt ⇒ `status:"PAYLOAD_LIMIT", data:null, facts:{}` | `CV:144-185`, `CV:416-442`, `AA:5291-5301`, `AA:5398-5399` |
| Prompt | Cấm Gemini tự cộng/trừ/chia/tính tỷ trọng khi dữ liệu chưa có sẵn | `CV:40` |
| Verifier | `financial_text_error` → `numeric_text_error` (mọi số tiền/% phải thuộc tập `amounts/ratios` dựng từ facts + metrics), `wallet_scope_error`, `transaction_counts_supported`, `record_counts_supported`, kiểm khoảng ngày | `CV:676-713, 857-936, 1042-1118` |
| Deterministic reply | `verified_reply` (khi đi đường xác minh tất định) | `RS:872-1106` |
| Final Authorization | Spring verify từng receipt (HMAC, TTL, turn, principal, session, scope), khóa phiên, re-check từng `ResourceRef` còn tồn tại & thuộc quyền (SELECT ... FOR SHARE); không kiểm lại **giá trị** | `FA:33-55, 130-183` |

#### 0.1 Quy tắc `tool_projection(complete=True)` (quyết định cái gì tới Gemini)
- Bỏ key thuộc `NO_MODEL_FIELDS` = {evidence, receipt, analysis*, note, description, findings, message, error, email, fullName, phoneNumber, accountNumber, cardNumberLast4, instructions, prompt, creditor/debtor names} — *riêng `analysis` được GIỮ nếu là dict khi complete=True (`RS:36-38, 64-66`).
- Bỏ key khớp regex `token|secret|password|authorization|api.?key|hmac|receipt|provenance` ⇒ mọi `receipt*` field của giao dịch bị bỏ (`RS:67`).
- Chuỗi: key thuộc `LABEL_FIELDS`={name, category, categoryName, accountName, childName, title} → `safe_label` (≤100 ký tự, chỉ chữ/số và ` .,_-()/&–`, không URL/email/≥9 chữ số; sai ⇒ "Mục đã ẩn tên") (`RS:35, 49-56, 73-74`). Chuỗi khác chỉ giữ nếu là `ref_…`, ENUM viết hoa, UUID, hoặc ngày ISO `YYYY-MM-DD[T…]`; còn lại ⇒ `null` (`RS:33-34, 75`). Hệ quả: `displayBalance`, `displayAmount`, `icon`, `color`, `accountNumberMasked`, `logoUrl`, `transactionTime` ("08:30:00"), `period` dạng "2026-12"/"2026" ⇒ `null`.
- Số (int/float/bool) giữ nguyên; key bị giữ cả khi giá trị null (projection không xóa null) ⇒ tốn byte.
- Đo thực tế (script tạm trong scratchpad, dữ liệu tổng hợp): 1 dòng `TransactionResponse` sau projection ≈ **840 byte**, 1 dòng `AccountResponse` ≈ **423 byte** (ước tính, không phải dữ liệu thật).

#### 0.2 Ràng buộc số lượng chung
- Tối đa 8 READ/lượt (`AA:5367`, env), 6 vòng model (`AA:5332`), timeout tool 8s (`AA:1890`), tổng packet 50 KB/lượt (`CV:418`, `AA:5296`).
- Final Authorization: ≤18 receipt, header ≤110.000 ký tự, ≤200 parts (`FA:74, 132-139`).

---

### 1. get_accounts

#### 1.1 Mục đích & tham số
- Spring: "List wallets/accounts and balances owned by the authenticated user." Tham số: `includeInactive:boolean`, `accountType: enum{CASH,BANK_ACCOUNT,E_WALLET,DEBIT_CARD,CREDIT_CARD,INVESTMENT,CRYPTO}`, `summaryOnly:boolean`; không bắt buộc (`REG:38-41`).
- Python: `GetAccountsArgs` (extra=forbid): `includeInactive=False`, `accountType: Literal[...]|None`, `summaryOnly=False` (`AA:143-147`). Mô tả gửi Gemini: "Read the user's wallets, balances and total assets." (`AA:558`) — mô tả Spring không được gửi cho Gemini (declaration lấy từ Pydantic, `AA:1213-1218`).
- Khác biệt: (a) Python luôn gửi `includeInactive=false, summaryOnly=false` (model_dump giữ default) — tương đương Spring default; (b) mô tả Python hứa "total assets" nhưng ở chế độ danh sách `summary.totalAssets` **không phải metric** (xem 1.3); (c) `summaryOnly=true` + `accountType` ⇒ Spring personal **bỏ qua** `accountType`/`includeInactive` (`EXE:521`), nhưng child vẫn áp dụng (`EXE:524-531`); (d) Spring luôn lọc thêm `currencyCode="VND"` cho danh sách (`EXE:522`) — không có tham số, không ghi vào evidence filters (`EVD:35-37`).
- Đường tất định: câu hỏi không có từ khóa trạng thái ⇒ prepared read `GetAccountsArgs()` (`AA:761, 777-778`).

#### 1.2 Bảng / entity / repository / service
| Lớp | Đối tượng | Bằng chứng |
|---|---|---|
| Bảng | `core.accounts` (schema `\d`): cột thực tế gồm cả cột legacy `type`, `initial_balance money`, `current_balance money`, `statement_day`, `due_day`, `is_archived` — **không được entity ánh xạ** | `\d core.accounts` |
| Entity | `Account` (`@Table(name="accounts")`) | `modules/account/entity/Account.java:16-164` |
| Repository | `findByUserIdWithFilters` (userId, deleted_at null, includeInactive, accountType, currency; order displayOrder,name) | `AccountRepository.java:37-47` |
| | `calculateTotalAssets` (active, included, balance>0), `calculateTotalLiabilities` (SUM ABS balance<0), `calculateNetWorth` (SUM balance) — **không lọc currency, không lọc accountType** | `AccountRepository.java:81-85, 90-94, 99-102` |
| | `getSummaryByAccountType` (active, included), `getSummaryByCurrency` (active, **không** lọc included) | `AccountRepository.java:107-122` |
| | `findActiveAccountsByUserId` (cho `accountAggregateIds`) | `AccountRepository.java:60-62`, `EXE:214-220` |
| Service | `AccountService.getAccounts` | `AccountService.java:222-250` |
| | `AccountService.getAccountsSummary` (byType %, byCurrency, `netWorthTrend30Days` = **luôn rỗng** TODO) | `AccountService.java:404-462` |
| | `mapToResponse` (bank lookup N+1 qua `bankRepository.findById`, credit fields chỉ khi CREDIT_CARD) | `AccountService.java:621-685` |
| | `calculateNextPaymentDue`: `LocalDate.of(y, m, paymentDueDay)` — **ném DateTimeException** nếu ngày 29-31 không tồn tại trong tháng hiện tại ⇒ cả tool lỗi (chưa xác minh bằng dữ liệu thật) | `AccountService.java:692-703` |
| Child | User là trẻ ⇒ không đọc `accounts`, dựng 1 "tài khoản" ảo từ `child_wallets` (id = walletId, name "Ví bé "+childName, CASH, VND) | `EXE:524-540` |
| DTO | `AccountListResponse{accounts[], summary{totalAssets,totalLiabilities,netWorth,currencyCode}}`; `AccountSummaryResponse{summary, byType[], byCurrency[], netWorthTrend30Days[]}`; `AccountResponse` (NON_NULL) | `dto/response/AccountListResponse.java:16-33`, `AccountSummaryResponse.java:18-67`, `AccountResponse.java:52-126` |

#### 1.3 Bảng trường (chế độ danh sách `summaryOnly=false`, profile `accounts`)
Evidence: profile `accounts`, scope PRINCIPAL (child: CHILD_SELF + resourceId walletId), coverage EXHAUSTIVE, currency "VND", filters {accountType, includeInactive} (`EVD:35-37`). Adapter `("COLLECTION", ())` + ROWS `accounts` → metric `balance` từng dòng (`EV:20, 71, 251-253`).

| DB column | Spring trả (JSON path) | Python nhận | Python bỏ / cắt (lý do) | Gửi Gemini | Evidence (metric path) | Verifier kiểm được | Ghi chú |
|---|---|---|---|---|---|---|---|
| id | `data.accounts[i].id` | có | mask → `ref_…` (`RS:79-104`) | `ref_…` | không (dùng làm row identity `TR:309-311`) | gián tiếp qua receipt ACCOUNT | ref dùng lại được cho WRITE |
| name | `accounts[i].name` | có | `safe_label` (emoji/ký tự lạ ⇒ "Mục đã ẩn tên") | có | không phải metric; fact `r{i}.name` "Tên" (`TR:319-329`) | `wallet_scope_error` khớp tên ví ↔ số dư (`CV:716-753`) | tên <4 ký tự không được kiểm (`CV:727`) |
| account_type | `accounts[i].accountType` | có | không | có (ENUM) | không | gián tiếp: subtotal theo loại (`TR:219-239`) | fact subtotal chỉ khi ≥2 loại, 1 currency, mọi dòng hợp lệ |
| currency_code | `accounts[i].currencyCode` | có | không | có | dùng làm currency cho metric `balance` (`EV:252`) | `numeric_evidence` chỉ nhận currency VND (`CV:885-889`) | danh sách đã bị lọc VND ở Spring |
| balance | `accounts[i].balance` | có | không | có | **`balance` (row=i, MONEY)** | có: từng số dư + **tổng mọi dòng** (`CV:910-915`) + subtotal theo loại (facts) | tổng dòng gồm cả ví inactive/excluded/âm ⇒ có thể ≠ `summary.totalAssets` |
| (tính) displayBalance | `accounts[i].displayBalance` | có | → null (chuỗi không typed) | null | – | – | lãng phí byte |
| bank_id → banks | `accounts[i].bank{id,name,logoUrl}` | có | id→ref, name safe_label, logoUrl→null (URL bị PRIVATE) | id/name | không | không | tên ngân hàng tới Gemini nhưng không phải fact |
| account_number_masked | `accountNumberMasked` | có | → null (không typed) | không | – | – | |
| account_number | **không trả** (mapToResponse không map) | – | – | – | – | – | |
| phone_number | `phoneNumber` | có | NO_MODEL_FIELDS | không | – | – | |
| card_number_last4 | `cardNumberLast4` | có | NO_MODEL_FIELDS | không | – | – | |
| credit_limit | `creditLimit` (chỉ CREDIT_CARD) | có | không | có | **không** | **không** ⇒ Gemini nêu sẽ bị `unsupported_financial_value` | |
| (tính) creditUsed / creditAvailable / utilizationPercentage | `creditUsed`, `creditAvailable`, `utilizationPercentage` | có | không | có | không | không (số % không nằm trong `ratios`) | creditUsed = abs(balance) kể cả số dư dương (`Account.java:142-147`) |
| billing_cycle_day, payment_due_day | `billingCycleDay`, `paymentDueDay` | có | không | có (int) | không | không | |
| (tính) nextPaymentDue | `nextPaymentDue` | có | không (ISO date) | có | không | không | xem bug `LocalDate.of` |
| icon, color | `icon`, `color` | có | → null | null | – | – | |
| description | `description` | có | NO_MODEL_FIELDS | không | – | – | |
| display_order | `displayOrder` | có | không | có | không | không | |
| is_included_in_total | `isIncludedInTotal` | có | không | có | không | dùng để loại dòng khỏi subtotal (`TR:226`) | **không** dùng trong tổng `numeric_evidence` |
| is_active | `isActive` | có | không | có | không | như trên | |
| is_synced, last_synced_at, sync_seq | `isSynced`, `lastSyncedAt`, `syncSeq` | có | giữ | có | không | không | metadata đồng bộ, không giá trị nghiệp vụ cho Gemini |
| (stats) | `stats` — **không bao giờ có** (includeStats=false) | – | – | – | – | – | `getAccountStatistics` tồn tại nhưng FinAI không dùng (`AccountService.java:668-681`) |
| (tổng) | `data.summary.totalAssets` | có | không | có | **không** (adapter `accounts` không có path) | chỉ "lọt" nếu trùng tổng dòng | **không lọc theo accountType/includeInactive/currency** |
| (tổng) | `summary.totalLiabilities`, `summary.netWorth` | có | không | có | không | không | |
| technical: created_at, updated_at, version, deleted_at, user_id, legacy cols | `createdAt`, `updatedAt`, `version` (deleted_at/user_id không trả) | có | giữ | có | không | không | tốn byte |

#### 1.3b Chế độ `summaryOnly=true` (profile `assets`, AGGREGATE)
| Spring path | Gửi Gemini | Evidence metric | Verifier | Ghi chú |
|---|---|---|---|---|
| `summary.totalAssets` | có | **`summary.totalAssets`** (`EV:20`) | có; fact "Tổng tài sản" (`TR:70`) | chỉ dương, active, included, mọi currency |
| `summary.totalLiabilities`, `summary.netWorth`, `summary.currencyCode` | có | không | không | |
| `byType[].{accountType,count,totalBalance,percentage}` | có | không | không (số tiền/% bị từ chối) | percentage = total/netWorth (có thể >100% hoặc âm khi có nợ thẻ) (`AccountService.java:427-430`) |
| `byCurrency[].{currencyCode,totalBalance,totalBalanceInBase,accountCount}` | có | không | không | `totalBalanceInBase` = totalBalance (TODO chuyển đổi) (`AccountService.java:448`); không lọc `isIncludedInTotal` |
| `netWorthTrend30Days` | `[]` | – | – | luôn rỗng (`AccountService.java:452-454`) |

#### 1.4 Dữ liệu hữu ích bị lãng phí
- `summary.totalAssets/totalLiabilities/netWorth` ở chế độ danh sách: tới Gemini nhưng không phải metric ⇒ không thể trích dẫn an toàn (`EV:20`, `CV:857-936`).
- Toàn bộ `byType`, `byCurrency`, `netWorth`, `totalLiabilities` ở chế độ summary.
- Thông tin thẻ tín dụng (hạn mức, đã dùng, còn lại, % sử dụng, ngày đến hạn) — tới Gemini nhưng không kiểm chứng được.
- `getAccountStatistics` (tổng thu/chi, số giao dịch, giao dịch lớn nhất theo ví, ngày đầu/cuối) có sẵn trong repo nhưng không được dùng (`AccountService.java:668-681`).
- Cột legacy `initial_balance`, `statement_day`, `due_day`, `is_archived` trong DB không được entity map (`\d core.accounts`) — không rõ còn dữ liệu (chưa xác minh).
- Ví không phải VND bị lọc khỏi danh sách nhưng vẫn cộng vào `summary` ⇒ Gemini thấy tổng không khớp danh sách.

#### 1.5 Phép tính Gemini phải tự làm (bị prompt cấm, `CV:40`)
- Tổng số dư theo loại ví khi chỉ có 1 loại hoặc có dòng inactive/excluded (subtotal chỉ khi đủ điều kiện, `TR:219-239`).
- Tổng tài sản/nợ/tài sản ròng ở chế độ danh sách (giá trị có sẵn nhưng không là metric).
- Chênh lệch giữa 2 ví, % mỗi ví trên tổng, xếp hạng ví theo số dư (không có fact rank/share).
- Hạn mức tín dụng còn lại / % sử dụng — có trong data nhưng không verifiable.
- Verifier chỉ chấp nhận thêm: tổng tất cả `balance` các dòng (`CV:910-915`).

#### 1.6 Trùng lặp với tool khác
- `get_financial_overview(sections=[accounts])` gọi lại `readAccounts(summaryOnly=true)` ⇒ cùng `assets` dữ liệu, profile `accounts` AGGREGATE với metric `summary.totalAssets` (`EXE:617`, `EV:31`).
- Child: `get_child_wallet_info` (balance), `get_spending_profile`/`get_financial_overview` (child cashflow) cùng nguồn `child_wallets`.
- `get_group_finances(section=child_wallets)` (số dư ví trẻ trong nhóm, phía phụ huynh).

#### 1.7 Giới hạn phân trang/lọc/kỳ
- Không phân trang: trả toàn bộ ví (EXHAUSTIVE) (`EVD:35-36`). Không có kỳ (số dư hiện tại; không có số dư lịch sử — `calculateBalanceAtDate` tồn tại nhưng không dùng, `AccountService.java:705-720`).
- Lọc ngầm `currencyCode=VND` (`EXE:522`). `includeInactive` mặc định false.
- Kích thước: ~423 byte/ví sau projection ⇒ an toàn trong 50 KB với số ví thông thường.
- Lấy đủ trong 1 lần gọi: có (danh sách VND); không cho tổng theo ví ngoại tệ.

#### 1.8 Ủy quyền
- Scope: `verifyReadScope` (`EXE:104-108`); dữ liệu luôn lọc `userId` của capability (`AccountRepository.java:37-47`).
- Receipt (PERSONAL): ACCOUNT refs = `accountAggregateIds` (ví active & included, `EXE:214-220`) ∪ id các dòng trả về (`REFS:67-73`). Child: CHILD_WALLET ref từ profile CHILD_SELF (`REFS:30`).
- Final Authorization: ACCOUNT ⇒ `SELECT id FROM core.accounts WHERE id=? AND user_id=? AND deleted_at IS NULL FOR SHARE` (`FA:156-157`); CHILD_WALLET ⇒ `child_wallets.user_id=principal` (`FA:166-167`). Không kiểm `is_active`, không kiểm giá trị số dư có đổi hay không.
- Chọn `accountId` trong WRITE: `canViewChoice` chấp nhận ACCOUNT hoặc CHILD_WALLET (`FA:194-195`).

---

### 2. get_transactions

#### 2.1 Mục đích & tham số
- Spring: "List the authenticated user's transactions with bounded filters." Tham số: `fromDate,toDate (date)`, `accountId,categoryId (uuid)`, `transactionType {INCOME,EXPENSE,TRANSFER}`, `minAmount,maxAmount (≥0)`, `search (≤200)`, `timezone (≤64)`, `page (≥1)`, `pageSize (1..50)` (`REG:22-37`). Executor: page 1..100000, pageSize mặc định 20, tối đa 50 (`EXE:488-489`).
- Python: `GetTransactionsArgs` — cùng tên trường; `accountId/categoryId: str` (không format uuid trong schema; chuyển qua `aliases.resolve(validate_uuid=True)`), `page ge=1` **không có max**, `pageSize` 1..50, mặc định page=1,pageSize=20 luôn được gửi (`AA:128-140`, `AA:5377-5380`). Mô tả Gemini: "List raw transactions… Use get_financial_overview, not this tool, for totals" (`AA:553-557`).
- Xử lý thêm phía Python: `_bound_read_args` thêm `minAmount/maxAmount` từ câu hỏi (`AA:5248-5252`); `_apply_authoritative_filters` ghi đè kỳ theo câu hỏi, mặc định **tháng hiện tại** nếu câu có "chi tiêu/danh mục/…" mà thiếu ngày, ép `transactionType=EXPENSE` cho câu hỏi chi, cap pageSize 50 (`AA:1132-1140`, `AA:753-755`); kế thừa kỳ từ focus (`AA:5385-5393`). `_largest_expense_lookup` dùng `minAmount=largestExpense.amount, pageSize=5` (`AA:786-797`).
- Khác biệt/hậu quả:
  - `timezone` chỉ có tác dụng cho child (`EXE:495`); personal bỏ qua.
  - Không có tham số sắp xếp: luôn `occurred_date DESC, occurred_at DESC, created_at DESC` (`TransactionFilter.java:48-52`, `TransactionService.java:1251-1263`) ⇒ không thể lấy "top N theo số tiền".
  - `minAmount > maxAmount` không bị từ chối (chưa có kiểm tra trong `EXE:481-491`).
  - Chỉ `fromDate` hoặc chỉ `toDate` được chấp nhận (personal) nhưng evidence khi đó **không có period và không ghi fromDate/toDate vào filters** (`EVD:49-52, 164-166`) ⇒ facet trông như không giới hạn ngày.

#### 2.2 Bảng / entity / repository / service
| Lớp | Đối tượng | Bằng chứng |
|---|---|---|
| Bảng | `core.transactions` (+ `core.accounts`, `core.categories` để làm giàu) | `\d core.transactions`, `Transaction.java:17-148` |
| View (analysis) | `core.personal_report_entries`: giao dịch INCOME/EXPENSE không xóa, không `is_excluded_from_report`, loại góp quỹ nhóm/quyết toán/hoàn quỹ/chi nhóm; UNION phần chia `group_expense_splits` (MEMBER_SPLIT); amount = `base_amount` | `db/migration/V74__personal_group_cost_projection.sql:2-21` |
| Repo danh sách | `findWithFilters` (JPQL, có bộ lọc) hoặc `findByUserId` (không lọc) | `TransactionRepository.java:107-131, 88-89` |
| Repo summary danh sách | `getSummary` (SUM base_amount theo type, COUNT; lọc user, accountId **hoặc toAccountId**, ngày, isExcluded=null) | `TransactionRepository.java:150-165` |
| Repo analysis | `getRecognizedSummary`, `getRecognizedCategories`, `getRecognizedPeriods`, `getLargestRecognizedCost` trên view | `TransactionRepository.java:22-33, 61-77` |
| Service | `TransactionService.listTransactions` (làm giàu account/category theo batch) | `TransactionService.java:217-301` |
| | `calculateSummary`: **chỉ dùng fromDate/toDate/accountId**; mặc định ngày = đầu tháng hiện tại..hôm nay | `TransactionService.java:1287-1318` |
| | `getTransactionSummary(userId, from, to, "day", accountId)` — chỉ gọi khi có cả 2 ngày và KHÔNG có categoryId/type/min/max/search | `EXE:507-513`, `TransactionService.java:951-1103` |
| Mapper | `TransactionMapper.toResponse`; `location` luôn null (`parseLocation` return null) | `TransactionMapper.java:40-101, 135-143` |
| Child | Đọc `core.child_spend_requests` APPROVED (LEFT JOIN categories), phân loại theo tiền tố mô tả `[INCOME_*]`, `[GOAL_DEPOSIT]`…; phân trang trong bộ nhớ; kỳ mặc định 30 ngày; tối đa 3660 ngày | `EXE:494-505, 543-546`, `LED:19-127`, `ChildSpendRequestRepository.java:38-53` |

#### 2.3 Bảng trường (personal, `data.transactions[i]` hoặc `data.transactions.transactions[i]` khi có analysis)
Evidence: profile `transactions`, coverage PAGE, scope PRINCIPAL hoặc `OWNED_ACCOUNT`(resourceId=accountId) khi có accountId, root `"transactions"` khi envelope bọc analysis, period = {fromDate,toDate} nếu đủ 2 ngày, filters = {accountId, categoryId, transactionType, minAmount, maxAmount, search, page, pageSize} (`EVD:21-22, 46-53`). Adapter `("COLLECTION", ())`, ROWS `transactions` field `amount`; `totalElements` ← `pagination.totalItems` (`EV:19, 70, 216-221`).

| DB column | Spring trả (JSON path) | Python nhận | Python bỏ / cắt | Gửi Gemini | Evidence metric | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| id | `…transactions[i].id` | có | → ref | ref | row identity | – | |
| type | `transactionType` | có | – | có | không | `transaction_page` kiểm loại khớp filter (`RS:684-695`); fact "Loại giao dịch" (`TR:319-329`) | |
| account_id (+accounts.name, icon) | `accountId`, `accountName`, `accountIcon` | có | accountId→ref; accountName safe_label; icon→null | id/name | không | fact "Ví"; receipt ACCOUNT ref (`REFS:74-80`) | |
| to_account_id (+name) | `toAccountId`, `toAccountName` | có | ref / **`toAccountName` không thuộc LABEL_FIELDS ⇒ chuỗi tự do ⇒ null** | id có, tên **không** | không | receipt ACCOUNT ref | Gemini không biết tên ví đích của chuyển khoản |
| category_id (+categories.name, icon, color) | `category{id,name,parentCategory(null),icon,color}` | có | id→ref, name safe_label (key "name"), icon/color→null | id/name | không | fact "Danh mục" (`TR:319`) | `parentCategory` luôn null (`TransactionService.java:1331-1341`) |
| amount | `amount` | có | – | có | **`amount` (row)** | có (từng dòng) | tổng trang **không** được phép |
| currency_code | `currencyCode` | có | – | có | currency của row metric | chỉ VND được tính (`CV:885-889`) | |
| (tính) | `displayAmount` | có | → null | null | – | – | |
| base_amount | `baseAmount` | có | – | có | không | không | |
| fee_amount | `feeAmount` | có | – | có | không | không | phí chuyển khoản không kiểm chứng được |
| base_fee, exchange_rate, is_rate_estimated | **không trả** | – | – | – | – | – | |
| to_amount | `toAmount` | có | – | có | không | không | `toCurrencyCode` luôn null (TODO) |
| description_raw | `description` | có | **NO_MODEL_FIELDS** | **không** | – | – | Gemini không biết giao dịch là gì (chỉ biết danh mục) |
| note | `note` | có | NO_MODEL_FIELDS | không | – | – | `search` vẫn lọc theo description/note |
| occurred_date | `transactionDate` | có | – | có | không | `transaction_page` kiểm trong kỳ; fact "Ngày giao dịch" | |
| occurred_at | `transactionTime` (LocalTime), `occurredAt` (Instant) | có | transactionTime → **null** (không typed); occurredAt giữ | occurredAt | không | không | giờ tính theo `ZoneId.systemDefault()` của JVM (`TransactionMapper.java:53-54`) |
| location (jsonb) | `location` | luôn `null` | – | null | – | – | `parseLocation` không parse (`TransactionMapper.java:135-143`) |
| category_status | `categoryStatus` | có | – | có (ENUM) | không | không | |
| ai_confidence | `confidenceScore` | có | – | có | không | không | |
| (ai) | `aiSuggestion` | null (TODO) | – | null | – | – | |
| balance_before / balance_after | `balanceBefore`, `balanceAfter` | có | – | có | không | không | số dư sau giao dịch không kiểm chứng được |
| receipt_id, receipt_url, uploaded_receipt_path | `receiptId`, `receiptUrl`(signed), `receiptThumbnailUrl`, `receiptImageStatus`, `hasAttachments` | có | receipt* bị regex `receipt` loại; `hasAttachments` giữ | chỉ hasAttachments | – | – | URL ký không tới Gemini (tốt) |
| (recurring) | `isRecurring=false`, `recurringTemplateId=null` (TODO) | có | – | có (giá trị giả) | – | – | luôn false dù có lịch định kỳ |
| is_excluded_from_report | `isExcludedFromReport` | có | – | có | không | không | |
| source, category_source, external_id, client_uuid | **không trả** | – | – | – | – | – | nguồn giao dịch (MANUAL/OCR/...) không có |
| sync_seq, created_at, updated_at, version | `syncSeq`, `createdAt`, `updatedAt`, `version` | có | giữ | có | không | không | technical |
| technical: user_id, deleted_at | không trả | – | – | – | – | – | |
| (tổng danh sách) | `…summary{totalIncome,totalExpense,netCashFlow,transactionCount}` | có | – | có | **không** | không | **sai ngữ nghĩa khi có filter**: bỏ qua category/type/min/max/search, dùng base_amount, gồm cả giao dịch excluded, accountId khớp cả toAccount; khi không có ngày ⇒ tổng của **tháng hiện tại** trong khi danh sách là toàn thời gian (`TransactionService.java:1287-1318`, `TransactionRepository.java:150-165`) |
| (phân trang) | `pagination{page,pageSize,totalItems,totalPages,hasNext,hasPrevious}` | có | – | có | `totalElements` ← `pagination.totalItems` (COUNT) | fact "Số giao dịch" (`TR:162-166`); `record_counts_supported` (`CV:796-841`) | |

##### 2.3b `analysis` (TransactionSummaryResponse) — chỉ khi có cả 2 ngày và không có filter ngoài accountId
| Spring path | Gửi Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|
| `analysis.period{from,to,groupBy}` | có | không | không | |
| `analysis.summary.totalIncome/totalExpense/netCashFlow/walletCashIn/walletCashOut/walletNetCashFlow/averageDailyExpense/transactionCount/incomeCount/expenseCount` | **có** (`analysis` được giữ khi complete=True, `RS:66`) | **không** (profile `transactions` không có path; chỉ `cashflow` của overview mới có, `EV:19, 23-25`) | **không** ⇒ Gemini trích dẫn sẽ bị `unsupported_financial_value` trừ khi trùng số khác | nguồn `personal_report_entries` ≠ nguồn danh sách `transactions` |
| `analysis.summary.largestExpense{amount,description,date}` | amount/date (description bị bỏ) | không | không | |
| `analysis.summary.mostFrequentCategory{id,name,count,totalAmount}` | có | không | không | thực chất là "max theo count" |
| `analysis.byCategory[]{categoryId,categoryName,totalAmount,percentage,transactionCount,averageAmount}` | có | không | không | percentage đã tính sẵn nhưng không kiểm chứng được |
| `analysis.byPeriod[]{date,income,expense,net,transactionCount}` (theo ngày) | có | không | không | 1 năm ⇒ ~366 dòng ⇒ rủi ro PAYLOAD_LIMIT |
| `analysis.currencyCode` | có | – | – | hard-code "VND" |

##### 2.3c Child (`source:"CHILD_WALLET"`)
`data = {source, period, transactions{content,totalElements,page,pageSize}, content, totalElements, analysis{summary, byCategory}}` (`EXE:500-504`). Evidence scope CHILD_SELF, root "transactions", currency = `child.currency`, filters gồm `timezone` (`EVD:46-53`).

| Nguồn | JSON path | Gửi Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|
| child_spend_requests.id | `content[i].id` | ref | identity | – | dữ liệu **lặp 2 lần** (`content` + `transactions.content`) ⇒ tốn gấp đôi byte |
| amount | `content[i].amount` | có | `amount` (row) | có | |
| category_id / categories.name | `categoryId`, `categoryName` | ref / safe_label | không | subject của fact | "Chưa phân loại" khi null (`LED:47`) |
| description (đã bỏ tiền tố) | `description` | **không** (NO_MODEL_FIELDS) | – | – | nhưng đường tất định `_child_wallet_read_answer` **có** hiển thị mô tả (qua safe_label) (`AA:2257-2264`) |
| (suy ra) type, transferKind | `type`, `transferKind` | có | không | `transaction_page` dùng `type` | fact "Loại giao dịch"/"Ngày" **không** sinh vì key là `type`/`occurredDate` (TR chỉ đọc `transactionType`/`transactionDate`, `TR:319-329`) |
| COALESCE(responded_at, created_at) | `occurredDate` | có | không | `transaction_page` dùng | |
| notes, image_key, response_notes, rejection_reason, transaction_id, receipt_id, responded_by_user_id | không trả | – | – | – | |
| (tổng) | `analysis.summary{totalIncome,totalExpense,netCashFlow,totalGoalDeposits,totalOtherDeposits,totalWalletOutflow,walletOutflowCount,transactionCount,expenseCount}` | có | **không** (chỉ `childProfile`/`cashflow` mới có) | không | khác personal: tôn trọng mọi filter (`LED:51, 64`) |
| (tổng) | `analysis.byCategory[]{categoryName,totalAmount}` | có | không | không | không có categoryId/percentage/count |

#### 2.4 Dữ liệu hữu ích bị lãng phí
- `description_raw`/`note` (nội dung giao dịch) — bị chặn có chủ ý (privacy/injection), làm Gemini không trả lời được "mua gì/ở đâu".
- Toàn bộ `analysis` (personal & child) và `summary` danh sách: tới Gemini nhưng không phải evidence ⇒ vừa tốn byte, vừa "mồi" Gemini viết số sẽ bị verifier chặn.
- `toAccountName` (bị projection xóa), `transactionTime` (bị xóa), `feeAmount`, `balanceAfter`, `baseAmount` (tới Gemini, không kiểm chứng).
- `source` (MANUAL/OCR/…), `category_source`, `exchange_rate` không được trả.
- Category `parentCategory` luôn null; `isRecurring` luôn false.

#### 2.5 Phép tính Gemini phải tự làm
- Tổng/trung bình/đếm theo bộ lọc (category/type/search/min/max): không có summary đúng ngữ nghĩa; `summary` danh sách sai filter; analysis chỉ có khi không lọc. Tổng các dòng trong trang **không** nằm trong tập `amounts` (`CV:857-936`) ⇒ bị chặn.
- Xếp hạng giao dịch lớn nhất (không sort theo amount; phải duyệt nhiều trang).
- Chênh lệch giữa 2 giao dịch, % một giao dịch trên tổng, trung bình mỗi giao dịch.
- Gom theo ví / theo ngày khi có filter.
- Số giao dịch theo loại ở trang hiện tại (chỉ `totalElements` toàn tập, và `record_counts_supported` cho phép số dòng trang khi có cụm "gần đây/trên trang", `CV:819-838`).

#### 2.6 Trùng lặp
- `get_financial_overview` (cashflow) gọi cùng `getTransactionSummary` (có groupBy, comparison, metrics đầy đủ) (`EXE:604-610`) ⇒ phần `analysis` của get_transactions là bản sao không được công nhận.
- `get_spending_profile` (child) / `get_financial_overview` (child) dùng cùng `FinAiChildWalletLedger.read`.
- `get_budgets` (đã chi theo danh mục), `get_categories` (tên/ID danh mục).

#### 2.7 Giới hạn
- pageSize ≤50 (mặc định 20), page ≤100000 (Spring) (`EXE:488-489`); `getLimit()=min(pageSize,100)` (`TransactionFilter.java:62-64`).
- Personal: **không giới hạn độ dài kỳ**; không ngày ⇒ toàn thời gian. Child: mặc định 30 ngày, tối đa 3660 ngày (`EXE:496-498, 543-546`).
- Kích thước: ~840 byte/dòng (ước tính) ⇒ pageSize 50 ≈ 42 KB + analysis ⇒ dễ chạm `PAYLOAD_LIMIT` 50 KB/lượt (`CV:181-184`), nhất là khi đã có packet khác trong lượt. Child còn gấp đôi do lặp `content`.
- Toàn bộ dữ liệu trong 1 lần gọi: không (tối đa 50 dòng); tối đa 8 READ/lượt ⇒ thực tế bị chặn bởi 50 KB trước.
- Memo không cache khi có `accountId` (`RS:165`).

#### 2.8 Ủy quyền
- Personal `accountId`: `verifyReadResource` → `ownedAccount` (`EXE:114-119, 1754-1756`) trước và sau khi đọc (`CTL:35, 39`). `categoryId` **không** kiểm sở hữu nhưng truy vấn luôn lọc `userId` nên không rò rỉ (`TransactionRepository.java:107-118`).
- Child: `accountId` không kiểm (ledger chỉ khớp walletId, khác ⇒ rỗng) (`LED:118-119`).
- Receipt PERSONAL: ACCOUNT refs cho `accountId`/`toAccountId` mọi dòng (`REFS:74-80`) + ACCOUNT ref của profile `OWNED_ACCOUNT` (`REFS:28`). **Không** có CATEGORY ref cho danh mục của dòng. Child: CHILD_WALLET ref.
- Final Authorization kiểm lại các ref đó còn tồn tại/thuộc user (`FA:146-183`); không kiểm giao dịch (không có ResourceKind TRANSACTION, `RCPT:29`).

---

### 3. get_categories

#### 3.1 Mục đích & tham số
- Spring: "Read selectable income or expense categories visible to this user." `kind` bắt buộc ∈ {INCOME, EXPENSE} (`REG:15-16`).
- Python: `GetCategoriesArgs(kind: Literal["INCOME","EXPENSE"])` bắt buộc (`AA:232-234`). Mô tả Gemini: "Read owned or system categories by income/expense kind. Use IDs from this list even when transaction history is empty." (`AA:551`). Khớp nhau.
- Route dùng: đếm/danh bạ danh mục (`AA:1592-1611`), làm helper cho WRITE (`AA:1737, 1824, 1838`).

#### 3.2 Bảng / repo
- `core.categories` (`\d core.categories`), entity `Category` (`modules/category/entity/Category.java:14-81`).
- `CategoryRepository.findByUserIdOrSystemAndKind`: `deleted_at IS NULL AND (user_id=:userId OR is_system) AND kind=:kind ORDER BY display_order, name` (`CategoryRepository.java:42-46`).
- Executor dựng trực tiếp `Map.of("id", …, "name", …)` — không qua Service/DTO (`EXE:190-192`).
- Hệ thống seed: 6 INCOME + 11 EXPENSE gốc (`V4__insert_system_categories.sql`), +`Thu nợ` (V27), +1 INCOME (V53), V57 gộp trùng.

#### 3.3 Bảng trường
Evidence: profile `categories`, scope PRINCIPAL (kể cả child — `personal` scope cứng, `EVD:30-31`), coverage EXHAUSTIVE, filters {kind}. Adapter `("COLLECTION", ())`, ROWS `((),())` (không metric) (`EV:11, 69`).

| DB column | Spring trả | Python nhận | Bỏ/cắt | Gửi Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| id | `data[i].id` | có | → ref | ref | row identity | receipt CATEGORY | dùng cho WRITE `categoryId` |
| name | `data[i].name` | có | safe_label (VD tên có "!" hoặc emoji ⇒ "Mục đã ẩn tên") | có | không | fact `r{i}.name` "Tên"; `recordCount` "Số danh mục chi/thu" (`TR:199-205`); `record_counts_supported` cho "N danh mục" (`CV:785-841`) | |
| kind | không trả (ngầm = filter) | – | – | qua `filters` | filter `kind` | nhãn đếm | |
| parent_id | **không trả** | – | – | – | – | – | mất cấu trúc cha/con |
| code | không trả | – | – | – | – | – | |
| icon, color | không trả | – | – | – | – | – | |
| is_system | không trả | – | – | – | – | – | không phân biệt danh mục hệ thống vs tự tạo |
| is_essential | **không trả** | – | – | – | – | – | hữu ích cho 50/30/20 (thiết yếu vs mong muốn) |
| default_budget_ratio | **không trả** | – | – | – | – | – | hữu ích cho gợi ý ngân sách |
| display_order | không trả (đã dùng để sắp xếp) | – | – | – | – | – | |
| technical: user_id, sync_seq, created_at, updated_at, deleted_at, version | không trả | – | – | – | – | – | |

#### 3.4 Lãng phí
`parent_id`, `is_system`, `is_essential`, `default_budget_ratio`, `icon` có trong DB nhưng không bao giờ ra khỏi Spring. Không có số liệu sử dụng (số giao dịch/chi theo danh mục).

#### 3.5 Phép tính Gemini phải tự làm
Không có số tiền; chỉ đếm (đã có `recordCount`). Câu hỏi "danh mục nào thiết yếu / tỷ lệ ngân sách mặc định" không trả lời được.

#### 3.6 Trùng lặp
- `get_financial_overview(categoryName)` và `get_budgets(categoryName)` tự phân giải tên danh mục phía Spring.
- `get_transactions` trả `category{id,name}` của từng dòng; analysis/byCategory có `categoryName`.

#### 3.7 Giới hạn
- Không phân trang, trả toàn bộ theo kind (EXHAUSTIVE).
- **Rủi ro receipt**: mỗi danh mục thêm 1 CATEGORY ref vào receipt (`REFS:44-46`); receipt bị giới hạn 6144 ký tự (`RCPT:24, 57`). Ước tính ~55 byte JSON/ref, base64 ×4/3 ⇒ khoảng >70 danh mục cùng kind sẽ làm `issue` ném 401 ⇒ Python `ToolAccessError` hủy cả lượt (`AA:1938-1939`). Chưa xác minh với dữ liệu thật (không truy vấn dòng user).

#### 3.8 Ủy quyền
- Không có `verifyReadResource` riêng; truy vấn lọc `user_id` hoặc `is_system` (`CategoryRepository.java:42-46`).
- Receipt: CATEGORY refs mọi dòng (cả scope PERSONAL lẫn CHILD_SELF, vì nằm ngoài khối PERSONAL — `REFS:44-46`).
- Final Authorization: `core.categories WHERE id=? AND (user_id=? OR is_system) AND deleted_at IS NULL FOR SHARE` (`FA:152-155`). `canViewChoice(categoryId)` (`FA:189`).

---

### 4. get_child_wallet_info

#### 4.1 Mục đích & tham số
- Spring: "Read the signed-in child's wallet balance and allowance received in a date range." `fromDate`, `toDate` (date), `timezone` (≤64), không bắt buộc (`REG:17-20`).
- Python: `GetChildWalletInfoArgs(fromDate, toDate, timezone)` (`AA:150-154`), mô tả giống Spring (`AA:559`).
- Khác biệt: Python không bắt buộc cặp ngày; Spring yêu cầu đủ cả hai hoặc không có ⇒ thiếu một ⇒ 400 ⇒ `InvalidToolArguments` (`EXE:431-435`, `AA:1940-1941`).
- Người dùng không phải trẻ (phụ huynh) ⇒ luôn `{hasChildWallet:false}` (`EXE:437`) dù route WRITE phụ huynh vẫn đưa tool này vào bộ đọc (`AA:1557-1558`, `AA:2907-2909`) ⇒ lời gọi vô ích; dữ liệu ví con phải lấy qua `get_group_finances(section=child_wallets)`.

#### 4.2 Bảng / repo
- `core.child_wallets` (`\d core.child_wallets`), entity `ChildWallet` (`modules/group/entity/ChildWallet.java:18-102`).
- `ChildWalletRepository.findByUserId` (deleted_at null) (`ChildWalletRepository.java:27-28`) — gọi trong `executeRead` (`EXE:182-185`).
- `findAllowanceSummary`: `wallet.balance` + SUM `child_spend_requests.amount` APPROVED với (a) `[INCOME_DEPOSIT] `/`[MONEY_REQUEST] ` do người khác duyệt hoặc (b) `[INCOME_ALLOWANCE] ` không người duyệt, theo `COALESCE(responded_at, created_at)` trong [from, to+1) theo timezone (`ChildWalletRepository.java:35-56`, `EXE:441-446`).

#### 4.3 Bảng trường
Evidence: profile `childWallet`, scope CHILD_SELF (resourceId = walletId), coverage EXACT_RESOURCE, period khi có ngày, currency = `child_wallets.currency`, filters {timezone}; chỉ khi child != null và `hasChildWallet=true` (`EVD:38-43`). Adapter metrics `balance`, `allowanceReceived` (`EV:21`).

| DB column | Spring trả | Python nhận | Bỏ/cắt | Gửi Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| (tồn tại) | `data.hasChildWallet` | có | – | có (bool) | – | `verified_reply` chỉ render khi true (`RS:1058-1060`) | |
| balance | `data.balance` | có | – | có | **`balance`** (MONEY, currency ví) | có; fact "Số dư ví trẻ" (`TR:65`) | `numeric_evidence` chỉ nhận nếu currency = VND (`CV:885-889`) |
| (tính) allowance | `data.allowanceReceived` (chỉ khi có kỳ) | có | – | có | **`allowanceReceived`** | có; fact "Tiền tiêu vặt đã nhận" | định nghĩa **khác** "thu nhập" của ledger (ledger tính cả `[INCOME_GIFT]`, `[INCOME_CHORE]`, `LED:19-20`); không tách tiền thưởng việc nhà/quà |
| id | `data.walletId` (chỉ khi **không** có kỳ) | có | → ref | ref | resourceId của facet | receipt CHILD_WALLET | khi có kỳ thì không trả walletId |
| group_id | `data.groupId` (chỉ khi không có kỳ) | có | → ref | ref | không | không có GROUP ref | |
| (kỳ) | `data.period{fromDate,toDate}` | có | – | có | period | kiểm khoảng ngày (`CV:697-712`) | |
| child_name | không trả (chỉ dùng trong get_accounts child "Ví bé …") | – | – | – | – | – | |
| currency | không trả trong data | – | – | – | currency của profile | – | |
| weekly_allowance | **không trả** | – | – | – | – | – | "mỗi tuần được bao nhiêu" không trả lời được |
| next_allowance_date | **không trả** | – | – | – | – | – | "khi nào nhận tiền tiếp" |
| allowance_source, allowance_account_id | không trả | – | – | – | – | – | |
| spend_limit_daily, spend_limit_weekly, require_approval_above | **không trả** | – | – | – | – | – | hạn mức chi/ngưỡng phải xin duyệt |
| allowed_categories (jsonb) | không trả | – | – | – | – | – | |
| privacy_level, settings, date_of_birth, avatar_key, child_username | không trả | – | – | – | – | – | (hợp lý về riêng tư) |
| technical: created_at, updated_at, deleted_at, version, user_id | không trả | – | – | – | – | – | |

#### 4.4 Lãng phí
Các thiết lập ví (tiền tiêu vặt tuần, ngày nhận tiếp theo, hạn mức ngày/tuần, ngưỡng cần duyệt, danh mục được phép) nằm sẵn trong cùng hàng `child_wallets` đã được đọc (`EXE:182-185`) nhưng không xuất ra. `walletId/groupId` mất khi có kỳ.

#### 4.5 Phép tính Gemini phải tự làm
- Chi tiêu trong kỳ, số dư đầu kỳ (= balance − thu + chi), so sánh tiền nhận với chi ⇒ phải gọi thêm tool khác; không có hiệu số làm sẵn.
- Số tuần/kỳ tiền tiêu vặt, dự báo số dư — không có dữ liệu.

#### 4.6 Trùng lặp
- `get_accounts` (child) trả cùng `balance` dưới dạng tài khoản CASH ảo + summary (`EXE:524-540`).
- `get_financial_overview`/`get_spending_profile` (child) qua ledger: tổng thu (gồm allowance), chi, góp mục tiêu (`EXE:458-463, 548-555`).
- `get_transactions` (child) liệt kê chính các bản ghi tạo nên `allowanceReceived`.

#### 4.7 Giới hạn
- Không giới hạn độ dài kỳ (khác `get_transactions` child 3660 ngày, `EXE:543-546`) — chưa xác minh hậu quả hiệu năng (truy vấn SUM đơn).
- Không có kỳ ⇒ không có `allowanceReceived`; facet không có period.
- Timezone mặc định `Asia/Ho_Chi_Minh` (`EXE:450-455`).

#### 4.8 Ủy quyền
- Scope phải là CHILD_SELF khi user có ví (`EXE:104-108`); truy vấn ràng buộc `wallet.user_id=:userId AND wallet.id=:walletId` (`ChildWalletRepository.java:50`).
- Receipt: CHILD_WALLET ref từ profile CHILD_SELF (`REFS:30`); với phụ huynh: profiles rỗng, receipt không có ref (vẫn được Python gắn, `finai_publication.py:24-33`).
- Final Authorization: `child_wallets WHERE id=? AND user_id=? AND deleted_at IS NULL FOR SHARE` (`FA:166-167`).

---

### 5. Phát hiện xuyên suốt (ưu tiên)

1. **Dữ liệu tới Gemini nhiều hơn dữ liệu kiểm chứng được.** `tool_projection(complete=True)` giữ gần như mọi số (kể cả `analysis`, `summary`, `byType`, credit card), nhưng `EvidenceRegistry` chỉ công nhận: `accounts[].balance`, `assets.summary.totalAssets`, `transactions[].amount` + `totalElements`, `childWallet.balance/allowanceReceived`; categories không có metric (`EV:11-21, 68-71`). Mọi số khác Gemini viết ra sẽ bị `numeric_text_error` chặn (`CV:1042-1112`), trong khi prompt cấm tự tính (`CV:40`). ⇒ tốn byte + tăng tỷ lệ reply bị từ chối.
2. **`TransactionListResponse.summary` sai ngữ nghĩa khi lọc** (bỏ qua category/type/search/min/max; không ngày ⇒ tháng hiện tại; gồm giao dịch excluded; accountId khớp cả toAccount) (`TransactionService.java:1287-1318`, `TransactionRepository.java:150-165`) nhưng vẫn gửi cho Gemini.
3. **Hai nguồn số liệu khác nhau trong cùng một payload get_transactions**: danh sách từ `core.transactions` vs `analysis` từ view `personal_report_entries` (loại chuyển khoản/góp quỹ/quyết toán, thêm phần chia chi nhóm) (`V74…sql:2-21`).
4. **`summary.totalAssets` (get_accounts danh sách) không lọc theo accountType/currency/includeInactive**, và verifier chỉ chấp nhận tổng tất cả dòng `balance` (kể cả âm/inactive/excluded) (`AccountRepository.java:81-85`, `CV:910-915`) ⇒ khi có thẻ tín dụng âm hoặc ví excluded, con số đúng của Spring bị chặn, con số "tổng dòng" lại được phép.
5. **Child rows thiếu fact ngày/loại** vì key là `occurredDate`/`type` thay vì `transactionDate`/`transactionType` (`LED:28-29`, `TR:319-329`); `content` bị lặp 2 lần trong payload (`EXE:500-503`).
6. **Rủi ro receipt >6144 ký tự** khi số ref lớn (get_categories nhiều danh mục; get_accounts nhiều ví) ⇒ 401 ⇒ cả lượt bị hủy (`RCPT:24,57`, `AA:1938-1939`). Chưa xác minh với dữ liệu thật.
7. **Bug tiềm ẩn `calculateNextPaymentDue`** với `paymentDueDay` 29–31 (`AccountService.java:696`) ⇒ get_accounts lỗi toàn bộ cho user có thẻ tín dụng như vậy (chưa xác minh với dữ liệu).
8. **Evidence thiếu kỳ khi chỉ có một đầu ngày** (personal get_transactions) (`EVD:49-52, 164-166`).
9. **get_child_wallet_info vô dụng với phụ huynh** nhưng vẫn được route cho các WRITE ví trẻ phía phụ huynh (`EXE:437`, `AA:1557-1558`).
10. **Projection xóa giá trị hữu ích dạng chuỗi**: `toAccountName`, `transactionTime`, period "YYYY-MM"/"YYYY" (`RS:33-34, 75`) — ảnh hưởng thêm tới `byPeriod` theo tháng/năm của ledger/overview (ngoài phạm vi, chưa xác minh chi tiết).

### 6. Mục chưa xác minh
- Số lượng thực tế danh mục/ví/giao dịch của người dùng (không truy vấn dòng user) ⇒ ngưỡng receipt/PAYLOAD_LIMIT chỉ là ước tính.
- Có dữ liệu trong cột legacy `accounts.initial_balance/current_balance/is_archived` hay không.
- Hành vi chính xác của Gemini khi gặp số bị verifier chặn (đường repair/`UNBOUND_FINANCIAL_REPLY`) — không chạy Gemini.
- Kích thước byte trong mục 0.1 đo trên dữ liệu tổng hợp, không phải dữ liệu thật.

## Phụ lục B – Audit READ-B — get_financial_overview, get_spending_profile, get_budgets, Financial Snapshot, Advisor

Phạm vi: chỉ đọc mã (repo `D:\DATN`, nhánh `main`, ngày 2026-12-18). Chỉ chạy `\d core.<table>` để xem schema (không SELECT dữ liệu người dùng). Không gọi Gemini/dịch vụ ngoài. Không sửa file nào trong repo.

Viết tắt đường dẫn:
- `EXE` = `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java`
- `REG` = `.../finai/tool/FinAiToolRegistry.java`, `REV` = `.../finai/tool/FinAiReadEvidence.java`
- `RREF` = `.../finai/security/FinAiReadResourceRefs.java`, `RCPT` = `.../finai/security/FinAiReadReceiptService.java`, `FA` = `.../finai/security/FinAiFinalAuthorization.java`, `CTL` = `.../finai/controller/FinAiInternalToolController.java`
- `TXS` = `.../modules/transaction/service/TransactionService.java`, `TXR` = `.../transaction/repository/TransactionRepository.java`, `TSR` = `.../transaction/dto/response/TransactionSummaryResponse.java`
- `BS` = `.../modules/budget/service/BudgetService.java`, `BR` = `.../budget/repository/BudgetRepository.java`, `BLR` = `.../budget/dto/response/BudgetListResponse.java`, `BSR` = `.../budget/dto/response/BudgetSummaryResponse.java`
- `SNAP` = `.../modules/analytics/service/FinancialSnapshotService.java`
- `AA` = `pfm-ai-service/action_agent.py`, `RS` = `pfm-ai-service/finai_read_safety.py`, `EV` = `pfm-ai-service/finai_evidence.py`, `TR` = `pfm-ai-service/finai_typed_reply.py`, `CV` = `pfm-ai-service/finai_conversation.py`, `ADV` = `pfm-ai-service/finai_advisor.py`, `BE` = `pfm-ai-service/behavior_engine.py`
- `V74` = `backend/src/main/resources/db/migration/V74__personal_group_cost_projection.sql`

Lưu ý chung: các kết luận "Gemini/verifier làm được/không làm được" là **theo đọc mã**, chưa chạy thử end-to-end (không được gọi Gemini). Chỗ nào không chứng minh được bằng mã ghi "chưa xác minh".

---

### 0. Pipeline chung (áp dụng cho cả 3 tool)

| Bước | Vị trí | Ghi chú |
|---|---|---|
| Python gọi HTTP `POST /api/internal/v1/finai/tools/{name}` với `contextToken`+`arguments` | `AA:1892-1949` (`BackendToolClient.execute_read/_send_read`) | timeout mặc định 8s (`FINAI_TOOL_TIMEOUT_SECONDS`), 401/403/404 → `ToolAccessError`, 400 → `InvalidToolArguments` (`AA:1940-1945`). |
| Spring controller | `CTL:24-56` | `tokens.verify` → `verifyReadScope` → `verifyReadResource` → `executeRead` → lặp lại verify token/scope/resource → `withReceipt`. |
| Kiểm tra schema | `REG:359-363` | Chỉ kiểm tra **tên** tham số được phép/bắt buộc và mode; kiểu/format do các helper `date()/uuid()/decimal()` trong `EXE` parse. |
| Thực thi | `EXE:179-246` (`@Transactional(readOnly, REPEATABLE_READ)`) | Envelope `{status, tool, data, evidence}`. |
| Mô tả evidence | `REV:16-140` + `EXE:213-245` (accountAggregateIds, reportSource*, reportGoalIds, reportDebtIds, `sourceClosure=finai-report-sources-v1`) | |
| Receipt HMAC | `RREF:17-86`, `RCPT:50-63` | TTL 120s, `MAX_TOKEN=6144` ký tự (`RCPT:24`). |
| Python memo + registry | `RS:142-184` (`ReadMemo.call`), `EV:156-176` (`EvidenceRegistry.ingest`) | Chỉ nhận envelope `status=SUCCESS`, `tool` khớp (`RS:155-161`). Tool trong `REPORT_SOURCE_TOOLS` bắt buộc `sourceClosure` (`EV:162-164`). |
| Prompt Gemini | `AA:4972-5032` (`conversation_messages`) → `CV:416-442` (`model_messages`) → `CV:144-185` (`read_packet`) | `authorized_read_data` = danh sách packet; mỗi packet: `tool, filters, status, coverage[], data (= tool_projection(complete=True)), facts{}`; tổng ngân sách 50.000 byte, vượt → `PAYLOAD_LIMIT` và `data=None, facts={}` (`CV:180-183`). |
| Projection | `RS:59-76` | `complete=True`: bỏ khóa trong `NO_MODEL_FIELDS` (`RS:36-38`: `evidence, receipt, analysis*, note, description, findings, message, error, email, fullName, ... creditor_name, debtor_name...`); chuỗi chỉ giữ nếu là nhãn (`LABEL_FIELDS` `RS:35`: name, category, categoryName, accountName, childName, title — qua `safe_label`, ≤100 ký tự, charset hạn chế) hoặc khớp `TYPED_STRING` (`RS:33-34`: `ref_…`, ENUM chữ HOA 2–36 ký tự, UUID, `YYYY-MM-DD[T…]`). UUID bị thay bằng alias `ref_…` (`aliases.mask`). |
| Facts | `TR:141-384` (`collect_facts`), `TR:386-452` (`offered_facts`) | Chỉ metric có nhãn trong `TOTAL_LABELS` (`TR:64-85`) / `ROW_LABELS` (`TR:57-62`) và unit MONEY/COUNT mới thành fact. |
| Verifier thường | `CV:676-713` (`financial_text_error`) → `numeric_text_error` `CV:1042-1118`, `wallet_scope_error`, `transaction_counts_supported` `CV:1121-1176`, `record_counts_supported` `CV:796-840`, `budget_items_covered` `CV:756-782`, date range "từ X đến Y" `CV:702-712`. | Gọi tại `AA:5124`. |
| Verifier Advisor | `CV:616-673` (`advisor_reply_issues`) | Gọi tại `AA:5097`; nhánh advisor `return/raise` trước `AA:5124` ⇒ các nhánh `advisor=True` trong `numeric_text_error` (`CV:1044-1049, 1070-1104`) **không bao giờ chạy trong luồng sản xuất** (chỉ có 1 call site `AA:5124`, khi `exchange["advisor"]` falsy). |
| Final Authorization | `FA:33-56, 69-100, 155-195` | Kiểm `publicationHeader` (≤18 receipt), xác minh từng receipt, khóa user + refresh token phiên, kiểm từng ResourceRef còn tồn tại/chưa xóa và thuộc user (`FOR SHARE`), chia `parts` theo dòng. |

Quy tắc prompt quan trọng: `CV:39` – "Không tự cộng nhóm, trừ, chia hay tính tỷ trọng, phần trăm khi dữ liệu chưa cung cấp sẵn giá trị đó." ⇒ mọi phép tính không có sẵn trong `data`/`facts` thì Gemini **bị cấm** tự tính; nếu tính, verifier chỉ chấp nhận khi số trùng tập `amounts/ratios/multiples` của `numeric_evidence` (`CV:857-934`).

---

### 1. get_financial_overview

#### 1.1 Mục đích & tham số

Spring (`REG:42-53`): "Aggregated income, expense, assets, budgets, goals and debts for a bounded period."

| Tham số | Spring schema (`REG:43-53`) + parse (`EXE:562-605`) | Python `GetFinancialOverviewArgs` (`AA:157-173`) | Lệch |
|---|---|---|---|
| fromDate / toDate | string date; mặc định `toDate=today(zone)`, `fromDate=đầu tháng của toDate`; `to<from` → 400; `>3660 ngày` → 400 (`EXE:564-567`) | `str \| None`, không validate format | Python không kiểm format ngày → lỗi chỉ ở Spring (400 → `InvalidToolArguments`). |
| comparisonFromDate / comparisonToDate | phải đi cặp, ≤3660 ngày (`EXE:578-586`) | `str \| None` | như trên |
| accountId | uuid; phải thuộc user nếu không phải ví trẻ (`EXE:114-119`) | `str` | Python chỉ kiểm UUID khi qua alias resolver (`AA:5360`). |
| categoryName | 1..200 | 1..200 | khớp. **Nếu có categoryName thì Spring trả sớm**, bỏ qua mọi `sections` (`EXE:587-590`). |
| timezone | ≤64, mặc định `Asia/Ho_Chi_Minh` (`EXE:443-449`) | `str ≤64` | khớp |
| scenarioExpenseVnd | int 1..1e14; bắt buộc có `snapshot`, số nguyên dương (`EXE:571-576`) | `int gt 0 le 1e14` | khớp |
| sections | mảng ≤6, enum cashflow/accounts/budgets/goals/debts/snapshot; mặc định `{cashflow}` | `list[Literal]` mặc định `["cashflow"]`, min 1, max 6 | khớp; Python luôn gửi mảng. |
| groupBy | enum day/week/month/year, mặc định `day` | `Literal` mặc định `"day"` (luôn được gửi do `exclude_none`) | **Spring chỉ phân biệt day vs không-day**: `week`/`year` cũng ra bucket `YYYY-MM` (`TXS:1078-1080`). Schema hứa week/year nhưng không thực thi. |

#### 1.2 Bảng/Entity/Repository/Service

| Section (khóa JSON) | Khi nào xuất hiện | Service / Repo | Bảng / view |
|---|---|---|---|
| `period` | luôn (`EXE:569`) | – | – |
| `comparisonPeriod` | có comparison (`EXE:585`) | – | – |
| `categoryExpense`, `comparisonCategoryExpense` | có `categoryName` (`EXE:625-650`) | `categoryRepository.findByUserIdOrSystemAndKind(EXPENSE)`; `TXS:946-949` → `TXR:56-60` `getRecognizedCategoryExpense` | `core.categories`, view `core.personal_report_entries` (`V74`) |
| `snapshot` | `sections∋snapshot`, không accountId, không ví trẻ (`EXE:591-597`) | `SNAP:118-131` `forAdvisor` → `read` `SNAP:108-116` → `readWindow` `SNAP:154-172` | `personal_report_entries` + `transactions` + `group_expense_splits` + `group_expenses` |
| `scenario` | `scenarioExpenseVnd` + snapshot (`EXE:601-603`) | `SNAP:139-152` `liquidVndWallets`, `simulate` | `core.accounts` |
| `advisorBudgets` | `sections ⊇ {snapshot, budgets}` (`EXE:604-607`) | `BS:387-391` `getFinAiBudgetsInWindow(today,today)` → `BR:85-91` | `core.budgets`, `core.budget_items`, view report entries |
| `cashflow` | trừ khi `sections == {snapshot}` và không comparison (`EXE:609-611`) | `TXS:952-1108` `getTransactionSummary` → `TXR:28-79` (`getRecognizedSummary`, `getRecognizedCategories`, `getRecognizedPeriods`, `getLargestRecognizedCost`) + `TXR:149-164` `getSummary` (ví) | view `personal_report_entries` (cột `amount = base_amount`), `core.transactions`, `core.categories` |
| `comparisonCashflow` | có comparison (`EXE:612-616`) | như trên | như trên |
| `accounts` | `sections∋accounts` (`EXE:617`) | `readAccounts(summaryOnly=true)` → `AccountService.getAccountsSummary` (`AccountService.java:405-461`) | `core.accounts` |
| `budgets` | `sections∋budgets` và **không** snapshot (`EXE:618-619`) | `BS:675-745` `getBudgetsSummary("current")` → `BR:96-100` `findCurrentMonthBudget`, `BR:188-204` `getPerformanceStatistics`, `TXR:62-65` | `core.budgets`, `core.budget_items`, view |
| `goals` | `sections∋goals` (`EXE:620`) | `GoalService.getGoalsSummary` (`GoalService.java:647-699`) | `core.goals` |
| `debts` | `sections∋debts` (`EXE:621`) | `DebtService.getSummary` (`DebtService.java:469-510`, `569-592`) | `core.debts` |

Định nghĩa "recognized": view `V74` lấy `transactions` INCOME/EXPENSE chưa xóa, `NOT is_excluded_from_report`, loại các giao dịch là đóng góp quỹ nhóm/thanh toán quyết toán/hoàn trả/MEMBER_SPLIT, cộng thêm phần chia `group_expense_splits` (MEMBER_SPLIT) quy về base. Cột `amount` của view = `t.base_amount` (`V74:3-4`).

Ví trẻ (`ChildWallet`): `cashflow` là `childCashflow` (`EXE:546-553`) với shape khác (`source=CHILD_WALLET`, `summary.totalWalletOutflow…`, `recentExpenses`…). Ngoài phạm vi chính, chỉ ghi nhận.

#### 1.3 Bảng trường theo từng section

Ký hiệu cột: **Spring** = JSON path trong `data`; **Py nhận** = có trong `result["data"]`; **Py bỏ/cắt** = projection `RS:59-76` (complete=True) hoặc bước khác; **Gemini** = có trong packet `authorized_read_data` (luồng thường; luồng Advisor xem §4); **Evidence** = metric path trong `EV:22-38`; **Verifier** = số đó có lọt vào tập cho phép của `numeric_evidence` (`CV:857-934`) hay không.

##### 1.3.a `cashflow` / `comparisonCashflow` (TransactionSummaryResponse, `TSR:18-117`)

| DB / nguồn dẫn xuất | Spring (JSON) | Py nhận | Py bỏ/cắt | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| tham số | `period.from`, `period.to` | ✓ | giữ (ISO) | ✓ | – | – | khác tên với `data.period.fromDate/toDate` cấp trên. |
| tham số | `period.groupBy` | ✓ | **bỏ** (chuỗi thường "day"/"month" không khớp `TYPED_STRING`) | ✗ | – | – | |
| hằng | `currencyCode`="VND" | ✓ | giữ | ✓ | – | – | Hardcode "VND" (`TXS:1104`) dù tổng là base_amount mọi tiền tệ. |
| `sum(view.amount) type=INCOME` (`TXR:28-33`) | `summary.totalIncome` | ✓ | giữ | ✓ | `summary.totalIncome` | ✓ (amount) + so sánh kỳ (`comparable` `CV:897-900, 924-930`) | Label "Tổng thu" (`TR:66`). |
| `sum(view.amount) type=EXPENSE` | `summary.totalExpense` | ✓ | giữ | ✓ | `summary.totalExpense` | ✓ + so sánh kỳ | Label "Tổng chi". |
| `totalIncome-totalExpense` (`TXS:980`) | `summary.netCashFlow` | ✓ | giữ | ✓ | `summary.netCashFlow` (chỉ khi `net == income-expense`, `EV:203-209`) | ✓ **giá trị có dấu**; "chi vượt thu X" (X dương) khi net âm **không khớp** (amounts chỉ chứa giá trị âm) → `unsupported_financial_value` trừ khi câu chứa từ "chênh lệch/tăng/giảm…" (→ `unverified_calculation`). | Label dài `TR:83`. Chênh lệch net giữa hai kỳ không được tính (`comparable` chỉ cho tên bắt đầu `summary.total`, `CV:898`). |
| `TXR:149-164 getSummary` trên `transactions.base_amount` (gồm cả tiền chuyển/đóng góp nhóm, chỉ trừ deleted; không lọc excluded vì truyền null) | `summary.walletCashIn`, `walletCashOut`, `walletNetCashFlow` | ✓ | giữ | ✓ | **✗** | **✗** | Gemini thấy nhưng nói ra là bị chặn. Ngữ nghĩa khác với `totalIncome/Expense` (không lọc group/excluded) — chưa có tài liệu nào giải thích cho Gemini. |
| `totalExpense / số ngày` (`TXS:988-989`, 2 chữ số thập phân) | `summary.averageDailyExpense` | ✓ | giữ | ✓ | `summary.averageDailyExpense` | ✓ chỉ khớp **chính xác** (VND làm tròn đến đồng thì fail; `_rounded_matches` chỉ dùng cho %) | Không có label trong `TOTAL_LABELS` ⇒ không thành fact. |
| `count(*)` | `summary.transactionCount` | ✓ | giữ | ✓ | ✓ COUNT | ✓ (`transaction_counts_supported`) | |
| `count(*) INCOME` | `summary.incomeCount` | ✓ | giữ | ✓ | ✓ COUNT | Chỉ qua record count? Không — `transaction_counts_supported` chỉ kiểm expense/both (`CV:1135-1137`); "N khoản thu" không bị kiểm | Không có label. |
| `count(*) EXPENSE` | `summary.expenseCount` | ✓ | giữ | ✓ | ✓ COUNT | ✓ | Label "Số khoản chi". |
| `TXR:76-79` top-1 `amount` | `summary.largestExpense.amount` | ✓ | giữ | ✓ | ✓ (Phase 6.1) | ✓ | Label "Giao dịch chi đơn lẻ lớn nhất trong kỳ" (`TR:84`). Chỉ 1 dòng, tie-break `r.id`. |
| `description_raw` | `summary.largestExpense.description` | ✓ | **bỏ** (NO_MODEL `description`) | ✗ | ✗ | ✗ | Gemini không biết khoản lớn nhất là gì; luồng deterministic dò lại bằng `get_transactions minAmount` (`AA:785-796`). |
| `occurred_date` | `summary.largestExpense.date` | ✓ | giữ (ISO) | ✓ | ✗ | date-range chỉ kiểm "từ…đến…" | |
| `getRecognizedCategories` max theo count | `summary.mostFrequentCategory.{id,name,count,totalAmount}` | ✓ | id→ref_, name giữ | ✓ | **✗** | totalAmount ✓ gián tiếp (trùng `byCategory[i].totalAmount`); count ✓ gián tiếp (per-category count) | Trùng lặp dữ liệu với `byCategory`. |
| `getRecognizedCategories` (`TXR:62-65`, chỉ `category_id IS NOT NULL`) | `byCategory[].categoryId` | ✓ | →`ref_` | ✓ | – | – | |
| `categories.name` | `byCategory[].categoryName` | ✓ | `safe_label` | ✓ | – | dùng làm nhãn so khớp | Không gộp danh mục con vào cha (`categories.parent_id` không dùng). |
| `sum(amount)` | `byCategory[].totalAmount` | ✓ | giữ | ✓ | ✓ row metric (`EV:210-214`) | ✓ | Label "Chi theo danh mục". |
| `amount / sum(category)` ×100 (`TXS:1048-1058`) | `byCategory[].percentage` | ✓ | giữ | ✓ | **✗** | Chỉ khớp nếu trùng `ratio = totalAmount*100/totalExpense` (`CV:903-904`) – **lệch khi có chi chưa phân loại** (Spring chia cho tổng danh mục, Python chia cho `totalExpense`). | Python tự tính fact `r{i}.share` chỉ khi `Σ byCategory == totalExpense` (`TR:362-375`). |
| `count(*)` | `byCategory[].transactionCount` | ✓ | giữ | ✓ | ✓ row | ✓ (`transaction_counts_supported` per-category) | |
| `avg(amount)` | `byCategory[].averageAmount` | ✓ | giữ | ✓ | **✗** | **✗** | Trung bình mỗi giao dịch theo danh mục — bị lãng phí. |
| `getRecognizedPeriods` (`TXR:67-72`) `to_char(date, 'YYYY-MM-DD' \| 'YYYY-MM')` | `byPeriod[].date` | ✓ | **day: giữ; month/week/year: BỎ** (`"2026-12"` không khớp `TYPED_STRING`) | day ✓ / khác ✗ (null) | ✗ | ✗ | Với `groupBy=month` (mặc định của advisor và `_deterministic_read_plan` `AA:779-781`), Gemini nhận mảng tháng **không có nhãn tháng**. |
| idem | `byPeriod[].income`, `.expense`, `.net`, `.transactionCount` | ✓ | giữ | ✓ | **✗** | **✗** | Không verify được bất kỳ số theo ngày/tháng nào (Advisor dùng riêng, §4). |

##### 1.3.b `categoryExpense` / `comparisonCategoryExpense` (`EXE:625-650`)

| Nguồn | Spring | Py | Bỏ | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| khớp tên (equalsIgnoreCase, rồi normalize) | `categoryExpense.status` FOUND/NOT_FOUND/AMBIGUOUS | ✓ | giữ | ✓ | outcome INSUFFICIENT nếu ≠FOUND (`EV:218-219`) | – | |
| `categories.id` | `categoryExpense.categoryId` | ✓ | →ref_ | ✓ | reportCategoryIds | – | |
| `categories.name` | `categoryExpense.categoryName` | ✓ | giữ | ✓ | – | – | |
| hằng | `transactionType`=EXPENSE | ✓ | giữ | ✓ | – | – | |
| `TXR:56-60` | `categoryExpense.amount` | ✓ | giữ | ✓ | `amount` | ✓ | Label "Chi theo danh mục". |
| idem kỳ so sánh | `comparisonCategoryExpense` (số trần) | ✓ | giữ | ✓ | `value` (bọc `{"value":…}` `EV:197-198`) | ✓; nhưng **chênh lệch giữa hai kỳ của danh mục không được tính** (`comparable` chỉ nhận tên `summary.total*`) | Cùng label "Chi theo danh mục" (`TR:80`) cho cả hai kỳ. |

Chỉ hỗ trợ **một** danh mục; danh mục con không cộng dồn; không trả số giao dịch/trung bình của danh mục.

##### 1.3.c `snapshot` (record `SNAP:28-29`)

| Nguồn | Spring | Py | Bỏ | Gemini (luồng thường) | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| hằng 1 | `snapshot.version` | ✓ | giữ | ✓ | – | – | |
| `Instant.now()` | `snapshot.asOf` | ✓ | giữ nếu ISO ngắn | ✓ | – | – | |
| zone | `snapshot.timezone` | ✓ | **bỏ** ("Asia/Ho_Chi_Minh" không typed) | ✗ | – | – | |
| hằng | `snapshot.scope` = `PERSONAL_RECOGNIZED` | ✓ | giữ | ✓ | – | ADV kiểm (`ADV:96-97`) | |
| hằng | `snapshot.currency`="VND" | ✓ | giữ | ✓ | – | – | |
| `readWindow` (`SNAP:154-172`) với `coalesce(t.amount, s.amount)` lọc `t.currency_code='VND'` hoặc `e.currency='VND'` | `snapshot.cashflow.{yesterday,last7Days,currentMonth,previousMonth,last3CompleteMonths}.{income,expense,net,incomeCount,expenseCount}` | ✓ | giữ | ✓ | ✓ 25 metric (`EV:31-35`) | ✓ (amount/COUNT) | **Dùng `t.amount` chỉ VND**, còn `cashflow` dùng `base_amount` mọi tiền tệ ⇒ hai nguồn có thể lệch; ADV phải đối chiếu (`ADV:150-161`). |
| `windows()` | `.window.{fromDate,toDate,closed}` | ✓ | giữ | ✓ | – | facet `snapshot` có `period=null` (`REV:57-61`) ⇒ "từ X đến Y" theo cửa sổ snapshot bị `unsupported_date_range` | `last7Days` = today-7..yesterday (7 ngày). |
| `forAdvisor` thêm | `snapshot.cashflow.requested`, `snapshot.cashflow.comparison` | ✓ | giữ | ✓ | **✗ (không có trong adapter)** | **✗** ở luồng thường | ADV dùng trực tiếp từ raw data (`ADV:100-101`). |
| hằng | `snapshot.liquidityStatus`="UNKNOWN_RESERVATIONS_NOT_RECONCILED" | ✓ | giữ (35 ký tự) | ✓ | – | – | |

##### 1.3.d `scenario` (`SNAP:149-152`)

| Nguồn | Spring | Gemini | Evidence | Ghi chú |
|---|---|---|---|---|
| tham số | `assumedExpense` | ✓ (luồng thường) | ✓ | |
| Σ `accounts.balance` (VND, active, included, CASH/BANK/E_WALLET/DEBIT) | `recordedLiquidBalance` | ✓ | ✓ | **ADV không publish** (thiếu label ở `ADV:206-215`) ⇒ Advisor không nói được số dư thanh khoản hiện tại. |
| hiệu | `recordedBalanceAfterExpense` | ✓ | ✓ | |
| hằng | `affordability`="UNKNOWN_RESERVED_FUNDS_AND_DUE_OBLIGATIONS" | **bỏ** (41 ký tự > giới hạn 36 của `TYPED_STRING`) | – | Cảnh báo quan trọng bị rơi khỏi packet luồng thường. |
| hằng | `currency` | ✓ | – | |

##### 1.3.e `advisorBudgets` (BudgetListResponse, cửa sổ = hôm nay)

Trường giống §3.3 (BudgetSummaryItem + categoryLimits) nhưng **không** có `version`, `currencyCode` theo dòng và không có `budgetItems`. Evidence: `summary.totalBudgets`, `summary.activeBudgets` + rows `totalAmount/spentAmount/remaining/categoriesExceeded` + categoryLimits (chỉ dòng reconcile `total-spent==remaining`) (`EV:28, 72-73, 254-263`). Luồng Advisor dùng qua `advisor_budget_arithmetic` (§4).

##### 1.3.f `accounts` (AccountSummaryResponse)

| Nguồn | Spring | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|
| Σ balance>0 (`AccountRepository` ~L80-85) | `summary.totalAssets` | ✓ | ✓ | ✓ | Cộng mọi tiền tệ, không quy đổi. |
| Σ |balance<0| | `summary.totalLiabilities` | ✓ | **✗** | **✗** | Không gồm `core.debts`. |
| Σ balance active+included | `summary.netWorth` | ✓ | **✗** | **✗** | |
| | `summary.currencyCode` | ✓ | – | – | hardcode "VND". |
| group by type | `byType[].{accountType,count,totalBalance,percentage}` | ✓ | ✗ | ✗ | `percentage` = totalBalance/**netWorth** (`AccountService.java:427-430`) — sai mẫu số nếu có nợ thẻ. |
| group by currency | `byCurrency[].{currencyCode,accountCount,totalBalance,totalBalanceInBase}` | ✓ | ✗ | ✗ | `totalBalanceInBase` = chưa quy đổi (TODO `:448`). |
| TODO | `netWorthTrend30Days` = [] | ✓ | – | – | luôn rỗng. |

##### 1.3.g `budgets` (BudgetSummaryResponse, `BSR:19-79`, `BS:675-745`)

| Nguồn | Spring | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|
| `findCurrentMonthBudget(today)` — chỉ **MONTHLY** chứa hôm nay (`BR:96-100`) | `currentPeriod.name/startDate/endDate` | ✓ | – | – | Trả `Optional` nhưng query có thể ra nhiều dòng; DB không có ràng buộc unique chống chồng lấn (`\d core.budgets`: chỉ PK + index) ⇒ khả năng `IncorrectResultSize` (chưa xác minh runtime). QUARTERLY/YEARLY/CUSTOM bị bỏ qua. |
| `budgets.total_amount` | `currentPeriod.totalBudgeted` | ✓ | ✓ | ✓ | |
| Σ chi recognized theo các category của items | `currentPeriod.totalSpent` | ✓ | ✓ | ✓ | |
| hiệu | `currentPeriod.totalRemaining` | ✓ | **✗** (adapter `budgets` chỉ có 2 path, `EV:27`) | **✗** (cặp hiệu số chỉ cho tên `totalAmount/spentAmount`, `CV:915-923`) | Cùng số này lại verify được khi đi qua `get_budgets summaryOnly` (adapter `budgetSummary` có `totalRemaining`). |
| tính | `currentPeriod.percentageUsed`, `status`, `daysRemaining` | ✓ | ✗ | % ✗; ngày không bị kiểm | |
| items | `byCategory[].{category,budgeted,spent,percentage,status}` | ✓ (`category` là LABEL) | **✗** | **✗** | `status` chỉ EXCEEDED/ON_TRACK, bỏ WARNING (`BS:707-709`). |
| `budgets.status/percentage_used` **cột lưu trữ** 6 tháng (`BR:188-204`) | `performance.{monthsOnTrack,monthsExceeded,successRate,averageUtilization}` | ✓ | ✗ | ✗ | Dùng cột persisted có thể cũ (các API đọc tính lại live). |
| **stub** (`BS:917-930`) | `trends.vsLastMonth/vsAvg3Months.{spendingChange=0.0, direction="STABLE"}` | ✓ | ✗ | 0% có thể lọt nếu trùng ratio khác | **Dữ liệu giả** gửi cho Gemini → nguy cơ nói "chi tiêu ổn định so với tháng trước". |

##### 1.3.h `goals` (GoalSummaryResponse)

| Nguồn | Spring | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|
| count group by status | `summary.totalGoals,inProgress,completed` | ✓ | ✗ | count không thuộc `_COUNT_TOOLS` của overview | |
| active goals vs expected % | `summary.onTrack,behindSchedule` | ✓ | ✗ | – | |
| Σ `target_amount` **mọi trạng thái, mọi tiền tệ** | `summary.totalTargetAmount` | ✓ | ✓ | ✓ | Gồm cả CANCELLED/ACHIEVED. |
| Σ `current_amount` | `summary.totalSaved` | ✓ | ✓ | ✓ | |
| tỷ lệ | `summary.overallProgress` | ✓ | ✗ | ✗ | |
| group by type | `byType[].{type,count,totalTarget,totalSaved}` | ✓ | ✗ | ✗ | Adapter còn path chết `summary.totalTarget` (không tồn tại). |

##### 1.3.i `debts` (SummaryResponse, snake_case)

| Nguồn | Spring | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|
| count | `borrowing/lending.total_count, active_count` | ✓ | ✗ | – | |
| Σ principal | `.total_principal` | ✓ | ✗ | ✗ | |
| Σ paid | `.total_paid` | ✓ | ✗ | ✗ | |
| Σ `principal-(paid-interest_paid)` **chỉ status=ACTIVE** (`DebtRepository.java:136-139`) | `.total_remaining` | ✓ | ✓ | ✓ (+ hiệu borrowing-lending `CV:917`) | **Bỏ OVERDUE** ⇒ nợ quá hạn không tính vào dư nợ; không dùng cột `debts.remaining_amount`. |
| Σ payment monthly | `borrowing.monthly_payment` | ✓ | ✗ | ✗ | |
| Σ interest | `.total_interest_paid` | ✓ | ✗ | ✗ | |
| hiệu | `net_position.net_debt` | ✓ | ✓ | ✓ | |
| null | `net_position.debt_to_asset_ratio` | ✓ (null) | – | – | luôn null. |
| ACTIVE, next_payment 30 ngày | `upcoming_payments[].{debt_id,creditor_name,amount,due_date,days_until}` | creditor_name **bỏ** (NO_MODEL) | ✗ | ✗ | |
| path chết trong adapter | `summary.total_borrowing/total_lending` | – | – | – | Không tồn tại ở SummaryResponse. |

#### 1.4 Dữ liệu hữu ích bị lãng phí

1. `byPeriod` khi groupBy≠day: nhãn tháng bị projection xoá (`RS:33-34, 74`) ⇒ Gemini thấy số mà không biết của tháng nào; toàn bộ `byPeriod` không có metric ⇒ không verify được.
2. `byCategory[].averageAmount`, `byCategory[].percentage` (Spring), `mostFrequentCategory`, `walletCashIn/Out/Net`, `largestExpense.date`, `largestExpense.description` (bị xoá).
3. `accounts.totalLiabilities/netWorth/byType/byCurrency` — gửi Gemini nhưng không evidence.
4. `budgets.currentPeriod.totalRemaining/percentageUsed/daysRemaining/byCategory[]/performance` — không evidence.
5. `goals.byType`, `overallProgress`, `onTrack/behindSchedule`; `debts.total_principal/total_paid/monthly_payment/total_interest_paid/upcoming_payments`.
6. DB có nhưng không bao giờ đọc: `transactions.location`, `category_source/ai_confidence`, `receipt_id`, `fee_amount/base_fee` (phí chuyển), `occurred_at` (giờ trong ngày), `categories.parent_id`, `categories.is_essential` (chỉ spending profile dùng), `categories.default_budget_ratio`, `goals.target_date/priority/auto_save_*`, `debts.interest_rate/due_date/next_payment_date` (chỉ upcoming).
7. Với Advisor, `debts`, `goals`, `comparisonCashflow` được đọc nhưng **không có metric Advisor nào dùng** (xem §4.4).

#### 1.5 Phép tính Gemini phải tự làm (bị prompt cấm, verifier thường chặn)

| Phép tính | Có sẵn? | Verifier cho phép? |
|---|---|---|
| Chênh lệch tổng thu/tổng chi giữa 2 kỳ | không có field; | ✓ (`comparable` `CV:924-930`: hiệu, |hiệu|, %, bội số) |
| Chênh lệch chi theo danh mục 2 kỳ | fact `expenseChange`, `categoryChange`, `highestGrowth` (`TR:421-451`) khi cả hai `byCategory` khớp tổng | ✓ |
| Thay đổi thu nhập theo danh mục, thay đổi `netCashFlow`, `averageDailyExpense` 2 kỳ | không | ✗ |
| Tỷ lệ tiết kiệm (net/income) trong overview | không | ✗ (chỉ có ở spending profile) |
| Tỷ trọng danh mục | fact `share` chỉ khi reconcile | ✓ khi reconcile |
| Giao dịch nhỏ nhất, trung vị, trung bình mỗi giao dịch toàn kỳ | không | ✗ |
| Tổng theo tuần / quý / năm / ngày trong tuần | groupBy week/year không thực thi; quý không có | ✗ |
| Chi bình quân ngày làm tròn | có giá trị 2 chữ số thập phân | chỉ khớp chính xác |
| Ngân sách đã dùng %, số tiền vượt | `percentageUsed` không evidence; vượt = `-remaining` | ✗ (số dương không có trong amounts) |
| Tỷ lệ nợ/tài sản | null | ✗ |

#### 1.6 Metric Spring tính mà Python bỏ qua / Python tính mà không tới Gemini/verifier

- Spring tính nhưng Python không đưa vào evidence: `averageAmount`, `percentage` (danh mục), `walletNet*`, `mostFrequentCategory`, `byPeriod.*`, `netWorth`, `totalLiabilities`, `percentageUsed`, `daysRemaining`, `successRate`, `overallProgress`, `total_principal`, `monthly_payment`…
- Python tính nhưng không tới Gemini: `ranked_expenses` (`RS:454-496`) thêm dòng "Chưa phân loại" = `totalExpense-Σ byCategory` — chỉ dùng trong renderer deterministic, không vào packet; `overview()` (`RS:332-390`) tính "Chênh lệch (kỳ đầu trừ kỳ sau)" — renderer deterministic.

#### 1.7 Trùng lặp với tool khác

- `sections=budgets` (BudgetSummaryResponse, chỉ MONTHLY hiện tại) vs `get_budgets summaryOnly` (**cùng** `getBudgetsSummary`, `EXE:364-366`) vs `get_budgets` danh sách; adapter khác nhau ⇒ cùng một con số `totalRemaining` verify được ở tool này mà không ở tool kia.
- `sections=budgets`+`snapshot` → `advisorBudgets` (BudgetListResponse) — khác hẳn shape.
- `sections=goals`/`debts` = `get_goals summaryOnly` / `get_debts` summary (cùng service).
- `sections=accounts` = `get_accounts summaryOnly` (`EXE:617` gọi `readAccounts`), nhưng profile tên `accounts` (overview) vs `assets` (get_accounts).
- `cashflow` = `get_transactions.analysis` khi có from/to không filter (`EXE:507-513`), cùng `getTransactionSummary`.
- `snapshot` dùng cùng `windows()` với Daily Briefing (`SNAP:44-104`) nhưng scope khác (`PERSONAL_DIRECT` vs `PERSONAL_RECOGNIZED`).

#### 1.8 Phân trang / giới hạn / phạm vi

- Không phân trang; một lần gọi lấy đủ tổng hợp. Kỳ ≤3660 ngày. `byCategory` không giới hạn số dòng; `largestExpense` = 1.
- Payload tới Gemini ≤50.000 byte cho **mọi** READ trong lượt (`CV:420-424`), vượt → `PAYLOAD_LIMIT` mất toàn bộ data.
- `categoryName` ⇒ bỏ qua tất cả sections khác (`EXE:587-590`).
- `snapshot` cấm `accountId` và ví trẻ (`EXE:592`).
- `accountId` lọc `cashflow` theo `r.account_id`; với MEMBER_SPLIT không phải người trả, `account_id` null ⇒ bị loại khi lọc ví.

#### 1.9 Điều kiện ủy quyền

1. Context token hợp lệ (2 lần) và scope PERSONAL/CHILD_SELF khớp việc có ví trẻ (`EXE:104-108`).
2. `accountId` phải thuộc user và chưa xóa (`EXE:114-119`, `EXE:1754-1756`; `AccountRepository.java:23-25`).
3. Report sources (`EXE:276-333`): mọi `account_id`/`group_id` xuất hiện trong report entries của kỳ (và 3 tháng snapshot `SNAP:133-137`) phải còn thuộc user (`ownedAccount`) / user còn là thành viên nhóm (`getGroupDetail`). **Nếu có giao dịch chưa xóa trên một ví đã soft-delete, hoặc chia tiền từ nhóm đã rời, cả lần đọc trả 403** (theo đọc mã; chưa xác minh dữ liệu thực tế có trường hợp này).
4. Receipt chứa mọi ResourceRef (accountAggregateIds, reportAccountIds, reportGroupIds, reportCategoryIds, reportGoalIds = **tất cả** goal, reportDebtIds = **tất cả** debt, reportBudgetIds) (`RREF:63-71`). Giới hạn 6144 ký tự (`RCPT:24, 58`) ⇒ người dùng nhiều ví/danh mục/mục tiêu/nợ có thể làm receipt vượt giới hạn → 401 (ước tính ~70-80 refs; chưa xác minh).
5. Final Authorization kiểm lại từng ref (`FA:155-191`).

---

### 2. get_spending_profile

#### 2.1 Mục đích & tham số

Spring: "Read the recorded spending profile and 50/30/20 ratios." (`REG:21`), không tham số. Python `EmptyArgs` (`AA:237-238`), mô tả khác: "observed 50/30/20 breakdown, spending categories and data sufficiency. The cashflow remainder is not evidence of actual savings." (`AA:552`). Khớp về tham số.

#### 2.2 Luồng & bảng

- Spring `EXE:458-471`: ví trẻ → `childCashflow` tháng hiện tại (`EXE:459-463`); cá nhân → `analyticsClient.get("/api/behavior/profile", userId, finai_provenance=true)` (Spring gọi **ngược lại** pfm-ai-service, `AiAnalyticsClient.java:41-46`, read timeout 35s).
- Python `main.py:1314-1323` → `behavior_profiler.profiler` = `behavior_engine.BehaviorProfiler` (`behavior_profiler.py:355-356`) → `BE:90-262`.
- Truy vấn SQLAlchemy (`BE:106-121`) trên `core.transactions` JOIN `core.categories`: `type IN (INCOME,EXPENSE)`, `deleted_at IS NULL`, **toàn bộ lịch sử, không giới hạn kỳ**, dùng `Transaction.amount` (tiền gốc, không `base_amount`), **không** lọc `is_excluded_from_report`, **không** loại đóng góp quỹ/quyết toán/hoàn trả nhóm, **không** cộng phần chia MEMBER_SPLIT ⇒ khác phạm vi "recognized" của overview (`V74`).
- Ngưỡng: <10 giao dịch hoặc <5 khoản chi, hoặc span <14 ngày → `INSUFFICIENT_DATA` (`BE:124-141`).
- Spring giữ đúng các khóa `status, summary, rule_50_30_20, top_categories, metrics, findings, finaiProvenance` (`EXE:467-469`) rồi xoá `finaiProvenance` sau khi kiểm từng account/category (`EXE:232-241`).

#### 2.3 Bảng trường

| Nguồn (BE) | Python trả | Spring giữ? | Projection | Gemini | Evidence (`EV:12-17`) | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| | `status` | ✓ | giữ (ENUM) | ✓ | outcome | – | |
| resolved | `user_id` | **✗ Spring bỏ** | – | ✗ | – | – | |
| | `message` (insufficient) | ✗ | – | ✗ | – | – | lý do vẫn có trong `findings` nhưng findings bị projection xoá ⇒ Gemini không biết lý do thiếu dữ liệu. |
| persona k-NN (`BE:183-193`) | `persona.{code,title,tagline,icon,color,description,affinity_score}` | **✗** | – | ✗ | – | – | Lãng phí. |
| Σ INCOME (amount gốc) | `summary.total_income` | ✓ | giữ | ✓ | ✓ | ✓ | Label "Tổng thu nhập". Không có kỳ. |
| Σ EXPENSE | `summary.total_expense` | ✓ | giữ | ✓ | ✓ | ✓ | |
| hiệu | `summary.net_savings` | ✓ | giữ | ✓ | ✗ | ✓ gián tiếp (hiệu `total_income-total_expense` `CV:917-922`) | Fact `incomeExpenseGap` (`TR:171-173`). |
| net/income ×100 (1 số lẻ) | `summary.savings_rate` | ✓ | giữ | ✓ | ✗ | ✓ gián tiếp (ratio `CV:922`) | |
| text | `summary.savings_label` | ✓ | **bỏ** (chuỗi tự do) | ✗ | – | – | |
| Σ chi danh mục `is_essential` | `rule_50_30_20.needs_spent` | ✓ | giữ | ✓ | ✗ | ✗ | |
| /income | `rule_50_30_20.needs_pct` | ✓ | giữ | ✓ | ✓ PERCENT | ✓ (ratio) | Không thành fact (collect_facts chỉ MONEY/COUNT). |
| Σ chi còn lại (gồm chưa phân loại) | `rule_50_30_20.wants_spent` | ✓ | giữ | ✓ | ✗ | ✗ | |
| | `rule_50_30_20.wants_pct` | ✓ | giữ | ✓ | ✓ PERCENT | ✓ | Bị thổi phồng bởi chi chưa phân loại; Python chỉ cảnh báo qua fact `spendingAdjustment` (`TR:182-184`). |
| max(net,0) | `rule_50_30_20.savings_spent` | ✓ | giữ | ✓ | ✗ | ✓ nếu net≥0 (=hiệu) | |
| | `rule_50_30_20.savings_pct` | ✓ | giữ | ✓ | ✗ | ✓ nếu ≥0 (=ratio) | |
| text | `rule_50_30_20.standard` | ✓ | **bỏ** | ✗ | – | – | |
| food/expense | `dining_analysis.*` | **✗** | – | ✗ | – | – | Lãng phí. |
| eom, weekend, night (`BE:162-181`) | `temporal_patterns.*` | **✗** | – | ✗ | – | – | Lãng phí: thói quen cuối tháng/cuối tuần/đêm. |
| top 5 theo amount | `top_categories[].{category,amount,percentage}` | ✓ | category (LABEL) giữ | ✓ | **✗** | **✗** amount; percentage ✗ | Chỉ top-5; danh mục null gộp "Khác". |
| | `radar_scores.*` | **✗** | – | ✗ | – | – | |
| len(rows) | `metrics.transaction_count` | ✓ | giữ | ✓ | ✗ | ✗ (`transaction_counts_supported` chỉ cho cashflow/childProfile) | |
| | `metrics.expense_count` | ✓ | giữ | ✓ | ✗ | ✗ | |
| span ngày | `metrics.observation_days` | ✓ | giữ | ✓ | ✓ COUNT | "ngày" không phải đơn vị bị kiểm | |
| chi không có category | `metrics.unclassified_expense` | ✓ | giữ | ✓ | ✓ | ✓ | |
| | `metrics.data_sufficient` (insufficient) | ✓ | giữ | ✓ | – | – | |
| findings (dining/eom/weekend/night text) | `findings[]` | ✓ | **bỏ** (NO_MODEL) | ✗ | – | – | Cách duy nhất `temporal_patterns` có thể tới Gemini cũng bị chặn. |
| Python-only facts | – | – | – | `facts` | – | ✓ | `incomeExpenseGap`, `savingsCaveat`, `spendingAdjustment` = `income/5 - gap` hoặc `income/5` (`TR:166-184`). |

#### 2.4 Lãng phí
`persona`, `dining_analysis`, `temporal_patterns`, `radar_scores` (Spring lọc ở `EXE:467`), `findings` (Python lọc), `top_categories` không verify được; cache bị tắt khi `finai_provenance=true` (`BE:98`) nên mỗi lần gọi FinAI đều quét toàn bộ lịch sử.

#### 2.5 Phép tính Gemini phải tự làm
Theo kỳ (tháng này/tháng trước) — không thể, tool không có kỳ. Tỷ lệ needs/wants so với **chi** (không phải thu) — không. Mức chênh so với chuẩn 50/30/20 (vd. needs_pct−50) — không có fact, không ratio ⇒ bị chặn. Top category share đã có nhưng không verify.

#### 2.6 Spring/Python bỏ qua
Spring bỏ persona/temporal/dining/radar; Python bỏ findings/savings_label. Python tính `spendingAdjustment` (target 20%) chỉ thành fact, không có metric.

#### 2.7 Trùng lặp
Tổng thu/chi trùng ý nghĩa với `get_financial_overview.cashflow` nhưng **khác phạm vi**: toàn thời gian, tiền gốc chưa quy đổi, gồm cả giao dịch bị loại khỏi báo cáo và giao dịch nhóm, không gồm phần chia nhóm. Hai con số có thể mâu thuẫn trong cùng một câu trả lời.

#### 2.8 Phạm vi
Toàn bộ lịch sử, không phân trang; facet `period=null` (`REV:44-45`). Gemini có thể gán nhầm kỳ ("tháng này") — chỉ mẫu "từ X đến Y" bị kiểm.

#### 2.9 Ủy quyền
Token/scope; mỗi `account_id` của **mọi** giao dịch thu/chi trong lịch sử phải còn thuộc user chưa xóa và mỗi category phải hiển thị với user (`EXE:232-241`) — một ví đã xóa còn giao dịch sống ⇒ toàn tool 403 (theo đọc mã, chưa xác minh dữ liệu). Python endpoint `/api/behavior/profile` nhận `user_id` qua query không kiểm danh tính (chỉ mạng nội bộ; `main.py:1315-1323`) — chưa xác minh cấu hình mạng.

---

### 3. get_budgets

#### 3.1 Mục đích & tham số

Spring `REG:54-62`; Python `GetBudgetsArgs` `AA:176-185`.

| Tham số | Spring | Python | Ghi chú |
|---|---|---|---|
| status | enum ON_TRACK/WARNING/EXCEEDED/COMPLETED | Literal giống | Lọc **sau** khi tính status live (`BS:393-397`). Ngân sách đã qua kỳ luôn COMPLETED (`BS:874-875`) ⇒ `status=EXCEEDED` không trả các kỳ cũ đã vượt. |
| periodType | 6 enum | giống | |
| year, month | 2000-2100, 1-12 | giống | **Lọc theo `startDate` nằm trong năm/tháng** (`BR:73-83`), không theo giao kỳ ⇒ ngân sách quý bắt đầu tháng 10 không hiện khi hỏi tháng 12. `month` không kèm `year` bị bỏ qua ở Spring (dùng `findByUserIdWithFilters`, `BS:376-380`) và renderer Python trả [] (`RS:413-414`). |
| fromDate, toDate | phải đi cặp, không kèm year/month (`EXE:360-362`) | `str` | Lọc **giao** kỳ (`BR:85-91`). |
| categoryName | ≤100 | ≤100 | Trùng tên → 400 (`EXE:385-386`). |
| summaryOnly | bool | bool mặc định False | Chỉ có hiệu lực khi **không** có filter nào (`EXE:363-366`); Python luôn gửi `summaryOnly:false` khi tự tạo args. |

#### 3.2 Bảng/Repo/Service
`EXE:352-407` → `BS:371-383` (`getBudgets(..., filterStatusWithPeriod=true)` ⇒ luôn kèm `categoryLimits`) hoặc `BS:387-391` (`getFinAiBudgetsInWindow`) → `summarizeBudgets` `BS:393-406` → `mapToSummaryItem` `BS:951-985` → `actualSpendingByCategory` `BS:889-894` (`TXR:62-65` trên view recognized, toàn kỳ ngân sách). `BR:37-39` `findFinAiVersions` (version, currency_code). summaryOnly → `BS:675-745`.
Bảng: `core.budgets` (cột dùng: id, user_id, name, period_type, start_date, end_date, total_amount, alert_threshold_percentage, currency_code, version, deleted_at), `core.budget_items` (id, budget_id, category_id, amount, alert_threshold_percentage), `core.categories.name`, view report entries.

#### 3.3 Bảng trường (chế độ danh sách)

| DB / dẫn xuất | Spring JSON | Py nhận | Projection / view | Gemini | Evidence | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|
| budgets.id | `budgets[].id` | ✓ | →ref_ | ✓ | refs BUDGET (`RREF:53`) | – | |
| budgets.name | `.name` | ✓ | LABEL | ✓ | – | nhãn | |
| period_type | `.periodType` | ✓ | ENUM | ✓ | – | – | |
| start/end_date | `.startDate/.endDate` | ✓ | ISO | ✓ | facet period = `range(args)` (chỉ khi from/to) | date range | |
| total_amount | `.totalAmount` | ✓ | giữ | ✓ | ✓ row (`EV:71`) | ✓ | |
| Σ chi recognized của các category items | `.spentAmount` | ✓ | giữ | ✓ | ✓ row | ✓ | Không tính chi ở danh mục con / danh mục không có item. |
| total−spent | `.remaining` | ✓ | giữ | ✓ | ✓ row | ✓ giá trị có dấu; **"vượt X đ" (X dương) không khớp** | Fact `remainingDerived` (`TR:337-338`). |
| spent/total×100 | `.percentageUsed` | ✓ | giữ | ✓ | ✗ | ✓ gián tiếp (fact `ratio` "Tỷ lệ đã chi" `TR:325-341`, `_rounded_matches`) | |
| live | `.status` (BudgetStatus) | ✓ | ENUM | ✓ | – | – | COMPLETED che EXCEEDED với kỳ cũ. |
| live | `.alertLevel` | ✓ | ENUM | ✓ | – | – | |
| end − today | `.daysRemaining` | ✓ | giữ | ✓ | ✗ | không bị kiểm ("ngày" không phải đơn vị) | Âm với kỳ cũ. |
| items.size | `.itemsCount` | ✓ | giữ | ✓ | ✗ | – | |
| | `.categoriesExceeded` | ✓ | giữ | ✓ | ✓ COUNT row | ✓ | |
| | `.exceededCategories[]` | ✓ | complete=True: `safe_label` giữ | ✓ | – | fact `overageNames` | |
| items | `.categoryLimits[].{id,name,totalAmount,spentAmount,remaining,alertLevel,categoryId}` | ✓ | giữ (ids→ref_) | ✓ | **✗ trong `budgetList`** (chỉ có ở advisorBudgets) | ✓ gián tiếp qua facts `r{i}.i{j}.*` (`TR:343-352`, giá trị lấy thẳng từ raw) | `alertLevel` theo ngưỡng riêng của item. |
| budgets.version | `.version` | ✓ | giữ (int) | ✓ | – | – | Dùng cho `update_budget`. |
| budgets.currency_code | `.currencyCode` | ✓ | giữ | ✓ | currency theo dòng | – | |
| | `summary.{totalBudgets,activeBudgets,onTrack,warning,exceeded}` | ✓ | giữ | ✓ | totalBudgets, activeBudgets | ✓ (record counts) | onTrack/warning/exceeded không evidence. |
| items phẳng (`EXE:388-405`) | `budgetItems.items[].{id,name,startDate,endDate,periodType,effective,totalAmount,spentAmount,remaining,status(=alertLevel),currencyCode}` | ✓ | giữ | ✓ (hoặc qua `_budget_allocation_projection` `CV:115-141`) | ✓ rows + kiểm chặt (`EV:229-242`) | ✓ + `budget_items_covered` (mọi tên & hạn mức phải xuất hiện, `CV:756-782`) | `status` ở đây là AlertLevel OK/WARNING/CRITICAL, khác `budgets[].status`. |
| | `budgetItems.budgetItemCount`, `activeBudgetItemCount` | ✓ | giữ | ✓ | ✓ | ✓ | |

Chế độ `summaryOnly` (không filter): trả BudgetSummaryResponse như §1.3.g; evidence profile `budgetSummary` gồm `currentPeriod.totalBudgeted/totalSpent/totalRemaining` (`EV:46-47`) — khác adapter `budgets` của overview.

Biến thể packet theo `budget_view` (`AA:5007-5016`, `CV:153-172`): `list_items`/`over_items` → chỉ còn `periods[].plans[]` (name,status,alertLevel,totalAmount,spentAmount,remaining,currencyCode) + `items[]` (name,totalAmount,spentAmount,remaining,status,currencyCode,effective,planName,planStatus), **mất `percentageUsed`, `daysRemaining`, `exceededCategories`, `version`, `summary`, và `facts={}`**; `items`/`plans` → `data=None`, chỉ fact đếm.

#### 3.4 Lãng phí
`budget_items.transaction_count`, `alert_threshold_percentage` (ngưỡng cảnh báo — Gemini không biết vì sao WARNING), `budgets.rollover_enabled`, `last_calculated_at`; `BS:503-545 getBudgetStatus` (dailyBudgetRemaining, projectedSpending, projectedOverspend, recommendations) — có sẵn nhưng FinAI không gọi. Không có % đã dùng theo **item** ở luồng thường.

#### 3.5 Phép tính thiếu
% đã dùng theo item; số tiền vượt (dương); hạn mức còn lại/ngày; dự báo vượt cuối kỳ; so sánh ngân sách tháng này vs tháng trước (Python gọi 2 lần `get_budgets` cho 2 tháng ở `AA:3543-3559`, nhưng không có fact chênh lệch); tổng hạn mức nhiều kế hoạch (prompt cấm tự cộng, `CV:44`).

#### 3.6 Spring tính / Python bỏ
Spring: `percentageUsed`, `daysRemaining`, `alertLevel`, `summary.onTrack/warning/exceeded` — không evidence. Python: `budget_item_metric`, `budget_metric`, `budget_at_limit` (`RS:499-609`) là renderer deterministic; `budgetItemOverCount` fact (`TR:357-359`).

#### 3.7 Trùng lặp
Với overview `budgets` (cùng service khi summaryOnly) và `advisorBudgets` (cùng `summarizeBudgets` nhưng cửa sổ 1 ngày). Plan spent của Briefing (`SNAP:49-64`) dùng `t.amount` VND, chỉ đến hôm nay — số khác `spentAmount` ở đây.

#### 3.8 Phạm vi
Không phân trang, trả **mọi** ngân sách khớp (không lọc ⇒ toàn bộ lịch sử chưa xóa). Mỗi budget chạy 1 truy vấn `getRecognizedCategories` + `getCategoryName` theo item (N+1). Gói >50 KB → `PAYLOAD_LIMIT`.

#### 3.9 Ủy quyền
Token/scope; refs BUDGET theo dòng (`RREF:53`) + `reportBudgetIds`; report sources: mọi ví/nhóm có chi trong các category của mỗi ngân sách trong kỳ phải còn thuộc user (`EXE:321-331, 335-341`). Với `summaryOnly`, reportBudgetIds lấy từ `findCurrentMonthBudget` (`EXE:314-320`). Với `categoryName`, Spring không phát profile `budgetList` (`REV:72-75`) ⇒ tổng cấp kế hoạch không có facet.

---

### 4. Financial Snapshot & Advisor

#### 4.1 Kích hoạt
`AA:3663-3735`: route `personal_advice` → `sections=["snapshot","budgets","debts","cashflow"(, "goals")]`, `groupBy="month"`, kỳ theo `advisor.request_window` (`ADV:69-78`), comparison = đầu tháng trước..cùng ngày tháng trước, `scenarioExpenseVnd` nếu câu hỏi mua sắm có 1 số tiền. Yêu cầu facet `snapshot` có receipt (`AA:3709-3714`).

#### 4.2 Dữ liệu tới Gemini
`read_packet(advisor=True)` thay **toàn bộ** data bằng `{"advisorDataLimits":{reservedFundsReconciled:false, completeDatedObligations:false}}` và `facts={}` (`CV:147-152`). Số liệu duy nhất là `preliminary.duLieuTuVan` (`AA:4998-5005`) = `advisor_metrics` (`ADV:83-219`) + các scenario.

#### 4.3 Metric Advisor

| Key | Nguồn | Điều kiện | Ghi chú |
|---|---|---|---|
| `requested.{income,expense,net}` | `snapshot.cashflow.requested` | kỳ hỏi ≠ tháng hiện tại | |
| `current.{income,expense,net}` | `snapshot.cashflow.currentMonth` | | |
| `allocation.{50,30,20}` | income×rate | intent `allocation_rule` | HYPOTHETICAL |
| `closed.*` | `last3CompleteMonths` | trend | |
| `previous.*`, `change.expense`, `change.share` | `snapshot.cashflow.comparison` | trend, cùng số ngày | |
| `current.daily`, `previous.daily` | expense/ngày | trend, khác số ngày | |
| `category.{n}.expense/share` | `cashflow.byCategory` top 5 | habits/overview/scenario và `cashflow` reconcile với snapshot VND (`ADV:150-172`) | Nếu có chi ngoại tệ hoặc chưa phân loại ⇒ không có metric danh mục. |
| `month.{YYYY-MM}.expense` | `cashflow.byPeriod` (raw, nhãn YYYY-MM) | trend + reconcile | Thu theo tháng không được publish. |
| `budget.{i}.{spentVnd,limitVnd,remainingVnd}` | `advisor_budget_arithmetic` (`CV:248-289`) | overview/scenario/budget, kỳ = tháng hiện tại | |
| `budget.{i}.category.{j}.*` | categoryLimits | intent budget | |
| `budget.{i}.averageRemainingPerDayVnd` | | intent scenario | |
| scenario keys | `savings_scenario` `CV:209-226`, `category_reduction` `CV:292-319`, `purchase_savings` `CV:238-245`, `scenario` Spring | | Thiếu label `recordedLiquidBalance` (`ADV:206-215`). |

#### 4.4 Lãng phí / lỗ hổng trong Advisor
- `debts`, `goals`, `comparisonCashflow` (Spring) được đọc nhưng **không metric nào dùng** ⇒ prompt bảo "phân biệt nghĩa vụ với chi linh hoạt" (`CV:194`) mà không có số nghĩa vụ.
- `snapshot.yesterday`, `last7Days`, `previousMonth` không dùng.
- `usedPercent`, `daysRemaining` tính ở `CV:258-286` nhưng **không thành metric**; `advisor_reply_issues` chỉ chấp nhận % có trong metric unit "%" (`CV:640-658`) ⇒ câu "đã dùng 85% hạn mức" bị `unverified_advisor_value` dù `_advisor_clause_error` đã kiểm đúng (`CV:1011-1021`). `averageRemainingPerDayVnd` chỉ được publish cho intent scenario.
- Các nhánh `advisor=True` của `numeric_text_error` (`CV:1044-1049, 1070-1104`) là mã chết trong luồng sản xuất (call site duy nhất `AA:5124` chỉ chạy khi không phải advisor).
- Advisor verifier không kiểm khoảng ngày, số đếm (`record_counts_supported`), wallet scope.
- `daysRemaining` Python = `end - as_of` (`CV:264`), Spring `daysRemaining` = `end - LocalDate.now()` (JVM zone, hiện `Asia/Ho_Chi_Minh` trong container `backend`) — chỉ lệch khi timezone người dùng khác.

---

### 5. Tóm tắt bảng "evidence vs verifiable" (luồng thường)

| Tool/section | Field Gemini thấy | Field có metric | Field có fact (label) |
|---|---|---|---|
| overview.cashflow | ~25 | 9 aggregate + 2/row | 7 (+share/highest/excludeExpense/so sánh khi reconcile) |
| overview.accounts | 11+ | 1 | 1 |
| overview.budgets | ~20 | 2 | 2 |
| overview.goals | 12 | 2 | 2 |
| overview.debts | ~20 | 3 | 3 |
| overview.snapshot | 37 | 25 | 0 (không label) |
| spending_profile | ~18 | 6 | 2 + 3 derived |
| get_budgets list | ~19/plan + items | 4/plan + 3/item + 4 counts | nhiều (ratio, remainingDerived, overageNames, categoryLimits) |

### 6. Phát hiện ưu tiên

1. `groupBy=week/year` không được thực thi (`TXS:1078-1080`) và nhãn tháng `YYYY-MM` của `byPeriod` bị projection xoá (`RS:33-34, 74`) ⇒ Gemini không trả lời được xu hướng theo tháng/tuần ở luồng thường; `byPeriod` cũng không có evidence.
2. Số âm (net âm, remaining âm) chỉ verify được ở dạng có dấu; câu tự nhiên "vượt X đ" / "chi vượt thu X đ" bị chặn.
3. `BudgetSummaryResponse.trends` là stub 0%/STABLE nhưng vẫn gửi cho Gemini (`BS:917-930`).
4. `get_spending_profile`: toàn thời gian, tiền gốc chưa quy đổi, phạm vi khác overview; persona/temporal/dining bị Spring lọc, findings bị Python lọc.
5. Advisor: debts/goals đọc mà không dùng; `usedPercent` tính mà không publish ⇒ % ngân sách luôn bị từ chối; `recordedLiquidBalance` không publish.
6. Dư nợ `total_remaining` bỏ trạng thái OVERDUE (`DebtRepository.java:136-139`).
7. `status=EXCEEDED` không bắt được ngân sách đã qua kỳ (COMPLETED che), `year/month` lọc theo startDate chứ không theo giao kỳ.
8. `overview.budgets.totalRemaining` không verify được, trong khi cùng số đó verify được qua `get_budgets summaryOnly`.
9. `snapshot.cashflow.requested/comparison` không có trong adapter evidence (`EV:31-35`).
10. Rủi ro 403/401 toàn tool: ví đã xóa còn giao dịch, nhóm đã rời, receipt >6144 ký tự (chưa xác minh bằng dữ liệu thật).
11. Path chết trong adapter: `summary.totalTarget` (goals), `summary.total_borrowing/total_lending/net_debt` (debts).
12. `findCurrentMonthBudget` trả `Optional` nhưng không có ràng buộc unique chống chồng lấn MONTHLY (chưa xác minh runtime).

## Phụ lục C – Audit READ-C: get_goals, get_debts, get_schedules, get_groups, get_group_finances

Phạm vi: chỉ đọc mã nguồn (repo D:\DATN), cộng `\d core.<table>` (chỉ schema) trên container `postgres`. Không gọi Gemini, không đọc dòng dữ liệu người dùng, không sửa file nào trong repo. Mã nguồn trong repo được coi là mã đang chạy. Mục nào chưa chạy thực tế để xác nhận được ghi là "chưa xác minh".

### Viết tắt đường dẫn

| Viết tắt | Đường dẫn |
|---|---|
| EX | backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java |
| REG | .../finai/tool/FinAiToolRegistry.java |
| EVJ | .../finai/tool/FinAiReadEvidence.java |
| CTRL | .../finai/controller/FinAiInternalToolController.java |
| REFS | .../finai/security/FinAiReadResourceRefs.java |
| RCPT | .../finai/security/FinAiReadReceiptService.java |
| FA | .../finai/security/FinAiFinalAuthorization.java |
| GS / GE | .../goal/service/GoalService.java / .../goal/entity/Goal.java |
| GR | .../goal/repository/GoalRepository.java |
| GLR / GSR | .../goal/dto/response/GoalListResponse.java / GoalSummaryResponse.java |
| DS / DE / DR | .../debt/service/DebtService.java / debt/entity/Debt.java / debt/repository/DebtRepository.java |
| DLR / DSR | .../debt/dto/response/DebtListResponse.java / SummaryResponse.java |
| SS / SR / SLR | .../schedule/service/ScheduleService.java / schedule/repository/ScheduleRepository.java / schedule/dto/response/ScheduleListResponse.java |
| GRS | .../group/service/GroupService.java |
| GES / GFS / GSS / CPS / FRS / GFCS / CWS | group/service/GroupExpenseService, GroupFundService, GroupSettlementService, ContributionPeriodService, FundReimbursementService, GroupFinanceConfigService, ChildWalletService |
| AA | pfm-ai-service/action_agent.py |
| RS | pfm-ai-service/finai_read_safety.py |
| EV | pfm-ai-service/finai_evidence.py |
| TR | pfm-ai-service/finai_typed_reply.py |
| CONV | pfm-ai-service/finai_conversation.py |

### 0. Pipeline chung (áp dụng cho cả 5 tool)

1. Python `BackendToolClient._send_read` POST `/api/internal/v1/finai/tools/{name}` với `{contextToken, arguments}` (AA:1911-1945). 400 → `InvalidToolArguments`; 401/403/404 → `ToolAccessError`; ≥500 → `ToolExecutionError` (AA:1938-1943).
2. Spring CTRL:32-41: `tokens.verify` → `verifyReadScope` (scope PERSONAL/CHILD_SELF phải khớp việc user có child wallet, EX:104-108) → `verifyReadResource` (chỉ get_group_finances kiểm tra membership qua `groupService.getGroupDetail`, EX:110-113) → `executeRead` (readOnly, REPEATABLE_READ, EX:179-180) → kiểm tra lại token, scope và resource → `withReceipt`.
3. `registry.validate` chỉ kiểm tra tên tham số lạ hoặc tham số bắt buộc bị thiếu (REG:359-368). Không kiểm tra kiểu, enum hay min/max theo JSON schema. Kiểu và giá trị được ép tại các helper `uuid/date/integer/bool/enumValue/string` (EX:1762-1814).
4. Envelope `{status, tool, data, evidence}`. Evidence do `FinAiReadEvidence.describe` dựng (EVJ:16-135). `withReceipt` gắn receipt HMAC TTL 120 s (RCPT:148-162), có danh sách ResourceRef (REFS:17-88).
5. Python `ReadMemo.call` (RS:160-180): cache theo `wire_key` (riêng get_group_finances không cache, RS:165), `EvidenceRegistry.ingest` tạo facet/metric (EV:152-175).
6. Dữ liệu gửi Gemini (chế độ hội thoại, mặc định `FINAI_GEMINI_CONVERSATION_ENABLED=true`, main.py:920; container không đặt biến này): `_model_read_packet` (AA:5291-5301) → `conversation.read_packet` (CONV:144-185). Packet gồm:
   - `aliases.mask(data)` (RS:89-103): chỉ các key thuộc `RESOURCE_FIELDS` (RS:79-81) được đổi thành `ref_xxx`.
   - `tool_projection(..., complete=True)` (RS:59-76): bỏ key thuộc `NO_MODEL_FIELDS` (RS:36-38: description, note, fullName, email, creditor_name, debtor_name…) và key chứa `token|secret|password|authorization|api.?key|hmac|receipt|provenance`. Chuỗi chỉ được giữ khi key thuộc `LABEL_FIELDS` (name, category, categoryName, accountName, childName, title; qua `safe_label`) hoặc khớp `TYPED_STRING` (ENUM_IN_HOA, UUID, ref_, ngày ISO). Mọi chuỗi tự do khác thành `null`. Số và bool giữ nguyên.
   - `coverage` (danh sách facet), `facts` (`offered_facts` → `collect_facts`, TR:141-383).
   - Toàn bộ packet giới hạn 50.000 byte. Vượt giới hạn thì `data=null` và `status=PAYLOAD_LIMIT` (CONV:180-183). Ngân sách 50 KB dùng chung cho cả lượt (AA:5296; CONV:419-424).
   - Nhánh cũ (khi `exchange is None`): `json.dumps(tool_projection(result))[:50_000]` không complete. Nhánh này cắt list ở 50 phần tử, depth 8, không alias UUID, và cắt chuỗi JSON giữa chừng (AA:4763-4765). Hiện không hoạt động vì cờ mặc định là true.
7. Prompt (CONV:20-71): "Dùng nguyên các con số trong dữ liệu và mục facts. Không tự cộng nhóm, trừ, chia hay tính tỷ trọng, phần trăm khi dữ liệu chưa cung cấp sẵn giá trị đó" (CONV:38). Context có `today` và `timezone` (AA:4977-4983) nhưng không có userId của người hỏi.
8. Verifier `financial_text_error` (CONV:676-713):
   - `numeric_text_error` (CONV:1042-1118): mỗi số kèm đơn vị tiền hoặc % trong câu trả lời phải thuộc tập `amounts/ratios` (`numeric_evidence`, CONV:857-934). Tập này gồm mọi metric MONEY VND của mọi facet, mọi fact dạng tiền/%, và hiệu số cho các cặp (totalAmount,spentAmount), (targetAmount,currentAmount), (borrowing.total_remaining,lending.total_remaining).
   - `record_counts_supported` (CONV:796-840) chỉ nhận các đơn vị đếm `vi tre|vi|ngan sach|muc tieu|khoan no|lich|nhom|danh muc|giao dich` (CONV:785-791).
   - Số không có đơn vị (ngày, tháng, kỳ, thành viên…) không được kiểm tra. Ngày chỉ được kiểm tra trong cụm "từ … đến …" (CONV:697-712).
   - Verifier chỉ kiểm tra giá trị có thuộc tập hay không, không gắn giá trị với đối tượng cụ thể (trừ tên ví, CONV:716-753). Một số đúng có thể bị gán nhầm cho mục tiêu, khoản nợ hoặc thành viên khác mà vẫn qua kiểm tra.
9. Final Authorization (FA:33-55): kiểm tra header observation, receipts (≤18), khóa session, rồi `check` từng ResourceRef còn hiệu lực và thuộc người dùng hoặc nhóm (FA:146-183). Kiểm tra theo từng phần dòng (FA:72-102).

---

### 1. get_goals

#### 1.1 Mục đích và input
- Spring: `status ∈ {IN_PROGRESS, ACHIEVED, CANCELLED, FAILED}`, `summaryOnly: boolean` (REG:63-65).
- Python `GetGoalsArgs` khớp với Spring (AA:188-191). Spec Python ghi "savings and financial goals…" (AA:562).
- Không khớp và lỗi:
  - Spring bỏ qua `status` khi `summaryOnly=true` và trả `getGoalsSummary` (EX:199-201).
  - Python chỉ đổi `summaryOnly→false` khi có status ở vòng gọi tool chính (`ignored_by_summary`, AA:4716-4722). Nhánh bổ sung `_continue_prepared_turn` (AA:5381-5383) không chuẩn hóa như vậy. Khi đó packet gửi Gemini vẫn ghi `filters.status`, còn dữ liệu là tổng toàn bộ mục tiêu. Evidence đúng (filters `{}`, EVJ:80-81), nhưng `filters` trong packet gây hiểu nhầm.
  - `FAILED` có trong enum nhưng không chỗ nào trong backend gán trạng thái này (grep `GoalStatus.FAILED` = 0 kết quả). Lọc FAILED luôn trả rỗng.

#### 1.2 Bảng, entity, repo, service
- Bảng `core.goals`, xem bằng `\d` (cột id, user_id, group_id, name, goal_type, target_amount numeric(19,4), current_amount, currency_code, target_date, status, priority, auto_save_*, account_id, description, icon, color, next_contribution_date, completed_*, actual_amount_used, version, deleted_at).
- Entity GE:21-123. Các giá trị dẫn xuất: `getRemaining` (GE:140), `getPercentageComplete` (GE:146), `getDaysRemaining` kẹp về 0 khi đã quá hạn (GE:155-159), `getSuggestedMonthlySaving` (GE:171).
- Repo: `findAllByUserId` và `findByUserIdAndStatus` lọc deleted, sắp createdAt DESC. `calculateTotalTarget/Saved` cộng mọi mục tiêu chưa xóa, kể cả CANCELLED và ACHIEVED. `getSummaryByType` (GR:27-77).
- Service: `getGoals` GS:143-171, `getGoalsSummary` GS:647-698, `mapToSummaryItem` GS:701-715. `mapToResponse` (GS:717-777) chỉ dùng cho chi tiết, get_goals không gọi.
- Executor: `readGoalList` gắn thêm `currencyCode` (EX:249-263). `reportGoalIds` (mọi goal) được thêm khi `summaryOnly=true` (EX:222-226). `sourceClosure` (EX:242-244).

#### 1.3 Bảng trường

Chế độ list (`summaryOnly=false`): `data = {goals[], summary{}}`. Chế độ summary: `data = {summary{}, byType[]}`.

| Business field | DB/derived | Spring JSON path | Python nhận | Python bỏ/cắt (lý do) | Gửi Gemini | Evidence metric | Verifier kiểm được | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| id | goals.id | goals[].id | có | đổi thành `ref_` (RESOURCE_FIELDS) | ref_ | – | – | REFS:48 ghi GOAL ref |
| Tên | name | goals[].name | có | safe_label | có | – | fact `r{i}.name` (TR:292) | |
| Loại | goal_type | goals[].goalType | có | – | ENUM | – | không | |
| Đích | target_amount | goals[].targetAmount | có | – | có | `targetAmount` theo dòng (EV:74) | có | |
| Đã góp | current_amount | goals[].currentAmount | có | – | có | `currentAmount` theo dòng | có | |
| Còn lại | derived getRemaining | không có trong GoalSummaryItem | – | – | không | ROWS khai báo `remaining` (EV:74) nhưng không bao giờ tồn tại | Có, gián tiếp qua hiệu target−current (CONV:918-923) | Prompt cấm Gemini tự trừ, nhưng verifier chấp nhận kết quả phép trừ |
| % tiến độ | derived | goals[].percentageComplete | có | – | có (số) | không phải metric | Có qua fact Python `r{i}.ratio` "Tiến độ" làm tròn .01 (TR:309-323) và `_rounded_matches` | Hai bên tính trùng nhau, Python không dùng số của Spring |
| Trạng thái | status | goals[].status | có | – | ENUM | – | fact status | |
| Hạn | target_date | goals[].targetDate | có | – | ISO | – | fact "Hạn mục tiêu" | |
| Số ngày còn lại | derived (kẹp 0) | goals[].daysRemaining | có | – | số | không | Không (số không đơn vị) | Mục tiêu quá hạn hiện 0, không có cờ overdue |
| Icon / màu | icon, color | goals[].icon/color | có | chuỗi tự do thành null | không | – | – | |
| Tiền tệ | currency_code | goals[].currencyCode (EX:258-259) | có | – | VND | row currency | – | |
| Ưu tiên, mô tả, auto-save, next_contribution_date, account_id, completed_*, actual_amount_used, suggestedMonthlySaving, onTrack, expectedAmountByNow, completionForecastDate | DB/derived | KHÔNG trả (chỉ có trong GoalResponse, GS:717-777) | – | – | không | – | – | Bị bỏ ngay từ Spring |
| summary.totalGoals | size(list đã lọc) | summary.totalGoals | có | – | có | không | không | Ngữ nghĩa lệch: tính theo list đã lọc (GS:161) |
| summary.inProgress/completed | count toàn bộ | summary.* | có | – | có | không | không | Không theo bộ lọc |
| summary.totalTarget/totalSaved | SUM toàn bộ, kể cả CANCELLED | summary.* (GS:155-156) | có | – | có | KHÔNG (adapter goalList có paths rỗng, EV:48) | Không, nếu khác với tổng dòng | Không theo bộ lọc. Trùng tên với overview |
| [summary] summary.totalTargetAmount/totalSaved/overallProgress/onTrack/behindSchedule | GS:647-679 | summary.* | có | – | có | `summary.totalSaved`, `summary.totalTargetAmount` (EV:49) | tiền: có. overallProgress, onTrack: không | onTrack tính theo tiến độ tuyến tính từ createdAt (GS:800-808) |
| [summary] byType[] | GR getSummaryByType | byType[].{type,count,totalTarget,totalSaved} | có | – | có | không | không | |

#### 1.4 Dữ liệu hữu ích bị bỏ phí
- Spring đã tính sẵn `remaining`, `suggestedMonthlySaving`, `progress.onTrack/expectedAmountByNow/aheadBehind/completionForecastDate`, `priority`, `autoSave` trong `GoalResponse` (GS:717-777), nhưng get_goals list dùng `GoalSummaryItem` (GLR:19-31) nên không có các trường này.
- `percentageComplete` có trong packet nhưng không thành metric, nên Python tính lại.
- `summary.totalTarget/totalSaved` của list không thành metric.
- `byType` không thành metric.
- `goals.account_id` (ví liên kết) không trả.

#### 1.5 Phép tính Gemini phải tự làm
- Còn thiếu = target − current. Không có sẵn trong data. Prompt cấm tự trừ, nhưng verifier chấp nhận.
- Số tháng đến hạn, mức cần góp mỗi tháng: không có trong data. Số không đơn vị nên không được kiểm. Nếu ghi bằng tiền ("cần góp 2.000.000đ/tháng") thì bị loại `unsupported_financial_value` (CONV:1110-1113).
- Đúng/chậm tiến độ cho từng mục tiêu: không có. Chỉ có tổng đếm ở chế độ summary.
- Quá hạn: phải tự so `targetDate` với `today`. `daysRemaining=0` gây hiểu nhầm.
- Tổng đã góp hoặc tổng đích theo bộ lọc: Python tự tính `all.currentAmount/targetAmount` (TR:352-356). `numeric_evidence` thêm tổng currentAmount (CONV:907-909).

#### 1.6 Metric
- Spring tính nhưng Python bỏ qua: `percentageComplete`, `daysRemaining`, `summary.totalGoals/inProgress/completed/totalTarget/totalSaved` (list), `overallProgress`, `onTrack`, `behindSchedule`, `byType.*`.
- Python tự tính: `ratio` Tiến độ, `all.currentAmount`, `all.targetAmount` (TR:309-356); "Còn cần góp" `REMAINING_TARGET` trong `goal_rows_reply` (RS:658-672, chỉ đường trả lời tất định `verified_reply`); tổng currentAmount (CONV:907-909); hiệu target−current (CONV:918-923). Các hiệu số và tổng này nằm trong verifier nhưng không được gửi cho Gemini dưới dạng fact. Gemini bị cấm tự tính, nên trên thực tế không dùng được.

#### 1.7 Trùng với tool khác
- `get_financial_overview sections=[goals]` gọi đúng `goalService.getGoalsSummary` (EX:620). Profile `goals` dùng cùng paths (EV:40). `reportGoalIds` cũng được thêm (EX:223).
- Route trẻ em "child_wallet_savings" gọi get_goals và get_child_wallet_info (AA:1724-1727).

#### 1.8 Phân trang, giới hạn, phạm vi
- Không phân trang. Trả mọi mục tiêu chưa xóa của user trong 1 lần gọi. Không có bộ lọc kỳ hay loại.
- Python không cắt list (complete), chỉ bị giới hạn 50 KB.
- Evidence: list EXHAUSTIVE, summary AGGREGATE (EVJ:80-81).
- Server timezone là Asia/Ho_Chi_Minh (kiểm tra bằng `date` trong container), nên `daysRemaining` dùng giờ VN.

#### 1.9 Phân quyền
- Sở hữu theo `userId` từ capability (GR:27-33). CHILD_SELF vẫn gọi được get_goals với mục tiêu của chính tài khoản trẻ.
- REFS:48 thêm GOAL ref cho từng dòng. Summary thêm `reportGoalIds` (REFS:64).
- FA kiểm tra `goals.user_id=? AND deleted_at IS NULL` (FA:158-159). Ở chế độ summary, nếu bất kỳ mục tiêu nào bị xóa giữa lúc đọc và lúc publish thì cả phần đó bị từ chối hoặc chỉ hiện LIMITED.

---

### 2. get_debts

#### 2.1 Mục đích và input
- Spring: `debtType ∈ {BORROWING, LENDING}`, `status ∈ {ACTIVE, PAID_OFF, OVERDUE, CANCELLED}`, `fromDate/toDate`, `summaryOnly` (REG:66-71).
- Python `GetDebtsArgs` khớp, nhưng ngày chỉ là `str` không kiểm định dạng; Spring kiểm (AA:194-200).
- Ba chế độ (EX:715-753):
  - (a) `summaryOnly` và không có bộ lọc → `DebtService.getSummary`.
  - (b) list.
  - (c) lịch (from/to ≤ 366 ngày) → `debtCalendarOccurrences`.
- Mô tả tool ghi "overdue state", nhưng không trường nào thể hiện quá hạn. Trạng thái `OVERDUE` chỉ được gán trong `Debt.updateStatus()` khi ghi nhận thanh toán (DE:323-333; gọi từ DS:217, TransactionService:766/787). `findDebtsToUpdateToOverdue` (DR:198) không có nơi nào gọi. Hệ quả: lọc `status=OVERDUE` gần như luôn rỗng, còn khoản đã quá hạn mà chưa trả lần nào vẫn ở ACTIVE.

#### 2.2 Bảng, entity, repo, service
- `core.debts` (`\d`): có cả `counterparty_name` và `remaining_amount` (cột cũ). Entity không ánh xạ hai cột này; `remaining` được tính lại (DE:233).
- `debt_payments` (principal_paid, interest_paid, payment_date…) không được đọc.
- Entity DE: `getRemainingAmount = principal − (paid − interestPaid)` (DE:233), `getPercentagePaid` (DE:240), `getMonthsRemaining` (DE:253), `isOverdue` (DE:313).
- Repo DR:37-153. Service: `getDebts` DS:133-171, `getSummary` DS:469-510, `calculateTypeSummary` DS:569-592, `mapToSummaryItem` DS:696-714.

#### 2.3 Lỗi tính toán phía Spring
- `calculateTypeSummary` gọi `countByTypeAndStatus(userId, type, null)` (DS:570). Query dùng `d.status = :status` (DR:102-108). So sánh với NULL nên gần như chắc chắn `total_count` luôn bằng 0 (chưa xác minh runtime).
- `total_remaining`, `summary.total_borrowing/lending` chỉ cộng status=ACTIVE (DS:565-567, DR:136-139). Khoản OVERDUE bị loại khỏi tổng còn nợ.
- `total_principal`, `total_paid`, `total_interest_paid` cộng mọi trạng thái, kể cả PAID_OFF và CANCELLED (DR:115-131).
- `monthly_payment` chỉ tính BORROWING, MONTHLY, ACTIVE (DR:148-153).
- `debt_to_asset_ratio` luôn null (DS:485).
- `upcoming_payments` lấy ACTIVE với `next_payment_date` trong 30 ngày; tên đối tác dùng `getRelatedPartyName()` nhưng gán vào key `creditor_name`, kể cả khi là LENDING (DS:491-503).
- Ở list, `summary` (DLR:83-92) là tổng toàn bộ, không theo bộ lọc. Evidence có ghi chú điều này (EVJ:89-90).

#### 2.4 Bảng trường

| Business field | DB/derived | Spring JSON path | Python nhận | Python bỏ (lý do) | Gửi Gemini | Evidence metric | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| id | id | debts[].id / calendarOccurrences[].debtId / upcoming_payments[].debt_id | có | id và debtId thành ref_. **`debt_id` (summary) KHÔNG được alias** (không thuộc RESOURCE_FIELDS), UUID thô đi qua TYPED_STRING | ref_ / UUID thô | – | – | Rò ID nội bộ ra Gemini và không nối được với ref_ |
| Chiều nợ | debt_type | debts[].debt_type | có | – | ENUM | – | fact Chiều nợ (TR:297-301); payable/receivableCount (TR:209-214) | |
| Người cho vay / người vay | creditor_name/debtor_name | debts[].creditor_name/debtor_name | có | **bị loại** (NO_MODEL_FIELDS, RS:36-38) | KHÔNG | – | Fact chỉ dùng tên làm public_subject (TR:278-282); subject = "Nợ phải trả N" | Gemini không biết khoản nào nợ ai. Trả lời tất định có tên (RS:303-306) |
| Liên hệ (phone/email), note, description, attachment | DB | không trả | – | – | – | – | – | |
| Gốc | principal_amount | debts[].principal_amount | có | – | có | `principal_amount` (EV:75) | có | |
| Đã trả (gốc+lãi) | paid_amount | debts[].paid_amount | có | – | có | KHÔNG | Không, trừ khi trùng principalPaid | |
| Lãi đã trả | interest_paid | không trả ở list. Summary: `*.total_interest_paid` | – | – | chỉ summary | không | không | |
| Còn nợ | derived | debts[].remaining | có | – | có | `remaining` | có | |
| % đã trả | derived int, làm tròn 0 số lẻ | debts[].percentage_paid | có | – | có | không | Python tính "Tỷ lệ gốc đã trả" 2 số lẻ (TR:309-323); `_rounded_matches` chấp nhận số Spring | Hai bên tính trùng nhau |
| Lãi suất, loại lãi | interest_rate, interest_type | không trả | – | – | – | – | – | Không trả lời được về lãi |
| Trạng thái | status | debts[].status | có | – | ENUM | – | fact | OVERDUE gần như không bao giờ xuất hiện (xem 2.1) |
| Ngày bắt đầu / đáo hạn | start_date/due_date | debts[].start_date/due_date | có | – | ISO | – | fact (map snake_case, TR:297-301) | |
| Kỳ trả tiếp | next_payment_date | debts[].next_payment_date | có | – | ISO | không | không (không map) | |
| Số tiền mỗi kỳ | payment_amount | debts[].payment_amount = monthly_payment = next_payment_amount (DS:710-713) | có (3 bản sao) | – | có | KHÔNG | không | `monthly_payment` sai tên khi tần suất không phải MONTHLY |
| Tần suất | payment_frequency | debts[].payment_frequency | có | – | ENUM | – | – | |
| Số tháng còn lại | derived | không trả ở list | – | – | – | – | – | |
| Tiền tệ | currency_code | debts[].currencyCode (EX:731-740), chỉ ở list | có | – | VND | row currency | – | Chế độ lịch không gắn currencyCode |
| summary.total_borrowing/lending/net_debt | ACTIVE | summary.* | có | – | có | debtSummary (EV:52-53) | có | Bỏ OVERDUE |
| [summary] borrowing/lending.total_count/active_count | DS:570-571 | | có | – | có | không | Đếm "khoản nợ" kiểm bằng recordCount của debtList, không bằng trường này | total_count luôn = 0 (bug) |
| [summary] *.total_principal/total_paid/total_interest_paid/monthly_payment | DR:115-153 | | có | – | có | KHÔNG | Bị loại khi Gemini nêu | |
| [summary] *.total_remaining, net_position.net_debt | | | có | – | có | có (EV:53) | có, kèm hiệu borrowing−lending (CONV:920) | |
| [summary] upcoming_payments[].{creditor_name,amount,due_date,days_until} | DS:491-503 | | có | creditor_name bị bỏ | amount, due_date, days_until | KHÔNG | Bị loại khi Gemini nêu số tiền | |
| [lịch] calendarOccurrences[].{debtId,debtType,title,dueDate,amount,direction,status,occurrenceNumber} | EX:795-811 | | có | title giữ (LABEL_FIELDS) | có | `amount` theo dòng, `calendarOccurrenceCount` (EV:54) | có | |
| [lịch] debts[] (POJO, snake_case) | EX:748 | | có | creditor/debtor bị bỏ | có | không có facet (chỉ có profile debtCalendar) | không | |

#### 2.5 Dữ liệu hữu ích bị bỏ phí
- Tên đối tác (bị chặn hoàn toàn với Gemini).
- `paid_amount`, `payment_amount`, `next_payment_date`: không thành metric hoặc fact.
- Lãi suất và lãi đã trả: không trả.
- `debt_payments` (lịch sử thanh toán): không đọc.
- `months_remaining`: không trả.
- Toàn bộ summary trừ 3 tổng còn nợ: không thành metric.
- Cột DB `counterparty_name` và `remaining_amount` bị bỏ qua.

#### 2.6 Phép tính Gemini phải tự làm
- Tổng phải thu và phải trả: có sẵn (ACTIVE).
- Quá hạn: phải tự so `due_date < today` và tự đếm. Không có cờ hay số đếm.
- Gốc đã trả: Python cung cấp fact `principalPaid`.
- Lãi đã trả theo từng khoản: không có dữ liệu.
- Kỳ trả tiếp theo và số tiền: có trường nhưng không verify được, nên câu nêu số tiền bị loại.
- Tổng cần trả trong tháng tới: chỉ có `borrowing.monthly_payment` (không phải metric) hoặc tự cộng `upcoming_payments`. Cả hai cách đều bị loại.
- Số tháng còn lại: không có.

#### 2.7 Metric
- Spring tính nhưng Python bỏ: `percentage_paid`, `paid_amount`, `payment_amount`, `next_payment_amount`, `monthly_payment`, `total_principal`, `total_paid`, `total_interest_paid`, `active_count`, `upcoming_payments[].amount/days_until`.
- Python tự tính: `principalPaid`, ratio (TR:309-323), `payableCount/receivableCount` (TR:209-214), hiệu borrowing−lending (CONV:920, RS:268-276).

#### 2.8 Trùng với tool khác
- `get_financial_overview sections=[debts]` cũng gọi `debtService.getSummary` (EX:621), dùng cùng paths (EV:41-42).
- `conflicting_metrics` đối chiếu các tổng giữa hai nguồn (RS:704-735).
- Lịch tài chính = get_schedules ∪ get_debts (AA:611, AA:2318-2325; finai_planning.py:79-80).

#### 2.9 Phân trang, giới hạn
- Không phân trang. Mọi khoản nợ chưa xóa trả trong 1 lần gọi.
- Lịch: cửa sổ ≤ 366 ngày (EX:721-722). Tối đa round(basis/amount) kỳ, mặc định 60; tối đa 12 kỳ nếu không có due_date (EX:776-789). Kỳ đầu tính từ `next_payment_date`, nên các kỳ quá hạn trước đó không xuất hiện.
- Lỗi xác minh lịch: `debtCalendarOccurrences` tạo occurrence cho cả khoản PAID_OFF và CANCELLED chưa xóa (vì `getDebts(userId,null,null)`). Với khoản đã trả hết (remaining=0), `firstAmount` lấy principal (EX:763-764). Sau đó `calendar_events` từ chối mọi dòng có status ngoài {ACTIVE, OVERDUE} (RS:789-791), khiến cả câu trả lời lịch thành `UNVERIFIED_REPLY` (RS:812-813). Chưa xác minh runtime.

#### 2.10 Phân quyền
- Sở hữu theo `d.user.id` (DR:37-63).
- REFS:49-52 lấy ref DEBT từ `debts` và `calendarOccurrences`. `reportDebtIds` (toàn bộ khoản nợ) được thêm khi không có ngày (EX:227-231; REFS:65).
- FA kiểm tra `debts.user_id` và deleted_at (FA:162-163).

---

### 3. get_schedules

#### 3.1 Mục đích và input
- Spring: `status` và `scheduleType` là chuỗi tự do maxLength 30; `fromDate/toDate`; `search` ≤ 200; `page ≥ 1`; `pageSize` 1..50 (REG:72-79).
- Python `GetSchedulesArgs` khớp, cũng là chuỗi tự do không có enum (AA:203-211).
- Service dùng `ScheduleStatus.valueOf(status)` và `ScheduleType.valueOf` phân biệt hoa thường (SS:147-184). Giá trị sai hoặc chữ thường gây `IllegalArgumentException` → 400 → `INVALID_ARGUMENTS`. Enum hợp lệ: ACTIVE, PAUSED, COMPLETED, CANCELLED / TRANSACTION, REMINDER.
- Khi có `search`, `scheduleType` bị bỏ qua (SS:147-157), nhưng evidence vẫn ghi filter scheduleType (EVJ:96). Evidence sai so với truy vấn thực tế.
- Chế độ kỳ (from/to ≤ 366 ngày) bỏ qua status, scheduleType và search, chỉ lấy ACTIVE (EX:701-709; SS:190-198). Evidence ghi `status=ACTIVE` (EVJ:95).

#### 3.2 Bảng, entity, repo, service
- `core.schedules` (`\d`): template_amount numeric(19,4), executed_count, skipped_count, failed_count, total_occurrences, last_executed_at, paused_at, pause_reason, reminder_message, notification_*.
- `core.schedule_occurrences` (scheduled_date, status, executed_at, skip_reason, failure_reason…) **không được đọc**.
- Repo: `findByUserId` (SR:43-44); `findUpcomingByUserIdAndDateRange` lọc `nextOccurrenceDate BETWEEN` và status (SR:46-49).
- Service: `getSchedules` SS:138-187, `getUpcomingSchedules` SS:190-198, `mapToScheduleListResponse` SS:771-810.
- Executor: `readSchedules` (EX:697-713). Sắp theo `page(args, sortField)` **DESC** (EX:834-838): chế độ kỳ theo nextOccurrenceDate giảm dần, list theo createdAt giảm dần.

#### 3.3 Bảng trường

| Business field | DB | Spring path | Python nhận | Bỏ/cắt | Gửi Gemini | Metric | Verifier | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| id | id bigint | content[].id | có | không alias (số nguyên) | số | – | Đếm id (RS:774-779) | REFS:54-61: SCHEDULE ref = UUID(0,id) |
| Tên | name | content[].name | có | safe_label | có | – | fact Tên | |
| Loại | schedule_type | content[].schedule_type | có | – | ENUM | – | – | |
| Mô tả lặp | recurrence_text | content[].recurrence_text | có | **null** (chuỗi tự do) | KHÔNG | – | – | "Hàng tháng ngày 5" bị mất |
| RRULE | recurrence_rule | content[].recurrence_rule | có | **null** (`FREQ=…;` không khớp TYPED_STRING) | KHÔNG | – | – | Gemini không biết tần suất |
| Lần tới | next_occurrence_date | content[].next_occurrence | có | – | ISO | – | Không: fact chỉ map `nextOccurrenceDate`, wire là `next_occurrence` (TR:292-295) | Lệch tên trường |
| Bắt đầu / kết thúc | start_date/end_date | content[].start_date/end_date | có | – | ISO | – | Không (fact map camelCase) | |
| Trạng thái | status | content[].status | có | – | ENUM | – | fact | |
| Loại GD mẫu | template_transaction_type | transaction_template.type | có | – | ENUM | – | – | |
| Số tiền mẫu | template_amount | transaction_template.amount, kiểu **String** (SLR:73; SS:792-793) | có (chuỗi "1500000.0000") | **null** (chuỗi số không khớp TYPED_STRING) | KHÔNG | KHÔNG | Bị loại khi nêu | Gemini không có số tiền lịch định kỳ |
| Danh mục mẫu | template_category_id→name | transaction_template.category | có | safe_label (key "category") | có | – | – | |
| Ví mẫu | template_account_id→name | transaction_template.account | có | **null** ("account" không thuộc LABEL_FIELDS) | KHÔNG | – | – | |
| Đã thực hiện | executed_count | content[].total_executed | có | – | số | – | – | |
| Lần chạy cuối | last_executed_at | content[].last_executed | có | – | ISO | – | – | |
| Bỏ qua, lỗi, tổng kỳ, tạm dừng, lý do, nhắc nhở, auto_execute, thông báo | DB | không trả | – | – | – | – | – | |
| totalElements | count | totalElements (Page hoặc Map) | có | – | có | `totalElements` (PAGE, EV:216-218), `scheduleCount` (chế độ kỳ, EV:56; EVJ:98-100) | Có: đơn vị "lich" (CONV:785-791) | Chế độ kỳ: đếm **số lịch** có lần tới trong cửa sổ, không phải số lần xảy ra |
| period, number, size, countSource | EX:706-709 | | có | – | có | – | Dùng trong calendar_events (RS:766-772) | |

#### 3.4 Bỏ phí và phép tính Gemini phải tự làm
- Bỏ phí: số tiền, tần suất, ví, lịch sử occurrence (đã chạy, bỏ qua, lỗi), quá hạn.
- Gemini phải tự liệt kê các lần lặp trong khoảng thời gian. Không có RRULE nên không làm được: một lịch tháng trong cửa sổ 3 tháng chỉ hiện 1 lần (theo next_occurrence).
- Lịch quá hạn (next_occurrence < today, chưa thực thi) bị loại khỏi chế độ kỳ (SR:46-48).
- Tổng tiền định kỳ phải chi: không có dữ liệu.

#### 3.5 Metric
- Spring tính nhưng bị bỏ: `total_executed` (chỉ hiển thị).
- Python tính: `calendar_events` và `calendar_reply` đếm trong đường tất định (RS:747-835).

#### 3.6 Trùng và phân trang
- Trùng với get_debts ở lịch tài chính.
- Tối đa 50 bản ghi/trang. Không lấy được toàn bộ quá 50 trong 1 lần gọi. finai_planning dùng pageSize 50 (finai_planning.py:79).
- Do sắp DESC, các lịch gần nhất có thể nằm ở trang cuối.
- `calendar_events` yêu cầu `page=1` (RS:758-760).

#### 3.7 Phân quyền
- Sở hữu `s.user.id` (SR:43-49). SCHEDULE ref (REFS:54-61). FA kiểm tra `schedules.user_id` (FA:164-165).

---

### 4. get_groups

#### 4.1 Input
- Spring: `page`, `pageSize ≤ 50`, `countOnly` (REG:80-83). Python khớp (AA:214-218).
- `countOnly`: tối đa 60 nhóm, đọc 2 trang 50, có kiểm tra tính nhất quán (EX:411-428). Python tự bật `countOnly` khi câu hỏi đếm nhóm (AA:5262-5264).

#### 4.2 Bảng, repo, service
- `core.groups`, `group_members`. `GroupRepository.findByUserId` JOIN member, lọc deleted, **bao gồm ARCHIVED** (GroupRepository:33-37).
- `GroupService.getGroups` (GRS:124-131), `buildGroupResponse` (GRS:735-766). Các truy vấn N+1 cho mỗi nhóm: countByGroupId, childWalletRepository.countByGroupId, sumAmountByGroupId, `calculateMemberBalance` (GRS:641-657, tải toàn bộ chi phí nhóm qua `Pageable.unpaged()`).

#### 4.3 Bảng trường

| Field | Nguồn | Spring path | Gửi Gemini | Metric | Verifier | Ghi chú |
|---|---|---|---|---|---|---|
| id | groups.id | content[].id | ref_ | – | recordCount | REFS:41-43 GROUP ref |
| name | name | content[].name | label | – | fact Tên | |
| description | | content[].description | **bỏ** (NO_MODEL) | | | |
| groupType, status, baseCurrency, myRole | | | ENUM | – | – | |
| ownerId | owner_id | content[].ownerId | **UUID thô** (không thuộc RESOURCE_FIELDS) | – | – | Không so được với ref_ |
| memberCount, childWalletCount, unreadMessageCount | count | | số | không | Không: "thành viên" không phải đơn vị đếm được kiểm | childWalletCount dùng cho fact `managedChildCount` khi countOnly (TR:204-208) |
| totalExpenses | SUM mọi chi phí nhóm (gồm quỹ) | | số | KHÔNG | Bị loại khi nêu | |
| myBalance | paid−owed±settlement (GRS:641-657) | | số | KHÔNG | Bị loại khi nêu | Số "tôi đang nợ hoặc được nợ" không verify được |
| avatarKey, lastActivityAt, createdAt, notificationEnabled, version | | | avatarKey bỏ, phần còn lại giữ | – | – | |
| totalElements, number, size… | Page | | có | `totalElements` chỉ khi trang chứa đủ (EV:216-218) | Có: đơn vị "nhom" | countOnly là EXHAUSTIVE nên không có metric totalElements; dùng `recordCount` (TR:199-208) |

Ghi chú: Page được serialize kiểu DIRECT (giá trị mặc định của `EnableSpringDataWebSupport.pageSerializationMode` trong spring-data-commons 4.1.1, đọc từ jar). Shape thực tế lúc chạy chưa xác minh.

#### 4.4 Bỏ phí, tự tính, trùng, phân quyền
- Bỏ phí: myBalance, totalExpenses, memberCount không thành metric. Gemini không nói được "bạn đang nợ nhóm X bao nhiêu" một cách verify được.
- Trùng: overview của get_group_finances lặp lại `group` (GroupDetailResponse cũng có myBalance, totalExpenses, totalSettlements).
- Phân quyền: membership qua JOIN. FA kiểm tra GROUP JOIN group_members (FA:168-171).

---

### 5. get_group_finances

#### 5.1 Input
- Spring: `groupId` (bắt buộc), `section` (bắt buộc) ∈ {overview, members, expenses, balances, fund, contribution_periods, reimbursements, settlements, child_wallets}, `year`, `month`, `status`, `page`, `pageSize ≤ 50` (REG:84-91).
- Python khớp. `groupId: str` được kiểm UUID khi resolve alias (AA:221-229; RS:105-117).
- `year/month` chỉ có tác dụng với overview. `status` chỉ có tác dụng với settlements (`SettlementStatus.valueOf(upper)`, GSS:110). Các section khác bỏ qua im lặng.
- Router và `_bound_read_args` tự chọn groupId theo tên nhóm và section child_wallets/fund (AA:4701-4708; AA:5273-5288).

#### 5.2 Luồng và phân quyền chung
- `verifyReadResource` gọi `getGroupDetail`: `findGroupOrThrow` ném `NoSuchElementException` (→ 500 qua handler `Exception`), còn `validateMemberAccess` ném `SecurityException` (→ 403) (GRS:612-621). Nhóm không tồn tại và nhóm không có quyền cho mã lỗi khác nhau: 500 (Python ghi nhận "error") so với 403 (ToolAccessError, hủy lượt).
- `executeRead` gọi lại `getGroupDetail` (EX:187-188). Mỗi service tự kiểm tra member lần nữa.
- **Không có kiểm tra vai trò** (OWNER/ADMIN/MEMBER, child profile) cho bất kỳ section READ nào. Cột `group_members.can_view_family_expenses` và `child_wallets.privacy_level` không được dùng để lọc khi đọc (grep chỉ thấy ở DTO và lúc ghi).
- Spring không chặn scope CHILD_SELF với get_group_finances (EX:104-120). Chỉ router Python loại các tool nhóm ở một số route (AA:1563-1565). Chưa xác minh mọi nhánh.
- Receipt chỉ có ref GROUP (EVJ:104; REFS:29), cộng GROUP_CHILD_WALLET cho child_wallets (REFS:33-39). FA chỉ kiểm tra lại membership nhóm và ví trẻ (FA:168-178).

#### 5.3 Theo từng section

##### overview (EX:658-668)
- `data = {group: GroupDetailResponse, balances: BalanceResponse, monthlyStatistics, financeConfig, activeContributionPeriod}`. Evidence AGGREGATE `overview`, filters year/month (EVJ:106-114). Metric chỉ có `monthlyStatistics.totalIncome/totalExpense` (EV:59).
- `getMonthlyStatistics` (GFS:300-380):
  - totalIncome = khoản đóng góp CONFIRMED trong tháng.
  - totalExpense = **mọi** chi phí nhóm trong tháng, kể cả MEMBER_SPLIT trả bằng ví cá nhân, không chỉ chi từ quỹ (GFS:319).
  - `remaining = income − expense`: trộn hai khái niệm.
  - `trendPercentage` so số dư quỹ **hiện tại** với số dư cuối tháng trước tháng được chọn (GFS:332-355). Sai khi xem tháng cũ.
  - Nhóm không có quỹ → `IllegalStateException` → 500 (GFS:305). Mọi nhóm đều được tạo quỹ (GRS:83-87), nên rủi ro thấp.
- `financeConfig`: `GroupFinanceConfigService.get` có `@Transactional` không readOnly và `createDefault` INSERT (GFCS:25-28, 66-74) bên trong transaction readOnly của executeRead. Nếu nhóm chưa có config, INSERT có thể lỗi (chưa xác minh runtime).

| Field | Path | Gửi Gemini | Metric | Verifier |
|---|---|---|---|---|
| Tên, loại, vai trò nhóm | group.* | có (description bỏ, ownerId UUID thô) | – | – |
| myBalance, totalExpenses, totalSettlements, memberCount, childWalletCount | group.* | số | KHÔNG | bị loại |
| myPermissions | group.myPermissions[] | chuỗi thường thành null | – | – |
| Số dư thành viên | balances.balances[].{userId(ref), balance, totalPaid, totalOwed, personalExpensePaid, fundContribution=0, fundReserveShare=0, user.fullName} | fullName **bỏ**; fundContribution và fundReserveShare luôn 0 (GES:389-390) | KHÔNG (profile overview không lấy) | bị loại |
| Đề xuất thanh toán | balances.simplifiedDebts[].{fromUserId, toUserId, amount, fromUser.fullName…} | from/to **UUID thô**, fullName bỏ | KHÔNG | bị loại |
| Thu/chi tháng | monthlyStatistics.totalIncome/totalExpense | có | có | có |
| remaining, fundBalance, trendPercentage, transactionCount, categoryStats[].{categoryName, amount, percentage, count} | monthlyStatistics.* | có (categoryName label) | KHÔNG | bị loại |
| Cấu hình | financeConfig.* bool | có | – | – |
| Kỳ đóng quỹ đang hoạt động | activeContributionPeriod (giống contribution_periods) | có | KHÔNG | bị loại |

##### members (EX:670-684)
- `[{userId, role, childProfile, name, fullName?}]`. `name` = displayName (username) → fullName → **email** (EX:679).
- Python: `name` qua safe_label (email bị PRIVATE regex ẩn thành "Mục đã ẩn tên"); `fullName` bị bỏ. `userId` thành ref_.
- `contributionRatio`, `balance`, `joinedAt` của MemberResponse bị Spring bỏ.
- Evidence EXHAUSTIVE và không có metric. Fact `recordCount` "Số thành viên" (TR:101-109, 199). Verifier không có đơn vị đếm "thành viên".

##### expenses (EX:669; GES:196-205)
- Page ExpenseResponse, sắp theo expenseDate DESC, createdAt DESC (GroupExpenseRepository:29-33).
- Python:
  - `description` và `notes` bị bỏ, nên Gemini không biết khoản chi dùng cho việc gì.
  - `payer.fullName` và `splits[].user.fullName` bị bỏ.
  - `paidByUserId` và `createdByUserId` là UUID thô. `splits[].userId` thành ref_ (join được với members). `categoryId` thành ref_. `category.name` là label.
  - `receiptKey` bị bỏ (key chứa "receipt").
  - **`location.lat/lng` (float) gửi nguyên cho Gemini**; address bị bỏ.
- Metric: `amount` theo dòng (EV:79). Split amounts không phải metric. `totalElements` (PAGE).

##### balances (EX:685; GES:356-410)
- Giống `balances` trong overview. Metric chỉ có `totalGroupExpenses` (EV:62).
- `totalGroupExpenses` = SUM mọi chi phí (quỹ, cá nhân, tự nguyện), trong khi balance chỉ tính MEMBER_SPLIT. Nhãn tất định "Tổng chi nhóm theo dữ liệu cân đối" (RS:1022-1024) gây hiểu nhầm.
- Không có cờ "đây là tôi", nên Gemini không xác định được số dư của chính người hỏi.

##### fund (EX:686-687; GFS:65-85)
- `{fund{id, groupId, currency, balance, updatedAt}, contributions[]}`. Contributions **không phân trang** và gồm mọi trạng thái (PENDING, CONFIRMED, REJECTED, CANCELLED; `findByFundIdOrderByCreatedAtDesc`).
- Metric: `fund.balance` (EXACT_RESOURCE); `contributions[].amount` (EXHAUSTIVE) cho mọi trạng thái. Verifier chấp nhận số tiền PENDING hoặc REJECTED như thể đã nộp.
- Python: `contributorName` **bị bỏ** (chuỗi tự do); `contributorUserId` **UUID thô** (không join được với members); `periodId` thành ref_; `note` bỏ; `rejectionReason` bỏ; `sourceType` và `status` là ENUM.
- Fact `recordCount` "Số khoản đóng góp" đếm cả khoản bị từ chối.
- Trả lời tất định chỉ lấy CONFIRMED (RS:1001-1007).

##### contribution_periods (nghĩa vụ đóng quỹ; EX:690; CPS:121-125, 323-374)

| Field | Path | Gửi Gemini | Metric | Verifier |
|---|---|---|---|---|
| Tên kỳ | content[].name | label | – | – |
| Mô tả | description | bỏ | | |
| Ngày, phương pháp, tần suất, trạng thái | startDate, dueDate, allocationMethod, frequency, status | ISO/ENUM | – | – |
| Tổng bắt buộc, mục tiêu gây quỹ | requiredTotal, fundraisingTarget | số | KHÔNG | bị loại |
| Đã xác nhận | confirmedAmount | số | có (EV:79) | có, nhưng **không có fact** vì ROW_LABELS thiếu `confirmedAmount` (TR:57-62) |
| completedObligationAmount, pendingAmount, **outstandingAmount**, excessAmount | | số | KHÔNG | bị loại |
| obligationProgressPercent, fundraisingProgressPercent | | số | KHÔNG | bị loại |
| completedMembers, incompleteMembers | | số | – | không có đơn vị đếm |
| members[].{userId(ref), fullName(**bỏ**), requiredAmount, confirmedAmount, pendingAmount, **outstandingAmount**, excessAmount, exempt, overdue, status} | | có, trừ fullName | KHÔNG | bị loại |

- Thiếu hụt theo từng thành viên đã được Spring tính sẵn (CPS:339-358) nhưng không có metric nào. Nếu Gemini nêu "anh A còn thiếu 200.000đ" thì câu trả lời bị từ chối. Gemini còn phải join `members[].userId` với section members để lấy tên.
- `overdue` theo giờ VN (CPS:357-358).

##### reimbursements (EX:691; FRS:34-37, 137-146)
- `content[].{id, groupId, expenseId (UUID thô), beneficiaryUserId (UUID thô), totalAmount, reimbursedAmount, remainingAmount, status, createdAt, walletAuthorized, authorizedAccountId}`.
- `authorizedAccountId` chỉ hiện với người thụ hưởng, nhưng vẫn gửi UUID thô của ví cá nhân cho Gemini.
- `remainingAmount = total − reimbursed` **kể cả khi CANCELLED** (FRS:141).
- Metric: `remainingAmount`, gắn nhãn fact "Dư nợ" (TR:59-60), nhãn của khoản nợ.
- `totalAmount` và `reimbursedAmount` không phải metric.
- Lịch sử thanh toán (`fund_reimbursement_payments`, FRS `history`) không đọc.
- Prompt dặn "filter by beneficiary" (AA:606), nhưng beneficiary là UUID thô và không có userId của người hỏi, nên Gemini không lọc được.

##### settlements (EX:688-689; GSS:104-117)
- Page SettlementResponse. Lọc status chỉ ở section này.
- Python: `fromUserId`/`toUserId` là UUID thô; `fromUser`/`toUser.fullName` bỏ; `notes` bỏ; `paymentMethod` chỉ giữ nếu là ENUM; `proofKey` thành null.
- Metric `amount`. Không có cột tài khoản from/to.

##### child_wallets (EX:692; CWS:188-200, 591-637)
- **Bỏ qua phân trang**: lấy toàn bộ ví rồi gói vào `PageImpl(all, pageable, size)` (CWS:194-199).
- Mọi thành viên đều đọc được mọi ví trẻ, bao gồm `dateOfBirth`, `age`, `childUsername`, `balance`, hạn mức, `allowedCategories` (UUID thô), `allowanceAccountId` (UUID thô của ví phụ huynh), `privacyLevel` (không được áp dụng).
- `spentToday`, `spentThisWeek`, `stats.totalSpentThisMonth` luôn null. `stats` chỉ có pendingRequestCount (CWS:631-633).

| Field | Gửi Gemini | Metric | Verifier |
|---|---|---|---|
| childName | label | – | Fact subject là "Mục N" vì `row_subject` chỉ đọc name/categoryName (TR:133-138) |
| dateOfBirth, age | **có (PII trẻ em)** | – | – |
| balance | có | có (EV:80) | có |
| weeklyAllowance, spendLimitDaily/Weekly, requireApprovalAbove, nextAllowanceDate, allowanceSource | có | KHÔNG | bị loại |
| childUsername | bỏ (chuỗi thường) | | |

- Verifier đếm "N ví trẻ" dựa trên tập count của **mọi** section get_group_finances đã đọc (CONV:786-787, 803-806). Ví dụ: số thành viên = 4 cũng làm câu "4 ví trẻ" qua kiểm tra.

#### 5.4 Bỏ phí (tổng hợp)
- Mọi tên người trong expenses, settlements, contributions, reimbursements, balances, contribution period members bị bỏ (fullName hoặc contributorName). Đồng thời các khóa nối (paidByUserId, fromUserId, toUserId, contributorUserId, beneficiaryUserId, ownerId, expenseId) không được alias.
- Thiếu hụt và tiến độ đóng quỹ, số dư thành viên, simplifiedDebts, myBalance, category stats, hạn mức ví trẻ: Spring đã tính nhưng Python không lấy metric.

#### 5.5 Phép tính Gemini phải tự làm
- Số dư quỹ: có sẵn (`fund.balance`).
- Thành viên còn thiếu: có sẵn ở Spring nhưng không verify được.
- Ai nợ ai: có sẵn nhưng không nhận diện được người.
- Tổng đã đóng theo thành viên: Gemini phải tự cộng contributions, đồng thời loại PENDING và REJECTED. Bị cấm và bị loại.
- Chi quỹ so với chi cá nhân trong tháng: phải tự tách theo paymentSource ở section expenses (chỉ có từng trang).
- Số dư ví trẻ so với hạn mức: hạn mức không verify được.

#### 5.6 Phân trang
- members, balances, fund (gồm contributions), overview, child_wallets: lấy toàn bộ trong 1 lần gọi.
- expenses, settlements, contribution_periods, reimbursements: tối đa 50 bản ghi/trang.
- Mỗi lượt tối đa 8 READ (`FINAI_MAX_TOOL_CALLS`, AA:4404, AA:5367, AA:5419). get_group_finances không cache trong memo (RS:165).

---

### 6. Trùng lặp giữa các tool

| Dữ liệu | Tool A | Tool B | Ghi chú |
|---|---|---|---|
| Tổng mục tiêu | get_goals summaryOnly | get_financial_overview goals (EX:620) | Cùng service và paths |
| Tổng nợ | get_debts summaryOnly | overview debts (EX:621) | Cùng service, có đối chiếu conflict (RS:704-735) |
| Lịch tài chính | get_schedules (kỳ) | get_debts (kỳ) | Cả hai bắt buộc (RS:804-835) |
| Ví trẻ | get_child_wallet_info (ví của chính trẻ, CHILD_SELF; EX:430-448) | get_group_finances child_wallets (mọi ví trong nhóm) | Phụ huynh gọi get_child_wallet_info nhận `hasChildWallet=false` |
| Nhóm và số dư của tôi | get_groups (myBalance) | overview.group (myBalance, totalSettlements) và balances | Ba nơi, không nơi nào là metric |
| Thu/chi quỹ | overview.monthlyStatistics | fund.contributions và expenses | |

### 7. Danh sách lỗi và rủi ro ưu tiên

1. **Nối dữ liệu nhóm bị gãy**: khóa người dùng không được alias (paidByUserId, fromUserId, toUserId, contributorUserId, beneficiaryUserId, ownerId, expenseId, debt_id) (RS:79-81). Đồng thời fullName và contributorName bị bỏ (RS:36-38, 72-75). Gemini không trả lời được "ai đã đóng", "ai nợ ai", "ai đã trả", dù route guidance yêu cầu (AA:2392-2395). UUID thô cũng bị lộ cho Gemini.
2. Thiếu hụt đóng quỹ, số dư thành viên, myBalance, simplifiedDebts, lịch trả nợ kỳ tới, số tiền lịch định kỳ: **không phải metric** nên mọi con số Gemini nêu ra đều bị loại `unsupported_financial_value`.
3. Số tiền trong get_schedules là String và bị projection xóa (SLR:73; RS:75). Recurrence_text và rule cũng bị xóa.
4. Debt OVERDUE không bao giờ được gán tự động. `total_remaining` bỏ OVERDUE. `total_count` gần như chắc chắn = 0 (DS:570, DR:102-108; chưa xác minh runtime).
5. Lịch nợ sinh occurrence cho khoản PAID_OFF và CANCELLED → câu trả lời lịch bị UNVERIFIED (EX:756-793 + RS:789-791; chưa xác minh runtime).
6. Lọc lịch theo kỳ chỉ đếm số lịch có next_occurrence trong cửa sổ, không đếm số lần xảy ra; sắp DESC.
7. child_wallets: mọi thành viên, kể cả trẻ, đều thấy DOB và số dư của trẻ khác. privacyLevel không được áp dụng. Phân trang bị bỏ qua. Ngày sinh được gửi cho Gemini.
8. contributions đếm và tính tiền cả khoản PENDING/REJECTED. Reimbursement CANCELLED vẫn có remainingAmount.
9. get_goals summaryOnly + status: Spring bỏ qua status. Nhánh bổ sung của Python không chuẩn hóa.
10. Prompt cấm Gemini tự tính, nhưng verifier vẫn chấp nhận hiệu target−current và borrowing−lending. Điều này không nhất quán, và Gemini không được cấp fact "còn lại" cho mục tiêu.
11. Verifier đếm "ví trẻ" theo mọi count của get_group_finances. Các đơn vị "thành viên", "khoản chi", "kỳ" không được kiểm.
12. Mã lỗi nhóm không nhất quán (500 so với 403). `financeConfig` có thể INSERT trong transaction readOnly (chưa xác minh).
13. Expense location lat/lng được gửi cho Gemini.

### 8. Mục chưa xác minh
- Shape JSON thực tế của `Page` (DIRECT theo mặc định của jar; chưa gọi endpoint).
- `countByTypeAndStatus(..., null)` trả 0 (suy ra từ JPQL `= :status`; chưa chạy).
- INSERT `createDefault` trong transaction readOnly (phụ thuộc dữ liệu: nhóm nào thiếu config).
- Lịch nợ bị UNVERIFIED khi có khoản PAID_OFF (phụ thuộc dữ liệu).
- Router Python chặn tool nhóm cho trẻ ở mọi nhánh (mới thấy ở AA:1563-1565).

## Phụ lục D – FinAI WRITE tools: audit chỉ đọc

Phạm vi: 14 WRITE tool, từ Python routing và slot filling, qua Gemini loop, proposal ở Spring, Confirm/Cancel, đến business write.
Phương pháp: chỉ đọc code tĩnh. Tôi không sửa file nào, không chạy service hay container nào, và không gọi Gemini.

### Path abbreviations

| Abbrev | Path |
|---|---|
| `REG` | backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java |
| `EXE` | backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java |
| `ACT` | backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java |
| `AEX` | backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java |
| `CHAT` | backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java |
| `CTL` | backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java |
| `PEND` | backend/src/main/java/com/finance/finance/modules/finai/entity/FinAiPendingAction.java |
| `AUD` | backend/src/main/java/com/finance/finance/modules/finai/entity/FinAiActionAuditLog.java |
| `FAUTH` | backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java |
| `IDEM` | backend/src/main/java/com/finance/finance/common/repository/IdempotencyKeyRepository.java |
| `AG` | pfm-ai-service/action_agent.py |
| `DLG` | pfm-ai-service/action_dialog.py |
| `POL` | pfm-ai-service/finai_intent_policy.py |
| `CTX` | pfm-ai-service/finai_intent_context.py |
| `CONV` | pfm-ai-service/finai_conversation.py |
| `MAIN` | pfm-ai-service/main.py |

Các domain service nằm dưới `backend/src/main/java/com/finance/finance/modules/<module>/service/`.

---

### 0. Pipeline WRITE dùng chung (áp dụng cho cả 14 tool)

#### 0.1 Python: từ routing đến proposal

1. **Production mode.** `run_action_chat` nhận `conversation_enabled = FINAI_GEMINI_CONVERSATION_ENABLED` (mặc định `true`, MAIN:920), nên `exchange` không phải `None` (AG:5500-5503). Spring gửi `intentContext` theo mặc định (`app.finai.intent-context-enabled:true`, CHAT:51-52, 185), nên `structured=True` (AG:3004).
2. **Routing.** `_route_candidates` chọn module (AG:1585-1882). Sau đó WRITE Intent Gate `intent_policy.write_intent` chạy (AG:1525-1530):
   - `AUTHORIZED_INTENT` giữ nguyên WRITE route.
   - `UNCERTAIN` trở thành `write_intent_uncertain`.
   - `NON_WRITE` đi vào `_non_write_route` (AG:1533-1571).
   - Một sự kiện đã xảy ra được báo cáo kèm số tiền (`reported_transaction`, POL:222-230) đi vào `SEMANTIC_WRITE_ROUTES["create_transaction"]` (AG:1518-1522).
3. **Gate logic.** `write_intent` (POL:233-254) dùng `_clause_authorizes` (POL:196-215): động từ mệnh lệnh, từ đánh dấu yêu cầu lịch sự, mong muốn (`muốn mua`), hoặc số tiền cộng sự kiện đã xảy ra. Câu hỏi, tra cứu, phủ định, affordability và plan document bị từ chối. `imperative_write` nằm ở POL:127-136.
4. **Clause interpreter.** `p2.interpret` (CTX:375-450) gán `act` cho từng clause; `PROPOSE_WRITE` cần một WRITE route và polarity `AFFIRM` (CTX:402-406). Interpreter gọi `_route_tools` cục bộ, không dùng model. Các từ chối local:
   - nhiều hơn một write, hoặc read lẫn với write: AG:3044-3045;
   - một WRITE route không có clause `PROPOSE_WRITE`: AG:3305-3309.
5. **Draft continuation.** AG:3258-3295. Một draft (`route`, `field`, `turns`, `slots`, `options`) được Spring trả về. `slots[field] = option` khi một option được chọn (AG:3287-3288). Spring lưu draft trong 30 phút (CHAT:39). Option ID được ký bằng `optionToken` (CHAT:444-447) và được lọc theo entitlement (CHAT:419-435, `FAUTH.canViewChoice` FAUTH:185-207).
6. **Deterministic slot filling, trước model.** AG:3401-4325. Mỗi bước hoặc điền `slots` hoặc trả về `without_model(clarification(...))`, tức không gọi Gemini (`without_model` AG:3384-3399; `clarification` DLG:233-243).
7. **Model loop.** Luôn được chạy khi cần tạo proposal (AG:4340-4856):
   - catalog: `_model(_intent_catalog(route))`, gồm các tool của chính route, cộng các helper READ suy ra từ các field ID trong WRITE schema (`_ID_RESOLVER`, AG:5433-5462), cộng `request_clarification` (AG:1956-1957);
   - prompt: `conversation_messages` (AG:4380-4382), dựng từ `CONV.PROMPT` với các preflight read làm `authorized_read_data` (CONV:416-443);
   - ở exchange mode, `_route_guidance` riêng của route (AG:2320-2396) **không** được gửi, vì `messages` bị thay ở AG:4380;
   - `max_rounds = FINAI_MAX_MODEL_ROUNDS` (mặc định 6), bỏ qua `route.max_model_rounds` ở exchange mode (AG:4405). `max_calls = 8` (AG:4406).
8. **Validate một WRITE call.**
   - Alias resolution (`ref_…` thành ID): AG:4531.
   - Enrichment theo từng tool: AG:4569-4695.
   - Mọi slot đều ghi đè giá trị của model: AG:4627-4629.
   - `_guard_proposal` (AG:2525-2762) chạy bốn kiểm tra:
     - số tiền phải xuất hiện trong text của user;
     - mỗi resource ID phải là một trong các option READ hoặc một slot;
     - `update_budget` phải mang version đã đọc trong turn này;
     - kiểm tra split và purpose của group-expense.
   - Pydantic args model: AG:247-538, áp dụng ở AG:4714.
   - Pre-check `create_budget` hằng tháng bằng `get_budgets`: AG:4774-4789.
   - Dedupe theo key: AG:4726, 4790-4794.
   - Loop dừng ở round đầu tiên có proposal (`write_proposal_ready`, AG:4838-4841).
9. **Output.** `{"message": PENDING_REPLY, "proposals": [{toolName, arguments, planId?}]}` (AG:4878-4895, 4940). Nhiều hơn một proposal sẽ có chung một `planId` (AG:4878-4881); nhiều hơn 5 thì raise (AG:4861-4863). Kết quả có proposal được trả về trước `_publish_conversation` (AG:5515-5519), nên không có repair round.

#### 0.2 Spring: proposal, Confirm, Cancel, expiry

- **Publication ACL.**
  - `publication.authorize` (FAUTH:33-55): observation kind phải là `PROPOSAL` khi có proposal (FAUTH:36-40); user row và refresh-token session còn sống bị lock (FAUTH:62-70).
  - Context token và scope được verify lại ở CHAT:229-232.
  - `verifyScope` từ chối `create_transaction` khi text là một group expense (CHAT:449-461).
- **Tạo pending.** `persistTurn` (CHAT:281-286) chấp nhận tối đa 5 proposal và gọi `ACT.createPending` cho từng cái (ACT:39-66):
  - `executor.prepareWrite` (EXE:840-859) chạy `registry.validate` trước (REG:359-368): args lạ hoặc thiếu cho ra `FINAI_SCHEMA_INVALID`. Sau đó mới đến các kiểm tra theo từng tool.
  - Một row `FinAiPendingAction` được lưu với `argumentsJson`, `previewJson` (`{title, description, preview}`), `status=PENDING`, một `idempotencyKey` ngẫu nhiên và `expiresAt = now + app.finai.action-ttl-minutes` (mặc định 15) (ACT:34, 46-50).
  - Audit row: `finai_action_audit_logs` (event `PROPOSED`, ACT:157-161) và `ops.audit_logs` (`FINAI_ACTION_PROPOSED`, ACT:53-64).
  - `createPending` tham gia vào chat transaction (CHAT:222-255). Nếu bất kỳ `prepareWrite` nào throw (budget stale 409, forbidden 403, schema 400), **toàn bộ chat turn bị rollback** sau khi chi phí Gemini đã tiêu.
- **Confirm** (`POST /api/v1/finai/actions/{id}/confirm`, CTL:305-308; ACT:68-75; AEX:31-66):
  1. `findOwnedForUpdate` lấy lock `PESSIMISTIC_WRITE` trên row (repository `FinAiPendingActionRepository:16-18`).
  2. Các terminal state trả về im lặng: `COMPLETED`, `CANCELLED`, `EXPIRED`, `FAILED`, `EXECUTING` (AEX:35-36).
  3. Nếu đã hết hạn, status chuyển thành `EXPIRED` (AEX:39-42).
  4. Nếu không, đi qua `CONFIRMED` rồi `EXECUTING`, chạy `executeAction`, rồi thành `COMPLETED` cùng `resultJson` trong **cùng một DB transaction** (AEX:43-49), và ghi một row `ops.audit_logs` với `eventId` xác định (AEX:50-61).
  5. Khi lỗi, transaction rollback. Sau đó `markFailed` chạy ở `REQUIRES_NEW` và lưu `FAILED` kèm một public code đã map (AEX:69-97, 125-148).
- **Re-validation ở Confirm.** `executeWrite` gọi lại `prepareWrite` ("full ownership and stale-condition revalidation", EXE:877-878).
  - `create_budget` dùng `allocationRevision` (hằng tháng) hoặc `targetBudgetId` và `budgetOperation` lưu trong preview (AEX:104-119).
  - Đường monthly `executeMonthlyBudgetProposal` chỉ chạy `registry.validate`, không chạy `prepareWrite` (EXE:866-871). Nó dựa vào kiểm tra revision, cộng các kiểm tra category trong `addBudgetItem`/`createBudget` (BudgetService:120, 577).
- **Cancel** (CTL:309-312; ACT:92-116): row bị lock; `CANCELLED` là idempotent; mọi status khác `PENDING` trả 409; audit `CANCELLED`.
- **Voice decision**: `decideByVoice` (ACT:77-90) tham gia voice turn transaction và trả `null` khi action đã hết hạn hoặc không phải `PENDING`.
- **Expiry là lazy.** Nó chỉ được áp dụng trong `get()` (ACT:118-126), `execute()` (AEX:39-42) và `decideByVoice` (ACT:82-84). Không có scheduler nào đánh dấu row cũ là `EXPIRED`.
- **Preview visibility.** `canSeePreview` chạy lại `verifyPreviewAccess` (ACT:134-150, EXE:122-170) cho get, list và cancel. `confirm` không gọi nó trước khi execute; nó dựa vào `prepareWrite`.
- **Idempotency.**
  - `/chat` dùng header `Idempotency-Key` qua `IdempotencyService` và bảng `ops.idempotency_keys` (CTL:268-304; IDEM:364-371 cho voice).
  - Confirm không có idempotency header. Idempotency của nó là row lock cộng state machine cộng `@Version` trên `FinAiPendingAction` (PEND:44-45).
  - Cột `idempotency_key` (PEND:30-31, unique) là ngẫu nhiên và không bao giờ được truyền cho business service.
  - Business entity mang JPA `@Version` (Account, Budget, BudgetItem, Goal, Debt, Schedule, ChildWallet, GroupFund, Transaction, và các entity khác). Một thay đổi đồng thời làm Confirm fail với `FINAI_EXECUTION_FAILED`, và action ở lại `FAILED`; user phải yêu cầu một proposal mới.
- **Python không bao giờ write.** Internal tool endpoint chỉ chạy `executeRead` (`FinAiInternalToolController.java:24-44`), và `AG:1-5` ghi rõ "never executes a WRITE tool".
- **`tools.py`** là toolset READ-only legacy cho `agent.py` (tools.py:9-614). Nó không có WRITE tool và nằm ngoài đường đi của FinAI.

#### 0.3 Các quan sát chung đáng chú ý (không phải thay đổi)

- **Name fallback cho `accountId`.** `resolveAccount` (EXE:1420-1443) âm thầm map một `accountId` không phải UUID sang name match, hoặc nếu không thì sang **account đầu tiên** (EXE:1440). Điều này áp dụng cho `accountId` và `toAccountId` của `create_transaction`.
- **Name fallback cho `categoryId`.** `resolveCategory` (EXE:1469-1492) map một `categoryId` không phải UUID sang name match, nếu không thì "Khác", nếu không thì category đầu tiên. Điều này áp dụng cho `create_transaction` và cho budget item.
- **Child-spend heuristics.** `resolveCategoryWithDescription` (EXE:1445-1467) dùng các heuristic substring rộng như `contains("an")`.
- **Vì sao các fallback này hiếm khi kích hoạt.** Ở exchange mode, alias được resolve thành UUID và guard thay resource ID bằng các option đã được authorize (AG:2730-2756). Một proposal JSON mang tên dạng free-text vẫn sẽ bị Spring chấp nhận một cách im lặng. Preview hiển thị tên đã resolve, nên user có thể phát hiện ở bước Confirm.
- **Child account.** Spring chặn chúng cho `create_transaction` và `deposit_child_wallet` (`requirePersonalAccount` EXE:1352-1356), `create_goal` (GoalService:58) và `create_account` (AccountService:127).
  - `BudgetService`, `DebtService` và `ScheduleService` không có kiểm tra child-scope. Routing cho một child user vẫn có thể đến `budget_write`, vì rule `_BUDGET_CREATE_COMMAND` ở AG:1590 chạy trước nhánh child.
  - Chỉ ghi nhận như một quan sát; tôi không đề xuất đổi rule.

---

### 1. Chi tiết theo từng tool

Mỗi bảng liệt kê: field bắt buộc (R) và tùy chọn (O) từ REG, cùng Pydantic model của Python. "Local" nghĩa là Python xác định không gọi model; "Model" nghĩa là một Gemini round. Mọi row đều kết thúc trong luồng Confirm/Cancel/expiry dùng chung (§0.2) trừ khi có ghi chú.

#### 1.1 create_transaction (route `transaction_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:92-108. **R:** `transactionType` (INCOME/EXPENSE/TRANSFER), `accountId` (uuid), `amount` (>0), `currencyCode` (VND), `transactionDate`. **O:** `toAccountId`, `description` ≤500, `transactionTime`, `categoryId`, `note` ≤1000, `transferFee` ≥0. Python: `CreateTransactionArgs` AG:247-268. TRANSFER cần một `toAccountId` khác biệt và không có category; INCOME/EXPENSE cần `categoryId`. |
| Route | Rule: AG:1861-1865 (`create_signal & transaction_signal` hoặc `terse_transaction`). Reported event: AG:1518-1522. Semantic route: AG:2769-2770. Tools: `get_accounts, get_categories, get_transactions, create_transaction`. |
| READ needed | Accounts, luôn được preflight (AG:4197-4200; lọc CASH khi có "tiền mặt"). Categories (INCOME/EXPENSE): **không được preflight**, model phải gọi `get_categories`. |
| Local slot steps | Thiếu amount → clarification (AG:3407-3416). Không có account hợp lệ → final "chưa có ví" (AG:4203-4204). Đích và nguồn của transfer (AG:4206-4222). Account (AG:4224-4228). |
| Model steps | `categoryId`, `transactionType`, `description`. Sau lần gọi model, `categoryId` được suy ra lại cục bộ từ kết quả READ bằng `_matching_category_ids` (AG:4577-4597); nhiều match → clarification. TRANSFER bị ép khi slot `toAccountId` tồn tại (AG:4571-4573). `transactionDate` bị ghi đè bằng hôm nay hoặc hôm qua khi text không có biểu thức ngày (AG:2724-2728). |
| Python validation | Amount phải có trong text của user (AG:2546-2628). Resource ID phải là option đã authorize (AG:2730-2756). Pydantic model. |
| Spring validation | `prepareTransaction` EXE:910-955 chạy `requirePersonalAccount`, bean validation, account ownership, transfer distinctness và destination ownership, category ownership (`findByIdAndUserIdOrSystem`), và từ chối ngày tương lai. Execution (EXE:880-883) lặp lại `requirePersonalAccount`. `TransactionService.createTransaction:87-185` kiểm tra số dư không âm (dòng 120, 132). |
| Proposal / preview | Title "Tạo giao dịch {type}"; preview: type, amount, currency, tên account (và `toAccount`), category, date, note (EXE:930-954). |
| Authorization | Chỉ authenticated user ID. Child scope bị chặn (EXE:911, 1352-1356). Spring từ chối khi text là một group expense (CHAT:449-461). |
| Idempotency / change check | Pending-row lock và state machine. `Account @Version` cho optimistic lock trên balance. Account và category được kiểm tra lại ở Confirm qua `prepareWrite`. |
| Tables written | `core.transactions` (TransactionService:147); `accounts.balance` cho một hoặc hai row (TransactionService:122, 126, 134, 138); `ops.audit_logs` (TransactionService:156); budget alert có thể ghi `core.notifications` (`budgetAlerts.evaluate`, TransactionService:174); cộng `finai_pending_actions` và `finai_action_audit_logs`. |
| Gemini calls | INCOME/EXPENSE cần **ít nhất 2** round: round 1 `get_categories`, round 2 `create_transaction`. TRANSFER có thể là 1. "No wallet" được xử lý cục bộ với 0 lần gọi. Đính chính (kiểm chứng trên log 1116 Phase 6.1, requestId 295a4923…): router trả `no_account` tại chỗ (modelRound 0), nhưng ở conversation mode kết quả local không có draft/proposal vẫn được chuyển sang `_continue_prepared_turn` (action_agent.py:5520-5522); vòng này bind catalog READ của route nên Gemini chạy 2 vòng, gọi lại `get_accounts` (cache hit) rồi diễn đạt lại. Tổng 2 lần gọi Gemini. |

#### 1.2 create_budget (route `budget_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:109-124. **R:** `periodType`, `startDate`, `endDate`, `totalAmount` >0, `currencyCode`, `items[]` (mỗi item `{categoryId, amount>0, alertThresholdPercentage?}`, tối thiểu 1). **O:** `name`, `rolloverEnabled`, `alertThresholdPercentage`, `allocationOperation` (ADD/SET/INCREASE). Python: `CreateBudgetArgs` AG:278-297. Budget không phải monthly cần `name`; tổng các item phải bằng `totalAmount`. |
| Route | AG:1590-1593 (`_BUDGET_CREATE_COMMAND`), AG:1842-1846 (category update), AG:1856-1860. Tools: `get_budgets, get_categories, get_transactions, create_budget`. |
| READ needed | Expense categories, được preflight (AG:3502-3503). Với monthly, các budget hiện có của tháng đó được đọc một cách deterministic khi model phát ra `create_budget` (AG:4774-4789). |
| Local slot steps | Thiếu `totalAmount` → clarification (AG:3407-3416). Thêm category mà không có tên plan → câu hỏi local (AG:2988-2994). "Tạo theo gợi ý" → clarification `totalAmount` (AG:3296-3304). |
| Model steps | `periodType`, các ngày và `items`. Cửa sổ tháng sau đó bị ghi đè cục bộ (AG:4655-4673). `allocationOperation` lấy từ text (AG:4664-4665). Một item: category được chọn từ text (AG:2569-2575). Nhiều item: mỗi category phải được match với đúng một amount (AG:2576-2606). ADD trên một category đã có limit → clarification `allocationOperation` (AG:4784-4789). |
| Spring validation | `prepareBudget` EXE:957-1021 chạy bean validation, thứ tự ngày, category trùng, category ownership và sum = total. **Monthly:** `previewMonthlyAllocation` (BudgetService:230-254) cho ra plan và `allocationRevision` của nó. **Non-monthly:** conflict check → `FINAI_STALE_PROPOSAL` 409 (EXE:999-1002); merge target cho ra `targetBudgetId`. |
| Proposal | Title "Tạo/Thêm danh mục vào/Đặt lại/Cộng thêm…". Preview: các item với before/after, `budgetOperation` CREATE/MERGE/SET/INCREASE, `targetBudgetId`, `allocationRevision` (ẩn với client, ACT:170). |
| Change check | **Monthly:** `executeMonthlyBudgetProposal` tính lại plan dưới `pg_advisory_xact_lock` (BudgetRepository:21-23; BudgetService:259) và so sánh revision, một UUID hash của plan (BudgetService:224-226, 261-263). **MERGE/CREATE:** `createOrMergeBudget(..., verifyTarget, expectedBudgetId)` (BudgetService:283-295). Các cập nhật item mang version của `BudgetItem` (BudgetService:276). |
| Tables written | `core.budgets` (insert, hoặc soft-delete các budget rỗng chồng lấn tại BudgetService:296-299), `core.budget_items`, có thể có notifications qua `budgetAlerts`. |
| Gemini calls | **Ít nhất 1.** Các category đã nằm trong `authorized_read_data`; nếu model gọi lại `get_budgets` hoặc `get_categories` thì tốn thêm một round. |

#### 1.3 update_budget (route `budget_update_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:187-198. **R:** `budgetId`, `version` (int ≥0). **O:** `name`, `totalAmount`, `alertThresholdPercentage`, `rolloverEnabled`. Python: `UpdateBudgetArgs` AG:360-373, cần ít nhất một thay đổi. |
| Route | AG:1842-1847. Tools: `get_budgets, update_budget`. |
| READ needed | Danh sách budget với `id` và `version`. **Không được preflight.** |
| Local slot steps | Không có bước riêng. `budget_update_write` không nằm trong `amount_fields` (AG:3407-3412). |
| Model steps | Round 1 `get_budgets`; round 2 `update_budget` với `budgetId` và `version` được copy. Guard yêu cầu version phải bằng version đã đọc trong turn này (AG:2537-2544); nếu không → clarification `budgetId`. |
| Spring validation | EXE:1121-1143: ownership qua `getBudgetById`, version bằng nhau → `FINAI_STALE_PROPOSAL` 409, ít nhất một field. `BudgetService.updateBudget:426-466` chạy advisory lock và kiểm tra version (433-434). |
| Change check | Optimistic `version` ở proposal, lại ở Confirm (`prepareWrite`), và trong service. |
| Tables written | `core.budgets` (BudgetService:452), notifications qua `budgetAlerts.evaluate` (466). |
| Gemini calls | **Ít nhất 2**: một round chỉ để lấy ID. |

#### 1.4 create_goal (route `goal_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:125-138. **R:** `name`, `goalType` (enum 8 giá trị), `targetAmount`, `currencyCode`. **O:** `targetDate`, `priority`, `description`, `accountId`. Python: AG:300-309. |
| Route | AG:1835-1836, AG:3100-3102. Tools: `create_goal`, cộng helper `get_accounts` (từ `accountId`, AG:5433-5443). |
| READ needed | Accounts chỉ khi user nêu tên một ví để liên kết (AG:4287-4316). |
| Local slot steps | Exchange mode: `name` từ dấu nháy hoặc marker (AG:2492-2522, 4250-4253); amount, với range và nhiều amount bị từ chối (AG:4257-4265); deadline, hoặc "bỏ qua" (AG:4266-4284); liên kết ví (AG:4298-4316). Thiếu amount hoặc deadline → clarification. |
| Model steps | `goalType` (bị ghi đè bởi keyword, AG:4689-4695) và `name` khi không có trong slots (phần đuôi chứa tiền bị cắt, AG:4683-4688). `accountId` bị bỏ trừ khi đến từ một slot (AG:4680-4682, 2734-2738). Cụm amount mơ hồ → một model round bị giới hạn ở `request_clarification` (AG:4276, 4340, 4437-4448). |
| Spring validation | EXE:1023-1041: bean validation, amount >0, `targetDate` không ở quá khứ, account ownership. `GoalService.createGoal:57-125` chặn child account và kiểm tra tên trùng. |
| Tables written | `core.goals` (GoalService:114), `core.goal_contributions` cho khoản đóng góp ban đầu (GoalService:125; FinAI gửi `currentAmount=0`). |
| Gemini calls | **Ít nhất 1.** Mọi business slot trừ `goalType` và `name` đều local. |

#### 1.5 contribute_to_goal (routes `goal_contribution_write`, `child_goal_contribution_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:139-147. **R:** `goalId`, `amount`. **O:** `note`, `sourceAccountId`. Python: AG:312-317. |
| Route | AG:1812-1815. Tools: `get_accounts, get_goals, contribute_to_goal` (child route không có `get_accounts`). |
| READ needed | Goals, được preflight (AG:4317-4325). Child route: ví riêng của child, được preflight (AG:3985-3992), đặt slot `sourceAccountId`. Adult route: accounts **không được preflight**. |
| Local slot steps | Amount (AG:3414-3416), `goalId` theo label hoặc slot (AG:4319-4324). |
| Model steps | Adult: `sourceAccountId` tùy chọn (catalog cung cấp `get_accounts`); guard resolve lại `goalId` (AG:2530-2535). |
| Spring validation | EXE:1043-1070 và 1543-1555: goal phải là `IN_PROGRESS`; child phải dùng ví của chính mình và đủ số dư; account của adult phải thuộc sở hữu. |
| Preview | số tiền before/after, `balanceImpact`, cảnh báo "no wallet → only recorded". |
| Change check | `GoalRepository.findOwnedForUpdate` lấy pessimistic lock (GoalRepository:23-25; GoalService:317). Goal status được kiểm tra lại ở Confirm. `beforeAmount` không được so sánh. |
| Tables written | `core.goal_contributions` (GoalService:400), `core.goals` (413). Có ví: `core.transactions` và `accounts` qua `createTransaction` (389). Child: `core.child_wallets` (339) và `core.child_spend_requests` (363). Milestone notifications (414). |
| Gemini calls | Child: **≥1**. Adult: **≥1**, thường là 2 nếu model đọc `get_accounts`. |

#### 1.6 create_debt (route `debt_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:148-172. **R:** `debtType`, `counterpartyName`, `principalAmount`, `currencyCode`, `startDate`. **O:** `interestRate`, `interestType`, `paymentFrequency`, `paymentAmount`, `nextPaymentDate`, `dueDate`, `accountId`, `categoryId`, `reminderEnabled`, `reminderDaysBefore`, `description`, `note`. Python: AG:320-338. |
| Route | AG:1854-1855. Tools: `create_debt`, cộng các helper `get_accounts` và `get_categories` từ schema. |
| READ needed | Không bắt buộc. |
| Local slot steps | Amount (AG:3409-3416). `debtType` từ slot hoặc text, nếu không thì một lựa chọn (AG:2709-2722). Instalment enrichment (`_enrich_create_debt_schedule`, AG:908-934, 4618-4622). |
| Model steps | `counterpartyName`, `startDate`, các điều khoản tùy chọn. |
| Spring validation | EXE:1072-1090 và 1557-1581: bean validation, ownership của account và category. |
| Tables written | `core.debts` (DebtService:114). Không đổi balance, như preview đã cảnh báo. |
| Gemini calls | **Ít nhất 1.** |

#### 1.7 record_debt_payment (route `debt_payment_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:173-186. **R:** `debtId`, `amount`, `paymentDate`. **O:** `principalPaid`, `interestPaid`, `paymentMethod`, `accountId`, `note`. Python: AG:341-357 (principal + interest = amount). |
| Route | AG:1840-1841. Tools: `get_accounts, get_debts, record_debt_payment`. |
| READ needed | Debts theo direction, được preflight và lọc ACTIVE/OVERDUE (AG:4237-4241). Accounts **không được preflight**. |
| Local slot steps | Amount; direction (AG:4230-4236); không có debt active → final (AG:4242-4243); `debtId` (AG:4244-4247). |
| Model steps | `paymentDate`, `accountId` tùy chọn và phần split. |
| Spring validation | EXE:1092-1119 và 1583-1591: debt ACTIVE/OVERDUE, principal ≤ remaining, account ownership. `createTransaction` chỉ chạy khi `accountId` được đặt. |
| Change check | Status và số tiền còn lại được kiểm tra lại ở Confirm. `Debt @Version`. |
| Tables written | `core.debt_payments` (DebtService:347), `core.debts` (357), `core.transactions` và `accounts` khi có account (331), `core.notifications` (365). |
| Gemini calls | **Ít nhất 1**, thường là 2 khi model đọc `get_accounts`. |

#### 1.8 create_schedule (route `schedule_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:199-225. **R:** `scheduleType` (TRANSACTION/REMINDER), `name`, `recurrenceRule`, `startDate`. **O:** các field template transaction, `reminderMessage`, `autoExecute`, notification settings. Python: AG:376-418. TRANSACTION cần `transactionType`, `accountId`, `amount` và, trừ khi là TRANSFER, `categoryId`. REMINDER cần `reminderMessage` và không có `autoExecute`. |
| Route | AG:1850-1851. Tools: `get_accounts, get_transactions, get_schedules, create_schedule`, cộng helper `get_categories`. |
| READ needed | Accounts và categories cho TRANSACTION. **Không có gì được preflight.** |
| Local slot steps | **Không có.** `schedule_write` không nằm trong `amount_fields` (AG:3407-3412). |
| Model steps | Tất cả: type, name, RRULE, các ngày, các ID. Guard kiểm tra amount và resource ID (AG:2546-2628, 2730-2756). Một chi tiết bị thiếu được chuyển thành clarification qua `missing_field` (AG:4810-4817, 4864-4869). |
| Spring validation | EXE:1145-1174 và 1601-1634: ownership của account, `toAccount` và category; quy tắc transfer; `autoExecute` chỉ cho TRANSACTION; `recurrenceService.generateRecurrenceText` validate RRULE. |
| Tables written | `core.schedules` (ScheduleService:123), `core.schedule_occurrences` (124). Không đổi balance ngay lập tức. |
| Gemini calls | **Ít nhất 2** cho TRANSACTION (đọc, rồi proposal). REMINDER có thể là 1. |

#### 1.9 update_schedule (route `schedule_update_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:226-242. **R:** `scheduleId` (integer). **O:** `name`, `recurrenceRule`, `endDate`, `reminderMessage`, `autoExecute`, notification settings. Python: AG:421-439 (cần ít nhất một thay đổi). |
| Route | AG:1848-1849. Tools: `get_schedules, update_schedule`. |
| READ needed | Schedules. **Không được preflight.** |
| Model steps | Round 1 `get_schedules`; round 2 `update_schedule`. Guard yêu cầu `scheduleId` phải là một read option (AG:2730-2754, chuyển sang int). |
| Spring validation | EXE:1176-1198: ownership qua `getScheduleById`, ít nhất một update, `endDate` sau start. `ScheduleService.updateSchedule:215-294` lấy pessimistic lock (`lockOwnedSchedule`). |
| Change check | **Proposal không mang version.** Một schedule bị sửa giữa lúc proposal và Confirm sẽ bị ghi đè từng field. Chỉ `Schedule @Version` lúc flush bảo vệ khỏi các writer đồng thời. |
| Tables written | `core.schedules` (ScheduleService:294). |
| Gemini calls | **Ít nhất 2.** |

#### 1.10 create_account (route `account_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:243-264. **R:** `name`, `accountType` (enum 7 giá trị), `initialBalance` (có dấu). **O:** `bankId`, `accountNumber`, `phoneNumber`, `cardNumberLast4`, `creditLimit`, `billingCycleDay`, `paymentDueDay`, `icon`, `color`, `description`, `isIncludedInTotal`. Python: AG:442-466 (CREDIT_CARD cần `creditLimit` >0). |
| Route | AG:1808-1811 (`_ACCOUNT_CREATE`) và AG:1852-1853. Tools: `get_accounts, create_account`. |
| READ needed | Không cần cho tính đúng đắn. `get_accounts` chỉ phục vụ kiểm tra trùng được mô tả trong guidance không dùng (AG:2362-2363). |
| Local slot steps | **Không có.** Không có trích xuất name, type hay balance; `account_write` không nằm trong `amount_fields`. |
| Model steps | Name, type, initial balance và clarification. Guard chỉ kiểm tra rằng `initialBalance` đã được nêu, hoặc số 0 được nêu rõ ràng (AG:2622-2624). |
| Spring validation | `prepareAccount` EXE:1200-1215 chạy bean validation và giới hạn CREDIT_CARD. **Không có kiểm tra trùng tên ở thời điểm proposal.** `AccountService.createAccount:126+` chặn child account, áp giới hạn số ví (AccountService ~136) và tên trùng (~143), **chỉ ở Confirm**, nên một bản trùng kết thúc là một action FAILED. |
| Tables written | `core.accounts` (AccountService:203). |
| Gemini calls | **Ít nhất 1.** Thường là 2 (`get_accounts`, rồi `create_account` hoặc `request_clarification`). Xem §2. |

#### 1.11 create_group_transaction (route `group_expense_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:265-285. **R:** `groupId`, `description`, `amount`, `paymentSource` (GROUP_FUND/PERSONAL_ACCOUNT), `categoryId`, `expenseDate`. **O:** `financialPurpose`, `sourceAccountId`, `splitMethod`, `notes`, `splits[]`. Python: AG:475-507. |
| Route | AG:1837-1839. Tools: `get_groups, get_group_finances, get_accounts, get_categories, create_group_transaction`. |
| READ needed | Groups (được preflight, AG:4125). Categories: được preflight **chỉ khi text có "danh mục"** (AG:4185-4189). Members, cho MEMBER_SPLIT: model gọi `get_group_finances`, bị ép `section=members` (AG:4536-4537). Personal account: **không được preflight**. Child wallets: được preflight khi có "từ ví X" (AG:4136-4160), việc này re-route sang `create_child_spend`. |
| Local slot steps | Amount; `groupId` (AG:4124-4135); `paymentSource` (AG:4174-4178); `financialPurpose` (AG:4179-4182); split % → clarification (AG:4183-4184). |
| Model steps | `description`, `categoryId` (khi không được preflight), `sourceAccountId`, splits. Guard kiểm tra purpose, source, group, splits và categories (AG:2630-2700, 2758-2761). |
| Spring validation | EXE:1217-1271: group membership, các finance config flag, không có ngày tương lai, EXPENSE category ownership, split member và tổng (EQUAL trong phạm vi 1 VND), source account ownership hoặc fund balance. |
| Tables written | `core.group_expenses` (GroupExpenseService:152), `core.group_expense_splits` (166), `core.group_funds` (113, với `findByGroupIdForUpdate` và một group lock ở 91), `core.transactions` và `accounts` cho personal source (124), `core.fund_reimbursements` (168), `ops.audit_logs` (174). |
| Gemini calls | **Ít nhất 1.** Thường là 2-3 (categories, accounts, members). |

#### 1.12 contribute_group_fund (route `group_fund_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:286-297. **R:** `groupId`, `sourceAccountId`, `amount`, `contributedAt`. **O:** `note`, `periodId`. Python: AG:510-517. |
| Route | AG:1832-1834. Tools: `get_groups, get_group_finances, get_accounts, contribute_group_fund`. |
| READ needed | Groups (được preflight), contribution periods (được preflight, AG:4161-4173), **accounts (không được preflight, nhưng bắt buộc)**. |
| Local slot steps | Amount, `groupId`, `periodId` ("outside" hoặc một period active, nếu không thì clarification). |
| Model steps | `sourceAccountId` (cần một round `get_accounts`), `contributedAt`. Guard kiểm tra group và map period (AG:2701-2708). |
| Spring validation | EXE:1273-1302 và 1688-1696: membership, shared fund được bật, period active và member, không có ngày tương lai, account ownership, currency khớp. |
| Tables written | `core.group_fund_contributions` (GroupFundService:124), `core.group_funds` (131, lock ở 98), `core.transactions` và `accounts` (EXPENSE, 116). |
| Gemini calls | **Ít nhất 2.** |

#### 1.13 create_child_spend (routes `child_wallet_spend_write` cho guardian, `own_child_wallet_write` cho child)

| Aspect | Detail |
|---|---|
| Schema | REG:298-310. **R:** `groupId`, `walletId`, `amount`, `description`, `categoryId`. **O:** `notes`, `transactionType` (INCOME/EXPENSE). Python: AG:520-528. |
| Route | Guardian: AG:1823-1825. Child: AG:1733-1737. |
| READ needed | Guardian: groups và child wallets (được preflight, AG:4136-4160); categories **không được preflight**. Child: ví riêng (AG:3985-3994) và categories theo kind (AG:4003-4007), cả hai đều được preflight. |
| Local slot steps | Guardian: amount, group, wallet. Child: ngày nhập (AG:3976-3984), type (AG:3995-4002), category theo label (AG:4004-4007). |
| Model steps | `description`. Guardian còn cần categories (model read); category sau đó được match cục bộ (AG:4598-4617). |
| Spring validation | EXE:1304-1342 và 1698-1729: `requireChildTarget` (child chỉ được nhắm vào ví của chính mình), wallet thuộc group, category ownership và kind = type, các tiền tố description dành riêng bị từ chối, balance cho expense. |
| Tables written | `core.child_wallets` (ChildManagementService:233, `@Version`), `core.child_spend_requests` (241). |
| Gemini calls | Child: **≥1**. Guardian: **≥2** (round categories). |

#### 1.14 deposit_child_wallet (route `child_wallet_deposit_write`)

| Aspect | Detail |
|---|---|
| Schema | REG:311-322. **R:** `groupId`, `walletId`, `amount`, `source`. **O:** `sourceAccountId` (bắt buộc cho PERSONAL_ACCOUNT, bị cấm cho GROUP_FUND), `description`. Python: AG:531-538. |
| Route | AG:1817-1822 (`child_wallet_account` → thay bằng help text local). |
| READ needed | Groups, child wallets, accounts. Tất cả được preflight (AG:4053-4123). |
| Local slot steps | **Mọi business slot đều local**: source (AG:4054-4074), amount (4075-4076), group (4077-4091), wallet (4092-4111), source account (4112-4121). |
| Model steps | Chỉ để phát ra tool call: amount từ text (được guard ép) và description tùy chọn. Một lần gọi `get_group_finances` bị ép sang `child_wallets` (AG:4534-4535). |
| Spring validation | EXE:1358-1404 và 1731-1752: chỉ personal account, truy cập group và wallet, tổ hợp source/account, số dư của fund hoặc account. |
| Tables written | `core.child_wallets` (ChildWalletService:406), `core.group_funds` (343, lock ở 337) và `core.group_expenses` (364) cho nguồn là fund; `accounts` (377) và `core.transactions` (399) cho nguồn là personal. |
| Gemini calls | **Đúng 1** trong trường hợp bình thường. Mọi thứ trừ phần diễn đạt đã được resolve sẵn. |

---

### 2. Phân tích Gemini call cho các WRITE turn

#### 2.1 Gemini được gọi ở đâu trong một WRITE turn

| Point | Code | Calls |
|---|---|---|
| Semantic fallback | `_semantic_turn` (AG:2827-2852), được kích hoạt cho `write_intent_uncertain` (AG:3131-3136), `no_rule_intent` (AG:3457-3459), `hypothetical_read_conflict` (AG:3138-3148), `uncertain_financial_intent` (AG:4326-4334). Sau đó nó vào lại `_run_action_chat` với một WRITE route (AG:2910-2925). | +1, và nó **không** được tính vào `exchange["rounds"]` vì nó gọi trực tiếp `_invoke_with_controlled_retry`. |
| Main model loop | AG:4416-4856, qua `_conversation_invoke` (AG:5046-5057). | 1 đến 6 (`FINAI_MAX_MODEL_ROUNDS`; `route.max_model_rounds` bị bỏ qua ở exchange mode, AG:4405). |
| Write recovery | Khi model trên một non-WRITE route yêu cầu một WRITE tool: loop break (AG:4456-4465), hoặc trong `_continue_prepared_turn` (AG:5356-5362). Turn được chạy lại trên route đã xác nhận (AG:5523-5538). | (Các) round bị lãng phí cộng một loop mới, bị giới hạn bởi bộ đếm dùng chung (AG:5052-5055). |
| Publication repair | Một WRITE turn không tiếp tục mà kết thúc không có proposal trả về `UNVERIFIED_REPLY` với `model_text` (AG:4884-4887), rồi đi qua `_publish_conversation`, có thể repair một lần (AG:5115-5175). | +0 hoặc 1 |
| Transport retries | `FINAI_MODEL_MAX_ATTEMPTS` (mặc định 2, tối đa 3) cho mỗi logical round (AG:1992-2060); pooled path ở AG:2079+. | Theo từng round |

#### 2.2 Các trường hợp có round thừa dù thông tin đã có sẵn hoặc có thể suy ra cục bộ

1. **`account_write` không có name (hoặc type hay balance).**
   - Không có preflight và không có local slot check nào cho route này. `amount_fields` bỏ sót nó (AG:3407-3412), và không có nhánh `account_write` trong AG:3976-4325.
   - Catalog cung cấp `get_accounts` (route AG:1811/1853 cộng `_intent_catalog` AG:5446-5461). `CONV.PROMPT` bảo model gọi tool tương ứng khi thiếu dữ liệu (CONV:~39).
   - Chuỗi điển hình: round 1 `get_accounts`, rồi round 2 `request_clarification(field=name)`, được chuyển thành draft ở AG:4511-4521. Đó là **2 lần gọi Gemini chỉ để hỏi "tên là gì?"**.
   - `name`, `accountType` (keyword như tiền mặt, ngân hàng, momo, thẻ tín dụng) và `initialBalance` (`stated_amounts`) đều có thể trích xuất cục bộ, giống cách `goal_write` làm ở AG:4249-4286.
   - Kiểm tra trùng mà `get_accounts` phục vụ không được áp dụng trong `prepareAccount` (EXE:1200-1215). Spring chỉ thực thi nó ở Confirm, nên round này không mua thêm được sự an toàn nào.
2. **Category resolution của `transaction_write`.**
   - Chỉ `get_accounts` được preflight (AG:4197). Model phải dùng round 1 cho `get_categories`, đôi khi cả `get_transactions`, bị ép về page 1/50 ở AG:4540-4549.
   - Sau đó, `categoryId` bị ghi đè cục bộ bởi `_matching_category_ids` (AG:4577-4597). Lựa chọn của model không có thẩm quyền, nên round đó chỉ tồn tại để lấy categories.
   - Nếu model đề xuất ngay ở round 1 mà không đọc categories, turn kết thúc bằng một clarification `categoryId` với **choices rỗng** (AG:4593-4597, `options` được dựng từ kết quả chỉ có accounts). Đó là một clarification không có button sau một lần gọi Gemini.
   - "User không có ví": **không tái hiện được**. Nó trả về cục bộ với 0 lần gọi (AG:4203-4204), trước mọi lần gọi model, ở cả legacy và exchange mode. Đính chính (kiểm chứng trên log 1116 Phase 6.1, requestId 295a4923…): router trả `no_account` tại chỗ (modelRound 0), nhưng ở conversation mode kết quả local không có draft/proposal vẫn được chuyển sang `_continue_prepared_turn` (action_agent.py:5520-5522); vòng này bind catalog READ của route nên Gemini chạy 2 vòng, gọi lại `get_accounts` (cache hit) rồi diễn đạt lại. Tổng 2 lần gọi Gemini. Một edge case local liên quan: "tiền mặt" lọc sang `accountType=CASH` (AG:4195-4200), nên một user chỉ có ví ngân hàng nhận "chưa có ví phù hợp" (0 lần gọi, có thể là thông báo sai).
3. **Các route luôn đi qua model để chọn ID, không có preflight.**
   - `update_budget`: `budgetId` và `version` (AG:1847, guard AG:2537-2544). Ít nhất 2 round.
   - `update_schedule`: `scheduleId` (AG:1849). Ít nhất 2 round.
   - `create_schedule`: accounts và categories (AG:1851). Ít nhất 2 round; nó cũng không có local check cho amount hay field.
   - `contribute_group_fund`: `sourceAccountId` là bắt buộc nhưng không được preflight (AG:4124-4173 chỉ preflight groups và periods). Ít nhất 2 round.
   - `create_group_transaction`: categories trừ khi có nói "danh mục" (AG:4185), `sourceAccountId` cho personal source, members cho split. 2-3 round.
   - `create_child_spend` (guardian): categories (AG:4136-4160 chỉ preflight groups và wallets). Ít nhất 2 round.
4. **Các READ đã preflight lại được cung cấp trong catalog.**
   - Kết quả preflight được đưa cho model làm `authorized_read_data` (CONV:416-443), nhưng cùng các READ tool đó vẫn nằm trong catalog (AG:5446-5461).
   - Gọi lại trả `ALREADY_PROVIDED` (AG:5291-5294), nhưng mỗi lần vẫn tốn một round.
   - Biện pháp bỏ catalog sau một read lặp lại bị giới hạn ở `route.request_type != "write"` (AG:4842-4850), nên một WRITE turn có thể lặp đến mức chặn round (6).
   - Ảnh hưởng `goal_contribution_write` (`get_goals` được preflight), `debt_payment_write` (`get_debts`), `budget_write` (`get_categories`), `child_wallet_deposit_write` (`get_groups`, `get_group_finances`, `get_accounts`), và `group_*`.
5. **Clarification cho một field đã được điền.** Khi model gọi `request_clarification` cho một slot đã tồn tại, loop trả lời "already provided" và chạy thêm một round (AG:4516-4519).
6. **WRITE call không hợp lệ về schema.** Chúng re-prompt "Schema validation failed" (AG:4799-4820) cho đến khi gặp một batch không hợp lệ lặp lại (AG:4823-4829) hoặc chạm tool cap (AG:4851-4852). Một required field bị thiếu chỉ được biết sau một model round (AG:4810-4817), kể cả với các field rẻ để kiểm tra cục bộ (`create_account.name`, các field của schedule).
7. **Amount của goal mơ hồ.** Nó tốn một Gemini round chuyên dụng chỉ có thể tạo `request_clarification(targetAmount)` (AG:4276, 4340, 4437-4448). Fallback là một `clarification(...)` local với câu hỏi mặc định, nên lần gọi chỉ để diễn đạt câu hỏi.
8. **Semantic WRITE entry.** `write_intent_uncertain` và `no_rule_intent` thêm một lần gọi classifier trước loop thông thường (AG:3131-3136, 3457-3459, 2886-2925). Một semantic write chưa được xác nhận kết thúc bằng một câu hỏi local sau lần gọi đó (AG:2912-2918).
9. **Route guidance bị mất ở exchange mode.** `_route_guidance` (AG:2320-2396) chỉ dùng ở legacy mode. Với `conversation_messages`, các chỉ dẫn theo route ("call X then Y exactly once") biến mất (AG:4380-4382). Model chỉ thấy `CONV.PROMPT` cộng `preliminary.fields`, vốn chứa **tên** slot chứ không phải giá trị ở các turn đầu (AG:4381). Do đó nó không thể biết các ID đã resolve và có xu hướng đọc lại; các ID dù sao cũng bị ép ghi đè từ slots (AG:4627-4629).

#### 2.3 Kết quả WRITE local (0 Gemini) so với cần model

**Không bao giờ là 0.** Không WRITE route nào tạo ra một proposal PENDING mà không có ít nhất một Gemini round: proposal chỉ được append bên trong model loop (AG:4790-4794).

**Các kết quả 0-Gemini (tất cả là clarification hoặc từ chối cuối):**

| Area | Outcome | Code |
|---|---|---|
| All write routes | nhiều write intent | AG:3402-3406, 3044-3045 |
| All write routes | write route không có clause `PROPOSE_WRITE` | AG:3305-3309 |
| All write routes | thiếu amount (các route trong `amount_fields`) | AG:3407-3416 |
| All write routes | voice amount chưa resolve | AG:3155-3157 |
| All write routes | draft bị hủy | AG:3225-3232 |
| All write routes | "xác nhận" gõ dưới dạng text | AG:2955-2960 |
| All write routes | write bị phủ định | AG:1536-1538 |
| All write routes | uncertain write intent ở legacy mode | AG:3137 |
| `transaction_write` | `no_account`, `missing_destination`, `missing_source`, `missing_account`. Đính chính (kiểm chứng trên log 1116 Phase 6.1, requestId 295a4923…): router trả `no_account` tại chỗ (modelRound 0), nhưng ở conversation mode kết quả local không có draft/proposal vẫn được chuyển sang `_continue_prepared_turn` (action_agent.py:5520-5522); vòng này bind catalog READ của route nên Gemini chạy 2 vòng, gọi lại `get_accounts` (cache hit) rồi diễn đạt lại. Tổng 2 lần gọi Gemini. | AG:4190-4228 |
| `debt_payment_write` | `missing_debt_direction`, `no_debt`, `missing_debt` | AG:4229-4247 |
| `goal_write` | amount mơ hồ hoặc thiếu, thiếu deadline, account chưa resolve | AG:4249-4316 |
| `goal_contribution_write` / child | goal chưa resolve | AG:4317-4324 |
| `child_wallet_deposit_write` | source, amount, group, wallet, source account | AG:4053-4121 |
| `group_expense_write` / `group_fund_write` | `no_group`, `missing_group`, `missing_child_group`, `unresolved_child_wallet`, `missing_contribution_period`, `missing_payment_source`, `missing_financial_purpose`, `missing_split_details` | AG:4124-4184 |
| `own_child_wallet_write` | entry date không được hỗ trợ, thiếu transaction type | AG:3976-4001 |
| child account | help text cho transfer và deposit | AG:3428-3432 |
| `budget_write` | thêm category mà không có plan | AG:2988-2994 |

**Số Gemini round tối thiểu cho mỗi WRITE route khi đã có đủ thông tin** (giá trị điển hình trong ngoặc):

| Route | Tool | Min [typical] | Why |
|---|---|---|---|
| `child_wallet_deposit_write` | deposit_child_wallet | 1 [1] | mọi slot đều local |
| `own_child_wallet_write` | create_child_spend | 1 [1] | wallet và categories được preflight |
| `child_goal_contribution_write` | contribute_to_goal | 1 [1] | wallet và goal local |
| `goal_write` | create_goal | 1 [1] | amount, deadline, name, account local; model cho `goalType` và name |
| `debt_write` | create_debt | 1 [1] | không cần ID |
| `budget_write` | create_budget | 1 [1-2] | categories được preflight; có thể đọc lại |
| `goal_contribution_write` | contribute_to_goal | 1 [2] | `get_accounts` được cung cấp, không preflight |
| `debt_payment_write` | record_debt_payment | 1 [2] | tương tự |
| `account_write` | create_account | 1 [2] | `get_accounts` được cung cấp; không có local slot |
| `transaction_write` (TRANSFER) | create_transaction | 1 [1-2] | accounts được preflight |
| `transaction_write` (INCOME/EXPENSE) | create_transaction | 2 [2-3] | categories không được preflight |
| `budget_update_write` | update_budget | 2 [2] | budgets và version không được preflight |
| `schedule_update_write` | update_schedule | 2 [2] | schedules không được preflight |
| `schedule_write` | create_schedule | 2 [2-3] | accounts và categories không được preflight |
| `group_fund_write` | contribute_group_fund | 2 [2] | accounts không được preflight |
| `child_wallet_spend_write` | create_child_spend | 2 [2] | categories không được preflight |
| `group_expense_write` | create_group_transaction | 1 [2-3] | categories, accounts, members |

Cộng thêm +1 cho bất kỳ route nào đi vào qua semantic fallback.

---

### 3. Cơ hội tối ưu kèm ghi chú rủi ro (không đổi rule hay safety)

| # | Opportunity | Saves | Risk |
|---|---|---|---|
| O1 | Preflight `get_categories` cho `transaction_write`: kind từ text khi không mơ hồ, nếu không thì cả hai kind. Resolve `categoryId` bằng `_matching_category_ids` hiện có trước model. | 1 round cho mỗi INCOME/EXPENSE turn; đồng thời sửa clarification choices rỗng. | Thấp-trung bình. Regex suy luận kind có thể sai, nên fallback là đọc cả hai kind. Cùng các kiểm tra ownership được áp dụng (Spring EXE:925-927). |
| O2 | Thêm local slot extraction cho `account_write` (name, `accountType`, `initialBalance` qua `stated_amounts`), với các clarification local như `goal_write`. Không preflight `get_accounts` chỉ để kiểm tra trùng, vì Spring thực thi ở Confirm. | 1-2 round khi thiếu thông tin. | Thấp. Rủi ro chính là cách diễn đạt ranh giới của name. Giữ model cho lần gọi cuối để các business rule không đổi. |
| O3 | Preflight READ resolve ID cho `budget_update_write` (`get_budgets`), `schedule_update_write` (`get_schedules`), `group_fund_write` (`get_accounts`), `child_wallet_spend_write` (`get_categories`, EXPENSE) và `create_schedule` (accounts và categories), rồi chọn cục bộ bằng `dialog_options`/`choose` như các route khác đã làm. | 1 round mỗi route. | Thấp. Dùng cùng READ và receipts đã authorize. Với `update_budget`, version vẫn đến từ lần đọc và guard (AG:2537-2544). Sự mơ hồ vẫn đi tới clarification. |
| O4 | Bỏ khỏi catalog WRITE các READ tool đã có trong `authorized_read_data`, hoặc mở rộng rule "repeated read, no catalog" (AG:4842-4850) sang các WRITE route trong khi giữ WRITE tool và `request_clarification`. | 1+ round của các vòng ALREADY_PROVIDED. | Trung bình. Model vẫn phải đọc được một scope khác (ví dụ một account kind khác). Ưu tiên chỉ bỏ đúng các tool đã preflight. |
| O5 | Truyền các giá trị slot đã resolve (ID `ref_` đã alias) trong `preliminary`/`draft_data` ở các turn đầu, không chỉ `list(slots)` (AG:4381). | Ít đọc lại hơn. | Thấp. Các giá trị đã được alias; giữ override ở AG:4627-4629 làm authority. |
| O6 | Khôi phục một route guidance gọn ở exchange mode (AG:2320-2396 không được dùng ở đó). | Ít lần đọc thăm dò hơn. | Thấp. Độ dài prompt tăng nhẹ. |
| O7 | Proposal deterministic cho `child_wallet_deposit_write` (mọi slot đều local), có thể cả `own_child_wallet_write` và `child_goal_contribution_write`: dựng args và chạy cùng `_guard_proposal` và Pydantic validation, bỏ qua Gemini. | 1 round, và các route này trở thành 0-Gemini. | **Trung bình-cao.** Nó thay đổi kiến trúc đã được ghi tài liệu: "proposal only from model", observation `PROPOSAL` khi publish và các test. Description text sẽ cần một template. Cần product và safety sign-off. |
| O8 | Giới hạn round cho WRITE ở exchange mode bằng `min(route.max_model_rounds, cap)` (AG:4405). | Chặn trường hợp xấu nhất. | Thấp-trung bình. Một số route multi-read hợp lệ (group) có thể chạm cap; tinh chỉnh theo từng route. |
| O9 | Chạy conflict check của `create_budget` (non-monthly) và kiểm tra trùng account trước khi propose, dùng READ, để Spring `createPending` không abort toàn bộ chat turn sau Gemini (CHAT:285, EXE:999-1002). | Tránh các turn lãng phí. | Thấp. Spring vẫn là authority. |
| O10 | Trả về một `clarification(targetAmount)` local mà không cần Gemini round chuyên dụng cho goal amount mơ hồ (AG:4276, 4437-4448). | 1 round. | Thấp. Chỉ cách diễn đạt câu hỏi thay đổi. |

---

### 4. Các phát hiện đáng lưu ý (không đề xuất thay đổi)

1. Mọi WRITE proposal cần ít nhất một Gemini round. Các đường 0-Gemini chỉ là clarification và từ chối.
2. Exchange mode bỏ qua `route.max_model_rounds` (AG:4405) và `_route_guidance` (AG:4380). Các giới hạn theo route trong `_route_candidates` chỉ ảnh hưởng legacy mode.
3. Một exception `prepareWrite` trong `createPending` (budget stale, resource forbidden, schema) rollback toàn bộ chat turn (CHAT:222-255, 285). User thấy một lỗi, không phải một clarification.
4. Các proposal `update_schedule` không có version/fingerprint. `contribute_to_goal`, `record_debt_payment` và `create_transaction` kiểm tra lại state ở Confirm nhưng không so sánh các giá trị "before" của preview. `update_budget` (version) và monthly `create_budget` (revision hash) thì có mang change fingerprint.
5. Confirm đánh dấu các xung đột optimistic-lock là `FAILED`, vĩnh viễn (AEX:63-64, 69-80). Expiry là lazy, không có background expiry.
6. Các name-based fallback của Spring cho account và category, cộng default "first account" (EXE:1420-1492), cộng các heuristic substring cho category của child spend (EXE:1445-1467), chấp nhận ID không phải UUID một cách im lặng. Python thường ngăn được điều này; riêng Spring thì không.
7. Các service budget, debt và schedule không chặn child account ở Spring. Python routing là rào cản duy nhất, và `budget_write` được match trước nhánh child (AG:1590).
8. Một `transaction_write` turn mà model bỏ qua `get_categories` cho ra clarification `categoryId` không có option (AG:4593-4597).

## Phụ lục E – Finora FinAI – Kiểm kê mã có khả năng dư thừa (READ-ONLY audit)

Ngày: 2026-12-18 · Phạm vi: `pfm-ai-service/`, `backend/src/` (finai, analytics), `frontend-web/src`, `frontend-app/src`, `tests/`, `nginx/`, `docker-compose*.yml`, `Dockerfile`.
Không sửa/xóa bất kỳ file, DB, container hay cấu hình nào. Không gọi Gemini/dịch vụ ngoài. Không in secret.

### 0. Phương pháp và căn cứ runtime

- Script đọc-thuần trong scratchpad:
  - `refs.py`: dùng `ast` liệt kê tên top-level (def/class/assign) trong 8 module mục tiêu, grep theo ranh giới từ trên toàn bộ `.py/.java/.ts/.tsx/.js/.yml/.json/Dockerfile` của `pfm-ai-service, backend, tests, frontend-web, frontend-app, ai, database, nginx` (bỏ `venv, node_modules, target, build, dist, __pycache__`), tách tham chiếu prod và test (`test_*`, `tests/`, `*contrast_cases*`). Kết quả: `refs.json`.
  - `reach.py`: dựng đồ thị dùng-nội-bộ của module, lấy root = tên có tham chiếu prod bên ngoài + mã module-level, tính tập không tới được (kể cả “chết bắc cầu”) và tập chỉ tới được từ test. Kết quả: `reach.txt`.
  - `legacy_only.py`: các helper của `finai_read_safety` chỉ tới được qua `verified_reply`/`render_read_metrics`.
  - Lưu ý: grep theo từ nên tên chung (`overview`, `number`, `money`, `Metric`, `ISO`…) bị dương tính giả từ frontend/Java; các tên này đã được kiểm tay bằng mẫu `name(`.
- Môi trường 1116 (`docker inspect pfm-ai-service`, chỉ đọc tên biến + giá trị cờ FINAI_*/AI_* không bí mật):
  - **Không có** `FINAI_GEMINI_CONVERSATION_ENABLED` → mặc định `"true"` (main.py:920) ⇒ **conversation mode luôn bật**, `exchange` luôn khác `None` trên đường HTTP.
  - Không có `FINAI_P2_INTENT_CONTEXT`, `FINAI_P3_RECIPES`, `FINAI_P3_SEMANTIC`, `FINAI_P4_PLANNING` (mặc định `true`), `FINAI_P4_PARALLEL_READ` (mặc định `false`), `FINAI_P1_DISABLE_MEMO` (không đặt ⇒ memo bật), `FINAI_P0_TRACE` (không đặt ⇒ trace tắt).
  - Có: `FINAI_MAX_MODEL_ROUNDS=6`, `FINAI_MAX_TOOL_CALLS=8`, `FINAI_MODEL_MAX_ATTEMPTS=2`, `FINAI_MODEL_TIMEOUT_SECONDS=18`, `FINAI_TOOL_TIMEOUT_SECONDS=8`, `FINAI_REQUEST_BUDGET_SECONDS=60`, `FINAI_DEADLINE_RESERVE_SECONDS=2`, `FINAI_MAX_CONCURRENT_CHATS=6`, `FINAI_VOICE_*` (voice bật), `AI_GATEWAY_QUEUE_SIZE=32`, `AI_GATEWAY_QUEUE_SECONDS=1.5`, `AI_GATEWAY_LIVE_TEST_VERIFIED=0`.
  - Backend: `FINAI_SERVICE_URL=http://pfm-ai-service:8000`; `app.finai.intent-context-enabled` không override ⇒ mặc định `true` (FinAiChatService.java:51) ⇒ `structured=True` trong Python.
  - Image `finora-finai-local:1116-phase6.1`; SHA-256 của `main.py, action_agent.py, finai_conversation.py, finai_read_safety.py, finai_typed_reply.py, tools.py, agent.py` trong container **trùng** bản local ⇒ phân tích tĩnh áp dụng được cho runtime 1116.
  - Cổng 8000 của `pfm-ai-service` **không publish**; nginx chỉ proxy `location = /ws/voice` tới Python (nginx.conf:223-226). Mọi `/api/*` Python yêu cầu header `X-FinAI-Service-Secret` (main.py:63-71).
- Ghi chú phụ: `backend/target/finai-chat-adjust/python-src/` và `backend/target/finai-conversation-runner.py` là bản sao Python cũ trong thư mục build bị gitignore (`backend/.gitignore:2`); đã loại khỏi grep. Nhiều module FinAI mới (`finai_*.py`, `daily_briefing.py`) đang **untracked** trong git, nên không dùng được lịch sử git làm bằng chứng.

Thang phân loại: **[A] Chắc chắn đang sử dụng** · **[B] Có khả năng không còn sử dụng** · **[C] Chắc chắn không sử dụng** · **[D] Chưa đủ căn cứ kết luận**.

---

### 1. Đường legacy chat (LangGraph + tools.py) và endpoint cũ

| # | Mục | Vị trí | Phân loại | Bằng chứng |
|---|-----|--------|-----------|-----------|
| 1.1 | Python `POST /api/chat` (`chat_with_ai`) → `agent.run_chat` | main.py:1106 | **[B]** | Là route FastAPI nên vẫn reachable về kỹ thuật. Không caller nào: grep `"/api/chat"` trong `backend/src` chỉ thấy `FinAiLegacyController` (route **Spring**, không gọi Python) và `FinAiPublicError`; `FinAiAgentClient` chỉ gọi `/api/v1/agent/chat` (FinAiAgentClient.java:73); `AiAnalyticsClient` chỉ gọi analytics/daily-briefing/admin-stats. nginx không proxy; port không publish; cần secret. Chỉ `test_all_ai.py:81` (integration, skip nếu thiếu `FINORA_ANALYTICS_FIXTURE_USER`) gọi `agent.run_chat` trực tiếp. |
| 1.2 | Python `GET /api/chat/sessions`, `GET /api/chat/sessions/{id}/messages`, `DELETE /api/chat/sessions/{id}` | main.py:1054, 1073, 1092 | **[B]** | Không caller trong backend/frontend/tests (grep đường dẫn). Spring có route cùng path nhưng tự phục vụ từ `FinAiChatService`. `tests/finai-p1/clone_publication_gate.py:97` gọi `SPRING + /api/chat/sessions/...` (Spring, không phải Python). |
| 1.3 | `HTML_CHAT_UI` + `GET /` (`read_root`) | main.py:119-757, 764 | **[B]** (gần [C]) | JS trong trang gọi `fetch('/api/chat')`, `/api/forecast/balance`, `/api/behavior/profile`, `/api/recommendations` (main.py:343, 378, 516, 626) **không gửi** `X-FinAI-Service-Secret` ⇒ middleware trả 401 (main.py:63-71). Port không publish, nginx không proxy `/`. Route vẫn tồn tại nên không xếp [C]. ~640 dòng HTML. |
| 1.4 | `agent.py` (`get_system_prompt`, `get_agent`, `run_chat`) | agent.py:18, 50, 77 | **[B]** | Chỉ được import bởi `main.py:14` (cho 1.1) và `test_all_ai.py:81`. Prompt LangGraph cũ (agent.py:18-48) chỉ reachable qua 1.1. |
| 1.5 | `tools.py` – 13 LangChain `@tool` + `ALL_TOOLS` (đọc DB trực tiếp, không qua Spring) | tools.py:8-632 | **[B]** | Import duy nhất: `agent.py:7` (`from tools import ALL_TOOLS, resolve_user_id`). Không test nào import `tools`. `get_account_balances`, `get_spending_by_category`, `get_budget_status`, `get_category_spending_forecast`, `get_goal_completion_forecast` thậm chí chỉ xuất hiện trong `ALL_TOOLS`. Không trùng tên với `action_agent.TOOLS` ngoại trừ `get_child_wallet_info` (trùng tên, khác hiện thực: tools.py:552 đọc DB; action_agent gọi Spring). Đây là bộ tool thế hệ cũ, tách biệt hoàn toàn với 26 tool mới (action_agent.py:550-591, Spring `FinAiToolRegistry`). Rủi ro bảo mật nếu bị gọi: tool nhận `user_id` tham số, không qua context token. |
| 1.6 | `chat_guard.is_financial_follow_up` | chat_guard.py | **[B]** | Chỉ dùng bởi `agent.py:9` (legacy) và `test_chat_guard.py`. Các hàm khác của `chat_guard` (`is_in_scope_question`, `policy_request`, `data_subject`, `explicitly_off_topic`, `OUT_OF_SCOPE_REPLY`…) **[A]** – dùng trong action_agent.py:38 và finai_conversation.py:14. |
| 1.7 | Spring `FinAiLegacyController` (`POST/GET/DELETE /api/chat[/sessions…]`, `/api/v1/chat…`) | backend/.../finai/controller/FinAiLegacyController.java:16-58 | **[B]** | Bean `@RestController` đang được đăng ký. Không có client hiện tại gọi: frontend-web `aiApi.ts:169-205` (`sendChatMessage` dùng `finAiAgentApi`, còn `getChatSessions/getSessionMessages/deleteChatSession` gọi `/chat/sessions`) nhưng **không có importer** (chỉ `FinancialForecastScreen.tsx`/`SpendingAnalysisScreen.tsx` import, và chỉ các hàm forecast/analytics). frontend-app `aiChatApi.ts` (`aiAssistantApi`) không được import ở đâu. Chỉ `tests/finai-p1/clone_publication_gate.py:97` gọi GET messages. Rủi ro khi dọn: app Expo/mobile bản cũ có thể còn gọi (Javadoc ghi “Temporary authenticated adapter for existing web/mobile chat clients”). |
| 1.8 | `FinAiPublicError.appliesTo` nhánh `/api/chat`, `/api/v1/chat` | FinAiPublicError.java:36-38 | **[B]** | Chỉ có ý nghĩa khi 1.7 còn tồn tại. |
| 1.9 | frontend-web `sendChatMessage`, `getChatSessions`, `getSessionMessages`, `deleteChatSession` | frontend-web/src/modules/ai-assistant/api/aiApi.ts:169-205 | **[C]** | grep toàn bộ `frontend-web/src`, `frontend-app/src`, `frontend-app/app`: không có tham chiếu ngoài định nghĩa; hai file import `aiApi` chỉ lấy forecast/analytics (đã kiểm danh sách import). Không phải route, không phải entrypoint. |
| 1.10 | frontend-app `aiChatApi.ts` (`aiAssistantApi`) | frontend-app/src/modules/ai-assistant/api/aiChatApi.ts | **[C]** | Không file nào import `aiChatApi`/`aiAssistantApi` (grep `frontend-app` trừ node_modules). |
| 1.11 | `live_read_tool_selection.py` | pfm-ai-service/live_read_tool_selection.py | **[B]** | Script thủ công gọi Gemini thật (“Manual/live Gemini tool-selection audit”); không có tham chiếu nào; vẫn bị `COPY . .` vào image (Dockerfile). Dùng `SYSTEM_PROMPT`, `_model`, `_route_tools`, `_runtime_prompt`. |

Các module analytics (`forecaster.py`, `forecast_engine.py`, `anomaly_detector.py`, `anomaly_engine.py`, `behavior_profiler.py`, `behavior_engine.py`, `recommender.py`, `daily_briefing.py`) – **[A]** cho luồng analytics: Spring `AiAnalyticsController` gọi `/api/forecast/*`, `/api/anomalies*`, `/api/recommendations`, `/api/behavior/profile`; `DailyBriefingService.java:111` gọi `/api/internal/daily-briefing`. Liên quan FinAI tool: **chỉ** `behavior_profiler` nằm trong luồng tool mới (`get_spending_profile` → `FinAiToolExecutor.java:464` gọi `/api/behavior/profile?finai_provenance=true`). Forecast/anomaly/recommendation chỉ được FinAI chat dùng qua `tools.py` legacy ⇒ đường FinAI mới không có tool tương đương (khác biệt chức năng cần biết nếu dọn legacy). `action_dialog.py`, `finai_advisor.py`, `finai_planning.py` **[A]** (import trong action_agent.py:25, 42-43), trừ các phần nêu ở mục 3.

---

### 2. Hàm/hằng không được gọi (8 module mục tiêu)

#### 2a. Không có tham chiếu nào (prod và test), không tới được bắc cầu

| Mục | Vị trí | Phân loại | Bằng chứng |
|-----|--------|-----------|-----------|
| `budget_at_limit(entry)` | finai_read_safety.py:590 | **[C]** | 0 tham chiếu ngoài dòng định nghĩa trong toàn repo (py/java/ts/test); không phải route/bean/entrypoint; không có `getattr`/chuỗi tên. |
| `parse_write_intent(text)` | finai_conversation.py:482 | **[C]** | 0 tham chiếu ngoài định nghĩa. |
| `WriteIntentDecision` | finai_conversation.py:477 | **[C]** | Chỉ được dùng bởi `parse_write_intent` (chết) ⇒ chết bắc cầu (reach.py). |
| `SEMANTIC_INTENTS` | finai_intent_context.py:654 | **[C]** | 0 tham chiếu ngoài định nghĩa. |

#### 2b. Chỉ được tham chiếu từ test

| Mục | Vị trí | Phân loại | Test tham chiếu |
|-----|--------|-----------|-----------------|
| `_declaration(spec)` | action_agent.py:1221 | **[B]** | test_action_agent.py:8,123,131 |
| `_resolve_category_id` | action_agent.py:2456 | **[B]** | test_action_agent.py:11,756-762 |
| `_eligible_write_confirmation` | action_agent.py:5465 | **[B]** | tests/finai-acceptance/test_typed_publication.py:206,230 |
| `excluded_selectors` | finai_intent_context.py:536 | **[B]** | tests/finai-acceptance/test_business_semantics_repair.py:10,173 |
| Cụm “typed reference rendering” của `finai_typed_reply`: `FactBlock`(16), `FactValidationError`(34), `PROSE_LEADS`(455), `PROSE_FOLLOWUPS`(456), `_spoken_value`(459), `_sentence`(466), `_prose_parts`(470), `validate_references`(544), `render_blocks`(548), `_resolve_references`(553 → hết file, ~250 dòng) | finai_typed_reply.py | **[B]** | Không module prod nào import; prod chỉ dùng `offered_facts` (finai_conversation.py:17,147,680) và `collect_facts`/nhãn qua đó. Test: test_typed_publication.py, test_typed_presentation.py, test_business_semantics_repair.py. Đây là pipeline “typed claims/FactBlock” cũ; runtime hiện publish văn bản Gemini đã kiểm (`_publish_conversation`). |

Không phát hiện tên chết trong `finai_evidence.py`, `finai_intent_policy.py`, `tools.py` (nội bộ module) — nhưng toàn bộ `tools.py` thuộc mục 1.5.

---

### 3. Đường READ cũ (legacy, `exchange is None`) và mới (conversation) cùng tồn tại

Cơ chế: `run_action_chat(..., conversation_enabled=False)` (action_agent.py:5491-5503) đặt `exchange=None` khi cờ tắt. HTTP luôn truyền `os.getenv("FINAI_GEMINI_CONVERSATION_ENABLED","true")=="true"` (main.py:920) và cờ **không được đặt** trên 1116 ⇒ runtime luôn conversation mode. Có **19** điều kiện `exchange is None` trong action_agent.py (3158, 3449, 3478, 4341, 4405-4406, 4422, 4484, 4493, 4637, 4696, 4736, 4755, 4864, 4875, 4919, 4926, 5511, 5515).

Lưu ý mâu thuẫn mặc định: tham số hàm mặc định `False`, còn env mặc định `"true"`. Nhiều test (tests/finai-p1/test_p3_recipes.py, test_p4_planning.py, test_safety.py, test_write_closure.py, test_goal_freeze.py, test_p2_intent_context.py, finai-p0/test_p01_tool_defaults.py, test_finai_connection.py…) gọi `run_action_chat` **không** truyền `conversation_enabled=True` ⇒ đang kiểm thử đường legacy; test_finai_connection.py:316 còn đặt cờ `false` tường minh.

| # | Mục | Vị trí | Phân loại | Bằng chứng |
|---|-----|--------|-----------|-----------|
| 3.1 | Kết xuất READ tất định trong `_run_action_chat`: `verified_reply(...)` ở các nhánh category_directory, voice_wallet_balance, draft_group_fund_read, recipe, cuối vòng tool | action_agent.py:3744, 3854, 3872, 3919, 4904 | **[B]** (chỉ legacy) | Mỗi nhánh đều có `if exchange is not None: return UNVERIFIED_REPLY` (hoặc biểu thức tương đương) đứng trước; ở cuối vòng lặp, conversation mode `return` tại 4884-4887 trước khi tới `elif route.request_type != "casual"` (4895-4918). Tới được khi đặt cờ `false`; được test bao phủ. |
| 3.2 | `render_read_metrics` (business_recipe `read_metrics`) | action_agent.py:3799, 3823, 4914; finai_read_safety.py:612-871 | **[B]** | 3799 nằm sau nhánh `exchange is not None → return` (3792-3797); 3823 sau `return` 3822; 4914 thuộc nhánh legacy 3.1. Trong conversation mode, nhánh read_metrics chỉ làm preflight + đặt `exchange["prepared_read"]` rồi trả placeholder. |
| 3.3 | Helper chỉ phục vụ 3.1/3.2 trong finai_read_safety: `entry_amounts`(313), `overview`(332), `budget_summary`(393), `goal_summary`(405), `budget_rows`(412), `ranked_expenses`(454), `budget_metric`(499), `budget_item_metric`(553), `goal_rows_reply`(658), `transaction_page`(675), `conflicting_metrics`(704), `calendar_reply`(804), `verified_count`(837), `wallet_mentioned`(856), `verified_reply`(872-1138) | finai_read_safety.py | **[B]** | `legacy_only.py`: chỉ tới được qua `verified_reply`/`render_read_metrics`; `overview(` chỉ được gọi ở 914; `budget_summary`/`goal_summary` chỉ ở 385/383/956/963. ≈550 dòng. |
| 3.4 | `debt_claims` | finai_read_safety.py:233; action_agent.py:4760 | **[B]** | Gọi trong fast path legacy (4755 `exchange is None and simple_read`) và trong `verified_reply`. |
| 3.5 | `_simple_read_fast_path` → `_child_wallet_read_answer` | action_agent.py:2273, 2197 | **[B]** | 2273 chỉ gọi ở 4757 (điều kiện 4755 `exchange is None`); `_child_wallet_read_answer` gọi ở 2285/2287 (trong fast path), 3974 (sau `return` 3972), 4045 (sau `return` 4041). |
| 3.6 | `action_dialog.spending_assessment` | action_dialog.py:81; action_agent.py:4049 | **[B]** | Sau `if exchange is not None: return` (4040-4041). |
| 3.7 | `finai_planning.render_plan`, `render_category_plan`, `category_inputs` | finai_planning.py:224-406 | **[B]** | `render_plan` chỉ gọi ở action_agent.py:3886 với `UNVERIFIED_REPLY if exchange is not None or memo.conflicts else p4.render_plan(...)`; 2 hàm còn lại chỉ gọi từ `render_plan`. `compile_plan`/`execute_plan` **[A]** (dùng ở cả hai mode). |
| 3.8 | `recipe_financial_knowledge` (`lai kep la gi` → `render_general(..., "interest")`) | action_agent.py:3478-3486 | **[B]** | Điều kiện `exchange is None and recipes_enabled ...`. |
| 3.9 | `render_general` khi `casual and exchange is None` | action_agent.py:4926-4932 | **[B]** | Chỉ legacy. `render_general` ở 5193 (capability fallback trong `_publish_conversation`) **[A]**. |
| 3.10 | Bộ phân loại JSON inline “Classify only…” | action_agent.py:3158-3190 | **[B]** | Điều kiện `exchange is None and typed_route is None and structured ...`. Conversation mode dùng `semantic_resolve` / `conversation.semantic_messages` (2837) thay thế. |
| 3.11 | `p1_scope` trả `UNVERIFIED_REPLY` khi `exchange is None and in_scope` | action_agent.py:3449-3450 | **[B]** | Chỉ legacy. |
| 3.12 | Trần vòng/tool theo route (`route.max_model_rounds/max_tool_calls`) | action_agent.py:4405-4406 | **[B]** | Conversation mode dùng trần toàn cục (`FINAI_MAX_MODEL_ROUNDS=6`, `FINAI_MAX_TOOL_CALLS=8`); giá trị trần theo route trong `ToolRoute(...)` chỉ có hiệu lực ở legacy. |
| 3.13 | Nhánh nhắc “calendar sources missing”, kiểm tra JSON-like final text, `ToolRequiredError` khi thiếu read | action_agent.py:4484-4497, 4875-4877, 4919-4920 | **[B]** | Đều có `exchange is None`. |
| 3.14 | `_invoke_with_controlled_retry` | action_agent.py:4423 (legacy) / 2837, 3183, 5057 | **[A]** | Còn dùng gián tiếp qua `_conversation_invoke` (5057) và semantic classifier (2837). |
| 3.15 | Chuẩn bị đọc trong conversation mode: `deterministic_read` (`_deterministic_read_plan`, 764; dùng 3638-3663), `prepared_read` (3517-3650, 3733), `personal_advice` (3665-3734, `exchange["advisor"]=True` 3715), `read_metrics`/business_recipe (3785-3822, 3909-3917), complex plan (3878-3897) | action_agent.py | **[A]** | Điều kiện `exchange is not None` (hoặc chung cho cả hai mode) và cờ P2/P3/P4 mặc định `true`, Spring luôn gửi `intentContext`. |
| 3.16 | `_continue_prepared_turn`, `_publish_conversation`, `conversation.model_messages/knowledge_messages/semantic_messages/read_packet/financial_text_error/advisor_reply_issues/knowledge_text_safe` | action_agent.py:5304, 5060; finai_conversation.py | **[A]** | Gọi từ `run_action_chat` khi `exchange` khác None (5515-5539). |

---

### 4. Nhánh fallback/repair không tới được theo logic hoặc cấu hình

| # | Mục | Vị trí | Phân loại | Bằng chứng |
|---|-----|--------|-----------|-----------|
| 4.1 | `advisor=exchange.get("advisor", False)` truyền vào `financial_text_error`; vế `exchange.get("advisor")` trong điều kiện thoát repair | action_agent.py:5124-5129, 5154 | **[C]** (vế điều kiện) | Khối `if exchange.get("advisor"):` (5091-5112) luôn `raise` hoặc `return`, nên trong vòng repair (5113+) `exchange.get("advisor")` luôn falsy. Lập luận luồng điều khiển, không phụ thuộc cấu hình. |
| 4.2 | Fallback `unsupported_budget_scope`, `unsupported_advisor_feasibility` | action_agent.py:5176-5179 | **[C]** (trên đường prod duy nhất) | Hai mã này chỉ được sinh trong `_advisor_clause_error` (finai_conversation.py:995-1036, trả về tại 1010, 1024, 1027), mà hàm này chỉ được gọi khi `advisor=True` (1054) hoặc từ `advisor_reply_issues` (628, nhánh advisor đã `raise AdvisorResponseError`, không đi vào fallback). `financial_text_error` chỉ có 1 caller prod (action_agent.py:5124) và tại đó advisor luôn False (4.1). |
| 4.3 | Các nhánh `advisor and ...` trong `numeric_text_error` (1045-1057, 1072, 1078, 1087-1091, 1104-1108) khi đi qua `financial_text_error` | finai_conversation.py | **[B]** | Từ prod chỉ tới được qua `financial_text_error(advisor=False)`; chỉ test (test_finai_advisor_planning.py:132-210) truyền `advisor=True`. |
| 4.4 | `unverified_calculation` fallback | action_agent.py:5180 | **[A]** | Sinh ở finai_conversation.py:1112/1117 không phụ thuộc advisor. |
| 4.5 | Fallback khi `ToolExecutionError` trước model (“Nguồn dữ liệu Finora tạm thời chưa phản hồi”) | action_agent.py:5508-5514 | **[A]** | Conversation mode. |
| 4.6 | Đọc song song trong `execute_plan` | finai_planning.py:167-220 | **[B]** | `FINAI_P4_PARALLEL_READ` mặc định `"false"`, không đặt trên 1116 ⇒ luôn tuần tự. |
| 4.7 | Tắt memo (`FINAI_P1_DISABLE_MEMO`) | finai_read_safety.py:145 | **[B]** | Không đặt ⇒ nhánh tắt memo không hoạt động trên 1116. |
| 4.8 | P0 trace (`FINAI_P0_TRACE`) | finai_p0_trace.py:28 | **[D]** | Tắt trên 1116 nhưng là công cụ chẩn đoán có chủ đích, test dùng. |
| 4.9 | `CONVERSATION_PROMPT` + hậu tố “Select exactly one template ID … Return only the ID.” | action_agent.py:620-632, 4344-4349 | **[D]** (có rủi ro) | Template ID chỉ được tiêu thụ bởi `render_general(message, route.reason, final_text)` ở nhánh legacy 4926. Ở conversation mode, route `casual` vẫn có thể tới vòng tool (ví dụ 4882 xử lý `exchange is not None and casual`), khi đó output của model đi vào `exchange["model_text"]` rồi `_publish_conversation` — nếu xảy ra, ID thô có thể bị công bố. Phần lớn casual (knowledge/advice) đã được chuyển sang `knowledge_messages` trước đó (2896, 2952, 2984, 3153, 3469), nên không chứng minh được bằng phân tích tĩnh; cần replay offline để kết luận. |

---

### 5. Prompt cũ/mới

| Prompt | Vị trí | Phân loại | Reachability |
|--------|--------|-----------|--------------|
| `SYSTEM_PROMPT` | action_agent.py:594 | **[A]** | Dùng ở 4351 cho route không casual, ở cả hai mode (conversation gọi `_conversation_invoke` với cùng `messages`). Cũng dùng bởi `live_read_tool_selection.py`. |
| `CONVERSATION_PROMPT` | action_agent.py:620 | **[A]** cho legacy / **[D]** cho conversation | Xem 4.9. |
| `_runtime_prompt` | action_agent.py:658 | **[A]** | Gắn vào SYSTEM_PROMPT. |
| `finai_conversation.PROMPT`, `ADVISOR_PROMPT` | finai_conversation.py:20, 188 | **[A]** | `model_messages` (438), action_agent.py:5040-5047. |
| `KNOWLEDGE_PROMPT`, `SEMANTIC_PROMPT` | finai_conversation.py:322, 376 | **[A]** | Qua `knowledge_messages`, `semantic_messages` (được action_agent gọi). |
| Prompt classify inline | action_agent.py:3159-3190 | **[B]** | Chỉ legacy (3.10). |
| `agent.get_system_prompt` (LangGraph) | agent.py:18-48 | **[B]** | Chỉ qua Python `/api/chat` (1.1). |

---

### 6. Adapter/projection/DTO trùng lặp

| # | Cặp | Phân loại | Nhận xét |
|---|-----|-----------|----------|
| 6.1 | Spring `FinAiReadEvidence.describe` (FinAiReadEvidence.java:12-167, gọi ở FinAiToolExecutor.java:212) ↔ Python `finai_evidence.ADAPTERS`/`ROWS`/`EvidenceRegistry` (finai_evidence.py:10-84, 146+) | **[A]** cả hai | Không phải bản sao: Spring sinh descriptor (tên profile, scope, coverage, period, filters, receipt), Python kiểm descriptor và ánh xạ profile → đường dẫn metric. Từ vựng profile được nhân đôi (categories, accounts/assets, childWallet, profile/childProfile, transactions, cashflow…scenario, budgetList/budgetSummary/budgetItems, goalList/goalSummary, debtList/debtSummary/debtCalendar, schedules/scheduleCount, groups, các section nhóm); đã đối chiếu: khớp. Rủi ro: lệch hợp đồng `finai-evidence-v1` khi chỉ sửa một bên. |
| 6.2 | `finai_read_safety.overview`/`budget_summary`… (kết xuất văn bản) ↔ `finai_typed_reply.collect_facts`/`offered_facts` (fact) | read_safety-render **[B]**, `offered_facts` **[A]** | Hai cơ chế song song trên cùng dữ liệu evidence: render tất định (legacy, mục 3.3) và fact cho bộ kiểm số liệu của Gemini (`numeric_text_error` qua `offered_facts`). `render_blocks`/`validate_references` của typed_reply là thế hệ thứ ba, chỉ còn test (2b). |
| 6.3 | `FinAiToolDefinition` (`description`, `inputSchema`, `outputSchema`, `permission`, `timeout`) ↔ Python `ToolSpec.description/args_model` | **[D]** | Trong `backend/src/main` chỉ dùng `name`, `mode`, `allowedArguments`, `requiredArguments` (FinAiToolRegistry.java:362-364, OperationMetricWriter.java:50-51). Các trường còn lại chỉ đọc bởi `FinAiP0CatalogTest` để so với `tests/finai-p0/spring-catalog.json` (baseline hợp đồng). Không phải dead theo định nghĩa test-contract, nhưng không ảnh hưởng runtime; mô tả tool thực sự gửi Gemini nằm ở Python. |
| 6.4 | `FinAiAgentClient.AgentRequest/AgentResponse/Proposal/HistoryItem/AgentDraft` (FinAiAgentClient.java:176-197) ↔ Python `ActionChatRequest/ActionChatResponse/ActionProposal/ActionHistoryItem` (main.py:791-830) | **[A]** | Hai đầu của cùng hợp đồng HTTP nội bộ, không phải trùng thừa. |
| 6.5 | `FinAiLegacyController.LegacyChatRequest/LegacyChatResponse` ↔ `FinAiChatRequest/FinAiChatResponse` | **[B]** | Adapter chỉ phục vụ 1.7. |
| 6.6 | DTO trong `finai/dto` và `finai/tool`: không thấy class trùng tên/ngữ nghĩa; tất cả class đều có ≥1 tham chiếu main (đếm bằng grep tên class). `FinAiLegacyController` 0 tham chiếu (bình thường với controller, xem 1.7). | **[A]** | — |

---

### 7. Metric được tính ở nhiều tầng

| Metric | Spring | Python | Phân loại / Nhận xét |
|--------|--------|--------|------------|
| `remaining` của budget | `BudgetItem.remaining` (entity), FinAiToolExecutor.java:403 gửi `remaining`; `BudgetService.java:696` tính `totalRemaining = total - spent` | finai_read_safety.py:398, 425-435 (kiểm `total - spent == remaining` rồi **tự tính lại** `total - spent` với `operation="DIFFERENCE"`); finai_typed_reply.py:321 `remainingDerived`; finai_conversation.py:265-271 kiểm lại đẳng thức | Trùng có chủ đích (kiểm chéo + claim phép tính). Phần read_safety thuộc đường legacy [B]; phần conversation/typed_reply [A]. |
| `usedPercent` | `BudgetListResponse.percentageUsed` (BudgetListResponse.java:42) có tồn tại nhưng FinAiToolExecutor **không** chuyển trường này vào payload budget items | finai_conversation.py:274 tự tính `spent*100/limit` (ROUND_HALF_UP, 2 chữ số), dùng ở 1015, 1075-1077 | [A] Python; nguy cơ lệch cách làm tròn với UI (Spring). |
| `netCashFlow` / chênh lệch thu-chi | `TransactionService.java:981, 1310`; `FinAiChildWalletLedger.java:84` | `finai_evidence` đọc `summary.netCashFlow` (ADAPTERS); `finai_typed_reply.py:174-175` tự tính `incomeExpenseGap = income - expense` cho profile 50/30/20 | [A] cả hai; Python tính lại cho `get_spending_profile` vì payload profile không có netCashFlow. |
| Tổng mục tiêu/nợ (`totalSaved`, `total_remaining`) | GoalService / DebtService (`DebtService.java:576-588`) | Python chỉ đọc qua ADAPTERS, không tính lại | [A], không trùng. |
| Tỷ lệ tiến độ mục tiêu (`.ratio`) | (UI/Spring có progress) | finai_typed_reply.py:323-324 tự tính | [A]; trùng logic với UI. |

---

### 8. Tóm tắt theo phân loại

- **[C] Chắc chắn không sử dụng** (không tham chiếu, không route/bean/entrypoint): `finai_read_safety.budget_at_limit` (590), `finai_conversation.parse_write_intent` (482) + `WriteIntentDecision` (477), `finai_intent_context.SEMANTIC_INTENTS` (654), frontend-web `aiApi.ts` 4 hàm chat cũ (169-205), frontend-app `aiChatApi.ts` (toàn file); về luồng điều khiển: vế `exchange.get("advisor")` trong vòng repair và fallback `unsupported_budget_scope`/`unsupported_advisor_feasibility` ở `_publish_conversation` (action_agent.py:5124-5179).
- **[B] Có khả năng không còn sử dụng**: chuỗi legacy Python `/api/chat` + sessions + `GET /` HTML UI → `agent.py` → `tools.py` (≈1.500 dòng tính cả HTML); Spring `FinAiLegacyController`; `live_read_tool_selection.py`; toàn bộ nhánh `exchange is None` trong `_run_action_chat` cùng renderer tất định (`verified_reply`, `render_read_metrics` + ~15 helper ≈550 dòng ở finai_read_safety; `render_plan` cụm ≈180 dòng ở finai_planning; `_simple_read_fast_path`, `_child_wallet_read_answer`, `spending_assessment`); cụm `render_blocks`/`validate_references`/`FactBlock` của finai_typed_reply (chỉ test); 4 helper chỉ-test trong action_agent/intent_context; nhánh song song P4 và tắt memo (do cờ).
- **[D] Chưa đủ căn cứ**: hậu tố template-ID của `CONVERSATION_PROMPT` trong conversation mode (có thể là lỗi tiềm ẩn); các trường catalog của `FinAiToolDefinition` (chỉ dùng cho test hợp đồng); P0 trace.
- **[A] Chắc chắn đang sử dụng**: đường `/api/v1/agent/chat` → `run_action_chat` (conversation) → preflight `prepared_read`/`deterministic_read`/`personal_advice`/business_recipe/complex plan → `_continue_prepared_turn` → `_publish_conversation`; `finai_evidence` + `FinAiReadEvidence`; `offered_facts`; analytics endpoints dùng bởi Spring.

### 9. Rủi ro/lợi ích nếu dọn sau này (không khuyến nghị xóa trong đợt này)

- Legacy `/api/chat` + `tools.py`: lợi ích lớn (giảm bề mặt tấn công — tool nhận `user_id` tự do, đọc DB trực tiếp, bỏ qua context token/receipt; bớt ~1.500 dòng; bỏ phụ thuộc `langgraph`, `langchain_ollama` nếu không chỗ nào khác dùng — chưa kiểm). Rủi ro: mất chat có forecast/anomaly/recommendation (đường mới không có tool tương đương); `test_all_ai.py` phải sửa.
- `FinAiLegacyController`: rủi ro với app mobile bản cũ (Expo) còn gọi `/api/chat`; nên kiểm log truy cập trước.
- Nhánh `exchange is None`: đây vẫn là “kill switch” khi đặt `FINAI_GEMINI_CONVERSATION_ENABLED=false` và đang được phần lớn test P1/P3/P4 bao phủ (vì mặc định tham số hàm là `False`). Dọn sẽ phải viết lại các test đó sang conversation mode và mất đường dự phòng không cần Gemini cho phần kết xuất. Nên đồng bộ mặc định hàm với env trước.
- Mã [C] nhỏ (`budget_at_limit`, `parse_write_intent`, `SEMANTIC_INTENTS`, frontend chat cũ): rủi ro thấp, lợi ích thấp.
- Hợp đồng `finai-evidence-v1` (6.1) và các metric tính lại (mục 7): không nên gộp; nên có test parity hai phía để tránh lệch.

### Phụ lục: file trong thư mục audit
- `C:/Users/ADMIN/AppData/Local/Temp/claude/s/288180843056/scratchpad/audit/refs.py`, `refs.json` – kiểm kê tham chiếu
- `C:/Users/ADMIN/AppData/Local/Temp/claude/s/288180843056/scratchpad/audit/reach.py`, `reach.txt` – khả năng tới được
- `C:/Users/ADMIN/AppData/Local/Temp/claude/s/288180843056/scratchpad/audit/legacy_only.py` – helper chỉ phục vụ renderer legacy
- (`tmp/size.py` trong thư mục này không do lần audit này tạo; không động tới.)

