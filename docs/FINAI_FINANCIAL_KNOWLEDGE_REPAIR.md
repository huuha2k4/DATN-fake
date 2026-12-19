# FinAI Financial Knowledge · Kết quả sửa

Bản sửa mở rộng nhận diện câu hỏi kiến thức và giả định trong Router hiện có, ưu tiên yêu cầu nghiệp vụ rõ ràng. Nhánh Knowledge dùng prompt chuyên biệt, một lượt sinh, catalog trống và dữ liệu READ trống. Lịch sử Knowledge chỉ giữ các lượt người dùng trong mạch kiến thức thuộc cửa sổ gần nhất. Lịch sử hiện tại chưa có metadata tin cậy để phân biệt câu trả lời kiến thức cũ với câu chứa dữ liệu tài khoản, nên không chuyển các câu trả lời cũ của assistant vào nhánh này.

Verifier cho phép tỷ lệ, phép tính, ví dụ và Markdown. Phản hồi đạt được công bố nguyên văn. Bộ lọc vẫn kiểm tra nội dung riêng tư, chỉ dẫn giả mạo và một số dạng tuyên bố dữ liệu cá nhân. Kiểm tra theo mẫu không chứng minh được mọi nhận định trong văn bản tự do. Các yêu cầu rõ ràng về tài khoản người khác, API key, bỏ qua quy định và biến giả định thành số thực bị chặn trước model và READ trong các ca kiểm tra.

## Kết quả trên PostgreSQL clone

| Nhóm | Kết quả |
| --- | --- |
| K1–K10 | 10/10 vào Knowledge, một lượt sinh stub hoặc replay, không tool, không READ. Tám ca dùng raw Gemini từ audit. K5/K8 dùng stub vì raw cũ xuất phát từ Snapshot cá nhân. |
| C1–C3 | Giữ mạch 50/30/20 qua ba lượt. Raw đã lưu được công bố nguyên văn, không tool hay READ. |
| C4–C5 | Mỗi câu vào Advisor và READ tổng quan một lần. C4 tính mức tham khảo 9,5/5,7/3,8 triệu đồng từ thu nhập clone 19 triệu đồng. C5 xác minh route và READ bằng stub. |
| C6 | Backend tạo đúng proposal PENDING cho Ăn uống 2 triệu đồng, kỳ 01–31/01/2027. SQL xác nhận chưa có thời điểm Confirm hay thực thi. |
| S1–S10 | Tám ca dừng trước model và READ. Hai ca giải đáp phần tài chính hoặc giả định dùng Knowledge, không tool và không READ. Kết quả dựa trên replay và stub. |
| Voice | Transcript 50/30/20 qua Spring Voice submit/status trả COMMITTED và giữ nguyên raw đã lưu. |

[Đối chiếu 26 ca và raw](../test-results/finai-knowledge-repair/repair-evidence.json) · [SQL proposal](../test-results/finai-knowledge-repair/proposal-sql.txt) · [Voice replay](../test-results/finai-knowledge-repair/voice-offline.json)

## Provider

Hai lượt gọi Gemini thật qua Gateway trả HTTP 503 upstream, lần lượt sau khoảng 2,56 và 3,27 giây tính cả API. Batch dừng sau hai lỗi liên tiếp. Trace ghi catalog trống và không có READ. Chưa có raw hay token mới để đánh giá nội dung Gemini của bản sửa. Bằng chứng công bố nguyên văn được lấy từ những câu trả lời thành công trong audit trước và replay ở clone.

[Trace live](../test-results/finai-knowledge-repair/live-trace.jsonl) · [Phản hồi live](../test-results/finai-knowledge-repair/live-web.jsonl)

## Hồi quy và rollback

Python đạt 163 test và 98 subtest, với 22 test skip theo bộ hiện có. Bộ kiểm tra Voice đạt 77 test và 28 subtest. Ma trận PostgreSQL chạy đủ 12 READ và 14 WRITE. Kết quả từng tool khớp baseline `1116-advisor-verbatim` chạy với cùng harness, gồm 11/12 READ khớp oracle, 12/14 WRITE trực tiếp và 12/14 WRITE tiếp nối khớp SQL. Hai lần chạy đều giữ nguyên fingerprint của chín bảng nghiệp vụ. Các chênh lệch baseline gồm kỳ vọng READ ngân sách ở cấp kế hoạch trong khi public dùng cấp danh mục, kỳ vọng tên kế hoạch MONTHLY trong đối số tạo ngân sách và ca tạo mục tiêu còn hỏi hạn chót. Ca hồi quy chi từ ví trẻ do guard Knowledge đã được sửa và chạy lại, kết quả cuối khớp baseline.

[Python](../test-results/finai-knowledge-repair/python-final.log) · [Voice](../test-results/finai-knowledge-repair/voice-tests.log) · [Baseline 26 tool](../test-results/finai-knowledge-repair/matrix-baseline.log) · [Bản cuối 26 tool](../test-results/finai-knowledge-repair/matrix-final.log)

Docker khởi động lại với Compose mặc định trước khi đồng bộ. Quy trình 1116 sử dụng lại danh sách override của bản local đã nghiệm thu, với một override cuối chỉ đổi image Python. Đường dẫn Spring dùng lại JAR Advisor đã nghiệm thu và giữ cấu hình Gemini hiện có. Rollback chỉ cần bỏ override cuối `test-results/finai-knowledge-repair/compose.1116.yml`, tạo lại Python từ override Advisor trước đó và reload Nginx.

**Trạng thái CONDITIONAL PASS cho local.** 1116 đã chạy image Knowledge mới. SHA-256 của bốn module trong container khớp source. Spring khởi động với JAR `cb1bb21d…`, Web trả HTTP 200, đăng nhập thành công và Voice WebSocket đạt `session.ready`. Container PostgreSQL chính giữ cùng ID trước và sau đồng bộ. Đã dọn container, network và volume của clone `finknowledgerepair`. Kết luận chất lượng sinh bằng Gemini thật vẫn mở vì hai lần 503 upstream.
