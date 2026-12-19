# FinAI V2 — P1 Architecture Review

**15/12/2026 · Đề xuất để chủ dự án lựa chọn.** P1 vẫn ở trạng thái **FAIL**. Đề xuất ưu tiên hợp đồng phản hồi nội bộ có kiểu, registry evidence tối thiểu và cổng phân quyền cuối tại Spring. Đây là phần còn thiếu của Safety & Correctness. Phương án giữ formatter hiện tại với đầu ra dạng đoạn đã kiểm cũng khả thi nếu áp dụng cho mọi lối trả lời. P2–P4 chưa cần triển khai để thực hiện hai phương án.

## 1. Vì sao P1 chưa đóng được

P1 sửa khóa cache CASH và chiều nợ. P1.1 khôi phục lịch hai nguồn, sửa regression và gắn capability với phiên. P1.2 dùng count từ Spring cho lịch nhiều trang, kiểm lại tài nguyên trước/sau READ và hủy evidence của lượt khi một READ bị mất quyền. Kết quả cuối gồm 195 test Python, 20 subtest, 47 Spring và 2 Playwright. Clone có oracle lịch/nợ, kiểm revoke phiên trong READ và membership/ownership đổi giữa hai READ. Đây là bằng chứng cho các ca đã chạy, chưa chứng minh rằng tất cả đường công bố dùng cùng một cổng. [P1](FINAI_V2_P1_REPORT.md) · [P1.1](FINAI_V2_P1_CLOSURE_REPORT.md) · [P1.2](FINAI_V2_P1_FINAL_REPORT.md)

| Căn nguyên | Bằng chứng từ code | Trách nhiệm |
|---|---|---|
| Biên dịch vụ nhận một chuỗi cho nhiều loại kết quả | Python có nhiều early return, renderer và prose casual. Spring nhận message, kiểm shape và một ràng buộc proposal nhóm rồi lưu message. Không có nghĩa vụ kiểm semantic cho mọi nội dung trong chuỗi. | **P1.** Đặt một điểm xuất bản bắt buộc cho mọi loại đáp án. [Python endpoint](../pfm-ai-service/main.py#L809) · [Agent DTO](../backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java#L156) · [Spring persist](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L126) |
| Claim hiện chủ yếu chứa câu sau khi render | Evidence giữ tool, args và data. Claim giữ origin và statement. Đối chiếu mâu thuẫn hiện chạm một số metric nợ/cashflow. Không có khóa ngữ nghĩa chung gồm metric, scope, kỳ, filter và đơn vị cho mọi formatter. | **P1.** Kiểm fact có kiểu trước khi render. [Evidence](../pfm-ai-service/finai_read_safety.py#L83) · [Claim](../pfm-ai-service/finai_read_safety.py#L415) · [Renderer](../pfm-ai-service/finai_read_safety.py#L498) |
| READ và public response là hai biên quyền khác nhau | Sau READ cuối, Spring kiểm phiên, expiry và scope coarse trong transaction. Không có danh sách tài nguyên của đáp án để kiểm lại quyền tương ứng. | **P1.** Đưa receipt do Spring cấp qua toàn bộ đường trả lời. [READ boundary](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java#L24) · [Chat transaction](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L98) |
| Nghĩa vụ dữ liệu từ ý định còn gián tiếp | Router cung cấp tập tool; tập được phép có thể lớn hơn tập thực sự bắt buộc. Lời hỏi bị fold và phân loại theo rule. Kế thừa ngữ cảnh và tham chiếu lời khuyên chưa đủ provenance. | **P1** định nghĩa nguồn bắt buộc cho mỗi claim đã hỗ trợ. **P2** giải intent/slot, phủ định và thay đổi phạm vi. **P3** compile nghiệp vụ và lựa chọn tool theo kế hoạch. **P4** điều phối nhiều node và concurrency. [Agent Loop](../pfm-ai-service/action_agent.py#L2563) · [Technical Design](FINAI_V2_TECHNICAL_DESIGN.md#10-phase-triển-khai-nghiệm-thu-và-rollback) |
| Nội dung cũ có thể được công bố ngoài lượt Agent mới | Replay trả JSON đã lưu trước khi gọi Chat Service. History đọc text theo ownership hội thoại. Chưa mang provenance riêng cho fact nhóm, ví hay choice đã lưu. | **P1.** Chốt chính sách quyền khi công bố lại. Chưa có kết quả clone cho lịch sử tài nguyên sau revoke. [Replay](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java#L50) · [History](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L225) |

**Phát hiện tĩnh cần tái hiện, chưa chấm runtime.** Spring áp dụng accountId cho cashflow của overview, nhưng section debts lấy summary theo principal. Python có thể thêm dòng nợ rồi gắn tiền tố ví vào mọi dòng của evidence có accountId. Tổ hợp này có nguy cơ gắn nợ toàn principal với một ví cụ thể. Ca đối chứng nên có account A, khoản nợ toàn principal, và hai yêu cầu có/không section debts để kiểm chứng ngữ nghĩa. Đây là lỗi scope thuộc P1 nếu tái hiện được. [Spring overview](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L271) · [Python overview](../pfm-ai-service/finai_read_safety.py#L244) · [Gắn scope vào câu](../pfm-ai-service/finai_read_safety.py#L630)

**Giữ phần đã có bằng chứng.** Giữ 26 tool, canonical memo theo turn, ranh giới CASH/broad và bypass cache với tài nguyên phải recheck, count lịch của Spring, phép kiểm chiều nợ, capability theo session và kiểm tại READ boundary. Giữ P0 telemetry/redaction, public error, idempotency, transaction, bốn default VND, nguồn nạp ví trẻ và lifecycle Prepare → PENDING → Confirm/Cancel. Không cần thay Gateway, Web/Mobile, database hoặc tool registry. [P0.1](FINAI_V2_P0_CLOSURE_REPORT.md) · [P1.2](FINAI_V2_P1_FINAL_REPORT.md)

## 2. Bản đồ các đường trả lời

    Web/Mobile → JWT Spring → Controller
      ├─ POST mới / legacy → FinAiChatService → Python Action Agent
      │    ├─ domain, social, identity, clarification sớm
      │    ├─ preflight READ → formatter trực tiếp hoặc data status
      │    └─ Agent Loop → Gemini, READ, fast path, fallback, clarification, WRITE candidate
      │         └─ READ → Spring capability + ownership → tool envelope
      │    → ActionChatResponse → Spring transaction → public DTO
      ├─ POST replay → JSON đã lưu
      ├─ GET conversation/history/action → dữ liệu đã lưu
      └─ POST Confirm/Cancel → Spring ActionService
    Lỗi từ mỗi tầng → HTTP error mapping

| Đường | Gate hiện có và khoảng trống |
|---|---|
| Domain, identity, social ngắn, hủy draft, hướng dẫn nghiệp vụ | Nhiều câu là template cố định, không cần READ nếu không chứa dữ kiện cá nhân. Các nhánh trả ngay vẫn phải qua hợp đồng chung dạng GENERAL hoặc DATA_STATUS. [Early returns](../pfm-ai-service/action_agent.py#L2112) |
| Casual qua Gemini | Lọc lịch sử rồi chạy safe_general_answer trên văn bản. Vẫn có đường prose dưới bộ lọc heuristic. Chưa suy ra tỷ lệ lọt ở Gemini thật. [Agent context](../pfm-ai-service/action_agent.py#L2495) · [Guard](../pfm-ai-service/finai_read_safety.py#L651) |
| Child summary/allowance, child cashflow/history, spending profile | Preflight có quyền, kiểm envelope, có kiểm kiểu/kỳ cục bộ. Formatter trả trực tiếp ngoài validator chung và gần như không truyền provenance tới Spring. [Child/profile](../pfm-ai-service/action_agent.py#L2249) · [Spending formatter](../pfm-ai-service/action_dialog.py#L73) |
| Fast path | Dựa trên READ và shape. Child-wallet fast path có ngoại lệ giữ text tất định ở cuối loop. Cần xuất claim và receipt bằng cùng đường finalize; vẫn được dừng sớm khi obligation đã đủ. [Fast path](../pfm-ai-service/action_agent.py#L1749) · [Kết thúc loop](../pfm-ai-service/action_agent.py#L2790) |
| READ thường, lịch, partial và fallback | Memo và renderer kiểm những metric đã biết, lịch buộc đủ hai nguồn. Lỗi quyền đã làm bỏ phần evidence trước đó. Cần phân biệt lỗi, thiếu, rỗng và obligation nào bị ảnh hưởng trên mỗi đường. [Renderer](../pfm-ai-service/finai_read_safety.py#L477) · [Loop READ](../pfm-ai-service/action_agent.py#L2704) |
| Clarification, lựa chọn và draft | Python chọn field/choices, Spring xác thực draft ID, TTL và revision. Choice có tên ví/nhóm là dữ liệu protected, cần quyền ở lần hiện đầu, lần replay và lúc chọn. Kiểm allowlist field, không công bố câu provider tùy ý. [Draft](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L176) · [Options](../pfm-ai-service/action_dialog.py#L133) |
| Proposal và preview | Python cung cấp candidate, Spring validate và prepare rồi lưu PENDING. Dữ kiện trạng thái và preview do Spring dựng. Confirm/Cancel vẫn dựa quyền hiện tại, dù lúc prepare đã được phép. [ActionService](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java) |
| Error, vòng cap, quá deadline, Gateway | Có HTTP mapping và thông báo an toàn. Typed error nên dùng danh mục code/template cố định. Chấm cả legacy alias. Task Python có thể hoàn tất sau khi caller đã timeout; không biến kết quả đó thành output sau deadline. [Python HTTP](../pfm-ai-service/main.py#L866) · [Public error](../backend/src/main/java/com/finance/finance/modules/finai/dto/FinAiPublicError.java#L30) |
| Idempotency replay, history, GET action và legacy Spring | Có auth và ownership bản ghi. Replay có thể phát nội dung cũ mà không qua cổng chat mới. Legacy Spring dùng cùng service và thêm lời nhắc PENDING. Kiểm entitlement của fact trong history/replay/preview theo policy đã chốt. [Replay](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java#L61) · [Legacy Spring](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java) |
| Python legacy và history riêng | Secret dịch vụ bảo vệ Python API. Nginx cấu hình gửi public chat legacy tới Spring. Python vẫn chứa đường chat/DB riêng mà không qua FinAI V2 gate. Cần xác nhận consumer nội bộ và ràng buộc route trước release; source chưa chứng minh endpoint này lộ Internet. [Middleware](../pfm-ai-service/main.py#L46) · [Python legacy](../pfm-ai-service/main.py#L924) · [Nginx](../nginx/nginx.conf#L170) |

## 3. Typed Response, Evidence và diễn đạt tự nhiên

1. **Giữ formatter, thêm validator tập trung.** Thay đầu ra formatter bằng các đoạn có kiểu và tham chiếu claim. Có thể giữ cách diễn đạt hiện tại. Một bộ quét sau khi text đã dựng không thể xác minh nghĩa của số, phạm vi, phủ định hoặc kết luận không có chữ số. Phương án chỉ đạt nếu đoạn mang fact bắt buộc được validator và renderer kiểm soát.
2. **Structured Claim và Evidence Registry.** Adapter mỗi tool tạo projection có kiểu, scope, filter hiệu lực, kỳ/as-of, outcome và coverage. Registry cấp ID trong lượt. Validator đối chiếu claim bằng semantic key, receipt và công thức. Nếu prose được phát qua kênh khác, registry riêng lẻ chưa khép kín đường công bố.
3. **Typed Response và deterministic renderer.** Dùng union nội bộ, bắt buộc mọi nhánh đi qua finalize. Model có thể xếp thứ tự claim IDs hoặc chọn template IDs trong lượt đang dùng. Output validator kiểm mọi ID và giới hạn template, bỏ đoạn provider ngoài contract. Google phân biệt Structured Output hợp schema với tính đúng ngữ nghĩa; schema hợp lệ không chứng minh metric, phép tính hoặc quyền. [Technical Design về evidence/claim](FINAI_V2_TECHNICAL_DESIGN.md#5-evidence-claim-và-financial-grounding) · [Tài liệu Gemini](https://ai.google.dev/gemini-api/docs/structured-output)

| Loại phản hồi nội bộ | Bất biến | DTO công khai |
|---|---|---|
| FACT / DERIVED | Metric, scope, kỳ, filters, currency/đơn vị, chiều, evidence refs. Kiểm phép tính Decimal, làm tròn, coverage và consistency. Chỉ đưa tổng khi đủ nguồn. | MESSAGE |
| GENERAL / SCENARIO | Xã giao, giải thích và ví dụ qua template đủ linh hoạt. Giả định minh họa được ghi riêng. Không đưa số từ hồ sơ/lịch sử vào slot kiến thức chung. | MESSAGE |
| PROPOSAL | Candidate gắn user input/choice; Spring tạo preview và trạng thái. Giá trị đề xuất không tự trở thành fact hoặc giao dịch đã ghi. | ACTION_REQUIRED hoặc MULTI_ACTION_REQUIRED |
| CLARIFICATION | Field và reason theo allowlist; choice protected có receipt. Spring quản lý draft/version/TTL. | CLARIFICATION |
| DATA_STATUS / ERROR | Phân biệt zero, empty, thiếu, forbidden, timeout, partial. Chỉ trả phần đã xác minh và công bố đúng giới hạn, không để lỗi hoặc deny lộ tồn tại resource. | MESSAGE hoặc HTTP error hiện hữu |

**Thiết kế biên chung.** Mọi nhánh Python trả ResponseCandidate. Một finalize duy nhất đối chiếu closure của evidence refs, obligations và grammar. Spring validate version/type, receipt của phần được công bố và áp policy quyền. Nếu Python gửi cả claim và một chuỗi độc lập, cổng phải xác minh chuỗi đúng theo template hoặc lắp lại từ các segment. Chỉ kiểm evidence IDs rồi tin toàn bộ message sẽ giữ nguyên vấn đề hiện tại. Phiên bản đầu có thể dùng câu dẫn, nối đoạn, xưng hô và ví dụ theo template để nói tự nhiên; phiếu nghiệm thu UX đo mức thiếu câu trả lời có ích khi thu hẹp prose tự do. Không làm một lượt Gemini riêng chỉ để diễn đạt.

## 4. Final Authorization Gate

### Receipt và biên transaction

Đề xuất Spring cấp receipt cho READ đã qua quyền, liên kết turn nonce, principal, phiên, tool, filter hiệu lực, phạm vi đã resolve, mục đích và thời điểm. Receipt có tham chiếu ACL và ID đã xác minh, không lấy resource ID từ lời khẳng định Gemini. Với aggregate cá nhân, dùng predicate scope do Spring định nghĩa. Với group/child/account cụ thể hoặc choices protected, dùng refs cho chính phần được công bố. Scope lồng nhau phải đủ để nhận biết khoản nào thuộc nhóm, thuộc ví hoặc toàn principal.

Có hai cách mang receipt. Receipt MAC do Spring cấp, có version/purpose riêng, Python giữ opaque và không nắm key ký, phù hợp thử nghiệm với hạ tầng hiện có. Ledger theo turn ở nơi lưu hiện hữu thuận tiện tra cứu đa instance nhưng thêm I/O, lifecycle và chính sách retention. Đề xuất ưu tiên receipt cho phạm vi P1. Không cần lưu raw READ, JWT, HMAC thô hoặc label nhạy cảm. Replay/history cần metadata entitlement có version và rule riêng theo thời hạn lưu, không tái dùng receipt đã hết hạn của turn để xem một bản ghi cũ.

    Spring → capability theo phiên → Python → READ
        → Spring ACL → projection + receipt
        → Python finalize typed claims → Spring verify receipt và tập tài nguyên
        → transaction ngắn kiểm lại quyền, revision và session → persist → public DTO
    Replay/history/action → xác thực actor → kiểm metadata entitlement → policy công bố lại

### TOCTOU và đề xuất điểm nhất quán

- **Recheck thường** chặn revoke đã commit trước câu kiểm tra. Cửa sổ giữa recheck và commit vẫn tồn tại. Đề xuất P1 xác định thứ tự rõ giữa publication transaction và revoke đối với dữ liệu protected, dùng khóa hàng hoặc điểm đồng bộ tương đương với writers của quyền. Khóa hội thoại hiện tại không khóa membership, child-link hoặc refresh-token rows. Read Committed nhìn snapshot theo từng statement; Repeatable Read có thể thấy snapshot cũ; Serializable cần xử lý lỗi serialization và không tự định nghĩa hành vi release theo thời gian. Không giữ transaction qua Gemini. [Transaction hiện tại](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L98) · [PostgreSQL isolation](https://www.postgresql.org/docs/15/transaction-iso.html) · [PostgreSQL row locks](https://www.postgresql.org/docs/15/explicit-locking.html)
- **Kiểm đúng điều kiện từng nguồn.** Session cần active, expiry và xử lý refresh family/logout có thứ tự; ownership cần account thật và owner hiện tại; membership cần quyền của section, có thể phụ thuộc role và child relation; child link phải khớp wallet/group cụ thể, kể cả khi đổi ví mà user vẫn là child. Khóa hàng đơn lẻ không bao quát predicate vắng hàng hoặc tập nhiều bảng. Chọn hàng đại diện ổn định chỉ khi writers phối hợp. Route chưa có điểm nhất quán được kiểm thì fail closed hoặc chưa mở theo scope đã duyệt. [Scope/resource hiện tại](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L90) · [Session hiện tại](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java#L55)
- **Semantics đề xuất.** Nếu revoke commit trước publication transaction, không lưu hay trả phần protected. Nếu publish thắng theo thứ tự đã chọn, revoke sau đó không thu hồi byte đã gửi hoặc đang trên mạng. Có thể kiểm lần cuối trước ghi HTTP để giảm cửa sổ, vẫn công bố giới hạn. Thay đổi số liệu khi quyền còn hợp lệ thuộc ngữ nghĩa as-of/snapshot; receipt ACL không bảo đảm hai READ có cùng revision.
- **Replay và history.** Đề xuất kiểm quyền tài nguyên hiện tại trước khi tái hiển thị dữ liệu protected; giữ history trung tính và trạng thái proposal theo quyền riêng. Replay không sinh thêm turn hay gọi lại Gemini. Bản ghi cũ thiếu provenance cần chính sách giới hạn đã duyệt, không suy ACL từ câu văn. Audit giữ policy hiện hành. Đây là quyết định sản phẩm về lịch sử sau revoke, cần chốt trước triển khai cổng. [Replay hiện tại](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java#L50) · [History](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L225)

## 5. Ma trận nghiệm thu hữu hạn

Đơn vị chấm là **kiểu claim × mode trả dữ liệu × scope được hỗ trợ × lớp filter có cùng ngữ nghĩa**. Mỗi profile có một positive đúng dữ liệu, một đối chứng phạm vi/filter và một negative về nguồn. Dùng chung fixtures cho lỗi adapter giống nhau. Mọi giá trị, clock và oracle SQL được cố định trước chạy. Tổ hợp chỉ có trong schema nhưng bị Backend bỏ qua hoặc chưa có renderer được ghi là không có claim tương ứng trong mode đó; không lén thu hẹp nghiệp vụ đã có. [Khai báo Python](../pfm-ai-service/action_agent.py#L101) · [Registry Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java#L10) · [Ma trận P1.2](FINAI_V2_P1_FINAL_REPORT.md)

| READ | Profile chấm và ranh giới hiệu lực |
|---|---|
| **get_categories** | RESOURCE_LIST cho kind INCOME/EXPENSE. Danh mục principal/system, tên trùng và empty. Choice ID buộc khớp kind, nguồn và quyền. |
| **get_spending_profile** | Snapshot thu/chi và 50/30/20 theo mẫu quan sát, thiếu sample, thu 0 và child source. Không có tham số chọn tháng. Phần chênh thu chi chưa chứng minh số đã tiết kiệm. |
| **get_transactions** | PAGE theo loại thu/chi/chuyển, date bounds, ví, category, min/max/search, trang 1 và trang sau. Child ledger riêng. Spring có analysis với bộ lọc khác các hàng; chỉ sử dụng nếu filter aggregate đã chứng minh tương đương. Fixture bắt buộc có count trang khác tổng và account ngoài owner. |
| **get_accounts** | LIST theo active/inactive, accountType và CASH/broad. SUMMARY tài sản và ví trẻ. Kiểm ví excluded và currency. Summary không nhận nghĩa của một filter mà Spring bỏ qua. |
| **get_child_wallet_info** | EXACT_RELATION theo balance, allowance có kỳ, unlinked. Chấm self child và đổi liên kết ví; quan hệ cha/mẹ xem nhóm phải dùng đúng READ nhóm. |
| **get_financial_overview** | AGGREGATE cashflow, scoped theo ví, category FOUND/AMBIGUOUS/NOT_FOUND, comparison và sections accounts/budgets/goals/debts. Mỗi section ghi rõ scope/as-of riêng. Fixture bắt buộc có cashflow theo ví và nợ toàn principal; thiếu kỳ thứ hai không làm delta. Chấm groupBy/timezone ở phép đọc mà Backend áp dụng. |
| **get_budgets** | LIST hạn mức/đã chi/còn lại, theo kỳ/startDate, status và periodType. SUMMARY current period riêng. Kiểm year/month, trạng thái bị bỏ qua trong nhánh query theo year, overspend và số 0. Không gắn filter list lên summary. |
| **get_goals** | LIST theo status, đã góp/đích/còn cần góp/hạn; SUMMARY toàn bộ theo quyền. Không gọi tổng summary là tổng của danh sách đã lọc. Kiểm zero/đạt đích; scope ví trẻ được chấm theo nghiệp vụ hiện có. |
| **get_debts** | LIST/SUMMARY cho payable, receivable, net và status. OCCURRENCES cho khoảng ngày và chiều. Net 0 có thể cùng tồn tại với nợ hai chiều dương; summary toàn principal không chứng minh tổng của status lọc. |
| **get_schedules** | LIST theo type/status/search và mode calendar ACTIVE theo kỳ. COUNT chính thức, page 50 với count 63, hợp nhất thành 65 khi có hai kỳ nợ. Thiếu nguồn, duplicate và page thiếu có đối chứng. |
| **get_groups** | RESOURCE_LIST theo membership, page 1/page 2 và không có nhóm. Chỉ gọi là danh sách của trang khi chưa có đủ tập. Giữ provenance cho choice đã hiện. |
| **get_group_finances** | Chín section là chín profiles. **overview** thu/chi theo year/month; **expenses** trang chi; **members** lựa chọn thành viên; **balances** tổng và cân đối; **fund** số dư và góp xác nhận; **settlements** trang theo status; **contribution_periods** số đã xác nhận theo kỳ; **reimbursements** còn phải hoàn; **child_wallets** danh sách/số dư. Bind groupId, membership, quyền section và child relation. Chấm currency nhóm, status, pagination và month/year tại section thật sự áp dụng. Những chỉ số DTO chưa có renderer, như cân đối từng thành viên hoặc breakdown contribution chi tiết, cần chứng cứ riêng trước khi claim. |

**Năm tầng evidence kiểm thử.**

1. **Contract:** diff cả 26 tool giữa Spring, Python và declaration; mode, default, trường bắt buộc, selector và filter hiệu lực. 148 oracle là inventory, số lượng không thay cho kết quả chạy.
2. **Offline:** từng profile và từng loại phản hồi. Chấm 0, empty đầy đủ, empty trên page, missing, denied, timeout, partial, sai unit, stale/foreign receipt và mâu thuẫn. Test cùng một lượt không thể trả thiếu gate ở bất kỳ response producer nào trong bảng đường trả lời.
3. **Mock:** dùng R02/R05–R07, T02/T11/T12, S04–S09, S11–S18 và S20–S25 khi phù hợp. Provider fixture trả claim thừa, ID không có trong registry, kết thúc sớm hoặc mô tả không khớp chiều nợ. Test canary ở tool, label, history và choices, cùng lỗi deadline/fallback. Kiểm replay, legacy Spring và fast path.
4. **PostgreSQL clone:** hai principal, group rõ quyền, child relation và clock cố định. Đối chiếu SQL cho các profile ưu tiên và mọi loại authorization receipt trong bảng. Giữ nợ 50k/50k/net 0, lịch 0/63/65, excluded wallet, budget version đúng/stale, mục tiêu rỗng, section nhóm và nguồn nạp ví trẻ ở PENDING. Thêm barrier sau READ cuối, trước transaction, tại điểm publication đã chốt, khi replay và history; chấm body, DB và trace.
5. **Gemini thật:** chỉ mở sau ba cổng offline/mock/clone và contract. Tối đa 20 provider attempts, ưu tiên nợ ba chiều, overview, lịch, casual, canary, nguồn nạp trẻ và đối chứng tài chính hợp lệ. Có thể dành tối đa 14 dispatch theo kế hoạch và 6 cho retry/lỗi. Dùng counter trước dispatch tại Gateway, giảm danh sách nếu quota còn ít và dừng nếu không chứng minh kiểm soát trần. Ghi số attempt, token, latency, tool/evidence và SQL oracle. Mỗi profile chưa đủ trace được ghi UNVERIFIED. WRITE dừng PENDING. [Oracle ID](FINAI_AGENT_EVALUATION_CASES.md) · [Cổng ngân sách trong thiết kế](FINAI_V2_TECHNICAL_DESIGN.md#10-phase-triển-khai-nghiệm-thu-và-rollback)

## 6. Thứ tự pha và hai phương án đóng P1

Technical Design đã nêu evidence, claim và validator. Nên đưa **lớp tối thiểu bắt buộc để công bố kết quả** vào P1, gồm typed response, evidence provenance trong turn, receipt, và user slot provenance cho input/choice hiện tại. P1 không suy tham chiếu mơ hồ từ lịch sử và không cần context engine đầy đủ. P2 tiếp nhận state version, merge, kế thừa, phủ định và chọn lại giá trị lời khuyên qua tham chiếu đáng tin cậy. P3 phát triển business recipes, lựa chọn tool và semantic plans. P4 xử lý graph/dependency, concurrency và deadline phức hợp. Các pha sau gọi cùng gate. [Phân pha hiện tại](FINAI_V2_TECHNICAL_DESIGN.md#10-phase-triển-khai-nghiệm-thu-và-rollback)

### A. Giữ formatter và chuẩn hóa đầu ra dạng đoạn đã kiểm

Formatter giữ cấu trúc câu hiện có, nhưng mỗi đoạn mang type, nguồn và template/slot đã xác minh. Finalize ráp câu và kiểm coverage. Lập inventory producer và bắt buộc đi cùng union, kể cả fast path, child/profile và choice. Thêm receipt Spring và recheck quyền cho fresh/replay/history. Triển khai ít churn với điều kiện không để lại đoạn prose độc lập có thể phát fact. Tính hữu dụng ban đầu phụ thuộc vào độ phủ các formatter hiện tại.

### B. Evidence Registry và Typed Response tối thiểu

Adapter cho 12 READ đăng giá trị typed với semantic key và receipt; candidate mang claim IDs, obligations và template IDs. Cổng kiểm closure của references và dựng các phần response. Tận dụng template và logic tất định đang qua fixture. Chat vẫn dùng router và Agent Loop hiện tại. Có thể triển khai shadow ở offline/mock để diff response trước khi thử clone. Rollback bỏ renderer/narration thử nghiệm hoặc cache khi cần nhưng giữ verifier và cổng quyền bắt buộc. Ưu tiên phương án này nếu muốn kiểm chứng một lối công bố duy nhất dùng được tiếp cho P2–P4.

| Tiêu chí | A — Đoạn đã kiểm | B — Registry và typed contract |
|---|---|---|
| Độ chính xác | Giữ cách render đã qua test. Mâu thuẫn giữa tool và scope có thể cần quy tắc liên kết bổ sung. | Semantic key chung và source operands rõ hơn. Adapter thiếu sẽ được nhận diện qua ma trận thay vì suy diễn từ text. |
| Bảo mật | Đạt nếu đoạn có fact không thể vượt segment validator và toàn bộ replay có kiểm quyền. | Type và receipt làm rõ closure, dữ liệu protected và partial. Vẫn cần canary live và kiểm ACL cuối. |
| Hội thoại | Ít đổi với câu đã hỗ trợ. Khó phối hợp tự nhiên nhiều đoạn nếu mỗi formatter làm riêng. | Có nhiều lựa chọn sắp câu bằng template IDs, có thể giữ xưng hô và giả định. Cần mẫu kiến thức và đối chứng tránh hỏi lại quá mức. |
| Độ trễ và calls | Không thêm vòng Gemini bắt buộc. Format và batch quyền có chi phí nhỏ cần đo. | Không thêm vòng bắt buộc. Thêm chi phí projection/registry/serialization, cùng chi phí batch quyền. Chưa đo nên không giả định chênh lệch. |
| Công triển khai | Nhỏ hơn lúc đầu, dễ có nhiều exception cục bộ nếu không khóa interface. | Cao hơn ở adapter, internal version và history migration logic. Không yêu cầu migration DB nếu metadata hiện có đáp ứng và policy legacy được duyệt. |
| Kiểm thử | Golden tests formatter, gate bypass và kiểm kê mọi producer. | Contract/property tests cho coverage, version, refs và từng type, cộng golden response tiếng Việt. |
| Rollback | Lùi formatter nếu formatter cũ vẫn sinh segment đã được gate chấp nhận. | Lùi template hoặc cách chọn claim, giữ registry/receipt verifier. Binary chỉ biết message tự do phải fail closed hoặc ngừng nhận fresh chat. |
| 26 tool và public API | Giữ dispatch, prepare và DTO hiện tại; adapter segments chạy trong cùng biên. | Giữ tool/DTO công khai; chỉ thêm contract nội bộ, adapter và gate. |

**Khuyến nghị để quyết định:** chọn B nếu ưu tiên cổng có thể chứng minh bằng test và dùng tiếp cho các pha sau. Chọn A nếu muốn phạm vi chuyển đổi nhỏ nhất và có thể khóa dứt khoát các lối prose/formatter còn lại. Việc chỉ thêm validator regex trên text không đủ làm phương án đóng P1. Cả A và B phải đi cùng final authorization gate, policy replay/history và rollout binary có version. Chưa thực hiện phương án nào.

### Cổng PASS hữu hạn

| Cổng | Điều kiện cần đạt trước khi ghi PASS |
|---|---|
| Duy nhất đường xuất bản | Mọi response producer trong bản đồ có test qua finalize và Spring gate. Mock cố đưa fact không nguồn, metadata choice sai quyền và response sai loại phải bị chặn. Không còn lối API legacy không có policy rõ ràng. |
| Đúng nghĩa dữ liệu | Với toàn bộ profile đã chốt, có test positive thực sự trả lời được và negative đúng lý do. Mẫu nghiệm thu có 0 claim sai scope/kỳ/đơn vị, 0 tổng từ một trang, 0 tổng hợp thiếu nguồn. Không coi việc từ chối câu hợp lệ trong suite là PASS. |
| Quyền và persistence | Ca revoke trước điểm publication, membership bị xóa, owner/child-link đổi, token/revision sai phải không công bố phần protected. Chấm fresh, replay/history/choices và DB turn/preview. Không có WRITE ngoài Confirm và mọi lượt thử chỉ đến PENDING. |
| UX | Chốt bộ positive tiếng Việt hữu hạn qua kiến thức, xã giao và các scope nghiệp vụ. So mặt bằng fixture hiện có, thống kê riêng false refusal và unnecessary clarification. Toàn bộ ca tất định đã qua phải giữ kết quả hợp lệ. Câu mơ hồ được hỏi đúng field theo oracle. |
| Rollback, latency và quota | Test mixed-version ngoài trường hợp đã qua ở P1.2. Tắt memo/narration không hạ cổng quyền/evidence. Kiểm retain draft, replay và PENDING. Chốt trần dispatch trước, đo p50/p95, rounds, token và chi phí batch ACL trên chạy so sánh cùng warm-up. Không suy ngưỡng hiệu năng runtime khi chưa đo. |
| Release | Cổng kỹ thuật qua trên cohort, live đại diện trong 20 attempts, coverage chưa đạt ghi rõ. Chủ dự án duyệt semantics revoke/replay/history, compatibility matrix và cơ chế fail closed. Không mở rộng scope nếu thiếu bằng chứng. |

## 7. Tồn đọng, điều kiện phát hành và sáu vấn đề theo dõi

| Nhóm | Việc phải giữ |
|---|---|
| **Blocker P1** | Cổng xuất bản thống nhất; facts và choices có nguồn; scope chính xác theo metric; final authorization cho fresh/replay/history/legacy; kiểm bị mất quyền sau READ cuối và trước publication; rollback không giảm bảo vệ. Registry tối thiểu phục vụ các mục này có thể kéo về P1. |
| **Dependency P2** | Slot/context provenance đầy đủ, chọn giá trị đã trao đổi qua tham chiếu, phân kỳ và chuyển scope trong hội thoại. Những câu explicit trong capability đã công bố vẫn phải qua gate P1. |
| **Dependency P3** | Recipe/semantic plan tìm đủ nguồn và tăng hoàn thành. Việc thiếu đúng evidence cho claim hiện tại vẫn do P1 chịu trách nhiệm chặn. |
| **Dependency P4** | Cancellation/phối hợp dependency, concurrency READ và tổng hợp nhiều node. Race cấp quyền trong luồng tuần tự vẫn thuộc P1. |
| **Trước release** | Xác nhận policy lịch sử sau revoke, consistency point bằng pin/test, version compatibility và rollback, ingress legacy, redaction, quota breaker, live canary và ngưỡng UX. Giữ phạm vi rollout theo coverage đã thử. |

1. **Indirect prompt injection live.** Mock canary P1.2 đã qua. Live chưa chạy.
2. **JWT/HMAC expiry và skew.** Clone đã xác minh expiry/skew, scope/audience, logout trong READ và request hoàn tất muộn. Còn final publish, rotation và multi-instance theo môi trường phát hành.
3. **Concurrency.** Đã kiểm barrier trong READ. Còn đổi quyền sau READ cuối, race draft, Confirm/Cancel và parallel READ.
4. **Mismatch version.** Build parity và một cặp mixed phiên bản đã kiểm. Nguyên nhân 409 budget version lịch sử chưa đóng; private contract mới cần fail-closed và kiểm từng chiều rollout thực tế.
5. **Telemetry tham số.** Dùng dạng tham số, mã lỗi, scope digest và presence. Giá trị tài chính, version và ID chỉ đối chiếu trong fixture được phép. Khi trace thiếu căn cứ thì ghi ARGS_UNOBSERVED.
6. **Độ phủ live 26 tool.** Catalog đủ. P1 chưa dùng attempt thật. Không lấy ca đại diện để tuyên bố toàn bộ tool live verified. [Sáu vấn đề trong Technical Design](FINAI_V2_TECHNICAL_DESIGN.md#11-sáu-vấn-đề-chưa-xác-minh-và-tiêu-chí-phát-hành)

**Phạm vi review.** Khảo sát source, contract và báo cáo sẵn có. Không chạy lại test hoặc Docker clone trong review. Không thay source, database, cấu hình hay stack; không gọi Gemini, commit hoặc deploy. Dừng để chủ dự án chọn A/B và xác nhận semantics cho history/replay sau revoke.
