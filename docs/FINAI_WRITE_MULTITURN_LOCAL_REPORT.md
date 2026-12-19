# FinAI Chat V2 — Khôi phục WRITE nhiều lượt

## Kết quả

Đã sửa hai lỗi được tái hiện ở luồng WRITE nhiều lượt. Trên Web của Docker clone, chọn ví bằng nút sau hai lượt bổ sung tạo được proposal `PENDING`. Trên cùng bundle Web, Voice Conversation tiếp tục đúng draft qua WebSocket khi người dùng nói «thứ nhất». Backend Spring và PostgreSQL chạy thật trong clone. Provider Gemini, STT và TTS dùng stub.

### Nguyên nhân và bằng chứng trước/sau

| Tầng | Trước | Sau |
| --- | --- | --- |
| Web và Spring | Web gửi `draftId` và `optionId` có cấu trúc. Spring tìm được tài nguyên và Python đề xuất đúng tool, nhưng kiểm quyền lần cuối dùng token công khai `opt_…` thay ID tài nguyên. Trace cùng request ghi Python đã đề xuất, Spring chấp nhận output rồi bị `context_stale` và trả HTTP 409. | Spring kiểm lần cuối bằng ID đã giải từ token của draft. Vẫn kiểm chủ tài nguyên, phiên, hạn draft và revision trong transaction. Gửi lại token của draft đã dùng với idempotency key mới trả 409. |
| Python và draft | Đường cũ trước Gemini Conversation gửi các lượt trong draft cùng slot riêng cho model. Đường Conversation dựng lại payload chỉ với tên và giá trị trường, và còn gọi model sau khi logic tất định đã trả clarification. Regression trước sửa tái hiện lượt đầu đi vào provider dù đã biết trường cần hỏi. Nếu model trả prose thay vì tool trên WRITE đang tiếp tục, lượt có thể rơi vào đường công bố hội thoại. | Trả clarification trực tiếp, ưu tiên draft hiện hành khi người dùng bổ sung hoặc chọn, giữ thông tin yêu cầu ban đầu trong payload riêng và giữ tối đa năm tin lịch sử. Khi draft đang tiếp tục, prose model không thay thế bước hỏi bổ sung hoặc proposal. |
| Đối số WRITE | Alias tài nguyên từ provider được giải sau một số guard WRITE. Danh mục đọc đúng bị hỏi lại khi model dùng alias hợp lệ. | Giải alias của lượt trước khi guard WRITE đối chiếu quyền và đối tượng. Backend vẫn là nguồn kiểm quyền và chuẩn bị preview. |

Ca được báo từ local chưa có nguyên văn câu Gemini đã trả lạc đề. Bằng chứng trước/sau ở đây gồm regression Python, trace HTTP 409 tái hiện trên Web clone và kết quả browser thật sau sửa. [Trace Spring trước sửa](../test-results/finai-write-resume/before-selection-trace.txt)

### Câu trả lời và proposal quan sát được

| Lượt | Người dùng | FinAI |
| --- | --- | --- |
| 1 | Ghi chi ăn sáng, danh mục Ăn uống. | Bạn muốn ghi nhận số tiền bao nhiêu? |
| 2 | 35 nghìn | Bạn muốn sử dụng ví nào? |
| 3 Web | Bấm «Ví tiền mặt» | Đề xuất đang chờ xác nhận. Bạn xem lại thông tin bên dưới rồi bấm xác nhận nếu mọi chi tiết đã đúng nhé. |
| 3 Voice | Nói «thứ nhất» | Cùng trạng thái chờ xác nhận. Lựa chọn thứ nhất hiển thị trong lượt đó là Vietcombank Priority. |

SQL xác nhận cả hai proposal chứa 35.000 VND, danh mục Ăn uống, ghi chú Ăn sáng, đúng ví theo lựa chọn tương ứng. `confirmed_at` và `executed_at` đều rỗng. Không nhấn Xác nhận. [SQL](../test-results/finai-write-resume/browser-sql.txt) · [Dữ liệu browser](../test-results/finai-write-resume/browser.json) · [Ảnh Web](../test-results/finai-write-resume/web-proposal.png) · [Ảnh Voice](../test-results/finai-write-resume/voice-proposal.png)

## Ma trận và hồi quy

- Gọi public Chat API với JWT của clone cho đủ 14 WRITE. Mỗi tool có một ca cung cấp đủ và một ca bỏ trường rồi bổ sung trong cùng conversation. **14/14 ca đủ và 14/14 ca tiếp tục đạt**, đối chiếu các đối số kỳ vọng, preview public với preview lưu trong SQL, `PENDING` và hai mốc thực thi rỗng. Đối chiếu fingerprint của chín bảng nghiệp vụ trước và sau ma trận cho kết quả giống nhau. [Ma trận HTTP và SQL](../test-results/finai-write-resume/matrix.jsonl)
- Chromium kiểm một luồng giao dịch thiếu hai trường qua nút Web và cùng luồng qua ba lượt Voice. Python kiểm thêm nhập tên ví bằng text, đính chính số tiền, hủy draft và đổi sang câu hỏi kiến thức. Chưa chạy đủ mọi tổ hợp nút, giọng nói, đính chính và hủy trên từng tool trong 14 tool. Chưa đo khả năng hiểu các biến thể bằng provider thật.
- **618 Python test đạt, 14 skip có sẵn. Spring FinAI 56/56 đạt.** Hai assertion đếm lượt của regression cũ được cập nhật vì clarification đã có câu hỏi tất định và hủy draft không cần gọi Gemini. Giữ kiểm tra quyền tài khoản, draft và phản hồi lỗi.

## Phạm vi sửa

`action_agent.py` và `finai_conversation.py` xử lý tiếp tục draft WRITE và dữ liệu gửi model. `FinAiChatService.java` sửa đối số kiểm quyền lựa chọn ở thời điểm lưu. Hai file regression là `test_finai_connection.py` và `test_write_resume.py`. Không đổi giao diện, public API, READ verifier, quyền hoặc Confirm. Không gọi provider thật, commit, deploy, tạo migration hoặc sửa dữ liệu stack chính. Docker clone và Redis kiểm thử được dọn sau khi lưu kết quả và ảnh.
