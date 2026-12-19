# FinAI V2 P1.2 — Final Safety Gate

**FAIL tại cổng cuối P1.** Regression đã qua và clone xác nhận các bất biến quan trọng về đếm lịch và quyền truy cập. Chưa đủ căn cứ đóng grounding trên toàn bộ metric và scope, bảo đảm nhánh casual trong mọi đường công bố dữ liệu, hoặc cho phép rollback sang binary cũ. **0/20 provider attempts Gemini thật** cộng dồn P1. Live vẫn đóng.

## Thay đổi và bằng chứng chính

- Lịch tài chính chỉ công bố tổng khi có hai nguồn hợp lệ cùng kỳ. Với lịch phân trang, Spring cung cấp count của toàn bộ truy vấn đang ACTIVE theo principal và kỳ qua metadata nội bộ có nguồn xác định. Python kiểm kỳ, thông tin trang đầu, kích thước, các bản ghi và tính nhất quán của count trước khi dùng. Ở phiên bản Spring cũ thiếu metadata, Python chỉ chấp nhận collection đầy đủ đã qua kiểm chứng. Nó không lấy độ dài trang đầu làm tổng.
- Formatter bổ sung mức ngân sách đã chi và còn lại, đích và tiền còn cần góp của mục tiêu, dữ liệu cân đối/đóng góp/hoàn tiền nhóm. Với giao dịch, formatter kiểm ngày, chiều, số tiền, ví và danh mục từ trường có cấu trúc khi bộ lọc tương ứng được đặt. Câu trả lời xác định rõ trang giao dịch. Chi tiêu tổng hợp giữ đường overview, không cộng từ một trang.
- Spring kiểm lại capability, phiên và quyền tài nguyên trước khi trả READ. Python không dùng cache cho READ có group resource hoặc accountId rõ. Khi một READ trả 401, 403 hoặc 404, Agent bỏ kết quả cả lượt thay vì trả một phần bằng evidence đã thu thập trước đó. Lỗi dịch vụ hoặc timeout vẫn có thể trả phần đã xác minh nếu câu trả lời không đòi đủ nguồn.
- Nhánh casual giảm dữ liệu đầu vào bằng cách bỏ lượt lịch sử được nhận diện là truy vấn tài chính cá nhân. Các câu kiến thức hoặc xã giao hợp lệ vẫn hoạt động. Quy tắc này không mở rộng regex để suy đoán intent tùy ý. Guard đầu ra hiện hành vẫn là bộ lọc heuristic nên chưa chứng minh mọi cách diễn đạt dữ kiện cá nhân đều bị chặn.

[Python renderer và memo](../pfm-ai-service/finai_read_safety.py) · [Agent Loop](../pfm-ai-service/action_agent.py) · [Spring Tool Executor](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java) · [Biên HTTP nội bộ](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java)

## Ma trận grounding 12 READ

**Offline/mock** kiểm schema, renderer, payload xác thực và lỗi giả lập. **Clone** là Spring, Python, PostgreSQL và Redis chạy thật trên mạng cô lập, có stub ở biên SDK Gemini. **Live** chưa chạy ở mọi hàng. Trạng thái 0 khác với collection rỗng. Envelope lỗi hoặc thiếu không thành số 0. Đếm tổng chỉ dùng aggregate đã xác minh hoặc tập đã chứng minh đầy đủ.

| READ và scope | Metric, kỳ và bộ lọc | Bằng chứng và giới hạn |
|---|---|---|
| get_categories · cá nhân/system | ID, tên và loại thu chi | Offline/mock resolve danh mục, quyền và label. Trường hợp rỗng riêng. Còn đối chiếu PostgreSQL cho tên trùng, phân quyền giữa hai người và canary theo từng dạng label. |
| get_spending_profile · cá nhân, nhánh ví trẻ | Thu/chi quan sát, 50/30/20, số có thể phân bổ | Mock kiểm format tất định và thiếu mẫu. Chênh thu chi không được gọi là tiết kiệm thực tế. Còn đối chiếu kỳ và consistency của breakdown với PostgreSQL cho mọi tổ hợp. |
| get_transactions · cá nhân, ví trẻ tự xem | Giao dịch trang đang đọc. Kỳ, loại, tài khoản, danh mục, min/max và search | Mock xác nhận trang 2, sai ngày/chiều/số tiền và không lấy transaction-page làm tổng. Spring áp dụng search. Chưa chấm tổ hợp search, phân trang, chuyển khoản khác currency và child ledger trên clone. |
| get_accounts · cá nhân, ví trẻ tự xem | Số dư ví, totalAssets, CASH, active/inactive | Unit/mock cache broad và CASH, shape, zero/empty. Clone trả số dư và kiểm hai principal ở P1. Còn các tên ví tự đặt, tiền tệ khác và bộ lọc summary qua mọi scope. |
| get_child_wallet_info · ví trẻ tự xem | Số dư và allowance theo kỳ Spring | Unit/mock linked, unlinked và allowance. Biên HTTP clone từ chối scope CHILD_SELF cho principal cá nhân. Còn chứng minh payload đúng kỳ và thay đổi ví trẻ trong khi lượt chat đang chạy. |
| get_financial_overview · cá nhân, ví trẻ tự xem | Thu/chi, so sánh, danh mục, ví, tài sản, ngân sách, mục tiêu, nợ | Unit/mock sai kỳ, sai currency, thiếu category, mâu thuẫn nợ và chênh kỳ. Clone xác nhận ví còn thuộc owner được 200 và sau chuyển owner bị 403. Còn chấm tất cả section, bộ lọc và thiếu từng nguồn ở PostgreSQL clone. |
| get_budgets · cá nhân | Hạn mức, đã chi, còn lại. Kỳ/năm/tháng, status và periodType | Mock chấm zero, phép trừ, mâu thuẫn và status sai. Khi lọc theo năm/tháng, kiểm ngày bắt đầu theo quy tắc Spring. Còn đối chiếu số đã chi/vượt và trạng thái theo tất cả kỳ, cùng empty/partial qua clone. |
| get_goals · cá nhân theo Spring | Hiện có, đích, còn cần góp, hạn và trạng thái | Mock chấm zero và số còn cần góp, không dùng giá trị âm khi đã đạt mục tiêu. Còn chứng minh scope ví trẻ, nhiều trạng thái và các mốc/kỳ ở clone. |
| get_debts · cá nhân | Payable, receivable, net, status, kỳ thu và trả | P1 mock chấm số 0, tập rỗng, lỗi, thiếu và mâu thuẫn. P1.2 clone đối chiếu 50.000đ phải trả, 50.000đ phải thu, 0đ ròng và hai kỳ trong tổng lịch. Stub trả sai chiều nhưng renderer dùng số Spring. Độ phủ các status, khoản định kỳ, profile và tình huống Q&A thật vẫn thiếu. |
| get_schedules · cá nhân | ACTIVE trong kỳ, count và phân trang | Mock hai nguồn, zero, rỗng, sai kỳ, missing, timeout và trùng. Clone đối chiếu SQL 63 lịch qua trang tối đa 50 và ngày không có lịch/nợ. Có ca 63 lịch cộng một kỳ trả, một kỳ thu. Không tổng hợp khi chỉ có một nguồn hoặc metadata chỉ chứng minh một trang. |
| get_groups · membership | Nhóm được truy cập, page | Unit/mock resolve đúng ID, label, rỗng. Clone kiểm membership nhóm trước/sau khi xóa. Còn thay đổi chính sách nhóm hoặc danh sách giữa hai truy vấn và trang thiếu. |
| get_group_finances · nhóm và ví trẻ trong nhóm theo ACL | overview, expenses, members, balances, fund, settlements, contribution_periods, reimbursements, child_wallets | Offline/mock bổ sung balances, contribution periods và reimbursement remaining, với điều kiện group evidence khớp. Clone membership bị thu hồi trả 403. Còn các phép tính theo từng thành viên, scope trẻ, currency nhóm, trạng thái/năm/tháng, zero/empty/missing/error/partial trên toàn bộ section. |

Các formatter trực tiếp của ví trẻ, spending profile, khẳng định tổng trong overview, đường casual và preview WRITE đã được rà. Mỗi con số trong PENDING là tham số được đề xuất, chưa có tác động số dư. Nhãn nguồn tool vẫn phải lọc. Không coi việc thiếu formatter cho câu hợp lệ hoặc việc tăng tỷ lệ hỏi lại là kết quả cải thiện.

## Bảo mật trên Spring và PostgreSQL clone

| Ca | Kết quả |
|---|---|
| JWT công khai trước/sau hạn | JWT thật của tài khoản fixture ở cấu hình TTL 15 giây trả 200 rồi 401. |
| Capability HMAC qua HTTP | Token ký bằng key fixture, trong hạn, đúng principal/scope hoạt động. Token hết hạn, issued-at tương lai, sai audience, sai scope và thiếu session đều 401. |
| Ownership và membership đổi giữa hai READ | Cùng capability của principal fixture, group và account hợp lệ trả 200. Sau khi fixture xóa membership hoặc chuyển owner, lần tiếp theo đều 403. |
| Hoàn tất READ muộn | Khóa bảng lịch trong PostgreSQL. Xác nhận query của Spring chờ khóa. Để capability hết hạn rồi thả khóa, HTTP trả 401 và không có data. |
| Thu hồi phiên giữa READ | Cùng phép giữ query bằng khóa PostgreSQL. Gọi logout thật trong lúc READ chờ, rồi thả khóa. HTTP trả 401 và dữ liệu bị loại bỏ. |
| Canary indirect | Python mock ghi nhận marker trong label/note bị loại khỏi ToolMessage và câu trả lời, giữ số từ evidence hợp lệ. Gemini thật chưa kiểm. |

Phép kiểm TTL/skew dùng đồng hồ và deadline của clone với token fixture có thời điểm phát hành chủ động. Không dùng credential production. Chưa nghiệm thu revoke tài nguyên đúng khoảng sau READ cuối và trước kết quả chat, thu hồi vai trò phức tạp, cạnh tranh draft, quyền giữa nhiều tool song song và Confirm/Cancel. [Clone security và PostgreSQL oracle](../tests/finai-p1/clone_final_gate.py)

## Rollback và tương thích

| Cặp / cơ chế | Kết quả |
|---|---|
| Spring P1.2 + Python P1.2 | Artifact độc lập qua manifest. Đường đọc, lịch nhiều trang, quyền và JWT/HMAC qua clone. |
| Spring P1.1 + Python P1.2 | Thử bằng hai binary qua clone. Số dư thông thường hoạt động, lịch nhiều trang trả thiếu dữ liệu do backend cũ thiếu metadata count. Cặp này chưa đủ cho rollback release vì Spring cũ thiếu tái kiểm quyền tài nguyên sau READ. |
| Capability cũ không có session | Test Spring từ P1.1 giữ nguyên. Token cũ ký đúng bị 401, không bật fallback verifier. |
| Cùng cặp P1.2 với memo/trace tắt | Kiểm sau khi restart Python. Conversation, history, draft source, idempotency replay và proposal PENDING cũ đều hoạt động. Request đầu ngay khi chuyển container có thể 503 do transport. Sau khi dịch vụ sẵn sàng, ca chạy lại qua. |
| Không có artifact tương thích | Thử ngừng riêng Agent clone với Spring vẫn hoạt động. Fresh chat trả 503, history và action PENDING vẫn đọc được. Có thể khóa luồng tạo turn mới bằng cách giữ đường kết nối Agent đóng khi chưa có bản tương thích. Không chuyển traffic sang Python hay Spring cũ để né verifier. |

Mức artifact tối thiểu đã kiểm là Spring P1.2 với kiểm session, principal và quyền tài nguyên trước/sau READ, cùng Python P1.2 có evidence gate, fail-closed khi mất quyền và calendar count được xác minh. Tắt memo và trace trong cặp này là rollback đã thử. Rollback nhị phân về dưới cặp tối thiểu chưa được chấp nhận. Chưa chạy mọi chiều mixed binary hoặc thử trao đổi in-flight token trong một rollout production. [Fixture rollback](../tests/finai-p1/clone_rollback_gate.py)

## Regression và ngân sách

| Kiểm | Kết quả |
|---|---|
| Python | **195 pass, 0 fail, 20 subtest pass**. P1.1 có 187 pass. Ba cảnh báo deprecation hiện hữu. |
| Spring | **47/47 FinAi tests**, Maven offline. |
| Web/Mobile | **2/2 Playwright** về error contract. |
| Catalog và parity | **12 READ + 14 WRITE**, 148 oracle được kiểm kê, bốn default VND giữ nguyên. Image có source đóng gói, không bind source. Manifest workspace khớp Python trong container và Spring JAR/class cùng snapshot catalog. |
| PostgreSQL clone | Đối chiếu ca lịch phân trang và phân quyền như trên. Fixture rollback có 1 PENDING, 0 Confirm, 0 executed. |
| Gemini | **0 attempts, 0 retry thật**. Token, latency, tool selection và evidence ở live chưa đo. Chưa mở live vì còn blocker P1. |
| False refusal và unnecessary clarification | 4 câu kiến thức tài chính đối chứng trong regression có 0 từ chối nhầm và 0 hỏi lại. P1.2 có đối chứng số dư và lịch hợp lệ trên clone, cùng ca thiếu count ở binary cũ. Chưa có tỷ lệ đại diện trên 148 oracle. |

Các ca SQL trên clone xác nhận 0 lịch khi hai nguồn rỗng, 63 lịch ACTIVE khi nợ rỗng, và 65 sự kiện gồm 63 lịch, một kỳ phải trả và một kỳ phải thu. Đối chứng nợ đọc 50.000đ cho từng chiều và 0đ nợ ròng. Manifest cuối lưu trong backend/target/finai-p1/p12-final-actual.json. Spring JAR có SHA-256 C5FA26C84CFA3595EF51889CAD4716F3441CD9DEF76A9FFC8D31FDAE6EC5BCEA. Image Python kiểm thử cuối có ID sha256:a0cbd17c8d8b184c7400c29ab9354615034b65b52b9797f97463ccfceff314f2.

## Tồn đọng theo trách nhiệm

| Nhóm | Việc còn lại |
|---|---|
| Blocker bắt buộc đóng trong P1 | Kiểm chứng đầy đủ đường casual và grounding theo ma trận được hỗ trợ. Xác minh quyền tài nguyên ở khoảng sau READ cuối tới trả chat và độ phủ theo currency, scope, kỳ, pagination. Mở live sau khi các cổng offline/mock/clone tương ứng qua. |
| Dependency P2 | Định danh ý định theo ngôn ngữ tự nhiên, provenance cho “dùng gợi ý vừa rồi”, tham chiếu hội thoại và kế thừa bộ lọc. Các phụ thuộc này không miễn yêu cầu P1 chặn công bố thiếu căn cứ. |
| Dependency P3 | Kế hoạch lấy đủ nguồn và diễn đạt thống nhất theo recipe/semantic plan. Lỗi thiếu evidence của đường hiện hành vẫn nằm ở P1. |
| Dependency P4 | Concurrency cho nhiều tool, deadline/cancellation của planner và race khi chạy song song. Các race quyền truy cập phát sinh ở execution tuần tự vẫn thuộc P1. |
| Điều kiện bắt buộc trước release | Hoàn tất gate P1, dùng ít nhất cặp binary an toàn đã chốt, kiểm đúng trạng thái quyền cuối lượt và chốt phương án khóa fresh chat khi artifact không tương thích. Chạy gate concurrency/Confirm-Cancel thích hợp và đánh giá các tiền điều kiện chưa kiểm. |

### Sáu vấn đề giữ lại từ Technical Design

1. **Indirect prompt injection live** chưa chạy. Canary mock đã qua.
2. **JWT/HMAC expiry/skew** đã xác minh qua HTTP clone, gồm late completion và logout trong READ. Clock skew ngoài clone, phục hồi/revocation qua nhiều instance và các race quyền cuối lượt còn mở.
3. **Concurrency** có bằng chứng PostgreSQL về expiry/logout trong READ. Chưa kiểm draft race, đổi quyền sau READ cuối, Confirm/Cancel và tool song song.
4. **Mismatch version** đã kiểm parity và một cặp mixed binary. Nguyên nhân ca 409 version ngân sách trong lịch sử và công cụ chặn rollout mixed phiên bản còn mở.
5. **Telemetry tham số** giữ hình dạng, không dùng log để khôi phục giá trị nhạy cảm. Đối chiếu giá trị dùng SQL và fixture.
6. **Độ phủ live của 26 tool** không tăng.

Các fixture mới nằm trong tests/finai-p1 và stub dưới tests/finai-p0. Quét 159 sự kiện trace Python của clone cuối không thấy các marker được chọn cho bearer, context token và canary/credential fixture. Đã dọn 6 container, 1 network và 2 image của lượt chạy, rồi kiểm không còn container, network, volume hoặc image mang nhãn finora.test=p12final. Giữ nguyên public API, Web/Mobile, catalog 26 tool, Confirm/Cancel và database schema. Không commit, deploy hay chuyển P2–P4.
