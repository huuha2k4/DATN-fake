# Financial Advisor trên 1116 · Điều tra ba lượt ngày 17/12/2026

**Nguyên nhân chung đã xác minh là cả ba câu đều được định tuyến vào luồng READ tổng quát dưới mã `uncertain_financial_intent`.** Không lượt nào đi qua nhánh chuẩn bị Financial Snapshot cho Advisor. Gemini đã trả kết quả ở cả ba lượt. Backend sau đó công bố thông báo từ verifier, dù HTTP gửi về Web là 200.

## Đối chiếu từng lượt

Ghép câu hỏi trong lịch sử với thời điểm bắt đầu/kết thúc của bản ghi idempotency và request ID trong log Spring/Python. Thời gian dưới đây theo giờ địa phương UTC+7. Số lượt HTTP bao gồm retry của Gateway.

| Câu hỏi | Request và luồng thực chạy | Kết quả xác minh |
| --- | --- | --- |
| Tình hình tài chính hiện tại của tôi như thế nào? | **18:08:39–18:08:49** · `83ebf59c-e031-40a4-823d-175204741f90`. Vòng 1 chọn `get_financial_overview` nhưng có một lỗi validate đối số. Vòng 2 sửa đối số và gọi được tool. Vòng 3 nhận 503, Gateway retry nhận 200. Vòng 4 là lượt sửa output theo đường Chat tổng quát. | **4 vòng, 5 HTTP, ~10,04 giây**. Câu công bố là “Mình chưa xác minh được một phần nội dung từ dữ liệu đã đọc…”. Theo code đang chạy, câu này xác định kết quả cuối rơi vào nhóm `unsupported_*` với evidence đã gửi. Log thiếu mã con và tên đối số bị lỗi. |
| Thói quen chi tiêu của tôi có vấn đề gì không? | **18:08:51–18:08:57** · `128036d7-2f05-4a22-a923-96f6cedc23eb`. Vòng 1 gọi `get_spending_profile` và `get_financial_overview`. Vòng 2 sinh câu trả lời, vòng 3 sửa output. Mọi HTTP provider đều 200. | **3 vòng, 3 HTTP, ~6,47 giây**. Thông báo “chưa xác minh được phép tính” ánh xạ đúng một nhánh `unverified_calculation`. Mã lỗi ở lần kiểm đầu đã kích hoạt repair nhưng không được giữ. |
| Trong ba tháng gần đây, tôi đang cải thiện hay chi tiêu nhiều hơn? | **18:09:03–18:09:07** · `ae38ec3b-cb8b-4879-890d-dd8d267fe74d`. Vòng 1 gọi `get_spending_profile`, vòng 2 gọi `get_financial_overview`, vòng 3 sinh văn bản. Mọi HTTP provider đều 200. | **3 vòng, 3 HTTP, ~4,32 giây**. Verifier trả `unverified_calculation`. Mã này không có trong danh sách repair của Chat tổng quát, phù hợp với việc không có vòng thứ tư. |

[Trace theo ba request đã lọc](../test-results/finai-1116-advisor-investigation/trace.json) · [Kết quả SQL và nội dung thật đã công bố](../test-results/finai-1116-advisor-investigation/oracle.txt)

## Prompt, dữ liệu gửi model và nội dung còn phục hồi được

- **System Prompt.** Cả ba dùng `PROMPT` tổng quát. Trong bản runtime 1116, biến `exchange["advisor"]` chỉ được bật trong nhánh preflight `personal_advice`. Hàm dựng message chỉ chọn `ADVISOR_PROMPT` khi biến này được bật. File liên kết là nguyên văn hằng `PROMPT` trích từ container đang chạy, không bao gồm các message ngữ cảnh, tool hay nội dung repair được thêm trong từng vòng. [System Prompt nguyên văn của runtime](../test-results/finai-1116-advisor-investigation/PROMPT.txt) · [Chọn prompt và dựng message](../pfm-ai-service/finai_conversation.py#L340)
- **Financial Snapshot.** Trace xác nhận mỗi lượt gọi đúng một `get_financial_overview`, hai lượt sau còn gọi `get_spending_profile`. Không có bằng chứng một trong ba nhận gói Snapshot chuẩn bị cho Advisor. Tool Overview tổng quát cũng có thể trả trường `snapshot` nếu Gemini chọn section đó. Log chỉ giữ tên tool và số lỗi validate, nên không xác định được `sections`, kỳ chính xác hay payload thực gửi từng vòng. [Nhánh dựng Snapshot theo section](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L562)
- **Raw Gemini.** Ba candidate trước kiểm chứng không có trong các nguồn đã kiểm tra. Trace Gemini giữ status, thời gian và token. Trace chi tiết `FINAI_P0_TRACE` chưa bật trên runtime này, và nếu bật thì mã hiện tại vẫn chỉ ghi hình dạng đối số và mã kiểm chứng. Lịch sử PostgreSQL cùng response idempotency chỉ lưu phản hồi sau kiểm chứng, metadata quyền và thông tin hội thoại. Vì vậy có thể xác định họ lỗi hoặc mã `unverified_calculation` như bảng trên, chưa thể chỉ ra mệnh đề, tỷ lệ hay số tiền cụ thể làm verifier chặn, cũng chưa thể kết luận candidate đúng theo SQL. [Chính sách trace](../pfm-ai-service/finai_p0_trace.py) · [Cách verifier chọn câu fallback](../pfm-ai-service/action_agent.py#L4430)

## Đối chiếu độc lập với PostgreSQL

Truy vấn read-only dùng principal của đúng cuộc hội thoại, loại thông tin định danh khỏi kết quả. Bảng lấy số VND từ sổ báo cáo cá nhân, gồm phần chi nhóm được ghi nhận khi có. Đây là oracle hiện tại với kỳ chốt ngày 17/12, không phải bản sao payload cũ. Không phát hiện giao dịch trực tiếp của tài khoản cập nhật kể từ khi ba lượt bắt đầu.

| Kỳ | Thu | Chi | Khoản chi | Chi bình quân/ngày |
| --- | ---: | ---: | ---: | ---: |
| 09/2026 | 0 đ | 0 đ | 0 | — |
| 10/2026 | 223.456 đ | 765.356 đ | 10 | 24.688,90 đ |
| 11/2026 | 9.790.002 đ | 3.303.667 đ | 29 | 110.122,23 đ |
| 01–17/11 | 9.740.002 đ | 1.253.667 đ | 22 | 73.745,12 đ |
| 01–17/12 | 9.000.000 đ | 1.656.564 đ | 5 | 97.444,94 đ |
| Ba tháng đã đóng 09–11 | 10.013.458 đ | 4.069.023 đ | 39 | — |

- **Tình hình hiện tại.** Chênh lệch thu chi ghi nhận trong 01–17/12 là 7.343.436 đ. Số này chưa chứng minh tiền đã để dành hoặc có thể chi, vì chưa xét số dư dành riêng và lịch nghĩa vụ.
- **Thói quen.** `get_spending_profile` đang đọc giao dịch thu/chi trực tiếp trên toàn bộ lịch sử quan sát được. SQL cho thấy 62 bản ghi VND từ 10/08/2020 đến 17/12/2026, gồm 50 khoản chi với tổng 8.263.789 đ. Ba danh mục chi có giá trị lớn là Trả nợ 2.123.456 đ, Chi phí khác 2.000.000 đ và Ăn uống 1.558.000 đ. Cần nêu kỳ trước khi gọi đó là thói quen gần đây. Dòng chi trả nợ cũng cần phân biệt với khoản chi tùy ý có thể cắt giảm. [Nguồn tính hồ sơ chi tiêu](../pfm-ai-service/behavior_engine.py#L93)
- **Xu hướng.** Tháng 12 đến ngày 17 chi cao hơn cùng số ngày tháng 11 **402.897 đ, khoảng 32,14%**. Tháng 9 không có bản ghi trong sổ dùng để đối chiếu và tháng 12 chưa đóng. Chọn cửa sổ cùng kỳ để trả lời câu hỏi xu hướng gần nhất, đồng thời nêu giới hạn độ phủ khi đánh giá cả ba tháng. Việc số khoản chi giảm từ 22 xuống 5 cùng kỳ cũng cho thấy số lượng và số tiền có thể đi khác hướng.

[SQL đối chiếu](../test-results/finai-1116-advisor-investigation/oracle.sql) · [Kết quả SQL](../test-results/finai-1116-advisor-investigation/oracle.txt)

## Vì sao cách kiểm hiện tại không phù hợp với Advisor

Receipt, quyền truy cập và lọc đầu vào dùng chung là đúng mục đích. Vấn đề là bước kiểm văn bản đang dùng chung cũng giả định phần lớn câu trả lời là một nhóm dữ kiện tra cứu. `numeric_text_error` nhận dạng số tiền và tỷ lệ bằng regex, dò tín hiệu như “bình quân”, “tỷ trọng”, “tăng”, rồi tìm số trong tập evidence và các phép tính đã biết. Một tỷ lệ hợp lý từ hai kỳ có thể bị chặn nếu tool không đưa hai toán hạng vào cùng dạng evidence. Ngược lại, một giá trị xuất hiện trong tập chưa chứng minh nó được gắn với đúng kỳ và phạm vi. Một mệnh đề không qua kiểm có thể giữ cả câu. Nhánh Advisor hiện tại có thêm ngoại lệ cho kịch bản và đề xuất nhưng vẫn gọi cùng bộ kiểm này. Đây là hạn chế cấu trúc có thể giải thích loại lỗi quan sát được. Thiếu candidate gốc nên chưa xác định được ngoại lệ hoặc regex nào đã khớp ở từng lượt. [Verifier số liệu](../pfm-ai-service/finai_conversation.py#L751)

Định tuyến sai làm hạn chế này lộ rõ. Câu hỏi đánh giá, thói quen và xu hướng được đưa đến Gemini với danh sách 12 READ, thay vì cùng một nguồn Advisor có kỳ và chỉ tiêu xác định trước. Câu thứ nhất mất thêm một vòng vì đối số tool. Hai lượt đầu còn thực hiện repair của Chat thường, dù nhánh Advisor chuyên biệt đã được thiết kế để dừng sau kiểm chứng. [Router](../pfm-ai-service/action_agent.py#L1463) · [Điều kiện repair](../pfm-ai-service/action_agent.py#L4473)

## Phương án đề xuất trước khi sửa

1. **Chọn luồng ở cấp ý định.** Thêm phân loại READ-only theo mục đích `overview`, `habits`, `trend` và `scenario`. Dùng rubric và kết quả định tuyến có cấu trúc từ vòng xử lý đã có nếu cần làm rõ ý định. Giữ chốt không cấp công cụ WRITE từ yêu cầu tư vấn. Không thêm danh sách regex theo từng câu.
2. **Cung cấp số liệu có kiểu từ Backend.** Mỗi chỉ tiêu có metric ID, giá trị đã tính, đơn vị, phạm vi, kỳ và độ phủ. Backend tính bình quân, phần trăm, thay đổi cùng kỳ, tỷ lệ nhóm chi và kịch bản. Phân biệt thiếu dữ liệu với khoản ghi nhận bằng 0. Chỉ gửi ngữ cảnh đúng loại câu. Ví dụ, xu hướng dùng các kỳ cùng độ dài và thói quen dùng khoảng quan sát được ghi rõ.
3. **Tách dữ kiện và lời tư vấn trong cùng một output Gemini.** Gemini tự chọn dữ kiện bằng metric ID và viết nhận định, ưu tiên, lựa chọn cùng hành động đề xuất. Backend hiển thị giá trị thực tế từ metric ID và tính lại tham số kịch bản có kiểu. Phần diễn giải có thể viết tự nhiên. Một tham chiếu chỉ chứng minh đúng dữ kiện của nó, không chứng minh mọi mệnh đề trong văn bản. Trong phần lời khuyên, thiếu căn cứ về nghĩa vụ và tiền dành riêng phải thể hiện là điều kiện hoặc câu hỏi tiếp theo. Các con số tài chính thực tế hiển thị ở phần dữ kiện có tham chiếu thay vì để model chép lại.
4. **Giữ một lượt sinh và một lớp kiểm gọn.** Kiểm schema, sự tồn tại và phạm vi của metric ID, kết quả kịch bản, lọc injection, receipt và quyền công bố. Nếu một mục không hợp lệ, bỏ mục đó, vẫn trả dữ kiện đã xác minh và nêu phần chưa thể đánh giá. Không gọi lại Gemini để chấm hay sửa văn bản. Các luồng Financial Assistant và toàn bộ WRITE giữ hợp đồng hiện hành.

Điều kiện nghiệm thu của hướng mới gồm ba ca này vào đúng Advisor, một lần sinh khi dữ liệu đủ, số liệu và kỳ khớp SQL, lời khuyên có ích kể cả khi dữ liệu thiếu, và các ca sai quyền hoặc sai phạm vi vẫn bị chặn. Đối soát riêng các trường hợp tháng chưa đóng, hồ sơ hành vi lẫn lịch sử dài, chi trả nợ, và kịch bản có số tiền người dùng nêu. Cần chốt phương án trước khi thu một lượt đối chứng có lưu candidate đã lọc trên clone, vì ba lượt cũ không thể phục hồi nguyên văn.

Đợt này chỉ đọc runtime, source và PostgreSQL. Không sửa code, đổi cấu hình, ghi dữ liệu hoặc gọi lại Gemini.
