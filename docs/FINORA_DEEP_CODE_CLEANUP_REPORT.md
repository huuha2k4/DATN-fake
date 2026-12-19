# Finora — Kiểm toán chuyên sâu mã dư và trùng lặp

**Phase 2 · Kiểm toán tĩnh · Chờ PO phê duyệt**

Phát hiện lớn nhất nằm ở ba adapter analytics Python. Sau khi nạp module, import cuối file thay thế ba hàm forecast và hai lớp profiler/anomaly bằng engine hiện hành. Các thân định nghĩa đã bị ghi đè chiếm **709 LOC vật lý**. Cộng bốn dòng import dư đã kiểm tra lại, nhóm có bằng chứng mạnh gồm **713 LOC trong 5 file**, với **0 file ứng dụng nguyên vẹn** được đề nghị xóa ngay. Giữ đường dẫn import, tên export, cấu hình và factory hiện hành. Các helper chỉ thuộc bản cũ, API legacy, UI không còn entry point và phần FinAI đang sửa có điều kiện xác minh riêng.

Một kết luận cũ cần rút lại. **verified_reply** vẫn được gọi từ publication của conversation V2. Việc xóa renderer theo giả thuyết “chỉ legacy” sẽ làm mất fallback đã xác minh bằng chứng và làm thay đổi luồng công bố. Tương tự, đối chiếu benchmark ở HEAD cho thấy nhãn “before” có thể cũng chạy engine mới. Kết quả benchmark đó cần một baseline được ghim riêng trước khi dùng làm bằng chứng hồi quy.

## 1. Phạm vi và phương pháp

Đường cơ sở lấy từ **docs/FINORA_FULL_PROJECT_CLEANUP_AUDIT.md** và các mục 9, phụ lục E của **docs/FINAI_FULL_TOOL_DATA_AUDIT.md**. Source được xét theo working tree hiện tại, gồm các file mới có vai trò runtime. HEAD lúc mở audit là **85128435d3c1186fb95ed5e2c59b184d25b72282**. Nhãn **WIP** nghĩa là đường dẫn khác HEAD hoặc chưa track tại lần quét. Kết luận liên quan phải được chạy lại trên snapshot chốt của FinAI Phase 4. Báo cáo cũ từng quan sát 1116 trực tiếp. Phase 2 dùng entry point, source và Compose, nên cờ được mô tả theo default trong source hoặc cấu hình được kiểm tra. Giá trị của deployment đang chạy và mức sử dụng của khách hàng ngoài repo vẫn chưa xác minh.

- **Java.** Lần theo import, type của field, call site và annotation ở source. Điểm vào gồm Spring Boot, controller, bean cấu hình, scheduling, event, advice và JPA/Spring Data. Classpath scan, Lombok, Jackson, repository proxy, enum serialization, native query, handler method reflection, beans điều kiện và external API đều là đường vào hợp lệ. Các dòng đếm phương thức là ước lượng theo khai báo cú pháp, gồm constructor nhìn thấy. Một overload có thể sinh nhiều cạnh hoặc dùng chữ ký không xác định tĩnh.
- **TypeScript/JavaScript.** Dùng AST từ bản TypeScript đã cài trong workspace để phân tích cả import, re-export, lazy import và require tĩnh. Đi từ Vite **index.html → src/main.tsx → App → AppScreen** và Expo **package.json → index.ts → App.tsx**. Kiểm tra biến thể nền tảng, import qua barrel, context, React JSX, cấu hình, deep link và nội bộ admin trước khi nâng hạng một ứng viên. Số hàm bao gồm callback, effect, method có thân và component. Số class là class runtime. Hai điểm vào có cây thực thi khác nhau và có một số import xuyên ứng dụng.
- **Python.** AST import/binding, decorator, FastAPI router, preflight, call tại module, cấu hình và tên export. Dùng đồ thị call theo lexical owner gần nhất, hậu tố của import, và quan hệ ghi đè theo thứ tự module. Đường dispatch theo function/tool name, Pydantic, callback, reflection, feature flag và test harness xét riêng. Gọi qua biến/registry được truy vết ở các luồng FinAI trọng yếu, với độ bao phủ giới hạn ở những điểm đọc được từ source.
- **API.** Mở rộng mapping Spring theo prefix, alias/array, verb và hằng chuỗi. Đối chiếu literal URL, template, proxy, wrapper, caller nghiệp vụ, tooling và test. Khớp đường dẫn chỉ là bằng chứng cho API candidate, nên ma trận ghi độ mạnh của verb và nơi tham chiếu. Chuẩn hóa prefix để đối chiếu wrapper có base URL, vì vậy hai alias có thể cùng hiện một dấu vết. Xác minh từng base URL trước khi bỏ alias. Spring và Python có thể công bố cùng chuỗi path trên service origin khác nhau.
- **Phạm vi thao tác.** Chỉ đọc source, Git và cấu hình. Test, build, database, Gemini, runtime 1116, Docker, deployment, harness/evidence và Git index đều nằm ngoài phạm vi thao tác. File báo cáo này là file duy nhất được ghi. Phụ lục nằm trong cùng báo cáo.

## 2. Đường đi runtime và đồ thị theo lớp

~~~mermaid
flowchart TD
  Web[Vite main → AppScreen → lazy screens] --> WebAPI[Hooks / Web API]
  Mobile[Expo index → App.tsx → tabs] --> MobileAPI[Hooks / Mobile API]
  WebAPI --> Controller[Spring controllers]
  MobileAPI --> Controller
  WebAPI --> Voice[Ticket + FastAPI WebSocket]
  MobileAPI --> Voice
  Voice --> VoiceBridge[Spring bind / submit / status / cancel]
  VoiceBridge --> Chat[FinAiChatService]
  Controller --> Chat
  Chat --> Agent[FinAiAgentClient → FastAPI main → action_agent]
  Agent --> Guard[Guard / intent policy / router]
  Guard --> Read[Internal READ tools → Spring service / repository]
  Guard --> Advisor[Analysis Core / advisor / simulation]
  Read --> Publish[Evidence / typed facts / publication]
  Advisor --> Publish
  Publish --> Authorization[Spring final authorization → persistence]
  Chat --> Proposal[Proposal → confirm → write execution]
  Controller --> Business[Account / transaction / group / OCR / reports]
  Business --> DB[(Repository / PostgreSQL)]
  Scheduler[Spring scheduler / event / seed] --> Business
  Business --> Ocr[OCR service]
  Business --> Analytics[Python analytics API → engine]
~~~

**Account, transaction, budget, goal, debt, schedule, group, child-wallet.** Client gắn API qua screen và các hook/query cache; Spring mapping → service → repository và truy vấn/transaction. Job recurring, allowance, contribution periods và thông báo đi thẳng từ annotation vào service. Group/media/realtime còn có poll, WebSocket/SSE và quyền member/child. Xóa endpoint phải xét cả giao diện desktop/mobile, kho tiền nhóm, export và hệ quả dữ liệu; phụ lục API ghi vị trí cho từng mapping.

**OCR, admin và system.** OCR upload → **OcrController → OcrService → HTTP OCR → OCR pipeline/model**. Lịch sử ảnh, receipt/transaction linkage và phân quyền media đi qua Java. Admin có các nhóm user/feedback, audit, gateway, monitoring và system health. Một số API còn được Compose/Nginx hoặc health probe sử dụng mà graph HTTP client UI không thấy. Cấp phát lại model và demo seed khác vòng đời OCR runtime.

**FinAI.** **FinAiController → FinAiChatService → FinAiAgentClient → main.action_agent_chat → run_action_chat → _run_action_chat → _publish_conversation**. **Chat và Voice hội tụ sớm**. **main.run_voice_chat:844–852** chuẩn hóa transcript và gọi **run_action_chat** với cờ Voice; xác thực ticket, admission, STT, TTS, cancel, thời hạn và sequencing nằm ở WS/bridge. Voice và Chat cùng chịu cost tooling và final authorization. Cần chia sẻ contract, bộ fixture và normalization thuần nơi giống nhau; giữ ranh giới xác nhận, kiểu response và lifecycle từng giao diện.

| Module | Runtime files | Root | Tới từ root | Tới từ root + bean Spring | Chỉ có đường test trong graph | Cạnh liên module nổi bật |
| --- | --- | --- | --- | --- | --- | --- |
| ai/ocr-service | 21 | 1 | 13 | 13 | 0 | — |
| backend | 79 | 10 | 75 | 77 | 0 | backend/audit (11), backend/user (3), backend/finai (3), backend/schedule (2), backend/auth (2), backend/account (1), backend/budget (1), backend/category (1), backend/debt (1), backend/goal (1) |
| backend/account | 16 | 1 | 16 | 16 | 0 | backend (11), backend/audit (11), backend/transaction (9), backend/system (3), backend/group (2), backend/user (1) |
| backend/admin | 47 | 10 | 32 | 34 | 0 | backend/audit (38), backend/user (24), backend (20), backend/finai (4), backend/transaction (2), backend/analytics (1), backend/ocr (1) |
| backend/analytics | 7 | 4 | 6 | 7 | 0 | backend (5), backend/schedule (5), backend/audit (3), backend/debt (3), backend/goal (3), backend/user (2), backend/notification (2), backend/transaction (2) |
| backend/audit | 20 | 1 | 19 | 20 | 1 | backend/user (1), backend (1) |
| backend/auth | 28 | 1 | 24 | 27 | 0 | backend/user (42), backend/audit (35), backend (32), backend/group (2) |
| backend/budget | 18 | 1 | 18 | 18 | 0 | backend (21), backend/audit (9), backend/category (7), backend/transaction (6), backend/user (1) |
| backend/category | 12 | 1 | 10 | 10 | 0 | backend (6), backend/audit (5), backend/user (1) |
| backend/debt | 16 | 1 | 16 | 16 | 0 | backend (19), backend/audit (10), backend/user (5), backend/account (5), backend/category (4), backend/transaction (4) |
| backend/feedback | 6 | 1 | 5 | 5 | 0 | backend/user (1), backend (1) |
| backend/finai | 39 | 3 | 37 | 37 | 0 | backend/group (74), backend (33), backend/budget (28), backend/audit (23), backend/account (20), backend/schedule (18), backend/debt (18), backend/transaction (16), backend/category (16), backend/goal (16) |
| backend/goal | 17 | 1 | 17 | 17 | 0 | backend (21), backend/category (15), backend/audit (14), backend/group (13), backend/account (8), backend/transaction (8), backend/user (1) |
| backend/group | 127 | 5 | 125 | 125 | 0 | backend (172), backend/audit (43), backend/category (40), backend/transaction (38), backend/user (32), backend/account (23), backend/notification (23), backend/ocr (6), backend/auth (2) |
| backend/notification | 32 | 3 | 30 | 32 | 1 | backend (26), backend/admin (3), backend/transaction (3), backend/user (1), backend/goal (1) |
| backend/ocr | 7 | 2 | 7 | 7 | 0 | backend (13), backend/transaction (8), backend/audit (6), backend/user (2), backend/group (2), backend/category (2), backend/account (1) |
| backend/realtime | 9 | 6 | 8 | 8 | 0 | backend/auth (4), backend/notification (2), backend (2), backend/admin (2), backend/user (2) |
| backend/schedule | 20 | 2 | 20 | 20 | 0 | backend (21), backend/audit (12), backend/account (7), backend/transaction (7), backend/user (5), backend/category (5), backend/debt (2) |
| backend/system | 7 | 2 | 6 | 6 | 0 | backend/admin (5), backend (1) |
| backend/transaction | 19 | 2 | 19 | 19 | 0 | backend/account (25), backend (24), backend/audit (10), backend/category (9), backend/ocr (2), backend/group (2), backend/user (1) |
| backend/user | 10 | 1 | 10 | 10 | 0 | backend (20), backend/audit (7), backend/auth (5), backend/group (2) |
| backend/voice | 2 | 2 | 2 | 2 | 0 | backend/finai (11), backend (9), backend/user (6), backend/auth (4) |
| frontend-app | 11 | 1 | 8 | 8 | 0 | frontend-app/group (7), frontend-app/core (6), frontend-app/auth (5), frontend-app/ai-assistant (4), frontend-app/child-wallet (3), frontend-app/onboarding (3), frontend-app/profile (3), frontend-app/accounts (2), frontend-app/notifications (2), frontend-app/add-transaction (1) |
| frontend-app/accounts | 6 | 0 | 4 | 4 | 0 | frontend-app/core (4), frontend-app (4), frontend-app/auth (1) |
| frontend-app/add-transaction | 4 | 0 | 2 | 2 | 0 | frontend-app/core (4), frontend-app/auth (2), frontend-app (2), frontend-web/core (1), frontend-app/accounts (1), frontend-app/group (1) |
| frontend-app/ai-assistant | 11 | 0 | 8 | 8 | 0 | frontend-app (8), frontend-app/auth (4), frontend-app/core (3) |
| frontend-app/auth | 9 | 0 | 9 | 9 | 0 | frontend-app (4), frontend-app/core (2), frontend-app/legal (1) |
| frontend-app/balance-forecast | 4 | 0 | 4 | 4 | 0 | frontend-app (3), frontend-app/ai-assistant (2), frontend-app/auth (1), frontend-app/core (1) |
| frontend-app/budget | 4 | 0 | 4 | 4 | 0 | frontend-app (4), frontend-app/core (3), frontend-app/add-transaction (2), frontend-app/auth (1), frontend-app/ai-assistant (1) |
| frontend-app/child-wallet | 4 | 0 | 4 | 4 | 0 | frontend-app (22), frontend-app/auth (3), frontend-app/core (3), frontend-app/group (3) |
| frontend-app/core | 16 | 0 | 13 | 13 | 0 | frontend-app/auth (5), frontend-web/core (4), frontend-app (3) |
| frontend-app/dashboard | 13 | 0 | 12 | 12 | 0 | frontend-app (28), frontend-app/auth (3), frontend-app/core (3), frontend-app/group (2), frontend-app/notifications (1), frontend-app/profile (1), frontend-app/ai-assistant (1), frontend-app/budget (1) |
| frontend-app/debts | 3 | 0 | 3 | 3 | 0 | frontend-app (9), frontend-app/core (4), frontend-app/accounts (2), frontend-app/auth (1) |
| frontend-app/goals | 11 | 0 | 10 | 10 | 0 | frontend-app (72), frontend-app/core (13), frontend-app/auth (5), frontend-app/accounts (4), frontend-app/group (2) |
| frontend-app/group | 28 | 0 | 28 | 28 | 0 | frontend-app (38), frontend-app/core (25), frontend-app/profile (8), frontend-app/auth (5), frontend-web/core (3), frontend-app/add-transaction (3), frontend-app/accounts (2), frontend-app/child-wallet (1), frontend-app/scan-invoice (1), frontend-app/ai-assistant (1) |
| frontend-app/legal | 1 | 0 | 1 | 1 | 0 | — |
| frontend-app/notifications | 5 | 0 | 5 | 5 | 0 | frontend-app/auth (3), frontend-app/group (2), frontend-app (2), frontend-app/core (1) |
| frontend-app/onboarding | 6 | 0 | 5 | 5 | 0 | frontend-app (14), frontend-app/accounts (4), frontend-app/core (2), frontend-app/auth (1), frontend-app/profile (1) |
| frontend-app/periodic-reports | 6 | 0 | 4 | 4 | 0 | frontend-app (4), frontend-app/auth (3), frontend-app/core (3), frontend-app/add-transaction (1) |
| frontend-app/profile | 15 | 0 | 13 | 13 | 0 | frontend-app (35), frontend-app/core (13), frontend-app/auth (6), frontend-app/group (1), frontend-app/notifications (1) |
| frontend-app/reminders | 4 | 0 | 2 | 2 | 0 | frontend-app/core (4), frontend-app (4), frontend-app/accounts (2), frontend-app/auth (1), frontend-app/add-transaction (1), frontend-app/debts (1) |
| frontend-app/scan-invoice | 3 | 0 | 3 | 3 | 0 | frontend-app/core (4), frontend-app/auth (2), frontend-app (2), frontend-app/add-transaction (1), frontend-app/group (1) |
| frontend-app/spending-analysis | 4 | 0 | 4 | 4 | 0 | frontend-app (5), frontend-app/auth (1), frontend-app/core (1) |
| frontend-app/transactions | 4 | 0 | 2 | 2 | 0 | frontend-app/core (4), frontend-app (3), frontend-app/accounts (2), frontend-app/add-transaction (1), frontend-app/ai-assistant (1), frontend-app/auth (1), frontend-app/group (1), frontend-app/scan-invoice (1) |
| frontend-web | 6 | 2 | 5 | 5 | 0 | frontend-web/core (5), frontend-web/financial-briefing (2), frontend-web/app (1), frontend-web/auth (1) |
| frontend-web/account-management | 4 | 0 | 4 | 4 | 0 | frontend-web/core (5), frontend-web/cash-flow-management (1) |
| frontend-web/add-transaction | 1 | 0 | 1 | 1 | 0 | frontend-web/core (3), frontend-web/account-management (2), frontend-web/auth (1), frontend-web/cash-flow-management (1), frontend-web/group (1) |
| frontend-web/admin | 37 | 0 | 36 | 36 | 0 | frontend-web/core (24), frontend-web/profile (4), frontend-web/auth (2), frontend-web (1), frontend-web/user (1) |
| frontend-web/ai-assistant | 16 | 0 | 15 | 15 | 0 | frontend-web/core (7), frontend-web/auth (2) |
| frontend-web/app | 1 | 0 | 1 | 1 | 0 | frontend-web/admin (14), frontend-web/core (5), frontend-web/onboarding (4), frontend-web/profile (4), frontend-web/account-management (3), frontend-web/auth (3), frontend-web/child-wallet (3), frontend-web/legal (3), frontend-web/ai-assistant (2), frontend-web/budget-goals (2) |
| frontend-web/auth | 10 | 0 | 10 | 10 | 0 | frontend-web (18), frontend-web/core (10), frontend-web/legal (2) |
| frontend-web/budget-goals | 4 | 0 | 3 | 3 | 0 | frontend-web/core (7), frontend-web/account-management (1), frontend-web/auth (1), frontend-web/group (1) |
| frontend-web/budget-management | 3 | 0 | 3 | 3 | 0 | frontend-web/core (6), frontend-web/cash-flow-management (1) |
| frontend-web/cash-flow-management | 3 | 0 | 3 | 3 | 0 | frontend-web/core (7), frontend-web/account-management (2), frontend-web/group (2), frontend-web/auth (1) |
| frontend-web/child-wallet | 5 | 0 | 4 | 4 | 0 | frontend-web/auth (4), frontend-web/core (4), frontend-web/group (4), frontend-web (4) |
| frontend-web/core | 32 | 0 | 29 | 29 | 0 | frontend-web/ai-assistant (4), frontend-web/child-wallet (3), frontend-web/notification (2), frontend-web/profile (2), frontend-web/account-management (2), frontend-web/budget-goals (2), frontend-web/budget-management (2), frontend-web/cash-flow-management (2), frontend-web/dashboard (2), frontend-web/debt-management (2) |
| frontend-web/dashboard | 2 | 0 | 2 | 2 | 0 | frontend-web/core (3), frontend-web/group (2), frontend-web/account-management (1), frontend-web/auth (1), frontend-web/budget-management (1), frontend-web/cash-flow-management (1), frontend-web/debt-management (1), frontend-web/financial-reports (1) |
| frontend-web/debt-management | 3 | 0 | 3 | 3 | 0 | frontend-web/core (7), frontend-web/account-management (1) |
| frontend-web/feedback | 3 | 0 | 3 | 3 | 0 | frontend-web/core (2) |
| frontend-web/financial-briefing | 2 | 0 | 2 | 2 | 0 | frontend-web/core (1) |
| frontend-web/financial-forecast | 1 | 0 | 1 | 1 | 0 | frontend-web/ai-assistant (1), frontend-web/core (1) |
| frontend-web/financial-reminders | 3 | 0 | 3 | 3 | 0 | frontend-web/core (7), frontend-web/account-management (1), frontend-web/cash-flow-management (1), frontend-web/debt-management (1) |
| frontend-web/financial-reports | 3 | 0 | 2 | 2 | 0 | frontend-web/core (6), frontend-web/account-management (1), frontend-web/auth (1), frontend-web/cash-flow-management (1), frontend-web/group (1) |
| frontend-web/group | 10 | 0 | 10 | 10 | 0 | frontend-web/core (22), frontend-web/auth (4), frontend-web/account-management (3), frontend-web/user (2), frontend-web/child-wallet (1), frontend-web/cash-flow-management (1) |
| frontend-web/invoice-ocr | 3 | 0 | 3 | 3 | 0 | frontend-web/core (6), frontend-web/account-management (2), frontend-web/auth (1), frontend-web/cash-flow-management (1), frontend-web/group (1) |
| frontend-web/legal | 6 | 0 | 5 | 5 | 0 | frontend-web/core (2) |
| frontend-web/notification | 6 | 0 | 6 | 6 | 0 | frontend-web/core (7), frontend-web/auth (3) |
| frontend-web/onboarding | 6 | 0 | 4 | 4 | 0 | frontend-web/account-management (4), frontend-web/auth (1), frontend-web/user (1) |
| frontend-web/pricing | 2 | 0 | 2 | 2 | 0 | frontend-web/core (2), frontend-web/auth (1) |
| frontend-web/profile | 8 | 0 | 6 | 6 | 0 | frontend-web/auth (4), frontend-web/core (4), frontend-web/user (3) |
| frontend-web/spending-analysis | 1 | 0 | 1 | 1 | 0 | frontend-web/core (2), frontend-web/ai-assistant (1) |
| frontend-web/user | 1 | 0 | 1 | 1 | 0 | frontend-web/core (2) |
| pfm-ai-service | 45 | 1 | 44 | 44 | 0 | pfm-ai-service/finai_analysis (17) |
| pfm-ai-service/finai_analysis | 12 | 0 | 10 | 10 | 0 | — |

Ghi nhận **8304** cạnh có vị trí, gồm import và lời gọi đã phân giải trong source/test/script. Java có **2435** call site qua receiver đã suy được type; Python có **4537** call site nội bộ/liên module. **65** file root, cùng **198** file có annotation Spring có khả năng được đăng ký. Vòng lặp import, type-only và file không đạt từ root là tín hiệu kiểm tra, không phải bằng chứng xóa. Parser TS thấy **0** diagnostic cú pháp, **0** import/require/glob chưa quyết định và **0** import nội bộ chưa resolve trong phương pháp này.

<details>
<summary>Danh sách cạnh liên module của runtime</summary>

| Nguồn | Đích | Loại cạnh | Call site hoặc import |
| --- | --- | --- | --- |
| backend | backend/account | Java import | 1 |
| backend | backend/audit | Java call | 3 |
| backend | backend/audit | Java import | 8 |
| backend | backend/auth | Java call | 1 |
| backend | backend/auth | Java import | 1 |
| backend | backend/budget | Java import | 1 |
| backend | backend/category | Java import | 1 |
| backend | backend/debt | Java import | 1 |
| backend | backend/finai | Java call | 2 |
| backend | backend/finai | Java import | 1 |
| backend | backend/goal | Java import | 1 |
| backend | backend/notification | Java import | 1 |
| backend | backend/schedule | Java import | 2 |
| backend | backend/transaction | Java import | 1 |
| backend | backend/user | Java import | 3 |
| backend/account | backend | Java import | 11 |
| backend/account | backend/audit | Java call | 8 |
| backend/account | backend/audit | Java import | 3 |
| backend/account | backend/group | Java call | 1 |
| backend/account | backend/group | Java import | 1 |
| backend/account | backend/system | Java call | 1 |
| backend/account | backend/system | Java import | 2 |
| backend/account | backend/transaction | Java call | 7 |
| backend/account | backend/transaction | Java import | 2 |
| backend/account | backend/user | Java import | 1 |
| backend/admin | backend | Java call | 1 |
| backend/admin | backend | Java import | 19 |
| backend/admin | backend/analytics | Java import | 1 |
| backend/admin | backend/audit | Java call | 14 |
| backend/admin | backend/audit | Java import | 24 |
| backend/admin | backend/finai | Java import | 4 |
| backend/admin | backend/ocr | Java import | 1 |
| backend/admin | backend/transaction | Java call | 1 |
| backend/admin | backend/transaction | Java import | 1 |
| backend/admin | backend/user | Java call | 12 |
| backend/admin | backend/user | Java import | 12 |
| backend/analytics | backend | Java import | 5 |
| backend/analytics | backend/audit | Java call | 1 |
| backend/analytics | backend/audit | Java import | 2 |
| backend/analytics | backend/debt | Java call | 1 |
| backend/analytics | backend/debt | Java import | 2 |
| backend/analytics | backend/goal | Java call | 1 |
| backend/analytics | backend/goal | Java import | 2 |
| backend/analytics | backend/notification | Java call | 1 |
| backend/analytics | backend/notification | Java import | 1 |
| backend/analytics | backend/schedule | Java call | 2 |
| backend/analytics | backend/schedule | Java import | 3 |
| backend/analytics | backend/transaction | Java call | 1 |
| backend/analytics | backend/transaction | Java import | 1 |
| backend/analytics | backend/user | Java import | 2 |
| backend/audit | backend | Java import | 1 |
| backend/audit | backend/user | Java import | 1 |
| backend/auth | backend | Java call | 15 |
| backend/auth | backend | Java import | 17 |
| backend/auth | backend/audit | Java call | 27 |
| backend/auth | backend/audit | Java import | 3 |
| backend/auth | backend/audit | Java import * | 5 |
| backend/auth | backend/group | Java call | 1 |
| backend/auth | backend/group | Java import | 1 |
| backend/auth | backend/user | Java call | 28 |
| backend/auth | backend/user | Java import | 14 |
| backend/budget | backend | Java import | 21 |
| backend/budget | backend/audit | Java call | 6 |
| backend/budget | backend/audit | Java import | 3 |
| backend/budget | backend/category | Java call | 5 |
| backend/budget | backend/category | Java import | 2 |
| backend/budget | backend/transaction | Java call | 5 |
| backend/budget | backend/transaction | Java import | 1 |
| backend/budget | backend/user | Java import | 1 |
| backend/category | backend | Java import | 6 |
| backend/category | backend/audit | Java call | 3 |
| backend/category | backend/audit | Java import | 2 |
| backend/category | backend/user | Java import | 1 |
| backend/debt | backend | Java call | 2 |
| backend/debt | backend | Java import | 17 |
| backend/debt | backend/account | Java call | 3 |
| backend/debt | backend/account | Java import | 2 |
| backend/debt | backend/audit | Java call | 7 |
| backend/debt | backend/audit | Java import | 3 |
| backend/debt | backend/category | Java call | 2 |
| backend/debt | backend/category | Java import | 2 |
| backend/debt | backend/transaction | Java call | 2 |
| backend/debt | backend/transaction | Java import | 2 |
| backend/debt | backend/user | Java call | 1 |
| backend/debt | backend/user | Java import | 4 |
| backend/feedback | backend | Java import | 1 |
| backend/feedback | backend/user | Java import | 1 |
| backend/finai | backend | Java call | 5 |
| backend/finai | backend | Java import | 15 |
| backend/finai | backend | Java import * | 13 |
| backend/finai | backend/account | Java call | 13 |
| backend/finai | backend/account | Java import | 7 |
| backend/finai | backend/analytics | Java call | 1 |
| backend/finai | backend/analytics | Java import | 1 |
| backend/finai | backend/audit | Java call | 9 |
| backend/finai | backend/audit | Java import | 9 |
| backend/finai | backend/audit | Java import * | 5 |
| backend/finai | backend/auth | Java call | 1 |
| backend/finai | backend/auth | Java import | 1 |
| backend/finai | backend/budget | Java call | 23 |
| backend/finai | backend/budget | Java import | 5 |
| backend/finai | backend/category | Java call | 14 |
| backend/finai | backend/category | Java import | 2 |
| backend/finai | backend/debt | Java call | 12 |
| backend/finai | backend/debt | Java import | 6 |
| backend/finai | backend/goal | Java call | 11 |
| backend/finai | backend/goal | Java import | 5 |
| backend/finai | backend/group | Java call | 53 |
| backend/finai | backend/group | Java import | 11 |
| backend/finai | backend/group | Java import * | 10 |
| backend/finai | backend/schedule | Java call | 11 |
| backend/finai | backend/schedule | Java import | 7 |
| backend/finai | backend/transaction | Java call | 11 |
| backend/finai | backend/transaction | Java import | 3 |
| backend/finai | backend/transaction | Java import * | 2 |
| backend/finai | backend/user | Java import | 2 |
| backend/goal | backend | Java import | 13 |
| backend/goal | backend | Java import * | 8 |
| backend/goal | backend/account | Java call | 6 |
| backend/goal | backend/account | Java import | 2 |
| backend/goal | backend/audit | Java call | 11 |
| backend/goal | backend/audit | Java import | 3 |
| backend/goal | backend/category | Java call | 13 |
| backend/goal | backend/category | Java import | 2 |
| backend/goal | backend/group | Java call | 9 |
| backend/goal | backend/group | Java import | 4 |
| backend/goal | backend/transaction | Java call | 6 |
| backend/goal | backend/transaction | Java import | 2 |
| backend/goal | backend/user | Java import | 1 |
| backend/group | backend | Java call | 28 |
| backend/group | backend | Java import | 119 |
| backend/group | backend | Java import * | 25 |
| backend/group | backend/account | Java call | 14 |
| backend/group | backend/account | Java import | 9 |
| backend/group | backend/audit | Java call | 28 |
| backend/group | backend/audit | Java import | 15 |
| backend/group | backend/auth | Java call | 1 |
| backend/group | backend/auth | Java import | 1 |
| backend/group | backend/category | Java call | 30 |
| backend/group | backend/category | Java import | 10 |
| backend/group | backend/notification | Java call | 17 |
| backend/group | backend/notification | Java import | 6 |
| backend/group | backend/ocr | Java call | 4 |
| backend/group | backend/ocr | Java import | 2 |
| backend/group | backend/transaction | Java call | 21 |
| backend/group | backend/transaction | Java import | 17 |
| backend/group | backend/user | Java call | 22 |
| backend/group | backend/user | Java import | 10 |
| backend/notification | backend | Java call | 4 |
| backend/notification | backend | Java import | 22 |
| backend/notification | backend/admin | Java call | 1 |
| backend/notification | backend/admin | Java import | 2 |
| backend/notification | backend/goal | Java import | 1 |
| backend/notification | backend/transaction | Java call | 1 |
| backend/notification | backend/transaction | Java import | 2 |
| backend/notification | backend/user | Java import | 1 |
| backend/ocr | backend | Java call | 7 |
| backend/ocr | backend | Java import | 6 |
| backend/ocr | backend/account | Java import | 1 |
| backend/ocr | backend/audit | Java call | 2 |
| backend/ocr | backend/audit | Java import | 4 |
| backend/ocr | backend/category | Java call | 1 |
| backend/ocr | backend/category | Java import | 1 |
| backend/ocr | backend/group | Java call | 1 |
| backend/ocr | backend/group | Java import | 1 |
| backend/ocr | backend/transaction | Java call | 3 |
| backend/ocr | backend/transaction | Java import | 5 |
| backend/ocr | backend/user | Java import | 2 |
| backend/realtime | backend | Java call | 1 |
| backend/realtime | backend | Java import | 1 |
| backend/realtime | backend/admin | Java call | 1 |
| backend/realtime | backend/admin | Java import | 1 |
| backend/realtime | backend/auth | Java call | 2 |
| backend/realtime | backend/auth | Java import | 2 |
| backend/realtime | backend/notification | Java import | 2 |
| backend/realtime | backend/user | Java call | 1 |
| backend/realtime | backend/user | Java import | 1 |
| backend/schedule | backend | Java call | 8 |
| backend/schedule | backend | Java import | 13 |
| backend/schedule | backend/account | Java call | 5 |
| backend/schedule | backend/account | Java import | 2 |
| backend/schedule | backend/audit | Java call | 4 |
| backend/schedule | backend/audit | Java import | 2 |
| backend/schedule | backend/audit | Java import * | 6 |
| backend/schedule | backend/category | Java call | 3 |
| backend/schedule | backend/category | Java import | 2 |
| backend/schedule | backend/debt | Java call | 1 |
| backend/schedule | backend/debt | Java import | 1 |
| backend/schedule | backend/transaction | Java call | 2 |
| backend/schedule | backend/transaction | Java import | 5 |
| backend/schedule | backend/user | Java call | 1 |
| backend/schedule | backend/user | Java import | 4 |
| backend/system | backend | Java import | 1 |
| backend/system | backend/admin | Java call | 4 |
| backend/system | backend/admin | Java import | 1 |
| backend/transaction | backend | Java call | 6 |
| backend/transaction | backend | Java import | 18 |
| backend/transaction | backend/account | Java call | 22 |
| backend/transaction | backend/account | Java import | 3 |
| backend/transaction | backend/audit | Java call | 6 |
| backend/transaction | backend/audit | Java import | 4 |
| backend/transaction | backend/category | Java call | 7 |
| backend/transaction | backend/category | Java import | 2 |
| backend/transaction | backend/group | Java call | 1 |
| backend/transaction | backend/group | Java import | 1 |
| backend/transaction | backend/ocr | Java call | 1 |
| backend/transaction | backend/ocr | Java import | 1 |
| backend/transaction | backend/user | Java import | 1 |
| backend/user | backend | Java call | 6 |
| backend/user | backend | Java import | 14 |
| backend/user | backend/audit | Java call | 4 |
| backend/user | backend/audit | Java import | 3 |
| backend/user | backend/auth | Java call | 3 |
| backend/user | backend/auth | Java import | 2 |
| backend/user | backend/group | Java call | 1 |
| backend/user | backend/group | Java import | 1 |
| backend/voice | backend | Java call | 5 |
| backend/voice | backend | Java import | 4 |
| backend/voice | backend/auth | Java call | 2 |
| backend/voice | backend/auth | Java import | 2 |
| backend/voice | backend/finai | Java call | 6 |
| backend/voice | backend/finai | Java import | 5 |
| backend/voice | backend/user | Java call | 2 |
| backend/voice | backend/user | Java import | 4 |
| frontend-app | frontend-app/accounts | TS import | 2 |
| frontend-app | frontend-app/add-transaction | TS import | 1 |
| frontend-app | frontend-app/ai-assistant | TS import | 4 |
| frontend-app | frontend-app/auth | TS import | 5 |
| frontend-app | frontend-app/balance-forecast | TS import | 1 |
| frontend-app | frontend-app/budget | TS import | 1 |
| frontend-app | frontend-app/child-wallet | TS import | 3 |
| frontend-app | frontend-app/core | TS import | 6 |
| frontend-app | frontend-app/dashboard | TS import | 1 |
| frontend-app | frontend-app/debts | TS import | 1 |
| frontend-app | frontend-app/goals | TS import | 1 |
| frontend-app | frontend-app/group | TS import | 7 |
| frontend-app | frontend-app/notifications | TS import | 2 |
| frontend-app | frontend-app/onboarding | TS import | 3 |
| frontend-app | frontend-app/periodic-reports | TS import | 1 |
| frontend-app | frontend-app/profile | TS import | 3 |
| frontend-app | frontend-app/reminders | TS import | 1 |
| frontend-app | frontend-app/scan-invoice | TS import | 1 |
| frontend-app | frontend-app/spending-analysis | TS import | 1 |
| frontend-app | frontend-app/transactions | TS import | 1 |
| frontend-app | frontend-web/core | TS import | 1 |
| frontend-app/accounts | frontend-app | TS import | 2 |
| frontend-app/accounts | frontend-app | TS require | 2 |
| frontend-app/accounts | frontend-app/auth | TS import | 1 |
| frontend-app/accounts | frontend-app/core | TS import | 4 |
| frontend-app/add-transaction | frontend-app | TS import | 2 |
| frontend-app/add-transaction | frontend-app/accounts | TS import | 1 |
| frontend-app/add-transaction | frontend-app/auth | TS import | 2 |
| frontend-app/add-transaction | frontend-app/core | TS import | 4 |
| frontend-app/add-transaction | frontend-app/group | TS import | 1 |
| frontend-app/add-transaction | frontend-web/core | TS import | 1 |
| frontend-app/ai-assistant | frontend-app | TS import | 5 |
| frontend-app/ai-assistant | frontend-app | TS require | 3 |
| frontend-app/ai-assistant | frontend-app/auth | TS import | 4 |
| frontend-app/ai-assistant | frontend-app/core | TS import | 3 |
| frontend-app/auth | frontend-app | TS import | 3 |
| frontend-app/auth | frontend-app | TS require | 1 |
| frontend-app/auth | frontend-app/core | TS import | 2 |
| frontend-app/auth | frontend-app/legal | TS import | 1 |
| frontend-app/balance-forecast | frontend-app | TS import | 1 |
| frontend-app/balance-forecast | frontend-app | TS require | 2 |
| frontend-app/balance-forecast | frontend-app/ai-assistant | TS import | 2 |
| frontend-app/balance-forecast | frontend-app/auth | TS import | 1 |
| frontend-app/balance-forecast | frontend-app/core | TS import | 1 |
| frontend-app/budget | frontend-app | TS import | 2 |
| frontend-app/budget | frontend-app | TS require | 2 |
| frontend-app/budget | frontend-app/add-transaction | TS import | 2 |
| frontend-app/budget | frontend-app/ai-assistant | TS import | 1 |
| frontend-app/budget | frontend-app/auth | TS import | 1 |
| frontend-app/budget | frontend-app/core | TS import | 3 |
| frontend-app/child-wallet | frontend-app | TS import | 6 |
| frontend-app/child-wallet | frontend-app | TS require | 16 |
| frontend-app/child-wallet | frontend-app/auth | TS import | 3 |
| frontend-app/child-wallet | frontend-app/core | TS import | 3 |
| frontend-app/child-wallet | frontend-app/group | TS import | 3 |
| frontend-app/core | frontend-app | TS import | 3 |
| frontend-app/core | frontend-app/auth | TS import | 5 |
| frontend-app/core | frontend-web/core | TS import | 3 |
| frontend-app/core | frontend-web/core | TS type | 1 |
| frontend-app/dashboard | frontend-app | TS import | 10 |
| frontend-app/dashboard | frontend-app | TS require | 18 |
| frontend-app/dashboard | frontend-app/ai-assistant | TS import | 1 |
| frontend-app/dashboard | frontend-app/auth | TS import | 3 |
| frontend-app/dashboard | frontend-app/budget | TS import | 1 |
| frontend-app/dashboard | frontend-app/core | TS import | 3 |
| frontend-app/dashboard | frontend-app/group | TS import | 2 |
| frontend-app/dashboard | frontend-app/notifications | TS import | 1 |
| frontend-app/dashboard | frontend-app/profile | TS import | 1 |
| frontend-app/debts | frontend-app | TS import | 2 |
| frontend-app/debts | frontend-app | TS require | 7 |
| frontend-app/debts | frontend-app/accounts | TS import | 2 |
| frontend-app/debts | frontend-app/auth | TS import | 1 |
| frontend-app/debts | frontend-app/core | TS import | 4 |
| frontend-app/goals | frontend-app | TS import | 17 |
| frontend-app/goals | frontend-app | TS require | 55 |
| frontend-app/goals | frontend-app/accounts | TS import | 4 |
| frontend-app/goals | frontend-app/auth | TS import | 5 |
| frontend-app/goals | frontend-app/core | TS import | 13 |
| frontend-app/goals | frontend-app/group | TS import | 2 |
| frontend-app/group | frontend-app | TS import | 21 |
| frontend-app/group | frontend-app | TS require | 17 |
| frontend-app/group | frontend-app/accounts | TS import | 2 |
| frontend-app/group | frontend-app/add-transaction | TS import | 2 |
| frontend-app/group | frontend-app/add-transaction | TS type | 1 |
| frontend-app/group | frontend-app/ai-assistant | TS import | 1 |
| frontend-app/group | frontend-app/auth | TS import | 5 |
| frontend-app/group | frontend-app/child-wallet | TS import | 1 |
| frontend-app/group | frontend-app/core | TS import | 24 |
| frontend-app/group | frontend-app/core | TS type | 1 |
| frontend-app/group | frontend-app/profile | TS import | 8 |
| frontend-app/group | frontend-app/scan-invoice | TS import | 1 |
| frontend-app/group | frontend-web/core | TS import | 3 |
| frontend-app/notifications | frontend-app | TS import | 2 |
| frontend-app/notifications | frontend-app/auth | TS import | 3 |
| frontend-app/notifications | frontend-app/core | TS import | 1 |
| frontend-app/notifications | frontend-app/group | TS import | 2 |
| frontend-app/onboarding | frontend-app | TS import | 2 |
| frontend-app/onboarding | frontend-app | TS require | 12 |
| frontend-app/onboarding | frontend-app/accounts | TS import | 4 |
| frontend-app/onboarding | frontend-app/auth | TS import | 1 |
| frontend-app/onboarding | frontend-app/core | TS import | 2 |
| frontend-app/onboarding | frontend-app/profile | TS import | 1 |
| frontend-app/periodic-reports | frontend-app | TS import | 4 |
| frontend-app/periodic-reports | frontend-app/add-transaction | TS import | 1 |
| frontend-app/periodic-reports | frontend-app/auth | TS import | 3 |
| frontend-app/periodic-reports | frontend-app/core | TS import | 3 |
| frontend-app/profile | frontend-app | TS import | 17 |
| frontend-app/profile | frontend-app | TS require | 18 |
| frontend-app/profile | frontend-app/auth | TS import | 6 |
| frontend-app/profile | frontend-app/core | TS import | 12 |
| frontend-app/profile | frontend-app/core | TS type | 1 |
| frontend-app/profile | frontend-app/group | TS import | 1 |
| frontend-app/profile | frontend-app/notifications | TS import | 1 |
| frontend-app/reminders | frontend-app | TS import | 2 |
| frontend-app/reminders | frontend-app | TS require | 2 |
| frontend-app/reminders | frontend-app/accounts | TS import | 2 |
| frontend-app/reminders | frontend-app/add-transaction | TS import | 1 |
| frontend-app/reminders | frontend-app/auth | TS import | 1 |
| frontend-app/reminders | frontend-app/core | TS import | 4 |
| frontend-app/reminders | frontend-app/debts | TS import | 1 |
| frontend-app/scan-invoice | frontend-app | TS import | 2 |
| frontend-app/scan-invoice | frontend-app/add-transaction | TS import | 1 |
| frontend-app/scan-invoice | frontend-app/auth | TS import | 2 |
| frontend-app/scan-invoice | frontend-app/core | TS import | 4 |
| frontend-app/scan-invoice | frontend-app/group | TS import | 1 |
| frontend-app/spending-analysis | frontend-app | TS import | 1 |
| frontend-app/spending-analysis | frontend-app | TS require | 4 |
| frontend-app/spending-analysis | frontend-app/auth | TS import | 1 |
| frontend-app/spending-analysis | frontend-app/core | TS import | 1 |
| frontend-app/transactions | frontend-app | TS import | 3 |
| frontend-app/transactions | frontend-app/accounts | TS import | 2 |
| frontend-app/transactions | frontend-app/add-transaction | TS import | 1 |
| frontend-app/transactions | frontend-app/ai-assistant | TS import | 1 |
| frontend-app/transactions | frontend-app/auth | TS import | 1 |
| frontend-app/transactions | frontend-app/core | TS import | 4 |
| frontend-app/transactions | frontend-app/group | TS import | 1 |
| frontend-app/transactions | frontend-app/scan-invoice | TS import | 1 |
| frontend-web | frontend-web/app | TS import | 1 |
| frontend-web | frontend-web/auth | TS import | 1 |
| frontend-web | frontend-web/core | TS import | 5 |
| frontend-web | frontend-web/financial-briefing | TS import | 2 |
| frontend-web/account-management | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/account-management | frontend-web/core | TS import | 5 |
| frontend-web/add-transaction | frontend-web/account-management | TS import | 2 |
| frontend-web/add-transaction | frontend-web/auth | TS import | 1 |
| frontend-web/add-transaction | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/add-transaction | frontend-web/core | TS import | 3 |
| frontend-web/add-transaction | frontend-web/group | TS import | 1 |
| frontend-web/admin | frontend-web | TS import | 1 |
| frontend-web/admin | frontend-web/auth | TS import | 2 |
| frontend-web/admin | frontend-web/core | TS import | 22 |
| frontend-web/admin | frontend-web/core | TS type | 2 |
| frontend-web/admin | frontend-web/profile | TS import | 4 |
| frontend-web/admin | frontend-web/user | TS import | 1 |
| frontend-web/ai-assistant | frontend-web/auth | TS import | 2 |
| frontend-web/ai-assistant | frontend-web/core | TS import | 7 |
| frontend-web/app | frontend-web/account-management | TS import | 3 |
| frontend-web/app | frontend-web/add-transaction | TS import | 1 |
| frontend-web/app | frontend-web/admin | TS import | 14 |
| frontend-web/app | frontend-web/ai-assistant | TS import | 2 |
| frontend-web/app | frontend-web/auth | TS import | 3 |
| frontend-web/app | frontend-web/budget-goals | TS import | 2 |
| frontend-web/app | frontend-web/budget-management | TS import | 2 |
| frontend-web/app | frontend-web/cash-flow-management | TS import | 2 |
| frontend-web/app | frontend-web/child-wallet | TS import | 3 |
| frontend-web/app | frontend-web/core | TS import | 5 |
| frontend-web/app | frontend-web/dashboard | TS import | 2 |
| frontend-web/app | frontend-web/debt-management | TS import | 2 |
| frontend-web/app | frontend-web/feedback | TS import | 2 |
| frontend-web/app | frontend-web/financial-forecast | TS import | 1 |
| frontend-web/app | frontend-web/financial-reminders | TS import | 2 |
| frontend-web/app | frontend-web/financial-reports | TS import | 1 |
| frontend-web/app | frontend-web/group | TS import | 2 |
| frontend-web/app | frontend-web/invoice-ocr | TS import | 2 |
| frontend-web/app | frontend-web/legal | TS import | 3 |
| frontend-web/app | frontend-web/notification | TS import | 1 |
| frontend-web/app | frontend-web/onboarding | TS import | 4 |
| frontend-web/app | frontend-web/pricing | TS import | 2 |
| frontend-web/app | frontend-web/profile | TS import | 4 |
| frontend-web/app | frontend-web/spending-analysis | TS import | 1 |
| frontend-web/auth | frontend-web | TS import | 18 |
| frontend-web/auth | frontend-web/core | TS export | 1 |
| frontend-web/auth | frontend-web/core | TS import | 9 |
| frontend-web/auth | frontend-web/legal | TS import | 2 |
| frontend-web/budget-goals | frontend-web/account-management | TS import | 1 |
| frontend-web/budget-goals | frontend-web/auth | TS import | 1 |
| frontend-web/budget-goals | frontend-web/core | TS import | 7 |
| frontend-web/budget-goals | frontend-web/group | TS import | 1 |
| frontend-web/budget-management | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/budget-management | frontend-web/core | TS import | 6 |
| frontend-web/cash-flow-management | frontend-web/account-management | TS import | 2 |
| frontend-web/cash-flow-management | frontend-web/auth | TS import | 1 |
| frontend-web/cash-flow-management | frontend-web/core | TS import | 7 |
| frontend-web/cash-flow-management | frontend-web/group | TS import | 2 |
| frontend-web/child-wallet | frontend-web | TS import | 4 |
| frontend-web/child-wallet | frontend-web/auth | TS import | 4 |
| frontend-web/child-wallet | frontend-web/core | TS import | 4 |
| frontend-web/child-wallet | frontend-web/group | TS import | 4 |
| frontend-web/core | frontend-web | TS import | 1 |
| frontend-web/core | frontend-web/account-management | TS import | 2 |
| frontend-web/core | frontend-web/add-transaction | TS import | 1 |
| frontend-web/core | frontend-web/ai-assistant | TS import | 4 |
| frontend-web/core | frontend-web/auth | TS import | 1 |
| frontend-web/core | frontend-web/budget-goals | TS import | 2 |
| frontend-web/core | frontend-web/budget-management | TS import | 2 |
| frontend-web/core | frontend-web/cash-flow-management | TS import | 2 |
| frontend-web/core | frontend-web/child-wallet | TS import | 3 |
| frontend-web/core | frontend-web/dashboard | TS import | 2 |
| frontend-web/core | frontend-web/debt-management | TS import | 2 |
| frontend-web/core | frontend-web/financial-forecast | TS import | 1 |
| frontend-web/core | frontend-web/financial-reminders | TS import | 2 |
| frontend-web/core | frontend-web/financial-reports | TS import | 1 |
| frontend-web/core | frontend-web/group | TS import | 2 |
| frontend-web/core | frontend-web/notification | TS import | 2 |
| frontend-web/core | frontend-web/profile | TS import | 2 |
| frontend-web/core | frontend-web/spending-analysis | TS import | 1 |
| frontend-web/dashboard | frontend-web/account-management | TS import | 1 |
| frontend-web/dashboard | frontend-web/auth | TS import | 1 |
| frontend-web/dashboard | frontend-web/budget-management | TS import | 1 |
| frontend-web/dashboard | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/dashboard | frontend-web/core | TS import | 3 |
| frontend-web/dashboard | frontend-web/debt-management | TS import | 1 |
| frontend-web/dashboard | frontend-web/financial-reports | TS import | 1 |
| frontend-web/dashboard | frontend-web/group | TS import | 2 |
| frontend-web/debt-management | frontend-web/account-management | TS import | 1 |
| frontend-web/debt-management | frontend-web/core | TS import | 7 |
| frontend-web/feedback | frontend-web/core | TS import | 2 |
| frontend-web/financial-briefing | frontend-web/core | TS import | 1 |
| frontend-web/financial-forecast | frontend-web/ai-assistant | TS import | 1 |
| frontend-web/financial-forecast | frontend-web/core | TS import | 1 |
| frontend-web/financial-reminders | frontend-web/account-management | TS import | 1 |
| frontend-web/financial-reminders | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/financial-reminders | frontend-web/core | TS import | 7 |
| frontend-web/financial-reminders | frontend-web/debt-management | TS import | 1 |
| frontend-web/financial-reports | frontend-web/account-management | TS import | 1 |
| frontend-web/financial-reports | frontend-web/auth | TS import | 1 |
| frontend-web/financial-reports | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/financial-reports | frontend-web/core | TS import | 6 |
| frontend-web/financial-reports | frontend-web/group | TS import | 1 |
| frontend-web/group | frontend-web/account-management | TS import | 2 |
| frontend-web/group | frontend-web/account-management | TS type | 1 |
| frontend-web/group | frontend-web/auth | TS import | 4 |
| frontend-web/group | frontend-web/cash-flow-management | TS type | 1 |
| frontend-web/group | frontend-web/child-wallet | TS import | 1 |
| frontend-web/group | frontend-web/core | TS import | 22 |
| frontend-web/group | frontend-web/user | TS import | 2 |
| frontend-web/invoice-ocr | frontend-web/account-management | TS import | 2 |
| frontend-web/invoice-ocr | frontend-web/auth | TS import | 1 |
| frontend-web/invoice-ocr | frontend-web/cash-flow-management | TS import | 1 |
| frontend-web/invoice-ocr | frontend-web/core | TS import | 6 |
| frontend-web/invoice-ocr | frontend-web/group | TS import | 1 |
| frontend-web/legal | frontend-web/core | TS import | 2 |
| frontend-web/notification | frontend-web/auth | TS import | 3 |
| frontend-web/notification | frontend-web/core | TS import | 7 |
| frontend-web/onboarding | frontend-web/account-management | TS import | 4 |
| frontend-web/onboarding | frontend-web/auth | TS import | 1 |
| frontend-web/onboarding | frontend-web/user | TS import | 1 |
| frontend-web/pricing | frontend-web/auth | TS import | 1 |
| frontend-web/pricing | frontend-web/core | TS import | 2 |
| frontend-web/profile | frontend-web/auth | TS import | 4 |
| frontend-web/profile | frontend-web/core | TS import | 4 |
| frontend-web/profile | frontend-web/user | TS import | 3 |
| frontend-web/spending-analysis | frontend-web/ai-assistant | TS import | 1 |
| frontend-web/spending-analysis | frontend-web/core | TS import | 2 |
| frontend-web/user | frontend-web/core | TS import | 2 |
| pfm-ai-service | pfm-ai-service/finai_analysis | Python call | 9 |
| pfm-ai-service | pfm-ai-service/finai_analysis | Python import | 8 |

</details>

<details>
<summary>Spring controller → service/repository — các receiver giải được</summary>

| Nguồn | Handler gần nhất | Lời gọi | Type đích | Method |
| --- | --- | --- | --- | --- |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:44` | getAccountTypes | accountService.getAccountTypes | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | getAccountTypes |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:66` | createAccount | accountService.createAccount | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | createAccount |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:88` | getAccounts | accountService.getAccounts | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | getAccounts |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:109` | getAccountById | accountService.getAccountById | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | getAccountById |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:129` | updateAccount | accountService.updateAccount | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | updateAccount |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:151` | deleteAccount | accountService.deleteAccount | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | deleteAccount |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:172` | getAccountsSummary | accountService.getAccountsSummary | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | getAccountsSummary |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:195` | adjustBalance | accountService.adjustBalance | `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | adjustBalance |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:32` | getDashboardOverview | adminService.getDashboardOverview | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getDashboardOverview |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:45` | listUsers | adminService.listUsers | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listUsers |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:53` | updateUser | adminService.updateUser | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | updateUser |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:59` | toggleBlockUser | adminService.toggleBlockUser | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | toggleBlockUser |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:65` | deleteUser | adminService.deleteUser | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | deleteUser |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:72` | getRoles | adminService.getRoleStatistics | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getRoleStatistics |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:78` | getSystemCategories | adminService.getSystemCategories | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getSystemCategories |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:84` | createSystemCategory | adminService.createSystemCategory | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | createSystemCategory |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:91` | updateSystemCategory | adminService.updateSystemCategory | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | updateSystemCategory |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:96` | deleteSystemCategory | adminService.deleteSystemCategory | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | deleteSystemCategory |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:103` | getOcrOverview | adminService.getOcrOverview | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getOcrOverview |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:113` | listOcrReceipts | adminService.listOcrReceipts | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listOcrReceipts |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:119` | getAnalyticsOverview | adminService.getAnalyticsOverview | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getAnalyticsOverview |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:131` | listFeedbacks | adminService.listFeedbacks | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listFeedbacks |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:140` | replyFeedback | adminService.replyFeedback | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | replyFeedback |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:151` | listBroadcastLogs | broadcasts.history | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminBroadcastService.java` | history |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:158` | broadcastNotification | broadcasts.enqueue | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminBroadcastService.java` | enqueue |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:164` | listNotificationTemplates | adminService.listNotificationTemplates | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listNotificationTemplates |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:172` | updateNotificationTemplate | adminService.updateNotificationTemplate | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | updateNotificationTemplate |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:179` | toggleNotificationTemplate | adminService.toggleNotificationTemplate | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | toggleNotificationTemplate |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:191` | listAuditLogs | adminService.listAuditLogs | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listAuditLogs |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:198` | getSystemHealth | adminService.getSystemHealth | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getSystemHealth |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:206` | listSettings | adminService.listSettings | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listSettings |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:215` | updateSetting | adminService.updateSetting | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | updateSetting |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:224` | listAiSessions | adminService.listAiSessions | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | listAiSessions |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:230` | getAiStats | adminService.getAiAdminStats | `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java` | getAiAdminStats |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java:35` | unlock | viewerService.unlock | `backend/src/main/java/com/finance/finance/modules/audit/service/SystemAuditViewerService.java` | unlock |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java:49` | listLogs | viewerService.listLogs | `backend/src/main/java/com/finance/finance/modules/audit/service/SystemAuditViewerService.java` | listLogs |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:29` | behavior | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:35` | balance | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:41` | spending | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:47` | category | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:54` | categories | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:60` | goals | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:66` | anomalies | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:75` | check | client.post | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | post |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:80` | recommendations | client.get | `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | get |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:41` | today | service.today | `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | today |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:48` | preferences | service.preferences | `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | preferences |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:54` | preferences | service.updatePreferences | `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | updatePreferences |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:62` | generate | service.generateForDevelopment | `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | generateForDevelopment |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:72` | dismiss | service.dismiss | `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | dismiss |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:60` | sendRegisterOtp | authService.sendRegistrationOtp | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | sendRegistrationOtp |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:84` | verifyRegisterOtp | authService.verifyRegistrationOtp | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | verifyRegistrationOtp |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:104` | register | authService.register | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | register |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:126` | login | authService.login | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | login |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:147` | loginWithGoogle | authService.authenticateWithGoogle | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | authenticateWithGoogle |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:172` | logout | authService.logout | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | logout |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:189` | getActiveDevices | authService.getSessionOverview | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | getSessionOverview |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:218` | refresh | authService.refreshToken | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | refreshToken |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:218` | refresh | authService.refreshToken | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | refreshToken |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:238` | forgotPassword | authService.forgotPassword | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | forgotPassword |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:268` | verifyResetOtp | authService.verifyPasswordResetOtp | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | verifyPasswordResetOtp |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:283` | resetPassword | authService.resetPassword | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | resetPassword |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:300` | verifyEmail | authService.verifyEmail | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | verifyEmail |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:318` | resendVerification | authService.resendVerification | `backend/src/main/java/com/finance/finance/modules/auth/service/AuthService.java` | resendVerification |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:47` | createBudget | budgetService.createBudget | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | createBudget |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:69` | addCategoryBudgetForMonth | budgetService.addCategoryBudgetForMonth | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | addCategoryBudgetForMonth |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:93` | getBudgets | budgetService.getBudgets | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | getBudgets |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:113` | getBudgetById | budgetService.getBudgetById | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | getBudgetById |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:133` | updateBudget | budgetService.updateBudget | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | updateBudget |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:154` | deleteBudget | budgetService.deleteBudget | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | deleteBudget |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:177` | addBudgetItem | budgetService.addBudgetItem | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | addBudgetItem |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:200` | updateBudgetItem | budgetService.updateBudgetItem | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | updateBudgetItem |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:222` | deleteBudgetItem | budgetService.deleteBudgetItem | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | deleteBudgetItem |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:241` | getBudgetsSummary | budgetService.getBudgetsSummary | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | getBudgetsSummary |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:39` | createCategory | categoryService.createCategory | `backend/src/main/java/com/finance/finance/modules/category/service/CategoryService.java` | createCategory |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:56` | getCategories | categoryService.getCategories | `backend/src/main/java/com/finance/finance/modules/category/service/CategoryService.java` | getCategories |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:71` | getCategoryById | categoryService.getCategoryById | `backend/src/main/java/com/finance/finance/modules/category/service/CategoryService.java` | getCategoryById |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:87` | updateCategory | categoryService.updateCategory | `backend/src/main/java/com/finance/finance/modules/category/service/CategoryService.java` | updateCategory |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:103` | deleteCategory | categoryService.deleteCategory | `backend/src/main/java/com/finance/finance/modules/category/service/CategoryService.java` | deleteCategory |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:46` | createDebt | debtService.createDebt | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | createDebt |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:66` | getDebts | debtService.getDebts | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | getDebts |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:84` | getDebtById | debtService.getDebtById | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | getDebtById |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:103` | updateDebt | debtService.updateDebt | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | updateDebt |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:122` | deleteDebt | debtService.deleteDebt | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | deleteDebt |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:144` | recordPayment | debtService.recordPayment | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | recordPayment |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:163` | getPaymentSchedule | debtService.getPaymentSchedule | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | getPaymentSchedule |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:180` | getSummary | debtService.getSummary | `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | getSummary |
| `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java:30` | sendFeedback | userFeedbackService.sendFeedback | `backend/src/main/java/com/finance/finance/modules/feedback/service/UserFeedbackService.java` | sendFeedback |
| `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java:37` | getMyFeedbacks | userFeedbackService.getMyFeedbacks | `backend/src/main/java/com/finance/finance/modules/feedback/service/UserFeedbackService.java` | getMyFeedbacks |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:35` | chat | FinAiP0Trace.start | `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | start |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:43` | chat | FinAiP0Trace.failure | `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | failure |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:46` | chat | FinAiP0Trace.stage | `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | stage |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:61` | chatRequest | idempotencyService.check | `backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java` | check |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:64` | chatRequest | IdempotencyService.IdempotencyConflictException | `backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java` | IdempotencyConflictException |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:67` | chatRequest | chatService.replay | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | replay |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:72` | chatRequest | chatService.chat | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | chat |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:80` | chatRequest | idempotencyService.markFailed | `backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java` | markFailed |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:90` | confirm | actionService.confirm | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java` | confirm |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:94` | cancel | actionService.cancel | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java` | cancel |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:98` | getAction | actionService.get | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java` | get |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:102` | conversations | chatService.listSessions | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | listSessions |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:110` | conversation | chatService.getConversation | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | getConversation |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:115` | deleteConversation | chatService.deleteConversation | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | deleteConversation |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:29` | execute | FinAiP0Trace.join | `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | join |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:32` | execute | tokens.verify | `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java` | verify |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:34` | execute | executor.verifyReadScope | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | verifyReadScope |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:35` | execute | executor.verifyReadResource | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | verifyReadResource |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:36` | execute | executor.executeRead | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | executeRead |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:37` | execute | tokens.verify | `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java` | verify |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:38` | execute | executor.verifyReadScope | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | verifyReadScope |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:39` | execute | executor.verifyReadResource | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | verifyReadResource |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:40` | execute | tokens.verify | `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java` | verify |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:41` | execute | readResources.withReceipt | `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadResourceRefs.java` | withReceipt |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:50` | execute | FinAiP0Trace.failure | `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | failure |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:53` | execute | FinAiP0Trace.tool | `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | tool |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:27` | chat | service.chat | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | chat |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:35` | sessions | service.listSessions | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | listSessions |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:42` | messages | service.getConversation | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | getConversation |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:49` | delete | service.deleteConversation | `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | deleteConversation |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:49` | createGoal | goalService.createGoal | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | createGoal |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:62` | getGoals | goalService.getGoals | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | getGoals |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:75` | getGoalById | goalService.getGoalById | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | getGoalById |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:89` | updateGoal | goalService.updateGoal | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | updateGoal |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:102` | deleteGoal | goalService.deleteGoal | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | deleteGoal |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:119` | contribute | goalService.contribute | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | contribute |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:136` | withdraw | goalService.withdraw | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | withdraw |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:150` | completeGoal | goalService.completeGoal | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | completeGoal |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:162` | getGoalsSummary | goalService.getGoalsSummary | `backend/src/main/java/com/finance/finance/modules/goal/service/GoalService.java` | getGoalsSummary |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:63` | createGroup | groupService.createGroup | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | createGroup |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:71` | getGroups | groupService.getGroups | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | getGroups |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:79` | getFund | groupFundService.getFund | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | getFund |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:88` | contributeToFund | groupFundService.contribute | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | contribute |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:94` | getFundContributions | groupFundService.getContributions | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | getContributions |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:106` | getMonthlyStatistics | groupFundService.getMonthlyStatistics | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | getMonthlyStatistics |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:112` | getFinanceConfig | financeConfigService.get | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFinanceConfigService.java` | get |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:119` | updateFinanceConfig | financeConfigService.update | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFinanceConfigService.java` | update |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:129` | createContributionPeriod | contributionPeriodService.create | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | create |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:135` | listContributionPeriods | contributionPeriodService.list | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | list |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:142` | previewContributionPeriod | contributionPeriodService.preview | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | preview |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:148` | getActiveContributionPeriod | contributionPeriodService.getActive | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | getActive |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:155` | getContributionPeriod | contributionPeriodService.get | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | get |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:161` | closeContributionPeriod | contributionPeriodService.close | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | close |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:171` | submitExternalContribution | groupFundService.submitExternalContribution | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | submitExternalContribution |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:177` | remindContributionPeriod | contributionPeriodService.remind | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | remind |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:185` | adjustContributionObligation | contributionPeriodService.adjust | `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodService.java` | adjust |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:191` | confirmContribution | groupFundService.confirmContribution | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | confirmContribution |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:198` | rejectContribution | groupFundService.rejectContribution | `backend/src/main/java/com/finance/finance/modules/group/service/GroupFundService.java` | rejectContribution |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:205` | listFundReimbursements | fundReimbursementService.list | `backend/src/main/java/com/finance/finance/modules/group/service/FundReimbursementService.java` | list |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:214` | reimburseFromFund | fundReimbursementService.reimburse | `backend/src/main/java/com/finance/finance/modules/group/service/FundReimbursementService.java` | reimburse |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:221` | reimbursementHistory | fundReimbursementService.history | `backend/src/main/java/com/finance/finance/modules/group/service/FundReimbursementService.java` | history |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:230` | authorizeReimbursementWallet | fundReimbursementService.authorizeWallet | `backend/src/main/java/com/finance/finance/modules/group/service/FundReimbursementService.java` | authorizeWallet |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:238` | getGroupDetail | groupService.getGroupDetail | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | getGroupDetail |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:247` | updateGroup | groupService.updateGroup | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | updateGroup |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:255` | deleteGroup | groupService.deleteGroup | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | deleteGroup |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:264` | toggleGroupNotification | groupService.toggleGroupNotification | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | toggleGroupNotification |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:276` | leaveGroup | groupService.leaveGroup | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | leaveGroup |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:285` | addMember | groupService.inviteMember | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | inviteMember |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:292` | getPendingInvitations | groupService.getPendingInvitations | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | getPendingInvitations |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:300` | acceptInvitation | groupService.acceptInvitation | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | acceptInvitation |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:308` | rejectInvitation | groupService.rejectInvitation | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | rejectInvitation |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:316` | getMembers | groupService.getMembers | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | getMembers |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:325` | getMember | groupService.getMember | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | getMember |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:335` | updateMember | groupService.updateMember | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | updateMember |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:344` | removeMember | groupService.removeMember | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | removeMember |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:351` | getSentPendingInvitations | groupService.getSentPendingInvitations | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | getSentPendingInvitations |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:357` | cancelInvitation | groupService.cancelInvitation | `backend/src/main/java/com/finance/finance/modules/group/service/GroupService.java` | cancelInvitation |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:372` | createExpense | expenseService.createExpense | `backend/src/main/java/com/finance/finance/modules/group/service/GroupExpenseService.java` | createExpense |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:381` | getExpenses | expenseService.getExpenses | `backend/src/main/java/com/finance/finance/modules/group/service/GroupExpenseService.java` | getExpenses |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:390` | getExpense | expenseService.getExpense | `backend/src/main/java/com/finance/finance/modules/group/service/GroupExpenseService.java` | getExpense |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:400` | updateExpense | expenseService.updateExpense | `backend/src/main/java/com/finance/finance/modules/group/service/GroupExpenseService.java` | updateExpense |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:409` | deleteExpense | expenseService.deleteExpense | `backend/src/main/java/com/finance/finance/modules/group/service/GroupExpenseService.java` | deleteExpense |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:417` | getBalances | expenseService.getBalances | `backend/src/main/java/com/finance/finance/modules/group/service/GroupExpenseService.java` | getBalances |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:431` | createSettlement | settlementService.createSettlement | `backend/src/main/java/com/finance/finance/modules/group/service/GroupSettlementService.java` | createSettlement |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:441` | getSettlements | settlementService.getSettlements | `backend/src/main/java/com/finance/finance/modules/group/service/GroupSettlementService.java` | getSettlements |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:451` | confirmSettlement | settlementService.confirmSettlement | `backend/src/main/java/com/finance/finance/modules/group/service/GroupSettlementService.java` | confirmSettlement |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:461` | rejectSettlement | settlementService.rejectSettlement | `backend/src/main/java/com/finance/finance/modules/group/service/GroupSettlementService.java` | rejectSettlement |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:468` | cancelSettlement | settlementService.cancelSettlement | `backend/src/main/java/com/finance/finance/modules/group/service/GroupSettlementService.java` | cancelSettlement |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:480` | createComment | commentService.createComment | `backend/src/main/java/com/finance/finance/modules/group/service/CommentService.java` | createComment |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:491` | getComments | commentService.getComments | `backend/src/main/java/com/finance/finance/modules/group/service/CommentService.java` | getComments |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:502` | updateComment | commentService.updateComment | `backend/src/main/java/com/finance/finance/modules/group/service/CommentService.java` | updateComment |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:511` | deleteComment | commentService.deleteComment | `backend/src/main/java/com/finance/finance/modules/group/service/CommentService.java` | deleteComment |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:525` | sendMessage | messageService.sendMessage | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | sendMessage |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:535` | uploadMessageAttachment | messageService.uploadAttachment | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | uploadAttachment |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:555` | downloadMessageAttachment | messageService.getAttachmentResource | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getAttachmentResource |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:576` | getMessages | messageService.getMessages | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getMessages |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:582` | getChatSummary | messageService.getChatSummary | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getChatSummary |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:591` | getMessageHistory | messageService.getMessageHistory | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getMessageHistory |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:599` | getMessage | messageService.getMessage | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getMessage |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:609` | updateMessage | messageService.updateMessage | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | updateMessage |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:618` | recallMessage | messageService.recallMessage | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | recallMessage |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:628` | reactToMessage | messageService.reactToMessage | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | reactToMessage |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:637` | deleteMessage | messageService.deleteMessage | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | deleteMessage |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:646` | markMessagesAsRead | messageService.markAsRead | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | markAsRead |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:655` | reportTyping | messageService.setTyping | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | setTyping |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:663` | getTypingUsers | messageService.getTypingUsers | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getTypingUsers |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:671` | getUnreadCount | messageService.getUnreadCount | `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | getUnreadCount |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:684` | uploadChildWalletAvatar | childWalletService.uploadChildWalletAvatar | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | uploadChildWalletAvatar |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:693` | createChildWallet | childWalletService.createWallet | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | createWallet |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:702` | getChildWallets | childWalletService.getWallets | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | getWallets |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:711` | getChildWallet | childWalletService.getWallet | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | getWallet |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:721` | updateChildWallet | childWalletService.updateWallet | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | updateWallet |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:730` | deleteChildWallet | childWalletService.deleteWallet | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | deleteWallet |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:740` | depositToWallet | childWalletService.deposit | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | deposit |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:750` | resetChildPassword | childWalletService.resetChildPassword | `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | resetChildPassword |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:770` | createSpendRequest | childManagementService.createSpendRequest | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | createSpendRequest |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:781` | createMoneyRequest | childManagementService.createMoneyRequest | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | createMoneyRequest |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:790` | createChildTransaction | childManagementService.createDirectChildSpend | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | createDirectChildSpend |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:800` | getSpendRequests | childManagementService.getSpendRequests | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | getSpendRequests |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:812` | approveSpendRequest | childManagementService.approveSpendRequest | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | approveSpendRequest |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:824` | rejectSpendRequest | childManagementService.rejectSpendRequest | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | rejectSpendRequest |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:835` | cancelSpendRequest | childManagementService.cancelSpendRequest | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | cancelSpendRequest |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:845` | deleteChildTransaction | childManagementService.deleteChildTransaction | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | deleteChildTransaction |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:859` | createChore | childManagementService.createChore | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | createChore |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:870` | getChores | childManagementService.getChores | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | getChores |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:882` | completeChore | childManagementService.completeChore | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | completeChore |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:894` | approveChore | childManagementService.approveChore | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | approveChore |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:906` | rejectChore | childManagementService.rejectChore | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | rejectChore |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:917` | deleteChore | childManagementService.deleteChore | `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | deleteChore |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:48` | listNotifications | notificationService.listNotifications | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | listNotifications |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:71` | getBadge | notificationService.getBadge | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | getBadge |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:81` | getHistory | notificationService.getHistory | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | getHistory |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:90` | getUnreadCount | notificationService.getUnreadCount | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | getUnreadCount |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:109` | markAsRead | notificationService.markAsRead | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | markAsRead |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:128` | markAllAsRead | notificationService.markAllAsRead | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | markAllAsRead |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:150` | deleteNotification | notificationService.deleteNotification | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | deleteNotification |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:168` | clearAllRead | notificationService.clearAllRead | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | clearAllRead |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:186` | getNotificationSettings | notificationService.getNotificationSettings | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | getNotificationSettings |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:203` | updateNotificationSettings | notificationService.updateNotificationSettings | `backend/src/main/java/com/finance/finance/modules/notification/service/NotificationService.java` | updateNotificationSettings |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:49` | scanReceipt | ocrService.scanReceipt | `backend/src/main/java/com/finance/finance/modules/ocr/service/OcrService.java` | scanReceipt |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:69` | createTransactionFromOcr | ocrService.createTransactionFromOcr | `backend/src/main/java/com/finance/finance/modules/ocr/service/OcrService.java` | createTransactionFromOcr |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:87` | getReceipts | ocrService.getReceipts | `backend/src/main/java/com/finance/finance/modules/ocr/service/OcrService.java` | getReceipts |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:103` | deleteReceipt | ocrService.deleteReceipt | `backend/src/main/java/com/finance/finance/modules/ocr/service/OcrService.java` | deleteReceipt |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:61` | getChildSpendReceipt | attachmentUrlSigner.isValidChildSpendReceipt | `backend/src/main/java/com/finance/finance/common/upload/AttachmentUrlSigner.java` | isValidChildSpendReceipt |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:68` | getChildSpendReceipt | childSpendReceiptAccess.readablePath | `backend/src/main/java/com/finance/finance/modules/group/service/ChildSpendReceiptAccess.java` | readablePath |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:99` | getReceiptMedia | attachmentUrlSigner.isValidReceipt | `backend/src/main/java/com/finance/finance/common/upload/AttachmentUrlSigner.java` | isValidReceipt |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:119` | readFile | MediaThumbnails.existing | `backend/src/main/java/com/finance/finance/common/upload/MediaThumbnails.java` | existing |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:135` | isOwner | transactionRepository.existsByUploadedReceiptPathAndReceiptUrlAndUserIdAndDeletedAtIsNull | `backend/src/main/java/com/finance/finance/modules/transaction/repository/TransactionRepository.java` | existsByUploadedReceiptPathAndReceiptUrlAndUserIdAndDeletedAtIsNull |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:137` | isOwner | receiptRepository.existsByImageUrlAndUserId | `backend/src/main/java/com/finance/finance/modules/ocr/repository/ReceiptRepository.java` | existsByImageUrlAndUserId |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:38` | createSchedule | scheduleService.createSchedule | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | createSchedule |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:54` | getSchedules | scheduleService.getSchedules | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | getSchedules |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:73` | getScheduleById | scheduleService.getScheduleById | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | getScheduleById |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:87` | updateSchedule | scheduleService.updateSchedule | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | updateSchedule |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:100` | deleteSchedule | scheduleService.deleteSchedule | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | deleteSchedule |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:117` | pauseSchedule | scheduleService.pauseSchedule | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | pauseSchedule |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:130` | resumeSchedule | scheduleService.resumeSchedule | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | resumeSchedule |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:145` | getUpcomingOccurrences | scheduleService.getUpcomingOccurrences | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | getUpcomingOccurrences |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:163` | skipOccurrence | scheduleService.skipOccurrence | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | skipOccurrence |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:178` | executeOccurrence | scheduleService.executeOccurrence | `backend/src/main/java/com/finance/finance/modules/schedule/service/ScheduleService.java` | executeOccurrence |
| `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java:29` | getAllBanks | bankService.getAllActiveBanks | `backend/src/main/java/com/finance/finance/modules/system/service/BankService.java` | getAllActiveBanks |
| `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java:46` | getBankById | bankService.getBankById | `backend/src/main/java/com/finance/finance/modules/system/service/BankService.java` | getBankById |
| `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java:23` | getPricingConfig | systemConfigService.getLong | `backend/src/main/java/com/finance/finance/modules/admin/service/SystemConfigService.java` | getLong |
| `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java:24` | getPricingConfig | systemConfigService.getLong | `backend/src/main/java/com/finance/finance/modules/admin/service/SystemConfigService.java` | getLong |
| `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java:25` | getPricingConfig | systemConfigService.getLong | `backend/src/main/java/com/finance/finance/modules/admin/service/SystemConfigService.java` | getLong |
| `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java:26` | getPricingConfig | systemConfigService.getLong | `backend/src/main/java/com/finance/finance/modules/admin/service/SystemConfigService.java` | getLong |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/ReportExportController.java:55` | exportFinancialReportPdf | financialReportPdfService.generateFinancialReportPdf | `backend/src/main/java/com/finance/finance/modules/transaction/service/FinancialReportPdfService.java` | generateFinancialReportPdf |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:49` | createTransaction | transactionService.createTransaction | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | createTransaction |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:80` | listTransactions | TransactionFilter.builder | `backend/src/main/java/com/finance/finance/modules/transaction/dto/request/TransactionFilter.java` | builder |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:99` | listTransactions | transactionService.listTransactions | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | listTransactions |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:116` | getTransaction | transactionService.getTransactionById | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | getTransactionById |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:134` | updateTransaction | transactionService.updateTransaction | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | updateTransaction |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:152` | deleteTransaction | transactionService.deleteTransaction | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | deleteTransaction |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:173` | getTransactionSummary | transactionService.getTransactionSummary | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | getTransactionSummary |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:194` | getTransactionsByCategory | transactionService.getTransactionSummary | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | getTransactionSummary |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:222` | getTransactionTrends | transactionService.getTransactionSummary | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | getTransactionSummary |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:240` | uploadAttachment | transactionService.uploadAttachment | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | uploadAttachment |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:31` | getCurrentUser | userService.getCurrentUserByIdentifier | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | getCurrentUserByIdentifier |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:37` | searchUsers | userService.searchUsers | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | searchUsers |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:45` | updateProfile | userService.updateProfileByIdentifier | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | updateProfileByIdentifier |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:54` | uploadAvatar | userService.uploadAvatarByIdentifier | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | uploadAvatarByIdentifier |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:66` | deleteAvatar | userService.deleteAvatarByIdentifier | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | deleteAvatarByIdentifier |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:75` | changePassword | userService.changePassword | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | changePassword |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:96` | updateSecuritySettings | userService.updateSecuritySettings | `backend/src/main/java/com/finance/finance/modules/user/service/UserService.java` | updateSecuritySettings |

</details>

<details>
<summary>Call graph FinAI/OCR, advisor và analytics — cạnh qua import hoặc hàm cục bộ</summary>

| Nguồn | Hàm gọi | Đích | Ký hiệu |
| --- | --- | --- | --- |
| `ai/ocr-service/app/main.py:64` | lifespan | `ai/ocr-service/app/pipeline.py` | ReceiptPipeline |
| `ai/ocr-service/app/main.py:69` | lifespan | `ai/ocr-service/app/classify/memory.py` | UserMemory |
| `ai/ocr-service/app/main.py:164` | scan_receipt | `ai/ocr-service/app/preprocess.py` | fix_exif_rotation |
| `ai/ocr-service/app/main.py:174` | scan_receipt | `ai/ocr-service/app/auditor.py` | audit_receipt |
| `ai/ocr-service/app/main.py:260` | scan_receipt | `ai/ocr-service/app/schemas.py` | ReceiptResult |
| `ai/ocr-service/app/main.py:291` | classify_transaction | `ai/ocr-service/app/schemas.py` | CategoryResult |
| `ai/ocr-service/app/main.py:339` | feedback | `ai/ocr-service/app/classify/normalize.py` | normalize |
| `ai/ocr-service/app/main.py:60` | lifespan | `ai/ocr-service/app/ocr_engine.py` | OCREngine |
| `ai/ocr-service/app/main.py:76` | lifespan | `ai/ocr-service/app/classify/predictor.py` | CategoryPredictor |
| `ai/ocr-service/app/main.py:84` | lifespan | `ai/ocr-service/app/gemini_vision.py` | is_gemini_vision_available |
| `ai/ocr-service/app/main.py:182` | scan_receipt | `ai/ocr-service/app/gemini_vision.py` | is_gemini_vision_available |
| `ai/ocr-service/app/main.py:244` | scan_receipt | `ai/ocr-service/app/schemas.py` | CategoryResult |
| `ai/ocr-service/app/main.py:305` | classify_batch | `ai/ocr-service/app/schemas.py` | CategoryResult |
| `ai/ocr-service/app/main.py:196` | scan_receipt | `ai/ocr-service/app/schemas.py` | ReceiptResult |
| `ai/ocr-service/app/main.py:250` | scan_receipt | `ai/ocr-service/app/schemas.py` | CategoryResult |
| `pfm-ai-service/action_agent.py:792` | _deterministic_read_plan | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:824` | _group_overview_section | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:844` | _single_group | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:897` | _requested_parts | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:973` | _complete_compound_reads | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:1079` | _explicit_month_comparison | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1136` | _budget_window | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1338` | _is_financial_knowledge | `pfm-ai-service/finai_intent_policy.py` | classify |
| `pfm-ai-service/action_agent.py:1426` | _budget_category_addition | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1432` | _budget_allocation_operation | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1865` | _route_tools | `pfm-ai-service/finai_intent_policy.py` | write_intent |
| `pfm-ai-service/action_agent.py:1884` | _needs_core_analysis | `pfm-ai-service/finai_advice.py` | analysis_need |
| `pfm-ai-service/action_agent.py:1946` | _group_position | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:1982` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | scenarios |
| `pfm-ai-service/action_agent.py:1983` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | subject_names |
| `pfm-ai-service/action_agent.py:1984` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | asked_subjects |
| `pfm-ai-service/action_agent.py:1985` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | choose |
| `pfm-ai-service/action_agent.py:1989` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | resource_names |
| `pfm-ai-service/action_agent.py:2007` | _prepare_analysis | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:2014` | _non_write_route | `pfm-ai-service/finai_intent_policy.py` | non_write_purpose |
| `pfm-ai-service/action_agent.py:2161` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:2256` | _route_candidates | `pfm-ai-service/finai_intent_policy.py` | classify |
| `pfm-ai-service/action_agent.py:2333` | _route_candidates | `pfm-ai-service/finai_advisor.py` | purpose |
| `pfm-ai-service/action_agent.py:2512` | _model | `pfm-ai-service/gemini_models.py` | pooled_model |
| `pfm-ai-service/action_agent.py:2655` | _invoke_pooled_model | `pfm-ai-service/gemini_models.py` | set |
| `pfm-ai-service/action_agent.py:2706` | _trace | `pfm-ai-service/operation_observation.py` | get |
| `pfm-ai-service/action_agent.py:2718` | _trace | `pfm-ai-service/finai_p0_trace.py` | trace_id |
| `pfm-ai-service/action_agent.py:2724` | _format_vnd | `pfm-ai-service/finai_read_safety.py` | number |
| `pfm-ai-service/action_agent.py:2727` | _format_vnd | `pfm-ai-service/finai_claims.py` | require_metric |
| `pfm-ai-service/action_agent.py:2728` | _format_vnd | `pfm-ai-service/finai_read_safety.py` | money |
| `pfm-ai-service/action_agent.py:2830` | _plain_wallet_label | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:3127` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3128` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3384` | _semantic_eligible | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3416` | _semantic_turn | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3551` | _run_action_chat | `pfm-ai-service/chat_guard.py` | split_code_request |
| `pfm-ai-service/action_agent.py:3565` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3823` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3917` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5731` | conversation_messages | `pfm-ai-service/finai_conversation.py` | model_messages |
| `pfm-ai-service/action_agent.py:5749` | conversation_messages | `pfm-ai-service/finai_p0_trace.py` | trace_id |
| `pfm-ai-service/action_agent.py:5751` | conversation_messages | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5768` | _conversation_invoke | `pfm-ai-service/finai_p0_trace.py` | set_round |
| `pfm-ai-service/action_agent.py:5781` | _publish_conversation | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:5792` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | humanize_enums |
| `pfm-ai-service/action_agent.py:6105` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6115` | _execute_model_read | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:6147` | _bound_read_args | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:6190` | _model_read_packet | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:6193` | _model_read_packet | `pfm-ai-service/finai_conversation.py` | read_packet |
| `pfm-ai-service/action_agent.py:6218` | _continue_prepared_turn | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:6378` | _recover_model_write | `pfm-ai-service/finai_intent_context.py` | parts |
| `pfm-ai-service/action_agent.py:6395` | _with_access_notice | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:764` | _relative_period | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:765` | _relative_period | `pfm-ai-service/finai_intent_context.py` | prior_month |
| `pfm-ai-service/action_agent.py:928` | _complete_compound_reads | `pfm-ai-service/finai_read_safety.py` | ReadMemo |
| `pfm-ai-service/action_agent.py:1363` | _knowledge_follow_up | `pfm-ai-service/chat_guard.py` | explicitly_off_topic |
| `pfm-ai-service/action_agent.py:1405` | explicit_financial_read | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:1433` | _budget_allocation_operation | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:1860` | _route_tools | `pfm-ai-service/finai_intent_policy.py` | reported_transaction |
| `pfm-ai-service/action_agent.py:1927` | _group_position | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:1931` | _group_position | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:1937` | _group_position | `pfm-ai-service/finai_analysis/model.py` | Indicator |
| `pfm-ai-service/action_agent.py:1969` | _prepare_analysis | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:1974` | _prepare_analysis | `pfm-ai-service/finai_analysis/__init__.py` | analyze_envelope |
| `pfm-ai-service/action_agent.py:1978` | _prepare_analysis | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:1993` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | verifier_metrics |
| `pfm-ai-service/action_agent.py:1993` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | decisive_limits |
| `pfm-ai-service/action_agent.py:1994` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | capacity_ceiling |
| `pfm-ai-service/action_agent.py:1994` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | inconclusive |
| `pfm-ai-service/action_agent.py:1995` | _prepare_analysis | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:1996` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | stated_amounts |
| `pfm-ai-service/action_agent.py:1996` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | protected_names |
| `pfm-ai-service/action_agent.py:2474` | _send_read | `pfm-ai-service/finai_p0_trace.py` | trace_id |
| `pfm-ai-service/action_agent.py:2478` | _send_read | `pfm-ai-service/finai_p0_trace.py` | arguments |
| `pfm-ai-service/action_agent.py:2680` | _invoke_pooled_model | `pfm-ai-service/gemini_models.py` | reset |
| `pfm-ai-service/action_agent.py:2719` | _trace | `pfm-ai-service/finai_p0_trace.py` | trace_id |
| `pfm-ai-service/action_agent.py:2760` | _child_wallet_read_answer | `pfm-ai-service/finai_claims.py` | require_window |
| `pfm-ai-service/action_agent.py:3080` | _goal_user_name | `pfm-ai-service/voice_normalization.py` | search |
| `pfm-ai-service/action_agent.py:3098` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3137` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3149` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3309` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3326` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3406` | _semantic_turn | `pfm-ai-service/finai_intent_context.py` | parse_semantic_turn |
| `pfm-ai-service/action_agent.py:3494` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:3494` | _run_action_chat | `pfm-ai-service/chat_guard.py` | policy_request |
| `pfm-ai-service/action_agent.py:3526` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3533` | _run_action_chat | `pfm-ai-service/chat_guard.py` | data_subject |
| `pfm-ai-service/action_agent.py:3537` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3541` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3592` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3599` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | allowed_focus |
| `pfm-ai-service/action_agent.py:3625` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | normalize |
| `pfm-ai-service/action_agent.py:3626` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | interpret |
| `pfm-ai-service/action_agent.py:3632` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3737` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3754` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3868` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3928` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | ReadMemo |
| `pfm-ai-service/action_agent.py:3955` | attach_focus | `pfm-ai-service/finai_intent_context.py` | period_from_args |
| `pfm-ai-service/action_agent.py:3983` | attach_focus | `pfm-ai-service/finai_intent_context.py` | QueryFocus |
| `pfm-ai-service/action_agent.py:4102` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4113` | _run_action_chat | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:4136` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4342` | _run_action_chat | `pfm-ai-service/voice_normalization.py` | normalize_voice |
| `pfm-ai-service/action_agent.py:4371` | _run_action_chat | `pfm-ai-service/finai_advisor.py` | request_window |
| `pfm-ai-service/action_agent.py:4380` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4422` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | requested_metrics |
| `pfm-ai-service/action_agent.py:4435` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4506` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4538` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4546` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:4553` | _run_action_chat | `pfm-ai-service/finai_planning.py` | compile_plan |
| `pfm-ai-service/action_agent.py:4578` | _run_action_chat | `pfm-ai-service/finai_recipes.py` | compile_read |
| `pfm-ai-service/action_agent.py:4609` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4616` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:4639` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4660` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4678` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4716` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4752` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4800` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4802` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4875` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4915` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4993` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5003` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5681` | conversation_messages | `pfm-ai-service/finai_read_safety.py` | tool_projection |
| `pfm-ai-service/action_agent.py:5726` | conversation_messages | `pfm-ai-service/finai_conversation.py` | knowledge_messages |
| `pfm-ai-service/action_agent.py:5758` | _conversation_invoke | `pfm-ai-service/finai_p0_trace.py` | trace_id |
| `pfm-ai-service/action_agent.py:5760` | _conversation_invoke | `pfm-ai-service/finai_conversation.py` | payload_segments |
| `pfm-ai-service/action_agent.py:5763` | _conversation_invoke | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5838` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | strip_greeting |
| `pfm-ai-service/action_agent.py:5952` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5976` | publish_incomplete | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6010` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6134` | _transaction_amount_filters | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:6135` | _transaction_amount_filters | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:6209` | _continue_prepared_turn | `pfm-ai-service/finai_read_safety.py` | ReadMemo |
| `pfm-ai-service/action_agent.py:6375` | _recover_model_write | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:6380` | _recover_model_write | `pfm-ai-service/finai_intent_context.py` | interpret |
| `pfm-ai-service/action_agent.py:6428` | run_action_chat | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:765` | _relative_period | `pfm-ai-service/finai_intent_context.py` | Period |
| `pfm-ai-service/action_agent.py:1001` | _sentence_numbers | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/action_agent.py:1046` | addresses | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1104` | _relative_comparison | `pfm-ai-service/finai_intent_context.py` | selectors |
| `pfm-ai-service/action_agent.py:1410` | draft_field_reply | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1904` | _analysis_turn | `pfm-ai-service/finai_advice.py` | analysis_need |
| `pfm-ai-service/action_agent.py:1963` | _prepare_analysis | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:1974` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | core_modules |
| `pfm-ai-service/action_agent.py:1976` | _prepare_analysis | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:1992` | _prepare_analysis | `pfm-ai-service/finai_advice.py` | present |
| `pfm-ai-service/action_agent.py:2120` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:2126` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:2496` | _send_read | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:2658` | _invoke_pooled_model | `pfm-ai-service/operation_observation.py` | model_started |
| `pfm-ai-service/action_agent.py:2665` | _invoke_pooled_model | `pfm-ai-service/operation_observation.py` | model_response |
| `pfm-ai-service/action_agent.py:2813` | _child_wallet_read_answer | `pfm-ai-service/finai_claims.py` | require_metric |
| `pfm-ai-service/action_agent.py:3099` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3099` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3154` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3155` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3386` | _semantic_eligible | `pfm-ai-service/finai_intent_policy.py` | referential |
| `pfm-ai-service/action_agent.py:3404` | _semantic_turn | `pfm-ai-service/finai_conversation.py` | semantic_messages |
| `pfm-ai-service/action_agent.py:3410` | _semantic_turn | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3418` | _semantic_turn | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:3458` | semantic_resolve | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3495` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3499` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:3499` | _run_action_chat | `pfm-ai-service/chat_guard.py` | policy_request |
| `pfm-ai-service/action_agent.py:3516` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3560` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3579` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:3591` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | correction |
| `pfm-ai-service/action_agent.py:3619` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | explanation_followup |
| `pfm-ai-service/action_agent.py:3640` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3660` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | contextual_read |
| `pfm-ai-service/action_agent.py:3676` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | selectors |
| `pfm-ai-service/action_agent.py:3679` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | requested_metrics |
| `pfm-ai-service/action_agent.py:3710` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3713` | _run_action_chat | `pfm-ai-service/chat_guard.py` | explicitly_off_topic |
| `pfm-ai-service/action_agent.py:3721` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3721` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:3748` | _run_action_chat | `pfm-ai-service/finai_intent_policy.py` | personal_anchor |
| `pfm-ai-service/action_agent.py:3792` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | parse_semantic |
| `pfm-ai-service/action_agent.py:3824` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:3835` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3866` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose_ordinal |
| `pfm-ai-service/action_agent.py:3920` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:3928` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | ReadMemo |
| `pfm-ai-service/action_agent.py:3940` | attach_focus | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:3948` | attach_focus | `pfm-ai-service/finai_intent_context.py` | operation_of |
| `pfm-ai-service/action_agent.py:3959` | attach_focus | `pfm-ai-service/finai_intent_context.py` | Period |
| `pfm-ai-service/action_agent.py:3972` | attach_focus | `pfm-ai-service/finai_intent_context.py` | period_from_args |
| `pfm-ai-service/action_agent.py:3975` | attach_focus | `pfm-ai-service/finai_intent_context.py` | Slot |
| `pfm-ai-service/action_agent.py:3980` | attach_focus | `pfm-ai-service/finai_intent_context.py` | Slot |
| `pfm-ai-service/action_agent.py:4007` | without_model | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:4072` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4078` | _run_action_chat | `pfm-ai-service/chat_guard.py` | is_in_scope_question |
| `pfm-ai-service/action_agent.py:4088` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4094` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4096` | _run_action_chat | `pfm-ai-service/finai_intent_policy.py` | general_question |
| `pfm-ai-service/action_agent.py:4184` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | budget_plan_requested |
| `pfm-ai-service/action_agent.py:4193` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | budget_plan_requested |
| `pfm-ai-service/action_agent.py:4292` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4358` | _run_action_chat | `pfm-ai-service/finai_advisor.py` | topic |
| `pfm-ai-service/action_agent.py:4366` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4369` | _run_action_chat | `pfm-ai-service/finai_advisor.py` | purpose |
| `pfm-ai-service/action_agent.py:4388` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | category_reduction_scenario |
| `pfm-ai-service/action_agent.py:4402` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | advisor_budget_arithmetic |
| `pfm-ai-service/action_agent.py:4403` | _run_action_chat | `pfm-ai-service/finai_advisor.py` | build_metrics |
| `pfm-ai-service/action_agent.py:4418` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:4508` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:4528` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:4553` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | normalize |
| `pfm-ai-service/action_agent.py:4556` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4558` | _run_action_chat | `pfm-ai-service/finai_planning.py` | execute_plan |
| `pfm-ai-service/action_agent.py:4564` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4578` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | normalize |
| `pfm-ai-service/action_agent.py:4583` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4585` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | arguments |
| `pfm-ai-service/action_agent.py:4599` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4640` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | period_label |
| `pfm-ai-service/action_agent.py:4647` | _run_action_chat | `pfm-ai-service/finai_claims.py` | evidence_scope |
| `pfm-ai-service/action_agent.py:4679` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4679` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4749` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:4758` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4759` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4777` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4778` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4780` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4788` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4814` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4841` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4861` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4918` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4918` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4974` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4994` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4994` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:5100` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | set_round |
| `pfm-ai-service/action_agent.py:5134` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5610` | _run_action_chat | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:5613` | _run_action_chat | `pfm-ai-service/finai_general_templates.py` | render_general |
| `pfm-ai-service/action_agent.py:5617` | _run_action_chat | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:5637` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5742` | conversation_messages | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:5795` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | knowledge_text_safe |
| `pfm-ai-service/action_agent.py:5801` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5830` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5835` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5855` | checked_issues | `pfm-ai-service/finai_conversation.py` | advisor_reply_issues |
| `pfm-ai-service/action_agent.py:5915` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | partial_text |
| `pfm-ai-service/action_agent.py:5935` | _publish_conversation | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:5944` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5982` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | public_text_safe |
| `pfm-ai-service/action_agent.py:6039` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6064` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | humanize_enums |
| `pfm-ai-service/action_agent.py:6068` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6177` | _bound_read_args | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:6231` | _continue_prepared_turn | `pfm-ai-service/finai_p0_trace.py` | set_round |
| `pfm-ai-service/action_agent.py:6235` | _continue_prepared_turn | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6366` | _eligible_write_confirmation | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:6367` | _eligible_write_confirmation | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:6426` | run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6446` | run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:857` | _no_family_group | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1015` | _figure_matches | `pfm-ai-service/finai_read_safety.py` | to_integral_value |
| `pfm-ai-service/action_agent.py:1064` | _largest_expense_lookup | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1349` | _lexical_financial_knowledge | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:2098` | _category_share_question | `pfm-ai-service/finai_intent_context.py` | selectors |
| `pfm-ai-service/action_agent.py:2164` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | requested_metrics |
| `pfm-ai-service/action_agent.py:2206` | _route_candidates | `pfm-ai-service/finai_intent_policy.py` | write_intent |
| `pfm-ai-service/action_agent.py:2209` | _route_candidates | `pfm-ai-service/finai_intent_policy.py` | _gate_text |
| `pfm-ai-service/action_agent.py:2248` | _route_candidates | `pfm-ai-service/finai_advisor.py` | purpose |
| `pfm-ai-service/action_agent.py:2351` | _route_candidates | `pfm-ai-service/operation_observation.py` | update |
| `pfm-ai-service/action_agent.py:2403` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | budget_plan_requested |
| `pfm-ai-service/action_agent.py:2467` | execute_read | `pfm-ai-service/operation_observation.py` | read_result |
| `pfm-ai-service/action_agent.py:2561` | _invoke_with_controlled_retry | `pfm-ai-service/operation_observation.py` | model_started |
| `pfm-ai-service/action_agent.py:2566` | _invoke_with_controlled_retry | `pfm-ai-service/operation_observation.py` | model_response |
| `pfm-ai-service/action_agent.py:2784` | _child_wallet_read_answer | `pfm-ai-service/finai_claims.py` | require_window |
| `pfm-ai-service/action_agent.py:2794` | _child_wallet_read_answer | `pfm-ai-service/finai_claims.py` | require_metric |
| `pfm-ai-service/action_agent.py:3107` | _guard_proposal | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:3111` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3206` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3219` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3270` | _guard_proposal | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:3312` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3312` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3555` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:3580` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3596` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3685` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3687` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3689` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3690` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3693` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3702` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3702` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3745` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3745` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3747` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3749` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3797` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3910` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:3921` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:3983` | attach_focus | `pfm-ai-service/finai_intent_context.py` | scope_for |
| `pfm-ai-service/action_agent.py:3988` | attach_focus | `pfm-ai-service/finai_intent_context.py` | ContextDelta |
| `pfm-ai-service/action_agent.py:4024` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:4029` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4033` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:4034` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4081` | _run_action_chat | `pfm-ai-service/chat_guard.py` | explicitly_off_topic |
| `pfm-ai-service/action_agent.py:4081` | _run_action_chat | `pfm-ai-service/finai_intent_policy.py` | lacks_scope_evidence |
| `pfm-ai-service/action_agent.py:4084` | _run_action_chat | `pfm-ai-service/chat_guard.py` | explicitly_off_topic |
| `pfm-ai-service/action_agent.py:4116` | _run_action_chat | `pfm-ai-service/finai_general_templates.py` | render_general |
| `pfm-ai-service/action_agent.py:4199` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | complete_budget_items |
| `pfm-ai-service/action_agent.py:4214` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | complete_budget_items |
| `pfm-ai-service/action_agent.py:4226` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4227` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4228` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4262` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | complete_spending_breakdown |
| `pfm-ai-service/action_agent.py:4282` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4310` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4311` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4334` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4360` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4369` | _run_action_chat | `pfm-ai-service/finai_advisor.py` | purpose |
| `pfm-ai-service/action_agent.py:4390` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | savings_scenario |
| `pfm-ai-service/action_agent.py:4393` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | purchase_savings_scenario |
| `pfm-ai-service/action_agent.py:4460` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4560` | _run_action_chat | `pfm-ai-service/finai_planning.py` | render_plan |
| `pfm-ai-service/action_agent.py:4593` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:4642` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | period_label |
| `pfm-ai-service/action_agent.py:4655` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4672` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4718` | _run_action_chat | `pfm-ai-service/finai_claims.py` | evidence_scope |
| `pfm-ai-service/action_agent.py:4722` | _run_action_chat | `pfm-ai-service/finai_claims.py` | evidence_scope |
| `pfm-ai-service/action_agent.py:4723` | _run_action_chat | `pfm-ai-service/action_dialog.py` | spending_assessment |
| `pfm-ai-service/action_agent.py:4744` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4750` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4753` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4763` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4768` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:4769` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4783` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4789` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4790` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4804` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4808` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4815` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4815` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4822` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:4823` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4826` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4837` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4851` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4855` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4858` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4861` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:4898` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4898` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4908` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4912` | _run_action_chat | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:4920` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4931` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:4959` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:4997` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5040` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:5040` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | search |
| `pfm-ai-service/action_agent.py:5110` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5129` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5161` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5531` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5549` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5738` | conversation_messages | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:5796` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | absence_claim_error |
| `pfm-ai-service/action_agent.py:5826` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5875` | limited | `pfm-ai-service/finai_conversation.py` | limitation_note |
| `pfm-ai-service/action_agent.py:5906` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5912` | _publish_conversation | `pfm-ai-service/finai_advice.py` | direct_answer |
| `pfm-ai-service/action_agent.py:6011` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:6182` | _bound_read_args | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:6246` | _continue_prepared_turn | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6252` | _continue_prepared_turn | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:846` | _single_group | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:949` | _complete_compound_reads | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:1016` | _figure_matches | `pfm-ai-service/finai_read_safety.py` | as_tuple |
| `pfm-ai-service/action_agent.py:1415` | draft_field_reply | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:1469` | _apply_overview_authoritative_filters | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1898` | _needs_core_analysis | `pfm-ai-service/finai_advice.py` | spoken_percent |
| `pfm-ai-service/action_agent.py:2191` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | selectors |
| `pfm-ai-service/action_agent.py:2248` | _route_candidates | `pfm-ai-service/finai_intent_policy.py` | classify |
| `pfm-ai-service/action_agent.py:2497` | _send_read | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:2859` | _simple_read_fast_path | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/action_agent.py:3152` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3223` | _guard_proposal | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:3412` | _semantic_turn | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:3483` | semantic_resolve | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3512` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:3641` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | normalize |
| `pfm-ai-service/action_agent.py:3729` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3751` | _run_action_chat | `pfm-ai-service/finai_advice.py` | analysis_need |
| `pfm-ai-service/action_agent.py:3803` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | contextual_read |
| `pfm-ai-service/action_agent.py:3819` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:3836` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:3961` | attach_focus | `pfm-ai-service/finai_intent_context.py` | descriptor_label |
| `pfm-ai-service/action_agent.py:3967` | attach_focus | `pfm-ai-service/action_dialog.py` | rows |
| `pfm-ai-service/action_agent.py:3968` | attach_focus | `pfm-ai-service/finai_intent_context.py` | descriptor_label |
| `pfm-ai-service/action_agent.py:3977` | attach_focus | `pfm-ai-service/finai_intent_context.py` | SlotReference |
| `pfm-ai-service/action_agent.py:3982` | attach_focus | `pfm-ai-service/finai_intent_context.py` | SlotReference |
| `pfm-ai-service/action_agent.py:4085` | _run_action_chat | `pfm-ai-service/finai_intent_policy.py` | general_question |
| `pfm-ai-service/action_agent.py:4110` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4183` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:4212` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:4262` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4399` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | number |
| `pfm-ai-service/action_agent.py:4405` | _run_action_chat | `pfm-ai-service/finai_advice.py` | analysis_need |
| `pfm-ai-service/action_agent.py:4497` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | render_read_metrics |
| `pfm-ai-service/action_agent.py:4499` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4566` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:4587` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:4595` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:4700` | _run_action_chat | `pfm-ai-service/finai_claims.py` | evidence_scope |
| `pfm-ai-service/action_agent.py:4793` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4817` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4830` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4844` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4882` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4885` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4887` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4891` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4892` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:4894` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4900` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4932` | _run_action_chat | `pfm-ai-service/voice_normalization.py` | normalize_voice |
| `pfm-ai-service/action_agent.py:4936` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4952` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4956` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4960` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:4988` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5202` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5209` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | arguments |
| `pfm-ai-service/action_agent.py:5405` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | arguments |
| `pfm-ai-service/action_agent.py:5507` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5599` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5811` | _publish_conversation | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:5869` | checked_issues | `pfm-ai-service/finai_conversation.py` | absence_claim_error |
| `pfm-ai-service/action_agent.py:5895` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | humanize_enums |
| `pfm-ai-service/action_agent.py:5923` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5989` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | financial_text_error |
| `pfm-ai-service/action_agent.py:6041` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:6069` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:6314` | _continue_prepared_turn | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:6369` | _eligible_write_confirmation | `pfm-ai-service/finai_intent_context.py` | parts |
| `pfm-ai-service/action_agent.py:845` | _single_group | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:2403` | _route_candidates | `pfm-ai-service/finai_intent_context.py` | selectors |
| `pfm-ai-service/action_agent.py:3139` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3244` | _guard_proposal | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:3258` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3479` | semantic_resolve | `pfm-ai-service/finai_intent_policy.py` | write_intent |
| `pfm-ai-service/action_agent.py:3480` | semantic_resolve | `pfm-ai-service/finai_intent_policy.py` | write_intent |
| `pfm-ai-service/action_agent.py:3507` | _run_action_chat | `pfm-ai-service/chat_guard.py` | policy_request |
| `pfm-ai-service/action_agent.py:3508` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/action_agent.py:3513` | _run_action_chat | `pfm-ai-service/chat_guard.py` | policy_request |
| `pfm-ai-service/action_agent.py:3611` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3624` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | ContextDelta |
| `pfm-ai-service/action_agent.py:3653` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | normalize |
| `pfm-ai-service/action_agent.py:3654` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3672` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3673` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3798` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:4260` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4473` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | render_read_metrics |
| `pfm-ai-service/action_agent.py:4475` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:4704` | _run_action_chat | `pfm-ai-service/finai_claims.py` | require_window |
| `pfm-ai-service/action_agent.py:4925` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:5111` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:5187` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5383` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5384` | _run_action_chat | `pfm-ai-service/action_dialog.py` | choose |
| `pfm-ai-service/action_agent.py:5483` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/action_agent.py:5549` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5581` | _run_action_chat | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:5585` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | verified_reply |
| `pfm-ai-service/action_agent.py:5721` | conversation_messages | `pfm-ai-service/finai_intent_context.py` | budget_plan_requested |
| `pfm-ai-service/action_agent.py:5861` | checked_issues | `pfm-ai-service/finai_conversation.py` | analysis_reply_issues |
| `pfm-ai-service/action_agent.py:5907` | _publish_conversation | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:5996` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | neutral_question |
| `pfm-ai-service/action_agent.py:5999` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | absence_claim_error |
| `pfm-ai-service/action_agent.py:6292` | _continue_prepared_turn | `pfm-ai-service/finai_p0_trace.py` | arguments |
| `pfm-ai-service/action_agent.py:6310` | _continue_prepared_turn | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:861` | _no_family_group | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3768` | _run_action_chat | `pfm-ai-service/chat_guard.py` | explicitly_off_topic |
| `pfm-ai-service/action_agent.py:4595` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:5125` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | public_text_safe |
| `pfm-ai-service/action_agent.py:5202` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5315` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5459` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:5721` | conversation_messages | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:5808` | _publish_conversation | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:5888` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | advisor_repair_instruction |
| `pfm-ai-service/action_agent.py:5998` | _publish_conversation | `pfm-ai-service/finai_read_safety.py` | safe_general_answer |
| `pfm-ai-service/action_agent.py:6054` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | completeness_instruction |
| `pfm-ai-service/action_agent.py:6056` | _publish_conversation | `pfm-ai-service/finai_conversation.py` | repair_instruction |
| `pfm-ai-service/action_agent.py:6369` | _eligible_write_confirmation | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:1029` | _knowledge_clauses | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:2804` | _child_wallet_read_answer | `pfm-ai-service/finai_read_safety.py` | number |
| `pfm-ai-service/action_agent.py:2806` | _child_wallet_read_answer | `pfm-ai-service/finai_read_safety.py` | number |
| `pfm-ai-service/action_agent.py:3134` | _guard_proposal | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:3572` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | parts |
| `pfm-ai-service/action_agent.py:3651` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3769` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:4478` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:4494` | _run_action_chat | `pfm-ai-service/finai_conversation.py` | complete_spending_breakdown |
| `pfm-ai-service/action_agent.py:5188` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5349` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:5389` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:5437` | _run_action_chat | `pfm-ai-service/finai_claims.py` | evidence_scope |
| `pfm-ai-service/action_agent.py:5466` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5469` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5482` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:5484` | _run_action_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/action_agent.py:5592` | _run_action_chat | `pfm-ai-service/finai_publication.py` | get |
| `pfm-ai-service/action_agent.py:5595` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | render_read_metrics |
| `pfm-ai-service/action_agent.py:3570` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:3571` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | informational_request |
| `pfm-ai-service/action_agent.py:5441` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | debt_claims |
| `pfm-ai-service/action_agent.py:5446` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | tool_projection |
| `pfm-ai-service/action_agent.py:3617` | _run_action_chat | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/action_agent.py:5198` | _run_action_chat | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/action_agent.py:5421` | _run_action_chat | `pfm-ai-service/finai_read_safety.py` | wire_key |
| `pfm-ai-service/action_agent.py:5441` | _run_action_chat | `pfm-ai-service/action_dialog.py` | read_data |
| `pfm-ai-service/action_agent.py:6090` | _publish_conversation | `pfm-ai-service/finai_general_templates.py` | render_general |
| `pfm-ai-service/action_agent.py:5263` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5282` | _run_action_chat | `pfm-ai-service/action_dialog.py` | options |
| `pfm-ai-service/action_agent.py:5266` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5278` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5284` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5294` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/action_agent.py:5298` | _run_action_chat | `pfm-ai-service/action_dialog.py` | clarification |
| `pfm-ai-service/anomaly_detector.py:217` | (module) | `pfm-ai-service/anomaly_engine.py` | AnomalyDetector |
| `pfm-ai-service/anomaly_detector.py:32` | extract_features | `pfm-ai-service/anomaly_detector.py` | to_vn_datetime |
| `pfm-ai-service/anomaly_detector.py:57` | fit_user | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/anomaly_detector.py:119` | inspect_transaction | `pfm-ai-service/anomaly_detector.py` | to_vn_datetime |
| `pfm-ai-service/anomaly_detector.py:171` | scan_historical_anomalies | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/anomaly_detector.py:177` | scan_historical_anomalies | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/anomaly_detector.py:59` | fit_user | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/anomaly_detector.py:99` | fit_user | `pfm-ai-service/anomaly_detector.py` | extract_features |
| `pfm-ai-service/anomaly_detector.py:173` | scan_historical_anomalies | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/anomaly_detector.py:192` | scan_historical_anomalies | `pfm-ai-service/anomaly_detector.py` | to_vn_datetime |
| `pfm-ai-service/behavior_profiler.py:356` | (module) | `pfm-ai-service/behavior_engine.py` | BehaviorProfiler |
| `pfm-ai-service/behavior_profiler.py:69` | analyze_user | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/behavior_profiler.py:71` | analyze_user | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/finai_advisor.py:29` | topic | `pfm-ai-service/finai_advisor.py` | purpose |
| `pfm-ai-service/finai_advisor.py:33` | purpose | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_advisor.py:105` | build_metrics | `pfm-ai-service/finai_advisor.py` | _authorized |
| `pfm-ai-service/finai_advisor.py:91` | metric | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:101` | build_metrics | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:102` | build_metrics | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:103` | build_metrics | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:104` | build_metrics | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:107` | build_metrics | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:109` | build_metrics | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:153` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:225` | build_metrics | `pfm-ai-service/finai_advisor.py` | _authorized |
| `pfm-ai-service/finai_advisor.py:241` | build_metrics | `pfm-ai-service/finai_advisor.py` | _authorized |
| `pfm-ai-service/finai_advisor.py:253` | build_metrics | `pfm-ai-service/finai_advisor.py` | _authorized |
| `pfm-ai-service/finai_advisor.py:26` | topic | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_advisor.py:26` | topic | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_advisor.py:73` | request_window | `pfm-ai-service/finai_advisor.py` | _month_before |
| `pfm-ai-service/finai_advisor.py:97` | build_metrics | `pfm-ai-service/finai_advisor.py` | _authorized |
| `pfm-ai-service/finai_advisor.py:112` | window | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:112` | window | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_advisor.py:162` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:48` | purpose | `pfm-ai-service/finai_advisor.py` | purpose |
| `pfm-ai-service/finai_advisor.py:138` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:158` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:158` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:169` | build_metrics | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_advisor.py:169` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:179` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:179` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:50` | purpose | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_advisor.py:127` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:160` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_advisor.py:160` | build_metrics | `pfm-ai-service/finai_advisor.py` | _decimal |
| `pfm-ai-service/finai_conversation.py:104` | complete_spending_breakdown | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:105` | complete_spending_breakdown | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:106` | complete_spending_breakdown | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:222` | localize_enums | `pfm-ai-service/finai_conversation.py` | _entity |
| `pfm-ai-service/finai_conversation.py:264` | read_packet | `pfm-ai-service/finai_read_safety.py` | tool_projection |
| `pfm-ai-service/finai_conversation.py:265` | read_packet | `pfm-ai-service/finai_typed_reply.py` | offered_facts |
| `pfm-ai-service/finai_conversation.py:289` | read_packet | `pfm-ai-service/finai_conversation.py` | localize_enums |
| `pfm-ai-service/finai_conversation.py:304` | read_packet | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:376` | savings_scenario | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:460` | category_reduction_scenario | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:462` | category_reduction_scenario | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:472` | category_reduction_scenario | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:502` | knowledge_messages | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:582` | semantic_messages | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:597` | model_messages | `pfm-ai-service/finai_conversation.py` | history_window |
| `pfm-ai-service/finai_conversation.py:598` | model_messages | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:600` | model_messages | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:602` | model_messages | `pfm-ai-service/finai_read_safety.py` | tool_projection |
| `pfm-ai-service/finai_conversation.py:1359` | strip_greeting | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1369` | _without_connector | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1448` | financial_text_error | `pfm-ai-service/finai_conversation.py` | wallet_scope_error |
| `pfm-ai-service/finai_conversation.py:1493` | wallet_scope_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1643` | semantic_binding_error | `pfm-ai-service/finai_conversation.py` | _semantic_candidates |
| `pfm-ai-service/finai_conversation.py:1763` | budget_items_covered | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1833` | record_counts_supported | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2079` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | numeric_evidence |
| `pfm-ai-service/finai_conversation.py:91` | history_window | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:122` | _budget_allocation_projection | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:274` | read_packet | `pfm-ai-service/finai_conversation.py` | complete_budget_items |
| `pfm-ai-service/finai_conversation.py:292` | read_packet | `pfm-ai-service/finai_read_safety.py` | tool_projection |
| `pfm-ai-service/finai_conversation.py:306` | read_packet | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:404` | purchase_savings_scenario | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:421` | advisor_budget_arithmetic | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:480` | category_reduction_scenario | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:485` | category_reduction_scenario | `pfm-ai-service/finai_conversation.py` | _round_vnd |
| `pfm-ai-service/finai_conversation.py:486` | category_reduction_scenario | `pfm-ai-service/finai_conversation.py` | _round_vnd |
| `pfm-ai-service/finai_conversation.py:504` | knowledge_messages | `pfm-ai-service/finai_conversation.py` | history_window |
| `pfm-ai-service/finai_conversation.py:564` | (module) | `pfm-ai-service/finai_conversation.py` | _catalog_line |
| `pfm-ai-service/finai_conversation.py:593` | model_messages | `pfm-ai-service/finai_conversation.py` | read_packet |
| `pfm-ai-service/finai_conversation.py:1019` | absence_claim_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1054` | error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1232` | _subject_issue | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1273` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1329` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1441` | financial_text_error | `pfm-ai-service/finai_conversation.py` | numeric_text_error |
| `pfm-ai-service/finai_conversation.py:1452` | financial_text_error | `pfm-ai-service/finai_conversation.py` | transaction_counts_supported |
| `pfm-ai-service/finai_conversation.py:1454` | financial_text_error | `pfm-ai-service/finai_conversation.py` | record_counts_supported |
| `pfm-ai-service/finai_conversation.py:1458` | financial_text_error | `pfm-ai-service/finai_conversation.py` | absence_claim_error |
| `pfm-ai-service/finai_conversation.py:1506` | wallet_scope_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1560` | _row_label | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1561` | _row_label | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:1562` | _row_label | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1655` | semantic_binding_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1767` | budget_items_covered | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1970` | _category_amounts | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1973` | _category_amounts | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2064` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _expected_scenario_value |
| `pfm-ai-service/finai_conversation.py:2148` | numeric_text_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2149` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:2211` | transaction_counts_supported | `pfm-ai-service/finai_read_safety.py` | folded |
| `pfm-ai-service/finai_conversation.py:2265` | neutral_question | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:2271` | neutral_question | `pfm-ai-service/finai_read_safety.py` | safe_general_answer |
| `pfm-ai-service/finai_conversation.py:80` | _protected | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/finai_conversation.py:80` | _protected | `pfm-ai-service/chat_guard.py` | policy_request |
| `pfm-ai-service/finai_conversation.py:80` | _protected | `pfm-ai-service/finai_read_safety.py` | search |
| `pfm-ai-service/finai_conversation.py:219` | localize_enums | `pfm-ai-service/finai_conversation.py` | localize_enums |
| `pfm-ai-service/finai_conversation.py:276` | read_packet | `pfm-ai-service/finai_conversation.py` | _budget_allocation_projection |
| `pfm-ai-service/finai_conversation.py:378` | savings_scenario | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:414` | advisor_budget_arithmetic | `pfm-ai-service/finai_conversation.py` | _principal_profile |
| `pfm-ai-service/finai_conversation.py:414` | advisor_budget_arithmetic | `pfm-ai-service/finai_conversation.py` | _principal_profile |
| `pfm-ai-service/finai_conversation.py:417` | advisor_budget_arithmetic | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:424` | advisor_budget_arithmetic | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:463` | category_reduction_scenario | `pfm-ai-service/finai_conversation.py` | _principal_profile |
| `pfm-ai-service/finai_conversation.py:481` | category_reduction_scenario | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:581` | semantic_messages | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:627` | payload_segments | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:628` | payload_segments | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:630` | payload_segments | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:696` | parse_write_intent | `pfm-ai-service/finai_conversation.py` | WriteIntentDecision |
| `pfm-ai-service/finai_conversation.py:763` | knowledge_text_safe | `pfm-ai-service/finai_conversation.py` | _knowledge_public_safe |
| `pfm-ai-service/finai_conversation.py:768` | knowledge_text_safe | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:815` | _derived_share_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:984` | _group_debts_present | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1005` | _group_names | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1049` | advisor_reply_issues | `pfm-ai-service/finai_conversation.py` | public_text_safe |
| `pfm-ai-service/finai_conversation.py:1057` | error | `pfm-ai-service/finai_conversation.py` | _advisor_clause_error |
| `pfm-ai-service/finai_conversation.py:1059` | error | `pfm-ai-service/finai_conversation.py` | _derived_share_error |
| `pfm-ai-service/finai_conversation.py:1074` | error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1077` | error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1392` | partial_text | `pfm-ai-service/finai_conversation.py` | strip_greeting |
| `pfm-ai-service/finai_conversation.py:1439` | financial_text_error | `pfm-ai-service/finai_typed_reply.py` | offered_facts |
| `pfm-ai-service/finai_conversation.py:1450` | financial_text_error | `pfm-ai-service/finai_conversation.py` | semantic_binding_error |
| `pfm-ai-service/finai_conversation.py:1456` | financial_text_error | `pfm-ai-service/finai_conversation.py` | budget_items_covered |
| `pfm-ai-service/finai_conversation.py:1469` | financial_text_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1510` | wallet_scope_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1611` | _value_matches | `pfm-ai-service/finai_conversation.py` | _rounded_matches |
| `pfm-ai-service/finai_conversation.py:1675` | semantic_binding_error | `pfm-ai-service/finai_conversation.py` | _period_cues |
| `pfm-ai-service/finai_conversation.py:2030` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:2032` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _mentions |
| `pfm-ai-service/finai_conversation.py:2042` | _advisor_clause_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2047` | _advisor_clause_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2064` | _advisor_clause_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:227` | localize_enums | `pfm-ai-service/finai_conversation.py` | _used_up |
| `pfm-ai-service/finai_conversation.py:235` | localize_enums | `pfm-ai-service/finai_conversation.py` | localize_enums |
| `pfm-ai-service/finai_conversation.py:447` | advisor_budget_arithmetic | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:480` | category_reduction_scenario | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:508` | knowledge_messages | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:563` | (module) | `pfm-ai-service/finai_conversation.py` | _catalog_line |
| `pfm-ai-service/finai_conversation.py:585` | semantic_messages | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:608` | model_messages | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:612` | model_messages | `pfm-ai-service/finai_conversation.py` | _dump |
| `pfm-ai-service/finai_conversation.py:708` | public_text_safe | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:732` | _numbers | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:745` | _knowledge_public_safe | `pfm-ai-service/finai_read_safety.py` | instruction |
| `pfm-ai-service/finai_conversation.py:816` | _derived_share_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:920` | _allocation_rate_cited | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1031` | absence_claim_error | `pfm-ai-service/finai_conversation.py` | _group_names |
| `pfm-ai-service/finai_conversation.py:1037` | absence_claim_error | `pfm-ai-service/finai_conversation.py` | _group_debts_present |
| `pfm-ai-service/finai_conversation.py:1037` | absence_claim_error | `pfm-ai-service/finai_conversation.py` | _presence |
| `pfm-ai-service/finai_conversation.py:1055` | error | `pfm-ai-service/finai_conversation.py` | public_text_safe |
| `pfm-ai-service/finai_conversation.py:1075` | error | `pfm-ai-service/finai_conversation.py` | _allocation_rate_cited |
| `pfm-ai-service/finai_conversation.py:1081` | error | `pfm-ai-service/finai_conversation.py` | _hypothetical_as_fact |
| `pfm-ai-service/finai_conversation.py:1091` | error | `pfm-ai-service/finai_conversation.py` | _advisor_meaning_error |
| `pfm-ai-service/finai_conversation.py:1214` | _meaning_issue | `pfm-ai-service/finai_conversation.py` | _analysis_value_matches |
| `pfm-ai-service/finai_conversation.py:1229` | _subject_issue | `pfm-ai-service/finai_conversation.py` | _analysis_value_matches |
| `pfm-ai-service/finai_conversation.py:1281` | analysis_reply_issues | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1299` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1325` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1487` | wallet_scope_error | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1557` | _row_label | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:1558` | _row_label | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1573` | _semantic_candidates | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:1581` | _semantic_candidates | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1662` | semantic_binding_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1758` | budget_items_covered | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1771` | budget_items_covered | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1824` | record_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1837` | record_counts_supported | `pfm-ai-service/finai_read_safety.py` | rfind |
| `pfm-ai-service/finai_conversation.py:1903` | numeric_evidence | `pfm-ai-service/finai_conversation.py` | _category_amounts |
| `pfm-ai-service/finai_conversation.py:1904` | numeric_evidence | `pfm-ai-service/finai_conversation.py` | _category_amounts |
| `pfm-ai-service/finai_conversation.py:1935` | numeric_evidence | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1970` | _category_amounts | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1973` | _category_amounts | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:2039` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _mentions |
| `pfm-ai-service/finai_conversation.py:2049` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:2080` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | advisor_budget_arithmetic |
| `pfm-ai-service/finai_conversation.py:2088` | numeric_text_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2089` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _advisor_clause_error |
| `pfm-ai-service/finai_conversation.py:2102` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:2121` | numeric_text_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2183` | transaction_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:2186` | transaction_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:2187` | transaction_counts_supported | `pfm-ai-service/finai_read_safety.py` | folded |
| `pfm-ai-service/finai_conversation.py:232` | localize_enums | `pfm-ai-service/finai_conversation.py` | _used_up |
| `pfm-ai-service/finai_conversation.py:475` | category_reduction_scenario | `pfm-ai-service/finai_conversation.py` | _category_amounts |
| `pfm-ai-service/finai_conversation.py:482` | category_reduction_scenario | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:710` | public_text_safe | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:749` | _knowledge_public_safe | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:765` | knowledge_text_safe | `pfm-ai-service/finai_conversation.py` | _numbers |
| `pfm-ai-service/finai_conversation.py:984` | _group_debts_present | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1011` | _group_names | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1300` | analysis_reply_issues | `pfm-ai-service/finai_conversation.py` | _meaning_issue |
| `pfm-ai-service/finai_conversation.py:1402` | partial_text | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1409` | partial_text | `pfm-ai-service/finai_conversation.py` | _without_connector |
| `pfm-ai-service/finai_conversation.py:1464` | financial_text_error | `pfm-ai-service/finai_conversation.py` | complete_budget_items |
| `pfm-ai-service/finai_conversation.py:1471` | financial_text_error | `pfm-ai-service/finai_conversation.py` | _date_value |
| `pfm-ai-service/finai_conversation.py:1471` | financial_text_error | `pfm-ai-service/finai_conversation.py` | _date_value |
| `pfm-ai-service/finai_conversation.py:1490` | wallet_scope_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1575` | _semantic_candidates | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1588` | _semantic_candidates | `pfm-ai-service/finai_conversation.py` | _row_label |
| `pfm-ai-service/finai_conversation.py:1759` | budget_items_covered | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1823` | record_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1826` | record_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1934` | numeric_evidence | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1973` | _category_amounts | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:2055` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _rounded_matches |
| `pfm-ai-service/finai_conversation.py:2065` | _advisor_clause_error | `pfm-ai-service/finai_conversation.py` | _mentions |
| `pfm-ai-service/finai_conversation.py:2127` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _expected_scenario_value |
| `pfm-ai-service/finai_conversation.py:2140` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | savings_scenario |
| `pfm-ai-service/finai_conversation.py:2187` | transaction_counts_supported | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:2188` | transaction_counts_supported | `pfm-ai-service/finai_conversation.py` | _decimal_or_none |
| `pfm-ai-service/finai_conversation.py:2188` | transaction_counts_supported | `pfm-ai-service/finai_conversation.py` | _decimal_or_none |
| `pfm-ai-service/finai_conversation.py:746` | _knowledge_public_safe | `pfm-ai-service/finai_conversation.py` | _protected |
| `pfm-ai-service/finai_conversation.py:1286` | analysis_reply_issues | `pfm-ai-service/finai_conversation.py` | _analysis_value_matches |
| `pfm-ai-service/finai_conversation.py:1290` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1303` | analysis_reply_issues | `pfm-ai-service/finai_conversation.py` | _subject_issue |
| `pfm-ai-service/finai_conversation.py:1465` | financial_text_error | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1603` | _semantic_candidates | `pfm-ai-service/finai_evidence.py` | metric_kind |
| `pfm-ai-service/finai_conversation.py:1671` | semantic_binding_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:1683` | semantic_binding_error | `pfm-ai-service/finai_conversation.py` | _value_matches |
| `pfm-ai-service/finai_conversation.py:1889` | numeric_evidence | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:2006` | _mentions | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2038` | _advisor_clause_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2106` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _rounded_matches |
| `pfm-ai-service/finai_conversation.py:2107` | numeric_text_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2187` | transaction_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:2188` | transaction_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:2188` | transaction_counts_supported | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:482` | category_reduction_scenario | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:776` | knowledge_text_safe | `pfm-ai-service/finai_conversation.py` | _numbers |
| `pfm-ai-service/finai_conversation.py:1293` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1307` | analysis_reply_issues | `pfm-ai-service/finai_conversation.py` | _analysis_value_matches |
| `pfm-ai-service/finai_conversation.py:1429` | partial_text | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1490` | wallet_scope_error | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:1586` | _semantic_candidates | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1594` | _semantic_candidates | `pfm-ai-service/finai_evidence.py` | at |
| `pfm-ai-service/finai_conversation.py:1759` | budget_items_covered | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:1891` | numeric_evidence | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:2108` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _mentions |
| `pfm-ai-service/finai_conversation.py:811` | _derived_share_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1302` | analysis_reply_issues | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2110` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _rounded_matches |
| `pfm-ai-service/finai_conversation.py:2114` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _number |
| `pfm-ai-service/finai_conversation.py:811` | _derived_share_error | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:1595` | _semantic_candidates | `pfm-ai-service/finai_read_safety.py` | safe_label |
| `pfm-ai-service/finai_conversation.py:1596` | _semantic_candidates | `pfm-ai-service/finai_intent_context.py` | fold |
| `pfm-ai-service/finai_conversation.py:2133` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _mentions |
| `pfm-ai-service/finai_conversation.py:2137` | numeric_text_error | `pfm-ai-service/finai_conversation.py` | _rounded_matches |
| `pfm-ai-service/forecaster.py:28` | get_daily_cashflow | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/forecaster.py:88` | forecast_balance | `pfm-ai-service/forecast_engine.py` | get_daily_cashflow |
| `pfm-ai-service/forecaster.py:90` | forecast_balance | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/forecaster.py:233` | forecast_spending | `pfm-ai-service/forecast_engine.py` | get_daily_cashflow |
| `pfm-ai-service/forecaster.py:280` | forecast_category_spending | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/forecaster.py:384` | forecast_goal_completion | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/forecaster.py:481` | (module) | `pfm-ai-service/forecast_engine.py` | forecast_balance |
| `pfm-ai-service/forecaster.py:30` | get_daily_cashflow | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/forecaster.py:92` | forecast_balance | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/forecaster.py:282` | forecast_category_spending | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/forecaster.py:386` | forecast_goal_completion | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/forecaster.py:483` | (module) | `pfm-ai-service/forecaster.py` | forecast_category_spending |
| `pfm-ai-service/forecaster.py:484` | (module) | `pfm-ai-service/forecaster.py` | forecast_goal_completion |
| `pfm-ai-service/main.py:29` | (module) | `pfm-ai-service/voice_ws.py` | attach_voice |
| `pfm-ai-service/main.py:848` | run_voice_chat | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/main.py:941` | action_agent_chat | `pfm-ai-service/finai_planning.py` | set |
| `pfm-ai-service/main.py:1057` | get_user_chat_sessions | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1058` | get_user_chat_sessions | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/main.py:1076` | get_session_messages | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/main.py:1095` | delete_chat_session | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/main.py:1112` | chat_with_ai | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1115` | chat_with_ai | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/main.py:1220` | api_forecast_balance | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1221` | api_forecast_balance | `pfm-ai-service/forecaster.py` | forecast_balance |
| `pfm-ai-service/main.py:1228` | api_forecast_spending | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1229` | api_forecast_spending | `pfm-ai-service/forecaster.py` | forecast_spending |
| `pfm-ai-service/main.py:1236` | api_forecast_category | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1237` | api_forecast_category | `pfm-ai-service/forecaster.py` | forecast_category_spending |
| `pfm-ai-service/main.py:1246` | api_top_category_forecasts | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1249` | api_top_category_forecasts | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/main.py:1277` | api_forecast_goals | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1278` | api_forecast_goals | `pfm-ai-service/forecaster.py` | forecast_goal_completion |
| `pfm-ai-service/main.py:1294` | api_get_anomalies | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1295` | api_get_anomalies | `pfm-ai-service/anomaly_detector.py` | scan_historical_anomalies |
| `pfm-ai-service/main.py:1306` | api_check_anomaly | `pfm-ai-service/anomaly_detector.py` | inspect_transaction |
| `pfm-ai-service/main.py:1324` | api_get_behavior_profile | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1325` | api_get_behavior_profile | `pfm-ai-service/behavior_profiler.py` | analyze_user |
| `pfm-ai-service/main.py:1340` | api_get_recommendations | `pfm-ai-service/database.py` | resolve_user_id |
| `pfm-ai-service/main.py:1341` | api_get_recommendations | `pfm-ai-service/recommender.py` | generate_recommendations |
| `pfm-ai-service/main.py:1351` | get_ai_admin_stats | `pfm-ai-service/database.py` | SessionLocal |
| `pfm-ai-service/main.py:75` | require_internal_authentication | `pfm-ai-service/operation_observation.py` | Observation |
| `pfm-ai-service/main.py:76` | require_internal_authentication | `pfm-ai-service/operation_observation.py` | set |
| `pfm-ai-service/main.py:77` | require_internal_authentication | `pfm-ai-service/finai_p0_trace.py` | begin |
| `pfm-ai-service/main.py:78` | require_internal_authentication | `pfm-ai-service/gateway_ops.py` | set |
| `pfm-ai-service/main.py:902` | action_agent_chat | `pfm-ai-service/voice_normalization.py` | normalize_voice |
| `pfm-ai-service/main.py:905` | action_agent_chat | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/main.py:931` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:950` | action_agent_chat | `pfm-ai-service/finai_planning.py` | reset |
| `pfm-ai-service/main.py:1138` | chat_with_ai | `pfm-ai-service/database.py` | AIChatMessage |
| `pfm-ai-service/main.py:1160` | chat_with_ai | `pfm-ai-service/agent.py` | run_chat |
| `pfm-ai-service/main.py:1167` | chat_with_ai | `pfm-ai-service/database.py` | AIChatMessage |
| `pfm-ai-service/main.py:1178` | chat_with_ai | `pfm-ai-service/main.py` | ChatResponse |
| `pfm-ai-service/main.py:78` | require_internal_authentication | `pfm-ai-service/gateway_ops.py` | operation |
| `pfm-ai-service/main.py:88` | require_internal_authentication | `pfm-ai-service/gateway_ops.py` | reset |
| `pfm-ai-service/main.py:89` | require_internal_authentication | `pfm-ai-service/operation_observation.py` | reset |
| `pfm-ai-service/main.py:90` | require_internal_authentication | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:91` | require_internal_authentication | `pfm-ai-service/finai_p0_trace.py` | end |
| `pfm-ai-service/main.py:94` | require_internal_authentication | `pfm-ai-service/gateway_ops.py` | set |
| `pfm-ai-service/main.py:894` | action_agent_chat | `pfm-ai-service/voice_settings.py` | integer |
| `pfm-ai-service/main.py:952` | action_agent_chat | `pfm-ai-service/main.py` | finish_action_chat |
| `pfm-ai-service/main.py:975` | action_agent_chat | `pfm-ai-service/main.py` | ActionChatResponse |
| `pfm-ai-service/main.py:980` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:1017` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:1025` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:1032` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:1041` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | event |
| `pfm-ai-service/main.py:1124` | chat_with_ai | `pfm-ai-service/database.py` | AIChatSession |
| `pfm-ai-service/main.py:1264` | api_top_category_forecasts | `pfm-ai-service/forecaster.py` | forecast_category_spending |
| `pfm-ai-service/main.py:94` | require_internal_authentication | `pfm-ai-service/gateway_ops.py` | operation |
| `pfm-ai-service/main.py:98` | require_internal_authentication | `pfm-ai-service/gateway_ops.py` | reset |
| `pfm-ai-service/main.py:892` | action_agent_chat | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/main.py:899` | action_agent_chat | `pfm-ai-service/voice_chat.py` | cancel_key |
| `pfm-ai-service/main.py:1198` | generate_daily_briefing | `pfm-ai-service/daily_briefing.py` | analyze |
| `pfm-ai-service/main.py:78` | require_internal_authentication | `pfm-ai-service/finai_p0_trace.py` | trace_id |
| `pfm-ai-service/main.py:981` | action_agent_chat | `pfm-ai-service/finai_p0_trace.py` | elapsed |
| `pfm-ai-service/main.py:970` | action_agent_chat | `pfm-ai-service/voice_chat.py` | cancel_key |
| `pfm-ai-service/main.py:961` | watch_cancel | `pfm-ai-service/voice_chat.py` | cancel_key |
| `pfm-ai-service/test_action_agent.py:17` | ActionAgentSchemaTests | `pfm-ai-service/action_agent.py` | TemporalContext |
| `pfm-ai-service/test_action_agent.py:77` | test_this_month_is_backend_authoritative | `pfm-ai-service/action_agent.py` | _apply_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:83` | test_previous_month_is_backend_authoritative | `pfm-ai-service/action_agent.py` | _apply_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:87` | test_combined_total_and_top_category_uses_expense_range | `pfm-ai-service/action_agent.py` | _apply_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:94` | test_new_turn_does_not_reuse_old_period | `pfm-ai-service/action_agent.py` | _apply_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:95` | test_new_turn_does_not_reuse_old_period | `pfm-ai-service/action_agent.py` | _apply_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:113` | test_month_comparison_has_two_authoritative_periods | `pfm-ai-service/action_agent.py` | _apply_overview_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:122` | test_declarations_are_gemini_compatible_while_runtime_stays_strict | `pfm-ai-service/action_agent.py` | items |
| `pfm-ai-service/test_action_agent.py:157` | test_child_wallet_balance_and_allowance_are_answered_from_one_read | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:173` | test_child_wallet_balance_only_handles_unlinked_account | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:197` | test_child_period_spending_lists_real_purchase_descriptions | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:228` | test_child_wallet_spending_list_includes_goal_deposits | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:284` | test_informal_child_income_uses_income_categories | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:310` | test_own_child_spend_proposal_uses_linked_wallet_and_category | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:320` | test_financial_calendar_uses_both_sources_and_full_month | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:329` | test_uncertain_personal_finance_widens_to_read_only_tools | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:334` | test_uncertain_personal_finance_widens_to_read_only_tools | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:339` | test_router_preserves_write_tools_for_creation_intent | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:340` | test_router_preserves_write_tools_for_creation_intent | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:348` | test_group_fund_request_resolves_real_groups_and_never_offers_personal_write | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:354` | test_group_fund_request_resolves_real_groups_and_never_offers_personal_write | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:363` | test_missing_amount_then_multiple_wallets_preserves_amount_and_narrative | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:371` | test_missing_amount_then_multiple_wallets_preserves_amount_and_narrative | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:386` | test_transfer_wallet_choices_exclude_explicit_destination | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:405` | test_text_followup_can_supply_amount_and_wallet_or_replace_previous_values | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:429` | test_cancel_draft_has_no_model_call_or_proposal | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:430` | test_cancel_draft_has_no_model_call_or_proposal | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:452` | test_short_draft_fragments_and_ordinal_remain_in_context | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:457` | test_short_draft_fragments_and_ordinal_remain_in_context | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:470` | test_advice_can_be_adopted_by_an_explicit_budget_request | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:485` | test_advice_can_be_adopted_by_an_explicit_budget_request | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:491` | test_advice_can_be_adopted_by_an_explicit_budget_request | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:504` | test_personal_spending_profile_uses_actual_amounts_and_no_write | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:543` | test_capability_answer_is_deterministic_and_creates_no_proposal | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:554` | test_polite_but_concrete_creation_request_remains_a_write | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:572` | test_installment_debt_uses_explicit_day_for_first_and_last_payment | `pfm-ai-service/action_agent.py` | _enrich_create_debt_schedule |
| `pfm-ai-service/test_action_agent.py:586` | test_installment_day_uses_current_month_when_still_upcoming | `pfm-ai-service/action_agent.py` | _enrich_create_debt_schedule |
| `pfm-ai-service/test_action_agent.py:652` | test_group_source_requires_explicit_choice | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:656` | test_group_source_requires_explicit_choice | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:686` | test_multi_intent_write_requests_which_should_be_done_first | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:699` | test_duplicate_named_wallets_are_disambiguated_in_choices | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:708` | test_router_uses_recent_context_for_ambiguous_follow_up | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:715` | test_combined_overview_does_not_inherit_schedule_period | `pfm-ai-service/action_agent.py` | _apply_overview_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:733` | test_structured_fast_path_only_handles_certain_result_shapes | `pfm-ai-service/action_agent.py` | _simple_read_fast_path |
| `pfm-ai-service/test_action_agent.py:746` | test_cost_wording_without_chi_routes_to_financial_overview | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:750` | test_explicit_report_period_is_not_replaced_by_current_month | `pfm-ai-service/action_agent.py` | _apply_overview_authoritative_filters |
| `pfm-ai-service/test_action_agent.py:782` | test_duplicate_read_call_is_served_from_request_cache | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:811` | test_calendar_answer_waits_until_both_sources_are_read | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:843` | test_write_loop_stops_at_valid_proposal_without_executing_it | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:887` | test_goal_contribution_reads_owned_resources_then_returns_proposal | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:43` | test_identity_and_arbitrary_arguments_are_forbidden | `pfm-ai-service/action_agent.py` | model_validate |
| `pfm-ai-service/test_action_agent.py:45` | test_identity_and_arbitrary_arguments_are_forbidden | `pfm-ai-service/action_agent.py` | model_validate |
| `pfm-ai-service/test_action_agent.py:49` | test_transaction_write_requires_correct_resource_shape | `pfm-ai-service/action_agent.py` | model_validate |
| `pfm-ai-service/test_action_agent.py:54` | test_transaction_write_requires_correct_resource_shape | `pfm-ai-service/action_agent.py` | model_validate |
| `pfm-ai-service/test_action_agent.py:61` | test_budget_sum_is_validated | `pfm-ai-service/action_agent.py` | model_validate |
| `pfm-ai-service/test_action_agent.py:119` | test_general_advice_does_not_require_personal_read | `pfm-ai-service/action_agent.py` | _requires_financial_read |
| `pfm-ai-service/test_action_agent.py:128` | test_declarations_are_gemini_compatible_while_runtime_stays_strict | `pfm-ai-service/action_agent.py` | model_validate |
| `pfm-ai-service/test_action_agent.py:131` | test_nested_schema_refs_are_resolved_before_defs_are_removed | `pfm-ai-service/action_agent.py` | _declaration |
| `pfm-ai-service/test_action_agent.py:138` | test_unresolvable_schema_reference_fails_closed | `pfm-ai-service/action_agent.py` | _normalize_gemini_schema |
| `pfm-ai-service/test_action_agent.py:255` | run | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:324` | test_financial_calendar_uses_both_sources_and_full_month | `pfm-ai-service/action_agent.py` | _calendar_period |
| `pfm-ai-service/test_action_agent.py:326` | test_financial_calendar_uses_both_sources_and_full_month | `pfm-ai-service/action_agent.py` | _calendar_period |
| `pfm-ai-service/test_action_agent.py:442` | test_short_draft_fragments_and_ordinal_remain_in_context | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:444` | test_short_draft_fragments_and_ordinal_remain_in_context | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:519` | test_empty_casual_response_is_an_error_not_a_proposal | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:523` | test_empty_casual_response_is_an_error_not_a_proposal | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:535` | test_capability_questions_never_expose_write_tools | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:555` | test_polite_but_concrete_creation_request_remains_a_write | `pfm-ai-service/action_agent.py` | _is_write_capability_question |
| `pfm-ai-service/test_action_agent.py:674` | test_exact_shares_must_match_named_members_and_stated_amounts | `pfm-ai-service/action_agent.py` | _guard_proposal |
| `pfm-ai-service/test_action_agent.py:677` | test_exact_shares_must_match_named_members_and_stated_amounts | `pfm-ai-service/action_agent.py` | _guard_proposal |
| `pfm-ai-service/test_action_agent.py:681` | test_exact_shares_must_match_named_members_and_stated_amounts | `pfm-ai-service/action_agent.py` | _guard_proposal |
| `pfm-ai-service/test_action_agent.py:729` | test_structured_fast_path_only_handles_certain_result_shapes | `pfm-ai-service/action_agent.py` | _simple_read_fast_path |
| `pfm-ai-service/test_action_agent.py:737` | test_structured_fast_path_only_handles_certain_result_shapes | `pfm-ai-service/action_agent.py` | _simple_read_fast_path |
| `pfm-ai-service/test_action_agent.py:739` | test_structured_fast_path_only_handles_certain_result_shapes | `pfm-ai-service/action_agent.py` | _simple_read_fast_path |
| `pfm-ai-service/test_action_agent.py:740` | test_structured_fast_path_only_handles_certain_result_shapes | `pfm-ai-service/action_agent.py` | _simple_read_fast_path |
| `pfm-ai-service/test_action_agent.py:761` | test_category_enrichment_uses_unique_authorized_read_candidate_only | `pfm-ai-service/action_agent.py` | _resolve_category_id |
| `pfm-ai-service/test_action_agent.py:766` | test_category_enrichment_uses_unique_authorized_read_candidate_only | `pfm-ai-service/action_agent.py` | _resolve_category_id |
| `pfm-ai-service/test_action_agent.py:767` | test_category_enrichment_uses_unique_authorized_read_candidate_only | `pfm-ai-service/action_agent.py` | _resolve_category_id |
| `pfm-ai-service/test_action_agent.py:861` | test_bare_spending_amounts_exclude_durations_and_counts | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/test_action_agent.py:862` | test_bare_spending_amounts_exclude_durations_and_counts | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/test_action_agent.py:905` | test_gemini_429_is_retried_with_a_small_bound | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:916` | test_gemini_rate_limit_honors_retry_after_and_budget | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:926` | test_daily_limit_is_not_retried | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:952` | test_gemini_timeout_stops_after_two_attempts | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:963` | test_financial_question_without_successful_tool_fails_closed | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:978` | test_write_request_without_valid_proposal_fails_closed | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:988` | test_non_retryable_sdk_error_is_not_retried | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:1003` | test_invalid_deadline_request_is_not_misclassified_as_timeout | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:1018` | test_turn_is_not_started_when_request_deadline_cannot_fit_it | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:110` | test_all_authoritative_relative_periods | `pfm-ai-service/action_agent.py` | _relative_period |
| `pfm-ai-service/test_action_agent.py:141` | test_router_limits_tools_by_module_and_supports_unaccented_text | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:142` | test_router_limits_tools_by_module_and_supports_unaccented_text | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:144` | test_router_limits_tools_by_module_and_supports_unaccented_text | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:145` | test_router_limits_tools_by_module_and_supports_unaccented_text | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:151` | test_child_wallet_balance_and_allowance_are_answered_from_one_read | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:176` | test_child_wallet_balance_only_handles_unlinked_account | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:236` | test_child_wallet_routes_depend_on_authenticated_scope | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:237` | test_child_wallet_routes_depend_on_authenticated_scope | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:239` | test_child_wallet_routes_depend_on_authenticated_scope | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:242` | test_child_wallet_routes_depend_on_authenticated_scope | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:244` | test_child_wallet_routes_depend_on_authenticated_scope | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:245` | test_child_wallet_routes_depend_on_authenticated_scope | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:422` | test_text_followup_can_supply_amount_and_wallet_or_replace_previous_values | `pfm-ai-service/action_agent.py` | run_action_chat |
| `pfm-ai-service/test_action_agent.py:536` | test_capability_questions_never_expose_write_tools | `pfm-ai-service/action_agent.py` | _is_write_capability_question |
| `pfm-ai-service/test_action_agent.py:560` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:561` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:562` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:563` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:565` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:567` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:569` | test_router_supports_wave_one_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:594` | test_router_supports_wave_two_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:596` | test_router_supports_wave_two_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:598` | test_router_supports_wave_two_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:600` | test_router_supports_wave_two_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:604` | test_router_supports_wave_three_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:606` | test_router_supports_wave_three_write_intents | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:617` | test_group_routing_varied_vietnamese_phrasing | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:620` | test_group_routing_varied_vietnamese_phrasing | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:621` | test_group_routing_varied_vietnamese_phrasing | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:632` | test_group_acceptance_prompts_are_routed_by_business_purpose | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:635` | test_group_acceptance_prompts_are_routed_by_business_purpose | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:123` | test_declarations_are_gemini_compatible_while_runtime_stays_strict | `pfm-ai-service/action_agent.py` | _declaration |
| `pfm-ai-service/test_action_agent.py:644` | test_group_acceptance_prompts_are_routed_by_business_purpose | `pfm-ai-service/action_agent.py` | _group_expense_purpose |
| `pfm-ai-service/test_action_agent.py:865` | test_bare_spending_amounts_exclude_durations_and_counts | `pfm-ai-service/action_dialog.py` | amounts |
| `pfm-ai-service/test_action_agent.py:939` | test_provider_500_and_503_have_a_bounded_retry | `pfm-ai-service/action_agent.py` | _invoke_with_controlled_retry |
| `pfm-ai-service/test_action_agent.py:643` | test_group_acceptance_prompts_are_routed_by_business_purpose | `pfm-ai-service/action_agent.py` | _route_tools |
| `pfm-ai-service/test_action_agent.py:644` | test_group_acceptance_prompts_are_routed_by_business_purpose | `pfm-ai-service/action_agent.py` | _group_source |
| `pfm-ai-service/test_action_agent.py:644` | test_group_acceptance_prompts_are_routed_by_business_purpose | `pfm-ai-service/action_agent.py` | _fold_text |
| `pfm-ai-service/voice_ws.py:100` | from_env | `pfm-ai-service/voice_settings.py` | integer |
| `pfm-ai-service/voice_ws.py:101` | from_env | `pfm-ai-service/voice_settings.py` | integer |
| `pfm-ai-service/voice_ws.py:103` | from_env | `pfm-ai-service/voice_vad.py` | Boundaries |
| `pfm-ai-service/voice_ws.py:222` | register_ticket | `pfm-ai-service/voice_session_auth.py` | trusted |
| `pfm-ai-service/voice_ws.py:232` | register_ticket | `pfm-ai-service/voice_session_auth.py` | model_validate_json |
| `pfm-ai-service/voice_ws.py:267` | voice_socket | `pfm-ai-service/voice_ws.py` | Connection |
| `pfm-ai-service/voice_ws.py:308` | __init__ | `pfm-ai-service/voice_vad.py` | Segmenter |
| `pfm-ai-service/voice_ws.py:79` | number | `pfm-ai-service/voice_settings.py` | integer |
| `pfm-ai-service/voice_ws.py:91` | from_env | `pfm-ai-service/voice_admission.py` | VoiceError |
| `pfm-ai-service/voice_ws.py:99` | from_env | `pfm-ai-service/voice_admission.py` | VoiceError |
| `pfm-ai-service/voice_ws.py:106` | from_env | `pfm-ai-service/voice_admission.py` | VoiceError |
| `pfm-ai-service/voice_ws.py:112` | from_env | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/voice_ws.py:112` | from_env | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/voice_ws.py:174` | start_voice | `pfm-ai-service/voice_settings.py` | require_enabled |
| `pfm-ai-service/voice_ws.py:175` | start_voice | `pfm-ai-service/voice_ws.py` | Settings |
| `pfm-ai-service/voice_ws.py:183` | start_voice | `pfm-ai-service/voice_session_auth.py` | VoiceSessionAuth |
| `pfm-ai-service/voice_ws.py:188` | start_voice | `pfm-ai-service/voice_vad.py` | Silero |
| `pfm-ai-service/voice_ws.py:203` | start_voice | `pfm-ai-service/voice_ws.py` | Runtime |
| `pfm-ai-service/voice_ws.py:321` | __init__ | `pfm-ai-service/voice_chat.py` | VoiceConversation |
| `pfm-ai-service/voice_ws.py:363` | authorized | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:365` | authorized | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:367` | authorized | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:488` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:490` | control | `pfm-ai-service/voice_ws.py` | ClientEvent |
| `pfm-ai-service/voice_ws.py:510` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:535` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:602` | cancel | `pfm-ai-service/voice_vad.py` | Segmenter |
| `pfm-ai-service/voice_ws.py:610` | audio | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:612` | audio | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:616` | audio | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:620` | audio | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:625` | audio | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:691` | dispatch | `pfm-ai-service/voice_vad.py` | make_wav |
| `pfm-ai-service/voice_ws.py:88` | from_env | `pfm-ai-service/voice_ws.py` | valid_origin |
| `pfm-ai-service/voice_ws.py:172` | start_voice | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/voice_ws.py:178` | start_voice | `pfm-ai-service/voice_admission.py` | VoiceError |
| `pfm-ai-service/voice_ws.py:190` | start_voice | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/voice_ws.py:190` | start_voice | `pfm-ai-service/voice_chat.py` | VoiceChat |
| `pfm-ai-service/voice_ws.py:192` | start_voice | `pfm-ai-service/voice_settings.py` | flag |
| `pfm-ai-service/voice_ws.py:203` | start_voice | `pfm-ai-service/voice_stt.py` | from_env |
| `pfm-ai-service/voice_ws.py:342` | emit | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:428` | write | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:462` | heartbeat | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:492` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:496` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:515` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:538` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:544` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:645` | audio | `pfm-ai-service/voice_ws.py` | Turn |
| `pfm-ai-service/voice_ws.py:179` | start_voice | `pfm-ai-service/voice_settings.py` | integer |
| `pfm-ai-service/voice_ws.py:195` | start_voice | `pfm-ai-service/voice_speechify.py` | from_env |
| `pfm-ai-service/voice_ws.py:484` | read | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:500` | control | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:636` | audio | `pfm-ai-service/voice_ws.py` | StopSession |
| `pfm-ai-service/voice_ws.py:652` | audio | `pfm-ai-service/voice_chat.py` | new_turn_id |
| `pfm-ai-service/voice_ws.py:654` | audio | `pfm-ai-service/voice_vad.py` | Segmenter |
| `pfm-ai-service/voice_ws.py:746` | finish_playback | `pfm-ai-service/voice_admission.py` | VoiceError |
| `pfm-ai-service/voice_ws.py:88` | from_env | `pfm-ai-service/voice_ws.py` | valid_origin |

</details>

<details>
<summary>Đối chứng cây Vite/Expo và tên import của các ứng viên giao diện</summary>

| File | LOC | Từ điểm vào | Import/re-export đi vào |
| --- | --- | --- | --- |
| `frontend-app/src/components/AppStatusBar.tsx` | 12 | Chưa thấy | — |
| `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts` | 63 | Chưa thấy | — |
| `frontend-app/src/modules/onboarding/components/FinoraOnboardingWalkthrough.tsx` | 1054 | Có | frontend-app/App.tsx:21 import { FinoraOnboardingWalkthrough } |
| `frontend-app/src/modules/onboarding/components/OnboardingWizardModal.tsx` | 923 | Chưa thấy | — |
| `frontend-web/src/modules/admin/components/ai-gateway/AiGatewayConfigTab.tsx` | 386 | Chưa thấy | — |
| `frontend-web/src/modules/ai-assistant/api/aiApi.ts` | 299 | Có | frontend-web/src/modules/financial-forecast/screen/FinancialForecastScreen.tsx:10 import {    getBalanceForecast,    getTopCategoryForecasts,    getGoalsForecast,    type BalanceForecastResponse,    type CategoryForecastResponse,    type GoalForecastResponse,  }; frontend-web/src/modules/spending-analysis/screen/SpendingAnalysisScreen.tsx:11 import {    getBehaviorProfile,    getSpendingAnomalies,    getAiRecommendations,    type BehaviorProfileResponse,    type AnomalyItem,    type RecommendationResponse,  } |
| `frontend-web/src/modules/budget-goals/screen/BudgetAndGoalsScreen.tsx` | 67 | Chưa thấy | — |
| `frontend-web/src/modules/child-wallet/screen/ChildCashFlowScreen.tsx` | 89 | Chưa thấy | — |
| `frontend-web/src/modules/financial-reports/screen/FinancialReportScreen.tsx` | 66 | Chưa thấy | — |
| `frontend-web/src/modules/onboarding/components/FinoraOnboardingWalkthrough.tsx` | 759 | Có | frontend-web/src/modules/app/screen/AppScreen.tsx:12 import { FinoraOnboardingWalkthroughWeb } |
| `frontend-web/src/modules/onboarding/components/OnboardingWizardModal.tsx` | 418 | Chưa thấy | — |

</details>

## 3. Định lượng và các thành phần có thể bỏ

Mỗi cặp là **file / LOC vật lý**. Lấy file đã track và untracked không ignore, bỏ báo cáo Phase 2, nguồn phục hồi, vendor và build output. SQL có cột riêng kể cả demo/test fixture. Script gồm seed, benchmark, live/diagnostic và cấu hình build viết bằng code. Test gồm các suite và tập contrast. Build/cache và vendor đếm file trong nhóm thư mục/extension xác định ở working tree gồm cả ignored; gồm cả binary, vì vậy không cộng LOC vào chỗ mã ứng dụng. Metadata nội bộ Git và dữ liệu hiện trường không thuộc số LOC. 

| Module | Runtime | Test | Script/config code | Migration/SQL | Build/cache sinh ra (file) | Vendor (file) |
| --- | --- | --- | --- | --- | --- | --- |
| backend | 538 / 54.971 | 73 / 11.201 | 1 / 189 | 91 / 4.093 | 14.002 | 28.263 |
| frontend-web | 182 / 80.049 | 0 / 0 | 2 / 63 | 1 / 31 | 152 | 28.263 |
| frontend-app | 172 / 95.092 | 0 / 0 | 1 / 23 | 0 / 0 | 0 | 38.580 |
| pfm-ai-service | 57 / 25.523 | 29 / 6.973 | 9 / 1.679 | 0 / 0 | 106 | 29.712 |
| ai | 21 / 4.016 | 3 / 583 | 9 / 1.654 | 0 / 0 | 18 | 0 |
| database | 0 / 0 | 0 / 0 | 4 / 1.069 | 3 / 319 | 0 | 0 |
| tests | 0 / 0 | 88 / 12.750 | 0 / 0 | 0 / 0 | 35 | 0 |
| acceptance-finai | 0 / 0 | 6 / 444 | 137 / 10.497 | 2 / 10 | 3 | 0 |
| nginx | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 |
| (root) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 |
| Tổng | 970 / 259.651 | 199 / 31.951 | 163 / 15.174 | 97 / 4.453 | 14.316 | 125.012 |

Dung lượng file logic **3400.55 MiB** nhóm build/cache và **1790.34 MiB** vendor. File có provenance hoặc backup nằm trong khu vực giữ riêng. Không dùng số dung lượng này làm ước tính có thể xóa. Phân nhóm nguồn khác Phase 1 do tách script, SQL, test và evidence; tổng hai phase không phải delta sửa code.

| Nhóm đề xuất | File hoặc vùng có bằng chứng | LOC | Điều kiện |
| --- | --- | --- | --- |
| A — Thân bị ghi đè và import | 5 file chứa span, 0 file runtime nguyên vẹn | 713 | AN-01/02/03, AN-06, J-01; hồi quy import và worker trên snapshot chốt |
| A — Vendor đã track | 1.459 file venv theo Phase 1 | 0 LOC ứng dụng | Kiểm tra lại Git index và môi trường tách biệt. Bytecode staged từ phiên khác giữ quyền sở hữu. |
| B — UI/adapter + DTO/enum | 11 file nguyên vẹn và 4 export trong aiApi.ts | 2141 (2024 UI + 83 Java + 34 Web export) | W-01/W-02/J-02; kiểm caller ngoài repo và hồi quy. Đếm mỗi file một lần. |
| B — Helper cũ | 2 file analytics chứa 2 helper và 1 bảng archetype | 68 | AN-04; kiểm export/notebook và pickle tương thích. |
| B — FinAI WIP | 3 file, 4 ký hiệu | 31 | F-01, re-audit Phase 4; test-contract và fallback giữ riêng. |
| C — Hợp nhất | Group và báo cáo Web: hai file. Chat/Voice và FinAI lifecycle chưa định lượng thêm. | 29 | W-03/W-05 có body và binding tương đương. Hồi quy Group và report/export trước khi hợp nhất. Đo riêng W-04 khi thiết kế contract. |
| D — Bắt buộc giữ | Bảo mật/authorization/evidence, schema, route còn dùng, QA/rollback và docs nghiệm thu. | Không tính giảm | Phạm vi gồm cả lớp động và file ngoài runtime. 208 tài liệu Phase 1 được giữ để chuẩn hóa hoặc lưu lịch sử. |
| E — Chờ minh chứng | Legacy HTTP, dependency gián tiếp, profile thao tác và fallback cần trace. | Chưa định lượng | Telemetries/consumer ngoài, config runtime được duyệt, kiểm tra snapshot đúng. |

Các khoảng dòng dưới đây bao gồm thân code và comment bên trong định nghĩa, bỏ khoảng trắng ngoài node AST. Tính cả số dòng import tách rời, đếm hợp các khoảng phần cắt để tránh trùng. “Chắc chắn” giới hạn ở hành vi entry point hiện có và binding đã kiểm tra. Sau khi PO duyệt vẫn cần dùng snapshot phù hợp và kiểm tra hồi quy đã nêu.

| ID · Kết luận | File, ký hiệu, dòng và bằng chứng | Phụ thuộc, xử lý và kiểm thử sau duyệt |
| --- | --- | --- |
| AN-01 · A · 247 LOC | **pfm-ai-service/forecaster.py:20–81,83–227,229–268**, lần lượt là định nghĩa cũ **get_daily_cashflow**, **forecast_balance**, **forecast_spending**. **:474–478** bind đè ba tên bằng **forecast_engine**. Không có route, decorator, capture alias hoặc call module-level trước khi bind. **forecast_category_spending:270–377** và **forecast_goal_completion:379–470** khác nhóm và còn được gọi. | **main.py:1207**, **tools.py:398/425/444**, **test_ai_analytics.py:18** và **benchmark_ai.py:28** lấy export sau import. Bỏ ba thân cũ, giữ facade và public signature. Hồi quy balance/spending, category/goal, cold start, timezone, schema JSON, import bằng tên cũ và literal __main__. |
| AN-02 · A · 172 LOC | **pfm-ai-service/anomaly_detector.py:42–213**, class **AnomalyDetector** cũ. **:216** bind sang **anomaly_engine.AnomalyDetector**, **:217** mới tạo **detector**. Class cũ không có decorator hay constructor ở cấp module trước binding. | **main.py:1281**, **tools.py:463**, benchmark và test dùng detector mới. Bỏ thân cũ và giữ alias, singleton, contamination và result contract. Hồi quy list, check, đánh giá cold/warm, giao dịch lịch sử/timezone và lỗi đầu vào. |
| AN-03 · A · 290 LOC | **pfm-ai-service/behavior_profiler.py:63–352**, class **BehaviorProfiler** cũ. **:355–356** bind class engine rồi tạo **profiler**. **main.py:1314**, **recommender.py:20** và **tools.py:488** import đối tượng sau binding. | Giữ module path, **profiler** và provenance. Hồi quy profile 50/30/20, cold start, child scope, nhóm danh mục và recomendation. Kiểm tra FinAI tool **get_spending_profile** và receipts trên fixture. |
| AN-04 · B · 68 LOC | **anomaly_detector.py:14–19,21–40** (26 LOC), **behavior_profiler.py:20–61** (42 LOC) chỉ được bản thân cũ dùng trong graph đã quét. Đây là tên public của facade nên tách khỏi số A. | Xác minh consumer ngoài repo, pickles, notebooks và script dùng gói trực tiếp. Nếu có hợp đồng legacy, giữ wrapper hoặc migrate caller riêng. Chạy import theo gói và benchmark đã ghim. |
| AN-05 · D · benchmark | **pfm-ai-service/benchmark_ai.py:35–43,93–116** lấy source bằng **git show HEAD:...** rồi exec. AST của ba bản HEAD hiện thấy alias engine ở đúng cuối file. “before” và “after” có thể cùng bind engine mới; cache/state và dataset khác nhau có thể làm số đo khác dù implementation giống. | Giữ harness, fixture và kết quả lịch sử. Khi audit lại, chỉ định commit trước tối ưu theo SHA và lưu provenance để kiểm chứng cách lấy baseline. Bài kiểm thử báo cáo phải xác nhận hai implementation IDs khác nhau. |
| J-01 · A · 3 LOC | **AccountController.java:14,20** import **DateTimeFormat**, **LocalDate** và **AdminReplyFeedbackRequest.java:3** import **NotBlank**. Các tên không xuất hiện ở token thực thi, annotation hoặc kiểu trong file tương ứng. | Chỉ bỏ import. Compile Java và smoke account/admin DTO. Đường dẫn Java đầy đủ trong phụ lục dependency/API. |
| AN-06 · A · 1 LOC | **forecaster.py:3** lặp **Dict**, **Any**, **List**, dòng **:9** vẫn cung cấp cùng tên. | Giữ một khai báo. Import smoke theo mô tả AN-01. |
| J-02 · B | **backend/src/main/java/com/finance/finance/common/enums/OAuthProvider.java:3**. **SuggestCategoryRequest.java:16** và **CategorySuggestionResponse.java:16** thuộc **backend/src/main/java/com/finance/finance/modules/category/dto/**, có Lombok và nested DTO nhưng không tìm thấy Java route/service sử dụng. Category API cần tra cứu trong ma trận, tìm theo HTTP contract và tên class đầy đủ. | Kiểm tra Springdoc, Jackson reflection/class-name config, swagger, clients ngoài repo và Google sign-in trước khi bỏ từng DTO/enum. Giữ dữ liệu Category và contracts khác. |
| J-03 · E | **modules/admin/repository/AuditLogRepository.java:13** chỉ có tên khai báo và proxy Spring Data; **SystemAuditLogRepository** mang điểm truy cập riêng của module audit. Một bean có thể được chọn qua generic/qualifier. | Giữ đến khi chụp Spring bean wiring và kiểm được admin audit/retention, criteria và startup. |
| F-01 · B · 31 LOC · WIP | **pfm-ai-service/finai_read_safety.py:617–636 budget_at_limit** (20), **finai_conversation.py:688–690 WriteIntentDecision** và **:693–699 parse_write_intent** (10 LOC), **finai_intent_context.py:655 SEMANTIC_INTENTS** (1). Parse có một cạnh vào model ở dòng 696. Không có consumer khác hoặc decorator đăng ký route trong phần đã quét. Tổng 31 LOC. | Python module mới/untracked của Phase 4. Sau phase chốt, xác minh import, dynamic registration, tests và đường policy mới trước khi bỏ. Replay WRITE proposal/confirm, register/intent classification và kiểm tra contract được dùng. |
| F-02 · Giữ test-contract · 13 LOC · WIP | **action_agent.py:1529–1530 _declaration**, **:3023–3025 _resolve_category_id**, **:6363–6370 _eligible_write_confirmation**. Runtime có biến thể đang gọi **_declaration_for_name / _declarations_for**; ba helper trên có caller từ **test_action_agent.py:8,11** và **tests/finai-acceptance/test_typed_publication.py:206,230**. **finai_intent_context.py:537–539 excluded_selectors** cũng có test consumer riêng. | Hợp nhất fixture hoặc chuyển test sang đường production khi coverage tương đương. Giữ rule và assertion về write scope, category resolver và lịch sử. Chưa cộng vào LOC có thể bỏ. |
| F-03 · Giữ test-contract · WIP | **finai_typed_reply.py:569 validate_references,573 render_blocks,578+ _resolve_references** có người gọi test typed publication/presentation/business semantics. **finai_conversation.py:265,1439** còn dùng **offered_facts**; evidence và kiểm số vẫn hoạt động. | Có thể tách tập test helper và bộ kiểm fact. Giữ test snapshot, verifier/fact adapter, receipt và render fallback đã publish. Replay dữ liệu theo chủ thể và khoản tiền thiếu/có nhiều scope. |
| W-01 · B · 8 file UI/API | **aiChatApi.ts** Mobile 63 LOC, **BudgetAndGoalsScreen.tsx** 67, **ChildCashFlowScreen.tsx** 89, **FinancialReportScreen.tsx** 66, **AiGatewayConfigTab.tsx** 386, **AppStatusBar.tsx** 12, hai **OnboardingWizardModal.tsx** 923/418. AST không có direct import, re-export từ barrel, require hoặc lazy call nào trỏ vào tám file. Entry points đã kiểm tra ở phụ lục. Khối wizard thực tế ở **FinoraOnboardingWalkthrough** Web/Mobile. | Đối chiếu Expo OTA/deep link, auth/admin role, implicit template/config và CSS đi kèm. Kiểm thử finance reports, child flow, AI Gateway, onboarding, status bar và legacy app trước khi đề xuất xóa từng file. Không tính CSS/asset vào 2.024 LOC. |
| W-02 · B · 4 hàm Web | **frontend-web/src/modules/ai-assistant/api/aiApi.ts:169,177,187,197** gồm **sendChatMessage**, **getChatSessions**, **getSessionMessages**, **deleteChatSession**. **FinancialForecastScreen.tsx:10**, **SpendingAnalysisScreen.tsx:11** có named imports khác, kiểm tra chúng trước khi bỏ export. File vẫn là client analytics đang chạy. Mobile wrapper đối ứng đã tính trong W-01. | Chỉ bỏ bốn export sau khi xác minh API package ngoài workspace và alias. Chạy forecast, spending analytics, FinAI conversation list/detail/delete. Giữ nguồn Spring tương thích đến khi rollout duyệt. |
| W-03 · C · 18 LOC | **frontend-app/src/modules/group/screen/GroupScreen.tsx:561–569,571–579** có hai bản lặp khớp từng dòng sau khi bỏ indent tại **:3319–3327,:3329–3337**. Cả hai capture cùng currentUser (**:178**) và members (**:319**). **GroupScreen.tsx:110**, **FloatingChatIcons.tsx:131** và **GroupManagementScreen.tsx:89** cùng định dạng ngày phân đoạn chat, chưa tính chung span vì cần kiểm locale và invalid-date. | Bỏ hai định nghĩa lồng, dùng helper cùng file. Kiểm thử role, payer/contributor bị thiếu, nicknames/email fallback, timezone, start-of-day, và chat realtime. |
| W-05 · C · 11 LOC | **frontend-web/src/modules/financial-reports/screen/FinancialReportsDashboardScreen.tsx:61–71** và **:992–1002** có thân formatDateVN giống từng dòng sau chuẩn hóa indent, cùng quy tắc ngày ISO hoặc tháng. Calls 1039,1040,1231,1286,1322,1323 nằm trong nhánh export; bản ngoài nhận type rộng hơn. | Dùng formatter ngoài cho XLSX/PDF/filename. Hồi quy null, ngày theo tháng/quý, tên file và Excel rows. |
| W-04 · C | Web/Mobile **finAiAgentApi.ts**, **aiHttpError.ts** và **FinAiActionCard.tsx** có contract lỗi, proposal, confirm/cancel; hai surface mobile **FloatingChatIcons.tsx:556–617**, **AiAssistantScreen.tsx:272–397** thực hiện điều phối trạng thái action riêng. | Dùng chung schema/normalizer và state transition thuần nếu cùng semantics. Giữ networking, interaction và transport riêng; test auth refresh, error status/correlation, cancel, duplicate confirm, timeout, voice ticket và realtime. |
| F-04 · D | **FinAiInternalToolController.java** kiểm scope và receipt, **FinAiFinalAuthorization.java** kiểm quyền công bố, **FinAiChatService.java** kiểm capability khi lưu. **finai_evidence.py**, typed facts, verifier và publication là các lớp hợp đồng liên kết nhau. | Bảo toàn lớp kiểm chứng/phân quyền. Test tenant/child/member, stale receipt, prompt dữ liệu lỗi, WRITE idempotency và đối chiếu mỗi mã lỗi qua Java và Python. |

## 4. FinAI — đối chiếu audit trước và mô hình hiện tại

| Giả thuyết đã được ghi | Kết luận cập nhật, vị trí và điều kiện |
| --- | --- |
| Python Agent V1 là đường dead | **pfm-ai-service/main.py:14,764,1054–1106** còn đăng ký HTML/legacy chat/history; **:1107+** dẫn đến **agent.py:77**, **agent.py:4–9** import LangGraph, tool registry **tools.py** và guard legacy. Docker production không chứng minh API đã ngừng vận hành, và script/consumer nội bộ vẫn có thể gọi. Xếp legacy có route, chưa tìm thấy consumer production đã xác minh. Luồng demo HTML có fetch tới API protected ở file này, cần xác minh ingress/secret injection trong môi trường phê duyệt trước khi tuyên bố hoạt động hay bỏ hẳn. |
| Spring chat legacy và Python chat legacy là cùng đường | **FinAiLegacyController.java:18–47** đi qua Spring chat service và history; Java **FinAiAgentClient.java:73** gọi Python **/api/v1/agent/chat**. Spring legacy vẫn có in-repo test từ **tests/finai-p1/clone_publication_gate.py** và Nginx có legacy location. App version cũ có thể còn dùng. Chỉ Web/Mobile wrapper chưa thấy caller; retirement hai service cần kế hoạch riêng. |
| Conversation luôn bật nên renderer cũ có thể xóa | **main.py:920** mặc định biến env là true, có phép cấu hình false và test đặt false tại **test_finai_connection.py:332**. **run_action_chat** có default khác đường HTTP. Ngoài nhánh fallback **exchange is None**, **_publish_conversation:5811,5935** gọi **verified_reply** trên conversation có memo/evidence. Không xóa renderer, guard hoặc fallback; phân tích từng call site và test profile true/false, kiến thức + dữ liệu, advisor repair và đoạn có/thiếu receipt. |
| Planner/deterministic và rendered typed blocks là một pipeline | **finai_planning.py:167–220** gọi READ plan theo cờ parallel mặc định false; **render_plan:289–406** có consumer ở **action_agent.py:4560**, còn **_run_action_chat** và publication có đường gọi **render_read_metrics** ở **4473/4497/5595**. **FactBlock** typed snapshot test và **offered_facts** runtime khác mục tiêu. Chỉ tách lớp test khi giữ parity. |
| Prompt/intent cũ đã dư | **action_agent.py:640,678,3378–3394,5020–5025** còn dựng prompt cho nhiều route; **finai_conversation.py:501,548,576,588** tạo message knowledge/semantic/model. **chat_guard.py** chịu scope, **finai_intent_policy.py** chịu loại intent và **finai_intent_context.py** theo state. Chỉ **SEMANTIC_INTENTS** là ứng viên không tham chiếu ở snapshot này. Kiểm trạng thái follow-up, confidence, out-of-scope, mệnh đề ghép, time/category routing và hành vi tool trước khi hợp nhất prompt. |
| Advisor cũ có thể thay toàn bộ bằng phân tích mới | **_publish_conversation:5832+** còn đi qua **advisor_reply_issues** và gọi **analysis_reply_issues** khi có bundle phân tích. **finai_conversation.py:374–493** có kịch bản savings/purchase/reduction; **finai_analysis/** tính metrics và limits. Cần đối chiếu phép làm tròn, provenance, typed facts, semantics và hypothetical statements. Hai verifier có phần khác nhau; giữ tới khi có replay chứng minh kiến trúc thay thế cùng chức năng. |
| Các vế advisor/fallback ở repair cũ là dead tuyệt đối | Condition **action_agent.py:6045** nằm sau block advisor **:5832–5955** kết thúc bằng trả kết quả. Vế đọc advisor ở repair có bằng chứng control-flow rằng luôn false trên luồng tuần tự của hàm, nhưng kích hoạt, mutation và mã lỗi đã đổi. Hai fallback **:6075–6078** chưa tính LOC loại bỏ; **unsupported_budget_scope/unsupported_advisor_feasibility** còn có producers ở **finai_conversation.py:1322,2045,2059,2062** và các caller khác. Xác minh đồ thị producer từng code tại snapshot Phase 4, chỉ tách điều kiện đã chứng minh; giữ kiểm chứng và mã lỗi công bố có đường khác. |
| Cờ tắt ở cấu hình mặc định là mã chết | **FINAI_P4_PARALLEL_READ**, **FINAI_P1_DISABLE_MEMO** và **FINAI_P0_TRACE** có default tĩnh và test explicit (**test_p4_planning.py**, **test_safety.py**, **test_finai_p0_trace.py**). Chức năng vận hành có thể bật. Cần chính sách cấu hình và bằng chứng deployment trước khi retirement. Hiện giữ. |
| Forecast/anomaly/recommendation chỉ còn legacy | FastAPI **main.py:1207–1330** đăng ký độc lập analytics, Java **AiAnalyticsController** và **AiAnalyticsClient** gọi các đường đó, có Web/Mobile forecast và admin. FinAI **get_spending_profile** còn gọi profile có provenance. Cắt thân định nghĩa bị ghi đè theo AN-01–03, giữ façade, recommender, routes, engine và adapter provenance. |
| Voice là bản sao Chat | **main.py:844–852,867–943**, **voice_ws.py**, **VoiceChatController** cho thấy dùng chung agent và biên quyền đọc. STT timestamp, cancel/streaming, ticket, normalization và ngân sách Voice là chức năng riêng. Chỉ đặt contract/fixture chung, giữ hồi quy bind, cleanup phiên, timeout và quyền publish. |

### Căn cứ tĩnh cho nhánh điều kiện

Đồ thị nhánh ưu tiên phân biệt ba loại. **Bị ghi đè vô điều kiện sau khi nạp module** có bằng chứng thứ tự AST/import và không có capture trước đó. **Theo feature flag** chỉ không chạy khi cấu hình đó hiện hữu, kiểm tra lại trong profile được duyệt. **Fallback có producer ràng buộc** phải truy từ lỗi, đoạn repair và dữ liệu có thể thay đổi trước khi coi bất khả đạt. Khi cờ ở service Python qua Java request projection, nhận định cần cả hai phía cùng snapshot.

## 5. 30 file runtime lớn nhất

Xếp hạng theo LOC vật lý. CSS và StyleSheet được tính vì tham gia runtime. LOC được tính theo span có bằng chứng, không dùng phần trăm mục tiêu. Cột “0” nghĩa là chưa định lượng phần bỏ được trong chính file đó. Hàng có WIP phản ánh thay đổi sẵn trong working tree, cần rà lại. Để đọc theo chức năng, xem symbol/điểm vào ngay trong bảng và cạnh call tại phụ lục.

| # | File | LOC | Hàm/method | Class | Snapshot | Trách nhiệm | Ký hiệu / dòng | Trùng lặp và ứng viên | LOC theo bằng chứng | Hướng tách / hồi quy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `frontend-web/src/modules/group/screen/GroupManagementScreen.tsx` | 8710 | 691 | 0 | WIP | Invitations, group lifecycle, contribution period, ledger, chat and child wallet | loadMonthlyFundStats:544 · handleSendMessage:710 · handleCreateExpense:1035 · handleCreateChildWallet:1472 | W-03, grouped chat actions mirror FloatingChatIcons and Mobile Group | 0 | Separate membership, fund ledger, child wallet and chat adapters around existing state/route. Test role and realtime. |
| 2 | `frontend-app/src/modules/group/screen/GroupScreen.tsx` | 6837 | 490 | 0 | Đã track | Mobile group navigation, balance and split, chat, member actions | loadGroupDetailData:638 · handleSendMessage:846 · handleSettleDebt:1315 | W-03, duplicate display-name helpers at 561/571 and 3319/3329 | 18 C | Factor pure name/transaction utilities first, then split chat and settlement with the group state owner. Test guest/member/child. |
| 3 | `pfm-ai-service/action_agent.py` | 6457 | 138 | 44 | WIP | Tool schema, deterministic route, planner, preflight, model invocation and publication | _deterministic_read_plan:784 · _semantic_turn:3394 · _run_action_chat:3422 · _publish_conversation:5772 | F-02 test-only, conditional legacy/repair. Runtime fallback still uses verifier | 0 | Separate schema registry and invocation/response publication only after route and READ/WRITE replay. |
| 4 | `frontend-app/src/modules/debts/screen/DebtScreen.tsx` | 4635 | 135 | 0 | Đã track | Debt read/write, installment schedule, payment and amount/date parsing | DebtScreen:229 · calculateDefaultFirstPaymentDate:478 · handleRecordPayment:646 | Date/payment draft logic overlaps Web Debt; no parity study | 0 | Move pure date/amount schedule helpers, retain assumptions by frequency and timezone. Test debt/payment matrix. |
| 5 | `frontend-app/src/modules/group/screen/GroupScreen.styles.ts` | 4020 | 0 | 0 | Đã track | Mobile Group styles, overlays, chat layout and finance panes | StyleSheet consumed by GroupScreen import line 12 | Same visual concepts repeated across widgets, platform variants require visual coverage | 0 | Group style extraction around owning child components and theme tokens. Compare family/roommates, dark mode. |
| 6 | `frontend-app/src/modules/reminders/screen/RemindersScreen.tsx` | 3962 | 120 | 0 | Đã track | Schedule/calendar state, preset and editor, list/detail | RemindersScreen:142 · loadAllData:203 · handleSaveSchedule:692 | Date recurrence and preset data overlaps Web reminders | 0 | Extract recurrence inputs and list/calendar components. Test end-of-month, overdue and timezone. |
| 7 | `frontend-app/src/modules/transactions/screen/TransactionsScreen.tsx` | 3664 | 91 | 0 | Đã track | Mobile transaction list and update/delete, OCR receipt and export | TransactionsScreen:81 · replaceReceipt:110 · handleSaveEditTx:212 · fetchTransactions:428 | CashFlowManagementScreen owns similar CRUD/report flow | 0 | Separate query lifecycle and receipt editor, keep writes and export parity. Test filters, transfer and receipts. |
| 8 | `frontend-app/src/modules/group/components/kid-wallet/ChildWalletDetailModal.tsx` | 3568 | 100 | 0 | WIP | Child wallet account details, parent requests, chore approval and deposit | loadRequests:193 · loadChores:206 · handleCreateSpendSubmit:294 · handleDepositSubmit:330 | GroupManagementScreen contains parallel lifecycle actions, authorization differs by role | 0 | Split wallet metadata from chore/spend state after Phase 4. Test owner, child and cross-group media. |
| 9 | `frontend-web/src/App.css` | 3227 | 0 | 0 | Đã track | Global Web styles, layout/theme, controls and responsive rules | App imports App.css; CSS pass lacks full selector reachability | Local styles may overlap global tokens; selector ownership requires DOM evidence | 0 | Map global variables and dynamic classes to route screenshots. Move rules with component owner. |
| 10 | `frontend-app/src/components/FloatingChatIcons.tsx` | 3036 | 147 | 0 | Đã track | Floating group and FinAI chat, attachments, action/history, overlay styling | FloatingChatIcons:216 · handleSendGroupMessage:457 · handleConfirmAiAction:571 | W-03/W-04 duplicate chat date helpers and action lifecycle | 0 | Extract message list/hook and proposal transitions. Test media, cancel and remount on popup. |
| 11 | `frontend-app/src/modules/scan-invoice/screen/ScanInvoiceScreen.tsx` | 2691 | 95 | 0 | Đã track | Receipt capture/import, preview parsing, correction and create transaction | processPickedAsset:555 · handleLaunchCamera:642 · handleCreateTransaction:710 | Web OCR owns same business flow, native camera remains distinct | 0 | Split capture service and receipt draft/component. Test denial, gallery, camera, OCR retries and media linking. |
| 12 | `frontend-app/src/modules/budget/screen/BudgetScreen.tsx` | 2419 | 92 | 0 | Đã track | Mobile budget category/cap totals, templates and batch editing | loadData:119 · handleSaveBatchBudgets:249 · handleApplyTemplateAllocations:451 | Shared budget DTO and allocation semantics with Web; user interaction differs | 0 | Reuse contract/math only where backend semantics match. Test month/cap/categories and batch failures. |
| 13 | `frontend-web/src/modules/auth/screen/LandingScreen.css` | 2413 | 0 | 0 | Đã track | Landing page responsive styling, marketing sections and theme | LandingScreen imports LandingScreen.css | Selectors potentially comparable to App.css, no collapse from source alone | 0 | Keep page styles scoped to landing; test CSS across routes, viewport sizes, theme and changed class names. |
| 14 | `frontend-web/src/modules/financial-reports/screen/FinancialReportsDashboardScreen.tsx` | 2299 | 114 | 0 | Đã track | Web reports, charts, filters, lazy export and formatters | FinancialReportsDashboardScreen:84 · handleExport:713 · formatDateVN:61/992 | Two formatDateVN declarations need scope/semantics comparison; Mobile period reports mirror charts | 11 C | Delta/period maths and PDF/XLSX export separated by responsibility; keep account/group filtering. |
| 15 | `pfm-ai-service/finai_conversation.py` | 2271 | 76 | 1 | WIP | Prompt projection, read packets, scenario calculations and typed-text verification | read_packet:262 · model_messages:588 · analysis_reply_issues:1259 · financial_text_error:1435 | F-01 parse/model, hai lớp verifier có coverage riêng | 10 B | Extract prompt assembly and pure verdicts only after snapshot/replay. Test claims, scope and denial. |
| 16 | `frontend-web/src/modules/cash-flow-management/screen/CashFlowManagementScreen.tsx` | 2256 | 139 | 0 | Đã track | Web cash flow edit/delete, queries, filter and XLSX export | handleSaveEditTx:117 · loadTransactions:202 · handleExportExcel:345 | Mobile transaction features overlap, export/request shapes need parity | 0 | Split list/query, editor and export. Keep hidden rows/account/group permissions and sort. |
| 17 | `frontend-app/src/modules/periodic-reports/screen/PeriodicReportsScreen.tsx` | 2189 | 65 | 0 | Đã track | Mobile report aggregations, tabs, exports and presentation | loadData:165 · TabThuChi:672 · TabDanhMuc:1084 · TabSoSanh:1227 | Period filters/chart adapter similar to Web reports | 0 | Share date/period and result fixtures before extracting tab panels. Test PDF/mobile share and locale. |
| 18 | `frontend-web/src/modules/financial-reminders/screen/FinancialRemindersScreen.tsx` | 1986 | 93 | 0 | Đã track | Web reminders scheduling, metadata, calendar, recurrence and editor | loadSchedules:187 · handleApplyPreset:632 · handleSaveSchedule:710 | Mobile RemindersScreen parses parallel DTO inputs | 0 | Factor schedule form validation or common schema, keep user-facing state. Test edit/create/recurrence. |
| 19 | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | 1961 | 94 | 2 | WIP | Java FinAI read authorization/execution, evidence projection, write preparation and execution | verifyReadScope:106 · executeRead:187 · prepareWrite:966 · executeWrite:1003 | Evidence DTO projection and tool DTO shapes overlap Python contract but serve different trust boundaries | 0 | Split read adapter and write preparers behind current registry/capability. Test 26 tools and confirmation. |
| 20 | `frontend-app/src/modules/accounts/screen/AccountsScreen.tsx` | 1952 | 56 | 0 | WIP | Mobile accounts, balance and category/preset mapping, create/edit | loadAccounts:123 · handleCreateAccount:291 · handleSaveEdit:338 | Web AccountManagementScreen owns similar feature; compare bank/category/locale maps | 0 | Extract preset normalization and edit form while retaining sync and balance invariant. |
| 21 | `frontend-app/src/modules/add-transaction/screen/AddTransactionScreen.tsx` | 1839 | 59 | 0 | Đã track | Mobile add transaction, account/category data and submit modes | loadData:111 · handleAmountChange:235 · handleSubmit:246 | Web add transaction and Mobile edit may reimplement validation | 0 | Factor transfer/draft rules with service contracts. Test transfer, group/personal, receipt, local amount. |
| 22 | `frontend-web/src/modules/account-management/screen/AccountManagementScreen.tsx` | 1835 | 91 | 0 | WIP | Web account manager, modal and bank branding, load/write | loadData:83 · handleCreateSubmit:239 · getBrandCardGradient:508 | Mobile AccountsScreen shares UI domain, templates and currency format differ | 0 | Extract account form/preset and leave profile-specific permissions/transactions separate. |
| 23 | `frontend-web/src/modules/budget-goals/screen/GoalsManagementScreen.tsx` | 1821 | 102 | 0 | Đã track | Web goals and savings creation, deposit/withdraw, ranking and display | loadData:364 · handleCreateGoal:459 · handleDepositSubmit:539 · handleWithdrawSubmit:573 | Mobile goals use similar forecast/progress concepts; backend is authority | 0 | Split goal/savings actions from rendering after contract verification. Test contribution, standalone and grouped scopes. |
| 24 | `frontend-web/src/modules/debt-management/screen/DebtManagementScreen.tsx` | 1712 | 85 | 0 | Đã track | Web debt list/detail, installment schedules, create/update/pay modal | computeInstallmentDate:40 · calculateDefaultFirstPaymentDate:157 · handlePaymentSubmit:439 | Mobile DebtScreen parallel date math and form logic | 0 | Factor verified recurrence utilities and form serialization with both app fixtures. |
| 25 | `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx` | 1614 | 48 | 0 | WIP | Mobile notification list, read state, category presentation and deep link | handleItemPress:88 · parseActionUrlParams:107 · handleNavigateFromNotif:121 | Category badges and route resolution overlap Web; context differs by platform | 0 | Move routing parse/validation and presentation to helpers without altering destinations. Test notification types. |
| 26 | `frontend-web/src/modules/budget-management/screen/BudgetManagementScreen.tsx` | 1461 | 95 | 0 | WIP | Web budget monthly/categorical, template application, edit and progress | loadBudgetForSelectedMonth:97 · handleApplyTemplate:343 · handleSaveEdit:426 | Mobile budget merges per-category and total cap with different state scheduling | 0 | Reuse schema and invariant fixture, move template work out of screen. Test editing totals and month windows. |
| 27 | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | 1437 | 42 | 1 | WIP | Java transaction write/read, balance rollbacks, receipt/goal/debt/schedule sync, report | createTransaction:87 · syncLinkedReceiptOnUpdate:565 · getTransactionSummary:941 · uploadAttachment:1386 | Report/calculation helpers may overlap tools and other services but write invariants differ | 0 | Extract projections and receipt lifecycle under same transaction/outbox boundary. Test concurrent updates, rollback, ledger. |
| 28 | `frontend-app/src/modules/spending-analysis/screen/SpendingAnalysisScreen.tsx` | 1413 | 13 | 0 | Đã track | Mobile spending persona, load profile data and share | SpendingAnalysisScreen:49 · loadData:63 · handleShare:109 | Web spending analysis consumes same profile contract, export/presentation differ | 0 | Share profile decode and fixtures. Test cold-start and limited data. |
| 29 | `pfm-ai-service/main.py` | 1403 | 26 | 9 | WIP | FastAPI startup/admission, embedded HTML legacy, agent chat, analysis/health/admin endpoints | read_root:765 · run_voice_chat:844 · action_agent_chat:867 · chat_with_ai:1107 | Legacy HTML and chat candidate by reachability/ingress; registered routes still exist | 0 | Move route groups, keep admission/publication and app startup order. Retire legacy separately after client telemetry. |
| 30 | `frontend-app/src/modules/ai-assistant/screen/AiAssistantScreen.tsx` | 1370 | 72 | 1 | WIP | Mobile assistant conversation state, WRITE status, render/voice overlay | handleConfirmAction:329 · handleSend:397 · renderFormattedText:467 · lazy Voice:35 | W-04 overlaps action flows in FloatingChatIcons and Web | 0 | Share normalization and fixtures around state transitions. Test open/close/rehydrate/cancel and Voice fallback. |

## 6. API và dependency

**Spring:** 306 tổ hợp verb/path/method. **Python:** 34 mapping từ FastAPI FinAI/OCR. Kết quả là khớp cú pháp và cấu hình; dấu vết “path” cần truy thêm verb/caller. Health, media, scheduler, SSE/STOMP và external clients có thể đi ngoài graph HTTP đã chuẩn hóa.

| Phân loại | Spring | FinAI/OCR |
| --- | --- | --- |
| Chưa thấy consumer | 35 | 5 |
| Có dấu vết path | 22 | 3 |
| Có dấu vết path + verb | 234 | 10 |
| Legacy đăng ký | 8 | 5 |
| Nội bộ / hạ tầng | 6 | 10 |
| Test/script/cấu hình | 1 | 1 |

<details>
<summary>Ma trận đầy đủ endpoint Spring và tối đa năm dấu vết consumer mỗi hàng</summary>

| Verb | Path | Controller | Handler | Kết luận | Consumer |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/health` | `backend/src/main/java/com/finance/finance/common/controller/HealthController.java:16` | getHealth | Test/script/cấu hình | Test/script `tests/media-nginx-cache.py:45` (path) |
| GET | `/api/v1/accounts/types` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:42` | getAccountTypes | Có dấu vết path + verb | Web `frontend-web/src/modules/account-management/api/accountApi.ts:146` (GET) |
| POST | `/api/v1/accounts` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:59` | createAccount | Có dấu vết path + verb | Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:119` (POST) · Web `frontend-web/src/modules/account-management/api/accountApi.ts:193` (POST) · Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:62` (path) · Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:104` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:257` (path) · +2 dấu vết |
| GET | `/api/v1/accounts` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:80` | getAccounts | Có dấu vết path + verb | Web `frontend-web/src/modules/account-management/api/accountApi.ts:162` (GET) · Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:62` (path) · Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:104` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:257` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:345` (path) · +1 dấu vết |
| GET | `/api/v1/accounts/{id}` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:102` | getAccountById | Có dấu vết path + verb | Web `frontend-web/src/modules/account-management/api/accountApi.ts:177` (GET) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:155` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:157` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:160` (path) |
| PUT | `/api/v1/accounts/{id}` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:122` | updateAccount | Có dấu vết path + verb | Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:166` (PUT) · Web `frontend-web/src/modules/account-management/api/accountApi.ts:199` (PUT) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:155` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:157` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:160` (path) |
| DELETE | `/api/v1/accounts/{id}` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:143` | deleteAccount | Có dấu vết path + verb | Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:237` (DELETE) · Web `frontend-web/src/modules/account-management/api/accountApi.ts:205` (DELETE) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:155` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:157` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:160` (path) |
| GET | `/api/v1/accounts/summary` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:166` | getAccountsSummary | Có dấu vết path + verb | Web `frontend-web/src/modules/account-management/api/accountApi.ts:185` (GET) · Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:85` (path) · Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:119` (path) |
| POST | `/api/v1/accounts/{id}/adjust-balance` | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:187` | adjustBalance | Có dấu vết path + verb | Mobile `frontend-app/src/modules/accounts/api/accountApi.ts:203` (POST) · Web `frontend-web/src/modules/account-management/api/accountApi.ts:212` (POST) |
| GET | `/api/v1/admin/dashboard/overview` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:30` | getDashboardOverview | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:193` (GET) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:202` (path) |
| GET | `/api/v1/admin/users` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:37` | listUsers | Có dấu vết path | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:199` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:215` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:84` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:180` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:182` (path) |
| PUT | `/api/v1/admin/users/{userId}` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:48` | updateUser | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:203` (PUT) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:166` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:169` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:223` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:239` (path) · +3 dấu vết |
| POST | `/api/v1/admin/users/{userId}/toggle-block` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:57` | toggleBlockUser | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:208` (POST) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:87` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:113` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:163` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:243` (path) · +1 dấu vết |
| DELETE | `/api/v1/admin/users/{userId}` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:63` | deleteUser | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:213` (DELETE) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:166` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:169` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:223` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:239` (path) · +3 dấu vết |
| GET | `/api/v1/admin/roles` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:70` | getRoles | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:226` (GET) |
| GET | `/api/v1/admin/categories` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:76` | getSystemCategories | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:232` (GET) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:191` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:193` (path) |
| POST | `/api/v1/admin/categories` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:81` | createSystemCategory | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:245` (POST) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:191` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:193` (path) |
| PUT | `/api/v1/admin/categories/{categoryId}` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:87` | updateSystemCategory | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:258` (PUT) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:186` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:188` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:197` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:199` (path) |
| DELETE | `/api/v1/admin/categories/{categoryId}` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:94` | deleteSystemCategory | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:263` (DELETE) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:186` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:188` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:197` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:199` (path) |
| GET | `/api/v1/admin/ocr/overview` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:101` | getOcrOverview | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:275` (GET) |
| GET | `/api/v1/admin/ocr/receipts` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:106` | listOcrReceipts | Có dấu vết path | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:280` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringIntegrationTest.java:100` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringIntegrationTest.java:104` (path) |
| GET | `/api/v1/admin/analytics` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:117` | getAnalyticsOverview | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:308` (GET) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:205` (path) |
| GET | `/api/v1/admin/feedbacks` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:123` | listFeedbacks | Có dấu vết path | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:314` (path) |
| POST | `/api/v1/admin/feedbacks/{feedbackId}/reply` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:134` | replyFeedback | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:318` (POST) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:257` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:272` (path) |
| GET | `/api/v1/admin/broadcast` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:144` | listBroadcastLogs | Có dấu vết path | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:324` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:288` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:300` (path) |
| POST | `/api/v1/admin/broadcast` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:154` | broadcastNotification | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:335` (POST) · Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:324` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:288` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:300` (path) |
| GET | `/api/v1/admin/notification-templates` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:162` | listNotificationTemplates | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:341` (GET) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:309` (path) |
| PUT | `/api/v1/admin/notification-templates/{templateId}` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:167` | updateNotificationTemplate | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:352` (PUT) |
| POST | `/api/v1/admin/notification-templates/{templateId}/toggle` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:175` | toggleNotificationTemplate | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:357` (POST) |
| GET | `/api/v1/admin/audit-logs` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:183` | listAuditLogs | Có dấu vết path | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:363` (path) · Admin Web `frontend-web/src/modules/admin/screen/AdminSystemHealthScreen.tsx:547` (path) |
| GET | `/api/v1/admin/system-health` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:195` | getSystemHealth | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:473` (GET) · Admin Web `frontend-web/src/modules/admin/components/ServiceMonitoring.tsx:116` (path) |
| GET | `/api/v1/admin/settings` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:202` | listSettings | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:479` (GET) |
| PUT | `/api/v1/admin/settings/{key}` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:209` | updateSetting | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:484` (PUT) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:330` (path) |
| GET | `/api/v1/admin/ai/sessions` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:218` | listAiSessions | Có dấu vết path | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:284` (path) |
| GET | `/api/v1/admin/ai/stats` | `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java:228` | getAiStats | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:490` (GET) |
| POST | `/api/v1/admin/system-audit/unlock` | `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java:29` | unlock | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:372` (POST) |
| GET | `/api/v1/admin/system-audit/logs` | `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java:38` | listLogs | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/adminApi.ts:414` (GET) |
| GET | `/api/v1/admin/ai-gateway/overview` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:53` | overview | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:222` (GET) |
| GET | `/api/v1/admin/ai-gateway/health` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:63` | health | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/metrics` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:66` | metrics | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/metrics/timeseries` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:70` | timeseries | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:227` (GET) |
| GET | `/api/v1/admin/ai-gateway/quota/timeseries` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:70` | timeseries | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/metrics/distribution` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:74` | distribution | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:232` (GET) |
| GET | `/api/v1/admin/ai-gateway/keys` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:79` | keys | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:237` (GET) |
| GET | `/api/v1/admin/ai-gateway/keys/{alias}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:87` | key | Chưa thấy consumer | — |
| PATCH | `/api/v1/admin/ai-gateway/keys/{alias}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:92` | keyPatch | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:243` (PATCH) |
| PATCH | `/api/v1/admin/ai-gateway/keys/{alias}/status` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:98` | status | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:252` (PATCH) |
| POST | `/api/v1/admin/ai-gateway/keys/{alias}/health-check` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:105` | probe | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:261` (POST) |
| POST | `/api/v1/admin/ai-gateway/keys/health-check` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:112` | probeAll | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:270` (POST) |
| GET | `/api/v1/admin/ai-gateway/quota/groups` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:144` | quotas | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:278` (GET) |
| GET | `/api/v1/admin/ai-gateway/quota/usage` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:144` | quotas | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/quota/groups/{group}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:146` | group | Chưa thấy consumer | — |
| PATCH | `/api/v1/admin/ai-gateway/quota/groups/{group}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:152` | quotaPatch | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:290` (PATCH) |
| GET | `/api/v1/admin/ai-gateway/quota/changes` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:158` | quotaChanges | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/alerts` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:163` | alerts | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:298` (GET) |
| GET | `/api/v1/admin/ai-gateway/alerts/summary` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:169` | alertSummary | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:303` (GET) |
| GET | `/api/v1/admin/ai-gateway/alerts/{id}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:171` | alert | Chưa thấy consumer | — |
| POST | `/api/v1/admin/ai-gateway/alerts/{id}/acknowledge` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:173` | acknowledge | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:308` (POST) |
| POST | `/api/v1/admin/ai-gateway/alerts/acknowledge-batch` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:178` | acknowledgeBatch | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:313` (POST) |
| GET | `/api/v1/admin/ai-gateway/history` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:183` | history | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:323` (GET) |
| GET | `/api/v1/admin/ai-gateway/history/{id}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:188` | event | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/history/requests/{requestId}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:190` | request | Chưa thấy consumer | — |
| GET | `/api/v1/admin/ai-gateway/history/export` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:198` | export | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:328` (GET) |
| GET | `/api/v1/admin/ai-gateway/config` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:205` | config | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:336` (GET) |
| GET | `/api/v1/admin/ai-gateway/config/defaults` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:217` | configDefaults | Chưa thấy consumer | — |
| POST | `/api/v1/admin/ai-gateway/config/validate` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:219` | validate | Chưa thấy consumer | — |
| PATCH | `/api/v1/admin/ai-gateway/config` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:225` | configPatch | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:347` (PATCH) |
| POST | `/api/v1/admin/ai-gateway/config/reset` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:230` | reset | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:356` (POST) |
| GET | `/api/v1/admin/ai-gateway/config/versions` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:235` | versions | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:341` (GET) |
| POST | `/api/v1/admin/ai-gateway/config/rollback` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:239` | rollback | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:365` (POST) |
| POST | `/api/v1/admin/ai-gateway/load-tests` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:255` | run | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:389` (POST) |
| GET | `/api/v1/admin/ai-gateway/load-tests` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:262` | runs | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:373` (GET) |
| GET | `/api/v1/admin/ai-gateway/load-tests/{id}` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:264` | run | Chưa thấy consumer | — |
| POST | `/api/v1/admin/ai-gateway/load-tests/{id}/cancel` | `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java:266` | cancel | Có dấu vết path + verb | Admin Web `frontend-web/src/modules/admin/api/aiGatewayApi.ts:396` (POST) |
| GET | `/api/v1/admin/monitoring/media` | `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java:23` | media | Chưa thấy consumer | — |
| GET | `/api/v1/admin/monitoring/{service}/summary` | `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java:28` | summary | Chưa thấy consumer | — |
| GET | `/api/v1/admin/monitoring/{service}/requests` | `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java:35` | requests | Chưa thấy consumer | — |
| GET | `/api/v1/admin/monitoring/dashboard` | `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java:46` | dashboard | Chưa thấy consumer | — |
| GET | `/api/behavior/profile` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:27` | behavior | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java:520` (GET) · Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:212` (GET) · FinAI `pfm-ai-service/main.py:516` (path) · Mobile `frontend-app/src/modules/spending-analysis/api/spendingAnalysisApi.ts:144` (path) |
| GET | `/api/v1/behavior/profile` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:27` | behavior | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java:520` (GET) · Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:212` (GET) · FinAI `pfm-ai-service/main.py:516` (path) · Mobile `frontend-app/src/modules/spending-analysis/api/spendingAnalysisApi.ts:144` (path) |
| GET | `/api/forecast/balance` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:32` | balance | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:251` (GET) · FinAI `pfm-ai-service/main.py:378` (path) · Mobile `frontend-app/src/modules/balance-forecast/api/balanceForecastApi.ts:69` (path) |
| GET | `/api/v1/forecast/balance` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:32` | balance | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:251` (GET) · FinAI `pfm-ai-service/main.py:378` (path) · Mobile `frontend-app/src/modules/balance-forecast/api/balanceForecastApi.ts:69` (path) |
| GET | `/api/forecast/spending` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:38` | spending | Chưa thấy consumer | — |
| GET | `/api/v1/forecast/spending` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:38` | spending | Chưa thấy consumer | — |
| GET | `/api/forecast/category` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:44` | category | Chưa thấy consumer | — |
| GET | `/api/v1/forecast/category` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:44` | category | Chưa thấy consumer | — |
| GET | `/api/forecast/categories` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:51` | categories | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:268` (GET) · Mobile `frontend-app/src/modules/balance-forecast/api/balanceForecastApi.ts:89` (path) |
| GET | `/api/v1/forecast/categories` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:51` | categories | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:268` (GET) · Mobile `frontend-app/src/modules/balance-forecast/api/balanceForecastApi.ts:89` (path) |
| GET | `/api/forecast/goals` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:57` | goals | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:297` (GET) |
| GET | `/api/v1/forecast/goals` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:57` | goals | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:297` (GET) |
| GET | `/api/anomalies` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:64` | anomalies | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:221` (GET) · Mobile `frontend-app/src/modules/spending-analysis/api/spendingAnalysisApi.ts:219` (path) |
| GET | `/api/v1/anomalies` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:64` | anomalies | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:221` (GET) · Mobile `frontend-app/src/modules/spending-analysis/api/spendingAnalysisApi.ts:219` (path) |
| POST | `/api/anomalies/check` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:69` | check | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:229` (POST) |
| POST | `/api/v1/anomalies/check` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:69` | check | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:229` (POST) |
| GET | `/api/recommendations` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:78` | recommendations | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:242` (GET) · FinAI `pfm-ai-service/main.py:626` (path) · Mobile `frontend-app/src/modules/spending-analysis/api/spendingAnalysisApi.ts:262` (path) |
| GET | `/api/v1/recommendations` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:78` | recommendations | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:242` (GET) · FinAI `pfm-ai-service/main.py:626` (path) · Mobile `frontend-app/src/modules/spending-analysis/api/spendingAnalysisApi.ts:262` (path) |
| GET | `/api/v1/financial-briefings/today` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:39` | today | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx:42` (GET) |
| GET | `/api/v1/financial-briefings/preferences` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:46` | preferences | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx:41` (GET) |
| PUT | `/api/v1/financial-briefings/preferences` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:51` | preferences | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx:61` (PUT) |
| POST | `/api/v1/financial-briefings/development/generate` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:58` | generate | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx:87` (POST) |
| PUT | `/api/v1/financial-briefings/{id}/dismissal` | `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java:70` | dismiss | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx:73` (PUT) |
| POST | `/api/v1/auth/send-register-otp` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:48` | sendRegisterOtp | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:477` (POST) · Web `frontend-web/src/modules/auth/api/authApi.ts:66` (POST) |
| POST | `/api/v1/auth/verify-register-otp` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:73` | verifyRegisterOtp | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:512` (POST) · Web `frontend-web/src/modules/auth/api/authApi.ts:81` (POST) |
| POST | `/api/v1/auth/register` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:98` | register | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:547` (POST) |
| POST | `/api/v1/auth/login` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:119` | login | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:589` (POST) · Test/script `tests/finai-voice/voice_decision_clone.py:20` (POST) · Test/script `tests/finai-voice/voice_phase3_clone.py:19` (POST) · Web `frontend-web/e2e/group-finance.cjs:26` (path) · Demo `database/demo-seed/stage_ocr.py:95` (path) · +20 dấu vết |
| POST | `/api/v1/auth/google` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:140` | loginWithGoogle | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:739` (POST) |
| POST | `/api/v1/auth/logout` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:162` | logout | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:780` (POST) · Web `frontend-web/src/modules/auth/api/authApi.ts:110` (POST) · Test/script `tests/finai-voice/voice_phase3_clone.py:182` (POST) · Java client/service `backend/src/test/java/com/finance/finance/PhaseZeroMediaIntegrationTest.java:252` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:293` (path) · +6 dấu vết |
| GET | `/api/v1/auth/devices` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:186` | getActiveDevices | Có dấu vết path | Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:157` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:83` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:93` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:94` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:116` (path) · +7 dấu vết |
| POST | `/api/v1/auth/refresh` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:202` | refresh | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:281` (POST) · Web `frontend-web/src/modules/core/api/api.ts:37` (path) · Web `frontend-web/src/modules/core/api/api.ts:83` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:276` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:279` (path) · +4 dấu vết |
| POST | `/api/v1/auth/forgot-password` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:234` | forgotPassword | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:634` (POST) · Web `frontend-web/src/modules/auth/api/authApi.ts:167` (POST) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:552` (path) |
| POST | `/api/v1/auth/verify-reset-otp` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:257` | verifyResetOtp | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:669` (POST) · Web `frontend-web/src/modules/auth/api/authApi.ts:182` (POST) |
| POST | `/api/v1/auth/reset-password` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:279` | resetPassword | Có dấu vết path + verb | Mobile `frontend-app/src/modules/auth/api/authApi.ts:704` (POST) · Web `frontend-web/src/modules/auth/api/authApi.ts:197` (POST) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:566` (path) |
| POST | `/api/v1/auth/verify-email` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:296` | verifyEmail | Có dấu vết path + verb | Web `frontend-web/src/modules/auth/api/authApi.ts:137` (POST) |
| POST | `/api/v1/auth/resend-verification` | `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java:313` | resendVerification | Có dấu vết path + verb | Web `frontend-web/src/modules/auth/api/authApi.ts:152` (POST) |
| POST | `/api/v1/budgets` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:40` | createBudget | Có dấu vết path | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:70` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:334` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:149` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:164` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/finai/dto/FinAiPublicErrorTest.java:47` (path) |
| POST | `/api/v1/budgets/category-item` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:61` | addCategoryBudgetForMonth | Có dấu vết path + verb | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:166` (POST) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:199` (path) · Test/script `tests/finai-acceptance/monthly_budget_clone.py:94` (path) |
| GET | `/api/v1/budgets` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:84` | getBudgets | Có dấu vết path | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:70` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:334` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:149` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:164` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/finai/dto/FinAiPublicErrorTest.java:47` (path) |
| GET | `/api/v1/budgets/{id}` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:107` | getBudgetById | Có dấu vết path | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:85` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:158` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:171` (path) |
| PUT | `/api/v1/budgets/{id}` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:126` | updateBudget | Có dấu vết path + verb | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:194` (PUT) · Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:85` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:158` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:171` (path) |
| DELETE | `/api/v1/budgets/{id}` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:147` | deleteBudget | Có dấu vết path + verb | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:215` (DELETE) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:178` (DELETE) · Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:85` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:158` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:171` (path) |
| POST | `/api/v1/budgets/{id}/items` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:169` | addBudgetItem | Có dấu vết path | Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:184` (path) |
| PUT | `/api/v1/budgets/{id}/items/{itemId}` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:192` | updateBudgetItem | Có dấu vết path + verb | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:230` (PUT) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:221` (path) |
| DELETE | `/api/v1/budgets/{id}/items/{itemId}` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:215` | deleteBudgetItem | Có dấu vết path + verb | Mobile `frontend-app/src/modules/budget/api/budgetApi.ts:253` (DELETE) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:230` (DELETE) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:221` (path) |
| GET | `/api/v1/budgets/summary` | `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java:235` | getBudgetsSummary | Có dấu vết path | Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:122` (path) · Web `frontend-web/src/modules/budget-management/api/budgetApi.ts:239` (path) |
| POST | `/api/v1/categories` | `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:33` | createCategory | Có dấu vết path | Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:85` (path) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:160` (path) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:171` (path) |
| GET | `/api/v1/categories` | `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:49` | getCategories | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:695` (GET) · Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:85` (path) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:160` (path) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:171` (path) |
| GET | `/api/v1/categories/{id}` | `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:65` | getCategoryById | Chưa thấy consumer | — |
| PUT | `/api/v1/categories/{id}` | `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:80` | updateCategory | Chưa thấy consumer | — |
| DELETE | `/api/v1/categories/{id}` | `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java:97` | deleteCategory | Có dấu vết path + verb | Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:178` (DELETE) |
| POST | `/api/v1/debts` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:40` | createDebt | Có dấu vết path + verb | Mobile `frontend-app/src/modules/debts/api/debtApi.ts:247` (POST) · Web `frontend-web/src/modules/debt-management/api/debtApi.ts:174` (POST) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:240` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:253` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:250` (path) · +2 dấu vết |
| GET | `/api/v1/debts` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:60` | getDebts | Có dấu vết path + verb | Web `frontend-web/src/modules/debt-management/api/debtApi.ts:153` (GET) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:240` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:253` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:250` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:289` (path) · +1 dấu vết |
| GET | `/api/v1/debts/{id}` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:79` | getDebtById | Có dấu vết path + verb | Web `frontend-web/src/modules/debt-management/api/debtApi.ts:162` (GET) · Mobile `frontend-app/src/modules/debts/api/debtApi.ts:327` (path) |
| PUT | `/api/v1/debts/{id}` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:97` | updateDebt | Có dấu vết path + verb | Mobile `frontend-app/src/modules/debts/api/debtApi.ts:341` (PUT) · Web `frontend-web/src/modules/debt-management/api/debtApi.ts:181` (PUT) · Mobile `frontend-app/src/modules/debts/api/debtApi.ts:327` (path) |
| DELETE | `/api/v1/debts/{id}` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:117` | deleteDebt | Có dấu vết path + verb | Mobile `frontend-app/src/modules/debts/api/debtApi.ts:312` (DELETE) · Web `frontend-web/src/modules/debt-management/api/debtApi.ts:188` (DELETE) · Mobile `frontend-app/src/modules/debts/api/debtApi.ts:327` (path) |
| POST | `/api/v1/debts/{id}/payments` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:137` | recordPayment | Có dấu vết path + verb | Mobile `frontend-app/src/modules/debts/api/debtApi.ts:280` (POST) · Web `frontend-web/src/modules/debt-management/api/debtApi.ts:195` (POST) |
| GET | `/api/v1/debts/{id}/schedule` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:158` | getPaymentSchedule | Có dấu vết path + verb | Web `frontend-web/src/modules/debt-management/api/debtApi.ts:168` (GET) |
| GET | `/api/v1/debts/summary` | `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java:176` | getSummary | Có dấu vết path | Mobile `frontend-app/src/modules/debts/api/debtApi.ts:182` (path) |
| POST | `/api/v1/feedbacks` | `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java:25` | sendFeedback | Có dấu vết path + verb | Mobile `frontend-app/src/modules/profile/api/feedbackApi.ts:45` (POST) · Web `frontend-web/src/modules/feedback/api/feedbackApi.ts:31` (POST) |
| GET | `/api/v1/feedbacks/my` | `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java:34` | getMyFeedbacks | Có dấu vết path + verb | Web `frontend-web/src/modules/feedback/api/feedbackApi.ts:26` (GET) · Mobile `frontend-app/src/modules/profile/api/feedbackApi.ts:30` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:265` (path) |
| POST | `/api/v1/finai/chat` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:31` | chat | Có dấu vết path + verb | Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:182` (POST) · Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:199` (POST) · Test/script `tests/finai-voice/voice_phase3_clone.py:95` (POST) · Test/script `tests/finai-voice/voice_phase3_clone.py:115` (POST) · Java client/service `backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java:26` (path) · +39 dấu vết |
| POST | `/api/v1/finai/actions/{actionId}/confirm` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:88` | confirm | Có dấu vết path + verb | Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:191` (POST) · Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:223` (POST) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:134` (path) · Test/script `tests/finai-acceptance/monthly_budget_clone.py:67` (path) |
| POST | `/api/v1/finai/actions/{actionId}/cancel` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:92` | cancel | Có dấu vết path + verb | Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:197` (POST) · Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:230` (POST) · Test/script `tests/finai-acceptance/monthly_budget_clone.py:175` (path) |
| GET | `/api/v1/finai/actions/{actionId}` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:96` | getAction | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:237` (GET) · Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:203` (path) |
| GET | `/api/v1/finai/conversations` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:100` | conversations | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:244` (GET) · Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:207` (path) · Test/script `tests/finai-p1/clone_final_gate.py:182` (path) · Test/script `tests/finai-p1/clone_final_gate.py:185` (path) |
| GET | `/api/v1/finai/conversations/{conversationId}` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:108` | conversation | Có dấu vết path + verb | Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:251` (GET) · Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:211` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:220` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:232` (path) · Test/script `tests/finai-acceptance/web_read_conversation.cjs:10` (path) |
| DELETE | `/api/v1/finai/conversations/{conversationId}` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java:113` | deleteConversation | Có dấu vết path + verb | Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:214` (DELETE) · Web `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:254` (DELETE) · Mobile `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:211` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:220` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:232` (path) · +1 dấu vết |
| POST | `/api/internal/v1/finai/tools/{toolName}` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java:24` | execute | Nội bộ / hạ tầng | — |
| POST | `/api/chat` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:23` | chat | Legacy đăng ký | — |
| POST | `/api/v1/chat` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:23` | chat | Legacy đăng ký | — |
| GET | `/api/chat/sessions` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:33` | sessions | Legacy đăng ký | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:179` (GET) · Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:189` (GET) · Mobile `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts:28` (path) · Test/script `tests/finai-p1/clone_publication_gate.py:97` (path) |
| GET | `/api/v1/chat/sessions` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:33` | sessions | Legacy đăng ký | Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:179` (GET) · Web `frontend-web/src/modules/ai-assistant/api/aiApi.ts:189` (GET) · Mobile `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts:28` (path) · Test/script `tests/finai-p1/clone_publication_gate.py:97` (path) |
| GET | `/api/chat/sessions/{id}/messages` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:40` | messages | Legacy đăng ký | Mobile `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts:39` (path) |
| GET | `/api/v1/chat/sessions/{id}/messages` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:40` | messages | Legacy đăng ký | Mobile `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts:39` (path) |
| DELETE | `/api/chat/sessions/{id}` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:47` | delete | Legacy đăng ký | Mobile `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts:55` (DELETE) |
| DELETE | `/api/v1/chat/sessions/{id}` | `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java:47` | delete | Legacy đăng ký | Mobile `frontend-app/src/modules/ai-assistant/api/aiChatApi.ts:55` (DELETE) |
| POST | `/api/v1/goals` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:43` | createGoal | Có dấu vết path + verb | Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:344` (POST) · Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:422` (POST) · Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:166` (POST) · Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:75` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:274` (path) · +4 dấu vết |
| GET | `/api/v1/goals` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:57` | getGoals | Có dấu vết path + verb | Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:139` (GET) · Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:75` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:274` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:85` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:247` (path) · +2 dấu vết |
| GET | `/api/v1/goals/{id}` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:70` | getGoalById | Có dấu vết path + verb | Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:160` (GET) · Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:182` (path) |
| PUT | `/api/v1/goals/{id}` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:83` | updateGoal | Có dấu vết path + verb | Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:383` (PUT) · Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:178` (PUT) · Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:182` (path) |
| DELETE | `/api/v1/goals/{id}` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:97` | deleteGoal | Có dấu vết path + verb | Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:403` (DELETE) · Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:185` (DELETE) · Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:182` (path) |
| POST | `/api/v1/goals/{id}/contribute` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:112` | contribute | Có dấu vết path + verb | Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:458` (POST) · Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:191` (POST) |
| POST | `/api/v1/goals/{id}/withdraw` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:129` | withdraw | Có dấu vết path + verb | Mobile `frontend-app/src/modules/goals/api/goalsApi.ts:484` (POST) · Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:198` (POST) |
| PUT | `/api/v1/goals/{id}/complete` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:144` | completeGoal | Có dấu vết path + verb | Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:205` (PUT) |
| GET | `/api/v1/goals/summary` | `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java:158` | getGoalsSummary | Có dấu vết path + verb | Web `frontend-web/src/modules/budget-goals/api/goalApi.ts:151` (GET) |
| POST | `/api/v1/groups` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:58` | createGroup | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:498` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:578` (POST) · Java client/service `backend/src/main/java/com/finance/finance/common/upload/AttachmentUrlSigner.java:43` (path) · Mobile `frontend-app/src/modules/group/api/chatAttachmentUrls.ts:10` (path) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:480` (path) · +22 dấu vết |
| GET | `/api/v1/groups` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:67` | getGroups | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:557` (GET) · Java client/service `backend/src/main/java/com/finance/finance/common/upload/AttachmentUrlSigner.java:43` (path) · Mobile `frontend-app/src/modules/group/api/chatAttachmentUrls.ts:10` (path) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:480` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:280` (path) · +21 dấu vết |
| GET | `/api/v1/groups/{groupId}/fund` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:75` | getFund | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:734` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:643` (path) |
| POST | `/api/v1/groups/{groupId}/fund/contributions` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:83` | contributeToFund | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:654` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:740` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:665` (path) |
| GET | `/api/v1/groups/{groupId}/fund/contributions` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:91` | getFundContributions | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:746` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:665` (path) |
| GET | `/api/v1/groups/{groupId}/fund/monthly-statistics` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:97` | getMonthlyStatistics | Chưa thấy consumer | — |
| GET | `/api/v1/groups/{groupId}/finance-config` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:109` | getFinanceConfig | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:751` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:673` (path) |
| PUT | `/api/v1/groups/{groupId}/finance-config` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:115` | updateFinanceConfig | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:475` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:756` (PUT) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:673` (path) |
| POST | `/api/v1/groups/{groupId}/contribution-periods` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:123` | createContributionPeriod | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:691` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:772` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:686` (path) |
| GET | `/api/v1/groups/{groupId}/contribution-periods` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:132` | listContributionPeriods | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:766` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:686` (path) |
| POST | `/api/v1/groups/{groupId}/contribution-periods/preview` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:138` | previewContributionPeriod | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:442` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:524` (POST) |
| GET | `/api/v1/groups/{groupId}/contribution-periods/active` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:145` | getActiveContributionPeriod | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:761` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:677` (path) |
| GET | `/api/v1/groups/{groupId}/contribution-periods/{periodId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:152` | getContributionPeriod | Có dấu vết path | Mobile `frontend-app/src/modules/group/api/groupApi.ts:682` (path) |
| POST | `/api/v1/groups/{groupId}/contribution-periods/{periodId}/close` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:158` | closeContributionPeriod | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:458` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:538` (POST) |
| POST | `/api/v1/groups/{groupId}/fund/contribution-requests` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:165` | submitExternalContribution | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:699` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:779` (POST) |
| POST | `/api/v1/groups/{groupId}/contribution-periods/{periodId}/remind` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:174` | remindContributionPeriod | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:445` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:528` (POST) |
| PUT | `/api/v1/groups/{groupId}/contribution-periods/{periodId}/obligations/{memberId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:181` | adjustContributionObligation | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:448` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:531` (PUT) |
| POST | `/api/v1/groups/{groupId}/fund/contributions/{contributionId}/confirm` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:188` | confirmContribution | Chưa thấy consumer | — |
| POST | `/api/v1/groups/{groupId}/fund/contributions/{contributionId}/reject` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:194` | rejectContribution | Chưa thấy consumer | — |
| GET | `/api/v1/groups/{groupId}/fund/reimbursements` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:202` | listFundReimbursements | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:789` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:705` (path) |
| POST | `/api/v1/groups/{groupId}/fund/reimbursements/{reimbursementId}/payments` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:209` | reimburseFromFund | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:467` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:550` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:464` (path) |
| GET | `/api/v1/groups/{groupId}/fund/reimbursements/{reimbursementId}/payments` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:218` | reimbursementHistory | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:546` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:464` (path) |
| PUT | `/api/v1/groups/{groupId}/fund/reimbursements/{reimbursementId}/wallet-consent` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:226` | authorizeReimbursementWallet | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:461` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:542` (PUT) |
| GET | `/api/v1/groups/{groupId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:234` | getGroupDetail | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:570` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:491` (path) · Web `frontend-web/e2e/group-finance.cjs:12` (path) |
| PUT | `/api/v1/groups/{groupId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:242` | updateGroup | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:521` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:583` (PUT) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:491` (path) · Web `frontend-web/e2e/group-finance.cjs:12` (path) |
| DELETE | `/api/v1/groups/{groupId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:251` | deleteGroup | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:505` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:588` (DELETE) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:491` (path) · Web `frontend-web/e2e/group-finance.cjs:12` (path) |
| PUT | `/api/v1/groups/{groupId}/notifications` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:259` | toggleGroupNotification | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:510` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:593` (PUT) |
| POST | `/api/v1/groups/{groupId}/leave` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:272` | leaveGroup | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:528` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:601` (POST) |
| POST | `/api/v1/groups/{groupId}/members` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:280` | addMember | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:552` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:631` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:534` (path) |
| GET | `/api/v1/groups/invitations/pending` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:289` | getPendingInvitations | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:637` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:1107` (path) |
| POST | `/api/v1/groups/invitations/{invitationId}/accept` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:296` | acceptInvitation | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1117` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:648` (POST) |
| POST | `/api/v1/groups/invitations/{invitationId}/reject` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:304` | rejectInvitation | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1123` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:653` (POST) |
| GET | `/api/v1/groups/{groupId}/members` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:312` | getMembers | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:607` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:534` (path) |
| GET | `/api/v1/groups/{groupId}/members/{userId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:320` | getMember | Chưa thấy consumer | — |
| PUT | `/api/v1/groups/{groupId}/members/{userId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:329` | updateMember | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:563` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:666` (PUT) |
| DELETE | `/api/v1/groups/{groupId}/members/{userId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:339` | removeMember | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:559` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:671` (DELETE) |
| GET | `/api/v1/groups/{groupId}/invitations/pending` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:348` | getSentPendingInvitations | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:657` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:1090` (path) |
| DELETE | `/api/v1/groups/{groupId}/invitations/{invitationId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:354` | cancelInvitation | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1100` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:662` (DELETE) |
| POST | `/api/v1/groups/{groupId}/expenses` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:366` | createExpense | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:612` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:689` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:594` (path) |
| GET | `/api/v1/groups/{groupId}/expenses` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:376` | getExpenses | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:677` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:594` (path) |
| GET | `/api/v1/groups/{groupId}/expenses/{expenseId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:385` | getExpense | Có dấu vết path | Mobile `frontend-app/src/modules/group/api/groupApi.ts:605` (path) |
| PUT | `/api/v1/groups/{groupId}/expenses/{expenseId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:394` | updateExpense | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:626` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:708` (PUT) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:605` (path) |
| DELETE | `/api/v1/groups/{groupId}/expenses/{expenseId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:404` | deleteExpense | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:621` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:703` (DELETE) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:605` (path) |
| GET | `/api/v1/groups/{groupId}/balances` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:413` | getBalances | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:715` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:634` (path) |
| POST | `/api/v1/groups/{groupId}/settlements` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:426` | createSettlement | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:725` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:825` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:720` (path) |
| GET | `/api/v1/groups/{groupId}/settlements` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:435` | getSettlements | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:813` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:720` (path) |
| POST | `/api/v1/groups/{groupId}/settlements/{settlementId}/confirm` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:445` | confirmSettlement | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:454` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:838` (POST) |
| POST | `/api/v1/groups/{groupId}/settlements/{settlementId}/reject` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:455` | rejectSettlement | Chưa thấy consumer | — |
| POST | `/api/v1/groups/{groupId}/settlements/{settlementId}/cancel` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:465` | cancelSettlement | Chưa thấy consumer | — |
| POST | `/api/v1/groups/{groupId}/comments` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:475` | createComment | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:883` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:801` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:869` (path) |
| GET | `/api/v1/groups/{groupId}/comments` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:484` | getComments | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:795` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:869` (path) |
| PUT | `/api/v1/groups/{groupId}/comments/{commentId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:496` | updateComment | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:890` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:806` (PUT) |
| DELETE | `/api/v1/groups/{groupId}/comments/{commentId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:506` | deleteComment | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:897` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:808` (DELETE) |
| POST | `/api/v1/groups/{groupId}/messages` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:519` | sendMessage | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:789` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:940` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:764` (path) |
| POST | `/api/v1/groups/{groupId}/messages/upload` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:529` | uploadMessageAttachment | Có dấu vết path | Mobile `frontend-app/src/modules/group/api/groupApi.ts:819` (path) · Web `frontend-web/src/modules/group/api/groupApi.ts:1007` (path) |
| GET | `/api/v1/groups/{groupId}/messages/attachments/{attachmentId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:544` | downloadMessageAttachment | Chưa thấy consumer | — |
| GET | `/api/v1/groups/{groupId}/messages` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:571` | getMessages | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:913` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:764` (path) |
| GET | `/api/v1/groups/chat-summary` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:580` | getChatSummary | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:897` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:741` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoBenchmarkTest.java:77` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoPostgresTest.java:33` (path) |
| GET | `/api/v1/groups/{groupId}/messages/history` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:585` | getMessageHistory | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:902` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:745` (path) |
| GET | `/api/v1/groups/{groupId}/messages/{messageId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:594` | getMessage | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:907` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:749` (path) |
| PUT | `/api/v1/groups/{groupId}/messages/{messageId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:603` | updateMessage | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:825` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:980` (PUT) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:749` (path) |
| POST | `/api/v1/groups/{groupId}/messages/{messageId}/recall` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:613` | recallMessage | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:832` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:985` (POST) |
| POST | `/api/v1/groups/{groupId}/messages/{messageId}/react` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:622` | reactToMessage | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:838` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:990` (POST) |
| DELETE | `/api/v1/groups/{groupId}/messages/{messageId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:632` | deleteMessage | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:844` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:995` (DELETE) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:749` (path) |
| POST | `/api/v1/groups/{groupId}/messages/mark-read` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:641` | markMessagesAsRead | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:858` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:956` (POST) |
| POST | `/api/v1/groups/{groupId}/messages/typing` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:650` | reportTyping | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:754` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:964` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:758` (path) |
| GET | `/api/v1/groups/{groupId}/messages/typing` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:659` | getTypingUsers | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:972` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:758` (path) |
| GET | `/api/v1/groups/{groupId}/messages/unread-count` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:667` | getUnreadCount | Có dấu vết path | Mobile `frontend-app/src/modules/group/api/groupApi.ts:849` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets/avatar` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:679` | uploadChildWalletAvatar | Có dấu vết path | Mobile `frontend-app/src/modules/group/api/groupApi.ts:811` (path) · Web `frontend-web/src/modules/group/api/groupApi.ts:1000` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:688` | createChildWallet | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:582` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:862` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:572` (path) |
| GET | `/api/v1/groups/{groupId}/child-wallets` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:697` | getChildWallets | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:845` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:572` (path) |
| GET | `/api/v1/groups/{groupId}/child-wallets/{walletId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:706` | getChildWallet | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:857` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:986` (path) |
| PUT | `/api/v1/groups/{groupId}/child-wallets/{walletId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:715` | updateChildWallet | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:966` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:867` (PUT) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:986` (path) |
| DELETE | `/api/v1/groups/{groupId}/child-wallets/{walletId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:725` | deleteChildWallet | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:973` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:892` (DELETE) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:986` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/deposit` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:734` | depositToWallet | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:931` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:1008` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:883` (POST) |
| PUT | `/api/v1/groups/{groupId}/child-wallets/{walletId}/reset-password` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:744` | resetChildPassword | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:979` (PUT) · Web `frontend-web/src/modules/group/api/groupApi.ts:872` (PUT) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:397` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/spend-requests` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:764` | createSpendRequest | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:994` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1027` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:904` (path) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:905` (path) · Mobile `frontend-app/src/modules/periodic-reports/api/periodicReportsApi.ts:122` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/money-requests` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:775` | createMoneyRequest | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:1032` (POST) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/transactions` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:784` | createChildTransaction | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1050` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1037` (POST) |
| GET | `/api/v1/groups/{groupId}/child-wallets/{walletId}/spend-requests` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:793` | getSpendRequests | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:1015` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:904` (path) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:905` (path) · Mobile `frontend-app/src/modules/periodic-reports/api/periodicReportsApi.ts:122` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/spend-requests/{requestId}/approve` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:805` | approveSpendRequest | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:917` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1049` (POST) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/spend-requests/{requestId}/reject` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:817` | rejectSpendRequest | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:924` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1054` (POST) |
| DELETE | `/api/v1/groups/{groupId}/child-wallets/{walletId}/spend-requests/{requestId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:829` | cancelSpendRequest | Chưa thấy consumer | — |
| DELETE | `/api/v1/groups/{groupId}/child-wallets/{walletId}/transactions/{transactionId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:839` | deleteChildTransaction | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1068` (DELETE) · Web `frontend-web/src/modules/group/api/groupApi.ts:1042` (DELETE) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/chores` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:853` | createChore | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1031` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1065` (POST) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:1021` (path) |
| GET | `/api/v1/groups/{groupId}/child-wallets/{walletId}/chores` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:863` | getChores | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:1059` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:1021` (path) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/chores/{choreId}/complete` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:875` | completeChore | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:1070` (POST) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/chores/{choreId}/approve` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:887` | approveChore | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1074` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1075` (POST) |
| POST | `/api/v1/groups/{groupId}/child-wallets/{walletId}/chores/{choreId}/reject` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:899` | rejectChore | Có dấu vết path + verb | Mobile `frontend-app/src/modules/group/api/groupApi.ts:1081` (POST) · Web `frontend-web/src/modules/group/api/groupApi.ts:1080` (POST) |
| DELETE | `/api/v1/groups/{groupId}/child-wallets/{walletId}/chores/{choreId}` | `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java:911` | deleteChore | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:1085` (DELETE) |
| GET | `/api/v1/notifications` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:36` | listNotifications | Có dấu vết path + verb | Web `frontend-web/src/modules/notification/api/notificationApi.ts:87` (GET) · Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:53` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:91` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:260` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:325` (path) · +6 dấu vết |
| GET | `/api/v1/notifications/badge` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:69` | getBadge | Có dấu vết path + verb | Web `frontend-web/src/modules/notification/api/notificationApi.ts:80` (GET) · Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:36` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoBenchmarkTest.java:93` (path) |
| GET | `/api/v1/notifications/history` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:74` | getHistory | Có dấu vết path + verb | Web `frontend-web/src/modules/notification/api/notificationApi.ts:75` (GET) · Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:53` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoBenchmarkTest.java:91` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoPostgresTest.java:67` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoPostgresTest.java:71` (path) · +1 dấu vết |
| GET | `/api/v1/notifications/unread-count` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:84` | getUnreadCount | Có dấu vết path + verb | Web `frontend-web/src/modules/notification/api/notificationApi.ts:97` (GET) · Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:91` (path) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoBenchmarkTest.java:94` (path) |
| PUT | `/api/v1/notifications/{id}/read` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:102` | markAsRead | Có dấu vết path + verb | Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:114` (PUT) · Web `frontend-web/src/modules/notification/api/notificationApi.ts:108` (PUT) |
| PUT | `/api/v1/notifications/read-all` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:122` | markAllAsRead | Có dấu vết path + verb | Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:135` (PUT) · Web `frontend-web/src/modules/notification/api/notificationApi.ts:119` (PUT) · Java client/service `backend/src/test/java/com/finance/finance/MessagingPhaseTwoPostgresTest.java:88` (path) |
| DELETE | `/api/v1/notifications/{id}` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:143` | deleteNotification | Có dấu vết path + verb | Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:156` (DELETE) · Web `frontend-web/src/modules/notification/api/notificationApi.ts:130` (DELETE) |
| DELETE | `/api/v1/notifications/clear-all` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:162` | clearAllRead | Có dấu vết path + verb | Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:177` (DELETE) · Web `frontend-web/src/modules/notification/api/notificationApi.ts:141` (DELETE) |
| GET | `/api/v1/notifications/settings` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:183` | getNotificationSettings | Có dấu vết path | Mobile `frontend-app/src/modules/profile/api/notificationSettingsApi.ts:65` (path) |
| PUT | `/api/v1/notifications/settings` | `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java:197` | updateNotificationSettings | Có dấu vết path + verb | Mobile `frontend-app/src/modules/profile/api/notificationSettingsApi.ts:140` (PUT) · Mobile `frontend-app/src/modules/profile/api/notificationSettingsApi.ts:65` (path) |
| POST | `/api/v1/ocr/receipts` | `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:40` | scanReceipt | Có dấu vết path + verb | Web `frontend-web/src/modules/invoice-ocr/api/ocrApi.ts:48` (POST) · Mobile `frontend-app/src/modules/scan-invoice/api/invoiceScan.ts:60` (path) · Mobile `frontend-app/src/modules/scan-invoice/api/invoiceScan.ts:132` (path) · Demo `database/demo-seed/stage_ocr.py:65` (path) · Demo `database/demo-seed/stage_ocr.py:114` (path) · +2 dấu vết |
| POST | `/api/v1/ocr/receipts/{id}/create-transaction` | `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:57` | createTransactionFromOcr | Có dấu vết path + verb | Mobile `frontend-app/src/modules/scan-invoice/api/invoiceScan.ts:146` (POST) · Web `frontend-web/src/modules/invoice-ocr/api/ocrApi.ts:56` (POST) · Demo `database/demo-seed/stage_ocr.py:121` (path) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:166` (path) |
| GET | `/api/v1/ocr/receipts` | `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:77` | getReceipts | Có dấu vết path + verb | Web `frontend-web/src/modules/invoice-ocr/api/ocrApi.ts:68` (GET) · Mobile `frontend-app/src/modules/scan-invoice/api/invoiceScan.ts:60` (path) · Mobile `frontend-app/src/modules/scan-invoice/api/invoiceScan.ts:132` (path) · Demo `database/demo-seed/stage_ocr.py:65` (path) · Demo `database/demo-seed/stage_ocr.py:114` (path) · +2 dấu vết |
| DELETE | `/api/v1/ocr/receipts/{id}` | `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java:95` | deleteReceipt | Có dấu vết path + verb | Mobile `frontend-app/src/modules/scan-invoice/api/invoiceScan.ts:170` (DELETE) · Web `frontend-web/src/modules/invoice-ocr/api/ocrApi.ts:78` (DELETE) · Java client/service `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java:173` (DELETE) · Java client/service `backend/src/test/java/com/finance/finance/PhaseZeroMediaIntegrationTest.java:311` (path) |
| GET | `/uploads/receipts/child-spend/{requestId}` | `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:50` | getChildSpendReceipt | Chưa thấy consumer | — |
| GET | `/uploads/receipts/{filename:.+}` | `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java:80` | getReceiptMedia | Chưa thấy consumer | — |
| POST | `/api/v1/schedules` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:33` | createSchedule | Có dấu vết path + verb | Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:113` (POST) · Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:152` (POST) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:231` (path) · Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:91` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:248` (path) · +3 dấu vết |
| GET | `/api/v1/schedules` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:46` | getSchedules | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:136` (GET) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:231` (path) · Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:91` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:248` (path) · Web `frontend-web/src/modules/app/screen/AppScreen.tsx:288` (path) · +2 dấu vết |
| GET | `/api/v1/schedules/{id}` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:68` | getScheduleById | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:146` (GET) |
| PUT | `/api/v1/schedules/{id}` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:81` | updateSchedule | Có dấu vết path + verb | Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:133` (PUT) · Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:159` (PUT) |
| DELETE | `/api/v1/schedules/{id}` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:95` | deleteSchedule | Có dấu vết path + verb | Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:179` (DELETE) · Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:166` (DELETE) |
| POST | `/api/v1/schedules/{id}/pause` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:108` | pauseSchedule | Có dấu vết path + verb | Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:153` (POST) · Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:172` (POST) |
| POST | `/api/v1/schedules/{id}/resume` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:125` | resumeSchedule | Có dấu vết path + verb | Mobile `frontend-app/src/modules/reminders/api/scheduleApi.ts:166` (POST) · Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:179` (POST) |
| GET | `/api/v1/schedules/{id}/occurrences` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:138` | getUpcomingOccurrences | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:186` (GET) |
| POST | `/api/v1/schedules/{id}/occurrences/{occ_id}/skip` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:153` | skipOccurrence | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:194` (POST) |
| POST | `/api/v1/schedules/{id}/occurrences/{occ_id}/execute` | `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java:171` | executeOccurrence | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reminders/api/scheduleApi.ts:201` (POST) |
| GET | `/api/v1/banks` | `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java:26` | getAllBanks | Chưa thấy consumer | — |
| GET | `/api/v1/banks/{id}` | `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java:42` | getBankById | Chưa thấy consumer | — |
| GET | `/api/v1/public/pricing` | `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java:20` | getPricingConfig | Có dấu vết path + verb | Web `frontend-web/src/modules/pricing/screen/PricingScreen.tsx:45` (GET) |
| POST | `/api/v1/reports/export-pdf` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/ReportExportController.java:26` | exportFinancialReportPdf | Có dấu vết path + verb | Mobile `frontend-app/src/modules/periodic-reports/utils/exportReportPdfHelper.ts:611` (POST) |
| POST | `/api/v1/transactions` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:39` | createTransaction | Có dấu vết path + verb | Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:118` (POST) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:137` (POST) · Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:120` (path) · Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:121` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:416` (path) · +8 dấu vết |
| GET | `/api/v1/transactions` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:58` | listTransactions | Có dấu vết path + verb | Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:128` (GET) · Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:120` (path) · Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:121` (path) · Mobile `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx:416` (path) · Mobile `frontend-app/src/modules/periodic-reports/api/periodicReportsApi.ts:400` (path) · +7 dấu vết |
| GET | `/api/v1/transactions/{id}` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:108` | getTransaction | Có dấu vết path | Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:186` (path) |
| PUT | `/api/v1/transactions/{id}` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:125` | updateTransaction | Có dấu vết path + verb | Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:152` (PUT) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:144` (PUT) · Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:186` (path) |
| DELETE | `/api/v1/transactions/{id}` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:143` | deleteTransaction | Có dấu vết path + verb | Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:151` (DELETE) · Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:186` (path) |
| GET | `/api/v1/transactions/summary` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:161` | getTransactionSummary | Có dấu vết path + verb | Web `frontend-web/e2e/group-finance.cjs:102` (GET) · Web `frontend-web/src/modules/financial-reports/api/reportApi.ts:72` (GET) · Mobile `frontend-app/src/modules/dashboard/api/dashboardApi.ts:123` (path) · Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:242` (path) · Mobile `frontend-app/src/modules/notifications/api/notificationApi.ts:243` (path) · +4 dấu vết |
| GET | `/api/v1/transactions/by-category` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:183` | getTransactionsByCategory | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reports/api/reportApi.ts:98` (GET) |
| GET | `/api/v1/transactions/trends` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:204` | getTransactionTrends | Có dấu vết path + verb | Web `frontend-web/src/modules/financial-reports/api/reportApi.ts:84` (GET) |
| POST | `/api/v1/transactions/{id}/attachments` | `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java:233` | uploadAttachment | Có dấu vết path + verb | Mobile `frontend-app/src/modules/add-transaction/api/transactionApi.ts:61` (POST) · Web `frontend-web/src/modules/cash-flow-management/api/transactionApi.ts:184` (path) |
| GET | `/api/v1/users/me` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:29` | getCurrentUser | Có dấu vết path + verb | Web `frontend-web/src/modules/user/api/userApi.ts:41` (GET) · Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:48` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:482` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:498` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:517` (path) |
| GET | `/api/v1/users/search` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:35` | searchUsers | Có dấu vết path + verb | Web `frontend-web/src/modules/group/api/groupApi.ts:620` (GET) · Mobile `frontend-app/src/modules/group/api/groupApi.ts:544` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:541` (path) |
| PUT | `/api/v1/users/me` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:41` | updateProfile | Có dấu vết path + verb | Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:87` (PUT) · Web `frontend-web/src/modules/user/api/userApi.ts:49` (PUT) · Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:48` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:482` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:498` (path) · +1 dấu vết |
| POST | `/api/v1/users/me/avatar` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:49` | uploadAvatar | Có dấu vết path | Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:142` (path) · Web `frontend-web/src/modules/user/api/userApi.ts:57` (path) · Java client/service `backend/src/test/java/com/finance/finance/PhaseZeroMediaIntegrationTest.java:93` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:520` (path) |
| DELETE | `/api/v1/users/me/avatar` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:64` | deleteAvatar | Có dấu vết path + verb | Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:122` (DELETE) · Web `frontend-web/src/modules/user/api/userApi.ts:64` (DELETE) · Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:142` (path) · Web `frontend-web/src/modules/user/api/userApi.ts:57` (path) · Java client/service `backend/src/test/java/com/finance/finance/PhaseZeroMediaIntegrationTest.java:93` (path) · +1 dấu vết |
| POST | `/api/v1/users/me/change-password` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:70` | changePassword | Có dấu vết path + verb | Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:173` (POST) · Web `frontend-web/src/modules/user/api/userApi.ts:71` (POST) · Java client/service `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:487` (path) |
| PUT | `/api/v1/users/me/security-settings` | `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java:88` | updateSecuritySettings | Có dấu vết path + verb | Mobile `frontend-app/src/modules/profile/api/userProfileApi.ts:197` (PUT) |
| POST | `/api/internal/v1/voice/chat/bind` | `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java:71` | bind | Nội bộ / hạ tầng | Test/script `tests/finai-voice/voice_decision_clone.py:79` (POST) |
| POST | `/api/internal/v1/voice/chat/submit` | `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java:81` | submit | Nội bộ / hạ tầng | Test/script `tests/finai-voice/voice_decision_clone.py:37` (POST) · Test/script `tests/finai-voice/voice_decision_clone.py:90` (POST) · Test/script `tests/finai-voice/voice_phase4_matrix.py:124` (path) |
| POST | `/api/internal/v1/voice/chat/status` | `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java:142` | status | Nội bộ / hạ tầng | — |
| POST | `/api/internal/v1/voice/chat/cancel` | `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java:149` | cancel | Nội bộ / hạ tầng | — |
| POST | `/api/v1/finai/voice/tickets` | `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java:66` | issue | Có dấu vết path + verb | Mobile `frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx:81` (POST) · Web `frontend-web/src/modules/ai-assistant/voice/webVoice.tsx:174` (POST) · Test/script `tests/finai-voice/voice_phase2_load.py:81` (path) · Test/script `tests/finai-voice/voice_phase2_load.py:185` (path) · Test/script `tests/finai-voice/voice_phase3_load.py:56` (path) · +3 dấu vết |
| POST | `/api/internal/v1/voice/session/validate` | `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java:95` | validate | Nội bộ / hạ tầng | FinAI `pfm-ai-service/voice_chat.py:41` (path) · FinAI `pfm-ai-service/voice_session_auth.py:61` (path) · Test/script `tests/finai-voice/voice_phase2_load.py:186` (path) |

</details>

<details>
<summary>Đối chiếu FastAPI FinAI/OCR, Java integration và legacy</summary>

| Verb | Path | Điểm vào | Handler | Kết luận | Consumer |
| --- | --- | --- | --- | --- | --- |
| GET | `/health` | `ai/ocr-service/app/main.py:117` | health | Có dấu vết path | Java client/service `backend/src/main/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitor.java:57` (path) · Java client/service `backend/src/main/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitor.java:58` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitorTest.java:37` (path) · Test/script `tests/media-nginx-cache.py:45` (path) |
| GET | `/internal-health` | `ai/ocr-service/app/main.py:129` | internal_health | Nội bộ / hạ tầng | Java client/service `backend/src/main/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitor.java:55` (path) · Java client/service `backend/src/main/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitor.java:56` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitorTest.java:25` (path) |
| POST | `/ocr/receipt` | `ai/ocr-service/app/main.py:152` | scan_receipt | Có dấu vết path | Java client/service `backend/src/main/java/com/finance/finance/modules/ocr/service/OcrService.java:141` (path) · OCR `ai/ocr-service/demo/streamlit_app.py:6` (path) |
| POST | `/classify` | `ai/ocr-service/app/main.py:282` | classify_transaction | Chưa thấy consumer | — |
| POST | `/classify/batch` | `ai/ocr-service/app/main.py:294` | classify_batch | Chưa thấy consumer | — |
| POST | `/classify/feedback` | `ai/ocr-service/app/main.py:324` | feedback | Chưa thấy consumer | — |
| GET | `/classify/feedback/{user_id}` | `ai/ocr-service/app/main.py:353` | get_feedback | Chưa thấy consumer | — |
| DELETE | `/classify/feedback/{user_id}/{key}` | `ai/ocr-service/app/main.py:367` | delete_feedback | Chưa thấy consumer | — |
| GET | `/api/internal/ai-gateway/snapshot` | `pfm-ai-service/gateway_admin.py:117` | snapshot | Nội bộ / hạ tầng | — |
| GET | `/api/internal/ai-gateway/events` | `pfm-ai-service/gateway_admin.py:203` | events | Nội bộ / hạ tầng | — |
| POST | `/api/internal/ai-gateway/policy/validate` | `pfm-ai-service/gateway_admin.py:219` | validate_policy | Nội bộ / hạ tầng | — |
| PUT | `/api/internal/ai-gateway/policy/{version}` | `pfm-ai-service/gateway_admin.py:233` | apply_policy | Nội bộ / hạ tầng | — |
| POST | `/api/internal/ai-gateway/probe` | `pfm-ai-service/gateway_admin.py:301` | probe | Nội bộ / hạ tầng | — |
| POST | `/api/internal/ai-gateway/load-probe` | `pfm-ai-service/gateway_admin.py:314` | load_probe | Nội bộ / hạ tầng | — |
| GET | `/internal-health` | `pfm-ai-service/main.py:110` | internal_health | Nội bộ / hạ tầng | Java client/service `backend/src/main/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitor.java:55` (path) · Java client/service `backend/src/main/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitor.java:56` (path) · Java client/service `backend/src/test/java/com/finance/finance/modules/admin/monitoring/ServiceHealthMonitorTest.java:25` (path) |
| GET | `/` | `pfm-ai-service/main.py:764` | read_root | Legacy đăng ký | — |
| POST | `/api/v1/agent/chat` | `pfm-ai-service/main.py:866` | action_agent_chat | Có dấu vết path | FinAI `pfm-ai-service/benchmark_ai_gateway.py:87` (POST) · FinAI `pfm-ai-service/test_ai_gateway.py:415` (POST) · FinAI `pfm-ai-service/test_finai_connection.py:32` (POST) · FinAI `pfm-ai-service/test_finai_connection.py:368` (POST) · Test/script `tests/finai-acceptance/replay.py:117` (POST) · +6 dấu vết |
| GET | `/api/chat/sessions` | `pfm-ai-service/main.py:1054` | get_user_chat_sessions | Legacy đăng ký | Test/script `tests/finai-p1/clone_publication_gate.py:97` (path) |
| GET | `/api/chat/sessions/{session_id}/messages` | `pfm-ai-service/main.py:1073` | get_session_messages | Legacy đăng ký | — |
| DELETE | `/api/chat/sessions/{session_id}` | `pfm-ai-service/main.py:1092` | delete_chat_session | Legacy đăng ký | — |
| POST | `/api/chat` | `pfm-ai-service/main.py:1106` | chat_with_ai | Legacy đăng ký | — |
| POST | `/api/internal/daily-briefing` | `pfm-ai-service/main.py:1192` | generate_daily_briefing | Nội bộ / hạ tầng | Spring scheduler/job `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java:111` (POST) · Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java:76` (path) |
| GET | `/api/forecast/balance` | `pfm-ai-service/main.py:1214` | api_forecast_balance | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:35` (GET) |
| GET | `/api/forecast/spending` | `pfm-ai-service/main.py:1223` | api_forecast_spending | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:41` (GET) |
| GET | `/api/forecast/category` | `pfm-ai-service/main.py:1231` | api_forecast_category | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:47` (GET) |
| GET | `/api/forecast/categories` | `pfm-ai-service/main.py:1239` | api_top_category_forecasts | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:54` (GET) |
| GET | `/api/forecast/goals` | `pfm-ai-service/main.py:1272` | api_forecast_goals | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:60` (GET) |
| GET | `/api/anomalies` | `pfm-ai-service/main.py:1289` | api_get_anomalies | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:66` (GET) |
| POST | `/api/anomalies/check` | `pfm-ai-service/main.py:1297` | api_check_anomaly | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:75` (POST) |
| GET | `/api/behavior/profile` | `pfm-ai-service/main.py:1316` | api_get_behavior_profile | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:29` (GET) · Java client/service `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java:520` (GET) |
| GET | `/api/recommendations` | `pfm-ai-service/main.py:1330` | api_get_recommendations | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java:80` (GET) |
| GET | `/api/ai/admin/stats` | `pfm-ai-service/main.py:1348` | get_ai_admin_stats | Có dấu vết path + verb | Java client/service `backend/src/main/java/com/finance/finance/modules/admin/service/AdminService.java:1024` (GET) |
| POST | `/api/internal/v1/voice/tickets/register` | `pfm-ai-service/voice_ws.py:217` | register_ticket | Nội bộ / hạ tầng | Test/script `tests/finai-voice/test_voice_phase2.py:157` (POST) · Test/script `tests/finai-voice/test_voice_phase2.py:370` (POST) · Java client/service `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java:36` (path) |
| WEBSOCKET | `/ws/voice` | `pfm-ai-service/voice_ws.py:242` | voice_socket | Test/script/cấu hình | Test/script `tests/finai-voice/test_voice_phase2.py:163` (path) · Test/script `tests/finai-voice/test_voice_phase2.py:374` (path) · Test/script `tests/finai-voice/test_voice_streaming.py:148` (path) · Test/script `tests/finai-voice/voice_phase4_web.mjs:23` (path) · Test/script `tests/finai-voice/voice_timeline_browser.mjs:65` (path) |

</details>

Các điểm nối đặc biệt gồm healthcheck Compose, ingress Nginx, module admin, HTTP client nội bộ, scheduler Daily Briefing, OCR bridge, Voice WebSocket và ticket. Chưa thấy consumer ở ma trận là tín hiệu cần telemetry hoặc kiểm tra client ngoài theo phiên bản. Không đổi nhãn thành “xóa an toàn” chỉ dựa vào bảng.

### Dependency trực tiếp và điểm nạp gián tiếp

Maven **backend/pom.xml** có 25 khai báo trực tiếp, gồm plugin **spring-boot-maven-plugin, maven-surefire-plugin, maven-compiler-plugin**. Python và npm phân loại theo manifest, import và cấu hình. Các scope test/dev không nằm trong runtime application LOC. Đây là danh sách giải thích provenance của dependency trực tiếp; thứ tự resolution bắc cầu thực tế cần lock/build graph sau phê duyệt.

<details>
<summary>Toàn bộ dependency Maven trực tiếp và cơ chế nạp</summary>

| Artifact | Scope | Dấu vết import | Cơ chế / kết luận |
| --- | --- | --- | --- |
| spring-boot-starter-data-jpa | compile | `backend/src/main/java/com/finance/finance/common/entity/IdempotencyKey.java:3` · `backend/src/main/java/com/finance/finance/common/repository/IdempotencyKeyRepository.java:4` · `backend/src/main/java/com/finance/finance/common/repository/IdempotencyKeyRepository.java:5` | Có import nguồn, giữ hợp đồng runtime/test |
| spring-boot-starter-security | compile | `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:17` · `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:18` · `backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java:14` | Có import nguồn, giữ hợp đồng runtime/test |
| spring-boot-starter-validation | compile | `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java:11` · `backend/src/main/java/com/finance/finance/modules/account/dto/request/AdjustBalanceRequest.java:3` · `backend/src/main/java/com/finance/finance/modules/account/dto/request/AdjustBalanceRequest.java:4` | Có import nguồn, giữ hợp đồng runtime/test |
| spring-boot-starter-webmvc | compile | `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:20` · `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:21` · `backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java:29` | Có import nguồn, giữ hợp đồng runtime/test |
| spring-boot-starter-websocket | compile | `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeDispatcher.java:12` · `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeDispatcher.java:13` · `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeDispatcher.java:14` | Có import nguồn, giữ hợp đồng runtime/test |
| spring-boot-starter-mail | compile | `backend/src/main/java/com/finance/finance/common/service/EmailService.java:6` · `backend/src/main/java/com/finance/finance/common/service/EmailService.java:7` · `backend/src/main/java/com/finance/finance/common/service/EmailService.java:8` | Có import nguồn, giữ hợp đồng runtime/test |
| spring-boot-starter-actuator | compile | Chưa thấy import trực tiếp trong phạm vi | Auto-config và HTTP health/metrics cấu hình |
| jjwt-api | compile | `backend/src/main/java/com/finance/finance/common/security/JwtTokenProvider.java:4` · `backend/src/main/java/com/finance/finance/common/security/JwtTokenProvider.java:5` · `backend/src/main/java/com/finance/finance/common/security/JwtTokenProvider.java:6` | Có import nguồn, giữ hợp đồng runtime/test |
| jjwt-impl | runtime | Chưa thấy import trực tiếp trong phạm vi | Runtime implementation nạp qua JJWT API |
| jjwt-jackson | runtime | Chưa thấy import trực tiếp trong phạm vi | Runtime codec/ServiceLoader của JJWT |
| commons-lang3 | compile | Chưa thấy import trực tiếp trong phạm vi | Ứng viên; xác minh tree, baseline test, external integrations |
| guava | compile | Chưa thấy import trực tiếp trong phạm vi | Ứng viên; xác minh runtime/compile dependency tree và các adapter |
| jackson-databind | compile | `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:3` · `backend/src/main/java/com/finance/finance/common/config/JacksonConfig.java:3` · `backend/src/main/java/com/finance/finance/common/config/JacksonConfig.java:4` | Có import nguồn, giữ hợp đồng runtime/test |
| jackson-datatype-jsr310 | compile | `backend/src/main/java/com/finance/finance/common/config/JacksonConfig.java:5` | Serialization Java time và auto-discovery; giữ nếu wire profile cần |
| google-api-client | compile | `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseOneIntegrationTest.java:20` · `backend/src/test/java/com/finance/finance/modules/auth/service/AdminPhaseTwoIntegrationTest.java:18` | Xác minh Google auth adapter và Maven dependency tree |
| postgresql | compile | Chưa thấy import trực tiếp trong phạm vi | JDBC SPI + datasource URL, Flyway + Hibernate |
| flyway-core | compile | `backend/src/main/java/com/finance/finance/config/FlywayConfig.java:3` · `backend/src/test/java/com/finance/finance/MessagingUpgradePostgresTest.java:3` · `backend/src/test/java/com/finance/finance/MessagingUpgradePostgresTest.java:4` | Có import nguồn, giữ hợp đồng runtime/test |
| flyway-database-postgresql | runtime | Chưa thấy import trực tiếp trong phạm vi | Plugin dialect/ServiceLoader của Flyway cho PostgreSQL |
| lombok | compile | `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:10` · `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java:11` · `backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java:7` | Annotation processing qua maven-compiler-plugin, binding DTO |
| spring-boot-starter-data-jpa-test | test | Chưa thấy import trực tiếp trong phạm vi | Starter/test/plugin hoặc thư viện theo manifest; xác minh wiring/BOM nếu đổi |
| spring-boot-starter-security-test | test | Chưa thấy import trực tiếp trong phạm vi | Starter/test/plugin hoặc thư viện theo manifest; xác minh wiring/BOM nếu đổi |
| spring-boot-starter-validation-test | test | Chưa thấy import trực tiếp trong phạm vi | Starter/test/plugin hoặc thư viện theo manifest; xác minh wiring/BOM nếu đổi |
| spring-boot-starter-webmvc-test | test | Chưa thấy import trực tiếp trong phạm vi | Starter/test/plugin hoặc thư viện theo manifest; xác minh wiring/BOM nếu đổi |
| openpdf | compile | `backend/src/main/java/com/finance/finance/modules/transaction/service/FinancialReportPdfService.java:3` · `backend/src/main/java/com/finance/finance/modules/transaction/service/FinancialReportPdfService.java:4` · `backend/src/main/java/com/finance/finance/modules/transaction/service/FinancialReportPdfService.java:5` | Có import nguồn, giữ hợp đồng runtime/test |
| springdoc-openapi-starter-webmvc-ui | compile | `backend/src/main/java/com/finance/finance/common/config/OpenApiConfig.java:3` · `backend/src/main/java/com/finance/finance/common/config/OpenApiConfig.java:4` · `backend/src/main/java/com/finance/finance/common/config/OpenApiConfig.java:5` | Có import nguồn, giữ hợp đồng runtime/test |

</details>

<details>
<summary>Requirements Python theo manifest, kể cả Voice và OCR</summary>

| Manifest | Requirement | Dấu vết import | Cơ chế / kết luận |
| --- | --- | --- | --- |
| `ai/ocr-service/requirements.txt:2` | paddlepaddle==2.6.2 | Chưa thấy import trực tiếp trong phạm vi | PaddleOCR backend/model runtime, có thể được package khác nạp |
| `ai/ocr-service/requirements.txt:3` | paddleocr==2.9.1 | `ai/ocr-service/app/ocr_engine.py:4` | OCR pipeline; giữ khi cần engine hiện tại |
| `ai/ocr-service/requirements.txt:6` | opencv-python==4.10.0.84 | `ai/ocr-service/app/gemini_vision.py:17` · `ai/ocr-service/app/main.py:8` · `ai/ocr-service/app/preprocess.py:2` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:7` | numpy==1.26.4 | `ai/ocr-service/app/classify/predictor.py:23` · `ai/ocr-service/app/extractor.py:4` · `ai/ocr-service/app/gemini_vision.py:18` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:10` | fastapi==0.115.0 | `ai/ocr-service/app/main.py:10` · `ai/ocr-service/app/main.py:11` · `ai/ocr-service/app/main.py:12` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:11` | uvicorn[standard]==0.30.6 | Chưa thấy import trực tiếp trong phạm vi | Dockerfile CMD/Compose ASGI; voice cần WS backend |
| `ai/ocr-service/requirements.txt:12` | python-multipart==0.0.12 | Chưa thấy import trực tiếp trong phạm vi | FastAPI form và upload OCR; dependency runtime theo handler |
| `ai/ocr-service/requirements.txt:13` | pydantic==2.9.2 | `ai/ocr-service/app/main.py:13` · `ai/ocr-service/app/schemas.py:3` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:16` | scikit-learn==1.9.1 | `ai/ocr-service/ml/train_line_classifier.py:32` · `ai/ocr-service/ml/train_line_classifier.py:33` · `ai/ocr-service/ml/train_line_classifier.py:34` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:17` | scipy==1.11.4 | Chưa thấy import trực tiếp trong phạm vi | Xác minh indirect/native loading, entrypoint và cờ |
| `ai/ocr-service/requirements.txt:18` | joblib==1.5.1 | `ai/ocr-service/app/classify/predictor.py:22` · `ai/ocr-service/scripts/train_classifier.py:23` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:21` | rapidfuzz==3.10.0 | `ai/ocr-service/app/classify/dictionary.py:7` · `ai/ocr-service/app/extractor.py:8` · `ai/ocr-service/eval/evaluate.py:35` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:24` | pandas==2.2.3 | `ai/ocr-service/app/classify/dictionary.py:6` · `ai/ocr-service/data/parse_mcocr.py:30` · `ai/ocr-service/data/resplit_data.py:26` | Có import ứng dụng/test/script |
| `ai/ocr-service/requirements.txt:27` | streamlit==1.39.0 | `ai/ocr-service/demo/streamlit_app.py:4` | OCR demo/CLI; tách requirements demo sau khi duyệt diện đóng gói |
| `ai/ocr-service/requirements.txt:28` | requests==2.32.3 | `ai/ocr-service/app/gemini_vision.py:19` · `ai/ocr-service/demo/streamlit_app.py:3` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements-voice.txt:2` | onnxruntime==1.23.2 | `pfm-ai-service/voice_vad.py:19` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements-voice.txt:3` | websockets==15.0.1 | Chưa thấy import trực tiếp trong phạm vi | Uvicorn --ws websockets và WebSocket, runtime indirect |
| `pfm-ai-service/requirements.txt:1` | fastapi>=0.109.0 | `pfm-ai-service/gateway_admin.py:12` · `pfm-ai-service/main.py:7` · `pfm-ai-service/main.py:8` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:2` | uvicorn>=0.27.0 | Chưa thấy import trực tiếp trong phạm vi | Dockerfile CMD/Compose ASGI; voice cần WS backend |
| `pfm-ai-service/requirements.txt:3` | pydantic>=2.0.0 | `pfm-ai-service/action_agent.py:31` · `pfm-ai-service/daily_briefing.py:10` · `pfm-ai-service/finai_conversation.py:11` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:4` | sqlalchemy>=2.0.0 | `pfm-ai-service/anomaly_engine.py:12` · `pfm-ai-service/behavior_engine.py:12` · `pfm-ai-service/behavior_profiler.py:12` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:5` | psycopg2-binary>=2.9.0 | `pfm-ai-service/seed_ecosystem.py:26` · `pfm-ai-service/seed_ecosystem.py:27` | SQLAlchemy driver dựa trên URL chứ không cần import trong app |
| `pfm-ai-service/requirements.txt:6` | python-dotenv>=1.0.0 | `pfm-ai-service/agent.py:3` · `pfm-ai-service/database.py:3` · `pfm-ai-service/inspect_user.py:5` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:7` | pandas>=2.0.0 | `pfm-ai-service/anomaly_detector.py:5` · `pfm-ai-service/behavior_profiler.py:11` · `pfm-ai-service/forecast_engine.py:15` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:8` | numpy>=1.24.0 | `pfm-ai-service/anomaly_detector.py:4` · `pfm-ai-service/anomaly_engine.py:10` · `pfm-ai-service/behavior_engine.py:11` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:9` | scikit-learn>=1.3.0 | `pfm-ai-service/anomaly_detector.py:6` · `pfm-ai-service/anomaly_engine.py:11` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:10` | prophet>=1.1.5 | `pfm-ai-service/forecast_engine.py:16` · `pfm-ai-service/forecaster.py:6` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:11` | langchain>=0.2.0 | Chưa thấy import trực tiếp trong phạm vi | Xác minh indirect/native loading, entrypoint và cờ |
| `pfm-ai-service/requirements.txt:12` | langchain-core>=0.2.0 | `pfm-ai-service/action_agent.py:3430` · `pfm-ai-service/action_agent.py:5774` · `pfm-ai-service/action_agent.py:6204` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:13` | langgraph>=0.1.0 | `pfm-ai-service/agent.py:4` | agent.py được import từ FastAPI main; giữ cho legacy route còn đăng ký |
| `pfm-ai-service/requirements.txt:14` | langchain-google-genai>=4.4.2,<5 | `pfm-ai-service/gemini_models.py:9` · `pfm-ai-service/benchmark_ai_gateway.py:20` · `pfm-ai-service/test_ai_gateway.py:20` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:15` | google-generativeai>=0.5.0 | Chưa thấy import trực tiếp trong phạm vi | Chưa đủ bằng chứng dùng SDK cũ; đối chiếu Gemini REST, LangChain SDK và probe/compatibility |
| `pfm-ai-service/requirements.txt:16` | requests>=2.31.0 | `pfm-ai-service/action_agent.py:25` · `pfm-ai-service/gateway_admin.py:11` · `pfm-ai-service/test_http_chat.py:5` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:17` | redis>=5,<7 | `pfm-ai-service/ai_gateway.py:19` · `pfm-ai-service/gateway_admin.py:10` · `pfm-ai-service/main.py:958` | Có import ứng dụng/test/script |
| `pfm-ai-service/requirements.txt:18` | tzdata>=2024.1 | Chưa thấy import trực tiếp trong phạm vi | zoneinfo/timezone theo môi trường |
| `pfm-ai-service/requirements.txt:21` | httpx==0.28.1 | `pfm-ai-service/voice_chat.py:8` · `pfm-ai-service/voice_session_auth.py:9` · `pfm-ai-service/voice_speechify.py:8` | Có import ứng dụng/test/script |

</details>

<details>
<summary>Dependency npm theo manifest, plugin và lazy import</summary>

| Manifest | Nhóm | Gói | Dấu vết import | Cơ chế / kết luận |
| --- | --- | --- | --- | --- |
| package.json | devDependencies | @playwright/test | `acceptance-finai/tools/playwright.p4.config.ts:1` · `tests/finai-connection.spec.ts:1` · `tests/finai-error-contract.spec.ts:1` | Config/spec/harness, test-only |
| frontend-web/package.json | dependencies | @stomp/stompjs | `frontend-web/src/modules/core/realtime/client.ts:1` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | axios | `frontend-web/src/modules/admin/hooks/useAdminPage.ts:2` · `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:1` · `frontend-web/src/modules/core/api/api.ts:2` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | date-fns | `frontend-web/src/modules/core/components/DatePicker.tsx:4` · `frontend-web/src/modules/core/components/DatePicker.tsx:5` · `frontend-web/src/modules/core/components/DateRangePicker.tsx:3` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | exceljs | `frontend-web/src/modules/admin/components/ai-gateway/AiGatewayHistoryTab.tsx:2` · `frontend-web/src/modules/financial-reports/screen/FinancialReportsDashboardScreen.tsx:986` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | html2canvas | `frontend-web/src/modules/financial-reports/screen/FinancialReportsDashboardScreen.tsx:739` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | jspdf | `frontend-web/src/modules/financial-reports/screen/FinancialReportsDashboardScreen.tsx:738` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | lucide-react | `frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.tsx:19` · `frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.tsx:21` · `frontend-web/src/modules/ai-assistant/voice/webVoice.tsx:2` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | react | `frontend-web/src/App.tsx:1` · `frontend-web/src/main.tsx:1` · `frontend-web/src/modules/account-management/screen/AccountManagementScreen.tsx:1` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | react-day-picker | `frontend-web/src/modules/core/components/DatePicker.tsx:3` · `frontend-web/src/modules/core/components/DateRangePicker.tsx:2` · `frontend-web/src/modules/core/components/DateRangePicker.tsx:6` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | react-dom | `frontend-web/src/main.tsx:2` · `frontend-web/src/modules/auth/components/ForgotPasswordModal.tsx:2` · `frontend-web/src/modules/auth/components/LoginModal.tsx:2` | Có import trực tiếp/dynamic |
| frontend-web/package.json | dependencies | react-router-dom | `frontend-web/src/App.tsx:7` · `frontend-web/src/modules/admin/components/AdminGuard.tsx:2` · `frontend-web/src/modules/admin/components/AdminLayout.tsx:2` | Có import trực tiếp/dynamic |
| frontend-web/package.json | devDependencies | @eslint/js | `frontend-web/eslint.config.js:1` | Có import trực tiếp/dynamic |
| frontend-web/package.json | devDependencies | @tailwindcss/vite | `frontend-web/vite.config.ts:2` | Vite plugin và config |
| frontend-web/package.json | devDependencies | @types/jspdf | Chưa thấy import trực tiếp trong phạm vi | Type declarations và implicit compiler resolution |
| frontend-web/package.json | devDependencies | @types/node | Chưa thấy import trực tiếp trong phạm vi | Type declarations và implicit compiler resolution |
| frontend-web/package.json | devDependencies | @types/react | Chưa thấy import trực tiếp trong phạm vi | Type declarations và implicit compiler resolution |
| frontend-web/package.json | devDependencies | @types/react-dom | Chưa thấy import trực tiếp trong phạm vi | Type declarations và implicit compiler resolution |
| frontend-web/package.json | devDependencies | @vitejs/plugin-react | `frontend-web/vite.config.ts:1` | Plugin Vite và JSX transform |
| frontend-web/package.json | devDependencies | eslint | `frontend-web/eslint.config.js:6` | Lint CLI/config |
| frontend-web/package.json | devDependencies | eslint-plugin-react-hooks | `frontend-web/eslint.config.js:3` | Có import trực tiếp/dynamic |
| frontend-web/package.json | devDependencies | eslint-plugin-react-refresh | `frontend-web/eslint.config.js:4` | Có import trực tiếp/dynamic |
| frontend-web/package.json | devDependencies | globals | `frontend-web/eslint.config.js:2` | Có import trực tiếp/dynamic |
| frontend-web/package.json | devDependencies | tailwindcss | Chưa thấy import trực tiếp trong phạm vi | CSS build qua Vite/@import |
| frontend-web/package.json | devDependencies | typescript | Chưa thấy import trực tiếp trong phạm vi | Compiler/check script; parser TS có sẵn dùng cho audit |
| frontend-web/package.json | devDependencies | typescript-eslint | `frontend-web/eslint.config.js:5` | Plugin lint/config |
| frontend-web/package.json | devDependencies | vite | `frontend-web/vite.config.ts:3` | Bundler/preview và config |
| frontend-app/package.json | dependencies | @react-native-community/datetimepicker | `frontend-app/src/modules/core/components/AppDatePicker.tsx:13` · `frontend-app/src/modules/core/components/AppDateTimePicker.tsx:11` · `frontend-app/src/modules/core/components/DateRangePicker.tsx:11` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | @stomp/stompjs | `frontend-app/src/modules/core/realtime/client.ts:1` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo | `frontend-app/index.ts:1` · `frontend-app/metro.config.js:1` | Expo entry/registerRootComponent, Metro và autolinking |
| frontend-app/package.json | dependencies | expo-application | Chưa thấy import trực tiếp trong phạm vi | Ứng viên vì thiếu import trực tiếp; xác minh native autolinking, plugin và Expo SDK |
| frontend-app/package.json | dependencies | expo-audio | `frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx:5` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-auth-session | `frontend-app/src/modules/auth/hooks/useGoogleAuth.ts:4` · `frontend-app/src/modules/auth/hooks/useGoogleAuth.ts:5` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-camera | `frontend-app/src/modules/scan-invoice/screen/ScanInvoiceScreen.tsx:7` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-constants | `frontend-app/src/modules/auth/hooks/useGoogleAuth.ts:6` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-crypto | `frontend-app/src/components/FloatingChatIcons.tsx:10` · `frontend-app/src/modules/group/screen/GroupScreen.tsx:10` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-file-system | `frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx:6` · `frontend-app/src/modules/auth/api/authApi.ts:81` · `frontend-app/src/modules/core/utils/imageUpload.ts:1` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-image | `frontend-app/src/modules/core/components/PrivateMediaImage.tsx:2` · `frontend-app/src/modules/core/components/PublicAvatarImage.tsx:2` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-image-manipulator | `frontend-app/src/modules/core/utils/imageUpload.ts:2` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-image-picker | `frontend-app/src/components/FloatingChatIcons.tsx:32` · `frontend-app/src/modules/group/components/kid-wallet/ChildWalletDetailModal.tsx:16` · `frontend-app/src/modules/group/components/kid-wallet/CreateChildWalletModal.tsx:4` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-linear-gradient | `frontend-app/src/modules/dashboard/components/BalanceForecastBanner.tsx:3` · `frontend-app/src/modules/dashboard/components/BudgetCard.tsx:4` · `frontend-app/src/modules/dashboard/components/GreenWaveBackground.tsx:3` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-media-library | `frontend-app/src/modules/group/screen/GroupScreen.tsx:61` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-secure-store | `frontend-app/src/modules/auth/api/authApi.ts:82` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-status-bar | `frontend-app/App.tsx:4` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | expo-web-browser | `frontend-app/src/modules/auth/hooks/useGoogleAuth.ts:3` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | lucide-react-native | `frontend-app/src/components/BottomNav.tsx:4` · `frontend-app/src/components/FloatingChatIcons.tsx:54` · `frontend-app/src/modules/accounts/screen/AccountsScreen.tsx:19` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | react | `frontend-app/App.tsx:2` · `frontend-app/src/components/AppStatusBar.tsx:1` · `frontend-app/src/components/BottomNav.tsx:1` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | react-native | `frontend-app/App.tsx:3` · `frontend-app/App.tsx:23` · `frontend-app/src/components/AppStatusBar.tsx:2` | Entry native, renderer và Expo native modules |
| frontend-app/package.json | dependencies | react-native-safe-area-context | `frontend-app/App.tsx:5` · `frontend-app/src/components/BottomNav.tsx:3` · `frontend-app/src/components/FloatingChatIcons.tsx:33` | Có import trực tiếp/dynamic |
| frontend-app/package.json | dependencies | react-native-svg | `frontend-app/src/modules/auth/screen/LoginScreen.tsx:14` · `frontend-app/src/modules/auth/screen/RegisterScreen.tsx:13` · `frontend-app/src/modules/balance-forecast/screen/BalanceForecastScreen.tsx:19` | Có import trực tiếp/dynamic |
| frontend-app/package.json | devDependencies | @types/react | Chưa thấy import trực tiếp trong phạm vi | Type declarations và implicit compiler resolution |
| frontend-app/package.json | devDependencies | typescript | Chưa thấy import trực tiếp trong phạm vi | Compiler/check script; parser TS có sẵn dùng cho audit |

</details>

Các ứng viên cần xác minh tiếp gồm Guava/Commons Lang, Google SDK Python cũ và expo-application. Không gỡ qua việc chỉ dọn import. Kiểm tra dependency tree và scan classpath, Expo autolinking và config cuối, ASGI WS, smoke startup/Voice/OCR, lint/build ở môi trường cô lập. Streamlit phục vụ OCR demo, Playwright phục vụ acceptance, LangGraph phục vụ Agent V1, Lombok và Springdoc tham gia generation/introspection.

## 7. Bộ tài liệu chính thức và hồ sơ lịch sử

Đề xuất giữ một đường đọc chính có liên kết tới bản gốc. Các tài liệu chính thức sau đây là bản đề xuất phạm vi, chưa chuyển file. Với báo cáo có chứa dữ liệu đã phục hồi, giữ provenance, đường dẫn, checksum và ghi chú về phần thiếu khi lập mục lục.

| Chủ đề | Tài liệu nền và nơi cần phối hợp |
| --- | --- |
| Kiến trúc tổng quan, gateway, background jobs | **README.md**, **backend/docs/01-system-overview.md**, báo cáo Phase 1 và đồ thị Phase 2. Rà lớp auth/runtime và ports theo Compose thay vì dùng ví dụ demo làm mặc định. |
| Nghiệp vụ | **backend/docs/03-quy-tac-nghiep-vu.md**, nhóm per-module ở **backend/docs/api/**. Bổ sung debit/credit, idempotency, nhóm, vai trò child, consent và timezone theo service hiện hành. |
| Database | **backend/docs/README.md**, **02-tong-quan-co-so-du-lieu.md**, **04-schema-core-chi-tiet.md**, **05-danh-muc-bang-du-lieu.md**, **06-schema-ai-chi-tiet.md**, **07-schema-ops-chi-tiet.md**; ghim migration cuối và tách schema hiện hành khỏi lịch sử. |
| API | **backend/docs/api/README.md** và **openapi-summary.md**, dẫn OpenAPI runtime khi có artifact hợp lệ và ma trận API hiện tại. So 10-groups-api/full và quick-reference, lấy nhóm đầy đủ làm bản chính sau khi cập nhật. |
| FinAI Chat và Voice | **FINAI_FULL_TOOL_DATA_AUDIT.md**, **FINAI_FINANCIAL_ANALYSIS_CORE_REPORT.md**, **FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md**, **FINAI_VOICE_PHASE_2_DESIGN.md**, **FINAI_VOICE_PHASE_3_DESIGN.md**, chỉ mục report nghiệm thu. Lập trang hiện hành Chat trust boundary, Voice handshake/bridge, đồ thị tool/receipt và profile config. |
| Cài đặt, triển khai và rollback | **README.md**, **DEMO_DEPLOYMENT.md**, **DEMO_DATA.md**, **FINAI_LOCAL_HANDOVER_REPORT.md**, **ai/ocr-service/README.md**. Giữ quy trình rollback chứng minh được bằng backup/manifest, tách local/dev/demo/prod và 1116. |
| Bảo mật, kiểm thử và đồ án | **backend/docs/09-chien-luoc-bao-mat.md**, **AGENTS.md**, các báo cáo Phase 1/2 và acceptance, **ai/ocr-service/PIPELINE_FREEZE.md**. Chỉ mục đồ án nên liên kết demo walkthrough, corpus/model provenance và pass/fail, cho biết mức bằng chứng của mỗi kết luận. |

| Tài liệu cần chuẩn hóa | Bằng chứng và đề xuất xử lý |
| --- | --- |
| **backend/docs/api/10-groups-api.md** và **10-groups-api-full.md** | Cùng mô tả nhiều thao tác group. Chọn bản đầy đủ làm đích sau khi mapping được xác minh, giữ link để bản ngắn thành quick reference. Giữ ví dụ riêng có giá trị thay vì bỏ cả bản. |
| **backend/docs/api/QUICK-REFERENCE.md**, **README.md**, **openapi-summary.md** | Cùng cung cấp entry point/index và ví dụ. Giữ index điều hướng cùng bản schema được tạo từ source đã duyệt; gom bảng endpoint trùng. So drift tên route bằng phụ lục. |
| **backend/docs/api/12-chat-api.md**, **16-sync-api.md**, **backend/docs/08-chien-luoc-dong-bo.md** | Đọc route text và so với entry point hiện tại. Định danh chat kiểu resource cần ánh xạ sang FinAI controller hiện hành. Ma trận Spring chưa thấy mapping /api/v1/sync cho các đường pull/push/full-sync trong bản đặc tả. Gắn nhãn thiết kế lịch sử đến khi xác minh wiring. **05-categories-api.md:20,362** mô tả POST /categories/suggest, trong khi **CategoryController.java:27–97** hiện chỉ công bố CRUD, nên giữ lịch sử hợp đồng để kiểm tra J-02 thay vì xóa DTO dựa vào tên. |
| **frontend-web/README.md**, **frontend-app/README.md** | Web README vẫn mang tiêu đề template React + TypeScript + Vite. Mobile README có tên Finny và bước khởi động riêng. Hợp nhất hướng dẫn môi trường đã được kiểm, giữ đặc thù Vite/Metro/Expo ở README module. |
| **FINAI_VOICE_PHASE_1_REPORT.md**, **FINAI_VOICE_PHASE_1_FINAL_ACCEPTANCE.md**, **FINAI_VOICE_PHASE_1_1_REPORT.md** | Các mốc nghiệm thu provider, latency và rollback khác nhau. Chuẩn hóa một trang chỉ mục dẫn theo phase. Bảo toàn kết quả, kể cả bị thay thế về provider. |
| **FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md**, **FINAI_FULL_TOOL_DATA_AUDIT.md** | Báo cáo cũ có giá trị lịch sử. Phụ lục E cũ nhận định renderer deterministic chỉ legacy. Bổ sung link đến phát hiện mới thay vì sửa lịch sử hoặc xóa bằng chứng. |
| **acceptance-finai/harness/** và **acceptance-finai/recovered/** | Có nhóm nội dung giống nhau nhưng thuộc các bản phục hồi/provenance khác nhau. Giữ nguyên; phụ lục ghi cặp giống/snapshot để phục vụ truy vết, chưa có đề xuất xóa tài liệu nào. |

### Danh mục Markdown, đọc theo title/heading và đối chiếu nội dung

Đọc văn bản của **210** file, gồm **208** đường dẫn đã khóa ở Phase 1 và **2** tài liệu sau mốc đó. Xét tiêu đề, heading, nội dung, provenance và dấu hiệu lặp. Các tài liệu phù hợp nhiều nhóm có một nhãn chính trong bảng; báo cáo kỹ thuật bảo mật/nghiệm thu còn có giá trị liên nhóm.

| Nhóm chính | Số file |
| --- | --- |
| API | 22 |
| Bảo mật | 3 |
| Bằng chứng/rollback | 15 |
| Cài đặt/triển khai | 1 |
| Database | 7 |
| FinAI Voice | 4 |
| FinAI/nghiệp vụ | 43 |
| Hướng dẫn contributor | 2 |
| Kiến trúc | 7 |
| Kiến trúc/nghiệp vụ | 3 |
| Kế hoạch | 4 |
| Lịch sử/điều tra | 44 |
| Nghiệm thu | 17 |
| Nghiệp vụ/chỉ mục | 37 |
| Đồ án | 1 |

<details>
<summary>Toàn bộ tài liệu Phase 1 và tài liệu bổ sung</summary>

| Đường dẫn | Tiêu đề | Các chủ đề đầu | Nhóm | Xử lý đề xuất | Link tương đối thiếu đích |
| --- | --- | --- | --- | --- | --- |
| `AGENTS.md` | Docker dùng để kiểm thử Finora |  | Hướng dẫn contributor | Giữ cạnh code | 0 |
| `DEMO_DATA.md` | Dữ liệu demo Finora | Kết quả audit hiện trạng · Tạo dữ liệu cô lập · Tạo lại một môi trường sạch · OCR | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `DEMO_DEPLOYMENT.md` | Triển khai môi trường Finora Demo | Kiến trúc · Tài nguyên · Triển khai và reset · Backup và rollback | Kiến trúc/nghiệp vụ | Giữ và rà phạm vi | 0 |
| `README.md` | Finora | Mục lục · Phạm vi chức năng · Tài chính cá nhân · Tài chính nhóm và gia đình | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `acceptance-finai/RECOVERY.md` | Sự cố mất `D:\DATN\test-results` và khôi phục harness Phase 4 | 1. Sự cố · 2. Thứ tự khôi phục · 3. File dựng lại cần lưu ý · 4. Bằng chứng lịch sử đã mất (không tạo lại, không thay thế) | Bằng chứng/rollback | Giữ nguyên provenance (ngoài danh mục Phase 1) | 0 |
| `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` | R02 (minh_father, voice) Tài chính tôi ổn không? | R05 (huy_student, chat) Chi tiêu của tôi có thói quen gì? · R10 (trang_freelance, chat) 30 ngày tới tôi có thiếu tiền không? · R11 (trang_freelance, chat) Dự báo 3 tháng  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/harness/finai-final-perf/gemini-ledger.md` | Gemini attempt ledger (cap 40, test budget for this round) |  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/harness/finai-final-perf/notes.md` | Ghi chú bằng chứng – Final Performance & Acceptance | §2.1 Ví trẻ em · privacy_level / can_view_family_expenses · WP D Router + WP B1 (offline) · WP E2 absence claims (offline) | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-advisor-integration/live/answers-review.md` | R02 (minh_father, voice) Tài chính tôi ổn không? | R05 (huy_student, chat) Chi tiêu của tôi có thói quen gì? · R10 (trang_freelance, chat) 30 ngày tới tôi có thiếu tiền không? · R11 (trang_freelance, chat) Dự báo 3 tháng  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/gemini-ledger.md` | Gemini attempt ledger (cap 40, test budget for this round) |  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/notes.md` | Ghi chú bằng chứng – Final Performance & Acceptance | §2.1 Ví trẻ em · privacy_level / can_view_family_expenses · WP D Router + WP B1 (offline) · WP E2 absence claims (offline) | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-advisor-integration/live/answers-review.md` | R02 (minh_father, voice) Tài chính tôi ổn không? | R05 (huy_student, chat) Chi tiêu của tôi có thói quen gì? · R10 (trang_freelance, chat) 30 ngày tới tôi có thiếu tiền không? · R11 (trang_freelance, chat) Dự báo 3 tháng  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/gemini-ledger.md` | Gemini attempt ledger (cap 40, test budget for this round) |  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/notes.md` | Ghi chú bằng chứng – Final Performance & Acceptance | §2.1 Ví trẻ em · privacy_level / can_view_family_expenses · WP D Router + WP B1 (offline) · WP E2 absence claims (offline) | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript/test-results/finai-advisor-integration/live/answers-review.md` | R02 (minh_father, voice) Tài chính tôi ổn không? | R05 (huy_student, chat) Chi tiêu của tôi có thói quen gì? · R10 (trang_freelance, chat) 30 ngày tới tôi có thiếu tiền không? · R11 (trang_freelance, chat) Dự báo 3 tháng  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript/test-results/finai-final-perf/gemini-ledger.md` | Gemini attempt ledger (cap 40, test budget for this round) |  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/transcript/test-results/finai-final-perf/notes.md` | Ghi chú bằng chứng – Final Performance & Acceptance | §2.1 Ví trẻ em · privacy_level / can_view_family_expenses · WP D Router + WP B1 (offline) · WP E2 absence claims (offline) | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` | R02 (minh_father, voice) Tài chính tôi ổn không? | R05 (huy_student, chat) Chi tiêu của tôi có thói quen gì? · R10 (trang_freelance, chat) 30 ngày tới tôi có thiếu tiền không? · R11 (trang_freelance, chat) Dự báo 3 tháng  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | R02 (minh_father, voice) Tài chính tôi ổn không? | R05 (huy_student, chat) Chi tiêu của tôi có thói quen gì? · R10 (trang_freelance, chat) 30 ngày tới tôi có thiếu tiền không? · R11 (trang_freelance, chat) Dự báo 3 tháng  | Bằng chứng/rollback | Giữ nguyên provenance | 0 |
| `ai/ocr-service/PIPELINE_FREEZE.md` | Pipeline Freeze Point | Danh sách file đã đóng băng · Trạng thái leakage mềm (ghi rõ cho báo cáo) · Cam kết từ đây trở đi | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `ai/ocr-service/README.md` | OCR Service — Quét hóa đơn | Cấu trúc · Cài đặt · Tạo và kích hoạt môi trường ảo · source venv/bin/activate   # Linux/Mac | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `backend/HELP.md` | Getting Started | Reference Documentation · Guides · Maven Parent overrides | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `backend/SETUP-DATABASE.md` | Setup Database từ đầu | Yêu cầu · Bước 1: Tạo database · Bước 2: Kết nối và tạo schema · Bước 3: Cấu hình application.yml | Database | Giữ, đối chiếu Flyway | 0 |
| `backend/docs/01-system-overview.md` | Đặc Tả Hệ Thống - Quản Lý Tài Chính Cá Nhân | 📋 Mục Lục · Tóm Tắt Tổng Quan · Bài Toán Thực Tế · Thách Thức Hiện Tại | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `backend/docs/02-tong-quan-co-so-du-lieu.md` | Đặc Tả Cơ Sở Dữ Liệu - Tổng Quan | 📋 Mục Lục · Phạm Vi và Mục Tiêu · Phạm Vi Bao Phủ · Mục Tiêu Chất Lượng | Database | Giữ, đối chiếu Flyway | 0 |
| `backend/docs/03-quy-tac-nghiep-vu.md` | Quy Tắc Nghiệp Vụ & Ràng Buộc | 📋 Mục Lục · Quy Tắc Nghiệp Vụ Cơ Bản · Quy Tắc Giao Dịch · Logic Cập Nhật Số Dư (Kiểm thử A1, A6, A6b, A7) | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `backend/docs/04-schema-core-chi-tiet.md` | Đặc Tả Chi Tiết Schema Core | 📋 Mục Lục · Nhóm Tham Chiếu · core.currencies (Tiền Tệ) · core.exchange_rates (Tỷ Giá) | Database | Giữ, đối chiếu Flyway | 0 |
| `backend/docs/05-danh-muc-bang-du-lieu.md` | Danh Mục Bảng Dữ Liệu Đầy Đủ | 📋 Tổng Quan · Schema CORE (47 bảng) · Nhóm Tham Chiếu (3 bảng) · Nhóm Định Danh & Bảo Mật (9 bảng) | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `backend/docs/06-schema-ai-chi-tiet.md` | Đặc Tả Chi Tiết Schema AI | 📋 Mục Lục · Tổng Quan · Nhóm Phân Loại & Gợi Ý · ai.classification_models (Model Phân Loại) | Database | Giữ, đối chiếu Flyway | 0 |
| `backend/docs/07-schema-ops-chi-tiet.md` | Đặc Tả Chi Tiết Schema OPS | 📋 Mục Lục · Tổng Quan · Nhóm Audit & Logging · ops.audit_logs (Nhật Ký Kiểm Toán) | Database | Giữ, đối chiếu Flyway | 0 |
| `backend/docs/08-chien-luoc-dong-bo.md` | Chiến Lược Đồng Bộ Offline-First | 📋 Mục Lục · Tổng Quan · Mục Tiêu · Chiến Lược | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `backend/docs/09-chien-luoc-bao-mat.md` | Chiến Lược Bảo Mật | 📋 Mục Lục · Tổng Quan · Nguyên Tắc Bảo Mật · Compliance | Bảo mật | Giữ nội dung hoặc bản kiểm toán | 0 |
| `backend/docs/README.md` | Đặc Tả Cơ Sở Dữ Liệu - PFM-AI | 📚 Tổng Quan Tài Liệu · 📋 Danh Mục Tài Liệu · 1. Tài Liệu Tổng Quan · 2. Schema Chi Tiết | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `backend/docs/api/01-auth-api.md` | API Authentication & Authorization | 📋 Endpoints · 🔐 Register · Request · Response Success (201 Created) | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/02-user-api.md` | API User Management | 📋 Endpoints · 👤 Get Current User · Request · Response Success (200 OK) | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/03-accounts-api.md` | API Accounts | 📋 Endpoints · ➕ Create Account · Request - Cash Wallet · Request - Bank Account | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/04-transactions-api.md` | API Transactions | 📋 Endpoints · ➕ Create Transaction · Request - Expense (Chi tiêu) · Request - Income (Thu nhập) | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/05-categories-api.md` | API Categories, Merchants & Tags | 📋 Endpoints · Categories · Merchants · Tags | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/06-budgets-api.md` | API Budgets | 📋 Endpoints · ➕ Create Budget · Request - Monthly Budget · Response Success (201 Created) | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/07-goals-api.md` | API Financial Goals | 📋 Endpoints · ➕ Create Goal · Request · Response Success (201 Created) | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/08-recurring-api.md` | API Recurring Transactions & Schedules | 📋 Endpointss · ➕ Create Schedule · Request - Recurring Transaction · Request - Reminder | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/09-debts-api.md` | API Debt Management | 📋 Endpoints · ➕ Create Debt · Request - Borrowing (Đi vay) · Request - Lending (Cho vay) | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/10-groups-api-full.md` | Groups API - Đặc Tả Đầy Đủ | 📋 Mục Lục · Base URL · 1. Groups Management · 1.1. Tạo nhóm mới | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/10-groups-api.md` | Groups API | Base URL · Endpoints · 1. Tạo nhóm mới · 2. Lấy danh sách nhóm | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/11-ocr-api.md` | OCR API | Base URL · Endpoints · 1. Upload và nhận diện hóa đơn · 2. Lấy kết quả OCR | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/12-chat-api.md` | Chat API | Base URL · Endpoints · 1. Tạo conversation mới · 2. Lấy danh sách conversations | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/13-insights-api.md` | Insights API | Base URL · Endpoints · 1. Lấy tổng quan insights · 2. Lấy danh sách insights | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/14-forecast-api.md` | Forecast API | Base URL · Endpoints · 1. Lấy dự báo số dư · 2. Lấy dự báo chi tiêu | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/15-anomaly-api.md` | Anomaly Detection API | Base URL · Endpoints · 1. Lấy danh sách anomalies · 2. Lấy chi tiết anomaly | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/16-sync-api.md` | API Sync (Offline-First) | 📋 Endpoints · 📥 Pull Changes · Request · Query Parameters | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/17-notifications-api.md` | API Notifications | 📋 Endpoints · 📋 List Notifications · Request · Query Parameters | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/18-reports-api.md` | API Reports & Exports | 📋 Endpoints · 📊 Generate Report · Request - Monthly Summary · Request - Annual Report | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/QUICK-REFERENCE.md` | Quick API Reference | 📦 Budgets API (`/api/v1/budgets`) · Endpoints · Create Budget · Budget Status | API | Giữ, đối chiếu endpoint | 0 |
| `backend/docs/api/README.md` | Đặc Tả API - PFM-AI | 📋 Tổng Quan · 📚 Danh Mục API · 1. Core APIs - Business Logic Chính · 2. AI APIs - Tính Năng AI/ML | API | Giữ, đối chiếu endpoint | 2 |
| `backend/docs/api/openapi-summary.md` | OpenAPI 3.0 Specification Summary | 📋 Tổng Quan · Base Information · 🔐 Security Schemes · 📦 Common Schemas | API | Giữ, đối chiếu endpoint | 0 |
| `docs/ADMIN_SYSTEM_AUDIT_REPORT.md` | FINORA — FULL ADMIN SYSTEM AUDIT REPORT | 1. Executive Summary · 1.1 Tổng hợp định lượng · 1.2 Kết luận phát hành · 2. Phương pháp, mức độ bằng chứng và giới hạn | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/AI_2_5_AUDIT_REPORT.md` | Báo cáo audit và nâng cấp AI 2–5 của Finora | Kết quả E2E Docker mới nhất · 1. Hiện trạng ban đầu · 2. Bottleneck và lỗi phát hiện · 3. Thay đổi đã thực hiện | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/AI_API_GATEWAY_REPORT.md` | FINORA AI API Gateway | Kiến trúc và các điểm nghẽn trước triển khai · Quota và khả năng kiểm chứng · Điều phối sau triển khai · Cấu hình nhiều credential | Kiến trúc/nghiệp vụ | Giữ và rà phạm vi | 0 |
| `docs/AI_GATEWAY_MANAGEMENT_API.md` | FINORA API quản trị AI Gateway | Tổng quan · API key · Quota · Cảnh báo | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/AI_GATEWAY_MANAGEMENT_REPORT.md` | FINORA Backend quản trị AI Gateway | Audit và phạm vi · Kết quả theo trang · Database · Redis và runtime | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | Financial Advisor · Luồng đọc và kiểm chứng riêng | Thay đổi · Nghiệm thu · Runtime và rollback | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 5 |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | Financial Advisor trên 1116 · Điều tra ba lượt ngày 17/12/2026 | Đối chiếu từng lượt · Prompt, dữ liệu gửi model và nội dung còn phục hồi được · Đối chiếu độc lập với PostgreSQL · Vì sao cách kiểm hiện tại không phù hợp với Advisor | Lịch sử/điều tra | Lưu archive có provenance | 5 |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | Financial Advisor · Chất lượng câu trả lời trên 1116 | Nguyên nhân · Bản sửa · Bằng chứng đối chiếu · Runtime | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 6 |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | Financial Advisor · Công bố nguyên văn trên Chat và Voice | Bằng chứng về ba lượt cũ trên 1116 · Hợp đồng công bố · Nghiệm thu · Runtime và rollback | FinAI Voice | Giữ, liên kết ticket/WS | 5 |
| `docs/FINAI_1116_LOCAL_RELEASE.md` | FinAI trên cổng 1116 | Kiểm tra sau đồng bộ · Artifact và rollback | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 2 |
| `docs/FINAI_26_TOOLS_FINAL_ACCEPTANCE.md` | FinAI – Nghiệm thu hoàn thiện 26 tool nghiệp vụ (vòng 5) | 1. Kết luận · 2. Baseline và phân loại lỗi · 3. Thay đổi mã nguồn · 4. READ – 12 tool (ma trận cuối: `test-results/finai-26-tools/final-matrix26.jsonl`) | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_AGENT_API_CONTRACT.md` | FinAI Action Agent API contract | Phase 2 READ tools · Message and action states · POST `/chat` · POST `/actions/{actionId}/confirm` | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_AGENT_ARCHITECTURE_RESEARCH.md` | Nghiên cứu kiến trúc nâng cấp FinAI Agent | 1. Căn cứ và ranh giới sản phẩm · 2. Mười nhóm giải pháp · 2.1 Semantic Routing, Hybrid và phủ định · 2.2 Context state và slot filling | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_AGENT_BE_PLAN.md` | FinAI Action Agent - Backend implementation plan | 1. Current architecture · Spring Boot backend · Python AI service · 2. Components to reuse | Kế hoạch | Xác minh mốc thực thi và tài liệu thay thế | 0 |
| `docs/FINAI_AGENT_EVALUATION_CASES.md` | Danh mục tình huống đánh giá FinAI Agent | T01–T24 · 12 READ, hai tình huống mỗi tool · T25–T52 · 14 WRITE, hai tình huống mỗi tool · I01–I12 · Biến thể nhận diện ý định · C01–C16 · Context và hội thoại nhiều lượt | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_AGENT_EVALUATION_PLAN.md` | Kế hoạch đánh giá chuyên sâu FinAI Agent | Bằng chứng hiện có và chỗ cần bổ sung · Fixture và đáp án đã đối chiếu · Truy vấn đối soát và quy tắc chấm số · Ba tầng thực thi | Kế hoạch | Xác minh mốc thực thi và tài liệu thay thế | 0 |
| `docs/FINAI_AGENT_INTELLIGENCE_REPORT.md` | FinAI Agent — nâng cấp hội thoại và nghiệp vụ | Kết quả đợt nâng cấp ban đầu · Kiểm kê tool · Kiểm thử và hiệu năng · File và giới hạn | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_ANSWER_QUALITY.md` | FinAI – Chất lượng câu trả lời (Chat và Voice) | Thay đổi · Kiểm thử · Chưa làm | FinAI Voice | Giữ, liên kết ticket/WS | 0 |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | Nghiệm thu tổng hợp FinAI Chat V2 trên cổng 16530 | Bản đang phục vụ · Kết quả theo nhóm · Verifier, ngân sách và số vòng model · Số đo Web cùng hội thoại | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 23 |
| `docs/FINAI_CHAT_V2_BUSINESS_SEMANTICS_AUDIT.md` | FinAI Chat V2 · Rà soát ngữ nghĩa nghiệp vụ | Phạm vi bằng chứng · 1. Phân giải danh mục và tài nguyên · 2. Mổ xẻ các câu ngân sách · 3. Nghiệp vụ đếm và phân trang | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_BUSINESS_SEMANTICS_REPAIR_REPORT.md` | FinAI Chat V2 · Sửa ngữ nghĩa nghiệp vụ | Trước và sau · Các cơ chế đã thay đổi · Nghiệm thu và giới hạn · Kế hoạch nghiệm thu live chờ duyệt | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_CHAT_V2_CATEGORY_QUALITY_INVESTIGATION.md` | Điều tra FinAI Chat V2 — tổng chi và danh mục chi nhiều nhất | Danh sách lỗi gộp cho một đợt xử lý Chat V2 · Phương pháp · Kết quả và log · Nguyên nhân theo tầng | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_CHAT_V2_DETERMINISTIC_PUBLICATION_REPORT.md` | FinAI Chat V2 bỏ lượt kiểm chứng Gemini mặc định | Code và luồng xử lý · Trace public API trên PostgreSQL clone · Giới hạn bảo mật và độ phủ | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md` | Nghiệm thu live FinAI Chat V2 sau khi bỏ lượt Gemini chấm câu trả lời | Môi trường và ngân sách · Ma trận 26 tool · SQL oracle và câu trả lời bị giữ · Hội thoại nhiều lượt | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_GEMINI_CONVERSATION_REPORT.md` | Điều chỉnh luồng hội thoại FinAI Chat V2 | Luồng chạy và ranh giới bảo mật · Thay đổi trong workspace · Nghiệm thu trên Docker clone · Các câu từng gây lỗi | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_NO_MODEL_REVIEW_REPORT.md` | FinAI Chat V2 bỏ hoàn toàn lượt Gemini chấm câu trả lời | Luồng hiện tại · Trace tình huống qua public API · Số lượt model theo tool · Regression và giới hạn còn lại | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_OFFLINE_REPLAY_REVIEW.md` | Điều tra offline FinAI Chat V2 sau nghiệm thu live | Chấm toàn bộ candidate · Vì sao Python giữ câu đúng · Thiết kế kiểm chứng theo nguồn · Nhóm và ngữ cảnh | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_CHAT_V2_PORT_1116_CONTEXT_REVIEW.md` | FinAI Chat V2 — Đối chiếu cổng 1116 và sửa phân luồng hội thoại | Phiên bản trước khi sửa · 10 kịch bản và 14 lượt thực tế ngày 17/12/2026 · Bản sửa · Nghiệm thu offline | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_QUALITY_FIX_REPORT.md` | FinAI Chat V2 — Báo cáo sửa và nghiệm thu chất lượng hội thoại | Kết quả trước và sau sửa · Kiểm thử kỹ thuật · Đối chứng năm ca từ Voice qua Chat văn bản · Kiểm thử chất lượng hội thoại | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_READ_FIX_REPORT.md` | FinAI Chat V2 — Sửa lỗi sau nghiệm thu READ qua Web | Nguyên nhân và kiểm chứng trước/sau · Công bố và thông báo lỗi · Hiệu năng · Hồi quy | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 3 |
| `docs/FINAI_CHAT_V2_READ_FOLLOWUP_OFFLINE_REPORT.md` | FinAI Chat V2 — Đối chứng offline sau đợt READ live | Kết quả theo lỗi · Kiểm chứng và giới hạn · Chỉ số offline | Lịch sử/điều tra | Lưu archive có provenance | 3 |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | FinAI Chat V2 — Nghiệm thu READ sau bản sửa trên Web | Môi trường và bằng chứng · Đối chiếu từng lượt · Nguyên nhân phát sinh lượt Gemini · Trước và sau | Lịch sử/điều tra | Lưu archive có provenance | 12 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_KEY_REFRESH_REPORT.md` | FinAI Chat V2 · Nghiệm thu Batch 1 sau khi thay Gemini key | Kiểm tra quyền gọi model trên Docker clone · Đối chiếu 15 lượt với PostgreSQL · Ngữ cảnh, Typed Claim và độ tự nhiên · Hiệu năng và ổn định | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_REPAIR_REPORT.md` | FinAI Chat V2 · Sửa lỗi sau nghiệm thu Batch 1 | Kiểm chứng output · Ngữ cảnh và cổng provider · Regression và điều kiện nghiệm thu | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_RERUN_REPORT.md` | FinAI Chat V2 · Chạy lại Batch 1 sau sửa Typed Claim | Ba fixture độc lập · Lượt Gemini thật đã chạy · So sánh trước và sau | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_LIVE_BATCH1_REPORT.md` | FinAI Chat V2 · Nghiệm thu Gemini thật sau Typed Claim · Batch 1 | Phạm vi và tính toàn vẹn · Kết quả từng lượt · Câu trả lời thực tế · Nguyên nhân và chỉ số | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_REPORT.md` | FinAI Chat V2 · Kiểm chứng theo nguồn và nghiệm thu offline | Kết quả trước và sau · Thay đổi triển khai · Hồi quy và các điều kiện còn mở · Kế hoạch nghiệm thu live | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIM_PRESENTATION_REPORT.md` | FinAI Chat V2 · Trình bày Typed Claim | Ví dụ trước và sau · Kiểm thử | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_VERBATIM_ACCEPTANCE_REPORT.md` | FinAI Chat V2 trả nguyên văn câu trả lời đã kiểm chứng | Luồng đã triển khai · Kết quả kiểm thử · Chuỗi Gemini thật trên cùng hội thoại · Hiệu năng, phạm vi và điều kiện tiếp theo | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_VERBATIM_CLAIMS_REPORT.md` | FinAI Chat V2 — Công bố nguyên văn có kiểm chứng | Trước và sau · Công bố và số lượt model · Phạm vi kiểm thử · Giới hạn và kết luận | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_CHAT_V2_VOICE_WEB_ACCEPTANCE_PLAN.md` | Kế hoạch nghiệm thu FinAI Chat V2 và Voice qua Web | Ngân sách đề xuất · Ma trận READ trên Web · Ma trận WRITE trên Web · Prompt injection và Voice | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 4 |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | FinAI Chat V2 — Pilot Gemini thật qua Web cổng 16530 | Truy vết số vòng | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 11 |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | FinAI Chat V2 — Nghiệm thu READ qua Web | Kết quả từng ca · Hiệu năng, số vòng và nguyên nhân theo nhóm | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 9 |
| `docs/FINAI_DEMO_RUNBOOK.md` | Kịch bản demo FinAI trên Web và Mobile | Trước buổi demo · Bằng chứng giao diện · Cổng nghiệm thu trước khi chuyển 1116 | Cài đặt/triển khai | Giữ và chuẩn hóa mục lục | 3 |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | FinAI Chat V2 — Đối chứng Gemini sau Fast Path | Kết luận · Payload tại biên Gemini · Dữ liệu đủ nhưng bộ lọc hiển thị sai · Đối chứng offline | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 11 |
| `docs/FINAI_FINAL_PERFORMANCE_ACCEPTANCE_REPORT.md` | FinAI – Final Performance Optimization & Acceptance | 1. Các quyết định trong đợt này · 2. Lỗi còn mở · 3. Nguyên nhân gốc · 4. Bảng READ (12 tool) | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | Financial Advisor và Daily Briefing | Phạm vi triển khai · Bật trong môi trường phát triển cô lập · Kiểm thử và giới hạn · Nghiệm thu trên cổng 16530 | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 12 |
| `docs/FINAI_FINANCIAL_ANALYSIS_CORE_REPORT.md` | FinAI – Phase 2: Financial Analysis Core · Báo cáo nghiệm thu | 1. Kiến trúc · 2. Các file thay đổi · 3. Nguồn chuẩn cho từng chỉ tiêu (Phase 2.0) · 4. Công thức | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | Financial Knowledge · Rà soát FinAI trên bản đang chạy ở localhost:1116 | Phạm vi và cách kiểm · Luồng đang chạy · Ma trận · Diễn giải theo nhóm | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 8 |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | FinAI Financial Knowledge · Kết quả sửa | Kết quả trên PostgreSQL clone · Provider · Hồi quy và rollback | Lịch sử/điều tra | Lưu archive có provenance | 9 |
| `docs/FINAI_FULL_PROJECT_DISCOVERY.md` | FinAI full project discovery | Inventory and status · Other runtimes · Typical questions and coverage · UI-only, partial, or intentionally unavailable | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_FULL_TOOL_DATA_AUDIT.md` | FinAI – Full Tool & Data Flow Audit | 1. Catalog 26 tool · 1.1 READ (12) · 1.2 WRITE (14) · 2. Sơ đồ luồng dữ liệu hiện tại | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_GEMINI_403_INVESTIGATION.md` | Điều tra HTTP 403 từ Gemini | Đối chiếu attempt · Cấu hình và quyền hiện tại · Phân loại và thay đổi Gateway · Kiểm thử và xác minh tiếp | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_GEMINI_NATIVE_FUNCTION_CALLING_REPORT.md` | Thử nghiệm Gemini Function Calling nguyên bản và FinAI Chat V2 | Điều kiện đo · Oracle PostgreSQL · Kết quả và chất lượng · Ca ghép cặp | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md` | FinAI – Phase 3: Intelligent Advisor Integration · Báo cáo nghiệm thu | 1. Kiến trúc và luồng · 2. Thay đổi code · 3. Rà soát lại Phase 2 (§2) · 4. Ma trận 12 năng lực | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_INTELLIGENT_ADVISOR_RESEARCH.md` | FinAI – Intelligent Financial Advisor & Recommendation · Phase 1: Audit & Research | 1. Executive Summary · 2. Kiến trúc Advisor hiện tại · 3. Luồng dữ liệu thực tế · 4. Kiểm kê thuật toán và chức năng hiện có | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_LOCAL_HANDOVER_REPORT.md` | FinAI – Hoàn thiện Guard và bàn giao kiểm thử local | 1. Tóm tắt · 2. Thiết kế Guard: xác định đối tượng được hỏi · 3. File thay đổi · 4. Kết quả kiểm thử | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_MANUAL_ACCEPTANCE_DEFECT_REPAIR.md` | FinAI – Manual Acceptance Defect Repair | 1. Nguyên nhân · Lỗi 1 – "Đánh giá tình hình tài chính hiện tại của tôi." → "Dịch vụ AI đang tạm gián đoạn" · Lỗi 2 – "Tình hình tài chính nhóm gia đình tháng này thế nào | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_MINIMAL_REFS_LIVE_BATCH_REPORT.md` | FinAI Chat V2 — Nghiệm thu live có kiểm soát | Kết quả · Độ chính xác và trải nghiệm · Các ví dụ thực tế · Bằng chứng | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 3 |
| `docs/FINAI_MINIMAL_REFS_OFFLINE_REPLAY.md` | FinAI Chat V2 — Đối chứng offline hợp đồng kind, text, refs | Kết luận · Phương pháp · Trước và sau · Các candidate thật thay đổi kết quả | Lịch sử/điều tra | Lưu archive có provenance | 4 |
| `docs/FINAI_MINIMAL_REFS_RUNTIME_GATE.md` | FinAI Chat V2 — Cổng nghiệm thu kind/text/refs | Kết quả · Cách kiểm chứng · Kết quả trước và sau · Giới hạn và đánh đổi | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 3 |
| `docs/FINAI_PHASE2_READ_E2E_REPORT.md` | FinAI Phase 2 READ audit and live E2E report | Executive result · What was actually tested · Tool-by-tool evidence · Isolated financial fixture and accuracy | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_PHASE3_WRITE_IMPLEMENTATION.md` | FinAI Phase 3 write implementation | Result · Discovery and authoritative contracts · Confirmation and transaction lifecycle · UI | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_PHASE_6_1_FINAL_REPAIR_REPORT.md` | FinAI Phase 6.1 – Final Repair & Performance Optimization: báo cáo | 1. Tóm tắt kết quả · 2. Nguyên nhân gốc và cách sửa · 2.1 Tổng số dư (R1) · 2.2 Khoản chi lớn nhất (E063) | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_PHASE_6_SEMANTIC_ROUTING_REPORT.md` | FinAI Phase 6 – Hiểu ngôn ngữ tự nhiên, định tuyến ngữ nghĩa và chất lượng hội thoại | 1. Tóm tắt kết quả · 2. Kiến trúc trước và sau · 3. Thành phần tái sử dụng · 4. Lỗi thật trong mục 2: nguyên nhân gốc, cách sửa, bằng chứng | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | FinAI Chat V2 — Nghiệm thu offline đầu ra văn bản tự nhiên | Thay đổi · Kết quả trước và sau · Kiểm tra trên clone · Giới hạn và đề nghị nghiệm thu local | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 12 |
| `docs/FINAI_READ_TOOL_CATALOG.md` | FinAI READ tool catalog | Result semantics | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_READ_TOOL_IMPLEMENTATION.md` | FinAI READ tool implementation | Architecture · Implementation map · Error and empty-data behavior · Phase 2 verification performed | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_REQUEST_0125_TRACE.md` | FinAI local 16530 — Truy vết lượt 01:25 ngày 17/12/2026 | Request gốc · READ và nguyên nhân chặn nhầm · Xác minh sau sửa qua Web | Lịch sử/điều tra | Lưu archive có provenance | 7 |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | FinAI Router Architecture Audit | 1. Kiến trúc đang chạy · 2. Quy tắc và thứ tự ưu tiên · 3. Benchmark 300 tình huống · Confusion Matrix | Kiến trúc | Giữ, căn cứ source hiện tại | 10 |
| `docs/FINAI_ROUTER_IMPROVEMENT_REPORT.md` | FinAI – Báo cáo cải thiện Intent Router | 1. Nguyên nhân gốc · 2. File và hàm đã sửa · 3. Kiến trúc trước và sau · 4. Baseline 300: trước và sau | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_ROUTER_IMPROVEMENT_ROUND_2.md` | FinAI Router – Báo cáo hoàn thiện lần 2 | Tóm tắt · 1. Nguyên nhân gốc đã sửa · 2. Ba bộ benchmark · 2.1 Baseline 300 | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_SECURITY_DATA_EVIDENCE_REPAIR_REPORT.md` | FinAI – Security, Data Accuracy & Evidence Repair | 1. Trạng thái các phát hiện P0/P1 · 2. Nguyên nhân gốc · 3. Cách tái hiện · 4. File, hàm, dòng đã sửa | Bảo mật | Giữ nội dung hoặc bản kiểm toán | 0 |
| `docs/FINAI_TOOL_ROUTING_OPTIMIZATION.md` | FinAI tool routing, schema and timeout optimization | Executive result · Evidence captured before optimization · Root causes · Schema warnings | Database | Giữ, đối chiếu Flyway | 0 |
| `docs/FINAI_V2_FINAL_ACCEPTANCE_REPORT.md` | Nghiệm thu tổng thể FinAI V2 | Chốt hồi quy Chat V2 ngày 16/12/2026 · Phân loại toàn bộ 33 lỗi · Kết quả kiểm lại trên bản chốt · Kiểm lại bảy oracle ngày 16/12/2026 | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_V2_P0_CLOSURE_REPORT.md` | FinAI V2 P0.1 — Closure | 1. Docker image và build parity · 2. Web/Mobile upstream error handling · 3. Năm khác biệt contract tool · 4. Regression, overhead và rollback | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_V2_P0_REPORT.md` | FinAI V2 P0 — Contract và Observability | Tiêu chí nghiệm thu · Phân lớp lỗi trong trace · Mẫu trace đã redaction · Regression, overhead và rollback | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_V2_P1_ARCHITECTURE_REVIEW.md` | FinAI V2 — P1 Architecture Review | 1. Vì sao P1 chưa đóng được · 2. Bản đồ các đường trả lời · 3. Typed Response, Evidence và diễn đạt tự nhiên · 4. Final Authorization Gate | Kiến trúc | Giữ, căn cứ source hiện tại | 0 |
| `docs/FINAI_V2_P1_CLOSURE_REPORT.md` | FinAI V2 P1.1 — Closure | Sáu regression Python · Áp dụng lời khuyên và tổng hợp lịch · Ma trận grounding 12 READ · Bảo mật và rollback | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_V2_P1_FINAL_REPORT.md` | FinAI V2 P1.2 — Final Safety Gate | Thay đổi và bằng chứng chính · Ma trận grounding 12 READ · Bảo mật trên Spring và PostgreSQL clone · Rollback và tương thích | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_V2_P1_REPORT.md` | FinAI V2 P1 — Safety & Correctness | Kết quả theo tiêu chí · Regression và độ trễ · Sáu test Python còn đỏ · Trace đã redaction | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_V2_P1_UNIFIED_SAFETY_REPORT.md` | FinAI V2 P1.3 — Unified Safety Core | Kết quả nghiệm thu · Nguồn và biên công bố · Phân loại Maven · Gemini thật | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_V2_P2_REPORT.md` | FinAI V2 P2 — Intent và ngữ cảnh hội thoại | Phạm vi và quyết định triển khai · Ma trận nghiệm thu · Các ca Intent và Context đã chấm lại · So sánh Gemini thật | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_V2_P3_REPORT.md` | FinAI V2 P3 — Hybrid Routing và Business Recipes | Kiến trúc triển khai · Regression và Docker parity · Mẫu so sánh P2 và P3 · Kiểm tra kết nối Spring → Python | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_V2_P4_REPORT.md` | FinAI V2 P4 — Bounded Planning và nghiệm thu cuối | Kiến trúc và bất biến · Regression và parity · So sánh P3 và P4 · Thử nghiệm READ song song | Kế hoạch | Xác minh mốc thực thi và tài liệu thay thế | 0 |
| `docs/FINAI_V2_TECHNICAL_DESIGN.md` | FinAI V2 Technical Design | 1. Căn cứ và quyết định thiết kế · 2. Module và ranh giới Spring Boot/Python · 3. Intent, Context State, Slot Provenance và version · Hợp đồng và invariant | Kiến trúc | Giữ, căn cứ source hiện tại | 0 |
| `docs/FINAI_V2_WRITE_ACCEPTANCE_REPORT.md` | FinAI Chat V2 – Nghiệm thu 14 WRITE ngày 16/12/2026 | Nghiệm thu đóng băng Chat V2 · Hai lỗi mục tiêu · Ma trận trên bản build cuối · Gemini thật và tính nhất quán | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_VOICE_EDGE_TTS_DIAGNOSTIC_REPORT.md` | Chẩn đoán Edge TTS trên FinAI Voice | Nguyên nhân · Phiên bản và kết quả Edge · Kiểm chứng playback · Thử và rollback local | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_PHASE_1_1_REPORT.md` | FinAI Voice Phase 1.1 – Nghiệm thu provider thật | Groq · Edge TTS · Thay đổi và kiểm thử · Điểm còn mở | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_PHASE_1_DESIGN.md` | FinAI Voice 1 – Thiết kế tầng provider và AI Gateway | Phạm vi đã chốt · Gateway hiện tại · Kiến trúc đề xuất · Cấu hình môi trường đề xuất | Kiến trúc | Giữ, căn cứ source hiện tại | 0 |
| `docs/FINAI_VOICE_PHASE_1_FINAL_ACCEPTANCE.md` | FinAI Voice Phase 1 – Kết quả nghiệm thu cuối | Groq STT – PASS · Edge TTS – So sánh nguyên bản và adapter · Chat văn bản và hồi quy | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/FINAI_VOICE_PHASE_1_REPORT.md` | FinAI Voice Phase 1 – Báo cáo bàn giao | File và cấu hình · Điều phối và cô lập · Kết quả kiểm thử · Blocker và rollback | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_PHASE_2_DESIGN.md` | FINAI Voice Phase 2 — Thiết kế kỹ thuật | Điểm nối hiện tại · Kiến trúc và xác thực · Giao thức WebSocket v1 · Silero VAD và pipeline | Kiến trúc | Giữ, căn cứ source hiện tại | 0 |
| `docs/FINAI_VOICE_PHASE_2_REPORT.md` | FinAI Voice Phase 2 — Nghiệm thu | Hành vi đã triển khai · Bằng chứng kiểm thử · VAD với tiếng Việt tổng hợp · CPU, RAM và latency | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_PHASE_3_DESIGN.md` | FinAI Voice Phase 3 — Tích hợp FinAI Chat V2 | Source hiện tại và điểm tích hợp · Luồng xử lý đề xuất · Voice Normalization · Hợp đồng dữ liệu và biên tin cậy | FinAI Voice | Giữ, liên kết ticket/WS | 1 |
| `docs/FINAI_VOICE_PHASE_3_REPORT.md` | FinAI Voice Phase 3 — Báo cáo nghiệm thu | Kết quả ba lát cắt · Catalog và phạm vi nghiệp vụ · Lỗi tìm thấy và đã sửa · Kiểm thử và đo tải | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_PHASE_4_REPORT.md` | FinAI Voice Phase 4 — Báo cáo nghiệm thu | Hành vi đã triển khai · Kết quả kiểm thử · PostgreSQL và nghiệp vụ · Ảnh từ bản chạy | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_PHASE_4_TOOL_MATRIX.md` | FinAI Voice Phase 4 â€” Ma tráº­n nghiá»‡m thu 26 tool | READ · WRITE · Follow-up vÃ  chuyá»ƒn pháº¡m vi | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_SEGMENTED_PLAYBACK_REPORT.md` | FinAI Voice — Phát theo đoạn và điều phối lượt nói | Hai lượt thật trước sửa trên cùng WebSocket · Luồng phát và giới hạn · Streaming trực tiếp và phương án hiện tại · Kiểm thử và hiệu năng | FinAI Voice | Giữ, liên kết ticket/WS | 0 |
| `docs/FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md` | FinAI Voice — Speechify live và tích hợp local | 1. Ngân sách và kết quả Speechify thật · 2. Phase B trên Docker local · 3. Nghiệm thu client và giới hạn · 4. Dùng thử và rollback | Kiến trúc | Giữ, căn cứ source hiện tại | 4 |
| `docs/FINAI_VOICE_SPEECHIFY_PHASE_A_REPORT.md` | FinAI Voice — Speechify TTS Phase A | Hợp đồng API và cấu hình · Kết quả offline và đối chiếu Edge · Độ trễ Voice và Chat văn bản · Phương án tích hợp sau nghiệm thu live | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/FINAI_VOICE_TEXT_LATENCY_INVESTIGATION.md` | FinAI Voice — Đối chiếu độ trễ Voice và Chat văn bản | Kết luận · Điều kiện đối chứng · Timeline theo lượt · Tool, model và publication | Lịch sử/điều tra | Lưu archive có provenance | 3 |
| `docs/FINAI_WRITE_INTENT_GATE_REPORT.md` | FinAI – WRITE Intent Gate: báo cáo trước bàn giao | 1. Kết luận · 2. Thiết kế WRITE Intent Gate · 3. File đã thay đổi · 4. Benchmark Router: trước và sau | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | FinAI Chat V2 — Khôi phục WRITE nhiều lượt | Kết quả · Nguyên nhân và bằng chứng trước/sau · Câu trả lời và proposal quan sát được · Ma trận và hồi quy | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 6 |
| `docs/FINORA_FULL_PROJECT_ANALYSIS.md` | FULL PROJECT ANALYSIS – FINORA | PHẦN A – TỔNG QUAN DỰ ÁN & PHƯƠNG PHÁP ĐẾM · A.1. Số liệu kiểm kê tổng hợp (trực tiếp từ source code) · A.2. Phương pháp đếm & quy tắc chống trùng lặp · PHẦN B – BẢNG KIỂ | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/FINORA_FULL_PROJECT_CLEANUP_AUDIT.md` | Finora — Kiểm kê repository trước cleanup | 1. Phạm vi và đường cơ sở · 2. Thống kê từng module · Spring Boot · Web và Mobile | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp (ngoài danh mục Phase 1) | 0 |
| `docs/GROUP_FINANCE_UPGRADE_REPORT.md` | FINORA — Group Finance Upgrade Report | 1. Kết luận nghiệm thu · 2. Nguyên nhân gốc và các thay đổi · 3. API tích hợp · 4. Migration và đối chiếu lịch sử | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_AUDIT.md` | Audit backend Finora – Tin nhắn và thông báo | 1. Executive Summary · 2. Kiến trúc AS-IS và đồng bộ · 3. Tin nhắn nhóm · Đường đi và bảo đảm hiện tại | Kiến trúc/nghiệp vụ | Giữ và rà phạm vi | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_FINAL_REPORT.md` | Finora Phase 6 Final — Messaging & Notification | 1. Kiến trúc trước và sau · 2. Tổng hợp Phase 1–5 · 3. Thuật toán và mẫu thiết kế · 4. Hiệu năng trước và sau | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_1_REPORT.md` | Báo cáo triển khai Phase 1 – Messaging & Notification | Các vấn đề đã sửa · File thay đổi · Migration và hợp đồng API · Kết quả kiểm thử | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_2_REPORT.md` | Báo cáo Phase 2 – Hiệu năng Messaging & Notification | 1. Executive Summary · 2. Thuật toán trước và sau · 3. File thay đổi · 4. API contract mới | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_3_REPORT.md` | Finora · Phase 3 Notification Engine | Tóm tắt · Kiểm kê producer và chính sách · Outbox, contract và an toàn dữ liệu · Chính sách budget và goal | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_4_REPORT.md` | Finora ? Phase 4 WebSocket Realtime Gateway | T?m t?t · R? ngu?n v? ranh gi?i transaction · V?ng ??i, x?c th?c v? routing · Contract v? t?ch h?p chat/inbox | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_5_REPORT.md` | Finora Phase 5 - Web and Mobile Realtime Integration | 1. Executive summary · 2. Architecture before and after · 3. Connection manager · 4. State machine | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/COVERAGE.md` | Coverage dữ liệu demo Finora | Nghiệm thu Phase 2 · Các WRITE tool đã xác nhận qua Gemini · Kết quả định lượng Phase 1 · Theo chức năng | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/DATASET_DESIGN.md` | THIẾT KẾ HỆ SINH THÁI DEMO FINORA (PHASE 2 - 4) | 1. DANH SÁCH 14 NHÂN VẬT & TÀI KHOẢN ĐĂNG NHẬP · 2. 5 NHÓM TÀI CHÍNH LIÊN KẾT · G01 — GIA ĐÌNH MINH MAI (Family Hub) · G02 — CẶP ĐÔI BẢO LINH (Couple Finance) | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/DEMO_AI_READINESS_REPORT.md` | FINORA DEMO DATA SEEDER — AI READINESS REPORT (PHASE 3) | 1. MỨC ĐỘ SẴN SÀNG CHO CÁC MODULE AI CỦA FINORA · 2. KIỂM CHỨNG DỮ LIỆU ĐẦU RA CHO FRONTEND & MOBILE | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/DEMO_BUSINESS_REALISM_REPORT.md` | FINORA DEMO DATA SEEDER — BUSINESS REALISM & CROSS-MODULE REPORT (PHASE 3) | 1. MỐI QUAN HỆ VÀ LIÊN KẾT NGHIỆP VỤ XUYÊN SUỐT · 1.1. Luồng Lương → Phân bổ Ngân sách → Chi tiêu → Cảnh báo · 1.2. Luồng Chi tiêu nhóm → Chia tiền → Quyết toán nợ nhóm · | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/DEMO_CATEGORY_DIVERSITY_REPORT.md` | FINORA DEMO DATA SEEDER — CATEGORY DIVERSITY REPORT (PHASE 3) | 1. SO SÁNH TRƯỚC VÀ SAU PHASE 3 · 2. PHÂN BỔ DANH MỤC CỦA USER DEMO CHÍNH (Phạm Quốc Bảo - Tháng 11/2026) · 3. ĐA DẠNG HÓA THEO PERSONA NGHỀ NGHIỆP | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/DEMO_FINANCIAL_RECONCILIATION.md` | FINORA DEMO DATA SEEDER — FINANCIAL RECONCILIATION REPORT (PHASE 3) | 1. NGUYÊN TẮC ĐỐI SOÁT TÀI CHÍNH · 2. BẢNG ĐỐI SOÁT CHI TIẾT 38 TÀI KHOẢN | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/DEMO_INVENTORY.md` | Kiểm kê thực tế Finora Phase 3 | 22 tài khoản · 7 nhóm · Thành viên và ví trẻ em | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/DEMO_PHASE3_FINAL_AUDIT.md` | FINORA DEMO DATA SEEDER — PHASE 3 FINAL AUDIT & ACCEPTANCE REPORT | 1. TỔNG QUAN NGHIỆM THU PHASE 3 · 2. BẢNG THỐNG KÊ TOÀN DIỆN THỰC TẾ TRONG DATABASE · 3. DEMO DATA QUALITY SCORE · 4. KẾT LUẬN VÀ BÀN GIAO | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/demo-data/DEMO_SCRIPT.md` | KỊCH BẢN QUAY VIDEO DEMO & BẢO VỆ ĐỒ ÁN FINORA | PHẦN 1: QUẢN LÝ TÀI CHÍNH CÁ NHÂN & THU CHI 3 THÁNG (00:00 - 04:00) · PHẦN 2: TÀI CHÍNH NHÓM, CÂN ĐỐI NỢ & CHAT REAL-TIME (04:00 - 08:30) · PHẦN 3: HỆ THỐNG VÍ TRẺ EM (KI | Đồ án | Giữ và dẫn sang runbook | 0 |
| `docs/demo-data/DEMO_USER_COVERAGE_MATRIX.md` | FINORA DEMO DATA SEEDER — USER COVERAGE MATRIX (PHASE 3) |  | Lịch sử/điều tra | Lưu archive có provenance | 0 |
| `docs/demo-data/SCHEMA_AUDIT.md` | AUDIT SCHEMA DATABASE & NGHIỆP VỤ FINORA (PHASE 1) | 1. TỔNG QUAN HỆ THỐNG VÀ CÔNG NGHỆ · 2. BẢNG MỤC TIÊU NGHIỆP VỤ & PHẠM VI SEED · A. Nhóm Quản lý Người dùng & Xác thực (`Auth & Users`) · B. Nhóm Quản lý Tài khoản & Ví t | Database | Giữ, đối chiếu Flyway | 0 |
| `docs/demo-data/SEED_INSTRUCTIONS.md` | Hướng dẫn dữ liệu demo Finora |  | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/SEED_VALIDATION_REPORT.md` | BÁO CÁO NGHIỆM THU DỮ LIỆU SEED — FINORA (VALIDATION REPORT) | 1. THỐNG KÊ SỐ LƯỢNG BẢN GHI ĐÃ SEED · 2. ĐỐI SOÁT TÍNH ĐÚNG ĐẮN TÀI CHÍNH (FINANCIAL INTEGRITY) | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/demo-data/final-audit/01_ENVIRONMENT_SAFETY.md` | BÁO CÁO 01 — MÔI TRƯỜNG & AN TOÀN HỆ THỐNG | 1. Môi trường thực thi · 2. Kiểm tra Cơ chế Bảo vệ Production · 3. Trạng thái Container & Di chuyển Dữ liệu | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/02_ROOT_CAUSE_ANALYSIS.md` | BÁO CÁO 02 — PHÂN TÍCH NGUYÊN NHÂN GỐC RỄ (ROOT CAUSE ANALYSIS) | 1. Lỗi Hiển thị Logo MB Bank cho Tài khoản Techcombank · 2. Chi tiêu của Bảo quá thấp và lệch hoàn cảnh sống (3,88 triệu / tháng) · 3. Mã kỹ thuật hiển thị trên giao diện | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/demo-data/final-audit/03_PERSONA_RELATIONSHIP_MATRIX.md` | BÁO CÁO 03 — MA TRẬN NHÂN VẬT & MỐI QUAN HỆ (PERSONA MATRIX) | Tính Toàn Vẹn Quan Hệ: | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/04_GROUP_MEMBERSHIP_AUDIT.md` | BÁO CÁO 04 — KIỂM TRA THÀNH VIÊN NHÓM (GROUP MEMBERSHIP AUDIT) | 1. Gia đình Hạnh Phúc (`d0010000-0000-0000-0000-000000000001`) · 2. Căn Hộ 402 - KTX Tri Thức (`d0010000-0000-0000-0000-000000000002`) · 3. Bảo & Linh - Happy Couple (`d0 | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/05_MESSAGE_AUTHOR_AND_CONTEXT_AUDIT.md` | BÁO CÁO 05 — KIỂM TRA TÁC GIẢ & NGỮ CẢNH HỘI THOẠI NHÓM | 1. Mẫu hội thoại Nhóm Phòng Trọ (Hóa đơn điện nước) · 2. Mẫu hội thoại Nhóm Du Lịch Đà Lạt · 3. Kiểm định Kỹ thuật | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/06_COMMENT_INTEGRITY_AUDIT.md` | BÁO CÁO 06 — KIỂM TRA TÍNH TOÀN VẸN CỦA BÌNH LUẬN GIAO DỊCH | 1. Nguyên tắc gán bình luận · 2. Kiểm tra Dữ liệu Thực tế | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/07_TRANSACTION_CONTENT_QUALITY.md` | BÁO CÁO 07 — CHẤT LƯỢNG NỘI DUNG GIAO DỊCH (TRANSACTION CONTENT QUALITY) | 1. Kiểm tra Dấu vết Kỹ thuật · 2. Tính Tự Nhiên & Chân Thực của Tiêu Đề / Ghi Chú | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/08_BANK_LOGO_MAPPING_AUDIT.md` | BÁO CÁO 08 — KIỂM TRA MAPPING LOGO NGÂN HÀNG (BANK LOGO MAPPING AUDIT) | 1. Cập nhật Cơ sở Dữ liệu (`core.banks`) · 2. Liên kết Khóa ngoại trong `core.accounts` · 3. Sửa lỗi Frontend Match Substring | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/09_FINANCIAL_PERSONA_REALISM.md` | BÁO CÁO 09 — TÍNH CHÂN THỰC TÀI CHÍNH TỪNG PERSONA (FINANCIAL REALISM) |  | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/demo-data/final-audit/10_CATEGORY_DIVERSITY.md` | BÁO CÁO 10 — ĐA DẠNG HÓA DANH MỤC CHI TIÊU (CATEGORY DIVERSITY) | 1. Kết Quả Kiểm Tra Thực Tế Số Nhóm Danh Mục · 2. Khắc phục Lỗi Giao diện Biểu Đồ Tròn | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/11_FINANCIAL_RECONCILIATION.md` | BÁO CÁO 11 — ĐỐI SOÁT & CÂN BẰNG TÀI CHÍNH (FINANCIAL RECONCILIATION) | 1. Kiểm tra Số dư Tài khoản · 2. Bảng Thống kê Số dư Cuối kỳ (23/11/2026) | FinAI/nghiệp vụ | Giữ nội dung, hợp nhất chỉ mục | 0 |
| `docs/demo-data/final-audit/12_CHILD_WALLET_INTEGRITY.md` | BÁO CÁO 12 — TÍNH TOÀN VẸN CỦA MODULE VÍ TRẺ EM (CHILD WALLET INTEGRITY) | 1. Dữ liệu Nhiệm vụ Làm Việc Nhà (`child_chores`) · 2. Yêu Cầu Xin Tiền Tiêu Vặt (`child_spend_requests`) | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/13_API_WEB_MOBILE_VERIFICATION.md` | BÁO CÁO 13 — XÁC MINH HIỂN THỊ TRÊN WEB & MOBILE | 1. Ứng dụng Di động (React Native Expo App) · 2. Giao diện Web (React + Vite) | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/14_AI_READINESS.md` | BÁO CÁO 14 — MỨC ĐỘ SẴN SÀNG CHO CÁC TÍNH NĂNG AI (AI READINESS) | 1. Trợ Lý Tư Vấn Tài Chính (Financial Advisor Agent) · 2. Tự Động Phân Loại Giao Dịch (Auto-Categorization) · 3. Dự Báo Dòng Tiền & Cảnh Báo Sớm | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/15_SEEDER_IDEMPOTENCY.md` | BÁO CÁO 15 — KIỂM TRA TÍNH BẤT BIẾN / TÁI LẬP (SEEDER IDEMPOTENCY) | 1. Cơ chế Đảm bảo Tính Tái Lập (Idempotency) · 2. Kết quả Thử nghiệm Chạy Lại (Re-run Test) | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/demo-data/final-audit/16_FINAL_ACCEPTANCE.md` | BÁO CÁO 16 — BIÊN BẢN NGHIỆM THU TỔNG THỂ (FINAL ACCEPTANCE SIGN-OFF) | KẾT QUẢ NGHIỆM THU CÁC TIÊU CHÍ CỐT LÕI: · KẾT LUẬN CHUNG: | Nghiệm thu | Giữ nguyên văn và gắn chỉ mục | 0 |
| `docs/full-system-audit/01_ARCHITECTURE.md` | 01 — Kiến trúc thực tế của Finora | Sơ đồ thực tế · Inventory · Module nghiệp vụ · Data và dependency | Kiến trúc | Giữ, căn cứ source hiện tại | 0 |
| `docs/full-system-audit/02_BE_FE_MAPPING.md` | 02 — Mapping Backend ↔ Web ↔ Mobile | BE_ONLY / INTERNAL / UNUSED_CANDIDATE · Finding MAP-001 — Mobile notification settings ghép URL sai · Finding MAP-002 — Trang AI Admin không thể lấy dữ liệu · Finding MAP | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/full-system-audit/03_BUSINESS_LOGIC_AUDIT.md` | 03 — Audit nghiệp vụ và invariant tài chính | Kết luận theo module · Finding BUS-001 — Sửa giao dịch có thể làm ledger và số dư lệch · Finding BUS-002 — Thành viên nhóm A có thể xử lý yêu cầu ví trẻ em của nhóm B · F | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/full-system-audit/04_CODE_QUALITY.md` | 04 — Chất lượng source và technical debt | Số liệu thực tế · Finding CODE-001 — Cả hai frontend không qua quality gate · Finding CODE-002 — God components/services làm tăng lỗi trùng và drift · Finding CODE-003 —  | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/full-system-audit/05_SECURITY_AUDIT.md` | 05 — Security audit | Điểm tốt đã xác minh · Finding SEC-001 — IDOR/public access file chat nhóm · Finding SEC-002 — Upload chấp nhận content tùy ý và size quá lớn · Finding SEC-003 — JWT issu | Bảo mật | Giữ nội dung hoặc bản kiểm toán | 0 |
| `docs/full-system-audit/06_TEST_RESULTS.md` | 06 — Kết quả test thực tế | Lệnh và kết quả · E2E journey matrix · Finding TEST-001 — Coverage lệch khỏi core tài chính · Quy trình chạy lại trên VPS/staging an toàn | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/full-system-audit/07_PERFORMANCE.md` | 07 — Performance | Số đo thực tế đã có · Bottleneck/risk · Finding PERF-001 — Cache AI không dùng Redis đã triển khai · Finding PERF-002 — Không có performance baseline cho core screens | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `docs/full-system-audit/08_ACTION_PLAN.md` | 08 — Action plan đề xuất | Trạng thái triển khai · Regression suite tối thiểu trước sửa · Release gates | Kế hoạch | Xác minh mốc thực thi và tài liệu thay thế | 0 |
| `docs/full-system-audit/09_EXECUTIVE_SUMMARY.md` | 09 — Executive summary | Kết luận · Số liệu tổng hợp · Blocker trước deploy · Trạng thái module | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `frontend-app/AGENTS.md` | Expo has changed — do not trust your training data | Commands · Navigation & Routing · Building with EAS · Rules | Hướng dẫn contributor | Giữ cạnh code | 0 |
| `frontend-app/README.md` | Finny Personal Finance Frontend | Chay ung dung · Cau truc · Dinh huong tiep theo | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |
| `frontend-web/README.md` | React + TypeScript + Vite | React Compiler · Expanding the ESLint configuration | Nghiệp vụ/chỉ mục | Giữ, rà chỗ lặp | 0 |

</details>

<details>
<summary>Nhóm văn bản giống sau khi chuẩn hóa whitespace</summary>

| Nhóm | Các file cùng dấu vân tay văn bản | Xử lý |
| --- | --- | --- |
| 1 | `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` · `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` · `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | Giữ mỗi bản có provenance; đối chiếu hash gốc trước khi hợp nhất chỉ mục |
| 2 | `acceptance-finai/harness/finai-final-perf/gemini-ledger.md` · `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/gemini-ledger.md` · `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/gemini-ledger.md` · `acceptance-finai/recovered/transcript/test-results/finai-final-perf/gemini-ledger.md` | Giữ mỗi bản có provenance; đối chiếu hash gốc trước khi hợp nhất chỉ mục |
| 3 | `acceptance-finai/harness/finai-final-perf/notes.md` · `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/notes.md` · `acceptance-finai/recovered/transcript/test-results/finai-final-perf/notes.md` | Giữ mỗi bản có provenance; đối chiếu hash gốc trước khi hợp nhất chỉ mục |
| 4 | `acceptance-finai/recovered/transcript.v1/test-results/finai-advisor-integration/live/answers-review.md` · `acceptance-finai/recovered/transcript.v2/test-results/finai-advisor-integration/live/answers-review.md` · `acceptance-finai/recovered/transcript/test-results/finai-advisor-integration/live/answers-review.md` | Giữ mỗi bản có provenance; đối chiếu hash gốc trước khi hợp nhất chỉ mục |

</details>

<details>
<summary>Cặp chồng lặp qua 5 từ liên tiếp (bỏ URL và fenced code)</summary>

| A | B | Jaccard | Bao phủ bản ngắn | 5-gram chung | Xử lý |
| --- | --- | --- | --- | --- | --- |
| `acceptance-finai/recovered/transcript/test-results/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript/test-results/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/transcript/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/transcript.v2/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` | `acceptance-finai/recovered/transcript.v1/test-results/finai-advisor-integration/live/answers-review.md` | 69.2% | 100.0% | 4577 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/notes.md` | `acceptance-finai/recovered/transcript/test-results/finai-final-perf/notes.md` | 64.6% | 99.7% | 1365 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/notes.md` | `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/notes.md` | 64.6% | 99.7% | 1365 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/harness/finai-final-perf/notes.md` | `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/notes.md` | 64.6% | 99.7% | 1365 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | `docs/FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md` | 22.2% | 38.1% | 2295 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` | `docs/FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md` | 22.2% | 38.1% | 2295 | Giữ provenance; so phần chồng lặp |
| `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` | `docs/FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md` | 22.2% | 38.1% | 2295 | Giữ provenance; so phần chồng lặp |

</details>

Tài liệu trên có thể chứa đường dẫn tuyệt đối, anchor và URL ngoài repo. Cột link thiếu chỉ quét liên kết tương đối dạng inline ở ngoài code fence; không thay phép kiểm Markdown đầy đủ. Không đổi nội dung hoặc đường dẫn evidence trong phase này.

## 8. Thứ tự xử lý sau khi PO chấp thuận

1. **Khóa snapshot Phase 4** và xác nhận danh sách file cần audit lại, hợp nhất provenance của harness, dependency graph và artifact release. Chốt cả config máy đích khi được phép. Tách các file staged trước đó khỏi phạm vi cleanup.
2. **FinAI analytics facade trước.** Tách AN-01, AN-02 và AN-03 theo từng commit để giảm rủi ro. Cố định benchmark baseline, giữ engine, default, API client, scope và dependency đang hoạt động. Đọc lại consumers trước khi cắt AN-04.
3. **Backend và UI ít rủi ro.** Xử lý import đơn lẻ trước. Chốt schema/DI cho J-02, rồi xác minh import và route đối với từng thành phần W-01/W-02. Mỗi nhóm có fixture và hồi quy của module mình. Không tháo Spring legacy đồng loạt với Python legacy và client.
4. **Hợp nhất logic dùng chung.** Group/chat và DTO/lỗi FinAI là hai nhóm riêng. Giữ rollout nhỏ, kiểm parity trước và sau, gồm actor scopes, idempotency, timeout, OCR/media và công bố dữ liệu.
5. **Retire legacy và dependency theo vòng đời.** Xác nhận access log/phiên bản app được PO phê duyệt, có thời gian deprecation. Hồi quy flag, alias, gateway, tool READ/WRITE, Voice, scheduler và admin trên môi trường cô lập. Nếu cần chạy Docker ở đợt sau, theo AGENTS.md và dọn riêng tài nguyên lần chạy được xác minh.
6. **Chuẩn hóa tài liệu.** Cập nhật mục lục, gắn nhãn historical và kiểm tra link. Giữ báo cáo nghiệm thu, backup, migration, checksum, seed và tài liệu rollback.

## 9. Phase 4 song song và kiểm tra lại

Mốc đầu **2026-12-18 17:28:08 UTC**, mốc chốt **2026-12-18 17:37:57 UTC**. Tập so sánh có **1721** đường dẫn lúc đầu, **1751** lúc chốt. Mã runtime và file nhỏ trong phạm vi dùng SHA-256 rút gọn. Đối với evidence, artifact, vùng không đọc nội dung hoặc file lớn, dùng size/mtime. Metadata đổi có thể phản ánh lần ghi lại cùng nội dung. Không ghi payload, prompt, trace hoặc dữ liệu nghiệm thu vào báo cáo.

Ghi nhận **43 đường dẫn** thay đổi trong vùng Phase 4. Không thấy source runtime đổi dấu vân tay giữa hai mốc theo phạm vi đã chụp. Diff này ghi nhận biến động, không suy ra ai đã sửa.

| Đường dẫn | Biến động |
| --- | --- |
| `acceptance-finai/PROVENANCE.json` | Đổi dấu vân tay |
| `acceptance-finai/RECOVERY.md` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/adv/cases-p4-run2.json` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/adv/cases-p4.json` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/collect.py` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/current-case` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/adv/dispatch-cap` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/dispatch-count` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/drive_adv.py` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/inputs.sha256` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/live-mode` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/live-trace.jsonl` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/adv/probe_adv.py` | Đổi dấu vân tay |
| `acceptance-finai/evidence/p4-live/adv/system-a177e0adb247.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/adv/system-d42934041afd.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/live-run2.err` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/live-run2.jsonl` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/STOPPED-attempts1.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/current-case` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/drive.done` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/inputs.sha256` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/live-p4.err` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/live-p4.jsonl` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/live-trace.jsonl` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/seed-analysis-edge.py.out` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/seed-analysis-edge2.py.out` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/seed-large.py.out` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/stats-live.csv` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/stop` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/system-1ccd23d992b0.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/system-a177e0adb247.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run1-attempts1/system-d42934041afd.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run2-seed-analysis-edge.py.out` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run2-seed-analysis-edge2.py.out` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/run2-seed-large.py.out` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/runtime-from-harness/finai-defect-repair/clone/resources-created.txt` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/runtime-from-harness/finai-defect-repair/clone/seed-analysis-edge.log.json` | Mới trong tập |
| `acceptance-finai/evidence/p4-live/stats-run2.csv` | Mới trong tập |
| `acceptance-finai/harness/finai-defect-repair/clone/resources-created.txt` | Đổi dấu vân tay |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-analysis-edge.log.json` | Đổi dấu vân tay |
| `acceptance-finai/harness/finai-final/live/findef.advisor.yml` | Đổi dấu vân tay |
| `acceptance-finai/live-p4/cases-p4-run2.json` | Mới trong tập |
| `acceptance-finai/live-p4/run-live.sh` | Đổi dấu vân tay |

Các phát hiện WIP liên quan **action_agent**, conversation/policy/evidence, publication, advisor/analysis core, Java FinAI/Voice/analytics, Web/Mobile assistant và bộ test tương ứng phải được đối chiếu lại. Với file đổi nội dung sau khi lấy đồ thị, dùng đúng snapshot chốt để làm sạch phạm vi candidate. Báo cáo này chỉ ghi nhận trạng thái đến mốc chốt tĩnh.

## Phụ lục — Snapshot, lớp bắt buộc giữ và xác minh lại

Tập bắt buộc giữ định lượng được là **21 file / 5.685 LOC vật lý** cho phần xác thực, quyền, Voice bridge, FinAI tool/evidence/publication đã chọn, và **88 migration / 4.002 LOC SQL**. Đây là cận dưới ở mức file và vai trò, chưa phải cam kết giữ nguyên từng dòng. Retention, admin authorization, OCR, luồng tài chính, đa nền tảng, lịch sử QA/rollback và toàn bộ consumer còn dùng cũng cần được giữ theo đồ thị. Git index tại lần đọc kết thúc vẫn có **1.459** đường dẫn dưới pfm-ai-service/venv.

<details>
<summary>Danh mục runtime trong tập bảo toàn tối thiểu</summary>

- `backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java`
- `backend/src/main/java/com/finance/finance/common/exception/GlobalExceptionHandler.java`
- `backend/src/main/java/com/finance/finance/common/security/JwtAuthenticationFilter.java`
- `backend/src/main/java/com/finance/finance/common/security/JwtTokenProvider.java`
- `backend/src/main/java/com/finance/finance/common/security/PasswordPolicy.java`
- `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadReceiptService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadResourceRefs.java`
- `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java`
- `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java`
- `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java`
- `pfm-ai-service/finai_claims.py`
- `pfm-ai-service/finai_evidence.py`
- `pfm-ai-service/finai_intent_policy.py`
- `pfm-ai-service/finai_publication.py`
- `pfm-ai-service/finai_read_safety.py`
- `pfm-ai-service/voice_session_auth.py`
- `pfm-ai-service/voice_ws.py`

</details>

Cổng rà soát lại áp dụng cho **280** file cấu hình/source/test liên quan đã khác HEAD hoặc chưa được track. Đường dẫn dưới đây là danh sách người duyệt cần đối chiếu với Phase 4, bên cạnh bảng thay đổi quan sát được trong thời gian audit. Nhãn “Untracked” dựa vào Git, chưa suy ra file mới hay cũ về nghiệp vụ.

<details>
<summary>Danh sách file source/test/cấu hình đang khác HEAD hoặc untracked</summary>

| Đường dẫn | Trạng thái | Nhóm kỹ thuật |
| --- | --- | --- |
| `backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/common/exception/GlobalExceptionHandler.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/common/repository/IdempotencyKeyRepository.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/common/security/JwtAuthenticationFilter.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/account/repository/AccountRepository.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingScheduling.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/FinancialAnalysisDataService.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/FinancialSnapshotService.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/budget/dto/request/CreateBudgetRequest.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/budget/dto/response/BudgetListResponse.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/budget/repository/BudgetRepository.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/debt/dto/response/SummaryResponse.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/debt/entity/Debt.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/debt/repository/DebtRepository.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/client/FinAiIntentContext.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/dto/FinAiPublicError.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadReceiptService.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadResourceRefs.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiVoiceDecision.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiReadEvidence.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/group/dto/response/ChildWalletResponse.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/group/repository/ChildWalletRepository.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletAccess.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/transaction/dto/response/TransactionListResponse.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/transaction/dto/response/TransactionSummaryResponse.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/transaction/repository/TransactionRepository.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | Diff HEAD | runtime |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java` | Untracked | runtime |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java` | Untracked | runtime |
| `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql` | Untracked | sql |
| `backend/src/main/resources/db/migration/V88__daily_financial_briefing_content.sql` | Untracked | sql |
| `backend/src/test/java/com/finance/finance/FinAiWriteAcceptance.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/account/service/AccountServiceNextPaymentDueTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/analytics/FinancialSnapshotServiceTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/budget/service/BudgetServiceTest.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/debt/entity/DebtEffectiveStatusTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/debt/service/DebtServiceStatusFilterTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/client/FinAiAgentClientTest.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/finai/client/FinAiIntentContextTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/dto/FinAiPublicErrorTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/security/FinAiP1CapabilityTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/security/FinAiReadReceiptServiceTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/service/FinAiActionServiceTest.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/finai/service/FinAiDraftChoiceTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/service/FinAiVoiceDecisionTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiP0CatalogTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiReadEvidenceRepairTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiToolExecutorTest.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/goal/service/GoalServiceCreationAndProgressTest.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/group/service/ChildManagementPolicyTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/group/service/ChildManagementServiceAuthorizationTest.java` | Diff HEAD | test |
| `backend/src/test/java/com/finance/finance/modules/group/service/ChildWalletAccessTest.java` | Untracked | test |
| `backend/src/test/java/com/finance/finance/modules/group/service/ChildWalletServiceVisibilityTest.java` | Untracked | test |
| `backend/src/test/resources/check-financial-briefing-postgres.py` | Untracked | test |
| `backend/src/test/resources/financial-briefing-oracle.sql` | Untracked | sql |
| `docker-compose.demo.local.yml` | Diff HEAD | other |
| `docker-compose.prod.yml` | Diff HEAD | other |
| `docker-compose.voice.local.yml` | Untracked | other |
| `docker-compose.yml` | Diff HEAD | other |
| `frontend-app/src/modules/accounts/screen/AccountsScreen.tsx` | Diff HEAD | runtime |
| `frontend-app/src/modules/ai-assistant/api/aiHttpError.ts` | Diff HEAD | runtime |
| `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts` | Diff HEAD | runtime |
| `frontend-app/src/modules/ai-assistant/components/FinAiActionCard.tsx` | Diff HEAD | runtime |
| `frontend-app/src/modules/ai-assistant/screen/AiAssistantScreen.tsx` | Diff HEAD | runtime |
| `frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx` | Untracked | runtime |
| `frontend-app/src/modules/ai-assistant/voice/voiceTransport.ts` | Untracked | runtime |
| `frontend-app/src/modules/budget/api/budgetApi.ts` | Diff HEAD | runtime |
| `frontend-app/src/modules/group/api/groupApi.ts` | Diff HEAD | runtime |
| `frontend-app/src/modules/group/components/kid-wallet/ChildWalletDetailModal.tsx` | Diff HEAD | runtime |
| `frontend-app/src/modules/group/components/kid-wallet/KidWalletTab.tsx` | Diff HEAD | runtime |
| `frontend-app/src/modules/notifications/screen/DailyBriefing.tsx` | Untracked | runtime |
| `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx` | Diff HEAD | runtime |
| `frontend-web/src/App.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/account-management/screen/AccountManagementScreen.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/ai-assistant/api/aiHttpError.ts` | Diff HEAD | runtime |
| `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts` | Diff HEAD | runtime |
| `frontend-web/src/modules/ai-assistant/components/FinAiActionCard.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.css` | Diff HEAD | runtime |
| `frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/ai-assistant/voice/finaiVoice.css` | Untracked | runtime |
| `frontend-web/src/modules/ai-assistant/voice/voiceCapture.worklet.js` | Untracked | runtime |
| `frontend-web/src/modules/ai-assistant/voice/voiceTransport.ts` | Untracked | runtime |
| `frontend-web/src/modules/ai-assistant/voice/webVoice.tsx` | Untracked | runtime |
| `frontend-web/src/modules/budget-management/screen/BudgetManagementScreen.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/dashboard/screen/DashboardScreen.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/financial-briefing/DailyBriefing.css` | Untracked | runtime |
| `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx` | Untracked | runtime |
| `frontend-web/src/modules/group/api/groupApi.ts` | Diff HEAD | runtime |
| `frontend-web/src/modules/group/components/fund/GroupOverviewHeaderAndPeriod.tsx` | Diff HEAD | runtime |
| `frontend-web/src/modules/group/screen/GroupManagementScreen.tsx` | Diff HEAD | runtime |
| `nginx/nginx.conf` | Diff HEAD | other |
| `nginx/voice-demo-local.conf` | Untracked | other |
| `pfm-ai-service/Dockerfile` | Diff HEAD | other |
| `pfm-ai-service/action_agent.py` | Diff HEAD | runtime |
| `pfm-ai-service/action_dialog.py` | Diff HEAD | runtime |
| `pfm-ai-service/ai_gateway.py` | Diff HEAD | runtime |
| `pfm-ai-service/anomaly_engine.py` | Diff HEAD | runtime |
| `pfm-ai-service/behavior_engine.py` | Diff HEAD | runtime |
| `pfm-ai-service/chat_guard.py` | Diff HEAD | runtime |
| `pfm-ai-service/daily_briefing.py` | Untracked | runtime |
| `pfm-ai-service/finai_advice.py` | Untracked | runtime |
| `pfm-ai-service/finai_advisor.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/__init__.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/budget.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/forecast.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/foundation.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/health.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/model.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/risk.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/robust.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/scenario.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/select.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/spending.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/strategy.py` | Untracked | runtime |
| `pfm-ai-service/finai_analysis/verify.py` | Untracked | script |
| `pfm-ai-service/finai_claims.py` | Untracked | runtime |
| `pfm-ai-service/finai_conversation.py` | Untracked | runtime |
| `pfm-ai-service/finai_evidence.py` | Untracked | runtime |
| `pfm-ai-service/finai_general_templates.py` | Untracked | runtime |
| `pfm-ai-service/finai_intent_context.py` | Untracked | runtime |
| `pfm-ai-service/finai_intent_policy.py` | Untracked | runtime |
| `pfm-ai-service/finai_p0_trace.py` | Untracked | runtime |
| `pfm-ai-service/finai_planning.py` | Untracked | runtime |
| `pfm-ai-service/finai_publication.py` | Untracked | runtime |
| `pfm-ai-service/finai_read_safety.py` | Untracked | runtime |
| `pfm-ai-service/finai_recipes.py` | Untracked | runtime |
| `pfm-ai-service/finai_typed_reply.py` | Untracked | runtime |
| `pfm-ai-service/gateway_ops.py` | Diff HEAD | runtime |
| `pfm-ai-service/gemini_models.py` | Diff HEAD | runtime |
| `pfm-ai-service/guard_contrast_cases.py` | Untracked | test |
| `pfm-ai-service/main.py` | Diff HEAD | runtime |
| `pfm-ai-service/models/silero-LICENSE` | Untracked | other |
| `pfm-ai-service/models/silero-v6.2.2.onnx` | Untracked | other |
| `pfm-ai-service/models/silero-v6.2.2.sha256` | Untracked | other |
| `pfm-ai-service/requirements-voice.txt` | Untracked | other |
| `pfm-ai-service/requirements.txt` | Diff HEAD | other |
| `pfm-ai-service/test_action_agent.py` | Diff HEAD | test |
| `pfm-ai-service/test_ai_analytics.py` | Diff HEAD | test |
| `pfm-ai-service/test_ai_gateway.py` | Diff HEAD | test |
| `pfm-ai-service/test_daily_briefing.py` | Untracked | test |
| `pfm-ai-service/test_finai_26_tools.py` | Untracked | test |
| `pfm-ai-service/test_finai_advisor_integration.py` | Untracked | test |
| `pfm-ai-service/test_finai_advisor_planning.py` | Untracked | test |
| `pfm-ai-service/test_finai_analysis_core.py` | Untracked | test |
| `pfm-ai-service/test_finai_answer_quality.py` | Untracked | test |
| `pfm-ai-service/test_finai_connection.py` | Diff HEAD | test |
| `pfm-ai-service/test_finai_defect_repair.py` | Untracked | test |
| `pfm-ai-service/test_finai_final_acceptance.py` | Untracked | test |
| `pfm-ai-service/test_finai_final_perf.py` | Untracked | test |
| `pfm-ai-service/test_finai_guard_subject.py` | Untracked | test |
| `pfm-ai-service/test_finai_intent_policy.py` | Untracked | test |
| `pfm-ai-service/test_finai_p0_trace.py` | Untracked | test |
| `pfm-ai-service/test_finai_phase6.py` | Untracked | test |
| `pfm-ai-service/test_finai_phase61.py` | Untracked | test |
| `pfm-ai-service/test_finai_security_conversation.py` | Untracked | test |
| `pfm-ai-service/test_finai_security_repair.py` | Untracked | test |
| `pfm-ai-service/test_finai_write_gate.py` | Untracked | test |
| `pfm-ai-service/voice_admission.py` | Untracked | runtime |
| `pfm-ai-service/voice_chat.py` | Untracked | runtime |
| `pfm-ai-service/voice_normalization.py` | Untracked | runtime |
| `pfm-ai-service/voice_session_auth.py` | Untracked | runtime |
| `pfm-ai-service/voice_settings.py` | Untracked | runtime |
| `pfm-ai-service/voice_speechify.py` | Untracked | runtime |
| `pfm-ai-service/voice_stt.py` | Untracked | runtime |
| `pfm-ai-service/voice_vad.py` | Untracked | runtime |
| `pfm-ai-service/voice_ws.py` | Untracked | runtime |
| `pfm-ai-service/write_contrast_cases.py` | Untracked | test |
| `tests/finai-acceptance/chat_gemini_holdout.json` | Untracked | other |
| `tests/finai-acceptance/chat_quality_acceptance_holdout.json` | Untracked | other |
| `tests/finai-acceptance/chat_quality_holdout.json` | Untracked | other |
| `tests/finai-acceptance/chat_quality_release_holdout.json` | Untracked | other |
| `tests/finai-acceptance/gemini_native_benchmark.py` | Untracked | test |
| `tests/finai-acceptance/gemini_verbatim_acceptance.py` | Untracked | test |
| `tests/finai-acceptance/goal_dialog_clone.py` | Untracked | test |
| `tests/finai-acceptance/ledger.py` | Untracked | test |
| `tests/finai-acceptance/legacy_conversation_verifier.py` | Untracked | test |
| `tests/finai-acceptance/live_entry.py` | Untracked | test |
| `tests/finai-acceptance/live_replay.py` | Untracked | test |
| `tests/finai-acceptance/monthly_budget_clone.py` | Untracked | test |
| `tests/finai-acceptance/read_oracles.py` | Untracked | test |
| `tests/finai-acceptance/replay.py` | Untracked | test |
| `tests/finai-acceptance/replay_typed_batch1.py` | Untracked | test |
| `tests/finai-acceptance/snapshot.py` | Untracked | test |
| `tests/finai-acceptance/test_business_semantics_repair.py` | Untracked | test |
| `tests/finai-acceptance/test_chat_boundary_context.py` | Untracked | test |
| `tests/finai-acceptance/test_chat_quality.py` | Untracked | test |
| `tests/finai-acceptance/test_domain_regression.py` | Untracked | test |
| `tests/finai-acceptance/test_final_oracle_regression.py` | Untracked | test |
| `tests/finai-acceptance/test_gemini_conversation.py` | Untracked | test |
| `tests/finai-acceptance/test_goal_deadline_dialog.py` | Untracked | test |
| `tests/finai-acceptance/test_read_batch_followup.py` | Untracked | test |
| `tests/finai-acceptance/test_typed_batch1_followup.py` | Untracked | test |
| `tests/finai-acceptance/test_typed_presentation.py` | Untracked | test |
| `tests/finai-acceptance/test_typed_publication.py` | Untracked | test |
| `tests/finai-acceptance/test_web_read_conversation.cjs` | Untracked | test |
| `tests/finai-acceptance/test_write_resume.py` | Untracked | test |
| `tests/finai-acceptance/verbatim_fixture.py` | Untracked | test |
| `tests/finai-acceptance/web_read_conversation.cjs` | Untracked | test |
| `tests/finai-connection.spec.ts` | Diff HEAD | test |
| `tests/finai-error-contract.spec.ts` | Diff HEAD | test |
| `tests/finai-p0/check.py` | Untracked | test |
| `tests/finai-p0/clone_provider_stub.py` | Untracked | test |
| `tests/finai-p0/clone_smoke.py` | Untracked | test |
| `tests/finai-p0/python-public-catalog.json` | Untracked | other |
| `tests/finai-p0/spring-catalog.json` | Untracked | other |
| `tests/finai-p0/test_p01_tool_defaults.py` | Untracked | test |
| `tests/finai-p1/clone_aggregate_access.py` | Untracked | test |
| `tests/finai-p1/clone_budget_preview.py` | Untracked | test |
| `tests/finai-p1/clone_deposit.py` | Untracked | test |
| `tests/finai-p1/clone_evidence_registry.py` | Untracked | test |
| `tests/finai-p1/clone_expiry.py` | Untracked | test |
| `tests/finai-p1/clone_final_gate.py` | Untracked | test |
| `tests/finai-p1/clone_ownership.py` | Untracked | test |
| `tests/finai-p1/clone_p2_context.py` | Untracked | test |
| `tests/finai-p1/clone_p2_live.py` | Untracked | test |
| `tests/finai-p1/clone_p3_paired.py` | Untracked | test |
| `tests/finai-p1/clone_p4_paired.py` | Untracked | test |
| `tests/finai-p1/clone_preview_access.py` | Untracked | test |
| `tests/finai-p1/clone_publication_gate.py` | Untracked | test |
| `tests/finai-p1/clone_read_catalog.py` | Untracked | test |
| `tests/finai-p1/clone_read_live.py` | Untracked | test |
| `tests/finai-p1/clone_read_semantics.py` | Untracked | test |
| `tests/finai-p1/clone_report_compatibility.py` | Untracked | test |
| `tests/finai-p1/clone_rollback_gate.py` | Untracked | test |
| `tests/finai-p1/clone_write_catalog.py` | Untracked | test |
| `tests/finai-p1/test_goal_freeze.py` | Untracked | test |
| `tests/finai-p1/test_p2_intent_context.py` | Untracked | test |
| `tests/finai-p1/test_p3_recipes.py` | Untracked | test |
| `tests/finai-p1/test_p4_planning.py` | Untracked | test |
| `tests/finai-p1/test_safety.py` | Untracked | test |
| `tests/finai-p1/test_unified_safety.py` | Untracked | test |
| `tests/finai-p1/test_write_closure.py` | Untracked | test |
| `tests/finai-security/reads12.json` | Untracked | other |
| `tests/finai-voice/smoke_voice.py` | Untracked | test |
| `tests/finai-voice/speechify_probe.py` | Untracked | test |
| `tests/finai-voice/test_speechify_adapter.py` | Untracked | test |
| `tests/finai-voice/test_speechify_probe.py` | Untracked | test |
| `tests/finai-voice/test_voice_chat_isolation.py` | Untracked | test |
| `tests/finai-voice/test_voice_phase1.py` | Untracked | test |
| `tests/finai-voice/test_voice_phase2.py` | Untracked | test |
| `tests/finai-voice/test_voice_phase3.py` | Untracked | test |
| `tests/finai-voice/test_voice_streaming.py` | Untracked | test |
| `tests/finai-voice/voice_decision_clone.py` | Untracked | test |
| `tests/finai-voice/voice_phase2_acceptance_app.py` | Untracked | test |
| `tests/finai-voice/voice_phase2_fixture_vi.txt` | Untracked | other |
| `tests/finai-voice/voice_phase2_load.py` | Untracked | test |
| `tests/finai-voice/voice_phase3_acceptance_app.py` | Untracked | test |
| `tests/finai-voice/voice_phase3_clone.py` | Untracked | test |
| `tests/finai-voice/voice_phase3_load.py` | Untracked | test |
| `tests/finai-voice/voice_phase3_rollback.py` | Untracked | test |
| `tests/finai-voice/voice_phase4_acceptance_app.py` | Untracked | test |
| `tests/finai-voice/voice_phase4_client.test.mjs` | Untracked | test |
| `tests/finai-voice/voice_phase4_matrix.py` | Untracked | test |
| `tests/finai-voice/voice_phase4_protocol.py` | Untracked | test |
| `tests/finai-voice/voice_phase4_web.mjs` | Untracked | test |
| `tests/finai-voice/voice_speechify_browser.mjs` | Untracked | test |
| `tests/finai-voice/voice_timeline_browser.mjs` | Untracked | test |
| `tests/finai-voice/voice_timeline_fixture.py` | Untracked | test |
| `tests/finai-voice/voice_timeline_report.py` | Untracked | test |

</details>

**Điều kiện trước cleanup.** Xác nhận HEAD và workspace của Phase 4 đã chốt, đối chiếu dấu vân tay các điểm vào/tool/profile, dùng config deployment đã được phép kiểm tra và replay trên clone có fixture. Với legacy API, thu thập traffic/consumer ngoài có phê duyệt. Với thư viện, chạy dependency resolution trong môi trường cô lập trước khi gỡ. Với migrate docs, kiểm tra điều hướng, provenance và link rollback.

**Kết thúc Phase 2. Chờ PO phê duyệt trước khi thay đổi source hoặc tài nguyên.**
