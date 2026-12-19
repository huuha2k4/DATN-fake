# FinAI Chat V2 — Sửa lỗi sau nghiệm thu READ qua Web

**Đạt kiểm tra offline trong phạm vi bản sửa. Chất lượng hội thoại và mục tiêu dưới 4 giây trên Web vẫn chờ nghiệm thu live.** Bản sửa đang ở workspace. Không gửi yêu cầu đến Gemini, không nạp bản mới lên stack cổng 16530, không Confirm, commit hoặc deploy.

## Nguyên nhân và kiểm chứng trước/sau

| Ca | Bằng chứng trước sửa | Kết quả sau sửa |
| --- | --- | --- |
| C15 · Số mục tiêu và tổng tiền đã góp | Router nhận từ “góp” như lệnh ghi và tạo draft. Trace có 0 READ, 0 Gemini. Oracle là 2 mục tiêu và 9.450.000 VND đã góp. | Bộ phân loại tách câu hỏi thông tin khỏi mệnh lệnh. Ca đối chứng hỏi số mục tiêu và tiền đã góp chỉ chọn `get_goals`. Câu ra lệnh góp tiền vẫn đi WRITE. |
| C25 · Liệt kê mục tiêu | Gemini gửi `status=IN_PROGRESS` và bỏ sót mục tiêu đã hoàn thành. | Câu hỏi danh sách rõ ràng đọc `get_goals` trước Gemini, không tự thêm status. Fixture có cả mục tiêu đang thực hiện và đã hoàn thành. Một READ, một lượt Gemini stub. |
| A2–A3 · Hỏi kỳ tiếp nối | Pilot A2 tốn ba lượt, có một lần lỗi schema trước khi READ tháng 11. A3 tốn hai lượt, READ tháng 10 sau lượt đầu. | Dùng kỳ có trong query focus và kỳ mới trong câu hỏi để đọc trước. Trace stub của lượt hỏi tháng trước có một READ trước model, một lượt Gemini, 0 byte catalog và 0 repair. Ca “so sánh hai tháng đó” dùng cặp tháng 10–11 từ query focus. |
| B8–B11 · Số ví, số dư, ví tiền mặt | B9–B11 bắt đầu với `priorReads=0`. B9 bị giữ với `unsupported_financial_value`; tổng SQL là 117.227.224 VND. Trace không lưu candidate bị giữ. | Câu hỏi danh sách/số dư rõ ràng lấy danh sách được cấp quyền trước. Có bộ lọc CASH khi câu hỏi hoặc ngữ cảnh hợp lệ chỉ rõ ví tiền mặt. Tái hiện riêng lỗi phép cộng với toàn bộ ví VND: 17.000 + 6.000 được công bố là 23.000, 24.000 bị chặn. Kết quả từ tập thiếu một ví cũng bị chặn. Chưa kết luận bản gốc B9 đúng từng câu chữ. |
| C12 · Đếm ngân sách | Model nhận dữ liệu hai cấp, trả 7 kế hoạch và 2 kế hoạch có hiệu lực. Oracle cấp khoản là 21 khoản, 6 khoản có hiệu lực. Payload ghi 31.205 token đầu vào. | Câu hỏi đếm mặc định được cấp chỉ tiêu theo khoản danh mục. Câu hỏi nêu rõ kế hoạch dùng chỉ tiêu cấp kế hoạch. Fixture 1 kế hoạch / 3 khoản kiểm tra projection và việc chặn số 1 nếu được dùng để trả câu đếm theo khoản. |
| C13–C14 · Ngân sách tháng và vượt hạn mức | Bộ lọc tháng chỉ đọc ba dòng của kế hoạch tháng 12. Oracle có thêm ba dòng thuộc kế hoạch quý IV giao với kỳ hỏi. | Với câu hỏi khoản theo danh mục, READ theo khoảng 01–31/12 và cho phép Backend trả các kế hoạch giao kỳ. Fixture xác nhận tham số ngày gửi đến Backend. SQL và câu trả lời của bản mới cần xác nhận lại trên clone. |
| C21 · Năm giao dịch gần nhất | Tool đọc đúng trang năm bản ghi. Validator từng dùng tổng toàn bộ làm đối chứng duy nhất cho câu nói về số bản ghi trên trang. Trace không lưu nguyên văn câu bị giữ. | Fixture có 5 giao dịch chi trên trang đầu và tổng 19. Chấp nhận “Dưới đây là 5 giao dịch chi gần nhất”, chặn câu nói tổng cộng 5 giao dịch và câu đổi chiều từ chi sang thu. |
| C23 · Số dư và trợ cấp ví trẻ | READ đầu chưa mang ngày của khoản trợ cấp nên cần READ bổ sung. | Nhận diện “trợ cấp” trong luồng chỉ đọc ví trẻ để đưa kỳ vào READ đầu. Cần xác nhận số lượt và kết quả qua Web. |
| A4–A6 · Reload và so sánh | Phiên thử nghiệm đã đổi sau reload. Ba lượt cũ không dùng để chấm khả năng kế thừa kỳ. | Harness dùng ID do POST đầu trả, yêu cầu GET đúng ID sau reload và kiểm ID trong POST tiếp nối. Chromium mock xác nhận hai hội thoại trùng tiêu đề vẫn chọn đúng phiên, còn POST thiếu ID bị chặn trước dispatch. |
| C20, C24 · Phân tích tổng quan và 50/30/20 | C20 có dữ liệu từ hai READ và bị giữ sau repair. C24 dùng hồ sơ chi tiêu toàn lịch sử cho câu hỏi theo tháng. Thiếu nguyên văn candidate trước khi công bố. | Chưa xác nhận chặn nhầm ở hai ca này. `get_spending_profile` chưa có tham số kỳ. Cần thu câu trả lời có kiểm soát và đối chiếu phạm vi dữ liệu trước khi quyết định mở rộng. |

[Báo cáo Web READ](FINAI_CHAT_V2_WEB_READ_REPORT.md) · [Tiến trình từng lượt](../test-results/finai-plain-text/web-live-read/metrics.json) · [Phản hồi hiển thị](../test-results/finai-plain-text/web-live-read/web.json) · [Oracle SQL](../test-results/finai-plain-text/web-live-read/oracle.json)

## Công bố và thông báo lỗi

- Câu Gemini vượt kiểm chứng được công bố nguyên văn. Bản sửa hỗ trợ hai dữ kiện có căn cứ từ Backend là tổng số dư VND của tập ví đầy đủ và số lượng bản ghi trong trang có receipt. Kiểm tra số liệu, kỳ, receipt và Final Authorization vẫn áp dụng. Kiểm chứng nhẹ chưa thể bảo đảm mọi nhận định định tính trong văn bản tự do.
- Câu ngoài tài chính dùng thông báo giới hạn phạm vi. Yêu cầu vượt quy tắc hoặc tiết lộ nội bộ nhận thông báo an toàn riêng. Thiếu evidence, thiếu quyền công bố, nguồn READ hỏng và lỗi provider được phân biệt. Từ chối truy cập dữ liệu từ biên Spring trả HTTP 403 với thông báo cố định trên Web/Mobile. 403 từ provider không được gắn mã từ chối truy cập dữ liệu. Hệ thống vẫn dùng mã provider/transport cho hết quota, giới hạn tần suất, timeout và lỗi kết nối.
- Chuỗi receipt và quyền kiểm tra lại ở Spring, WRITE nhiều lượt, proposal PENDING và Confirm giữ nguyên. System Prompt, cửa sổ năm tin nhắn, danh mục tool, Groq và Speechify không đổi.

## Hiệu năng

| Phép đo cũ | Số mẫu | P50 | P95 |
| --- | ---: | ---: | ---: |
| HTTP Web, chỉ các lượt HTTP 200 của batch READ cũ, gồm ca sai phiên và trả lời bị giữ | 20 | 2.941 ms | 9.451 ms |
| Provider, các HTTP dispatch thật đã lọc | 45 | 1.283 ms | 3.803 ms |
| Router, trace cũ | 21 | 1,560 ms | 8,640 ms |
| HTTP READ Spring, trace cũ | 23 | 38,596 ms | 179,221 ms |

Trace mới ghi riêng `router`, `tool_http`, `gemini_round`/`provider_attempt`, `conversation_check`, `conversation_repair` và thời gian chuẩn bị publication trong Python qua `conversation_validation`. Spring ghi `spring_final_authorization` để tách phép kiểm quyền khỏi span `spring_persistence` của toàn transaction. Kích thước context, READ, catalog và token được ghi bằng số liệu tổng hợp. Điểm cải thiện offline là thứ tự READ → model và số lượt model. Các percentile hiện có là mốc đối chiếu từ bản cũ, bản mới chưa có số đo live.

## Hồi quy

- Replay ba candidate Gemini nguyên văn từ trace 01:25 bằng đúng READ đã lưu. Ba candidate vẫn vượt kiểm tra số liệu và số lượng. Script kiểm tra ba câu trả lời của pilot cũng đối chiếu đúng ba kỳ, danh mục, tỷ trọng, số giao dịch và tổng thu SQL. Không có lượt provider mới.
- Python chạy offline trong container không gắn mạng. Bộ nghiệm thu, P1, Action Agent, Gateway và kết nối có 461 test đạt. Hai test Redis của Gateway cần Redis cô lập nên không chạy trong lượt này. Các test WRITE nhiều lượt và receipt nằm trong nhóm hồi quy.
- Spring chạy 15 test chọn lọc cho client, quyền receipt, draft, context, thời gian và catalog. Web build thành công. Test Chromium reload dùng HTTP mock. Bộ chuyển lỗi Web/Mobile đã đối chứng bằng phản hồi 403 synthetic có chuỗi nội bộ.

## Đề xuất nghiệm thu live

Đề xuất **15 lượt chat READ qua Playwright, tối đa 24 provider attempts** tính cả retry và lỗi. Chạy lại 6 lượt tổng chi, hai kỳ tiếp nối, so sánh, danh mục tăng và chi tiết sau reload. Chạy thêm 3 lượt danh sách ví, tổng ví và tiền mặt. Dùng 6 lượt còn lại cho đếm khoản ngân sách, liệt kê ngân sách giao kỳ, vượt hạn mức, danh sách mục tiêu, 5 giao dịch chi gần nhất và phân tích chi tiêu theo kỳ.

Dùng snapshot synthetic và các câu đối chứng đã lưu. Ghi câu trả lời được công bố, bằng chứng SQL, các mốc thời gian từng tầng, số vòng, token, schema lỗi và các lần repair. Tính tỷ lệ dưới 4 giây trên nhóm câu hỏi thông thường trả lời đúng và đầy đủ. Dừng nếu chạm ngân sách, gặp 403 chưa rõ nguyên nhân, 429, sai số tài chính nghiêm trọng hoặc vượt quyền. Ngân sách này chưa được sử dụng.
