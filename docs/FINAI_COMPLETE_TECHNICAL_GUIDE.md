# FinAI trong Finora — Tài liệu kỹ thuật bảo vệ đồ án

Bản đọc tĩnh đối chiếu workspace tại Git HEAD `139edb67`. Các kết quả kiểm thử được trích từ bằng chứng lưu sẵn với phạm vi riêng. Ví dụ API và số tiền trong bài là dữ liệu minh họa.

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

