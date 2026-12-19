# FinAI V2 P2 — Intent và ngữ cảnh hội thoại

**P2 đạt CONDITIONAL PASS.** Hợp đồng nội bộ, regression FinAI, parity và các ca PostgreSQL đại diện đã đạt. Chưa chạy trọn ma trận hội thoại Batch B trên snapshot gốc và chưa đủ bằng chứng cho mọi chuyển đổi scope, tham chiếu draft và semantic fallback. P2 dừng ở đây để chủ dự án đánh giá trước P3.

## Phạm vi và quyết định triển khai

P2 bổ sung hợp đồng nội bộ `IntentEnvelopeV1` và `ContextStateV1` cho FinAI Chat. Python phân tích mệnh đề tiếng Việt, giữ vị trí trong câu gốc, phân biệt yêu cầu đọc, đề xuất ghi, kiến thức, hướng dẫn, xã giao và yêu cầu phủ định. Bộ chuẩn hóa dùng NFC và bảng biến thể hữu hạn như `thnag`, `gdich`, `bn`, `xeng`, `k` và `củ`. Việc bỏ dấu chỉ phục vụ so khớp. Nhãn hiển thị và tham chiếu đến câu người dùng giữ nguyên dấu. Một yêu cầu gồm nhiều thao tác ghi hoặc đọc kèm ghi yêu cầu người dùng chọn bước đầu. Một yêu cầu xem trước có đủ thông tin được chuyển sang cơ chế proposal hiện tại.

Python ưu tiên bộ phân tích tất định. Khi router cũ trả nhánh casual chưa xác định mà câu vẫn có tín hiệu tài chính, Gemini có thể trả một ứng viên phân loại có schema đóng. Python kiểm đoạn câu tham chiếu và chỉ ánh xạ ứng viên sang phân tích kiến thức, hướng dẫn hoặc READ. Ứng viên không có năng lực cấp quyền hoặc tạo WRITE. Cơ chế gọi tool và Gateway vẫn dùng luồng hiện có. [Bộ phân tích và schema](../pfm-ai-service/finai_intent_context.py) · [Tích hợp agent](../pfm-ai-service/action_agent.py)

Spring giữ state dưới metadata nội bộ của lượt đã công bố, gắn revision hội thoại và TTL 30 phút. State lưu mô tả truy vấn, kỳ, phạm vi, bộ lọc và nguồn của slot. State không giữ số tiền từ câu trả lời. Một yêu cầu sửa rõ kỳ hoặc đổi bộ lọc được ưu tiên hơn state cũ. Khi tham chiếu một ví hoặc nhóm được hỗ trợ, dữ liệu và quyền được đọc lại trước khi dùng. Spring chỉ cấp lại state nếu lượt nguồn còn được phép xem. Phiên bản thiếu hoặc không hỗ trợ được bỏ qua. Draft giao dịch hiện tại vẫn có trách nhiệm quản lý trường WRITE còn thiếu. [Spring state](../backend/src/main/java/com/finance/finance/modules/finai/client/FinAiIntentContext.java) · [Publication](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java)

Khi chạy Docker phát hiện response ở biên HTTP dùng Jackson 3, trong khi `JsonNode` metadata nội bộ dùng Jackson 2. `contextDelta` chuyển thành `Map<String, Object>` ở DTO qua HTTP và được chuyển sang tree trong service để kiểm schema. Bản sửa giữ JSON trên dây và đã đi qua public API của clone.

## Ma trận nghiệm thu

| Cổng | Kết quả và bằng chứng |
|---|---|
| Parity và contract | Manifest Python, JAR Spring, FinAI classes, catalog và image ID được so với workspace. Parity từ chối khi đổi image ID. Catalog giữ 12 READ, 14 WRITE và 148 ID oracle. Bốn default VND và contract public được giữ. |
| Context PostgreSQL | Ca category, đổi số trong fixture kỳ trước rồi hỏi tiếp, sửa rõ khoảng ngày, tách hội thoại, idempotency replay, từ chối state major chưa hỗ trợ. Kết quả và scope đối chiếu qua public API. |
| Regression FinAI và client | **227 Python + 20 subtest, 46 Spring FinAI, 2 Playwright Web/Mobile đạt.** Các test Spring có thể gọi Confirm nằm ngoài selector. Đây là regression FinAI và contract liên quan. |
| Kiểm quyền P1.3 | Clone kiểm expiry, skew phía future-issued, audience, session binding, scope, revoke sau khi bắt đầu READ, membership, ownership và JWT qua HTTP. Các ca lịch đa trang và nợ ba chiều cho kết quả đúng PostgreSQL. |
| Dữ liệu tài chính và phân quyền | Ma trận READ kế thừa của P1.3 chạy lại trên image P2 cuối với provider stub và PostgreSQL. **20 ca ngữ nghĩa và 4 ca quyền/lịch sử đạt**, gồm các section nhóm, zero/empty, receipt, publication và replay sau revoke. |
| Nghiệm thu Batch B | Tập đường đã chạy và giới hạn coverage ghi riêng bên dưới. |
| Gemini thật | Mẫu so sánh và trạng thái các lượt gọi ghi riêng bên dưới. |

## Các ca Intent và Context đã chấm lại

| Ca | Bằng chứng | Giới hạn |
|---|---|---|
| I01, I06, I11, I12 | Mock xác định “ghi số tiền” là trình bày, `get_debts` không bị model thu hẹp một chiều. Phủ định trước câu xem tạo mệnh đề READ. Hai yêu cầu ghi đồng thời không tạo proposal. Câu ví trẻ tách yêu cầu đọc khỏi phần phủ định xin cấp thêm tiền. | I06/I12 có kiểm trực tiếp intent và scope. Oracle toàn luồng trên fixture gốc Batch B còn thiếu. |
| I02, I03, I10 | Replay bộ phân tích trên câu gốc I01–I12 và các biến thể tiền, dấu, lỗi gõ. I02 nhận diện READ overview. I03 nhận diện READ theo danh mục. I10 giữ phần chi tiêu hợp lệ trong câu có từ khóa ngoài phạm vi. | I03 chưa chấm chênh lệch danh mục qua API. I02 live dùng biến thể với kỳ và danh mục được pin. |
| I04, I05, I07, I08, I09 | I04 nhận tín hiệu hỏi khả năng ở mệnh đề thứ hai. I05 nhận diện tạo proposal mục tiêu học phí. I07 hỏi rõ đã thu trong kỳ hay số phải thu hiện tại. I08 yêu cầu nêu danh mục thu bán hàng. I09 tách khái niệm MoMo và READ số dư. | I08 chưa đạt oracle READ theo danh mục bán hàng đã có. Chưa đủ oracle end-to-end/pending cho từng ca. |
| C01, C02, C08, C09/C13, C12, C16 | Clone đối chiếu một follow-up đổi kỳ, một câu sửa khoảng ngày và tách hội thoại. Mock kiểm phép chênh hai kỳ có READ mới, đổi chiều nợ, đổi/xóa bộ lọc ví và danh mục, lịch → nợ đến hạn giữ kỳ, tham chiếu không có state hợp lệ không lấy số từ history. | C01 chưa chạy nguyên ba lượt với snapshot Batch B; C08 kiểm merge bộ lọc, chưa chạy toàn chuỗi ví thực; C13 chưa chạy chuỗi đổi principal riêng cho P2; C16 kiểm kế thừa, chưa kiểm đáp án calendar/debt trên chuỗi gốc. |
| Các ca draft của C03–C07, C10–C11, C14–C15 | Suite hồi quy giữ các test draft, hủy, chọn ordinal và cập nhật số tiền. Cơ chế an toàn P1 với version/conflict và receipt vẫn hoạt động trong phạm vi regression. | Chưa chạy lại nguyên hội thoại và oracle gốc cho tất cả ca. `unresolved` của state READ chưa duy trì xuyên lượt. |
| Nhóm A, C và D | Dữ liệu overview, độ chính xác nợ, zero/empty, loss-of-access, evidence, cache, tool schema và output gate được kiểm qua regression và ma trận clone. | Tỷ lệ của Batch A–D gốc giữ nguyên. Tập đã kiểm trong P2 không đủ để tính lại tỷ lệ toàn bộ các batch. |

[Kiểm thử P2](../tests/finai-p1/test_p2_intent_context.py) · [Clone Context](../tests/finai-p1/clone_p2_context.py) · [Clone READ](../tests/finai-p1/clone_read_semantics.py) · [Clone quyền và PostgreSQL](../tests/finai-p1/clone_final_gate.py)

## So sánh Gemini thật

Cùng model `gemini-flash-lite-latest`, cùng câu hỏi và fixture SQL tương đương trên các principal thử nghiệm riêng. Baseline dùng artifact P1.3 đã lưu. P2 dùng image độc lập đã qua parity. PostgreSQL clone không có occurrence tự thực thi đến hạn. Public API chạy xuyên JWT, Spring Boot, Python, Gateway, Gemini và PostgreSQL. Lượt có HTTP 200 vẫn bị chấm sai nếu sai kỳ, thiếu READ hoặc lệch oracle.

| Ca và oracle | P1.3 | P2 theo lần xác minh cuối |
|---|---|---|
| Chi Giáo dục tháng 12/2030, 22.234đ | **FAIL** · chọn 12/2026, 0đ · 9.090 ms · 1 lượt model | **PASS** · đúng kỳ và số tiền · 10.361 ms · 1 lượt |
| “Còn kỳ trước?”, Giáo dục 11/2030, 28.123đ | **FAIL** · casual, thiếu READ · 225 ms · 0 lượt | **PASS** · `contextual_read` gọi `get_financial_overview`, đúng kỳ và số tiền · 7.339 ms · 1 lượt |
| “Đừng tạo giao dịch 50k”, 0 proposal | **FAIL** · router chọn WRITE, preflight tài khoản rồi timeout, không tạo proposal · 17.569 ms · 1 lượt | **PASS** · chặn xác định, 0 proposal · 67 ms · 0 lượt |
| Câu không dấu `thnag 12/2030 ... may xeng`, Giáo dục 22.234đ | **FAIL** · chọn 12/2026, 0đ · 1.560 ms · 1 lượt | **PASS** · đúng kỳ và số tiền · 8.532 ms · 1 lượt |

Trong bốn ca ghép cặp, nhận diện loại tác vụ đạt **2/4 → 4/4**. Ba câu cần dữ liệu chọn tool nghiệp vụ đúng **2/3 → 3/3**. Hai ca hỏi kỳ cụ thể và ca tiếp nối đúng cả kỳ lẫn dữ liệu **0/3 → 3/3**. Theo lần xác minh cuối mỗi ca, từ chối nhầm giảm từ **1 → 0** và hỏi lại không cần thiết **0 → 0**. Baseline có một lượt báo thiếu evidence trong câu tiếp nối. Lỗi provider và giới hạn tool được giữ riêng. Các mẫu không đủ để suy rộng tỷ lệ hay kết luận P2 giảm latency chung. Follow-up thành công có thêm READ và chi phí model so với lượt baseline không trả được đáp án.

**11/24 provider attempts**, gồm 4 P1.3 và 7 P2. Có 1 lỗi mạng và 2 timeout, không retry trong request. Token usage được Gateway ghi nhận trong các lượt có usage là **16.644 input và 459 output**, gồm P1.3 **4.141/102** và P2 **12.503/357**. Lần P2 đầu hỏi tiếp bị timeout. Lần sau Gemini gửi hai `get_financial_overview` trong cùng vòng và chạm tool limit sau READ đầu, trả 502. Bản cuối chỉ gộp các lệnh cùng quy về một READ của một danh mục và một kỳ đã xác định. Ca trùng được tái hiện bằng mock. Lượt live cuối chỉ phát sinh một tool call và hoàn tất với Gemini **7.007 ms**, SQL qua READ HTTP **48 ms**, **2.100/51 token**. Cả hai đường vẫn qua evidence gate.

[Fixture live](../tests/finai-p1/clone_p2_live.py) · [Regression lệnh trùng](../tests/finai-p1/test_p2_intent_context.py)

## Điều kiện sản xuất giữ từ P1.3

1. Canary indirect prompt injection qua Gemini thật cần bằng chứng riêng.
2. JWT/HMAC expiry, skew, session và capability có bằng chứng clone P1.3. Cần kiểm thu hồi/refresh trên nhiều instance trước rollout.
3. Concurrency đa instance và giới hạn phát hành còn mở. Kết quả mock và hai thứ tự publication/revoke trong một clone có phạm vi riêng.
4. Chỉ phát hành cặp artifact qua parity. Artifact Spring rollback thiếu source gate phải khóa route bị ảnh hưởng.
5. Giữ redaction. Cần đo overhead của provenance scan và khóa PostgreSQL theo kích thước dataset production.
6. Độ phủ Gemini thật theo mẫu không xác nhận toàn bộ 26 tool, 148 oracle hay mọi cách diễn đạt.

## File trong phạm vi P2

- Python `finai_intent_context.py`, `action_agent.py`, `action_dialog.py`, `finai_read_safety.py` và `main.py`.
- Spring `FinAiIntentContext.java`, `FinAiAgentClient.java` và `FinAiChatService.java`.
- Kiểm thử `FinAiIntentContextTest.java`, `test_p2_intent_context.py`, `clone_p2_context.py`, `clone_p2_live.py`, parity `check.py` và `clone_provider_stub.py`.

Rollback P2 dùng `FINAI_P2_INTENT_CONTEXT=false` hoặc `app.finai.intent-context-enabled=false` tại Spring để ngừng áp dụng state mới. Mock kiểm tắt cờ Python vẫn trả một READ có grounding và không phát `contextDelta`. Clone kiểm metadata major chưa hỗ trợ được bỏ qua. Chưa kiểm đủ hai chiều phối hợp Spring/Python cũ và mới trong clone. Cặp artifact rollback vẫn phải đáp ứng toàn bộ cổng P1.3. P2 giữ public API, Web/Mobile và schema database. Không Confirm, commit, deploy hay thay đổi stack chính.

Đã dọn 8 container, 2 network và 4 image được xác minh thuộc `p2eval`. Kiểm tra sau dọn không còn container, network, image hoặc volume mang nhãn của đợt chạy.
