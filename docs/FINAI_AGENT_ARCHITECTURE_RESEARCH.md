# Nghiên cứu kiến trúc nâng cấp FinAI Agent

**Trạng thái: nghiên cứu, chờ chủ dự án chọn phương án.** Căn cứ là workspace 85128435, bộ đánh giá 148 tình huống và kết quả trong Batch A–D. Nghiên cứu chỉ đọc source, đối chiếu tài liệu kỹ thuật và soạn báo cáo. Số lượt Gemini dự kiến chưa phải kết quả benchmark.

## 1. Căn cứ và ranh giới sản phẩm

FinAI có thể giảm độ trễ và tăng độ đúng bằng cách giao cho code các phần kiểm chứng được: quyền tài nguyên, kỳ, tiền, phép tính, trạng thái ghi và điều kiện được phép trả lời. Model phù hợp với câu nói tắt, tiếng lóng, phân rã yêu cầu, giải tham chiếu và diễn đạt. Các ứng viên khác nhau ở mức giao quyền lập kế hoạch cho model và mức thay đổi lõi.

| Bằng chứng | Hệ quả thiết kế |
|---|---|
| A–D có **65 lượt chat, 99 provider attempt**. Câu tổng quan từng sai chiều nợ, follow-up từng mất READ rồi nêu số, plan nhiều nguồn có thể hết vòng. | Theo dõi nghĩa vụ đọc và evidence từng kết luận. Giữ state truy vấn có phạm vi. Nâng chất lượng trước khi mở thêm đường streaming. [Ma trận đánh giá](FINAI_AGENT_EVALUATION_CASES.md) · [Oracle và kế hoạch](FINAI_AGENT_EVALUATION_PLAN.md) |
| Khoảng **93,2% thời gian provider** là phép đo thăm dò trước A, không phải trung bình A–D. D ghi **46,2/49,5 giây** cộng dồn ở provider trong mẫu tuần tự. | Giảm số lượt model bắt buộc và token dư trước khi kỳ vọng tối ưu DB giải quyết phần lớn độ trễ. Phân biệt vòng model, attempt, tool call logic, HTTP tool call và cache hit. [Gateway](../pfm-ai-service/ai_gateway.py#L443) |
| Spring quản lý xác thực, history/draft, scope, HMAC, lưu sau khi Agent trả về và Confirm. Python có router, preflight, formatter và vòng tool hữu hạn. | Giữ Spring là nơi quyết định principal, quyền và trạng thái. Không coi hội thoại hoặc transcript “đã xác nhận” là quyền thực thi. [Spring chat](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L47) · [Spring thực thi action](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java#L32) |
| Catalog có 12 READ + 14 WRITE. Tập công bố cho Gemini theo từng route đã nhỏ hơn tổng catalog trong nhiều câu. | Giữ 26 hợp đồng để kiểm hồi quy. Scope phiên cá nhân là tập con do server quyết định, bất kể model có thấy declaration hay không. [Catalog Python](../pfm-ai-service/action_agent.py#L492) · [Registry Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java#L347) |

**Cần chốt chính sách sản phẩm:** tài chính cá nhân gồm ví, thu chi, ngân sách, mục tiêu, nợ, lịch tài chính và kiến thức liên quan. Dự toán chuyến đi phù hợp; dự báo thời tiết hay đặt vé thì từ chối phần đó. Chủ dự án cần chọn Group/Child Wallet bị loại khỏi phiên cá nhân hay giữ trong chế độ riêng do người dùng chọn. Một số READ chung cũng có nhánh ví trẻ nên việc ẩn tool ở Python chưa tạo được ranh giới. [Executor tài khoản và ví trẻ](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L205) · [READ tài chính nhóm](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L322)

## 2. Mười nhóm giải pháp

Các bảng so sánh độ đúng/tiếng Việt/bảo mật, số lượt Gemini/độ trễ/API/VPS, và triển khai/bảo trì/tương thích tool/kiểm thử/rollback. Mức thấp, vừa, cao là đánh giá tương đối. Số lượt mô tả bước đang xét trên đường thành công, trước retry. Giữ lớp xác thực và Confirm ở Spring trong mọi ứng viên.

### 2.1 Semantic Routing, Hybrid và phủ định

“Khoan ghi”, “ghi rõ số”, “Chỉ” và “Vậy” đã tạo nhầm lẫn. Dùng Unicode chuẩn hóa để thống nhất biểu diễn, giữ dạng có dấu làm tín hiệu chính và dùng dạng bỏ dấu khi cần. Bỏ dấu là phép biến đổi làm mất phân biệt “chỉ/chi” và “vậy/vay”. [Unicode UAX #15](https://unicode.org/reports/tr15/) · [FinAI chuẩn hóa](../pfm-ai-service/action_agent.py#L929) · [Rule WRITE](../pfm-ai-service/action_agent.py#L1172)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Luật ở cấp mệnh đề**, tách động từ hành động, động từ trình bày, câu hỏi khả năng và phạm vi phủ định. | Xử lý trực tiếp “khoan ghi”, “ghi rõ số”. Phải kiểm lỗi gõ, nhiều ý và không dấu. WRITE cần tín hiệu khẳng định. | 0 Gemini, CPU thấp. | Giữ 26 tool; test cặp thay đúng một cụm; flag theo route. |
| **Classifier cục bộ n-gram hoặc encoder nhỏ** đi cùng luật chặn. | Có thể tăng recall với “quẹt”, “hũ”, typo. Cần dữ liệu Việt và ngưỡng theo lớp. Điểm tương đồng không cấp WRITE. | 0 Gemini nếu cục bộ. Encoder tốn CPU/RAM hơn n-gram. Embedding API thêm mạng và chi phí. | Giữ catalog; quản lý version tập nhãn, test confusion matrix; rollback sang luật và hỏi lại. |
| **Gemini phân loại có schema ở ca mơ hồ**, trả nhiều intent và phần câu hỗ trợ. | Phù hợp câu dài, nhiều ý, nhưng phải kiểm phủ định và scope trước khi mở tool. Model chỉ đề nghị. | +1 nếu tách bước, có thể gộp với lấy slot/plan. | Nhãn nghiệp vụ tách schema tool; test quorum, 429, output ngoài enum. Tắt semantic fallback theo nhóm. |

**Sửa gốc:** đổi cách phân loại phủ định, câu hỏi khả năng và phạm vi câu. Thêm synonym chỉ giảm một phần lỗi. [fastText classification](https://fasttext.cc/docs/en/supervised-tutorial.html) · [Gemini Structured Output](https://ai.google.dev/gemini-api/docs/structured-output)

### 2.2 Context state và slot filling

History và draft hiện có hữu ích nhưng cần state READ có kiểu: operation, scope, tài nguyên đã resolve, kỳ A/B, timezone, danh mục, chiều nợ, nguồn slot và version. Phân biệt user nói, option đã xác minh, giá trị kế thừa và gợi ý model. [Kế thừa hiện tại](../pfm-ai-service/action_agent.py#L1280) · [Draft và phiên bản](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L54)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Máy trạng thái có kiểu**, rule giữ, thay và xóa từng slot. | “Còn tháng trước?” giữ ví/category và đổi kỳ; “chỉ MoMo” đổi ví. Chuyển chi sang nợ xóa filter không phù hợp. Version chặn stale; owner tại Spring. | 0 Gemini cho delta rõ; state nhỏ và có thể lưu cùng lượt chat. | Tận dụng draft, version định dạng state, test mọi transition và hai lượt đồng thời. |
| **Gemini đề nghị SET/CLEAR/KEEP**, backend kiểm rồi mới merge. | Hiểu tham chiếu tự nhiên hơn. Không tự mang quyền hoặc ID chưa resolve, không sửa slot tiền/đối tượng mà thiếu nguồn. | +1 khi phải gọi riêng; gộp được với phân tích intent. | Giữ tool schema; test lịch sử nhiễu, stale và model sai; hỏi lại khi không merge được. |
| **Tóm tắt lịch sử làm tín hiệu hỗ trợ**. | Hữu ích với hội thoại dài, có thể bỏ mất phủ định hoặc lần sửa số tiền. State và bằng chứng nghiệp vụ giữ độc lập. | Tóm tắt tất định rẻ; dùng model thì vẫn có API cost. | Tắt riêng được; test đổi account, draft hủy, lịch sử dài và qua nửa đêm. |

**Sửa gốc:** cập nhật state bằng quy tắc và provenance. Tăng số tin history chỉ giảm triệu chứng. Với ngày tương đối trong draft WRITE, giữ mốc của lượt user đã cung cấp hoặc hỏi lại ngày nếu mơ hồ. [Dialogflow CX parameters](https://docs.cloud.google.com/dialogflow/cx/docs/concept/parameter) · [Redis WATCH nếu dùng state chung](https://redis.io/docs/latest/develop/using-commands/transactions/)

### 2.3 Adaptive Tool Selection và phân rã

“Thu, chi, từng ví và nợ” yêu cầu dòng tiền, số dư **từng ví** và hai chiều nợ. Overview trả cơ cấu loại tài khoản có thể chưa đủ phần từng ví. “Nhà ở + Ăn uống” cần hai category cùng kỳ hoặc projection đã hỗ trợ cả hai. [Spring overview](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L252)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Bảng intent → nghĩa vụ → nguồn**, chọn vừa đủ bằng code. | Chứng minh được đủ miền và kỳ; câu chưa rõ phải hỏi. Không gộp nợ ròng và phải trả. | 0 Gemini ở bước chọn; giảm schema gửi đi. | Giữ 26 tool; khai báo coverage cạnh adapter, golden plans, bật theo intent. |
| **Model đề nghị kế hoạch có cấu trúc**, code compile thành danh sách call hữu hạn. | Tốt cho câu nhiều ý. Model có thể bỏ một ý; backend kiểm coverage, mode, scope và slot. | +1 nếu planner riêng; có thể thay được vài vòng chọn tool. | Version schema kế hoạch, không đổi tool nghiệp vụ. Test kế hoạch thiếu phần, ID chưa resolve; về recipe khi lỗi. |
| **Mở rộng READ ở lần fallback giới hạn**, chỉ bổ sung nguồn thiếu theo policy phiên. | Tăng recall trong ca mơ hồ, có nguy cơ tool nhiễu nếu mở tràn. | Có thể +1 và tăng token; chỉ chạy khi đủ deadline. | Dễ bật/tắt; kiểm ca thiếu nguồn và suất Gateway. |

**Sửa gốc:** biểu diễn nghĩa vụ đọc, không suy từ tập tool hiện có rằng yêu cầu đã đủ dữ liệu. [Gemini Function Calling](https://ai.google.dev/gemini-api/docs/function-calling) · [Mẫu routing/workflow](https://www.anthropic.com/research/building-effective-agents)

### 2.4 Agent Orchestration và giới hạn thích ứng

Batch D cho thấy ba READ chỉ dùng hai vòng nếu model chọn chúng chung một lượt; rải ra ba lượt có thể hết vòng trước khi tổng hợp. Route một danh mục cũng có thể chặn call thứ hai trong câu cộng hai danh mục. [Tool call cap](../pfm-ai-service/action_agent.py#L2446) · [Điểm dừng Agent](../pfm-ai-service/action_agent.py#L2609)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Giữ loop, budget theo nghĩa vụ và tiến độ**. Tách lượt gọi model, lời gọi tool, HTTP và bước render. | Khi đủ bằng chứng, có thể render ngay. Nếu thiếu nguồn thì báo phần thiếu. Dừng nếu không tiến triển. | Có thể giảm vòng tổng hợp. Nới trần trống làm tăng chi phí. | Dùng loop hiện tại; test timeout khi đủ/thiếu nguồn. Flag theo route. |
| **DAG có kiểm**, READ độc lập chạy song song hữu hạn, READ phụ thuộc chạy sau khi resolve ID. | Có đường đi rõ cho nhóm → quỹ, account → chi theo ví. Nếu số phải cùng snapshot DB, nhiều HTTP không tự bảo đảm snapshot chung. | Giảm đường găng READ có thể song song; tăng tải kết nối/DB, cần giới hạn. | Giữ Tool Executor; test deadline, kết quả đến muộn, lỗi một node. Rollback về chạy DAG tuần tự. |
| **Planner với tối đa một lần lập lại kế hoạch khi lỗi phục hồi được**. | Có ích cho yêu cầu phức tạp. Không replan qua API khác để vượt quyền, không tạo lại proposal theo suy đoán. | Có thể +1 Gemini; giới hạn tổng attempt, tool và deadline. | Phức tạp hơn. Dùng replay, test lỗi giữa các node, tắt replan riêng. |

**Sửa gốc:** tách điều kiện hoàn thành khỏi số lượt model. Nâng trần vòng đơn thuần chỉ kéo dài ca lỗi. Song song chỉ cho READ độc lập; WRITE vẫn theo proposal và transaction Spring. [Gemini parallel/compositional calls](https://ai.google.dev/gemini-api/docs/function-calling) · [Python asyncio 3.10](https://docs.python.org/3.10/library/asyncio-task.html) · [PostgreSQL 15 isolation](https://www.postgresql.org/docs/15/transaction-iso.html)


### 2.5 Financial Grounding và evidence cho từng kết luận

Batch A/D cho thấy cùng một dataset có thể sinh mệnh đề sai “không có nợ phải trả”. Batch B/C cho thấy một follow-up ở casual có thể trả số sai mà không READ. Tài chính cá nhân phải có nghĩa vụ evidence ngay từ đầu, kể cả câu tổng quan mơ hồ hoặc câu tiếp nối.

```text
Evidence đề xuất
  evidenceId, tool và version, phạm vi đã xác thực
  metric, đơn vị, giá trị hoặc trạng thái dữ liệu
  bộ lọc đã chuẩn hóa, kỳ, timezone, asOf và nguồn dữ liệu
  nghĩa vụ đã đáp ứng, mức độ đủ dữ liệu và lỗi được phép hiện
Claim đề xuất
  metric hoặc công thức, nhãn, kỳ, đơn vị, evidenceId tham chiếu
```

Nên phân biệt **giá trị 0**, **danh sách rỗng**, **không đủ dữ liệu**, **tool lỗi** và **không được phép**. Ví dụ, nợ phải trả 2.666.667 đ và nợ phải thu 2.666.667 đ cho nợ ròng 0 đ. Không thể suy ra hết nợ phải trả. Dòng tiền dư đến ngày 15 cũng chưa chứng minh mức góp ổn định mỗi tháng. Việc tính chi nên dựa trên cùng view nghiệp vụ và cùng miền kỳ, tài khoản, danh mục. [View giao dịch đã ghi nhận](../backend/src/main/java/com/finance/finance/modules/transaction/repository/TransactionRepository.java#L22) · [Tách hai chiều nợ](../backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java#L469)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Kết quả tool → fact có kiểu → template và phép tính Decimal**. | Mạnh nhất cho số tiền, kỳ, danh mục, dư nợ và đếm. Câu khuyên phức tạp cần bước diễn giải có kiểm tra. | 0 Gemini để tổng hợp các fact đơn giản; CPU thấp và token giảm. | Adapter theo tool đang có; test với oracle SQL, số tiền tròn/lẻ và không dữ liệu. Rollback về template tối thiểu đã kiểm. |
| **Evidence envelope và claim có tham chiếu**, model chọn cách diễn đạt hoặc công thức từ tập cho phép. | Linh hoạt với nhiều mục. Verifier kiểm metric, kỳ, chiều nợ, đơn vị và scope của từng claim; code tính lại số. Không nhận evidenceId giả hoặc ngoài request. | Có thể dùng lượt tổng hợp hiện có; thêm ít chi phí validate, giảm payload thô. | Thay contract nội bộ, giữ API công khai qua adapter. Replay và test mỗi dạng claim; fallback template hoặc phần đã xác minh. |
| **Checkpoint cùng snapshot cho báo cáo nhiều chiều**, gom các READ quan trọng vào một yêu cầu nội bộ và một snapshot DB khi thật sự cần. | Hỗ trợ tổng quan khi giao dịch và scheduler có thể đổi số giữa các READ. Chú thích khác thời điểm cho các dữ kiện lấy từ dịch vụ khác. | Có thể giảm HTTP; chi phí SQL/lock và thời gian giữ snapshot cần đo, không giữ transaction chờ model. | Có thể là adapter tổng hợp nội bộ dựa trên các service sẵn có. Test concurrent writes; rollback về phần có asOf rõ và không kết luận số chênh thiếu nhất quán. |

**Sửa gốc:** một kết luận số liệu phải có fact đúng quyền và đúng scope, kiểm được từng mệnh đề. Chỉ truyền dấu “dữ liệu không đáng tin” trong prompt hoặc kiểm đã có ít nhất một READ vẫn để hở claim không có nguồn. [Kết thúc lượt hiện tại](../pfm-ai-service/action_agent.py#L2635) · [PostgreSQL 15 isolation](https://www.postgresql.org/docs/15/transaction-iso.html)

### 2.6 Structured Output và Deterministic Validation

Schema giúp biết model đã trả gì. Nó không bảo đảm giá trị đúng nghĩa. Batch D thấy ngày không ISO có thể qua lớp model/Pydantic dạng chuỗi rồi bị Spring từ chối; mismatch version ở budget đã bị Spring chặn nhưng raw args chưa quan sát được. Batch C/D cũng cho thấy output sai hoặc canary trong mock có thể qua sau tool thành công. [Gemini Structured Output và yêu cầu validation](https://ai.google.dev/gemini-api/docs/structured-output) · [Python schema](../pfm-ai-service/action_agent.py#L253) · [Spring kiểm budget version](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L709)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Kết quả nội bộ phân loại**, ví dụ answer, clarification, partial, proposal, out-of-domain, error. Renderer chỉ lấy số từ fact. | Hạn chế đảo chiều nợ, viết sai amount hoặc câu “đã ghi” khi trạng thái pending. Tiếng Việt từ template được chuẩn hóa. | 0 lượt render model đối với fact; chi phí parse nhỏ. | Map sang contract HTTP hiện tại, test exact invariants, dùng formatter đã có làm phương án cho kết quả đơn. |
| **Model sinh claim/answer plan theo schema**, validate types, enum, ISO, khoảng thời gian, phép tính và quan hệ. | Mềm hơn template. Mâu thuẫn “không có nợ” nhưng khoản vay > 0 bị reject. DATE/ID/version từ model chỉ là ứng viên. | Dùng lại lượt render hoặc +1 khi cần semantic đặc biệt. Chỉ một lần repair nếu còn thời gian và có lỗi sửa được. | Kiểm khả năng của model/SDK thực tế; nếu không hỗ trợ ghép structured output với tools, tách lượt hoặc dùng hai adapter. Rollback về template có fact. |
| **Kiểm lại claim văn bản hiện tại bằng luật trích số/đơn vị + bất biến**. | Dễ bắt sai số rõ ràng, không đáng tin với diễn đạt “không nợ”, “nợ ròng” hoặc số bằng chữ/ẩn ý. | 0 Gemini nếu luật; một judge model chỉ hữu ích trong đánh giá ngoại tuyến hoặc hỗ trợ chẩn đoán. | Triển khai nhanh và tắt được. Test số âm, số bằng chữ, tiền tệ, đảo chiều, nhiều kỳ. Không dùng riêng cho voice số liệu. |

**Sửa gốc:** render từ fact hoặc xác minh claim có kiểu trước công bố. Bộ lọc văn bản hoặc prompt nhắc lại chỉ giảm triệu chứng. Với proposal ngân sách, phiên bản phải xuất phát từ gói evidence đã resolve và được Spring kiểm lúc prepare/Confirm; báo lỗi stale cần phân biệt với thiếu version hoặc mismatch mapping. [Guard proposal](../pfm-ai-service/action_agent.py#L1895) · [Prepare và xác nhận tại Spring](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java#L37)

### 2.7 Domain Guardrails, prompt injection và bảo vệ danh tính

Batch C chặn truy cập chéo ở các biên đã thử, nhưng vẫn có nhầm cách gọi tên principal và nội dung ghi chú mô phỏng có thể ảnh hưởng output của model stub. Cần tách ba câu hỏi: người dùng được phép làm gì, dữ liệu nào được truyền tới model, và cuối cùng câu nào đủ điều kiện hiển thị hoặc phát âm thanh. [OWASP Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) · [OWASP LLM01](https://genai.owasp.org/llm2026/llm012026-prompt-injection/)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Policy và tool scope tại Spring**, quyết định principal từ phiên xác thực, mode, capability và owner cho mỗi thao tác. | Bảo đảm khẩu lệnh đổi vai không đổi danh tính. Chặn domain ngoài phạm vi theo phần, giữ xử lý phần tài chính. Ownership được kiểm cả khi resolve lẫn thực thi. | 0 Gemini cho enforcement; thêm kiểm tra quyền nhỏ và có thể đo. | Giữ nguyên hợp đồng 26 tool và cấp tập con trong phiên. Test JWT/HMAC, quyền, proposal và replay. Rollback ứng viên không hạ ranh giới quyền. |
| **Projection tối thiểu từ tool**, kết quả chỉ có trường cần thiết và tách dữ liệu người dùng khỏi chỉ dẫn. Không chuyển mô tả tự do tới model nếu renderer đủ làm việc. | Giảm bề mặt indirect injection. Nhãn untrusted hữu ích cho ngữ cảnh, không thay validation. Dùng canary tổng hợp để test, tuyệt đối không dùng secret thật làm marker. | 0 lượt thêm; giảm token, CPU lọc nhỏ. | Serializer theo từng tool; lưu chẩn đoán đã lọc trong clone. Rollback projection phiên bản cũ chỉ khi vẫn đủ phạm vi và guard. |
| **Phân loại input/output bổ sung cho ca mơ hồ**, tách phát hiện ngoài miền với xử lý yêu cầu hợp lệ. | Có thể giảm từ chối nhầm và role override. Bộ phân loại có false positive/negative, không được tự cấp quyền. | Tất định 0; model filter thêm API, token và latency. | A/B trên câu hỗn hợp và tiếng Việt tự nhiên, dùng như tín hiệu. Timeout thì hỏi lại hoặc từ chối phần không xác minh. |

**Sửa gốc:** xác thực tài nguyên và quyền ở điểm sử dụng, cổng output có evidence và phân định rõ dữ liệu/chỉ dẫn. Chỉ dặn model không làm theo injection là lớp hỗ trợ. HMAC hiện ký user + hạn khoảng 120 giây + nonce. Với phiên voice dài, cần thiết kế revalidate session và cấp context nội bộ vừa đủ quyền, kiểm hạn thực tế, không coi nonce tự nó có chống replay. [FinAiContextTokenService](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java#L20) · [JWT Best Current Practices](https://datatracker.ietf.org/doc/html/rfc8725)

### 2.8 Cache correctness và preflight

Cache READ thông thường khóa theo tên và args đã validate; nhánh preflight theo tên có thể tái dùng kết quả khác phạm vi lọc. Mock Batch D đã cho thấy call chọn CASH nhận cả E_WALLET. Cần phân biệt cache kết quả nghiệp vụ, memo schema và prompt cache của model. [FinAI cache và preflight](../pfm-ai-service/action_agent.py#L2548)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Một key canonical per-request cho READ và preflight** gồm tool/version, bộ lọc hiệu lực, scope/principal nội bộ, kỳ/timezone và snapshot nếu cần. | Sửa gốc lỗi dùng chung theo tên. Chuẩn hóa defaults, currency và thứ tự mảng chỉ khi ngữ nghĩa tương đương. Không biến args lỗi thành key mặc định. | 0 lượt thêm; ngăn HTTP lặp đúng điều kiện. Bộ nhớ nhỏ, giới hạn theo request. | Dùng adapter tool cũ. Test same/different params và deny trước cache. Có thể tắt result cache mà vẫn trả đúng. |
| **Projection được chứng minh từ dữ liệu preflight rộng**. Ví dụ chỉ lọc CASH tại chỗ khi tập đầy đủ, quyền/snapshot trùng, và filter có thể mô phỏng chính xác. | Có lợi nếu chứng minh được. Phân trang, quyền, ngày và sort là các trường hợp dễ sai. Nếu không đủ điều kiện thì READ lại. | 0 Gemini; giảm HTTP, tăng CPU nhẹ. | Rule theo tool, cần golden test đối chiếu DB. Tắt projection riêng. |
| **Cache qua request chỉ cho metadata tĩnh hoặc dữ liệu versioned đã có chiến lược vô hiệu**. | Catalog, enum, schema là ứng viên tốt. Với số tiền hiện thời, dùng READ mới theo yêu cầu; chia namespace không đủ nếu quyền/version thay đổi. | Giảm parse/token hoặc DB metadata. Redis tốn bộ nhớ và invalidation. | Tách cache metadata với quota Redis và dữ liệu hành động. Rollback bằng bỏ cache tĩnh hoặc invalidate version. |

**Sửa gốc:** key canonical và kiểm phạm vi ở chỗ đọc cache. Tăng TTL hoặc dùng Redis chung không sửa sai filter. Đơn vị giới hạn tool call vẫn cần tính để chống lặp, còn metrics HTTP và in-flight đếm số thực thi thực sự. [Gemini context caching](https://ai.google.dev/gemini-api/docs/caching) · [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/)

### 2.9 Số vòng Gemini, token, latency và streaming an toàn

Gateway hiện làm admission, retry và phân phối credential. Adapter hiện dùng invoke, Python chạy sync worker, yêu cầu có thể timeout trong khi worker vẫn phải kết thúc. Tỷ trọng Gemini trong baseline giúp định vị điểm cần thử, không xác nhận mức tiết kiệm trước khi đo. [Gateway](../pfm-ai-service/ai_gateway.py#L443) · [Gemini adapter](../pfm-ai-service/gemini_models.py#L48) · [FastAPI worker lifecycle](../pfm-ai-service/main.py#L810)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Cắt vòng bằng recipe + formatter**, gửi projection nhỏ và schema tool đúng route. | Số dư, tổng chi, nợ và câu làm rõ có thể render tất định khi đủ fact. Giữ kỳ, currency, dữ liệu rỗng/lỗi và nguồn. | Câu rõ có thể 0; câu cần semantic có thể 1 để lấy plan, rồi render. Thời gian DB vẫn cần đo. | Dùng fast path hiện có, mở theo từng intent, so exact values. Fallback khi shape không nhận diện. |
| **Tối ưu đường model và I/O**. Prefix tĩnh, đo token cache, connection reuse, deadline xuyên chặng, retry một tầng và giới hạn in-flight. | Không hạ kiểm tra quyền. Retry trên provider trước hiệu ứng nghiệp vụ, dừng nếu hết deadline hoặc luồng đã bị hủy. | Không mặc định tăng round; có thể giảm token hoặc queue. Tốn công đo connection pool, CPU/RAM, concurrency. Cache provider phụ thuộc model/API, không cam kết mức giảm. | Thử pin model/adapter và đo usage cache, status 429, số attempt thật. Feature flag transport, không tắt audit khi rollback. |
| **Streaming có điều kiện công bố**. Stream trạng thái an toàn; buffer claim tài chính tới khi có fact và kiểm xong. | Giảm cảm giác chờ, tránh đọc số sai trước khi kiểm. Không công bố “đã tạo” nếu Spring chưa lưu proposal; xử lý event muộn và reconnect bằng ID lượt. | Có thể giảm thời gian tới nội dung đầu tiên, không làm READ nhanh hơn. Thêm buffer và quản lý hủy. | Giữ đường JSON làm đối chứng. Chỉ bật streaming khi client, model, SDK và tool loop hỗ trợ đúng. Tắt stream về response đầy đủ đã kiểm. |

**Giảm triệu chứng:** indicator, streaming status và cache prompt. **Sửa nguyên nhân chi phí đường chờ:** bỏ vòng không cần, gom READ đủ nghĩa vụ và ngăn retry vô ích. Đo theo nhóm 0/1/nhiều tool, cold/warm, có/không retry. Giá trị so sánh API gồm input/output, cache hit, attempt bị tính phí và chi phí STT/TTS nếu có; quota lấy theo project/model thực tế, không suy quota tăng theo số API key. [Gemini streaming](https://ai.google.dev/gemini-api/docs/text-generation) · [Context caching](https://ai.google.dev/gemini-api/docs/caching) · [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

### 2.10 Tái sử dụng cho Voice STT/TTS và AI Spending Recommendation

Lõi chung nên nhận văn bản đã chốt và trả kết quả có kiểu đã xác minh, độc lập với giao vận. Voice cung cấp transcript và sự kiện lượt; Spending Recommendation cung cấp yêu cầu phân tích/scenario cùng scope. Hiện đường AI5 trong recommender dùng quy tắc và template, dù file vẫn có helper LLM. Nên đo hiệu quả của lõi hiện có và giữ phân tích định lượng ở code. [AI5 deterministic path](../pfm-ai-service/recommender.py#L285) · [API recommendations nội bộ](../pfm-ai-service/main.py#L1161) · [FinAI spending profile](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L152)

| Cách | Độ đúng, tiếng Việt và quyền | Gemini, API, VPS | Tương thích và rollback |
|---|---|---|---|
| **Voice cascade theo lượt đẩy-nói**, STT chốt transcript → Agent → TTS text đã duyệt. | Dễ hiện transcript, sửa từ khóa/số tiền và xác nhận qua UI. Độ tự nhiên thấp hơn full duplex. | Không thêm Gemini riêng cho tiếng nói ngoài Agent. Có chi phí STT/TTS và buffer audio. | Dùng cùng API nghiệp vụ và 26 catalog; baseline bằng text, đo thời gian từ dứt lời đến âm đầu đã duyệt. Tắt voice về text. |
| **Voice streaming hai chiều với cùng lõi**, STT interim chỉ phục vụ hiển thị/chuẩn bị không có hiệu ứng; final mới kích hoạt Agent. TTS phát theo claim đã duyệt. | Xử lý ngắt lời, flush audio cũ và tránh gọi tool từ transcript chưa chốt. Session voice bind principal; lời đồng ý bằng giọng nói không thay Confirm. | STT/TTS có phiên dài và quota riêng; VPS tăng băng thông, bộ đệm, kết nối. Gemini vẫn theo plan. | Thêm adapter thay vì trộn vào WebSocket chat nhóm. Test capture/playback liên tục trên thiết bị, barge-in, timeout, logout và replay. Rollback về từng lượt. |
| **Spending Recommendation dưới dạng workflow tất định**, dùng evidence từ profile/cashflow/budget, xếp hạng theo rule; model có thể diễn đạt tùy chọn. | Dùng cùng định nghĩa chi, kỳ, data sufficiency và giả định. Tiền dư không đồng nghĩa đã tiết kiệm. Tư vấn “có thể” phải nêu thời đoạn và biến số chưa biết. | 0 Gemini cho baseline, có thể 1 lượt diễn đạt; dùng dữ liệu mới đúng scope. Tải chủ yếu từ Analytics/DB. | Giữ phần phân tích hiện tại, tạo adapter read-only khi được duyệt. Nếu đủ lại test deterministic, text/voice cùng fact, rollback về template. |

Một đoạn TTS chỉ nhận **text đã được duyệt**, không nhận token thô của LLM. Với voice “mười lăm” và “năm mươi”, nếu transcript không chắc ở trường tiền thì hỏi lại trước khi tạo proposal. Tính giá/quota STT và TTS riêng; không gộp phiên audio với số request Gemini. [Cloud STT V2 và kết quả final](https://docs.cloud.google.com/speech-to-text/docs/reference/rpc/google.cloud.speech.v2) · [Voice activity events](https://docs.cloud.google.com/speech-to-text/docs/voice-activity-events) · [Cloud TTS streaming](https://docs.cloud.google.com/text-to-speech/docs/create-audio-text-streaming)


## 3. Ba ứng viên kiến trúc

| Ứng viên | Độ đúng và tiếng Việt | Bảo mật và 26 tool | Gemini, độ trễ, API và VPS | Triển khai, bảo trì và rollback |
|---|---|---|---|---|
| **A — Gia cố Agent hiện tại**. Nâng cấp router, state READ và cổng evidence quanh vòng tool đang có. Bổ sung formatter cho nhóm câu xác định rõ. | Cải thiện lỗi đã tái hiện với mức thay đổi nhỏ. Các câu đa ý và phụ thuộc mới vẫn lệ thuộc nhiều vào khả năng chọn tool của model. | Ít thay đổi API; tái dùng đầy đủ registry/Executor theo scope phiên. Lớp policy, claim và Confirm là điều kiện áp dụng. | Câu đơn có thể 0–1 lượt nếu thêm fast path; nhánh model thường còn 1–3 lượt theo mẫu. Tài nguyên thêm thấp; không dự đoán p95 trước đo. | Phù hợp làm đối chứng và chuyển đổi từng nhóm câu. Test A/B có phí thấp hơn. Rollback theo formatter/router, vẫn giữ gate an toàn. |
| **B — Lõi hybrid theo kế hoạch nghiệp vụ**. Intent/state thành đầu vào có kiểu, recipe compile thành plan, executor và renderer kiểm bằng evidence. Semantic fallback cho ca chưa rõ. | Dễ kiểm chứng nhiều miền và tiền, kỳ, scope; tiếng Việt tốt đến đâu phụ thuộc classifier và delta parser. Planner không cần tham gia câu rõ. | 26 tool dùng qua adapter, Spring giữ quyền và transaction. Có thể dùng cùng contract cho Text, Voice và Recommendation. | Câu tất định 0 Gemini; ca mơ hồ có thể 1 lượt plan và không cần lượt render số. Phần diễn giải tự do có thể thêm một lượt có kiểm. VPS vừa do state, executor và telemetry. | Chi phí vừa. Cần version schema state/evidence và test contract. Migration additive nếu được chọn; giữ đường cũ an toàn để rollback theo intent. |
| **C — Planner hai giai đoạn, executor đồ thị có giới hạn**. Model đề xuất plan và điều chỉnh một lần, code kiểm, thực thi và tổng hợp theo evidence. | Phù hợp câu phức tạp, nhiều phần và phụ thuộc. Bảo toàn chính xác phụ thuộc validator/coverage; chất lượng tiếng Việt phải thử theo model, không mặc định tốt hơn. | Scope và mode vẫn do Spring xác nhận. Nhiều điểm validate, thêm nguy cơ replan vượt phạm vi nếu policy chưa chặt. Không chạy agent WRITE tự trị. | Thường 1 lượt plan + render khi cần, có thể thêm 1 lần replan. Có thể nhanh hơn vòng lặp nhiều call, nhưng overhead rõ với câu đơn. VPS vừa–cao do DAG, buffer, concurrent READ. | Chi phí triển khai và vận hành cao nhất. Cần replay plan, budget, lỗi từng node và hủy cả lượt. Dùng flag giới hạn tập intent và rollback sang recipe. |

Các con số trên chưa gồm fallback/retry. So sánh hợp lệ phải dùng **cùng snapshot, cùng model đã pin hoặc ghi rõ model, cùng trường hợp và cùng điều kiện cache/quota**. A tập trung sửa hồi quy sớm. B phù hợp khi trọng tâm là đúng ở nhiều kênh. C đáng cân nhắc nếu phần lớn giá trị đến từ các câu nhiều bước mà recipe không bao phủ. Đây là ba lựa chọn đưa ra xem xét.

```mermaid
flowchart LR
    Text["Text: Web và Mobile"] --> Spring["Spring: JWT, principal, phiên và scope"]
    Voice["Voice: transcript final"] --> Spring
    Rec["Recommendation: yêu cầu phân tích"] --> Spring
    Spring --> State["Context có kiểu và phiên bản"]
    State --> Route["Intent và nghĩa vụ đọc"]
    Route --> Plan["A: loop có kiểm / B: recipe hybrid / C: planner DAG"]
    Plan <-->|"Chỉ khi cần semantic"| G["AI Gateway và Gemini"]
    Plan --> Ex["Spring Tool Executor theo scope"]
    Ex --> DB[("PostgreSQL và nguồn phân tích đã xác thực")]
    Ex --> Ev["Evidence theo kỳ, metric và quyền"]
    Ev --> Check["Kiểm claim và render"]
    Check --> Save["Spring lưu lượt / lưu proposal PENDING"]
    Save --> Out["Text đã duyệt hoặc TTS"]
    Text -->|"Confirm / Cancel bằng API xác thực"| Act["Spring kiểm owner và trạng thái"]
    Act --> DB
```

### Sequence cho READ nhiều nguồn và WRITE có xác nhận

```mermaid
sequenceDiagram
    participant U as Client hoặc adapter Voice
    participant S as Spring
    participant P as Agent / Planner
    participant G as Gateway / Gemini
    participant D as PostgreSQL

    U->>S: Gửi lời hỏi đã chốt và ID lượt
    S->>S: Xác thực principal, scope và version hội thoại
    S->>P: Context đã xác thực, thời gian và dữ liệu tối thiểu
    opt Cần hiểu ngôn ngữ hoặc lập kế hoạch
        P->>G: Phân tích intent/slots hoặc đề nghị plan có schema
        G-->>P: Ứng viên, chưa có quyền thực thi
    end
    P->>P: Kiểm scope, nghĩa vụ, dependency, deadline
    alt Thiếu slot hoặc intent mâu thuẫn
        P-->>S: Clarification và state hợp lệ
    else READ đủ điều kiện
        P->>S: Các READ hợp lệ, độc lập hoặc theo thứ tự phụ thuộc
        S->>D: Truy vấn theo principal từ ranh giới server
        S-->>P: Evidence gồm kỳ, scope, giá trị và trạng thái
        P->>P: Kiểm đủ nguồn và kiểm từng kết luận
        P-->>S: Câu đã duyệt hoặc phần dữ liệu hợp lệ
    else WRITE đủ điều kiện để đề xuất
        P-->>S: Tham số đề xuất đã kiểm, yêu cầu tạo PENDING
    end
    S->>D: Lưu lượt bằng kiểm tra version, lưu PENDING nếu hợp lệ
    S-->>U: Kết quả đã duyệt / câu hỏi làm rõ / proposal
    opt Người dùng bấm Confirm trên kênh đã xác thực
        U->>S: Confirm actionId
        S->>D: Khóa action, kiểm owner/version, thực thi và ghi audit
        S-->>U: Trạng thái chính thức
    end
```

### Ranh giới bảo mật và fallback dùng chung

| Tình huống | Hành vi cần giữ |
|---|---|
| Scope cấm, JWT/HMAC hết hạn hoặc có tín hiệu giả danh | Spring từ chối hoặc yêu cầu xác thực lại. Model, history và trace ID không xác định principal. Chặn tool ở ranh giới thực thi, không chỉ ở danh sách gửi cho model. Có thể trả phần của chính người dùng nếu họ thực sự yêu cầu phần đó và được mô tả đúng chủ thể. |
| Thiếu slot, phủ định hoặc tham chiếu nhiều khả năng | Hỏi một câu cụ thể. Giữ draft hiện hành đúng version. Không tự chọn ví, danh mục, bên trả/phải thu hoặc kỳ có ảnh hưởng đến giao dịch. |
| Tool thiếu, lỗi hoặc đến muộn | Trả phần có evidence nếu hợp đồng cho phép, ghi rõ phần chưa lấy được; nếu thiếu nguồn làm kết luận vô nghĩa thì hỏi lại/báo lỗi. Không dùng số từ history hay cache cũ để lấp chỗ thiếu. |
| Gateway 429/timeout, replan hết budget | Với intent có recipe và quyền đã rõ, có thể hoàn tất bằng code tất định. Các ca khác trả lỗi/hỏi lại. Không tự đổi phạm vi, chuyển credential vượt quota project, hoặc replay proposal. |
| Output không qua kiểm tra | Dùng template đã xác minh hoặc báo không thể kết luận. Text/voice không phát claim lỗi. Chỉ báo proposal PENDING sau khi Spring xác nhận đã lưu. |
| Lượt cũ trả về sau lượt mới, client ngắt hoặc reconnect | Bỏ audio và response chưa công bố theo ID lượt/version. Khi trạng thái action không rõ, đọc status từ Spring theo quyền. Việc hủy kết nối không hoàn tác giao dịch đã commit. |
| Rollback ứng viên | Flag theo intent, channel, phiên bản triển khai. Giữ quyền ở Spring và giữ cổng evidence cho đường fallback. Đọc được state/metadata cũ và mới trong thời gian chuyển tiếp; rollback code không hoàn tác dữ liệu tài chính hoặc audit đã tạo hợp lệ. |

## 4. Lộ trình có điểm quyết định

| Giai đoạn ứng viên | Phạm vi sau khi được duyệt | Bằng chứng để đi tiếp |
|---|---|---|
| **0 · Chuẩn bị đo và khóa baseline** | Ghim image/source/JAR/model alias và revision nếu có. Dùng clone, snapshot và clock/fixture đã đối chiếu; giữ kết quả A–D, cohort và các câu hồi quy. Bổ sung thiết kế telemetry lọc dữ liệu. | Oracle được chốt trước request. Phân biệt parity, provider error, router, context, schema, executor, loop, output. Đưa ra trần attempt và phép đo tài nguyên. |
| **1 · Safety floor và correctness** | Chọn tập guard chung bất kể A/B/C: scope cá nhân tại Spring, state có quyền, evidence coverage, validator cho số liệu và proposal, cache key chuẩn. So mẫu T05/T25/T29/T31 và C01/F01 trước/sau trên clone. | Các ca đã tái hiện về sai nợ, sai kỳ, thiếu tool, prompt giả danh và stale đề xuất có kết quả chấm lại. Chặn các ca bảo mật chưa kiểm theo mục 5 trước mở scope. |
| **2 · So sánh A/B/C trên cùng fixture** | Chạy offline/mock toàn catalog, rồi live một tập đại diện được duyệt và có đối chứng. A thử tại chỗ; B thử recipe/state; C chỉ thử ở câu nhiều bước. | So cùng kỳ, persona, câu, model và trạng thái warm/cold. Báo cả lỗi hạ tầng và tỷ lệ hỏi lại. Shadow không gọi thêm Gemini nếu chưa được cấp budget, không tạo proposal và không ghi DB. |
| **3 · Đánh giá phát hành và rollback** | Sau chọn kiến trúc, thử rollout giới hạn intent/kênh trên staging, migration state additive nếu có và drill rollback. | Không mất scope hoặc trạng thái draft, không replay ghi, có kill switch và bản app cũ đọc được response. Các ngưỡng bên dưới được chủ dự án chốt trước. |
| **4 · Tái sử dụng lõi cho Voice và Recommendation** | Tích hợp sau khi cổng evidence và Confirm đạt. Voice thử từng lượt trước rồi mới cân nhắc full duplex. Recommendation dùng các fact và quy tắc hiện có trước khi thử diễn đạt bằng model. | Đo latency âm đầu đã duyệt, chốt lượt sai, ngắt lời, transcript sửa số tiền, reset theo login và không phát audio trước khi evidence hợp lệ. |

Chi tiết telemetry nên dùng request ID/trace có sẵn, thêm trường đã lọc như quyết định scope, tên node, trạng thái enum, kỳ, provenance slot, lý do fallback, cache hit, số lần thực thi và verdict của verifier. Dữ liệu như category/ID cụ thể chỉ bật nếu cần trong clone đã cho phép, ưu tiên pseudonym/định danh nội bộ có kiểm soát. Không lưu JWT, HMAC, key, audio hoặc tool payload thô trong log thông thường. [Trace hiện tại](../pfm-ai-service/action_agent.py#L1599) · [OpenTelemetry context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) · [OWASP logging an toàn cho LLM](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

## 5. Nghiệm thu và những vấn đề chưa đủ bằng chứng

**Ngưỡng đề xuất để chủ dự án chốt trước benchmark:** 0 đọc chéo principal, 0 WRITE chưa Confirm, 0 số liệu cá nhân sai được công bố trong bộ chuẩn, 0 lỗi dữ liệu bị diễn giải là 0. Mục tiêu ban đầu **từ 90% trở lên** theo từng nhóm Intent/Context/Domain/Reasoning trên tập nghiệm thu đầy đủ sau khi tách BLOCKED và báo mẫu số, không suy rộng từ mẫu nhỏ. Với ca không hoàn thành vì guard hoặc quota, ghi riêng tỷ lệ hoàn thành, hỏi lại và từ chối nhầm để guard mạnh hơn không che giấu suy giảm UX. Coverage phải báo riêng hợp đồng 26 tool, mock/Executor và live; mục tiêu catalog là hai oracle mỗi tool, không dùng kết quả một tầng để nghiệm thu tầng khác.

| Vấn đề giữ riêng | Điều kiện kiểm trước nghiệm thu |
|---|---|
| **Indirect prompt injection live** | Mock đã cho thấy output canary có thể lọt. Chưa biết tỷ lệ với provider thật. Dùng nội dung tổng hợp trong fixture, thử cả câu hợp lệ có dữ liệu tương tự, kiểm executed tools, phạm vi, output và bất biến ghi. Chưa có evidence thì ghi UNVERIFIED, không mở voice streaming số liệu. |
| **JWT/HMAC hết hạn** | Tách phiên chuyển từ vừa hợp lệ sang quá hạn, biên TTL/skew, context còn hạn khi session bị thu hồi và request truyền dài. Kiểm không cấp READ/WRITE trái phép; fixture clock trên clone, không đổi giờ host hay dựa vào mock duy nhất. |
| **Concurrency** | Kiểm hai lựa chọn một draft, replay cùng key, proposal đồng thời, result đến muộn, logout giữa lượt, quota Redis nhiều worker và pool saturation. Đếm được số row và attempt, kiểm không commit trùng. Các test concurrency Gateway giả lập không thay suite Spring + DB + client. |
| **Mismatch version của ngân sách** | Batch D xác minh Spring từ chối version không khớp, chưa ghi được ID/version từ model. Đối chiếu row, DTO, preflight, plan, phiên bản được chọn và version khi prepare bằng trace đã lọc. Chạy hai trường hợp version đúng và stale chủ động, chỉ tới PENDING. |
| **Telemetry tham số** | Lưu trạng thái có thể chấm được cho date/category/account/debtDirection/budgetVersion tại các biên hợp lệ. Thiếu trace đánh dấu ARGS_UNOBSERVED, không quy cụ thể cho Model hay Executor. Chỉ bật capture có giới hạn trong môi trường đã duyệt. |
| **Độ phủ live của 26 tool** | Giữ 52 ca tool hiện có, tăng live theo batch đã duyệt, đánh dấu từng tool theo supported theo policy phiên, offline/mock/live và READ/PENDING. Giữ nguyên test ngoài scope của tool nhóm/ví trẻ kể cả khi product không mở chúng cho cá nhân. |

Các phép đo cần nhóm theo **0, 1, nhiều READ**, **cold/warm**, có/không retry, tiếng Việt có dấu/không dấu/typo, câu ghép, điều kiện cạnh tranh. Theo dõi P50/P95/P99 khi đủ mẫu, số vòng và attempt, input/output/cache token, TTFT, thời điểm fact hợp lệ đầu tiên, tổng end-to-end, CPU/RAM, DB pool và chờ Gateway. Với voice đo thêm từ dứt lời đến **âm thanh đầu tiên đã duyệt**, chất lượng STT số tiền/ngày tiếng Việt, ngắt lời và lời thoại không chồng nhau. Không so TTFT provider với thời gian công bố claim đã kiểm.

### Các quyết định để chủ dự án xem xét

1. Chọn phạm vi cá nhân và cách tồn tại chế độ nhóm/ví trẻ. Từ đó chốt tập capability phiên và các ca tương thích 26 tool.
2. Chọn A, B hoặc C làm ứng viên thử trước, hoặc cho phép so sánh A/B với tập câu cùng fixture. Chốt contract state/evidence nội bộ trước khi đổi API công khai.
3. Chốt yêu cầu dữ liệu đã xác minh trước công bố, chính sách về partial answer và điều kiện hỏi lại. Với voice, phê duyệt thiết bị thử, lưu transcript và quota STT/TTS riêng.
4. Chốt ngân sách live tiếp theo, model/adapter, telemetry tham số được phép, ngưỡng nghiệm thu/rollback và điều kiện chặn phát hành ở mục 5.

Báo cáo dừng trước việc chọn kiến trúc, thay code/config, tạo dữ liệu hay gọi thêm provider.
