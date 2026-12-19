# FinAI Chat V2 · Nghiệm thu Batch 1 sau khi thay Gemini key

**Đã chạy đủ 15 lượt. Có 13 lượt đúng và đầy đủ theo câu hỏi, 1 lượt đúng số liệu nhưng thiếu trọng tâm ngữ cảnh, và 1 lượt lỗi Gemini HTTP 503.** Có 14/15 lượt công bố qua Typed Claim. Batch 1 dùng **23/45 provider attempts**. Kết luận **CONDITIONAL PASS**. Batch 2 chờ phê duyệt. [Kết quả từng lượt và câu trả lời](../backend/target/finai-typed-b1-key-refresh/joined.jsonl)

## Kiểm tra quyền gọi model trên Docker clone

Nạp cấu hình mới từ `.env` vào clone. Cả năm alias cùng bucket `project_a` đều trả HTTP 200 và có candidate với model yêu cầu `gemini-flash-lite-latest`. Model thực tế trả về là `gemini-3.5-flash-lite`. Kết quả xác nhận quyền gọi model của từng key tại thời điểm kiểm tra. Tên bucket chưa xác định project ID hay quyền quản trị trên Google Cloud. [Kết quả probe](../backend/target/finai-typed-b1-key-refresh/health.jsonl)

| Alias | HTTP | Latency HTTP | Dispatch |
| --- | ---: | ---: | ---: |
| `key_1` | 200 | 1.281,46 ms | 1 |
| `key_2` | 200 | 725,10 ms | 1 |
| `key_3` | 200 | 606,35 ms | 1 |
| `key_4` | 200 | 563,68 ms | 1 |
| `key_5` | 200 | 534,19 ms | 1 |

Giữ cùng Redis clone và bộ đếm quota khi chuyển sang Batch 1. Python trong container khớp manifest workspace. JAR Spring có SHA-256 trùng Batch 1 trước đó. PostgreSQL được seed dữ liệu synthetic đến ngày 16/12/2026 và qua cổng kiểm tra 6.036 giao dịch. Bộ chạy đã kiểm tra ngoại tuyến việc chặn dispatch thứ 46 và cờ dừng 403/429 trước khi chạy live. [Python parity](../backend/target/finai-typed-b1-key-refresh/python-parity.txt) · [Spring parity](../backend/target/finai-typed-b1-key-refresh/spring-parity.txt) · [Cổng ngân sách](../backend/target/finai-typed-b1-key-refresh/gates.txt)

## Đối chiếu 15 lượt với PostgreSQL

**Đạt** yêu cầu đúng số liệu, đúng phạm vi và trả đủ nội dung trọng tâm. **Một phần** áp dụng khi các dữ kiện công bố khớp SQL nhưng nội dung chưa theo sát câu hỏi tiếp nối. Số liệu tiền dùng VND. Token trong bảng là input/output do provider báo cáo. [SQL oracle](../backend/target/finai-typed-b1-key-refresh/sql.txt) · [Oracle hồ sơ chi tiêu](../backend/target/finai-typed-b1-key-refresh/profile-sql.txt)

| Ca | Kết quả và đối chiếu | Vòng / dispatch | Token in/out | Latency |
| --- | --- | ---: | ---: | ---: |
| R1 | **Đạt.** Chi gần nhất 1.450.000 ngày 16/12, Ăn uống, Vietcombank Priority. READ EXPENSE đúng kỳ, trang 1 và cỡ trang 1. | 2 / 2 | 13.455 / 186 | 3.294 ms |
| R2 | **Đạt.** Ngân sách tháng 12 hạn mức 7.645.443, đã chi 4.932.544, còn 2.712.899, tỷ lệ 64,52%. | 1 / 1 | 6.484 / 195 | 1.548 ms |
| R3 | **Lỗi upstream.** READ mục tiêu thành công. SQL cho Quỹ du lịch 5.250.000/5.250.000, 100% và Quỹ dự phòng 4.200.000/14.000.000, 30%. Gemini trả 503 ở cả hai attempt vòng 2, nên chưa có câu trả lời tiến độ để chấm. | 2 / 3 | 5.540 / 18 | 3.605 ms |
| R4 | **Đạt.** Lọc nợ phải trả, gốc 5.500.000, gốc đã trả 1.833.333, dư nợ 3.666.667, đáo hạn 30/01/2027. | 2 / 2 | 12.020 / 221 | 2.940 ms |
| R5 | **Đạt.** Ví tiền mặt còn 14.524.998. READ lọc CASH. | 1 / 1 | 5.875 / 83 | 1.364 ms |
| R6 | **Đạt.** Chọn quỹ nhóm được cấp quyền từ danh sách nhóm trước khi đọc số dư 1.800.000. Câu công bố thiếu tên nhóm dù đúng dữ liệu. | 3 / 3 | 20.017 / 97 | 2.675 ms |
| R7 | **Đạt.** Chi tháng 12 đến ngày 16 là 13.606.904. Nhà ở đứng đầu với 6.500.000. Dòng Nhà ở xuất hiện hai lần. | 1 / 1 | 8.853 / 169 | 1.715 ms |
| C1 | **Đạt.** Tổng chi 13.606.904. Nhà ở đứng đầu với 6.500.000, chiếm 47,77%. | 1 / 1 | 8.880 / 172 | 2.337 ms |
| C2 | **Đạt.** Kế thừa yêu cầu tổng chi và danh mục lớn nhất, đổi sang tháng 11. Tổng chi 17.220.448, Nhà ở 6.500.000. | 1 / 1 | 9.494 / 219 | 1.534 ms |
| C3 | **Đạt.** Đổi sang tháng 10 với cùng phạm vi. Tổng chi 17.810.720, Nhà ở 6.500.000. | 1 / 1 | 9.927 / 239 | 1.438 ms |
| C4 | **Đạt.** So sánh hai tháng đủ kỳ. Tháng 11 giảm 590.272 so với tháng 10. Các biến động danh mục được công bố khớp SQL. | 1 / 1 | 15.089 / 411 | 2.163 ms |
| C5 | **Đạt.** Giữ cả hai kỳ. Y tế, sức khỏe tăng nhiều nhất, 584.272. | 1 / 1 | 15.510 / 89 | 1.258 ms |
| C6 | **Đạt.** Giữ đúng biến động 584.272 và nói rõ dữ liệu chưa xác định được nguyên nhân thực tế. Một 503 upstream phục hồi ở attempt thứ hai. | 1 / 2 | 15.376 / 127 | 2.557 ms |
| C7 | **Một phần.** Giữ đúng hai kỳ và các số liệu. Câu yêu cầu chi tiết ngay sau phần Y tế, sức khỏe lại nhận bản tổng quan. SQL có thể đối chiếu mức chi y tế từ 80.000 với 1 giao dịch lên 664.272 với 4 giao dịch. Câu trả lời thiếu chi tiết này. | 1 / 1 | 15.207 / 459 | 1.805 ms |
| C8 | **Đạt.** Đổi sang phân tích hồ sơ 169 ngày, ghi rõ thu 175.000.000, chi 119.712.776, chênh lệch 55.287.224 và gợi ý dành 35.000.000 theo mốc tham khảo 20%. Phân biệt chênh lệch với khoản đã tiết kiệm. | 2 / 2 | 13.714 / 97 | 2.468 ms |

### Ngữ cảnh, Typed Claim và độ tự nhiên

- Chuỗi C1–C8 đổi kỳ, giữ cặp kỳ so sánh và chuyển sang hồ sơ chi tiêu đúng chỗ. C7 cho thấy **giữ phạm vi truy vấn** vẫn có thể đi lệch **đối tượng cần giải thích trong hội thoại**. Trace xác nhận READ đúng hai kỳ và câu trả lời chọn các claim tổng quan. Chưa cô lập được lỗi ở phần duy trì đối tượng hay ở bước model chọn reference. [Trace](../backend/target/finai-typed-b1-key-refresh/trace.txt) · [Model và reference](../backend/target/finai-typed-b1-key-refresh/model.jsonl)
- 14/14 candidate cuối quan sát được qua Typed Claim và khớp SQL ở dữ kiện được công bố. Không ghi nhận candidate đúng hoàn chỉnh bị giữ nhầm. R3 thiếu candidate cuối do lỗi upstream, nên tiến độ hai mục tiêu vẫn chưa được nghiệm thu live. Không dùng kết quả fixture để tính ca này đạt.
- Độ tự nhiên được chấm định tính. C8 có diễn giải và gợi ý cụ thể. Nhiều câu còn ở dạng dòng trường dữ liệu, lặp nhãn kỳ hoặc nội dung. R7 lặp danh mục đứng đầu và C7 liệt kê nhiều số liệu chưa sát câu hỏi. Câu trả lời nguyên văn của từng ca có trong artifact. [Câu trả lời public](../backend/target/finai-typed-b1-key-refresh/batch.jsonl)

## Hiệu năng và ổn định

| Chỉ số Batch 1 | Trước sửa | Sau thay key và chạy lại |
| --- | ---: | ---: |
| Lượt public hoàn tất | 15/15 | 15/15 |
| Đúng và đầy đủ | 1/15 | 13/15 |
| Công bố Typed Claim | 0/15 | 14/15 |
| Candidate đúng bị giữ nhầm | 7/15 lượt | 0/14 candidate cuối quan sát được |
| Latency public P50 / P95 | 3.782 / 6.169 ms | 2.163 / 3.605 ms |
| Vòng logic Gemini / provider dispatch | 34 / 40 | 21 / 23 |
| Lượt dùng đúng một vòng logic | — | 10/15 |
| Token input / output | 204.336 / 5.100 | 175.441 / 2.782 |
| Vòng Gemini chỉ chấm câu trả lời | 0 | 0 |

P50/P95 dùng nearest rank trên 15 mẫu public, gồm cả R3 lỗi. Token sau sửa dựa trên 20 response Gemini có usage, trong đó 33.476 input token được báo là cache read. Có 16 lần READ. Ba HTTP 503 đều là `UNAVAILABLE`. Với R3, hai attempt ở vòng trả lời đều lỗi. Với C6, lần thử lại của chính sách 503 hiện hành thành công. Không gặp HTTP 403 hay 429. Tổng cả probe và Batch 1 là 28 dispatch. So sánh phản ánh lần chạy thực tế với key pool đã thay đổi và trạng thái provider từng thời điểm, nên chưa tách được mức cải thiện riêng do code. [Thống kê](../backend/target/finai-typed-b1-key-refresh/summary.json) · [Ledger HTTP](../backend/target/finai-typed-b1-key-refresh/http.jsonl) · [Baseline](FINAI_CHAT_V2_TYPED_CLAIMS_LIVE_BATCH1_REPORT.md)

Đã dọn năm container và hai network của clone, không còn tài nguyên mang nhãn của đợt chạy. Fingerprint chín bảng nghiệp vụ khớp trước/sau. Không có proposal, Confirm, sửa source nghiệp vụ, commit hoặc deploy. Dừng tại Batch 1 để chủ dự án xem xét lỗi R3 và giới hạn C7 trước khi phê duyệt Batch 2. [Fingerprint](../backend/target/finai-typed-b1-key-refresh/integrity.jsonl) · [Dọn clone](../backend/target/finai-typed-b1-key-refresh/docker-cleanup.txt)
