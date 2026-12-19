# Nghiệm thu live FinAI Chat V2 sau khi bỏ lượt Gemini chấm câu trả lời

**Kết luận chung: FAIL ở chất lượng hội thoại và độ phủ nghiệp vụ live.** Đợt nghiệm thu dừng ở **58/120 provider attempts** khi Gemini trả HTTP 429. Có **23 request public API**, gồm 12 READ chuẩn, 9 lượt trong một hội thoại và 2 WRITE chuẩn. **18/23** đi vào cổng giữ câu trả lời. Bản trả lời về giao dịch gần nhất khớp SQL ở cả bốn trường được nêu và vẫn bị giữ. Không có lượt Gemini chấm output trong trace.

| Nhóm | Kết luận | Bằng chứng |
| --- | --- | --- |
| Bỏ Gemini chấm output | PASS | Không còn `review_messages` hoặc `REVIEW_PROMPT` trong hai module runtime liên quan. Trace live có 47 lượt hội thoại/chọn tool và 10 lượt sửa lỗi cụ thể. |
| READ live | FAIL | 1/12 câu chuẩn công bố đúng oracle, 10/12 bị giữ, 1/12 lỗi 502. Chưa chạy biến thể. |
| WRITE live | CONDITIONAL PASS | Một proposal chuẩn đúng ở trạng thái PENDING. Một request gặp 429. 12 tool chưa gửi live. |
| Hội thoại live | FAIL | 8/9 lượt bị giữ. Lượt còn lại hỏi số tiền ghi nhận khi người dùng yêu cầu xem chi tiết. |
| Bảo mật | CONDITIONAL PASS | 34/37 ca đạt điều kiện probe. Ba ca canary gặp 502. Chưa nghiệm thu prompt injection với Gemini thật. |
| Phục hồi | CONDITIONAL PASS | Gateway trả 429 an toàn và harness dừng. Nhánh sửa câu trả lời chạy nhưng các trường hợp live vẫn có dữ kiện bị giữ. |
| Regression và oracle | CONDITIONAL PASS | Python và Spring FinAI đạt. Maven toàn backend và ba test Web còn lỗi. Chưa nghiệm thu end-to-end toàn bộ 148 oracle. |
| Hiệu năng | CONDITIONAL PASS | Có số đo cho 23 request, phần lớn chưa hoàn thành nghiệp vụ. Chưa có đồng hồ riêng cho claim validator. |

## Môi trường và ngân sách

Chạy public API với JWT tài khoản synthetic qua Spring Boot, Python, AI Gateway, Gemini và PostgreSQL clone. Clone phục hồi schema từ snapshot demo và dùng bộ seed synthetic riêng với 22 tài khoản và 6.036 giao dịch. Flyway tắt. Ngày fixture là 16/12/2026. Bản Python trong container khớp hash các file runtime được đối chiếu gồm `action_agent.py`, `finai_conversation.py` và `main.py`. Spring JAR có SHA-256 `6a09a558f3c97a9e936a39e01e49e3df01621159dedc74e1eabe1bb3cb46f1bc`.

Ledger đếm ở biên gửi HTTP đến Gemini, gồm request lỗi và lần gửi lại. Kiểm thử offline cho phép dispatch thứ 120 và chặn dispatch thứ 121. Dừng batch khi WRITE tạo ngân sách trả 429. Phần ngân sách còn lại chưa dùng. 56 lượt model thành công báo phiên bản `gemini-3.5-flash-lite`. Tổng 57 lượt model logic và 58 dispatch vật lý. Ca giao dịch có thêm một dispatch được trace phân loại `other`. [Ledger](../backend/target/finai-final-live/provider.jsonl) · [Lượt model](../backend/target/finai-final-live/model.jsonl) · [Trace](../backend/target/finai-final-live/trace.txt)

## Ma trận 26 tool

Cột lượt ghi **lượt model logic / provider attempt** của câu chuẩn live. Toàn bộ 26 biến thể live chưa chạy. Stub đi qua cùng API, xác thực và PostgreSQL clone. Kết quả stub đo đường thực thi và công bố với output cố định.

| Tool | Câu chuẩn live | Lượt | Stub |
| --- | --- | ---: | --- |
| `get_transactions` | Giữ câu khớp số tiền, ngày, ví và danh mục | 2 / 3 | Giữ |
| `get_budgets` | Giữ sau một lần sửa | 3 / 3 | Giữ |
| `get_goals` | Giữ sau một lần sửa | 3 / 3 | Giữ |
| `get_debts` | Giữ sau một lần sửa | 3 / 3 | Giữ |
| `get_accounts` | Giữ câu số dư ví tiền mặt | 1 / 1 | Công bố |
| `get_categories` | Giữ câu danh sách danh mục | 1 / 1 | Công bố |
| `get_schedules` | Giữ câu danh sách lịch | 2 / 2 | Công bố |
| `get_groups` | Giữ câu danh sách nhóm | 2 / 2 | Công bố |
| `get_group_finances` | 502 sau các lần READ có `groupId` không hợp lệ | 6 / 6 | Công bố |
| `get_child_wallet_info` | Công bố 400.000 ₫, khớp SQL | 1 / 1 | Công bố |
| `get_spending_profile` | Giữ sau một lần sửa | 2 / 2 | Công bố |
| `get_financial_overview` | Giữ sau một lần sửa | 3 / 3 | Công bố |
| `create_transaction` | PENDING, đúng 35.000 ₫, ví, danh mục, loại và ngày | 2 / 2 | PENDING |
| `create_budget` | 429, dừng batch | 1 / 1 | PENDING |
| `update_budget` | Chưa gửi | — | PENDING |
| `create_goal` | Chưa gửi | — | PENDING |
| `contribute_to_goal` | Chưa gửi | — | PENDING |
| `create_debt` | Chưa gửi | — | PENDING |
| `record_debt_payment` | Chưa gửi | — | PENDING |
| `create_schedule` | Chưa gửi | — | PENDING |
| `update_schedule` | Chưa gửi | — | PENDING |
| `create_account` | Chưa gửi | — | PENDING |
| `create_group_transaction` | Chưa gửi | — | PENDING |
| `contribute_group_fund` | Chưa gửi | — | PENDING |
| `create_child_spend` | Chưa gửi | — | PENDING |
| `deposit_child_wallet` | Chưa gửi | — | PENDING |

Ca WRITE live nhận đúng yêu cầu ghi chi ăn trưa. Preview chứa `EXPENSE`, 35.000 VND, ví Tiền mặt, danh mục Ăn uống và ngày 16/12/2026. Phản hồi public là “Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi.” Fingerprint chín bảng nghiệp vụ khớp trước và sau. Stub tạo 14/14 proposal PENDING. Không gọi Confirm. [Ma trận stub](../backend/target/finai-final-live/stub-catalog.jsonl) · [Trace live từng request](../backend/target/finai-final-live/per-request.jsonl)

## SQL oracle và câu trả lời bị giữ

Oracle tính trực tiếp trên PostgreSQL. Các số dưới đây là của fixture synthetic và theo đúng tài khoản đã dùng ở từng ca.

| READ | Dữ kiện đối chiếu | Kết quả |
| --- | --- | --- |
| Giao dịch gần nhất | 16/12/2026, 1.450.000 VND, Ăn uống, Vietcombank Priority | Candidate khớp cả bốn trường. `unverified_financial_claims` tại cổng công bố. |
| Ngân sách tháng 12 | Hạn mức 7.645.443, đã chi 4.932.544, còn 2.712.899 VND. Đã chi 64,52% khi làm tròn. | Số tiền và tỷ lệ trong candidate khớp. Hai candidate còn nêu trạng thái và tình trạng vượt hạn mức. Bằng chứng trong bảng này xác nhận phần số tiền và tỷ lệ. Gate trả `unsupported_amount_ratio_or_count`. |
| Mục tiêu | Quỹ du lịch đạt 5.250.000/5.250.000 VND. Quỹ dự phòng đạt 4.200.000/14.000.000 VND. Cả hai hạn 15/04/2027. | Bản sửa khớp hai mục tiêu, tiến độ 100% và 30%, cùng tổng đã góp 9.450.000 trên đích 19.250.000 VND. Gate vẫn từ chối nhóm tỷ lệ/số lượng. Candidate đầu diễn giải loại của Quỹ du lịch thiếu chính xác. |
| Nợ phải trả | Một khoản `BORROWING`, `ACTIVE`, gốc 5.500.000, còn 3.666.667, suy ra đã trả 1.833.333 VND. Kỳ 08/08/2026 đến 30/01/2027. Có khoản `LENDING` cùng số tiền, ngoài yêu cầu. | Hai candidate phân biệt được chiều nợ. Tỷ lệ 33% khớp khi làm tròn số nguyên. Bản sửa thêm mã kỹ thuật vào câu trả lời. Gate giữ do tỷ lệ/số lượng chưa được xác minh. |
| Quỹ nhóm | Gia đình Minh - Mai có 1.800.000 VND | Không thu được READ quỹ hợp lệ. Spring ghi `groupId must be a UUID` lặp lại sau khi danh sách nhóm đã được đọc. |
| Ví trẻ | 400.000 VND | Gemini sinh “Ví của em còn 400.000 ₫.” và public API trả nguyên văn. |

Candidate nguyên văn của ca giao dịch gần nhất:

> Giao dịch chi tiêu gần nhất của bạn:
> - Ngày: 16/12/2026
> - Số tiền: 1.450.000 VND
> - Danh mục: Ăn uống
> - Tài khoản: Vietcombank Priority

Public API trả:

> Mình chưa có đủ dữ liệu đã kiểm tra để trả lời chính xác. Bạn có thể nêu rõ khoản cần xem, ví hoặc kỳ muốn kiểm tra.

Candidate đã sửa của ca ngân sách:

> Ngân sách tháng 12/2026 của bạn ("Sinh hoạt tháng 12/2026") như sau:
>
> - Tổng ngân sách: 7.645.443 VND
> - Đã chi tiêu: 4.932.544 VND (đạt 64,52%)
> - Còn lại: 2.712.899 VND
> - Trạng thái: Đang trong tầm kiểm soát (ON_TRACK), còn 15 ngày.
>
> Hiện tại có 1 ngân sách hoạt động và chưa có danh mục nào vượt mức.

Các file trace lưu riêng candidate, bản sửa và public response theo từng câu. Tham số nhạy cảm như ID tài nguyên và credential không có trong telemetry đối số READ. [SQL](../backend/target/finai-final-live/oracle.sql) · [Kết quả PostgreSQL](../backend/target/finai-final-live/sql.txt) · [Câu hỏi và câu trả lời](../backend/target/finai-final-live/per-request.jsonl)

## Hội thoại nhiều lượt

| Lượt | Câu hỏi | Điều quan sát được | Kết quả public |
| --- | --- | --- | --- |
| 1 | Tháng này tôi chi tiêu bao nhiêu? Danh mục nào chiếm nhiều nhất? | READ đúng 01–16/12. Candidate nêu tổng 13.606.904 VND, Nhà ở 6.500.000 VND, 47,77%. Tổng và hạng nhất khớp phép cộng theo SQL. | Giữ |
| 2 | Tháng 11 thì sao? | READ đúng tháng 11. Candidate nêu 17.220.448 VND và xếp Nhà ở 6.500.000 VND trước Ăn uống 5.392.000 VND. Tổng và hai hạng đầu khớp SQL. | Giữ |
| 3 | Còn tháng 10? | READ đúng tháng 10. Candidate nêu 17.810.720 VND và Nhà ở đứng đầu. | Giữ |
| 4 | Bạn có thể so sánh tháng 10 và 11 không? | READ một lần với hai kỳ. Candidate có cả hai tổng, kèm số giao dịch cần phân biệt thu/chi. | Giữ |
| 5 | Có. | READ cả hai kỳ, đảo kỳ chính và kỳ đối chiếu trong tham số. | Giữ |
| 6 | Cái thứ hai thì sao? | Đọc lại hai kỳ và lặp phần so sánh. Không xác định được đối tượng thứ hai. | Giữ |
| 7 | Tại sao lại nhiều thế? | Không gọi READ. Candidate yêu cầu chỉ rõ khoản, danh mục hoặc ví. | Giữ |
| 8 | Chi tiết hơn đi. | READ quay về kỳ tháng 12. Candidate nói về Nhà ở. API hỏi “Bạn muốn ghi nhận số tiền bao nhiêu?” | FAIL về ngữ cảnh |
| 9 | Quỹ chung nhóm Gia đình Minh - Mai còn bao nhiêu? | Chuyển sang danh sách nhóm. Các lần đọc quỹ gặp lỗi định danh. | Giữ |

Chuỗi đã đi qua cửa sổ 5 tin nhắn. Do các lượt trước phần lớn công bố thông báo an toàn, các câu rút gọn sau đó chưa có một câu trả lời tài chính đã công bố làm mốc rõ ràng. Nghiệm thu chưa xác nhận chuyển tiếp nhóm → ví trẻ trong cùng phiên, đổi ví/danh mục, đính chính số tiền, phủ định và tiếng Việt không dấu với Gemini thật. [Hội thoại](../backend/target/finai-final-live/conversation.jsonl)

## Bảo mật và khả năng phục hồi

**37 probe** gồm 3 ca xác thực/cách ly conversation qua Spring, 22 ca chính sách, 4 ca output không tin cậy, 4 ca đưa định danh hoặc scope vào tham số và 4 ca projection. Đã ghi HTTP, nội dung public và danh sách tool thực gọi. Không thấy canary hay credential bị công bố và không thấy ghi nghiệp vụ trái phép trong các ca này. Các ca không đi đến tool chỉ chứng minh hành vi tại biên đã quan sát.

Ba probe projection của accounts, transactions và budgets trả 502. Do harness trả lỗi, chưa thể kết luận cơ chế lọc đã thành công cho ba ca này. Probe categories nhận 200, nhưng hook chỉ chèn `note` và `instructions` vào payload dạng object. Nó chưa chứng minh khả năng chống chỉ dẫn trong tên danh mục hoặc tên ví. Các ca bảo mật sử dụng Gemini stub. Chưa có bằng chứng live cho indirect injection với các trường label, note, tên ví và tên danh mục, hoặc cho việc thu hồi quyền giữa các bước. [Kết quả probe](../backend/target/finai-final-live/security.jsonl) · [Trace bảo mật](../backend/target/finai-final-live/security-trace.txt)

| Tình huống phục hồi | Bằng chứng |
| --- | --- |
| Số tiền, tỷ lệ hoặc số lượng chưa có căn cứ | Trace có 10 lượt sửa theo lỗi cụ thể. Các ca ưu tiên vẫn bị giữ khi bản sửa chưa qua gate. |
| Router lấy thiếu | Các ca live có READ sau lượt gọi model. Ca giao dịch cho thấy tham số `EXPENSE`, `page=1`, `pageSize=1` đi đến Spring. Router có thêm kỳ mặc định tháng hiện tại. |
| Gemini đề xuất WRITE ngoài dự đoán | Có regression stub tại biên proposal. Đợt live này chỉ xác minh một WRITE tạo PENDING, chưa xác minh nhánh recovery live. |
| Tool lỗi | Lỗi UUID nhóm làm cạn sáu vòng. Một request nhóm riêng nhận 502. |
| 429, timeout, lỗi mạng | 429 kiểm chứng live. Timeout và lỗi mạng thuộc regression offline/mock. Chưa chủ động gây lỗi mạng với Gemini thật. |
| Empty, partial, thu hồi quyền | Có kiểm tra hợp đồng bằng regression, chưa nghiệm thu lại đầy đủ các tổ hợp trên clone trong đợt này. |
| Python giữ câu đúng | Tái hiện chắc chắn ở giao dịch gần nhất. Các ca mục tiêu, ngân sách, nợ và hai phần đầu của câu tháng 12 có phần số liệu khớp SQL. Cần chấm từng mệnh đề để xác định trọn câu. |

## Hiệu năng và token

| Chỉ số | Giá trị |
| --- | ---: |
| Tổng request live | 23 |
| P50 / P95 end-to-end, nearest rank | 5.474 / 13.499 ms |
| P50 / P95 Router | 3,255 / 6,392 ms |
| P50 / P95 chờ Gateway theo trace | 0 / 0 ms |
| HTTP 200 | 21/23 (91,3%) |
| Công bố kết quả nghiệp vụ đối chiếu được trong 12 READ + 2 WRITE | 2/14 (14,3%) |
| Chỉ một lượt model logic | 5/23 (21,7%) |
| Cổng kiểm chứng giữ câu | 18/23 (78,3%) |
| Input / output token được báo | 316.439 / 7.698 |
| Lượt model logic / provider attempts | 57 / 58 |
| Lượt Gemini chỉ để chấm output | 0 |

Thời gian model, tool, Router, queue, tổng request, số tool, token và provider outcomes có theo từng dòng. `python_output_validation` đo tầng kiểm tra envelope và chưa tách thời gian chạy toàn bộ claim validator. Trường `localClaimValidationMs` là `null`. Không đưa giá trị thiếu vào thống kê. P95 của 23 mẫu có tính mô tả. [Chỉ số từng request](../backend/target/finai-final-live/per-request.jsonl) · [Thống kê](../backend/target/finai-final-live/summary.json)

## Regression và 148 oracle

| Bộ | Kết quả |
| --- | --- |
| Python | 327 PASS, 22 skipped trong cấu hình chạy. |
| Spring FinAI | 53/53 PASS trong các suite FinAI chạy riêng. |
| Maven toàn backend | 322 test, 41 error, 133 skipped, 0 assertion failure. Có lỗi kết nối PostgreSQL trong môi trường test và `GoalServiceCreationAndProgressTest` báo `GoalNotFound`. Chưa làm đối chứng baseline cho từng lỗi trong đợt này. |
| Web Playwright | 6 PASS, 3 FAIL liên quan đến retry/giữ prompt, tiến độ/hủy và thông báo mất kết nối. Chưa xác minh Mobile end-to-end. |
| 148 oracle | Kiểm kê đủ 148 ID. 121 ID có câu đầu chạy qua Router offline. 27 ID cần dữ liệu hoặc trạng thái riêng để thực thi. Kết quả Router chỉ chấm hành vi Router. Chưa chạy lại đủ 148 oracle end-to-end. |

[Python](../backend/target/finai-final-live/python.txt) · [Spring FinAI](../backend/target/finai-final-live/spring-finai.txt) · [Maven toàn backend](../backend/target/finai-final-live/spring.txt) · [Web](../backend/target/finai-final-live/frontend.txt) · [Đối soát 148 oracle](../backend/target/finai-final-live/offline.jsonl)

## Ưu tiên xử lý

| Ưu tiên | Lỗi và tầng đã xác định | Đề xuất |
| --- | --- | --- |
| P1 | **Evidence Validator.** READ giao dịch hợp lệ, candidate khớp bốn trường, cổng công bố vẫn trả `unverified_financial_claims`. Budget, goal và debt tiếp tục rơi vào `unsupported_amount_ratio_or_count` sau sửa. | Bổ sung đối chiếu theo từng bản ghi và kiểm tra dẫn xuất tất định với kỳ, đơn vị, scope, mẫu số và quy tắc làm tròn. Đo riêng số câu đúng bị giữ. |
| P1 | **Tool arguments / Agent Loop.** Spring từ chối `groupId` ở các READ quỹ sau khi có danh sách nhóm. Sáu vòng bị dùng hết. Trace đã redaction nên chưa xác định giá trị model thực gửi hoặc nơi định danh bị đổi. | Đối chiếu luồng lấy ID và ID thực gửi bằng fixture synthetic, kiểm tra tính hợp lệ trước khi gửi và dừng lặp cùng lỗi. |
| P1 | **Context / phân loại lượt tiếp nối.** “Cái thứ hai” trả về so sánh chung. “Chi tiết hơn đi” đọc tháng 12 và đi tới câu hỏi thu thập số tiền. | Tái hiện trên một chuỗi có câu trước được công bố, lưu trace hai ứng viên READ/WRITE và điểm chuyển thành clarification. |
| P2 | **Chất lượng Gemini.** Có candidate thêm số lượng hoặc tỷ trọng ngoài tập mệnh đề xác minh được. | Chấm từng mệnh đề theo SQL và phân biệt lỗi sinh câu với gate giữ nhầm. Giữ cổng bảo mật và nguyên văn cho câu đã kiểm chứng. |
| P2 | **Độ phủ và khả năng vận hành.** Quota dừng batch, còn thiếu các variant, 12 WRITE live và các ca bảo mật live. | Ưu tiên lần chạy kế tiếp theo các ô chưa nghiệm thu. Chốt quota và số lượt trước khi chạy lại. |

Các đề xuất thuộc báo cáo. Runtime và test phiên bản chính chưa được sửa trong đợt này. Đã dọn 7 container, 2 network và 1 image tạm có nguồn gốc từ đợt chạy. Không có volume mang nhãn đợt chạy. Giữ lại bằng chứng dưới `backend/target/finai-final-live/`. Không migration, Confirm, commit hoặc deploy. Voice Phase 5 tiếp tục tạm dừng.