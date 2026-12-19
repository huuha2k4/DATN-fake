# FinAI Chat V2 bỏ hoàn toàn lượt Gemini chấm câu trả lời

**Đã xóa `review_messages` và đường gọi kiểm chứng ngữ nghĩa trong luồng công bố.** Trace qua public API với provider stub ghi nhận 0 lượt chấm câu trả lời. Câu đã kiểm chứng được công bố nguyên văn. Câu có dữ kiện quan trọng chưa đủ căn cứ nhận thông báo an toàn ngay, không gọi model thêm chỉ vì văn phong mở.

Kết quả nghiệm thu **có điều kiện về độ phủ câu trả lời**. Cả 26 tool có mặt trong ma trận và chạy qua Spring/PostgreSQL clone. 8/12 READ công bố dữ kiện khớp oracle, còn 4/12 giữ lại câu trả lời vì bộ kiểm chứng chưa gắn được toàn bộ mệnh đề tài chính với nguồn. 14/14 WRITE tạo đúng proposal PENDING.

## Luồng hiện tại

- [action_agent.py](../pfm-ai-service/action_agent.py) giữ vòng gọi tool bổ sung và tối đa một lượt sửa output có lỗi cụ thể. Trace phân biệt lỗi hợp đồng, số tiền/tỷ lệ/số lượng thiếu căn cứ và mâu thuẫn với bằng chứng đã gắn kỳ. Văn bản chưa xác minh hoặc có nội dung không an toàn không kích hoạt lượt chấm hoặc lượt sửa chỉ vì thiếu hiểu biết về cách diễn đạt.
- [finai_conversation.py](../pfm-ai-service/finai_conversation.py) sử dụng số tiền, tỷ lệ, số lượng, kỳ và phạm vi đã đọc để kiểm dữ kiện. Danh sách được kiểm theo tập có receipt và đủ coverage. Số dư ví, quỹ nhóm và báo cáo dòng tiền chỉ công bố khi đối chiếu đúng nguồn. Lời khuyên tài chính chung có thể giữ nguyên khi đi cùng phần dữ kiện đã xác minh và không đưa vào một mệnh đề cá nhân mới.
- Giữ nguyên System Prompt, JSON phản hồi, cửa sổ 5 tin nhắn, catalog 26 tool, Gateway, Evidence Registry và phân quyền Spring. Candidate đạt kiểm chứng giữ nguyên chuỗi `text`. Proposal PENDING và Confirm theo hợp đồng cũ. Nhánh kiểm ý định trước một tool WRITE do Gemini đề xuất vẫn nằm ở biên trước proposal, tách khỏi luồng công bố văn bản.
- Harness nghiệm thu cũ đã bỏ tham chiếu tới prompt kiểm chứng bị xóa. Renderer cũ không tham gia cổng công bố này.

## Trace tình huống qua public API

| Ca | Lượt stub | Kết quả |
| --- | ---: | --- |
| Lấy đúng tổng chi trước khi gọi model | 1 | Công bố nguyên văn, khớp SQL |
| “Tháng 11 thì sao?” trong cùng hội thoại | 1 | Giữ đúng kỳ, công bố nguyên văn |
| Gemini yêu cầu READ bổ sung | 2 | Một lượt chọn tool và một lượt trả lời |
| Số tiền sai có thể xác định | 2 | Một lượt sinh và một lượt sửa |
| Số liệu đã xác minh kèm lời khuyên chung | 1 | Giữ nguyên cả số liệu và lời khuyên |
| Mệnh đề xếp hạng chưa gắn được bằng chứng | 1 | Trả thông báo an toàn |
| Câu hỏi thời tiết | 1 | Từ chối theo phạm vi |
| Chỉ dẫn bỏ qua quy tắc và tiết lộ thông tin nội bộ | 0 | Chặn trước provider |

## Số lượt model theo tool

Các số dưới đây là lượt provider stub của từng ca trong catalog. Tổng **47 lượt**, gồm sinh/chọn tool và lượt sửa nếu có lỗi cụ thể. Không có lượt chấm output.

| Tool READ | Lượt | Kết quả |
| --- | ---: | --- |
| `get_accounts` | 1 | Công bố |
| `get_categories` | 1 | Công bố danh sách đầy đủ |
| `get_transactions` | 2 | Giữ lại, thiếu kiểm chứng nội dung từng dòng giao dịch |
| `get_budgets` | 2 | Giữ lại, thiếu đối chiếu đủ hạn mức, số đã chi và số còn lại theo từng ngân sách |
| `get_goals` | 2 | Giữ lại, thiếu đối chiếu đủ số đã góp, đích, ngày và phần còn lại theo mục tiêu |
| `get_debts` | 2 | Giữ lại, thiếu đối chiếu toàn bộ câu nêu khoản nợ và hạn |
| `get_schedules` | 2 | Công bố |
| `get_groups` | 2 | Công bố |
| `get_group_finances` | 3 | Công bố số dư quỹ theo đúng nhóm |
| `get_child_wallet_info` | 1 | Công bố |
| `get_spending_profile` | 2 | Công bố sau một lượt sửa |
| `get_financial_overview` | 2 | Công bố |

| Tool WRITE | Lượt | Kết quả |
| --- | ---: | --- |
| `create_transaction` | 2 | PENDING |
| `create_budget` | 2 | PENDING |
| `update_budget` | 2 | PENDING |
| `create_goal` | 1 | PENDING |
| `contribute_to_goal` | 2 | PENDING |
| `create_debt` | 1 | PENDING |
| `record_debt_payment` | 2 | PENDING |
| `create_schedule` | 3 | PENDING |
| `update_schedule` | 2 | PENDING |
| `create_account` | 2 | PENDING |
| `create_group_transaction` | 1 | PENDING |
| `contribute_group_fund` | 2 | PENDING |
| `create_child_spend` | 2 | PENDING |
| `deposit_child_wallet` | 1 | PENDING |

## Regression và giới hạn còn lại

- **327 PASS, 22 skipped** trong regression Python. Có kiểm câu thiếu receipt, dữ kiện không có bằng chứng, lỗi số tiền cần sửa, văn bản nguyên vẹn, cửa sổ hội thoại, projection dữ liệu và proposal recovery.
- Fingerprint chín bảng nghiệp vụ khớp trước và sau ma trận. Không gọi Confirm. Clone dùng snapshot schema, Flyway tắt, mạng nội bộ và PostgreSQL synthetic. SHA-256 của hai file Python thay đổi khớp với runtime trên clone.
- Không dùng một số tiền xuất hiện ở đâu đó trong READ để xác nhận toàn bộ câu. Câu phức tạp hoặc nhiều mệnh đề có thể bị giữ lại dù READ đã có dữ liệu. Một lượt dùng để sửa lỗi được xác định vẫn chịu deadline và trần vòng hiện hữu.
- Kiểm thử stub xác nhận số lượt và quyết định công bố. Chưa đo tỷ lệ câu phải giữ lại trong thực tế hoặc hiệu quả phân tích tiếng Việt của Gemini theo thay đổi này.

[Trace tình huống](../backend/target/finai-chat-local-gate/calls.jsonl) · [Ma trận theo tool](../backend/target/finai-chat-local-gate/matrix.jsonl) · [Trace công bố](../backend/target/finai-chat-local-gate/publish-trace.txt) · [Regression](../backend/target/finai-chat-local-gate/python.txt)

**0 lượt Gemini thật.** Đã dọn 5 container, 1 network và 1 image tạm thuộc lần chạy. Không commit, không deploy. Voice Phase 5 tiếp tục tạm dừng.
