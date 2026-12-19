# FinAI – Chất lượng câu trả lời (Chat và Voice)

Ngày: 18/12/2026. Phạm vi: `pfm-ai-service` (Python). Spring, DB, Router và catalog tool không đổi; không có migration. **Chưa đồng bộ 1116, chưa kiểm bằng Gemini thật.**

## Thay đổi

| Yêu cầu | Cách làm | File |
|---|---|---|
| Không hiện enum kỹ thuật | Dữ liệu READ gửi Gemini được đổi sang nhãn tiếng Việt theo từng loại đối tượng (`localize_enums`). Ví dụ, ngân sách: trong kế hoạch, sắp hết hạn mức, đã dùng hết hạn mức, đã vượt hạn mức; nợ: đang còn nợ, đã trả hết, quá hạn; ngoài ra mục tiêu, lịch, nhóm, loại ví, vai trò. Tham số tool (`filters`) và `periodType` giữ mã gốc, vì Gemini có thể dùng lại làm đối số. Evidence và Verifier vẫn đọc dữ liệu gốc. Lưới an toàn `humanize_enums` thay mã còn sót trong văn bản Gemini (ON_TRACK, EXCEEDED, "trạng thái OK"…) mà không gọi thêm Gemini. Mã nội bộ của Advisor (phạm vi, độ phủ, đơn vị) cũng được đổi sang tiếng Việt | `finai_conversation.py`, `action_agent.py` |
| Nhấn mạnh danh mục sắp hết hoặc vượt hạn mức | `alertLevel` của backend đi vào phép tính ngân sách Advisor. Ở mọi câu hỏi có ngân sách, danh mục cảnh báo luôn có chỉ tiêu riêng (đã chi, hạn mức, còn lại, **tỷ lệ đã dùng**) với nhãn "(sắp hết hạn mức)" hoặc "(đã vượt hạn mức)". Có thêm tỷ lệ đã dùng của cả kế hoạch. Mọi tỷ lệ đều có chỉ tiêu để Verifier đối chiếu | `finai_advisor.py`, `finai_conversation.py` |
| Trả lời trọng tâm, độ dài theo độ phức tạp, phân biệt đọc số với phân tích | Ngữ cảnh gửi Gemini có `kieuTraLoi`, xác định tất định từ luồng xử lý: "ngắn gọn" (đọc số đơn giản, 1–3 câu), "từng phần" (nhiều yêu cầu), "phân tích" (Advisor). Prompt yêu cầu câu đầu trả lời thẳng | `action_agent.answer_style`, PROMPT, ADVISOR_PROMPT, KNOWLEDGE_PROMPT |
| Định dạng tiền Việt Nam | Prompt yêu cầu giữ đúng giá trị, dấu chấm ngăn cách hàng nghìn (1.250.000 đ) | Prompt |
| Voice ngắn, dễ nghe | Khi `kenh = "giọng nói"`: 2–3 câu, không Markdown hay danh sách, tối đa khoảng 3 con số, mời xem chi tiết trên màn hình. Knowledge chỉ nhận gợi ý này ở lượt voice, nên payload Chat không đổi | Như trên |
| Không thêm lượt Gemini, không renderer cố định | Không thêm lượt gọi; Gemini vẫn tự viết câu trả lời | – |

Prompt tăng khoảng 1,5 KB (PROMPT 7.073 → 8.606 byte), tương đương khoảng 400 token vào mỗi lượt.

## Kiểm thử

| Bộ | Kết quả |
|---|---|
| Python unit | **819 passed**, 22 skipped (thêm 11 test trong `test_finai_answer_quality.py`) |
| Acceptance / P1 / contrast / voice | 228 / 148 / 349 / 119 |
| Bench và các holdout | 295 / 285; 100 / 97 / 79; false_write 0 (không đổi) |
| NL dev / eval / holdout | 50/60, 105/112, 28/30 (không đổi) |
| Clone 60 case | Nhận diện 59/60, completePre 51, 68 lượt gọi Gemini, 85 READ (không đổi); Verifier chặn nhầm 0/55; bỏ sót được phát hiện và sửa 13/13 |
| Payload clone | Không còn mã trạng thái trong dữ liệu gửi Gemini. `kieuTraLoi`: 25 ngắn gọn, 15 từng phần, 24 phân tích |
| Cảnh báo ngân sách (clone, 2 khoản chi kiểm thử đưa Mua sắm lên 92,53% và Đi lại lên 112,31%) | 6 lượt Advisor nhận đủ chỉ tiêu cảnh báo kèm tỷ lệ; READ ngân sách mang nhãn tiếng Việt |
| Clone READ / WRITE / multi-turn / SQL | 12/12 (trung vị 134 ms) · 15/15 + 15/15 · 11/11 · 70/70 |

Ghi chú về READ 12/12:
- Lần chạy đầu cho 11/12. Provider giả lập cũ (`finai-plain-text/plain_gate_fixture.py`) tra từ điển theo mã OK/WARNING/CRITICAL nên lỗi khi gặp nhãn mới.
- Bản sao fixture đọc được nhãn (`test-results/finai-answer-quality/plain-aq/`) cho 12/12. Fixture gốc giữ nguyên.
- Một test acceptance (`test_read_batch_followup.py`) được cập nhật kỳ vọng từ `CRITICAL` sang "đã vượt hạn mức" theo hợp đồng mới.

Tài nguyên kiểm thử đã dọn theo AGENTS.md: container `findef-*`, 3 network, volume `findef_fixture-db`. Giữ `finbrief16530_db`.

## Chưa làm

- **Chưa kiểm với Gemini thật.** Hiệu quả của các quy tắc prompt (trả lời trọng tâm, độ dài, Voice) chỉ đánh giá được bằng live. Cần PO duyệt ngân sách lượt gọi.
- **Chưa đồng bộ 1116.** Khi đồng bộ: build image bất biến FROM `1116-defect-r1`, backup DB, chain compose mới, smoke test, giữ rollback về `1116-defect-r1`.
