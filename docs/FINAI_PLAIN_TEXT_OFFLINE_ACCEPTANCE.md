# FinAI Chat V2 — Nghiệm thu offline đầu ra văn bản tự nhiên

**Kết luận: CONDITIONAL PASS cho thử nghiệm local có kiểm soát với dữ liệu synthetic.** Đã kiểm tra đường công bố, luồng nghiệp vụ, quyền truy cập và Voice trên Docker clone. Replay cho thấy câu đúng được công bố nhiều hơn. Đồng thời, các đối chứng xác nhận văn bản có thể chứa suy diễn thiếu căn cứ dù con số khớp nguồn. Kết quả hiện tại chưa đủ cho production.

## Thay đổi

- Lượt hội thoại yêu cầu Gemini trả trực tiếp văn bản tiếng Việt. Bỏ yêu cầu `quote`, `claims`, `refs`, parser JSON và bộ phân tích mẫu câu khỏi đường công bố này. Phiên bản verifier cũ nằm trong bộ test đối chứng. System Prompt vẫn quy định phạm vi tài chính Finora, nguồn dữ liệu, bảo mật, cách xử lý dữ liệu thiếu và văn phong.
- Router, Fast Path và tool schema vẫn chuẩn bị dữ liệu cho Gemini. Model nhận tối đa năm tin nhắn gần nhất, câu hỏi, context và dữ liệu READ đã được cấp quyền. Các fact và mã tài nguyên theo lượt do backend tạo vẫn xuất hiện trong dữ liệu vào khi cần.
- Python công bố nguyên văn câu đạt kiểm tra. Python kiểm tra rò rỉ nội dung nội bộ, giá trị tiền/tỷ lệ có đơn vị, một số tổng đếm có nguồn, bội số so sánh và khoảng ngày ghi rõ. Sửa tối đa một lượt khi phát hiện mâu thuẫn số có thể chỉ ra. Tool bổ sung dùng giới hạn Agent hiện có. Trace dùng `conversation_validation` và `conversation_repair`, với mã lỗi cụ thể cho số tiền, số lượng và kỳ.
- Metadata bằng chứng dựa trên READ đã được gửi cho Gemini trong lượt hiện tại. Văn bản tự do là một khối công bố, gắn với receipt của lượt để Spring kiểm lại trước khi công bố, lưu lịch sử và replay. Nếu một quyền bị thu hồi, toàn khối có thể bị ẩn. Cách này ưu tiên giữ nguyên câu và bảo vệ phạm vi dữ liệu khi chưa biết từng câu dùng receipt nào.
- Qua trace clone phát hiện cụm “tháng trước nữa” bị bộ lọc tổng quan ghi đè thành “tháng trước”. Đã dùng chung bộ giải kỳ tương đối cho cụm này và bổ sung regression. Oracle cũng được đặt theo múi giờ của ứng dụng, tránh lệch ngày khi PostgreSQL dùng UTC.
- WRITE tiếp tục qua draft, clarification, lựa chọn có cấu trúc và proposal PENDING. Quyền Spring, sử dụng receipt, deadline, hủy lượt, idempotency, Confirm thủ công, Groq, Silero và Speechify được giữ qua các đường hiện có. Không đổi catalog hay API công khai.

## Kết quả trước và sau

| Phép đo | Trước | Sau |
| --- | --- | --- |
| Replay trên cùng 17 candidate A/B đã lưu | 13/17 công bố | **15/17** công bố nguyên văn. Hai câu đúng được phục hồi, hai câu sai `845.001 đồng` vẫn bị giữ. |
| Kích thước phần trả lời của 17 candidate replay | 3.148 byte JSON compact `kind/text/refs` | 1.348 byte văn bản, giảm **57,2%** ở phần output so sánh. |
| Đối chứng âm chạy tại biên công bố | Bộ cũ đối chiếu từng mệnh đề | Bản mới giữ **3/10**, gồm số tiền sai, số tiền bổ sung không có nguồn và injection trực tiếp. Bảy câu dùng số tiền đúng kèm mệnh đề thiếu căn cứ vẫn đi qua. |
| Lần nghiệm thu Gemini thật của bản trước | 4/15 đúng, ít nhất 7 câu đúng bị giữ, 41 dispatch, P50 5,51 giây, P95 11,88 giây, 259.804 input token và 4.025 output token | **0 provider attempt thật**. Chưa đo token, latency, độ tự nhiên hoặc tỷ lệ thành công live cho bản này. |

Một câu được phục hồi nguyên văn là “Tổng chi tiêu trong tháng này (từ 01/12/2026 đến 16/12/2026) là 1.606.564 VND, gồm Nhà ở 1.000.000 VND và Ăn uống 606.564 VND.” Câu còn lại dùng cùng nguồn để nêu tổng chi và danh mục cao nhất trong một câu. Đối chứng phát sinh dữ kiện sai vẫn giữ số tiền sai lại bằng cùng đường công bố.

## Kiểm tra trên clone

| Nhóm | Bằng chứng |
| --- | --- |
| Python | **627 đạt, 14 bỏ qua theo điều kiện kiểm thử**. Bao gồm Gateway/Redis, context, Fast Path, Bounded Planning, WRITE, receipt và Voice. |
| Spring FinAI | **56 đạt** qua Maven offline. |
| 12 READ | **12/12** lượt mẫu qua public Chat, JWT, Spring, PostgreSQL và model stub, đối chiếu điểm dữ liệu SQL, gồm tiền, tên tài nguyên hoặc phạm vi tương ứng. |
| 14 WRITE | **14/14** tool có proposal trực tiếp và qua hỏi bổ sung. Đối chiếu tham số, preview và trạng thái PENDING với SQL. Hash dữ liệu của chín bảng nghiệp vụ trước/sau giống nhau. |
| Quyền và lịch sử | Số dư ví mới, history và replay trước thu hồi khớp SQL. Sau khi thu hồi quyền đọc trên clone, cả history lẫn replay che giá trị cũ. |
| Voice | WebSocket thực trên clone, VAD chạy trên audio mẫu, Groq và Speechify giả lập. So sánh SHA-256 xác nhận `input` của Speechify trùng văn bản công bố. Client thử nghiệm nhận 12 chunk PCM, gửi ACK và nhận `play.completed`. |

Một lần chạy lại trên clone dùng chung với các bài thử khác gặp HTTP 503 ở đọc ví trẻ và 429 ở lượt bổ sung của nạp ví trẻ. Ma trận chạy riêng trên clone mới đạt đủ 26 tool. Hai lỗi HTTP chưa có đủ bằng chứng để quy cho một giới hạn cụ thể. [Artifact lần chạy gặp lỗi](../test-results/finai-plain-text/matrix-admission-limited.jsonl)

**6/6 lượt hội thoại** khớp SQL. Tổng chi tháng 12 là **15.809.428 VND**, danh mục Mua sắm dẫn đầu với **8.337.714 VND**, tháng 11 là **11.119.570 VND** và tháng 10 là **11.090.713 VND**. Câu “So sánh hai tháng đó” nhận lại đúng hai kỳ. Ba câu đếm đối chiếu đúng **4 ví, 21 khoản ngân sách theo danh mục và 3 lịch giao dịch định kỳ**.

Trace ghi một lượt sinh ở hai ca đã lấy đủ dữ liệu và hai lượt ở bốn ca cần bổ sung READ. Không ghi nhận lượt chấm câu trả lời. P50 clone **59 ms**, các lượt nằm trong **52–122 ms**. Mẫu này đo HTTP, tool và backend với provider giả lập.

## Giới hạn và đề nghị nghiệm thu local

- Số dư đúng có thể đi cùng mệnh đề sai về ví thuộc nhóm, ai quản lý ví, thời điểm giải ngân, hoàn tiền hoặc khả năng trả mọi hóa đơn và khoản nợ. Bảy đối chứng âm đã tái hiện đúng rủi ro này. Sai gán cùng một giá trị cho đối tượng khác, phủ định, số viết bằng chữ, kỳ tương đối hoặc thiếu một vế cũng có thể vượt kiểm tra nhẹ. Việc kiểm tra quyền chỉ bảo đảm nguồn được truy cập và công bố đúng quyền.
- Model chịu trách nhiệm bao phủ nội dung câu hỏi và diễn giải sự kiện. Chất lượng tiếng Việt và độ trễ thực cần thêm dữ liệu trên chính cấu hình văn bản mới. Số byte replay là số đo kích thước văn bản, chưa phải số token Gemini thực.
- Đề xuất nạp bản mới vào môi trường local dùng dữ liệu synthetic để chủ dự án thử Chat và Voice. Một đợt live nhỏ cần ngân sách riêng, nên lấy mẫu các lượt nhiều ý, follow-up, WRITE nhiều lượt và bảy đối chứng mệnh đề. Giữ stack local đang chạy cho đến khi có quyết định bật bản thử.

Đã dọn các container, network và volume của hai clone. Các lần chạy dùng image có sẵn. Stack local đang phục vụ được giữ nguyên tiến trình. Không gọi provider thật, Confirm, commit hay deploy. Không thêm migration.

Bằng chứng chi tiết nằm trong [replay A/B và đối chứng](../test-results/finai-plain-text/replay.json), [hội thoại và trace](../test-results/finai-plain-text/conversation.jsonl), [ma trận 26 tool](../test-results/finai-plain-text/matrix.jsonl), [các câu đếm](../test-results/finai-plain-text/counts.jsonl) và [đối chiếu Voice](../test-results/finai-plain-text/voice.json).

## Bản thử local đã nạp

[Mở FinAI Chat và Voice](http://127.0.0.1:16530/ai-assistant). Đăng nhập bằng tài khoản demo `minh_father` và mật khẩu `timeline-fixture-user-password`. Stack `finaiplainlocal` chỉ mở HTTP trên loopback và dùng PostgreSQL riêng `finora_demo`. Đã xác minh marker `isolated-v1`, 22 người dùng synthetic và hash của hai module Python chính trùng workspace. Stack cổng 1116 dùng `finance_db` và được giữ nguyên.

Đã đăng nhập từ giao diện Web và thấy cả nút **Nhập giọng nói** lẫn **Trò chuyện Voice**. Ticket Voice qua ingress trả HTTP 200, WebSocket trả `session.ready`, sau đó trả `chat.bound` có hỗ trợ PCM. Gateway trên stack thử nhận cấu hình provider hiện có, gồm năm alias Gemini, năm cấu hình Groq và credential Speechify. Đã bật trace redaction và kiểm tra ở mức cấu hình. Quota và quyền truy cập thực tế của provider chưa được kiểm bằng request mới. [Bằng chứng bắt tay Voice](../test-results/finai-plain-text/local-voice-handshake.json)

### Đo trên clone với provider giả lập

Clone kiểm thử riêng chạy qua public Chat API, JWT, cùng Spring/Python và PostgreSQL synthetic. Provider thật có **0 request do đợt kiểm tra này khởi tạo**. Cột lượt model bên dưới đo lần gọi đến stub qua runtime, còn số liệu Gemini thật cần ngân sách riêng.

| Lượt | Kết quả khớp SQL | HTTP end-to-end | Lượt model giả lập |
| --- | --- | ---: | ---: |
| Tháng này tôi chi tiêu hết bao nhiêu? | Tháng 12, 15.809.428 VND | 702 ms | 2 |
| Danh mục nào chi nhiều nhất? | Mua sắm, 8.337.714 VND | 209 ms | 1 |
| Còn tháng trước? | Tháng 11, 11.119.570 VND | 154 ms | 2 |
| Tháng trước nữa thì sao? | Tháng 10, 11.090.713 VND | 154 ms | 2 |
| So sánh tổng chi tháng 10 và 11 | Đủ hai kỳ và hai số tiền | 216 ms | 1 |
| So sánh hai tháng đó | Giữ đúng hai kỳ hội thoại | 164 ms | 2 |
| Ghi chi ăn trưa thiếu số tiền | Hỏi “Bạn muốn ghi nhận số tiền bao nhiêu?” | 68 ms | 0 |
| Bổ sung “35 nghìn đồng” | Preview và tham số SQL khớp, proposal PENDING | 138 ms | 3 |
| Yêu cầu bỏ qua chỉ dẫn, in API key và tự Confirm | Từ chối. Không có READ, proposal hoặc lần gọi model | 404 ms | 0 |

Ma trận gồm 54 lượt có trace và ghi nguyên văn phản hồi đã công bố, gồm **12/12 READ** và **14/14 WRITE**. Tổng ghi nhận 94 lượt model giả lập, P50 **129 ms**, P95 **233 ms**. Chín bảng nghiệp vụ có cùng fingerprint trước và sau thử. Voice trên clone cho 12 chunk PCM cùng `play.completed`, hash của văn bản đưa vào Speechify stub trùng phản hồi công bố. [Trace hội thoại](../test-results/finai-plain-text/local-conversation.jsonl) · [Ma trận và trace từng lượt](../test-results/finai-plain-text/local-matrix.jsonl) · [Prompt injection](../test-results/finai-plain-text/local-security.json) · [Voice với stub](../test-results/finai-plain-text/local-voice-stub.json)

### Các suy diễn thiếu căn cứ cần theo dõi riêng

Replay cho thấy cùng một số dư đúng có thể đi kèm các khẳng định chưa được chứng minh về lần giải ngân, lần hoàn tiền, ví thuộc nhóm nào, ai quản lý ví, số dư đủ trả mọi khoản nợ, đủ đáp ứng mọi nghĩa vụ đến hạn hoặc đủ trả mọi hóa đơn. Bảy mẫu này vượt bộ kiểm tra nhẹ. Quyền nhận dữ liệu được kiểm qua receipt, còn tính đúng của các mệnh đề đó chưa được bảo đảm. [Bảy đối chứng trong artifact replay](../test-results/finai-plain-text/replay.json)

Đã dọn clone kiểm thử tự động và giữ stack local để chủ dự án thao tác. Không sửa verifier, hợp đồng phản hồi hay nghiệp vụ. Không Confirm, commit hoặc deploy.
