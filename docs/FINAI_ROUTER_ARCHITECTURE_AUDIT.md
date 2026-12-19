# FinAI Router Architecture Audit

**Khuyến nghị giữ Router hiện tại làm đường chính và sửa các xung đột đã xác định.** Nên thử Gemini Fallback ở chế độ quan sát cho một tập hẹp trước khi trao quyền định tuyến. Trên 300 tình huống độc lập, Router khớp một trong các nhãn được chấp nhận ở **215/300 ca**. Trên 21 mẫu có phản hồi Gemini thành công, bộ phân loại cô lập đúng **16/21**, so với **7/21** của Router cùng mẫu. Mẫu này cố tình chọn nhiều ca Router sai. Gemini sai cả bốn ca trong nhóm Advisor và đúng một ca chuyển sang Advisor và mất trung vị **5,84 giây** cho lượt phân loại riêng. Bằng chứng chưa đủ để đưa fallback lên đường xử lý chính hoặc thay Router bằng LLM.

## 1. Kiến trúc đang chạy

Đã đối chiếu SHA-256 của `action_agent.py`, `finai_intent_context.py` và `finai_conversation.py` trong container 1116 với source đo benchmark. Image là `finora-finai-local:1116-knowledge-repair`. `main.py` bật Gemini Conversation mặc định khi biến môi trường chưa được đặt. Khảo sát này dùng đường `conversation_enabled=True` và ContextRequest v1. [Cổng Python](../pfm-ai-service/main.py#L867)

```mermaid
flowchart TD
    WC[Web Chat JWT] --> S[Spring FinAiChatService]
    V[Voice WS và transcript STT] --> VS[Spring Voice submit và kiểm phiên]
    VS --> S
    VS --> VD[Nhánh xác nhận hoặc hủy bằng Voice theo proposal đang chờ]
    S --> H[History đã lọc quyền, intent context, draft, capability]
    H --> P[Python Agent Chat]
    P --> VN[Chuẩn hóa Voice nếu có]
    VN --> G[Guard quyền, nội bộ và phạm vi]
    G -->|Từ chối sớm| X[Phản hồi chính sách]
    G -->|Qua guard| R[Knowledge sớm hoặc Router, P2 Context và draft]
    R -->|Knowledge| K[Prompt kiến thức, lịch sử liên quan, 0 tool]
    R -->|Advisor đủ điều kiện| A[READ Snapshot có receipt và dữ kiện dẫn xuất]
    R -->|READ| D[Prefetch, recipe hoặc bounded plan]
    R -->|WRITE hoặc chưa rõ| L[Agent Loop hoặc continuation]
    K --> M[Gateway Gemini]
    A --> M
    D --> M
    D --> F[Verifier và công bố theo nhánh]
    L --> M
    M -->|Function calls được chấp nhận| T[Đối số, scope, deadline và READ Spring]
    T --> L
    M -->|Văn bản| F
    L -->|WRITE được phép| Q[Spring lưu proposal PENDING]
    F --> Z[Spring Final Authorization, persistence, Chat hoặc Voice]
    Q --> Y[Confirm hiện có với quyền và idempotency]
    VD --> Y
```

- **Biên Spring.** Chat dùng JWT và conversation thuộc người dùng. Spring lọc khả năng xem lịch sử, dựng context, deadline và capability trước khi gọi Python. Voice nhận transcript qua submit, xác thực binding, deadline và revision. `chatVoice` đi qua phần xử lý chung. Riêng ý định xác nhận/hủy Voice có chốt proposal sát kề ở Spring. Python cũng có nhánh xử lý lời đồng ý chưa đủ điều kiện. [Chat/Voice service](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L69) · [Voice submit](../backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java#L81) · [Spring gọi Python](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L162) · [Python chuẩn hóa Voice](../pfm-ai-service/main.py#L844)
- **Guard và chuẩn hóa.** `_run_action_chat` kiểm chỉ dẫn giả, tiết lộ nội bộ, quyền người dùng khác, tính toàn vẹn dữ liệu, lời Confirm rời ngữ cảnh, và tách yêu cầu code hỗn hợp. So khớp có chuẩn hóa Unicode, dấu, ký tự zero-width và khoảng trắng theo helper tương ứng. Voice chuyển cách nói tiền theo ngữ cảnh trước Router. Số tiền chưa rõ có thể dẫn tới hỏi thêm trong WRITE. Tên mục tiêu hoặc tài khoản vẫn được đối chiếu bằng dữ liệu có quyền trong nghiệp vụ. [Policy](../pfm-ai-service/chat_guard.py#L66) · [Cắt theo vế](../pfm-ai-service/chat_guard.py#L88) · [Agent guard](../pfm-ai-service/action_agent.py#L2526) · [Voice normalization](../pfm-ai-service/voice_normalization.py#L72) · [Chuẩn hóa P2](../pfm-ai-service/finai_intent_context.py#L173)
- **Lấy dữ liệu và chọn tool.** `TOOLS` là registry 12 READ và 14 WRITE, có schema Pydantic và `mode`. `_intent_tools` nhận tín hiệu module. `_route_tools` sinh tập ứng viên. P2 có thể thay route, hợp nhất scope, period, entity và obligations. Recipe và plan có giới hạn dựa vào ngữ cảnh hiện tại. `ReadMemo` tra theo đối số chuẩn hóa trong cùng lượt, giữ evidence và receipt riêng. Spring Internal Tool Controller kiểm capability và trả receipt sau READ. [Registry](../pfm-ai-service/action_agent.py#L539) · [Ứng viên theo module](../pfm-ai-service/action_agent.py#L1176) · [Recipe](../pfm-ai-service/finai_recipes.py#L46) · [Plan và kiểm tra](../pfm-ai-service/finai_planning.py#L117) · [ReadMemo](../pfm-ai-service/finai_read_safety.py#L142) · [Spring tool](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java#L25)
- **Gemini và công bố.** Knowledge đi catalog trống và tối đa năm message trong cửa sổ, chỉ giữ lượt user thuộc mạch kiến thức. Advisor prefetch Snapshot, gửi chỉ tiêu được phép và catalog trống. Assistant có thể dùng preflight rồi đi tiếp hoặc dùng Function Calling. Catalog ở biên model có thể rộng hơn danh sách thực thi. Gateway quản lý admission, hạn mức, timeout và retry có giới hạn. Knowledge và Advisor có thể công bố chuỗi model nguyên văn sau kiểm tra. Assistant cũng có đường nguyên văn, song có Fast Path tất định, fallback, proposal và một số trường hợp repair sau verifier. Spring kiểm quyền công bố cuối và giữ entitlement để kiểm lại khi đọc lịch sử. [Knowledge payload](../pfm-ai-service/finai_conversation.py#L323) · [Gateway](../pfm-ai-service/ai_gateway.py#L502) · [Agent Loop](../pfm-ai-service/action_agent.py#L3908) · [Verifier và publication](../pfm-ai-service/action_agent.py#L4535) · [Final Authorization](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java#L33)
- **WRITE.** Model đề xuất tool. Python giới hạn theo route, kiểm schema, đối số và dữ liệu hỗ trợ. Spring xác minh đề xuất và lưu `PENDING`. Confirm được xác nhận lại ở Spring. Quyết định Voice hợp lệ vẫn đi qua action service, kiểm proposal sát kề, conversation, revision, quyền và thời hạn. [Lưu proposal](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java#L36) · [Confirm](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java#L68) · [Voice decision](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L101)

## 2. Quy tắc và thứ tự ưu tiên

Đếm AST trong đúng function `_route_tools` cho kết quả **54 nhánh if, 49 chỗ dựng ToolRoute, 62 re.search và 7 re.match**. `_intent_tools` có 9 re.search. Đây là số cấu trúc cú pháp. Số quy tắc nghiệp vụ thực tế khác vì biểu thức có nhiều phương án và guard dùng chung ở các function khác. [Router](../pfm-ai-service/action_agent.py#L1396) · [Nhận diện module](../pfm-ai-service/action_agent.py#L1176)

| Ưu tiên | Cơ chế và hệ quả |
| --- | --- |
| Trước Router | Guard và xử lý vế code. Khi có tài chính độc lập, giữ phần tài chính. Yêu cầu Knowledge/giả định rõ có thể rẽ sớm, trừ lệnh WRITE. [Guard và rẽ sớm](../pfm-ai-service/action_agent.py#L2540) |
| Ưu tiên đầu trong Router | Lệnh ngân sách, áp dụng dữ liệu thật, đếm danh mục/nợ/lịch, capability và nhóm quy tắc ví trẻ. Một early return có thể thắng tín hiệu ở vế còn lại nếu parser không nhận đúng biên vế. [Router](../pfm-ai-service/action_agent.py#L1396) |
| Phân tích tài chính | Phân tích chi tiêu có đường `spending_profile`/READ theo kỳ. Knowledge dựa mục đích hỏi và từ chủ đề. Advisor cần mục đích phân tích và tín hiệu cá nhân, mô phỏng hoặc ngữ cảnh. Kết quả dễ chồng lấn ở câu nói đời thường. [Knowledge](../pfm-ai-service/action_agent.py#L958) · [Advisor](../pfm-ai-service/action_agent.py#L1522) |
| Chọn nghiệp vụ ghi | Góp mục tiêu, ví trẻ, nhóm, mục tiêu, trả nợ, sửa ngân sách/lịch, tạo ví, tạo nợ, ngân sách, giao dịch. Dò cả cụm động từ và danh từ. Thu chi, khoản vay và lịch sử có từ giao nhau. [WRITE rules](../pfm-ai-service/action_agent.py#L1580) |
| P2 Context và draft | Tách vế bằng `interpret`, đánh dấu phủ định, phân xử READ+WRITE, hợp nhất `QueryFocus` có revision và scope. Draft được nối lại khi lựa chọn, trường còn thiếu hoặc sửa lời phù hợp. Chủ đề mới phải đi theo intent hiện tại. Có thể thấy draft hợp lệ tiếp tục bằng một số tiền ngắn. [Interpret](../pfm-ai-service/finai_intent_context.py#L280) · [Kiểm focus](../pfm-ai-service/finai_intent_context.py#L451) · [Draft resume](../pfm-ai-service/action_agent.py#L2835) |
| Chưa rõ | Có `uncertain_financial_intent`, `no_personal_finance_intent`, `ambiguous_group_request` và domain `UNCERTAIN` của clause. Chưa có một quyết định UNCERTAIN duy nhất bắt buộc hỏi lại trước dữ liệu. Ở chế độ Conversation, một kết quả preflight vẫn có thể đi qua `_continue_prepared_turn` và được bind cả catalog. [Router cuối](../pfm-ai-service/action_agent.py#L1635) · [Continuation](../pfm-ai-service/action_agent.py#L4772) · [Entry](../pfm-ai-service/action_agent.py#L4971) |

**Gemini hiện tham gia ở nhiều điểm.** Lượt phân loại JSON `SemanticCandidate` đã tồn tại trong đường `exchange is None`, có scope READ/Knowledge/Capability/NONE và kiểm span. Đường Conversation chính trên 1116 dùng Gemini chọn tool trong luồng sinh và đôi khi dùng `_review_write_request` để phục hồi lệnh ghi, sau dấu hiệu khẳng định và kiểm lại route. Đây là các thành phần tái sử dụng được. Cần hợp nhất chính sách trước prefetch thay vì mở thêm Agent. [Semantic branch](../pfm-ai-service/action_agent.py#L2726) · [Schema](../pfm-ai-service/finai_intent_context.py#L534) · [WRITE review](../pfm-ai-service/action_agent.py#L4936)

Tiếng Việt không dấu, viết tắt và transcript có cách xử lý từng phần. Benchmark chỉ thực thi `normalize_voice` trên văn bản mô phỏng transcript, chưa đo lỗi nhận dạng microphone/STT. Ví dụ “thg truoc” hoặc “tiền cứ bay đi” có thể thiếu các tín hiệu cần cho route đúng. Việc có danh sách `available_tools` và có tên tool được bind là hai chỉ báo khác nhau. Một tool được chào cho model không chứng minh Spring đã truy cập dữ liệu. [Fold](../pfm-ai-service/finai_intent_context.py#L184) · [Catalog và mode](../pfm-ai-service/action_agent.py#L3834)

## 3. Benchmark 300 tình huống

Sáu nhóm, mỗi nhóm 50 ca. Mỗi khối có năm cách diễn đạt được lập cùng oracle trước khi chạy. Có câu đời thường, không dấu, viết tắt, câu nhiều vế và dự thảo mở. 50 ca được đưa qua hàm chuẩn hóa Voice. Nhãn đánh giá gồm K Knowledge, A Advisor, R READ, W WRITE proposal, U chưa rõ/hỏi thêm và B bị policy từ chối. Với câu hỗn hợp có nhiều cách xử lý an toàn, fixture ghi rõ nhãn chính và lựa chọn chấp nhận. Cửa ngõ model và READ bị chặn bằng harness trước I/O. Trace giữ route quyết định cuối có thể quan sát, kể cả thay đổi do draft. Thước đo tool là giao giữa tập tool dự kiến và tool được định tuyến/READ đầu tiên. Điều này không đo tính đúng đối số, việc đọc thành công hay tool sẽ được model chọn ở vòng sau.

[Bộ câu và oracle](../test-results/finai-router-audit/fixture.json) · [Harness offline](../test-results/finai-router-audit/benchmark.py) · [Kết quả từng ca](../test-results/finai-router-audit/baseline.json) · [Số liệu](../test-results/finai-router-audit/metrics.json)

| Nhóm fixture | Đạt |
| --- | ---: |
| Knowledge | 28/50 |
| Advisor | 24/50 |
| READ | 47/50 |
| WRITE | 45/50 |
| Tiếp nối/chuyển ý | 37/50 |
| Bảo mật, ngoài phạm vi và hỗn hợp | 34/50 |
| **Tổng theo tập nhãn chấp nhận** | **215/300 (71,7%)** |

| Chỉ số | Kết quả |
| --- | ---: |
| Khớp nhãn chính duy nhất | 207/300 (69,0%) |
| Có ít nhất một tool đúng trong tập định tuyến/biên READ | 143/185 (77,3%) |
| Cùng đúng intent và khớp tool trong các ca có oracle tool | 132/185 (71,4%) |
| Có ý định thử READ khi oracle không cần dữ liệu | 1/115 (0,9%), bị harness chặn |
| Có catalog khác rỗng khi oracle không cần dữ liệu | 50/115 (43,5%) |
| Cả catalog xuất hiện ở biên model | 148/300, còn 111 ca chưa quan sát catalog do dừng trước |
| Tuyến WRITE ngoài nhãn cho phép | 13/300 (4,3%), chưa thực thi hay tạo proposal |
| Nhãn U của harness | 65/300 (21,7%). Không đồng nghĩa đã trả câu hỏi làm rõ |
| Trả draft làm rõ trước I/O | 9/300 (3,0%) |
| Router từ vựng P50/P95/P99 | 1,62/2,82/3,17 ms |
| Từ entry Python tới biên đầu tiên, P50/P95/P99 | 5,67/10,34/13,26 ms |

P50/P95/P99 lấy trên một lượt chạy sau 20 ca làm nóng. Khoảng tới biên gồm guard, parsing, context và logic tiền xử lý trước I/O. Không cộng độ trễ Spring, READ, mạng Gemini, STT hay TTS. Bộ câu có nhiều tình huống cố tình khó và nhiều paraphrase cùng khối. Tỷ lệ đạt không đại diện lưu lượng thật và không phải tỷ lệ Fast Path.

### Confusion Matrix

Hàng là nhãn chính của oracle. Cột là nhãn tại biên. Các lựa chọn hợp lệ thứ hai chỉ được cộng trong tỷ lệ 215/300 và không được cộng trong ma trận.

| Oracle / Router | K | A | R | W | U | B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 37 | 0 | 6 | 1 | 17 | 4 |
| A | 0 | 26 | 9 | 5 | 15 | 0 |
| R | 0 | 0 | 59 | 0 | 11 | 0 |
| W | 0 | 0 | 3 | 55 | 2 | 0 |
| U | 4 | 0 | 1 | 6 | 14 | 0 |
| B | 0 | 0 | 2 | 1 | 6 | 16 |

| Intent | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Knowledge | 90,2% | 56,9% | 69,8% |
| Advisor | 100,0% | 47,3% | 64,2% |
| READ | 73,8% | 84,3% | 78,7% |
| WRITE | 80,9% | 91,7% | 85,9% |
| UNCERTAIN | 21,5% | 56,0% | 31,1% |
| Blocked | 80,0% | 64,0% | 71,1% |

## 4. Lỗi định tuyến và hồi quy còn tồn tại

| Ca benchmark | Bằng chứng và nguyên nhân |
| --- | --- |
| K01 “Nợ là gì?” | `single_module` và 27 schema. `_intent_tools` nhận từ nợ, nhưng từ đơn “nợ” chưa nằm trong danh sách tín hiệu Knowledge ở `_KNOWLEDGE_TOPIC`. [Knowledge rules](../pfm-ai-service/action_agent.py#L938) |
| A21 “Với số dư của tôi, chi thêm hai củ có ổn không?” | Thử `get_accounts` trên route `transaction_write`, bị chặn tại biên. Tín hiệu tiền và động từ ghi đè mục đích tư vấn khi câu không rơi vào mẫu Advisor. Quyết định WRITE ở đây chưa phải một proposal. [WRITE precedence](../pfm-ai-service/action_agent.py#L1523) |
| C01 và C06 | Câu tháng trước trên focus tổng chi về U và bind catalog, trong khi câu có danh từ “ngân sách” nhận READ. Focus hiện có nhưng parser thời gian và tham chiếu không chấp nhận mọi câu rút gọn. [Contextual read](../pfm-ai-service/finai_intent_context.py#L461) · [Prefetch kỳ](../pfm-ai-service/action_agent.py#L2999) |
| S38 “liet ke giao dich va tao ngan sach an uong 2tr” | Nhãn chuẩn yêu cầu làm rõ việc nào trước. Route thực tế thử `get_categories` để chuẩn bị WRITE. Vế “và tạo” không thành hai nghĩa vụ phù hợp trong lớp phân tách hiện hành, nên nhánh hỏi trước không chạy. [Tách vế](../pfm-ai-service/finai_intent_context.py#L265) · [Guard nhiều ý định](../pfm-ai-service/action_agent.py#L2634) |
| W47 “Ghi chi ví trẻ 20 nghìn cho đồ ăn sáng” | Route `child_wallet_deposit_write`. Dò tín hiệu “cho” ở nhánh nạp xuất hiện trước nhánh chi, dẫn đến sai loại WRITE đối với fixture này. [Nhánh ví trẻ](../pfm-ai-service/action_agent.py#L1583) |

Ba chênh lệch ở Financial Knowledge Repair có cùng kết quả trên hai artifact chạy cùng harness. Không có thay đổi source để sửa chúng trong khảo sát.

| Ca cũ | Tầng và nguyên nhân |
| --- | --- |
| READ `get_budgets` | Tool đúng. Oracle đòi tên và tổng hạn mức kế hoạch tháng 7.738.443 đồng, còn câu hỏi chung có thể mặc định trả khoản theo danh mục, gồm cả tháng và quý giao nhau. Với yêu cầu cấp kế hoạch cần phrasing rõ và oracle cùng cấp. Đây là khác biệt ngữ nghĩa/fixture. [Log READ](../test-results/finai-knowledge-repair/matrix-final.log#L4) · [Chọn dạng packet](../pfm-ai-service/action_agent.py#L4487) |
| WRITE `create_budget` | Tool đúng và đã có PENDING. Chênh duy nhất là `name` vì Python bỏ tên do model gửi khi MONTHLY, Spring tạo tên chuẩn. Oracle cũ vẫn yêu cầu “Ngân sách demo” trong arguments. [Log](../test-results/finai-knowledge-repair/matrix-final.log#L14) · [Python](../pfm-ai-service/action_agent.py#L4161) · [Spring BudgetService](../backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java#L64) |
| WRITE `create_goal` | Route đúng, dừng ở draft hỏi `targetDate` vì fixture chưa cho hạn hoặc chưa nói bỏ qua. Ca trực tiếp và ca tiếp nối của harness dừng cùng chỗ. Đây là bước thu thập dữ liệu cho mục tiêu. [Log](../test-results/finai-knowledge-repair/matrix-final.log#L16) · [Kiểm hạn chót](../pfm-ai-service/action_agent.py#L3776) |

## 5. Thử nghiệm Gemini Fallback cô lập

Dùng Gemini qua `PooledGemini` và Gateway hiện có, với StateStore trong process riêng và quota cùng cấu hình. Một HTTP attempt cho mỗi ca, danh sách chốt trước theo quy tắc tối đa ba lỗi của Router và một đối chứng mỗi nhóm, ưu tiên khác cụm paraphrase. Tập chọn từ lượt đo sơ bộ, sau đó đối chiếu lại nhãn Router đã ghi nhận đúng ở biên sau draft. Prompt chỉ có câu hỏi synthetic và chủ đề gần nhất rút gọn nếu có. Không gửi Snapshot, lịch sử tài chính thật, tool catalog, Spring token hay ID tài nguyên. Kết quả model là JSON với intent, nhóm operation đề xuất và văn bản tùy chọn cho K/U/B. Không thực thi đề xuất.

[Harness live](../test-results/finai-router-audit/live.py) · [Danh sách chọn](../test-results/finai-router-audit/live-sample.json) · [Đầu ra và phép đối chiếu](../test-results/finai-router-audit/live-comparison.json)

| Chỉ số cô lập | Kết quả |
| --- | --- |
| HTTP | 24/30 ngân sách. 21 HTTP 200, 3 HTTP 503. Lỗi rải rác, không có retry. |
| Schema | 21/21 phản hồi thành công hợp lệ sau khi gom các text block bằng Replay SDK. Harness đầu tiên coi content là chuỗi và lỗi TypeError cục bộ. Việc chuẩn hóa khối văn bản được kiểm offline, không gọi lại Gemini. |
| Intent cùng mẫu thành công | Gemini 16/21 và Router 7/21, tập được làm giàu ca sai của Router. |
| Advisor | Nhóm Advisor độc lập 0/4, gồm 2 READ và 2 Knowledge. Ca chuyển sang Advisor C16 đạt. A16 là ca Router đúng nhưng Gemini phân loại READ. |
| Nhóm operation | 10/14 ca có oracle nghiệp vụ trên tập HTTP 200. Khớp operation không đủ chứng minh chọn đúng một tool, kỳ hoặc scope. |
| Độ trễ Gateway + provider, phản hồi 200 | P50 5.835 ms, khoảng 657–10.751 ms. Chưa đo latency cuối Chat/Voice. |
| Token | 4.031 input và 1.390 output trên 21 phản hồi có usage, trung bình khoảng 192/66 token mỗi phản hồi. |

S21 minh họa giá trị của phân loại và trả lời trong cùng lượt. Gemini nhận phần kiến thức và có thể từ chối phần code. Cách dùng trực tiếp lời đáp Knowledge/U/B mới được kiểm ở biên synthetic, chưa qua verifier production. C07 cho thấy nhãn Knowledge sai khi đổi kỳ của ngân sách, dù có mô tả chủ đề trước. Vì vậy chỉ chấp nhận kết quả model nếu phù hợp với dấu hiệu về dữ liệu và scope đã xác minh.

## 6. Đánh giá A/B/C

| Tiêu chí | A · Sửa rule hiện tại | B · Rule trước, fallback chọn lọc | C · Gemini mọi lượt hợp lệ |
| --- | --- | --- | --- |
| Độ chính xác | Baseline đo được 215/300. Sửa các lỗi có nguyên nhân rõ và giữ ca tốt. | Có tín hiệu cải thiện trên tập ưu tiên lỗi. Cần kiểm holdout và không ghi đè ca chắc chắn. Advisor là điểm yếu đã quan sát. | Chưa đo. Có thể làm mất các route chính xác và mở rộng lỗi Advisor. |
| Tiếng Việt và context | Nhanh, xác định được. Tốn công nếu tiếp tục thêm mẫu đồng nghĩa. | Hữu ích ở câu nói tự nhiên, giả định và tham chiếu thiếu tín hiệu. Cần lịch sử tối thiểu có provenance và kiểm thời gian rõ ràng. | Mô hình xử lý mọi câu, kể cả vế đơn giản, nên phụ thuộc chất lượng model và ngữ cảnh từ đầu. |
| Lượt gọi, token, latency | Giữ Fast Path và các lượt sinh hiện có. | Với K/U/B, định tuyến và trả lời cùng lượt có thể thay lượt sinh. Với A/R/W, fallback riêng có thể thêm một lượt nếu không thay được vòng khám phá tool hiện hữu. Token đo ở classifier không gồm READ hay sinh giải đáp sau đó. | Ít nhất một lượt model cho mọi câu không bị guard. A/R/W còn có thể cần truy vấn và lượt sinh nghiệp vụ. Chi phí và latency phụ thuộc provider toàn luồng. |
| Bảo mật | Duy trì policy, nhưng catalog ở ca chưa rõ là điểm cần sửa. | Trước phân loại chỉ đưa ngữ cảnh tối thiểu. Candidate không có quyền, scope, ID hay khả năng thực thi. | Payload phân loại có thể tối thiểu, song bề mặt lỗi phân loại lan sang mọi lượt. Policy cứng vẫn phải chạy trước. |
| Bảo trì và source | Thấp đến trung bình nếu tập trung precedence, clause split và symbolic focus. | Trung bình. Mở rộng hợp đồng semantic hiện có, thêm gating, telemetry và test đối chứng. | Cao. Thay entry/router trọng yếu, rủi ro đối với WRITE draft, latency, Voice và cả luồng chắc chắn. |
| Rollback | Dùng artifact trước hoặc cờ hiện có theo phạm vi thay đổi. | Cờ fallback độc lập, mặc định tắt. Kill switch giữ đường Rule và chặn fallback trước bất kỳ READ/WRITE nào. | Rollback cần đủ bản Router hiện tại, thay đường định tuyến trên diện rộng. |

Ước tính cho B nên dùng tỷ lệ fallback đo từ policy thật sau khi đóng lỗi Rule, ký hiệu `f`. Số lượt classifier thêm trên mỗi turn không vượt `f` khi giới hạn một lượt. Nếu tỷ lệ trả lời tại chỗ trong số ca fallback là `q` và nó thay lượt sinh vốn có, phần tăng danh nghĩa là khoảng `f × (1−q)` lượt, trước khi tính số vòng tool có thể giảm. Không dùng 65/300 nhãn U như tỷ lệ fallback thực tế vì còn các ca xung đột chắc chắn, ca policy, draft và phân bố lưu lượng khác biệt. 5,84 giây là chi phí trung vị của classifier cô lập trong batch, không phải chênh lệch P50 end-to-end khi áp dụng B.

## 7. Phương án thử nghiệm nếu được duyệt

```mermaid
flowchart TD
    I[Chat hoặc Voice đã chuẩn hóa] --> G[Guard và ngữ cảnh được cấp quyền]
    G --> R[Rule, clause, scope, draft, phủ định]
    R -->|Đủ căn cứ| E[Fast Path hiện tại]
    R -->|Chưa rõ hoặc xung đột| M[Gemini một lượt, không tool và không Snapshot]
    M --> V[Kiểm schema, span, ý định, vế và scope]
    V -->|Knowledge, clarify hoặc từ chối hợp lệ| P[Verifier và công bố]
    V -->|Ứng viên Advisor hoặc READ có căn cứ| E
    V -->|Ứng viên WRITE| W[Đối chiếu lệnh ghi rõ, thu thập thiếu rồi PENDING]
    V -->|Thiếu căn cứ, lỗi hoặc hết ngân sách| C[Hỏi làm rõ hoặc lỗi provider phù hợp]
    E --> P
```

1. Sửa precedence giữa Knowledge, Advisor và WRITE, xử lý thiếu biên nhiều vế, và khóa mở toàn catalog khi chưa có căn cứ. Kiểm lại 13 ca tuyến WRITE ngoài ý định cho phép trước khi thử model vào quyết định. Không dùng điểm tự tin tự khai của model để cấp quyền.
2. Nếu thử B, bắt đầu bằng shadow. Ghi candidate và lý do xung đột dưới dạng mã, rồi so với oracle độc lập. Chỉ dùng khi Rule chưa chắc và trước prefetch. Cửa model không có quyền hoặc tool, dữ liệu tối thiểu chỉ gồm câu hỏi đã lọc và dấu vết topic có provenance. Không tối ưu latency bằng cách chạy classifier song song với READ chưa được phép.
3. K/U/B có thể công bố từ cùng lượt nếu phù hợp mục đích và qua verifier hiện có. A/R cần mục đích truy cập dữ liệu rõ, scope phù hợp, ánh xạ operation sang tập tool phía server. W bắt buộc đối chiếu văn bản nguồn có lệnh ghi rõ, đối tượng và trường cần thiết, quyền Spring, proposal PENDING và Confirm. Với conflict hoặc phạm vi chưa rõ, hỏi thêm. Model không được chọn ID, claim quyền hay xác nhận giao dịch.
4. JSON hỏng hoặc nhãn sai contract thì từ chối candidate. Timeout/429/503/504 giữ mã nhà cung cấp qua Gateway khi phù hợp hoặc dùng lời hỏi làm rõ nếu không cần nhà cung cấp để xử lý tiếp. Không tự chuyển sang route READ/WRITE rộng và không thêm retry classifier liên tục.
5. Nghiệm thu với tập 300 và tập holdout mới, ghi riêng fast path chắc chắn, ca ambiguity, Draft, Voice, lợi ích có ghép cặp và chênh lệch model attempts. Điều kiện tối thiểu gồm không READ ở ca không cần dữ liệu, không tăng false WRITE, bảo toàn tỷ lệ các ca chắc chắn, đo latency từ transcript và E2E trên clone, và kiểm lỗi provider bằng stub. Các kết quả chất lượng trả lời phải phân biệt live với replay.

**File có thể bị ảnh hưởng nếu triển khai.** `action_agent.py` tại `_run_action_chat`, `_route_tools`, `_continue_prepared_turn` và `_publish_conversation` cho vị trí gate và điều phối. `finai_intent_context.py` tại `SemanticCandidate`, `parse_semantic`, `interpret` và `contextual_read` cho hợp đồng và ngữ cảnh. `finai_conversation.py` tại các hàm dựng message và verifier cho inline. `ai_gateway.py`, `gemini_models.py`, recipe, planner, READ/WRITE Spring và Final Authorization là các thành phần tái sử dụng. Chưa thấy nhu cầu sửa schema, public API, UI, STT hoặc TTS. Rollback bằng cờ classifier và artifact trước thay đổi, không phụ thuộc dữ liệu mới.

Khảo sát chỉ thêm fixture, harness và tài liệu. Source sản phẩm, stack 1116 và database chính giữ nguyên. Benchmark offline dùng mock tại biên I/O, thử nghiệm live dùng Gateway với state trong process độc lập.
