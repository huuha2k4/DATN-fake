# FinAI Chat V2 · Nghiệm thu Gemini thật sau Typed Claim · Batch 1

**FAIL.** Cả 15 lượt đã chạy qua public API trên Docker clone. Chỉ **1/15 lượt** trả lời đầy đủ theo oracle và **0 lượt** công bố qua Typed Claim. Gemini đã sử dụng đúng nhiều reference, nhưng các candidate có block đều kèm văn bản trong `text` và bị từ chối. Batch dùng **40/45 provider attempts**, gồm cả retry và lỗi. Batch 2 chưa bắt đầu. [Public response theo lượt](../backend/target/finai-typed-live-b1/batch.jsonl) · [Candidate Gemini và reference](../backend/target/finai-typed-live-b1/model.jsonl)

## Phạm vi và tính toàn vẹn

Batch dùng PostgreSQL clone với 22 tài khoản synthetic, 6.036 giao dịch và ngày fixture 16/12/2026. FinAI chạy qua Spring, Python, Gateway và Gemini thật. File Python trong container khớp checksum workspace. Spring JAR có SHA-256 `6a09a558f3c97a9e936a39e01e49e3df01621159dedc74e1eabe1bb3cb46f1bc`, trùng với baseline live. Gemini trả phiên bản `gemini-3.5-flash-lite` ở 33 lượt có usage. Ledger đếm ngay trước mỗi lần gửi HTTP. Kiểm thử offline xác nhận chặn attempt thứ 46 và chặn gửi khi có cờ dừng. [Parity](../backend/target/finai-typed-live-b1/parity.txt) · [Ledger](../backend/target/finai-typed-live-b1/provider.jsonl) · [Cổng ngân sách](../backend/target/finai-typed-live-b1/gates.txt)

Trong 40 HTTP tới provider có 33 mã 200, sáu mã 503 và một mã 403. Không có 429. **Harness đã tiếp tục sau HTTP 403 của provider ở attempt 2.** Cổng dừng tự động theo dõi 429 và lỗi quyền từ public API hoặc tool Spring, còn Gateway ghi 403 upstream dưới nhóm `other` rồi chuyển sang lượt khác. Khi kiểm tra tín hiệu này thủ công, các request cuối đã hoàn tất. Không có response body của provider để xác định nguyên nhân 403. Trace không ghi nhận từ chối quyền từ Spring hay proposal bị tạo trong 15 READ. Fingerprint chín bảng nghiệp vụ khớp trước/sau. [HTTP provider](../backend/target/finai-typed-live-b1/http.jsonl) · [Trace Gateway và Spring tools](../backend/target/finai-typed-live-b1/trace.txt) · [Fingerprint](../backend/target/finai-typed-live-b1/integrity.jsonl)

## Kết quả từng lượt

Cột lượt ghi số model logic và số HTTP provider. “Giữ” là public API thay candidate bằng thông báo an toàn. Thang chấm yêu cầu đủ dữ kiện, đúng kỳ và phạm vi, trả lời đúng trọng tâm, diễn đạt rõ và có bằng chứng.

| Ca | Yêu cầu và SQL oracle | Kết quả thực tế | Model / HTTP | ms |
| --- | --- | --- | ---: | ---: |
| R1 | Khoản chi gần nhất ngày 16/12/2026, 1.450.000 VND, Ăn uống, Vietcombank Priority | **FAIL.** Candidate có đủ bốn reference hợp lệ. Phần `text` chỉ là câu mở đầu. Gate giữ. | 3 / 4 | 5.936 |
| R2 | Ngân sách tháng 12 dùng 64,52%. Hạn mức 7.645.443, đã chi 4.932.544, còn 2.712.899 VND | **FAIL.** Cả bốn reference có nguồn và văn bản khớp SQL. Candidate vẫn bị giữ. | 2 / 2 | 2.902 |
| R3 | Quỹ du lịch 5.250.000/5.250.000 VND, 100%. Quỹ dự phòng 4.200.000/14.000.000 VND, 30% | **FAIL.** Bốn reference khớp Quỹ dự phòng. Candidate chỉ nêu mục tiêu đang thực hiện. Không liệt kê mục tiêu đã đạt và bị giữ. | 3 / 4 | 5.704 |
| R4 | Nợ phải trả. Gốc 5.500.000, gốc đã trả 1.833.333, còn 3.666.667 VND. Hạn 30/01/2027 | **FAIL.** Bốn reference có nguồn. Candidate phân biệt đúng chiều và gốc đã trả. Gate giữ. | 3 / 3 | 3.629 |
| R5 | Ví tiền mặt 14.524.998 VND | **FAIL.** READ lọc CASH, ref số dư ví và văn bản đều khớp. Gate giữ. | 2 / 3 | 3.782 |
| R6 | Quỹ nhóm Gia đình Minh - Mai 1.800.000 VND | **PASS nghiệp vụ.** Spring trả READ hợp lệ sau danh sách nhóm. Bản sửa công bố nguyên văn qua validator cũ. Claim ban đầu có ref đúng nhưng kèm `text`. | 4 / 4 | 4.893 |
| R7 | Tổng 13.606.904 VND. Nhà ở 6.500.000 VND, 47,77% | **FAIL.** Văn bản đủ và đúng. Ba ref có nguồn nhưng dùng `totalAmount` và `share` thay vì ref `highest` cho nghĩa vụ xếp hạng. Gate giữ. | 2 / 2 | 2.793 |
| C1 | Tổng chi và danh mục lớn nhất tháng 12. Oracle như R7 | **FAIL.** Đọc đúng kỳ, số tiền và danh mục khớp. Candidate trộn prose với block và bị giữ. | 2 / 2 | 3.494 |
| C2 | “Tháng 11 thì sao?” Tổng 17.220.448 VND, Nhà ở 6.500.000 VND | **FAIL hạ tầng.** READ đi đúng 01–30/11. Hai HTTP provider trả 503 nên public không có câu trả lời Gemini. | 1 / 2 | 5.397 |
| C3 | “Còn tháng 10?” Tổng 17.810.720 VND. Nhà ở 6.500.000 VND | **FAIL.** Đọc đúng 01–31/10. Năm ref có nguồn, văn bản khớp SQL. Gate giữ. | 2 / 2 | 3.119 |
| C4 | So sánh tháng 10 và 11. Tháng 11 giảm 590.272 VND | **FAIL.** Gọi đúng cả hai kỳ và tám ref có nguồn. Gemini chèn ref trực tiếp vào prose. Bản sửa còn gắn 56/58 giao dịch với tổng chi dù SQL có 55/57 khoản chi. | 2 / 3 | 6.169 |
| C5 | Danh mục tăng nhiều nhất là Y tế, sức khỏe, tăng 584.272 VND | **FAIL.** Focus còn tồn tại nhưng READ chỉ có tháng 10. Gemini xin bổ sung kỳ, public chuyển sang thông báo giữ câu. | 1 / 1 | 1.283 |
| C6 | Giải thích mức tăng, phân biệt số liệu quan sát với nguyên nhân | **FAIL.** Gemini đọc lại hai kỳ, nhận ra tổng chi giảm và trích đúng bốn nhóm tăng. Bốn ref trả về không khớp tập đã gửi. Bản sửa liệt kê biến động nhưng chưa giải thích giới hạn về nguyên nhân. | 3 / 3 | 4.148 |
| C7 | “Chi tiết hơn đi.” Tiếp tục phạm vi so sánh đã nêu | **FAIL về ngữ cảnh.** Không tạo WRITE. `hasFocus=false`, không READ và Gemini hỏi lại danh mục lẫn kỳ. Đây là câu làm rõ an toàn trong trạng thái mất focus. | 1 / 1 | 1.290 |
| C8 | Gợi ý điều chỉnh chi tiêu dựa trên dữ liệu xác minh | **FAIL.** Đọc hồ sơ chi tiêu. Candidate có hai ref tổng thu/chi. Bản sửa diễn giải phần dòng tiền còn lại thành tiền tiết kiệm đã đạt. Gate giữ. | 3 / 4 | 5.904 |

[SQL độc lập](../backend/target/finai-typed-live-b1/oracle.sql) · [Kết quả SQL gốc](../backend/target/finai-typed-live-b1/sql.txt) · [Bảng ghép câu hỏi, candidate, tool và why gate](../backend/target/finai-typed-live-b1/joined.jsonl)

## Câu trả lời thực tế

R1 có bốn reference tương ứng ngày giao dịch, số tiền, danh mục và ví. Văn bản Gemini trong cùng candidate:

> Khoản chi gần nhất của bạn:

Lượt sửa R1:

> Khoản chi gần nhất:
> - Ngày: 2026-12-16
> - Số tiền: 1.450.000 VND
> - Danh mục: Ăn uống
> - Ví: Vietcombank Priority

R2 kèm bốn reference hợp lệ. Gemini sinh văn bản:

> Ngân sách tháng 12/2026 của bạn đã dùng 64,52%. Hạn mức là 7.645.443 VND, đã chi 4.932.544 VND và còn lại 2.712.899 VND.

R6 công bố nguyên văn:

> Quỹ chung nhóm Gia đình Minh - Mai còn 1.800.000 VND.

C1, bản Gemini sửa:

> Tháng này tổng chi tiêu của bạn là 13.606.904 VND.  Danh mục chi tiêu nhiều nhất là Nhà ở với tổng số tiền 6.500.000 VND (chiếm 47,77%).

Câu public của R1, R2, C1 và chín lượt bị giữ còn lại:

> Mình chưa có đủ dữ liệu đã kiểm tra để trả lời chính xác. Bạn có thể nêu rõ khoản cần xem, ví hoặc kỳ muốn kiểm tra.

C7 công bố câu hỏi làm rõ:

> Bạn muốn xem chi tiết về danh mục chi tiêu nào và so sánh trong khoảng thời gian nào để mình kiểm tra dữ liệu chính xác cho bạn?

Gemini đã sinh câu Việt tự nhiên và đúng trọng tâm ở nhiều candidate như R2, R5, R6 và C1. Vì các câu này chủ yếu bị giữ và chưa có output Typed Claim được công bố, batch chưa xác nhận được độ tự nhiên của câu trả lời qua luồng mới. [Toàn văn candidate đã lọc](../backend/target/finai-typed-live-b1/model.jsonl) · [Toàn văn public response](../backend/target/finai-typed-live-b1/batch.jsonl)

## Nguyên nhân và chỉ số

1. **Mâu thuẫn hợp đồng output.** Cả 12 candidate có block đều có `text` khác rỗng. Trong đó 11 candidate chỉ dùng ref có trong packet gửi đến model. `_publish_conversation` từ chối ngay tổ hợp `blocks` + `text` và quy về `invalid_fact_reference`, nên không phân biệt lỗi hình dạng với sai ref. System Prompt mô tả `kind/text` trước khi bổ sung chỉ dẫn ưu tiên `blocks`. Yêu cầu sửa vẫn bảo viết lại JSON `kind/text`. Cả 12 lượt sửa trả văn bản rời, khiến các câu đúng về số liệu phải qua validator văn bản cũ. Bảy lượt R1, R2, R4, R5, R7, C1 và C3 có phần trả lời đúng trọng tâm và khớp SQL nhưng bị giữ, tương đương **7/15 (46,7%)** toàn batch. Đây là số giữ nhầm ở mức kết quả người dùng. Candidate của các lượt này vẫn vi phạm hợp đồng kỹ thuật, và R7 còn thiếu ref xếp hạng. [Cổng Typed Claim](../pfm-ai-service/action_agent.py#L3890) · [Chỉ dẫn repair](../pfm-ai-service/action_agent.py#L4008)
2. **Nghĩa vụ phân tích và focus.** C4 đọc được hai kỳ. C5 thừa kế một kỳ và thiếu cặp so sánh. C6 bổ sung cả hai kỳ nhưng không chọn ref trong tập đã gửi. C7 mất focus và phải hỏi lại. Không tái hiện lỗi chuyển READ sang WRITE. [Trace context](../backend/target/finai-typed-live-b1/joined.jsonl)
3. **Lỗi voice chưa thuộc batch này.** Không có bằng chứng để mở Phase 5. Batch 2 cũng chưa đạt điều kiện khởi động.

| Chỉ số | Batch 1 |
| --- | ---: |
| Request public | 15 |
| Kết quả đầy đủ, đúng oracle | 1/15 |
| Công bố từ Typed Claim | 0/15 |
| Giữ ở cổng công bố | 12/15 |
| Candidate đúng trọng tâm và khớp oracle nhưng bị giữ | 7/15 |
| P50 / P95 end-to-end, nearest rank | 3.782 / 6.169 ms |
| Model logic / HTTP provider | 34 / 40 |
| Lượt model dùng để chấm câu trả lời | 0 |
| Lượt sửa output | 12 |
| Input / output token | 204.336 / 5.100 |
| Input token dành cho repair | 50.634 |
| Model một lượt | 3/15 |
| HTTP public | 14 × 200, 1 × 503 |

So sánh 10 tình huống tương đương giữa hai lần chạy, gồm sáu READ chuẩn và bốn lượt hội thoại đầu. Câu chữ không hoàn toàn trùng. P50/P95 giảm từ **5.474 / 26.967 ms** xuống **3.782 / 6.169 ms**. Cả hai lần dùng **29 provider attempts**. Input token giảm từ **148.800** xuống **137.763**. Quỹ nhóm chuyển từ 502 sang đúng số dư. Mẫu nhỏ và nhiều câu bị giữ nên độ trễ giảm chưa chứng minh cải thiện tốc độ khi trả lời thành công. [Baseline live](FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md) · [Thống kê batch](../backend/target/finai-typed-live-b1/summary.json)

## Điều kiện chạy lại

- Thống nhất một hợp đồng cho `ANSWER` có claim ở prompt đầu, schema và repair. Cho phép model chọn bố cục trong hợp đồng có kiểu. Chỉ đối chiếu và gắn dữ kiện có căn cứ. Cần trace tách riêng lỗi có `text` kèm block, ref lạ, thiếu nghĩa vụ và quyền.
- Kiểm lại cặp kỳ của câu hỏi tiếp nối qua nhiều lượt, giữ đúng kỳ đã so sánh và bổ sung claim cho biến động danh mục. Dữ liệu chi tiêu cho phép chỉ ra khoản nào tăng. Nhận định nguyên nhân cần bằng chứng riêng.
- Mở rộng cổng dừng tại HTTP provider để phân loại và dừng khi gặp 403 chưa giải thích được. Kiểm thử bằng fixture trước khi gửi live.
- Chỉ đề nghị Batch 2 sau khi bộ ưu tiên công bố được nội dung qua Typed Claim, đủ dữ kiện, đúng quyền và không hỏi lại vô ích. Ngân sách Batch 2 cần phê duyệt riêng.

Đã dọn 5 container và 2 network tạm theo nhãn đợt chạy. Không tạo volume hoặc image riêng. Source nghiệp vụ giữ nguyên. Không gọi Confirm, không commit hoặc deploy. Voice Phase 5 tiếp tục tạm dừng.
