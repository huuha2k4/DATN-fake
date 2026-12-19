# FinAI Chat V2 — Nghiệm thu READ qua Web

**Đã quan sát đủ 12/12 tool READ bằng Playwright và Gemini thật.** Trong 22 ca sau pilot có **8 PASS, 3 PARTIAL, 6 FAIL**, 3 ca so sánh bị loại vì sai phiên thử và 2 ca dừng ở trần batch. Kết quả 3/3 của pilot được giữ làm mốc riêng. Nhóm so sánh theo đúng ngữ cảnh hai tháng vẫn cần nghiệm thu lại. [Pilot trước đó](FINAI_CHAT_V2_WEB_PILOT_REPORT.md)

Stack synthetic cổng 16530 dùng `minh_father`; riêng ca ví trẻ đăng nhập bằng `bin_kid`. Hai module sản phẩm và System Prompt giữ nguyên. Không Confirm, không mở batch WRITE hay Voice. Sau khi lấy log đã tháo bộ đếm tạm và khởi động lại entrypoint `main:app`.

## Kết quả từng ca

Cột thời gian là HTTP Resource Timing đo trong trình duyệt. Tất cả câu hỏi, phản hồi nguyên văn, thời gian hiển thị đo bởi Playwright, token vào/ra, tham số READ đã lọc, số lượt và mã kiểm tra nằm trong artifact từng ca. Ảnh mang mã tương ứng `A4.png` đến `A25.png`. [Kết quả từng lượt](../test-results/finai-plain-text/web-live-read/metrics.json) · [Web nguyên văn](../test-results/finai-plain-text/web-live-read/web.json) · [SQL nghiệp vụ](../test-results/finai-plain-text/web-live-read/oracle.json) · [SQL kỳ và danh mục](../test-results/finai-plain-text/web-live-read/cashflow.txt)

| Ca | Kết quả | HTTP ms | Gemini thật | Đối chiếu và nguyên nhân |
| --- | --- | ---: | ---: | --- |
| A4 · So sánh hai tháng đó | Không chấm | 8.077 | 3 | Reload sau lỗi khởi động làm mất lựa chọn hội thoại pilot. Request không có ID hội thoại, tool lấy tháng 12 và 11. Câu bị giữ với `unsupported_financial_value`. |
| A5 · Danh mục tăng nhiều nhất | Không chấm | 11.446 | 5 | Nối vào phiên thử sai kỳ của A4. Có hai HTTP 503 từ provider và một lần sửa câu. Lượt công bố bị giữ. |
| A6 · Chi tiết hơn | Không chấm | 7.687 | 2 | Cùng phiên thử sai ngữ cảnh, câu bị giữ vì `unsupported_financial_value`. |
| A7 · Đề xuất tiết kiệm | Dừng ở trần batch | 93 | 0 | R1 đã dùng 10/10 lượt còn lại. Lỗi HTTP 503 ở Web phát sinh sau khi bộ đếm chặn dispatch. |
| B8 · Có bao nhiêu ví và gồm những ví nào | PASS | 3.302 | 3 | Đủ bốn tên ví và đúng cả bốn số dư. Có một vòng sửa trước công bố. |
| B9 · Tổng số dư tất cả ví | FAIL | 3.807 | 3 | SQL **117.227.224 VND**. Một READ tài khoản đã chạy nhưng câu bị giữ trước và sau sửa với `unsupported_financial_value`. |
| B10 · Ví có số dư lớn nhất | PASS | 2.253 | 2 | Vietcombank Priority, **78.366.228 VND**, đúng SQL. |
| B11 · Còn ví tiền mặt | Dừng ở trần batch | 1.187 | 1 | Đã READ ví, sau đó R2 chạm trần 9/9 trước lượt model kế tiếp. SQL ví tiền mặt **14.464.998 VND**. |
| C12 · Có bao nhiêu ngân sách | FAIL | 3.130 | 1 | Trả 7 kế hoạch và 2 kế hoạch còn hiệu lực, đúng cấp kế hoạch. Chỉ tiêu mặc định theo System Prompt là số khoản theo danh mục, SQL có **21 khoản**, trong đó **6 khoản đang hiệu lực**. |
| C13 · Liệt kê ngân sách tháng này | PARTIAL | 1.784 | 1 | Đủ ba dòng của kế hoạch tháng 12 và đúng hạn mức/đã chi/còn lại. Không nêu ba dòng thuộc kế hoạch quý IV chồng kỳ. Tool dùng bộ lọc `month=12`. |
| C14 · Ngân sách đã vượt hạn mức | PARTIAL | 1.434 | 1 | Kết luận không khoản nào vượt đúng với snapshot. Phạm vi trả lời chỉ kiểm ba dòng tháng, chưa rõ ba dòng quý còn hiệu lực. |
| C15 · Số mục tiêu và tổng đã góp | FAIL | 85 | 0 | UI bật câu hỏi làm rõ “Bạn muốn ghi nhận số tiền bao nhiêu?”. Không READ hoặc gọi Gemini. SQL có **2 mục tiêu**, tổng tích lũy **9.450.000 VND**. |
| C16 · Nợ chưa trả hết | PASS | 2.125 | 2 | Không có khoản chưa trả hết, SQL có hai khoản đều `PAID_OFF`. |
| C17 · Số lịch giao dịch định kỳ | PASS | 2.470 | 2 | Ba lịch đang hoạt động, tên và ngày kế tiếp đều khớp. |
| C18 · Nhóm tài chính tham gia | PASS | 2.782 | 2 | Một nhóm Gia đình Minh - Mai, 4 thành viên và 2 ví trẻ. |
| C19 · Danh mục chi tiêu | PASS | 1.252 | 1 | Đủ 15 danh mục theo SQL. |
| C20 · Phân tích tình hình tài chính | FAIL | 9.451 | 3 | READ tổng quan và hồ sơ chi tiêu đã chạy. Câu trả lời bị giữ trước và sau repair. |
| C21 · Năm giao dịch chi gần đây | FAIL | 4.214 | 3 | Tool đọc đúng `pageSize=5`, `transactionType=EXPENSE`. Câu bị giữ với `unsupported_record_count`. Không có candidate đầy đủ để khẳng định chặn nhầm. |
| C22 · Quỹ Gia đình Minh - Mai | PASS | 3.099 | 3 | **1.800.000 VND**, đúng nhóm và SQL. |
| C23 · Số dư ví và trợ cấp tháng này | PASS | 2.424 | 2 | **400.000 VND** số dư, **300.000 VND** trợ cấp, đúng kỳ 01–17/12/2026 và tài khoản trẻ em. |
| C24 · Chi tháng này theo 50/30/20 | FAIL | 6.057 | 3 | Đã gọi `get_spending_profile` nhưng tool không nhận tham số kỳ và hồ sơ tính trên toàn bộ lịch sử. Câu bị giữ với `unsupported_financial_value`. |
| C25 · Danh sách mục tiêu và tiến độ | PARTIAL | 1.908 | 2 | Ca bổ sung đã gọi `get_goals`. Trả đúng Quỹ dự phòng 4.200.000/14.000.000 VND. Filter `IN_PROGRESS` bỏ mục tiêu Quỹ du lịch đã hoàn thành. |

Lúc đầu tệp cấu hình của bộ đếm tạm thừa một dấu ngoặc kép nên Python chưa khởi động. Bốn lượt Web nhận 503 trước khi gửi Gemini. Sau khi sửa cấu hình thử và tải lại trang, phiên pilot chưa được chọn lại, làm sai ngữ cảnh A4–A6. Các lượt này vẫn tính vào ngân sách, nhưng không dùng để kết luận hệ thống hiểu sai hai kỳ của pilot. [Lượt lỗi trước provider](../test-results/finai-plain-text/web-live-read/setup-errors.json)

## Hiệu năng, số vòng và nguyên nhân theo nhóm

- **45/50 HTTP Gemini ở phần còn lại**, tổng cùng pilot **51/56**. Có 43 lần HTTP 200, hai lần HTTP 503 từ provider và hai retry đều thuộc A5. R1/R2/R3/R4 dùng lần lượt **10/10, 9/9, 9/14, 17/17**. Không gặp 403/429. Tổng token phần mới **345.914 vào** và **9.793 ra**. [Sổ đếm HTTP](../test-results/finai-plain-text/web-live-read/dispatch.jsonl)
- **P50 HTTP Web 2.941 ms, P95 9.451 ms** trên 20 lượt HTTP 200, gồm cả câu bị giữ hoặc sai ý định và ba lượt sai phiên. Provider P50 **1.283 ms**, P95 **3.803 ms** trên 45 dispatch. HTTP 200 không phải tiêu chí thành công nghiệp vụ. [Metrics](../test-results/finai-plain-text/web-live-read/metrics.json)
- **Fast Path và ngữ cảnh.** B9–B11 có hội thoại B nhất quán, nhưng mỗi lượt bắt đầu với `priorReads=0` và lấy ví sau khi đã gọi Gemini. C23 Fast Path có READ ví ban đầu nhưng thiếu khoảng ngày để tính trợ cấp, nên cần thêm một READ. C12 trả lời một vòng nhưng tiêu thụ **31.205 input token**, cần tách vấn đề kích thước nguồn khỏi số vòng. Ca A2 của pilot cũng thiếu READ trước model. Không dùng A4–A6 để kết luận Fast Path bỏ sót ngữ cảnh vì browser đã mở nhầm phiên.
- **Schema tool.** Batch READ mới không ghi nhận lỗi `tool_schema` kiểu sai trường. A2 của pilot có một lỗi trường ngoài schema. C13–C14, C24 và C25 liên quan chọn phạm vi hoặc giới hạn schema nghiệp vụ, khác lỗi gửi trường lạ.
- **Kiểm tra đầu ra.** B9, C20, C21 và C24 có READ hợp lệ nhưng cuối cùng không công bố sau repair. Trace chỉ ghi mã lỗi. Cần tái hiện có quan sát candidate nếu muốn phân loại cụ thể sai giá trị, sai đơn vị, thiếu bằng chứng hay hệ thống giữ nhầm. B8 sửa một lượt rồi công bố đúng.

Ưu tiên khi tối ưu một lần là đối chiếu routing READ/WRITE cho C15, chuẩn bị đúng READ theo ý định đã có cho B9–B11 và C23, rồi xử lý phạm vi chỉ tiêu ngân sách/mục tiêu và đo giảm token cho các ca đếm. Sau đó tái hiện có kiểm soát nhóm bị giữ ở output và chạy lại A4–A7 trong đúng hội thoại trước khi kết luận phần so sánh. Chưa thay đổi verifier hay System Prompt. [Tham số READ](../test-results/finai-plain-text/web-live-read/reads.jsonl) · [Trace Python](../test-results/finai-plain-text/web-live-read/trace.log)
