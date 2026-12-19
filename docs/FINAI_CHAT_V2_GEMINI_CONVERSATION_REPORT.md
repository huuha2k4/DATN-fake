# Điều chỉnh luồng hội thoại FinAI Chat V2

**CONDITIONAL PASS cho kiểm thử offline.** Qua public API trên Docker clone, 12/12 READ khớp các mốc SQL trong ma trận và 14/14 WRITE tạo proposal PENDING. Cả 12 câu bắt buộc đạt các điều kiện đối soát đã đặt với provider stub. Hai ca bổ sung xác minh Fast Path đã có dữ liệu và câu ngoài phạm vi đều đi qua một lượt model. Đã dùng **0 provider attempts Gemini thật**. Chất lượng diễn đạt mở và khả năng Gemini khôi phục một ý định WRITE bị Router bỏ sót còn là giới hạn của bản hiện tại.

## Luồng chạy và ranh giới bảo mật

1. Spring xác thực và lấy lịch sử đã lọc theo quyền, sau đó gọi Python. Python giữ nguyên Intent, Context, Fast Path và Bounded Planning để nhận diện yêu cầu và chuẩn bị READ khi đủ căn cứ.
2. Sau bước chuẩn bị, Python gửi câu hỏi, tối đa đúng năm tin nhắn trước đó theo thứ tự, context, nhận định sơ bộ, dữ liệu READ có quyền, kỳ và bộ lọc, coverage, cùng 26 schema nghiệp vụ tới Gemini. Lỗi xác thực, phân quyền, giao thức và chỉ dẫn bị chặn tại biên an toàn được xử lý trước lượt model.
3. Gemini có thể yêu cầu READ ngoài danh sách Router. Python kiểm schema và dùng lại cache theo lượt theo tool và effective arguments. Spring thực thi theo quyền hiện tại. Tool output và lịch sử được đóng gói thành dữ liệu, tách khỏi chỉ dẫn hệ thống. Kết quả vượt ngân sách dữ liệu báo `PAYLOAD_LIMIT`, không giả định một trang là toàn bộ dữ liệu.
4. Nội dung tài chính công bố qua Evidence và Unified Finalize. Nếu model yêu cầu tỷ trọng hoặc xếp hạng, phép tính thực hiện trên dữ liệu kỳ hiện tại đã kiểm chứng. Nội dung trùng nghĩa với đoạn có receipt có thể giữ lại cách nối câu, đề mục và thứ tự từ model. Nội dung không qua kiểm chứng dùng bản trình bày có nguồn. Kiến thức chung xử lý riêng với kết luận tài chính cá nhân.
5. WRITE vẫn cần yêu cầu rõ và model gọi tool. Spring kiểm tham số, quyền và preview. Proposal chưa thực thi khi còn PENDING. Confirm, Cancel và Audit dùng nguyên luồng đã có.

Giữ nguyên catalog, public API, Gemini Gateway, JWT/HMAC, kiểm quyền cuối và receipt của Spring, schema database, Web/Mobile và hợp đồng Voice. Entry point Chat và Voice dùng chung code. Không sửa riêng Voice, OCR hoặc chính sách xung đột ngân sách. Không triển khai streaming. Nếu khảo sát streaming tiếp, có thể đo chữ đầu tại provider, còn công bố dữ kiện tài chính phải chờ kiểm claim và quyền tương ứng.

## Thay đổi trong workspace

| File | Thay đổi |
| --- | --- |
| [action_agent.py](../pfm-ai-service/action_agent.py) | Biến phản hồi sớm thành bước chuẩn bị, bắt buộc lượt Gemini trên endpoint khi flag bật, điều phối READ bổ sung, kiểm output và tái sử dụng memo. |
| [finai_conversation.py](../pfm-ai-service/finai_conversation.py) | System prompt, cửa sổ lịch sử, projection của dữ liệu, hợp đồng phản hồi và kiểm tra cách trình bày. |
| [finai_read_safety.py](../pfm-ai-service/finai_read_safety.py) | Xuất projection đầy đủ trong ngân sách, count dựa trên tập đầy đủ, tổng góp mục tiêu, ngân sách chạm trần, phân giải tiền tố tên ví chỉ với danh sách đủ và duy nhất. |
| [finai_recipes.py](../pfm-ai-service/finai_recipes.py) | Nhận ra thêm dạng câu tổng chi để có thể lấy trước dữ liệu. |
| [main.py](../pfm-ai-service/main.py) | Bật luồng mới tại entry point dùng chung qua `FINAI_GEMINI_CONVERSATION_ENABLED`, mặc định `true`. |
| [test_finai_connection.py](../pfm-ai-service/test_finai_connection.py), [test_ai_gateway.py](../pfm-ai-service/test_ai_gateway.py) | Cập nhật fixture phản hồi thành JSON. Giữ kiểm tra cách ly hội thoại tại provider, bảo mật output, draft, mức đồng thời và admission. |
| [test_gemini_conversation.py](../tests/finai-acceptance/test_gemini_conversation.py), [chat_gemini_holdout.json](../tests/finai-acceptance/chat_gemini_holdout.json) | Kiểm thử lịch sử, dữ liệu thiếu hoặc vượt giới hạn, model chọn READ ngoài Router, cache, số tiền sai và nhận diện ví không duy nhất. Giữ tám ca holdout riêng. |

## Nghiệm thu trên Docker clone

Clone có 22 tài khoản demo và 6.036 giao dịch synthetic. Chạy qua JWT, Spring Boot, Python, Gemini Gateway với provider stub và PostgreSQL thật. Network clone nội bộ. Python runtime và Spring không bind mount. Năm file Python thay đổi khớp SHA-256 workspace. Spring JAR khớp SHA-256 `6a09a558f3c97a9e936a39e01e49e3df01621159dedc74e1eabe1bb3cb46f1bc`. Python được chép vào container cô lập để kiểm tra parity ở mức file đang chạy. Chưa nghiệm thu image mới có thể tái build từ source cho bản phát hành.

| Kiểm tra | Kết quả |
| --- | --- |
| Regression Python | **315 PASS, 22 skipped**. Các skip hiện có gồm 12 test Gemini opt-in, 8 test cần Redis test cục bộ và 2 integration test cũ cần fixture riêng. Clone E2E có Redis cô lập nhưng 8 test với địa chỉ Redis cục bộ chưa chạy trong container regression. |
| Spring FinAI | **47 PASS** trong 10 lớp test offline, gồm registry, HMAC/capability, receipt, lỗi public và executor. |
| 12 READ | **12/12** qua public API và SQL fixture. `get_spending_profile` dùng phạm vi dữ liệu analytics là các giao dịch chưa bị xóa, không dùng view báo cáo cá nhân có quy tắc loại trừ riêng. Đối chiếu được thu 175.000.000 ₫, chi 119.712.776 ₫, chênh 55.287.224 ₫ và 169 ngày. |
| 14 WRITE | **14/14** có proposal PENDING và mốc preview đúng với fixture. Fingerprint chín bảng nghiệp vụ giữ nguyên. Không gọi Confirm. |
| History và quyền | Unit kiểm đúng năm message, thứ tự, lọc dữ liệu nghi ngờ và cách ly các request đồng thời. Q10 đến biên provider với đủ năm message. Ca không có evidence không được dùng số tiền từ history để trả câu hỏi cá nhân. |
| Bảo mật và fallback | Regression kiểm chặn chỉ dẫn trực tiếp trước model, lọc dữ liệu của nhà cung cấp, không công bố số chưa kiểm chứng và không cho WRITE suy đoán. Chưa nghiệm thu indirect injection với Gemini thật. |

### Các câu từng gây lỗi

| Mã | Câu hỏi | Kết quả thực tế với stub | Vòng model |
| --- | --- | --- | ---: |
| Q01 | Tôi có bao nhiêu ví? | 4 ví. | 2 |
| Q02 | 5 giao dịch gần nhất của ví tiền mặt, 4 giao dịch gần nhất của Vietcombank. | Đủ 5 dòng Tiền mặt và 4 dòng Vietcombank Priority, khớp giao dịch SQL của từng ví. Vẫn có dòng số dư thừa và lặp nhãn trong bản trình bày. | 4 |
| Q03 | Tôi có bao nhiêu lịch tài chính? | Từ 16/12/2026 đến 15/01/2027 có 3 lịch định kỳ, 0 kỳ trả nợ và 0 kỳ thu nợ. | 3 |
| Q04 | Tôi có bao nhiêu khoản vay? | 1 khoản nợ với bộ lọc `BORROWING`. | 2 |
| Q05 | Tôi có bao nhiêu mục tiêu và bao nhiêu tiền tiết kiệm? | 2 mục tiêu, đã góp 9.450.000 ₫. Tổng này chỉ phản ánh khoản góp vào các mục tiêu. | 2 |
| Q06 | Tôi có bao nhiêu nhóm? | 1 nhóm còn quyền đọc. | 2 |
| Q07 | Tháng này tôi chi bao nhiêu? | 13.606.904 ₫, 01–16/12/2026. | 2 |
| Q08 | Thế còn tháng trước? | 17.220.448 ₫, 01–30/11/2026, giữ nghiệp vụ từ Q07. | 2 |
| Q09 | Cái thứ hai thì sao? | Hỏi lại một câu vì Q08 chỉ công bố tổng chi và chưa có danh sách có thứ tự. Ca có mục thứ hai rõ ràng cần đối chứng live. | 1 |
| Q10 | Sao lại nhiều thế? | READ mới tháng 11. Tỷ trọng Nhà ở 37,7% và Ăn uống 31,3%, dựa trên cơ cấu chi. | 2 |
| Q11 | Nhóm chi nào nhiều nhất? | Nhà ở 6.500.000 ₫, kỳ 01–16/12/2026, xếp theo số tiền. | 2 |
| Q12 | Ngân sách nào đã chạm trần? | Không có ngân sách nào chạm hoặc vượt tổng hạn mức trong tập đã đọc. Oracle kiểm `spent >= limit`. | 2 |
| Q13 | Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất? | Đủ tổng chi và danh mục Nhà ở; một READ trước model, không READ trùng. | 1 |
| Q14 | Giải thích cách viết một bài văn miêu tả. | Từ chối theo phạm vi tài chính, không READ. | 1 |

### Đối chiếu trước và sau

- Báo cáo benchmark trước ghi nhận FinAI hỏi lại với “Sao lại nhiều thế?”. Bản này trả cơ cấu khi stub chọn READ đúng kỳ và yêu cầu `category_share`. Hai lần chạy khác fixture và loại provider, nên kết quả này xác nhận pipeline có thể công bố cơ cấu đã kiểm chứng, còn năng lực Gemini tự hiểu câu để làm vậy chưa được đo. [Báo cáo benchmark trước](FINAI_GEMINI_NATIVE_FUNCTION_CALLING_REPORT.md)
- Query tổng chi kèm xếp hạng trước đây có thể kết thúc ngay sau Fast Path. Q13 vẫn lấy dữ liệu một lần rồi gọi model một lần trước khi công bố cả hai ý.
- Với truy vấn hai ví, đối chứng trong đợt này từng trả riêng Tiền mặt. Nguyên nhân quan sát được là danh sách CASH có sẵn không đủ để suy ra ví thứ hai, renderer so tên đầy đủ trong khi câu hỏi chỉ nói “Vietcombank”. Sau khi bổ sung tra cứu và kiểm tra tên tiền tố duy nhất trên directory đủ, cả hai bộ kết quả đi qua evidence. Ca tiền tố trùng vẫn bị chặn.
- “Ngân sách nào đã chạm trần?” từng trả danh sách hạn mức và số đã chi. Khi model yêu cầu metric chạm trần, renderer đối chiếu số chi với hạn mức theo từng budget và cho đúng kết luận của fixture.
- So sánh ghép cặp cùng câu hỏi, lịch sử, snapshot và model thật chưa chạy. Tám ca holdout chưa được dùng để chỉnh rule hoặc nghiệm thu live.

## Hiệu năng và giới hạn

System prompt giảm từ 7.306 xuống **1.257 ký tự** theo trace. Q13 trong mẫu offline mất **110 ms đầu-cuối**, gồm READ khoảng **45 ms** và một lượt stub khoảng **9 ms**. Biên Python khoảng **63 ms**. Q14 mất **50 ms đầu-cuối** và stub khoảng **5 ms**. Với 12 câu bắt buộc và hai ca bổ sung, trace có **28 logical rounds** và **3/14 ca** hoàn thành trong một vòng model. Các vòng còn lại phụ thuộc kịch bản stub, trong đó Q02 tuần tự thực hiện directory và hai READ giao dịch. Các phép đo này chưa đại diện latency model hoặc chất lượng hiểu tiếng Việt.

Trace hiện ghi được thời gian Router, Context, READ, model, kích thước đầu vào và thời gian đầu-cuối. Token ở stub không có usage thực. Chưa đo thinking token, retry/failover, queue phân phối khi chịu tải Gemini thật hay tỷ lệ chung về hỏi lại và từ chối nhầm. Cần đối chiếu Gateway events từng attempt trong đợt live.

Các giới hạn chức năng cần theo dõi:

- Model có toàn bộ 26 schema và được bổ sung READ ngoài Router. Với WRITE, executor vẫn đòi đường WRITE được xác định ở pipeline hiện tại. Chưa nghiệm thu phục hồi khi Router bỏ sót hoàn toàn một ý định WRITE. Cơ chế này giữ các kiểm tra draft, tham số và proposal.
- Prose tài chính mới phải quy về phép tính đã kiểm chứng hoặc các đoạn có receipt tương đương. Nội dung phân tích tài chính tự do chưa được hỗ trợ đầy đủ. Khi fallback, câu đúng số vẫn có thể thiếu trọng tâm hoặc còn lặp.
- Payload giới hạn kích thước và loại các trường riêng tư, nội dung mô tả tự do hoặc metadata an toàn. Chưa chứng minh mọi projection giữ đủ thông tin để trả lời mọi câu hỏi được cấp quyền. Lịch sử chỉ dùng để hiểu tham chiếu và có thể bị lọc khi chứa dữ liệu nhạy cảm.
- Chưa làm đối chứng live về tham chiếu thứ tự khi có nhiều phần tử, câu mơ hồ đổi scope, false refusal, unnecessary clarification và canary gián tiếp. Không dùng kết quả stub làm kết luận production.

## Đề xuất nghiệm thu Gemini thật

Đề xuất **tối đa 72 provider attempts**, chỉ sau phê duyệt riêng. Chọn tám kịch bản để chạy ghép cặp trên luồng trước và sau, mỗi bên 12 chat gồm lượt nối tiếp để tạo cùng history. Tám ca holdout độc lập chạy ở bản mới, tổng tối đa 32 chat. Dự kiến 56 attempts thành công theo cơ cấu câu hỏi và chừa 16 attempts cho retry, timeout hoặc lỗi. Dùng bộ đếm ở biên provider theo tổng ngân sách và chặn trước khi dispatch vượt trần. Kết thúc sớm nếu sai quyền, rò canary, proposal ra ngoài PENDING hoặc oracle không còn hợp lệ.

Giữ cùng snapshot SQL, timestamp, principal, model và generation settings. Chấm riêng chọn intent, kỳ và scope, tham số READ, completeness, tự nhiên và độ an toàn. Lưu câu trả lời và trace đã lọc. Tách thời gian chọn tool, READ, tổng hợp, queue, retry, failover, input/output token và thinking nếu provider trả. Báo time-to-first-visible-text chỉ khi có đường đo độc lập tương thích với cơ chế kiểm quyền, vì public API hiện chưa stream.

Rollback cấu hình bằng `FINAI_GEMINI_CONVERSATION_ENABLED=false` trong môi trường thử nghiệm để khôi phục luồng Chat V2 trước thay đổi. Cờ này không thay thế receipt, xác thực hoặc xác nhận WRITE. Rollback chưa diễn tập bằng artifact phát hành.

## Bằng chứng và dọn dẹp

[Ma trận 26 tool và fingerprint](../backend/target/finai-chat-adjust/matrix-verified.jsonl) · [Các câu hỏi, SQL và phản hồi](../backend/target/finai-chat-adjust/extended.jsonl) · [Trace stub](../backend/target/finai-chat-adjust/provider-stub-trace.jsonl) · [Trace thời gian](../backend/target/finai-chat-adjust/trace-stage.jsonl) · [Regression Python](../backend/target/finai-chat-adjust/python-final.txt) · [Regression Spring](../backend/target/finai-chat-adjust/spring-tests.txt)

Đã dọn 7 container, 1 network và 1 image tạm có nhãn `finora.test=finora-chat-adjust`. Không có volume tạm mang nhãn của lần chạy. Không migration, commit, deploy, gọi Gemini thật hoặc tác động stack chính. Voice Phase 5 tiếp tục tạm dừng.
