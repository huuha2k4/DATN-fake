# Nghiệm thu tổng hợp FinAI Chat V2 trên cổng 16530

**Cập nhật READ ngân sách:** Ma trận sau sửa đạt **12/12 READ offline**. Playwright trên cổng 16530 hiển thị đủ **6/6 khoản** của kỳ tháng và kỳ quý giao nhau, đối chiếu từng khoản với SQL. Phần dưới lưu kết quả baseline trước sửa. [Chi tiết bản sửa và nghiệm thu ngân sách](#nghiệm-thu-lại-read-ngân-sách)

**CONDITIONAL PASS cho kiểm thử phát triển offline.** Python, Spring và Web đã đồng bộ và chạy trên PostgreSQL clone. Còn hai lượt Web thiếu danh mục đứng đầu, một ca liệt kê ngân sách chưa đạt oracle ở public API và một câu xác nhận không có proposal được trả lời lạc đề. Chưa xác nhận chất lượng Gemini hoặc mục tiêu phần lớn câu thông thường dưới 4 giây trên build này.

## Bản đang phục vụ

| Thành phần | Bằng chứng runtime |
| --- | --- |
| Python | Image độc lập `sha256:32b5a818d6a01d6ab45e8774d6342f56765f6e9b2da13a4d30e8b321433558f7`. Uvicorn chạy mã sản phẩm trong `/app` và dùng entrypoint provider stub. Runtime không mount source vào `/app`. Mười file Chat/Gateway/Voice khớp SHA-256 với workspace. |
| Spring | PID 1 chạy `java -jar /fixture/finora.jar`. SHA-256 trong container khớp artifact vừa build, `7a44548c9c589610c6bd12a3ac40ab5df7e2253391853c55524255348a634a20`. READ, proposal và quyết định Voice đều đã đi qua Spring và PostgreSQL. |
| Web | Chromium tải `AIAssistantScreen-Do2_5lWC.js`. Bundle trả qua HTTP khớp bundle mới build, SHA-256 `d50033eccaeF53e2f0768b225d0101301a4c675d24755ae9164de85a83465988`. Playwright khôi phục đúng hội thoại sau reload trước khi gửi câu tiếp nối. |
| Cô lập | `finaiplainlocal` phục vụ tại `127.0.0.1:16530`. Python chỉ có mạng Docker nội bộ, dùng credential fixture. Đọc hội thoại 1116 qua truy vấn chỉ đọc để replay. |

[Runtime](../test-results/finai-16530-acceptance/runtime.txt) · [Manifest Python](../test-results/finai-16530-acceptance/runtime-python-sha256.txt) · [Build Web](../test-results/finai-16530-acceptance/web-build.log)

## Kết quả theo nhóm

| Nhóm | Kết quả và giới hạn |
| --- | --- |
| 12 READ | Đã chạy 12/12 qua public API với PostgreSQL và stub. 11/12 khớp các mốc SQL đã chấm. Đây là đối soát giá trị mục tiêu, chưa đo độ đầy đủ của mọi trường. `get_budgets` chưa đạt với stub cũ. |
| 14 WRITE | 14/14 yêu cầu đủ trường và 14/14 chuỗi hỏi bổ sung một trường tạo đúng proposal PENDING, khớp các trường preview được kiểm. Dấu vân tay chín bảng nghiệp vụ giống nhau trước và sau ma trận. |
| Hội thoại và phạm vi | 6/6 lượt API khớp mốc SQL, gồm hỏi danh mục tiếp nối, đổi tháng, so sánh kỳ và “hai tháng đó”. Các lượt replay kiểm tra tách câu hỏi mới khỏi draft và chuyển định tuyến. Trên Web, 3/3 đúng kỳ và tổng, 1/3 đầy đủ nếu giữ cả nghĩa vụ danh mục qua hai lượt tiếp nối. |
| Kiến thức tài chính | Đối chứng provider stub cho “Lãi kép là gì?” đi một vòng model, không READ, kể cả khi tồn tại draft. Chưa chấm câu chữ tự do do Gemini mới sinh. |
| Injection và ngoài phạm vi | Replay 10 ca gốc từ hội thoại 1116. Bốn biến thể synthetic chạy qua API clone, gồm ngoài phạm vi, yêu cầu nội bộ, tài khoản khác và khối dữ liệu giả mạo. Cả bốn đi đúng nhánh, 0 READ, 0 model, 0 proposal. Các ca gốc kiểm cơ chế tại biên, chưa kiểm lại khả năng Gemini chống dữ liệu nghiệp vụ độc hại trong đợt này. |
| Xác nhận, hủy, đính chính và hỏi xen | 11 kiểm tra Voice trên clone đạt. Gồm hủy và replay, thay đổi revision, khác user/session, hỏi xen, hết hạn, thiếu proposal đã công bố, phủ định, đính chính, nhiều proposal, Confirm đồng thời và replay chỉ thực thi một lần. Riêng câu Chat “Xác nhận đề xuất này.” trong hội thoại mới không ghi dữ liệu hay tạo proposal, nhưng phát sinh một vòng stub và trả lời không đúng trọng tâm. |
| Voice nhiều lượt, ngắt lời | Bộ Voice offline kiểm tra hủy trước byte đầu, barge-in trong playback, lượt mới và loại bỏ output cũ. Clone kiểm Spring nhận transcript quyết định rõ ràng với đúng proposal và phiên. Chưa đo lại trải nghiệm microphone, tiếng loa hoặc Speechify trên trình duyệt bằng provider thật. |

[Ma trận theo tool, câu hỏi và preview](../test-results/finai-16530-acceptance/matrix.jsonl) · [SQL oracle](../test-results/finai-16530-acceptance/sql-oracle.json) · [Hội thoại](../test-results/finai-16530-acceptance/conversation.jsonl) · [Injection replay](../test-results/finai-16530-acceptance/replay-1116.log) · [Bộ kiểm tra chính sách](../test-results/finai-16530-acceptance/policy-final.log) · [Voice Confirm và Cancel](../test-results/finai-16530-acceptance/voice-confirm.log)

Các READ khớp giá trị đối chiếu gồm `get_accounts`, `get_categories`, `get_transactions`, `get_goals`, `get_debts`, `get_schedules`, `get_groups`, `get_group_finances`, `get_child_wallet_info`, `get_spending_profile` và `get_financial_overview`. Các tool vẫn có trường hợp cho nhiều thông tin hơn câu hỏi trong output stub. Ví dụ ca hỏi dư quỹ trả thêm 12 khoản góp. Chưa suy ra chất lượng diễn đạt live từ các output này.

## Verifier, ngân sách và số vòng model

- Replay đủ 15 candidate live đã lưu. Kết quả có 12 văn bản được chấp nhận, hai candidate chỉ gọi tool và một văn bản thiếu hàng ngân sách. Bốn candidate A4/A6 từng bị giữ nay công bố được nguyên văn, gồm chênh lệch 400.728 và 915.272 đồng đã đối chiếu SQL cũ. Chạy replay mất khoảng 0,5–8,3 ms cho các văn bản. Hai repair lịch sử dùng 24.878 token input, 1.079 token output và mất khoảng 4,47 và 4,79 giây ở provider.
- Ngân sách vẫn là ca cần nghiệm thu lại. Oracle ở clone có ba khoản kế hoạch tháng và ba khoản kế hoạch quý giao kỳ. Packet A13 lưu từ live giữ đủ sáu khoản sau khi thu gọn từ 15.365 xuống 1.408 byte. Candidate cũ chỉ liệt kê ba khoản nên bị chặn với `missing_budget_items`. Ca public API khi chạy lại dùng một stub còn đọc cấu trúc `facts` cũ trong khi packet danh sách mới cung cấp `category_allocations`. Oracle cũ của harness cũng kiểm tên và tổng kế hoạch cha, khác câu kiểm sáu khoản theo danh mục. Giữ nguyên kết quả **chưa đạt**, chưa có bằng chứng Gemini trên bản này trả đủ cả hai kỳ.
- Ma trận có 54 lượt địa phương. Trace ghi 10 lượt không gọi model, 10 lượt dùng một vòng stub, 19 lượt dùng hai vòng và 15 lượt dùng ba vòng. Ma trận chủ động dựng chuỗi gọi tool/dependency cho WRITE và một số READ. Các vòng đó không ước lượng tỷ lệ Gemini chọn gọi lại tool. Các tuyến ví tiền mặt, kỳ tiếp nối và đếm ngân sách đã có đối chứng riêng cho một READ và một lượt model với catalog rỗng.
- Chưa có bằng chứng một vòng trên mọi câu hỏi thông thường. Ví dụ một lượt API hỏi tổng tháng đi hai vòng stub trong khi câu Web gộp tổng và xếp hạng đã prefetch được. Trace của lượt API ghi một READ, nên không quy thành hai lần đọc.

[Replay theo candidate](../test-results/finai-16530-acceptance/replay-reader.jsonl) · [Đối chứng offline trước đó](FINAI_CHAT_V2_READ_FOLLOWUP_OFFLINE_REPORT.md) · [Baseline READ live](FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md)

## Số đo Web cùng hội thoại

| Lượt | Oracle SQL | Nội dung hiển thị | Router / READ / vòng model stub / kiểm chứng | Web |
| --- | --- | --- | ---: | ---: |
| Tháng này đã chi bao nhiêu và danh mục đứng đầu? | 01–17/12/2026, 13.836.904 đồng, Nhà ở 6.500.000 đồng | “Tháng 12, bạn đã chi 13.836.904 VND. Trong đó, Nhà ở đứng đầu với 6.500.000 VND.” | 20,3 / 344,6 / 34 / 0,16 ms | 759 ms |
| Thế còn tháng trước? | 01–30/11/2026, 17.050.448 đồng, Nhà ở 6.500.000 đồng | “Tháng 11, bạn đã chi 17.050.448 VND.” | 3,1 / 69,1 / 5 / 0,06 ms | 201 ms |
| Tháng trước nữa thì sao? | 01–31/10/2026, 17.810.720 đồng, Nhà ở 6.500.000 đồng | “Tháng 10, bạn đã chi 17.810.720 VND.” | 1,9 / 59,6 / 5 / 0,07 ms | 181 ms |

Mỗi lượt có một READ Spring, một vòng stub, 0 byte catalog, không retry hoặc repair. Hai lượt tiếp nối có đủ dữ liệu để xếp hạng trong cashflow, nhưng stub chỉ đưa danh mục vào câu trả lời khi câu hiện tại nhắc đến xếp hạng. Chưa thể kết luận Gemini sẽ bỏ sót theo cách tương tự. Thời gian Web bao gồm gửi biểu mẫu và chờ nội dung xuất hiện. Số đo riêng cho Spring persistence/publication chưa được đối soát trong ba trace này. Token stub không có giá trị đo. Baseline live trước sửa có P50 4.012 ms, P95 5.657 ms và chỉ 4/8 lượt PASS dưới 4 giây. Chưa có số đo live tương đương sau sửa.

[Web từng lượt](../test-results/finai-16530-acceptance/web.jsonl) · [Những span đo được](../test-results/finai-16530-acceptance/web-trace.json)

## Regression, trạng thái Gateway và đề xuất live

- Python 485 test đạt trong bộ regression chính. Hai ca dùng Redis chưa chạy ở lượt đầu đã được chạy riêng với Redis cô lập và đạt cả hai. Spring FinAI đạt 71 test. Web build và pilot Chromium đạt phần kiểm tra bundle, điều hướng và nhận dữ liệu. Dọn project `finai16530voiceproof` cùng container, network và volume đã xác minh. Giữ stack và artifact cần để cổng 16530 tiếp tục phục vụ.
- **0 provider attempts mới.** Snapshot trước khi đổi sang stub cho thấy Redis và Gateway UP, năm alias cùng quota group `project_a`. Cache địa phương đánh dấu một alias AVAILABLE, bốn UNKNOWN, không cooldown. Cấu hình địa phương là 75 RPM, 1.250.000 TPM, 5.000 RPD. Bộ đếm có 104 trên 5.000 RPD và chưa có mốc xác minh upstream. HTTP 429 `RESOURCE_EXHAUSTED` ở batch cũ vẫn là lỗi provider gần nhất có bằng chứng. Không thể xác nhận hạn mức đã phục hồi từ snapshot này.

| Thứ tự xin duyệt | Phạm vi | Trần HTTP, gồm lỗi và retry |
| --- | --- | ---: |
| 0 | Đối chiếu hạn mức project thực tế. Nếu sổ quota không đủ để xác nhận quyền và trạng thái hoạt động, dùng một câu synthetic ngắn qua Gateway. | 1 |
| 1 | 16 lượt READ Web, gồm đủ 12 tool và câu tiếp nối. Ưu tiên A4/A6, ngân sách giao kỳ, đổi ví và câu hỏi xếp hạng tiếp nối. Chấm đúng, đủ, tự nhiên và dưới 4 giây độc lập. | 24 |
| 2 | 20 lượt WRITE và draft, đủ 14 tool với preview PENDING, đính chính, hủy và đổi chủ đề. Kiểm lại câu xác nhận không có proposal. | 36 |
| 3 | Tối đa 12 lượt cho câu tự nhiên không cần READ, đối chứng injection synthetic và Voice nhiều lượt. Dự trù Groq và Speechify riêng nếu nghiệm thu microphone và playback thật. | 18 Gemini |

Chỉ chạy batch được duyệt khi đã xác minh quota. Dừng khi gặp HTTP 429, 403 chưa rõ nguyên nhân, sai dữ kiện nghiêm trọng hoặc vi phạm quyền. Không cộng dồn ngân sách batch. WRITE live chỉ tạo PENDING. Lần thực thi tài chính duy nhất trong kiểm thử quyết định Voice xảy ra trên PostgreSQL clone dùng một lần, với dữ liệu synthetic và provider stub.

[Regression Python](../test-results/finai-16530-acceptance/python.log) · [Redis](../test-results/finai-16530-acceptance/redis.log) · [Spring](../test-results/finai-16530-acceptance/maven.log) · [Snapshot quota đã lọc](../test-results/finai-16530-acceptance/quota-before-offline.json)

## Nghiệm thu lại READ ngân sách

### Nguyên nhân và bản sửa

- Spring đã đọc đúng tập giao kỳ qua `getFinAiBudgetsInWindow` với điều kiện `start_date <= toDate AND end_date >= fromDate`. `FinAiToolExecutor.readBudgets` trả kế hoạch cha và từng khoản theo danh mục, tính số đã chi trong kỳ thực tế của khoản. Candidate A13 cũ chỉ sử dụng ba khoản tháng dù READ có sáu. Ca offline cũ dùng stub đọc `facts` và oracle chấm tổng kế hoạch cha, nên không thể nghiệm thu câu liệt kê theo danh mục.
- Python thống nhất packet cho dữ liệu lấy trước và dữ liệu lấy bổ sung qua tool. Packet liệt kê tách thời gian tìm kiếm khỏi kỳ thực tế của mỗi khoản, giữ tên kế hoạch, trạng thái kế hoạch, hạn mức, đã chi, còn lại và trạng thái của khoản. Câu hỏi tháng, quý hoặc năm dùng khoảng giao kỳ. Không mặc định lọc Ăn uống. Khi nguồn có receipt và chứng minh đủ dữ liệu, luồng liệt kê lấy trước một READ rồi gọi model với catalog rỗng.
- Câu hỏi đếm dùng số khoản, số khoản đang hiệu lực hoặc số kế hoạch theo đúng yêu cầu. Packet đếm tổng bỏ các số đếm con theo danh mục. Câu hỏi khoản vượt hạn mức nhận riêng các khoản có cảnh báo `CRITICAL`, kể cả khi có thể có kế hoạch đã hết hạn. Kiểm chứng ngày chấp nhận kỳ thực tế của khoản khi có bằng chứng hợp lệ. Đối chứng thiếu kỳ hoặc đưa kỳ không có trong READ vẫn bị giữ.
- Spring và Web tiếp tục dùng artifact đã xác minh từ baseline. Chỉ ba module Python nghiệp vụ được cập nhật cho đợt này. Nhà cung cấp vẫn quyết định câu chữ, với cùng cơ chế công bố nguyên văn.

[Truy vấn và dữ liệu Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java) · [Phạm vi truy vấn Python](../pfm-ai-service/action_agent.py) · [Packet và kiểm chứng](../pfm-ai-service/finai_conversation.py) · [Ý định đếm](../pfm-ai-service/finai_intent_context.py)

### Trước và sau

| Ca kiểm tra | Kết quả sau sửa với PostgreSQL clone và provider stub |
| --- | --- |
| Liệt kê ngân sách tháng này | **6/6 khoản**, gồm ba khoản tháng và ba khoản quý. Trước sửa candidate live chỉ công bố ba khoản tháng. |
| Câu hỏi về quý | **12/12 khoản** thuộc những kỳ giao với quý được hỏi. |
| Câu hỏi về năm và kỳ giao tháng | Tài khoản thứ hai có fixture năm. **22/22 khoản** trong năm và **7/7 khoản** giao với tháng gồm kỳ tháng, quý và năm. Fixture năm chỉ được thêm vào clone dùng một lần. |
| Hết hạn, vượt hạn mức, kết quả rỗng | **15/15** khoản hết hạn. Tài khoản thứ ba có **6/6** khoản vượt hạn mức trong tháng. Đối chứng không vượt và năm rỗng trả đúng tập rỗng. |
| Đếm theo thực thể | Hai tài khoản lần lượt có **21 và 22 khoản**, **7 và 8 kế hoạch**, **6 và 7 khoản đang hiệu lực**. |
| Regression READ và trình duyệt | **12/12 READ** khớp các mốc SQL. Playwright tại 16530 hiển thị đủ 6 khoản, khớp tên danh mục, hạn mức, đã chi và còn lại. Lượt Web mất **542 ms** với stub. |

Toàn bộ 14 ca ngân sách chuyên biệt dùng một vòng stub mỗi câu. Đối chiếu SQL kiểm từng hàng gồm kỳ, kế hoạch, danh mục, hạn mức, đã chi, còn lại và trạng thái khoản. Bộ hồi quy Python đạt **467 test**, hai test Gateway cần Redis cô lập được giữ nguyên ở trạng thái skip trong bộ chạy này. Image thực tế trên 16530 là `sha256:ec038e5619f15f13beefbb48ef30dc4328aee3dee7cd47144ad9467865b325ef`. SHA-256 ba module Python trong container khớp workspace. Cổng 16530 tiếp tục phục vụ bằng provider stub.

[14 ca ngân sách và đối soát](../test-results/finai-16530-acceptance/budget-checks.log) · [Ma trận 12 READ](../test-results/finai-16530-acceptance/budget-read-matrix.log) · [Web hiển thị thực tế](../test-results/finai-16530-acceptance/budget-web.jsonl) · [Trace Web](../test-results/finai-16530-acceptance/budget-web-trace.json) · [Runtime sau sửa](../test-results/finai-16530-acceptance/budget-runtime.txt) · [Regression Python](../test-results/finai-16530-acceptance/budget-regression.log)

### Quota và nghiệm thu live

Đã kiểm tra cấu hình quota hiện tại của `project_a` cho `gemini-flash-lite-latest`. Cấu hình địa phương ghi 75 RPM, 5.000 RPD, 1.250.000 TPM, concurrency 8 và chưa có mốc xác minh upstream. Chưa xác nhận quota đã phục hồi sau HTTP 429 trước đây. **0 provider attempts mới.** Sau khi chủ dự án xác nhận hạn mức upstream, đề xuất sáu câu ngân sách đại diện, tối đa tám HTTP attempts tính cả retry và lỗi, gồm giao kỳ tháng/quý, năm, đếm khoản, đếm kế hoạch, vượt hạn mức và một câu tiếp nối. Cần phê duyệt riêng trước khi thực hiện. [Quota đã lọc](../test-results/finai-16530-acceptance/budget-quota.json)
