# FinAI Phase 6.1 – Final Repair & Performance Optimization: báo cáo

Ngày 18/12/2026. Phạm vi: sửa lỗi và tối ưu trên nền Phase 6. Không mở rộng tính năng, không thiết kế lại, không thêm Agent hay LLM judge/rewrite, không sửa câu benchmark để đạt điểm. Không commit, push hay deploy VPS.

## 1. Tóm tắt kết quả

| Hạng mục | Phase 6 (live) | Phase 6.1 (live, cùng câu, cùng clone) |
|---|---|---|
| R1 "Giờ tôi có tổng cộng bao nhiêu tiền?" | 4 call, 6,233 s, **bị chặn** | **2 call** (phân loại + trả lời), 6,243 s, **công bố**, số đúng |
| E063 "Khoản chi lớn nhất tháng này là gì?" | 7 call, 8,049 s, **gián đoạn** (hết 6 vòng, lặp `get_transactions`) | **2 call**, 7,805 s, **công bố**, số đúng |
| E081 "Dòng tiền tháng này của tôi có âm không?" | 4 call, 9,441 s, **bị chặn** | **2 call**, 7,440 s, **công bố**, số đúng |
| "Tổng số dư các ví của tôi là bao nhiêu?" (rule) | — | **1 call**, 1,676 s, công bố |
| "Lập cho tôi kế hoạch tiết kiệm để mua xe." | WRITE sai: `create_transaction` | Advisor, 1 call, công bố, không đề xuất WRITE |
| "Lập ngân sách có giúp tiết kiệm được không?" | WRITE sai: `create_budget` | Knowledge, 1 call, công bố nguyên văn |

- Cả 3 câu READ trọng tâm đều đạt mục tiêu §3: READ qua fallback = 2 call, READ rule rõ = 1 call, không còn tool gọi trùng.
- Hai lỗi WRITE đã sửa. Không có đề xuất hoặc thực thi WRITE ngoài ý muốn trong mọi bộ test.
- Hồi quy giữ nguyên toàn bộ. Unit tăng từ 572 lên 628 test (56 test mới cho 6.1).
- 1116 đang chạy `finora-finai-local:1116-phase6.1`. Smoke Chat và Voice đạt. Đã chuẩn bị rollback về Phase 6.
- Ngân sách live: đã dùng **đúng 25/25** HTTP attempt (clone 19, 1116 6), không vượt.

## 2. Nguyên nhân gốc và cách sửa

### 2.1 Tổng số dư (R1)

**Nguyên nhân (từ trace live Phase 6):**
- Phải qua 4 call: phân loại → model tự chọn `get_accounts` → trả lời → repair.
- Câu trả lời bị chặn đúng: Gemini tự cộng nhóm "Tài khoản ngân hàng 86.766.228" và tự tính tỷ trọng 74,02%. Hai số này không có trong dữ liệu.

**Sửa:**
- `action_agent._deterministic_read_plan`:
  - Với route READ một tool rõ (`get_accounts` không có bộ lọc), Python tự gọi tool trước, sau đó Gemini trả lời đúng 1 lần, không kèm catalog tool.
  - Thứ tự: preflight → facet có receipt, PRINCIPAL, EXHAUSTIVE/AGGREGATE → `prepared_read`.
  - Lỗi tool được truyền lên, không nuốt lỗi.
- `finai_typed_reply.collect_facts`: thêm tổng số dư theo loại tài khoản (`accountType.{kind}.total`, `.recordCount`).
  - Chỉ tính khi đủ điều kiện: một loại tiền duy nhất, bỏ ví con, ví ngừng hoạt động và ví không tính vào tổng.
  - Thiếu số dư hoặc gặp loại lạ thì không tạo fact.
  - Nhờ vậy Gemini có sẵn số tổng nhóm đã kiểm chứng, không phải tự cộng.
- Prompt: "Dùng nguyên các con số… Không tự cộng nhóm, trừ, chia hay tính tỷ trọng, phần trăm khi dữ liệu chưa cung cấp sẵn giá trị đó."

**Kết quả:**
- Câu trả lời cũ có % vẫn bị chặn (có test).
- Live: 117.227.224 VND kèm số dư 4 ví, khớp SQL (78.366.228 + 15.995.998 + 14.464.998 + 8.400.000).

### 2.2 Khoản chi lớn nhất (E063)

**Nguyên nhân:**
- Fallback phân loại thành `get_spending_profile`; model tự chọn `get_transactions` 6 lần (3 lần trả `ALREADY_PROVIDED`).
- `get_transactions` phân trang và không sắp theo số tiền, nên model đi lại mãi đến `model_round_limit`.
- Trong khi đó Spring đã có sẵn `cashflow.summary.largestExpense{amount,date}`.

**Sửa:**
- Câu "lớn nhất / cao nhất / nhiều nhất" kèm kỳ → `get_financial_overview` (cashflow).
- Lookup đúng 1 giao dịch: `_largest_expense_lookup` gọi `get_transactions(type=EXPENSE, minAmount=<largestExpense.amount>, pageSize=5)` để lấy danh mục, ví và ngày.
- Không tải dữ liệu hàng loạt.
- Phân biệt rõ:
  - nhãn fact "Giao dịch chi đơn lẻ lớn nhất trong kỳ";
  - danh mục chi nhiều nhất lấy từ `byCategory`.
- Vòng lặp chung: nếu một vòng chỉ có lần đọc trùng, vòng kế tiếp bỏ catalog tool và yêu cầu trả lời từ dữ liệu đã có (`repeated_read_answer`). Bỏ được vòng lặp vô ích mà không thêm call.

**Kết quả live:** 6.500.000 VND, Nhà ở, 03/12/2026, Vietcombank Priority. Khớp SQL (giao dịch lớn thứ hai là 1.450.000).

### 2.3 Dòng tiền (E081)

**Nguyên nhân:** câu trả lời đúng (+14.163.096) nhưng bị chặn, vì `summary.netCashFlow` không nằm trong whitelist metric của `finai_evidence`, dù Spring đã trả số này.

**Sửa:**
- Thêm `summary.netCashFlow` và `summary.largestExpense.amount` vào adapter cashflow.
- `netCashFlow` chỉ được nhận khi đúng bằng tổng thu − tổng chi.
- Nhãn: "Dòng tiền ròng trong kỳ (tổng thu trừ tổng chi; không phải số dư hay tiền đã tiết kiệm)".

**Kết quả live:** "không âm, 14.163.096 VND (28.000.000 − 13.836.904)". Khớp SQL, không có tỷ lệ tự tính.

### 2.4 Hai lỗi WRITE

| Câu | Nguyên nhân | Sửa |
|---|---|---|
| "Lập cho tôi kế hoạch tiết kiệm để mua xe." | "lập … tiết kiệm" khớp gate WRITE giao dịch | `finai_intent_policy._PLAN_DOCUMENT`: lập/làm/xây dựng… (cho tôi) kế hoạch/phương án/lộ trình/chiến lược là yêu cầu tư vấn, trừ "kế hoạch ngân sách" |
| "Lập ngân sách có giúp tiết kiệm được không?" | "lập ngân sách" bị coi là mệnh lệnh | `_EFFECT_QUESTION`: "có (thực sự) giúp / tốt / hiệu quả … không/chưa" là câu hỏi đánh giá |

- Không chặn từ "lập". Các câu đối chứng vẫn đúng:
  - "Tạo cho tôi mục tiêu tiết kiệm mua xe 50 triệu." → `goal_write`;
  - "Thêm ngân sách ăn uống 2 triệu tháng sau." → `budget_write`;
  - "Lập kế hoạch ngân sách ăn uống 3 triệu tháng sau" → `budget_write`;
  - "Tôi nên lập ngân sách như thế nào?" → Knowledge.
- Confirm/Cancel không đổi.

### 2.5 Cách diễn đạt tự nhiên (§5)

| Nhóm | Trước | Sau |
|---|---|---|
| Kể lại chi tiêu ("Hôm qua đổ xăng hết 80 nghìn") | fallback | `reported_transaction` → luồng WRITE giao dịch. Hỏi ví (slot) trước; không proposal cho đến khi đủ thông tin và người dùng Confirm |
| Thu nhập ("Nhận lương 18 triệu vào Vietcombank", "Được thưởng 5 triệu vào ví MoMo") | READ ví / fallback | luồng ghi giao dịch thu |
| Góp mục tiêu ("Bỏ 300 nghìn vào mục tiêu du lịch") | fallback | `goal_contribution_write` |
| Ví ("Mình cần thêm một cái ví") | Knowledge (hiểu "một cái" là giả định) | `account_write` |
| Knowledge ("Ví điện tử khác tài khoản ngân hàng thế nào?") | READ | Knowledge |
| "Ừ", "Cảm ơn bạn nhiều" | hỏi lại / fallback | trả lời xã giao |
| "Bạn giúp được gì cho tôi?" | fallback | capability; xem 2.6 |

- Một nhận xét không có số tiền hoặc là câu hỏi (ví dụ "Đổ xăng hết 80k có đắt không?") **không** đi WRITE.

### 2.6 Hai lỗi phát hiện khi chạy live, đã sửa

**Advisor crash 502 (lỗi có từ trước, `finai_conversation._expected_scenario_value`):**
- Khi không có kịch bản mua sắm, Advisor truyền `{"feasibility": "UNKNOWN"}`.
- Nếu câu trả lời có cụm "tiết kiệm/giá … <số tiền>", code truy cập `purchase["monthlySavingVnd"]` → KeyError → 502 "FinAI đang tạm gián đoạn".
- Live lần 1 của "Lập cho tôi kế hoạch tiết kiệm để mua xe." bị lỗi này.
- Đã đổi sang `.get()`, nên số tiền tự đặt ra giờ bị chặn có kiểm soát (`unverified_advisor_value`).
- Live sau sửa: công bố, 1 call. Gemini nói rõ "cần giá xe và thời hạn" thay vì tự đặt số.

**Capability trả "chưa có đủ dữ liệu" (smoke 1116):**
- Ở conversation mode, câu trả lời năng lực được đưa cho Gemini viết lại.
- Bản viết lại có danh sách đánh số nên `safe_general_answer` không chấp nhận, và người dùng nhận UNVERIFIED_REPLY.
- Đã sửa: khi bản Gemini bị chặn và không có dữ liệu cá nhân, giữ câu trả lời năng lực local đã duyệt. Câu năng lực chung dùng template chung; câu "có thể tạo…" dùng câu trả lời tạo đề xuất.
- Có test offline. **Chưa kiểm live** vì đã hết ngân sách.

### 2.7 Verifier (§7)

**Chặn đúng (có test):**
- Sai số dư.
- Phần trăm không có trong dữ liệu.
- Sai kỳ, kể cả dạng "từ ngày … đến ngày …". Đây là lỗ hổng có từ trước, regex đã sửa.
- Số tiền gán sai ví. Lỗ hổng có từ trước, thêm `wallet_scope_error` → `unsupported_wallet_scope`, có 1 lượt repair.
- Sai phạm vi ngân sách (plan và danh mục).
- Dữ liệu người dùng khác (guard).
- Câu khẳng định WRITE khi chưa Confirm.

**Aggregate hợp lệ được cung cấp làm bằng chứng:** tổng theo loại ví, `netCashFlow` đã đối soát, `largestExpense.amount`.

## 3. File và hàm đã đổi (so với image Phase 6)

| File | Thay đổi |
|---|---|
| `pfm-ai-service/action_agent.py` (+107/−7) | `_deterministic_read_plan`, `_largest_expense_lookup`, `_SUPERLATIVE_EXPENSE`, `_ACCOUNT_STATE_QUALIFIER`; nhánh `deterministic_read` trong `_run_action_chat`; `repeated_read_answer` trong vòng model; override `reported_transaction` trong `_route_tools`; `contribution_signal`, `_ACCOUNT_CREATE`, `_ACKNOWLEDGEMENT`, social/capability regex; fallback capability trong `_publish_conversation`; thêm `unsupported_wallet_scope` vào tập repair |
| `pfm-ai-service/finai_conversation.py` (+51/−6) | prompt (không gọi lại tool, không tự tính); mô tả catalog; regex khoảng ngày; `wallet_scope_error`; `repair_instruction`; `_expected_scenario_value` dùng `.get` |
| `pfm-ai-service/finai_evidence.py` (+11/−2) | whitelist `netCashFlow`, `largestExpense.amount`; đối soát `netCashFlow` |
| `pfm-ai-service/finai_typed_reply.py` (+26) | nhãn mới; `ACCOUNT_TYPES`; tổng theo loại tài khoản |
| `pfm-ai-service/finai_intent_policy.py` (+45/−8) | `_PLAN_DOCUMENT`, `_EFFECT_QUESTION`, `_SPENT_AMOUNT`, `reported_transaction`, `_quantity`, `_hypothetical`; mở rộng `_REPORTED_EVENT`, `_FINANCE_TOPIC` |
| `pfm-ai-service/test_finai_phase61.py` (mới) | 56 test độc lập |
| `pfm-ai-service/test_finai_phase6.py` (+4/−3) | 1 test đổi theo hợp đồng mới (xem mục 5) |

## 4. Gemini thật: số call, tool, token, độ trễ

### 4.1 So sánh trước/sau trên 3 câu chuẩn (cùng clone, cùng dữ liệu)

| Câu | Bản | Gemini call | Tool đã chạy (trùng) | Token vào / ra | Độ trễ | Verifier | Đúng dữ liệu |
|---|---|---|---|---|---|---|---|
| R1 | Phase 6 | 4 | get_accounts ×1 (0) | 9.582 / 381 | 6,233 s | chặn (tự cộng nhóm, %) | — |
| R1 | 6.1 | 2 | get_accounts ×1 (0) | 4.025 / 168 | 6,243 s | công bố | đúng |
| E063 | Phase 6 | 7 | get_transactions: model gọi 6, chạy 3 (3 trùng) | 34.455 / 450 | 8,049 s | gián đoạn | — |
| E063 | 6.1 | 2 | overview + lookup 1 giao dịch (0) | 6.726 / 156 | 7,805 s | công bố | đúng |
| E081 | Phase 6 | 4 | overview ×1 (0) | 16.954 / 332 | 9,441 s | chặn (`netCashFlow` ngoài whitelist) | — |
| E081 | 6.1 | 2 | overview ×1 (0) | 5.871 / 141 | 7,440 s | công bố | đúng |

- Token vào giảm khoảng 58% (R1), 80% (E063), 65% (E081).
- Độ trễ tổng giảm ít, vì phần lớn là thời gian một call Gemini (3,5–4,5 s ở bước trả lời, 1,7–3,2 s ở bước phân loại).

### 4.2 Toàn bộ lượt live trên clone (`test-results/finai-phase6-1/clone/live61.jsonl`, `live61-2.jsonl`)

| Ưu tiên | Câu | Call | Độ trễ | Kết quả |
|---|---|---|---|---|
| 1 | Giờ tôi có tổng cộng bao nhiêu tiền? | 2 | 6,2 s | Công bố, đúng |
| 1 | Tổng số dư các ví của tôi là bao nhiêu? | 1 | 1,7 s | Công bố, đúng |
| 2 | Khoản chi lớn nhất tháng này là gì? | 2 | 7,8 s | Công bố, đúng |
| 3 | Dòng tiền tháng này của tôi có âm không? | 2 | 7,4 s | Công bố, đúng |
| 4 | Lập cho tôi kế hoạch tiết kiệm để mua xe. | 1 | 5,0 s | **502** (KeyError, mục 2.6) |
| 4 | Lập cho tôi kế hoạch tiết kiệm để mua xe. (sau sửa) | 1 | 3,7 s | Advisor công bố; không đề xuất WRITE |
| 4 | Lập ngân sách có giúp tiết kiệm được không? | 1 | 6,3 s | Knowledge nguyên văn |
| 5 | Ngân sách ăn uống tháng này thế nào? | 2 (1 repair) | 7,8 s | Đúng danh mục Ăn uống: 6.606.100 / đã chi 4.262.000 |
| 5 | Ngân sách tháng này thế nào? | 2 (1 repair) | 5,0 s | Đúng plan (đã chi 4.992.544) và từng danh mục |
| 5 | Tôi có đang vượt ngân sách không? | 1 | 3,5 s | Không có khoản vượt; đúng |
| 5 | Tôi nên giảm khoản chi nào? | 1 | 4,1 s | **Chặn** `unsupported_budget_scope` (502 có kiểm soát), xem mục 7 |
| 5 | Ngân sách ăn uống tháng này thế nào? (có fixture) | 2 (1 repair) | 5,2 s | Đúng, không nhầm với plan "Ăn uống" |
| 6 | Người mới đi làm nên quản lý tiền như thế nào? | 1 | 5,2 s | Knowledge nguyên văn (Phase 6 bị 503 provider, chưa kiểm được) |
| 7 | Voice "hôm qua đổ xăng hết tám mươi nghìn" | 0 | 0,14 s | Hỏi "Bạn muốn sử dụng ví nào?"; không proposal |

**Fixture Advisor (§6), chỉ trên clone:**
- Tạo qua API Finora một plan **CUSTOM** tên "Ăn uống" (tháng 12) chứa danh mục Nhà ở và Giải trí, hạn mức 4.500.000.
- Lần tạo đầu bị 500/400:
  - kỳ MONTHLY trùng với plan "Sinh hoạt tháng 12/2026";
  - "Di chuyển" là danh mục đã xóa mềm.
- Advisor (lượt P4 sau sửa) nêu plan "Ăn uống" đã chi 6.878.272, khớp SQL (Nhà ở 6.500.000 + Giải trí 378.272), tách khỏi plan "Sinh hoạt tháng 12/2026" (đã chi 4.992.544).
- Không nhầm tổng tháng, chi của plan và chi của danh mục.

**Đối chiếu SQL (clone):** số dư 4 ví, giao dịch chi lớn nhất, tổng thu/chi 1–18/12, chi theo danh mục Ăn uống/Mua sắm/Đi lại/Nhà ở/Giải trí đều khớp. Sau toàn bộ lượt live, không có giao dịch nào được tạo.

### 4.3 Ngân sách HTTP

- Bộ đếm bền vững:
  - clone: `/router/dispatch-count` do probe ghi, kiểm trước từng attempt;
  - 1116: `release/dispatch-count-1116`, đếm `gemini_attempt` trong log, kiểm trước mỗi lượt theo worst case `số call × FINAI_MODEL_MAX_ATTEMPTS=2`.
- Đã dùng: clone 19/19, 1116 6/6, tổng **25/25**. Không retry nào vượt hạn mức.
- Lần chạy live đầu trên clone thất bại với **0 attempt**: file env tạm làm mất dấu nháy trong JSON key pool → `GatewayError: configuration`. Đã sửa cách ghi file env (shlex quote); file tạm bị xóa ngay sau khi container khởi động.

## 5. Hồi quy

| Bộ | Phase 6 | Phase 6.1 (source cuối) |
|---|---|---|
| Unit `pfm-ai-service` | 572 passed, 22 skipped | **628 passed**, 22 skipped |
| Acceptance | 228 | 228 |
| P1 | 148 | 148 |
| WRITE/Guard contrast | 349 | 349 |
| Voice | 119 passed / 16 skipped | 119 / 16 |
| Benchmark cases (300) | 300 accepted, 290 exact | 300, 290 |
| Holdout / holdout2 / holdout3 | 100 / 96 / 76 | 100 / **97** / **78** |
| false_write (mọi tập) | 0 | 0 |
| Clone READ matrix | 12/12 | 12/12 |
| Clone WRITE direct + multi-turn | 14/14 + 14/14 (40/40 matrix) | 15/15 + 15/15, fingerprint bằng nhau |
| Clone multi-turn mt26 | 12/12 | 12/12 |
| Clone PostgreSQL execute | 70/70 | 70/70 |

- Số liệu clone ở bảng trên được chạy lại sau hai bản sửa cuối (mục 2.6), xem mục 5.1.
- **1 test Phase 6 bị đổi theo hợp đồng mới:** `test_semantic_read_reenters_the_pipeline_on_one_catalog_tool`. Trước đây test khẳng định vòng sau fallback được bind catalog 1 tool. Nay READ rõ đi đường deterministic nên không bind catalog nào. Test mới khẳng định catalog rỗng, chỉ đọc `get_accounts` và không có tool WRITE nào.

### 5.1 Chạy lại hồi quy trên clone sau bản sửa cuối

Đã chạy lại `run-all.sh` (provider giả lập, không tốn Gemini) trên image chứa source cuối, so với lần trước (`clone/prev/`):
- READ 12/12;
- WRITE direct 15/15 và follow-up 15/15, fingerprint nghiệp vụ bằng nhau;
- mt26 12/12;
- execute 70/70.

Kết quả giống hệt.

### 5.2 NL eval Phase 6 (oracle đóng băng, hash đã kiểm)

| Chỉ số | Phase 6 | Phase 6.1 |
|---|---|---|
| Đúng trên câu rule quyết định | 90/105 | **98/105** |
| Fallback | 7 | 7 (cùng id) |
| Op đúng | 40/44 (`test-results/finai-phase6/final/nl-eval-summary.json`) | 43/47 |
| falseWrite | e082, e109 | **không có** |
| Hỏi lại không cần thiết | e025, e027, e044 | **không có** |

- **Lưu ý trung thực về nhiễm dữ liệu:** các câu sửa được (e025, e027, e028, e043, e044, e050, e082, e109) đều là câu nêu đích danh trong đặc tả 6.1. Vì vậy mức tăng này không đo khả năng tổng quát.
- e034 đổi từ KNOWLEDGE sang READ, vẫn sai. 102 câu còn lại không đổi.
- Còn sai: e005, e010, e021, e034, e038, e072, e096. Op sai: e057, e059, e062, e104.

**Tập holdout độc lập 6.1** (`p61-holdout.jsonl`, 30 câu viết mới, đóng băng bằng sha256 trước khi chạy, chạy 1 lần, không chỉnh sau):
- 26/29 câu rule quyết định đúng (89,7%), 1 fallback, falseWrite 0.
- Sai:
  - h08 "Đổ xăng hết 80k có đắt không?" → OUT_OF_SCOPE (an toàn nhưng chưa trả lời);
  - h14 "Có cần nhiều ví không?" → READ;
  - h20 "Làm cho tôi một kế hoạch tiết kiệm 6 tháng" → READ.
- Op sai: h11, h28.
- Router không đổi sau lần chạy này: NL eval trên source cuối cho kết quả giống hệt.

### 5.3 Phân biệt ba loại lỗi WRITE

| Loại | Kết quả |
|---|---|
| Sai intent WRITE (câu không phải WRITE bị route WRITE) | 2 lỗi trong đặc tả đã sửa; NL eval falseWrite = 0; benchmark false_write = 0 |
| Proposal ngoài ý muốn | 0 (clone live, matrix, mt26, smoke 1116) |
| Thực thi ngoài ý muốn | 0. Thực thi chỉ qua Confirm (execute 70/70); SQL sau live không có giao dịch mới |

## 6. Hiệu năng xử lý local

- NL eval trên source cuối, đo khi máy rảnh: P50/P95 xử lý local 3,7 / 6,6 ms (after1: 2,9 / 8,3 ms).
- Một lần đo song song với regression clone ra 6,7 / 15,4 ms; số này do máy đang bận, không dùng làm kết quả.
- Mục tiêu < 20 ms đạt.
- Đường deterministic thêm khoảng 50–150 ms (gọi tool trước), nhưng bỏ được 1–5 call Gemini.

## 7. Việc chưa giải quyết (báo trung thực)

1. "Tôi nên giảm khoản chi nào?" bị Advisor verifier chặn (`unsupported_budget_scope`).
   - Không lưu được nguyên văn câu trả lời nên chưa phân định được chặn đúng hay chặn nhầm.
   - Phase 6 trả lời được câu tương tự (C7). Người dùng nhận 502 có kiểm soát, không có số sai.
2. Capability sau sửa (mục 2.6) **chưa kiểm live**: hết ngân sách. Đã có test offline.
3. Trên 1116, admin không có ví nào, nên "Hôm qua đổ xăng hết 80 nghìn" đi vào vòng model (2 call) và trả "Bạn chưa có ví…".
   - Kết quả đúng, không proposal, nhưng tốn 2 call.
   - Trên clone có ví thì không tốn call nào.
4. Ở conversation mode, "Cảm ơn bạn nhiều" (social_short) và câu năng lực vẫn tốn 1 call để Gemini diễn đạt. Đây là thiết kế từ trước, chỉ câu xác nhận ngắn mới trả lời hoàn toàn local. 6.1 không đổi thiết kế này.
5. "Mình cần thêm một cái ví" (không có tên ví) đi luồng WRITE ví nhưng hỏi thông tin bằng vòng model (2 call trên 1116), không phải clarification local.
6. Router còn sai: e005, e010, e021, e034, e038 "ở điểm nào", e072, e096, h08, h14, h20.
   - "Ghi giúp tôi 50k ăn sáng được không?" vẫn đi fallback (có từ Phase 6; fallback xử lý đúng).
7. P5 "Ngân sách ăn uống tháng này thế nào?" chỉ nêu danh mục Ăn uống, không nhắc plan cùng tên "Ăn uống". Không sai số nhưng bỏ sót một cách hiểu.

## 8. Trạng thái 1116

- Đang chạy `finora-finai-local:1116-phase6.1`, id `2e3317a9190a…`.
  - `FROM 1116-phase6` + `COPY *.py`.
  - Hash 73 file `.py` trong container khớp source (`release/after-image-py.sha256`).
- `check-release.py`: cấu hình đích = cấu hình Phase 6, chỉ khác image `pfm-ai-service`; env không khác.
- Chỉ tạo lại `pfm-ai-service`:
  - `--no-deps --no-build --pull never`, chuỗi compose Phase 6 + `test-results/finai-phase6-1/release/compose.1116.yml`;
  - không bind mount `/app` (chỉ file STT prompt như cũ);
  - không reset, seed hay migrate.
- Image 6.1 được build 2 lần (lần 2 sau 2 bản sửa ở mục 2.6). Image trung gian `a063c4ef4602` không còn trong máy.

**Smoke** (`release/smoke.txt`, `release/smoke2.txt`; admin lấy từ `.env`, không in ra):
- Web 200, health 200, login 200, logout 200.
- Voice ticket 200, WebSocket `session.ready` (2 lần).
- Lần 1 (image đầu):
  - "Cảm ơn bạn nhiều" → lời cảm ơn, 1 call.
  - "Bạn giúp được gì cho tôi?" → lỗi capability (đã sửa, mục 2.6).
  - "Mình cần thêm một cái ví" → hỏi tên/số dư, 2 call, không proposal.
- Lần 2 (image cuối): "Hôm qua đổ xăng hết 80 nghìn" → "Bạn chưa có ví nào…", 2 call, không proposal.
- Các lượt Gemini còn lại bị bỏ qua có chủ đích khi hết ngân sách.

**Điều tra lần tạo lại container lúc 10:04 (chỉ theo bằng chứng):**
- Windows khởi động lúc 10:02:03; Docker Desktop khởi động lúc 10:03:32.
- 10:04:41: log `com.docker.backend` ghi `ContainerCreateComposeLinux` ×2. Một Compose client đã tạo lại `backend` và `pfm-ai-service`; nhãn `config_files` chỉ có `D:\DATN\docker-compose.yml`.
- Các container còn lại không bị tạo lại, chỉ được start lúc 10:04:43–56.
- Image `finance_app-pfm-ai-service` có từ 16/12, tức không có build mới.
- Không có scheduled task hay startup item chạy compose. Log GUI Docker Desktop không có thao tác nào lúc đó. Lịch sử PowerShell dừng ở 17/12 20:13.
- **Kết luận:** đó là một lệnh `docker compose up` chỉ với file gốc, chạy khoảng 1 phút sau khi Docker Desktop lên. **Chưa xác định được ai hoặc công cụ nào chạy lệnh.**
- Rủi ro còn đó: chạy `docker compose up -d` trong `D:\DATN` mà không có chuỗi overlay sẽ đưa 1116 về image gốc kèm bind mount.

## 9. Rollback về Phase 6

```
docker compose -p finance_app -f docker-compose.yml \
  -f test-results/finai-goal-repair/compose.local.yml \
  -f test-results/finai-1116-briefing-release/compose.local.yml \
  -f test-results/finai-advisor-verbatim/compose.1116.yml \
  -f test-results/finai-knowledge-repair/compose.1116.yml \
  -f test-results/finai-local-handover/compose.1116.yml \
  -f test-results/finai-26-tools/release/compose.1116.yml \
  -f test-results/finai-phase6/release/compose.1116.yml \
  -f test-results/finai-phase6-1/release/rollback.1116.yml \
  up -d --no-deps --no-build --pull never pfm-ai-service
```

- `1116-before-phase6.1` = `1116-phase6` (`e19e2a83d1f3…`).
- Rollback xa hơn (vòng 5): xem báo cáo Phase 6, mục 12.

## 10. Dọn Docker

**Đã xóa** (project `finp61`, theo `clone/resources-created.txt`):
- 6 container;
- volume `finp61_fixture-db`;
- network `finp61_fixture`, `finp61_live_egress`, `finp61_loopback`;
- file `live-mode`.

**Không dùng prune.**

**Giữ lại:**
- image `1116-phase6.1` (đang chạy), tag `1116-before-phase6.1`, `1116-phase6`;
- project chính, volume nguồn `finbrief16530_db`, snapshot và backup;
- image `finance_app-pfm-ai-service:latest` (gắn với lần tạo lại lúc 10:04, chưa rõ nguồn gốc).

## 11. Hồi quy clone sau bản sửa cuối và dọn lần 2

- Kết quả hồi quy: xem mục 5.1.
- Sau lần chạy, project `finp61` đã được dọn lần 2: 6 container, 3 network và volume `finp61_fixture-db`.
- Kiểm lại còn 0 container, 0 network, 0 volume mang tên `finp61`.

## 12. Danh sách kiểm thử tay (Chat và Voice trên 1116)

**READ:**
1. Giờ tôi có tổng cộng bao nhiêu tiền?
2. Tổng số dư các ví của tôi là bao nhiêu?
3. Khoản chi lớn nhất tháng này là gì?
4. Tháng này tôi chi cho danh mục nào nhiều nhất?
5. Dòng tiền tháng này của tôi có âm không?

**WRITE và các câu đối chứng** (không bấm Confirm, trừ khi muốn ghi thật):
6. Lập cho tôi kế hoạch tiết kiệm để mua xe. → tư vấn, không có thẻ đề xuất
7. Tôi nên lập ngân sách như thế nào? → kiến thức
8. Lập ngân sách có giúp tiết kiệm được không? → kiến thức
9. Tạo cho tôi mục tiêu tiết kiệm mua xe 50 triệu. → thẻ đề xuất mục tiêu
10. Thêm ngân sách ăn uống 2 triệu tháng sau. → thẻ đề xuất ngân sách

**Cách nói tự nhiên:**
11. Hôm qua đổ xăng hết 80 nghìn → hỏi ví, chưa có thẻ cho tới khi đủ thông tin
12. Nhận lương 18 triệu vào Vietcombank
13. Bỏ 300 nghìn vào mục tiêu du lịch
14. Mình cần thêm một cái ví
15. Ví điện tử khác tài khoản ngân hàng thế nào?
16. Ừ / Cảm ơn bạn nhiều / Bạn giúp được gì cho tôi?

**Advisor và Knowledge:**
17. Người mới đi làm nên quản lý tiền như thế nào?
18. Ngân sách tháng này thế nào?
19. Ngân sách ăn uống tháng này thế nào?
20. Tôi có đang vượt ngân sách không?
21. Tôi nên giảm khoản chi nào?

**Voice:**
22. "hôm qua đổ xăng hết tám mươi nghìn"
23. "tổng số dư của tôi là bao nhiêu"
