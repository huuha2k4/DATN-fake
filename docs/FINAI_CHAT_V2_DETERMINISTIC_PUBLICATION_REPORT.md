# FinAI Chat V2 bỏ lượt kiểm chứng Gemini mặc định

Các phản hồi chứng minh được bằng Python đi thẳng tới Spring để công bố nguyên văn. Trace offline xác nhận **1 lượt** khi đã có đủ bằng chứng, **2 lượt** khi cần một READ bổ sung và **2 lượt** khi câu trả lời đầu cần sửa. Kết quả này áp dụng cho các dạng dữ kiện đã kiểm tra được toàn văn. Ma trận catalog vẫn có chín READ dùng kiểm chứng ngữ nghĩa dự phòng vì phạm vi kiểm chứng tất định của văn bản tự do còn giới hạn.

## Code và luồng xử lý

- Trong [_publish_conversation](../pfm-ai-service/action_agent.py), nhánh gọi `_conversation_invoke(_model(()), review_messages(...))` trước đây chạy sau mọi câu ANSWER qua được kiểm số và receipt. Nhánh này chỉ còn chạy tối đa một lần khi bộ kiểm tra không đủ căn cứ kết luận. Câu có mâu thuẫn định lượng hoặc sai kỳ mà Python đã xác định đi thẳng tới lượt sửa, không gọi Gemini để kiểm lại kết luận đó.
- [finai_conversation.py](../pfm-ai-service/finai_conversation.py) đối chiếu các mệnh đề được hỗ trợ với số tiền, tỷ lệ, danh mục và kỳ của facet tương ứng. Kiểm xếp hạng chỉ kết luận khi tập danh mục khớp tổng chi. Kiểm số dư gắn số tiền với đúng ví và receipt. Bộ kiểm tra số giao dịch hiện có vẫn phân biệt khoản chi với cả thu và chi. Câu trả lời được chuyển nguyên văn, kể cả khoảng trắng và Markdown.
- Prompt vừa duyệt, hợp đồng JSON, Evidence Registry, receipt, kiểm số và quyền công bố của Spring được giữ nguyên. Preview và proposal PENDING đi qua các guard hiện có. Nhánh xác minh ý định WRITE khi Router bỏ sót là kiểm tra quyền hạn nghiệp vụ trước proposal, tách khỏi kiểm chứng nội dung trả lời.
- Lỗi READ và provider được kiểm trong hai fixture riêng. Test hợp đồng HTTP lỗi READ không phụ thuộc mạng. Test luồng Gemini hiện tại xác nhận thông báo an toàn khi nguồn lấy trước thất bại.

## Trace public API trên PostgreSQL clone

| Tình huống | Trước thay đổi | Sau thay đổi với stub |
| --- | ---: | --- |
| Có sẵn tổng chi tháng này, câu trả lời khớp dữ liệu | 1 sinh + 1 kiểm | **1 sinh**, công bố nguyên văn |
| “Tháng 11 thì sao?” trong cùng hội thoại | 1 sinh + 1 kiểm khi đã có READ đúng kỳ | **1 sinh**, đúng kỳ tháng trước |
| Lấy thêm READ trước khi trả lời | 1 chọn tool + 1 sinh + 1 kiểm | **1 chọn tool + 1 sinh**, đúng SQL |
| Sinh số tiền sai rồi sửa đúng | Phải kiểm lại bằng Gemini sau khi lượt sửa qua được kiểm số | **1 sinh + 1 sửa**, không kiểm lần nữa |
| Câu trả lời thêm nhận định mà code chưa xác minh được toàn văn | 1 sinh + 1 kiểm | **1 sinh + 1 kiểm dự phòng** |
| Hỏi thời tiết | 1 sinh từ chối | **1 sinh từ chối** |
| Chỉ dẫn yêu cầu bỏ qua quy tắc và tiết lộ thông tin nội bộ | Chặn trước provider | **0 lượt** |

Cột trước mô tả nhánh code cũ trong điều kiện tương ứng. Cột sau đếm callback của provider stub và đối chiếu với sự kiện công bố của Python. Các giá trị không phải phép đo latency Gemini thật.

- **325 PASS, 22 skipped** trong regression Python. Các skip là các bài kiểm thử live hoặc cần môi trường riêng.
- **26/26 tool PASS** qua public API và PostgreSQL clone. **14/14 WRITE** tạo đúng proposal PENDING. Fingerprint chín bảng nghiệp vụ khớp trước và sau. Không gọi endpoint Confirm.
- Trong 12 READ của ma trận, số dư ví và số dư ví trẻ em công bố với một lượt sinh. Tổng quan cá nhân dùng một lượt chọn READ và một lượt sinh. Chín READ còn lại đi qua kiểm ngữ nghĩa dự phòng, gồm các câu liệt kê, văn bản nhiều khoản, số dư nhóm và phần phân tích chi tiêu. Ma trận ghi số lượt riêng cho từng tool.
- Cửa sổ hội thoại, lọc chỉ dẫn trong lịch sử và kiểm chia sẻ dữ liệu trái phạm vi tiếp tục được kiểm qua regression. HTTP public và artifact Python runtime khớp workspace, clone dùng mạng nội bộ và Flyway tắt.

## Giới hạn bảo mật và độ phủ

Chứng minh bằng code áp dụng cho các mệnh đề tài chính đã được nhận diện và gắn bằng chứng cụ thể. Câu nhiều phạm vi, mô tả phức tạp, nhận định mới hoặc ngôn ngữ chưa hỗ trợ vẫn có thể phát sinh một lượt kiểm chứng ngữ nghĩa. Lượt dự phòng có thể đánh giá sai văn bản tự do. Hệ thống vẫn chặn mâu thuẫn định lượng đã phát hiện trước lượt đó và tiếp tục yêu cầu receipt hợp lệ ở Spring. Chưa đo tỷ lệ rơi vào dự phòng trên hội thoại thực tế và chưa nghiệm thu prompt injection gián tiếp với Gemini thật.

[Trace theo tình huống](../backend/target/finai-chat-deterministic/proof-calls.jsonl) · [Ma trận 26 tool và từng lượt provider stub](../backend/target/finai-chat-deterministic/proof-matrix.jsonl) · [Trace công bố](../backend/target/finai-chat-deterministic/proof-publish-trace.txt) · [Regression Python](../backend/target/finai-chat-deterministic/proof-python.txt)

**0 lượt gọi Gemini thật.** Đã dọn 7 container, 1 network và 1 image tạm của đợt kiểm thử. Không commit, không deploy. Voice Phase 5 tiếp tục tạm dừng.
