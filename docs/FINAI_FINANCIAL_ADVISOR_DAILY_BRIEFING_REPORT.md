# Financial Advisor và Daily Briefing

## Phạm vi triển khai

- Spring tổng hợp năm cửa sổ ngày từ sổ báo cáo cá nhân. Advisor đọc phần chi nhóm được phân bổ có quyền. Briefing đọc giao dịch trực tiếp của chính người dùng. Hai profile này chỉ tính các khoản VND. Backend kiểm tra liên kết nguồn trước khi gắn receipt cho Advisor.
- Advisor dùng `get_financial_overview` hiện có để lấy trước Snapshot, các khoản ngân sách đang hiệu lực, mục tiêu và nợ. Gemini phân tích qua pipeline Chat/Voice hiện tại. Mô phỏng khoản chi VND tính phần chênh lệch trên số dư ví thanh khoản đủ tiêu chí. Khả năng chi trả vẫn chưa xác định nếu thiếu nghĩa vụ đến hạn hoặc chưa đối soát tiền dành riêng. Advisor không tạo draft hoặc proposal trong nhánh tư vấn.
- Briefing Spring chuẩn bị dữ liệu từ 05:00 theo múi giờ của hồ sơ, dùng một job tạo bản tin tại một thời điểm trên PostgreSQL. Python dùng Gemini Gateway với tối đa một attempt cho job và kiểm tra mã ưu tiên do Gemini chọn. Web/Mobile hiển thị ưu tiên đó cùng dữ liệu thu chi hôm qua do Spring tính, lưu bỏ qua theo ngày. Mở FinAI đưa câu hỏi vào ô soạn để người dùng có thể chỉnh sửa trước khi gửi.
- Scheduler bắt đầu ghi thông báo vào inbox từ 08:00 theo múi giờ người dùng đã bật lựa chọn. Tạo bản tin được giới hạn tới 08:15. Thông báo quá cửa sổ 15 phút được bỏ qua. Job lỗi không tự gọi lại cho cùng người dùng trong ngày. Giữ nguyên cơ chế thông báo push của hệ thống.

## Bật trong môi trường phát triển cô lập

1. Dùng bản sao có schema đã qua V86. Áp dụng V87 thông qua Flyway của stack test.
2. Đặt `APP_ANALYTICS_DAILY_BRIEFING_ENABLED=true` cho Spring của stack test. Giá trị mặc định là `false`. Giữ Python và Spring trên cùng bản build.
3. Trên dashboard, mở **Bản tin tài chính**, bật bản tin và tùy chọn **Thông báo lúc 08:00** nếu muốn. Kiểm tra múi giờ trong hồ sơ người dùng.
4. Rollback Briefing bằng cách tắt flag và restart Spring của môi trường đang thử. Dữ liệu V87 được giữ để có thể bật lại.

## Kiểm thử và giới hạn

- 164 test Python và 92 subtest đạt, gồm API Chat, Advisor, Voice và Gemini stub. 37 test Spring đạt. Web build và Mobile TypeScript đạt.
- Oracle SQL xác nhận phần chi nhóm, tách VND khỏi USD, cách ly người dùng, claim trùng, mốc 08:00 và tắt thông báo.
- Oracle SQL chạy trên một PostgreSQL Docker có nhãn `finora.test=briefing-acceptance` và database synthetic `briefing_oracle`. Cách chạy từ workspace là `python backend/src/test/resources/check-financial-briefing-postgres.py <container>`.
- Chuỗi migration trên cơ sở dữ liệu trắng dừng ở V15 do thiếu `core.debt_type_enum`. V87 và truy vấn runtime đã được kiểm tra trên schema synthetic cô lập. Cần kiểm chứng lại V87 trên bản sao schema đã qua V86 trước khi bật trên một stack có dữ liệu.
- Phạm vi thông báo là inbox Web/Mobile. Cần đường giao nhận push và đo thiết bị riêng nếu muốn báo khi app hoặc trình duyệt đã đóng.
- Chưa đo chất lượng câu trả lời, chi phí hay độ trễ với Gemini thật. Các phép kiểm sử dụng provider stub. Chưa chạy kiểm thử E2E trên thiết bị thật hoặc đổi cờ trên stack chính.

## Nghiệm thu trên cổng 16530

**CONDITIONAL PASS với provider stub.** Project `finbrief16530` chạy ở `http://127.0.0.1:16530`. PostgreSQL dùng volume mới sao chép từ volume V86 của stack test đang dừng. Flyway đã áp dụng thành công V87 và Spring đã khởi động. Tổng số 22 người dùng và 6.054 giao dịch giữ nguyên sau nghiệm thu. Volume nguồn và stack 1116 được giữ nguyên.

| Hạng mục | Kết quả |
|---|---|
| Snapshot và SQL | 5/5 kỳ khớp số tiền và số bản ghi cho từng tài khoản synthetic trong hai tài khoản thử. Khoản chi ngày 16/12/2026 lần lượt là 1.657.272 và 1.225.555 đồng. |
| Tạo ngay | Nút **Tạo bản tin thử ngay** thành công ngoài khung sản xuất. Gọi lại cho cùng principal/ngày giữ nguyên bản tin. Mỗi tài khoản có đúng một bản tin và một inbox item. |
| Popup và bỏ qua | Hai tài khoản hiển thị đúng số liệu. Dismissal trả 204; tải lại trang không tự mở popup đã bỏ qua. |
| Thông báo và chuyển sang FinAI | Nhấp **Xem bản tin** từ inbox mở lại bản tin đã bỏ qua. **Mở FinAI** điền câu hỏi vào ô soạn. Gửi câu mô phỏng khoản chi 2,5 triệu nhận phản hồi stub và không sinh proposal. |
| Mobile | TypeScript đạt. Chưa kiểm popup trên thiết bị hoặc emulator ở đợt này. |
| Provider | Hai lượt tạo bản tin qua Gateway với dispatch stub. Không phát sinh HTTP Gemini thật; mạng fixture Docker là mạng nội bộ. |

Snapshot nguyên văn gửi vào provider có năm cửa sổ, đơn vị VND, scope `PERSONAL_DIRECT` và trạng thái tiền dành riêng chưa đối soát. System Prompt yêu cầu **chỉ trả một trường `focus`**. Stub trả nguyên văn `{"focus": "REVIEW_SPENDING"}` cho cả hai bộ dữ liệu. Python giới hạn bốn mã và từ chối trường thừa. Nội dung “Hãy xem lại các khoản chi gần đây và chọn một khoản có thể giảm hoặc hoãn.” do giao diện lấy từ câu cố định tương ứng. Mức cá nhân hóa hiện tại là chọn chủ đề theo Snapshot và hiển thị số liệu do Spring tính. Hợp đồng này không hỗ trợ Gemini sinh nội dung tư vấn riêng cho Daily Briefing. Advisor có đường sinh văn bản riêng qua pipeline FinAI Chat V2.

[Input Snapshot, System Prompt và raw output tại biên provider](/D:/DATN/test-results/finbrief-16530/provider-boundary.jsonl) · [SQL oracle năm kỳ](/D:/DATN/test-results/finbrief-16530/sql-oracle.json) · [E2E tài khoản thứ nhất](/D:/DATN/test-results/finbrief-16530/web-minh-father.jsonl) · [E2E tài khoản thứ hai](/D:/DATN/test-results/finbrief-16530/web-mai-mother.jsonl)

**Cách thử ngay.** Đăng nhập tài khoản demo tại cổng 16530, mở dashboard và chọn **Bản tin tài chính**. Bật bản tin và bật tùy chọn thông báo nếu muốn xem cả Inbox, sau đó bấm **Tạo bản tin thử ngay**. Cờ server `APP_ANALYTICS_DAILY_BRIEFING_DEVELOPMENT_TRIGGER=true` chỉ cho phép endpoint chạy dưới profile `demo`, loại trừ profile `prod` và `production`. Tạo ngay dùng principal đã xác thực, giữ dedupe theo ngày, và đưa thông báo thử vào inbox ngay nếu người dùng đã bật tùy chọn. Khi tài khoản đã có bản tin hôm nay, nút tạo không hiện; có thể mở lại bản tin đã lưu hoặc thử tài khoản demo chưa tạo bản tin.

**Ngân sách live đề xuất.** Tối đa **6 provider attempts** cho ba ca Advisor và hai ca Daily Briefing trên dữ liệu synthetic. Ba ca Advisor gồm đánh giá dòng tiền, mô phỏng một khoản chi lớn và một lượt tiếp nối đổi kỳ. Hai ca Briefing dùng profile ít dữ liệu và profile có giao dịch đầy đủ. Attempt thứ sáu dành cho một lượt bổ sung READ nếu thật sự cần. Không retry để né hạn mức; dừng nếu gặp 403/429, sai dữ kiện hoặc sai quyền. Đo độ đầy đủ, đối chiếu SQL, latency, token, số vòng và mức độ phù hợp của mã Briefing. Với hợp đồng hiện tại, kiểm thử live Briefing đo chất lượng chọn mã, còn khả năng viết gợi ý cá nhân hóa chưa thuộc năng lực của hợp đồng.

## Bản tin sinh nội dung và nghiệm thu Gemini thật

V88 bổ sung nội dung JSON, giữ khả năng đọc bản tin cũ dùng `focus`. Một lượt Gemini sinh nhận xét, cảnh báo và hành động đề xuất. Mức chi thử có trường riêng và tùy chọn để trống. Model nhận năm kỳ dòng tiền, số dư ghi sổ, danh mục chi lớn, kế hoạch ngân sách đang giao kỳ, mục tiêu và chỉ số về khoản vay/lịch. Web và Mobile đọc cùng bản tin đã lưu; lịch, inbox 08:00, bỏ qua và chống trùng giữ nguyên.

| Ca trên cổng 16530 | Attempt | Token vào/ra | Thời gian | Kết quả |
|---|---:|---:|---:|---|
| Briefing tài khoản mới | 1 | 854 / 124 | Gemini 3,65 giây | Gemini trả đúng JSON trong block `text`. Parser cũ chỉ nhận chuỗi nên Web trả 409. Đã sửa và thêm test cho block thật, giữ nguyên quy tắc một dispatch cho một bản tin. |
| Briefing sinh viên | 1 | 1.305 / 189 | Web 3,81 giây | Thu tháng 7.000.000 đồng, chi 4.025.726 đồng và chi hôm qua 401.818 đồng khớp SQL. Gợi ý xem lại nhà ở và ăn uống. Cảnh báo vượt ngân sách sai phạm vi. |
| Briefing tài khoản chi cao | 1 | 1.316 / 161 | Web 9,09 giây | Thu tháng 22.000.000 đồng, chi 15.569.428 đồng, chi hôm qua 938.000 đồng. Gợi ý rà soát Mua sắm, danh mục cao nhất. Cụm “32 giao dịch” nên ghi rõ là 32 khoản chi, do còn một khoản thu. |
| Advisor phân bổ ngày, tuần, tháng và danh mục | 2 | 19.078 / 1.949 | Web 11,39 giây | Một lần sinh và một lần sửa, không gọi tool bổ sung. Cuối cùng UI hiển thị thông báo chưa xác minh; chưa đạt. |
| Advisor mô phỏng mua máy tính | 1 | 11.675 / 129 | Web 1,94 giây | Giả định chi 2.500.000 đồng; phép trừ số dư ghi sổ 98.185.097 đồng còn 95.685.097 đồng đúng. Gemini kết luận đủ khả năng mua dù thiếu nghĩa vụ và phần dành riêng; chưa đạt live. |
| Advisor tiếp nối sang tháng trước và mục tiêu | 0 | — | — | Chặn trước HTTP provider vì đã dùng đủ ngân sách. Chưa nghiệm thu live. |

Tổng 6/6 HTTP dispatches đều nhận 200 từ Gemini, 34.228 input token và 2.552 output token. SDK không báo thinking token riêng. Hai bản tin đã hiển thị và đọc lại đúng nội dung đã lưu; gọi lặp không tạo bản tin thứ hai. Đối chiếu SQL khớp số tiền/số bản ghi ở cả năm kỳ trên mỗi Snapshot gửi model.

- **Sửa phạm vi ngân sách.** Khoản 1.801.733 đồng có chi được bao phủ 1.474.454 đồng. Con số 4.025.726 đồng là tổng chi toàn tháng. Snapshot mới đưa riêng số chi theo đúng danh mục của kế hoạch và cờ vượt hạn mức, kèm chỉ dẫn phạm vi rõ hơn. Bản tin synthetic có cảnh báo sai được ẩn khỏi luồng đọc; giữ JSON và artifact nghiệm thu.
- **Sửa khả năng chi trả.** Khi Backend đánh dấu chưa đối soát, Advisor công bố trạng thái chưa thể kết luận và chỉ trình bày phép mô phỏng nếu có receipt. Nhánh này không cần gọi Gemini. Các luồng tư vấn còn lại tiếp tục dùng Gemini.

Bản sửa sau live đạt 87 test Python, 64 subtest, 34 test Spring, build Web và TypeScript Mobile. Trên cổng 16530 với stub, bản tin mới đã sinh và lưu qua hàm đọc ngân sách đã sửa. Ca mô phỏng hiển thị chưa thể kết luận, khoản chi 2.500.000 đồng và số dư ghi sổ còn 95.685.097 đồng trong 699 ms, không tạo proposal. Mức nghiệm thu **CONDITIONAL PASS cho việc sinh, lưu và hiển thị bản tin**; **chưa PASS về chất lượng tư vấn tổng thể**. Cảnh báo ngân sách đã sửa nguồn dữ liệu nhưng chưa kiểm lại với Gemini thật do hết ngân sách. Giữ cổng 16530 trên mạng fixture với stub sau khi kết thúc; cổng 1116 giữ nguyên.

[Dispatch và latency provider](/D:/DATN/test-results/finbrief-16530-v2/dispatch.jsonl) · [Kết quả Web](/D:/DATN/test-results/finbrief-16530-v2/web.jsonl) · [SQL oracle](/D:/DATN/test-results/finbrief-16530-v2/sql-live.json) · [Văn bản Gemini và số token](/D:/DATN/test-results/finbrief-16530-v2/outputs.jsonl)

## Nghiệm thu tư vấn phân bổ và ngân sách trên 16530

Verifier trước đây đối chiếu gần như mọi số tiền với tập giá trị có receipt. Các mức thử như 150.000–250.000 đồng/ngày và 1.064.000 đồng/tuần vì thế bị coi như dữ kiện thực tế không có nguồn. Cả phần dữ kiện cũng có vấn đề riêng: các trường bình quân ngày, ngân sách còn lại cấp kế hoạch và khoản còn lại của từng danh mục có trong payload nhưng thiếu đường ánh xạ tương ứng vào evidence Advisor. Lần thử lại thứ tám xác định thêm phần giá trị lồng trong `categoryLimits` chưa được ánh xạ.

Advisor giờ yêu cầu Gemini tách `Mức đề xuất:` và `Giả định:` thành các dòng riêng. Chỉ các dòng này được miễn kiểm tra số tiền như dữ kiện thực tế; nếu dòng trộn nội dung đã thu/chi, số dư hoặc khẳng định khả năng chi trả, verifier vẫn kiểm. Tiền đề xuất không được thêm vào tập evidence. Kiểm tra tiền tệ cũng nhận dạng `VNĐ`. Gemini tiếp tục viết câu trả lời; Spring giữ số liệu và receipt.

Ở các ca đủ bằng chứng, Advisor gửi một READ đã chuẩn bị cho cả tháng đang diễn ra và tháng trước, rút gọn prompt, bỏ bản sao chỉ mục số tiền và không gửi catalog tool. Các lượt trước đây gửi catalog đầy đủ, dữ liệu thô lẫn bản sao evidence; lượt sửa còn mang cả câu trả lời bị chặn. Batch này các lần gọi Advisor đo được **3.671–4.361 input token/lượt** với catalog rỗng, so với 11.248 ở lần sinh phân bổ rộng của batch trước. Hai câu hỏi phân bổ tương tự về nghiệp vụ, nhưng không phải prompt giống hệt nhau.

| Ca live | Thời gian Web | Input/output token | Nhận định |
|---|---:|---:|---|
| Mức chi mỗi ngày | 3.552 ms | 3.671 / 227 | Model đề xuất 34.974 đồng/ngày. Web giữ câu trả lời do thiếu evidence bình quân/ngân sách. |
| Phân bổ phần còn lại theo danh mục | 12.689 ms | 7.793 / 308 | Hai lượt. Model dùng đúng các số tiền còn lại của ba danh mục; Web vẫn giữ vì thiếu evidence ngân sách lồng. |
| Tiết kiệm thêm 2 triệu mỗi tháng | 7.667 ms | 3.875 / 241 | Hiển thị các mức đề xuất. Câu trả lời chưa tính được phần có thể tiết kiệm thêm và đề xuất cho phần còn lại của tháng cao hơn hạn mức còn lại. |
| So với tháng trước | 4.368 ms | 4.140 / 266 | Hiển thị đúng tổng đang diễn ra và tổng tháng trước. Mức phân bổ đưa ra còn thiếu căn cứ theo kỳ. |
| Chuẩn bị mua laptop | 5.239 ms | 4.361 / 232 | Hiển thị và hỏi giá, hạn chót. Model tự liên hệ laptop với một mục tiêu mua sắm chung; đây là giả định chưa có căn cứ. Đã bổ sung chỉ dẫn tránh gán đối tượng. |
| Kiểm lại mức chi mỗi ngày | 10.278 ms | 3.755 / 370 | Một lượt. Sau khi nhận bình quân và ngân sách cha, formatter của model thêm khoản còn lại của từng danh mục, qua đó bộc lộ thiếu evidence cấp khoản. |
| Daily Briefing, phạm vi ngân sách | 3.119 ms | 1.437 / 161 | Một lượt. Hai cảnh báo vượt hạn mức khớp SQL: kế hoạch tháng 2.961.738/2.458.243 đồng, kế hoạch quý 11.170.832/9.271.791 đồng. Web đọc lại bản tin đã lưu, không tạo trùng. Cụm “31 giao dịch” nên ghi rõ là 31 khoản chi. |

Đã dùng đủ **8/8 provider attempts**, 29.032 input token và 1.805 output token. Tất cả HTTP provider trả 200; không có lượt chấm câu trả lời. Hai lần sinh cho ca phân bổ bao gồm một lượt sửa. Bản sửa sau attempt cuối ánh xạ khoản còn lại cấp danh mục trên cùng receipt, kiểm phép trừ hạn mức và chi trước khi thêm vào evidence. Phát lại nguyên văn hai candidate đã bị chặn qua Web trên 16530 thành công với dữ liệu SQL thật của clone và provider stub: ca mức chi 802 ms, ca phân bổ 248 ms. Đây là kiểm chứng sửa verifier, chưa đo sinh mới sau bản sửa. Daily Briefing gửi ngày kế hoạch dưới dạng ngày địa phương để tránh dịch ngày khi JDBC serialize. Regression đạt 90 test Python, 73 subtest và 28 test Spring. Cổng 16530 trở về stub và đã ngắt mạng egress; cổng 1116 được giữ nguyên.

[Nguyên văn câu hỏi và câu trả lời hiển thị trên Web](/D:/DATN/test-results/finbrief-16530-v3/web.jsonl) · [Candidate Gemini, token và kích thước payload](/D:/DATN/test-results/finbrief-16530-v3/outputs.jsonl) · [SQL đối chiếu ngân sách](/D:/DATN/test-results/finbrief-16530-v3/budget-oracle.txt) · [Sổ 8 lượt HTTP](/D:/DATN/test-results/finbrief-16530-v3/dispatch.jsonl)

## Kiểm lại chất lượng tư vấn và Daily Briefing

Advisor lấy hai cửa sổ cùng số ngày đã qua khi so tháng đang diễn ra. Prompt yêu cầu tách kỳ hiện tại khỏi phương án tháng sau, phân biệt phần đã chi với khoản còn có thể điều chỉnh, và nêu chênh lệch tiết kiệm so với mục tiêu. Verifier nhận cách nói tự nhiên về khoản chi thử hoặc giả định và vẫn kiểm dữ kiện thực tế. Mức tiết kiệm do người dùng nêu chỉ được dùng như mục tiêu, không được dùng để chứng minh số đã chi hay đã tích lũy. Nhánh hỏi chuẩn bị mua món đồ chưa có giá không đưa mục tiêu chung vào payload và yêu cầu Gemini hỏi thông tin thiếu. Financial Assistant giữ cùng Agent, tool và cơ chế Confirm.

Daily Briefing yêu cầu 1–3 hành động cụ thể và khác nhau, bỏ cảnh báo trùng văn bản nhận xét, và giữ tương thích với bản tin đã lưu. Web trình bày hành động theo từng dòng; Mobile đọc cùng nội dung lưu. Fixture duy trì một bản tin và một thông báo cho ngày thử, đọc lại không gọi provider.

| Ca live trên 16530 | Latency Web | Token vào/ra | Kết quả người dùng nhận |
|---|---:|---:|---|
| Mức chi mỗi ngày | 6.452 ms | 3.899 / 301 | Gemini đưa mức thử 34.974 đồng/ngày, nhưng verifier giữ vì câu điều kiện “Nếu chia đều…” chưa nằm trong các kiểu diễn đạt được nhận. |
| Phân bổ phần còn lại theo danh mục | 1.854 ms | — | Gemini HTTP 503, UI báo provider tạm gián đoạn. |
| Tiết kiệm thêm 2 triệu mỗi tháng | 8.349 ms | 3.896 / 592 | UI giữ câu trả lời. Candidate ghi nhận các khoản chi nhưng thiếu mức tiết kiệm dự kiến có thể kiểm và chưa kết luận được mục tiêu. |
| So với tháng trước | 2.250 ms | 4.031 / 346 | Hiển thị nguyên văn. Chi từ 1–17/12 là 7.186.542 đồng, cùng kỳ 1–17/11 là 6.304.365 đồng, khớp SQL. Gợi ý ưu tiên xem lại Ăn uống. |
| Chuẩn bị mua laptop | 5.102 ms | 4.419 / 260 | UI giữ câu trả lời. Candidate hỏi giá và hạn chót ở cuối nhưng trước đó vẫn lấy giá từ một mục tiêu chung; đã sửa payload để ngăn trường hợp này. |
| Daily Briefing 1–3 hành động | 1.915 ms | — | Gemini HTTP 503, không có nội dung live để nghiệm thu. Stub trên Web đã tạo, hiển thị và đọc lại hai hành động. |

Đã dùng đủ 6/6 provider attempts, gồm 4 HTTP 200 và 2 HTTP 503, không retry. Tổng token được SDK báo là 16.245 input và 1.499 output. Chưa đủ điều kiện đồng bộ sang cổng 1116. Cổng 16530 trở về stub và mạng egress live đã được dọn.

Phát lại nguyên văn ca mức chi mỗi ngày sau khi hỗ trợ kiểu câu điều kiện cho thấy verifier vẫn chặn vì `unsupported_transaction_count`. Clone có đúng **31 khoản chi và một khoản thu**. Candidate dùng số **32 giao dịch** để mô tả riêng tổng chi. Đối chứng offline chỉ sửa thành “31 khoản chi” đã hiển thị mức chi thử 34.974 đồng/ngày và 32.453 đồng/ngày cho Ăn uống. Ca hỏi giá và hạn chót mua laptop với stub cũng qua Web; fixture kiểm payload không có mục tiêu chung. Đây là kiểm tra sửa lỗi trên 16530, chưa thay đổi kết quả live.

Hồi quy cuối đạt 169 test Python, 103 subtest và 37 test Spring. Web build, TypeScript Mobile và bản tin hai hành động với stub đều đạt. Giữ nguyên 1116 vì chất lượng tư vấn tiết kiệm và kết quả live Daily Briefing của bản này chưa đạt.

[Nguyên văn câu trả lời trên Web, gồm ca replay](/D:/DATN/test-results/finbrief-16530-v4/web.jsonl) · [Candidate Gemini và token](/D:/DATN/test-results/finbrief-16530-v4/outputs.jsonl) · [Sổ 6 lượt HTTP](/D:/DATN/test-results/finbrief-16530-v4/dispatch.jsonl) · [SQL so sánh cùng kỳ](/D:/DATN/test-results/finbrief-16530-v4/sql-comparison.txt)

## Bản chốt cho đồ án

- **Số lượng giao dịch.** Spring tính `incomeCount`, `expenseCount` và `transactionCount` từ cùng truy vấn báo cáo và cùng tập dữ liệu. Adapter đưa số riêng vào evidence hiện tại; prompt Advisor và Briefing yêu cầu nói đúng đơn vị đếm. Ca đã tái hiện đối chiếu với SQL được 31 khoản chi, 1 khoản thu và tổng 32 giao dịch.
- **Mục tiêu tiết kiệm.** Advisor tính kịch bản từ bình quân chi ghi nhận trong ba tháng đã đóng. Với mục tiêu 2.000.000 đồng, bình quân trên clone là 10.983.238 đồng, mức chi thử là 8.983.238 đồng và chênh lệch đúng 2.000.000 đồng. Đạt trên phép tính, khả năng thực hiện vẫn chưa xác định khi chưa biết khoản có thể cắt và nghĩa vụ đến hạn. Kịch bản không có kết quả đo khi thiếu dữ liệu; mức chi thử được giới hạn dưới bởi 0. Gemini trình bày lời khuyên trên dữ liệu đó; không dùng thêm model hay tool.
- **Nhất quán dữ liệu.** Financial Assistant và Advisor lấy các chỉ tiêu báo cáo từ `personal_report_entries`. Bản tin áp dụng profile chỉ giao dịch cá nhân VND, nên có thể khác ở kỳ chứa phần chi nhóm được phân bổ. Ca đối chứng cùng principal, ngày 16/12/2026, có thu 0 đồng, chi 270.718 đồng và 3 khoản chi ở cả báo cáo Spring lẫn bản tin. Advisor được kiểm qua đúng API chat trên 16530 bằng stub và so kịch bản với SQL.
- **Lỗi nhà cung cấp.** Lượt đầu trên 16530 trả HTTP 503 từ Gemini sau 1.258 ms. Web nhận HTTP 503 với mã `AI_PROVIDER_UNAVAILABLE` sau 1.475 ms. Dừng nghiệm thu live theo điều kiện provider ổn định, không retry. Lỗi Python đọc output trả 502 với mã `BRIEFING_OUTPUT_INVALID`. Trạng thái chưa có bản tin vẫn là 409. Demo stub đạt ca tạo, lưu, đọc lại bản tin và ca tiết kiệm.
- **Hồi quy.** 170 test Python, 103 subtest, 45 test Spring, build Web và TypeScript Mobile đạt. Daily Briefing đã bật trên 16530 bằng stub. Có thể bật bản tin tại dashboard và dùng **Tạo bản tin thử ngay**. Cổng 1116 vẫn dùng dữ liệu và artifact cũ.

### Chuẩn bị đồng bộ 1116 và rollback

Kiểm tra chỉ đọc cho thấy database 1116 đang ở V86 và chưa có bảng Daily Briefing. Khi ca live đạt, lưu lại JAR và bundle hiện tại, ghi image ID Python và cấu hình Compose đã lọc, tạo backup PostgreSQL nhất quán, và rehearsal V87–V88 trên bản sao của chính 1116. Chỉ sau khi xác nhận lưu lượng Gemini ổn định, kiểm chứng chất lượng tư vấn và đối soát mẫu mới áp dụng migration bổ sung V87–V88, chuyển đồng bộ JAR/image/bundle và bật `APP_ANALYTICS_DAILY_BRIEFING_ENABLED=true`. Giữ cờ tạo tay dành riêng cho demo, giữ database hiện tại và không seed.

Rollback dùng bộ artifact hiện tại và tắt cờ Briefing. Hai migration chỉ thêm bảng/cột, nên khi trả lại artifact cũ cần giữ dữ liệu bản tin và các bảng bổ sung. Backup dành cho khôi phục sự cố dữ liệu; rollback artifact không yêu cầu phục hồi toàn bộ database. Quy trình này chưa thực thi trên 1116.

[Oracle SQL cho số đếm](/D:/DATN/test-results/finbrief-16530-final/counts-oracle.txt) · [Kịch bản tiết kiệm đã tính](/D:/DATN/test-results/finbrief-16530-final/savings-oracle.txt) · [Web và đối chiếu báo cáo](/D:/DATN/test-results/finbrief-16530-final/web.jsonl) · [Lượt Gemini 503](/D:/DATN/test-results/finbrief-16530-final/dispatch.jsonl)

## Nghiệm thu cuối ngày 17/12/2026

**Kết luận chung: FAIL tại cổng đồng bộ 1116.** Financial Assistant đạt ma trận nghiệp vụ offline. Financial Advisor chưa đạt về độ chính xác và độ đầy đủ. Daily Briefing đạt các kiểm tra lưu và đọc lại, chống trùng và mốc thông báo bằng dữ liệu thử nghiệm, còn thiếu nghiệm thu Gemini trên ba nhóm tài khoản. Giữ nguyên mã nguồn ứng dụng và prompt trong đợt này.

### Gateway và ngân sách live

Runtime dùng `gemini-flash-lite-latest`. Cấu hình có 5 alias cùng quota group `project_a`, giới hạn cục bộ 75 RPM, 1.250.000 TPM, 5.000 RPD và 8 lượt đồng thời. Đợt này xác nhận đường Gateway đến model qua ba phản hồi HTTP 200, chưa xác nhận quyền truy cập của từng alias hoặc hạn mức do Google áp dụng. Không lưu giá trị API key.

**4/12 provider attempts**, mỗi câu đã chạy dùng đúng một dispatch. Ba lượt đầu trả 200. Lượt thứ tư trả HTTP 503 ngay từ Gemini sau 2.733 ms và Web hiển thị `AI_PROVIDER_UNAVAILABLE`. Dừng tại đó, không retry, không đổi key để tiếp tục và không dùng 8 lượt còn lại. Đợt này không có 429, 504 hoặc timeout. Không có căn cứ để quy HTTP 503 cho quota, credential cụ thể hoặc database. Các lần 504/timeout cũ là sự cố riêng, nằm ngoài số đo bên dưới.

### Financial Advisor — FAIL

| Câu nghiệm thu | Trình duyệt / Gemini | Token vào / ra | Đối chiếu và kết quả |
| --- | ---: | ---: | --- |
| Mỗi ngày nên tiêu bao nhiêu? | 8.005 / 7.527 ms | 4.168 / 480 | **FAIL.** Gemini đề xuất khoảng 34.974 đồng/ngày từ 489.647 đồng chia 14 ngày. Phép chia gần đúng khớp SQL và số khoản chi là 31. Gemini còn nói sẽ dùng “vừa khít”, trong khi 34.974 × 14 = 489.636 đồng. Web trả fallback `unverified_calculation`, nên người dùng không thấy mức đề xuất. |
| Phân bổ theo danh mục cho phần còn lại của tháng | 7.395 / 7.066 ms | 4.288 / 360 | **FAIL về phạm vi.** Web công bố nguyên văn Gemini. Mức còn lại của Ăn uống 454.343 đồng, Mua sắm 14.114 đồng và Đi lại 21.190 đồng đều khớp. Câu mở đầu đặt tổng chi toàn tháng 7.186.542 đồng cùng hạn mức kế hoạch Sinh hoạt 4.256.167 đồng mà không giải thích khác phạm vi. Chi thuộc kế hoạch là 3.766.520 đồng. Nội dung chủ yếu lặp lại hạn mức còn lại, chưa phân tích thứ tự ưu tiên hoặc nghĩa vụ tài chính. |
| Tiết kiệm thêm 2 triệu mỗi tháng | 2.620 / 2.383 ms | 4.821 / 293 | **FAIL.** Bình quân tháng 9–11 là 10.983.238 đồng, mức chi thử 8.983.238 đồng, chênh lệch 2 triệu. Gemini nói có thể đạt mục tiêu, nhưng chưa phân bổ phần giảm theo các danh mục hoặc nêu rõ khả năng thực hiện còn chưa xác định. Web trả `unverified_calculation`, dù phép trừ và các giá trị kịch bản khớp Snapshot. |
| So với cùng kỳ tháng trước | 2.953 / 2.733 ms | — | **BLOCKED bởi provider.** HTTP 503. SQL ghi 6.304.365 đồng cho 01–17/11 và 7.186.542 đồng cho 01–17/12, chênh 882.177 đồng. |
| Laptop 20 triệu trong 5 tháng | — | — | **Chưa chạy.** Dừng batch sau 503. Mức chia đều là 4 triệu đồng/tháng nếu chưa dành trước khoản nào, chưa xác định tính khả thi. |
| Giảm chi Mua sắm 30% | — | — | **Chưa chạy.** SQL ghi 108.570 đồng đến 17/12. Kịch bản giảm 30% trên mức đã ghi nhận tương ứng 32.571 đồng nếu dùng làm mốc giả định cho kỳ tương đương. Không thể giảm hồi tố giao dịch đã phát sinh. |

Hai fallback trùng chính xác nhánh `unverified_calculation` trong `action_agent.py`. `numeric_text_error` phân loại mệnh đề có dấu hiệu tính toán, đối chiếu với tập giá trị có căn cứ và có thể giữ cả câu khi đề xuất dùng cách diễn đạt ngoài mẫu đã hỗ trợ. Log đợt này xác định được mã fallback và các giá trị đối soát, chưa chỉ ra chính xác token đầu tiên gây chặn. Ngoài ra, lỗi trộn phạm vi ở ca phân bổ đã xuất hiện trên giao diện, quan trọng hơn việc sửa riêng nhãn hoặc mẫu câu.

Tổng token cho ba lượt HTTP 200 là **13.277 input và 1.133 output**, không có tool call từ model hay vòng repair. Thời gian Web ở bốn lượt có P50 **5.174 ms**, P95 **8.005 ms** theo nearest rank, 2/4 dưới 4 giây nếu tính cả các phản hồi lỗi. Trong ba lượt có output của Gemini, chỉ một lượt dưới 4 giây và lượt đó bị giữ. Mẫu này không đạt mục tiêu tốc độ và quá nhỏ để ước lượng hiệu năng hệ thống.

[Câu hỏi và nội dung Web nguyên văn](../test-results/finbrief-16530-signoff/web.jsonl) · [Nội dung Gemini và token](../test-results/finbrief-16530-signoff/outputs.jsonl) · [Các lượt HTTP](../test-results/finbrief-16530-signoff/dispatch.jsonl) · [SQL read-only](../test-results/finbrief-16530-signoff/oracle.sql) · [Kết quả SQL](../test-results/finbrief-16530-signoff/oracle.txt)

### Daily Briefing — CONDITIONAL PASS offline, 0/3 live

- Sau khi khôi phục stub trên 16530, Playwright đọc được bản tin đã lưu và hiển thị đúng các hành động sau reload. Web và mã Mobile đọc cùng endpoint `/financial-briefings/today`. Build Mobile thành công, chưa mở bản tin trên thiết bị thật trong đợt này.
- Oracle PostgreSQL cô lập xác nhận tách VND, phân biệt chi trực tiếp và phần chi nhóm được ghi nhận, cách ly người dùng, chặn tạo trùng và chỉ chọn bản tin đủ điều kiện từ 08:00 theo múi giờ. Tắt thông báo thì không chọn bản tin. Đây là kiểm tra truy vấn scheduler, chưa nghiệm thu push thật lúc 08:00.
- Với tài khoản Advisor thử, phần chi ghi nhận và phần chi trực tiếp cùng bằng 7.186.542 đồng trong tháng đến 17/12. Snapshot của Briefing dùng phạm vi trực tiếp; Advisor có thể gồm phần chi nhóm ghi nhận. Khi hai phạm vi khác nhau, dùng đúng chỉ tiêu thay vì yêu cầu hai số luôn bằng nhau. Chưa chấm độ cá nhân hóa trên ba nhóm tài khoản vì batch dừng trước các lượt Briefing.
- Daily Briefing vẫn mở trên dashboard **16530**. Có thể xem bản tin đã lưu hoặc dùng **Tạo bản tin thử ngay** nếu tài khoản chưa có bản tin hôm nay. Runtime này đang dùng stub.

[Oracle lịch và chống trùng](../test-results/finbrief-16530-signoff/briefing-clock.log) · [Màn hình và dữ liệu đọc lại](../test-results/finbrief-16530-signoff/web.jsonl)

### Hồi quy và quyết định đồng bộ

| Nhóm | Kết quả |
| --- | --- |
| Financial Assistant | **PASS phạm vi offline.** 12/12 READ khớp các mốc SQL. 14/14 WRITE trực tiếp và 14/14 WRITE bổ sung qua nhiều lượt có proposal PENDING, khớp tham số và preview lưu trong PostgreSQL. Dấu vân tay chín bảng nghiệp vụ không đổi. |
| Python và Voice | **PASS cho các ca đã chạy trên môi trường phù hợp.** Windows đạt 336 test và 111 subtest, bỏ qua 18 ca, một ca lỗi vì thiếu `onnxruntime`. Docker chạy đúng ONNX Runtime 1.23.2 và Redis riêng, đạt cả 18 test Voice gồm ca Windows lỗi, session, replay, thu hồi quyền, isolation và barge-in. Còn các ca ngoài phạm vi môi trường fixture đã chạy. |
| Spring | **FAIL đối chiếu baseline catalog.** 72/73 test đạt, gồm quyền, receipt và quyết định Voice. `FinAiP0CatalogTest` thất bại vì schema baseline của `create_budget` bắt buộc `name`, còn runtime cho phép backend sinh tên và hỗ trợ `allocationOperation`. Đây là chênh lệch contract đã phát sinh từ thay đổi ngân sách, không phải lỗi PostgreSQL. Giữ assertion và ghi nhận cần xác nhận lại snapshot contract. |
| Web và Mobile | **PASS build.** Web build thành công. Mobile qua TypeScript và xuất được bundle Android/iOS bằng Expo offline. Chưa có nghiệm thu push hoặc âm thanh trên thiết bị thật trong đợt này. |
| 16530 và 1116 | Clone qua Flyway V86, V87, V88. Hash ba module Python kiểm tra khớp workspace trên image thực chạy. Sau batch đã trả clone về stub và dọn mạng egress, Redis và PostgreSQL tạm. 1116 vẫn ở V86. Chưa sao lưu, diễn tập từ bản sao riêng của 1116, migrate hoặc chuyển artifact vì cổng đồng bộ chưa đạt. |

[Ma trận 26 tool trên bản hiện tại](../test-results/finbrief-16530-signoff/matrix.log)

## Sửa các lỗi Advisor sau nghiệm thu

**CONDITIONAL PASS offline. Nghiệm thu live bị chặn bởi HTTP 503 từ Gemini.** Đợt này chạy trên bản sao synthetic riêng ở cổng 16531. Runtime và dữ liệu ở 16530, 1116 giữ nguyên.

### Nguyên nhân và kết quả replay

Replay đủ **17 candidate Advisor** trong bốn artifact đã lưu, bằng văn bản Gemini nguyên gốc và evidence fixture dựng từ SQL read-only trên clone. Payload đầu vào đầy đủ của các batch cũ không còn được lưu, nên phép thử đối chiếu verifier trên cùng oracle, không mô tả lại chính xác mọi tham số của từng lượt lịch sử. Kết quả chuyển từ 6 lên 8 candidate qua verifier, gồm 3 câu được phục hồi và 1 câu trộn phạm vi bị chặn mới.

| Candidate | Nguyên nhân xác định | Kết quả sau sửa |
| --- | --- | --- |
| Signoff Advisor 1, mức chi mỗi ngày | Mệnh đề “bình quân khoảng 34.974 VNĐ mỗi ngày” bị giữ vì verifier chỉ có khoản còn lại 489.647 đồng, thiếu phép chia theo 14 ngày. | Candidate nguyên văn qua verifier và Web. Backend tính mức làm tròn xuống **34.974 đồng/ngày**, tổng 14 ngày là 489.636 đồng. Khoản chênh 11 đồng là do làm tròn. |
| Signoff Advisor 2, phân bổ | Cả tổng chi tháng 7.186.542 đồng lẫn số chi thuộc kế hoạch 3.766.520 đồng đều có receipt. Verifier cũ kiểm chúng trong một tập giá trị, nên bỏ sót mệnh đề gắn tổng chi tháng với hạn mức kế hoạch 4.256.167 đồng. | Candidate nguyên văn bị chặn ở `unsupported_budget_scope`. Đối chứng có hai câu tách phạm vi vẫn qua kiểm tra. |
| Signoff Advisor 3, tiết kiệm | Hai mệnh đề chứa mức chi thử 8.983.238 đồng và giảm dự kiến 2.000.000 đồng bị giữ. Verifier cũ chỉ gắn căn cứ cho mức bình quân đã ghi nhận 10.983.238 đồng. | Hai số dẫn xuất được kiểm chứng theo đúng vai trò. Candidate nguyên văn vẫn bị chặn vì câu mở đầu gắn tổng chi tháng với kỳ kế hoạch Sinh hoạt. Một fixture chỉ sửa câu mở đầu để ghi rõ phạm vi toàn tháng đã hiển thị qua Web. |
| Hai candidate Advisor 1 ở batch V3 | Bình quân chi đã ghi nhận 422.737,76 đồng/ngày cần căn cứ theo chi và số ngày trong kỳ. | Cả hai qua trên oracle sau sửa. Candidate V4 dùng 32 giao dịch để mô tả riêng khoản chi vẫn bị chặn. |

### Hành vi của bản sửa

- Advisor tách tổng thu chi theo kỳ khỏi số đã chi thuộc phạm vi từng kế hoạch. Phép tính theo ngày dùng ngày chốt của Snapshot, ngày kết thúc kế hoạch và khoản còn lại. Kế hoạch tháng và quý chồng lấn vẫn giữ riêng. Backend tính tỷ lệ sử dụng, mức chia cho kế hoạch và danh mục.
- Kịch bản tiết kiệm giữ riêng mức lịch sử, mức thử và khoản giảm dự kiến. Phép chia mục tiêu mua laptop 20 triệu trong 5 tháng cho ra 4 triệu đồng/tháng nếu chưa dành riêng khoản nào. Giảm 30% trên mốc chi Mua sắm 108.570 đồng là kịch bản giảm 32.571 đồng và còn 75.999 đồng. Dữ liệu này không chứng minh số tiền đã tiết kiệm hoặc khả năng thực hiện.
- Snapshot tiếp tục cung cấp số dư nợ được phép đọc và báo rõ thiếu lịch nghĩa vụ đầy đủ hoặc chưa đối soát tiền dành riêng. Gemini chọn phương án và diễn đạt. Advisor không thêm vòng sửa hoặc model chấm. Receipt và phạm vi truy cập giữ nguyên.
- Baseline Spring giữ nguyên test so sánh đầy đủ catalog. `create_budget.name` tùy chọn trong schema tổng quát vì MONTHLY sinh tên ở backend. Loại kỳ khác vẫn bắt buộc tên tại bước kiểm nghiệp vụ. `allocationOperation` hỗ trợ `ADD`, `SET`, `INCREASE`. Baseline cũng ghi nhận hai thay đổi READ đã có và đã đối soát, gồm `get_budgets.categoryName` và `get_financial_overview` với mục Snapshot cùng tham số mô phỏng.

### Kiểm thử và tình trạng live

- **Python 535 test và 97 subtest đạt, 22 skip theo điều kiện môi trường. Spring 73/73 đạt.** Playwright chạy sáu lượt với stub trên 16531. Ca mức chi ngày được công bố nguyên văn, ca phân bổ sai bị giữ, và ca tiết kiệm đúng phạm vi, laptop và giảm 30% đều công bố. Ca so sánh qua stub chỉ kiểm tra đường đi và được đối chiếu bằng các candidate lưu trong replay. Sáu lượt không tạo proposal. Trace ghi 0 vòng repair.
- Đã thực hiện **1 lượt Gemini thật** qua Gateway để kiểm tra ca so sánh cùng kỳ. Gemini trả **HTTP 503 sau 2.387 ms**. Web báo `AI_PROVIDER_UNAVAILABLE` sau **2.662 ms**. Dừng ngay, không retry, không đổi key. Chưa có output, token live hoặc kết quả mới cho các ca Advisor và ba profile Daily Briefing còn lại.
- Đã dọn container, volume và network của clone 16531. Chưa đồng bộ 1116.

[Replay 17 candidate và mệnh đề gây chặn](../test-results/finbrief-advisor-repair/replay.jsonl) · [SQL dùng để dựng oracle](../test-results/finbrief-advisor-repair/oracle.sql) · [Web offline](../test-results/finbrief-advisor-repair/web-offline.jsonl) · [Provider 503](../test-results/finbrief-advisor-repair/dispatch.jsonl)
