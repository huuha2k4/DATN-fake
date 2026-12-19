# Financial Advisor · Công bố nguyên văn trên Chat và Voice

## Bằng chứng về ba lượt cũ trên 1116

Cùng một hội thoại vào ngày 17/12/2026, múi giờ UTC+7. Các bản ghi HTTP hoàn tất lần lượt lúc 18:30:25, 18:30:58 và 18:31:23. Spring lưu phản hồi idempotency và lịch sử có cùng văn bản. Lượt tổng quan lưu nguyên câu nhận định chứa `current.income`, `current.expense` và `current.net`. Cả ba phản hồi đều có đoạn “Chưa đủ căn cứ để xác nhận toàn bộ nhận định”. Đối chiếu image trước đó xác nhận đoạn này do `finai_advisor.render` thêm khi không còn nhận định hợp lệ hoặc có mục bị loại. Prompt thời điểm đó yêu cầu mã trong trường `metrics`. Bộ kiểm tra phần văn xuôi cũ không nhận các mã này là định danh nội bộ, nên câu có mã đi qua. Không có raw candidate, payload JSON hay số HTTP dispatch đã lưu đủ để đối soát độc lập từng lượt cũ. Bộ đếm preflight báo vòng 0 trước bước sinh, nên không dùng dòng đó làm tổng số lần gọi.

## Hợp đồng công bố

- Gemini nhận câu hỏi, lịch sử, System Prompt và dữ liệu đã có receipt. Gemini sinh văn bản một lượt. Python kiểm tra trên bản sao dùng cho kiểm chứng và công bố đúng chuỗi đầu ra khi đạt. Java kiểm quyền lại trước khi trả và lưu, cả Chat lẫn Voice.
- Candidate bị giữ nguyên khối khi lỗi. HTTP 502 phân biệt `AI_ADVISOR_FACT_CONFLICT`, `AI_ADVISOR_UNSAFE_RESPONSE`, `AI_ADVISOR_UNVERIFIED` và `AI_ADVISOR_INVALID_RESPONSE`. Voice trả mã tương ứng qua lỗi của lượt nói và giữ mã khi đọc lại trạng thái thất bại. Không lưu câu tư vấn lỗi. Mất quyền tiếp tục là lỗi phân quyền. Trace chỉ lưu mã và lý do kiểm chứng được phép.
- Bộ kiểm nhận diện một số mâu thuẫn xác định được, chẳng hạn tổng thu gắn rõ với tháng hiện tại có giá trị khác Snapshot. Trường hợp không đủ căn cứ cho phép tính đi vào mã chưa kiểm chứng. Kiểm tra tất định này chưa chứng minh được mọi mệnh đề định tính hoặc cách diễn đạt ngầm về kỳ.

## Nghiệm thu

| Ca | Provider | Kết quả |
| --- | --- | --- |
| Tổng quan | Gemini thật, 1 HTTP, 2.598/327 token vào/ra | API khớp nguyên văn. Web 8.638 ms |
| Thói quen | Gemini thật, 1 HTTP, 2.525/253 token | API khớp nguyên văn. Web 3.715 ms |
| Xu hướng | Gemini thật, 1 HTTP, 3.121/223 token | API khớp nguyên văn. Web 1.395 ms |
| Voice | Gemini thật, 1 HTTP | Provider trả 503. Lượt thoại thất bại với mã provider |
| Voice replay | Phát lại đúng raw Gemini của ca tổng quan | Spring trả và đọc lại văn bản giống từng ký tự. Với ca đối chứng sai số, trả 502 và giữ mã mâu thuẫn khi đọc trạng thái. |

Live chạy trên clone với tài khoản synthetic, model `gemini-flash-lite-latest`. Văn bản DOM khớp nội dung sau khi chuẩn hóa khoảng trắng hiển thị. API Chat và nội dung Voice kiểm trực tiếp theo chuỗi gốc. Tổng cộng 4 provider attempts, không có lượt sinh để sửa hay chấm. Hồi quy đạt 161 test Python với 90 subtest, 22 skip, 77 test Voice với 28 subtest, và 71 test Spring.

[Raw Gemini](../test-results/finai-advisor-verbatim/outputs.jsonl) · [Phản hồi Web](../test-results/finai-advisor-verbatim/web.jsonl) · [Bảng đối chiếu](../test-results/finai-advisor-verbatim/comparison.txt) · [Lượt gọi provider](../test-results/finai-advisor-verbatim/dispatch.jsonl) · [Voice replay](../test-results/finai-advisor-verbatim/voice-replay.json)

## Runtime và rollback

Artifact Python và Spring của bản kiểm thử được dùng cho 1116. Phương án quay về bản ngay trước thay đổi là bỏ override `test-results/finai-advisor-verbatim/compose.1116.yml` rồi tạo lại hai service Python và Spring với danh sách Compose cũ. Dữ liệu, cấu hình Gemini và Web bundle dùng bản đang có.

1116 đã đối chiếu SHA-256 của Spring JAR và ba module Python với artifact nghiệm thu. Backend health và Web HTTP 200. Smoke đăng nhập và WebSocket Voice đạt trạng thái session.ready. Tài nguyên clone đã được dọn theo nhãn project.
