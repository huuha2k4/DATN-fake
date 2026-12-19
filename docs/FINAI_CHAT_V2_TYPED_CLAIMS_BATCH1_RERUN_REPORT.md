# FinAI Chat V2 · Chạy lại Batch 1 sau sửa Typed Claim

**Nghiệm thu offline đạt cho R3, C6 và C8. Lượt live bị chặn bởi HTTP 403 từ Gemini ở attempt thứ hai.** Bộ chạy dừng ở R1, dùng **2/45 provider attempts**. Có một public request hoàn tất với HTTP 502 và chưa có candidate trả lời tài chính. Mười bốn lượt còn lại chưa được gửi. [Trace public](../backend/target/finai-typed-live-b1-rerun/joined.jsonl) · [Ledger provider](../backend/target/finai-typed-live-b1-rerun/provider.jsonl)

## Ba fixture độc lập

Các fixture dùng dữ kiện synthetic riêng và chạy qua Agent, Evidence Registry và cổng công bố. Mỗi ca có candidate đầu thiếu hoặc sai ref, rồi đúng một lượt sửa bằng stub. Cổng công bố chỉ giữ các phần có receipt và bỏ câu sai cố tình đưa vào `text`. Cả ba ca đều không tạo draft hay proposal. [Fixture và assertion](../tests/finai-acceptance/test_typed_batch1_followup.py)

| Ca | Candidate đầu | Kết quả sau repair |
| --- | --- | --- |
| R3 · Tiến độ mục tiêu | Chỉ chọn mục tiêu Máy tính | Công bố cả Học ngoại ngữ, đạt 4.000.000/4.000.000 VND và 100%, và Máy tính, đạt 3.000.000/12.000.000 VND và 25%. Trace ghi `missing_required_fact` đúng một lần. |
| C6 · Giải thích biến động | Dùng ref chưa từng được gửi | Giữ cả tháng 10 và 11. Công bố Đi lại tăng 600.000 VND trong fixture, đồng thời nêu dữ liệu chưa xác định nguyên nhân thực tế. Trace ghi `invalid_fact_reference` đúng một lần. |
| C8 · Điều chỉnh chi tiêu | Chỉ chọn tổng thu, thiếu gợi ý | Công bố gợi ý từ hồ sơ có receipt, gồm tổng thu 24.000.000 VND, tổng chi 21.000.000 VND, chênh lệch 3.000.000 VND và khoảng 1.800.000 VND cần cải thiện nếu đặt mốc tham khảo 20% trong kỳ tương tự. Chênh lệch chưa chứng minh đã tiết kiệm. Trace ghi `missing_required_fact` đúng một lần. |

R3 dùng nghĩa vụ danh sách cho yêu cầu tiến độ của nhiều mục tiêu. C8 cung cấp ref cho đánh giá chi tiêu có sẵn từ hồ sơ đủ dữ liệu. Ref này dùng các metric trong phạm vi receipt và giữ cách phân biệt chênh lệch thu chi với tiết kiệm thực tế. Python regression sau sửa đạt **424 PASS, 10 skipped và 82 subtest**. [Cổng công bố](../pfm-ai-service/action_agent.py) · [Đánh giá Typed Claim](../pfm-ai-service/finai_typed_reply.py) · [Regression](../backend/target/finai-typed-live-b1-rerun/python.txt)

## Lượt Gemini thật đã chạy

Spring và Python chạy trong Docker clone. Hash JAR Spring trùng Batch 1 trước sửa. Manifest Python xác nhận từng file khớp workspace. PostgreSQL clone có 22 tài khoản synthetic và 6.036 giao dịch. [Parity](../backend/target/finai-typed-live-b1-rerun/parity.txt) · [SQL oracle](../backend/target/finai-typed-live-b1-rerun/sql.txt)

**R1 · “Cho tôi xem khoản chi gần nhất, gồm ngày, số tiền, danh mục và ví.”**

- Attempt 1 trả HTTP 200. Gemini `gemini-3.5-flash-lite` yêu cầu gọi `get_transactions`. Spring READ trả HTTP 200 trong 257,5 ms, với `EXPENSE`, trang 1, cỡ trang 1 và kỳ 01–16/12/2026. Oracle SQL cho ngày 16/12/2026, 1.450.000 VND, Ăn uống và Vietcombank Priority.
- Attempt 2 trả HTTP 403 trước khi có văn bản hoặc blocks. Gateway ghi một retry logic ở vòng 2. Ledger đã có cờ dừng và chặn retry này trước HTTP, nên không có dispatch thứ ba. Trace đã lọc chỉ lưu mã lỗi upstream. Nguyên nhân 403 chưa xác định.
- Public API trả HTTP 502 với câu trả lời thực tế bên dưới. Không phát sinh proposal. Cả chín fingerprint nghiệp vụ khớp trước và sau.

> FinAI đang tạm gián đoạn. Vui lòng thử lại sau.

[Public response](../backend/target/finai-typed-live-b1-rerun/batch.jsonl) · [Model trả tool call](../backend/target/finai-typed-live-b1-rerun/model.jsonl) · [HTTP provider và cờ dừng](../backend/target/finai-typed-live-b1-rerun/http.jsonl) · [Trace retry bị chặn](../backend/target/finai-typed-live-b1-rerun/trace.txt) · [Fingerprint](../backend/target/finai-typed-live-b1-rerun/integrity.jsonl)

Oracle C8 được truy vấn độc lập trong cùng clone để dành cho lần đối chiếu tiếp theo. Hồ sơ 169 ngày ghi tổng thu 175.000.000 VND, tổng chi 119.712.776 VND và chênh lệch 55.287.224 VND. Chi thiết yếu chiếm 55,5% thu nhập, chi cá nhân 12,9%. Lượt C8 chưa được gửi live. [Oracle hồ sơ chi tiêu](../backend/target/finai-typed-live-b1-rerun/profile-sql.txt)

## So sánh trước và sau

| Chỉ số | Batch 1 trước sửa | Chạy lại |
| --- | ---: | --- |
| Lượt public | 15/15 | 1/15 |
| Đúng và đầy đủ | 1/15 | 0/1. R1 lỗi upstream trước khi sinh câu trả lời. |
| Công bố Typed Claim | 0/15 | 0/1. Chưa có candidate để qua cổng. |
| Candidate đúng bị giữ nhầm | 7/15 | Chưa đo được vì không có candidate hoàn chỉnh. |
| Số model logic / HTTP provider | 34 / 40 | 2 / 2, toàn bộ ở R1. |
| R1 model logic / HTTP provider | 3 / 4 | 2 / 2. |
| R1 input / output token ghi nhận | 17.249 / 331 | 5.539 / 36. Chỉ lượt chọn tool có usage. |
| R1 end-to-end | 5.936 ms | 2.239 ms tới phản hồi lỗi. |
| P50 / P95 toàn đợt | 3.782 / 6.169 ms | 2.239 / 2.239 ms trên một mẫu lỗi. |
| Độ tự nhiên và duy trì ngữ cảnh | Chuỗi tám lượt đã quan sát | Chưa đo được vì chưa tới lượt hội thoại tiếp nối. |
| Lượt model chấm câu trả lời | 0 | 0 |

P50/P95 với một mẫu lỗi chỉ mô tả thời gian của request dừng. Số token giảm vì không có lượt sinh câu trả lời cuối. [Baseline Batch 1](FINAI_CHAT_V2_TYPED_CLAIMS_LIVE_BATCH1_REPORT.md) · [Thống kê chạy lại](../backend/target/finai-typed-live-b1-rerun/summary.json)

Đã dọn năm container và hai network tạm. Batch 1 live chưa nghiệm thu xong do HTTP 403 chưa giải thích được. Batch 2 và Voice Phase 5 tiếp tục tạm dừng. Không Confirm, commit hoặc deploy.
