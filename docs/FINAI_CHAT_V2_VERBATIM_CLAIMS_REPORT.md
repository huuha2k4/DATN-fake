# FinAI Chat V2 — Công bố nguyên văn có kiểm chứng

## Trước và sau

Trước thay đổi, Gemini chọn các reference rồi Python dựng nội dung từ nhãn và giá trị nguồn. Khi JSON đồng thời có `text` và `blocks`, nhánh Typed Claim lấy nội dung từ `blocks`. Kiểm tra claim đúng vì thế chưa kiểm tra đoạn văn Gemini đã viết.

Sau thay đổi, cùng một lượt Gemini nhận câu hỏi, tối đa năm tin nhắn gần nhất, ngữ cảnh và dữ liệu READ đã cấp quyền. Gemini trả `kind: ANSWER`, `text` hoàn chỉnh và `claims`. Mỗi claim trỏ đến một đoạn nguyên văn trong `text` và một reference của lượt hiện tại. Python kiểm thứ tự và độ bao phủ của các đoạn, xác thực reference với Evidence Registry, kiểm nghĩa vụ dữ liệu, rồi đối chiếu các dạng dữ kiện được hỗ trợ ngay trong đoạn trích. Khi hợp lệ, API trả nguyên văn `text`, kể cả Markdown, khoảng trắng và xuống dòng.

| Cùng fixture tổng chi và danh mục đứng đầu | Nội dung |
| --- | --- |
| Renderer trước thay đổi, câu đầu | Tổng chi là 1.606.564 đồng trong kỳ từ 01/12/2026 đến 16/12/2026. |
| Văn bản do stub gửi và được công bố nguyên văn | Tháng này bạn đã chi 1.606.564 đồng. Nhà ở là khoản chi lớn nhất với 1 triệu. Nhà ở chiếm 62,24% tổng chi. |

Ví dụ dùng fixture synthetic. Cột sau minh họa hợp đồng công bố và cách Gemini có thể diễn đạt, chưa dùng để chấm văn phong Gemini thật.

## Công bố và số lượt model

| Kịch bản | Kết quả ngoại tuyến |
| --- | --- |
| READ đã có bằng chứng, văn bản và claim hợp lệ | Một lượt sinh. Trace ghi `verbatim_verified` và `typed_text_claims`. |
| Gemini yêu cầu READ bổ sung | Hai lượt trong ca READ đối chứng, gồm lượt chọn tool và lượt trả lời sau khi có dữ liệu. |
| Sai số tiền, Reference, kỳ hoặc phạm vi văn bản | Tối đa một lượt sửa theo nguyên nhân cụ thể, trong giới hạn model round của Agent. Văn bản chưa qua kiểm chứng bị giữ lại. |
| Nguồn thiếu receipt trong ca đã kiểm | Giữ phản hồi sau lượt đầu. Lượt sửa không thể cấp quyền hoặc tạo receipt. |
| WRITE đã có proposal | Preview tiếp tục dùng dữ liệu proposal của Spring. Văn bản model không được dùng để xác nhận giao dịch. |

Receipt gắn với dòng chứa dữ kiện. Các đoạn trên cùng dòng chia sẻ tập quyền cần để công bố dòng đó. Spring giữ quyền quyết định ở Final Authorization Gate và xử lý history/replay theo metadata quyền hiện hành. Voice chuyển đúng `chat.message` đã công bố vào Speechify qua `input` sau khi kiểm quyền phát. Kiểm thử này dùng HTTP stub của Speechify.

## Phạm vi kiểm thử

| Nhóm | Bằng chứng |
| --- | --- |
| 12 READ | Ma trận fixture chạy qua chọn reference và kiểm chứng văn bản cho giao dịch, ví, danh mục, ngân sách, mục tiêu, nợ, lịch, nhóm, quỹ nhóm, ví trẻ, hồ sơ chi tiêu và tổng quan. Mỗi tool có đối chứng thiếu receipt và thêm dữ kiện ngoài đoạn claim. |
| 14 WRITE | Đối chứng biên công bố kiểm toàn bộ catalog, giữ payload đề xuất và thông báo chờ xác nhận. Spring unit test kiểm registry, executor, quyền và dịch vụ action bằng mock. |
| Hội thoại | Kiểm cửa sổ năm tin, kế thừa hai kỳ, câu tiếp nối hỏi biến động và chi tiết, nghĩa vụ danh sách mục tiêu, gợi ý chi tiêu theo dữ liệu, thêm READ ngoài tuyến dự đoán và chặn WRITE sai ý định. |
| Bảo mật | Kiểm sai số tiền, sai đơn vị, nhầm đối tượng, sai kỳ, sai scope, claim không phủ hết text, phát biểu phủ định mâu thuẫn, receipt thiếu, canary và tham chiếu sai. |
| Voice | Kiểm text đi vào Speechify không đổi, cùng pipeline Chat/Voice và regression playback, hủy phát, barge-in bằng stub. |

Regression Docker với Redis cô lập đạt **612 Python test**, 0 thất bại, 14 skip có sẵn (12 Gemini opt-in và 2 ca cần dữ liệu analytics/legacy). Maven offline chạy `FinAi*Test` đạt **56/56**, gồm registry, quyền, receipt, executor và action mô phỏng. Tiến trình kiểm thử chạy từ mã workspace, dùng image Python sẵn có để cung cấp dependency. Đã dọn container kiểm thử và Redis tạm.

Microbenchmark Python trong Docker, một fixture với ba dữ kiện, 60 lượt làm nóng và 600 lượt đo cho mỗi đường. Renderer cũ P50/P95 là **0,178/0,216 ms**. Chọn reference và kiểm chứng text mới P50/P95 là **0,437/0,720 ms**. Số đo chỉ tính bước xử lý nội bộ Python, không bao gồm HTTP, SQL, Gateway, Gemini hoặc Speechify.

## Giới hạn và kết luận

- Kiểm chứng tất định nhận diện được các dạng số tiền, tỷ lệ, số lượng, ngày, đối tượng và một số mệnh đề nghiệp vụ có thể ràng buộc với nguồn. Reference hợp lệ và quote khớp ký tự chưa đủ để chứng minh mọi hàm ý, nguyên nhân hay mệnh đề phụ trong tiếng Việt tự do.
- Các diễn đạt định tính dài, tham chiếu đối tượng ngầm hoặc suy luận ngoài tập dữ kiện có kiểu có thể cần Gemini sửa hoặc dẫn đến thông báo an toàn. Tỷ lệ giữ nhầm và chất lượng văn phong cần đo bằng Gemini thật. Khi còn thiếu nghĩa vụ dữ liệu bắt buộc sau lượt sửa, hệ thống trả thông báo an toàn và giữ query focus. Python không dựng phản hồi partial thay Gemini.
- Đợt này dùng fixture, stub và unit regression. Chưa nghiệm thu E2E 26 tool trên PostgreSQL clone hoặc nghe audio Speechify thật bằng bản thay đổi này. **0 provider attempts thật**. Chưa chạy Confirm thật, chưa bật bản thay đổi trên stack đang chạy, chưa commit hoặc deploy.

Kết luận **CONDITIONAL PASS cho hợp đồng công bố ngoại tuyến**. Chất lượng hội thoại và latency end-to-end với Gemini thật còn chờ nghiệm thu.

## Mã và kiểm thử

- [Hợp đồng và validator](../pfm-ai-service/finai_conversation.py)
- [Kiểm quyền, scope và nghĩa vụ của reference](../pfm-ai-service/finai_typed_reply.py)
- [Công bố và repair có giới hạn](../pfm-ai-service/action_agent.py)
- [Regression hội thoại](../tests/finai-acceptance/test_gemini_conversation.py)
- [Ma trận READ và đối chứng claim](../tests/finai-acceptance/test_typed_publication.py)
- [Kiểm tra Chat/Voice và proposal](../tests/finai-acceptance/test_typed_presentation.py)
- [Truyền nguyên văn đến Speechify](../pfm-ai-service/voice_speechify.py)
