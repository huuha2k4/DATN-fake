# FinAI V2 P4 — Bounded Planning và nghiệm thu cuối

**P4 đạt CONDITIONAL PASS.** Sáu câu phức tạp ghép cặp đạt oracle trên PostgreSQL clone. Planner tuần tự là chế độ mặc định. Tập gốc R01–R12 và điều kiện release đa instance còn cần nghiệm thu theo checklist.

## Kiến trúc và bất biến

P4 compile các mẫu READ phức tạp hữu hạn sau phân tích `IntentEnvelopeV1`. Các đường Fast Path P3, draft, ví trẻ và WRITE tiếp tục dùng luồng tương thích. Kế hoạch có tối đa sáu READ, đường phụ thuộc tối đa bốn mức và chỉ tham chiếu node đứng trước. Adapter kiểm tool registry, mode READ, schema và khóa hiệu lực trước khi chạy. Node đọc quỹ nhóm nhận `groupId` từ kết quả discovery có đúng một tên và danh sách đầy đủ. Model không cấp ID hay quyền cho đồ thị này. Các kế hoạch đã compile dùng 0 vòng model và 0 replan. Câu chưa có compiler dùng router/Agent tương thích, gồm phân tích ngữ nghĩa P3 khi đủ điều kiện.

- Tổng nhiều danh mục và so sánh hai kỳ dùng `byCategory` của **một** `get_financial_overview` qua transaction read-only `REPEATABLE_READ` ở Spring. `get_categories` chỉ giải ID danh mục dưới quyền hiện tại. Cả hai kỳ, số theo từng dòng và delta được kiểm với Evidence Registry. Hai receipt gắn vào phần công bố. Danh mục mơ hồ, thiếu projection hoặc lệch kỳ chặn tổng.
- Tổng quan nhiều nghiệp vụ công bố thu/chi theo kỳ và các mục hiện tại độc lập. Câu lịch và nợ trả số cho từng nguồn cùng kỳ. Các READ rời không chứng minh snapshot chung, nên các render này không cộng hai nguồn thành một số tổng. Lỗi discovery chặn READ phụ thuộc. Kết quả độc lập còn hợp lệ có thể công bố với ghi chú phần thiếu.
- Kịch bản góp mục tiêu tách số còn phải góp từ evidence và số góp giả định do người dùng nhập. Số tháng làm tròn lên, ghi rõ giả định đều đặn và không tính lãi. Spring bổ sung currency vào danh sách `get_goals` và danh sách nợ hiện hành `get_debts` ở biên nội bộ, từ resource của principal trong cùng transaction READ. Frontend và DTO công khai giữ nguyên. Thiếu currency hoặc khác VND chặn phần số liệu tương ứng. Tổng quan ngân sách và mục tiêu dùng từng dòng có đơn vị tiền được xác minh.
- Planner dùng deadline hiện có và để lại 500 ms cho render. Khi HTTP hủy hoặc hết hạn, Python đặt tín hiệu dừng và không nhận kết quả muộn để công bố. Worker đang chạy vẫn được giữ đến khi kết thúc I/O. Spring kiểm quyền, session và version trước khi commit. Planner không dùng lại số liệu history hoặc cache xuyên lượt.
- Thử nghiệm song song tối đa hai READ sẵn sàng mỗi lượt. Giới hạn toàn process thêm tối đa hai READ so với tuần tự. Worker chỉ chạy HTTP. Luồng chính ghi memo, evidence và receipt theo thứ tự xác định. Khi hết permit, dùng tuần tự. Không song song WRITE.

[Planner](../pfm-ai-service/finai_planning.py) · [Agent](../pfm-ai-service/action_agent.py) · [Transaction READ](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java) · [Private response contract](../pfm-ai-service/finai_publication.py)

## Regression và parity

- **256 test Python + 20 subtest, 46 test Spring FinAI, 2 test Playwright Web/Mobile** đạt. Cổng Docker so ID image, hash Python, JAR, FinAI class và catalog ở bản cuối. Sửa riêng hash planner trong manifest đối chứng bị chặn. Baseline P3 dựng từ source đã niêm phong và JAR khớp manifest đã lưu. Giữ **12 READ + 14 WRITE** và public contract.
- PostgreSQL clone đạt **20 ca ngữ nghĩa READ, 4 ca quyền/lịch sử, 14/14 proposal PENDING**, chặn tài nguyên mất quyền và `update_budget` stale với 409. Chạy lịch đa trang, ba chiều nợ, expiry/skew, audience/scope, membership, ownership, revoke trong READ và expiry public JWT. Chuỗi context P2 vẫn đạt trên public API.
- Đối chứng Fast Path P3 chạy lại 11/11 ca đạt, 0 provider attempt. P50 P4 là **105 ms** ở lượt ghép cặp đầu và **166 ms** ở lượt xác minh artifact cuối. P3 từng ghi 124 ms và lượt lặp warm ghi 76 ms. Chưa đủ mẫu cô lập để kết luận latency Fast Path tương đương hoặc hồi quy ổn định.
- Mock có case cycle, duplicate canonical key, WRITE hoặc ID nhóm đi thẳng vào kế hoạch, nguồn sai kỳ, thiếu evidence, timeout, cancellation, discovery thất bại và dependency hợp lệ. Khi một READ song song mất quyền, worker còn lại được drain và permit dùng lại được. Kịch bản USD bị chặn. Probe thu hồi quyền nhóm trên clone nhận 403 ở tool boundary và public 502 an toàn theo mapping hiện hành, không trả số dư nhóm hay tổng cá nhân có chứa nguồn bị thu hồi.

## So sánh P3 và P4

Sáu câu dùng cùng `gemini-flash-lite-latest`, public JWT, cùng PostgreSQL clone và principal thử nghiệm có fixture tương đương, cùng dữ liệu lịch không tự thực thi. Baseline là artifact P3 đã lưu. Latency đo đầu-cuối từng HTTP request. Các câu là biến thể có oracle PostgreSQL, mục tiêu là kiểm đúng bất biến của lỗi A–D. fixture và kết quả này chưa thay thế toàn bộ snapshot gốc. [Fixture ghép cặp](../tests/finai-p1/clone_p4_paired.py)

| Ca | Oracle và tình trạng P3 | P4 | HTTP P3 → P4 | Gemini P3 → P4 | READ P3 → P4 |
|---|---|---|---|---|---|
| Tổng Nhà ở + Giáo dục | 52.234đ. 502 sau READ đầu, chạm tool limit. | Đúng | 10.417 → 1.183 ms | 1 → 0 | 1 → 2 |
| So sánh hai danh mục, hai kỳ | 52.234đ, 32.345đ, chênh 19.889đ. P3 chỉ trả Nhà ở và kỳ thứ hai lệch năm. | Đúng | 3.886 → 205 ms | 1 → 0 | 1 → 2 |
| Tổng quan thu/chi, từng ví và nợ đang mở | Thu 300.000đ, chi 133.690đ, ví 33.000đ, nợ phải trả 51.000đ và phải thu 23.000đ. P3 timeout trước READ. | Đúng | 17.924 → 317 ms | 1 → 0 | 0 → 3 |
| Lịch định kỳ và nợ đến hạn | 56 lịch định kỳ, một kỳ trả và một kỳ thu. P3 trả đủ. | Đúng, công bố từng nguồn | 15.335 → 214 ms | 2 → 0 | 2 → 2 |
| Resolve nhóm → đọc quỹ, kèm chi cá nhân | Quỹ 85.000đ, chi 133.690đ. P3 có quỹ, thiếu chi cá nhân. | Đúng | 19.550 → 264 ms | 3 → 0 | 2 → 3 |
| Kịch bản góp 1 triệu/tháng | Còn thiếu 7 triệu, dự kiến 7 tháng theo giả định. P3 báo `ToolRequiredError`, không có READ. | Đúng | 6.963 → 106 ms | 1 → 0 | 0 → 1 |

**Đúng đủ nghĩa vụ 1/6 → 6/6**, HTTP lỗi **3/6 → 0/6**, trả thiếu hoặc sai kỳ với HTTP 200 **2/6 → 0/6**, hỏi lại và từ chối nhầm **0/6 → 0/6** trong mẫu. Tổng READ **6 → 13** vì P4 thực hiện đủ nguồn bắt buộc. P50 mẫu **12.876 → 239 ms**. Median P3 gồm cả lượt lỗi, phản ánh thời gian nhận kết quả HTTP trên tập này. Chưa đủ mẫu để ước lượng P95 hoặc suy rộng sang traffic production.

Sau khi bổ sung kiểm tiền tệ cho danh sách nợ, artifact cuối qua parity và chạy lại sáu ca phức tạp **6/6** đúng, P50 **386 ms**, 0 Gemini. Các nhóm lỗi A–D được chấm lại gồm R01 tổng quan, R02 lịch và nợ, R04 kịch bản mục tiêu, R10 tổng danh mục, cùng biến thể so hai kỳ và dependency quỹ nhóm. R06 có test canonical duplicate và lệch kỳ theo đơn vị kiểm thử. Ma trận nguyên bản R01–R12 và R12 tải nhiều yêu cầu vẫn cần nghiệm thu riêng.

Dùng **9/32 provider attempts**, tất cả ở baseline P3, gồm một timeout và không có retry trong request. Usage ghi nhận **24.423 input / 535 output token**. Timeout không có usage. Các lượt đi qua planner, bộ 11 Fast Path và thử nghiệm song song dùng 0 provider attempt.

## Thử nghiệm READ song song

Luân phiên hai câu tổng và so sánh danh mục trên cùng fixture SQL, 16 lượt tuần tự và 16 lượt song song. Hai bản đều **16/16 đúng và 2 READ mỗi lượt**. P50 HTTP **168 → 119,5 ms**, khoảng quan sát **92–375 → 78–209 ms**. Trace ghi đủ **16/16 wave** song song. Các trường hợp dependency chờ source và drain khi hủy được xác minh thêm bằng mock. Clone chỉ đo chuỗi tuần tự từ client và chưa đo phân bố pool wait khi có nhiều người dùng. Hikari cấu hình tối đa 10 kết nối cho mỗi Spring instance. Giữ `FINAI_P4_PARALLEL_READ=false` mặc định vì chưa đủ bằng chứng headroom dưới tải duy trì.

## Checklist nghiệm thu toàn bộ FinAI V2

| Hạng mục | Điều kiện còn mở trước release |
|---|---|
| P1 Contract và telemetry | Chỉ phát hành cặp artifact qua parity. Kiểm redaction và đo provenance scan, khóa DB, pool wait và chi phí telemetry theo quy mô production. |
| P1 Quyền và an toàn | Canary indirect prompt injection với Gemini thật. Kiểm JWT/HMAC, refresh/revoke và race publication đa instance. Kiểm rollback chỉ tới artifact giữ đủ session binding, ownership và evidence gate. |
| P1 Coverage | Hoàn ứng dương, currency, partial và các tổ hợp scope chưa đủ coverage. Mẫu live 26 tool vẫn cần mở rộng. |
| P2 Intent và Context | Chạy hội thoại Batch B đầy đủ trên snapshot chuẩn, gồm đổi scope, stale draft, kế thừa tham chiếu và thiếu slot. Kiểm rollback hai chiều Spring/Python. |
| P3 Routing và recipes | Chấm đủ T01–T52 qua các scope được hỗ trợ. Giữ baseline 11 ca và kiểm chất lượng câu trả lời semantic cho câu rộng. |
| P4 Kế hoạch hữu hạn | Chạy đủ R01–R12 theo oracle gốc, câu nhiều mệnh đề ngoài mẫu, dependency nhóm/ví trẻ, cancellation xuyên instance và race với nguồn thay đổi. Các câu ngoài mẫu vẫn dùng workflow tương thích. Graph candidate từ model và replan chưa được kích hoạt. Chỉ bật parallel theo số đo pool và tải đủ lớn. |
| Nghiệm thu V2 | Pipeline backend đầy đủ với cấu hình integration phù hợp, kiểm production-equivalent snapshot, P95 và tài nguyên theo cohort. Những kiểm thử có thực thi Confirm cần phạm vi phê duyệt riêng. |

## Rollback và file thay đổi

Tắt `FINAI_P4_PLANNING=false` để dùng luồng tương thích. `FINAI_P4_PARALLEL_READ=false` giữ planner tuần tự. Không quay lại artifact thiếu bảo mật P1. Chưa migration, Confirm, commit, deploy, thao tác stack chính hoặc triển khai Voice và Spending Recommendation.

Đã dọn **8 container, 2 network và 5 image** được xác minh thuộc `p4eval`. Kiểm tra sau dọn còn 0 container, network, image và volume mang nhãn của đợt.

- Python `finai_planning.py`, `action_agent.py`, `main.py`, `finai_claims.py`, `finai_evidence.py`, `finai_read_safety.py`.
- Spring `FinAiToolExecutor.java` bổ sung currency cho danh sách mục tiêu và nợ ở biên nội bộ FinAI.
- Kiểm thử `test_p4_planning.py`, `clone_p4_paired.py`, `clone_provider_stub.py`, `check.py`.
