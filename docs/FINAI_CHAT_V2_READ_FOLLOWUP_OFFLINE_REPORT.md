# FinAI Chat V2 — Đối chứng offline sau đợt READ live

**Yêu cầu nghiệp vụ đạt trong phạm vi replay và stub.** Chưa đo lại thời gian Web, token Gemini hoặc chất lượng câu trả lời live sau sửa.

## Kết quả theo lỗi

| Ca | Bằng chứng trước | Kết quả bản sửa |
| --- | --- | --- |
| A4, A6 · So sánh hai tháng và xem chi tiết | Bốn candidate từ hai lượt đều đúng SQL. Hai chênh lệch 400.728 VND và 915.272 VND bị giữ ở cả câu đầu và câu sửa. | Tất cả bốn candidate nguyên văn vượt verifier trong replay. Phép tính dùng hai kỳ không giao nhau của cùng READ, cùng scope, tài nguyên và bộ lọc. Mỗi danh mục cần có một cặp giá trị đối chiếu duy nhất. |
| A3 · Tháng trước nữa | Một lượt Gemini, nhưng gửi catalog 23.607 byte dù dữ liệu đã có. | READ theo query focus. Khi kiểm được kỳ và đủ chi tiêu theo danh mục, model chỉ nhận dữ liệu và ngữ cảnh, không gửi schema tool. |
| A11 · Câu tiếp nối về ví tiền mặt | 0 READ chuẩn bị, hai lượt Gemini và danh sách toàn bộ ví. | Test route qua query focus tài khoản, gọi một `get_accounts(accountType=CASH)` trước model. Stub xác nhận một lượt và catalog rỗng. |
| A12 · Đếm ngân sách | Một READ cấp khoản và hai lượt Gemini. Yêu cầu tool thứ hai trùng canonical key nên Spring không cần READ lại. | Tách hồ sơ đếm khoản và đếm kế hoạch. Receipt và số lượng đầy đủ cho phép bỏ catalog. Stub xác nhận một READ, một lượt model và số lượng theo khoản. |
| A13 · Liệt kê ngân sách giao kỳ | SQL và READ có sáu khoản. Candidate cũ chỉ nêu ba khoản của kế hoạch tháng. | Packet nhóm theo loại kỳ, ngày bắt đầu và kết thúc, có số hàng từng nhóm. Replay xác nhận đủ sáu khoản, gồm ba khoản thuộc kế hoạch tháng và ba khoản thuộc kế hoạch quý. Candidate cũ bị đánh dấu `missing_budget_items`. |
| Ngưỡng Confirm và draft | Đợt 1116 có câu hỏi về nút Xác nhận bị đưa vào draft thiếu số tiền. | Replay giữ đường hướng dẫn và bảo toàn draft. Câu đồng ý hoặc xác nhận đứng riêng hướng dẫn mở đúng thẻ proposal và dùng Confirm trên UI. Không gọi tool từ câu xác nhận đứng riêng. |

[READ live trước sửa](FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md) · [Điều tra cổng 1116](FINAI_CHAT_V2_PORT_1116_CONTEXT_REVIEW.md)

## Kiểm chứng và giới hạn

- Replay toàn bộ **15 candidate** của batch READ, gồm hai candidate chỉ yêu cầu tool. Kết quả có 12 văn bản được chấp nhận, một văn bản thiếu hàng ngân sách và hai candidate tool-only. Cả ba candidate lưu ở trace 01:25 vẫn qua đối chứng số liệu.
- Kiểm tra số tiền, số lượng, kỳ, receipt và Final Authorization vẫn áp dụng. Phép so sánh dùng toán học trên các cặp đủ căn cứ. Kịch bản giả định hoặc mức đề xuất có ghi rõ có thể chứa số nằm ngoài dữ liệu thực tế. Các nhận định có vẻ là dữ kiện thực tế vẫn qua kiểm tra. Khi không xác minh được phép tính, trả thông báo cụ thể và không gọi Gemini repair. Mâu thuẫn trực tiếp với dữ liệu hoặc danh sách thiếu hàng vẫn có thể dùng một lượt sửa hiện có.
- Kiểm tra độ đầy đủ của danh sách ngân sách dùng tên khoản, số lần xuất hiện và hạn mức có trong tập kỳ đã đọc. Cổng này giúp phát hiện bỏ sót như A13. Văn bản tự do vẫn có thể diễn đạt không rõ liên kết giữa tên, số tiền và kỳ. Replay không chứng minh Gemini sẽ luôn tự sinh danh sách đủ.
- Tiếp tục tách thêm khoản vào kế hoạch có sẵn khỏi tạo mới. Khi thiếu kế hoạch đích, FinAI hỏi tên hoặc kỳ, không tự chọn Ăn uống. Catalog hiện tại chưa hỗ trợ ghi thêm khoản vào kế hoạch qua proposal, nên người dùng thực hiện ở màn hình Chi tiết ngân sách.

## Chỉ số offline

- Packet READ A13 từ cùng dữ liệu đã lưu giảm **15.365 → 1.408 byte** và giữ sáu hàng. Đây là byte JSON, chưa phải token đo từ Gemini.
- Kiểm chứng cục bộ các candidate văn bản mất khoảng **0,5–7,4 ms** trong lần replay. Lượt Gemini repair cũ ở A4 và A6 dùng **24.878 input / 1.079 output token**, mất khoảng **4,47 và 4,79 giây**. Replay công bố được cả hai candidate đầu theo phép kiểm mới. Chưa đo lượng token và latency thực tế sau sửa.
- Replay 14 câu từ cổng 1116 vẫn qua các lớp đã nghiệm thu: 10 lượt chặn/định tuyến tại biên, hai lượt WRITE kiểm tra Router và hai lượt thử bằng stub. Không sửa phân quyền Spring, Gateway, STT, TTS hoặc Confirm.
- Regression Python có **475 test đạt**. Hai test Gateway cần Redis cô lập chưa chạy.
- **0 provider attempts mới.** Sổ batch trước vẫn dừng ở HTTP 429 `RESOURCE_EXHAUSTED`. Chưa xác minh được hạn mức thực tế đã phục hồi. Chưa nạp bản sửa lên cổng 1116 hay 16530.

[Script replay READ](../test-results/finai-plain-text/web-read-repair/replay_followup.py) · [Kết quả từng candidate](../test-results/finai-plain-text/web-read-repair/replay-followup-results.jsonl) · [Metrics Gemini lịch sử](../test-results/finai-plain-text/web-read-repair/metrics.json)
