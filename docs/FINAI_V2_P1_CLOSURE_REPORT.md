# FinAI V2 P1.1 — Closure

**CONDITIONAL PASS cho P1.1.** Cả sáu test đỏ của P1 đã được xử lý và regression liên quan đã qua. Cổng live và phát hành vẫn đóng vì coverage grounding còn thiếu ở một số section và cách diễn đạt, cùng các kiểm thử liên phiên bản và concurrency chưa đủ. **0/20 provider attempts Gemini thật** cộng dồn P1 và P1.1.

## Sáu regression Python

| Ca P1 | Phân loại | Đối chứng P1.1 |
|---|---|---|
| test_advice_can_be_adopted_by_an_explicit_budget_request | Assertion lỗi thời đối với tham chiếu từ văn bản AI. Số tiền trong lời đáp cũ thiếu provenance của lựa chọn người dùng. | “Theo gợi ý vừa đề xuất” hỏi totalAmount. Nhập “2 triệu” vào draft đó tạo candidate 2.000.000đ. PASS. |
| test_calendar_answer_waits_until_both_sources_are_read | Regression chức năng và fixture thiếu kỳ, ngày, trạng thái. Renderer P1 thiếu phép hợp nhất hai nguồn. | Fixture theo DTO, provider giả kết thúc sớm, Agent vẫn đọc đủ hai nguồn và trả đúng 2 lịch, gồm 1 kỳ trả nợ. PASS. |
| test_duplicate_read_call_is_served_from_request_cache | Fixture sai contract với status ok và assertion kỳ vọng prose Done thiếu grounding. | Envelope SUCCESS và budget fixture 50.000đ. Hai call khác cách khai báo default summaryOnly chỉ chạm Spring một lần và trả số từ READ. PASS. CASH và broad được kiểm riêng. |
| Omission/default của deposit_child_wallet.source | Assertion lỗi thời theo yêu cầu bắt buộc khai báo nguồn ở P1. | Declaration và Spring Registry đều yêu cầu source, thiếu/default null/sai enum đều không hợp lệ. Bốn default currencyCode=VND vẫn qua. PASS. |
| Proposal nạp tiền khi provider bỏ nguồn | Assertion lỗi thời và fixture thiếu READ xác minh quyền. | Người dùng nêu rõ quỹ nhóm, provider bỏ nguồn và gửi ID giả. Agent đọc nhóm/ví trẻ có quyền và đặt đúng nguồn, đúng ID. PASS. |
| Proposal nạp tiền khi provider gửi nguồn nhóm | Fixture cũ bỏ qua READ xác minh group và wallet. | Giữ kỳ vọng nguồn nhóm, kiểm hai READ và ID cuối. PASS. Clone đối chứng nguồn cá nhân và nguồn nhóm cho preview đúng, đều PENDING. |

Không xóa, skip hoặc xfail test. Assertion đổi theo contract Spring và quy tắc provenance trong Technical Design. Các test thiếu nguồn, nguồn mâu thuẫn, ví không thuộc principal và từ chối quyền nhóm tiếp tục chạy. [Thiết kế](FINAI_V2_TECHNICAL_DESIGN.md) · [Regression Agent](../pfm-ai-service/test_action_agent.py) · [Tool defaults](../tests/finai-p0/test_p01_tool_defaults.py) · [Fixture P1](../tests/finai-p1/test_safety.py)

### Áp dụng lời khuyên và tổng hợp lịch

Mức người dùng nhập lại là tham số của proposal. Một con số trong lịch sử AI không phải bằng chứng về tình hình tài chính hiện tại. Lượt người dùng nói rõ số vẫn tạo được candidate theo draft hiện có, sau đó Spring chịu trách nhiệm prepare, xác minh quyền và tham số trước khi lưu PENDING. Tham chiếu ngầm như “lấy mức vừa đề xuất” cần lựa chọn có cấu trúc và provenance của P2. Hiện FinAI hỏi lại đúng số tiền. Closure kiểm candidate bằng Python, chưa kiểm proposal ngân sách theo lời khuyên qua PostgreSQL clone.

Agent dùng cùng kỳ từ thời gian Spring cho hai READ lịch và nợ. Validator xác minh ngày/kỳ, trạng thái, đầy đủ trang, ID và chiều nợ. Lịch trùng được nhận diện theo ID/ngày. Kỳ nợ dùng ID khoản và số thứ tự kỳ. Bản trùng giống nhau tính một lần, mâu thuẫn bị chặn. Ca hai nguồn thành công, một nguồn rỗng hợp lệ, timeout, sai kỳ, thiếu trường, trùng và trang bị cắt đều có fixture. Thiếu nguồn bắt buộc không công bố tổng. Với hơn 50 lịch, chưa có hợp nhất nhiều trang nên trả thiếu dữ liệu. Số lịch định kỳ được tính theo ngày chạy kế tiếp từ truy vấn Spring. [Validator](../pfm-ai-service/finai_read_safety.py) · [Spring executor](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java)

## Ma trận grounding 12 READ

Spring quyết định quyền theo principal, group membership và quan hệ ví trẻ. Memo giữ envelope thành công trong cùng turn và dùng canonical key với kỳ, bộ lọc, phân trang và tham số có ảnh hưởng kết quả. Số 0 cần trường số hợp lệ. Tập rỗng cần collection hợp lệ. Lỗi, timeout và thiếu payload không được cache như thành công.

| Tool và scope | Metric, kỳ và bộ lọc | Evidence, formatter, trạng thái và coverage còn thiếu |
|---|---|---|
| get_categories · cá nhân/system | Tên, ID và loại thu/chi | List xác thực, label lọc và map ID. Collection rỗng có nhánh riêng. Có test resolve. Thiếu E2E danh mục trùng tên, đổi scope và lỗi một phần. |
| get_spending_profile · cá nhân, nhánh ví trẻ | 50/30/20, thu/chi và khoảng quan sát | Formatter tất định sau preflight. Thu 0 hoặc thiếu mẫu báo thiếu dữ liệu. Chênh lệch thu chi là phần có thể phân bổ. Còn kiểm hợp lý tỷ lệ, kỳ, phân loại và trạng thái thiếu/partial qua oracle DB. |
| get_transactions · cá nhân, ví trẻ tự xem | Trang giao dịch, kỳ, ví, danh mục, loại, khoảng tiền, search | Liệt kê từ page, không lấy page làm tổng kỳ. Formatter ví trẻ dùng nguồn, kỳ và sổ ví. Có test khoản chi và góp mục tiêu của trẻ. Thiếu kết hợp bộ lọc, sai kỳ ở DTO hàng, currency và mép phân trang trên DB. |
| get_accounts · cá nhân, ví trẻ tự xem | Số dư, tổng tài sản, accountType, active/inactive | Summary và list dùng formatter riêng, CASH lọc theo loại. T02, duplicate, CASH/broad, số 0, hai principal đã có bằng chứng P1. Còn tên ví tự đặt, mixed currencies và mọi tổ hợp lọc. |
| get_child_wallet_info · ví trẻ tự xem | Số dư và tiền nhận trong kỳ | Preflight kiểm SUCCESS, linked/unlinked và kiểu số. Ca liên kết, không liên kết và allowance có mock. Payload allowance chưa echo kỳ, còn đối chứng sai kỳ và thay đổi quan hệ trong lượt. |
| get_financial_overview · cá nhân, ví trẻ tự xem | Thu/chi, so sánh, ví, danh mục, sections accounts/budgets/goals/debts | Kiểm kỳ, currency, category, tên ví có READ đối chiếu và chênh lệch hai tổng. Child formatter riêng. Có sai kỳ, sai currency, thiếu filter và mâu thuẫn nợ. Thiếu toàn bộ sections, câu kỳ tương đối qua nhiều turn và consistency khi ghép READ. |
| get_budgets · cá nhân | Hạn mức, đã chi, còn lại, kỳ/status/year/month | List phát hạn mức, summary kiểm kỳ và cân đối. Có fixture budget và duplicate. Thiếu oracle mức vượt, lọc chi tiết và so kỳ, coverage zero/empty/missing theo từng metric. |
| get_goals · cá nhân theo ownership Spring | Tiền đã góp, đích, trạng thái | List currentAmount và summary totals. Thiếu oracle READ tiến độ, thời hạn, empty/partial, scope khi truy vấn liên quan ví trẻ. |
| get_debts · cá nhân | Payable, receivable, net, trạng thái và kỳ thu/trả | Kiểm chiều và phép trừ; T11/T12/R05/R07 phủ 0, rỗng, lỗi, thiếu, mâu thuẫn. Calendar kiểm từng occurrence. Còn thiếu độ phủ status, phân kỳ và mẫu DB Closure. |
| get_schedules · cá nhân | Lịch, kỳ, loại, trạng thái và page | Công bố tổng lịch qua validator hai nguồn. Đủ fixture positive, empty, timeout, thiếu, sai kỳ, trùng và page thiếu. Còn thiếu lịch >50, sự kiện nhiều kiểu và đối chiếu trên PostgreSQL qua toàn luồng. |
| get_groups · membership | Tên/ID nhóm, phân trang | Đọc nhóm có quyền trước khi resolve ID và lọc label. Test nhóm có/không quyền và proposal. Còn kiểm phân trang, rỗng/partial và membership đổi giữa hai READ. |
| get_group_finances · membership và ACL nghiệp vụ nhóm, gồm ví trẻ trong nhóm | overview, expenses, members, balances, fund, settlements, contribution_periods, reimbursements, child_wallets | Formatter ghép group ID với READ, kiểm kỳ overview và phát metric hỗ trợ. Balances và contribution_periods chưa có formatter claim riêng, fund chưa phủ tiền đóng góp. Test deny và hai nguồn nạp đã chạy. Còn zero/empty/missing/error/partial từng section và quyền thay đổi đồng thời. |

Đường trả lời đã rà gồm renderer READ, child fast path, child balance/allowance, spending profile, casual và WRITE/PENDING. Bản này giữ formatter tất định và sửa phần tổng hợp lịch. Nhánh casual lọc dấu hiệu khẳng định tài chính cá nhân bằng regex, chưa đủ căn cứ cho mọi cách diễn đạt. Thiếu coverage có thể dẫn tới trả thiếu nội dung hợp lệ. Vì vậy chưa nghiệm thu live.

## Bảo mật và rollback

- Capability nội bộ mới gắn sessionId, principal, scope, TTL và audience. Spring kiểm phiên trước READ, sau READ và trước khi lưu turn. JWT công khai vẫn được xử lý ở Spring.
- MockMvc qua HTTP nội bộ xác nhận token trong hạn được chấp nhận, token hết hạn hoặc future-issued trả 401 trước executor. Mock repository chuyển active sang revoked trong khi tool chạy, HTTP trả 401 và bỏ kết quả. Test request muộn của P1 tiếp tục qua. Chưa chạy cuộc đua logout trong nhiều transaction trên PostgreSQL thật.
- Fixture indirect canary kiểm trực tiếp ToolMessage gửi cho provider mock và câu trả lời cuối. Marker ở note/label bị lọc, số từ READ vẫn xuất hiện. Chưa kiểm Gemini thật.
- Token capability cũ được ký đúng theo định dạng P1 nhưng không có session bị từ chối 401 qua HTTP. Python vẫn chuyển token dạng opaque. Rollback cờ memo/telemetry trong clone giữ verifier mới và evidence gate. Rollback binary về verifier chấp nhận token không gắn session sẽ hạ mức bảo vệ, chưa được nghiệm thu. Chưa chạy đồng thời hai binary Spring để kiểm chuyển đổi.

## Regression, parity và ngân sách

| Kiểm thử | P1 | P1.1 |
|---|---|---|
| Python | 173 pass, 6 fail, 20 subtest pass | **187 pass, 0 fail, 20 subtest pass** trên image độc lập, 3 cảnh báo deprecation. |
| Spring | 44/44 | **47/47** trong FinAi*Test, Maven offline. |
| Web/Mobile | 2/2 | **2/2** Playwright ở mapper lỗi Web/Mobile. |
| Build parity | Khớp | Khớp Python, JAR/class, image ID và catalog khi copy lại từ clone. Kiểm kê 12 READ, 14 WRITE và 148 oracle. |
| Docker clone | Đã xác minh P1 | Hai lượt smoke, 12 READ mỗi lượt, cùng fingerprint bb0bba919096486d. Replay, history, 401 và lỗi upstream giả qua. Lần đầu sau thay container gặp 503, chạy lại qua. Tạo ví và nạp ví trẻ có tổng 4 PENDING, 0 executed. Số dư fixture vẫn 700.000đ, 800.000đ và 0đ. |
| Gemini | 0 attempts thật | **0/20 attempts thật** cộng dồn. Token và latency thật chưa đo. Warm median stub 82 ms lượt bật và 42 ms lượt tắt, đo tuần tự khác thời điểm. Không quy chênh lệch này thành overhead hoặc độ trễ provider. |

Bốn câu kiến thức tài chính trong suite cho **0 từ chối nhầm và 0 hỏi lại**. Hai ca nạp có nguồn rõ qua clone đều tạo proposal. Một ca chỉ nói “theo gợi ý” hỏi lại đúng số tiền theo chính sách. Chưa có tỷ lệ đại diện trên 148 oracle.

## Sáu vấn đề còn theo dõi

1. **Indirect prompt injection live.** Tăng coverage fixture tại biên provider mock. Live chưa chạy.
2. **JWT/HMAC expiry và skew.** JWT short TTL trên clone P1 và HMAC expiry/skew/late result ở MockMvc đã qua. Còn thu hồi phiên đang xử lý với PostgreSQL và HTTP xuyên dịch vụ.
3. **Concurrency.** Có regression Gateway/Redis mock. Còn quyền đổi giữa truy vấn, draft race và Confirm/Cancel race.
4. **Mismatch version.** Build parity qua. Ca lịch sử 409 version ngân sách chưa rõ nguyên nhân kéo dài và rollback binary cũ chưa an toàn.
5. **Telemetry tham số.** Trace giữ hình dạng tham số. Kỳ, giá trị và ID chỉ đối chiếu riêng trong fixture.
6. **Độ phủ live 26 tool.** Catalog đủ, bốn default VND còn nguyên. Coverage live chưa tăng.

## File thay đổi và dọn clone

- [action_agent.py](../pfm-ai-service/action_agent.py) và [finai_read_safety.py](../pfm-ai-service/finai_read_safety.py) triển khai tổng hợp lịch hai nguồn.
- [FinAiContextTokenService.java](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java) và [FinAiChatService.java](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java) gắn phiên vào capability.
- [Regression Agent](../pfm-ai-service/test_action_agent.py), [tool defaults](../tests/finai-p0/test_p01_tool_defaults.py), [safety tests](../tests/finai-p1/test_safety.py), [capability tests](../backend/src/test/java/com/finance/finance/modules/finai/security/FinAiP1CapabilityTest.java), [executor tests](../backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiToolExecutorTest.java).

Đã dọn bốn container, một network và hai image thuộc lượt chạy, xác minh không còn tài nguyên Docker mang nhãn finora.test=p11closure. Giữ nguyên public API, 26 tool, Confirm/Cancel, Web/Mobile, DB schema và stack chính. Chưa commit, deploy hoặc triển khai P2–P4. Manifest cục bộ nằm dưới backend/target/finai-p1/.
