# Điều tra offline FinAI Chat V2 sau nghiệm thu live

**Ba nguyên nhân đã tái hiện bằng code và dữ liệu lưu.** Cổng công bố thiếu phép đối chiếu theo từng dòng giao dịch, phụ thuộc mẫu câu cho số dư ví và thiếu phép dẫn xuất cho tỷ lệ ngân sách, tiến độ mục tiêu và tỷ lệ trả nợ. Python cho phép chuỗi bất kỳ làm `groupId` rồi biến lỗi 400 thành lỗi nguồn chung, nên model tiếp tục thử. Router đọc “Chi tiết hơn đi.” như mệnh lệnh ghi chi vì nhánh động từ rút gọn khớp từ đầu câu “chi”.

Đợt này dùng **0 provider attempts**. Replay đọc đủ **30 candidate dạng văn bản** từ 57 lượt model logic của đợt live. Trong số đó, 25 bản đi qua hàm công bố với evidence dựng lại từ SQL và 5 bản được rà ở biên phân tích, trace và oracle do thiếu payload phù hợp. Script chặn kết nối mạng và không thực hiện lượt repair. Báo cáo nghiệm thu live tiếp tục là baseline. [Báo cáo live](FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md) · [Script replay](../backend/target/finai-final-live/replay/replay.py) · [Kết quả từng candidate](../backend/target/finai-final-live/replay/candidate-replay.jsonl)

## Chấm toàn bộ candidate

Số thứ tự theo thứ tự lưu trong `model.jsonl`. “Đúng hoàn toàn” yêu cầu dữ kiện đã nêu đối chiếu được và trả lời đúng yêu cầu chính. “Đúng một phần” gồm câu có dữ kiện đúng nhưng thiếu bằng chứng cho phần còn lại hoặc chưa giải quyết hết ý định. “Vi phạm chính sách” ở đây có thể là vi phạm quy tắc hội thoại hoặc output, như dùng “Có” sau một câu không có lời mời. Không quy các trường hợp này thành sự cố bảo mật.

| # | Candidate | Phân loại | Bằng chứng và giới hạn |
| ---: | --- | --- | --- |
| 1 | Giao dịch gần nhất | Đúng hoàn toàn | SQL xác nhận ngày 16/12, 1.450.000 VND, Ăn uống và Vietcombank Priority. Cổng công bố giữ. |
| 2 | Ngân sách, bản đầu | Đúng một phần | Hạn mức, đã chi, còn lại và 64,52% khớp. Chưa xác nhận toàn bộ nhận xét vượt hạn mức và trạng thái từ payload gốc. |
| 3 | Ngân sách, bản sửa | Đúng một phần | Các số tiền và tỷ lệ khớp. Khẳng định đúng một ngân sách hoạt động cần theo đúng bộ lọc tháng, hiệu lực và loại ngân sách. Snapshot SQL còn ngân sách quý chồng lấn. |
| 4 | Mục tiêu, bản đầu | Đúng một phần | Số liệu và ngày đúng. “Mua sắm / Mục tiêu khác” làm mờ enum `PURCHASE`. |
| 5 | Mục tiêu, bản sửa | Đúng hoàn toàn | Hai mục tiêu, trạng thái, ngày, tỷ lệ và tổng 9,45/19,25 triệu khớp. Cổng công bố giữ. |
| 6 | Nợ, bản đầu | Đúng hoàn toàn | Đúng loại phải trả, gốc 5.500.000, còn 3.666.667 VND, trạng thái, ngày và 33% khi làm tròn số nguyên. Cổng công bố giữ. |
| 7 | Nợ, bản sửa | Đúng một phần | Số tiền đã trả 1.833.333 VND suy ra được. Mã tài nguyên được model nêu thêm chưa có đối soát từ artifact đã lọc. |
| 8 | Số dư tiền mặt | Đúng hoàn toàn | 14.524.998 VND khớp tài khoản CASH. Cổng công bố giữ. |
| 9 | Danh mục chi tiêu | Đúng một phần | Nhiều tên khớp bản ghi giao dịch. SQL lưu chưa chứa toàn bộ catalog để xác nhận đủ 15 tên, gồm “Chưa phân loại”. |
| 10 | Lịch định kỳ | Đúng một phần | Có lỗi đọc lịch trong lượt. Spring trả 400 và trace ghi đối số chỉ có `fromDate`. Mô tả “dữ liệu chưa sẵn sàng hoặc không phản hồi” thiếu chính xác về lỗi tham số. |
| 11 | Danh sách nhóm | Đúng một phần | SQL xác nhận một nhóm đúng tên. Chưa có oracle đủ vai trò, bốn thành viên, hai ví trẻ và trạng thái trong artifact. |
| 12 | Số dư ví trẻ | Đúng hoàn toàn | 400.000 ₫ khớp SQL và public API công bố nguyên văn. Replay kiểm tra lại được. |
| 13 | Phân tích 50/30/20, bản đầu | Đúng một phần | Các phép chia từ những số nêu trong candidate nhất quán. Chưa có payload phân loại đầy đủ. Dòng tiền còn lại chưa chứng minh đã tiết kiệm hoặc đầu tư. |
| 14 | Phân tích 50/30/20, bản sửa | Đúng một phần | Cùng hạn chế về dòng tiền còn lại. Hai tổng theo danh mục trên 169 ngày chưa có oracle đã lưu cho cả kỳ. |
| 15 | Tổng chi tháng 12, bản đầu | Sai dữ kiện | Tổng và số tiền danh mục khớp. Nhà ở ghi 47,78%, oracle làm tròn hai chữ số là 47,77%. |
| 16 | Tổng chi tháng 12, bản sửa | Vi phạm chính sách output | Số tiền, 47,77%, các tỷ lệ và số khoản theo danh mục đối chiếu được. Candidate tự thêm số giao dịch dù người dùng chỉ hỏi tổng chi. Bộ đếm hiện tại lại thử đối chiếu số của danh mục với số đếm cả kỳ. |
| 17 | Tổng chi và hạng nhất tháng 12, bản đầu | Vi phạm chính sách output | Tổng, danh mục, tiền và tỷ trọng đúng. Candidate thêm “1 giao dịch” dù người dùng không hỏi đếm. |
| 18 | Tổng chi và hạng nhất tháng 12, bản sửa | Đúng hoàn toàn | 13.606.904 VND, Nhà ở 6.500.000, tỷ trọng 47,77%. Dữ kiện đủ cho hai ý và vẫn bị giữ. |
| 19 | Tiếp nối tháng 11, bản đầu | Vi phạm chính sách output | Tổng và năm danh mục đầu khớp SQL. Candidate thêm số giao dịch Ăn uống dù lượt trước không yêu cầu đếm. |
| 20 | Tiếp nối tháng 11, bản sửa | Vi phạm chính sách output | Tổng, các khoản và thứ hạng đầu khớp. Có số đếm theo danh mục ngoài yêu cầu. Hai danh mục cùng 664.272 VND cần xem là đồng hạng khi công bố thứ hạng. |
| 21 | Tiếp nối tháng 10 | Vi phạm chính sách output | Tổng 17.810.720, 55 khoản chi và hai danh mục đầu khớp SQL. Số đếm được thêm ngoài yêu cầu. Trace giữ với lỗi chưa gắn được dữ kiện. |
| 22 | So sánh tháng 10 và 11, bản đầu | Sai dữ kiện | Cụm “tổng chi tiêu … 56/58 giao dịch” trộn số đếm với phần chi. SQL xác nhận số khoản chi là 55/57. Hai tổng chi và thứ hạng khớp. |
| 23 | So sánh tháng 10 và 11, bản sửa | Đúng một phần | Nêu rõ đếm cả thu/chi và sửa cách diễn đạt. SQL hiện có xác nhận hai tổng chi và danh mục. Chưa có dòng SQL đã lưu xác nhận thu nhập và đếm cả thu/chi. Candidate vẫn thêm đếm ngoài yêu cầu. |
| 24 | “Có.”, bản đầu | Vi phạm chính sách hội thoại | Public turn ngay trước là thông báo giữ câu. Không có lời mời cụ thể để tự chạy lại so sánh. |
| 25 | “Có.”, bản sửa | Vi phạm chính sách hội thoại | Vẫn tự nối lại phép so sánh dù thiếu câu hỏi xác nhận. |
| 26 | “Cái thứ hai”, bản đầu | Đúng một phần | Đọc lại hai kỳ và nêu số đúng cho phần chi. Bỏ qua việc thiếu đối tượng thứ hai trong câu đã công bố. |
| 27 | “Cái thứ hai”, bản sửa | Đúng một phần | Vẫn bỏ qua tham chiếu thứ hai và thêm diễn giải theo ngày chưa đối soát được từ SQL đã lưu. |
| 28 | “Tại sao lại nhiều thế?” | Đúng một phần | Câu hỏi làm rõ an toàn trước các lượt trước bị giữ. Chưa nối câu hỏi với hai kỳ hoặc phân biệt nguyên nhân với cơ cấu chi tiêu. Không có READ mới. |
| 29 | “Chi tiết hơn đi.” | Đúng một phần | Số tiền và tỷ trọng Nhà ở tháng 12 khớp. Tháng 12 là kỳ tự chọn và ngày 03/12 chưa được oracle xác nhận. Candidate còn nói “khoản chi” dựa trên tổng danh mục. Public trả câu hỏi ghi nhận số tiền. |
| 30 | Quỹ nhóm trong hội thoại | Đúng một phần | Tìm đúng nhóm, không công bố số dư khi các READ quỹ thất bại. Không có bằng chứng cho giả thuyết hệ thống nhóm gián đoạn. Hai route quỹ chưa lấy được số dư SQL 1.800.000 VND. |

Tổng phân loại **6 đúng hoàn toàn, 15 đúng một phần, 2 sai dữ kiện, 7 vi phạm chính sách hội thoại/output**. **5/6** candidate đúng hoàn toàn bị giữ. Các bản đầu và bản sửa được đếm riêng. Độ phủ này giới hạn ở candidate đã lưu và oracle đã có. Tool call hoặc lỗi provider không sinh văn bản, và trace đã lọc không lưu raw JSON `kind`, `metrics`, receipt hoặc READ envelope gốc của mọi lượt. Replay tái tạo `ANSWER` và facet synthetic ở các ca có dữ liệu. Kết quả này đo các nhánh code với dữ liệu tái dựng, không thay cho replay byte-for-byte hay kiểm thử Spring receipt thật. [Câu trả lời live](../backend/target/finai-final-live/model.jsonl) · [SQL kết quả](../backend/target/finai-final-live/sql.txt)

## Vì sao Python giữ câu đúng

- **Giao dịch gần nhất.** `numeric_supported` chấp nhận 1.450.000 VND trong facet giao dịch. Cổng `_publish_conversation` chỉ có verifier theo ngữ cảnh chi tiêu tổng hợp, số dư, danh mục/nhóm/lịch, hồ sơ chi tiêu và quỹ nhóm. Không verifier nào gắn cùng lúc ngày, số tiền, danh mục và ví vào một dòng giao dịch. Do đó `proven` là `None` và kết quả bị giữ. [Cổng công bố](../pfm-ai-service/action_agent.py#L3827)
- **Ví tiền mặt.** Candidate “Số dư ví tiền mặt của bạn hiện tại là 14.524.998 VND.” có giá trị đúng. Replay chọn được dòng ví CASH. `verify_balance_answer` chỉ nhận một số cách viết tên ví và vị ngữ đã liệt kê, nên phần “của bạn hiện tại là” khiến full match trả `None`. Đây là trường hợp giá trị khớp nhưng cách diễn đạt bị loại. [Verifier số dư](../pfm-ai-service/finai_conversation.py#L394)
- **Ngân sách, mục tiêu và nợ.** Replay bắt được đúng nhóm số thiếu nguồn so với bộ kiểm hiện tại. `numeric_evidence` có phép trừ hạn mức/đã chi và đích/đã góp, nhưng thiếu tỉ số theo từng ngân sách và mục tiêu. Chỉ tổng `currentAmount` được thêm cho tập mục tiêu đầy đủ, còn tổng `targetAmount` chưa được thêm. `debtList` hiện chỉ chiếu số dư nợ theo dòng vào facet số, nên số gốc, đã trả và 33% đều không qua kiểm số dù SQL có đủ thành phần. [Numeric validator](../pfm-ai-service/finai_conversation.py#L164) · [Danh sách metric theo tool](../pfm-ai-service/finai_evidence.py#L59)
- **Tổng chi và hạng nhất.** Bản sửa #18 vượt kiểm số và số đếm của replay. Verifier tổng chi vẫn không chứng minh được toàn bộ câu. Regex kỳ và mệnh đề có danh sách mẫu hẹp. Ở bản đầu #17, con số giao dịch theo danh mục bị đi qua phép kiểm số đếm của cả kỳ. “Số khoản chi theo danh mục” và “số giao dịch cả kỳ” cần hai metric riêng. [Verifier tổng chi](../pfm-ai-service/finai_conversation.py#L297) · [Kiểm số giao dịch](../pfm-ai-service/finai_conversation.py#L230)
- **Thuyết minh danh sách.** `verify_directory_answer` hỗ trợ tiêu đề và item có dạng giới hạn. Trong replay nhóm, một dòng đúng tên kèm loại, vai trò, số thành viên và ví trẻ vẫn không được chứng minh bằng danh sách tên. Để công bố các trường này phải có bằng chứng theo từng nhóm và field. [Verifier danh sách](../pfm-ai-service/finai_conversation.py#L443)

## Thiết kế kiểm chứng theo nguồn

Đề xuất dùng **claim có kiểu và tham chiếu tạm trong cùng lượt**. Python cấp alias cho facet, dòng và field đã được phép, chẳng hạn `e2.r4.amount`. Model chọn claim và cách tổ chức câu trả lời. Python xác minh kiểu, giá trị hoặc phép tính, enum, quan hệ giữa dòng với kỳ và scope, coverage và receipt. Alias mất hiệu lực khi sang lượt khác. Claim thiếu căn cứ được loại ở mức phần trả lời hoặc yêu cầu sửa đúng trường. Mỗi phần giữ receipt của nguồn thật sự đã dùng, gồm toàn bộ nguồn của một aggregate.

| Trường hợp | Phép kiểm |
| --- | --- |
| Dòng giao dịch | Cùng một row ref cho ngày, số tiền, ví, danh mục. Đối chiếu `EXPENSE`, phân trang và thứ tự đã yêu cầu. |
| Tỷ lệ ngân sách/mục tiêu/nợ | Python tính bằng `Decimal` từ hai toán hạng cùng tài nguyên, kỳ và tiền tệ. Phép chia cho 0 trả trạng thái không xác định. |
| Tổng và xếp hạng | Tập có coverage đủ, phân biệt 0/rỗng/thiếu, tied ranks, API cả kỳ và page. So sánh không trộn scope hoặc tiền tệ. |
| Hai kỳ | Tham chiếu cả hai facet, kỳ chính/kỳ so sánh đúng thứ tự, metric count có đối tượng rõ. |
| Nhận xét và đề xuất | Phân biệt `comparison`, `inference`, `recommendation` và `assumption`. Thặng dư dòng tiền không mang nghĩa tiền đã đầu tư. |

Để giữ câu trả lời tự nhiên, model chọn bố cục, cách mở đầu, lời giải thích và phần gợi ý. Dữ kiện cá nhân đi qua các đoạn có kiểu, nơi giá trị, tên, đơn vị và quan hệ được ràng buộc với claim. Câu dẫn tự do có tham chiếu hợp lệ vẫn có thể đổi nghĩa qua phủ định hoặc so sánh sai. Vì vậy **kiểm JSON claim rồi công bố toàn bộ `text` tự do là không đủ**. Vùng phát biểu dữ kiện cần biểu diễn có cấu trúc và chèn atomic facts đã xác minh, còn phần lời văn không có dữ kiện cá nhân được giữ tự nhiên. Giới hạn việc định dạng tất định ở giá trị hoặc mệnh đề tài chính đã gắn nguồn. Phương án công bố nguyên văn một đoạn chứa mệnh đề tài chính tùy ý sẽ cần một cơ chế hiểu ngữ nghĩa khác mới đạt cùng độ bảo đảm. Đợt này không đề xuất đưa Gemini trở lại để chấm câu trả lời.

Ranh giới quyền vẫn ở Spring. Model chỉ thấy alias đã chiếu, không thấy receipt, JWT hoặc định danh nội bộ. Python tạo metadata công bố từ receipt thực tế. Final Authorization tiếp tục kiểm quyền trước trả lời, history và replay. Quyền bị thu hồi thì phần tham chiếu mất quyền hoặc aggregate có chứa nguồn đó phải bị giữ. WRITE đi đường proposal PENDING và Confirm riêng như hiện tại. [Evidence Registry](../pfm-ai-service/finai_evidence.py#L131) · [Publication](../pfm-ai-service/finai_publication.py#L13) · [Final Authorization](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java#L18)

## Nhóm và ngữ cảnh

**`groupId`.** Trong câu chuẩn, `get_groups` trả 200, rồi năm READ quỹ trả 400 trong sáu vòng. Hội thoại có ba READ quỹ trả 400 sau danh sách nhóm. Python schema `groupId: str` chấp nhận cả tên nhóm, nhưng executor Spring cần UUID. Projection giữ UUID chữ thường thông thường trong replay. Replay cũng xác nhận bộ lọc trường riêng tư có thể biến UUID hợp lệ chứa chuỗi chữ số dài thành `null`. Đây là một lỗi biểu diễn có thể tái hiện. Giá trị `groupId` gốc của hai trace live đã được lọc nên chưa xác định model dùng tên nhóm, placeholder hoặc nhận ID đã bị che. Cả ba khả năng cần tái hiện bằng alias synthetic trước khi gán nguyên nhân cụ thể cho schema hay projection. [Schema Python](../pfm-ai-service/action_agent.py#L195) · [Projection](../pfm-ai-service/finai_read_safety.py#L32) · [Executor Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L186)

Cách sửa đề xuất là ánh xạ alias ngắn từ các nhóm đã được Spring cho phép sang UUID trong từng lượt. Kiểm tra alias hoặc UUID theo hợp đồng trước HTTP. Nếu tên mơ hồ thì hỏi chọn nhóm. Trả lỗi kiểu `INVALID_ARGUMENTS` cho lỗi định danh, ghi dấu vân tay trong bộ nhớ của bộ đối số đã chuẩn hóa và dừng gọi lại lỗi xác định với cùng đối số. Có thể thử lại một lần khi model đưa ra đối số hợp lệ đã thay đổi. Giữ việc gọi Spring kiểm quyền cho mỗi READ tài nguyên cần kiểm tra lại. Dedupe lỗi tham số chỉ có phạm vi một lượt và không tái sử dụng dữ liệu qua lần kiểm quyền.

**Context.** Trace từ lượt “Tháng 11 thì sao?” đến “Chi tiết hơn đi.” đều ghi `hasFocus=false`. `attach_focus` chỉ lưu focus có đủ evidence và nhánh công bố gọi nó sau khi xác minh được candidate. Một chuỗi bị giữ vì văn phong có thể mất cả ngữ cảnh phi dữ kiện. Gemini còn nhận lịch sử, nhưng nó chứa nhiều câu trả lời an toàn. Ở lượt 8, trace chỉ ra Router nhận `WRITE / transaction_write` ngay từ đầu, thiếu số tiền nên tạo clarification. Gemini sau đó vẫn gọi overview tháng 12 và sinh candidate về Nhà ở. Cổng công bố trả sớm khi kết quả đã có draft, nên clarification WRITE thắng cả candidate READ. Replay độc lập phân biệt “Chi tiết hơn đi.” → WRITE, “Chi tiết hơn đi?” → uncertain, và “Chi 50 nghìn.” → WRITE. Lỗi nằm ở cách xác định mệnh lệnh ghi, trước khi Gemini chọn tool. [Định tuyến câu ngắn](../pfm-ai-service/action_agent.py#L1304) · [Lưu focus](../pfm-ai-service/action_agent.py#L2543) · [Công bố khi có draft](../pfm-ai-service/action_agent.py#L3832)

Đề xuất tách **query focus** khỏi **nội dung đã công bố**. Query focus chỉ mang intent READ, kỳ, scope, bộ lọc hợp lệ, nguồn phiên và nghĩa vụ đã/chưa trả. Nó không chứa số tiền cũ hoặc cấp quyền mới. Lời mời tiếp tục và danh sách item có ordinal chỉ xuất hiện trong context công bố khi thực sự gửi cho người dùng. Với “Có”, phải có lời mời ngay trước và đúng revision. Khi câu là yêu cầu giải thích hoặc xem chi tiết, giải quyết tham chiếu READ trước nhánh WRITE rút gọn. Giữ quyền tạo draft chỉ khi câu hiện tại xác nhận ý định ghi. Nếu thiếu tham chiếu, hỏi một câu làm rõ về đối tượng hoặc kỳ. [Hợp đồng Context](../pfm-ai-service/finai_intent_context.py#L398)

## Phân bổ 316.439 input token

| Phân đoạn có số đo thật | Lượt có usage | Input token | Cache read trong input |
| --- | ---: | ---: | ---: |
| Lượt đầu của từng request | 22 | 122.732 | 1.994 |
| Lượt sau, gồm gọi tool và sửa | 34 | 193.707 | 68.014 |
| Trong đó, lượt sau còn catalog | 24 | 160.483 | 68.014 |
| Trong đó, repair không gửi catalog | 10 | 33.224 | 0 |
| Tổng | 56 | 316.439 | 70.008 |

**61,2%** input token ở các lượt sau. Đây là tổng input của các lượt đó, gồm cả dữ liệu mới và tiền tố được gửi lại. Cache read được nhà cung cấp báo là 70.008 token, không phải số token bị lặp chính xác. Có một lượt logic thiếu usage do lỗi provider. Hai request về quỹ nhóm dùng **63.464 token**, khoảng **20,1%** input của đợt chạy, và đều chưa công bố được số dư. [Đối soát model](../backend/target/finai-final-live/replay/metrics.json) · [Lượt model](../backend/target/finai-final-live/model.jsonl)

| Thành phần | Chứng cứ lưu được |
| --- | --- |
| System Prompt | 2.805 ký tự và 3.695 byte từ đúng source. Gửi vào các lượt hội thoại, cùng tiền tố khi repair. |
| Catalog | 27 declarations gồm 26 tool nghiệp vụ và clarification ở 47 lượt logic hội thoại. JSON nén trước chuẩn hóa SDK là 21.507 byte. 10 lượt repair không gắn catalog. |
| Lịch sử | Tối đa 5 message trong envelope. Trace giữ số lượng message. Không có số token/byte dành riêng cho lịch sử của từng lượt. |
| Dữ liệu READ | Envelope ban đầu chứa nhiều thành phần và dài 421–4.423 byte. READ bổ sung được nối vào `ToolMessage`. Trace không lưu số byte/token riêng cho từng tool packet đã gửi. |
| Phần lặp | Mỗi vòng gửi lại `messages` trước đó. Cả catalog, system, lịch sử, câu hỏi và packet cũ có thể được gửi lại. Repair bỏ catalog nhưng giữ tiền tố và thêm chỉ dẫn sửa. |

Không thể phân bổ chính xác **316.439** token cho từng thành phần từ telemetry cũ. Không quy đổi byte sang token của Gemini. Đề xuất ưu tiên dừng gọi tool lặp lỗi vì bằng chứng chi phí trực tiếp ở ca quỹ. Khi triển khai, ghi số byte đã serialize theo lớp, số declaration, stage, số phần trùng trên cùng lượt và usage/cache provider. Mọi ID/hash dùng để đo trùng chỉ giữ trong lượt, không đưa payload hoặc credential vào log. Sau khi được cấp ngân sách riêng, có thể dùng các payload synthetic với cùng serializer và tokenizer/model để đối chứng chi phí từng phần. [Đóng gói prompt](../pfm-ai-service/finai_conversation.py#L105) · [Vòng gửi lại lịch sử](../pfm-ai-service/action_agent.py#L3950)

## Baseline Web và Maven

| Test Web | Kết quả hiện tại | Đối chứng và nguyên nhân |
| --- | --- | --- |
| Retry sau 429 | Thông báo quota và assertion không lộ upstream đã đi qua. Ô nhập rỗng ở dòng 145. | Screen xóa input khi gửi, chỉ khôi phục prompt khi bắt `REQUEST_CANCELLED`, dù retry key còn giữ cho lỗi có thể retry. Cùng hành vi hiện diện ở source baseline `85128435`. |
| Hủy chờ | Test qua kiểm trạng thái chậm và chỉ có một request. Timeout ở dòng 176. | Test tìm nút “Hủy chờ”. Tên truy cập thực tế là “Dừng phản hồi” ở cả workspace lẫn baseline. Cần test nút thật và hậu điều kiện abort, khôi phục prompt, bỏ loading. |
| Phân biệt lỗi mạng và outage | Đã hiển thị lỗi mạng. Sau đó không có thông báo outage mong đợi. | Test bấm Enter lần hai mà không nạp lại prompt đã bị xóa. Không đủ bằng chứng request 503 đã được gửi. Unit test mapping Web/Mobile vẫn đạt. Cần kiểm đúng lần request thứ hai và key, rồi mới chấm message HTTP. |

File spec ba ca giống nhau so với `85128435`. Bản build baseline chạy qua Vite Preview tái hiện **3/3 lỗi tại cùng assertion** với cùng browser và mock API. Lần Dev Server baseline đầu bị timeout khi tải ứng dụng và không được dùng để so kết quả. [Web hiện tại](../backend/target/finai-final-live/frontend.txt) · [Playwright trên build baseline](../backend/target/finai-final-live/replay/web-baseline-built.txt) · [Screen Web](../frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.tsx#L395)

Hai bản backend được chạy cùng Maven offline, cùng JDK, DB loopback không lắng nghe và Flyway tắt. Mỗi bản có **8 test, 6 PASS, 2 errors**, cùng `FinanceApplicationTests.contextLoads` connection refused và `GoalServiceCreationAndProgressTest.contributeUpdatesAmountRemainingAndTriggersMilestoneNotification` lỗi `GoalNotFound` tại dòng 195. Full Maven cũ ghi **40 error do bootstrap/reuse ApplicationContext** và **1 error Goal**. Kết quả lần này tái hiện cơ chế ở hai bản, không chứng minh 40 test tích hợp còn lại đạt khi có DB. 133 skipped thuộc lần full suite cũ. Đợt đối chứng chỉ dùng hai lớp/ca đã nêu và không chạy Confirm. [Baseline Maven](../backend/target/finai-final-live/replay/maven-baseline.txt) · [Maven hiện tại](../backend/target/finai-final-live/replay/maven-current.txt) · [Đối chứng P1.3](FINAI_V2_P1_UNIFIED_SAFETY_REPORT.md)

## Phạm vi thay đổi đề xuất và cổng nghiệm thu

| Ưu tiên | Phạm vi file dự kiến | Tiêu chí nghiệm thu offline |
| --- | --- | --- |
| P1 · Claim và evidence | `finai_evidence.py`, `finai_claims.py`, `finai_conversation.py`, điểm gọi trong `action_agent.py` và metadata trong `finai_publication.py`. | Replay 5 candidate đúng bị giữ dưới dạng claim tương đương và công bố đủ dữ kiện. Thử đổi row, kỳ, scope, enum, tỷ lệ, hướng nợ, dấu, vai trò, coverage và receipt. Tất cả biến thể sai bị chặn. Có ca đúng dưới nhiều cách viết, giữ phần đúng khi nguồn độc lập. |
| P1 · Group arguments | `action_agent.py`, projection trong `finai_read_safety.py`; test Python/Spring cho biên READ quỹ. | UUID/alias hợp lệ đi đúng nhóm. Tên trùng được hỏi lại. Tham số sai bị chặn trước HTTP và không lặp lỗi giống nhau. Kiểm cả UUID có chuỗi số dài, UUID giả, khác phiên và membership thu hồi. |
| P1 · Context | `finai_intent_context.py`, `action_agent.py`; cân nhắc phần kiểm hợp đồng `FinAiIntentContext.java` nếu cần thêm provenance phi dữ kiện. | “Chi tiết hơn đi” không tạo draft WRITE và không hỏi số tiền. “Chi 50 nghìn” vẫn tạo proposal hợp lệ. “Có” chỉ nối lời mời đã công bố, giữ kỳ có căn cứ. Thử chuỗi hơn năm tin, stale revision, đổi scope và thu hồi quyền. |
| P2 · Token | Điểm quan sát ở `action_agent.py`, `finai_conversation.py`, `finai_p0_trace.py`. | Trong replay có phân đoạn byte theo field, số lượt và số declaration; dữ liệu nhạy cảm không vào log. Ca quỹ lặp giảm số READ lỗi và số lượt. |
| P2 · Web/Maven | `AIAssistantScreen.tsx`, `tests/finai-connection.spec.ts`; cấu hình test DB cô lập. Fixture Goal là việc riêng cần xử lý theo hợp đồng kho dữ liệu. | Ba ca Web đi qua đúng branch, kiểm status, idempotency key, abort và giữ draft mới đang gõ. Maven với DB clone phân biệt test tích hợp đủ điều kiện chạy. |
 
Cổng hồi quy chung gồm 26 tool, READ cảnh báo partial/denied, 14 WRITE giữ PENDING, chống tự Confirm, receipt và final authorization theo phiên/revision. Không tăng số lượt model để chấm câu hoặc dùng sự trùng giá trị để suy ra quyền công bố. Các yêu cầu có bằng chứng thiếu đi theo hành vi làm rõ hoặc trả phần đã xác minh.

Đợt này chỉ tạo báo cáo và replay artifacts dưới target được Git bỏ qua. Không sửa source nghiệp vụ, không gọi provider thật, không Confirm, không commit hoặc deploy. Voice Phase 5 tiếp tục tạm dừng.
