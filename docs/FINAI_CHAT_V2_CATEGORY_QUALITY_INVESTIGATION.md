# Điều tra FinAI Chat V2 — tổng chi và danh mục chi nhiều nhất

**Đã tái hiện hai lượt từ chối và xác nhận một lỗi chọn sai kỳ.** Lỗi chính ở bộ dựng câu trả lời có evidence. Bộ định tuyến và giải ngữ cảnh còn hai lỗi độc lập. Tạm dừng Voice. Đợt này chỉ điều tra và đề xuất.

## Danh sách lỗi gộp cho một đợt xử lý Chat V2

| Hạng mục | Phạm vi đã thấy | Tiêu chí kiểm lại |
| --- | --- | --- |
| Tổng chi và danh mục chi cao nhất | Câu gộp, câu hỏi xếp hạng riêng và biến thể tự nhiên | Đúng tổng và danh mục theo SQL. Mỗi phần có evidence. Trả được phần đã kiểm nếu nguồn còn lại thiếu. |
| Kế thừa kỳ và giải thích phần thiếu | Follow-up tháng trước rơi về tháng hiện tại. Câu hỏi tiếp nối về phần ngân sách còn thiếu bị từ chối. | Dùng kỳ đã xác nhận hoặc kỳ người dùng vừa đổi. Giải thích đúng phần thiếu và đọc lại khi cần. |
| Danh mục vượt ngân sách | Tool có danh sách vượt hoặc danh sách rỗng hợp lệ, Chat trả cùng thông báo chung. | Hiển thị đúng danh mục, xác nhận “không có” khi tập dữ liệu đủ, và phân biệt nguồn lỗi hoặc thiếu. |
| Đếm ngân sách và nhận diện READ/WRITE | Có số đếm nhưng Chat liệt kê. Cụm “đã lập”, “bản ghi” có thể chuyển câu hỏi đếm thành WRITE. | Trả số bản ghi hoặc số đang hiệu lực theo câu hỏi. Đếm không tạo draft WRITE. Ca tạo ngân sách hợp lệ vẫn tới proposal. |
| Đề xuất tạo ngân sách đã có | Ảnh cho thấy thẻ PENDING cho Ăn uống trong tháng. Cần phân biệt trùng hạn mức, thêm danh mục vào ngân sách đang có và tạo mới. | Trùng ý định đã có thì giải thích và để người dùng chọn có muốn cập nhật. Nếu thêm danh mục, preview phải nói rõ ngân sách đích. Không tự chuyển thao tác sang cập nhật. |

Gộp cả năm hạng mục vào một lần quyết định phạm vi. Chưa triển khai bất kỳ bản sửa nào.

## Phương pháp

Chạy 24 lượt qua API Chat công khai trong Docker clone, với JWT, Spring Boot, Python, Gateway, Redis và PostgreSQL. Dùng hai tài khoản synthetic của bộ seed Finora tại ngày 16/12/2026. Seed tạo 22 người dùng và 6.036 giao dịch. Trước khi dọn clone, PostgreSQL vẫn có 6.036 giao dịch và không có lịch tự thực thi đến hạn chờ xử lý. Câu hỏi được gửi nguyên văn, không gắn marker. Ở biên provider, stub chỉ gọi `get_financial_overview` khi model được cấp tool đó. Stub không có câu trả lời tài chính hoặc số tiền fixture. Không gọi Gemini thật.

Bảy file Python liên quan trong clone khớp SHA-256 với container AI local đang chạy. Spring clone dùng JAR workspace SHA-256 `c137c673fa49ab84ac0bdd192538c1541f16274de9e5edf86a82268a9aaede6a`. Spring của stack chính chạy bằng Maven. Chưa xác minh artifact Spring đang chạy đồng nhất với JAR clone. Kết quả làm rõ lỗi tái hiện ở pipeline Python và dữ liệu demo. Chưa đối chiếu con số 1.606.564 ₫ của tài khoản trong ảnh với dữ liệu gốc.

Oracle dùng SQL truy vấn độc lập trên `core.personal_report_entries` theo chủ tài khoản, loại EXPENSE và kỳ do đồng hồ clone cung cấp. Tổng lấy từ tập giao dịch ghi nhận vào báo cáo. Xếp hạng theo tổng tiền mỗi `category_id`, không theo số lần phát sinh.

| Tài khoản demo | Kỳ | Tổng chi từ SQL | Danh mục cao nhất theo SQL |
| --- | --- | ---: | --- |
| `bao_dev` | 01–16/12/2026 | 15.746.571 ₫ | Mua sắm, 8.337.714 ₫ |
| `minh_father` | 01–16/12/2026 | 13.606.904 ₫ | Nhà ở, 6.500.000 ₫ |

## Kết quả và log

Hai tài khoản cho cùng hành vi trên cả 12 kịch bản. Bốn lượt chỉ hỏi tổng chi trả đúng kỳ và khớp SQL. Hai tổng tháng 12 nằm trong bảng trên. Hai tổng tháng 11 qua recipe là 11.119.570 ₫ cho bao_dev và 17.220.448 ₫ cho minh_father. 16 lượt có READ nhưng trả “Mình chưa có đủ dữ liệu đã kiểm tra”. Hai lượt diễn đạt “Tháng này tôi tốn nhiều tiền nhất vào mục nào?” dừng trước READ. Hai lượt hỏi bóng đá bị từ chối đúng phạm vi, kể cả trong cuộc trò chuyện tài chính. Mọi lượt đều HTTP 200, không có proposal.

Mẫu trace từ `bao_dev`. Hai vòng trong bảng là vòng model logic với **provider stub**.

| Ca | Trace P0 | Intent / Context | READ và kết quả |
| --- | --- | --- | --- |
| “Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?” | `36fccf36-7703-4e3b-ae90-6319b7a5f7b2` | 2 READ cùng operation `overview`, route `single_module` | 1 READ HTTP 200, kỳ 01–16/12, 8 dòng `cashflow.byCategory`. Hai vòng stub, claim `unverified`, HTTP 200 với thông báo chung. |
| “Tổng chi tiêu tháng này” | `01d456e1-f4e3-49ef-a41a-f1d1381c5faa` | 1 READ, kết quả lưu focus PERSONAL với kỳ 01–16/12 | 1 READ, hai vòng stub, claim `grounded`. Trả 15.746.571 ₫, khớp SQL. |
| “Danh mục nào chiếm nhiều nhất” ngay sau câu tổng chi | `f0f46d79-7635-4ac1-b836-076cbb06fdaf` | `hasFocus=true`, cùng conversation. Vẫn route `single_module` | 1 READ, hai vòng stub, kỳ 01–16/12, claim `unverified`. Trùng kỳ hiện tại nên riêng ca này chưa chứng minh kế thừa đúng. |
| Câu tiếp nối trên sau “Tổng chi tháng trước” | `ac34cb17-5d25-46e7-b5ca-8a8505c8f90c` | `hasFocus=true`, cùng conversation, focus trước mang kỳ tháng 11 | READ nhầm về 01–16/12. Khi câu hỏi ghi rõ “Tháng trước”, READ dùng đúng 01–30/11 nhưng vẫn trả `unverified`. |
| “Tháng này tôi tốn nhiều tiền nhất vào mục nào?” | `ca5b4343-936f-4ee5-96eb-e2d30f6cb618` | `NONE/OUT_OF_DOMAIN`, route `no_personal_finance_intent` | 0 READ, 0 vòng model, `stopReason=p1_scope`. |

Log đối chiếu của 24 lượt, trace đã lọc và harness nằm trong `backend/target/finai-chat-quality/`. Không lưu JWT, HMAC hay API key trong bằng chứng. Trace backend có `tool_http=200`. Sau `p1_claim_validation=unverified`, bước `python_output_validation` chấp nhận nội dung an toàn đã có. HTTP 200 ở biên public vì vậy không đồng nghĩa với việc kết luận tài chính đạt.

## Nguyên nhân theo tầng

1. **Intent và multi-intent.** Câu đầy đủ được tách thành hai READ. Cả hai mang operation `overview`. Hiện thiếu nghĩa vụ phân biệt “lấy tổng chi” với “xếp hạng danh mục theo số tiền”. Biến thể nối bằng “và” thành một clause cũng có cùng kết quả. Biến thể “tốn nhiều tiền nhất vào mục nào” đi theo đường lỗi khác. Nó bị phân loại ngoài phạm vi ngay đầu, nên không đạt điều kiện `UNCERTAIN` để chạy phân tích ngữ nghĩa. [Intent](../pfm-ai-service/finai_intent_context.py#L197) · [Điều kiện gọi phân loại ngữ nghĩa](../pfm-ai-service/action_agent.py#L2332)
2. **Routing và tool.** `get_financial_overview` đủ để trả cả hai số liệu cho cùng kỳ và phạm vi. Trace chỉ cần một READ, trả cả `cashflow.summary` và `cashflow.byCategory`. `get_categories` chỉ là danh mục, còn `get_transactions` phân trang không phải nguồn để tự suy tổng. Plan hiện có xử lý hai danh mục đã nêu tên và một số yêu cầu phức tạp, chưa có plan cho xếp hạng danh mục trong ca này. Backend có `byCategory` theo tổng tiền. Trường `mostFrequentCategory` được chọn theo tần suất giao dịch và không phù hợp với “chiếm nhiều nhất”. [READ overview](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L490) · [SQL danh mục](../backend/src/main/java/com/finance/finance/modules/transaction/repository/TransactionRepository.java#L59) · [Planner](../pfm-ai-service/finai_planning.py#L50)
3. **Context.** Hồ sơ truy vấn của lượt tổng chi được lưu theo conversation và chuyển sang Python, thể hiện qua `hasFocus=true`. `merge_focus` chỉ nhận một số dấu hiệu quy chiếu. Câu “Danh mục nào chiếm nhiều nhất” không có dấu hiệu phù hợp. `contextual_read` không tạo route kế thừa và overview không nhận kỳ tháng 11. Ca đối chứng cho thấy default tháng 12 đã che lỗi ở cuộc hội thoại gốc. [Giải ngữ cảnh](../pfm-ai-service/finai_intent_context.py#L293) · [Gắn route sau giải ngữ cảnh](../pfm-ai-service/action_agent.py#L2284)
4. **Renderer, Evidence và Unified Finalize.** `overview()` gặp chữ “danh mục” mà không có `categoryName` thì trả danh sách claim rỗng. Quy tắc này bảo vệ câu hỏi về **một danh mục đã chỉ định**, nhưng áp nhầm sang yêu cầu **xếp hạng mọi danh mục**. Với câu gộp, nó còn bỏ luôn tổng chi đã đọc thành công. `verified_reply()` trả thông báo chung khi không có dòng hợp lệ. Nhánh trả từng phần chỉ chạy sau khi còn ít nhất một dòng và các điều kiện thiếu hiện tại không biểu diễn nghĩa vụ xếp hạng bị thiếu. Agent ghi `unverified` tại đây, trước Spring kiểm quyền công bố. Unified Finalize xử lý đoạn thiếu claim theo chính sách hiện tại. Không có bằng chứng cho thấy Spring thu hồi một câu trả lời tài chính đã qua kiểm chứng trong kịch bản này. [Renderer overview](../pfm-ai-service/finai_read_safety.py#L277) · [Kiểm claim và trả từng phần](../pfm-ai-service/finai_read_safety.py#L748) · [Agent chọn kết quả cuối](../pfm-ai-service/action_agent.py#L3406) · [Publication](../pfm-ai-service/finai_publication.py#L38)
5. **Evidence đã có phần có thể tái sử dụng.** Registry nhận số tiền theo từng dòng `byCategory`. Planner đối chiếu số tiền theo chỉ số dòng, kỳ, phạm vi và loại tiền khi so sánh danh mục đã chọn. Triển khai xếp hạng vẫn cần chứng minh tập danh mục phù hợp và đầy đủ, tổng theo đúng bộ lọc, cũng như quy tắc hòa hạng và khoản chưa phân loại. [Evidence extraction](../pfm-ai-service/finai_evidence.py#L190) · [Kiểm dữ liệu danh mục hiện có](../pfm-ai-service/finai_planning.py#L224)

## Phương án sửa đề xuất

- Thêm nghĩa vụ rõ ràng cho **tổng chi** và **danh mục chi nhiều nhất** trong các descriptor hiện có. Tách yêu cầu xếp hạng khỏi bộ lọc tên danh mục. Ghép hai nghĩa vụ vào cùng một READ khi principal, scope, kỳ, ví và bộ lọc trùng nhau.
- Khi lượt tiếp nối yêu cầu xếp hạng chi và có focus phù hợp, kế thừa kỳ và bộ lọc đã được xác nhận. Kỳ nói rõ ở lượt mới phải thắng focus. Luôn thực hiện READ mới với quyền hiện tại. Với câu trần không rõ kỳ hoặc phạm vi, hỏi đúng thông tin còn thiếu. Bổ sung biến thể tự nhiên vào định tuyến theo nghĩa, bảo toàn đối chứng ngoài tài chính.
- Dựng hai claim riêng biệt, mỗi claim có evidence và receipt. Chọn danh mục lớn nhất bằng phép so sánh tất định trên dữ liệu đầy đủ và có quyền. Nếu chỉ kiểm được tổng chi, trả tổng và báo chưa xác minh được danh mục. Nếu cả hai đều thiếu, giữ thông báo an toàn. Giữ Evidence Gate, Unified Finalize và Final Authorization Gate.
- Nghiệm thu lại trên SQL clone với hai tài khoản, tháng này và tháng trước, đổi kỳ rõ ràng, bộ lọc ví, tên danh mục, tập rỗng, hòa hạng, khoản không phân loại, dữ liệu thiếu, lỗi READ và quyền bị thu hồi. Kiểm đối chứng tổng chi, Fast Path, P4, câu ngoài phạm vi và conversation khác. Tiêu chí chính là đúng từng nghĩa vụ, đúng kỳ, đúng số tiền, đúng quyền và không hỏi lại khi đã có focus hợp lệ.

Đã dọn 5 container và network cô lập. Clone dùng PostgreSQL tmpfs. Giữ các image dùng chung đã tồn tại từ trước. Không còn tài nguyên mang nhãn đợt kiểm thử.

Phạm vi đã chứng minh là yêu cầu tổng chi kết hợp xếp hạng danh mục, câu xếp hạng đứng riêng, và follow-up cùng hoặc khác kỳ trên hai tài khoản demo. Chưa suy rộng sang mọi câu nhiều ý định. Không sửa source, không sửa dữ liệu nghiệp vụ để làm test đạt, không Confirm, commit hoặc deploy. Chờ phê duyệt phương án sửa.

## Bổ sung — ngân sách, danh mục vượt mức và câu hỏi tiếp nối

### Tái hiện và SQL

Chạy 16 lượt qua API Chat, JWT, Spring, Python, Redis và PostgreSQL clone. Dùng cùng seed demo 16/12/2026 và hai tài khoản synthetic. Stub chỉ chọn READ được Router cấp. Dùng hai kịch bản gọi tool cho câu gộp. Kịch bản đầu chỉ gọi `get_budgets`. Kịch bản đối chứng gọi cả `get_budgets` và `get_financial_overview`, cả hai trả HTTP 200. Không gọi provider thật. Không sinh proposal. Dấu vân tay SQL của giao dịch, ngân sách và chi tiết ngân sách giống nhau trước và sau.

Oracle lấy ngân sách có ngày bắt đầu trong tháng 12 theo contract `year=2026, month=12` của tool. Tính đã chi từ giao dịch EXPENSE ghi nhận theo danh mục và kỳ của từng ngân sách. So sánh từng danh mục bằng `chi > hạn mức`. Đếm riêng số bản ghi toàn bộ và số đang hiệu lực tại ngày kiểm thử.

| Tài khoản demo | Hạn mức / đã chi / còn lại tháng 12 | Danh mục vượt mức | Số ngân sách toàn bộ / đang hiệu lực |
| --- | --- | --- | --- |
| `bao_dev` | 9.087.314 / 10.948.571 / −1.861.257 ₫ | Ăn uống, Mua sắm, Đi lại | 7 / 2 |
| `minh_father` | 7.645.443 / 4.932.544 / 2.712.899 ₫ | Không có | 7 / 2 |

Số tiền trong ảnh không được đối chiếu với tài khoản gốc. Phép trừ hiển thị trong ảnh khớp nội bộ, 5.250.000 − 1.606.564 = 3.643.436 ₫. Cụm “tháng này” cũng có thể được hiểu là mọi ngân sách đang áp dụng trong tháng, gồm ngân sách quý. Bảng trên ghi rõ tiêu chí ngày bắt đầu trong tháng và đếm đang hiệu lực riêng để tránh đánh đồng hai phạm vi.

### Bằng chứng và nguyên nhân

| Kịch bản | Trace P0 mẫu | Kết quả và tầng lỗi |
| --- | --- | --- |
| “Ngân sách tháng này của tôi còn bao nhiêu và danh mục nào đã vượt ngân sách?” | `d92c5c3d-20e3-4a10-b1ad-dfa319c3dce4` | READ `get_budgets` trả đúng số dư và `exceededCategories` có ba tên. Chat trả hạn mức, đã chi và còn lại, rồi báo “chưa đủ dữ liệu”. Với tài khoản đối chứng, tool trả danh sách rỗng và Chat vẫn dùng cùng thông báo. |
| Câu gộp, đối chứng gọi cả hai READ | `a069507a-4b7c-465b-ac2a-0efa8e6b3952` | Cả hai tool thành công. Phần danh mục vẫn bị bỏ. Không có thiếu READ hay timeout trong đối chứng. |
| “là sao nữa mà k đủ” ngay sau câu gộp | `bf552e48-9e36-4d70-9934-3055838b118e` | Cùng conversation, trace có hai message lịch sử, `hasFocus=false`. Intent `NONE/OUT_OF_DOMAIN`, 0 READ, 0 vòng model, `p1_scope`. |
| “tôi có bao nhiêu ngân sách” và câu đính chính “tôi có tổng bao nhiêu ngân sách chứ k ohair ngân sách mỗi ăn uống” | `73b90396-d377-4f77-8c46-c0ecfbd1ef28`, `fcbf4112-4e3f-456e-88a1-358a3a8e8bfe` | `get_budgets` không lọc kỳ, trả `summary.totalBudgets=7` và `activeBudgets=2` khớp SQL. Renderer liệt kê từng ngân sách nhưng không trả số đếm. Clone tái hiện lỗi thiếu số đếm, không tái hiện việc chỉ hiện một ngân sách như ảnh. Chưa xác định phần chênh đó do dữ liệu gốc hay tham số tool của lượt thực tế. |
| “Đếm tất cả ngân sách tôi đã lập…” và “Có tất cả bao nhiêu bản ghi ngân sách?” | `23f44c6b-31c9-4c83-8c56-23bb9a57d593`, `024934bd-271a-4eea-a7fc-f7d6da5d5147` | Hai câu READ bị phân loại `budget_write` và hỏi hạn mức. Trace `missing_amount`, 0 READ, 0 proposal. |

- **Thành phần định dạng ngân sách bỏ hai trường backend đã trả.** `BudgetService` tính `exceededCategories` theo số chi thực tế từng danh mục và trả `summary.totalBudgets`. `budget_rows()` chỉ dựng hạn mức, đã chi và còn lại. Nhánh `get_budgets` không dựng claim danh mục vượt, kết quả danh sách rỗng, hay số lượng ngân sách. Evidence của `budgetList` hiện chiếu các trường tiền theo từng dòng, chưa chiếu các claim này. [BudgetService](../backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java#L810) · [Renderer](../pfm-ai-service/finai_read_safety.py#L357) · [Evidence](../pfm-ai-service/finai_evidence.py#L61)
- **Router dùng tool dự kiến thay cho nghĩa vụ nghiệp vụ.** Chữ “danh mục” thêm `get_financial_overview`; chữ “ngân sách” thêm `get_budgets`. `verified_reply()` đánh dấu thiếu phần khi một tool trong route không sinh dòng hợp lệ. Trong đối chứng, overview đã chạy, nhưng điều kiện bảo vệ câu hỏi danh mục khiến renderer overview vẫn không sinh claim. Vì thế thêm READ không sửa được ca này. `grounded` trong trace chỉ xác nhận các dòng đã dựng có evidence. [Intent tools](../pfm-ai-service/action_agent.py#L990) · [Điều kiện partial](../pfm-ai-service/finai_read_safety.py#L720)
- **Partial không lưu phần cần giải thích.** `attach_focus()` bỏ qua câu trả lời chứa “Phần còn lại”. Câu hỏi ngắn tiếp theo không khớp dấu hiệu follow-up của nhánh scope, nên bị từ chối dù lịch sử vẫn có trong request. [Lưu focus](../pfm-ai-service/action_agent.py#L2443) · [Scope fallback](../pfm-ai-service/action_agent.py#L2531)
- **Đếm ngân sách có thể bị hiểu thành ghi dữ liệu.** Từ “lập” trong mệnh đề “đã lập” và “ghi” trong danh từ “bản ghi” khớp `create_signal`. Khi cùng có chữ “ngân sách”, tín hiệu này dẫn tới `budget_write` dù cả câu đang yêu cầu đếm. [Tín hiệu tạo](../pfm-ai-service/action_agent.py#L1219) · [Route ghi ngân sách](../pfm-ai-service/action_agent.py#L1387)

### Đề xuất bổ sung vào cùng đợt sửa Chat

1. Biểu diễn riêng nghĩa vụ **số tiền còn lại**, **danh mục vượt hạn mức** và **số lượng ngân sách**. Một READ `get_budgets` đủ cho câu gộp khi cùng kỳ. Chiếu evidence cho danh sách vượt và số đếm theo bộ lọc. Chỉ trả “không có danh mục vượt” khi tập dữ liệu đầy đủ và trường vượt có mặt. Phân biệt số ngân sách toàn bộ với số đang hiệu lực. Không cộng hạn mức các kỳ chồng lấn để thay cho số lượng.
2. Lưu mô tả phần chưa trả được, gắn với conversation và kỳ. Câu “là sao nữa mà k đủ” cần giải thích đúng phần còn thiếu hoặc đọc lại với quyền hiện tại. Không sao chép số liệu từ câu trả lời AI cũ.
3. Ưu tiên cấu trúc câu hỏi đếm và mệnh đề quá khứ hơn sự xuất hiện đơn lẻ của “lập”, “ghi”. Giữ đối chứng tạo ngân sách và quy trình proposal để tránh sửa READ làm hỏng WRITE.
4. Nghiệm thu cả danh sách vượt có dữ liệu, danh sách rỗng hợp lệ, nguồn thiếu, ngân sách quý chồng tháng, nhiều bản ghi, câu đính chính và hội thoại khác. Câu trả lời partial phải nêu rõ phần nào thiếu và vì sao.

Log đã lọc và kết quả chi tiết của phần bổ sung lưu ở `backend/target/finai-budget-quality/`. Đã dọn 5 container và network riêng. Không có volume hoặc image tạm mới. Voice tiếp tục tạm dừng, chưa sửa source, chưa commit hoặc deploy.

## Bổ sung — Chat đề xuất tạo ngân sách trong kỳ đã có

Ảnh cho thấy yêu cầu “Tạo ngân sách Ăn uống 2 triệu cho tháng này” trả về thẻ `PENDING`. Thẻ cho thấy kỳ và tên danh mục hiển thị. Nó không cho biết `periodType` hoặc `categoryId` đã dùng để kiểm tra. Chưa đọc dữ liệu hay log của tài khoản gốc, nên chưa xác định nhánh cụ thể tạo thẻ trong ảnh.

### Kiểm chứng qua public API

Chạy bốn ca bằng JWT, Spring, Python provider stub và PostgreSQL clone từ seed demo. Fixture `bao_dev` có ngân sách `MONTHLY` “Sinh hoạt tháng 12/2026”, kỳ 01–31/12, hạn mức Ăn uống 2.030.061 ₫. Category ID và kỳ lấy từ SQL. Các ca khác chỉ thay tham số đề xuất để kiểm biên, không sửa dữ liệu nghiệp vụ. Ba class Spring liên quan kiểm tra và chuẩn bị ngân sách có SHA-256 khớp giữa file biên dịch trên stack local và workspace. Không gọi Confirm. Dấu vân tay của ngân sách, mục ngân sách và giao dịch giống nhau trước/sau.

| Ca | Kết quả | Request |
| --- | --- | --- |
| Câu nguyên văn, đúng ID Ăn uống, đúng `MONTHLY` và ngày 01–31/12 | Spring trả **409 `FINAI_STALE_PROPOSAL` trước khi tạo thẻ**. Public chỉ báo “xung đột dữ liệu”, thiếu lý do và hướng xử lý đã được service xác định. | `53477ae9-f896-497b-8dbd-a4955adb392c` |
| Cùng ngân sách tháng nhưng danh mục Bảo hiểm chưa có trong ngân sách | **200 PENDING**. Preview mang tên “Ngân sách Bảo hiểm”, cơ chế thực thi hiện tại sẽ thêm mục vào ngân sách tháng đã có nếu xác nhận. Nghiệm thu ở bước preview. | `c4355a71-1bf3-4e82-812f-78e9e50f255f` |
| Đúng ID Ăn uống, cùng ngày nhưng đề xuất `CUSTOM` | **200 PENDING**. Truy vấn tìm ngân sách trùng chỉ xét cùng `periodType`. Ca đối chứng chứng minh có đường tạo thẻ dù kỳ theo lịch và danh mục giống nhau. Chưa kết luận payload trong ảnh dùng nhánh này. | `2e3bab69-3729-4632-a8b4-4d609e6df7b0` |
| Cùng tên “Ăn uống”, ID thứ hai tìm thấy trong fixture, kỳ tháng | **403 `FINAI_RESOURCE_FORBIDDEN`**. Ca này không tạo thẻ. Không suy rộng sang mọi tình huống cùng tên. | `a8da9297-8b61-41b1-91de-34549fc0dd18` |

Ba tầng liên quan có vai trò khác nhau:

- **Python** phân loại đúng yêu cầu tạo và cho model chọn tham số. Các giá trị `MONTHLY` và `CUSTOM` đều hợp lệ theo schema. Ca thử chứng minh hệ thống tiếp nhận `CUSTOM` trong yêu cầu mô tả đúng khoảng ngày của tháng. [Schema](../pfm-ai-service/action_agent.py#L251) · [Định tuyến WRITE](../pfm-ai-service/action_agent.py#L1387)
- **Spring** chuẩn bị proposal trước khi lưu. Tìm xung đột theo người dùng, khoảng ngày, loại kỳ và ID danh mục. Cùng kỳ loại tháng nhưng danh mục mới thì nghiệp vụ hiện hành cho phép thêm vào ngân sách đã có. [Kiểm xung đột](../backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java#L150) · [Điều kiện truy vấn](../backend/src/main/java/com/finance/finance/modules/budget/repository/BudgetRepository.java#L121) · [Chuẩn bị preview](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L839)
- **Preview** hiện dùng chung nhãn tạo và dữ liệu của yêu cầu đề xuất, chưa công bố ngân sách đích khi thực thi sẽ gộp thêm danh mục. [Tạo hoặc gộp khi Confirm](../backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java#L179)

Bổ sung vào cùng đợt xử lý Chat: đối chiếu kỳ hiệu lực và danh mục người dùng có quyền trước proposal, giữ rõ ba trường hợp **tạo mới**, **thêm danh mục vào ngân sách đang có** và **đã có hạn mức**. Với “tháng này”, kiểm tra loại kỳ có phù hợp với yêu cầu. Với kỳ tùy chỉnh trùng ngày tháng hoặc kỳ quý thực sự chồng lấn, cần chốt quy tắc nghiệp vụ trước khi đổi điều kiện xung đột. Nếu đã có hạn mức, công bố thông báo an toàn, nêu ngân sách đã có và hỏi có muốn cập nhật. Không tự đổi create thành update. Nếu đề xuất thêm danh mục, preview cần hiện ngân sách đích. Giữ kiểm tra phiên bản, quyền và race tại Confirm.

Bằng chứng lưu tại `backend/target/finai-budget-proposal/`. Đã dọn tài nguyên Docker thử nghiệm. Không gọi provider thật, không Confirm, không sửa source, không commit, không deploy.
