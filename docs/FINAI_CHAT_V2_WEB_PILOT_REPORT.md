# FinAI Chat V2 — Pilot Gemini thật qua Web cổng 16530

**Chất lượng 3/3 PASS. Hiệu năng chưa đạt mục tiêu.** Playwright đã gửi ba câu qua giao diện Web trong cùng một hội thoại, bằng tài khoản `minh_father` trên PostgreSQL synthetic `finora_demo`. Ba phản hồi công bố nguyên văn sau kiểm tra, khớp SQL về kỳ, tổng chi, thứ hạng và tỷ trọng danh mục, số giao dịch và tổng thu nhập có nêu. Dùng **6/8 lượt Gemini thật**, tất cả HTTP 200. [Phản hồi lưu nguyên văn](../test-results/finai-plain-text/web-live-pilot/transcript.jsonl) · [SQL danh mục](../test-results/finai-plain-text/web-live-pilot/sql-oracle.txt) · [SQL thu, chi và số giao dịch](../test-results/finai-plain-text/web-live-pilot/sql-summary.txt)

| Lượt | Kỳ SQL và kết quả hiển thị | HTTP từ trình duyệt | Thao tác Playwright đến khi thấy câu trả lời | Gemini | Token vào / ra | Retry / repair câu trả lời |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A1 · Tháng này đã chi bao nhiêu, danh mục nào cao nhất? | 01–17/12/2026 · **13.836.904 VND** · Nhà ở **6.500.000 VND, 46,98%**, 1 khoản chi | 4.456 ms | 6.477 ms | 1 | 9.686 / 182 | 0 / 0 |
| A2 · Thế còn tháng trước? | 01–30/11/2026 · **17.050.448 VND** · Nhà ở **6.500.000 VND, 38,12%**, 1 khoản chi | 3.746 ms | 7.791 ms | 3 | 22.948 / 293 | 0 / 0 |
| A3 · Tháng trước nữa thì sao? | 01–31/10/2026 · **17.810.720 VND** · Nhà ở **6.500.000 VND, 36,49%**, 1 khoản chi | 2.610 ms | 4.625 ms | 2 | 17.269 / 225 | 0 / 0 |

Tổng **49.903 token vào** và **700 token ra**. HTTP trình duyệt đo bằng Resource Timing, P50 **3.746 ms**, P95 **4.456 ms** theo nearest rank. Mốc Playwright gồm thời gian công cụ thao tác, P50 **6.477 ms**, P95 **7.791 ms**. Mẫu ba lượt chưa đủ để ước lượng ổn định các percentile. Cả hai phép đo P50 đều cao hơn mục tiêu **2,5 giây**. [Metrics Web](../test-results/finai-plain-text/web-live-pilot/browser-metrics.json)

## Truy vết số vòng

- **A1** lấy `get_financial_overview` bằng Fast Path trước khi gọi model. 352 ms READ, sau đó một lượt Gemini khoảng 3.384 ms. [Ảnh A1](../test-results/finai-plain-text/web-live-pilot/A1.png)
- **A2** nhận diện đúng `contextual_read` nhưng bắt đầu với 0 READ đã chuẩn bị. Lượt Gemini đầu gửi một trường ngoài schema tool và bị từ chối trước khi chạy SQL. Lượt thứ hai sửa lời gọi tool và READ tháng 11 trong 45 ms. Lượt thứ ba sinh câu trả lời. Đây là một lần sửa tham số tool. Trace chỉ ghi số trường lạ nên chưa xác định được tên trường. [Ảnh A2](../test-results/finai-plain-text/web-live-pilot/A2.png)
- **A3** cũng bắt đầu bằng 0 READ. Gemini yêu cầu một READ tháng 10 trong 44 ms rồi trả lời ở lượt thứ hai. Không có lần sửa schema hay sửa câu trả lời. [Ảnh A3](../test-results/finai-plain-text/web-live-pilot/A3.png)

Cả ba READ dùng `sections=["cashflow"]`, `groupBy="day"` và `timezone="Asia/Ho_Chi_Minh"` với ngày đầu và cuối kỳ tương ứng. Mỗi ca thực hiện đúng một READ. A2 và A3 đọc bổ sung sau khi gọi model. Gemini dùng alias cấu hình `gemini-flash-lite-latest`. [Tham số READ](../test-results/finai-plain-text/web-live-pilot/reads.jsonl) · [Sổ dispatch](../test-results/finai-plain-text/web-live-pilot/dispatch.jsonl) · [Trace Python](../test-results/finai-plain-text/web-live-pilot/python-trace.log) · [Trace Spring](../test-results/finai-plain-text/web-live-pilot/spring-trace.log)

Đã tháo bộ đếm HTTP tạm và trả stack 16530 về `main:app`. Không sửa source sản phẩm, không thử WRITE hay Voice trong pilot, và chưa mở batch tiếp theo.
