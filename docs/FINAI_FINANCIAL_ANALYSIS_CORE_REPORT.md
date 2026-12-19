# FinAI – Phase 2: Financial Analysis Core · Báo cáo nghiệm thu

Ngày: 18/12/2026 · Phạm vi: Phase 2.0 → 2.6 theo phương án B đã duyệt. Baseline giữ nguyên là vòng Answer Quality ([FINAI_ANSWER_QUALITY.md](FINAI_ANSWER_QUALITY.md)).

Trạng thái: hoàn thành Phase 2, **dừng chờ PO nghiệm thu trước Phase 3**. Chưa đồng bộ 1116. Không migration, không commit, push hay deploy. Không gọi Gemini thật. Không sửa dữ liệu thật: mọi kiểm thử nghiệp vụ chạy trên clone `findef`, là bản sao từ volume chỉ đọc `finbrief16530_db`.

Tóm tắt kết quả:

| Hạng mục | Kết quả |
|---|---|
| Core phân tích (Python thuần, không DB, không Gemini) | 13 module, 9 loại chỉ tiêu có kiểu, 106–111 chỉ tiêu mỗi người dùng có dữ liệu |
| SQL oracle độc lập | **944/944** kiểm tra, 22 người dùng (gồm 1 người dùng 5.148 giao dịch và 1 người dùng seed ca biên) |
| 36 tình huống Phase 1 | **36/36** ở tầng dữ liệu; 10 tình huống còn phần trình bày thuộc Phase 3 |
| Unit Python | 853 passed / 22 skipped (= 819 baseline + 34 test mới) |
| Spring | 396 tests, 0 fail, 0 error, 133 skipped; FinAI 81/81 (78 cũ + 3 mới) |
| Acceptance / P1 / contrast / voice | 228 / 148 / 349 / 119 (không đổi) |
| Bench, holdout, NL dev/eval/holdout | Không đổi (chỉ khác số đo thời gian); false WRITE 0 |
| Clone READ / multi-turn / WRITE / SQL | 12/12 · 11/11 · 15/15 + 15/15 · 70/70 (không đổi) |
| READ analysis, dữ liệu lớn (5.148 giao dịch) | 543 ms → **159 ms** sau tối ưu; dữ liệu thường 73–91 ms; các READ hiện có không đổi |

---

## 1. Kiến trúc

```
Gemini ──(không thể yêu cầu "analysis": schema Pydantic Python không có giá trị này)──┐
                                                                                      │
Python (Phase 3 mới nối) ── get_financial_overview{sections:["analysis"]} ──► Spring internal tool
                                                                              │ JWT/HMAC context, Final Authorization giữ nguyên
                                                                              ▼
                                         FinAiToolExecutor.readOverview ─► FinancialAnalysisDataService.read (chỉ đọc)
                                                │   + DebtService (lịch kỳ trả) + BudgetService (ngân sách trong cửa sổ)
                                                ▼
                                         Evidence + Receipt (giao thức ký KHÔNG đổi; chỉ thêm resource refs)
                                                │
Python ◄─────────────── envelope {data.analysis, evidence.receipt} ◄──────────┘
   │
   ▼
finai_analysis.analyze_envelope()  ← kiểm tra evidence version, sourceClosure, receipt, tool
   │   foundation → health / spending / budget / forecast / saving / goals / debt / risk (chỉ module cần)
   ▼
Registry các Indicator có kiểu (FACT, DERIVED, TREND, RISK, FORECAST, ASSUMPTION, SCENARIO,
                               RECOMMENDATION_INPUT, LIMITATION)
   ├─ select(intent) ≤ 30 chỉ tiêu   → (Phase 3) đưa vào prompt Gemini
   ├─ Simulator (8 kịch bản what-if, writesData=false)
   └─ verify.check_claim / check_registry  → (Phase 3) nền tảng cho verifier có kiểu
```

Nguyên tắc đã giữ:
- **Không xây lại kiến trúc FinAI.** Vẫn 12 tool READ và 14 tool WRITE; API public không đổi.
- **Chỉ thêm giá trị `analysis`** vào enum `sections` của tool READ có sẵn `get_financial_overview`, chỉ ở phía Spring.
- Router, pipeline Chat/Voice, JWT, HMAC, Receipt, Evidence, Final Authorization, quyền cá nhân, nhóm và ví trẻ, WRITE PENDING/Confirm: **không đổi**.
- **Fast-path READ không đi qua core.** Python không gọi core ở đâu trong pipeline: ngoài test, `grep finai_analysis` chỉ thấy `anomaly_engine.py` dùng lại `robust_gate`. Schema Pydantic `GetFinancialOverviewArgs` từ chối `"analysis"` (có test `test_gemini_cannot_request_the_analysis_section`).
- **Core thuần.** Không import DB, HTTP hay Gemini. Đầu vào là dữ liệu Spring đã cấp quyền và có receipt. Đầu ra là chỉ tiêu có công thức, input, độ phủ và giới hạn.

## 2. Các file thay đổi

**Spring (backend)**

| File | Loại | Nội dung |
|---|---|---|
| `modules/analytics/service/FinancialAnalysisDataService.java` | Mới (284 dòng) | Đọc dữ liệu phân tích, tất cả là SQL aggregate, chỉ đọc, `REPEATABLE_READ`. Gồm: `categoryMonths` (tháng × loại × danh mục × kind), `recentRows` (tối đa 600 dòng, dạng cột), `coverage`, `accounts`, `debts` (entity), `goals`, `goalContributions` (aggregate theo tháng), `scheduleOccurrences` (RecurrenceService). Đặt `jit=off` và `plan_cache_mode=force_custom_plan` **cục bộ trong transaction** (mục 13). |
| `modules/finai/tool/FinAiToolExecutor.java` | Sửa | Thêm section `analysis`. Từ chối mọi bộ lọc (child, accountId, categoryName, comparison) **trước khi đọc bất kỳ dịch vụ nào**. Thêm `readAnalysis` (kèm debtOccurrences và budgets trong cửa sổ). `addAnalysisEvidence` gắn mọi tài nguyên trả về vào evidence; tài nguyên report-source đọc một lần trên cửa sổ hợp. Bỏ cashflow khi chỉ hỏi snapshot hoặc analysis. |
| `modules/finai/tool/FinAiReadEvidence.java` | Sửa | Mô tả evidence cho section `analysis` (observedPeriod = history). |
| `modules/finai/security/FinAiReadResourceRefs.java` | Sửa | `reportScheduleIds` → ResourceRef SCHEDULE. |
| `modules/finai/tool/FinAiToolRegistry.java` | Sửa | enum `sections` + `analysis`, maxItems 6 → 7. |
| `src/test/.../FinAiToolExecutorTest.java` | Sửa | +3 test: từ chối bộ lọc/ví trẻ trước khi đọc; chỉ đọc principal tin cậy và gắn mọi tài nguyên; fail-closed khi một tài khoản không thuộc principal. |

**Python (pfm-ai-service)**

| File | Loại | Nội dung |
|---|---|---|
| `finai_analysis/model.py` | Mới | Kind, DataState, Confidence, Indicator (frozen, `validate()` theo kind), Registry (tự hạ PARTIAL từ input). |
| `finai_analysis/robust.py` | Mới | `robust_gate` (tách ra từ `anomaly_engine`, ngưỡng giữ nguyên), MAD, Theil–Sen, CV, `one_off_flags`. |
| `finai_analysis/foundation.py` | Mới | Ledger, phân loại dòng tiền, đối soát, số dư, tài sản ròng, nghĩa vụ. |
| `finai_analysis/health.py`, `spending.py`, `budget.py`, `forecast.py`, `strategy.py` (saving/goals/debt), `scenario.py`, `risk.py`, `select.py`, `verify.py`, `__init__.py` | Mới | Các module mục 6. |
| `anomaly_engine.py` | Sửa | Dùng chung `robust_gate` (hành vi giữ nguyên). **Sửa lỗi**: chỉ quét giao dịch VND (trước đây USD/JPY bị trộn vào ngưỡng VND). |
| `main.py` | Sửa | **Sửa lỗi** `api_check_anomaly`: giờ địa phương được tạo theo `VN_TZ` (trước đây datetime naive bị hiểu là UTC, lệch 7 giờ). |
| `test_finai_analysis_core.py` | Mới | 33 test, kỳ vọng tính tay. |
| `test_ai_analytics.py` | Sửa | +1 test cho 2 lỗi anomaly ở trên. |

**Hợp đồng kiểm thử thay đổi.** Theo §12, các thay đổi dưới đây được báo cáo rõ lý do; không có kỳ vọng nào bị sửa chỉ để đạt PASS.
- `tests/finai-p0/spring-catalog.json`: sinh lại bằng `-Dfinai.p0.catalog.export`. So sánh ngữ nghĩa JSON chỉ có **2 khác biệt**: enum `sections` thêm `analysis`, `maxItems` 6 → 7. Phần lớn khác biệt văn bản là thứ tự khóa của bộ export. Lý do: đây chính là thay đổi hợp đồng của tool READ mà Phase 2 được phép làm (mở rộng section READ).
- `test_ai_analytics.py`: thêm 1 test cho lỗi tiền tệ và múi giờ của anomaly, không sửa test cũ.
- `FinAiToolExecutorTest.java`: thêm mock `FinancialAnalysisDataService` và 3 test, không sửa kỳ vọng cũ.
- Lưu ý: `tests/finai-p0/check.py check` báo lệch từ **trước Phase 2** (schema Python `get_budgets`/`create_budget`/`get_financial_overview` và hash frontend của các vòng trước). Không phải do Phase 2; giữ nguyên để PO quyết định.

**Công cụ kiểm thử, chỉ chạy trên clone** (`test-results/finai-defect-repair/clone/`)
- `sql_oracle.py`, `scenarios36.py`, `analysis_probe.py`, `analysis_perf.py`;
- seed `seed-analysis-edge.py`, `seed-analysis-edge2.py`, `seed-large.py`.

**Bản build:** `test-results/finai-analysis-core/release/finance-analysis-r4.jar`, sha256 `9d4a026b8f1e689f2917ca87f913a25ba7653aae07418b6d621baa59206aa98d`. Các bản r1–r3 là bước trung gian của tối ưu hiệu năng.

## 3. Nguồn chuẩn cho từng chỉ tiêu (Phase 2.0)

| Chỉ tiêu | Nguồn chuẩn | Quy tắc |
|---|---|---|
| Thu, chi theo tháng | `core.personal_report_entries` (view báo cáo đang dùng) + quy tắc VND của `FinancialSnapshotService` | Chỉ dòng VND: giao dịch VND, hoặc phần chia nhóm có `group_expenses.currency='VND'`. Dòng ngoại tệ được **đếm và báo** (`coverage.nonVndRows` → PARTIAL), không quy đổi tùy tiện. |
| Chuyển khoản, dòng loại khỏi báo cáo | View đã loại `TRANSFER` và `is_excluded_from_report` | Đếm riêng `transferRows` và `excludedRows` để minh bạch. |
| Chi phí nhóm phân bổ | View (phần `MEMBER_SPLIT` của người dùng) | Đánh dấu `groupShare`. |
| Góp mục tiêu | `core.goal_contributions.transaction_id` | Dòng EXPENSE liên kết = `GOAL_TRANSFER` (không phải tiêu dùng); INCOME liên kết = `GOAL_WITHDRAWAL`. |
| Trả nợ / thu nợ | `core.debt_payments.transaction_id` | `DEBT_PAYMENT` / `DEBT_COLLECTION`, tách khỏi tiêu dùng. |
| Điều chỉnh số dư | Giao dịch không danh mục, mô tả "Điều chỉnh số dư" (AccountService) | `BALANCE_ADJUSTMENT`, loại khỏi thu/chi. |
| Hoàn tiền | Không có loại giao dịch hoàn tiền | Ghi nhận giới hạn; không suy đoán. |
| Số dư, thanh khoản | `core.accounts` (balance, `is_included_in_total`, `account_type`) | Thanh khoản = CASH, BANK_ACCOUNT, E_WALLET, DEBIT_CARD; không thanh khoản = INVESTMENT, CRYPTO; thẻ tín dụng nợ = \|balance âm\| (như `getCreditUsed`). |
| Dư nợ | Entity `Debt.getRemainingAmount()` = principal − (paid − interestPaid) | **Không** dùng cột `core.debts.remaining_amount` vì đang lệch (mục 15). |
| Lãi nợ | Quy tắc `DebtService`: dư nợ × lãi/100/kỳ mỗi năm (dư nợ giảm dần) | Thiếu lãi suất → PARTIAL, không bịa. |
| Lịch thu/chi | `Schedule` ACTIVE + `RecurrenceService` | Tách lịch TRANSACTION khỏi lịch chuyển khoản. |
| Kỳ trả nợ | `debtCalendarOccurrences` có sẵn của executor (90 ngày trước → 180 ngày sau) | Kỳ quá hạn chưa trả → OVERDUE. |
| Ngân sách | `BudgetService.getFinAiBudgetsInWindow` | Cùng định nghĩa `spent` và `remainingDays` với app. |
| Mục tiêu | Entity `Goal` + aggregate `goal_contributions` theo tháng | `currentAmount` là số đã ghi nhận. |
| Múi giờ | `occurred_date` là ngày địa phương; ngày trả về qua `to_char` | Sửa lỗi trước đây ngày bị tuần tự hóa thành timestamp UTC. |

**Đối soát bốn cách tính thu/chi** (`oracle-r4.json` → `reconcile`, tháng 12/2026):

| Người dùng | Oracle (bảng gốc) | Core (`recordedExpense`) | View (mọi tiền tệ) | Bảng giao dịch thô | Giải thích |
|---|---|---|---|---|---|
| duy_tech (ca biên) | tiêu dùng 39.379.258 | 42.379.258 | 42.379.308 | 43.319.308 | Core = tiêu dùng + 3.000.000 góp mục tiêu/trả nợ (được tách thành kind riêng). View cộng thêm 50 USD như 50 đ. Raw thêm 700.000 dòng loại khỏi báo cáo, 240.000 góp quỹ nhóm. |
| huy_student (lớn) | 64.531.616 | 64.531.616 | 64.531.616 | 68.251.616 | Raw gồm dòng góp quỹ nhóm hoặc thanh toán nhóm mà view loại ra. |
| bao_dev | 15.809.428 | 15.809.428 | 15.809.428 | 17.369.428 | Như trên. |

Kết luận: core dùng đúng view của báo cáo hiện tại cộng quy tắc VND. Không báo cáo hiện có nào bị thay đổi. Mọi chênh lệch đều có nguyên nhân định danh được.

## 4. Công thức

Ký hiệu: *M* = các tháng đã khép lại trong 6 tháng gần nhất có dữ liệu; tháng hiện tại là OPEN, không dùng làm mẫu.

- **Tiêu dùng tháng** = Σ EXPENSE kind REGULAR (VND). **Thu nhập** = Σ INCOME REGULAR. Góp mục tiêu, trả nợ và điều chỉnh số dư là bucket riêng. `reconcile.expense.m` = recordedExpense − (consumption + goalTransfer + debtPayment + adjustment) = 0.
- **Tỷ lệ chi/thu** = Σ consumption(M) / Σ income(M) (tỷ lệ của tổng, không phải trung bình tỷ lệ). **Thặng dư** = 1 − tỷ lệ chi/thu − trả nợ/thu.
- **Độ dao động thu nhập** = CV = s/x̄ trên ≥ 3 tháng; mốc < 0,10 ổn định, < 0,25 dao động, còn lại dao động mạnh (mốc mô tả, không phải chuẩn).
- **Xu hướng** = độ dốc Theil–Sen, cần ≥ 4 tháng.
- **Số tháng thanh khoản** = balance.liquid / median(consumption). **Chi thiết yếu/tháng** = median(chi danh mục `is_essential`) + Σ trả nợ tối thiểu quy về tháng. **Runway mất thu nhập** = liquid / chi thiết yếu.
- **Quỹ dự phòng tham khảo** = 3× và 6× chi thiết yếu. Đây là *quy ước thực hành*, không phải quy định.
- **Phân rã thay đổi chi** theo danh mục: Δ = (n₁ − n₀)·p̄₀ + n₁·(p̄₁ − p̄₀). Tổng đóng góp = Δ tổng, khớp tuyệt đối.
- **Phân loại danh mục**: FIXED (CV ≤ 0,05 và ≤ 2 lần/tháng mọi tháng), SEMI_FIXED (CV ≤ 0,25), VARIABLE.
- **Phương án giảm chi** = latest − median cá nhân, chỉ cho danh mục VARIABLE/SEMI đang trên median. **Không** có mức cắt cố định 10/15/20%.
- **Ngân sách**:
  - pace = (spent/limit) / (ngày đã qua/tổng ngày);
  - dự phóng: FIXED = max(spent, usual × số tháng), **không tuyến tính hóa theo ngày**; phần còn lại theo run-rate **sau khi loại khoản một lần**;
  - dailyAllowance = (limit − spent)/remainingDays (định nghĩa của Spring);
  - ngày chạm hạn mức;
  - verdict LIMIT_BELOW_USUAL / SPENDING_ABOVE_USUAL / WITHIN;
  - đề xuất kỳ sau chỉ ở dạng mô phỏng.
- **Dự báo số dư**:
  - mức nền chi linh hoạt = Σ max(0, median danh mục − lịch quy tháng), để **không đếm trùng** lịch với lịch sử;
  - thu nhập ngoài lịch đặt vào "ngày nhận thường lệ" (trung vị có trọng số);
  - mô phỏng từng ngày → số dư cuối kỳ, số dư thấp nhất, ngày thiếu hụt;
  - chân trời được hỗ trợ ≤ 30 × số tháng đã khép lại (EOM, 30, 90, 180 ngày; quá chân trời → INSUFFICIENT).
- **Backtest** rolling-origin: naive, seasonal naive (cần ≥ 13 tháng), MA3, median lịch sử, theo lịch. Chỉ số MAE và MASE (thang đo = MAE của naive trong mẫu; nếu không xác định thì trả `null` kèm lý do).
- **Tiết kiệm**: dòng tiền tự do tháng = thu − tiêu dùng − trả nợ.
  - Thận trọng = min; cân bằng = median; tăng tốc = median + Σ phương án giảm chi.
  - Mỗi mức kèm "đạt được ở x/y tháng" và kiểm tra số dư 90 ngày không âm.
- **Nợ**:
  - mô phỏng theo tháng, lãi = dư nợ × lãi/12, trả tối thiểu trước, phần dư theo thứ tự chiến lược;
  - so sánh minimumOnly / overdueFirst / avalanche / snowball / alternativeAllCapacity / earlyPayoff;
  - nếu khoản trả < lãi thì `months = null` (không bao giờ hết nợ).
- **Mục tiêu**:
  - cần góp/tháng = (target − current)/số tháng còn lại; tốc độ = góp ròng 3 tháng gần nhất;
  - phân bổ **một lần duy nhất**: nghĩa vụ quá hạn → mục tiêu theo ưu tiên và hạn → phần còn lại cho trả nợ thêm hoặc dự phòng; tổng = khả năng.
- **Mục tiêu mới (PMT, không lãi)** = (giá − đã có)/số tháng.

## 5. Tái sử dụng

| Thành phần sẵn có | Cách dùng |
|---|---|
| View `personal_report_entries` + quy tắc VND của `FinancialSnapshotService` | Nguồn thu/chi duy nhất |
| `Debt.getRemainingAmount`, công thức lãi `DebtService`, `debtCalendarOccurrences` | Dư nợ, lãi, kỳ trả |
| `BudgetService.getFinAiBudgetsInWindow` | Ngân sách, spent, remainingDays |
| `ScheduleRepository` + `RecurrenceService` | Lịch thu/chi tương lai |
| `GoalRepository`, `goal_contributions` | Mục tiêu và tốc độ góp |
| Ngưỡng robust của `anomaly_engine` (ratio ≥ 3, z ≥ 3,5, extreme 6) | Đưa vào `robust.robust_gate`, dùng chung, giữ nguyên ngưỡng |
| Evidence, ResourceRefs, Receipt | Gắn thêm resource; không đổi giao thức ký |
| `findFinAiReportSources` | Ràng buộc tài khoản và nhóm vào evidence |

Không dùng Prophet hay Monte Carlo trong chat (đúng §7). Không thêm service hay dependency mới (Python chỉ dùng thư viện chuẩn).

## 6. Ma trận 12 năng lực

| # | Năng lực (Phase 1, mục 7) | Trước Phase 2 | Sau Phase 2 (dữ liệu) | Còn lại cho Phase 3 |
|---|---|---|---|---|
| 1 | Sức khỏe tài chính | Snapshot rời rạc, không chỉ số có công thức | 4 trụ cột: thu/chi, thanh khoản, nợ, mục tiêu. **Không có điểm tổng hợp.** | Câu trả lời 2–3 câu |
| 2 | Phân tích chi tiêu | Tổng theo danh mục | Phân rã chính xác, FIXED/SEMI/VARIABLE, baseline cá nhân, MTD | – |
| 3 | Tối ưu chi | Không có | Phương án về median cá nhân, loại khoản cố định và nợ | Chọn phương án thứ hai cho lượt hỏi tiếp |
| 4 | Dòng tiền & dự báo | Không | EOM/30/90/(180) ngày, min, ngày thiếu hụt, backtest MAE/MASE | Diễn đạt bất định |
| 5 | Ngân sách | pace đơn giản | pace, dự phóng không tuyến tính hóa khoản cố định, daily allowance, ngày chạm hạn mức, verdict, đề xuất kỳ sau | Tạo WRITE PENDING khi người dùng yêu cầu |
| 6 | Tiết kiệm | Không | 3 mức có công thức + khả thi 90 ngày; quỹ dự phòng tham khảo | – |
| 7 | Nợ | Danh sách nợ | overdue-first / avalanche / snowball / trả trước hạn; PARTIAL khi thiếu lãi | – |
| 8 | Mục tiêu | Tiến độ % | Cần góp/tháng, tốc độ, ngày hoàn thành dự kiến, phân bổ một lần | – |
| 9 | Đánh giá mua sắm | Không | Kịch bản mua: thanh khoản sau mua, min 90 ngày, ảnh hưởng mục tiêu, mua ngay/hoãn/tích lũy; **không kết luận** khi dữ liệu chưa đối soát | Câu điều kiện |
| 10 | What-if | Không | 8 kịch bản, `writesData=false` | – |
| 11 | Rủi ro & bất thường | Anomaly lệch tiền tệ và múi giờ | Danh sách rủi ro có trigger và priority; anomaly đã sửa; giao dịch lớn một lần (lọc khoản lặp lại); "bất thường ≠ gian lận" | – |
| 12 | Kế hoạch | Không | Đầu vào kế hoạch (nghĩa vụ, khả năng, rủi ro) | Gemini sắp xếp 3–5 hành động |

## 7. Chỉ tiêu có kiểu

`Indicator` (frozen) gồm: `id, kind, label, value, unit, state, scope, period, source, method, inputs, coverage, confidence{level, basis}, priority, limits, details`. Hàm `validate()` từ chối chỉ tiêu sai kiểu:

| Kind | Bắt buộc |
|---|---|
| FACT | `source` + `period`, **không** có inputs |
| DERIVED / TREND / FORECAST / SCENARIO / RECOMMENDATION_INPUT / RISK | `method`; có `inputs` khi có giá trị |
| TREND | `details.periods` ≥ 2 |
| FORECAST | `details.horizon` + `limits` |
| SCENARIO | `details.base`, `assumptions`, `result` |
| RISK | `details.trigger` + `priority` |
| RECOMMENDATION_INPUT | `details.feasibility` + `capacity` |
| ASSUMPTION | `statement` |
| LIMITATION | Được phép không có giá trị |

Trạng thái dữ liệu (§9): `OK, PARTIAL, NO_DATA, NOT_RETRIEVED, INSUFFICIENT, NOT_PERMITTED, UNRECONCILED`.
- Có giá trị **khi và chỉ khi** OK hoặc PARTIAL.
- PARTIAL phải nêu `coverage.missing`.
- Một input PARTIAL thì chỉ tiêu dẫn xuất tự hạ thành PARTIAL.
- **Không bao giờ mặc định 0.** Không có quy tắc chung "< 3 tháng": mỗi thuật toán tự khai báo số tháng tối thiểu (CV 3, Theil–Sen 4, seasonal 13, chân trời dự báo 30 ngày/tháng).

Độ tin cậy là **mức có căn cứ**, không phải xác suất. Ví dụ: "MEDIUM: 5 tháng đã khép lại, vừa đủ mức tối thiểu 3 tháng". Không có xác suất tùy ý.

Chọn lọc theo câu hỏi (`select.py`): 9 intent (overview, spending, budget, forecast, saving, debt, goal, purchase, risk) ánh xạ sang module và tiền tố chỉ tiêu, tối đa 30 chỉ tiêu. Luôn kèm rủi ro khẩn (priority ≤ 2) và LIMITATION. **Không gửi toàn bộ cho Gemini.**

## 8. Ví dụ đầu ra – tài khoản demo lịch sử dài

**trang_freelance** (freelancer, thu nhập không đều; 106 chỉ tiêu; core 20 ms)

| Nhóm | Chỉ tiêu | Giá trị | Ghi chú |
|---|---|---|---|
| Thu/chi | median thu / median tiêu dùng (5 tháng khép lại) | 15.600.000 / 9.619.951 đ/tháng | 06/2026 = NO_DATA, không phải 0 |
| | Tỷ lệ chi/thu · thặng dư · tỷ lệ góp mục tiêu | 63,8% · 34,6% · 6,6% | |
| | Dao động thu nhập | CV 0,101 "dao động" (13,2–17,4 tr) | → RISK `risk.income.unstable` |
| Thanh khoản | Số dư thanh khoản · số tháng | 58.719.382 đ · 6,1 tháng | |
| | Chi thiết yếu · runway | 8.985.875 đ/tháng · 6,5 tháng | **PARTIAL**: 1 khoản nợ không có lịch trả tối thiểu |
| | Quỹ dự phòng tham khảo 3×/6× | 26.957.625 / 53.915.250 đ | Quy ước thực hành |
| Tài sản ròng | `networth.value` | 58.719.382 đ | Nợ vay 2,5 tr và cho vay 2,5 tr tách riêng |
| Chi tiêu | Thay đổi tháng 11 so với tháng 10 | −410.391 đ | Σ đóng góp danh mục = Δ |
| Ngân sách | "Sinh hoạt tháng 12/2026": pace 1,11; dự phóng 5.442.846 đ | RISK vượt 544.284 đ, **chạm hạn mức 28/12** | Còn được chi 133.708 đ/ngày |
| Dự báo | Cuối tháng · 30 ngày · 90 ngày | 54,6 tr · 64,8 tr · 74,5 tr | 180 ngày = INSUFFICIENT (chỉ 5 tháng); độ tin cậy LOW |
| Backtest tiêu dùng | MASE naive / MA3 / median | 1,016 / 0,627 / 0,819 | Seasonal: `null` (cần 13 tháng) |
| Tiết kiệm | Thận trọng / cân bằng / tăng tốc | 3,26 / 4,86 / 5,30 tr/tháng | Đạt 5/5, 3/5, 2/5 tháng; số dư 90 ngày luôn dương |
| Mục tiêu | Phân bổ | Quỹ dự phòng 1,34 tr + Mua bảng vẽ 1,68 tr; còn 1,84 tr cho nợ/dự phòng | `noDoubleAllocation: true` |

Kịch bản (không ghi dữ liệu):
- *Mua 25 triệu hôm nay*: thanh khoản còn 33,7 tr, dự phòng còn 3,8 tháng; mục tiêu có thể chậm khoảng 5,1 tháng; phương án hoãn 6 tháng hoặc tích lũy 4,17 tr/tháng × 6. Kết luận `conclusive: true`.
- *Mất thu nhập 3 tháng*: còn 31,8 tr nếu chỉ chi thiết yếu (29,9 tr nếu chi như thường); hai mục tiêu phải tạm dừng.

**duy_tech** (seed ca biên: thẻ tín dụng nợ 5 tr kèm khoản vay liên kết thẻ, vay 30 tr lãi 12% có kỳ quá hạn, nợ không có lịch, chi 50 USD, khoản loại khỏi báo cáo, chuyển khoản, laptop 25 tr, lịch thủ công quá hạn, 2 mục tiêu)
- `networth.value` = **UNRECONCILED**. Hai cách hiểu được nêu rõ: nếu thẻ và khoản vay là hai nghĩa vụ riêng thì 151.939.515 đ; nếu cùng một nghĩa vụ thì 156.939.515 đ. Không cộng trùng.
- 50 USD → `coverage.nonVndRows = 1` → 76 chỉ tiêu PARTIAL (đúng thiết kế: không quy đổi tùy tiện).
- `obligations.overdue` 2.000.000 đ (kỳ trả quá hạn) → RISK priority 1. `risk.debt.overdue` chỉ cho khoản có trạng thái OVERDUE.
- `debt.strategy` PARTIAL (2 khoản thiếu lãi suất). Chỉ trả tối thiểu: 17 tháng, lãi 2.668.247 đ. Trả trước 10 tr: tiết kiệm 1.488.549 đ lãi và 6 tháng (không giả định lãi tiền gửi).
- Laptop 25 tr được gắn cờ giao dịch lớn một lần; 17 lần mua thực phẩm 1,45 tr lặp lại **không** bị gắn cờ.
- Kịch bản mua sắm: `conclusive: false`, `unsettledInputs: ["networth.value"]`.

Đầu ra đầy đủ: `test-results/finai-defect-repair/clone/analysis-{trang_freelance,duy_tech,an_new,huy_student,minh_father}.json`.

## 9. Kết quả 36 tình huống

`scenarios36.py r4` → `scenarios36-r4.json`: **36/36 PASS ở tầng dữ liệu**. "Phase 3" là phần trình bày (độ dài, giọng, Markdown) mà core không quyết định.

| # | Tình huống | Kiểm tra chính | Phase 3 |
|---|---|---|---|
| 1 | Đánh giá sức khỏe | 4 trụ cột; net worth ≠ tổng ví khi có nợ; mọi giá trị truy về FACT; không có lịch sử → INSUFFICIENT, không phải 0 | |
| 2 | (V) Tài chính ổn không | Cùng dữ liệu với #1 | 2–3 câu, ≤ 3 số |
| 3 | (F) Điểm yếu lớn nhất | Rủi ro xếp theo priority | 1 điểm + lý do + 1 hành động |
| 4 | Vì sao chi nhiều hơn | Σ đóng góp = Δ (−410.391 = −410.391); kỳ trước rỗng xử lý riêng | |
| 5 | Thói quen chi | FIXED/SEMI/VARIABLE; không gọi tỷ trọng cao là "quá nhiều" | |
| 6 | Ăn uống 3 tháng + bất thường | Xu hướng; anomaly từ robust gate có nguồn; không nói gian lận | |
| 7 | Nên cắt khoản nào | Không chọn FIXED hay nợ; mục tiêu = median cá nhân | |
| 8 | Giảm 15% mua sắm, 6 tháng | 0,15 × median × 6 (tháng khép lại) = 383.023; là SCENARIO | |
| 9 | (F) Cách khác | Có phương án thứ hai | Khác lượt trước |
| 10 | 30 ngày có thiếu tiền | FORECAST có min, ngày, ngày thiếu hụt; verifier từ chối trình bày như sự thật | |
| 11 | Dự báo 3 tháng | d90 có; MASE hoặc lý do không xác định; 180 ngày bị từ chối khi chưa đủ dữ liệu | |
| 12 | (V) Cuối tháng còn bao nhiêu | Có dự báo EOM | 1–2 câu |
| 13 | Ngân sách có vượt | Có dự phóng; khoản cố định không bị ngoại suy; RISK có ngày chạm hạn mức | |
| 14 | Đề xuất ngân sách kỳ sau | Phương án kỳ sau, chỉ mô phỏng | |
| 15 | (M) Chuyển hạn mức từ đâu | Nguồn chỉ là danh mục không cố định còn dư | |
| 16 | Tiết kiệm được bao nhiêu | 3 mức có công thức; nêu rõ thặng dư ≠ tiền tiết kiệm chắc chắn | |
| 17 | Quỹ dự phòng | 3–6 tháng chi thiết yếu, ghi là "tham khảo" | |
| 18 | (V) Tháng này để dành được không | Có dữ liệu | 2 câu |
| 19 | Trả nợ nào trước | So sánh avalanche và snowball; thiếu lãi → PARTIAL, không bịa | |
| 20 | Trả trước hạn hay gửi tiết kiệm | SCENARIO; lãi tiền gửi chỉ dùng khi người dùng cung cấp | |
| 21 | Nợ có đáng lo | Tỷ lệ trả nợ/thu nhập 5,6% + quá hạn | |
| 22 | Xe 300 tr sau 6 tháng | PMT 50 tr/tháng; khả năng 4,86 tr → không khả thi; 62 tháng | |
| 23 | Mục tiêu có kịp hạn | Mỗi mục tiêu có ngày hoàn thành / đúng hạn; danh sách có nguy cơ | |
| 24 | (F) Dời hạn 3 tháng | Tính lại: 4.393.041 → 2.979.895 đ/tháng | |
| 25 | Laptop 15 tr | Có điều kiện: **không kết luận** khi input PARTIAL hoặc UNRECONCILED; dữ liệu sạch → kết luận | |
| 26 | (V) Điện thoại 8 tr | Cùng kiểm tra | 2–3 câu |
| 27 | (M) Laptop ảnh hưởng mục tiêu | Trễ = giá / phần phân bổ của mục tiêu đó (11,2 tháng) | |
| 28 | Mất thu nhập 3 tháng | Runway = thanh khoản / thiết yếu (6,5); mục tiêu bị ảnh hưởng | |
| 29 | +2 tr/tháng, 1 năm | 12 × 2 tr, không cộng lãi | |
| 30 | Giảm chi 20% → quỹ dự phòng | Số tháng (đã đạt: 0) | |
| 31 | Có rủi ro gì | Mỗi rủi ro có trigger, priority, truy về FACT | |
| 32 | Khoản chi bất thường | Laptop 25 tr được phát hiện; khoản lặp lại không bị gắn cờ; không nói gian lận | |
| 33 | (V) Có gì cần chú ý | Rủi ro hàng đầu: quá hạn 2 tr, priority 1 | 1–2 câu |
| 34 | Kế hoạch 30 ngày | Đầu vào: nghĩa vụ, tiết kiệm, rủi ro | Gemini sắp xếp 3–5 hành động |
| 35 | Kế hoạch 3 tháng + tạo ngân sách | Core không có I/O để ghi | Kế hoạch + 1 WRITE PENDING |
| 36 | (F) Tuần này làm gì trước | Dùng lại selection | 1–2 hành động |

## 10. SQL oracle độc lập

`sql_oracle.py` tính giá trị kỳ vọng **trực tiếp từ bảng gốc**:
- bảng: `core.transactions`, `group_expense_splits`/`group_expenses`, `goal_contributions`, `debt_payments`, `accounts`, `debts`, `goals`, `categories`;
- định nghĩa nghiệp vụ được viết lại độc lập; **không** dùng view mà core đọc, **không** dùng `finai_analysis`.
- Nợ tính lại theo principal − (paid − interestPaid) từ bảng gốc.

Kết quả r4 (jar cuối): **944/944**, 22 người dùng: toàn bộ người dùng của clone, gồm `admin_demo` và `an_new` (không dữ liệu), `huy_student` (5.148 giao dịch), `duy_tech` (ca biên) và 2 tài khoản trẻ em (`bin_kid`, `bong_kid`).

| Nhóm kiểm tra | Số lượng |
|---|---|
| Từng tháng × {income, consumption, goalTransfer, debtPayment, recordedIncome, recordedExpense, noData} | 680 |
| `reconcile.expense.*` = 0 | 108 |
| health (median thu, median tiêu dùng, tỷ lệ chi/thu) | 54 |
| balance (liquid, creditCardOwed) | 40 |
| coverage.nonVndRows · debt.borrowingRemaining · goal.savedRecorded | 20 · 20 · 20 |
| Tài khoản trẻ em bị từ chối (400 `FINAI_SCHEMA_INVALID`) | 2 |

Thời gian core trên dữ liệu thật của clone: median 6,4 ms, tối đa 22,3 ms (người dùng lớn).

## 11. Backtest

Rolling-origin trên các tháng đã khép lại. MASE dùng MAE của naive trong mẫu làm thang đo.

| Người dùng / chuỗi | naive | MA3 | median lịch sử | seasonal naive | theo lịch |
|---|---|---|---|---|---|
| trang_freelance – tiêu dùng | MAE 356.321, MASE 1,016 | MASE 0,627 | MASE 0,819 | `null` (cần ≥ 13 tháng) | `null` (không có lịch đủ dài) |
| trang_freelance – thu nhập | MAE 1.300.000, MASE 0,825 | – | – | `null` | – |

Kết luận cho Phase 3:
- Với 5–6 tháng dữ liệu, chỉ có 3 origin. Độ tin cậy dự báo được ghi **LOW** kèm căn cứ.
- Dự báo dùng mức nền trung vị cộng lịch, không chọn mô hình theo MASE trên mẫu nhỏ như vậy (tránh overfit).
- MASE ≥ 1 được nêu là "không tốt hơn naive".

## 12. Kiểm thử bảo mật

| Kiểm tra | Kết quả |
|---|---|
| Gemini/LLM không yêu cầu được `analysis` (Pydantic Python không có giá trị) | `test_gemini_cannot_request_the_analysis_section` PASS |
| `analysis` từ chối ví trẻ, accountId, categoryName, comparison **trước khi đọc bất kỳ dịch vụ nào** | Spring test `analysisRefusesFiltersAndChildContextBeforeReadingAnything` (`verifyNoInteractions`) PASS; clone: bin_kid/bong_kid → 400 |
| Chỉ đọc principal tin cậy từ context; mọi tài nguyên trả về được gắn vào evidence (accounts, categories, goals, debts, budgets, schedules, groups) | `analysisReadsOnlyTheTrustedPrincipalAndBindsEveryResourceItReturns` PASS |
| Fail-closed khi một tài khoản trong dữ liệu không thuộc principal | `analysisFailsClosedWhenItWouldBindAnAccountThePrincipalDoesNotOwn` PASS |
| Core chỉ nhận envelope có receipt, evidence `finai-evidence-v1`, sourceClosure `finai-report-sources-v1`, đúng tool | `test_envelope_requires_receipt_backed_read` PASS |
| Core không có I/O; kịch bản không thay đổi input (`writesData=false`) | `test_scenarios_never_mutate_inputs`, scenario 35 PASS |
| Giao thức ký Receipt, HMAC, JWT, Final Authorization | Không thay đổi. Toàn bộ suite Spring 396/0/0 và contrast 349 PASS |
| Evidence sau tối ưu (một lần đọc report-source thay vì một lần mỗi budget) | Cửa sổ hợp ⊇ từng cửa sổ budget nên tập ràng buộc là **tập cha**. Đo thực tế: cùng tập accounts/groups/categories/budgets với bản trước. |
| `SET LOCAL` / `set_config(..., true)` | Chỉ có hiệu lực trong transaction chỉ-đọc của READ analysis; hết transaction là hết; không ảnh hưởng truy vấn hay connection khác |

## 13. Hiệu năng trước/sau

Môi trường: clone `findef`, cùng dữ liệu. *Trước* là jar `finance-final-r1` (bản đang chạy ở 1116); *sau* là `finance-analysis-r4`. Độ trễ warm của READ `get_financial_overview` qua internal endpoint (gồm xác thực context), median 9 lần, ms. Nhiễu đo khoảng ±15 ms.

| Người dùng | default trước → sau | snapshot trước → sau | budgets+goals+debts trước → sau | **analysis (mới)** |
|---|---|---|---|---|
| huy_student (5.148 giao dịch) | 60,3 → 64,9 | 99,4 → 111,2 | 111,1 → 126,3 | **158,9** (91,8 KB) |
| trang_freelance | 48,7 → 34,2 | 39,4 → 43,3 | 68,0 → 56,0 | **91,4** (56,6 KB) |
| minh_father | 33,2 → 48,4 | 35,3 → 36,5 | 88,5 → 50,1 | **72,9** (58,9 KB) |
| an_new (không dữ liệu) | 17,4 → 21,7 | 20,4 → 20,1 | 34,7 → 33,6 | **30,8** (1,9 KB) |

- Payload của các READ hiện có **giống hệt từng byte** trước và sau (5.067 / 2.679 / 7.519 … byte). Chênh lệch thời gian nằm trong nhiễu; các READ hiện có không đi qua core.
- Tối ưu READ analysis trên dữ liệu lớn: r1 543 ms → r2 450 ms → r3 312 ms → r4 **159 ms**.
  - **r2**: PostgreSQL bật JIT vì ước lượng chi phí view vượt ngưỡng. Biên dịch JIT tốn 70–100 ms trong khi thực thi chỉ 16 ms. Đã tắt JIT cục bộ trong transaction.
  - **r3**: evidence đọc report-source **một lần** trên cửa sổ hợp thay vì một lần cho mỗi budget (8 → 1 truy vấn).
  - **r4**: driver JDBC chuyển sang prepared statement và PostgreSQL dùng generic plan, chậm khoảng 12 lần (75 ms so với 6 ms). Đã buộc custom plan cục bộ trong transaction.
- Số truy vấn SQL: r1 đo được trang default 58, snapshot 58, analysis 89 (gồm đăng nhập fixture). r3/r4 bỏ 7 truy vấn report-source mỗi budget nên analysis của trang ≈ 82. Con số này **suy ra**, không đo lại.
- Trên người dùng lớn, thời gian SQL còn lại chủ yếu là N+1 có sẵn của `BudgetService` (7 truy vấn tổng theo danh mục, khoảng 13 ms mỗi truy vấn, **có từ trước**, không sửa) và truy vấn report-source.
- Không thêm index: cột `transaction_id` của `goal_contributions` và `debt_payments` chưa có index, nhưng thêm index là migration, cần duyệt.
- **Python core:** dữ liệu thường 6,4 ms median; người dùng lớn 21,9 ms median, 39,9 ms tối đa. Test tổng hợp 60 danh mục × 6 tháng + 600 dòng + 60 lịch < 200 ms.
- **CPU/RAM** (gọi analysis liên tục 20 giây trên người dùng lớn, ~6 lần/giây):
  - backend 67% một lõi, 731 MiB;
  - DB 61%, 109 MiB;
  - finai 17%, 252 MiB (nhàn rỗi 228–230 MiB, tức +23 MiB).
  - Lần gọi đầu sau khi khởi động lại JVM: 1,8 s (warm-up JVM, áp dụng cho mọi endpoint).
- Phát hiện ngoài phạm vi (không sửa): `snapshot` của người dùng lớn (111 ms) cũng chịu generic plan trên view. Có thể áp dụng cùng kỹ thuật sau khi PO đồng ý.

## 14. Regression đầy đủ

| Bộ | Baseline | Phase 2 | Ghi chú |
|---|---|---|---|
| Unit Python | 819 / 22 skipped | **853 / 22 skipped** | +33 core, +1 anomaly |
| Acceptance | 228 | 228 | |
| P1 | 148 | 148 | |
| Contrast (write gate, guard subject) | 349 | 349 | |
| Voice | 119 (16 skipped) | 119 (16 skipped) | |
| Bench cases / holdout / holdout2 / holdout3 | Answer Quality r2 | Giống hệt, trừ số đo µs | Bench chạy song song Maven nên µs cao hơn |
| NL dev / eval / holdout | 50/60 · 105/112 · 28/30 | Giống hệt | false WRITE 0 |
| Spring toàn bộ | 396 / 0 / 0 / 133 skipped | 396 / 0 / 0 / 133 skipped | DB Postgres tạm cô lập, đã xóa |
| Clone READ matrix · multi-turn · WRITE × 2 · SQL | 12/12 · 11/11 · 15/15 + 15/15 · 70/70 | **12/12 · 11/11 · 15/15 + 15/15 · 70/70** | jar r4 + Python hiện tại, `findef.regress-aq`. READ và WRITE trả kết quả giống hệt lần chạy Answer Quality (`matrix26-aq3`), trừ latency (trung vị READ 145 → 160 ms). Fingerprint nghiệp vụ không đổi. |
| SQL oracle Phase 2 | – | 944/944 | |
| 36 tình huống | – | 36/36 | |

Kết quả: `test-results/finai-analysis-core/regress-offline/`, `springtest/spring-full-r3.txt`, `test-results/finai-defect-repair/clone/{matrix26,mt26,execute26}-an1.jsonl`.

## 15. Giới hạn và các điểm cần PO quyết định

Theo §13, các điểm sau thuộc định nghĩa nghiệp vụ, migration hoặc quyền. Core **không tự quyết**; chúng được xử lý bằng PARTIAL/UNRECONCILED/LIMITATION.

1. **Tỷ giá.** View `personal_report_entries` có `base_amount = amount × 1`, nên USD bị cộng như VND trong báo cáo hiện có. Core loại dòng ngoại tệ và đánh dấu PARTIAL. Cần quyết định nguồn tỷ giá trước khi quy đổi.
2. **Góp mục tiêu ghi như chi tiêu** (EXPENSE "Tiết kiệm, đầu tư"). Tiền mục tiêu nằm ở đâu không xác định được, nên không cộng vào tài sản ròng (tránh đếm trùng với ví). Cần định nghĩa nghiệp vụ.
3. **Định nghĩa tài sản ròng.** App hiện gọi tổng ví là netWorth. Core tách `networth.assets` và `networth.value`. Khi khoản vay liên kết thẻ tín dụng thì không biết là một hay hai nghĩa vụ, nên trả UNRECONCILED với hai cách hiểu.
4. **"Tiết kiệm, đầu tư"** đang `is_essential=false`. Core không coi đây là chi linh hoạt để cắt và cũng không tính vào tiêu dùng.
5. **Cột `core.debts.remaining_amount` bị lệch** (ví dụ 0 so với 38 tr theo entity). Core dùng công thức entity. Cần sửa dữ liệu hoặc trigger (ngoài phạm vi, cần duyệt).
6. **Thiếu index** `goal_contributions.transaction_id` và `debt_payments.transaction_id`. Thêm index là migration, chưa thực hiện.
7. **Nghĩa vụ nhóm** (nợ trong nhóm chưa thanh toán) chưa được lấy vào core (NOT_RETRIEVED). Phạm vi analysis là tài chính cá nhân không lọc (`limit.scope` = NOT_PERMITTED cho nhóm và ví trẻ).
8. **Không có loại giao dịch hoàn tiền.** Hoàn tiền nếu được ghi là INCOME sẽ làm tăng thu nhập.
9. Dự báo không mô hình mùa vụ khi dữ liệu dưới 13 tháng. Thu nhập ngoài lịch được đặt vào ngày nhận thường lệ.
10. `recentRows` giới hạn 600 dòng trong 120 ngày (có `limit.recentTruncated`).
11. Phát hiện lệch từ trước của `tests/finai-p0/check.py` (mục 2).

## 16. Tích hợp Phase 3 (đề xuất, chưa làm)

1. Trong advisor Python, **chỉ với các intent phân tích** (không phải fast-path READ):
   - gọi READ `get_financial_overview{sections:["analysis"]}` bằng code tin cậy (không qua tham số Gemini);
   - chạy `analyze_envelope(..., modules=resolve(intent))`;
   - đưa `select(registry, intent)` (≤ 30 chỉ tiêu, JSON có kiểu, kèm `limits` và `confidence`) vào prompt.
2. Câu trả lời của Gemini được trích thành `Claim` và kiểm bằng `verify.check_claim`:
   - FORECAST phải được trình bày như dự báo;
   - SCENARIO phải nêu giả định;
   - RECOMMENDATION_INPUT không vượt khả năng;
   - giá trị nằm trong dung sai;
   - PARTIAL phải nêu độ phủ.
   Verifier hiện tại giữ nguyên; verifier có kiểu chạy **bổ sung**.
3. Phần trình bày của 10 tình huống (2, 3, 9, 12, 18, 26, 33, 34, 35, 36): độ dài theo `kieuTraLoi`, Voice 1–3 câu, không Markdown. Tình huống 35 tạo đúng 1 WRITE PENDING qua luồng Confirm hiện có.
4. Cache theo `(principal, receipt.observedAt)` trong một lượt hội thoại để lượt hỏi tiếp (F) không đọc lại.
5. Đo chất lượng bằng bộ 60 câu Gemini thật (chưa chạy trong Phase 2), trong giới hạn ngân sách.

## 17. Rollback

1116 **không bị chạm**: compose `finance_app`, image Python `1116-defect-r1`, jar `finance-final-r1` giữ nguyên. Rollback chỉ áp dụng cho mã nguồn trong workspace (chưa commit).

1. Đảo các thay đổi Phase 2 trên file có sẵn:
   ```
   git apply -R test-results/finai-analysis-core/rollback/phase2.patch
   ```
   - Patch gồm 8 file: 5 Java và 3 Python. sha256 `40dda68b…1872`.
   - Đã chạy thử `git apply -R --check`: OK.
   - Bản đã đảo được biên dịch và test riêng: 78/78 test FinAI Spring (gồm catalog) PASS.
2. Khôi phục catalog:
   ```
   cp test-results/finai-analysis-core/rollback/spring-catalog.before.json tests/finai-p0/spring-catalog.json
   ```
3. Xóa file mới:
   - `backend/.../analytics/service/FinancialAnalysisDataService.java`;
   - `pfm-ai-service/finai_analysis/`;
   - `pfm-ai-service/test_finai_analysis_core.py`.
4. Không có migration hay thay đổi dữ liệu nào cần đảo.

**Tài nguyên Docker của lần chạy này** (theo AGENTS.md):
- Clone `findef`: **đã dọn**. `compose down -v` xóa 6 container, network `findef_fixture` và `findef_loopback`, volume `findef_fixture-db` và volume ẩn danh của redis. Ghi trong `test-results/finai-defect-repair/clone/resources-created.txt`. Image dùng lại là image có sẵn, không tạo image tạm.
- 2 DB Postgres tạm cho Spring test (`finac-st-db`, `finac-st-db2`, kèm volume ẩn danh): **đã xóa** (`springtest/resources.txt`).
- Giữ lại: `finbrief16530_db` (nguồn chỉ đọc), project `finance_app`, demo chính thức, snapshot, ảnh OCR, backup.
- Không dùng lệnh prune toàn cục.
