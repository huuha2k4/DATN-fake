# FinAI trong Finora — Tài liệu kỹ thuật bảo vệ đồ án

Bản đọc tĩnh bắt đầu tại Git HEAD `139edb67`. Khi đối chiếu lại ở `6b5191da`, khác biệt trong phạm vi ứng dụng được kiểm tra gồm tám ảnh trạng thái Voice của Web/Mobile. Phân tích trạng thái dùng logic ánh xạ trong UI. Các kết quả kiểm thử được trích từ bằng chứng lưu sẵn với phạm vi riêng. Ví dụ API và số tiền trong bài là dữ liệu minh họa.

**Quy ước trích mã.** `P/` là `pfm-ai-service/`. `J/` là `backend/src/main/java/com/finance/finance/`. `F/` là `J/modules/finai/`. `W/` là `frontend-web/src/modules/`. `M/` là `frontend-app/src/modules/`. Số sau dấu `:` là dòng trong bản mã đã đọc. Các nhánh bật bằng cờ cấu hình được mô tả theo mã và giá trị mặc định trong Compose. Trạng thái một máy chủ đang chạy cần bằng chứng triển khai riêng.

## 1. Tổng quan

FinAI là trợ lý tài chính cá nhân trong Finora. Người dùng có thể học khái niệm, hỏi số liệu ví và chi tiêu, phân tích sức khỏe tài chính, thử kịch bản mua sắm, lập phương án ngân sách và đề nghị thay đổi dữ liệu. Chat là giao diện. Action agent là phần điều phối có giới hạn, có thể chọn công cụ theo mục đích rồi tiếp tục suy luận trên kết quả. Việc ghi dữ liệu phải đi qua proposal, một quyết định của người dùng và service nghiệp vụ. Xem `P/finai/agent/action_agent.py:570,1842,3440,6460` và `F/service/FinAiActionExecutionService.java:31`.

| Thành phần | Công việc |
|---|---|
| React Web, Expo/React Native Mobile | Nhập văn bản hoặc âm thanh, hiển thị lịch sử, câu hỏi bổ sung, proposal và trạng thái xác nhận. `W/ai-assistant/screen/AIAssistantScreen.tsx:205,500`, `M/ai-assistant/screen/AiAssistantScreen.tsx:37,179` |
| Spring Boot | JWT, chủ sở hữu và membership, API, tài khoản/thu chi, quyền công bố, transaction và audit. `F/controller/FinAiController.java:22`, `F/service/FinAiChatService.java:156,222` |
| FastAPI, Pydantic | DTO, điều phối model và tool, schema nghiêm ngặt, phân tích và kiểm tra đầu ra. `P/api/main.py:805,866`, `P/finai/agent/action_agent.py:148,570` |
| Gemini và LangChain | Gemini hiểu câu hỏi, chọn hàm từ danh sách được phép hoặc viết lời giải thích. LangChain cung cấp adapter model, message và binding tool. `P/gateway/gemini_models.py:28`, `P/finai/agent/action_agent.py:2528,3448` |
| PostgreSQL, SQLAlchemy, Redis | PostgreSQL giữ dữ liệu và trạng thái nghiệp vụ. SQLAlchemy phục vụ analytics và mã legacy Python. Redis điều phối quota và một số trạng thái Voice. `P/core/database.py`, `P/gateway/ai_gateway.py:214`, `docker-compose.yml:16,40,103,212` |
| pandas, NumPy, scikit-learn, Prophet | Các dự báo chuỗi thời gian và phân tích hành vi/bất thường độc lập. `P/requirements.txt`, `P/analytics/` |
| Groq Whisper, Silero ONNX, Speechify | Lần lượt nhận dạng tiếng nói, phân đoạn tiếng nói và tổng hợp giọng đọc. `P/finai/voice/voice_stt.py:82`, `voice_vad.py:16`, `voice_speechify.py:27` |

**Function Calling** có trong agent chính. Một số READ được router lập kế hoạch trước, cho nên một lượt hữu ích có thể không cần model chọn tool. **RAG vector** không xuất hiện trong đường đi đã lần theo. Agent cấp dữ liệu có cấu trúc từ API và dùng evidence theo lượt. Các câu kiến thức dùng Gemini hoặc template có sẵn. **LangGraph** xuất hiện trong `P/finai/agent/agent.py:4,50,77` qua `create_react_agent`, được gọi từ endpoint Python cũ ở `P/api/main.py:1106`. Public adapter tương thích cũ của Spring vẫn đi qua `FinAiChatService` tại `F/controller/FinAiLegacyController.java:18–51`. Do đó, tên endpoint cũ của Spring và đường LangGraph cũ của Python đại diện cho hai việc khác nhau.

## 2. Kiến trúc và cấu trúc mã

```mermaid
flowchart LR
    W[Web React] -->|HTTP JSON và JWT| B[Spring Boot]
    M[Mobile Expo] -->|HTTP JSON và JWT| B
    W -->|WebSocket và vé| V[FastAPI Voice]
    M -->|WebSocket và vé| V
    V -->|bind submit status cancel| B
    B -->|HTTP nội bộ| P[FastAPI FinAI và Analytics]
    P -->|READ có capability| B
    B --> DB[(PostgreSQL)]
    P -->|Analytics có phạm vi| DB
    B --> O[OCR service]
    P --> G[Thư viện AI Gateway]
    O --> G
    G --> R[(Redis)]
    G --> GM[Gemini API]
    V --> R
    V --> S[Groq STT và Speechify TTS]
```

Gateway là thư viện phía server được dùng trong các process FinAI và OCR. Redis là nơi các process phối hợp khi cấu hình chung. Nginx đứng trước Web/API và luồng nâng cấp WebSocket. Compose mặc định khai báo Postgres, Redis, OCR, Python, Java, Web và Nginx riêng. Overlay demo local dùng tên service `finai` và `ocr`. Đối chiếu `docker-compose.yml:16,40,68,103,180,212,237,288,309` và `docker-compose.demo.local.yml:3,8,24,37,98,102`.

| Thư mục trong `pfm-ai-service` | Trách nhiệm |
|---|---|
| `api/` | `main.py:50,866,1188,1215` đăng ký HTTP, Voice và analytics, kiểm tra cuộc gọi nội bộ, ánh xạ lỗi. `operation_observation.py` ghi quan sát vận hành. |
| `finai/agent/` | `action_agent.py:570,3440,6460` là catalog và orchestrator. `action_dialog.py` xử lý slot, `finai_intent_policy.py` quyết định nghĩa nghiệp vụ, `finai_p0_trace.py` ghi trace. `agent.py:50` là agent LangGraph cũ. |
| `finai/conversation/` | `finai_conversation.py` cho phân tích ý định, context, chuẩn bị dữ liệu và xác minh câu trả lời. `finai_typed_reply.py:16,569` và `finai_claims.py` cho dữ kiện có kiểu và tham chiếu. `finai_publication.py:16` ghi cấu trúc chứng minh dùng khi công bố. `finai_intent_context.py` quản lý ngữ cảnh có kiểu, `finai_general_templates.py` dựng lời giải thích chung. |
| `finai/tools/` | `finai_recipes.py:46` biên dịch READ theo ý định. `finai_planning.py:50,117,152` lập, kiểm và chạy kế hoạch READ. `tools.py:9,387` chứa tool SQL/analytics của luồng cũ. |
| `finai/security/` | `chat_guard.py` phân loại miền. `finai_read_safety.py:58,107,165` xử lý chỉ thị, alias và memo READ. `finai_evidence.py:152,226` quản lý chỉ số/facet bằng chứng. |
| `finai/advisor/` | `finai_advice.py` diễn giải câu hỏi và chọn chỉ số của lõi, `finai_advisor.py:33,87` dựng metrics, `daily_briefing.py:218,282` chọn nội dung bản tin. |
| `finai/voice/` | WebSocket, session/auth, VAD, STT, TTS, chuẩn hóa tiếng Việt, cầu nối lượt chat. `voice_ws.py:164,243,298`, `voice_chat.py:38,78`. |
| `finai_analysis/` | Lõi phân tích deterministic, gồm ledger, registry, sức khỏe, ngân sách, dòng tiền tương lai, rủi ro, kịch bản và kiểm chứng chỉ số. `foundation.py:127`, `model.py:129`, `select.py:28`, `verify.py:36,69`. |
| `analytics/`, `core/` | Analytics độc lập và truy cập DB. Phân biệt các file engine/runtime với các lớp mô hình mà chúng điều phối. `P/api/main.py:1215–1348`, `P/core/database.py`. |
| `gateway/`, `models/` | Gateway, quản trị/vận hành, adapter Gemini, admission Voice. `models/` chứa Silero ONNX, checksum và giấy phép. `ai_gateway.py:214,266,645`, `gemini_models.py:28`. |
| `tests/`, `scripts/` | Test, seed/quan sát và script benchmark. Chúng có entry point riêng với runtime. |

### 2.1. Nhận diện thành phần đang dùng và mã thử nghiệm

| Mức sử dụng | Căn cứ trong repository |
|---|---|
| Runtime chính | Java `FinAiController` → Python `action_agent_chat`, đường READ callback, final gate, Core theo route và worker Briefing. `F/controller/FinAiController.java:22–32`, `P/api/main.py:866,1188`, `F/service/FinAiChatService.java:222–253`. |
| Runtime phụ thuộc cấu hình | Gemini conversation, recipes/semantic và Voice có các cờ theo đường xử lý. Compose cơ sở cấu hình Postgres/Redis, các cờ Voice chính mặc định false. Prod entry point include Compose cơ sở. `P/api/main.py:920`, `P/finai/agent/action_agent.py:3615–3616`, `docker-compose.yml:103–112,152–156`, `docker-compose.prod.yml:1–3`. |
| Tương thích và lịch sử | Public adapter Spring giữ URL cũ. Python có chat LangGraph cũ và hỗ trợ SQLAlchemy/SQLite theo cấu hình. Các module analytics cũ có dòng tái xuất engine đang hoạt động. `F/controller/FinAiLegacyController.java:18–51`, `P/api/main.py:1106–1164`, `P/core/database.py:18–30`, `P/analytics/forecaster.py:474`. |
| Thử nghiệm và fixture | Script benchmark, harness clone, Voice mock playback và demo seed phục vụ đo kiểm; seed tạo dữ liệu mẫu, schema nghiệp vụ lấy từ Flyway. `P/scripts/benchmark_ai.py:75,103`, `P/finai/voice/voice_ws.py:813–829`, `database/demo-seed/seed_ecosystem.py:50,90,100,140,181`, `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql:2–22`. |
| Chưa có trong đường sản phẩm được đối chiếu | Bộ nhớ vector của agent, quyền Gemini ghi tài chính trực tiếp, và một bước gửi push thiết bị do worker Briefing gọi. Các tuyến đã truy vết dùng history+READ, action confirmation và inbox. `F/service/FinAiChatService.java:156–199`, `F/service/FinAiActionExecutionService.java:30–49`, `J/modules/analytics/service/DailyBriefingService.java:172–194`. |

## 3. Luồng xử lý Chat

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Web hoặc Mobile
    participant B as Spring FinAi
    participant D as PostgreSQL
    participant P as FastAPI Action Agent
    participant G as Gateway và Gemini
    U->>C: Nhập và gửi tin nhắn
    C->>B: POST /api/v1/finai/chat
    B->>B: JWT, principal, idempotency, quyền hội thoại
    B->>D: Đọc lịch sử và trạng thái hội thoại
    B->>P: POST /api/v1/agent/chat
    P->>P: Guard, context, route, schema
    opt Đọc dữ liệu hoặc cần IDs cho proposal
        P->>B: POST /api/internal/v1/finai/tools/{toolName}
        B->>D: Service đọc theo user và scope
        B-->>P: Dữ liệu và receipt
    end
    opt Cần hiểu ngữ nghĩa, tool hoặc diễn giải
        P->>G: Prompt và tool declarations phù hợp
        G-->>P: Tool calls, dữ kiện tham chiếu hoặc văn bản
        P->>P: Kiểm chứng và xử lý fallback
    end
    P-->>B: Câu trả lời, proposal hoặc clarification, bằng chứng nội bộ
    B->>D: Kiểm quyền lần cuối, lưu lượt và proposal nếu có
    B-->>C: Phản hồi công khai
    C-->>U: Tin nhắn hoặc thẻ thao tác
```

1. `handleSendMessage` trên Web gọi `finAiAgentApi.sendMessage`. Mobile dùng `sendMessage` qua `authFetch`. Client gửi `message`, có thể kèm `conversationId`, lựa chọn có cấu trúc và `Idempotency-Key`. `X-Request-Id` dùng để liên kết quan sát. `W/ai-assistant/screen/AIAssistantScreen.tsx:500`, `W/ai-assistant/api/finAiAgentApi.ts:180–210`, `M/ai-assistant/api/finAiAgentApi.ts:127,175–188`.
2. `JwtAuthenticationFilter.doFilterInternal` trích Bearer và nạp principal. `FinAiController.chat` chuyển ID từ principal vào `FinAiChatService`. Service phân biệt ví trẻ, lấy lịch sử và tạo mốc thời gian theo múi giờ. `J/common/security/JwtAuthenticationFilter.java:36–84`, `F/controller/FinAiController.java:31–84`, `F/service/FinAiChatService.java:156–199`.
3. `FinAiAgentClient` gửi request Python với header service, capability READ, temporal context, lịch sử đã lọc và draft nếu phù hợp. `action_agent_chat` xác thực giao tiếp nội bộ, nhận chỗ xử lý, truyền deadline vào `run_action_chat`. `F/client/FinAiAgentClient.java:73–88`, `P/api/main.py:50,805,866–949`.
4. Router chọn policy riêng cho câu kiến thức, số liệu cá nhân, tư vấn, hành động, lời xã giao và trường hợp ngoài phạm vi. `BackendToolClient` gọi allowlist READ khi cần. Gemini có thể tham gia trước READ để hiểu câu, trong vòng tool call hoặc sau READ để diễn giải. `P/finai/agent/action_agent.py:1842,2133,2463,3412,3440,5146–5480,6260`.
5. `_publish_conversation` dựng hoặc kiểm lời trả lời. Spring dùng `FinAiFinalAuthorization.authorize` trong transaction lưu lượt. `persistTurn` ghi user, assistant, metadata/draft và proposal hợp lệ. Frontend nhận nội dung và hiển thị thẻ tương ứng. `P/finai/agent/action_agent.py:5798,6514`, `F/security/FinAiFinalAuthorization.java:33`, `F/service/FinAiChatService.java:222–325`.


## 4. Function Calling, catalog và thực thi

`TOOLS` là catalog Python tại `P/finai/agent/action_agent.py:570–610`. `FinAiToolRegistry` tại `F/tool/FinAiToolRegistry.java:15–324` là catalog Spring, gồm mode, tập field, required, schema và metadata. Hai bên có đủ **12 READ và 14 WRITE**. `request_clarification` là hàm điều phối bổ sung được quảng bá trong một số lượt WRITE, ngoài catalog 26 nghiệp vụ. `_declarations_for` chuyển schema Pydantic sang cấu trúc Gemini, `_model` bind danh sách con. Ứng dụng xử lý `tool_calls`, kiểm tên và schema, ghép lại `ToolMessage` theo ID khi vòng lặp cần kết quả. READ có thể chạy từ recipe hoặc kế hoạch đã kiểm tra. Các call có thể phụ thuộc nhau, ví dụ lấy danh sách nhóm rồi mới lấy quỹ của nhóm đã giải được tên. Giới hạn cấu hình Compose mặc định là 6 vòng model, 8 tool calls, với hạn riêng ở route hoặc plan. `P/finai/agent/action_agent.py:1478–1536,2528,5089–5217,5479,6260,5770–5774`, `P/finai/tools/finai_planning.py:117,142,152`, `docker-compose.yml:183–190`.

### 4.1. Danh mục READ

Các trường dưới đây thuộc schema Python, dấu `?` biểu thị tùy chọn. Kết quả có thể thay đổi cấu trúc theo scope/section hoặc summary. Executor bổ sung evidence/receipt phục vụ xác minh, phần trả cho model còn qua phép chiếu dữ liệu. Xem `F/tool/FinAiToolExecutor.java:187–256` và `P/finai/security/finai_evidence.py:226–258`.

| Tool | Đầu vào | Kết quả và cách thực thi |
|---|---|---|
| `get_categories` | `kind` INCOME/EXPENSE | Danh mục theo loại, gồm tên và ID thuộc user hoặc hệ thống. `GetCategoriesArgs` P action agent :252. `categoryRepository` F executor :197. |
| `get_spending_profile` | `{}` | Profile 50/30/20 quan sát được, nhóm chi và mức đủ dữ liệu. `EmptyArgs` :257. `spendingProfile` :514. |
| `get_transactions` | `fromDate?, toDate?, accountId?, categoryId?, transactionType?, minAmount?, maxAmount?, search?, page?, pageSize?, timezone?` | Danh sách giao dịch có phân trang, mặc định 20 và tối đa 50 mỗi trang. `GetTransactionsArgs` :148. `readTransactions` :537, `page` :960. |
| `get_accounts` | `includeInactive?, accountType?, summaryOnly?` | Ví/tài khoản, số dư, tổng tài sản theo phạm vi. `GetAccountsArgs` :163. `readAccounts` :573. |
| `get_child_wallet_info` | `fromDate?, toDate?, timezone?` | Số dư ví trẻ và tiền nhận trong kỳ của chính tài khoản trẻ. `GetChildWalletInfoArgs` :170. `readOwnChildWallet` :486. |
| `get_financial_overview` | `fromDate?, toDate?, comparisonFromDate?, comparisonToDate?, accountId?, scenarioExpenseVnd?, categoryName?, sections?, groupBy?, timezone?` | Tổng thu/chi/dòng tiền và so kỳ. Section cho phép cashflow, accounts, budgets, goals, debts hoặc snapshot theo nhu cầu. Spring có dữ liệu phân tích làm nguồn lõi. `GetFinancialOverviewArgs` :177. `readOverview` :618, `readAnalysis` :694. |
| `get_budgets` | `status?, periodType?, year?, month?, fromDate?, toDate?, categoryName?, summaryOnly?` | Plan và hạn mức, thực chi, phần còn lại, vượt hạn mức và version khi phù hợp. `GetBudgetsArgs` :196. `readBudgets` :408. |
| `get_goals` | `status?, summaryOnly?` | Danh sách hoặc tóm tắt mục tiêu, số tích lũy, tiến độ, hạn. `GetGoalsArgs` :208. `executeRead` :207, `readGoalList` :257. |
| `get_debts` | `debtType?, status?, summaryOnly?, fromDate?, toDate?` | Phải trả/phải thu, ngày trả, trạng thái hoặc occurrence trong kỳ. `GetDebtsArgs` :214. `readDebts` :828, `debtCalendarOccurrences` :875. |
| `get_schedules` | `status?, scheduleType?, fromDate?, toDate?, search?, page?, pageSize?` | Lịch giao dịch định kỳ và nhắc việc theo bộ lọc. `GetSchedulesArgs` :223. `readSchedules` :810. |
| `get_groups` | `page?, pageSize?, countOnly?` | Các nhóm user được thấy, phục vụ chọn groupId hoặc đếm. `GetGroupsArgs` :234. `readGroups` :467. |
| `get_group_finances` | `groupId, section, year?, month?, status?, page?, pageSize?` | Một trong overview, members, expenses, balances, fund, contribution_periods, reimbursements, settlements, child_wallets. Dispatch tới service nhóm thích hợp. `GetGroupFinancesArgs` :241. `readGroupFinances` :732–772. |

Trong các dòng của bảng, dòng schema thuộc `P/finai/agent/action_agent.py` và dòng executor thuộc `F/tool/FinAiToolExecutor.java`. Trang giao dịch và tổng kỳ có nghĩa khác nhau. Ví dụ tổng chi trong tháng lấy phép tổng hợp toàn kỳ của overview, còn danh sách trang đầu chỉ là một phần giao dịch.

### 4.2. Danh mục WRITE

Mọi hàng đều đi từ `PreparedAction(title, description, preview)` sang bản ghi chờ và trả `FinAiActionResponse`. Sau khi user xác nhận, service nhận ID thực thể hoặc DTO kết quả nghiệp vụ của thao tác và lưu trạng thái hành động. Dòng schema thuộc `P/finai/agent/action_agent.py`. Dòng thực thi thuộc `F/tool/FinAiToolExecutor.java`. Xem `F/service/FinAiActionService.java:39–66`, `F/service/FinAiActionExecutionService.java:44–49,104–121`.

| Tool | Đầu vào theo schema | Nghiệp vụ khi xác nhận |
|---|---|---|
| `create_transaction` | `transactionType, accountId, amount, transactionDate`, mặc định VND, thêm `toAccountId?, description?, transactionTime?, categoryId?, note?, transferFee?`. Thu/chi cần category, chuyển khoản cần hai ví khác nhau. Schema :267. | Tạo thu/chi/chuyển; TransactionService xử lý sổ và tác động số dư. Executor :1006, chuẩn bị :1036. |
| `create_budget` | `periodType, startDate, endDate, totalAmount, items`; item gồm categoryId, amount, ngưỡng; thêm `name?, currencyCode?, rolloverEnabled?, alertThresholdPercentage?, allocationOperation?`. Tổng item khớp tổng plan. Schema :291–316. | Tạo hoặc gộp plan, plan tháng có đường xử lý theo revision và ADD/SET/INCREASE. Executor :987–1010, chuẩn bị :1083. |
| `create_goal` | `name, goalType, targetAmount, targetDate?, priority?, currencyCode?, description?, accountId?`. Schema :320. | Tạo mục tiêu, giữ nguyên số dư ví ở thao tác tạo. Executor :1011, chuẩn bị :1149. |
| `contribute_to_goal` | `goalId, amount, note?, sourceAccountId?`. Schema :332. | Góp vào mục tiêu. Có ví nguồn thì ghi chi tương ứng. Executor :1012, chuẩn bị :1169. |
| `create_debt` | `debtType, counterpartyName, principalAmount, startDate`; tùy chọn tiền tệ, lãi, chu kỳ, kỳ trả, ngày đến hạn, ví, danh mục, nhắc và mô tả. Schema :340–358. | Tạo hồ sơ đi vay/cho vay và thông tin lịch trả. Tạo bản ghi nợ không chuyển tiền trong ví. Executor :1013. |
| `record_debt_payment` | `debtId, amount, paymentDate, principalPaid?, interestPaid?, paymentMethod?, accountId?, note?`. Hai phần gốc và lãi nếu cùng có phải khớp tổng. Schema :361–377. | Ghi trả/thu nợ. Ví được chỉ định thì có giao dịch ví tương ứng. Executor :1014. |
| `update_budget` | `budgetId, version`, thêm ít nhất một trong `name, totalAmount, alertThresholdPercentage, rolloverEnabled`. Schema :380–393. | Sửa plan mẹ, dùng optimistic version. Hạn mức từng danh mục đi qua `create_budget`. Executor :1015. |
| `create_schedule` | `scheduleType, name, recurrenceRule, startDate`; có thể có ngày kết thúc, thông tin giao dịch, nhắc, autoExecute, kênh. Reminder cần nội dung; loại transaction cần loại thu/chi/chuyển, ví, số tiền và trường theo loại. Schema :396–438. | Tạo lịch giao dịch hoặc nhắc định kỳ. Executor :1016. |
| `update_schedule` | `scheduleId`, ít nhất một trường tên, recurrenceRule, endDate, nội dung nhắc, autoExecute hoặc notification. Schema :441–459. | Sửa tập thuộc tính chung cho phép. Executor :1017. |
| `create_account` | `name, accountType, initialBalance`; tùy chọn metadata ngân hàng/thẻ, hạn mức, chu kỳ, biểu tượng và `isIncludedInTotal`. Thẻ tín dụng cần hạn mức dương. Schema :462–485. | Tạo ví/tài khoản và số dư ban đầu, không sinh giao dịch lịch sử chỉ vì tạo ví. Executor :1018. |
| `create_group_transaction` | `groupId, description, amount, paymentSource, categoryId, expenseDate`; `financialPurpose?, sourceAccountId?, splitMethod?, notes?, splits?`. Chia thành viên cần danh sách hợp lệ, tổng đúng và không trùng user. Schema :489–527. | Chi quỹ hoặc ví cá nhân theo mục đích MEMBER_SPLIT, FUND_EXPENSE, FUND_REIMBURSEMENT, VOLUNTARY_SPEND. GroupExpenseService áp quyền và quy tắc nghiệp vụ. Executor :1019. |
| `contribute_group_fund` | `groupId, sourceAccountId, amount, contributedAt, periodId?, note?`. Schema :530. | Trừ ví nguồn, tăng quỹ nhóm, gắn kỳ đóng góp nếu có. Executor :1020. |
| `create_child_spend` | `groupId, walletId, amount, description, categoryId, notes?, transactionType?`. Schema :540. | Ghi thu/chi trực tiếp trên ví trẻ trong phạm vi quyền. Executor :1021. |
| `deposit_child_wallet` | `groupId, walletId, amount, source, sourceAccountId?, description?`; nguồn PERSONAL_ACCOUNT hoặc GROUP_FUND. Schema :551. | Nạp/trợ cấp ví trẻ từ nguồn xác định. Executor :1027. |

### 4.3. Vòng đời proposal

`_guard_proposal` kiểm lại sự phù hợp với yêu cầu người dùng và kết quả đối chiếu slot. Spring `createPending` tạo preview và thời hạn từ cấu hình, mặc định Compose 15 phút. Nút xác nhận gọi `POST /actions/{id}/confirm`, nút hủy gọi `POST /actions/{id}/cancel` dưới tiền tố `/api/v1/finai`. Confirm khóa bản ghi thuộc user, kiểm trạng thái và hạn, đi qua `EXECUTING` trong transaction thực thi rồi commit `COMPLETED` cùng nghiệp vụ. Hủy một proposal đang chờ cho `CANCELLED`. Hết hạn cho `EXPIRED`. Lỗi nghiệp vụ rollback và có đường ghi `FAILED` trong transaction mới. `P/finai/agent/action_agent.py:3110,5337`, `F/controller/FinAiController.java:88–98`, `F/service/FinAiActionService.java:39–125`, `F/service/FinAiActionExecutionService.java:30–80`, `docker-compose.yml:248`.

Gemini nhận schema và dữ liệu chiếu qua backend. Capability chỉ mở READ, còn phân quyền, kiểm tiền, khóa và ghi DB thuộc code Spring. Vì vậy một function call là đề nghị có tham số, còn quyền và tác động thực tế được quyết định trong transaction của Finora. `F/controller/FinAiInternalToolController.java:24`, `P/finai/agent/action_agent.py:2463,5337,5479`.


## 5. Định tuyến ý định và câu hỏi mơ hồ

| Loại yêu cầu | Quyết định runtime |
|---|---|
| Knowledge | Giải thích khái niệm, phương pháp hoặc ví dụ. Nhận dạng qua policy và router, dùng prompt kiến thức hoặc template. Một câu kết hợp kiến thức với số liệu có các phần riêng và phần số liệu cần READ. `P/finai/agent/finai_intent_policy.py:324–355`, `P/finai/agent/action_agent.py:895,916,1337,5751,5824–5851`. |
| READ | Hỏi số liệu của user/nhóm/ví trẻ. Router chọn operation, requested metrics, filters và kỳ. Recipe lập tham số theo clock và ngữ cảnh, hoặc dùng tool call được giới hạn. `P/finai/agent/action_agent.py:784,1842,2133`, `P/finai/tools/finai_recipes.py:46`. |
| ADVISOR | Hỏi phân tích và kịch bản cá nhân. Đọc evidence, chạy lõi nếu hợp mục đích, chọn chỉ số và giới hạn dữ liệu rồi diễn giải. `P/finai/agent/action_agent.py:1876–1914,1953–2012`. |
| WRITE | Động từ và mệnh đề xác định sự cho phép đề nghị thao tác. Hypothetical, phủ định, yêu cầu tư vấn hoặc một câu chỉ hỏi năng lực đi vào nhánh khác. `P/finai/agent/finai_intent_policy.py:138,197–268`, `P/finai/agent/action_agent.py:1606,3110,6397–6431`. |
| CONVERSATION, CAPABILITY | Chào, cảm ơn, hỏi FinAI làm được gì. Có template, giới hạn đặc thù tài khoản trẻ. `P/finai/agent/action_agent.py:1655–1751`. |
| CLARIFICATION, OUT_OF_SCOPE | Hỏi lại phần thiếu hoặc giới hạn phạm vi. Ví dụ cần chọn ví trước khi ghi chi hoặc hỏi rõ kỳ của câu có tham chiếu mơ hồ. `P/finai/security/chat_guard.py:242–309`, `P/finai/agent/action_agent.py:261,3396–3440`. |

Rule-based routing chuẩn hóa dấu, từ viết tắt, explicit scope, kỳ thời gian, thao tác và số liệu cần trả. `finai_intent_context.interpret` dựng envelope nhiều clause, có domain, polarity, slot và nguồn xác minh. Khi rule chưa giải được nghĩa ở lượt đủ điều kiện, `_semantic_turn` hỏi Gemini với hợp đồng có kiểu. `parse_semantic_turn` kiểm trường, span gốc và thao tác được phép. Semantic có thể bổ sung tín hiệu nhưng quyền WRITE còn qua policy độc lập. Với yêu cầu không rõ, hệ thống có thể giữ lựa chọn ở dạng candidate hoặc hỏi lại. `P/finai/conversation/finai_intent_context.py:18–167,173–253,376,658–677`, `P/finai/agent/action_agent.py:3396–3471,3615–3616,6497–6512`.

Ví dụ “Còn tháng trước?” có thể thay kỳ và giữ chỉ số chi tiêu, ví hoặc danh mục của câu trước nếu focus hợp lệ. Câu đổi chủ đề làm router dùng các selector của yêu cầu mới. Với proposal, chọn một option cho draft chỉ cung cấp dữ liệu còn thiếu. Xác nhận tác động tài chính đi qua action ID và trạng thái chờ. `P/finai/conversation/finai_intent_context.py:309,482,514–558`, `F/service/FinAiChatService.java:156–199,400–469`, `F/service/FinAiActionService.java:68–102`.

## 6. Ngữ cảnh, lịch sử và bộ nhớ

- **Lịch sử bền vững.** Spring lưu session và message trong PostgreSQL. `chatTurn` lấy tối đa **20 message** gần nhất theo session rồi đảo về thứ tự thời gian và dựng history item có kiểm quyền. Khi hiển thị lịch sử hoặc replay, entitlement được áp lại. `F/service/FinAiChatService.java:156–178,267–325,359–389,472–549`.
- **Context của một lần gọi.** Cửa sổ trên là giới hạn đầu vào của Spring. Prompt hội thoại chính dùng tối đa **5 message gần nhất** qua hàm lịch sử ở `P/finai/conversation/finai_conversation.py:86,596` và telemetry ở `P/finai/agent/action_agent.py:5777–5779`. Các bộ nhận diện nối tiếp lấy cửa sổ riêng, ví dụ 4, 5, 6 hoặc 8 tùy mục đích. Vòng model kiểu cũ có đường lấy tối đa 20 và có thể bỏ history khi recipe đã chuẩn bị context. `P/finai/agent/action_agent.py:1371,2240,2265,3396–3412,5061,6471`.
- **Prompt.** Có hướng dẫn hệ thống, câu gốc, ngày/múi giờ và kỳ hiện tại/kỳ so sánh, focus/filters, obligations, dữ liệu READ đã lọc, và phần advisor/draft nếu có. Knowledge dùng prompt riêng. Một lượt Voice có chỉ dẫn trả ngắn, thiên về văn nói. `P/finai/agent/action_agent.py:5679–5779`, `P/finai/conversation/finai_conversation.py:509,596`.
- **Ngữ cảnh nghiệp vụ.** `QueryFocus`, `ContextStateV1`, `ContextDelta` biểu diễn kỳ, scope, selector và nguồn slot. Spring ràng buộc trạng thái theo revision và chủ hội thoại. Draft mặc định 30 phút. Nút đổi/cuộc hội thoại mới làm client đổi conversation ID và dừng Voice cũ khi áp dụng. Chuyển chủ đề trong cùng hội thoại vẫn cho phép câu mới ghi đè focus. `P/finai/conversation/finai_intent_context.py:132–170,482–558`, `F/service/FinAiChatService.java:39,222–225,400–469`, `W/ai-assistant/screen/AIAssistantScreen.tsx:276,298,380`.
- **Bộ nhớ dài hạn.** Lịch sử hội thoại tồn tại lâu hơn prompt, còn tài khoản/giao dịch là dữ liệu hệ thống được đọc lại theo quyền. Trong đường chat đã truy vết không có bộ nhớ vector tự học hoặc hợp nhất ký ức giữa mọi conversation. Voice conversation dùng cùng `FinAiChatService` và conversation ID. Voice input chỉ điền văn bản nháp, lượt chat được lưu khi người dùng gửi. `F/service/FinAiChatService.java:69,156,267`, `J/modules/voice/VoiceChatController.java:71–140`, `M/ai-assistant/screen/AiAssistantScreen.tsx:178–179`.

## 7. Guardrails và bảo mật

| Cơ chế | Vị trí và ví dụ |
|---|---|
| Phạm vi tài chính | `is_in_scope_question`, `policy_request`, `split_code_request` phân loại câu tài chính, câu ngoài miền và yêu cầu pha trộn. Một yêu cầu viết một đoạn mã không thuộc công việc đọc/ghi tài chính của agent. `P/finai/security/chat_guard.py:242–309`. |
| Prompt injection và dữ liệu không tin cậy | `instruction` kiểm chỉ thị đổi luật, router và schema giới hạn công cụ, và kết quả được đưa vào prompt với đánh dấu dữ liệu không tin cậy. Ví dụ nội dung mô tả giao dịch chỉ là mô tả, không cấp quyền gọi tool. `P/finai/security/finai_read_safety.py:58,107,165`, `P/finai/agent/action_agent.py:5146–5217,5479,6486`. |
| JWT user | Spring xác thực Bearer và sử dụng principal làm danh tính, gồm thông tin phiên. Ví dụ JSON gửi lên chỉ cần message và conversationId. `J/common/security/JwtAuthenticationFilter.java:36–84`, `F/controller/FinAiController.java:31–84`. |
| Xác thực nội bộ và HMAC | Header service bảo vệ hop Spring → Python. Capability ký HMAC-SHA256 cho hop tool là quyền READ ngắn hạn, có audience, user, scope, session, thời điểm phát/hết hạn và giới hạn tối đa 120 giây, đồng thời không quá hạn access token. Backend kiểm lại phiên và scope. Ví dụ capability của ví trẻ chỉ cho phạm vi CHILD_SELF. `P/api/main.py:50–99`, `F/security/FinAiContextTokenService.java:21–97`, `F/controller/FinAiInternalToolController.java:24–44`. |
| Ownership và membership | User được lấy từ capability ở READ và từ principal/hành động có chủ ở WRITE. `verifyReadResource`, `verifyPreviewAccess`, service nhóm và ví kiểm quyền hiện hành. Một groupId do model nêu vẫn phải qua kiểm tra tài nguyên. `F/tool/FinAiToolExecutor.java:106–179,732–772`, `F/service/FinAiActionExecutionService.java:33`. |
| Evidence Registry | `ReadMemo` lưu READ đã chuẩn hóa theo lượt. `EvidenceRegistry.ingest` rút facet có phạm vi, khoảng thời gian, mức bao phủ, metric, currency và receipt. Ví dụ tổng chi lấy từ overview, không lấy phép cộng những dòng tình cờ có mặt trong trang giao dịch. `P/finai/security/finai_read_safety.py:158–165`, `P/finai/security/finai_evidence.py:152–258`, `F/tool/FinAiToolExecutor.java:284–349`. |
| Typed Response và Response Verifier | Tổ chức các fact block, tham chiếu, phép dựng câu, so scope, khoảng thời gian, đối tượng, đơn vị và độ bao phủ. Nhánh văn bản có kiểm liên kết ngữ nghĩa/số liệu, số bản ghi và phạm vi câu hỏi. Ví dụ cùng một con số có trong hai ví vẫn cần chứng cứ đúng ví. `P/finai/conversation/finai_typed_reply.py:16,161,569–578`, `finai_claims.py:34–83`, `finai_conversation.py:1764,1920,2200,2286`, `P/finai/agent/action_agent.py:5798–6162`. |
| Final Authorization Gate | `authorize` xác minh receipt đúng lượt, kiểm lại phiên và quyền tài nguyên khi chuẩn bị lưu, dùng khóa thích hợp trong transaction. `visibleMessage` và `canView` áp lại entitlement cho lịch sử/hiển thị. Ví dụ quyền nhóm thay đổi trong lúc Gemini đang chạy có thể làm phần nội dung tương ứng bị chặn. `F/security/FinAiFinalAuthorization.java:33–55,62–126,146–179`, `F/service/FinAiChatService.java:222–253`. |
| Chống thực thi trùng | Chat có key idempotency ở controller/service, kết quả được lưu cùng persistence và được kiểm quyền khi replay. Hành động có bản ghi bền vững và lock theo ID/chủ, trạng thái cuối được trả lại qua confirm hoặc get. Hai lần bấm xác nhận cùng một action không tạo hai giao dịch. `F/controller/FinAiController.java:31–84`, `F/service/FinAiChatService.java:247–253,359`, `F/service/FinAiActionExecutionService.java:30–49`. |
| Lỗi model, timeout và fallback | Gateway phân loại lỗi nhà cung cấp, tối đa theo attempts/deadline, route có fallback hoặc thông báo nguồn không khả dụng. Phản hồi sai chứng cứ có thể bị rút gọn, bỏ phần sai hoặc thay bằng nội dung xác định. Spring ánh xạ mã lỗi và retry-after công khai. `P/gateway/ai_gateway.py:133,502`, `P/finai/agent/action_agent.py:2563,5938–5996,6158–6162,6479–6485`, `F/client/FinAiAgentClient.java:103–149`. |

Các cơ chế này giảm rủi ro theo từng bước. Phạm vi cấp quyền quyết định dữ liệu được đọc. Verifier kiểm ý nghĩa và số liệu trong nội dung. Gate cuối xử lý thay đổi quyền giữa lúc đọc và lúc công bố. Chất lượng lời giải thích tự do vẫn phụ thuộc độ đủ của dữ liệu và khả năng kiểm của từng nhánh.


## 8. Financial Analysis Core

### 8.1. Đường dữ liệu và độ đủ

`FinAiToolExecutor.readAnalysis` gọi `FinancialAnalysisDataService.read` để lấy tập dữ liệu cho đúng principal. Spring lấy tháng hiện tại và tối đa 6 tháng trước, dòng giao dịch gần đây trong 120 ngày với trần 600, lịch tới hạn trong 180 ngày, số dư, ngân sách, mục tiêu, nợ và metadata coverage. `analyze_envelope` yêu cầu evidence có receipt và source closure, sau đó `build_ledger` phân loại dòng tiền và đánh dấu kỳ đã khép lại. Khi nguồn chưa phủ đủ, tháng đầu/tháng hiện tại hoặc tháng không có quan sát phù hợp không được dùng như một tháng chi bằng 0. VND được tính riêng, ngoại tệ thiếu tỷ giá có coverage bị giới hạn. `F/tool/FinAiToolExecutor.java:618–704`, `J/modules/analytics/service/FinancialAnalysisDataService.java:40–45,75–159,250–281`, `P/finai_analysis/__init__.py:55,120`, `P/finai_analysis/foundation.py:127–221`.

Registry phân biệt `FACT`, `DERIVED`, `TREND`, `RISK`, `FORECAST`, `ASSUMPTION`, `SCENARIO`, `RECOMMENDATION_INPUT`, `LIMITATION`. Mỗi indicator có đơn vị, kỳ, phương pháp, nguồn và `DataState`, ví dụ `PARTIAL`, `NO_DATA`, `NOT_RETRIEVED`, `INSUFFICIENT`, `NOT_PERMITTED`, `UNRECONCILED`. Mức tin cậy HIGH/MEDIUM/LOW mang nghĩa thứ bậc theo độ phủ. Giá trị 0 hợp lệ và thiếu dữ liệu là hai trạng thái khác nhau. `P/finai_analysis/model.py:16–51,92–129`, `foundation.py:234`.

### 8.2. Chỉ số và phương pháp

| Chủ đề | Công thức, điều kiện và cách đọc |
|---|---|
| Thu nhập và chi | Thu nhập thường xuyên tách rút mục tiêu, thu nợ và điều chỉnh. Chi tiêu tiêu dùng tách trả nợ, chuyển mục tiêu, tiết kiệm không liên kết và điều chỉnh. Đối soát tổng các bucket với tổng báo cáo. Chuyển nội bộ không phải tiêu dùng. `P/finai_analysis/foundation.py:127–188,243–288`. |
| Dòng tiền | Tính theo tháng, dùng kỳ đã đóng cho mức nền. Dòng tiền tự do tháng = thu nhập − tiêu dùng − trả nợ. Số dư dòng tiền có thể dùng để ước lượng khả năng tiết kiệm. Dữ liệu tích lũy mục tiêu hoặc giao dịch tiết kiệm mới chứng minh đã dành tiền. `P/finai_analysis/health.py:19–67`, `strategy.py:15–60`. |
| Số dư và nghĩa vụ | Thanh khoản = tổng CASH, BANK_ACCOUNT, E_WALLET, DEBIT_CARD hợp lệ. Tách tài sản đầu tư/crypto và số phải trả thẻ. Tiền còn sau nghĩa vụ 30 ngày = thanh khoản − nghĩa vụ ghi nhận. Tài sản ròng xét tài sản, phải thu, dư nợ và khả năng chồng lặp nợ liên kết với thẻ. `P/finai_analysis/foundation.py:23–37,290–415`. |
| Sức khỏe | Báo các chỉ số riêng như thu/chi trung vị, tỷ lệ chi/thu, thặng dư sau nợ, xu hướng và biến động. Theil–Sen lấy trung vị các độ dốc cặp điểm và cần 4 tháng. Biến động dùng hệ số biến thiên và cần 3 tháng. `P/finai_analysis/health.py:11–98`, `robust.py:28–34`. |
| Chi phí thiết yếu và dự phòng | Thiết yếu tháng = trung vị tiêu dùng thiết yếu các tháng đóng + khoản trả nợ tối thiểu quy đổi tháng, có xử lý tránh tính chồng danh mục nợ trong phép tính. Mốc tham chiếu 3–6 tháng = chi thiết yếu × 3 hoặc × 6. Runway = tiền thanh khoản / chi mỗi tháng trong phạm vi đủ dữ liệu. Tách tổng tiền thanh khoản và tiền thực sự đã tích lũy vào mục tiêu quỹ dự phòng. `P/finai_analysis/health.py:106–189`, `foundation.py:412–420`. |
| Chi tiêu và rủi ro | So khoản chi theo tháng hoặc cùng số ngày đã trôi qua, tách xu hướng và biến động một lần. Dùng median, MAD và quy tắc ngưỡng cho khoản chi lớn, kết hợp cảnh báo nghĩa vụ/quỹ dự phòng. Giới hạn cửa sổ recent ảnh hưởng phân tích giao dịch chi tiết. `P/finai_analysis/spending.py:25–52,86–115`, `robust.py:12–48`, `risk.py:19–99`. |
| Ngân sách | Còn lại = hạn mức − số đã chi; tính số ngày còn trong kỳ, chi theo tốc độ hiện tại, baseline danh mục hoặc nghĩa vụ sắp tới tùy phân loại. Ví dụ phép ngoại suy tuyến tính = đã chi + chi mỗi ngày × ngày còn. Đề xuất có phân bổ và phần dư có thể điều chỉnh, xét các plan chồng lấn. `P/finai_analysis/budget.py:16–45,56–112,134–192`. |
| Dự báo lõi | Mô phỏng ngày từ thanh khoản ban đầu, lịch thu/chi, nợ đến hạn, phần linh hoạt và sự kiện kịch bản. Mức cơ sở dùng trung vị theo danh mục và trừ phần đã được mô hình hóa theo lịch để hạn chế cộng hai lần. Thiếu 3 tháng thì báo phần lịch đã biết thay cho nền đầy đủ. Khoảng lịch sử chỉ đủ điều kiện từ 6 tháng. Backtest một bước so MAE và MASE theo baseline. `P/finai_analysis/forecast.py:19–66,66–177,186–237`. |
| Tiết kiệm | Khả năng cân bằng = max(0, median dòng tiền tự do). Bổ sung ngoài phần đang để dành = max(0, khả năng cân bằng − trung vị tiết kiệm đã quan sát). Mô phỏng các mức giữ tiền mới trong 90 ngày để đánh giá sức chịu đựng. Cần ít nhất 3 tháng đóng. `P/finai_analysis/strategy.py:15–69`, `__init__.py:80–91`. |
| Mục tiêu | Còn phải góp = mục tiêu − đã tích lũy. Cần góp mỗi tháng = phần còn lại / số tháng tới hạn. Tiến độ dự báo dựa trên tốc độ góp, deadline, mức ưu tiên, phần thiếu hụt và ngân lực. Nợ quá hạn có thể được ưu tiên trước phần phân bổ. `P/finai_analysis/strategy.py:217–301`. |
| Nợ | Ước tính lãi và số dư theo tháng, so trả tối thiểu, ưu tiên lãi cao và ưu tiên dư nợ nhỏ. Lãi tính trên số dư và lãi suất tháng của mô phỏng, trần 600 tháng, có báo thiếu lãi suất hoặc lịch trả. Đây là phân tích dựa trên dữ liệu đã ghi. `P/finai_analysis/strategy.py:82–203`. |

### 8.3. Kịch bản có điều kiện

- **Mất thu nhập.** `Simulator.income_loss` coi thu nhập trong kỳ bằng 0. Sau N tháng chi thiết yếu = thanh khoản − N × chi thiết yếu tháng. Chạy thêm biến thể giữ mức chi thường lệ và tính runway còn lại. Nếu có dưới ba tháng đã khép lại, chỉ báo nghĩa vụ biết được và để trống kết luận về chi phí sinh hoạt. Ví dụ minh họa, có 24 triệu thanh khoản và 7 triệu thiết yếu/tháng thì sau ba tháng còn 3 triệu, khoảng 0,4 tháng thiết yếu. `P/finai_analysis/scenario.py:106–148`.
- **Mua tài sản.** Giảm thanh khoản theo giá, tính số dư sau chi và sau nghĩa vụ đã biết, mức thấp nhất trong 90 ngày, quỹ dự phòng sau mua, khả năng trì hoãn và số tháng để dành. Quyết định mua ngay cần dữ liệu quyết định đầy đủ, min90 ≥ 0 và dự phòng tối thiểu 3 tháng theo quy ước của simulator. Thiếu nguồn quyết định cho kết quả chưa kết luận. `P/finai_analysis/scenario.py:150–202`.
- **Kịch bản khác.** Thay chi/thu hàng tháng, trả nợ sớm, tiết kiệm nhiều hơn, đổi deadline/tốc độ góp, điều chỉnh ngân sách hoặc thêm mục tiêu mới. Assumption là đầu vào của lần thử, scenario là kết quả mô phỏng của assumption. Chúng không thành giao dịch hay hạn mức động. `P/finai_analysis/scenario.py:50,71,93,205,232,244,261,280,298`.
- **Python và Gemini.** Python tính ledger, indicator, kịch bản, khả năng dữ liệu, số đã làm tròn và điều kiện kiểm. Orchestrator chọn nội dung có thể công bố, chỉ gửi chỉ số và điều kiện phù hợp cho Gemini giải thích, sau đó kiểm lại trước khi công bố. `P/finai_analysis/verify.py:36–69`, `P/finai/agent/action_agent.py:1953–2012,5735–5739,5859–6008`.

## 9. AI Gateway

1. **Pool và quota.** `gateway()` dựng pool từ `GEMINI_KEY_POOL`, quota và alias model. Single key là đường cấu hình tương thích khi không có nhóm trong pool. Gateway tách credential và nhóm quota, có thể có nhiều credential cùng nhóm. Khi model khác tên nhưng cùng quota alias, dùng chung khóa trạng thái quota theo cấu hình. Model mặc định cấu hình là `gemini-flash-lite-latest`. `P/gateway/ai_gateway.py:277–307,589–654`, `docker-compose.yml:2–12`.
2. **Admission.** `_reserve` kiểm RPM, TPM ước lượng, RPD, concurrency, cooldown; xếp theo độ tải và trọng số. `_acquire` chỉ chờ trong thời lượng hàng đợi và thời gian còn lại. Redis phối hợp reserve/update qua optimistic transaction, có khóa trong process khi dùng store cục bộ. Giới hạn ngày tính theo Pacific cho Gemini. Khi Redis bị cấu hình mà lỗi, nhánh lỗi của store xử lý như sự cố admission. `P/gateway/ai_gateway.py:104,214–264,309–386,465–502`.
3. **Retry và chuyển key.** `provider_error` phân loại quota, rate limit, timeout, transient, lỗi xác thực và nhóm khác. `_release` cập nhật cooldown/breaker ở key hoặc nhóm, `generate` giữ deadline và còn chỗ mới thử lại; có thể chọn credential khác. Đổi key trong cùng project không giải phóng quota đã cạn ở cấp project. Trong tài liệu này fallback của Gateway nghĩa là thử lại có kiểm soát, còn fallback nội dung thuộc caller. `P/gateway/ai_gateway.py:133–210,400–462,502–585`.
4. **Quan sát.** Đầu vào ước tính token để giữ chỗ. Usage hồi đáp ghi input/output, theo attempt có latency, nhóm/model, quota estimate, fallback và mã lỗi. Các module `gateway_ops.py`, `gateway_admin.py` và Spring `J/modules/admin/gateway/` hỗ trợ vận hành. Dữ liệu quản trị key có migration `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql`. `P/gateway/ai_gateway.py:65,400,554–576`, `P/gateway/gemini_models.py:17–28`.
5. **Dùng chung với OCR.** FinAI gọi `PooledGemini` qua adapter LangChain. OCR Vision gọi HTTP Gemini `generateContent`, dùng cùng Gateway khi bật và ước lượng thêm token ảnh. OCR image chép các file Gateway từ source FinAI bằng Docker multi-stage. Giá trị Redis/namespace dùng chung trong Compose cơ sở. `P/gateway/gemini_models.py:28–55`, `ai/ocr-service/app/gemini_vision.py:38–71,92,160`, `ai/ocr-service/Dockerfile:35–36`, `docker-compose.yml:1–12,68–103`.

Giới hạn thực tế gồm token dự tính trước admission, cửa sổ quota của nhà cung cấp, pool chỉ có ích nếu còn nhóm đủ quota, độ trễ retry bị chặn bởi deadline, và quyền/key cấu hình sai có thể làm cả route lỗi. Giá trị key thật và trạng thái quota của một deployment nằm ngoài bằng chứng đọc tĩnh.


## 10. Voice AI

### 10.1. Hai chế độ dùng một giao thức vận chuyển

| Chế độ | Đường xử lý |
|---|---|
| **Ghi âm để nhập Chat** | Client yêu cầu ticket mode `input`, thu microphone, gửi PCM. Khi kết thúc phát ngôn, Python gửi `turn.transcript` rồi `turn.completed`. Callback điền ô nhập, user có thể sửa và gửi như chat thông thường. `P/finai/voice/voice_ws.py:688–715`, `W/ai-assistant/voice/voiceTransport.ts:280–290,351–357`, `M/ai-assistant/screen/AiAssistantScreen.tsx:179`. |
| **Hội thoại Voice** | Client dùng mode `conversation`, bind conversation ID nếu có, STT xong chuyển transcript qua Spring `/submit`, gọi cùng FinAI chat backend. Trả kết quả có thể có action/clarification, rồi TTS cho phần được phép phát. `P/finai/voice/voice_chat.py:89–138,182–240`, `J/modules/voice/VoiceChatController.java:71–150`, `F/service/FinAiChatService.java:69–76`. |

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Web hoặc Mobile
    participant B as Spring
    participant V as FastAPI Voice WS
    participant R as Redis
    participant S as Groq Whisper
    participant T as Speechify
    U->>C: Chọn ghi âm hoặc hội thoại
    C->>B: POST /api/v1/finai/voice/tickets
    B->>V: Đăng ký vé đã gắn danh tính phiên
    V->>R: Lưu vé TTL
    B-->>C: Vé ngắn hạn
    C->>V: WS /ws/voice với subprotocol và vé
    V->>R: Tiêu thụ vé một lần, nhận lease
    V->>B: Kiểm tra phiên
    V-->>C: session.ready
    opt Hội thoại
        C->>V: chat.bind
        V->>B: bind conversation
    end
    C->>V: Frame PCM từ mic
    V->>V: Silero VAD và ghép WAV
    V->>S: Nhận dạng WAV tiếng Việt
    S-->>V: Transcript
    V-->>C: turn.transcript
    alt Ghi âm nhập Chat
        V-->>C: turn.completed
        C-->>U: Điền văn bản nháp
    else Hội thoại Voice
        V->>B: submit bằng voiceTurnId
        B->>B: Kiểm phiên, xử lý Chat hoặc quyết định proposal, lưu lượt
        B-->>V: Kết quả cấu trúc
        V-->>C: turn.chat_result
        V->>T: Tổng hợp câu được phép phát
        T-->>V: Audio theo phân đoạn
        V-->>C: Audio và trạng thái phát
        C-->>U: Phát âm thanh, hiển thị transcript
        opt Người dùng nói chen hoặc chọn ngắt
            C->>V: Audio mới hoặc turn.cancel
            V-->>C: play.stop hoặc turn.interrupted
        end
    end
```

### 10.2. Giao thức, phiên và độ trễ

- **Vé và phiên.** `VoiceTicketController.issue` xác thực user/phiên qua Spring, đăng ký nội bộ vào FastAPI. WebSocket dùng `finai.voice.v1` và vé ở subprotocol; vé ngắn hạn mặc định tối đa 30 giây, tiêu thụ bằng Redis GETDEL. Connection kiểm origin/native theo cấu hình, cấp lease theo user, kiểm phiên qua Spring, có heartbeat, giới hạn tuổi và thời gian idle. Cấu hình triển khai phải bật WS/Voice/STT và các nhánh chat/TTS cần thiết. Compose cơ sở mặc định tắt các cờ chính. `J/modules/voice/VoiceTicketController.java:66–114`, `P/finai/voice/voice_session_auth.py:68–109`, `voice_ws.py:77–108,217–285,361–474`, `docker-compose.yml:110–112,152–174`, `nginx/nginx.conf:229–244`.
- **Microphone và VAD.** Web dùng `getUserMedia`, Web Audio và worklet. Mobile dùng luồng PCM native. Transport chuẩn hóa mono PCM16 16 kHz, từng frame 512 mẫu tức 32 ms. Silero v6.2.2 ONNX tính xác suất tiếng nói trên CPU, giữ trạng thái recurrent cho stream. Dùng pre-roll để giữ đầu câu và ngưỡng bắt đầu/kết thúc khác nhau, mặc định Compose 0,50/0,35, pre-roll 320 ms, kết thúc 704 ms. PCM có giới hạn độ dài, bytes và tốc độ vào. `W/ai-assistant/voice/webVoice.tsx:22–60`, `voiceCapture.worklet.js`, `M/ai-assistant/voice/NativeVoiceScreen.tsx:38–60`, `P/finai/voice/voice_vad.py:9–112`, `voice_ws.py:608–665`.
- **STT và chuẩn hóa.** `GroqSTT.transcribe` dùng Whisper `whisper-large-v3`, vi, kiểm WAV mono PCM16 và kích thước, có prompt cấu hình. Sau STT, nhánh voice chat chuẩn hóa cụm số tiền/ngày bằng `normalize_voice` khi phù hợp. Nếu số tiền nghe thành dạng mơ hồ, cờ unresolved đi cùng request để hạn chế đề nghị sai. Transcript cung cấp cho giao diện có thể khác cách các tham số được chuẩn hóa khi xử lý. `P/finai/voice/voice_settings.py:15,78–118`, `voice_stt.py:19–44,82–98`, `voice_normalization.py:38,65–104`, `P/api/main.py:844–853`.
- **TTS.** `SpeechifyTTS` dùng `simba-3.5`, giọng cấu hình mặc định trong lớp là `an-nhien`, `vi-VN`. Luồng phát có PCM hoặc đường âm thanh phân đoạn theo khả năng kết nối, có deadline cho first audio/idle, admission và ack play.started/play.finished. Quyền playback được đối chiếu với kết quả còn visible. Rút ngắn lời thoại và chuyển dần audio giảm chờ trước đoạn phát đầu. `P/finai/voice/voice_speechify.py:27–57`, `voice_ws.py:486–531,721–812`, `voice_chat.py:221–240`, `W/ai-assistant/voice/voiceTransport.ts:242–313`.
- **Ngắt, mute, đóng.** Mic mute đặt PCM nguồn thành im lặng trên transport. Nút hoàn tất ghi âm input để VAD kết phiên đoạn. Ngắt chủ động gửi `turn.cancel`, onset tiếng nói khi đang phát có thể dừng phát và hủy generation trước. Turn/generation và ack ngăn chunk cũ phát lẫn. Đóng session dừng capture/playback và socket, server giải phóng lease. Lượt đã commit trong lịch sử tuân trạng thái DB của Spring. `W/ai-assistant/voice/voiceTransport.ts:53–59,319,351–390`, `P/finai/voice/voice_ws.py:369–408,566–665`, `J/modules/voice/VoiceChatController.java:149–168`.
- **Đồng bộ hội thoại và xác nhận.** Voice dùng cùng session, message, proposal và idempotency backend. `VoiceConversation` bind revision và proposal đang được hiển thị. Lời xác nhận/hủy được Spring parse theo mẫu xác định, kiểm trùng conversation, revision, action và entitlement của lượt assistant gần nhất rồi khóa proposal. Lời nói chung hoặc kết quả nhận dạng không khớp mẫu không tự chọn một proposal bất kỳ. `P/finai/voice/voice_chat.py:89–138`, `F/service/FinAiVoiceDecision.java:9–24`, `F/service/FinAiChatService.java:94–147`, `F/service/FinAiActionService.java:77–91`.
- **Avatar.** Client ánh xạ ready/listening/processing/speaking vào các ảnh avatar tương ứng, trạng thái kết nối/gián đoạn/lỗi và mute có điều khiển giao diện. Web có panel và waveform, Mobile có mascot và animation của screen. `W/ai-assistant/voice/webVoice.tsx:5–11,228`, `W/ai-assistant/screen/AIAssistantScreen.tsx:925–976`, `M/ai-assistant/voice/NativeVoiceScreen.tsx:11–28,253,505`.
- **Bằng chứng legacy và thử nghiệm.** `Connection.play` trong `voice_ws.py:813–826` phát event `play.mock` khi có playback thử nghiệm. Nhánh TTS hiện tại đi qua Speechify. Báo cáo chẩn đoán Edge TTS được dùng như lịch sử kỹ thuật. Native UI và cờ nhận kết nối native ở server có cấu hình riêng. Độ trễ còn phụ thuộc VAD endpoint, mạng đến STT, chat và first audio từ TTS.

## 11. Daily Briefing

1. **Nguồn.** `FinancialSnapshotService.forBriefing` đọc theo principal và zone trong transaction REPEATABLE READ. Snapshot gồm hôm qua, bảy ngày đã khép, tháng hiện tại, các tháng hoàn chỉnh và tín hiệu ngân sách/obligations/goals. `DailyBriefingService.generateInsight` có thể gửi thêm envelope dữ liệu Core nếu đọc được. `J/modules/analytics/service/FinancialSnapshotService.java:45–117`, `DailyBriefingService.java:115–149`.
2. **Tạo bản tin.** Worker mặc định kiểm mỗi 15 giây và xét tài khoản hoạt động đã bật tính năng, loại tài khoản ví trẻ, từ **05:00 giờ địa phương**. Dùng unique theo user/ngày, index một job GENERATING, cooldown và phục hồi job treo. Endpoint tạo tay chỉ mở theo điều kiện môi trường phát triển. `J/modules/analytics/service/DailyBriefingService.java:49–111,164–169`, `J/modules/analytics/controller/DailyBriefingController.java:57–66`, `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql:7–25`.
3. **Tín hiệu và Gemini.** `pick_signals` sắp tối đa ba tín hiệu theo mức khẩn và ưu tiên, có thể gồm nợ, lịch, ngân sách, khoản chi bất thường, biến động ngày, mục tiêu, dự phòng. Mỗi tín hiệu có hai hành động cho phép. Gemini chọn ID/thứ tự và `check` hoặc `plan` qua JSON. Python kiểm schema, ID đã cung cấp, không trùng và không sót cảnh báo bắt buộc. `for_storage` dùng số/câu từ dữ kiện đã dựng. `suggestedSpendVnd` được trả null trong đường lắp ghép này. `P/finai/advisor/daily_briefing.py:63–85,100,125,218–311`.
4. **Fallback và lưu.** Lỗi provider/JSON/quota dùng các lựa chọn mặc định của Python. Nếu dịch vụ Python không phản hồi hoặc dữ liệu trả về thiếu các trường bắt buộc, Spring dựng bản dự phòng bảy ngày bằng snapshot. Bản `READY` lưu `insight` JSONB. Khi đọc Today, bản tin đã lưu và các tổng lấy lúc đọc có thể phản ánh hai thời điểm nếu sổ vừa được sửa. `P/finai/advisor/daily_briefing.py:282–313`, `J/modules/analytics/service/DailyBriefingService.java:115–161,196–221`, `backend/src/main/resources/db/migration/V88__daily_financial_briefing_content.sql:1`.
5. **08:00 và chống trùng.** Ngày + 08:00 theo zone người dùng quy đổi thành `notify_at`. Worker mặc định kiểm mỗi 5 giây, chỉ gửi bản READY cùng ngày và timezone hiện hành khi user bật cả hai tùy chọn, chưa notified. Khóa hàng `FOR UPDATE … SKIP LOCKED`, ghi `NotificationInbox.Draft` với khóa theo ngày và đánh dấu `notified_at` trong cùng transaction. Đây là thông báo inbox trong ứng dụng. Đường scheduler này không gọi APNs/FCM hay Web Push trực tiếp. Nếu bản tin sẵn sàng muộn, gửi khi điều kiện đạt sau 08:00 cùng ngày. `J/modules/analytics/service/DailyBriefingService.java:59–81,172–194,230–242`.
6. **Hiển thị.** Web tải preferences/today, hiện badge, card, dữ kiện và nút mở từ thông báo/dashboard. Mobile mở modal từ trạng thái thông báo hoặc bản chưa dismiss, hiển thị thu/chi hôm qua và insight. Dismiss và lựa chọn nhận thông báo được lưu qua API. `W/financial-briefing/DailyBriefing.tsx:105–130,193–219,232–270`, `M/notifications/screen/DailyBriefing.tsx:34,100–113,139–142,180–183,233–310`.

## 12. Các mô hình phân tích độc lập

Các API analytics là chức năng riêng. Spring lấy principal từ JWT, chuyển nội bộ tới Python. `get_spending_profile` sử dụng kết quả Behavior có provenance, còn Financial Analysis Core cho Advisor có bộ dự báo mô phỏng riêng. Tên file lịch sử có thể gây nhầm: `forecaster.py:474`, `anomaly_detector.py:216` và `behavior_profiler.py:355` tái xuất hàm/lớp engine đang dùng. Xem `J/modules/analytics/controller/AiAnalyticsController.java:19–84`, `P/api/main.py:1207–1342`, `F/tool/FinAiToolExecutor.java:514–531`.

| Tính năng | Đầu vào, thuật toán thực tế và đầu ra |
|---|---|
| Forecast số dư | SQL gom dòng tiền theo ngày, xây chuỗi số dư. Prophet sau ngưỡng mặc định 28 ngày, tối đa mặc định 730 ngày lịch sử, bật mùa vụ tuần, mùa vụ năm khi đủ 730 ngày. Căn dự đoán về số dư hiện tại bằng offset; trả chuỗi dự báo, lower/upper với interval 80%, và điểm cuối tháng. Thiếu dữ liệu dùng số dư + dòng tiền ròng bình quân × số ngày, hoặc giữ số dư khi quan sát chưa đủ. `P/analytics/forecast_engine.py:24–28,62–112,142–174,177–250`. |
| Forecast chi/danh mục/mục tiêu | Tổng chi dự báo công khai dùng bình quân chi ngày × số ngày và trạng thái độ đủ. Công cụ danh mục và mục tiêu vẫn gọi hàm trong `forecaster.py`. Mục tiêu ước lượng số tháng từ phần còn thiếu chia mức để dành tháng dương. `P/analytics/forecast_engine.py:259–273`, `P/analytics/forecaster.py:270,379,422–450,474`, `P/api/main.py:1224–1281`. |
| Anomaly Detection | Từ các khoản chi, dựng feature về độ lớn, tỷ lệ so trung vị nhóm và thời gian. Isolation Forest với 100 cây, contamination mặc định 0,03, seed 42. Yêu cầu tối thiểu 30 khoản chi; kết hợp score với luật robust median/MAD, trả cờ, mức độ và giải thích. Cờ là dấu hiệu thống kê. `P/analytics/anomaly_engine.py:23,44–76,80–143,145–170`, `P/finai_analysis/robust.py:12–21`. |
| Behavior Analysis | Gom thu, chi thiết yếu/mong muốn, thực tiết kiệm hoặc cash-flow remainder theo trường, chi ăn uống, cuối tuần, cuối tháng và ban đêm. Persona gán bằng ngưỡng và vector so với archetype có sẵn; radar là điểm từ công thức. Trả profile và mức sufficiency, 50/30/20 mang vai trò đối chiếu. `P/analytics/behavior_engine.py:22–27,53–83,90,162–240`. |
| Recommendation Engine | Dùng behavior cùng giao dịch, ngân sách và dữ liệu mục tiêu/nợ hợp lệ để dựng gợi ý theo ngưỡng, thêm lý do và độ ưu tiên, sắp xếp HIGH/MEDIUM/LOW và khử trùng. Luồng endpoint sử dụng `generate_recommendations`; helper `_enhance_with_llm` còn trong file, không được gọi bởi luồng đó. `P/analytics/recommender.py:55–110,125–273,311–346`, `P/api/main.py:1329–1342`. |

Đánh giá forecast có holdout cuối chuỗi, MAE, RMSE và coverage khoảng dự báo, so với baseline kiểu naive/bình quân trượt. MAE = trung bình |sai số|, RMSE = căn bậc hai trung bình bình phương sai số. Core có backtest riêng và dùng MASE. Anomaly và Behavior có test theo fixture về điều kiện và dạng kết quả. Tập bằng chứng hiện có không cho một tỷ lệ phát hiện gian lận đã kiểm định hay độ chính xác persona theo nhãn người dùng. `P/analytics/forecast_engine.py:276–320`, `P/finai_analysis/forecast.py:199–237`, `P/tests/test_ai_analytics.py`, `P/scripts/benchmark_ai.py:75,103`.


## 13. Database, API và tính nhất quán

### 13.1. Quan hệ và migration

```mermaid
erDiagram
    USERS ||--o{ AI_CHAT_SESSIONS : owns
    AI_CHAT_SESSIONS ||--o{ AI_CHAT_MESSAGES : contains
    USERS ||--o{ FINAI_PENDING_ACTIONS : owns
    AI_CHAT_SESSIONS o|--o{ FINAI_PENDING_ACTIONS : proposes
    FINAI_PENDING_ACTIONS ||--o{ FINAI_ACTION_AUDIT_LOGS : audits
    USERS ||--o| FINANCIAL_BRIEFING_PREFERENCES : configures
    USERS ||--o{ DAILY_FINANCIAL_BRIEFINGS : receives
```

| Lớp dữ liệu | Bảng/view và migration |
|---|---|
| Hội thoại | `core.ai_chat_sessions`, `core.ai_chat_messages`. Xóa session cascade message. `V45__create_ai_chat_history_tables.sql:2–22`; `V61__create_finai_action_agent_tables.sql:44` bổ sung metadata message. |
| Proposal và audit | `core.finai_pending_actions` có user, conversation, tool, args/preview, status, expiry, khóa idempotency và kết quả. `core.finai_action_audit_logs` tham chiếu action. Xóa conversation để lại proposal với khóa session null ở DB; các điều kiện nghiệp vụ tiếp tục do service xử lý. `V61__create_finai_action_agent_tables.sql:1–44`. |
| Idempotency | `ops.idempotency_keys` unique theo key/user, trạng thái và dữ liệu replay. `V56__add_idempotency_table.sql:6–61`, `J/common/service/IdempotencyService.java:44–125`. |
| Dữ liệu tiền | `core.accounts`, `core.transactions`, `core.budgets`, `core.goals`, `core.debts`, lịch, nhóm, quỹ, ví trẻ và tham chiếu đã áp quyền. `V1__init_schema.sql:217,374,415,606,679,735,828`, `V30__add_group_funds_and_expense_sources.sql:4–14`. View `core.personal_report_entries` dùng cho phép tổng hợp có phần nhóm hợp lệ. `V74__personal_group_cost_projection.sql:2`. |
| Bản tin | `core.financial_briefing_preferences` một dòng mỗi user, `core.daily_financial_briefings` một dòng mỗi user/ngày. `V87__daily_financial_briefings.sql:1–25` và `V88__daily_financial_briefing_content.sql:1`. |
| Phiên và thông báo | `core.refresh_tokens` hỗ trợ kiểm phiên, `V1__init_schema.sql:193` và `V83__hash_refresh_tokens.sql`. Inbox thông báo và dedup dùng migration `V24__create_notifications_tables.sql:11`, `V79__notification_outbox_and_dedup.sql`. |
| Gateway vận hành | Migration `V75__ai_gateway_management.sql` cho dữ liệu quản lý Gateway. Admission online dùng Redis khi được cấu hình chia sẻ. |

Tên migration ở bảng tương đối với `backend/src/main/resources/db/migration/`. Receipt READ được Spring ký và gắn với lượt, principal, session, scope và tài nguyên. Đây là bằng chứng đi cùng response, không phải bảng giao dịch của user. Receipt quá kích thước có nhánh trả READ không kèm receipt, khiến công bố dữ kiện tương ứng phải xử lý an toàn. `F/security/FinAiReadReceiptService.java:20–39,42–86`, `F/security/FinAiReadResourceRefs.java`.

### 13.2. Endpoint chính

| Biên | Method và đường dẫn | Chủ trách nhiệm |
|---|---|---|
| Chat public | POST `/api/v1/finai/chat` | `FinAiController.chat`, `F/controller/FinAiController.java:31` |
| Hội thoại | GET `/api/v1/finai/conversations`; GET, PATCH, DELETE `/api/v1/finai/conversations/{conversationId}` | `FinAiController` :100–126. Mobile hiện có list/get/delete theo client ở `M/ai-assistant/api/finAiAgentApi.ts:207–214`. |
| Actions | GET `/api/v1/finai/actions/{actionId}`; POST hai hậu tố `/confirm`, `/cancel` | `FinAiController` :88–98 |
| Tương thích public | POST `/api/chat` hoặc `/api/v1/chat`; GET `/sessions`, GET `/sessions/{id}/messages`, DELETE `/sessions/{id}` dưới một trong hai tiền tố | `F/controller/FinAiLegacyController.java:18–51` |
| Python Chat nội bộ | POST `/api/v1/agent/chat`; POST `/api/chat` và các route session Python cũ ở `P/api/main.py:1054–1107` | `action_agent_chat` :866 và `chat_with_ai` :1107 |
| READ nội bộ | POST `/api/internal/v1/finai/tools/{toolName}` | `F/controller/FinAiInternalToolController.java:16–44` |
| Voice | POST `/api/v1/finai/voice/tickets`; WS `/ws/voice`; POST nội bộ `/api/internal/v1/voice/tickets/register`, `/api/internal/v1/voice/session/validate`, `/api/internal/v1/voice/chat/{bind,submit,status,cancel}` | `J/modules/voice/VoiceTicketController.java:35–36,66–114`, `VoiceChatController.java:37,71–150`, `P/finai/voice/voice_ws.py:217–243` |
| Briefing | GET `/api/v1/financial-briefings/today`; GET/PUT `/preferences`; PUT `/{id}/dismissal`; POST `/development/generate` trong điều kiện dev; POST nội bộ Python `/api/internal/daily-briefing` | `J/modules/analytics/controller/DailyBriefingController.java:23–75`, `P/api/main.py:1188–1205` |
| Analytics | GET `/forecast/{balance,spending,category,categories,goals}`, `/anomalies`, `/behavior/profile`, `/recommendations`; POST `/anomalies/check` dưới `/api` hoặc `/api/v1` Spring, Python gọi theo các mapping riêng | `J/modules/analytics/controller/AiAnalyticsController.java:21–84`, `P/api/main.py:1215–1342` |
| Gateway admin | `/api/v1/admin/ai-gateway` gồm overview/health/metrics, keys, quota, alerts, history, config và load tests; `/api/internal/ai-gateway` gồm snapshot/events, policy, probe/load-probe | `J/modules/admin/gateway/AdminGatewayController.java:25,53–266`, `P/gateway/gateway_admin.py:17,117,203–314` |

### 13.3. Ví dụ hợp đồng công khai

Yêu cầu POST `/api/v1/finai/chat`. Danh tính do middleware Bearer xử lý. UUID và số liệu dưới đây là dữ liệu giả lập. `F/dto/FinAiChatRequest.java:7–12`, `F/dto/FinAiChatResponse.java:6–11`, `F/service/FinAiChatService.java:293,326`.

```json
{
  "message": "Tháng này tôi chi tiêu bao nhiêu?",
  "conversationId": "00000000-0000-4000-8000-000000000001"
}
```

```json
{
  "type": "MESSAGE",
  "conversationId": "00000000-0000-4000-8000-000000000001",
  "message": "Trong tháng này, tổng chi ghi nhận là 2.350.000 ₫.",
  "clarification": null,
  "actions": []
}
```

Ví dụ rút gọn của một kết quả proposal. Backend còn có thể trả `planId`, thời điểm xác nhận/thực thi, `result` và `error` theo trạng thái. `F/dto/FinAiActionResponse.java:8–19`.

```json
{
  "type": "ACTION_REQUIRED",
  "conversationId": "00000000-0000-4000-8000-000000000001",
  "message": "Bạn kiểm tra đề xuất ghi khoản chi rồi bấm Xác nhận.",
  "actions": [{
    "actionId": "00000000-0000-4000-8000-000000000002",
    "toolName": "create_transaction",
    "title": "Ghi khoản chi",
    "status": "PENDING",
    "expiresAt": "2026-12-19T03:15:00Z"
  }]
}
```

Xác nhận dùng POST theo actionId, không cần gửi lại số tiền. `CLARIFICATION` có `draftId` và các lựa chọn tùy lượt, client gửi `draftId` + `optionId` qua Chat. Với briefing, GET preferences có thể trả `{"enabled":true,"notifyAtEight":true,"developmentTrigger":false}`. `F/controller/FinAiController.java:88`, `F/service/FinAiChatService.java:400–469`, `J/modules/analytics/controller/DailyBriefingController.java:35–51`.

Các hợp đồng cùng luồng có thể tập trình bày như sau.

- Với Voice, `POST /api/v1/finai/voice/tickets?mode=input` hoặc `mode=conversation` trả object có trường `ticket`. Vé chỉ dùng trong handshake ngắn hạn. Nội dung vé thực tế được lược bỏ ở tài liệu này. `J/modules/voice/VoiceTicketController.java:66–86,148–149`.
- Với analytics, `GET /api/v1/forecast/balance?days=30` dùng principal. Mẫu response rút gọn cho nhánh dữ liệu hạn chế là `{"status":"LIMITED_DATA","current_balance":12000000,"horizon_days":30,"forecast_points":[]}`, với mảng điểm minh họa được lược bỏ. Mỗi điểm runtime có ngày, dự báo và hai biên. `J/modules/analytics/controller/AiAnalyticsController.java:32–35`, `P/analytics/forecast_engine.py:142–173`.
- Với READ nội bộ, JSON có `contextToken` và object `arguments` như `{"summaryOnly":true}` cho `get_accounts`. Capability do Spring phát theo lượt, client public không tự tạo. Tool trả dữ liệu thuộc scope và bằng chứng theo điều kiện catalog. `F/dto/InternalToolRequest.java:7–8`, `F/controller/FinAiInternalToolController.java:24–44`.

### 13.4. Redis, transaction, đồng thời

Redis phục vụ quota/cooldown, đồng bộ admission đa process và Voice tickets/lease. Chat, proposal, audit và bản tin lưu ở PostgreSQL. Một READ tool có dấu vết về scope/thời điểm; nhiều READ HTTP trong một lượt có thể chụp ở các thời điểm khác nhau. Chat tránh giữ giao dịch DB qua lúc chờ model, rồi mở giao dịch ngắn để tái kiểm quyền, lưu hai message, tạo đề xuất và ghi replay. Xác nhận proposal khóa theo user/action, một số thao tác ngân sách kiểm optimistic version hoặc revision kỳ. Briefing dùng REPEATABLE READ cho từng lần dựng snapshot và lock ở worker gửi. `P/gateway/ai_gateway.py:214–264`, `P/finai/voice/voice_session_auth.py:68–97`, `F/service/FinAiChatService.java:189–253`, `F/service/FinAiActionExecutionService.java:30–49,104–121`, `J/modules/analytics/service/FinancialSnapshotService.java:45`, `DailyBriefingService.java:172–194`.

## 14. Mười hai tình huống để tập bảo vệ

Đây là luồng kỳ vọng khi đủ điều kiện của route. Với sản phẩm, câu trả lời cụ thể phụ thuộc dữ liệu, quyền, trạng thái hội thoại và chất lượng model.

| Câu hỏi hoặc tình huống | Intent, router và dữ liệu | Gemini, kiểm chứng và kết quả |
|---|---|---|
| 1. Tài chính là gì? | Knowledge, policy nhận dạng câu định nghĩa. Dùng prompt kiến thức/template, không cần tool số dư. `P/finai/agent/finai_intent_policy.py:324–355`, action agent :1337,5751. | Giải thích việc quản lý nguồn tiền, thu chi, tiết kiệm và nghĩa vụ bằng ví dụ chung; không gán tình trạng cá nhân. Công bố GENERAL khi hợp lệ. Action agent :5824–5851. |
| 2. Nguyên tắc 50/30/20 là gì? | Knowledge. Câu “Tỷ lệ của tôi thế nào?” là câu khác, cần profile cá nhân. Action agent :1337,1569,5751; F executor :514. | Nêu 50% nhu cầu, 30% mong muốn, 20% tiết kiệm/mục tiêu tài chính theo nguyên tắc tham khảo. Verifier ngăn biến ví dụ thành số liệu cá nhân vô căn cứ. Action agent :5824–5851. |
| 3. Số dư ví của tôi bao nhiêu? | READ, `get_accounts`, tài khoản ví trẻ có route và phạm vi riêng cho `get_child_wallet_info` hoặc view phù hợp. Action agent :784,1810,1842; F executor :486,573. | Kiểm phạm vi ví, tiền tệ và tổng; có thể dựng trả lời từ dữ kiện xác định. Spring kiểm quyền lần cuối. Action agent :2851,5798; F authorization :33. |
| 4. Tháng này tôi chi tiêu bao nhiêu? | READ, `get_financial_overview` cashflow, từ đầu tháng đến ngày hiện tại theo clock; tránh cộng trang giao dịch. Action agent :709,784,1451; F executor :618. | Dựng/diễn giải tổng chi đã ghi. Verifier ràng buộc period và metric, rồi final gate xác nhận quyền trước khi lưu. Conversation :1764,2200. |
| 5. Tôi có đủ khả năng mua laptop 15 triệu không? | ADVISOR, dùng overview và analysis. `Simulator.purchase` đưa giá 15 triệu vào sự kiện giả định, kiểm thanh khoản, nghĩa vụ, dự phòng và min90. Action agent :1876,1953; `P/finai_analysis/scenario.py:150–202`. | Gemini giải thích đánh đổi và giới hạn, verifier không chấp nhận số mới thiếu chứng cứ. Nếu mẫu chưa đủ có thể nêu tác động đã biết mà chưa kết luận khả năng mua. Action agent :5859–6008. |
| 6. Nếu mất thu nhập trong 3 tháng thì sao? | ADVISOR, scenario incomeLoss, đọc dữ liệu kỳ đóng và nghĩa vụ. `P/finai_analysis/scenario.py:106–148`. | Giải thích số dư cuối kỳ/runway theo hai mức chi nếu đủ dữ liệu, hoặc chỉ nêu nghĩa vụ đã biết. Kết quả là giả định. Action agent :5735–5739,5859–6008. |
| 7. Hãy đề xuất ngân sách tháng sau. | ADVISOR, mục đích đề xuất/phân tích. Dùng overview, những kỳ đã quan sát và dữ liệu ngân sách/danh mục cần thiết. `P/finai/agent/finai_intent_policy.py:268–313`, `P/finai_analysis/budget.py:134–192`. | Giải thích mức phân bổ có căn cứ hoặc hỏi thêm nếu dữ liệu mỏng. Yêu cầu rõ “tạo” với đối tượng và số tiền mới mở nhánh proposal WRITE theo policy. Action agent :3110,5859–6008. |
| 8. Thêm giao dịch ăn uống 50.000 đồng. | WRITE proposal `create_transaction`. Đối chiếu danh mục thu/chi và ví qua READ khi cần, lấy ngày theo policy, có thể hỏi chọn ví/danh mục nếu thiếu. Action agent :267,3110,5337. | Gemini có thể đề nghị args. Guard kiểm số tiền, kiểu và IDs; Java dựng thẻ, `PENDING`, chuỗi này chưa thực thi giao dịch. F executor :966,1036; F action service :39. |
| 9. Xác nhận đề xuất vừa tạo. | Trong Chat văn bản, nhánh policy hướng dẫn mở đúng thẻ và bấm xác nhận. Voice có quyết định riêng nếu lời nói khớp mẫu và phiên đang bind đúng proposal. Action agent :3567; F voice decision :16; F chat service :94–147. | API confirm hoặc đường Voice đã ràng buộc chạy service dưới khóa. Thành công cho COMPLETED, hết hạn/đã hủy theo trạng thái. Gemini không tham gia quyết định commit. F execution :30–49. |
| 10. Hỏi câu ngoài phạm vi, ví dụ viết một chương trình trò chơi. | OUT_OF_SCOPE; phân loại domain và policy, không mở catalog dữ liệu. `P/finai/security/chat_guard.py:242–309`. | Từ chối ngắn hoặc hướng người dùng về việc tài chính hỗ trợ. Không đọc dữ liệu cá nhân cho câu ngoài miền đơn thuần. Action agent :3440–3471,6486. |
| 11. Trò chuyện bằng Voice. | Ticket, WS, VAD, STT, bind context. Router chạy theo transcript và loại tài khoản giống Chat. `P/finai/voice/voice_ws.py:243,608–715`, `voice_chat.py:89,182`. | Verifier và Spring gate như Chat, kết quả lưu chung, Speechify chỉ phát nội dung qua nhánh playback đủ điều kiện. `voice_chat.py:221–240`. |
| 12. Tạo bản tin tài chính hằng ngày. | Trường hợp tính năng sản phẩm, worker lấy snapshot theo preference hoặc dev endpoint. Briefing không thuộc 26 tool. `J/modules/analytics/service/DailyBriefingService.java:49,90,115`, action agent :570–610. | Gemini chọn tín hiệu có sẵn, validator chọn fallback nếu cần. READY lưu JSONB, thông báo inbox từ 08:00 theo lịch. `P/finai/advisor/daily_briefing.py:282–311`, Java briefing service :172–194. |

Trong bảng, “Action agent” là `P/finai/agent/action_agent.py`, “Conversation” là `P/finai/conversation/finai_conversation.py`. Các dòng Spring rút gọn trỏ tới `F/tool/FinAiToolExecutor.java`, `F/security/FinAiFinalAuthorization.java`, `F/service/FinAiActionService.java`, `F/service/FinAiVoiceDecision.java`, `F/service/FinAiChatService.java` và `F/service/FinAiActionExecutionService.java`.

## 15. Hiệu năng, kiểm thử và hạn chế

### 15.1. Tối ưu thể hiện trong mã

- Định tuyến với danh sách con, lập READ bằng recipe, gom/tái sử dụng bằng `ReadMemo`, hạn chế kích thước payload, giữ mức tổng hợp đúng thay vì gửi cả sổ giao dịch. `P/finai/tools/finai_recipes.py:46`, `P/finai/tools/finai_planning.py:117–152`, `P/finai/security/finai_read_safety.py:165`, `P/finai/agent/action_agent.py:5679–5779`.
- Đường đơn giản, câu xã giao và một số kết quả xác định có thể dựng trực tiếp. Có lượt Gemini diễn giải đã có data với catalog rỗng. Giới hạn số vòng, attempt và thời gian chờ tránh kéo dài tùy ý. `P/finai/agent/action_agent.py:1722,1751,2851,5089–5106,5770–5779`, `P/gateway/ai_gateway.py:465–585`.
- Lõi chọn module theo ý định và dependency. Analytics dùng TTL cache, phiên bản dữ liệu, khóa theo key và semaphore fit; Voice dùng phân đoạn và giới hạn hàng đợi riêng. `P/finai_analysis/__init__.py:41–96`, `P/analytics/forecast_engine.py:24–28,177–215`, `P/analytics/analytics_runtime.py:24–63`, `P/finai/voice/voice_ws.py:121–145,670–719`.

### 15.2. Kết quả có bằng chứng lưu sẵn

| Bằng chứng | Kết quả ghi lại | Phạm vi diễn giải |
|---|---|---|
| [Unit Python](../acceptance-finai/evidence/p41-offline-final/unit.txt), [P1](../acceptance-finai/evidence/p41-offline-final/p1.txt), [Voice](../acceptance-finai/evidence/p41-offline-final/voice.txt), [Acceptance](../acceptance-finai/evidence/p41-offline-final/acceptance.txt) | Unit 949 passed, 22 skipped; P1 148 passed; Voice 119 passed, 16 skipped; acceptance 228 passed. | Các đợt offline lưu sẵn, bộ con có thể trùng. Không cộng thành tổng số test độc lập. |
| [Spring tool executor](../acceptance-finai/evidence/p4-spring/surefire/com.finance.finance.modules.finai.tool.FinAiToolExecutorTest.txt), [receipt](../acceptance-finai/evidence/p4-spring/surefire/com.finance.finance.modules.finai.security.FinAiReadReceiptServiceTest.txt), [Postgres Gateway](../acceptance-finai/evidence/p4-spring/surefire/com.finance.finance.modules.admin.gateway.GatewayPostgresIntegrationTest.txt) | Executor 31 test, receipt 4 test, đều 0 failures/errors. GatewayPostgresIntegrationTest ghi 0 test ở artifact này. | Bằng chứng JUnit ở snapshot đó; zero test không chứng minh tích hợp Gateway PostgreSQL. |
| [Router 300](../acceptance-finai/evidence/p41-offline-final/p41-offline-final-cases-metrics.json), [holdout 1](../acceptance-finai/evidence/p41-offline-final/p41-offline-final-holdout-cases-metrics.json), [holdout 2](../acceptance-finai/evidence/p41-offline-final/p41-offline-final-holdout2-cases-metrics.json), [holdout 3](../acceptance-finai/evidence/p41-offline-final/p41-offline-final-holdout3-cases-metrics.json) | 285/300 exact và 295/300 accepted ở bộ cơ sở. Holdout exact 100/100, 97/100, 81/100. false_write = 0 ở bốn bộ. Boundary P50/P95 ≈ 2,55/4,07 ms ở bộ 300 và 8,83/16,49 ms ở holdout 3. | Benchmark router cục bộ, quy đổi từ µs. Độ trễ hệ thống và tác vụ model không thuộc phép đo này. |
| [Nghiệm thu 26 tool](FINAI_26_TOOLS_FINAL_ACCEPTANCE.md) và [báo cáo hiệu năng](FINAI_FINAL_PERFORMANCE_ACCEPTANCE_REPORT.md) | Báo cáo đợt clone ghi READ 12/12 khớp oracle và SQL WRITE 70/70; báo cáo 26 tool có batch live 20 lượt provider. | Clone thật kiểm nghiệp vụ và trạng thái SQL; phân tách từng batch chạy model giả hoặc thật. Số lịch sử ở revision tương ứng. |
| [Chat V2 live](FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md) và [Minimal refs live](FINAI_MINIMAL_REFS_LIVE_BATCH_REPORT.md) | Chat V2 23 public requests, P50/P95 5.474/13.499 ms, 18/23 bị cổng giữ, dừng ở 58/120 provider attempts khi gặp 429. Minimal refs chạy 15/30 câu, 41/60 attempts, P50/P95 5,51/11,88 giây. | Hai đợt khác nhau. Có câu số liệu đúng bị giữ và độ phủ bị cắt. Không dùng số mẫu nhỏ để cam kết độ trễ production. |
| [Briefing final](FINORA_DAILY_BRIEFING_FINAL_REPORT.md) | 12/12 hồ sơ tổng hợp có dữ kiện/trạng thái kỳ vọng; 11 phản hồi model đúng hợp đồng và 1 fallback. Báo cáo clone/Compose có đối chiếu SQL, quyền, lịch và dedup. | Phạm vi là tập synthetic và phép quan sát đã ghi. Báo cáo ghi chưa nghiệm thu push trên thiết bị Mobile thật. |
| [Consolidated offline](FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md) | CONDITIONAL PASS ở Python/Spring/Web/clone offline, còn ca thiếu danh mục đứng đầu, liệt kê ngân sách và câu xác nhận bị lạc đề. | Stub qua hệ thống thật kiểm plumbing, không đo chất lượng lời đáp live của bản đó. |

**Phương pháp đọc bằng chứng.** Mock kiểm nhánh với phản hồi định trước. Offline có thể bao gồm test tĩnh, stub, oracle hoặc replay; replay dùng output Gemini đã lưu để chấm lại với 0 call. Clone chạy hạ tầng và PostgreSQL cô lập, nguồn output model phụ thuộc ca. Live gọi nhà cung cấp thật và ghi cả dispatch lỗi/retry. Code test hiện có gồm `P/tests/test_finai_26_tools.py`, `test_finai_write_gate.py`, `test_finai_analysis_core.py`, `test_finai_live_gemini.py`; test Java trong `backend/src/test/java/com/finance/finance/modules/finai/`; Web có `tests/finai-connection.spec.ts`, `tests/finai-error-contract.spec.ts`. Các ca clone và các phép đo từ báo cáo lịch sử chưa được chạy lại trong lần phân tích tài liệu này.

**Điểm mạnh và giới hạn để trình bày.** Đường ghi có approval/transaction/audit, READ có evidence và gate quyền cuối, Core xuất chỉ số kèm giới hạn dữ liệu, Gateway giới hạn chi phí và concurrency. Mặt còn mở là nhận dạng mơ hồ, tỷ lệ giữ nhầm nội dung hợp lệ ở một số batch live, số liệu đa tiền tệ chưa quy đổi trong Core, độ trễ/429 của provider, cửa sổ dữ liệu và mức kiểm thiết bị Voice thực tế. Các báo cáo cũ về pipeline Edge TTS, Gemini chấm output riêng hoặc AI viết tự do bản tin phải đọc theo mốc lịch sử. Mã hiện tại chọn Speechify cho TTS, kiểm câu trả lời bằng policy/evidence/validator trong ứng dụng và dùng lựa chọn có schema cho Briefing. Các hướng đã nêu trong các báo cáo là bổ sung mẫu ngôn ngữ tự nhiên, chứng minh thêm coverage live lẫn thiết bị hay đo nhánh giữ nhầm theo dữ kiện. Chúng được ghi như giới hạn và hướng khảo sát của đồ án. [Chat V2 live](FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md) · [Briefing final](FINORA_DAILY_BRIEFING_FINAL_REPORT.md).


## 16. Năm mươi câu hỏi phản biện

### Mục đích, kiến trúc và dữ liệu

1. **FinAI giải quyết bài toán gì?** Cho người dùng hỏi số liệu, học kiến thức và phân tích hồ sơ tài chính, đồng thời chuẩn bị thao tác ghi qua ngôn ngữ tự nhiên với xác nhận. Catalog cho thấy phạm vi chức năng. `P/finai/agent/action_agent.py:570–610,6460`.
2. **Vì sao gọi là AI Agent?** Agent có công cụ, chính sách, bộ điều phối và khả năng dùng kết quả tool để tiếp tục. Chat là kênh giao tiếp với agent. `P/finai/agent/action_agent.py:5146–5217,5479,6260`.
3. **Gemini đảm nhận việc gì?** Hiểu câu khó, chọn hàm, đề nghị args, giải thích hoặc chọn nội dung đã xác minh tùy nhánh. Java và Python giữ quyền và phép tính theo hợp đồng rõ ràng. `P/finai/agent/action_agent.py:3412,5146,5798`, `F/tool/FinAiToolExecutor.java:187,1003`.
4. **Tại sao dùng cả Spring Boot và FastAPI?** Spring nắm user và service nghiệp vụ ổn định. Python phụ trách orchestration, model adapter và analytics. Giao tiếp qua HTTP nội bộ với capability cho READ. `F/client/FinAiAgentClient.java:73`, `P/api/main.py:866`, `F/controller/FinAiInternalToolController.java:24`.
5. **Có RAG không?** Agent truy xuất dữ liệu có cấu trúc từ tool và dùng nó làm evidence cho generation. Luồng chính đã truy vết không có vector index, embedding retrieval hoặc kho tài liệu RAG. `P/finai/agent/action_agent.py:2463,5695–5709,5757`.
6. **LangChain và LangGraph khác nhau ở đây thế nào?** LangChain cấp message, adapter Gemini và bind_tools cho Action Agent. LangGraph tạo agent ReAct trong module cũ được gọi từ endpoint legacy Python. `P/gateway/gemini_models.py:28`, `P/finai/agent/action_agent.py:2528,3448`, `P/finai/agent/agent.py:4,50`, `P/api/main.py:1106`.
7. **Spring có endpoint legacy thì có chạy LangGraph không?** Public controller legacy chuyển vào FinAiChatService. Python legacy mới gọi agent cũ. `F/controller/FinAiLegacyController.java:18–31`, `P/api/main.py:1106–1164`.
8. **Web và Mobile có hai chatbot backend riêng không?** Hai client gọi chung public contract và gửi conversation ID. Chúng khác lớp HTTP, render UI và thiết bị thu âm. `W/ai-assistant/api/finAiAgentApi.ts:180–205`, `M/ai-assistant/api/finAiAgentApi.ts:127,175–188`.
9. **Có thể vẽ đường đi của một câu hỏi về số dư?** UI → Spring/JWT → Python/READ route → Spring tool quyền user → DB → Python verifier → Spring final authorization → UI. `F/service/FinAiChatService.java:156–253`, `P/finai/agent/action_agent.py:1842,2463,5798`.
10. **Docker Compose có vai trò gì?** Khai báo service, network và biến môi trường, kết nối Spring với FastAPI, OCR, Redis/DB và Nginx; demo local dùng overlay khác tên service. `docker-compose.yml:16,40,68,103,212,288,309`, `docker-compose.demo.local.yml:8,37,98,102`.

### Routing, tool, hội thoại và phân quyền

11. **Catalog có bao nhiêu tool?** 26 nghiệp vụ gồm 12 READ và 14 WRITE trong Python và Java. `request_clarification` là support function ngoài 26. `P/finai/agent/action_agent.py:570–610,5770–5774`, `F/tool/FinAiToolRegistry.java:15–324`.
12. **Function call khác một API call ở điểm nào?** Function call chứa tên và JSON args do model đề nghị. Orchestrator kiểm schema/allowlist rồi mới gọi dịch vụ hoặc chuẩn bị proposal. `P/finai/agent/action_agent.py:1521–1536,5156–5217,5337`.
13. **Một lượt gọi nhiều READ được không?** Có, qua vòng tool hoặc plan có phụ thuộc. Ví dụ giải group trước khi đọc quỹ. Có deadline, giới hạn call và memo trong lượt. `P/finai/tools/finai_planning.py:117,142,152`, `P/finai/agent/action_agent.py:5089–5217`.
14. **Gemini có được chọn bất kỳ tool nào trong 26 công cụ không?** Danh sách phụ thuộc route, policy và quyền. Runtime lọc cả tên được Gemini trả về. `P/finai/agent/action_agent.py:1842,5156,5770,6402`.
15. **Rule-based routing làm gì trước model?** Tách lexical cues, kiểu thao tác, route, scope, kỳ và nhóm metric. Nhiều câu rõ ràng có recipe sẵn. `P/finai/agent/action_agent.py:784,1842,2133`, `P/finai/conversation/finai_intent_context.py:317,376`.
16. **Khi nào Gemini làm semantic routing?** Khi lượt đáp ứng điều kiện chọn semantic và cần thêm hiểu biết ngữ nghĩa. Output được parse theo hợp đồng, scope và policy vẫn có quyền chặn. `P/finai/agent/action_agent.py:3396–3471`, `P/finai/conversation/finai_intent_context.py:658–677`.
17. **Câu có “thêm” có luôn sinh WRITE không?** Không. Gate xét phủ định, giả định, tư vấn, tường thuật hoặc mệnh đề yêu cầu hành động thật. `P/finai/agent/finai_intent_policy.py:197–268`.
18. **Hệ thống xử lý thiếu ví như thế nào?** Dùng READ để giải ID trong scope, khi không xác định an toàn có thể trả draft và lựa chọn. Spring xác thực draft và option theo revision. `P/finai/agent/action_agent.py:3110`, `F/service/FinAiChatService.java:400–469`.
19. **Hai khái niệm tổng chi và danh sách giao dịch khác gì?** Tổng là phép aggregate trên toàn bộ kỳ hợp lệ, list là tập paginated. `F/tool/FinAiToolExecutor.java:537,618,960`.
20. **“Còn tháng trước?” được hiểu dựa vào đâu?** `QueryFocus` mang scope, operation, metric và filter còn phù hợp. `contextual_read` kết hợp mốc thời gian mới với focus hợp lệ. `P/finai/conversation/finai_intent_context.py:132,309,482,548–558`.
21. **Có bao nhiêu tin nhắn được đưa vào model?** Spring lấy tối đa 20; prompt hội thoại chính dùng tối đa 5; từng nhánh có cửa sổ riêng cho xét ngữ cảnh. `F/service/FinAiChatService.java:156–178`, `P/finai/conversation/finai_conversation.py:86,596`, `P/finai/agent/action_agent.py:5061,5777`.
22. **Đổi conversation giữ ký ức cũ ở đâu?** Hệ thống tải history theo conversation ID mới. Context cũ nằm trong metadata/session cũ và chỉ xuất hiện lại khi đọc đúng session có quyền. `F/service/FinAiChatService.java:156–178,472–549`.
23. **JWT và capability READ giải quyết hai bài toán gì?** JWT là danh tính của người gọi public API. Capability ràng quyền READ nội bộ theo user, scope, phiên và hạn. `J/common/security/JwtAuthenticationFilter.java:36–84`, `F/security/FinAiContextTokenService.java:21–75`.
24. **Receipt READ có tác dụng gì?** Chứng minh READ cụ thể thuộc lượt hợp lệ và nêu tài nguyên liên quan để Spring có thể kiểm lại trước khi công bố. `F/security/FinAiReadReceiptService.java:36,58–86`, `F/security/FinAiFinalAuthorization.java:33–55`.
25. **Prompt injection gián tiếp có thể xuất hiện ở đâu và được xử lý thế nào?** Một phần mô tả giao dịch có thể chứa lời hướng dẫn. Ứng dụng chiếu dữ liệu theo trường, đánh dấu dữ liệu không tin cậy và chỉ chạy tool trên catalog/args được kiểm. `P/finai/security/finai_read_safety.py:58,107,165`, `P/finai/agent/action_agent.py:5156,5479`.
26. **Verifier khác Final Authorization Gate thế nào?** Verifier so ý nghĩa và số liệu với dữ kiện. Gate kiểm phiên, quyền hiện hành và proof theo tài nguyên trước khi lưu/trả. `P/finai/conversation/finai_conversation.py:1764,2200`, `F/security/FinAiFinalAuthorization.java:33,146`.
27. **Nếu quyền nhóm thay đổi trong lúc Gemini trả lời?** Spring kiểm lại membership và nguồn. Nội dung hoặc phần không đủ quyền có thể bị chặn; lịch sử và replay tiếp tục áp entitlement khi xem. `F/security/FinAiFinalAuthorization.java:33–55,104–126,146–179`, `F/service/FinAiChatService.java:359–389`.
28. **Gọi confirm hai lần có gì xảy ra?** Hai lần cạnh tranh cùng row lock. Lượt đến sau gặp action đã ở trạng thái cuối và không thực thi lại. `F/service/FinAiActionExecutionService.java:32–49`.
29. **EXECUTING và COMPLETED có được lưu cùng giao dịch nghiệp vụ không?** Service đặt EXECUTING trước khi gọi write và commit kết quả COMPLETED cùng thao tác. Lỗi rollback trước khi tuyến riêng ghi FAILED. `F/service/FinAiActionExecutionService.java:30–80`.
30. **Câu “xác nhận” trên Chat có tự thực thi không?** Chat văn bản hướng người dùng tới thẻ. Voice có nhánh xác nhận riêng với mẫu và action/revision đang bind. `P/finai/agent/action_agent.py:3567`, `F/service/FinAiVoiceDecision.java:16–24`, `F/service/FinAiChatService.java:94–147`.

### Core, Gateway, Voice và bằng chứng

31. **Tài sản, thanh khoản và tiền khả dụng khác nhau thế nào?** Tài sản có thể gồm khoản kém thanh khoản. Thanh khoản lấy các loại ví tiền có thể sử dụng. Sau nghĩa vụ 30 ngày trừ thêm khoản phải trả đã biết. `P/finai_analysis/foundation.py:23–25,290–382`.
32. **Thu trừ chi dương có đồng nghĩa đã tiết kiệm?** Nó là phần dư dòng tiền. Việc thật sự dành tiền cần dấu vết giao dịch tiết kiệm hoặc góp mục tiêu. `P/finai_analysis/foundation.py:165–188,269–288`, `strategy.py:15–60`.
33. **Quỹ dự phòng tính thế nào?** Chi thiết yếu/tháng nhân 3–6 tạo khoảng mục tiêu tham khảo. Runway lấy tiền thanh khoản chia chi thiết yếu. Dữ liệu quỹ mục tiêu đã góp được xem riêng. `P/finai_analysis/health.py:106–189`.
34. **Có thể kết luận nếu mới có một tháng giao dịch không?** Có thể nêu số quan sát và nghĩa vụ ghi nhận. Các phương pháp cần baseline/mức chi đại diện sẽ chỉ ra thiếu dữ liệu hoặc đưa kết quả hạn chế. `P/finai_analysis/foundation.py:28,234`, `P/finai_analysis/scenario.py:106–123`.
35. **Mất thu nhập ba tháng được tính cụ thể ra sao?** Cố định giả định thu bằng 0, lấy thanh khoản trừ ba lần chi thiết yếu tháng, và đối chiếu biến thể tiếp tục chi bình thường. `P/finai_analysis/scenario.py:106–148`.
36. **Mua laptop được kết luận ở điều kiện nào?** Cần đủ dữ liệu quyết định, tiền dự kiến không âm trong 90 ngày và dự phòng đạt ngưỡng hướng dẫn. Core còn báo phần sau nghĩa vụ, thời gian chờ và ngân sách nếu có danh mục. `P/finai_analysis/scenario.py:150–202`.
37. **Core phân biệt dự báo và giả định ra sao?** Registry gắn Kind, DataState, nguồn và phương pháp. Forecast dùng mức nền và lịch. Assumption là tham số do user/mô phỏng đặt, scenario là hệ quả có điều kiện. `P/finai_analysis/model.py:16–51`, `P/finai_analysis/scenario.py:50`.
38. **Prophet có nằm trong mọi câu tư vấn không?** Prophet chạy ở forecast balance độc lập khi đủ dữ liệu. Advisor Core có simulation theo ngày và obligations, còn forecast spending độc lập dùng bình quân quan sát. `P/analytics/forecast_engine.py:199–223,259–273`, `P/finai_analysis/forecast.py:66–117`.
39. **Anomaly có phải gian lận đã được xác nhận không?** Cờ anomaly là kết quả thống kê theo Isolation Forest và ngưỡng robust. Nó xếp giao dịch để xem lại. `P/analytics/anomaly_engine.py:105–106,121–143,158–168`.
40. **Persona có được huấn luyện thành mô hình phân cụm riêng không?** Runtime gán persona qua các ngưỡng nghiệp vụ và mẫu vector có sẵn. `P/analytics/behavior_engine.py:22–27,189–224`.
41. **Gateway chọn key thế nào?** Lọc key và group còn quota/cooldown, chấm áp lực tải theo quota/tokens/concurrency/trọng số, reserve rồi gọi. `P/gateway/ai_gateway.py:309–386,465–502`.
42. **Vì sao hai key có thể vẫn gặp 429?** Hai key cùng group có thể chia cùng giới hạn nhà cung cấp. Pool chỉ đổi được sang capacity đủ điều kiện, trong ngân sách thời gian còn lại. `P/gateway/ai_gateway.py:309–386,400–462,502–585`.
43. **OCR dùng Gateway thế nào?** OCR xây JSON ảnh/văn bản cho HTTP Gemini Vision, ước tính token ảnh và gọi chung thư viện admission/quan sát khi được bật. `ai/ocr-service/app/gemini_vision.py:38–71,160`, `ai/ocr-service/Dockerfile:35–36`.
44. **VAD khác STT thế nào?** Silero VAD tìm đoạn có tiếng nói trên PCM. Whisper trên Groq chuyển đoạn đã ghép WAV thành chữ. `P/finai/voice/voice_vad.py:16–112`, `voice_stt.py:82–98`.
45. **Ngắt lời hoạt động ra sao?** Phát hiện onset mới hoặc control cancel dừng audio cũ, đánh dấu turn/generation và trả trạng thái ngắt. `P/finai/voice/voice_ws.py:566–665`, `W/ai-assistant/voice/voiceTransport.ts:351–369`.
46. **Voice có chung lịch sử với Chat không?** Conversation mode đi qua Spring chat và session ID như Chat. Input mode chỉ điền draft. `P/finai/voice/voice_ws.py:710–715`, `J/modules/voice/VoiceChatController.java:71–132`, `F/service/FinAiChatService.java:69,267`.
47. **Gemini viết số tiền trong Daily Briefing không?** Dữ kiện tiền và ngày được Python dựng từ snapshot. Gemini chọn ID tín hiệu/hành động hợp lệ và thứ tự, rồi code định dạng kết quả lưu. `P/finai/advisor/daily_briefing.py:218–311`.
48. **08:00 là cron toàn hệ thống hay theo từng user?** Worker định kỳ đối chiếu `notify_at` tính từ 08:00 giờ địa phương của user. Điều kiện còn READY, preference và ngày hiện tại. Dedup và row lock bảo vệ lần ghi inbox. `J/modules/analytics/service/DailyBriefingService.java:49–81,172–194`.
49. **Nếu benchmark offline xanh, sản phẩm live đã đạt chưa?** Mỗi kết quả trả lời một phần khác nhau. Offline đo điều phối và verifier trong fixture; đợt live đã gặp 429 và giữ nhầm một số câu. [Bằng chứng offline](../acceptance-finai/evidence/p41-offline-final/acceptance.txt) · [Bằng chứng live](FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md).
50. **Giới hạn quan trọng nhất khi bảo vệ là gì?** Cần trình bày độ đủ của dữ liệu và phạm vi nguồn trước mỗi kết luận; thêm bối cảnh quota/độ trễ và độ phủ live. Trên đường ghi, chứng minh approval, lock và audit bằng mã hoặc artifact đã có. `P/finai_analysis/model.py:28–43`, `P/gateway/ai_gateway.py:502–585`, `F/service/FinAiActionExecutionService.java:30–80`. [Nghiệm thu 26 tool](FINAI_26_TOOLS_FINAL_ACCEPTANCE.md).
