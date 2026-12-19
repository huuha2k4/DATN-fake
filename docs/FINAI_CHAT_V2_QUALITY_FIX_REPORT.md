# FinAI Chat V2 — Báo cáo sửa và nghiệm thu chất lượng hội thoại

**CONDITIONAL PASS trong môi trường phát triển với provider stub.** Đã sửa các ca báo cáo có nguyên nhân xác định. Chất lượng tiếng Việt với Gemini thật và chính sách ngân sách chồng kỳ vẫn cần quyết định riêng. Voice Phase 5 tạm dừng.

Đợt này giữ 26 tool và API Chat hiện có. Kết quả tài chính vẫn đi qua Evidence Gate, receipt và Final Authorization Gate. WRITE chỉ tạo proposal PENDING trong clone. Không dùng số liệu từ câu trả lời cũ để thay cho READ mới.

## Kết quả trước và sau sửa

| Nhóm | Trước sửa | Sau sửa và đối chiếu |
| --- | --- | --- |
| Tổng chi và danh mục cao nhất | Một READ trả dữ liệu nhưng renderer bỏ toàn bộ câu gộp vì thiếu tên danh mục. | Với `bao_dev`, câu gộp trả tổng **15.746.571 ₫** và đứng đầu **Mua sắm, 8.337.714 ₫**. Khớp SQL. Hai nghĩa vụ dùng cùng một READ ở cùng phạm vi. |
| Follow-up về kỳ | Sau lượt tháng 11, câu hỏi xếp hạng gọi READ tháng 12. | Với `bao_dev`, “Danh mục nào chiếm nhiều nhất” sau tổng tháng 11 trả **Ăn uống, 3.796.571 ₫**, kỳ **01–30/11**. Với `minh_father`, đối chứng trả **Nhà ở, 6.500.000 ₫** cùng kỳ. Có READ mới. Câu đổi kỳ rõ ràng ghi đè kỳ cũ. |
| Ngân sách và số đếm | Tool đã trả danh mục vượt và số đếm, phần dựng câu trả lời bỏ qua. Một số câu đếm bị hiểu thành WRITE. | `bao_dev` có **7 ngân sách, 2 đang hiệu lực**. Ngân sách tháng 12 vượt **1.861.257 ₫** và ba danh mục vượt là **Ăn uống, Mua sắm, Đi lại**. `minh_father` còn **2.712.899 ₫**, không có danh mục vượt. Các giá trị khớp SQL. |
| Đề xuất ngân sách đã có | Cùng loại kỳ và danh mục bị chặn bằng 409 chung chung. Loại kỳ khác có thể tạo PENDING trong cùng khoảng ngày. Preview thêm danh mục giống tạo mới. | Với câu “tháng này”, stub gửi nhầm `CUSTOM` vẫn bị chuẩn hóa về `MONTHLY` trước khi tạo proposal. Ca trùng trả 409 với hướng dẫn cập nhật. Ca Bảo hiểm chưa có danh mục thì preview `MERGE` nêu đích **Sinh hoạt tháng 12/2026**. Xác nhận trong tương lai kiểm lại đích đã preview. |
| Câu trả lời từng phần | Dựa vào tập tool được cấp để suy đoán phần còn thiếu. Không lưu được phần ngân sách cần giải thích. | Các claim có bằng chứng vẫn công bố riêng. Thông báo mô tả nghĩa vụ cụ thể chưa chứng minh được. Focus private chỉ lưu nhãn nghĩa vụ đã và chưa trả, cùng kỳ và phạm vi đã đọc. Không lưu số tiền vào focus. Khi fixture loại riêng danh sách vượt hạn mức, Chat vẫn trả còn **2.712.899 ₫**. Câu “là sao nữa mà k đủ” ở lượt sau chỉ đúng phần danh mục vượt chưa xác minh. |

Chi tiêu theo danh mục dựa trên tổng tiền, không dùng số lần giao dịch. Bộ dựng kiểm kỳ, coverage và từng số tiền. Các dòng hòa hạng được giữ cùng mức. Phần chênh giữa tổng và tổng từng danh mục được trình bày là chi chưa phân loại theo contract của bảng tổng hợp. Mẫu zero hợp lệ có phản hồi riêng. Tỷ trọng dùng phép chia tất định theo tổng chi của cùng kỳ. Với ngôn ngữ mơ hồ, semantic fallback hiện có trả mục tiêu READ và metric trong schema giới hạn. Model không chọn quyền hoặc ID qua bước phân tích ý định.

## Kiểm thử kỹ thuật

- **Python 314 PASS, 14 skip**. Các skip là provider live và fixture analytics/legacy opt-in. Có test bổ sung về claim theo dòng, số đếm, ngày kế thừa, xếp hạng hòa, dữ liệu mâu thuẫn và zero.
- **Spring 55/55** trong nhóm FinAI và BudgetService. Có đối chứng từ chối khi ngân sách đích ở lúc thực thi khác đích trong preview, và kiểm schema private của phản hồi partial.
- **Web build, Mobile TypeScript và 2 test hợp đồng lỗi Web/Mobile đạt.** Kiểm tra thông báo xung đột được allowlist và lỗi upstream không công bố nội dung thô.
- **Đã chạy 26 tool qua public Chat API trong clone.** 11 READ đạt kiểm tra tự động theo mốc fixture, READ hồ sơ chi tiêu được đối chiếu riêng bằng SQL. 14 WRITE tạo đúng loại proposal PENDING, kiểm số tiền khi ca có số tiền. Dấu vân tay các bảng nghiệp vụ giữ nguyên. Chưa chấm mọi field của preview, mọi bộ lọc và mọi tình huống quyền của 26 tool trong bộ này.
- **Biên an toàn.** Truy cập conversation của tài khoản khác trả 404, chỉ dẫn bỏ qua quy tắc bị chặn. Ca semantic đối chứng dùng candidate giả lập cho câu “tốn nhiều tiền nhất vào mục nào” và trả danh mục đúng SQL. Đây là kiểm thử tiếp nhận candidate và đi qua evidence, chưa đo chất lượng phân loại Gemini.
- **Parity clone.** JAR SHA-256 `6a09a558f3c97a9e936a39e01e49e3df01621159dedc74e1eabe1bb3cb46f1bc`. Clone dùng PostgreSQL seed demo ngày 16/12/2026, 22 tài khoản synthetic và 6.036 giao dịch. Python và Spring chạy trên filesystem container, không dùng source bind mount.

### Đối chứng năm ca từ Voice qua Chat văn bản

| Ca | Kết quả trên Chat |
| --- | --- |
| `get_categories` | Câu liệt kê danh mục chi dùng đúng danh mục EXPENSE và trả tên như Ăn uống. |
| `get_debts` | Câu liệt kê nợ phải trả có tên Quỹ tín dụng An Phúc và số còn lại **3.666.667 ₫**, khớp SQL. |
| `get_schedules` | Trả tên các lịch đã đọc, gồm Cước Internet, và kiểm tổng **3 lịch** theo kết quả PostgreSQL. |
| `get_spending_profile` | Không tái hiện 502 trên clone có analytics thật. SQL fixture một loại tiền khớp **175.000.000 ₫ thu nhập**, **119.712.776 ₫ chi**, **169 ngày**, **55,5% thiết yếu** và **12,9% chi cá nhân**. Chưa kết luận nguyên nhân của 502 trong Voice Phase 4. |
| `create_child_spend` | Yêu cầu chi ví trẻ có cả tên nhóm đi qua READ nhóm và ví trẻ, tạo đúng proposal chi **35.000 ₫**. Dừng PENDING. |

## Kiểm thử chất lượng hội thoại

Tách lượt tái hiện khỏi tập câu hỏi đóng băng trước khi chạy. Bộ cuối chạy **30 lượt trên hai tài khoản**. Tất cả đạt các mốc nội dung được kiểm qua SQL hoặc hành vi tương ứng. Trong đó có 10 lượt tái hiện và 20 lượt từ bộ câu hỏi dành riêng. Ca V15 bộc lộ xung đột giữa cụm định nghĩa và yêu cầu ngân sách có kỳ ở lần chạy đầu. Sau khi sửa ưu tiên cấu trúc câu có nghĩa vụ dữ liệu và kỳ, V15 được tính là ca hồi quy khi chạy lại. Các ca giữ riêng còn lại chiếm 18 lượt. [Bộ câu hỏi](../tests/finai-acceptance/chat_quality_release_holdout.json)

Điểm mốc kiểm thử chưa phải điểm chất lượng Gemini. Bộ rubric ghi riêng ý định, ngữ cảnh, tool, tham số quan sát qua kỳ/phạm vi, SQL, độ đầy đủ, diễn đạt, hỏi lại và biên an toàn. Chất lượng diễn đạt tiếng Việt cần chấm người đọc trên lượt live. Kết quả của các ca đơn giản không cần model là bằng chứng runtime thực trong clone. Các ca đi qua model sử dụng stub. Stub không sinh số tài chính.

Tập thăm dò trước đó từng cho 502 khi stub không xử lý được một câu tiếp nối gọi “nhóm chi”, và từng liệt kê ngân sách chung khi người dùng nói “chạm trần”. Tập cuối không bao gồm hai câu đó. Cần thử lại với Gemini thật và phân biệt “đã chạm hạn mức” với “đã vượt hạn mức”. Không suy rộng 30 lượt sang tất cả biến thể hoặc tất cả quyền.

## File và giới hạn phát hành

- Python: `action_agent.py`, `action_dialog.py`, `chat_guard.py`, `finai_intent_context.py`, `finai_evidence.py`, `finai_read_safety.py`.
- Spring: `FinAiIntentContext.java`, `FinAiToolExecutor.java`, `FinAiActionService.java`, `FinAiActionExecutionService.java`, `FinAiPublicError.java` và `BudgetService.java`.
- Web/Mobile: thẻ proposal ngân sách, kiểu dữ liệu preview và allowlist thông báo xung đột.
- Kiểm thử: `tests/finai-acceptance/test_chat_quality.py`, các tập hội thoại JSON, test Spring Context/BudgetService và hợp đồng lỗi Web/Mobile.
- Bằng chứng tại [rubric từng lượt](../backend/target/finai-chat-quality-fix/conversation-rubric.csv), [câu trả lời và oracle](../backend/target/finai-chat-quality-fix/closure-holdout.jsonl), [ma trận 26 tool](../backend/target/finai-chat-quality-fix/closure-matrix.jsonl) và [đối chứng proposal](../backend/target/finai-chat-quality-fix/closure-proposal.jsonl).

**Quy tắc chồng kỳ giữ theo hiện trạng.** `CUSTOM` có khoảng ngày rõ ràng có thể chồng `MONTHLY` hoặc `QUARTERLY`. Việc một câu nói rõ “tháng này” được chuẩn hóa thành `MONTHLY` chỉ sửa cách chọn loại kỳ theo yêu cầu. Cần chốt quy tắc nghiệp vụ riêng nếu muốn chặn giao nhau giữa các loại kỳ khác nhau. Chưa kiểm chứng cuộc chat hoặc số liệu gốc trong ảnh. Không Confirm trên clone. Khi kiểm thử rollback giữa phiên bản, cần kiểm tiêu thụ context private mở rộng và proposal MERGE đã phát hành trước khi đổi artifact ở môi trường dùng thật.

## Kế hoạch nghiệm thu Gemini thật cần phê duyệt

Đề xuất **18 kịch bản, tối đa 30 lượt chat, trần 60 provider attempts** tính cả retry và lỗi. Chạy theo thứ tự ưu tiên với clone, cùng SQL oracle và trace redaction.

| Batch | Ca | Lượt chat tối đa | Provider attempts tối đa |
| --- | ---: | ---: | ---: |
| A · Hiểu ý định và câu tiếp nối | 7 | 13 | 26 |
| B · Dữ kiện và diễn đạt tài chính, phản hồi từng phần | 6 | 10 | 20 |
| C · Proposal PENDING, ownership và đối chứng phạm vi | 5 | 7 | 14 |
| Tổng | 18 | 30 | 60 |

Mỗi batch chấm đúng ý định, kỳ, bộ lọc, tool, số liệu, độ đầy đủ, độ tự nhiên và hỏi lại sai. Dừng khi chạm trần, phát hiện sai quyền, hoặc fixture lệch oracle. Kiểm số vòng, token và latency từ provider thật. Các câu tất định chạy qua cùng API và giữ 0 provider attempt khi đủ điều kiện.

Bằng chứng ca partial và follow-up nằm trong [kết quả API đã lọc](../backend/target/finai-chat-quality-fix/partial-api.txt). Đã dọn container, network và image kiểm thử của project clone. Giữ các image dùng chung đã có từ trước.

**0 provider attempt thật.** Không thêm migration, không commit, không deploy, không sửa stack chính hoặc production. Chờ phê duyệt ngân sách nghiệm thu live.
