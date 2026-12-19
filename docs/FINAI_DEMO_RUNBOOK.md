# Kịch bản demo FinAI trên Web và Mobile

Thời lượng dự kiến 5 phút. Dùng tài khoản demo có sẵn trên môi trường thử và mở sẵn một bản tin đã lưu. Giữ dữ liệu như hiện trạng. Nếu môi trường đang dùng stub, nói rõ khi bắt đầu phần demo.

| Thời gian | Thao tác trên màn hình | Nội dung cần thấy |
| --- | --- | --- |
| 0:00–1:15 | Mở **FinAI → Tra cứu chi tiêu**. Cho người xem thấy câu hỏi trong ô soạn, rồi gửi. Có thể hỏi tiếp “Còn tháng trước?”. | Financial Assistant đọc tổng chi và danh mục theo kỳ được hỏi. Câu hỏi điền sẵn có thể sửa trước khi gửi. |
| 1:15–2:45 | Chọn **Tư vấn tiết kiệm**. Gửi câu hỏi muốn để dành thêm 2 triệu đồng mỗi tháng. Nếu còn thời gian, hỏi “Tôi muốn mua laptop giá 20 triệu trong 5 tháng tới, hãy giúp tôi lập kế hoạch.” | Financial Advisor phân biệt chi tiêu ghi nhận, mức thử và mức giảm dự kiến. Kịch bản laptop tương ứng 4 triệu đồng mỗi tháng nếu chưa dành trước khoản nào. Nêu rõ sự khác biệt giữa phép tính và khả năng thực hiện. |
| 2:45–4:00 | Trên trang tổng quan, mở **Bản tin tài chính**. Xem hai dòng thu chi hôm qua và các gợi ý đã lưu. Bấm **Mở FinAI**. | Daily Briefing hiển thị số liệu đã ghi và từng gợi ý. FinAI mở với câu hỏi trong ô soạn để người trình bày kiểm tra trước khi gửi. |
| 4:00–5:00 | Trên Mobile, mở bản tin của cùng tài khoản. Cuộn xuống phần cài đặt, chỉ vị trí tùy chọn **Thông báo lúc 08:00** và nút **Mở FinAI**. | Bản tin lấy cùng nội dung đã lưu. Khi bản tin dài, người dùng vẫn cuộn đọc được và tiếp cận nút thao tác. |

### Trước buổi demo

- Xác nhận màn hình có quyền đọc bản tin từ tài khoản demo và đã có bản tin trong ngày. Chuẩn bị [bằng chứng Web của đợt offline](../test-results/finbrief-advisor-repair/web-offline.jsonl) để trình bày nếu Gemini đang gián đoạn.
- Giữ trạng thái cài đặt của tài khoản. Có thể chỉ vị trí nút bật/tắt và giải thích cách nhắc qua inbox. Bỏ qua bản tin hôm nay sẽ lưu trạng thái cho tài khoản, nên chỉ thao tác trên phiên demo phù hợp.
- Nếu cần minh họa thao tác ghi, chỉ giải thích màn hình **Đề xuất** và bước **Xác nhận**. Kịch bản chính dùng các câu hỏi đọc và tư vấn.

### Bằng chứng giao diện

Playwright dùng phản hồi mô phỏng trong trình duyệt để kiểm tra điền gợi ý, đọc bản tin, đóng bằng bàn phím và mở FinAI từ bản tin. Các lượt kiểm không gửi câu hỏi tới FinAI. Mobile qua kiểm tra TypeScript và xuất bundle Android/iOS. Cần chạy kịch bản trên thiết bị để kiểm màn hình cuộn và thông báo hệ điều hành.

[FinAI trên Web](../test-results/finai-demo-ui/assistant-1440.png) · [Bản tin trên Web màn hình hẹp](../test-results/finai-demo-ui/briefing-390.png)

### Cổng nghiệm thu trước khi chuyển 1116

Chỉ mở lại batch live trên clone synthetic khi có tín hiệu Gemini đã phục hồi. Dùng một ca Advisor còn thiếu qua đúng model và Gateway đã ghi trong báo cáo. Nếu provider trả 503 hoặc lỗi chặn khác, dừng tại lượt đó. Sau khi Advisor và ba profile Daily Briefing đạt đối soát, chuẩn bị bản sao lưu PostgreSQL 1116, diễn tập V87–V88 trên bản sao riêng, ghi lại artifact rollback, rồi mới chuyển artifact và bật tính năng theo quy trình đã duyệt. [Báo cáo nghiệm thu và rollback](FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md#chuẩn-bị-đồng-bộ-1116-và-rollback)
