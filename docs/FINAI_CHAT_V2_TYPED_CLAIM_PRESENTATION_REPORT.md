# FinAI Chat V2 · Trình bày Typed Claim

Gemini chọn kiểu văn xuôi, cách chia đoạn theo tài nguyên hoặc kỳ và thứ tự các claim ngay trong lượt trả lời hiện có. Python dựng các cụm dữ kiện từ Evidence Registry và kiểm tra scope, kỳ, bộ lọc, receipt và nghĩa vụ đầy đủ trước khi công bố. Model có thể chọn lời dẫn trung tính hoặc thêm câu hỏi tiếp nối phù hợp. Các phần nối dùng cụm từ đã duyệt để tránh ghép một giá trị đúng vào một mệnh đề chưa có căn cứ. [System Prompt và parser](../pfm-ai-service/finai_conversation.py) · [Trình bày Typed Claim](../pfm-ai-service/finai_typed_reply.py)

## Ví dụ trước và sau

Hai cột dùng cùng fixture và tham chiếu. Dấu gạch chéo biểu thị xuống dòng ở bản cũ.

| Ca | Trước | Sau |
| --- | --- | --- |
| Ví | Ví tiền mặt · Số dư: 14.524.998 VND | Ví tiền mặt có số dư là 14.524.998 đồng. |
| Giao dịch | Mục 1 · Số tiền: 1.450.000 VND / Mục 1 · Danh mục: Ăn uống / Mục 1 · Ví: Vietcombank Priority / Mục 1 · Ngày giao dịch: 16/12/2026 | Giao dịch có số tiền là 1.450.000 đồng, thuộc danh mục Ăn uống, từ ví Vietcombank Priority và ghi nhận ngày 16/12/2026. |
| Ngân sách | Sinh hoạt tháng 12 · Hạn mức: 1.500 VND / Sinh hoạt tháng 12 · Đã chi: 600 VND / Sinh hoạt tháng 12 · Còn lại: 900 VND | Sinh hoạt tháng 12 có hạn mức là 1.500 đồng, đã chi 600 đồng và còn lại 900 đồng. |
| Mục tiêu | Quỹ dự phòng · Mục tiêu: 14.000.000 VND / Quỹ dự phòng · Đã góp: 4.200.000 VND / Quỹ dự phòng · Tiến độ: 30,00% | Quỹ dự phòng có mục tiêu là 14.000.000 đồng, đã góp 4.200.000 đồng và tiến độ là 30 phần trăm. |
| Quỹ nhóm | Số dư quỹ nhóm: 1.800.000 VND | Số dư quỹ nhóm là 1.800.000 đồng. |
| Proposal WRITE | Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | Đề xuất đang chờ xác nhận. Bạn xem lại thông tin bên dưới rồi bấm xác nhận nếu mọi chi tiết đã đúng nhé. |

Có kết quả trước/sau cho **12 READ** trong artifact. Trong cùng block văn xuôi, các thuộc tính cùng tài nguyên và nguồn được gom, tên và kỳ xuất hiện một lần. Phần dùng receipt khác vẫn tách riêng. Câu đếm đưa số ra trước danh sách. Danh sách dài vẫn dùng được kiểu trình bày cũ. [Ví dụ từ fixture](../backend/target/finai-typed-presentation/examples.txt)

## Kiểm thử

- Kiểm tra **14 loại proposal WRITE** tại biên công bố Python. Candidate tuyên bố đã ghi tiền không thay được thông báo chờ xác nhận. Đợt này không chạy lại 14 luồng tạo proposal qua public API.
- Fixture kiểm văn bản tài chính bịa trong trường lời dẫn, lỗi hiển thị tùy chọn, claim thiếu, sai bộ lọc và thiếu receipt. Khi một block chứa hai tài nguyên, mỗi tài nguyên giữ phần chứng minh của mình. Biến thể Chat và Voice trả cùng câu qua stub, mỗi lượt đúng một lần gọi model.
- Regression **328 test và 82 subtest đạt**, **22 skipped**. Các ví dụ là đầu ra fixture. Mức độ Gemini thật chọn văn xuôi, chất lượng hội thoại thực tế và âm thanh TTS vẫn chưa đo. [Test trình bày](../tests/finai-acceptance/test_typed_presentation.py) · [Regression](../backend/target/finai-typed-presentation/regression.txt)

Giữ nghiệp vụ, Gateway, Spring Authorization và Confirm. Dùng 0 lượt Gemini thật. Không commit hay deploy.
