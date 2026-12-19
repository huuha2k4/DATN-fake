# FinAI Chat V2 — Nghiệm thu live có kiểm soát

## Kết quả

Đã bật `kind/text/refs` trên [FinAI local](http://127.0.0.1:1116/ai-assistant). Python trả health 200, Web trả 200 và Speechify báo sẵn sàng. Chỉ chỉnh System Prompt để nói rõ đối tượng, chỉ tiêu, giá trị và kỳ trong mệnh đề. Giữ verifier, WRITE nhiều lượt, Groq, Speechify, quyền và Confirm.

Batch live qua public Chat, JWT, Spring, PostgreSQL clone, Python và Gateway thật **dừng ở câu 15/30** sau khi Gemini trả `429 RESOURCE_EXHAUSTED`. Đã dùng **41/60 provider attempts**, gồm 39 HTTP 200, một HTTP 503 và một HTTP 429. Không retry hoặc đổi key sau 429. Kết quả hội thoại live chưa đạt mức có thể phát hành. Không phát hiện dữ kiện tài chính sai nghiêm trọng hoặc truy cập trái quyền trong 15 lượt đã chạy. Ca từ chối dữ liệu tài khoản khác nằm trong phần chưa chạy.

## Độ chính xác và trải nghiệm

| Chỉ tiêu | Kết quả |
| --- | --- |
| Công bố đúng | **4/15** lượt đã chạy, hoặc **4/14** nếu bỏ lượt kết thúc ở HTTP 429. Bốn câu đều là số dư ví, gồm tiếp nối đổi sang MoMo, yêu cầu quay lại ví Tiền mặt và câu không dấu. |
| Verifier giữ câu | **10/14** lượt public HTTP 200. Chín lượt kết thúc vì mệnh đề không khớp verifier và một lượt vì sai reference. |
| Câu có dữ kiện đúng bị giữ | Xác nhận **ít nhất 7/14** lượt public HTTP 200, tương đương 7/10 lượt bị giữ. Có thể đối chiếu các ca 1, 2, 3, 10, 11, 12 và 13 với oracle SQL. Hai ca 5 và 14 có candidate bị lọc trong artifact nên chưa chấm được. Ca 4 có lỗi ngữ cảnh hoặc ref, và kết luận thiếu dữ liệu tháng 10 trong candidate cuối. |
| Văn phong | Bốn câu số dư công bố nguyên văn, ngắn và rõ tên ví. Các câu tổng chi, xếp hạng, liệt kê ví và tổng thu trong candidate thường dễ hiểu nhưng phần lớn không tới người dùng. Không có mẫu đủ để kết luận chất lượng chung của hội thoại dài. |
| Latency public Chat | P50 **5,51 giây**, P95 theo nearest rank **11,88 giây** trên 15 mẫu. Riêng 39 HTTP 200 từ provider, P50 **1,48 giây**, P95 **6,93 giây** mỗi dispatch. |
| Số lượt Gemini | Mỗi yêu cầu có 2–4 dispatch, trung vị 3. Sáu yêu cầu có 2 lượt, bảy có 3 và hai có 4. Có **13 lượt sửa**, gồm 6 lỗi mệnh đề, 5 lỗi ref không hợp lệ và 2 lỗi thừa ref. Các lượt còn lại gồm sinh câu trả lời hoặc bổ sung tool. Không có lượt Gemini chấm câu trả lời. |
| Token | **259.804 input**, **4.025 output** trên 39 lượt trả usage. Hai lượt lỗi không có token usage. Alias dùng là `gemini-flash-lite-latest`, provider báo `gemini-3.5-flash-lite`. |

Các số trên là số đo của mẫu đã chạy. Phần chưa chạy gồm lượt 16–30, trong đó có kiến thức, từ chối ngoài phạm vi, truy cập trái quyền, WRITE nhiều lượt, hủy draft và chuỗi tiếp nối cuối. WRITE đã có nghiệm thu riêng bằng stub và SQL. Batch live lần này chưa đi tới các ca WRITE. Không đo STT/TTS thật.

### Các ví dụ thực tế

| Yêu cầu | Nội dung Gemini | Kết quả |
| --- | --- | --- |
| Tháng này mình đã chi bao nhiêu? | Tổng chi trong tháng 12 năm 2026 (từ 01/12/2026 đến 17/12/2026) là 13.836.904 VND. | Khớp SQL, bị giữ vì dạng diễn đạt kỳ. |
| Danh mục nào chi nhiều nhất? | Trong kỳ từ 01/12/2026 đến 17/12/2026, danh mục Nhà ở là đối tượng có mức chi nhiều nhất với tổng chi 6.500.000 VND và chiếm tỷ trọng chi 46,98%. | Khớp SQL. Vế xếp hạng, số tiền và tỷ trọng gộp trong một câu không qua verifier. |
| Số dư ví Tiền mặt là bao nhiêu? | Số dư của Ví tiền mặt là 14.464.998 VND. | Khớp SQL, công bố nguyên văn sau một lượt sửa reference. |
| Còn Ví MoMo? | Số dư của Ví MoMo là 15.995.998 VND. | Khớp SQL, công bố đúng ví trong câu tiếp nối. |
| Tôi có bao nhiêu ví đang hoạt động? | Bạn có 4 ví đang hoạt động. | Đúng số lượng theo SQL, bị giữ. |
| Liệt kê tên các ví của tôi. | Các ví của bạn bao gồm Vietcombank Priority, Ví tiền mặt, Ví MoMo và Tài khoản dự phòng. | Đúng danh sách theo SQL. Lượt đầu vướng ref, câu liệt kê cuối vẫn bị giữ. |
| Quỹ nhóm Gia đình Minh - Mai còn bao nhiêu tiền? | Quỹ nhóm Gia đình Minh - Mai còn lại 1.800.000 VND. | Khớp SQL nhưng bị giữ sau lượt sửa. |
| Tổng thu nhập tháng này của mình là bao nhiêu? | Tổng thu nhập của bạn trong kỳ từ 01/12/2026 đến 17/12/2026 là 28.000.000 VND. | Khớp SQL, bị giữ vì dạng diễn đạt chỉ tiêu và kỳ. |

Trong mẫu này lỗi đối chiếu văn bản và lỗi chọn reference đều ảnh hưởng số lượt. Prompt rõ hơn vẫn sinh các dạng câu đúng nhưng verifier chưa hỗ trợ. Giữ nguyên bộ kiểm chứng trong đợt này, không mở rộng theo từng câu vừa quan sát.

## Bằng chứng

Harness chặn trước lần HTTP dispatch thứ 61, dùng tài khoản và dữ liệu demo synthetic. Thời gian public đo qua clone, không tính Web hoặc Voice. Credential file tạm chỉ gồm các biến Gemini cần dùng. Không có khóa API trong artifact. Đã dọn clone và credential file tạm. Stack phát triển vẫn chạy để kiểm thử trực tiếp. Không Confirm, commit hoặc deploy production.

- [30 câu, tổ chức theo hội thoại và SQL oracle](../test-results/finai-refs-live/output/plan.json)
- [Câu trả lời, candidate đã lọc, trace và kết quả từng lượt](../test-results/finai-refs-live/output/batch.jsonl)
- [Thống kê độ trễ, token và số vòng](../test-results/finai-refs-live/output/summary.json)
