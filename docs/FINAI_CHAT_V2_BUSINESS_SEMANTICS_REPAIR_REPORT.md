# FinAI Chat V2 · Sửa ngữ nghĩa nghiệp vụ

**Kết quả offline: CONDITIONAL PASS.** Đã sửa các đường tái hiện chính của lỗi chọn danh mục, đếm, phạm vi ngân sách, mức độ đầy đủ của câu trả lời và theo dõi biến động ở C7. Chưa nghiệm thu các biến thể mới qua Gemini thật. Các giới hạn còn lại được ghi trong cổng nghiệm thu bên dưới. [Báo cáo điều tra ban đầu](FINAI_CHAT_V2_BUSINESS_SEMANTICS_AUDIT.md)

## Trước và sau

Giữ nguyên probe trước sửa, câu hỏi Batch 1 và SQL oracle. Lượt chạy lại dùng PostgreSQL clone có 6.036 giao dịch synthetic, JWT và public Chat API thật của Spring. Python dùng provider stub trên Docker network nội bộ. `minh_father`, `bao_dev` và `bin_kid` có dữ liệu và quyền khác nhau. Probe cố ý chọn thiếu ref để kiểm cổng công bố, còn ma trận clone chọn ref từ dữ liệu Spring thực sự trả về. [Probe trước](../backend/target/finai-v2-semantics-audit/probe.jsonl) · [Probe sau](../backend/target/finai-v2-semantics-audit/probe-after.jsonl) · [SQL độc lập](../backend/target/finai-v2-semantics-audit/oracle.sql) · [Kết quả SQL](../backend/target/finai-v2-semantics-audit/repair-sql.txt)

| Trường hợp | Trước sửa | Phản hồi sau sửa và đối chiếu |
| --- | --- | --- |
| Danh mục thu và chi | Router chọn tổng quan. Model thiếu fact đếm riêng hai loại. | Hai READ theo `kind`, trả **8 danh mục thu, 15 danh mục chi**. |
| Số nhóm và ví trẻ quản lý | Count nhóm thiếu nguồn đầy đủ. Câu ví trẻ của phụ huynh vào route ví cá nhân. | Trả **1 nhóm** và **2 ví trẻ trong các nhóm bạn quản lý**. Đối chiếu membership và hai ví của nhóm trong SQL clone. |
| Toàn bộ ngân sách, “không phải mỗi Ăn uống” | Selector lấy Ăn uống từ phần phủ định. Một ref tên có thể đại diện cả danh sách. | READ giao kỳ trả tên ngân sách tháng 12 và ngân sách quý 4. Không cộng số dư của hai ngân sách chồng kỳ. Candidate chỉ chọn một dòng bị đánh dấu thiếu. |
| Ngân sách Ăn uống còn bao nhiêu | Cổng công bố nhận số dư cấp ngân sách. | Trả **2.311.100 VND**, từ hạn mức mục 6.513.100 trừ 4.202.000 đã chi. Số **2.712.899 VND** là số dư cấp ngân sách tháng và bị loại khi yêu cầu mục Ăn uống. |
| Ngân sách vượt hạn mức | Một số đếm như “có 1 danh mục vượt” có thể đi qua mà thiếu tên. | Với `bao_dev`, nêu **Ăn uống, Mua sắm, Đi lại** trong ngân sách tháng 12. Fact tên vượt được kiểm với số mục vượt từ Spring. |
| So sánh ngân sách hai tháng | Một READ không hạn kỳ, candidate có thể chỉ chọn tên. | Hai READ `MONTHLY` cho tháng 12 và 11. So với tháng 11, tháng 12 giảm **3.741.279 VND hạn mức**, **2.413.728 VND đã chi** và **1.327.551 VND còn lại**. |
| Đếm mục tiêu và nợ | Thiếu nghĩa vụ count. “Phải trả và phải thu” vào casual. | Trả **1 mục tiêu đã hoàn thành** theo `ACHIEVED` và với tài khoản đối chứng trả **1 khoản phải trả, 1 khoản phải thu**. |
| Đếm giao dịch trên 1 triệu | Số lượng dễ bị nhầm với dữ liệu của trang hoặc tổng tiền. | Ngưỡng gửi là `minAmount=1000000.0001` trên cột 4 chữ số thập phân. Cỡ trang 1, công bố **7 giao dịch** từ `pagination.totalItems`. SQL có 3 chi, 1 thu, 3 chuyển. |
| Tổng chi loại trừ một danh mục | Bộ lọc phủ định có thể bị hiểu thành chỉ xem danh mục. | “Tổng chi tháng này trừ Ăn uống” trả **9.404.904 VND**, bằng 13.606.904 trừ 4.202.000. Chỉ công bố phép trừ khi tổng và phân bổ danh mục khớp, xác định duy nhất danh mục bị loại. |
| C7 và dữ kiện lặp | Đúng cặp kỳ nhưng trả bản tổng quan. R7 từng lặp dòng lớn nhất. | C7 trả “**Y tế, sức khỏe … 80.000 → 664.272 VND (tăng 584.272 VND)**”. Giữ hai kỳ và đi thẳng vào biến động. Dòng tổng chi và xếp hạng R7 khớp SQL. |
| Danh mục trùng tên | Resolver có thể lọt ID model đã chọn hoặc hỏi cả tập kèm đuôi ID. | Fixture cùng tên chỉ giữ các mục đồng hạng liên quan, dùng nhãn như **Hệ thống** và **Cá nhân**. Tên gốc vẫn được nhận diện là mơ hồ. Spring phát token chọn theo draft, ánh xạ về ID sau khi kiểm quyền và thời hạn. |
| Tạo lịch và sửa hạn mức mục con | Câu nhắc đóng tiền bị Router đưa sang READ. Yêu cầu sửa mục con có thể thành sửa tổng. | Probe route “Nhắc tôi đóng tiền nhà…” chọn tạo lịch. Với yêu cầu sửa mục con, trả giới hạn rõ và hướng dẫn vào chi tiết ngân sách. Đối chứng “tăng **tổng** ngân sách” vẫn dùng `update_budget`. |

[Phản hồi public của các ca đối chứng](../backend/target/finai-v2-semantics-audit/repair-controls.jsonl) · [15 phản hồi Batch 1](../backend/target/finai-v2-semantics-audit/repair-batch1.jsonl) · [SQL so sánh và dữ liệu Batch 1](../backend/target/finai-typed-b1-key-refresh/sql.txt)

## Các cơ chế đã thay đổi

- **Intent và Context.** Tách các tín hiệu đếm, toàn bộ, bỏ lọc và loại trừ. Khi chuyển lại tập toàn bộ thì không lấy tên trong phần phủ định làm bộ lọc dương. Chặn ép route overview khi câu đang hỏi ngân sách. C7 yêu cầu fact chi tiết của danh mục tăng ở hai kỳ. Gemini vẫn chọn bố cục và tham chiếu dữ kiện. [Intent và Context](../pfm-ai-service/finai_intent_context.py) · [Router và công bố](../pfm-ai-service/action_agent.py)
- **Dữ liệu và Evidence.** FinAI READ ngân sách bổ sung cửa sổ giao kỳ và mức tiền theo mục. Chính sách ghi ngân sách chồng kỳ giữ nguyên. Tổng phân tích của giao dịch chỉ đi kèm khi tập phân tích dùng được cùng bộ lọc. Count dùng tổng authoritative hoặc tập đủ, và kiểm số lượng, kỳ, scope, bộ lọc và danh tính dòng khi đối chiếu các trang. Với count nhóm, Spring lấy tập tối đa 60 nhóm cho receipt, kiểm số lượng và bản ghi trùng khi đọc trang thứ hai. [BudgetService](../backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java) · [Tool Executor](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java) · [Evidence](../pfm-ai-service/finai_evidence.py)
- **Công bố.** Phần tài chính vẫn ràng buộc receipt. Thiếu ref cần thiết được sửa trong vòng repair hiện hành. Khi vẫn thiếu, các phần đã hợp lệ được gắn nhãn partial ở những nhánh kiểm đủ tập hoặc chỉ tiêu, còn ref sai quyền hay sai bộ lọc bị chặn. Kiểm thử đối chứng có sai scope, receipt bị loại, trang trùng, số 0 và thiếu nguồn tổng. [Typed Claim](../pfm-ai-service/finai_typed_reply.py) · [Regression chuyên biệt](../tests/finai-acceptance/test_business_semantics_repair.py)
- **Draft và preview.** ID nội bộ được dùng ở Spring/Python khi kiểm quyền và lập đề xuất. Web và Mobile nhận token theo draft trong trường lựa chọn sẵn có. Bổ sung các trường hiển thị nguồn, tài nguyên, lãi/gốc trả nợ, lịch lặp bằng tiếng Việt, ngưỡng cảnh báo và hạn mức tín dụng. Proposal tiếp tục yêu cầu PENDING và Confirm riêng. [Spring draft](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java) · [Test token](../backend/src/test/java/com/finance/finance/modules/finai/service/FinAiDraftChoiceTest.java) · [Web](../frontend-web/src/modules/ai-assistant/components/FinAiActionCard.tsx) · [Mobile](../frontend-app/src/modules/ai-assistant/components/FinAiActionCard.tsx)
- **Catalog.** Spring và Python vẫn có 12 READ, 14 WRITE. Hai READ có trường nội bộ tùy chọn bổ sung là `get_budgets` và `get_groups`. Cập nhật snapshot đúng hai schema và hai file preview. Bốn fingerprint API client đã lệch từ trước vẫn được giữ để điều tra riêng. Payload public về giữ nguyên shape, còn giá trị ID lựa chọn mới mang tính opaque. Khi đổi build, draft đang mở từ build trước có thể cần tạo lại. [Kiểm catalog](../backend/target/finai-v2-semantics-audit/repair-catalog-check.txt) · [Spring catalog](../tests/finai-p0/spring-catalog.json) · [Python catalog](../tests/finai-p0/python-public-catalog.json)

## Nghiệm thu và giới hạn

| Nhóm | Bằng chứng |
| --- | --- |
| Regression Python | **312 đạt, 82 subtest đạt, 22 skipped**. Bao gồm các kiểm thử Batch 1 hiện có và đối chứng sai phạm vi, thiếu ref, đếm nhiều trang. |
| Spring | **34 đạt**, gồm BudgetService, parity catalog, Executor, token draft, intent context và receipt. |
| Web và Mobile | TypeScript đạt ở cả hai client. Chưa chạy trình duyệt hoặc thiết bị với draft cũ, draft bị thu hồi hoặc preview WRITE mới. |
| Docker clone | Chạy đủ **26 tool**, **15 lượt Batch 1** và **11 câu đối chứng** bằng provider stub. Ma trận cũ chấm 11 READ đạt theo assertions của nó. Hồ sơ chi tiêu có câu trả lời đúng số liệu nhưng ma trận cũ thiếu tiêu chí cho ca đó nên vẫn ghi PARTIAL. Batch 1 R3 và C7 qua stub. |
| WRITE | 14/14 câu chuẩn trả proposal PENDING và qua phép kiểm tool, số tiền của ma trận. Preview đã lưu cho cả 14 ca. Đối chứng trả nợ ghi gốc 35.000, lãi 0 và dư nợ 3.666.667 → 3.631.667 VND. Nạp ví trẻ ghi đúng quỹ và tên nhóm. Chưa thử đủ mọi kết hợp preview, nguồn và quyền. Dấu vân tay chín bảng nghiệp vụ khớp trước và sau. |

[Regression Python](../backend/target/finai-v2-semantics-audit/repair-python.txt) · [Spring](../backend/target/finai-v2-semantics-audit/repair-maven.txt) · [TypeScript](../backend/target/finai-v2-semantics-audit/repair-tsc-status.txt) · [Ma trận 26 tool và preview](../backend/target/finai-v2-semantics-audit/repair-matrix.jsonl) · [Parity](../backend/target/finai-v2-semantics-audit/repair-parity.txt)

Các giới hạn còn ảnh hưởng việc nghiệm thu:

- **Scope và phân giải tài nguyên.** Chưa chạy trọn chuỗi revoke từ draft tới click/replay trên build clone cuối. Đã kiểm receipt sai scope offline, quyền preview ở Spring và việc chặn danh sách nhóm thay đổi giữa các trang trong fixture. Tên ví/nhóm xuất hiện ngoài trang đầu và metadata phân biệt cho mọi loại tài nguyên vẫn cần thêm ca public. Đếm ví trẻ qua vai trò OWNER/ADMIN cần kiểm riêng khi thành viên đổi vai trò trong lúc xử lý.
- **Ngân sách và phép tổng hợp.** So sánh hai tháng có dữ liệu đầy đủ cho loại MONTHLY. Ngân sách quý và tùy chỉnh vẫn xuất hiện riêng khi liệt kê giao kỳ. Chưa ghép các kỳ khác loại hoặc tập nhiều ngân sách để tính chênh lệch. Loại trừ động nhiều bộ lọc, danh mục không xác định duy nhất và so sánh có loại trừ chưa có đủ bằng chứng. Không tự cộng các ngân sách chồng cùng giao dịch.
- **Ngữ cảnh và cách trình bày.** C7 đã sửa trên chuỗi tái hiện. Tham chiếu tới danh mục được người dùng chọn trước đó trong chuỗi khác vẫn cần đo. Chưa đánh giá độ tự nhiên, false refusal, hỏi lại không cần thiết hoặc tỷ lệ candidate thiếu ref từ Gemini thật trên build này. Lỗi tên trùng ở tài khoản gốc vẫn thiếu trace được cấp quyền.

## Kế hoạch nghiệm thu live chờ duyệt

1. Trước khi mở live, chạy offline thêm các ca quyền thu hồi giữa hai bước, idempotent replay draft, tên trùng qua nhiều trang, đổi danh mục ở follow-up và preview đầy đủ cho các nhánh WRITE rủi ro. Đóng dấu hash Python, JAR, catalog và fixture.
2. Đề xuất chạy 15 lượt Batch 1 với trần 45 dispatch, cộng tối đa 11 câu đối chứng với trần 33 dispatch trong đợt độc lập tiếp theo nếu được duyệt. Giữ nguyên quota, tính cả lần lỗi, dừng khi gặp 403/429 hoặc lỗi phân quyền. Chấm bằng SQL, gồm đủ tập/kỳ/scope, candidate bị chặn nhầm, câu hỏi lại, latency, số lượt và token. Không có lượt Gemini chấm câu trả lời.
3. Chỉ xét Batch 2 sau khi chủ dự án duyệt. WRITE trong các đợt nghiệm thu tiếp theo vẫn dừng PENDING.

Đợt này dùng **0 Gemini thật**, **0 Confirm**. Dữ liệu nghiệp vụ synthetic được tạo từ seed của clone, không có migration, commit hoặc deploy. Đã dọn năm container và một network của đợt sửa, xác minh không còn container, network, volume hoặc image mang nhãn đợt chạy. Voice Phase 5 tiếp tục tạm dừng. [Bằng chứng dọn clone](../backend/target/finai-v2-semantics-audit/repair-docker-cleanup.txt)
