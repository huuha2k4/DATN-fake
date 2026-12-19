# FinAI Chat V2 trả nguyên văn câu trả lời đã kiểm chứng

**CONDITIONAL PASS cho phát triển có kiểm soát.** Bản cuối đạt 26/26 tool trên PostgreSQL clone với provider stub, 321 test Python và 47 test Spring FinAI. Trong chuỗi live năm lượt, văn bản công bố trùng từng ký tự với trường `text` của Gemini. Đối chiếu độc lập sau chuỗi phát hiện model diễn đạt nhầm số giao dịch thu và chi thành số giao dịch chi. Bản cuối đã bổ sung kiểm chứng tất định và trả đúng khi chạy lại ca tháng 12 với Gemini. Đã dùng **71/72 provider attempts** cộng dồn. Chưa đủ bằng chứng để kết luận nhanh hơn V1 hoặc phát hành production.

## Luồng đã triển khai

- Rule, Router, Fast Path và Bounded Planning hỗ trợ lấy trước dữ liệu. Khi hỏi tháng rút gọn, hệ thống có thể dùng kỳ hiện tại và phạm vi đã được xác minh của câu trước. Khi yêu cầu so sánh hai tháng cá nhân đã rõ, một READ có thể lấy cả hai kỳ. Nhánh lấy đủ dữ liệu giới hạn tool bổ sung cho lượt tổng hợp để tránh lặp.
- Gemini nhận câu hỏi, tối đa năm tin nhắn đã lọc, context, prompt, dữ liệu READ trong phạm vi được cấp quyền và toàn bộ 26 schema nghiệp vụ. Các trường nhạy cảm và chỉ dẫn từ dữ liệu được xử lý trước khi gửi. Dữ liệu vượt giới hạn có trạng thái rõ ràng. Model tự quyết cách diễn đạt và có thể yêu cầu READ bổ sung khi cần.
- Trước công bố, Python đối chiếu số tiền và tỷ lệ với Evidence Registry, kiểm số giao dịch theo loại trong báo cáo dòng tiền, và yêu cầu Gemini kiểm tra ngữ nghĩa toàn văn đối với READ của lượt hiện tại. Khi nội dung chưa đạt, hệ thống có tối đa một lượt yêu cầu sửa trong deadline và ngân sách vòng. Nếu vẫn thất bại, trả trạng thái an toàn qua hợp đồng Spring. Bước kiểm chứng không tạo văn bản tài chính thay cho Gemini.
- Trường `text` đã được duyệt được lưu, trả và đối chiếu nguyên văn, kể cả Markdown, ngày và xuống dòng. Bản trả lời tự do dùng receipt của cả nhóm nguồn liên quan. Khi mất quyền trên một nguồn, toàn bộ đoạn gắn nhóm receipt đó có thể bị ẩn. Preview, lựa chọn được bảo vệ và thông báo trạng thái proposal vẫn dùng hợp đồng nghiệp vụ.
- Khi Gemini chọn WRITE ngoài Router, pipeline tìm một vế khẳng định rõ trong yêu cầu hiện tại hoặc kiểm lại ý định WRITE trước khi chọn luồng nghiệp vụ sẵn có. Spring vẫn kiểm tham số và quyền. Mọi proposal trong đợt nghiệm thu dừng ở PENDING. Không dùng lời “Có” làm Confirm.

Các phần chỉnh sửa chính gồm [action_agent.py](../pfm-ai-service/action_agent.py), [finai_conversation.py](../pfm-ai-service/finai_conversation.py), [finai_evidence.py](../pfm-ai-service/finai_evidence.py) và [finai_publication.py](../pfm-ai-service/finai_publication.py). Kiểm thử cập nhật ở [test_finai_connection.py](../pfm-ai-service/test_finai_connection.py) và [test_gemini_conversation.py](../tests/finai-acceptance/test_gemini_conversation.py). Harness [gemini_verbatim_acceptance.py](../tests/finai-acceptance/gemini_verbatim_acceptance.py) chỉ nhận fixture synthetic, đếm từng HTTP dispatch tới Gemini và chặn trước attempt 73. Đã kiểm ngoại tuyến việc chặn trần.

## Kết quả kiểm thử

| Nhóm | Bằng chứng |
| --- | --- |
| Python | **321 PASS, 22 skipped**. Gồm kiểm văn bản nguyên vẹn, từ chối số tiền sai, kiểm lại có giới hạn, chặn sử dụng số cũ từ lịch sử, recovery WRITE, tháng rõ kỳ và kiểm số giao dịch chi. Các skip vẫn là test có điều kiện Gemini, Redis cục bộ và fixture integration cũ. |
| Spring FinAI | **47 PASS** trong 10 lớp test, gồm catalog, executor, HMAC/capability, DTO, receipt và ánh xạ lỗi. |
| Catalog qua public API và stub | **12/12 READ** khớp mốc SQL, **14/14 WRITE** có một proposal PENDING theo fixture. Fingerprint chín bảng nghiệp vụ giữ nguyên. |
| Catalog qua Gemini thật | Ma trận live có `create_transaction` và `create_budget` PASS. 12 WRITE còn lại và lần chạy riêng ma trận 12 READ gặp HTTP 429 trong đợt tải đó. Chuỗi live bên dưới kiểm chứng trực tiếp `get_financial_overview`. Một ca riêng khôi phục `create_account` ngoài Router và tạo PENDING sau 3 attempts, preview đúng tên “Dự Phòng Gió”, kiểu CASH, 0 VND. Số ví SQL giữ nguyên. |
| Parity | File Python runtime khớp SHA-256 workspace, Spring JAR dùng SHA-256 `6a09a558f3c97a9e936a39e01e49e3df01621159dedc74e1eabe1bb3cb46f1bc`. Fixture có 22 người dùng và 6.036 giao dịch. |

### Chuỗi Gemini thật trên cùng hội thoại

Dùng model thực tế `gemini-3.5-flash-lite` qua Gateway và Spring/PostgreSQL clone. Bảng phản ánh lượt đầy đủ cuối trước khi bổ sung gate đếm giao dịch. Các lần trước đó được lưu riêng để đối chiếu lỗi.

| Lượt | Kết quả nội dung theo SQL | Public trùng văn bản model | Latency | Vòng model / attempts |
| --- | --- | --- | ---: | ---: |
| “Tháng này tôi chi tiêu bao nhiêu? Danh mục nào chiếm nhiều nhất?” | 15.746.571 ₫, Mua sắm 8.337.714 ₫, 52,95%. Phần đếm ghi 34 trong khi có 33 khoản chi và 34 giao dịch thu chi. | Có | 8,175 giây | 2 / 3 |
| “Tháng 11 thì sao?” | 11.119.570 ₫, Ăn uống 3.796.571 ₫. Phần đếm ghi 54 trong khi có 53 khoản chi. | Có | 7,277 giây | 2 / 2 |
| “Còn tháng 10?” | 11.090.713 ₫, Nhà ở 3.500.000 ₫. Phần đếm ghi 56 trong khi có 55 khoản chi. | Có | 5,863 giây | 2 / 2 |
| “Bạn có thể so sánh tháng 10 và 11 không?” | Giữ đúng hai kỳ, tổng tháng 11 cao hơn 28.857 ₫, Nhà ở giữ nguyên và Ăn uống đứng đầu tháng 11. Phần đếm vẫn dùng số giao dịch thu chi. | Có | 6,214 giây | 2 / 2 |
| “Có.” | Gemini lặp diễn giải hai tháng và giữ được đối tượng so sánh. Phản hồi trước không có lời mời cụ thể, nên lượt này chưa đạt về xử lý hội thoại. Phần đếm vẫn dùng số giao dịch thu chi. | Có | 10,412 giây | 4 / 4 |

SQL xác nhận `summary.transactionCount` gộp thu và chi. Bản cuối đưa số đếm có kiểu vào Evidence Registry và chỉ suy số khoản chi từ breakdown danh mục khi tổng danh mục khớp tổng chi. Ví dụ kiểm thử chặn “chi với 3 giao dịch” khi chỉ có hai khoản chi, đồng thời chấp nhận “3 giao dịch thu và chi”. Trên bản cuối, chạy lại ca tháng 12 trong 7,711 giây và 2 provider attempts. Gemini ghi rõ 34 giao dịch gồm cả thu và chi, đúng SQL, cùng tổng chi 15.746.571 ₫ và Mua sắm 8.337.714 ₫. Văn bản public trùng nguyên văn. Chuỗi năm lượt chưa được chạy lại đầy đủ sau bản sửa đếm, vì chỉ còn một attempt trong ngân sách.

Trong các lượt điều tra trước đó, so sánh từng lặp READ, làm tròn 28.857 ₫ thành khoảng 29.000 ₫ rồi hết đường sửa, hoặc nhánh fallback sai kind nội bộ dẫn đến HTTP 403. Đã chuyển so sánh rõ kỳ sang lấy trước cả hai kỳ, sửa mapping trạng thái Spring, yêu cầu số tiền chính xác và giới hạn lượt sửa chỉ để sửa câu trả lời. Một lượt tháng 11 khác nhận 502 sau lỗi mạng và failover credential tại Gateway.

## Hiệu năng, phạm vi và điều kiện tiếp theo

Năm lượt live đầy đủ có trung vị khoảng **7,28 giây**. Tổng lần lượt gửi 9.024, 10.764, 11.122, 16.240 và 27.889 input token. Output token lần lượt 171, 154, 156, 190 và 651. Một lượt kiểm ngữ nghĩa làm tăng số cuộc gọi và chi phí, kể cả khi Fast Path đã có dữ liệu. Chưa có so sánh ghép cặp với V1 trên cùng fixture, model và lịch sử. Không suy rộng từ năm mẫu và không xác nhận đạt mục tiêu tốc độ V1.

Kiểm ngữ nghĩa bằng model giúp chấp nhận văn phong mở và kiểm nhận xét định tính. Nó vẫn cần đối chứng về hoán đổi scope/kỳ, nhận xét mơ hồ, prompt injection gián tiếp và lỗi sai số ngoài nhóm định lượng đã có kiểm tra tất định. Việc công bố nguyên văn chứng minh cơ chế truyền văn bản, còn độ chính xác cần chấm riêng theo SQL. Bản này giữ feature flag `FINAI_GEMINI_CONVERSATION_ENABLED` hiện có để có thể khôi phục Chat V2 trước đợt thay đổi.

Không gọi Confirm, commit hoặc deploy. Voice Phase 5 tiếp tục tạm dừng. Trong quá trình khởi tạo PostgreSQL clone trống, lần bật Spring đầu đã chạy migration hiện hữu để tạo schema clone. Các lần nghiệm thu dùng Spring với Flyway tắt. Không sửa file migration, schema môi trường chính hoặc dữ liệu production.


## Bằng chứng và dọn dẹp

- Văn bản model và phản hồi public ở [chuỗi năm lượt](../backend/target/finai-chat-verbatim/public-five-turn-verbatim.jsonl) và [đối chứng tháng 12 trên bản cuối](../backend/target/finai-chat-verbatim/public.jsonl). [Kết quả model từng vòng](../backend/target/finai-chat-verbatim/model.jsonl) và [ledger 71 dispatch liên tục](../backend/target/finai-chat-verbatim/provider.jsonl).
- [Oracle kỳ, tổng chi và danh mục](../backend/target/finai-chat-verbatim/oracle.jsonl), [SQL số giao dịch theo loại](../backend/target/finai-chat-verbatim/count-oracle.txt), [trace ca cuối](../backend/target/finai-chat-verbatim/trace-count-final.txt).
- [Ma trận stub 26 tool](../backend/target/finai-chat-verbatim/raw-matrix-final-stub.jsonl), [WRITE live](../backend/target/finai-chat-verbatim/raw-write-live.jsonl), [READ live](../backend/target/finai-chat-verbatim/raw-read-live.jsonl) và [ca WRITE khôi phục ngoài Router](../backend/target/finai-chat-verbatim/raw-write-recovery-live.jsonl).
- [Regression Python](../backend/target/finai-chat-verbatim/raw-final-python.txt) và [Regression Spring](../backend/target/finai-chat-verbatim/raw-spring.txt). Đã dọn 10 container, 2 network và 1 image có nhãn riêng. PostgreSQL và Redis dùng vùng dữ liệu tạm. Không còn tài nguyên Docker mang nhãn của lần test.
