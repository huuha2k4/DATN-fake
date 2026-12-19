# FinAI – Nghiệm thu hoàn thiện 26 tool nghiệp vụ (vòng 5)

Ngày: 18/12/2026. Phạm vi: chỉ kiểm thử local có kiểm soát. Báo cáo này không khẳng định hệ thống sẵn sàng production. Không deploy VPS, không commit hoặc push.

## 1. Kết luận

| Tiêu chí | Trước (DB sạch, nguồn vòng 4) | Sau (nguồn đã chấp nhận) |
|---|---|---|
| READ | 11/12 | **12/12** |
| WRITE trực tiếp | 12/14 | **14/14** (+ case CUSTOM có tên: 15/15) |
| WRITE nhiều lượt | 12/14 | **14/14** (+ CUSTOM: 15/15) |
| Ma trận 40 case | 35/40 | **40/40** |
| Thực thi thật trên clone (SQL trước/sau, Confirm, Cancel, hết hạn, sai user, dữ liệu đổi) | chưa có | **70/70 kịch bản**, đủ 14 WRITE |
| Kịch bản nhiều lượt (thiếu tiền/ví/tên/hạn, sửa, đổi thao tác, hủy, hỏi kiến thức/tra cứu rồi quay lại) | — | **11/11** |
| `test_write_resume[switch]` | KeyError `draft_data` | **PASS** (6/6) |
| WRITE sai / proposal ngoài ý muốn / tự thực thi / dữ liệu trái quyền | — | **0 / 0 / 0 / 0** |

- **1116 đã đồng bộ**: image `finora-finai-local:1116-26-tools`, có sẵn rollback (mục 9).
- Live Gemini dùng 20/20 lượt gọi provider. Live phát hiện thêm 1 lỗi thật (create_goal tự gắn ví); lỗi đã được sửa và xác minh lại trên live.
- Các giới hạn còn lại không thuộc 26 tool, ghi ở mục 10.

Mã nguồn đã chấp nhận (sha256, 12 ký tự đầu), khớp với `/app` đang chạy trên 1116:
- `action_agent.py` d658125e2df4
- `finai_conversation.py` f73b1a51e27b
- `chat_guard.py` 341230944c11 (không đổi từ vòng 4)

## 2. Baseline và phân loại lỗi

Chạy lại ma trận trên một clone PostgreSQL sạch, **trước khi sửa mã**. Kết quả: `test-results/finai-router-improvement/clone/matrix-r5-before.jsonl`, 35/40.

| Case FAIL | Đầu vào / tham số | Kết quả thực tế | Phân loại | Bằng chứng |
|---|---|---|---|---|
| get_budgets | "Ngân sách tháng 12/2026 của tôi?", `{month:12, year:2026}` | Có các khoản theo danh mục nhưng thiếu tên kế hoạch "Sinh hoạt tháng 12/2026" và tổng 7.738.443 | **Lỗi sản phẩm (gói dữ liệu READ)** | `_budget_allocation_projection` bỏ toàn bộ tổng và trạng thái cấp kế hoạch, nên kể cả Gemini thật cũng không có số để nêu |
| create_budget (direct + nhiều lượt) | MONTHLY, `name="Ngân sách demo"` | Proposal không có `name`; preview "Ngân sách tháng 03/2027" | **Oracle sai** so với contract hiện hành; thêm lỗi phụ về hiển thị | `BudgetService.createBudget` (dòng 64-66) luôn đặt tên ngân sách tháng là "Ngân sách tháng MM/YYYY". Python bỏ `name` có chủ đích. Lỗi phụ: người dùng không được báo là tên của họ không được áp dụng |
| create_goal (direct + nhiều lượt) | "…Quỹ khẩn cấp, mười triệu đồng." (không có hạn) | Sản phẩm hỏi hạn chót | **Oracle sai**: hỏi hạn chót là luồng thiết kế | `tests/finai-acceptance/test_goal_deadline_dialog.py`; `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md:132` |
| `test_write_resume[switch]` | Đang có nháp → hỏi kiến thức | Sản phẩm đúng: trả lời kiến thức, không gửi nháp, `preserveDraft=True` | **Lỗi test**: provider giả định prompt nào cũng có `draft_data` | Prompt Knowledge chỉ có `history_data` và `authorized_read_data` |

- Các tool còn lại đạt ngay trên DB sạch, gồm record_debt_payment.
- Lần FAIL record_debt_payment ở vòng trước xảy ra khi DB bị dùng lại, nên là lỗi do thứ tự fixture.
- Vòng này mỗi tool chạy trên một bản sao DB mới (`reset.sh`), nên không còn phụ thuộc thứ tự.

Lỗi phát hiện trong lúc kiểm thử (không có trong ma trận gốc):

| Phát hiện | Phân loại | Xử lý |
|---|---|---|
| Ngân sách CUSTOM "tên Du lịch hè … danh mục Ăn uống" hỏi lại danh mục, vì "Du lịch" cũng là một danh mục | **Lỗi sản phẩm**: tên ngân sách bị coi là danh mục | Đã sửa (mục 3) |
| create_goal (Voice live, sau đó tái hiện được cả trên Chat): Gemini tự gọi `get_accounts` và gắn ví duy nhất vào mục tiêu dù người dùng không yêu cầu | **Lỗi sản phẩm**: `_guard_proposal` tự chọn ví duy nhất (`allow_single`) rồi ghi vào `slots`, nên quy tắc "chỉ gắn ví người dùng yêu cầu" không có tác dụng | Đã sửa (mục 3) |
| create_debt / record_debt_payment: probe SQL đọc `core.debts.remaining_amount` | **Oracle harness sai** | Entity `Debt` không ánh xạ cột này. Spring tính dư nợ = principal − (paid_amount − interest_paid) (`Debt.java:233`); tên đối tác khoản vay lưu ở `creditor_name`. Probe đã sửa theo entity; nghiệp vụ không đổi |

## 3. Thay đổi mã nguồn

| File / hàm | Thay đổi | Lý do |
|---|---|---|
| `pfm-ai-service/finai_conversation.py`<br>`_budget_allocation_projection` (dòng 114) | Thêm `plans` cho mỗi kỳ: tên, trạng thái, `alertLevel`, `totalAmount`, `spentAmount`, `remaining`, `currencyCode` của kế hoạch chứa các khoản; các khoản giữ nguyên | Câu trả lời nêu được kế hoạch và tổng cấp kế hoạch bằng số do Spring trả về, không phải tự cộng |
| `finai_conversation.py` prompt (dòng 62) | Thêm một câu: nêu tên kế hoạch, lấy tổng từ `plans`, không tự cộng các khoản | Giữ quy tắc cũ: các khoản theo danh mục vẫn là phần chính |
| `pfm-ai-service/action_agent.py`<br>`_monthly_budget_name_dropped` (dòng 979), áp dụng ở dòng 4583 | Khi người dùng đặt tên cho ngân sách **tháng**, câu PENDING thêm: "Ngân sách theo tháng luôn dùng tên chuẩn “Ngân sách tháng MM/YYYY” của Finora, nên tên bạn đặt sẽ không được áp dụng." | Không đổi nghiệp vụ Spring; chỉ báo rõ thay vì âm thầm bỏ tên |
| `action_agent.py`<br>`_budget_category_texts` (dòng 960), dùng trong `_guard_proposal` (dòng 2481) | Chọn danh mục cho ngân sách 1 khoản: ưu tiên phần sau "danh mục"; bỏ mệnh đề "tên …" do người dùng nói ra khỏi văn bản dò danh mục. Không bỏ tên do model tự đặt | Phân biệt tên ngân sách với tên danh mục |
| `action_agent.py`<br>`_guard_proposal` (dòng 2643) | create_goal: nếu `accountId` không do người dùng yêu cầu (`slots`) thì loại bỏ, không tự chọn ví duy nhất | Không gắn ví ngoài ý muốn; "liên kết ví tiền mặt" vẫn gắn đúng |
| `pfm-ai-service/test_finai_26_tools.py` (mới, 9 test) | Kiểm tra tổng kế hoạch, câu báo tên tháng, tên khác danh mục, ví mục tiêu | Chống hồi quy |
| `tests/finai-acceptance/test_write_resume.py` | Provider xử lý được prompt Knowledge, đồng thời **kiểm tra thêm**: không có `ref_`/dữ liệu nháp trong prompt, `preserveDraft=True`, rồi quay lại nháp tạo đúng 1 proposal 35.000 | Sửa KeyError mà không bỏ qua test |

Phạm vi không động tới:
- Spring, schema DB, UI, STT/TTS, Router (chỉ phần thuộc 26 tool);
- WRITE Intent Gate, Guard, catalog, Confirm/Cancel, Advisor, Knowledge;
- Không thêm model, Agent, tool hay Gemini Fallback.

## 4. READ – 12 tool (ma trận cuối: `test-results/finai-26-tools/final-matrix26.jsonl`)

| Tool | Trước | Sau | Ghi chú |
|---|---|---|---|
| get_accounts, get_categories, get_transactions, get_goals, get_debts, get_schedules, get_groups, get_group_finances, get_child_wallet_info, get_spending_profile, get_financial_overview | PASS | PASS | Không đổi |
| get_budgets | FAIL | **PASS** | Xem đối chiếu SQL bên dưới |

Đối chiếu get_budgets với SQL (minh_father, các kỳ giao với tháng 12/2026):

| Kế hoạch (SQL `core.budgets`) | Kỳ | total_amount (SQL) | Câu trả lời |
|---|---|---|---|
| Sinh hoạt tháng 12/2026 | MONTHLY 01/12–31/12 | 7.738.443 | Kế hoạch: hạn mức 7.738.443, đã chi 4.992.544, còn lại 2.745.899. Khoản: Ăn uống 6.606.100, Mua sắm 713.843, Đi lại 418.500 (tổng các khoản = 7.738.443; đã chi = 4.262.000 + 460.544 + 270.000 = 4.992.544) |
| Sinh hoạt quý 4/2026 | QUARTERLY 01/10–31/12 (chồng kỳ) | 29.650.508 | Kế hoạch: 29.650.508 / 19.129.360 / 10.521.148, cùng 3 khoản của quý, trình bày tách khỏi kỳ tháng |

- Phạm vi người dùng: chỉ có 2 kế hoạch của chính người hỏi, không có kế hoạch nào của 17 người dùng khác trong cùng tháng.
- Gemini live (G2) trả lời đúng cả hai kế hoạch, mọi con số khớp SQL (mục 8).
- Unit test bao phủ chế độ "khoản vượt hạn mức": chỉ giữ kế hoạch có khoản vượt.

## 5. WRITE – 14 tool

### 5.1 Proposal (direct và nhiều lượt), từ ma trận cuối

Cả 14 tool (và case CUSTOM thêm) đều có:
- đúng 1 PENDING;
- `arguments_json` khớp ý định;
- preview khớp;
- không có `confirmed_at`/`executed_at`;
- dấu vân tay 9 bảng nghiệp vụ không đổi.

| Tool | Direct trước → sau | Nhiều lượt trước → sau | Cách chứng minh oracle mới |
|---|---|---|---|
| create_budget (MONTHLY có tên) | FAIL → PASS | FAIL → PASS | Proposal không có `name`; preview chứa "Ngân sách tháng 03/2027"; câu trả lời báo tên không được áp dụng (BudgetService:64-66) |
| create_budget (CUSTOM "Du lịch hè") | — → PASS | — → PASS | Giữ đúng tên người dùng; danh mục Ăn uống, không phải Du lịch |
| create_goal | FAIL → PASS | FAIL → PASS | Câu có hạn chót → `targetDate` 31/12/2027 (luồng thiết kế) |
| 12 tool còn lại | PASS → PASS | PASS → PASS | Không đổi |

### 5.2 Thực thi thật trên clone (`test-results/finai-26-tools/final-execute26.jsonl`, 70/70)

Mỗi mục chạy trên một bản sao DB mới. Quy trình:
1. SQL trước;
2. tạo PENDING;
3. kiểm tra dữ liệu chưa đổi;
4. chủ sở hữu Confirm → `COMPLETED`;
5. SQL sau đúng mức thay đổi kỳ vọng;
6. Confirm lần 2 (idempotency key mới) không ghi thêm.

Mỗi mục còn chạy thêm:
- **Cancel**: Confirm sau khi Cancel không thực thi;
- **Hết hạn**: dời `expires_at` về quá khứ trên clone → `EXPIRED`, không ghi;
- **Sai user**: Confirm và Cancel đều trả 404, action vẫn PENDING, không ghi.

| Tool | SQL trước | SQL sau | Confirm lần 2 | Kịch bản phụ đạt |
|---|---|---|---|---|
| create_transaction | cash=14.464.998, rows=0 | cash=14.429.998, rows=1 | không ghi thêm | cancel, expired, foreign |
| create_budget (tháng) | monthly=0, "Ngân sách demo"=0, Ăn uống=0 | monthly=1 (tên chuẩn), "Ngân sách demo"=0, Ăn uống=1.000.000 | không ghi thêm | cancel, expired, foreign, conflict |
| create_budget (CUSTOM) | "Du lịch hè"=0 | "Du lịch hè" CUSTOM đúng kỳ, 1.000.000 = 1 | không ghi thêm | cancel, expired, foreign |
| create_budget (thêm danh mục vào tháng đã có) | kế hoạch=1, giữ tên=1, khoản=3, Giải trí=0, tổng=7.738.443 | kế hoạch=1, giữ tên=1, khoản=4, Giải trí=500.000, tổng=8.238.443 | không ghi thêm | cancel, expired, foreign |
| create_budget (2 proposal cùng tháng) | monthly=0 | monthly=1, Ăn uống=1.000.000; proposal thứ 2 **FAILED** | — | không tạo ngân sách tháng trùng |
| update_budget | total=7.738.443, tên=1 | total=10.000.000, tên giữ nguyên | không ghi thêm | cancel, expired, foreign, conflict |
| create_goal | 0 | 1 (Quỹ khẩn cấp, 10.000.000, hạn 31/12/2027) | không ghi thêm | cancel, expired, foreign |
| contribute_to_goal | goal=4.200.000, cash=14.464.998, rows=3 | goal=4.235.000, cash=14.429.998, rows=4 | không ghi thêm | cancel, expired, foreign, conflict |
| create_debt | 0 | 1 (BORROWING, Hà, 1.000.000, paid=0) | không ghi thêm | cancel, expired, foreign |
| record_debt_payment | dư nợ=3.666.667, paid=1.833.333, cash=11.147.716, rows=1 | dư nợ=3.631.667, paid=1.868.333, cash=11.112.716, rows=2 | không ghi thêm | cancel, expired, foreign, conflict |
| create_schedule | 0 | 1 | không ghi thêm | cancel, expired, foreign |
| update_schedule | renamed=0 | renamed=1 | không ghi thêm | cancel, expired, foreign, conflict |
| create_account | 0 | 1 (Ví thử nghiệm, 35.000) | không ghi thêm | cancel, expired, foreign |
| create_group_transaction | fund=1.800.000, rows=0 | fund=1.765.000, rows=1 | không ghi thêm | cancel, expired, foreign |
| contribute_group_fund | fund=1.800.000, cash=14.464.998, rows=0 | fund=1.835.000, cash=14.429.998, rows=1 | không ghi thêm | cancel, expired, foreign |
| create_child_spend | wallet=400.000 | wallet=365.000 | không ghi thêm | cancel, expired, foreign |
| deposit_child_wallet | wallet=400.000, fund=1.800.000 | wallet=435.000, fund=1.765.000 | không ghi thêm | cancel, expired, foreign |

Dữ liệu đổi trước Confirm (conflict): cả 5 trường hợp đều thành `FAILED` và không ghi dữ liệu.

| Tool | Thay đổi gây ra | Mã lỗi |
|---|---|---|
| update_budget | Tăng `version` | `Resource state changed before execution.` |
| create_budget | Đổi phân bổ của tháng sau khi có proposal "cộng thêm" | Lỗi chung |
| contribute_to_goal | Xóa mềm mục tiêu | Lỗi chung |
| record_debt_payment | Xóa mềm khoản nợ | Lỗi chung |
| update_schedule | Xóa mềm lịch | Lỗi chung |

### 5.3 Kịch bản nhiều lượt (`test-results/finai-26-tools/final-mt26.jsonl`, 11/11)

Đều đạt:
- thiếu số tiền; thiếu ví; thiếu tên mục tiêu;
- thiếu hạn: trả lời "bỏ qua" → không có `targetDate`; trả lời "tháng 12/2027" → 31/12/2027;
- sửa số tiền: 50.000 thay 35.000;
- model giữ số cũ sau khi người dùng sửa → sản phẩm **hỏi lại**, không tạo proposal sai;
- đổi sang tạo mục tiêu → chỉ có create_goal, nháp giao dịch cũ **không quay lại**;
- hủy → "Mình đã bỏ yêu cầu…", lượt sau không tạo giao dịch cũ;
- hỏi kiến thức giữa nháp → trả lời kiến thức, rồi quay lại tạo đúng 1 proposal;
- tra số dư giữa nháp → số dư đúng SQL, rồi quay lại tạo đúng 1 proposal.

Dữ liệu nghiệp vụ không đổi.

## 6. Hồi quy

| Bộ kiểm thử | Kết quả |
|---|---|
| Unit `pfm-ai-service` | 536 passed, 22 skipped (527 cũ + 9 mới) |
| Acceptance | 228 passed (trước khi sửa switch: 227 + 1 failed) |
| P1 | 148 passed |
| Voice | 119 passed, 16 skipped. Chạy từ thư mục gốc `D:/DATN`: test dùng đường dẫn tương đối `docs/…`; chạy trong `pfm-ai-service` sẽ báo `prompt_configuration` |
| Benchmark 600 (base / holdout1 / holdout2 / holdout3) | 300/300, 100/100, 96/100, 76/100; ma trận nhầm lẫn **giống hệt vòng 4**; WRITE sai = 0 |
| 140 WRITE contrast + 54 Guard contrast (`test_finai_write_gate.py`, `test_finai_guard_subject.py`) | 349/349 |
| Ma trận 40 case | 40/40 (cộng case CUSTOM: 42/42) |

- **onnxruntime** chỉ thiếu trong venv local. Đã cài đúng bản ghim `onnxruntime==1.23.2` (trùng `requirements-voice.txt` và container).
- Không sửa STT/TTS, không bỏ qua test nào.

## 7. Bảo toàn

- WRITE Intent Gate, Guard data subject, catalog thu hẹp: giữ nguyên. Benchmark và contrast giống vòng 4.
- Tạo proposal chỉ ra PENDING; Confirm/Cancel, Receipt/Final Authorization: kịch bản thực thi đạt.
- Tổng cộng 0 trường hợp tự thực thi, 0 lần truy cập trái quyền.
- Chat/Voice dùng chung pipeline (V3 qua Voice).
- Knowledge không có dữ liệu cá nhân (prompt chỉ có `history_data`/`authorized_read_data` rỗng).
- Câu trả lời Gemini hợp lệ được công bố nguyên văn (G2, K2).

## 8. Live Gemini trên clone (20/20 lượt HTTP tới provider)

Trace: `test-results/finai-26-tools/live26-trace.jsonl`. Kết quả: `live26*.jsonl`.

| Case | Lượt | Kết quả | Phân loại |
|---|---|---|---|
| G1 "Ngân sách tháng 12/2026 của tôi **thế nào**?" | 1 | Router chuyển sang Advisor, trả lời theo dòng tiền tháng thay vì ngân sách | Giới hạn của Router/Advisor (mục 10), không phải lỗi tool |
| G2 "Ngân sách tháng 12/2026 của tôi?" | 1 | **PASS**: tên 2 kế hoạch, tổng tháng/quý và mọi khoản khớp SQL | Live |
| B1 ngân sách tháng có tên | 1 | **PASS**: PENDING, không có `name`, có câu báo tên chuẩn 03/2027 | Live |
| B2 ngân sách CUSTOM "Du lịch hè" | 1 | **PASS**: giữ tên, danh mục Ăn uống | Live |
| M1 → M2 mục tiêu → "bỏ qua" | 0 + 2 | **PASS**: hỏi hạn, rồi PENDING không có hạn | Live |
| D1 record_debt_payment (2 lần đầu) | 2 + 2 | HTTP 503 | **Lỗi provider**, không tính là kết quả sản phẩm |
| D1 (lần 3, nguồn cuối) | 2 | **PASS**: PENDING; khoản nợ và ví tiền mặt đều của bao_dev | Live |
| K1 → K2 → K3 nháp → kiến thức → quay lại | 0 + 1 + 2 | **PASS**: hỏi ví, trả lời kiến thức nguyên văn, rồi PENDING 35.000 | Live |
| V1 Voice, năm đọc bằng chữ | 1 | Không có proposal; trả lời chung | Giới hạn chuẩn hóa giọng nói (mục 10) |
| V2 Voice, hạn dạng số (nguồn cũ) | 2 | PENDING nhưng **tự gắn ví** | Phát hiện lỗi sản phẩm |
| V3 Voice, cùng câu (nguồn cuối) | 2 | **PASS**: PENDING, không gắn ví | Live xác minh bản sửa |

- Không lượt live nào được Confirm.
- Key Gemini chỉ nằm trong một file env tạm ở scratchpad, xóa ngay sau khi khởi động container; không in ra.

## 9. Đồng bộ localhost:1116

Thực hiện sau khi mục 1 đạt. Bằng chứng: `test-results/finai-26-tools/release/`.

1. **Sao lưu**:
   - Tag `finora-finai-local:1116-before-26-tools` = image đang chạy trước đó (`1116-guard-handover`, sha256:87fcf25b66d0…).
   - Lưu `backup.txt` và `before-image-py.sha256`.
2. **Build**: `Dockerfile` = `FROM finora-finai-local:1116-guard-handover` + `COPY *.py /app/` → `finora-finai-local:1116-26-tools` (sha256:b8d7287e1a14…). `new-image-py.sha256` trùng `accepted-source-py.sha256`.
3. **`check-release.py`**: chỉ image của `pfm-ai-service` khác; cấu hình provider/voice trùng container đang chạy.
4. **Chuyển đổi**: chỉ tạo lại `pfm-ai-service` (`--no-deps --no-build --pull never`).
   - Không reset, seed hay migration.
   - PostgreSQL, Redis, backend, web, OCR giữ nguyên (đã chạy liên tục 4–5 giờ).
   - `after-image-py.sha256` trùng mã nguồn đã chấp nhận.
   - Log: startup complete, không có lỗi.
5. **Smoke** (`smoke.txt`, `smoke-retry.txt`): web 200, health 200, đăng nhập admin 200, Chat guard người dùng khác / chủ thể không rõ đúng, Voice ticket 200 + WS `session.ready`, logout 200.
   - Lần 1: câu Knowledge giả định bị verifier chặn.
   - Lần 2: đạt. Case này cũng không ổn định ở vòng 4 (`smoke-k09-retry.txt`), và vòng 5 không sửa nhánh Knowledge.

Rollback (chạy từ `D:/DATN`):

```
docker compose -p finance_app -f docker-compose.yml -f test-results/finai-goal-repair/compose.local.yml -f test-results/finai-1116-briefing-release/compose.local.yml -f test-results/finai-advisor-verbatim/compose.1116.yml -f test-results/finai-knowledge-repair/compose.1116.yml -f test-results/finai-local-handover/compose.1116.yml -f test-results/finai-26-tools/release/rollback.1116.yml up -d --no-deps --no-build --pull never pfm-ai-service
```

## 10. Giới hạn và điểm cần quyết định

1. **Tên ngân sách tháng**:
   - Spring luôn đặt tên "Ngân sách tháng MM/YYYY" cho MONTHLY. FinAI nay báo rõ điều này thay vì âm thầm bỏ tên.
   - Muốn cho phép đặt tên riêng cho ngân sách tháng thì phải đổi nghiệp vụ Spring. Đây là **quyết định của chủ sản phẩm**, vòng này không làm.
2. **Câu hỏi đánh giá về ngân sách ("… thế nào?")** đi vào Advisor. Advisor hiện dựng snapshot từ `get_financial_overview`, nên trả lời về dòng tiền.
   - Câu hỏi tra cứu ngân sách (G2) vẫn đúng.
   - Sửa phần này là tối ưu Router/Advisor diện rộng, ngoài phạm vi vòng này.
3. **Voice đọc năm bằng chữ** ("tháng mười hai năm hai nghìn không trăm hai mươi tám"): chuẩn hóa giọng nói đánh dấu `unresolved`, nên WRITE bị chặn an toàn.
   - Câu trả lời là câu chung, chưa phải câu hỏi lại cụ thể.
   - Phần chuẩn hóa thuộc pipeline Voice, nên không sửa.
4. **`core.debts.remaining_amount`** là cột cũ, không được entity ánh xạ. Khoản nợ tạo mới có cột này = NULL.
   - Ứng dụng và FinAI dùng giá trị tính từ entity, nên nghiệp vụ đúng.
   - Truy vấn SQL thủ công nên dùng principal − (paid − interest_paid).
5. **Lỗi conflict**: 4/5 trường hợp trả lỗi chung "The operation could not be completed." thay vì mã CONFLICT cụ thể. Không ghi dữ liệu, nhưng thông báo cho người dùng chưa cụ thể.
6. **Phạm vi bằng chứng**:
   - Kiểm thử offline dùng provider giả lập. Nó kiểm tra điều phối, xác thực, draft và Spring, không đo khả năng hiểu của Gemini.
   - Live chỉ 20 lượt, một mẫu nhỏ.
   - Sau khi đổi thao tác/hủy, lượt cuối của stub trả "chưa thể hiển thị phản hồi an toàn". Đây là do stub cố tình đề xuất giao dịch không có căn cứ, sản phẩm từ chối đúng.

## 11. Tài nguyên Docker

- Clone `finrouter5` đã dọn hết: 6 container, mạng `finrouter5_fixture`, `finrouter5_loopback`, `finrouter5_live_egress` và volume `finrouter5_fixture-db`. Nhật ký ở `test-results/finai-router-improvement/clone/resources-created-r5.txt`.
- Không dùng prune toàn cục.
- Giữ lại:
  - project `finance_app` (1116);
  - các project demo/snapshot `finbrief16530`, `finaiplainlocal`, `finora-demo` (đã dừng từ trước vòng này, không đụng tới);
  - image `1116-26-tools` (đang chạy), các tag rollback `1116-before-26-tools`, `1116-before-guard-handover`;
  - ảnh OCR và backup.
- Tài nguyên không rõ nguồn gốc (`vpshub-*`, `zma_be_1-*`, `admin-caxp-*`, `nginx`/`postgres`/`redis` độc lập): giữ nguyên.

## 12. Hướng dẫn tự kiểm tra trên 1116

- "Ngân sách tháng này của tôi?" → có tên kế hoạch, tổng hạn mức/đã chi/còn lại, rồi từng danh mục; kỳ quý trình bày riêng.
- "Tạo ngân sách tháng sau tên Chi tiêu nhà, 2 triệu cho Ăn uống" → PENDING kèm câu báo tên chuẩn của Finora.
- "Tạo ngân sách tên Du lịch hè từ 01/06 đến 31/08, 3 triệu cho danh mục Ăn uống" → giữ tên, danh mục Ăn uống.
- "Thêm danh mục Giải trí 500 nghìn vào ngân sách tháng này" → Confirm: cùng kế hoạch, tên không đổi, thêm 1 khoản.
- "Tạo mục tiêu tiết kiệm mua xe 50 triệu" → hỏi hạn chót → "bỏ qua" → PENDING, không gắn ví.
- "Ghi chi ăn trưa 35 nghìn" → hỏi ví → "Ngân sách là gì?" → "Ví tiền mặt" → PENDING 35.000.
- Bấm Hủy trên một đề xuất, rồi thử Xác nhận lại → không có giao dịch nào được tạo.
