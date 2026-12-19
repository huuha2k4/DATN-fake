# Financial Advisor · Chất lượng câu trả lời trên 1116

## Nguyên nhân

Prompt trước yêu cầu Gemini gửi danh sách mã chỉ tiêu, nhận định và lời khuyên tách riêng. Python giải mã JSON, loại cả đoạn nhận định có chữ số, rồi ghép một danh sách số liệu theo thứ tự của backend. Bộ lọc văn bản khi đó nhận biết một số định danh nhạy cảm nhưng vẫn cho phép mã như `current.income`. Bộ dựng câu trả lời cũng chọn một số chỉ tiêu mặc định dù model không chọn. Chuỗi này giải thích việc câu trả lời tách lời khuyên khỏi số liệu và lộ mã. File fixture trước sửa cho thấy danh sách backend được nối ở cuối. Runtime 1116 không lưu raw candidate của ba lượt người dùng báo lỗi, nên không thể phục hồi chính xác câu nào do Gemini viết và câu nào bị loại ở từng lượt đó. [Ví dụ Web trước sửa](../test-results/finai-advisor-contract/web-offline.jsonl)

## Bản sửa

Advisor gửi tên và giá trị chỉ tiêu, đơn vị, kỳ, phạm vi và độ phủ. Gemini viết câu trả lời đầy đủ bằng tiếng Việt. Python giữ nguyên văn khi đạt kiểm tra, loại riêng câu có định danh nội bộ, nội dung không an toàn hoặc giá trị không đối chiếu được, và giữ các câu hợp lệ. Receipt và Final Authorization tiếp tục ràng buộc nội dung công bố. Model dùng một lượt sinh, với catalog trống. Bộ lọc nhẹ kiểm tra số gắn đơn vị, làm tròn, một số mâu thuẫn rõ và tuyên bố khả năng chi trả thiếu căn cứ. Bộ lọc không chứng minh được mọi quan hệ giữa số liệu với danh mục, kỳ hoặc mệnh đề định tính trong văn bản tự do.

## Bằng chứng đối chiếu

Chạy ba câu trong cùng hội thoại trên Playwright và PostgreSQL clone với tài khoản synthetic. Gateway sử dụng `gemini-flash-lite-latest`, tổng cộng 3 lượt HTTP, tất cả HTTP 200. API khớp nguyên văn ba đầu ra Gemini. Giao diện giữ cùng nội dung, với khoảng trắng được trình bày theo HTML.

| Câu hỏi | Đối chiếu | Gemini | Web | Token vào / ra |
| --- | --- | ---: | ---: | ---: |
| Tình hình tài chính hiện tại của tôi như thế nào? | Thu 19.000.000 đ, chi 7.186.542 đ, chênh lệch 11.813.458 đ trong 01–17/12 | 2.096 ms | 2.496 ms | 2.673 / 540 |
| Thói quen chi tiêu của tôi có vấn đề gì không? | Ăn uống 3.494.950 đ, 48,63% tổng chi trong 01–17/12. Gemini phân biệt nhóm tiện ích với nhóm chi linh hoạt. Gợi ý từ lượt này còn khái quát. | 1.608 ms | 1.810 ms | 2.646 / 302 |
| Trong ba tháng gần đây, tôi đang cải thiện hay chi tiêu nhiều hơn? | Chi 01–17/12 cao hơn cùng kỳ tháng trước 882.177 đ, tương đương 13,99%. Gemini cũng nêu số của tháng 10 và tháng 11 đã đóng. | 7.451 ms | 7.645 ms | 3.290 / 463 |

Lượt tổng quan gọi hai mức chia hạn mức còn lại theo số ngày là mức chi mỗi ngày. Sau đợt live, bản cuối bỏ hai chỉ tiêu kế hoạch đó khỏi màn tổng quan, giữ cho kịch bản tư vấn và làm rõ tên chỉ tiêu. Prompt được chỉnh để trả lời trọng tâm, chọn ít số liệu và đưa bước điều chỉnh cụ thể. Replay nguyên văn ba candidate trên bản cuối qua Web xác nhận hai câu diễn giải sai mức chi mỗi ngày bị loại. Tổng thu, tổng chi và nhận định có căn cứ vẫn được công bố. Hai câu thói quen và xu hướng vẫn khớp nguyên văn. Chất lượng sinh lời khuyên với prompt cuối chưa được chấm lại bằng Gemini thật.

[SQL oracle của fixture](../test-results/finai-advisor-contract/oracle.json) · [Raw Gemini](../test-results/finai-advisor-narrative/outputs.jsonl) · [API và Web live](../test-results/finai-advisor-narrative/web-live.jsonl) · [Web replay bản cuối](../test-results/finai-advisor-narrative/web-replay.jsonl) · [Đối chiếu nguyên văn](../test-results/finai-advisor-narrative/comparison.txt)

## Runtime

161 test Python và 83 subtest đạt, 22 skip theo bộ kiểm thử hiện có. Đã đối chiếu SHA-256 ba module trong container trên 1116 với source đã kiểm thử. Đăng nhập, tùy chọn Daily Briefing và bắt tay Voice đều đạt. Phiên đăng nhập synthetic của clone không có trên 1116. Bằng chứng hội thoại live ở trên thuộc clone, không phải phiên dữ liệu thật trên 1116. Môi trường local dùng image `finora-finai-local:1116-advisor-narrative`. Bỏ override cuối `test-results/finai-advisor-narrative/compose.1116.yml` và tạo lại riêng Python để quay về image trước.
