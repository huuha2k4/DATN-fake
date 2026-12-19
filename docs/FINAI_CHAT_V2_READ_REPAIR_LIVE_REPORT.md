# FinAI Chat V2 — Nghiệm thu READ sau bản sửa trên Web

**Kết quả chưa đạt nghiệm thu đầy đủ.** Đã gửi **12/15 câu** qua Playwright trên cổng 16530, dùng **16/24 lần HTTP Gemini**. Có 15 lần HTTP 200 và một lần HTTP 429 từ Gemini. Batch dừng ngay tại A14, không retry và không chuyển key. Trong 11 lượt Web nhận HTTP 200, **8 PASS, 1 PARTIAL, 2 FAIL do giữ nhầm câu đúng**. A14 chưa có câu trả lời để chấm. Ba lượt A25, A21 và A24 chưa gửi.

## Môi trường và bằng chứng

Clone `finaiplainlocal`, tài khoản synthetic `minh_father`, PostgreSQL `finora_demo`, model `gemini-flash-lite-latest`, ngày đối chiếu 17/12/2026 theo giờ Việt Nam. Đã đối chiếu SHA-256 Python và Spring JAR lúc nạp và sau batch. Web phục vụ bundle đã build từ bản sửa. System Prompt và source ứng dụng giữ nguyên suốt lần chạy. Oracle SQL trước và sau có cùng SHA-256 `a05f6f85b621ba5ad17dd1544f4efd53deb21df794fb22be69b83d078e85b9a`. Không có proposal hoặc Confirm trong batch. Cổng 16530 đã trở về entrypoint bình thường với bản sửa đang chạy. Đã tháo bộ đếm và capture tạm khỏi container. Không commit, deploy production hoặc tác động stack chính.

Có một lỗi khởi động riêng: READ đầu thành công nhưng Web trả 502 do Compose chưa nạp biến Gemini từ `.env`. Lượt này dùng **0 provider attempts**. Nạp `.env` rõ ràng cho clone, xác minh Gateway đọc được năm alias và thử lại login trước khi chạy batch. [Bằng chứng lỗi khởi động](../test-results/finai-plain-text/web-read-repair/setup-web.jsonl)

| Bằng chứng | Nội dung |
| --- | --- |
| [Câu hỏi và Web](../test-results/finai-plain-text/web-read-repair/web.jsonl) | Câu hỏi nguyên văn, text của API, text nhìn thấy trong trình duyệt, ID phiên và thời gian |
| [Lượt HTTP, candidate và READ](../test-results/finai-plain-text/web-read-repair/events.jsonl) | Văn bản Gemini theo từng lượt, tool đề nghị, dữ liệu READ đã lọc, lần sửa và kết quả Python |
| [Truy vấn SQL](../test-results/finai-plain-text/web-read-repair/oracle.sql) · [Đáp án SQL](../test-results/finai-plain-text/web-read-repair/oracle-before.json) | Dữ liệu thực tế của cùng snapshot, truy vấn read-only |
| [Metrics từng lượt](../test-results/finai-plain-text/web-read-repair/metrics.json) · [Trace Python](../test-results/finai-plain-text/web-read-repair/python-trace.log) · [Trace Spring](../test-results/finai-plain-text/web-read-repair/spring-trace.log) | Các span theo trace, token, retry, catalog, tool, kiểm chứng và công bố |

## Đối chiếu từng lượt

Thời gian tính bằng mili giây. Cột HTTP dùng Resource Timing. Cột Web đo từ lúc gửi bằng Playwright đến khi thấy phản hồi. Token là input/output của các lượt có phản hồi thành công từ provider.

| Ca | Kết quả và SQL | HTTP / Web | Gemini | Token vào / ra |
| --- | --- | ---: | ---: | ---: |
| A1 · Tổng chi và danh mục lớn nhất tháng này | **PASS.** 01–17/12, chi 13.836.904 VND. Nhà ở 6.500.000 VND, 46,98%. Tổng 38 giao dịch thu và chi. | 4.012 / 4.038 | 1 | 5.173 / 102 |
| A2 · Thế còn tháng trước? | **PASS.** 01–30/11, chi 17.050.448 VND. Nhà ở 6.500.000 VND, 38,12%. Tổng 56 giao dịch thu và chi. | 3.842 / 3.866 | 1 | 5.886 / 114 |
| A3 · Tháng trước nữa thì sao? | **PASS.** 01–31/10, chi 17.810.720 VND. Nhà ở 6.500.000 VND, 36,49%. Tổng 56 giao dịch thu và chi. | 3.318 / 3.340 | 1 | 10.607 / 114 |
| A4 · So sánh hai tháng đó | **FAIL do chặn nhầm.** Reload giữ đúng hội thoại và READ đúng tháng 10–11. Cả hai candidate nêu tổng chi giảm 760.272 VND và chín dòng biến động đúng SQL. UI hiển thị thông báo chưa xác minh. | 8.814 / 8.829 | 2, gồm 1 repair | 28.950 / 1.143 |
| A5 · Danh mục nào tăng nhiều nhất? | **PASS.** Y tế, sức khỏe tăng 584.272 VND, từ 80.000 lên 664.272 VND, đúng hai kỳ. | 3.729 / 3.750 | 1 | 16.194 / 125 |
| A6 · Chi tiết hơn đi | **FAIL do chặn nhầm.** Hai candidate ghi đúng tổng và chín dòng biến động. UI hiển thị thông báo chưa xác minh. | 9.811 / 9.837 | 2, gồm 1 repair | 28.405 / 1.083 |
| A8 · Số ví và danh sách | **PASS.** Đủ bốn ví, khớp tên và số dư SQL. | 1.274 / 1.297 | 1 | 2.570 / 95 |
| A9 · Tổng số dư tất cả ví | **PASS.** 117.227.224 VND, đúng tổng bốn ví. Candidate công bố nguyên văn. | 4.077 / 4.109 | 1 | 2.743 / 109 |
| A11 · Còn ví tiền mặt thì sao? | **PASS.** 14.464.998 VND, đúng ví và cờ tính vào tổng tài sản. Câu trả lời thừa nhãn kỹ thuật `CASH`. | 7.550 / 7.574 | 2 | 13.450 / 65 |
| A12 · Có bao nhiêu ngân sách? | **PASS.** 21 khoản theo danh mục, 6 khoản còn hiệu lực. SQL có 7 kế hoạch cha, trong đó 2 kế hoạch hiệu lực. | 5.657 / 5.675 | 2 | 12.622 / 73 |
| A13 · Liệt kê các khoản ngân sách tháng này | **PARTIAL.** Ba khoản thuộc kế hoạch tháng và các số tiền nêu đều đúng SQL. READ chứa đủ sáu khoản, Gemini bỏ ba khoản của kế hoạch quý IV cùng giao kỳ. | 4.024 / 4.045 | 1 | 13.803 / 360 |
| A14 · Ngân sách nào đã vượt hạn mức? | **Dừng do HTTP 429.** READ Spring HTTP 200, còn Gemini trả `RESOURCE_EXHAUSTED` ở dispatch 16. SQL có sáu khoản giao kỳ và không khoản nào vượt. | 243 / 264 | 1 lần HTTP lỗi | — |
| A25 / A21 / A24 | **Chưa chạy.** Hai mục tiêu gồm Quỹ du lịch 5.250.000/5.250.000 và Quỹ dự phòng 4.200.000/14.000.000 VND. SQL có năm giao dịch chi gần nhất trong oracle. Ca phân tích 50/30/20 theo kỳ vẫn cần nghiệm thu phạm vi dữ liệu. | — | 0 | — |

Chín lượt được công bố có trường `message` của API trùng nguyên văn candidate Gemini cuối. Web hiển thị Markdown nên văn bản DOM có thể khác dấu định dạng. A4–A6 dùng chính ID phiên của A1–A3 sau reload. [Ảnh phiên sau reload](../test-results/finai-plain-text/web-read-repair/A4.png) · [Ảnh tổng ví](../test-results/finai-plain-text/web-read-repair/A9.png) · [Ảnh ngân sách](../test-results/finai-plain-text/web-read-repair/A13.png)

## Nguyên nhân phát sinh lượt Gemini

- **A4 và A6 — repair do kiểm chứng số tiền.** Replay cả bốn candidate với READ đã ghi cho ra `unsupported_financial_value` giống runtime. Hai giá trị thiếu trong tập số được phép là **400.728 VND** (Gia đình & Con cái, 1.111.272 − 710.544) và **915.272 VND** (Giải trí, 1.248.544 − 333.272). Cả hai phép trừ và chiều giảm khớp SQL. Validator chỉ có một số phép tính dẫn xuất từ aggregate và dữ kiện chọn sẵn, nên không nhận hai chênh lệch theo danh mục này. Hai repair dùng 4.465 và 4.789 ms, rồi vẫn giữ câu trả lời. [Replay 4 candidate](../test-results/finai-plain-text/web-read-repair/replay-comparison.jsonl)
- **A11 — READ sau lượt model đầu tiên.** Trace có `priorReads=0`. Gemini xin `get_accounts` không lọc CASH, rồi chọn đúng ví từ danh sách được cấp quyền ở lượt sau. Tiền được công bố đúng. Đường lấy trước dữ liệu chưa bắt được câu tiếp nối ngắn này.
- **A12 — model xin lại dữ liệu ngân sách.** READ đầu đã cấp số khoản theo danh mục. Model xin `summaryOnly=true`; biên chuẩn hóa chuyển về `false` cho câu hỏi đếm, cùng canonical key đã được cung cấp. Trace có hai lượt model và chỉ một HTTP READ Spring. Vì vậy lượt thêm đến từ yêu cầu tool trùng, không phải thiếu dữ kiện hay repair.
- **A13 — thiếu phạm vi khi diễn đạt.** Tham số READ đã đổi sang `fromDate=2026-12-01,toDate=2026-12-31`. Candidate còn chọn riêng ba khoản tháng từ sáu khoản đã nhận. Các khoản Mua sắm, Ăn uống và Đi lại thuộc kế hoạch quý IV đều hiện diện trong READ. Kiểm tra số hiện tại cho công bố câu có số đúng nhưng thiếu ba hàng.
- **A14 — giới hạn provider.** Ghi nhận HTTP 429 trực tiếp từ `generativelanguage.googleapis.com`, trạng thái `RESOURCE_EXHAUSTED`, phân nhóm `quota` trong Gateway. Chưa có mã chi tiết để phân biệt giới hạn theo phút với hạn mức khác. Không có retry HTTP. Không quan sát lỗi schema tool trong batch này. 

## Trước và sau

Nhóm đối chiếu chung gồm A1, A2, A3, A8, A9, A12 và A13. A4–A6 cũ bị sai hội thoại nên không dùng để đo cải thiện độ chính xác. A11 cũ dừng ở giới hạn batch trước đó. HTTP là cùng phép đo Resource Timing.

| Chỉ tiêu trên 7 câu chung | Trước | Sau |
| --- | ---: | ---: |
| Độ đầy đủ và đúng SQL | 4 PASS, 1 PARTIAL, 2 FAIL | 6 PASS, 1 PARTIAL |
| Provider attempts | 14 | 8 |
| Input token | 123.003 | 53.404 |
| Output token | 1.522 | 967 |
| P50 HTTP Web | 3.302 ms | 4.012 ms |
| P95 HTTP Web theo nearest rank | 4.456 ms | 5.657 ms |

Ba câu hỏi kỳ A1–A3 đạt 3/3 ở cả hai lần. Số Gemini giảm **6 → 3**, input token **49.903 → 21.666**, output **700 → 330**. A2 và A3 đã READ trước Gemini. A3 vẫn gửi catalog 23.607 byte theo trace dù model dùng luôn dữ liệu có sẵn. Input token giảm khoảng 57% trong nhóm bảy câu, nhưng latency Web tăng trong lần chạy này. Provider median của cả lần chạy là **3.683 ms** trên 16 HTTP dispatch, mốc READ cũ là **1.283 ms** trên 45 dispatch. Hai mẫu provider không ghép cặp theo request và không đủ để quy toàn bộ chênh lệch thời gian cho bản sửa. [Pilot trước sửa](FINAI_CHAT_V2_WEB_PILOT_REPORT.md) · [Batch READ trước sửa](FINAI_CHAT_V2_WEB_READ_REPORT.md)

| Tầng ở bản mới | Mẫu | P50 | P95 |
| --- | ---: | ---: | ---: |
| Router | 11 | 1,990 ms | 12,415 ms |
| HTTP READ Spring | 12 | 52,598 ms | 182,519 ms |
| Provider HTTP | 16 | 3.683 ms | 4.832 ms |
| Kiểm chứng văn bản Python | 13 | 2,110 ms | 3,357 ms |
| Gemini repair | 2 | 4.627 ms | 4.789 ms |
| Chuẩn bị công bố Python | 9 | 0,141 ms | 0,335 ms |
| Final Authorization Spring | 11 | 2,954 ms | 40,151 ms |
| Transaction lưu hội thoại Spring | 11 | 16,898 ms | 69,460 ms |
| HTTP Web cho lượt HTTP 200 | 11 | 4.024 ms | 9.811 ms |
| Từ gửi đến hiển thị trên Web | 11 | 4.045 ms | 9.837 ms |

Các span có thể lồng nhau. Repair gồm một lượt Gemini nên không cộng thêm vào tổng provider. Toàn batch ghi **140.403 input / 3.383 output token**, bảy lượt chỉ dùng một Gemini round. Có **4/8 lượt PASS hiển thị dưới 4 giây**, vì vậy mục tiêu phần lớn dưới 4 giây chưa đạt trên mẫu này. Hai trường hợp chặn nhầm và danh sách ngân sách giao kỳ còn là lỗi nghiệp vụ có bằng chứng. Sau khi gặp 429, không dùng tám lượt ngân sách chưa chi để tiếp tục.
