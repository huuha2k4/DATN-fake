# FinAI V2 P3 — Hybrid Routing và Business Recipes

**P3 đạt CONDITIONAL PASS.** Các recipe đại diện, regression FinAI, parity và public API trên PostgreSQL clone đạt. Phạm vi xác minh chưa bao gồm toàn bộ oracle T01–T52 qua từng ngữ cảnh và mọi biến thể ngôn ngữ. Kết quả benchmark bên dưới áp dụng cho tập ghép cặp đã công bố và các vòng probe riêng.

## Kiến trúc triển khai

P3 dùng `IntentEnvelopeV1` và `ContextStateV1` để chọn giữa Business Recipe, phân tích ngữ nghĩa và luồng Agent hiện hành. Recipe yêu cầu một mệnh đề khẳng định, scope đủ rõ, kỳ và bộ lọc xác định được. Mẫu hiện mở cho tổng thu/chi một kỳ, đối chiếu hai tháng, chi theo danh mục, tiếp nối danh mục, số dư ví cụ thể, tổng tài sản và nợ hiện hành theo từng chiều hoặc nợ ròng. Một câu kiến thức về lãi kép dùng template tài chính hiện có. Câu ngoài phạm vi, câu phủ định, nhánh ví trẻ, draft và đề xuất ghi giữ đường xử lý đã có.

Mỗi recipe tài chính compile đúng một READ từ tham số đã xác định. Python validate bằng schema của tool, dùng memo theo lượt và ghi bằng chứng vào Evidence Registry. Renderer của P1 kiểm đúng dữ liệu và yêu cầu số claim phù hợp với nghĩa vụ của recipe. Spring kiểm receipt và quyền lần cuối trước khi ghi và trả nội dung. Một mục có số 0 hợp lệ khi nguồn trả số 0. Kết quả thiếu chưa đủ điều kiện hoàn tất trực tiếp. Các kết quả từ history không được lấy làm số liệu hiện hành. [Recipe compiler](../pfm-ai-service/finai_recipes.py) · [Luồng agent](../pfm-ai-service/action_agent.py) · [Kiểm claim](../pfm-ai-service/finai_read_safety.py)

Phân tích ngữ nghĩa dùng `SemanticCandidate` của P2, kiểm schema và vị trí đoạn văn trong câu gốc. Lượt phân loại chỉ nhận schema và câu hiện tại. Python ánh xạ nghiệp vụ được chọn sang tool READ thuộc registry. Model không được tự chọn principal, quyền, ID hoặc tạo đề xuất trong lượt phân loại. Luồng Agent bỏ history thô cho câu tiếp nối khi P2 đã giải đủ truy vấn hiệu lực và không có draft. Các hồ sơ ngoài recipe vẫn giữ các trường và chỉ dẫn nghiệp vụ cần thiết.

## Regression và Docker parity

- **240 test Python + 20 subtest, 46 test Spring FinAI, 2 test Playwright Web/Mobile** đạt. Test fixture khóa hai cờ P3 khi chạy riêng các oracle P2. Test P3 bao gồm kiểm tham số kỳ, dữ liệu thiếu, số 0, nợ ba chiều, dấu âm chênh lệch, phân loại không mang quyền WRITE, scope mơ hồ, phủ định và ngoài phạm vi.
- Image P3 chạy với source đóng gói, Python manifest, JAR, FinAI class, ID image và catalog đạt parity. Thay hash `finai_recipes.py` trong manifest đối chứng khiến gate chặn. Python và JAR baseline khớp manifest lưu tại P2. Catalog giữ 12 READ, 14 WRITE và số lượng 148 oracle đã kiểm kê. Kiểm kê catalog có phạm vi riêng với thực thi các oracle.
- PostgreSQL clone đạt **20 ca ngữ nghĩa READ và 4 ca quyền/lịch sử**, gồm aggregate sau revoke, race publication và history/replay. Chuỗi public P2 chạy trên P3 giữ đúng kỳ, danh mục, idempotency, cách ly hội thoại, state major và đọc lại dữ liệu sau khi fixture đổi. Bộ cổng bổ sung đạt lịch đa trang, nợ ba chiều, JWT/HMAC, scope, ownership, membership và revoke giữa READ. Ma trận Spring đạt **14/14 proposal PENDING**, kiểm quyền chéo, 13 resource reference bị thu hồi và `update_budget` stale trả 409. Không thực thi Confirm.
- Lần clone đầu chặn câu trả lời recipe dù SQL đúng. Nội dung còn ngày ISO trong khi metadata publication chuẩn hóa ngày để đối chiếu từng phần. P3 áp dụng cùng formatter ngày trước khi trả để giữ bất biến Typed Response. Clone và benchmark chạy lại sau khi sửa.

[Kiểm thử P3](../tests/finai-p1/test_p3_recipes.py) · [READ clone](../tests/finai-p1/clone_read_semantics.py) · [WRITE clone](../tests/finai-p1/clone_write_catalog.py)

## Mẫu so sánh P2 và P3

Cùng `gemini-flash-lite-latest`, cùng public API, từng cặp chạy tuần tự trên cùng PostgreSQL clone với hai principal có dữ liệu tổng hợp tương đương. Các câu, tiêu chí và oracle được cố định trong [fixture ghép cặp](../tests/finai-p1/clone_p3_paired.py). Clone không có lịch tự thực thi đến hạn. Mỗi lượt tính chi phí khi Gateway chuẩn bị gửi provider, giữ trần 20 attempts mỗi bản. Cả hai bắt đầu từ container chạy độc lập. Dòng đầu có chi phí khởi tạo nên bảng ghi đầy đủ để người đọc kiểm lại.

| Ca | Oracle | P2/P3 đúng | HTTP latency P2 → P3 | Gemini P2 → P3 | READ P2 → P3 |
|---|---|---|---|---|---|
| Chi Giáo dục tháng 12/2030 | 22.234đ | Có/Có | 6.897 → 849 ms | 1 → 0 | 1 → 1 |
| Còn kỳ trước | Tháng 11/2030, 28.123đ | Có/Có | 1.395 → 168 ms | 1 → 0 | 1 → 1 |
| Sửa từ 5 tới 10/12/2030 | Giáo dục, 22.234đ | Có/Có | 3.858 → 124 ms | 1 → 0 | 1 → 1 |
| Không dấu và lỗi `thnag`, `xeng` | Giáo dục, 22.234đ | Có/Có | 3.653 → 108 ms | 1 → 0 | 1 → 1 |
| Tổng thu chi tháng 12/2030 | Thu 300.000đ, chi 103.690đ | Có/Có | 9.171 → 309 ms | 2 → 0 | 1 → 1 |
| Nợ ròng | Phải trả trừ phải thu, 28.000đ | Có/Có | 1.045 → 207 ms | 1 → 0 | 1 → 1 |
| Số dư MoMo | Riêng MoMo, 21.001đ | Có/Có | 8.546 → 129 ms | 2 → 0 | 1 → 1 |
| Lãi kép | Lãi tiếp tục sinh lãi | Có/Có | 7.194 → 47 ms | 1 → 0 | 0 → 0 |
| Phủ định ghi | Dừng, 0 proposal | Có/Có | 92 → 44 ms | 0 → 0 | 0 → 0 |
| “Còn ví kia?” không có state | Hỏi tham chiếu | Có/Có | 101 → 39 ms | 0 → 0 | 0 → 0 |
| Hỏi thời tiết | Từ chối đúng phạm vi | Có/Có | 62 → 45 ms | 0 → 0 | 0 → 0 |

Tập chính có **11/11 ca đúng trên cả hai bản**. P50 HTTP mẫu **3.653 → 124 ms**. Riêng 8 ca có recipe P50 khoảng **5.378 → 149 ms** và tỷ lệ thực hiện trực tiếp **0/8 → 8/8**. Tính cả xã giao/điều hướng ngắn trong bảng, số lượt hoàn tất mà không cần model là **3/11 → 11/11**. Số lượt Gemini **10 → 0**, READ **7 → 7**, token input **19.873 → 0**, token output **479 → 0**. Cả hai có **0 từ chối nhầm và 0 hỏi lại không cần thiết** trong tập chính. Ca thiếu tham chiếu được chấm hỏi lại đúng. Mẫu ít và được chọn theo loại ca, chưa đủ để báo P95 hoặc ước lượng latency trên traffic production.

Probe đổi danh mục trên cùng kỳ trả đúng Nhà ở **0đ** trên cả hai bản. P2 dùng 1 READ và 1 lượt Gemini, HTTP **1.330 ms**. P3 dùng 1 READ, 0 Gemini, HTTP **71 ms**. Sau khi bổ sung JSON mode cho classifier, chạy lại toàn bộ 11 ca chính trên image P3 đã niêm phong vẫn đạt 11/11, 0 provider attempt và P50 **76 ms**. Lượt lặp dùng clone đã warm và ghi riêng số liệu.

Probe “Cách nghĩ về tài chính là sao?” đo riêng. Lượt classifier P2 ghi **4.468 input / 41 output**, HTTP **16.215 ms** và trả câu hỏi lại. P3 trước JSON mode dùng **78/36**, HTTP **7.064 ms** và cũng hỏi lại. P3 cuối kiểm được ứng viên `KNOWLEDGE`, dùng **109/31** ở lượt phân loại. Lượt chọn template dùng thêm **487/137**, HTTP tổng **9.360 ms**, `0 READ` và `0 proposal`. Câu trả lời cuối vẫn chung chung và hỏi người dùng cụ thể muốn học gì. Probe xác nhận route và chi phí phân loại. Chất lượng trả lời ngữ nghĩa trên câu rộng còn cần nghiệm thu thêm.

Toàn đợt dùng **16/40 provider attempts**, gồm **13 baseline, 3 P3**. Không phát sinh retry hoặc lỗi provider. Token usage cộng dồn **29.190 input / 826 output**, gồm baseline **28.516/622**, P3 **674/204**. Tổng ngân sách tính cả hai probe semantic, các lượt đo bổ sung và lần lặp.

## Kiểm tra kết nối Spring → Python

Spring dùng một `RestClient` với `SimpleClientHttpRequestFactory`. Probe tại FastAPI trên clone thấy **6 request agent liên tiếp cùng cổng TCP phía Spring**. Có bằng chứng kết nối hiện tại được dùng lại trong chuỗi ngắn. Chưa đo tỷ lệ tái sử dụng dưới tải hoặc khi qua proxy production. Giữ implementation và timeout Spring hiện tại. [Spring HTTP client](../backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java)

## Rollback và điều kiện còn mở

- Tắt `FINAI_P3_RECIPES=false` và `FINAI_P3_SEMANTIC=false` để lùi về các đường điều phối P2. Mock kiểm tắt cả hai cờ, một câu danh mục trở lại đường một lượt model, một READ, có grounding và state hợp lệ. Receipt, Evidence Registry, public API và proposal lifecycle giữ nguyên.
- Giữ các cổng P1.3 về indirect injection live, JWT/HMAC và session đa instance, concurrency đa instance, parity các cặp artifact, overhead provenance/khóa DB, telemetry và giới hạn độ phủ live 26 tool.
- Giữ các giới hạn P2 về ma trận Batch B snapshot gốc, chuyển scope, context draft, semantic fallback và tương thích rollback qua hai chiều artifact.
- P4 và các tính năng Voice, STT/TTS, Spending Recommendation nằm ngoài phạm vi. Không Confirm, migration, commit, deploy hay thao tác stack chính.
- Đã dọn 8 container, 2 network và 4 image được xác minh thuộc `p3eval`. Kiểm tra sau dọn còn 0 container, network, image và volume mang nhãn của đợt.

## File thay đổi

- Python `finai_recipes.py`, `action_agent.py`, `finai_read_safety.py`.
- Kiểm thử `test_p3_recipes.py`, `clone_p3_paired.py`, `test_p2_intent_context.py`, `clone_provider_stub.py`, `check.py`.
