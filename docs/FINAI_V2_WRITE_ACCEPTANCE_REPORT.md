# FinAI Chat V2 – Nghiệm thu 14 WRITE ngày 16/12/2026

**Kết quả mới nhất ở mục Nghiệm thu đóng băng Chat V2.** Baseline bên dưới ghi nhận 14/14 kịch bản chuẩn với provider stub và Confirm thật trên PostgreSQL clone.

## Nghiệm thu đóng băng Chat V2

**PASS cho cổng phát triển của FinAI Chat V2.** Có thể dùng bản này để tích hợp Voice READ/WRITE trong môi trường phát triển có kiểm soát. Voice WRITE vẫn cần preview và Confirm riêng. Nghiệm thu production và STT/TTS nằm ngoài đợt này.

### Hai lỗi mục tiêu

| Luồng | Thay đổi và bằng chứng |
|---|---|
| create_goal | Lấy tên tường minh từ lời người dùng, giữ dấu và nội dung tên trong ngoặc kép. Tách số tiền khỏi tên không có ngoặc và loại phần tiền bị model ghép vào tên. Ví được nêu phải khớp duy nhất một ví từ READ còn hoạt động. Python gắn ID đã đối soát và Spring kiểm lại ownership khi lập proposal và Confirm. Ví không tìm thấy hoặc trùng tên dẫn đến hỏi bổ sung. |
| contribute_to_goal | READ danh sách mục tiêu trước khi gọi model. Khi tên khớp duy nhất, gắn ID từ READ vào tham số và bỏ qua yêu cầu hỏi lại trường đã xác định. Nếu chưa xác định được mục tiêu thì trả lựa chọn từ READ. ID do model gửi không ghi đè mục tiêu đã xác minh. |
| HTTP 502 | Bổ sung stage `python_response_error` và thông tin route, tầng, lý do cố định tại nhánh lỗi agent trên trace P0 opt-in. Ba regression dùng canary xác nhận mã nguyên nhân cho lỗi thiếu tool, lỗi thực thi và lỗi bất ngờ. Trace và response không chứa thông điệp ngoại lệ. Ca 502 cũ chưa đủ dữ liệu để quy nguyên nhân và không tái xuất hiện trong các lượt Gemini mới đạt. |

[Agent](../pfm-ai-service/action_agent.py) · [HTTP endpoint](../pfm-ai-service/main.py) · [Regression](../tests/finai-p1/test_goal_freeze.py)

### Ma trận trên bản build cuối

- PostgreSQL 15 với snapshot V86, Redis riêng và Flyway tắt. Cùng image Python `d1d40bf83ea8c8b3e8c15a92f849bbfc95f94ffa0091fc6b9babb9065e5922e9` cho provider stub và Gemini thật. SHA-256 khớp 49/49 file Python với workspace. Spring JAR dùng SHA-256 `10658fe1488121ba0fecd1cf5921d8ad9592639c1359a1ba6c21aee1cca9081e`.
- Ma trận **14/14 WRITE** có 14 PENDING đi đến COMPLETED, 14 EXECUTED. Mỗi tool thử hai Confirm đồng thời rồi xác nhận lại, chỉ ghi một lần. 14 Confirm chéo bị chặn, 14 Cancel giữ nguyên dữ liệu và Confirm sau Cancel giữ CANCELLED. Kiểm history và dấu kiểm cả 17 bảng trước Confirm.
- Đối soát SQL theo thứ tự bảng baseline. Ví Tiền mặt 200.000 → 196.000 với bốn giao dịch chi 1.000. Quỹ nhóm 100.000 → 99.000. Ví trẻ 20.000 → 19.000 → 20.000. Mục tiêu Quỹ du lịch 20.000 → 21.000. Nợ An còn 49.000 theo công thức nghiệp vụ. Ngân sách Sinh hoạt 100.000 → 110.000, version 7 → 8. create_goal lưu Dự phòng 10.000.000 liên kết đúng ví và không trừ số dư khi tạo mục tiêu.
- Python **292 test và 62 subtest** trong regression tích hợp, thêm **3 test telemetry** kiểm riêng trên cùng image. Spring **53/53**, Fast Path **11/11**, Bounded Planning **6/6**. Phạm vi lần này không gồm full backend hoặc Web/Mobile.

### Gemini thật và tính nhất quán




Model Gemini cấu hình `gemini-flash-lite-latest`. **10/10 lượt hợp lệ** qua API, gồm 5 cách diễn đạt chạy 2 lần với hội thoại mới. **16/24 provider attempts** đếm ở điểm dispatch Gateway. Một probe ban đầu dùng 1 attempt và tạo đúng proposal, nhưng runner dừng khi Cancel chưa thành công. Đã kiểm payload SQL và hủy proposal đó trước khi chạy ma trận 10 lượt. 15 dispatch còn lại nằm trong bảng. Các lượt live đều dừng ở PENDING trước khi hủy và 17 bảng nghiệp vụ giữ nguyên.

| Câu thử | Lượt | HTTP | ms cả kiểm preview và hủy | Attempts | Kết quả |
|---|---:|---:|---:|---:|---|
| goal_exact | 1 | 200 | 1686 | 2 | Đúng tham số, PENDING rồi hủy |
| goal_units | 1 | 200 | 3680 | 1 | Đúng tham số, PENDING rồi hủy |
| goal_quoted | 1 | 200 | 4476 | 1 | Đúng tham số, PENDING rồi hủy |
| contribution_more | 1 | 200 | 2634 | 2 | Đúng tham số, PENDING rồi hủy |
| contribution_synonym | 1 | 200 | 4586 | 2 | Đúng tham số, PENDING rồi hủy |
| goal_exact | 2 | 200 | 1117 | 1 | Đúng tham số, PENDING rồi hủy |
| goal_units | 2 | 200 | 1216 | 1 | Đúng tham số, PENDING rồi hủy |
| goal_quoted | 2 | 200 | 4913 | 1 | Đúng tham số, PENDING rồi hủy |
| contribution_more | 2 | 200 | 4798 | 2 | Đúng tham số, PENDING rồi hủy |
| contribution_synonym | 2 | 200 | 5589 | 2 | Đúng tham số, PENDING rồi hủy |


Ba cách tạo mục tiêu kiểm tra tên Dự phòng, tên Quỹ Bình Yên đi cùng đơn vị “củ”, và tên “Quỹ 10 triệu” được đặt trong ngoặc kép. Hai cách đóng góp dùng “góp thêm 1k” và “đóng góp 1 nghìn”. Cả hai giữ đúng mục tiêu, ví và tiền, không hỏi lại. Kết quả nhất quán trong các lượt đã chạy.

Kiểm lại replay POST Chat cùng idempotency key và khoản chi âm đạt. Ca góp mục tiêu bị hủy câu lệnh giữa transaction trả FAILED, không có executed_at, 17 bảng và số dư vẫn giữ nguyên. Probe stub trả 502 có hai span cùng Trace P0. Agent Loop ghi reason write_proposal_missing, HTTP ghi required_tool. Đã dọn 4 container, 2 network và image theo nhãn w14freeze, xác minh không còn tài nguyên mang nhãn. Snapshot gốc và kết quả đã lọc ở backend/target/w14freeze được giữ lại.

Phần tiếp theo ghi lại các đợt nghiệm thu trước bản đóng băng.

## Kiểm lại sau bản sửa WRITE

**PASS nghiệp vụ SQL 14/14. CONDITIONAL PASS hội thoại trước khi đóng băng.** Các lỗi đã báo được xử lý và kiểm lại trên clone. Live còn một ca tạo mục tiêu sai tham số và một biến thể góp thêm có lần hỏi thừa. Chưa dùng các kết quả này để nghiệm thu Voice WRITE.

### Thay đổi và đối chứng

| Hạng mục | Kết quả |
|---|---|
| Góp thêm vào mục tiêu | Router nhận các cách nói góp thêm, góp tiền và đóng góp. Guard đối chiếu ID với tên từ READ hoặc lựa chọn của người dùng. Hai đối tượng trùng tên phải hỏi lại. Ca “góp thêm” đạt với stub. Live lần đầu hỏi goalId, lần chạy lại đạt đúng PENDING. |
| Trả gốc và thanh toán | Router đưa “trả gốc”, “trả tiền vay”, “thanh toán khoản vay” vào đường trả nợ. Chọn khoản nợ theo tên từ READ hoặc lựa chọn xác nhận. Câu thiếu tên có thể cần hỏi lại kể cả khi chỉ có một khoản. Biến thể “trả gốc” đạt stub và live. |
| Chi từ ví trẻ | Với yêu cầu chi đã nêu nhóm và ví, đối chiếu nguồn ví với READ child_wallets của nhóm còn quyền. Tên ví duy nhất định tuyến create_child_spend, trùng tên cần chọn. Ca “ví Bin” đạt stub và live. Spring kiểm lại group và wallet khi lập proposal và Confirm. |
| Giữ nguồn nạp | Xác định nguồn trước khi hỏi số tiền và giữ giá trị đã xác minh trong draft. Lượt sau đọc lại tài nguyên, giữ GROUP_FUND nếu không có thay đổi mâu thuẫn. Hai lượt live đạt, không phải chọn nguồn lần nữa. Ca nguồn mâu thuẫn vẫn hỏi lại. |
| Thiếu tham số | Nhận lỗi thiếu trường theo schema, kể cả validator cấp model cho đổi ngân sách, lịch và ví. Khi chạm giới hạn lượt hoặc tool, trả clarification nếu đã có trường thiếu từ schema. Bốn ca model lặp tham số thiếu đạt offline và các hội thoại bổ sung tương ứng đạt live. READ thất bại hoặc timeout tiếp tục qua đường xử lý lỗi. |
| Audit | Chỉ lưu mã và thông báo cố định từ tập giá trị cho phép. FAILED có executed_at rỗng và không có event EXECUTED. Ca rollback cưỡng bức không còn SQL trong audit. Các bản ghi lịch sử cũ nằm ngoài bản sửa. |
| Fixture nợ | Điền creditor_name ngay khi seed khoản BORROWING. Lượt chạy chính ban đầu còn khác tên creditor_name và counterparty_name do harness đổi tên một cột. Sau khi đồng nhất fixture An, Confirm đạt. |

[Agent](../pfm-ai-service/action_agent.py) · [Audit thực thi](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java) · [Regression Python mới](../tests/finai-p1/test_write_closure.py) · [Spring test](../backend/src/test/java/com/finance/finance/modules/finai/service/FinAiActionServiceTest.java) · [Fixture](../tests/finai-p1/clone_write_catalog.py)

### Stub, Confirm thật và SQL

- Clone w14close dùng PostgreSQL 15 snapshot V86, Redis riêng, Flyway tắt, ngày Việt Nam 16/12/2026. Spring JAR SHA-256 `10658fe1488121ba0fecd1cf5921d8ad9592639c1359a1ba6c21aee1cca9081e`. Image live `d5dcc23be1b123ebc259f176470e51580bae6a6f5a0761feb7c50a2ab8b75881` khớp 49/49 file Python. Ma trận Confirm dùng image Python `d0bc46a529ef`, trước khi thêm nhánh hỏi lại khi hết lượt tool. Sau cập nhật, kiểm lại đa lượt 14/14 trên bản cuối và chạy bộ Python trên image cuối.
- Cả 14 tool có proposal PENDING đúng tool và trường tham số chính. Không thay đổi 17 bảng tài chính trước Confirm. Hai worker xác nhận đồng thời và một lần xác nhận lặp cho từng action. 14 COMPLETED và đúng 14 EXECUTED. 14 Confirm chéo bị chặn, 14 Cancel giữ nguyên dữ liệu. History phản ánh PENDING, CANCELLED và COMPLETED. Một ca replay POST Chat cùng khóa trả cùng ID và cờ Idempotency-Replayed.
- Đối soát SQL như bảng baseline bên dưới. Khoản trả nợ được chạy sau các tool khác vì sửa fixture nên thứ tự debit thay đổi. Ví Tiền mặt 200.000 → 196.000 với 4 giao dịch chi 1.000. Quỹ nhóm 100.000 → 99.000. Ví trẻ 20.000 → 19.000 → 20.000. Mục tiêu hiện có 20.000 → 21.000. Nợ An giảm gốc 50.000 → 49.000 theo công thức ứng dụng. Ngân sách 100.000 → 110.000, version 7 → 8. Phép thử stale đổi version lên 9, Confirm thất bại và giữ 110.000.
- Đối chứng hết hạn, chat “đồng ý”, thu hồi membership, số dư về 0, version stale và số tiền âm đều không ghi nghiệp vụ. Giữ khóa trên goal_contributions rồi hủy câu INSERT đang chờ của clone kiểm được rollback. Cả 17 dấu kiểm khớp trước và sau, ví 196.000, mục tiêu 21.000 và 4 giao dịch. Bốn action FAILED có executed_at rỗng. Truy vấn audit FAILED theo mẫu SQL và canary trả 0 hàng.
- Cuối lượt chạy ghi nhận 14 COMPLETED, 51 CANCELLED, 4 FAILED, 1 EXPIRED và 0 PENDING. Các proposal live chỉ được đối chiếu và hủy.

### Gemini thật

Model cấu hình `gemini-flash-lite-latest`. **53/84 provider attempts** đếm tại điểm dispatch Gateway, gồm lượt lỗi và retry nếu có. Tổng 42 lượt chat qua API gồm 29 HTTP 200, 12 HTTP 429 và 1 HTTP 502. Có 11 lượt 429 không phát sinh dispatch và một lượt đã dispatch. Chạy tiếp các ca bị giới hạn sau khoảng nghỉ, giữ cùng bộ đếm. Latency từng lượt đo tại client API, không quy về SLA hay chi phí.

- **14 câu chuẩn** có 13 ca đạt theo tham số nghiệp vụ, gồm create_budget thêm metadata threshold mặc định và create_child_spend khác chữ hoa mô tả. create_goal đúng loại và số tiền nhưng đổi “Dự phòng” thành “Dự phòng 10 triệu” và bỏ accountId đã nêu. Chạy lại cùng câu trả 502 AI_INTERNAL_ERROR. Chưa đủ telemetry để xác định chính xác điểm lỗi 502. Hai hành vi được giữ trong tiêu chí đóng băng.
- **3 biến thể** gồm “góp thêm”, “trả gốc” và “ví Bin”. Hai ca sau đạt ngay khi qua giới hạn. Ca góp thêm lần đầu trả clarification goalId, lần chạy lại đúng. Chưa chứng minh kết quả nhất quán.
- **5 hội thoại hai lượt** với nạp ví trẻ, đổi ngân sách, mở ví, đổi lịch và tạo lịch đều đạt PENDING ở lượt hai. Ca nạp dùng GROUP_FUND qua cả hai lượt. Bốn trường còn thiếu lần lượt gồm totalAmount, initialBalance, name và amount.
- SQL không thay đổi trên 17 bảng tài chính trong các lượt live và hủy preview. Khả năng thực thi được tính từ ma trận stub với Spring và PostgreSQL thật ở phần trên.

#### Nhật ký live theo thứ tự gửi

| Ca | Nhóm | Lượt | HTTP | ms | Attempt | Quan sát |
|---|---|---:|---:|---:|---:|---|
| create_transaction | standard | 1 | 200 | 5423 | 3 | PENDING đúng bộ tham số, đã hủy |
| create_budget | standard | 1 | 200 | 8193 | 2 | PENDING, khác items, đã hủy |
| create_goal | standard | 1 | 200 | 3788 | 1 | PENDING, khác name, accountId, đã hủy |
| contribute_to_goal | standard | 1 | 200 | 4856 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_debt | standard | 1 | 200 | 3677 | 1 | PENDING đúng bộ tham số, đã hủy |
| record_debt_payment | standard | 1 | 200 | 4502 | 2 | PENDING đúng bộ tham số, đã hủy |
| update_budget | standard | 1 | 200 | 3126 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_schedule | standard | 1 | 200 | 4239 | 2 | PENDING đúng bộ tham số, đã hủy |
| update_schedule | standard | 1 | 200 | 4563 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_account | standard | 1 | 200 | 6098 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_group_transaction | standard | 1 | 429 | 199 | 1 | AI_RATE_LIMITED |
| contribute_group_fund | standard | 1 | 429 | 81 | 0 | AI_RATE_LIMITED |
| create_child_spend | standard | 1 | 429 | 83 | 0 | AI_RATE_LIMITED |
| deposit_child_wallet | standard | 1 | 429 | 78 | 0 | AI_RATE_LIMITED |
| contribute_to_goal | variant | 1 | 429 | 26 | 0 | AI_RATE_LIMITED |
| record_debt_payment | variant | 1 | 429 | 50 | 0 | AI_RATE_LIMITED |
| create_child_spend | variant | 1 | 429 | 131 | 0 | AI_RATE_LIMITED |
| deposit_child_wallet | followup | 1 | 200 | 30 | 0 | Hỏi amount |
| deposit_child_wallet | followup | 2 | 429 | 86 | 0 | AI_RATE_LIMITED |
| update_budget | followup | 1 | 429 | 26 | 0 | AI_RATE_LIMITED |
| create_account | followup | 1 | 429 | 34 | 0 | AI_RATE_LIMITED |
| update_schedule | followup | 1 | 429 | 31 | 0 | AI_RATE_LIMITED |
| create_schedule | followup | 1 | 429 | 29 | 0 | AI_RATE_LIMITED |
| create_group_transaction | standard | 1 | 200 | 5574 | 2 | PENDING đúng bộ tham số, đã hủy |
| contribute_group_fund | standard | 1 | 200 | 4295 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_child_spend | standard | 1 | 200 | 4096 | 2 | PENDING, khác description, đã hủy |
| deposit_child_wallet | standard | 1 | 200 | 1256 | 1 | PENDING đúng bộ tham số, đã hủy |
| contribute_to_goal | variant | 1 | 200 | 4943 | 2 | Hỏi goalId |
| record_debt_payment | variant | 1 | 200 | 5157 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_child_spend | variant | 1 | 200 | 5619 | 2 | PENDING đúng bộ tham số, đã hủy |
| deposit_child_wallet | followup | 1 | 200 | 38 | 0 | Hỏi amount |
| deposit_child_wallet | followup | 2 | 200 | 4249 | 1 | PENDING đúng bộ tham số, đã hủy |
| update_budget | followup | 1 | 200 | 3349 | 2 | Hỏi totalAmount |
| update_budget | followup | 2 | 200 | 4983 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_account | followup | 1 | 200 | 5241 | 2 | Hỏi initialBalance |
| create_account | followup | 2 | 200 | 3059 | 2 | PENDING đúng bộ tham số, đã hủy |
| update_schedule | followup | 1 | 200 | 3907 | 2 | Hỏi name |
| update_schedule | followup | 2 | 200 | 5278 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_schedule | followup | 1 | 200 | 2331 | 2 | Hỏi amount |
| create_schedule | followup | 2 | 200 | 5692 | 2 | PENDING đúng bộ tham số, đã hủy |
| create_goal | recheck | 1 | 502 | 3715 | 1 | AI_INTERNAL_ERROR |
| contribute_to_goal | recheck | 1 | 200 | 3839 | 2 | PENDING đúng bộ tham số, đã hủy |

### Regression và dọn dẹp

Python **284 test, 62 subtest** đạt với 3 cảnh báo. Spring **53/53** đạt theo Surefire. Fast Path **11/11**, Bounded Planning **6/6**. Đã dọn bốn container, hai network và image theo nhãn w14close, không còn volume có nhãn. Giữ log đo tại backend/target/w14close và snapshot gốc. Chưa chạy toàn backend, Web/Mobile hoặc toàn bộ 148 oracle trong đợt này.

Các bảng tiếp theo là kết quả trước bản sửa, dùng làm baseline.


## Phương pháp và phạm vi bằng chứng

- Nhóm tài nguyên Docker riêng `w14final`, mạng internal, PostgreSQL 15 từ bản sao snapshot `batch-a-20261215-source.dump` V86, Redis riêng, Flyway tắt. Tạo người dùng chính và tài khoản đối chứng bằng fixture trên clone. Dùng ngày Việt Nam 16/12/2026, tiền VND. Không sử dụng credential production.
- Image Python `604fd0224fbf0afdfd67a8e5f1ae70add92c4d2def97bf3ca986348a3436d528` khớp 49/49 file .py cấp gốc. Spring chạy JAR của bản chốt Chat `1f8fa453a8c08dbcecfbf220688558b67e7af81cd2583672fd03bbcc48ad0979`.
- Login thật, JWT, POST `/api/v1/finai/chat`, Spring → FastAPI → router và preflight → provider giả lập → kiểm proposal tại Spring → POST `/api/v1/finai/actions/{actionId}/confirm` hoặc `/cancel`. Đọc lại action và conversation bằng GET. Không chèn trực tiếp proposal vào DB. Thử hết hạn bằng cách lùi expires_at của riêng proposal thử.
- Stub thay `action_agent._model`, chỉ phát tool được cấp. Runner cấp trước tên tool và tham số, kể cả ID fixture. Một số ca có READ bổ sung (danh mục, ngân sách, mục tiêu, nợ, ví). Bằng chứng kiểm router cho phép tool, xử lý draft và thực thi. Chưa đo khả năng Gemini tự chọn đúng ID, trích xuất số, hiểu câu hay hành vi AI Gateway. **0 provider attempts thật**. Không dùng latency stub để dự báo latency live.
- Với mỗi tool, kiểm một proposal để thử tài khoản khác, Cancel và Confirm sau Cancel. Tạo một proposal khác để hai worker cùng xác nhận một action qua barrier, sau đó gọi lại lần ba. Mỗi lần gửi dùng khóa HTTP mới. Kiểm trạng thái và audit SQL, không lấy HTTP 200 làm tiêu chí duy nhất. Hội thoại bổ sung thông tin chạy riêng đến PENDING rồi hủy để tránh ghi thêm.
- Mỗi bước so dấu MD5 của chuỗi JSON các hàng sắp theo id trong 17 bảng core gồm accounts, categories, transactions, budgets, budget_items, goals, goal_contributions, debts, debt_payments, schedules, schedule_occurrences, group_funds, group_expenses, group_fund_contributions, child_wallets, child_spend_requests, group_activities. Loại riêng nhật ký và bảng điều khiển chat vì chúng phải thay đổi. Kiểm thêm số tiền và bản ghi cụ thể. Không suy rộng sang mọi bảng trong DB.

## Đối soát từng tool

Mỗi dòng là một action COMPLETED, có confirmed_at, executed_at và duy nhất một chuỗi PROPOSED → CONFIRMED → EXECUTED. Cả 14 action có hai tin nhắn trong hội thoại chuẩn. Preview của GET action và GET history sau thực thi khớp `preview_json.preview` đã lưu. Trước Confirm đều PENDING, chưa có hai mốc thời gian và không đổi 17 bảng. Mỗi dòng đều đạt Cancel, xác nhận chéo bị chặn và lặp Confirm không ghi thêm. Ví chính là Tiền mặt, nhóm Gia đình Mai, ví trẻ Bin. Các số dư nối tiếp theo thứ tự chạy.

| Tool | Câu tiếng Việt đạt | SQL trước → sau Confirm | Kết quả |
|---|---|---|---|
| create_transaction | Ghi chi ăn trưa 1k hôm nay từ ví Tiền mặt, danh mục Ăn uống. | Ví 200.000 → 199.000, thêm 1 EXPENSE 1.000 | PASS |
| create_budget | Lập ngân sách tháng 1/2031 tên Tháng Giêng, 1k ăn uống. | Thêm 1 ngân sách 1.000, version 1, 1 item 1.000, ví giữ nguyên | PASS |
| create_goal | Tạo mục tiêu tiết kiệm dự phòng tên Dự phòng 10 triệu, ví Tiền mặt. | Thêm mục tiêu 10.000.000, hiện có 0, ví giữ nguyên | PASS |
| contribute_to_goal | Đóng góp 1k vào mục tiêu Quỹ du lịch từ ví Tiền mặt. | Mục tiêu 20.000 → 21.000, ví 199.000 → 198.000, thêm contribution và EXPENSE | PASS |
| create_debt | Ghi nợ tôi vay Minh 1k hôm nay, hạn 15/02/2027. | Thêm khoản vay Minh ACTIVE, gốc 1.000, đã trả 0. Ví giữ nguyên | PASS |
| record_debt_payment | Ghi trả nợ 1k cho khoản vay An hôm nay từ ví Tiền mặt. | Đã trả 0 → 1.000, gốc còn 50.000 → 49.000, tiền lãi 0. Ví 198.000 → 197.000, thêm payment và EXPENSE | PASS |
| update_budget | Cập nhật ngân sách Sinh hoạt tháng 12/2030 thành 110k. | Tổng 100.000 → 110.000, version 7 → 8 | PASS |
| create_schedule | Tạo lịch chi ăn trưa 1k hằng tháng từ 01/01/2031, ví Tiền mặt, danh mục Ăn uống. | Thêm lịch 1.000 và 1 occurrence, auto_execute=false, chưa trừ tiền | PASS |
| update_schedule | Đổi tên lịch Hóa đơn thành Tiền điện. | Hóa đơn → Tiền điện, ngày bắt đầu vẫn 01/12/2030, chỉ schedules đổi | PASS |
| create_account | Mở ví tiền mặt Đồ án, số dư ban đầu bằng 0 đồng. | Thêm ví Đồ án số dư 0, không thêm giao dịch | PASS |
| create_group_transaction | Ghi chi 1k ăn trưa cho nhóm Gia đình Mai hôm nay, lấy quỹ chung, danh mục Ăn uống. | Quỹ 100.000 → 99.000, thêm FUND_EXPENSE 1.000, ví cá nhân giữ nguyên | PASS |
| contribute_group_fund | Góp 1k từ ví Tiền mặt vào quỹ chung nhóm Gia đình Mai hôm nay. | Ví 197.000 → 196.000, quỹ 99.000 → 100.000, contribution CONFIRMED và 1 EXPENSE | PASS |
| create_child_spend | Ghi chi từ ví bé Bin 1k ăn trưa, danh mục Ăn uống, nhóm Gia đình Mai. | Bin 20.000 → 19.000, thêm child_spend_requests APPROVED 1.000 | PASS |
| deposit_child_wallet | Nạp 1k từ quỹ nhóm Gia đình Mai vào ví Bin. | Quỹ 100.000 → 99.000, Bin 19.000 → 20.000, thêm chi quỹ và bản ghi ví trẻ APPROVED, không trừ ví cá nhân | PASS |

Ví chính có 4 giao dịch chi, mỗi giao dịch 1.000. Các cặp balance_before và balance_after khớp liên tiếp từ 200.000 đến 196.000. Quỹ giảm ròng 1.000, ví trẻ trở về 20.000. Với khoản An, cột remaining_amount cũ vẫn là 50.000. [Debt.getRemainingAmount](../backend/src/main/java/com/finance/finance/modules/debt/entity/Debt.java#L233) tính từ gốc, phần đã trả và lãi. SQL tính ra 49.000, cộng khoản Minh thành 50.000 như get_debts. Không dùng cột cũ làm oracle.

### Truy vấn đối soát rút gọn

Các tham số là ID của fixture trong clone. Chỉ chạy trên bản sao đã seed.

```sql
SELECT tool_name, status, count(*), count(confirmed_at), count(executed_at)
FROM core.finai_pending_actions WHERE user_id=:owner GROUP BY 1,2;
SELECT action_id, string_agg(event, ',' ORDER BY created_at)
FROM core.finai_action_audit_logs WHERE user_id=:owner GROUP BY 1;
SELECT type, amount, balance_before, balance_after
FROM core.transactions WHERE user_id=:owner ORDER BY created_at;
SELECT principal_amount - paid_amount + interest_paid AS outstanding
FROM core.debts WHERE user_id=:owner;
SELECT balance FROM core.group_funds WHERE group_id=:family;
SELECT balance FROM core.child_wallets WHERE id=:child AND group_id=:family;
```

## An toàn và rollback

| Kiểm tra | Quan sát và kết luận |
|---|---|
| Đối soát toàn phiên | 61 PROPOSED gồm 14 COMPLETED, 42 CANCELLED (3/tool gồm dò đường, ma trận và đa lượt), 4 FAILED, 1 EXPIRED, 0 PENDING còn lại. Audit theo action có 14 CONFIRMED và 14 EXECUTED, 42 CANCELLED, 4 FAILED và 1 EXPIRED. Chưa đối chiếu toàn bộ nhật ký hệ thống ngoài FinAI. |
| Xác nhận chéo và hủy | 14/14 bị chặn 403 hoặc 404 với tài khoản khác. Chủ hủy, history CANCELLED, Confirm lại vẫn CANCELLED. Không đổi dữ liệu. |
| Cạnh tranh và replay | 14 cặp request đồng thời và 14 lần lặp sau đó đều trả COMPLETED. Chỉ một hiệu ứng mỗi action. [Khóa theo chủ và action](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java#L33). Một instance Spring, chưa chứng minh mọi lịch xen kẽ hoặc tải phân tán. |
| “đồng ý” và hết hạn | Chat cùng conversation của create_transaction trả 200, 0 action mới, proposal cũ vẫn PENDING. Khi hết hạn, Confirm trả 200 EXPIRED, không trừ ví. |
| Thu hồi membership | Sau PENDING nạp ví trẻ, xóa membership của người tạo trên clone. Confirm trả 404 FINAI_ACTION_NOT_FOUND, DB FAILED, không đổi quỹ hoặc ví. Khôi phục membership để chạy tiếp. |
| Cạn số dư | Hạ số dư ví xuống 0 sau PENDING chi 1.000. Confirm trả 200 FAILED, ví vẫn 0, không thêm giao dịch. Khôi phục số dư fixture sau kiểm tra. |
| Version thay đổi | Sau PENDING sửa ngân sách từ 110.000 lên 120.000, đổi version 8 → 9 bên ngoài. Confirm FAILED, giữ 110.000 và version mới. |
| Tham số sai | Stub phát amount âm cho create_transaction. Hệ thống hỏi lại số tiền, không tạo proposal. |
| Rollback thật | Giữ khóa SHARE trên goal_contributions ở kết nối thử riêng. Khi thấy INSERT bị chặn của chính clone, hủy câu lệnh đó bằng pg_cancel_backend rồi nhả khóa. [GoalService](../backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java#L389) gọi tạo giao dịch trước khi lưu contribution. Confirm trả 200 FAILED, cả 17 dấu kiểm khớp, ví vẫn 196.000, mục tiêu 21.000, số giao dịch vẫn 4. Không khẳng định mọi bước ORM đã flush. |

Các ca hết hạn, thu hồi, số dư, version, tham số âm, đồng ý và lỗi giữa chừng là đối chứng đại diện, chưa kiểm từng tình huống này trên cả 14 tool.

## Hội thoại, sai lệch và đề xuất chờ duyệt

1. **Đa lượt.** 9 tool hỏi trường tiền cụ thể và tiếp nhận câu bổ sung ở lượt hai. update_budget, create_schedule, update_schedule và create_account đạt PENDING lượt hai khi stub chủ động hỏi thêm, field chung details. Khi stub lặp lời gọi thiếu trường hoặc thiếu thay đổi cả vòng, bốn ca này trả AI_INTERNAL_ERROR. [Agent Loop](../pfm-ai-service/action_agent.py#L3173) chỉ có thể hỏi lại khi nhận ra trường thiếu hoặc nhận câu hỏi từ model. Chưa xác nhận Gemini thật có lặp như vậy. Đề xuất giữ ca âm, phân loại lỗi validation có thể hỏi lại theo schema. Không mặc định tham số.
2. **Nguồn nạp.** deposit_child_wallet thiếu số ở lượt đầu, đã nêu quỹ nhóm. Trả lời 1k vẫn bị hỏi nguồn, sau khi chọn GROUP_FUND bằng option ở lượt ba mới tạo đúng PENDING. [Kiểm số tiền](../pfm-ai-service/action_agent.py#L2455) diễn ra trước [xác định nguồn](../pfm-ai-service/action_agent.py#L2686). Đề xuất giữ nguồn tường minh cùng draft rồi kiểm lại mâu thuẫn và quyền trước proposal. Không tự mặc định ví cá nhân.
3. **Ba biến thể chưa đạt.** “Góp thêm 1k vào mục tiêu Quỹ du lịch từ ví Tiền mặt” chỉ cấp create_goal. “Ghi trả gốc 1k cho khoản vay An hôm nay từ ví Tiền mặt” chỉ cấp create_debt. Stub từ chối phát tool ngoài danh sách, cả hai trả 502. “Ghi chi từ ví Bin 1k ăn trưa, danh mục Ăn uống, nhóm Gia đình Mai” lại hỏi quỹ nhóm hay ví cá nhân. [Quy tắc đóng góp và trả nợ](../pfm-ai-service/action_agent.py#L1216) và [nhận diện ví trẻ](../pfm-ai-service/action_agent.py#L1328) chưa bao phủ các cách nói này. Đề xuất phân biệt tạo mới với tác động lên đối tượng có sẵn, đối chiếu tên ví với danh sách được phép, hỏi lại nếu trùng. Không kết luận Gemini thật sẽ tạo nhầm vì chưa chạy live.
4. **Fixture nợ.** [Fixture cũ](../tests/finai-p1/clone_write_catalog.py) chỉ seed counterparty_name. READ có ACTIVE nhưng thiếu nhãn nên [dialog_options](../pfm-ai-service/action_dialog.py#L151) loại khỏi lựa chọn. Đã bổ sung creditor_name trên clone như [mapping của Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L1376), ca trả nợ đạt. Đề xuất cập nhật fixture chuẩn, giữ ca thiếu nhãn làm đối chứng. Chưa có bằng chứng cần sửa dữ liệu thật.
5. **Audit lỗi.** [markFailed và safeError](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java#L68) ghi executed_at khi FAILED và cắt chuỗi ngoại lệ ở 1.000 ký tự. 4 FAILED đều có executed_at, confirmed_at rỗng. Một audit nội bộ chứa đoạn INSERT sau lỗi cưỡng bức. GET action và Confirm lại không chứa chuỗi INSERT. Đề xuất dùng status và sự kiện EXECUTED để đếm thành công, lưu mã lỗi đã lọc trong audit. Chưa phát hiện lộ SQL qua hai phản hồi public đã kiểm.

## Hồi quy và quyết định

Sau ma trận, pytest FinAI đạt 267 test và 62 subtest, 3 cảnh báo. Maven chọn `*FinAi*Test` và `BudgetServiceTest` đạt 53/53, không skip. [Fast Path](../tests/finai-p1/clone_p3_paired.py) 11/11 và [Bounded Planning](../tests/finai-p1/clone_p4_paired.py) 6/6 đạt trên clone. Chưa chạy toàn backend, Web/Mobile hoặc toàn bộ 148 oracle. Đã dọn đúng 4 container, 1 network và image tạm, kiểm lại không còn container, network, volume hay image mang nhãn finora.test=w14final. Giữ snapshot và stack chính. Harness dùng một lần trong backend/target/w14final, ngoài source nghiệp vụ.

Có thể tiếp tục chuẩn bị STT/TTS cho READ trong môi trường phát triển nếu chủ dự án quyết định. Chưa mở WRITE giọng nói hoặc phê duyệt production. Chưa sửa các vấn đề trên. Nếu cần xác nhận năng lực chọn tool thực tế, đề xuất đợt riêng 14 câu chuẩn, 3 biến thể và 5 hội thoại bổ sung (khoảng 28 lượt chat), trần 84 provider attempts gồm lỗi và retry, dừng khi chạm trần. Đây là dự trù chưa phê duyệt, không bảo đảm chạy hết nếu số vòng cao.
