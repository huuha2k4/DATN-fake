# FinAI Chat V2 · Kiểm chứng theo nguồn và nghiệm thu offline

**Kết quả có điều kiện.** Docker clone xác nhận **12/12 READ** qua oracle ma trận và **14/14 WRITE** tạo đúng proposal `PENDING`. Fingerprint chín bảng nghiệp vụ khớp trước và sau. Web đạt **9/9**. Đợt này chưa chấm đủ 148 oracle end-to-end và chưa đo chất lượng Gemini thật. **0 provider attempt thật.** [Ma trận clone](../backend/target/finai-final-live/replay/catalog-typed-final.jsonl) · [Baseline live](FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md)

## Kết quả trước và sau

| Hạng mục | Trước | Sau |
| --- | --- | --- |
| 30 candidate đã lưu | Replay trước xác định 6 đúng hoàn toàn, 15 đúng một phần, 2 sai dữ kiện, 7 vi phạm quy tắc output/hội thoại. Cổng cũ giữ 5/6 câu đúng. | Replay lại đủ 30 candidate, 25 có thể dựng lại evidence từ SQL để chạy gate văn bản. Với 5 câu đúng bị giữ, fixture cấp các tham chiếu tương đương và đi qua cổng claim mới để công bố đủ mục tiêu chính. |
| Bốn READ ưu tiên | Stub ma trận giữ giao dịch, ngân sách, mục tiêu và nợ. | Stub có claim công bố cả bốn ca trên clone và đạt các anchor SQL hiện có. |
| Quỹ nhóm | Live trước có nhiều HTTP 400 do định danh không hợp lệ. | Clone công bố quỹ đúng. Unit test xác nhận UUID được ánh xạ theo lượt, alias lạ bị từ chối và gọi lại cùng bộ đối số đã bị Spring từ chối chỉ gửi một HTTP. |
| Follow-up | “Chi tiết hơn đi.” bị định tuyến sang WRITE và hỏi số tiền. | Unit test định tuyến câu chi tiết theo READ hoặc làm rõ và kiểm kỳ focus. “Chi 50 nghìn.” vẫn vào WRITE. |
| Web | 6/9 pass. | 9/9 pass qua browser, bao gồm ba lỗi đã xác nhận từ baseline. |
| Telemetry | 316.439 input token live chỉ có tổng lượt và cache. | Trace stub có byte theo phần payload. Gửi biên nhận `ALREADY_PROVIDED` khi model lặp READ đã trình bày trong lượt. Chưa có số token hoặc latency live sau sửa. |

Candidate lịch sử chỉ có văn bản và một phần trace đã lọc. Chạy lại 30 bản này giữ đúng giới hạn của oracle đã lưu. Bài kiểm thử claim mới chọn lại tham chiếu theo dữ kiện có căn cứ. Nó không chuyển đổi tự động văn bản cũ thành claim và không đo được xác suất Gemini thật sẽ chọn đúng refs. [Replay](../backend/target/finai-final-live/replay/candidate-replay.jsonl) · [Test công bố claim](../tests/finai-acceptance/test_typed_publication.py)

| Câu đúng từng bị giữ | Kết quả nghiệm thu |
| --- | --- |
| Giao dịch gần nhất | Công bố 1.450.000 VND, ngày 16/12/2026, Ăn uống và Vietcombank Priority từ cùng một dòng. |
| Danh sách mục tiêu | Công bố số đã góp, số đích, trạng thái, hạn và tỷ lệ từng mục tiêu. Tổng đã góp 9.450.000 VND, tổng mục tiêu 19.250.000 VND. |
| Nợ phải trả | Công bố gốc 5.500.000 VND, còn 3.666.667 VND, tỷ lệ gốc đã trả 33,33%, kèm ngày bắt đầu và đáo hạn. Dữ liệu đối tác đi vào bản public từ nguồn có receipt và qua bộ lọc nhãn. |
| Ví tiền mặt | Công bố 14.524.998 VND theo dòng ví có receipt. |
| Tổng chi và danh mục lớn nhất | Fixture công bố 13.606.904 VND, Nhà ở 6.500.000 VND và tỷ trọng 47,77%. Clone kiểm độc lập tổng chi, còn ca kết hợp với xếp hạng được kiểm qua fixture có oracle. |

## Thay đổi triển khai

- **Claim và nguồn.** Model nhận refs theo lượt và chọn nội dung, thứ tự cùng bố cục `list` hoặc `paragraph`. Python giải tham chiếu từ Evidence Registry có receipt và kiểm scope, kỳ, nghĩa vụ dữ liệu đã nhận diện và tập ref đã gửi. Python tính các tỷ lệ bằng Decimal từ dữ liệu cùng dòng. Mỗi phần công bố giữ receipt tương ứng. Payload claim kèm `text` tài chính tự do bị loại. Cơ chế này hiện tập trung vào các field và phép dẫn xuất đã khai báo. Các phản hồi văn bản qua nhánh cũ vẫn phải vượt validator cũ. Các câu kiến thức, hỏi làm rõ và từ chối tiếp tục dùng văn bản model qua hợp đồng hiện tại. [Hợp đồng claim](../pfm-ai-service/finai_typed_reply.py) · [Registry](../pfm-ai-service/finai_evidence.py) · [Cổng công bố](../pfm-ai-service/action_agent.py)
- **Định danh và tool loop.** Model nhận alias ở các trường ID đã biết của payload tool. Alias khác lượt bị từ chối. READ kiểm UUID trước HTTP. Một tên nhóm khớp duy nhất trong danh sách được phép có thể xác định lại ID. Spring vẫn kiểm quyền với tài nguyên. Lỗi xác định có mã ở biên tool. Python lưu bộ đối số bị từ chối trong lượt và dừng khi model lặp cả nhóm lỗi. Lịch tài chính kiểm hai đầu kỳ trước HTTP. Tool hợp lệ do Gemini chọn vẫn dùng catalog hiện hành. [Alias và memo](../pfm-ai-service/finai_read_safety.py) · [Luồng tool](../pfm-ai-service/action_agent.py)
- **Context.** Khi có READ đủ căn cứ cho truy vấn, hệ thống có thể lưu kỳ, scope và bộ lọc của query focus dù output bị giữ. Phần `answered` chỉ có giá trị khi công bố. Câu xem chi tiết dùng lại kỳ READ phù hợp. Một câu đồng ý ngắn sau lượt không có câu hỏi được đưa về làm rõ. Kiểm tra đầy đủ lời mời, ordinal, chuyển nhóm sang ví trẻ và hội thoại dài còn nằm trong cổng nghiệm thu. [Context](../pfm-ai-service/finai_intent_context.py)
- **Payload.** Trace đo system, lịch sử tối đa năm tin, câu hỏi, context, danh mục công cụ và ToolMessage theo byte. Một READ đã gửi chỉ được đánh dấu tham chiếu lại khi evidence hiện tại vẫn nhất quán. Read tài nguyên nhạy với thay đổi quyền vẫn có thể gọi lại Spring. Telemetry ghi kích thước, mã lỗi và loại công cụ. Nó không lưu raw payload. Catalog đầy đủ tiếp tục được gửi trong lượt chọn tool. [Đóng gói model](../pfm-ai-service/finai_conversation.py) · [Trace stub](../backend/target/finai-final-live/replay/clone-typed-final-ai.txt)
- **Web.** Giữ câu nhập khi lỗi có thể retry, giữ key cùng request và hỗ trợ dừng ngay tại UI. Ca 503 xác nhận thực sự có hai request. Ca dừng chờ kiểm nút hiện tại và vẫn giữ assertion về input, số request và trạng thái. [Screen Web](../frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.tsx) · [Playwright](../backend/target/finai-final-live/replay/web-post.txt)

## Hồi quy và các điều kiện còn mở

| Hạng mục | Kết quả |
| --- | --- |
| Python Chat và regression | 414 PASS, 10 skipped và 82 subtest đạt trong lượt core. |
| Kiểm chứng claim tiêu cực | Test chặn ref sai lượt, thiếu receipt, ref chưa gửi, sai kỳ, sai scope và văn bản tự do kèm claim. Không suy rộng thành nghiệm thu đủ mọi phép suy luận hoặc mọi điểm thu hồi quyền trên clone. |
| Ma trận 26 tool | 26 ca chuẩn qua Spring, Python stub và PostgreSQL clone. Sáu READ dùng claim trong stub, các READ còn lại dùng đường công bố văn bản đã kiểm chứng. 14 WRITE đúng `PENDING`. |
| 148 oracle | 148 ID được kiểm kê lại, 121 chạy qua phân tích Router offline. 27 cần fixture/trạng thái riêng. Bộ test hiện có bao phủ thêm một số ca hội thoại, scope, evidence và proposal. Chưa có kết quả end-to-end theo từng oracle gốc cho toàn bộ 148. |
| Maven | Bộ 282 test chạy với thiết lập PostgreSQL cô lập cho 148 PASS, 133 skipped, 1 error. Error tái hiện `GoalServiceCreationAndProgressTest` tại baseline. Spring `contextLoads` đạt 1/1 sau khi cấp cấu hình admin synthetic cho schema trống. Các ca integration thực thi Confirm không nằm trong lần chạy. |
| Web/Mobile | 9 Playwright PASS. TypeScript Web và Mobile đã được đối chiếu bằng `tsc`. Chưa chạy ứng dụng Mobile trên thiết bị. |
| Voice | 103 PASS, 16 skipped và 1 error trong bộ thử Voice. Ca lỗi cần `onnxruntime`, môi trường Python hiện tại chưa có. Đã cập nhật provider fixture của test isolation sang `kind=GENERAL` đúng hợp đồng hiện tại, giữ kiểm tra câu trả lời và tải đồng thời. |

[Python](../backend/target/finai-final-live/replay/core-post.txt) · [Oracle 148](../backend/target/finai-final-live/replay/oracles-post.jsonl) · [Maven cô lập](../backend/target/finai-final-live/replay/maven-isolated.txt) · [Spring bootstrap](../backend/target/finai-final-live/replay/maven-context.txt) · [Voice](../backend/target/finai-final-live/replay/voice-post.txt)

## Kế hoạch nghiệm thu live

1. Hoàn tất các fixture thiếu cho bộ 148 và các probe thu hồi quyền có receipt, gồm response, history và replay. Chấm các yêu cầu có nhiều nhóm, danh sách đồng hạng, kỳ không trùng tháng, phân trang và partial. Bổ sung bộ lệch scope và nguồn không có quyền cho từng profile được mở.
2. Khi có phê duyệt quota mới, chạy batch nhỏ cho bốn READ ưu tiên, tổng chi và hạng nhất, quỹ nhóm, cùng chuỗi tháng 12 → tháng 11 → tháng 10 → so sánh → xem chi tiết. Đo tỷ lệ chọn ref, false refusal, thứ tự scope, độ tự nhiên, token và latency. Giữ nguyên candidate và public response để đối chiếu SQL.
3. Dùng batch kế tiếp cho biến thể 26 tool và các ca hội thoại dài hoặc chuyển scope. Giữ WRITE `PENDING`. Dừng khi lỗi quota, quyền hoặc fixture. Chốt số provider attempts theo số case và giới hạn mỗi lượt trước khi gửi.

Các file source thay đổi thuộc Python Chat và Web. Spring Final Authorization, proposal và Confirm tiếp tục nằm tại biên hiện có. Cấu hình production và database thật giữ nguyên. Đã dọn các container và network tạm theo nhãn của từng lượt. Không gọi Gemini thật, không Confirm, không commit hay deploy. Voice Phase 5 tiếp tục tạm dừng.
