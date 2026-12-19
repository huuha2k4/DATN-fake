# FinAI Chat V2 · Sửa lỗi sau nghiệm thu Batch 1

**Cổng offline có điều kiện.** Replay từ bản ghi Batch 1 công bố **9 candidate qua Typed Claim**, so với **0** ở lần live trước. Các candidate thiếu mục tiêu hoặc dùng ref không hợp lệ vẫn bị chặn. **0 provider attempt thật.** [Batch 1](FINAI_CHAT_V2_TYPED_CLAIMS_LIVE_BATCH1_REPORT.md) · [Replay](../backend/target/finai-typed-live-b1-repair/replay.jsonl)

## Kiểm chứng output

System Prompt, parser và repair dùng cùng hợp đồng. `ANSWER` từ dữ liệu READ chọn `blocks` có ref. `GENERAL`, `CLARIFY` và `REFUSE` trả văn bản theo loại phản hồi tương ứng. Khi Gemini gửi cả block hợp lệ và `text`, cổng công bố dùng riêng dữ kiện đã kiểm chứng trong block. Trace phân biệt lỗi hình dạng, ref không thuộc lượt, sai kỳ, thiếu nghĩa vụ và quyền bị từ chối. Thiếu receipt hay sai quyền dừng công bố ngay. Repair dùng đúng hợp đồng claim và không đi qua lượt model chấm câu. [Prompt và parser](../pfm-ai-service/finai_conversation.py) · [Cổng công bố](../pfm-ai-service/action_agent.py) · [Kiểm chứng claim](../pfm-ai-service/finai_typed_reply.py)

Bản ghi Batch 1 gồm **34 lượt model**, trong đó **26 lượt lưu được candidate văn bản hoặc block**. Tám lượt còn lại là tool call hoặc lỗi provider. Harness giữ nguyên `kind`, `text`, thứ tự block, style và trường tham chiếu lưu được. Logger cũ đã bỏ alias gốc và envelope READ đầy đủ. Replay chỉ nối lại ref đã lưu theo tool, trường và dòng trong fixture dựng từ SQL. Các ref không nhận diện ở lần live giữ nguyên trạng thái không thể giải. Đây là replay của projection đã lưu, chưa phải tái phát raw JSON và receipt gốc. [Script replay](../tests/finai-acceptance/replay_typed_batch1.py) · [Bản ghi model gốc](../backend/target/finai-typed-live-b1/model.jsonl)

| Candidate có blocks | Live trước | Replay sau |
| --- | --- | --- |
| R1 giao dịch gần nhất | Giữ | Công bố 16/12/2026, 1.450.000 VND, Ăn uống và Vietcombank Priority. Câu mở đầu dư trong `text` được bỏ qua. |
| R2 ngân sách | Giữ | Công bố hạn mức 7.645.443 VND, đã chi 4.932.544 VND, còn lại 2.712.899 VND và đã dùng 64,52%. |
| R3 mục tiêu | Giữ | Giữ với `missing_required_fact`. Candidate chỉ chọn Quỹ dự phòng, thiếu Quỹ du lịch có trong danh sách READ. |
| R4 nợ phải trả | Giữ | Công bố tiền gốc 5.500.000 VND, gốc đã trả 1.833.333 VND, dư nợ 3.666.667 VND và hạn 30/01/2027. |
| R5 số dư ví | Giữ | Công bố 14.524.998 VND từ ví tiền mặt. |
| R6 quỹ nhóm | Công bố bản sửa văn bản | Công bố ngay từ block có số dư 1.800.000 VND. |
| R7 và C1 tổng chi và xếp hạng | Giữ | Công bố tổng 13.606.904 VND, Nhà ở 6.500.000 VND và 47,77%. Tham chiếu số tiền theo dòng chỉ được dùng làm bằng chứng xếp hạng khi dòng đó đã có chứng cứ `highest` trong cùng facet. |
| C3 tháng 10 | Giữ | Công bố các dữ kiện tháng 10 với tổng 17.810.720 VND. |
| C4 so sánh hai tháng | Giữ | Công bố các dữ kiện được chọn từ cả hai kỳ. Phần prose chứa alias được bỏ trước khi công bố. |
| C6 lý giải biến động | Giữ | Giữ với `invalid_fact_reference`. Bốn ref đã lưu đều không thuộc tập đã gửi. |
| C8 điều chỉnh chi tiêu | Giữ | Không đủ packet hồ sơ chi tiêu gốc để đối chiếu candidate có block. Bản sửa văn bản vẫn bị giữ. |

Ngoài chín candidate Typed Claim công bố, bản C7 được replay thành công ở loại `CLARIFY`. Tổng replay có 10 công bố, 15 giữ và một candidate thiếu nguồn để tái dựng. Bộ regression riêng kiểm lỗi sai lượt, chưa được cung cấp, sai kỳ, sai scope, thiếu receipt và chèn dữ kiện sai trong phần `text`. [Kết quả theo từng candidate](../backend/target/finai-typed-live-b1-repair/replay.jsonl) · [Test công bố](../tests/finai-acceptance/test_typed_publication.py)

## Ngữ cảnh và cổng provider

- Câu hỏi tăng giảm, lý do và xem chi tiết dùng cả hai kỳ trong focus khi phù hợp cùng phạm vi. Với dữ liệu khép kín và cùng receipt, Python tính biến động theo danh mục và cao nhất theo số tiền. Phần giải thích công bố giới hạn dữ liệu khi chưa có căn cứ về nguyên nhân thực tế. Ba fixture chạy qua Agent và công bố, mỗi ca dùng một READ và một lượt stub, không tạo draft WRITE. [Context](../pfm-ai-service/finai_intent_context.py) · [Test luồng so sánh](../tests/finai-acceptance/test_gemini_conversation.py)
- Harness ghi cờ dừng khi HTTP provider trả 403 hoặc 429. Ledger kiểm cờ trước khi ghi attempt tiếp theo, kể cả khi Gateway định retry. Kiểm thử container với `--network none` xác nhận 403 và 429 chặn lần gửi sau, 503 vẫn theo chính sách hiện hữu. Cổng 45 attempt cũng chặn lần 46 trong kiểm thử giới hạn riêng. Gateway và ngân sách thật giữ nguyên. [Harness](../tests/finai-acceptance/gemini_verbatim_acceptance.py) · [Proof 403, 429 và giới hạn 45](../backend/target/finai-typed-live-b1-repair/guard-45.txt)

## Regression và điều kiện nghiệm thu

| Hạng mục | Kết quả |
| --- | --- |
| Ma trận Docker clone | 12/12 READ đạt anchor SQL, 14/14 WRITE đúng `PENDING`. Fingerprint chín bảng nghiệp vụ khớp trước/sau. |
| Python | 421 PASS, 10 skipped, 82 subtest đạt. |
| Spring FinAI | 53/53 test đạt. |
| Web | 9/9 Playwright đạt. |
| Proof lượt model | Trace clone và fixture công bố chỉ có lượt sinh hoặc sửa theo lỗi cụ thể. Không có lượt chấm candidate. Các lượt sửa trong replay bị chặn ở stub. |

[Ma trận](../backend/target/finai-typed-live-b1-repair/catalog-post.jsonl) · [Proof trace](../backend/target/finai-typed-live-b1-repair/clone-ai.txt) · [Python](../backend/target/finai-typed-live-b1-repair/python.txt) · [Spring](../backend/target/finai-typed-live-b1-repair/spring.txt) · [Web](../backend/target/finai-typed-live-b1-repair/web-post.txt)

Chưa đề nghị dùng ngân sách live. C8 thiếu envelope cũ để replay đầy đủ, còn R3 và C6 cho thấy model trước đây đã chọn thiếu hoặc sai ref. Các ca này cần fixture độc lập đủ dữ kiện để kiểm cả nghĩa vụ trả lời và hành vi sửa. Đã dọn container và network tạm của clone. Batch 2 và Voice Phase 5 tiếp tục tạm dừng. Không gọi Gemini thật, Confirm, commit hoặc deploy.
