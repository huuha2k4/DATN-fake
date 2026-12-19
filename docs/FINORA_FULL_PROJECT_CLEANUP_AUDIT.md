# Finora — Kiểm kê repository trước cleanup

**Phase 1 · Kiểm toán tĩnh · Chờ PO phê duyệt**

Đề xuất ưu tiên cho đợt cleanup đầu là tách môi trường Python đang được Git theo dõi khỏi mã ứng dụng, sau khi xác nhận tái tạo môi trường và gói rollback. Rà soát tĩnh xác nhận bốn dòng import dư, tương đương 173 byte, chưa có cơ sở để bỏ nguyên một file ứng dụng. Các ứng viên cắt mã, API và dependency còn lại cần bằng chứng bổ sung. Khu vực nghiệm thu đã phục hồi, snapshot, backup, dữ liệu OCR và toàn bộ lịch sử Flyway cần được bảo toàn.

## 1. Phạm vi và đường cơ sở

Repository tại **D:/DATN**, nhánh **main**, HEAD **85128435d3c1186fb95ed5e2c59b184d25b72282** lúc bắt đầu. Git báo trước origin/main 143 commit. Working tree đã có thay đổi staged, unstaged và untracked. Các phần FinAI đang thay đổi được theo dõi tại mục 17. Annotation, import, đường dẫn client, cấu hình build và migration được đọc tĩnh. Các sơ đồ dưới đây phản ánh đường đi đăng ký trong source và Compose. Bản đang phục vụ ở 1116, traffic khách hàng và catalog PostgreSQL đang chạy nằm ngoài bằng chứng của đợt này.

Phạm vi gồm Spring Boot, FinAI, OCR, React Web, React Native, SQL/Flyway, dữ liệu demo, tài liệu, test và hạ tầng. Quá trình audit chỉ ghi báo cáo này. Lệnh test/build, Docker, HTTP tới 1116, database và các thao tác thay đổi Git đều nằm ngoài phạm vi. Các file cấu hình cục bộ, log, bản sao dữ liệu và evidence được thống kê theo đường dẫn/kích thước, tránh sao chép nội dung nhạy cảm vào báo cáo.

## 2. Thống kê từng module

File hiện có từ Git index và hai danh sách untracked/ignored. Số file tính theo từng đường dẫn trên đĩa, riêng metadata nội bộ của .git nằm ngoài phép đếm. LOC là dòng vật lý của phần mở rộng code, gồm SQL và test, kể cả comment và dòng trắng. Số test gồm source và fixture theo cấu trúc/tên test. Bản phục hồi, thư viện, model/dataset, uploads và artifact có số riêng. Dung lượng dùng byte file logic, chưa trừ hardlink. Báo cáo tự loại khỏi thống kê.

| Module | Tổng | Git | Chưa track | Ignored | File code | LOC | Code | MD | File test | Test LOC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (root) | 15 | 12 | 1 | 2 | 0 | 0 | 0.00 MiB | 4 | 0 | 0 |
| .agents | 71 | 2 | 0 | 69 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| .codex | 1 | 1 | 0 | 0 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| .finora-demo-local | 169 | 0 | 0 | 169 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| .impeccable | 8 | 3 | 0 | 5 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| .playwright-mcp | 263 | 0 | 0 | 263 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| .pytest_cache | 5 | 0 | 0 | 5 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| .vscode | 1 | 0 | 0 | 1 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| acceptance-finai | 1.055 | 0 | 435 | 620 | 143 | 10.351 | 0.54 MiB | 14 | 19 | 2.493 |
| ai | 1.242 | 1.224 | 0 | 18 | 31 | 5.985 | 0.22 MiB | 2 | 3 | 583 |
| backend | 43.026 | 724 | 35 | 42.267 | 703 | 70.454 | 3.15 MiB | 34 | 74 | 11.232 |
| backups | 8 | 0 | 8 | 0 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| database | 16 | 16 | 0 | 0 | 7 | 1.388 | 0.08 MiB | 0 | 0 | 0 |
| docs | 158 | 62 | 96 | 0 | 0 | 0 | 0.00 MiB | 151 | 0 | 0 |
| frontend-app | 38.895 | 307 | 3 | 38.585 | 173 | 95.115 | 3.29 MiB | 2 | 0 | 0 |
| frontend-web | 28.683 | 262 | 6 | 28.415 | 185 | 80.143 | 3.10 MiB | 1 | 0 | 0 |
| nginx | 4 | 3 | 1 | 0 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| node_modules | 194 | 0 | 0 | 194 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| pfm-ai-service | 29.928 | 1.504 | 60 | 28.364 | 95 | 34.175 | 1.85 MiB | 0 | 27 | 6.701 |
| test-results | 1 | 0 | 0 | 1 | 0 | 0 | 0.00 MiB | 0 | 0 | 0 |
| tests | 131 | 6 | 90 | 35 | 88 | 12.750 | 0.64 MiB | 0 | 96 | 12.750 |
| Tổng | 143.874 | 4.126 | 735 | 139.013 | 1.425 | 310.361 | 12.88 MiB | 208 | 219 | 33.759 |

<details>
<summary>Thành phần ngoài source theo module</summary>

| Module | Vendor | Artifact/cache | Evidence/backup/uploads | Data/model | Cấu hình/công cụ cục bộ |
| --- | --- | --- | --- | --- | --- |
| (root) | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 1 / 0.01 MiB |
| .agents | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 71 / 2.24 MiB |
| .codex | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 1 / 0.00 MiB |
| .finora-demo-local | 0 / 0.00 MiB | 0 / 0.00 MiB | 169 / 106.79 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| .impeccable | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 8 / 1.48 MiB |
| .playwright-mcp | 0 / 0.00 MiB | 263 / 0.22 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| .pytest_cache | 0 / 0.00 MiB | 5 / 0.02 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| .vscode | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 1 / 0.00 MiB |
| acceptance-finai | 0 / 0.00 MiB | 8 / 78.91 MiB | 823 / 85.32 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| ai | 0 / 0.00 MiB | 18 / 0.11 MiB | 0 / 0.00 MiB | 8 / 2.57 MiB | 0 / 0.00 MiB |
| backend | 28.263 / 273.00 MiB | 14.002 / 3,387.46 MiB | 6 / 3.41 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| backups | 0 / 0.00 MiB | 0 / 0.00 MiB | 8 / 2.06 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| frontend-app | 38.580 / 491.69 MiB | 3 / 0.87 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| frontend-web | 28.263 / 273.00 MiB | 152 / 10.54 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| node_modules | 194 / 18.19 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| pfm-ai-service | 29.712 / 734.46 MiB | 111 / 2.11 MiB | 0 / 0.00 MiB | 3 / 2.22 MiB | 0 / 0.00 MiB |
| test-results | 0 / 0.00 MiB | 1 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |
| tests | 0 / 0.00 MiB | 35 / 0.50 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB | 0 / 0.00 MiB |

</details>

Dependency trực tiếp lấy từ manifest. Backend Maven có 25 khai báo dependency cấp dự án, bao gồm test và runtime. Web có **11 runtime + 15 dev**. Mobile có **23 runtime + 2 dev**. OCR có **15** dòng requirement. FinAI có **19 cơ sở + 2 Voice**. Root có **1 dev** là Playwright. Lockfile, plugin Maven, dependency bắc cầu, image base và model binary được tính trong phần hạ tầng tương ứng.

### Spring Boot

Kiểm kê tĩnh ghi nhận **30 @RestController**, **291** annotation HTTP theo verb, **57 @Service**, **43 @Repository**, **53 @Entity**, **9 @Configuration**, **324 @Query**, **24 @Scheduled** và **1 @EventListener**. Annotation mảng/alias có thể sinh nhiều URL. Controller dùng hằng chuỗi và đăng ký động cần đọc cùng cấu hình. Phụ lục API liệt kê mapping theo file/dòng. Các nhóm Java và các điểm vào có vòng đời Spring cũng được liệt kê ở phụ lục.

Controller, service, JPA repository và DTO được lần theo theo nghiệp vụ. Tìm theo tên class chỉ tạo ứng viên. Kiểm tra binding Jackson/Lombok, Spring DI và component scan, proxy repository, native query, AOP idempotency, property condition, startup hook, scheduler và event trước khi đề xuất bỏ ký hiệu. SecurityConfig, JwtAuthenticationFilter và GlobalExceptionHandler nằm trên đường xác thực hoặc trả lỗi, đồng thời có sửa sẵn trong cây làm việc.

### Web và Mobile

Web dùng BrowserRouter, AppScreen và lazy import ở **frontend-web/src/modules/app/screen/AppScreen.tsx:16–50**. Mobile khởi động qua **frontend-app/index.ts:8** và điều phối tab/screen từ **frontend-app/App.tsx:9–37**. Voice Mobile có lazy import ở **frontend-app/src/modules/ai-assistant/screen/AiAssistantScreen.tsx:35**. Ưu tiên đi từ route/tab và account role đến client API rồi mới kiểm tra hook, state, CSS, asset. Giữ asset được Expo config/bundler nạp, PDF font và ảnh OCR cần cho dữ liệu hoặc demo. CSS selector tạo động, deep link, native autolink và asset tham chiếu trong nội dung cần kiểm chứng bổ sung.

## 3. Kiến trúc và luồng runtime từ source

~~~mermaid
flowchart LR
  Web[React Web] --> Spring[Spring Boot]
  Mobile[React Native] --> Spring
  Spring --> PG[(PostgreSQL)]
  Spring --> Redis[(Redis)]
  Spring -->|Agent chat| FinAI[FastAPI FinAI]
  FinAI -->|READ có scope| Spring
  FinAI --> Gemini[Gemini Gateway]
  FinAI -->|Analytics| PG
  Spring -->|OCR và phân loại| OCR[FastAPI OCR]
  Web -->|Voice ticket rồi WebSocket| Voice[FastAPI Voice]
  Mobile -->|Voice ticket rồi WebSocket| Voice
  Voice -->|Bind và submit| Spring
  Voice -->|STT và TTS| Speech[Speech provider]
~~~

- **Chat và WRITE.** Web gọi FinAI client tại **frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts:199,223–254**. Mobile dựng URL FinAI tại **frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts:128**. **FinAiController.java:31** nhận Chat. **FinAiChatService.java:222–253** xác minh quyền công bố và lưu giao dịch hội thoại theo transaction. **FinAiAgentClient.java:73** gọi **pfm-ai-service/main.py:866**. Agent phân biệt đường READ, câu hỏi chung, phân tích/advisor và đề xuất WRITE. WRITE đi qua proposal tại backend và API confirm/cancel có chủ đích tại **FinAiController.java:88–96**. Kiểm tra concurrency, idempotency và rollback nghiệp vụ trước mọi hợp nhất.
- **Router, policy, phân tích và publication.** **pfm-ai-service/action_agent.py:26–49,3422,6402** phối hợp guard, intent context/policy, planner, advisor, analysis, hội thoại và READ safety. **finai_analysis/** chứa phép tính theo nghiệp vụ, **finai_advisor.py**, **finai_advice.py** và **finai_conversation.py** xử lý tư vấn, mô phỏng và hội thoại theo nhánh. Model/function calling đi qua gateway, schema và điều phối tool. Publication, claims, evidence và verifier chọn dữ liệu có thể công bố. **FinAiInternalToolController.java:24–43** kiểm tra context/scope/resource và **FinAiFinalAuthorization.java:33–57** kiểm tra receipts và phần nội dung có quyền công bố. Kiểm tra lại mô hình runtime và từng renderer sau Phase 4 trước khi quyết định nhánh nào dư.
- **Voice.** Ticket public ở **VoiceTicketController.java:66**, Spring validate tại dòng 95, FastAPI đăng ký **voice_ws.py:164–165,217,242**. Nginx có cấu hình WS theo môi trường. Pipeline Voice dùng admission, session auth, STT/VAD, chuẩn hóa, bridge bind/submit/status/cancel ở **VoiceChatController.java:71–149** và TTS. **pfm-ai-service/main.py:848** gọi chung action-chat với cờ Voice, nên các khác biệt về streaming, hủy, giới hạn thời gian và quyền nhận kết quả cần giữ khi đối chiếu Chat/Voice.
- **Forecast, anomaly, behavior và Daily Briefing.** **AiAnalyticsController.java:21–78** công bố hai prefix và gọi Java client. **pfm-ai-service/main.py:1207–1330** đăng ký API forecast/anomaly/behavior/recommendations. Lần theo cả lớp tương thích và engine mới trước khi tách. **DailyBriefingController.java:24–70** phục vụ UI, lớp scheduling đăng ký theo property, AI nhận **/api/internal/daily-briefing** tại **main.py:1192**; lưu qua PostgreSQL với V87 và V88 trong working tree. Web gắn briefing tại **frontend-web/src/App.tsx:9**, Mobile tại **frontend-app/App.tsx:29**.
- **OCR.** **OcrController.java:30–95** có upload, history, tạo giao dịch và xóa receipt. **OcrService.java:345–407** chuyển dữ liệu hóa đơn sang giao dịch theo service nghiệp vụ. **ai/ocr-service/app/main.py:98,152,282,294,324–367** đăng ký OCR, phân loại và quản lý receipt/model theo route. Pipeline đi qua xử lý ảnh, trích trường, model phân loại và policy lưu ảnh. Web invoice-ocr, Mobile scan-invoice, management/admin và demo seed tạo các đường sử dụng riêng. Receipt media authorization gắn thêm với giao dịch và ví trẻ.
- **Legacy Python.** **pfm-ai-service/main.py:14,764,1054–1106** import agent cũ, serve UI nhúng và các route session/chat. **agent.py:4–9** dùng LangGraph và ALL_TOOLS; đường này cần audit theo profile/traffic. Gateway admin có router riêng ở **main.py:117** và **gateway_admin.py:117–314**, có khách hàng admin và vận hành.

Tham chiếu Java ngắn dùng thư mục **backend/src/main/java/com/finance/finance/**. Đường dẫn đầy đủ, mapping và vị trí tĩnh kèm trong phụ lục.

## 4–6. Sổ phát hiện A–E

A là dư đã có bằng chứng, B là ứng viên cần hồi quy, C là logic trùng có thể hợp nhất, D cần giữ, E cần thêm dữ liệu. Mỗi mục ghi phần phụ thuộc và điều kiện thử trước khi xử lý.

| Mã · Nhóm · Module | Thành phần, bằng chứng và người gọi | Chắc chắn · Rủi ro | Xử lý sau phê duyệt · Xác minh |
|---|---|---|---|
| PY-01 · A · FinAI/Git | **pfm-ai-service/venv/** có khoảng 1.459 file trong index, gồm site-packages và launcher. Runtime khai báo cài gói qua **pfm-ai-service/Dockerfile** và requirements. Đây là thư viện/môi trường tái tạo được, có số liệu riêng phía dưới. | Cao cho việc bỏ khỏi phân phối source. Rủi ro vừa cho máy offline, script local đang dùng interpreter cũ và rollback. | Chốt môi trường thay thế và đối chiếu runbook trước khi bỏ khỏi Git ở một commit độc lập. Kiểm tra import, image build, gateway, forecast và Voice trong môi trường sạch. |
| PY-02 · A · FinAI/Git | 10 file **pfm-ai-service/__pycache__/** đã hiện staged delete lúc bắt đầu. Tên **cpython-310.pyc** là bytecode tái tạo từ module Python, source vẫn có trong module. | Cao. Rủi ro thấp ở source package, cao hơn nếu một gói rollback cũ chỉ chứa binary. | Giữ nguyên phần staged của phiên khác; xác nhận ignore và build context sau khi tích hợp. Thử import từ clean checkout. |
| BE-01 · B · Backend | **common/enums/OAuthProvider.java:3**, **modules/category/dto/request/SuggestCategoryRequest.java:16**, **modules/category/dto/response/CategorySuggestionResponse.java:16** chỉ có khai báo tên trong lần quét Java/source. DTO có Lombok, validation và DTO lồng nên kiểm tra binding schema, client ngoài và tài liệu API trước khi bỏ. | Vừa–cao cho giả thuyết dư. Rủi ro về wire contract hoặc sử dụng qua reflection. | Đối chiếu DTO đang dùng của CategoryController, Spring mappings và OpenAPI snapshot, chạy test gợi ý danh mục và Google login trước khi tách từng ứng viên. |
| BE-02 · E · Backend | **modules/admin/repository/AuditLogRepository.java:13** chỉ có tên ở khai báo, song Spring Data đăng ký proxy từ interface và các query có thể là đường quản trị. **modules/audit/** cũng có retention và truy vấn audit. | Vừa cho tín hiệu, thấp cho khả năng bỏ. Rủi ro mất chức năng tra cứu và retention. | Rà DI theo kiểu generic, repository registry, admin audit và adapter cũ; chạy filter, retention, export, role và startup test. |
| BE-05 · A · Backend | **modules/account/controller/AccountController.java:14,20** import DateTimeFormat và LocalDate. **modules/admin/dto/request/AdminReplyFeedbackRequest.java:3** import NotBlank. Mỗi ký hiệu chỉ xuất hiện trong dòng import của chính file, kể cả khi tìm annotation. Xóa Java import không đổi mã được thực thi hoặc contract binding. | Cao. Rủi ro thấp nếu source giữ nguyên tới lúc sửa. | Gỡ ba import sau duyệt. Chạy compile và hồi quy controller account/admin. |
| BE-03 · D · Backend | **common/aspect/IdempotencyAspect.java:33**, **common/config/JacksonConfig.java:14**, **common/exception/GlobalExceptionHandler.java:42**, **config/FlywayConfig.java:17** có wiring theo annotation. Job weekly allowance, contribution periods, schedule occurrence, notification, realtime, audit retention và briefing có điểm kích hoạt ngoài HTTP. | Cao. Rủi ro ghi trùng, khác error contract, bỏ job hoặc thay schema. | Giữ annotation, configuration/filter/handler, scheduler và tests. Sau thay đổi lân cận chạy startup, auth, clock, exception mapping, song song và replay. |
| BE-04 · C · Backend/Web/Mobile | Group, child-wallet và giao dịch có mapping/DTO riêng cho quản trị, phụ huynh và trẻ. **GroupController.java:829–911** và **ChildController.java:29** là hai bề mặt; **ChildWalletAccess** đang được sửa. Tách được phần chuyển đổi dữ liệu qua proof so sánh trường và quyền. | Vừa. Rủi ro lẫn vai trò, nhóm hoặc semantics chi tiêu. | Audit lại sau Phase 4. Test owner, member, child, người ngoài, account chung/riêng và truy cập ảnh; chỉ hợp nhất convert thuần khi contract trùng. |
| AI-01 · E · FinAI | **action_agent.py:3422,6402**, **main.py:848,866** và import **finai_conversation** tại **action_agent.py:47** là cây đang tích hợp. Prompt, renderer, nhánh xử lý hội thoại và proposal đều có caller trực tiếp hoặc dispatch theo dữ liệu. | Cao cho reachability ở mức module. Chưa đủ số liệu theo nhánh. Rủi ro mất xử lý tiếng Việt, evidence hoặc read/write gate. | Audit lại trên snapshot Phase 4. Replay từng route, tool call, profile và error path với stubs; sau đó kiểm tra trace của nhánh quyết định. |
| AI-02 · C · Analytics | Cặp **forecaster.py / forecast_engine.py**, **anomaly_detector.py / anomaly_engine.py**, **behavior_profiler.py / behavior_engine.py** có API tương thích, điều phối và triển khai tính toán. Entrypoint cũ còn import tại **main.py:1207,1281,1314**, benchmark import hai thế hệ. | Cao về tồn tại hai đường. Vừa về phạm vi hợp nhất. Rủi ro sai forecast baseline, phân loại anomaly và shape JSON. | Đối chiếu profile, cờ, benchmark, API Web/Mobile và analytics client. Chạy golden fixture cho cold-start, chuỗi thiếu ngày, timezone, lỗi provider và compatibility. |
| PY-03 · A · FinAI analytics | **pfm-ai-service/forecaster.py:3,9** nạp Dict, Any và List hai lần từ typing. Import ở dòng 9 giữ đủ tên, List chỉ xuất hiện ở hai dòng import. Lời gọi forecast vẫn đi qua **main.py:1207** và adapter **forecaster.py:474**. | Cao với import lặp. Rủi ro thấp, kiểm tra thứ tự import trên snapshot chốt. | Gộp một dòng import sau duyệt và giữ các tên export cho tới khi kiểm tra toàn bộ consumer. Thử import module và test forecast. |
| AI-03 · E · FinAI legacy | **main.py:764,1054–1106**, **agent.py:4–9**, **tools.py**, UI nhúng và route session còn đăng ký. **forecast_engine.py:171** giữ alias cho UI cũ. | Cao về đăng ký. Thấp về ngừng sử dụng. Rủi ro mất fallback của môi trường cũ và công cụ hỗ trợ. | Xác minh ingress/Compose, caller ngoài repository và telemetry được PO cho phép. Thử UI nhúng, compatibility và history trước khi đóng route hoặc rút dependency. |
| AI-04 · D · FinAI/Spring | **FinAiInternalToolController.java:24–43**, **FinAiFinalAuthorization.java:33–57**, **FinAiChatService.java:222–253** và các module evidence/verifier ràng buộc READ và publication. **FinAiController.java:88–96** là biên ghi có xác nhận. | Cao. Rủi ro truy cập nhầm tài nguyên hoặc thực thi WRITE sai thời điểm. | Giữ, audit lại sau Phase 4. Chạy test cross-user/group, missing/stale receipt, scope đổi giữa đọc và lưu, voice cancel, confirm/retry và commit idempotent. |
| UI-01 · C · Web/Mobile | Hai **finAiAgentApi.ts**, **aiHttpError.ts** và **FinAiActionCard.tsx** cùng ánh xạ lỗi/DTO/confirm. Tách phần hợp đồng chung khỏi auth/session, HTTP implementation và render theo nền tảng nếu chứng minh parity. | Cao về chức năng song song. Vừa về phạm vi chung. Rủi ro mất thông báo, retry, correlation và token refresh. | So sánh contract và fixture qua Web/Mobile, sau đó chia sẻ type hoặc kiểm tra schema đồng bộ. Kiểm thử 401, 403, 429, timeout, duplicate confirm và refresh event. |
| UI-02 · D · Mobile | **AssetSummaryCard.tsx:5**, **BudgetCard.tsx:7**, **RecentTransactions.tsx:4** import formatter từ **dashboard/api/mockData.ts**; **HomeScreen.tsx:290,347,385** render cả ba. Tên mock dễ khiến xóa cả đường sử dụng thật. | Cao. Rủi ro hỏng dashboard. | Giữ formatter và consumer. Tách fixture ra sau khi theo dõi named exports, thử formatting locale và data dashboard. |
| UI-03 · E · Web/Mobile | **frontend-web/src/modules/app/screen/AppScreen.tsx:16–50**, **frontend-app/App.tsx:9–37**, **AiAssistantScreen.tsx:35** có lazy/tab/conditional wiring. Kiểm tra import gián tiếp, route và Expo config cho screen/style/asset còn nghi ngờ. | Cao về route hiện diện, chưa đủ cho file orphan toàn UI. | Dùng graph build/lint sau phê duyệt, đối chiếu deep link/role/locale và native asset resolution; smoke desktop/mobile, guest/admin/child và Voice. |
| UI-04 · B · Web/Mobile | Tìm định danh và đường dẫn module trong hai frontend, gồm route lazy và Expo entry. **frontend-web/src/modules/budget-goals/screen/BudgetAndGoalsScreen.tsx:43**, **frontend-web/src/modules/child-wallet/screen/ChildCashFlowScreen.tsx:9**, **frontend-web/src/modules/financial-reports/screen/FinancialReportScreen.tsx:45** và **frontend-app/src/components/AppStatusBar.tsx:8** chỉ khớp khai báo hoặc export nội bộ. AppScreen đăng ký BudgetManagement, GoalsManagement và FinancialReportsDashboard riêng. | Vừa–cao với các ứng viên, do resolver và nhánh ngoài repository cần xác nhận. Rủi ro mất đường điều hướng theo role hoặc style/theme dùng chung. | So build graph và barrel, asset/CSS, route/direct link, nhánh child và giao diện mobile. Chạy smoke các màn hình hiện hành rồi mới quyết định từng file. |
| OCR-01 · D · OCR | **ai/ocr-service/app/main.py:152,282,294** và **OcrService.java:345–407** chứng minh các read/upload/classify còn dùng. Model joblib/pkl, corpus và Streamlit demo có vai trò khác nhau. | Cao cho dịch vụ, chưa rõ chính sách phân phối dữ liệu huấn luyện. Rủi ro model parity và mất ảnh/bằng chứng. | Giữ model assembly và dữ liệu đang dùng. Chốt quyền phân phối corpus riêng; thử nominal OCR, ảnh thiếu/sai, phân loại, lịch sử, tạo giao dịch và rollback model. |
| DOC-01 · D · Tài liệu | Các báo cáo FINAI có liên kết tới artifact mất dưới **test-results/**, đặc biệt **FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md:115,164,507**. Phần kết quả, SHA, case ID và quy trình là bằng chứng còn lại. | Cao. Rủi ro mất khả năng bảo vệ đồ án và rollback. | Lưu lịch sử, phục hồi liên kết theo hash/mốc. Kiểm bằng đối chiếu tài liệu/harness đã xác minh rồi xác nhận PO. |
| QA-01 · D · Hạ tầng test | **acceptance-finai/tools/playwright.p4.config.ts:5–8** giới hạn testDir và đặt output/report ở scratchpad theo đường tuyệt đối. Playwright quản lý output theo lần chạy; một outputDir trỏ vào thư mục bằng chứng dùng chung có nguy cơ dọn nhầm khi khởi động. | Cao về rủi ro cấu hình, chưa quy kết sự cố cho một lệnh cụ thể. Rủi ro mất evidence/rollback. | Giữ harness Phase 4. Sau nghiệm thu, quy định output riêng theo run trong thư mục tạm, có guard và manifest sao chép evidence. Thử bằng fixture sentinel ngoài output riêng trên clone. |
| QA-02 · E · Phục hồi | **acceptance-finai/tools/assemble.py:20–22,55–64** xác định H là harness trong acceptance-finai, so đường dẫn hiện có với manifest rồi gọi rmtree. Đây là cơ chế lắp lại harness có thể tác động vào file phục hồi đã được manifest ghi nhận. | Cao về hành vi mã đọc tĩnh. Rủi ro mất nội dung sửa tại cùng đường dẫn, tùy điều kiện kiểm tra và trạng thái manifest. | Giữ script và kết quả hiện hữu cho Phase 4. Sau đó xác minh guard cùng hash, symlink và trường hợp file đã sửa trên clone; ưu tiên xuất cây mới cho lần lắp lại. |
| INF-01 · E · Artifact | **backend/target/** chứa nhiều JAR rollback và log phase; **acceptance-finai/harness/finai-analysis-core/release/finance-analysis-r4.jar** là artifact release 82.687.164 byte. Bản dưới vùng recovered trùng SHA-256 9d4a026b8f1e689f2917ca87f913a25ba7653aae07418b6d621baa59206aa98d. Cả hai đường dẫn có thể được hồ sơ phục hồi tham chiếu. | Cao về loại artifact, mức dùng rollback hiện thời chưa xác minh. Rủi ro cao nếu dọn theo tên/kích cỡ. | So SHA, label/compose chain, tham chiếu runbook và quyền sở hữu. Chỉ cân nhắc bỏ bản dư đã lập danh sách. Thử khôi phục image/JAR trên clone. |
| INF-02 · E · Media | **backend/uploads/avatars/finai-avatar.png** và **avatar-1.png** trùng SHA-256 edcda056cf32389500f098f686eedf34065fb43cac78f4832c67b58bceee68ac. Các URL khác nhau có thể được entity, seed hoặc bản demo tham chiếu. | Cao về trùng nội dung. Cao về rủi ro gãy URL nếu bỏ theo hash. | Kiểm tra reference và chính sách lưu ảnh trên clone đã duyệt. Thử avatar profile, demo và khôi phục upload trước khi hợp nhất. |

## 7. File lớn và điểm tách module

| Module | File | LOC | Byte |
| --- | --- | --- | --- |
| acceptance-finai | `acceptance-finai/tools/recover_from_transcripts.py` | 397 | 17.319 |
| acceptance-finai | `acceptance-finai/tools/recover_from_transcripts.v2.py` | 371 | 16.425 |
| ai | `ai/ocr-service/app/extractor.py` | 650 | 27.688 |
| ai | `ai/ocr-service/tests/test_extractor.py` | 456 | 16.045 |
| ai | `ai/ocr-service/app/main.py` | 377 | 14.007 |
| ai | `ai/ocr-service/ml/train_line_classifier.py` | 365 | 13.742 |
| backend | `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java` | 1.961 | 129.695 |
| backend | `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java` | 1.437 | 73.886 |
| backend | `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1.190 | 51.919 |
| backend | `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java` | 1.114 | 54.596 |
| database | `database/demo-seed/seed_ecosystem.py` | 655 | 37.581 |
| database | `database/demo-seed/personas.py` | 263 | 21.060 |
| frontend-app | `frontend-app/src/modules/group/screen/GroupScreen.tsx` | 6.837 | 347.640 |
| frontend-app | `frontend-app/src/modules/debts/screen/DebtScreen.tsx` | 4.635 | 180.665 |
| frontend-app | `frontend-app/src/modules/group/screen/GroupScreen.styles.ts` | 4.020 | 83.468 |
| frontend-app | `frontend-app/src/modules/reminders/screen/RemindersScreen.tsx` | 3.962 | 156.392 |
| frontend-web | `frontend-web/src/modules/group/screen/GroupManagementScreen.tsx` | 8.710 | 516.256 |
| frontend-web | `frontend-web/src/App.css` | 3.227 | 63.922 |
| frontend-web | `frontend-web/src/modules/auth/screen/LandingScreen.css` | 2.413 | 46.658 |
| frontend-web | `frontend-web/src/modules/financial-reports/screen/FinancialReportsDashboardScreen.tsx` | 2.299 | 124.391 |
| pfm-ai-service | `pfm-ai-service/action_agent.py` | 6.457 | 413.602 |
| pfm-ai-service | `pfm-ai-service/finai_conversation.py` | 2.271 | 145.995 |
| pfm-ai-service | `pfm-ai-service/main.py` | 1.403 | 68.198 |
| pfm-ai-service | `pfm-ai-service/finai_read_safety.py` | 1.183 | 65.948 |
| tests | `tests/finai-acceptance/legacy_conversation_verifier.py` | 609 | 29.421 |
| tests | `tests/finai-voice/test_voice_phase2.py` | 398 | 17.422 |

<details>
<summary>File dung lượng lớn của checkout theo nhóm</summary>

| File | Byte | Nhóm | Git |
| --- | --- | --- | --- |
| `ai/ocr-service/ml/line_classifier.pkl` | 1.777.056 | project | tracked |
| `backend/src/main/resources/fonts/arial.ttf` | 1.045.720 | project | tracked |
| `backend/src/main/resources/fonts/arialbd.ttf` | 989.780 | project | tracked |
| `frontend-app/src/modules/add-transaction/assets/hero-expense-3d.png` | 719.742 | project | tracked |
| `frontend-app/src/modules/add-transaction/assets/hero-transfer-3d.png` | 564.434 | project | tracked |
| `frontend-app/src/modules/add-transaction/assets/hero-income-3d.png` | 541.566 | project | tracked |
| `frontend-web/src/modules/group/screen/GroupManagementScreen.tsx` | 516.256 | project | tracked |
| `pfm-ai-service/models/silero-v6.2.2.onnx` | 2.327.524 | data/model | untracked |
| `ai/ocr-service/data/mcocr_train_df.csv/mcocr_train_df.csv` | 1.423.782 | data/model | tracked |
| `ai/ocr-service/models/category_clf.joblib` | 1.064.546 | data/model | tracked |
| `backend/target/voicep11/testdeps/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe` | 87.638.016 | artifact | ignored |
| `backend/target/phase3-drain.log` | 83.097.644 | artifact | ignored |
| `backend/target/p6/backlog.log` | 82.976.730 | artifact | ignored |
| `backend/target/finance-0.0.1-SNAPSHOT.jar` | 82.687.164 | artifact | ignored |
| `acceptance-finai/harness/finai-analysis-core/release/finance-analysis-r4.jar` | 82.687.164 | artifact | ignored |
| `backend/target/w14freeze/app.jar` | 82.570.744 | artifact | ignored |
| `backend/target/w14close/app.jar` | 82.570.744 | artifact | ignored |
| `backend/target/w14final/app.jar` | 82.567.015 | artifact | ignored |
| `acceptance-finai/recovered/artifacts/test-results/finai-analysis-core/release/finance-analysis-r4.jar` | 82.687.164 | protected | ignored |
| `.finora-demo-local/finora.jar` | 82.466.513 | protected | ignored |
| `.finora-demo-local/paddle-models/whl/rec/latin/latin_PP-OCRv3_rec_infer/inference.pdiparams` | 8.940.218 | protected | ignored |
| `.finora-demo-local/paddle-models/whl/det/en/en_PP-OCRv3_det_infer/inference.pdiparams` | 2.377.917 | protected | ignored |
| `.finora-demo-local/paddle-models/whl/cls/ch_ppocr_mobile_v2.0_cls_infer/inference.pdmodel` | 1.624.487 | protected | ignored |
| `.finora-demo-local/paddle-models/whl/det/en/en_PP-OCRv3_det_infer/inference.pdmodel` | 1.590.133 | protected | ignored |
| `backend/uploads/avatars/finai-avatar.png` | 1.265.383 | protected | tracked |
| `backend/uploads/avatars/avatar-1.png` | 1.265.383 | protected | tracked |

</details>

Các điểm tách khả thi sau hồi quy gồm adapter tool và mapping resource trong **FinAiToolExecutor**, nhóm thao tác nghiệp vụ trong **TransactionService/BudgetService**, state/sections của màn hình Group, định tuyến và publication trong **action_agent.py**. Ưu tiên tách theo invariant và vòng đời state. Kích thước của seed data, corpus, font, model ONNX, ảnh và JAR được theo dõi ngoài LOC. Bản sao nguồn trong **acceptance-finai/recovered/** thuộc bằng chứng phục hồi.

## 8. API legacy và đối chiếu người gọi

| Mã · Nhóm | Endpoint và dấu vết người gọi | Rủi ro và điều kiện trước xử lý |
|---|---|---|
| API-01 · E | Spring **FinAiLegacyController.java:18–47** giữ cả **/api/chat** và **/api/v1/chat**. Web **aiApi.ts:179,189,199** và Mobile **aiChatApi.ts:28,39,55** còn chứa wrapper session. Lần quét TS/TSX chưa tìm được consumer trực tiếp của wrapper session theo tên. FinAI UI mới dùng **/finai/**. | Chắc chắn cao về wrapper/route, chưa đủ về tỷ lệ sử dụng. Đối chiếu import, external app version và access log được duyệt rồi thử login, history, delete và compatibility. |
| API-02 · E | Python **main.py:1054–1106** có chat/session legacy tách với Spring. UI nhúng **main.py:764** và **agent.py:4–9** là dấu hiệu sử dụng nội bộ. | Giữ cho tới khi xác thực profile, ingress, data store session và khách hàng ngoài repo. Thử cả chat và history theo từng prefix. |
| API-03 · D | **AiAnalyticsController.java:21,27–78** có hai prefix **/api** và **/api/v1**; nhóm forecast được Web/Mobile dùng và Java analytics client gọi Python. | Giữ semantics forecast/anomaly/behavior. Nếu muốn bỏ một alias, xác nhận telemetry riêng cho từng prefix và test cả Web/Mobile, scheduler, recommendation, admin. |
| API-04 · D | **/api/internal/v1/finai/tools/{toolName}**, voice bind/submit/status/cancel, OCR internal route, gateway admin router và health có callers ngoài màn hình Web. | Chắc chắn cao về wiring. Test tích hợp qua proxy/ticket, tool READ, scheduler, healthcheck và client OCR trước khi sửa. |

## 9. Dependency cần xác minh

| Mã · Nhóm · Module | Vị trí, bằng chứng và tham chiếu | Rủi ro · Xử lý và test |
|---|---|---|
| DEP-01 · B · Mobile | **frontend-app/package.json:9** khai báo expo-application. Lần quét tên package trong source/config thấy manifest; kiểm tra lockfile, Expo plugin/autolink và native code trước khi quyết định. | Vừa. Rủi ro với metadata native hoặc Expo runtime. Thử Expo config, typecheck, bản Android/iOS và luồng auth/device. |
| DEP-02 · E · Maven | **backend/pom.xml:86–99** khai báo Commons Lang, Guava và Jackson. Lần quét không thấy import trực tiếp Guava/Commons Lang trong Java production, còn Jackson là lớp binding/serializer có wiring. | Vừa cho ứng viên Guava/Commons Lang, thấp về loại bỏ ngay. Kiểm tra graph runtime/test, SPI, các starter và BOM; chạy Maven compile/test, startup, serialization và gateway. |
| DEP-03 · D · FinAI | LangGraph dùng trực tiếp ở **agent.py:4**. Prophet dùng tại **forecaster.py:6** và **forecast_engine.py:16**. requirements-voice chứa **onnxruntime**, **websockets** phục vụ profile Voice/VAD và WebSocket. | Cao cho điểm dùng LangGraph/Prophet. Giữ cùng legacy hiện hành. Chỉ xem lại sau khi retirement được duyệt; test legacy chat, forecast, Voice handshake và model load. |
| DEP-04 · E · FinAI/OCR | FinAI có hai khai báo Google SDK/adapter trong requirements; xác minh import, Gemini native function calling lẫn đường LangChain và probe. OCR khai báo **streamlit**, dùng ở **ai/ocr-service/demo/streamlit_app.py:4**; runtime OCR có thể tách demo dependency sau khi chốt phạm vi image. | Vừa. Rủi ro mất adapter fallback hoặc demo. Thử gateway stub, model mapping, OCR startup, Streamlit demo và parity model. |
| DEP-05 · D · Web | ExcelJS import tại **AiGatewayHistoryTab.tsx:2** và lazy tại **FinancialReportsDashboardScreen.tsx:986**; jsPDF và html2canvas lazy ở cùng screen dòng **738–739**. | Cao. Giữ export/report. Thử PDF, XLSX admin/người dùng và build production trước khi thay dependency. |

## 10. Database, schema và Flyway

Phụ lục SQL liệt kê tên migration, bảng, cột khai báo/thay đổi, khóa ngoại, constraint, index, view, function và trigger tìm thấy trong DDL. Đây là lịch sử thay đổi source, gồm cả object từng bị drop hoặc đổi tên. Cột sinh từ JPA và SQL động cần so với schema dump đã duyệt và catalog runtime ở giai đoạn kế tiếp. Demo seed SQL của **database/demo-seed/** có role riêng. Không có căn cứ coi migration cũ là dư.

| Mã · Nhóm | Dấu vết và phụ thuộc | Rủi ro · Xác minh trước xử lý |
|---|---|---|
| DB-01 · D · PostgreSQL | **backend/src/main/resources/db/migration/V1__init_schema.sql** và chuỗi migration là nền cho Flyway và demo. JPA/named queries, native queries, Python database và demo seed đều là consumer schema. | Cao. Giữ checksum và lịch sử. Khi được phép test, chạy validate trên clone có dữ liệu và boot bằng schema mới từ đầu. |
| DB-02 · E · Briefing | **V87__daily_financial_briefings.sql** và **V88__daily_financial_briefing_content.sql** đang untracked ở đầu audit, liên kết Java scheduler, API prefs/dismissal và Python generation. | Cao về rủi ro xung đột deploy, chưa xác minh migration đã chạy ở đâu. Test create/upgrade, unique key, timezone, dismissal và retry trên clone. |
| DB-03 · E · Query/index | **common/repository/IdempotencyKeyRepository.java**, repository transaction/account/group và audit có query dùng qua proxy hoặc job. Trùng tên cột/index/prefix trong lịch sử cần đối chiếu trạng thái cuối và planner. | Vừa. Rủi ro khóa bảng, sai uniqueness và tăng latency. Chốt danh sách caller Java, SQL Python, OCR và scheduler, xem index usage và query plan trên dữ liệu đại diện khi có quyền. |
| DB-04 · D · Data integrity | Trigger/function cho audit, ràng buộc số tiền, ledger, ảnh receipt và quyền nhóm có vai trò xuyên luồng, dù Web/Mobile chỉ thấy response JSON. | Cao về hậu quả nếu thay sai. Chạy schema diff, đối chiếu FK/trigger, restore dump và thử CRUD/schedule/OCR trên clone trước thay đổi riêng. |

## 11. Markdown và hồ sơ nghiệm thu

Phân loại sơ bộ theo tiêu đề, vị trí và tên; trạng thái bản chính thức, file AI tạo hoặc kế hoạch hết hiệu lực cần owner xác nhận. Liên kết được quét theo đích tương đối và đường tuyệt đối tới repository, bỏ code fence. Anchor, reference-style và URL bên ngoài cần xác minh riêng.

| Nhóm | Số bài |
| --- | --- |
| API | 26 |
| Bảo mật / bằng chứng | 3 |
| Chỉ mục / ghi chú dự án | 49 |
| Cài đặt / triển khai | 3 |
| Database | 6 |
| Kiến trúc / thiết kế | 15 |
| Kế hoạch / bản nháp | 4 |
| Lịch sử / phase | 50 |
| Nghiệm thu | 11 |
| Nghiệm thu / phục hồi | 14 |
| Nghiệp vụ | 26 |
| Đồ án | 1 |

Tìm thấy **209 lượt liên kết chưa có đích** tại **30 file**. Trong đó **203** lượt trỏ vào test-results. Một đích có thể được nhiều bài dẫn lại. Những mục này ghi nhận chỗ thiếu bằng chứng, bên cạnh các file phục hồi có provenance độc lập.

<details>
<summary>Danh mục Markdown theo file</summary>

| File | Git | Tiêu đề | Nhóm | Xử lý đề xuất | Link thiếu |
| --- | --- | --- | --- | --- | --- |
| `AGENTS.md` | tracked | Docker dùng để kiểm thử Finora | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `DEMO_DATA.md` | tracked | Dữ liệu demo Finora | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `DEMO_DEPLOYMENT.md` | tracked | Triển khai môi trường Finora Demo | Cài đặt / triển khai | Giữ; chọn bản hiện hành | 0 |
| `README.md` | tracked | Finora | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md` | untracked | — | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/harness/finai-final-perf/gemini-ledger.md` | untracked | Gemini attempt ledger (cap 40, test budget for this round) | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/harness/finai-final-perf/notes.md` | untracked | Ghi chú bằng chứng – Final Performance & Acceptance | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-advisor-integration/live/answers-review.md` | ignored | — | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/gemini-ledger.md` | ignored | Gemini attempt ledger (cap 40, test budget for this round) | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript.v1/test-results/finai-final-perf/notes.md` | ignored | Ghi chú bằng chứng – Final Performance & Acceptance | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-advisor-integration/live/answers-review.md` | ignored | — | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/gemini-ledger.md` | ignored | Gemini attempt ledger (cap 40, test budget for this round) | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript.v2/test-results/finai-final-perf/notes.md` | ignored | Ghi chú bằng chứng – Final Performance & Acceptance | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript/test-results/finai-advisor-integration/live/answers-review.md` | ignored | — | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript/test-results/finai-final-perf/gemini-ledger.md` | ignored | Gemini attempt ledger (cap 40, test budget for this round) | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/transcript/test-results/finai-final-perf/notes.md` | ignored | Ghi chú bằng chứng – Final Performance & Acceptance | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/views.v1/test-results/finai-advisor-integration/live/answers-review.md` | ignored | — | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `acceptance-finai/recovered/views/test-results/finai-advisor-integration/live/answers-review.md` | ignored | — | Nghiệm thu / phục hồi | Giữ hồ sơ | 0 |
| `ai/ocr-service/PIPELINE_FREEZE.md` | tracked | Pipeline Freeze Point | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `ai/ocr-service/README.md` | tracked | OCR Service — Quét hóa đơn | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `backend/HELP.md` | ignored | Getting Started | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `backend/SETUP-DATABASE.md` | tracked | Setup Database từ đầu | Cài đặt / triển khai | Giữ; chọn bản hiện hành | 0 |
| `backend/docs/01-system-overview.md` | tracked | Đặc Tả Hệ Thống - Quản Lý Tài Chính Cá Nhân | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `backend/docs/02-tong-quan-co-so-du-lieu.md` | tracked | Đặc Tả Cơ Sở Dữ Liệu - Tổng Quan | Database | Giữ | 0 |
| `backend/docs/03-quy-tac-nghiep-vu.md` | tracked | Quy Tắc Nghiệp Vụ & Ràng Buộc | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `backend/docs/04-schema-core-chi-tiet.md` | tracked | Đặc Tả Chi Tiết Schema Core | Database | Giữ | 0 |
| `backend/docs/05-danh-muc-bang-du-lieu.md` | tracked | Danh Mục Bảng Dữ Liệu Đầy Đủ | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `backend/docs/06-schema-ai-chi-tiet.md` | tracked | Đặc Tả Chi Tiết Schema AI | Database | Giữ | 0 |
| `backend/docs/07-schema-ops-chi-tiet.md` | tracked | Đặc Tả Chi Tiết Schema OPS | Database | Giữ | 0 |
| `backend/docs/08-chien-luoc-dong-bo.md` | tracked | Chiến Lược Đồng Bộ Offline-First | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `backend/docs/09-chien-luoc-bao-mat.md` | tracked | Chiến Lược Bảo Mật | Bảo mật / bằng chứng | Giữ | 1 |
| `backend/docs/README.md` | tracked | Đặc Tả Cơ Sở Dữ Liệu - PFM-AI | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `backend/docs/api/01-auth-api.md` | tracked | API Authentication & Authorization | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/02-user-api.md` | tracked | API User Management | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/03-accounts-api.md` | tracked | API Accounts | API | Xác minh link, cân nhắc hợp nhất index | 1 |
| `backend/docs/api/04-transactions-api.md` | tracked | API Transactions | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/05-categories-api.md` | tracked | API Categories, Merchants & Tags | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/06-budgets-api.md` | tracked | API Budgets | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/07-goals-api.md` | tracked | API Financial Goals | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/08-recurring-api.md` | tracked | API Recurring Transactions & Schedules | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/09-debts-api.md` | tracked | API Debt Management | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/10-groups-api-full.md` | tracked | Groups API - Đặc Tả Đầy Đủ | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/10-groups-api.md` | tracked | Groups API | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/11-ocr-api.md` | tracked | OCR API | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/12-chat-api.md` | tracked | Chat API | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/13-insights-api.md` | tracked | Insights API | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/14-forecast-api.md` | tracked | Forecast API | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/15-anomaly-api.md` | tracked | Anomaly Detection API | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/16-sync-api.md` | tracked | API Sync (Offline-First) | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/17-notifications-api.md` | tracked | API Notifications | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/18-reports-api.md` | tracked | API Reports & Exports | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/QUICK-REFERENCE.md` | tracked | Quick API Reference | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `backend/docs/api/README.md` | tracked | Đặc Tả API - PFM-AI | API | Xác minh link, cân nhắc hợp nhất index | 3 |
| `backend/docs/api/openapi-summary.md` | tracked | OpenAPI 3.0 Specification Summary | API | Xác minh link, cân nhắc hợp nhất index | 0 |
| `docs/ADMIN_SYSTEM_AUDIT_REPORT.md` | tracked | FINORA — FULL ADMIN SYSTEM AUDIT REPORT | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/AI_2_5_AUDIT_REPORT.md` | tracked | Báo cáo audit và nâng cấp AI 2–5 của Finora | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/AI_API_GATEWAY_REPORT.md` | tracked | FINORA AI API Gateway | API | Đối chiếu route | 0 |
| `docs/AI_GATEWAY_MANAGEMENT_API.md` | tracked | FINORA API quản trị AI Gateway | API | Đối chiếu route | 0 |
| `docs/AI_GATEWAY_MANAGEMENT_REPORT.md` | tracked | FINORA Backend quản trị AI Gateway | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | untracked | Financial Advisor · Luồng đọc và kiểm chứng riêng | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 5 |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | untracked | Financial Advisor trên 1116 · Điều tra ba lượt ngày 17/12/2026 | Lịch sử / phase | Lưu trữ nguyên bản | 5 |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | untracked | Financial Advisor · Chất lượng câu trả lời trên 1116 | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 6 |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | untracked | Financial Advisor · Công bố nguyên văn trên Chat và Voice | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 5 |
| `docs/FINAI_1116_LOCAL_RELEASE.md` | untracked | FinAI trên cổng 1116 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 2 |
| `docs/FINAI_26_TOOLS_FINAL_ACCEPTANCE.md` | untracked | FinAI – Nghiệm thu hoàn thiện 26 tool nghiệp vụ (vòng 5) | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_AGENT_API_CONTRACT.md` | tracked | FinAI Action Agent API contract | API | Đối chiếu route | 0 |
| `docs/FINAI_AGENT_ARCHITECTURE_RESEARCH.md` | untracked | Nghiên cứu kiến trúc nâng cấp FinAI Agent | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_AGENT_BE_PLAN.md` | tracked | FinAI Action Agent - Backend implementation plan | Kế hoạch / bản nháp | Xác minh đã thay thế | 0 |
| `docs/FINAI_AGENT_EVALUATION_CASES.md` | untracked | Danh mục tình huống đánh giá FinAI Agent | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_AGENT_EVALUATION_PLAN.md` | untracked | Kế hoạch đánh giá chuyên sâu FinAI Agent | Kế hoạch / bản nháp | Xác minh đã thay thế | 0 |
| `docs/FINAI_AGENT_INTELLIGENCE_REPORT.md` | tracked | FinAI Agent — nâng cấp hội thoại và nghiệp vụ | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_ANSWER_QUALITY.md` | untracked | FinAI – Chất lượng câu trả lời (Chat và Voice) | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | untracked | Nghiệm thu tổng hợp FinAI Chat V2 trên cổng 16530 | Nghiệm thu | Giữ hồ sơ | 23 |
| `docs/FINAI_CHAT_V2_BUSINESS_SEMANTICS_AUDIT.md` | untracked | FinAI Chat V2 · Rà soát ngữ nghĩa nghiệp vụ | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/FINAI_CHAT_V2_BUSINESS_SEMANTICS_REPAIR_REPORT.md` | untracked | FinAI Chat V2 · Sửa ngữ nghĩa nghiệp vụ | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_CHAT_V2_CATEGORY_QUALITY_INVESTIGATION.md` | untracked | Điều tra FinAI Chat V2 — tổng chi và danh mục chi nhiều nhất | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_CHAT_V2_DETERMINISTIC_PUBLICATION_REPORT.md` | untracked | FinAI Chat V2 bỏ lượt kiểm chứng Gemini mặc định | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_FINAL_LIVE_ACCEPTANCE.md` | untracked | Nghiệm thu live FinAI Chat V2 sau khi bỏ lượt Gemini chấm câu trả lời | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_CHAT_V2_GEMINI_CONVERSATION_REPORT.md` | untracked | Điều chỉnh luồng hội thoại FinAI Chat V2 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_NO_MODEL_REVIEW_REPORT.md` | untracked | FinAI Chat V2 bỏ hoàn toàn lượt Gemini chấm câu trả lời | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_OFFLINE_REPLAY_REVIEW.md` | untracked | Điều tra offline FinAI Chat V2 sau nghiệm thu live | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_CHAT_V2_PORT_1116_CONTEXT_REVIEW.md` | untracked | FinAI Chat V2 — Đối chiếu cổng 1116 và sửa phân luồng hội thoại | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_QUALITY_FIX_REPORT.md` | untracked | FinAI Chat V2 — Báo cáo sửa và nghiệm thu chất lượng hội thoại | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_READ_FIX_REPORT.md` | untracked | FinAI Chat V2 — Sửa lỗi sau nghiệm thu READ qua Web | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 3 |
| `docs/FINAI_CHAT_V2_READ_FOLLOWUP_OFFLINE_REPORT.md` | untracked | FinAI Chat V2 — Đối chứng offline sau đợt READ live | Lịch sử / phase | Lưu trữ nguyên bản | 3 |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | untracked | FinAI Chat V2 — Nghiệm thu READ sau bản sửa trên Web | Lịch sử / phase | Lưu trữ nguyên bản | 12 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_KEY_REFRESH_REPORT.md` | untracked | FinAI Chat V2 · Nghiệm thu Batch 1 sau khi thay Gemini key | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_REPAIR_REPORT.md` | untracked | FinAI Chat V2 · Sửa lỗi sau nghiệm thu Batch 1 | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_RERUN_REPORT.md` | untracked | FinAI Chat V2 · Chạy lại Batch 1 sau sửa Typed Claim | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_LIVE_BATCH1_REPORT.md` | untracked | FinAI Chat V2 · Nghiệm thu Gemini thật sau Typed Claim · Batch 1 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIMS_REPORT.md` | untracked | FinAI Chat V2 · Kiểm chứng theo nguồn và nghiệm thu offline | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_CHAT_V2_TYPED_CLAIM_PRESENTATION_REPORT.md` | untracked | FinAI Chat V2 · Trình bày Typed Claim | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_VERBATIM_ACCEPTANCE_REPORT.md` | untracked | FinAI Chat V2 trả nguyên văn câu trả lời đã kiểm chứng | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_CHAT_V2_VERBATIM_CLAIMS_REPORT.md` | untracked | FinAI Chat V2 — Công bố nguyên văn có kiểm chứng | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_CHAT_V2_VOICE_WEB_ACCEPTANCE_PLAN.md` | untracked | Kế hoạch nghiệm thu FinAI Chat V2 và Voice qua Web | Nghiệm thu | Giữ hồ sơ | 4 |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | untracked | FinAI Chat V2 — Pilot Gemini thật qua Web cổng 16530 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 11 |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | untracked | FinAI Chat V2 — Nghiệm thu READ qua Web | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 9 |
| `docs/FINAI_DEMO_RUNBOOK.md` | untracked | Kịch bản demo FinAI trên Web và Mobile | Cài đặt / triển khai | Giữ; chọn bản hiện hành | 3 |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | untracked | FinAI Chat V2 — Đối chứng Gemini sau Fast Path | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 11 |
| `docs/FINAI_FINAL_PERFORMANCE_ACCEPTANCE_REPORT.md` | untracked | FinAI – Final Performance Optimization & Acceptance | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | untracked | Financial Advisor và Daily Briefing | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 32 |
| `docs/FINAI_FINANCIAL_ANALYSIS_CORE_REPORT.md` | untracked | FinAI – Phase 2: Financial Analysis Core · Báo cáo nghiệm thu | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | untracked | Financial Knowledge · Rà soát FinAI trên bản đang chạy ở localhost:1116 | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 8 |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | untracked | FinAI Financial Knowledge · Kết quả sửa | Lịch sử / phase | Lưu trữ nguyên bản | 9 |
| `docs/FINAI_FULL_PROJECT_DISCOVERY.md` | tracked | FinAI full project discovery | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_FULL_TOOL_DATA_AUDIT.md` | untracked | FinAI – Full Tool & Data Flow Audit | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_GEMINI_403_INVESTIGATION.md` | untracked | Điều tra HTTP 403 từ Gemini | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_GEMINI_NATIVE_FUNCTION_CALLING_REPORT.md` | untracked | Thử nghiệm Gemini Function Calling nguyên bản và FinAI Chat V2 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_INTELLIGENT_ADVISOR_INTEGRATION_REPORT.md` | untracked | FinAI – Phase 3: Intelligent Advisor Integration · Báo cáo nghiệm thu | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_INTELLIGENT_ADVISOR_RESEARCH.md` | untracked | FinAI – Intelligent Financial Advisor & Recommendation · Phase 1: Audit & Research | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_LOCAL_HANDOVER_REPORT.md` | untracked | FinAI – Hoàn thiện Guard và bàn giao kiểm thử local | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_MANUAL_ACCEPTANCE_DEFECT_REPAIR.md` | untracked | FinAI – Manual Acceptance Defect Repair | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_MINIMAL_REFS_LIVE_BATCH_REPORT.md` | untracked | FinAI Chat V2 — Nghiệm thu live có kiểm soát | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 3 |
| `docs/FINAI_MINIMAL_REFS_OFFLINE_REPLAY.md` | untracked | FinAI Chat V2 — Đối chứng offline hợp đồng kind, text, refs | Lịch sử / phase | Lưu trữ nguyên bản | 4 |
| `docs/FINAI_MINIMAL_REFS_RUNTIME_GATE.md` | untracked | FinAI Chat V2 — Cổng nghiệm thu kind/text/refs | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 3 |
| `docs/FINAI_PHASE2_READ_E2E_REPORT.md` | tracked | FinAI Phase 2 READ audit and live E2E report | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_PHASE3_WRITE_IMPLEMENTATION.md` | tracked | FinAI Phase 3 write implementation | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_PHASE_6_1_FINAL_REPAIR_REPORT.md` | untracked | FinAI Phase 6.1 – Final Repair & Performance Optimization: báo cáo | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_PHASE_6_SEMANTIC_ROUTING_REPORT.md` | untracked | FinAI Phase 6 – Hiểu ngôn ngữ tự nhiên, định tuyến ngữ nghĩa và chất lượng hội thoại | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | untracked | FinAI Chat V2 — Nghiệm thu offline đầu ra văn bản tự nhiên | Lịch sử / phase | Lưu trữ nguyên bản | 12 |
| `docs/FINAI_READ_TOOL_CATALOG.md` | tracked | FinAI READ tool catalog | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_READ_TOOL_IMPLEMENTATION.md` | tracked | FinAI READ tool implementation | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_REQUEST_0125_TRACE.md` | untracked | FinAI local 16530 — Truy vết lượt 01:25 ngày 17/12/2026 | Lịch sử / phase | Lưu trữ nguyên bản | 7 |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | untracked | FinAI Router Architecture Audit | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 10 |
| `docs/FINAI_ROUTER_IMPROVEMENT_REPORT.md` | untracked | FinAI – Báo cáo cải thiện Intent Router | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_ROUTER_IMPROVEMENT_ROUND_2.md` | untracked | FinAI Router – Báo cáo hoàn thiện lần 2 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_SECURITY_DATA_EVIDENCE_REPAIR_REPORT.md` | untracked | FinAI – Security, Data Accuracy & Evidence Repair | Bảo mật / bằng chứng | Giữ | 0 |
| `docs/FINAI_TOOL_ROUTING_OPTIMIZATION.md` | tracked | FinAI tool routing, schema and timeout optimization | Database | Giữ | 0 |
| `docs/FINAI_V2_FINAL_ACCEPTANCE_REPORT.md` | untracked | Nghiệm thu tổng thể FinAI V2 | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_V2_P0_CLOSURE_REPORT.md` | untracked | FinAI V2 P0.1 — Closure | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_V2_P0_REPORT.md` | untracked | FinAI V2 P0 — Contract và Observability | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_V2_P1_ARCHITECTURE_REVIEW.md` | untracked | FinAI V2 — P1 Architecture Review | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/FINAI_V2_P1_CLOSURE_REPORT.md` | untracked | FinAI V2 P1.1 — Closure | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_V2_P1_FINAL_REPORT.md` | untracked | FinAI V2 P1.2 — Final Safety Gate | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_V2_P1_REPORT.md` | untracked | FinAI V2 P1 — Safety & Correctness | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_V2_P1_UNIFIED_SAFETY_REPORT.md` | untracked | FinAI V2 P1.3 — Unified Safety Core | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_V2_P2_REPORT.md` | untracked | FinAI V2 P2 — Intent và ngữ cảnh hội thoại | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_V2_P3_REPORT.md` | untracked | FinAI V2 P3 — Hybrid Routing và Business Recipes | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/FINAI_V2_P4_REPORT.md` | untracked | FinAI V2 P4 — Bounded Planning và nghiệm thu cuối | Kế hoạch / bản nháp | Xác minh đã thay thế | 0 |
| `docs/FINAI_V2_TECHNICAL_DESIGN.md` | untracked | FinAI V2 Technical Design | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/FINAI_V2_WRITE_ACCEPTANCE_REPORT.md` | untracked | FinAI Chat V2 – Nghiệm thu 14 WRITE ngày 16/12/2026 | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/FINAI_VOICE_EDGE_TTS_DIAGNOSTIC_REPORT.md` | untracked | Chẩn đoán Edge TTS trên FinAI Voice | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_1_1_REPORT.md` | untracked | FinAI Voice Phase 1.1 – Nghiệm thu provider thật | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_1_DESIGN.md` | untracked | FinAI Voice 1 – Thiết kế tầng provider và AI Gateway | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/FINAI_VOICE_PHASE_1_FINAL_ACCEPTANCE.md` | untracked | FinAI Voice Phase 1 – Kết quả nghiệm thu cuối | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_1_REPORT.md` | untracked | FinAI Voice Phase 1 – Báo cáo bàn giao | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_2_DESIGN.md` | untracked | FINAI Voice Phase 2 — Thiết kế kỹ thuật | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/FINAI_VOICE_PHASE_2_REPORT.md` | untracked | FinAI Voice Phase 2 — Nghiệm thu | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_3_DESIGN.md` | untracked | FinAI Voice Phase 3 — Tích hợp FinAI Chat V2 | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 1 |
| `docs/FINAI_VOICE_PHASE_3_REPORT.md` | untracked | FinAI Voice Phase 3 — Báo cáo nghiệm thu | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_4_REPORT.md` | untracked | FinAI Voice Phase 4 — Báo cáo nghiệm thu | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_PHASE_4_TOOL_MATRIX.md` | untracked | FinAI Voice Phase 4 â€” Ma tráº­n nghiá»‡m thu 26 tool | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_SEGMENTED_PLAYBACK_REPORT.md` | untracked | FinAI Voice — Phát theo đoạn và điều phối lượt nói | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md` | untracked | FinAI Voice — Speechify live và tích hợp local | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 4 |
| `docs/FINAI_VOICE_SPEECHIFY_PHASE_A_REPORT.md` | untracked | FinAI Voice — Speechify TTS Phase A | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/FINAI_VOICE_TEXT_LATENCY_INVESTIGATION.md` | untracked | FinAI Voice — Đối chiếu độ trễ Voice và Chat văn bản | Lịch sử / phase | Lưu trữ nguyên bản | 3 |
| `docs/FINAI_WRITE_INTENT_GATE_REPORT.md` | untracked | FinAI – WRITE Intent Gate: báo cáo trước bàn giao | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | untracked | FinAI Chat V2 — Khôi phục WRITE nhiều lượt | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 6 |
| `docs/FINORA_FULL_PROJECT_ANALYSIS.md` | tracked | FULL PROJECT ANALYSIS – FINORA | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/GROUP_FINANCE_UPGRADE_REPORT.md` | tracked | FINORA — Group Finance Upgrade Report | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_AUDIT.md` | tracked | Audit backend Finora – Tin nhắn và thông báo | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_FINAL_REPORT.md` | tracked | Finora Phase 6 Final — Messaging & Notification | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_1_REPORT.md` | tracked | Báo cáo triển khai Phase 1 – Messaging & Notification | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_2_REPORT.md` | tracked | Báo cáo Phase 2 – Hiệu năng Messaging & Notification | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_3_REPORT.md` | tracked | Finora · Phase 3 Notification Engine | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_4_REPORT.md` | tracked | Finora ? Phase 4 WebSocket Realtime Gateway | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/audit/MESSAGING_NOTIFICATION_PHASE_5_REPORT.md` | tracked | Finora Phase 5 - Web and Mobile Realtime Integration | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/COVERAGE.md` | tracked | Coverage dữ liệu demo Finora | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/DATASET_DESIGN.md` | tracked | THIẾT KẾ HỆ SINH THÁI DEMO FINORA (PHASE 2 - 4) | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_AI_READINESS_REPORT.md` | tracked | FINORA DEMO DATA SEEDER — AI READINESS REPORT (PHASE 3) | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_BUSINESS_REALISM_REPORT.md` | tracked | FINORA DEMO DATA SEEDER — BUSINESS REALISM & CROSS-MODULE REPORT (PHASE 3) | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_CATEGORY_DIVERSITY_REPORT.md` | tracked | FINORA DEMO DATA SEEDER — CATEGORY DIVERSITY REPORT (PHASE 3) | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_FINANCIAL_RECONCILIATION.md` | tracked | FINORA DEMO DATA SEEDER — FINANCIAL RECONCILIATION REPORT (PHASE 3) | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_INVENTORY.md` | tracked | Kiểm kê thực tế Finora Phase 3 | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_PHASE3_FINAL_AUDIT.md` | tracked | FINORA DEMO DATA SEEDER — PHASE 3 FINAL AUDIT & ACCEPTANCE REPORT | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/DEMO_SCRIPT.md` | tracked | KỊCH BẢN QUAY VIDEO DEMO & BẢO VỆ ĐỒ ÁN FINORA | Đồ án | Giữ | 0 |
| `docs/demo-data/DEMO_USER_COVERAGE_MATRIX.md` | tracked | FINORA DEMO DATA SEEDER — USER COVERAGE MATRIX (PHASE 3) | Lịch sử / phase | Lưu trữ nguyên bản | 0 |
| `docs/demo-data/SCHEMA_AUDIT.md` | tracked | AUDIT SCHEMA DATABASE & NGHIỆP VỤ FINORA (PHASE 1) | Database | Giữ | 0 |
| `docs/demo-data/SEED_INSTRUCTIONS.md` | tracked | Hướng dẫn dữ liệu demo Finora | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/SEED_VALIDATION_REPORT.md` | tracked | BÁO CÁO NGHIỆM THU DỮ LIỆU SEED — FINORA (VALIDATION REPORT) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/01_ENVIRONMENT_SAFETY.md` | tracked | BÁO CÁO 01 — MÔI TRƯỜNG & AN TOÀN HỆ THỐNG | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/02_ROOT_CAUSE_ANALYSIS.md` | tracked | BÁO CÁO 02 — PHÂN TÍCH NGUYÊN NHÂN GỐC RỄ (ROOT CAUSE ANALYSIS) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/03_PERSONA_RELATIONSHIP_MATRIX.md` | tracked | BÁO CÁO 03 — MA TRẬN NHÂN VẬT & MỐI QUAN HỆ (PERSONA MATRIX) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/04_GROUP_MEMBERSHIP_AUDIT.md` | tracked | BÁO CÁO 04 — KIỂM TRA THÀNH VIÊN NHÓM (GROUP MEMBERSHIP AUDIT) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/05_MESSAGE_AUTHOR_AND_CONTEXT_AUDIT.md` | tracked | BÁO CÁO 05 — KIỂM TRA TÁC GIẢ & NGỮ CẢNH HỘI THOẠI NHÓM | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/06_COMMENT_INTEGRITY_AUDIT.md` | tracked | BÁO CÁO 06 — KIỂM TRA TÍNH TOÀN VẸN CỦA BÌNH LUẬN GIAO DỊCH | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/07_TRANSACTION_CONTENT_QUALITY.md` | tracked | BÁO CÁO 07 — CHẤT LƯỢNG NỘI DUNG GIAO DỊCH (TRANSACTION CONTENT QUALITY) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/08_BANK_LOGO_MAPPING_AUDIT.md` | tracked | BÁO CÁO 08 — KIỂM TRA MAPPING LOGO NGÂN HÀNG (BANK LOGO MAPPING AUDIT) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/09_FINANCIAL_PERSONA_REALISM.md` | tracked | BÁO CÁO 09 — TÍNH CHÂN THỰC TÀI CHÍNH TỪNG PERSONA (FINANCIAL REALISM) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/10_CATEGORY_DIVERSITY.md` | tracked | BÁO CÁO 10 — ĐA DẠNG HÓA DANH MỤC CHI TIÊU (CATEGORY DIVERSITY) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/11_FINANCIAL_RECONCILIATION.md` | tracked | BÁO CÁO 11 — ĐỐI SOÁT & CÂN BẰNG TÀI CHÍNH (FINANCIAL RECONCILIATION) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/12_CHILD_WALLET_INTEGRITY.md` | tracked | BÁO CÁO 12 — TÍNH TOÀN VẸN CỦA MODULE VÍ TRẺ EM (CHILD WALLET INTEGRITY) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/13_API_WEB_MOBILE_VERIFICATION.md` | tracked | BÁO CÁO 13 — XÁC MINH HIỂN THỊ TRÊN WEB & MOBILE | API | Đối chiếu route | 0 |
| `docs/demo-data/final-audit/14_AI_READINESS.md` | tracked | BÁO CÁO 14 — MỨC ĐỘ SẴN SÀNG CHO CÁC TÍNH NĂNG AI (AI READINESS) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/15_SEEDER_IDEMPOTENCY.md` | tracked | BÁO CÁO 15 — KIỂM TRA TÍNH BẤT BIẾN / TÁI LẬP (SEEDER IDEMPOTENCY) | Nghiệp vụ | Xác minh phiên bản, cân nhắc hợp nhất | 0 |
| `docs/demo-data/final-audit/16_FINAL_ACCEPTANCE.md` | tracked | BÁO CÁO 16 — BIÊN BẢN NGHIỆM THU TỔNG THỂ (FINAL ACCEPTANCE SIGN-OFF) | Nghiệm thu | Giữ hồ sơ | 0 |
| `docs/full-system-audit/01_ARCHITECTURE.md` | tracked | 01 — Kiến trúc thực tế của Finora | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/full-system-audit/02_BE_FE_MAPPING.md` | tracked | 02 — Mapping Backend ↔ Web ↔ Mobile | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/full-system-audit/03_BUSINESS_LOGIC_AUDIT.md` | tracked | 03 — Audit nghiệp vụ và invariant tài chính | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/full-system-audit/04_CODE_QUALITY.md` | tracked | 04 — Chất lượng source và technical debt | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/full-system-audit/05_SECURITY_AUDIT.md` | tracked | 05 — Security audit | Bảo mật / bằng chứng | Giữ | 0 |
| `docs/full-system-audit/06_TEST_RESULTS.md` | tracked | 06 — Kết quả test thực tế | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/full-system-audit/07_PERFORMANCE.md` | tracked | 07 — Performance | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `docs/full-system-audit/08_ACTION_PLAN.md` | tracked | 08 — Action plan đề xuất | Kế hoạch / bản nháp | Xác minh đã thay thế | 0 |
| `docs/full-system-audit/09_EXECUTIVE_SUMMARY.md` | tracked | 09 — Executive summary | Kiến trúc / thiết kế | Chọn bản hiện hành; lưu phiên bản cũ | 0 |
| `frontend-app/AGENTS.md` | tracked | — | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `frontend-app/README.md` | tracked | Finny Personal Finance Frontend | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |
| `frontend-web/README.md` | tracked | React + TypeScript + Vite | Chỉ mục / ghi chú dự án | Rà nội dung và owner | 0 |

</details>

<details>
<summary>Liên kết thiếu theo file và dòng</summary>

| File | Dòng | Đích |
| --- | --- | --- |
| `backend/docs/09-chien-luoc-bao-mat.md` | 845 | `10-erd-so-do-quan-he.md` |
| `backend/docs/api/03-accounts-api.md` | 676 | `03-assets-api.md` |
| `backend/docs/api/README.md` | 55 | `19-admin-api.md` |
| `backend/docs/api/README.md` | 298 | `./postman/PFM-AI.postman_collection.json` |
| `backend/docs/api/README.md` | 356 | `./openapi.yaml` |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | 22 | `../test-results/finai-advisor-contract/web-offline.jsonl` |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | 22 | `../test-results/finai-advisor-contract/oracle-check.txt` |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | 22 | `../test-results/finai-advisor-contract/matrix.log` |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | 22 | `../test-results/finai-advisor-contract/voice.log` |
| `docs/FINAI_1116_ADVISOR_CONTRACT.md` | 22 | `../test-results/finai-advisor-contract/dispatch.jsonl` |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | 15 | `../test-results/finai-1116-advisor-investigation/trace.json` |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | 15 | `../test-results/finai-1116-advisor-investigation/oracle.txt` |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | 19 | `../test-results/finai-1116-advisor-investigation/PROMPT.txt` |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | 40 | `../test-results/finai-1116-advisor-investigation/oracle.sql` |
| `docs/FINAI_1116_ADVISOR_INVESTIGATION.md` | 40 | `../test-results/finai-1116-advisor-investigation/oracle.txt` |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | 5 | `../test-results/finai-advisor-contract/web-offline.jsonl` |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | 23 | `../test-results/finai-advisor-contract/oracle.json` |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | 23 | `../test-results/finai-advisor-narrative/outputs.jsonl` |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | 23 | `../test-results/finai-advisor-narrative/web-live.jsonl` |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | 23 | `../test-results/finai-advisor-narrative/web-replay.jsonl` |
| `docs/FINAI_1116_ADVISOR_NARRATIVE.md` | 23 | `../test-results/finai-advisor-narrative/comparison.txt` |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | 25 | `../test-results/finai-advisor-verbatim/outputs.jsonl` |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | 25 | `../test-results/finai-advisor-verbatim/web.jsonl` |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | 25 | `../test-results/finai-advisor-verbatim/comparison.txt` |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | 25 | `../test-results/finai-advisor-verbatim/dispatch.jsonl` |
| `docs/FINAI_1116_ADVISOR_VERBATIM.md` | 25 | `../test-results/finai-advisor-verbatim/voice-replay.json` |
| `docs/FINAI_1116_LOCAL_RELEASE.md` | 23 | `../test-results/finai-1116-briefing-release/finance_db-before-v88.dump` |
| `docs/FINAI_1116_LOCAL_RELEASE.md` | 24 | `../test-results/finai-1116-briefing-release/rollback-finora.jar` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 16 | `../test-results/finai-16530-acceptance/runtime.txt` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 16 | `../test-results/finai-16530-acceptance/runtime-python-sha256.txt` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 16 | `../test-results/finai-16530-acceptance/web-build.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 30 | `../test-results/finai-16530-acceptance/matrix.jsonl` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 30 | `../test-results/finai-16530-acceptance/sql-oracle.json` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 30 | `../test-results/finai-16530-acceptance/conversation.jsonl` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 30 | `../test-results/finai-16530-acceptance/replay-1116.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 30 | `../test-results/finai-16530-acceptance/policy-final.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 30 | `../test-results/finai-16530-acceptance/voice-confirm.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 41 | `../test-results/finai-16530-acceptance/replay-reader.jsonl` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 53 | `../test-results/finai-16530-acceptance/web.jsonl` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 53 | `../test-results/finai-16530-acceptance/web-trace.json` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 69 | `../test-results/finai-16530-acceptance/python.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 69 | `../test-results/finai-16530-acceptance/redis.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 69 | `../test-results/finai-16530-acceptance/maven.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 69 | `../test-results/finai-16530-acceptance/quota-before-offline.json` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 95 | `../test-results/finai-16530-acceptance/budget-checks.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 95 | `../test-results/finai-16530-acceptance/budget-read-matrix.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 95 | `../test-results/finai-16530-acceptance/budget-web.jsonl` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 95 | `../test-results/finai-16530-acceptance/budget-web-trace.json` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 95 | `../test-results/finai-16530-acceptance/budget-runtime.txt` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 95 | `../test-results/finai-16530-acceptance/budget-regression.log` |
| `docs/FINAI_CHAT_V2_16530_CONSOLIDATED_ACCEPTANCE.md` | 99 | `../test-results/finai-16530-acceptance/budget-quota.json` |
| `docs/FINAI_CHAT_V2_READ_FIX_REPORT.md` | 20 | `../test-results/finai-plain-text/web-live-read/metrics.json` |
| `docs/FINAI_CHAT_V2_READ_FIX_REPORT.md` | 20 | `../test-results/finai-plain-text/web-live-read/web.json` |
| `docs/FINAI_CHAT_V2_READ_FIX_REPORT.md` | 20 | `../test-results/finai-plain-text/web-live-read/oracle.json` |
| `docs/FINAI_CHAT_V2_READ_FOLLOWUP_OFFLINE_REPORT.md` | 33 | `../test-results/finai-plain-text/web-read-repair/replay_followup.py` |
| `docs/FINAI_CHAT_V2_READ_FOLLOWUP_OFFLINE_REPORT.md` | 33 | `../test-results/finai-plain-text/web-read-repair/replay-followup-results.jsonl` |
| `docs/FINAI_CHAT_V2_READ_FOLLOWUP_OFFLINE_REPORT.md` | 33 | `../test-results/finai-plain-text/web-read-repair/metrics.json` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 9 | `../test-results/finai-plain-text/web-read-repair/setup-web.jsonl` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 13 | `../test-results/finai-plain-text/web-read-repair/web.jsonl` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 14 | `../test-results/finai-plain-text/web-read-repair/events.jsonl` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 15 | `../test-results/finai-plain-text/web-read-repair/oracle.sql` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 15 | `../test-results/finai-plain-text/web-read-repair/oracle-before.json` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 16 | `../test-results/finai-plain-text/web-read-repair/metrics.json` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 16 | `../test-results/finai-plain-text/web-read-repair/python-trace.log` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 16 | `../test-results/finai-plain-text/web-read-repair/spring-trace.log` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 38 | `../test-results/finai-plain-text/web-read-repair/A4.png` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 38 | `../test-results/finai-plain-text/web-read-repair/A9.png` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 38 | `../test-results/finai-plain-text/web-read-repair/A13.png` |
| `docs/FINAI_CHAT_V2_READ_REPAIR_LIVE_REPORT.md` | 42 | `../test-results/finai-plain-text/web-read-repair/replay-comparison.jsonl` |
| `docs/FINAI_CHAT_V2_VOICE_WEB_ACCEPTANCE_PLAN.md` | 3 | `../test-results/finai-plain-text/web-live-preflight.png` |
| `docs/FINAI_CHAT_V2_VOICE_WEB_ACCEPTANCE_PLAN.md` | 46 | `../test-results/finai-plain-text/web-live-preflight.sql` |
| `docs/FINAI_CHAT_V2_VOICE_WEB_ACCEPTANCE_PLAN.md` | 46 | `../test-results/finai-plain-text/web-live-preflight-sql.txt` |
| `docs/FINAI_CHAT_V2_VOICE_WEB_ACCEPTANCE_PLAN.md` | 46 | `../test-results/finai-plain-text/web-live-preflight-category-change.txt` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 3 | `../test-results/finai-plain-text/web-live-pilot/transcript.jsonl` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 3 | `../test-results/finai-plain-text/web-live-pilot/sql-oracle.txt` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 3 | `../test-results/finai-plain-text/web-live-pilot/sql-summary.txt` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 11 | `../test-results/finai-plain-text/web-live-pilot/browser-metrics.json` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 15 | `../test-results/finai-plain-text/web-live-pilot/A1.png` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 16 | `../test-results/finai-plain-text/web-live-pilot/A2.png` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 17 | `../test-results/finai-plain-text/web-live-pilot/A3.png` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 19 | `../test-results/finai-plain-text/web-live-pilot/reads.jsonl` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 19 | `../test-results/finai-plain-text/web-live-pilot/dispatch.jsonl` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 19 | `../test-results/finai-plain-text/web-live-pilot/python-trace.log` |
| `docs/FINAI_CHAT_V2_WEB_PILOT_REPORT.md` | 19 | `../test-results/finai-plain-text/web-live-pilot/spring-trace.log` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 9 | `../test-results/finai-plain-text/web-live-read/metrics.json` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 9 | `../test-results/finai-plain-text/web-live-read/web.json` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 9 | `../test-results/finai-plain-text/web-live-read/oracle.json` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 9 | `../test-results/finai-plain-text/web-live-read/cashflow.txt` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 36 | `../test-results/finai-plain-text/web-live-read/setup-errors.json` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 40 | `../test-results/finai-plain-text/web-live-read/dispatch.jsonl` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 41 | `../test-results/finai-plain-text/web-live-read/metrics.json` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 46 | `../test-results/finai-plain-text/web-live-read/reads.jsonl` |
| `docs/FINAI_CHAT_V2_WEB_READ_REPORT.md` | 46 | `../test-results/finai-plain-text/web-live-read/trace.log` |
| `docs/FINAI_DEMO_RUNBOOK.md` | 14 | `../test-results/finbrief-advisor-repair/web-offline.jsonl` |
| `docs/FINAI_DEMO_RUNBOOK.md` | 22 | `../test-results/finai-demo-ui/assistant-1440.png` |
| `docs/FINAI_DEMO_RUNBOOK.md` | 22 | `../test-results/finai-demo-ui/briefing-390.png` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 5 | `../test-results/finai-voice-timeline/live-existing-log.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 22 | `../test-results/finai-fastpath-ab/run.py` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 22 | `../test-results/finai-fastpath-ab/offline-rank-A-1.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 22 | `../test-results/finai-fastpath-ab/offline-rank-B-1.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 26 | `../test-results/finai-fastpath-ab/offline-rank-A-3.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 36 | `../test-results/finai-fastpath-ab/offline-summary.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 36 | `../test-results/finai-fastpath-ab/offline-rank-A-2.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 47 | `../test-results/finai-fastpath-ab/live-summary.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 47 | `../test-results/finai-fastpath-ab/live-paired-summary.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 51 | `../test-results/finai-fastpath-ab/live-rerun-summary.json` |
| `docs/FINAI_FAST_PATH_GEMINI_AB_REPORT.md` | 51 | `../test-results/finai-fastpath-ab/live-rerun-wallet-summary.json` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 41 | `/D:/DATN/test-results/finbrief-16530/provider-boundary.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 41 | `/D:/DATN/test-results/finbrief-16530/sql-oracle.json` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 41 | `/D:/DATN/test-results/finbrief-16530/web-minh-father.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 41 | `/D:/DATN/test-results/finbrief-16530/web-mai-mother.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 67 | `/D:/DATN/test-results/finbrief-16530-v2/dispatch.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 67 | `/D:/DATN/test-results/finbrief-16530-v2/web.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 67 | `/D:/DATN/test-results/finbrief-16530-v2/sql-live.json` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 67 | `/D:/DATN/test-results/finbrief-16530-v2/outputs.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 89 | `/D:/DATN/test-results/finbrief-16530-v3/web.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 89 | `/D:/DATN/test-results/finbrief-16530-v3/outputs.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 89 | `/D:/DATN/test-results/finbrief-16530-v3/budget-oracle.txt` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 89 | `/D:/DATN/test-results/finbrief-16530-v3/dispatch.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 112 | `/D:/DATN/test-results/finbrief-16530-v4/web.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 112 | `/D:/DATN/test-results/finbrief-16530-v4/outputs.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 112 | `/D:/DATN/test-results/finbrief-16530-v4/dispatch.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 112 | `/D:/DATN/test-results/finbrief-16530-v4/sql-comparison.txt` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 128 | `/D:/DATN/test-results/finbrief-16530-final/counts-oracle.txt` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 128 | `/D:/DATN/test-results/finbrief-16530-final/savings-oracle.txt` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 128 | `/D:/DATN/test-results/finbrief-16530-final/web.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 128 | `/D:/DATN/test-results/finbrief-16530-final/dispatch.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 155 | `../test-results/finbrief-16530-signoff/web.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 155 | `../test-results/finbrief-16530-signoff/outputs.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 155 | `../test-results/finbrief-16530-signoff/dispatch.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 155 | `../test-results/finbrief-16530-signoff/oracle.sql` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 155 | `../test-results/finbrief-16530-signoff/oracle.txt` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 164 | `../test-results/finbrief-16530-signoff/briefing-clock.log` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 164 | `../test-results/finbrief-16530-signoff/web.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 176 | `../test-results/finbrief-16530-signoff/matrix.log` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 206 | `../test-results/finbrief-advisor-repair/replay.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 206 | `../test-results/finbrief-advisor-repair/oracle.sql` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 206 | `../test-results/finbrief-advisor-repair/web-offline.jsonl` |
| `docs/FINAI_FINANCIAL_ADVISOR_DAILY_BRIEFING_REPORT.md` | 206 | `../test-results/finbrief-advisor-repair/dispatch.jsonl` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 37 | `../test-results/finai-knowledge-audit/system-deb9cc9b6e97.txt` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 37 | `../test-results/finai-knowledge-audit/system-318ae361dabc.txt` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 40 | `../test-results/finai-knowledge-audit/voice-offline.json` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 44 | `../test-results/finai-knowledge-audit/evidence.json` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 44 | `../test-results/finai-knowledge-audit/live-trace.jsonl` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 44 | `../test-results/finai-knowledge-audit/live-web.jsonl` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 44 | `../test-results/finai-knowledge-audit/validation-trace.jsonl` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_AUDIT.md` | 79 | `../test-results/finai-knowledge-audit/oracle.txt` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 18 | `../test-results/finai-knowledge-repair/repair-evidence.json` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 18 | `../test-results/finai-knowledge-repair/proposal-sql.txt` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 18 | `../test-results/finai-knowledge-repair/voice-offline.json` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 24 | `../test-results/finai-knowledge-repair/live-trace.jsonl` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 24 | `../test-results/finai-knowledge-repair/live-web.jsonl` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 30 | `../test-results/finai-knowledge-repair/python-final.log` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 30 | `../test-results/finai-knowledge-repair/voice-tests.log` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 30 | `../test-results/finai-knowledge-repair/matrix-baseline.log` |
| `docs/FINAI_FINANCIAL_KNOWLEDGE_REPAIR.md` | 30 | `../test-results/finai-knowledge-repair/matrix-final.log` |
| `docs/FINAI_MINIMAL_REFS_LIVE_BATCH_REPORT.md` | 42 | `../test-results/finai-refs-live/output/plan.json` |
| `docs/FINAI_MINIMAL_REFS_LIVE_BATCH_REPORT.md` | 43 | `../test-results/finai-refs-live/output/batch.jsonl` |
| `docs/FINAI_MINIMAL_REFS_LIVE_BATCH_REPORT.md` | 44 | `../test-results/finai-refs-live/output/summary.json` |
| `docs/FINAI_MINIMAL_REFS_OFFLINE_REPLAY.md` | 7 | `../test-results/finai-refs-replay/replay.py` |
| `docs/FINAI_MINIMAL_REFS_OFFLINE_REPLAY.md` | 7 | `../test-results/finai-refs-replay/results.json` |
| `docs/FINAI_MINIMAL_REFS_OFFLINE_REPLAY.md` | 72 | `../test-results/finai-refs-replay/results.json` |
| `docs/FINAI_MINIMAL_REFS_OFFLINE_REPLAY.md` | 72 | `../test-results/finai-refs-acceptance/matrix.json` |
| `docs/FINAI_MINIMAL_REFS_RUNTIME_GATE.md` | 39 | `../test-results/finai-refs-replay/runtime-results.json` |
| `docs/FINAI_MINIMAL_REFS_RUNTIME_GATE.md` | 40 | `../test-results/finai-refs-gate/authorization.json` |
| `docs/FINAI_MINIMAL_REFS_RUNTIME_GATE.md` | 41 | `../test-results/finai-refs-gate/write-matrix.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 36 | `../test-results/finai-plain-text/matrix-admission-limited.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 50 | `../test-results/finai-plain-text/replay.json` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 50 | `../test-results/finai-plain-text/conversation.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 50 | `../test-results/finai-plain-text/matrix.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 50 | `../test-results/finai-plain-text/counts.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 50 | `../test-results/finai-plain-text/voice.json` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 56 | `../test-results/finai-plain-text/local-voice-handshake.json` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 74 | `../test-results/finai-plain-text/local-conversation.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 74 | `../test-results/finai-plain-text/local-matrix.jsonl` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 74 | `../test-results/finai-plain-text/local-security.json` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 74 | `../test-results/finai-plain-text/local-voice-stub.json` |
| `docs/FINAI_PLAIN_TEXT_OFFLINE_ACCEPTANCE.md` | 78 | `../test-results/finai-plain-text/replay.json` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 41 | `../test-results/finai-plain-text/request-0125/read-complete.json` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 41 | `../test-results/finai-plain-text/request-0125/sql-oracle.csv` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 42 | `../test-results/finai-plain-text/request-0125/before.jsonl` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 42 | `../test-results/finai-plain-text/request-0125/after.jsonl` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 43 | `../test-results/finai-plain-text/request-0125/after-web.yml` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 43 | `../test-results/finai-plain-text/request-0125/publication-check.json` |
| `docs/FINAI_REQUEST_0125_TRACE.md` | 43 | `../test-results/finai-plain-text/request-0125/after-trace.log` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 66 | `../test-results/finai-router-audit/fixture.json` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 66 | `../test-results/finai-router-audit/benchmark.py` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 66 | `../test-results/finai-router-audit/baseline.json` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 66 | `../test-results/finai-router-audit/metrics.json` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 130 | `../test-results/finai-knowledge-repair/matrix-final.log` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 131 | `../test-results/finai-knowledge-repair/matrix-final.log` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 132 | `../test-results/finai-knowledge-repair/matrix-final.log` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 138 | `../test-results/finai-router-audit/live.py` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 138 | `../test-results/finai-router-audit/live-sample.json` |
| `docs/FINAI_ROUTER_ARCHITECTURE_AUDIT.md` | 138 | `../test-results/finai-router-audit/live-comparison.json` |
| `docs/FINAI_VOICE_PHASE_3_DESIGN.md` | 15 | `../pfm-ai-service/voice_tts.py` |
| `docs/FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md` | 33 | `../test-results/speechify-an-nhien-acceptance/` |
| `docs/FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md` | 33 | `../test-results/speechify-an-nhien-acceptance/long-with-marks.wav` |
| `docs/FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md` | 50 | `../test-results/speechify-an-nhien-acceptance/web-voice-pcm.png` |
| `docs/FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md` | 56 | `../test-results/speechify-an-nhien-acceptance/an-nhien-08.wav` |
| `docs/FINAI_VOICE_TEXT_LATENCY_INVESTIGATION.md` | 23 | `../test-results/finai-voice-timeline/spring-clone-only.patch` |
| `docs/FINAI_VOICE_TEXT_LATENCY_INVESTIGATION.md` | 107 | `../test-results/finai-voice-timeline/paired-timelines.json` |
| `docs/FINAI_VOICE_TEXT_LATENCY_INVESTIGATION.md` | 108 | `../test-results/finai-voice-timeline/live-existing-log.json` |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | 15 | `../test-results/finai-write-resume/before-selection-trace.txt` |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | 26 | `../test-results/finai-write-resume/browser-sql.txt` |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | 26 | `../test-results/finai-write-resume/browser.json` |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | 26 | `../test-results/finai-write-resume/web-proposal.png` |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | 26 | `../test-results/finai-write-resume/voice-proposal.png` |
| `docs/FINAI_WRITE_MULTITURN_LOCAL_REPORT.md` | 30 | `../test-results/finai-write-resume/matrix.jsonl` |

</details>

Đề xuất cấu trúc tài liệu sau khi PO duyệt gồm **docs/architecture/**, **docs/business/**, **docs/api/**, **docs/database/**, **docs/deployment/**, **docs/security/**, **docs/acceptance/**, **docs/thesis/** và **docs/archive/**. README dẫn đến một trang hiện hành cho mỗi chủ đề. Giữ bản gốc của hồ sơ phase và báo cáo mất artifact, lập chỉ mục từ acceptance đến evidence đã xác minh. Có thể hợp nhất hướng dẫn triển khai bị lặp và các phần diễn giải kiến trúc khi chủ tài liệu chọn phiên bản hiện hành. Các bản plan, ghi chú AI, bản nháp trùng và snapshot chỉ thành ứng viên xóa sau khi kiểm tra nội dung, liên kết và khả năng rollback. Mục tiêu số file Markdown giảm để mở.

**DOC-02 · E.** Các liên kết thiếu trong **backend/docs/09-chien-luoc-bao-mat.md:845**, **backend/docs/api/03-accounts-api.md:676** và **backend/docs/api/README.md:55,298,356** có thể do đổi tên, thiếu artifact hoặc target chưa từng được thêm. Bằng chứng là target tương đối không tồn tại trong scan. Rủi ro mất chỉ dẫn bảo mật/API. Đối chiếu ERD hoặc route/schema trước khi cập nhật link và xác minh qua trình kiểm tra link nội bộ.

## 12. Test, Docker và cấu hình

- **Backend.** Unit/integration/acceptance nằm dưới **backend/src/test/** và điều phối qua Maven Surefire. Có FinanceApplicationTests, nhóm auth, transaction, budget, goal, group, OCR và FinAI. Class chạy trực tiếp như FinAiWriteAcceptance có thể cần môi trường/fixture riêng. Bảo toàn hồ sơ test và test resources.
- **Python/OCR.** FinAI có test module theo gateway, action, plan, policy, evidence, analysis core, advisor và Voice. OCR có extractor/pipeline và corpus/demo. Benchmark như **benchmark_ai.py** và **benchmark_ai_gateway.py** cần nhận diện đường gọi provider/DB trước khi chạy.
- **E2E và phục hồi.** **tests/finai-connection.spec.ts**, **tests/finai-error-contract.spec.ts**, **tests/finai-acceptance/**, **tests/finai-p0/**, **tests/finai-p1/**, **tests/finai-security/**, **tests/finai-voice/** có fixture, replay và harness. **acceptance-finai/harness/**, **evidence/**, **recovered/** và **tools/** có artifact và dữ liệu phục hồi. Phụ lục test liệt kê các file cấu hình và nhóm script; không suy ra fixture đã chạy từ sự tồn tại của file.
- **Triển khai.** **docker-compose.yml**, **docker-compose.prod.yml**, **docker-compose.demo.yml**, **docker-compose.demo.local.yml**, **docker-compose.voice.local.yml** cùng Dockerfile Java/Python/OCR/Web và **nginx/nginx.conf**, **nginx/demo-local.conf**, **nginx/trusted-proxies.conf**, **nginx/voice-demo-local.conf** có vai trò riêng. Compose release/harness phụ thuộc thứ tự override, tên service, image/tag, bind mount, volume, health và ingress. Các profile, scheduler flags, gateway, upload và model persist cần xét khi đổi cấu hình. Giữ **database/demo-seed/** và kiểm tra deploy docs tương ứng.
- **Gitignore/artefact.** Git ignore thư mục generated theo pattern nhưng file đã track vẫn ở index. So lại **.gitignore** và dockerignore từng context. Giữ cơ sở dữ liệu, backup, snapshot, tài nguyên demo/local, Docker image và volume chưa rõ nguồn gốc. QA-01 và INF-01 đặt điều kiện cho cleanup sau này.

## 13. Thành phần bắt buộc giữ

Security, JWT, scope, idempotency, ghi nhận audit/retention, READ evidence và verifier, final authorization, proposal/confirm/cancel, phân quyền user/group/child/OCR, scheduler và realtime, lịch sử Flyway và schema rollback, cấu hình chính/prod/demo/voice, ảnh/model OCR, kho evidence, fixture, snapshot và backup. Kèm bộ doc kiến trúc/nghiệp vụ/bảo mật, hướng dẫn triển khai, tài liệu đồ án và báo cáo nghiệm thu lịch sử. Các wrapper/alias còn công bố cần kế hoạch chuyển khách hàng trước khi ngừng.

## 14. Ước tính theo bằng chứng

**PY-01** có thể giảm **1.459 file Git** và **19.164.736 byte (18,28 MiB)** khỏi checkout được phân phối, dựa trên file hiện có trong index dưới pfm-ai-service/venv. **BE-05** và **PY-03** giảm thêm bốn dòng import, tổng 173 byte theo line ending hiện tại. File staged bỏ bytecode được ghi nhận riêng. Các nhóm B/C/E chưa có cam kết giảm LOC.

File staged delete đã được phiên khác cập nhật và nằm ngoài phần giảm mới. Dung lượng cơ hội của build/cache là dung lượng tồn tại trên đĩa theo thống kê, vì vậy chưa chuyển thành con số cleanup cam kết. Xóa file khỏi index trong commit tương lai làm sạch cây mới, lịch sử Git và object cũ vẫn cần bảo toàn. Refactor chủ yếu giảm trách nhiệm trên mỗi file; LOC tổng có thể tăng nếu phải giữ adapter tương thích.

## 15. Kế hoạch cleanup theo đợt

| Đợt sau PO | Phạm vi | Điều kiện kết thúc |
|---|---|---|
| 0 | Chốt bản Phase 4 và kiểm kê harness/evidence, xác nhận đường dẫn release và rollback. | Baseline source, artifact hash, thư mục output riêng, no-overlap với phiên song song. |
| 1 | Tách venv/class bytecode khỏi cây source và chuẩn hóa ignore/build context; sửa liên kết có đích đã xác minh. | Clean checkout tạo lại môi trường, build/test tương đương; rollback có sẵn, không bỏ bằng chứng. |
| 2 | Ứng viên B ở DTO, enum, dependency Expo/Maven; chỉ một tiểu phạm vi mỗi commit. | DI/OpenAPI/client parity, test module, cài đặt mới và xác minh deploy. |
| 3 | Refactor group/transaction và contract Web/Mobile, rồi FinAI/analytics sau parity. | Snapshot contract, golden fixtures, negative tests quyền, latency/voice, WRITE và rollback. |
| 4 | Deprecation alias/API, phụ thuộc legacy, database có owner riêng. | Kế hoạch migrate consumer, số liệu sử dụng và clone rehearsal. DDL có review độc lập. |

## 16. Rủi ro và rollback

Chốt mốc source bằng Git và lưu patch đang làm việc ở nơi được chủ phiên phê duyệt trước mỗi đợt. Đợt sau chia commit nhỏ, có manifest file và image digest, Compose override theo thứ tự, backup DB có kiểm tra restore và bảng liên kết evidence. Đối với thay đổi app, khôi phục commit/image đã ghi nhận và đối chiếu health, API/version, quyền, OCR, Voice, scheduler. Đối với schema, lên phương án forward fix hoặc restore theo RPO có duyệt trên clone; không sửa checksum migration lịch sử. Nếu test Docker được phép ở đợt sau, dùng project riêng và thu hồi đúng container/network/volume/image theo manifest lần chạy. Ưu tiên bảo toàn snapshot, ảnh OCR, backup và demo đang dùng.

## 17. Audit lại sau FinAI Phase 4

Ưu tiên **action_agent.py**, **finai_conversation.py**, **finai_intent_policy.py**, **finai_analysis/**, advisor/recipes/publication/claims/read safety, gateway và Voice. Ở Spring, audit lại **modules/finai/**, **modules/voice/**, Daily Briefing, security/error mapping, và account/budget/debt/group/transaction query hoặc DTO đã thay đổi. Trên Web/Mobile, xem lại API errors, action card, assistant layout, native Voice, notification/Daily Briefing và routes. Đối chiếu V87/V88 với PowerShell/Compose harness, test artifacts, **acceptance-finai/** và test mới. Xác nhận deployed manifest và hash khi PO cho phép. Các mục đề xuất liên quan vùng này là tạm thời cho tới khi snapshot Phase 4 ổn định.

Đối chiếu trên tập file sửa so với HEAD và file untracked chưa ignore từ **2026-12-18 17:20:43 UTC** đến **2026-12-18 17:22:42 UTC**. So SHA-256 rút gọn cho file dưới 8 MB và kích thước/mtime cho file lớn. Quét đầu turn ghi 10 bytecode đã staged delete và working tree có sẵn thay đổi. Mốc dấu vân tay bắt đầu sau lần đọc trạng thái Git đầu tiên. Các file ignored không nằm trong phép so này. Không suy ra người sửa từ metadata. Các đường dẫn dưới đây nằm trong vùng harness/evidence Phase 4 và cần kiểm lại sau phiên đó.

| Đường dẫn | Biến động quan sát được |
| --- | --- |
| `acceptance-finai/evidence/p4-clone/oracle-p4.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/s36-p4.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/s36-pre-p4-same-db.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/seed-analysis-edge.py.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/seed-analysis-edge2.py.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/seed-large.py.out` | Có thêm file |
| `acceptance-finai/harness/finai-defect-repair/clone/oracle-p4.json` | Có thêm file |
| `acceptance-finai/harness/finai-defect-repair/clone/resources-created.txt` | File thay đổi |
| `acceptance-finai/harness/finai-defect-repair/clone/scenarios36-p4.json` | Có thêm file |
| `acceptance-finai/harness/finai-defect-repair/clone/scenarios36-pre-p4-now.json` | Có thêm file |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-analysis-edge.log.json` | Có thêm file |

Mốc cuối ghi nhận **837** đường dẫn trong tập thay đổi. **92** đường dẫn thay đổi liên quan đến file đã theo dõi hoặc đã xóa. Untracked theo thư mục gồm `acceptance-finai` (435), `backend` (35), `backups` (8), `docker-compose.voice.local.yml` (1), `docs` (96), `frontend-app` (3), `frontend-web` (6), `nginx` (1), `pfm-ai-service` (70), `tests` (90). Danh sách chi tiết dưới đây ưu tiên source, migration và test đang ảnh hưởng đến kết luận. Các artifact nghiệm thu mới nêu ở bảng trên.

<details>
<summary>File tracked có thay đổi hoặc đã xóa tại mốc cuối</summary>

- `.env.example`
- `.gitignore`
- `backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java`
- `backend/src/main/java/com/finance/finance/common/exception/GlobalExceptionHandler.java`
- `backend/src/main/java/com/finance/finance/common/repository/IdempotencyKeyRepository.java`
- `backend/src/main/java/com/finance/finance/common/security/JwtAuthenticationFilter.java`
- `backend/src/main/java/com/finance/finance/modules/account/repository/AccountRepository.java`
- `backend/src/main/java/com/finance/finance/modules/account/service/AccountService.java`
- `backend/src/main/java/com/finance/finance/modules/analytics/client/AiAnalyticsClient.java`
- `backend/src/main/java/com/finance/finance/modules/budget/dto/request/CreateBudgetRequest.java`
- `backend/src/main/java/com/finance/finance/modules/budget/dto/response/BudgetListResponse.java`
- `backend/src/main/java/com/finance/finance/modules/budget/repository/BudgetRepository.java`
- `backend/src/main/java/com/finance/finance/modules/budget/service/BudgetService.java`
- `backend/src/main/java/com/finance/finance/modules/debt/dto/response/SummaryResponse.java`
- `backend/src/main/java/com/finance/finance/modules/debt/entity/Debt.java`
- `backend/src/main/java/com/finance/finance/modules/debt/repository/DebtRepository.java`
- `backend/src/main/java/com/finance/finance/modules/debt/service/DebtService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java`
- `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java`
- `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java`
- `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java`
- `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java`
- `backend/src/main/java/com/finance/finance/modules/group/dto/response/ChildWalletResponse.java`
- `backend/src/main/java/com/finance/finance/modules/group/repository/ChildWalletRepository.java`
- `backend/src/main/java/com/finance/finance/modules/group/service/ChildManagementService.java`
- `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletService.java`
- `backend/src/main/java/com/finance/finance/modules/transaction/dto/response/TransactionListResponse.java`
- `backend/src/main/java/com/finance/finance/modules/transaction/dto/response/TransactionSummaryResponse.java`
- `backend/src/main/java/com/finance/finance/modules/transaction/repository/TransactionRepository.java`
- `backend/src/main/java/com/finance/finance/modules/transaction/service/TransactionService.java`
- `backend/src/test/java/com/finance/finance/FinAiWriteAcceptance.java`
- `backend/src/test/java/com/finance/finance/FinanceApplicationTests.java`
- `backend/src/test/java/com/finance/finance/modules/budget/service/BudgetServiceTest.java`
- `backend/src/test/java/com/finance/finance/modules/finai/client/FinAiAgentClientTest.java`
- `backend/src/test/java/com/finance/finance/modules/finai/service/FinAiActionServiceTest.java`
- `backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiToolExecutorTest.java`
- `backend/src/test/java/com/finance/finance/modules/goal/service/GoalServiceCreationAndProgressTest.java`
- `backend/src/test/java/com/finance/finance/modules/group/service/ChildManagementServiceAuthorizationTest.java`
- `docker-compose.demo.local.yml`
- `docker-compose.prod.yml`
- `docker-compose.yml`
- `frontend-app/App.tsx`
- `frontend-app/app.json`
- `frontend-app/package-lock.json`
- `frontend-app/package.json`
- `frontend-app/src/modules/accounts/screen/AccountsScreen.tsx`
- `frontend-app/src/modules/ai-assistant/api/aiHttpError.ts`
- `frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts`
- `frontend-app/src/modules/ai-assistant/components/FinAiActionCard.tsx`
- `frontend-app/src/modules/ai-assistant/screen/AiAssistantScreen.tsx`
- `frontend-app/src/modules/budget/api/budgetApi.ts`
- `frontend-app/src/modules/group/api/groupApi.ts`
- `frontend-app/src/modules/group/components/kid-wallet/ChildWalletDetailModal.tsx`
- `frontend-app/src/modules/group/components/kid-wallet/KidWalletTab.tsx`
- `frontend-app/src/modules/notifications/screen/NotificationsScreen.tsx`
- `frontend-web/Dockerfile.prod`
- `frontend-web/src/App.tsx`
- `frontend-web/src/modules/account-management/screen/AccountManagementScreen.tsx`
- `frontend-web/src/modules/ai-assistant/api/aiHttpError.ts`
- `frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts`
- `frontend-web/src/modules/ai-assistant/components/FinAiActionCard.tsx`
- `frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.css`
- `frontend-web/src/modules/ai-assistant/screen/AIAssistantScreen.tsx`
- `frontend-web/src/modules/budget-management/screen/BudgetManagementScreen.tsx`
- `frontend-web/src/modules/dashboard/screen/DashboardScreen.tsx`
- `frontend-web/src/modules/group/api/groupApi.ts`
- `frontend-web/src/modules/group/components/fund/GroupOverviewHeaderAndPeriod.tsx`
- `frontend-web/src/modules/group/screen/GroupManagementScreen.tsx`
- `frontend-web/vite.config.ts`
- `nginx/nginx.conf`
- `pfm-ai-service/Dockerfile`
- `pfm-ai-service/action_agent.py`
- `pfm-ai-service/action_dialog.py`
- `pfm-ai-service/ai_gateway.py`
- `pfm-ai-service/anomaly_engine.py`
- `pfm-ai-service/behavior_engine.py`
- `pfm-ai-service/chat_guard.py`
- `pfm-ai-service/gateway_ops.py`
- `pfm-ai-service/gemini_models.py`
- `pfm-ai-service/main.py`
- `pfm-ai-service/requirements.txt`
- `pfm-ai-service/test_action_agent.py`
- `pfm-ai-service/test_ai_analytics.py`
- `pfm-ai-service/test_ai_gateway.py`
- `pfm-ai-service/test_finai_connection.py`
- `tests/finai-connection.spec.ts`
- `tests/finai-error-contract.spec.ts`

</details>

<details>
<summary>Source và test untracked thuộc backend, hai frontend và FinAI cần xem lại</summary>

- `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java`
- `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingScheduling.java`
- `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java`
- `backend/src/main/java/com/finance/finance/modules/analytics/service/FinancialAnalysisDataService.java`
- `backend/src/main/java/com/finance/finance/modules/analytics/service/FinancialSnapshotService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/client/FinAiIntentContext.java`
- `backend/src/main/java/com/finance/finance/modules/finai/dto/FinAiPublicError.java`
- `backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadReceiptService.java`
- `backend/src/main/java/com/finance/finance/modules/finai/security/FinAiReadResourceRefs.java`
- `backend/src/main/java/com/finance/finance/modules/finai/service/FinAiVoiceDecision.java`
- `backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiReadEvidence.java`
- `backend/src/main/java/com/finance/finance/modules/group/service/ChildWalletAccess.java`
- `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java`
- `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java`
- `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql`
- `backend/src/main/resources/db/migration/V88__daily_financial_briefing_content.sql`
- `frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx`
- `frontend-app/src/modules/ai-assistant/voice/voiceTransport.ts`
- `frontend-app/src/modules/notifications/screen/DailyBriefing.tsx`
- `frontend-web/src/modules/ai-assistant/voice/finaiVoice.css`
- `frontend-web/src/modules/ai-assistant/voice/voiceCapture.worklet.js`
- `frontend-web/src/modules/ai-assistant/voice/voiceTransport.ts`
- `frontend-web/src/modules/ai-assistant/voice/webVoice.tsx`
- `frontend-web/src/modules/financial-briefing/DailyBriefing.css`
- `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx`
- `pfm-ai-service/daily_briefing.py`
- `pfm-ai-service/finai_advice.py`
- `pfm-ai-service/finai_advisor.py`
- `pfm-ai-service/finai_analysis/__init__.py`
- `pfm-ai-service/finai_analysis/budget.py`
- `pfm-ai-service/finai_analysis/forecast.py`
- `pfm-ai-service/finai_analysis/foundation.py`
- `pfm-ai-service/finai_analysis/health.py`
- `pfm-ai-service/finai_analysis/model.py`
- `pfm-ai-service/finai_analysis/risk.py`
- `pfm-ai-service/finai_analysis/robust.py`
- `pfm-ai-service/finai_analysis/scenario.py`
- `pfm-ai-service/finai_analysis/select.py`
- `pfm-ai-service/finai_analysis/spending.py`
- `pfm-ai-service/finai_analysis/strategy.py`
- `pfm-ai-service/finai_analysis/verify.py`
- `pfm-ai-service/finai_claims.py`
- `pfm-ai-service/finai_conversation.py`
- `pfm-ai-service/finai_evidence.py`
- `pfm-ai-service/finai_general_templates.py`
- `pfm-ai-service/finai_intent_context.py`
- `pfm-ai-service/finai_intent_policy.py`
- `pfm-ai-service/finai_p0_trace.py`
- `pfm-ai-service/finai_planning.py`
- `pfm-ai-service/finai_publication.py`
- `pfm-ai-service/finai_read_safety.py`
- `pfm-ai-service/finai_recipes.py`
- `pfm-ai-service/finai_typed_reply.py`
- `pfm-ai-service/guard_contrast_cases.py`
- `pfm-ai-service/models/silero-LICENSE`
- `pfm-ai-service/models/silero-v6.2.2.onnx`
- `pfm-ai-service/models/silero-v6.2.2.sha256`
- `pfm-ai-service/requirements-voice.txt`
- `pfm-ai-service/test_daily_briefing.py`
- `pfm-ai-service/test_finai_26_tools.py`
- `pfm-ai-service/test_finai_advisor_integration.py`
- `pfm-ai-service/test_finai_advisor_planning.py`
- `pfm-ai-service/test_finai_analysis_core.py`
- `pfm-ai-service/test_finai_answer_quality.py`
- `pfm-ai-service/test_finai_defect_repair.py`
- `pfm-ai-service/test_finai_final_acceptance.py`
- `pfm-ai-service/test_finai_final_perf.py`
- `pfm-ai-service/test_finai_guard_subject.py`
- `pfm-ai-service/test_finai_intent_policy.py`
- `pfm-ai-service/test_finai_p0_trace.py`
- `pfm-ai-service/test_finai_phase6.py`
- `pfm-ai-service/test_finai_phase61.py`
- `pfm-ai-service/test_finai_security_conversation.py`
- `pfm-ai-service/test_finai_security_repair.py`
- `pfm-ai-service/test_finai_write_gate.py`
- `pfm-ai-service/voice_admission.py`
- `pfm-ai-service/voice_chat.py`
- `pfm-ai-service/voice_normalization.py`
- `pfm-ai-service/voice_session_auth.py`
- `pfm-ai-service/voice_settings.py`
- `pfm-ai-service/voice_speechify.py`
- `pfm-ai-service/voice_stt.py`
- `pfm-ai-service/voice_vad.py`
- `pfm-ai-service/voice_ws.py`
- `pfm-ai-service/write_contrast_cases.py`

</details>




Lần đối chiếu chốt lúc **2026-12-18 17:25:04 UTC** gồm **847** đường dẫn. So với mốc dấu vân tay đầu, **25** đường dẫn thêm, ra khỏi tập so sánh hoặc đổi nội dung/metadata. Có **217** file mang mtime sau mốc trung gian, trong đó nhiều file harness được ghi lại đồng loạt. Mtime riêng không chứng minh nội dung đổi. Biến động trong cả hai bảng thuộc khu vực evidence/harness/khôi phục; không dùng chúng để suy luận source runtime đã đổi.

<details>
<summary>Biến động theo nội dung hoặc trạng thái đến mốc chốt</summary>

| Đường dẫn | Biến động |
| --- | --- |
| `acceptance-finai/PROVENANCE.json` | File thay đổi |
| `acceptance-finai/evidence/p4-clone/NOTE-s36.txt` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/oracle-p4.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/oracle-p4.json` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/resources-created.txt` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/scenarios36-p4.json` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/scenarios36-pre-p4-now.json` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/scenarios36-pre-p4.json` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/seed-analysis-edge.log.json` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/s36-p4-fixed-script.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/s36-p4.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/s36-pre-p4-fixed-script.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/s36-pre-p4-same-db.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/seed-analysis-edge.py.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/seed-analysis-edge2.py.out` | Có thêm file |
| `acceptance-finai/evidence/p4-clone/seed-large.py.out` | Có thêm file |
| `acceptance-finai/harness/finai-advisor-integration/live/cases-adv.json` | Có thêm file |
| `acceptance-finai/harness/finai-advisor-integration/live/probe_adv.py` | Có thêm file |
| `acceptance-finai/harness/finai-advisor-integration/s36.json` | Có thêm file |
| `acceptance-finai/harness/finai-defect-repair/clone/resources-created.txt` | Ra khỏi tập thay đổi Git |
| `acceptance-finai/harness/finai-defect-repair/clone/scenarios36p3.py` | File thay đổi |
| `acceptance-finai/harness/finai-final/live/findef.advisor.yml` | File thay đổi |
| `acceptance-finai/harness/finai-final/live/probe_adv.py` | Có thêm file |
| `acceptance-finai/recovered/PROVENANCE.assembled-v3a.json` | Có thêm file |
| `acceptance-finai/tools/rebuild_scenarios36p3.py` | Có thêm file |

</details>

<details>
<summary>Đường dẫn có thời điểm ghi mới sau mốc trung gian</summary>

- `acceptance-finai/PROVENANCE.json`
- `acceptance-finai/evidence/p4-clone/NOTE-s36.txt`
- `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/scenarios36-p4.json`
- `acceptance-finai/evidence/p4-clone/runtime-from-harness/finai-defect-repair/clone/scenarios36-pre-p4.json`
- `acceptance-finai/evidence/p4-clone/s36-p4-fixed-script.out`
- `acceptance-finai/evidence/p4-clone/s36-pre-p4-fixed-script.out`
- `acceptance-finai/harness/finai-26-tools/compose.r5.yml`
- `acceptance-finai/harness/finai-26-tools/execute26.py`
- `acceptance-finai/harness/finai-26-tools/final-run.sh`
- `acceptance-finai/harness/finai-26-tools/fixture26.py`
- `acceptance-finai/harness/finai-26-tools/live26.py`
- `acceptance-finai/harness/finai-26-tools/matrix26.py`
- `acceptance-finai/harness/finai-26-tools/mt26.py`
- `acceptance-finai/harness/finai-26-tools/release/compose.1116.yml`
- `acceptance-finai/harness/finai-26-tools/release/dockerfile`
- `acceptance-finai/harness/finai-26-tools/release/rollback.1116.yml`
- `acceptance-finai/harness/finai-26-tools/release/smoke.py`
- `acceptance-finai/harness/finai-26-tools/reset.sh`
- `acceptance-finai/harness/finai-26-tools/run-execute.sh`
- `acceptance-finai/harness/finai-advisor-integration/live/answers-review.md`
- `acceptance-finai/harness/finai-advisor-integration/live/cases-adv.json`
- `acceptance-finai/harness/finai-advisor-integration/live/collect.py`
- `acceptance-finai/harness/finai-advisor-integration/live/findef.advisor.yml`
- `acceptance-finai/harness/finai-advisor-integration/live/grades.json`
- `acceptance-finai/harness/finai-advisor-integration/live/probe_adv.py`
- `acceptance-finai/harness/finai-advisor-integration/rollback/reconstruct.py`
- `acceptance-finai/harness/finai-advisor-integration/route36.py`
- `acceptance-finai/harness/finai-advisor-integration/s36.json`
- `acceptance-finai/harness/finai-analysis-core/release/finance-analysis-r4.jar.sha256`
- `acceptance-finai/harness/finai-answer-quality/plain-aq/plain_gate_fixture.py`
- `acceptance-finai/harness/finai-defect-repair/clone/analysis_perf.py`
- `acceptance-finai/harness/finai-defect-repair/clone/analysis_probe.py`
- `acceptance-finai/harness/finai-defect-repair/clone/analyze60.py`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-aq.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-live-defect-r2.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-live-defect.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-live-final.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-live-r2.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-live-r3a.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases-live-r3b.json`
- `acceptance-finai/harness/finai-defect-repair/clone/cases60.json`
- `acceptance-finai/harness/finai-defect-repair/clone/compose60.py`
- `acceptance-finai/harness/finai-defect-repair/clone/d1.py`
- `acceptance-finai/harness/finai-defect-repair/clone/dbg2.py`
- `acceptance-finai/harness/finai-defect-repair/clone/dbg3.py`
- `acceptance-finai/harness/finai-defect-repair/clone/drive61.py`
- `acceptance-finai/harness/finai-defect-repair/clone/findef.override.yml`
- `acceptance-finai/harness/finai-defect-repair/clone/findef.regress-aq.yml`
- `acceptance-finai/harness/finai-defect-repair/clone/findef.regress.yml`
- `acceptance-finai/harness/finai-defect-repair/clone/g1.py`
- `acceptance-finai/harness/finai-defect-repair/clone/g2.py`
- `acceptance-finai/harness/finai-defect-repair/clone/g3.py`
- `acceptance-finai/harness/finai-defect-repair/clone/g4.py`
- `acceptance-finai/harness/finai-defect-repair/clone/l04replay.py`
- `acceptance-finai/harness/finai-defect-repair/clone/l10replay-r3.py`
- `acceptance-finai/harness/finai-defect-repair/clone/l10replay.py`
- `acceptance-finai/harness/finai-defect-repair/clone/l12replay.py`
- `acceptance-finai/harness/finai-defect-repair/clone/lib.py`
- `acceptance-finai/harness/finai-defect-repair/clone/member-bao.sql`
- `acceptance-finai/harness/finai-defect-repair/clone/reset.sh`
- `acceptance-finai/harness/finai-defect-repair/clone/run-all.sh`
- `acceptance-finai/harness/finai-defect-repair/clone/run-execute-p4.sh`
- `acceptance-finai/harness/finai-defect-repair/clone/run-execute.sh`
- `acceptance-finai/harness/finai-defect-repair/clone/run60.sh`
- `acceptance-finai/harness/finai-defect-repair/clone/scenarios36.py`
- `acceptance-finai/harness/finai-defect-repair/clone/scenarios36p3.py`
- `acceptance-finai/harness/finai-defect-repair/clone/seed-alert.py`
- `acceptance-finai/harness/finai-defect-repair/clone/seed-analysis-edge.py`
- `acceptance-finai/harness/finai-defect-repair/clone/seed-analysis-edge2.py`
- `acceptance-finai/harness/finai-defect-repair/clone/seed-family.py`
- `acceptance-finai/harness/finai-defect-repair/clone/seed-large.py`
- `acceptance-finai/harness/finai-defect-repair/clone/sql_oracle.py`
- `acceptance-finai/harness/finai-defect-repair/clone/verify60.py`
- `acceptance-finai/harness/finai-defect-repair/diag/reread.py`
- `acceptance-finai/harness/finai-defect-repair/offline/dbg.py`
- `acceptance-finai/harness/finai-defect-repair/offline/mprobe.py`
- `acceptance-finai/harness/finai-defect-repair/release/compose.1116.defect.yml`
- `acceptance-finai/harness/finai-defect-repair/release/py-image/dockerfile`
- `acceptance-finai/harness/finai-defect-repair/release/rollback/readme.txt`
- `acceptance-finai/harness/finai-defect-repair/suites-r1/summary.txt`
- `acceptance-finai/harness/finai-final-perf/clone/cases-live-final.json`
- `acceptance-finai/harness/finai-final-perf/clone/cases-live-r2.json`
- `acceptance-finai/harness/finai-final-perf/clone/cases-live-r3a.json`
- `acceptance-finai/harness/finai-final-perf/clone/cases-live-r3b.json`
- `acceptance-finai/harness/finai-final-perf/clone/dbg2.py`
- `acceptance-finai/harness/finai-final-perf/clone/dbg3.py`
- `acceptance-finai/harness/finai-final-perf/clone/l04replay.py`
- `acceptance-finai/harness/finai-final-perf/clone/l10replay-r3.py`
- `acceptance-finai/harness/finai-final-perf/clone/l10replay.py`
- `acceptance-finai/harness/finai-final-perf/clone/l12replay.py`
- `acceptance-finai/harness/finai-final-perf/clone/member-bao.sql`
- `acceptance-finai/harness/finai-final-perf/gemini-ledger.md`
- `acceptance-finai/harness/finai-final-perf/notes.md`
- `acceptance-finai/harness/finai-final-perf/release/be-image/dockerfile`
- `acceptance-finai/harness/finai-final-perf/release/check-final.py`
- `acceptance-finai/harness/finai-final-perf/release/compose.1116.final.yml`
- `acceptance-finai/harness/finai-final-perf/release/py-image/dockerfile`
- `acceptance-finai/harness/finai-final-perf/release/rollback/compose.r1-python.yml`
- `acceptance-finai/harness/finai-final-perf/release/rollback/compose.r2-isolated.yml`
- `acceptance-finai/harness/finai-final-perf/release/smoke1116.py`
- `acceptance-finai/harness/finai-final-perf/springtest/resources.txt`
- `acceptance-finai/harness/finai-final-perf/tools/nlsum.py`
- `acceptance-finai/harness/finai-final-perf/tools/routeprobe.py`
- `acceptance-finai/harness/finai-final-perf/tools/router-d.txt`
- `acceptance-finai/harness/finai-final-perf/tools/router-d6.txt`
- `acceptance-finai/harness/finai-final-perf/tools/trace1.py`
- `acceptance-finai/harness/finai-final/clone/run-p4.sh`
- `acceptance-finai/harness/finai-final/gateway/retry_audit.py`
- `acceptance-finai/harness/finai-final/harness/build_script.py`
- `acceptance-finai/harness/finai-final/inproc/core.py`
- `acceptance-finai/harness/finai-final/inproc/inproc.py`
- `acceptance-finai/harness/finai-final/live/collect.py`
- `acceptance-finai/harness/finai-final/live/drive_adv.py`
- `acceptance-finai/harness/finai-final/live/findef.advisor.yml`
- `acceptance-finai/harness/finai-final/live/probe_adv.py`
- `acceptance-finai/harness/finai-local-handover/check-release.py`
- `acceptance-finai/harness/finai-local-handover/dockerfile`
- `acceptance-finai/harness/finai-local-handover/smoke.py`
- `acceptance-finai/harness/finai-phase6-1/clone/cases-live2.json`
- `acceptance-finai/harness/finai-phase6-1/clone/drive61.py`
- `acceptance-finai/harness/finai-phase6-1/clone/finp61.override.yml`
- `acceptance-finai/harness/finai-phase6-1/clone/finp61.regress.yml`
- `acceptance-finai/harness/finai-phase6-1/clone/live61.py`
- `acceptance-finai/harness/finai-phase6-1/clone/probe61.py`
- `acceptance-finai/harness/finai-phase6-1/clone/proj.py`
- `acceptance-finai/harness/finai-phase6-1/clone/reset.sh`
- `acceptance-finai/harness/finai-phase6-1/clone/run-all.sh`
- `acceptance-finai/harness/finai-phase6-1/clone/run-execute.sh`
- `acceptance-finai/harness/finai-phase6-1/clone/tmp/proj.py`
- `acceptance-finai/harness/finai-phase6-1/g1.txt`
- `acceptance-finai/harness/finai-phase6-1/groups5.txt`
- `acceptance-finai/harness/finai-phase6-1/p61-dev.jsonl`
- `acceptance-finai/harness/finai-phase6-1/p61-holdout.jsonl`
- `acceptance-finai/harness/finai-phase6-1/release/compose.1116.yml`
- `acceptance-finai/harness/finai-phase6-1/release/dockerfile`
- `acceptance-finai/harness/finai-phase6-1/release/rollback.1116.yml`
- `acceptance-finai/harness/finai-phase6-1/route.py`
- `acceptance-finai/harness/finai-phase6/cases-real.json`
- `acceptance-finai/harness/finai-phase6/clone/live6.override.yml`
- `acceptance-finai/harness/finai-phase6/clone/live6.py`
- `acceptance-finai/harness/finai-phase6/clone/reset.sh`
- `acceptance-finai/harness/finai-phase6/clone/run-all.sh`
- `acceptance-finai/harness/finai-phase6/clone/run-execute.sh`
- `acceptance-finai/harness/finai-phase6/nl-bench.jsonl`
- `acceptance-finai/harness/finai-phase6/nlbench.py`
- `acceptance-finai/harness/finai-phase6/probe.py`
- `acceptance-finai/harness/finai-phase6/release/check-release.py`
- `acceptance-finai/harness/finai-phase6/release/compose.1116.yml`
- `acceptance-finai/harness/finai-phase6/release/dockerfile`
- `acceptance-finai/harness/finai-phase6/release/rollback.1116.yml`
- `acceptance-finai/harness/finai-phase6/release/smoke.py`
- `acceptance-finai/harness/finai-phase6/run-suites.sh`
- `acceptance-finai/harness/finai-phase6/show.py`
- `acceptance-finai/harness/finai-plain-text/compose.yml`
- `acceptance-finai/harness/finai-plain-text/matrix.py`
- `acceptance-finai/harness/finai-plain-text/plain_gate_fixture.py`
- `acceptance-finai/harness/finai-refs-gate/README.txt`
- `acceptance-finai/harness/finai-router-audit/cases.txt`
- `acceptance-finai/harness/finai-router-improvement/benchmark.py`
- `acceptance-finai/harness/finai-router-improvement/cases.txt`
- `acceptance-finai/harness/finai-router-improvement/clone/before.override.yml`
- `acceptance-finai/harness/finai-router-improvement/clone/c5solo.py`
- `acceptance-finai/harness/finai-router-improvement/clone/chain-r1.py`
- `acceptance-finai/harness/finai-router-improvement/clone/chain.py`
- `acceptance-finai/harness/finai-router-improvement/clone/compose.override.yml`
- `acceptance-finai/harness/finai-router-improvement/clone/live.override.yml`
- `acceptance-finai/harness/finai-router-improvement/clone/pre.override.yml`
- `acceptance-finai/harness/finai-router-improvement/clone/probe.override.yml`
- `acceptance-finai/harness/finai-router-improvement/clone/probe.py`
- `acceptance-finai/harness/finai-router-improvement/clone/sec.py`
- `acceptance-finai/harness/finai-router-improvement/clone/sec3.py`
- `acceptance-finai/harness/finai-router-improvement/clone/sec4.py`
- `acceptance-finai/harness/finai-router-improvement/clone/summarize_chain.py`
- `acceptance-finai/harness/finai-router-improvement/clone/summarize_matrix.py`
- `acceptance-finai/harness/finai-router-improvement/dev-r2.txt`
- `acceptance-finai/harness/finai-router-improvement/holdout-cases.txt`
- `acceptance-finai/harness/finai-router-improvement/holdout2-cases.txt`
- `acceptance-finai/harness/finai-router-improvement/holdout3-cases.txt`
- `acceptance-finai/harness/finai-router-improvement/probe_cases.py`
- `acceptance-finai/harness/finai-security-repair/baseline/offline/summary.txt`
- `acceptance-finai/harness/finai-security-repair/chat1116.py`
- `acceptance-finai/harness/finai-security-repair/clone/capture12.py`
- `acceptance-finai/harness/finai-security-repair/clone/cases-livesec.json`
- `acceptance-finai/harness/finai-security-repair/clone/d4replay.py`
- `acceptance-finai/harness/finai-security-repair/clone/drive61.py`
- `acceptance-finai/harness/finai-security-repair/clone/l02probe.py`
- `acceptance-finai/harness/finai-security-repair/clone/l02replay.py`
- `acceptance-finai/harness/finai-security-repair/clone/l08probe.py`
- `acceptance-finai/harness/finai-security-repair/clone/l08replay.py`
- `acceptance-finai/harness/finai-security-repair/clone/live61.py`
- `acceptance-finai/harness/finai-security-repair/clone/probe61.py`
- `acceptance-finai/harness/finai-security-repair/clone/reset.sh`
- `acceptance-finai/harness/finai-security-repair/clone/run-all.sh`
- `acceptance-finai/harness/finai-security-repair/clone/run-execute.sh`
- `acceptance-finai/harness/finai-security-repair/clone/secrepro.py`
- `acceptance-finai/harness/finai-security-repair/clone/show.py`
- `acceptance-finai/harness/finai-security-repair/release/check-release.py`
- `acceptance-finai/harness/finai-security-repair/release/compose.1116.backend.yml`
- `acceptance-finai/harness/finai-security-repair/release/compose.1116.yml`
- `acceptance-finai/harness/finai-security-repair/release/dockerfile`
- `acceptance-finai/harness/finai-security-repair/release/rollback.1116.backend.yml`
- `acceptance-finai/harness/finai-security-repair/release/rollback.1116.yml`
- `acceptance-finai/harness/finai-security-repair/smoke1116.py`
- `acceptance-finai/harness/finai-security-repair/tools/summarize_clone.py`
- `acceptance-finai/harness/finai-security-repair/voice1116.py`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/main/java/com/finance/finance/modules/finai/tool/finaireadevidence.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/main/java/com/finance/finance/modules/group/service/childwalletaccess.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/test/java/com/finance/finance/modules/account/service/accountservicenextpaymentduetest.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/test/java/com/finance/finance/modules/debt/entity/debteffectivestatustest.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/test/java/com/finance/finance/modules/debt/service/debtservicestatusfiltertest.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/test/java/com/finance/finance/modules/finai/tool/finaireadevidencerepairtest.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/test/java/com/finance/finance/modules/group/service/childwalletaccesstest.java`
- `acceptance-finai/harness/finai-security-repair/work/backend/src/test/java/com/finance/finance/modules/group/service/childwalletservicevisibilitytest.java`
- `acceptance-finai/harness/finai-voice-timeline/nginx.conf`
- `acceptance-finai/harness/finai-write-resume/write_resume_fixture.py`
- `acceptance-finai/recovered/PROVENANCE.assembled-v3a.json`
- `acceptance-finai/tools/rebuild_scenarios36p3.py`

</details>

## Phụ lục A — Backend, khách hàng và mapping

<details>
<summary>Nhóm Java, Web và Mobile</summary>

| Nền tảng | Module | File code | Controller | Service | Repository | Entity | Query | Scheduled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Spring | account | 16 | 1 | 1 | 1 | 1 | 20 | — |
| Spring | admin | 48 | 4 | 10 | 4 | 3 | 1 | 5 |
| Spring | analytics | 7 | 2 | 3 | — | — | — | 2 |
| Spring | audit | 20 | — | 2 | — | 1 | 1 | 1 |
| Spring | auth | 28 | 1 | 3 | 3 | 3 | 14 | — |
| Spring | budget | 18 | 1 | 1 | 2 | 2 | 28 | — |
| Spring | category | 12 | 1 | 1 | 1 | 1 | 18 | — |
| Spring | common/config | 78 | 1 | 2 | 1 | 1 | 8 | 2 |
| Spring | debt | 16 | 1 | 1 | 2 | 2 | 36 | — |
| Spring | feedback | 6 | 1 | 1 | 1 | 1 | 2 | — |
| Spring | finai | 39 | 3 | 8 | 1 | 4 | 2 | — |
| Spring | goal | 17 | 1 | 1 | 2 | 2 | 22 | — |
| Spring | group | 127 | 2 | 14 | 16 | 23 | 81 | 4 |
| Spring | notification | 32 | 1 | 2 | 3 | 3 | 18 | 7 |
| Spring | ocr | 7 | 2 | 1 | 1 | 1 | — | — |
| Spring | realtime | 9 | — | — | — | — | — | 1 |
| Spring | schedule | 20 | 1 | 2 | 2 | 2 | 33 | 2 |
| Spring | system | 7 | 2 | 1 | 1 | 1 | 2 | — |
| Spring | transaction | 19 | 2 | 2 | 1 | 1 | 29 | — |
| Spring | user | 10 | 1 | 1 | 1 | 1 | 9 | — |
| Spring | voice | 2 | 2 | — | — | — | — | — |
| frontend-app | accounts | 6 | — | — | — | — | — | — |
| frontend-app | add-transaction | 4 | — | — | — | — | — | — |
| frontend-app | ai-assistant | 11 | — | — | — | — | — | — |
| frontend-app | auth | 9 | — | — | — | — | — | — |
| frontend-app | balance-forecast | 4 | — | — | — | — | — | — |
| frontend-app | budget | 4 | — | — | — | — | — | — |
| frontend-app | child-wallet | 4 | — | — | — | — | — | — |
| frontend-app | core | 16 | — | — | — | — | — | — |
| frontend-app | dashboard | 13 | — | — | — | — | — | — |
| frontend-app | debts | 3 | — | — | — | — | — | — |
| frontend-app | goals | 11 | — | — | — | — | — | — |
| frontend-app | group | 28 | — | — | — | — | — | — |
| frontend-app | legal | 1 | — | — | — | — | — | — |
| frontend-app | notifications | 5 | — | — | — | — | — | — |
| frontend-app | onboarding | 6 | — | — | — | — | — | — |
| frontend-app | periodic-reports | 6 | — | — | — | — | — | — |
| frontend-app | profile | 15 | — | — | — | — | — | — |
| frontend-app | reminders | 4 | — | — | — | — | — | — |
| frontend-app | scan-invoice | 3 | — | — | — | — | — | — |
| frontend-app | spending-analysis | 4 | — | — | — | — | — | — |
| frontend-app | transactions | 4 | — | — | — | — | — | — |
| frontend-web | account-management | 4 | — | — | — | — | — | — |
| frontend-web | add-transaction | 1 | — | — | — | — | — | — |
| frontend-web | admin | 37 | — | — | — | — | — | — |
| frontend-web | ai-assistant | 16 | — | — | — | — | — | — |
| frontend-web | app | 1 | — | — | — | — | — | — |
| frontend-web | auth | 10 | — | — | — | — | — | — |
| frontend-web | budget-goals | 4 | — | — | — | — | — | — |
| frontend-web | budget-management | 3 | — | — | — | — | — | — |
| frontend-web | cash-flow-management | 3 | — | — | — | — | — | — |
| frontend-web | child-wallet | 5 | — | — | — | — | — | — |
| frontend-web | core | 32 | — | — | — | — | — | — |
| frontend-web | dashboard | 2 | — | — | — | — | — | — |
| frontend-web | debt-management | 3 | — | — | — | — | — | — |
| frontend-web | feedback | 3 | — | — | — | — | — | — |
| frontend-web | financial-briefing | 2 | — | — | — | — | — | — |
| frontend-web | financial-forecast | 1 | — | — | — | — | — | — |
| frontend-web | financial-reminders | 3 | — | — | — | — | — | — |
| frontend-web | financial-reports | 3 | — | — | — | — | — | — |
| frontend-web | group | 10 | — | — | — | — | — | — |
| frontend-web | invoice-ocr | 3 | — | — | — | — | — | — |
| frontend-web | legal | 6 | — | — | — | — | — | — |
| frontend-web | notification | 6 | — | — | — | — | — | — |
| frontend-web | onboarding | 6 | — | — | — | — | — | — |
| frontend-web | pricing | 2 | — | — | — | — | — | — |
| frontend-web | profile | 8 | — | — | — | — | — | — |
| frontend-web | spending-analysis | 1 | — | — | — | — | — | — |
| frontend-web | user | 1 | — | — | — | — | — | — |

</details>

<details>
<summary>Scheduler, event, filter gián tiếp và cấu hình theo annotation</summary>

| File | Dòng | Annotation |
| --- | --- | --- |
| `backend/src/main/java/com/finance/finance/common/aspect/IdempotencyAspect.java` | 30 | `@Aspect` |
| `backend/src/main/java/com/finance/finance/common/exception/GlobalExceptionHandler.java` | 41 | `@RestControllerAdvice` |
| `backend/src/main/java/com/finance/finance/common/security/JwtTokenProvider.java` | 39 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java` | 195 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java` | 212 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/config/FlywayConfig.java` | 20 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/config/FlywayConfig.java` | 43 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/GatewayLoadTests.java` | 64 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/GatewayMonitor.java` | 44 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/GatewayMonitor.java` | 74 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/SystemMetricsSampler.java` | 30 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/SystemMetricsSampler.java` | 35 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/admin/service/AdminBroadcastService.java` | 122 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 25 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingScheduling.java` | 9 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | 29 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | 45 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | 138 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/audit/service/AuditRetentionJob.java` | 41 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/group/scheduler/WeeklyAllowanceScheduler.java` | 51 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodScheduler.java` | 21 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/group/service/ContributionPeriodScheduler.java` | 33 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/group/service/GroupMessageService.java` | 90 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/engine/NotificationWorker.java` | 37 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/engine/NotificationWorker.java` | 76 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/engine/NotificationWorker.java` | 84 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/modules/notification/scheduler/DailyNotificationScheduler.java` | 27 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/scheduler/DailyNotificationScheduler.java` | 30 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/scheduler/DailyNotificationScheduler.java` | 33 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/scheduler/DailyNotificationScheduler.java` | 36 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/notification/scheduler/DailyNotificationScheduler.java` | 39 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeAccess.java` | 15 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeCommitRelay.java` | 20 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeCommitRelay.java` | 39 | `@PostConstruct void gauges` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeCommitRelay.java` | 53 | `@EventListener` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeDispatcher.java` | 25 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeDispatcher.java` | 170 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeEphemeral.java` | 19 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeEphemeral.java` | 100 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeInbound.java` | 24 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeLifecycle.java` | 19 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeLifecycle.java` | 28 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeLifecycle.java` | 64 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeSessions.java` | 19 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeSessions.java` | 51 | `@PostConstruct` |
| `backend/src/main/java/com/finance/finance/modules/realtime/RealtimeWebSocketConfig.java` | 35 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/schedule/scheduler/FinancialScheduleScheduler.java` | 23 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/schedule/scheduler/FinancialScheduleScheduler.java` | 28 | `@Scheduled` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java` | 35 | `@ConditionalOnProperty` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java` | 32 | `@ConditionalOnProperty` |

</details>

<details>
<summary>Bản đồ mapping Spring theo annotation</summary>

| File | Dòng | Mapping |
| --- | --- | --- |
| `backend/src/main/java/com/finance/finance/common/controller/HealthController.java` | 13 | `@RequestMapping("/api/v1")` |
| `backend/src/main/java/com/finance/finance/common/controller/HealthController.java` | 16 | `@GetMapping("/health")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 32 | `@RequestMapping("/api/v1/accounts")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 42 | `@GetMapping("/types")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 59 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 80 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 102 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 122 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 143 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 166 | `@GetMapping("/summary")` |
| `backend/src/main/java/com/finance/finance/modules/account/controller/AccountController.java` | 187 | `@PostMapping("/{id}/adjust-balance")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 21 | `@RequestMapping("/api/v1/admin")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 30 | `@GetMapping("/dashboard/overview")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 37 | `@GetMapping("/users")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 48 | `@PutMapping("/users/{userId}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 57 | `@PostMapping("/users/{userId}/toggle-block")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 63 | `@DeleteMapping("/users/{userId}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 70 | `@GetMapping("/roles")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 76 | `@GetMapping("/categories")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 81 | `@PostMapping("/categories")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 87 | `@PutMapping("/categories/{categoryId}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 94 | `@DeleteMapping("/categories/{categoryId}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 101 | `@GetMapping("/ocr/overview")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 106 | `@GetMapping("/ocr/receipts")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 117 | `@GetMapping("/analytics")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 123 | `@GetMapping("/feedbacks")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 134 | `@PostMapping("/feedbacks/{feedbackId}/reply")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 144 | `@GetMapping("/broadcast")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 154 | `@PostMapping("/broadcast")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 162 | `@GetMapping("/notification-templates")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 167 | `@PutMapping("/notification-templates/{templateId}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 175 | `@PostMapping("/notification-templates/{templateId}/toggle")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 183 | `@GetMapping("/audit-logs")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 195 | `@GetMapping("/system-health")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 202 | `@GetMapping("/settings")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 209 | `@PutMapping("/settings/{key}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 218 | `@GetMapping("/ai/sessions")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/AdminController.java` | 228 | `@GetMapping("/ai/stats")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java` | 20 | `@RequestMapping("/api/v1/admin/system-audit")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java` | 29 | `@PostMapping("/unlock")` |
| `backend/src/main/java/com/finance/finance/modules/admin/controller/SystemAuditAdminController.java` | 38 | `@GetMapping("/logs")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 25 | `@RequestMapping("/api/v1/admin/ai-gateway")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 53 | `@GetMapping("/overview")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 63 | `@GetMapping("/health")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 66 | `@GetMapping("/metrics")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 70 | `@GetMapping({"/metrics/timeseries","/quota/timeseries"})` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 74 | `@GetMapping("/metrics/distribution")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 79 | `@GetMapping("/keys")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 87 | `@GetMapping("/keys/{alias}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 92 | `@PatchMapping("/keys/{alias}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 98 | `@PatchMapping("/keys/{alias}/status")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 105 | `@PostMapping("/keys/{alias}/health-check")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 112 | `@PostMapping("/keys/health-check")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 144 | `@GetMapping({"/quota/groups","/quota/usage"})` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 146 | `@GetMapping("/quota/groups/{group}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 152 | `@PatchMapping("/quota/groups/{group}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 158 | `@GetMapping("/quota/changes")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 163 | `@GetMapping("/alerts")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 169 | `@GetMapping("/alerts/summary")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 171 | `@GetMapping("/alerts/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 173 | `@PostMapping("/alerts/{id}/acknowledge")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 178 | `@PostMapping("/alerts/acknowledge-batch")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 183 | `@GetMapping("/history")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 188 | `@GetMapping("/history/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 190 | `@GetMapping("/history/requests/{requestId}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 198 | `@GetMapping(value="/history/export",produces="text/csv")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 205 | `@GetMapping("/config")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 217 | `@GetMapping("/config/defaults")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 219 | `@PostMapping("/config/validate")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 225 | `@PatchMapping("/config")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 230 | `@PostMapping("/config/reset")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 235 | `@GetMapping("/config/versions")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 239 | `@PostMapping("/config/rollback")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 255 | `@PostMapping("/load-tests")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 262 | `@GetMapping("/load-tests")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 264 | `@GetMapping("/load-tests/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/admin/gateway/AdminGatewayController.java` | 266 | `@PostMapping("/load-tests/{id}/cancel")` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java` | 15 | `@RequestMapping("/api/v1/admin/monitoring")` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java` | 23 | `@GetMapping("/media")` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java` | 28 | `@GetMapping("/{service}/summary")` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java` | 35 | `@GetMapping("/{service}/requests")` |
| `backend/src/main/java/com/finance/finance/modules/admin/monitoring/AdminMonitoringController.java` | 46 | `@GetMapping("/dashboard")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 21 | `@RequestMapping({"/api", "/api/v1"})` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 27 | `@GetMapping("/behavior/profile")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 32 | `@GetMapping("/forecast/balance")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 38 | `@GetMapping("/forecast/spending")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 44 | `@GetMapping("/forecast/category")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 51 | `@GetMapping("/forecast/categories")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 57 | `@GetMapping("/forecast/goals")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 64 | `@GetMapping("/anomalies")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 69 | `@PostMapping("/anomalies/check")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/AiAnalyticsController.java` | 78 | `@GetMapping("/recommendations")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 24 | `@RequestMapping("/api/v1/financial-briefings")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 39 | `@GetMapping("/today")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 46 | `@GetMapping("/preferences")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 51 | `@PutMapping("/preferences")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 58 | `@PostMapping("/development/generate")` |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | 70 | `@PutMapping("/{id}/dismissal")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 35 | `@RequestMapping("/api/v1/auth")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 48 | `@PostMapping("/send-register-otp")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 73 | `@PostMapping("/verify-register-otp")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 98 | `@PostMapping("/register")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 119 | `@PostMapping("/login")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 140 | `@PostMapping("/google")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 162 | `@PostMapping("/logout")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 186 | `@GetMapping("/devices")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 202 | `@PostMapping("/refresh")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 234 | `@PostMapping("/forgot-password")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 257 | `@PostMapping("/verify-reset-otp")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 279 | `@PostMapping("/reset-password")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 296 | `@PostMapping("/verify-email")` |
| `backend/src/main/java/com/finance/finance/modules/auth/controller/AuthController.java` | 313 | `@PostMapping("/resend-verification")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 28 | `@RequestMapping("/api/v1/budgets")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 40 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 61 | `@PostMapping("/category-item")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 84 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 107 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 126 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 147 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 169 | `@PostMapping("/{id}/items")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 192 | `@PutMapping("/{id}/items/{itemId}")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 215 | `@DeleteMapping("/{id}/items/{itemId}")` |
| `backend/src/main/java/com/finance/finance/modules/budget/controller/BudgetController.java` | 235 | `@GetMapping("/summary")` |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java` | 27 | `@RequestMapping("/api/v1/categories")` |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java` | 33 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java` | 49 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java` | 65 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java` | 80 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/category/controller/CategoryController.java` | 97 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 28 | `@RequestMapping("/api/v1/debts")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 40 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 60 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 79 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 97 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 117 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 137 | `@PostMapping("/{id}/payments")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 158 | `@GetMapping("/{id}/schedule")` |
| `backend/src/main/java/com/finance/finance/modules/debt/controller/DebtController.java` | 176 | `@GetMapping("/summary")` |
| `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java` | 19 | `@RequestMapping("/api/v1/feedbacks")` |
| `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java` | 25 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/feedback/controller/UserFeedbackController.java` | 34 | `@GetMapping("/my")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 22 | `@RequestMapping("/api/v1/finai")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 31 | `@PostMapping("/chat")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 88 | `@PostMapping("/actions/{actionId}/confirm")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 92 | `@PostMapping("/actions/{actionId}/cancel")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 96 | `@GetMapping("/actions/{actionId}")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 100 | `@GetMapping("/conversations")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 108 | `@GetMapping("/conversations/{conversationId}")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java` | 113 | `@DeleteMapping("/conversations/{conversationId}")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java` | 16 | `@RequestMapping("/api/internal/v1/finai/tools")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java` | 24 | `@PostMapping("/{toolName}")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java` | 18 | `@RequestMapping({"/api/chat", "/api/v1/chat"})` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java` | 23 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java` | 33 | `@GetMapping("/sessions")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java` | 40 | `@GetMapping("/sessions/{id}/messages")` |
| `backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiLegacyController.java` | 47 | `@DeleteMapping("/sessions/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 31 | `@RequestMapping("/api/v1/goals")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 43 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 57 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 70 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 83 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 97 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 112 | `@PostMapping("/{id}/contribute")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 129 | `@PostMapping("/{id}/withdraw")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 144 | `@PutMapping("/{id}/complete")` |
| `backend/src/main/java/com/finance/finance/modules/goal/controller/GoalController.java` | 158 | `@GetMapping("/summary")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/ChildController.java` | 27 | `@RequestMapping("/api/v1/child")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 34 | `@RequestMapping("/api/v1/groups")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 58 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 67 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 75 | `@GetMapping("/{groupId}/fund")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 83 | `@PostMapping("/{groupId}/fund/contributions")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 91 | `@GetMapping("/{groupId}/fund/contributions")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 97 | `@GetMapping("/{groupId}/fund/monthly-statistics")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 109 | `@GetMapping("/{groupId}/finance-config")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 115 | `@PutMapping("/{groupId}/finance-config")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 123 | `@PostMapping("/{groupId}/contribution-periods")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 132 | `@GetMapping("/{groupId}/contribution-periods")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 138 | `@PostMapping("/{groupId}/contribution-periods/preview")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 145 | `@GetMapping("/{groupId}/contribution-periods/active")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 152 | `@GetMapping("/{groupId}/contribution-periods/{periodId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 158 | `@PostMapping("/{groupId}/contribution-periods/{periodId}/close")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 165 | `@PostMapping("/{groupId}/fund/contribution-requests")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 174 | `@PostMapping("/{groupId}/contribution-periods/{periodId}/remind")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 181 | `@PutMapping("/{groupId}/contribution-periods/{periodId}/obligations/{memberId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 188 | `@PostMapping("/{groupId}/fund/contributions/{contributionId}/confirm")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 194 | `@PostMapping("/{groupId}/fund/contributions/{contributionId}/reject")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 202 | `@GetMapping("/{groupId}/fund/reimbursements")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 209 | `@PostMapping("/{groupId}/fund/reimbursements/{reimbursementId}/payments")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 218 | `@GetMapping("/{groupId}/fund/reimbursements/{reimbursementId}/payments")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 226 | `@PutMapping("/{groupId}/fund/reimbursements/{reimbursementId}/wallet-consent")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 234 | `@GetMapping("/{groupId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 242 | `@PutMapping("/{groupId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 251 | `@DeleteMapping("/{groupId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 259 | `@PutMapping("/{groupId}/notifications")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 272 | `@PostMapping("/{groupId}/leave")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 280 | `@PostMapping("/{groupId}/members")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 289 | `@GetMapping("/invitations/pending")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 296 | `@PostMapping("/invitations/{invitationId}/accept")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 304 | `@PostMapping("/invitations/{invitationId}/reject")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 312 | `@GetMapping("/{groupId}/members")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 320 | `@GetMapping("/{groupId}/members/{userId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 329 | `@PutMapping("/{groupId}/members/{userId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 339 | `@DeleteMapping("/{groupId}/members/{userId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 348 | `@GetMapping("/{groupId}/invitations/pending")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 354 | `@DeleteMapping("/{groupId}/invitations/{invitationId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 366 | `@PostMapping("/{groupId}/expenses")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 376 | `@GetMapping("/{groupId}/expenses")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 385 | `@GetMapping("/{groupId}/expenses/{expenseId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 394 | `@PutMapping("/{groupId}/expenses/{expenseId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 404 | `@DeleteMapping("/{groupId}/expenses/{expenseId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 413 | `@GetMapping("/{groupId}/balances")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 426 | `@PostMapping("/{groupId}/settlements")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 435 | `@GetMapping("/{groupId}/settlements")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 445 | `@PostMapping("/{groupId}/settlements/{settlementId}/confirm")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 455 | `@PostMapping("/{groupId}/settlements/{settlementId}/reject")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 465 | `@PostMapping("/{groupId}/settlements/{settlementId}/cancel")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 475 | `@PostMapping("/{groupId}/comments")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 484 | `@GetMapping("/{groupId}/comments")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 496 | `@PutMapping("/{groupId}/comments/{commentId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 506 | `@DeleteMapping("/{groupId}/comments/{commentId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 519 | `@PostMapping("/{groupId}/messages")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 529 | `@PostMapping(value = "/{groupId}/messages/upload", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 544 | `@GetMapping("/{groupId}/messages/attachments/{attachmentId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 571 | `@GetMapping("/{groupId}/messages")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 580 | `@GetMapping("/chat-summary")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 585 | `@GetMapping("/{groupId}/messages/history")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 594 | `@GetMapping("/{groupId}/messages/{messageId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 603 | `@PutMapping("/{groupId}/messages/{messageId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 613 | `@PostMapping("/{groupId}/messages/{messageId}/recall")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 622 | `@PostMapping("/{groupId}/messages/{messageId}/react")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 632 | `@DeleteMapping("/{groupId}/messages/{messageId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 641 | `@PostMapping("/{groupId}/messages/mark-read")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 650 | `@PostMapping("/{groupId}/messages/typing")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 659 | `@GetMapping("/{groupId}/messages/typing")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 667 | `@GetMapping("/{groupId}/messages/unread-count")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 679 | `@PostMapping(value = "/{groupId}/child-wallets/avatar", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 688 | `@PostMapping("/{groupId}/child-wallets")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 697 | `@GetMapping("/{groupId}/child-wallets")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 706 | `@GetMapping("/{groupId}/child-wallets/{walletId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 715 | `@PutMapping("/{groupId}/child-wallets/{walletId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 725 | `@DeleteMapping("/{groupId}/child-wallets/{walletId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 734 | `@PostMapping("/{groupId}/child-wallets/{walletId}/deposit")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 744 | `@PutMapping("/{groupId}/child-wallets/{walletId}/reset-password")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 764 | `@PostMapping("/{groupId}/child-wallets/{walletId}/spend-requests")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 775 | `@PostMapping("/{groupId}/child-wallets/{walletId}/money-requests")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 784 | `@PostMapping("/{groupId}/child-wallets/{walletId}/transactions")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 793 | `@GetMapping("/{groupId}/child-wallets/{walletId}/spend-requests")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 805 | `@PostMapping("/{groupId}/child-wallets/{walletId}/spend-requests/{requestId}/approve")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 817 | `@PostMapping("/{groupId}/child-wallets/{walletId}/spend-requests/{requestId}/reject")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 829 | `@DeleteMapping("/{groupId}/child-wallets/{walletId}/spend-requests/{requestId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 839 | `@DeleteMapping("/{groupId}/child-wallets/{walletId}/transactions/{transactionId}")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 853 | `@PostMapping("/{groupId}/child-wallets/{walletId}/chores")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 863 | `@GetMapping("/{groupId}/child-wallets/{walletId}/chores")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 875 | `@PostMapping("/{groupId}/child-wallets/{walletId}/chores/{choreId}/complete")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 887 | `@PostMapping("/{groupId}/child-wallets/{walletId}/chores/{choreId}/approve")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 899 | `@PostMapping("/{groupId}/child-wallets/{walletId}/chores/{choreId}/reject")` |
| `backend/src/main/java/com/finance/finance/modules/group/controller/GroupController.java` | 911 | `@DeleteMapping("/{groupId}/child-wallets/{walletId}/chores/{choreId}")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 25 | `@RequestMapping("/api/v1/notifications")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 36 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 69 | `@GetMapping("/badge")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 74 | `@GetMapping("/history")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 84 | `@GetMapping("/unread-count")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 102 | `@PutMapping("/{id}/read")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 122 | `@PutMapping("/read-all")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 143 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 162 | `@DeleteMapping("/clear-all")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 183 | `@GetMapping("/settings")` |
| `backend/src/main/java/com/finance/finance/modules/notification/controller/NotificationController.java` | 197 | `@PutMapping("/settings")` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java` | 30 | `@RequestMapping("/api/v1/ocr")` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java` | 40 | `@PostMapping(value = "/receipts", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java` | 57 | `@PostMapping("/receipts/{id}/create-transaction")` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java` | 77 | `@GetMapping("/receipts")` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/OcrController.java` | 95 | `@DeleteMapping("/receipts/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java` | 50 | `@GetMapping("/uploads/receipts/child-spend/{requestId}")` |
| `backend/src/main/java/com/finance/finance/modules/ocr/controller/ReceiptMediaController.java` | 80 | `@GetMapping("/uploads/receipts/{filename:.+}")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 23 | `@RequestMapping("/api/v1/schedules")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 33 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 46 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 68 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 81 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 95 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 108 | `@PostMapping("/{id}/pause")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 125 | `@PostMapping("/{id}/resume")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 138 | `@GetMapping("/{id}/occurrences")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 153 | `@PostMapping("/{id}/occurrences/{occ_id}/skip")` |
| `backend/src/main/java/com/finance/finance/modules/schedule/controller/ScheduleController.java` | 171 | `@PostMapping("/{id}/occurrences/{occ_id}/execute")` |
| `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java` | 17 | `@RequestMapping("/api/v1/banks")` |
| `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java` | 26 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/system/controller/BankController.java` | 42 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java` | 14 | `@RequestMapping("/api/v1/public/pricing")` |
| `backend/src/main/java/com/finance/finance/modules/system/controller/PublicPricingController.java` | 20 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/ReportExportController.java` | 20 | `@RequestMapping("/api/v1/reports")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/ReportExportController.java` | 26 | `@PostMapping(value = "/export-pdf", produces = MediaType.APPLICATION_PDF_VALUE)` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 27 | `@RequestMapping("/api/v1/transactions")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 39 | `@PostMapping` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 58 | `@GetMapping` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 108 | `@GetMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 125 | `@PutMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 143 | `@DeleteMapping("/{id}")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 161 | `@GetMapping("/summary")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 183 | `@GetMapping("/by-category")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 204 | `@GetMapping("/trends")` |
| `backend/src/main/java/com/finance/finance/modules/transaction/controller/TransactionController.java` | 233 | `@PostMapping(value = "/{id}/attachments", consumes = org.springframework.http.MediaType.MULTIPART_FORM_DATA_VALUE)` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 22 | `@RequestMapping("/api/v1/users")` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 29 | `@GetMapping("/me")` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 35 | `@GetMapping("/search")` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 41 | `@PutMapping("/me")` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 49 | `@PostMapping(value = "/me/avatar", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 64 | `@DeleteMapping("/me/avatar")` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 70 | `@PostMapping("/me/change-password")` |
| `backend/src/main/java/com/finance/finance/modules/user/controller/UserController.java` | 88 | `@PutMapping("/me/security-settings")` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java` | 71 | `@PostMapping(ROOT + "/bind")` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java` | 81 | `@PostMapping(ROOT + "/submit")` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java` | 142 | `@PostMapping(ROOT + "/status")` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java` | 149 | `@PostMapping(ROOT + "/cancel")` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java` | 66 | `@PostMapping("/api/v1/finai/voice/tickets")` |
| `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java` | 95 | `@PostMapping(VALIDATE)` |

</details>

<details>
<summary>Route và router FastAPI FinAI/OCR</summary>

| File | Dòng | Mapping |
| --- | --- | --- |
| `ai/ocr-service/app/main.py` | 117 | `@app.get("/health", tags=["System"])` |
| `ai/ocr-service/app/main.py` | 129 | `@app.get("/internal-health", include_in_schema=False)` |
| `ai/ocr-service/app/main.py` | 152 | `@app.post("/ocr/receipt", response_model=ReceiptResult, tags=["OCR"],` |
| `ai/ocr-service/app/main.py` | 282 | `@app.post("/classify", response_model=CategoryResult, tags=["Classify"],` |
| `ai/ocr-service/app/main.py` | 294 | `@app.post("/classify/batch", response_model=List[CategoryResult],` |
| `ai/ocr-service/app/main.py` | 324 | `@app.post(` |
| `ai/ocr-service/app/main.py` | 353 | `@app.get(` |
| `ai/ocr-service/app/main.py` | 367 | `@app.delete(` |
| `pfm-ai-service/gateway_admin.py` | 117 | `@router.get("/snapshot")` |
| `pfm-ai-service/gateway_admin.py` | 203 | `@router.get("/events")` |
| `pfm-ai-service/gateway_admin.py` | 219 | `@router.post("/policy/validate")` |
| `pfm-ai-service/gateway_admin.py` | 233 | `@router.put("/policy/{version}")` |
| `pfm-ai-service/gateway_admin.py` | 301 | `@router.post("/probe")` |
| `pfm-ai-service/gateway_admin.py` | 314 | `@router.post("/load-probe")` |
| `pfm-ai-service/main.py` | 110 | `@app.get("/internal-health")` |
| `pfm-ai-service/main.py` | 117 | `app.include_router(gateway_admin_router)` |
| `pfm-ai-service/main.py` | 764 | `@app.get("/", response_class=HTMLResponse)` |
| `pfm-ai-service/main.py` | 866 | `@app.post("/api/v1/agent/chat", response_model=ActionChatResponse)` |
| `pfm-ai-service/main.py` | 1054 | `@app.get("/api/chat/sessions")` |
| `pfm-ai-service/main.py` | 1073 | `@app.get("/api/chat/sessions/{session_id}/messages")` |
| `pfm-ai-service/main.py` | 1092 | `@app.delete("/api/chat/sessions/{session_id}")` |
| `pfm-ai-service/main.py` | 1106 | `@app.post("/api/chat", response_model=ChatResponse)` |
| `pfm-ai-service/main.py` | 1192 | `@app.post("/api/internal/daily-briefing")` |
| `pfm-ai-service/main.py` | 1214 | `@app.get("/api/forecast/balance")` |
| `pfm-ai-service/main.py` | 1223 | `@app.get("/api/forecast/spending")` |
| `pfm-ai-service/main.py` | 1231 | `@app.get("/api/forecast/category")` |
| `pfm-ai-service/main.py` | 1239 | `@app.get("/api/forecast/categories")` |
| `pfm-ai-service/main.py` | 1272 | `@app.get("/api/forecast/goals")` |
| `pfm-ai-service/main.py` | 1289 | `@app.get("/api/anomalies")` |
| `pfm-ai-service/main.py` | 1297 | `@app.post("/api/anomalies/check")` |
| `pfm-ai-service/main.py` | 1316 | `@app.get("/api/behavior/profile")` |
| `pfm-ai-service/main.py` | 1330 | `@app.get("/api/recommendations")` |
| `pfm-ai-service/main.py` | 1348 | `@app.get("/api/ai/admin/stats")` |
| `pfm-ai-service/voice_ws.py` | 165 | `app.include_router(router)` |
| `pfm-ai-service/voice_ws.py` | 217 | `@router.post(AUTH_ROUTE, include_in_schema=False)` |
| `pfm-ai-service/voice_ws.py` | 242 | `@router.websocket("/ws/voice")` |

</details>

## Phụ lục B — PostgreSQL

Bảng dưới đếm khai báo/thay đổi tĩnh, có thể đếm lại cùng object qua nhiều migration. DDL nhiều dòng, SQL động, inline constraint phức tạp và kiểu cột trong biểu thức cần xem trực tiếp migration.

| DDL | Số khai báo/thay đổi tĩnh |
| --- | --- |
| ADD COLUMN | 117 |
| ADD CONSTRAINT | 38 |
| ALTER COLUMN | 79 |
| ALTER TABLE | 193 |
| CONSTRAINT | 22 |
| CREATE FUNCTION | 9 |
| CREATE INDEX | 154 |
| CREATE OR REPLACE FUNCTION | 7 |
| CREATE TABLE | 109 |
| CREATE TRIGGER | 18 |
| CREATE TYPE | 29 |
| CREATE UNIQUE INDEX | 19 |
| CREATE VIEW | 1 |
| DROP COLUMN | 3 |
| DROP CONSTRAINT | 25 |
| DROP INDEX | 9 |
| DROP TABLE | 33 |
| DROP TRIGGER | 1 |
| RENAME COLUMN | 16 |

<details>
<summary>DDL, cột và ràng buộc tìm thấy theo migration/SQL</summary>

| File | Dòng | DDL | Định danh | Cột / tham chiếu |
| --- | --- | --- | --- | --- |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 11 | ADD COLUMN | `email_verified` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 11 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 17 | ADD COLUMN | `full_name` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 17 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 20 | ADD COLUMN | `mfa_enabled` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 20 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 21 | ADD COLUMN | `mfa_secret` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 21 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 24 | ADD COLUMN | `password_changed_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 24 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 32 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 32 | RENAME COLUMN | `failed_login_count` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 38 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 38 | RENAME COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 44 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 44 | RENAME COLUMN | `locale` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 50 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 50 | RENAME COLUMN | `base_currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 55 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 55 | DROP CONSTRAINT | `users_base_currency_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 58 | ALTER COLUMN | `subscription_tier` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 58 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 59 | ALTER COLUMN | `system_role` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 59 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 60 | ALTER COLUMN | `user_status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 60 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 63 | ALTER COLUMN | `subscription_tier` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 63 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 64 | ALTER COLUMN | `system_role` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 64 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 65 | ALTER COLUMN | `user_status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 65 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 76 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 76 | RENAME COLUMN | `kind` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 82 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 82 | RENAME COLUMN | `token_hash` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 83 | ALTER COLUMN | `token` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 83 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 88 | ADD COLUMN | `used` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 88 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 94 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 94 | DROP CONSTRAINT | `auth_tokens_kind_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 95 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 95 | DROP CONSTRAINT | `auth_tokens_token_type_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 96 | ADD CONSTRAINT | `auth_tokens_token_type_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 96 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 108 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 108 | RENAME COLUMN | `token_hash` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 109 | ALTER COLUMN | `token` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 109 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 115 | ADD COLUMN | `token` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 115 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 121 | ADD COLUMN | `revoked` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 121 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 127 | ADD COLUMN | `revoked_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V10__fix_entity_schema_mismatches.sql` | 127 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 4 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 5 | ALTER COLUMN | `category_status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 8 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 9 | ALTER COLUMN | `category_status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 12 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 13 | ALTER COLUMN | `source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 16 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V11__fix_transactions_enum_types.sql` | 17 | ALTER COLUMN | `category_source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V12__fix_transactions_source_enum.sql` | 4 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V12__fix_transactions_source_enum.sql` | 5 | ALTER COLUMN | `source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V13__rename_linked_account_id_to_account_id.sql` | 4 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V13__rename_linked_account_id_to_account_id.sql` | 5 | RENAME COLUMN | `linked_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V13__rename_linked_account_id_to_account_id.sql` | 8 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V13__rename_linked_account_id_to_account_id.sql` | 9 | RENAME COLUMN | `linked_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V13__rename_linked_account_id_to_account_id.sql` | 20 | ALTER TABLE | `core.assets` |  |
| `backend/src/main/resources/db/migration/V13__rename_linked_account_id_to_account_id.sql` | 21 | RENAME COLUMN | `linked_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 3 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 4 | ADD COLUMN | `icon` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 5 | ADD COLUMN | `color` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 6 | ADD COLUMN | `next_contribution_date` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 7 | ADD COLUMN | `completed_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 8 | ADD COLUMN | `completed_note` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 9 | ADD COLUMN | `actual_amount_used` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 12 | CREATE INDEX | `idx_goal_target_date` |  |
| `backend/src/main/resources/db/migration/V14__add_missing_goal_columns.sql` | 13 | CREATE INDEX | `idx_goal_deleted_at` |  |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 3 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 4 | ADD COLUMN | `creditor_name` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 5 | ADD COLUMN | `creditor_email` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 6 | ADD COLUMN | `creditor_phone` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 7 | ADD COLUMN | `debtor_name` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 8 | ADD COLUMN | `debtor_email` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 9 | ADD COLUMN | `debtor_phone` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 10 | ADD COLUMN | `paid_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 11 | ADD COLUMN | `payment_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 12 | ADD COLUMN | `payment_frequency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 13 | ADD COLUMN | `next_payment_date` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 14 | ADD COLUMN | `interest_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 15 | ADD COLUMN | `interest_paid` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 16 | ADD COLUMN | `reminder_enabled` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 17 | ADD COLUMN | `reminder_days_before` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 18 | ADD COLUMN | `note` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 19 | ADD COLUMN | `attachment_url` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 20 | ADD COLUMN | `category_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 23 | ALTER TABLE | `core.debts` | FK → core.categories |
| `backend/src/main/resources/db/migration/V15__add_missing_debt_columns.sql` | 24 | ADD CONSTRAINT | `debts_category_id_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 4 | DROP INDEX | `core.idx_debts_due_date` |  |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 5 | DROP INDEX | `core.idx_debts_user_status` |  |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 8 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 9 | ALTER COLUMN | `debt_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 12 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 13 | ALTER COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 16 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 17 | ALTER COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 20 | CREATE INDEX | `idx_debts_user_status` |  |
| `backend/src/main/resources/db/migration/V16__convert_debts_enums_to_varchar.sql` | 21 | CREATE INDEX | `idx_debts_due_date` |  |
| `backend/src/main/resources/db/migration/V17__convert_categories_enums_to_varchar.sql` | 4 | ALTER TABLE | `core.categories` |  |
| `backend/src/main/resources/db/migration/V17__convert_categories_enums_to_varchar.sql` | 5 | ALTER COLUMN | `kind` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V18__convert_goals_enums_to_varchar.sql` | 4 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V18__convert_goals_enums_to_varchar.sql` | 5 | ALTER COLUMN | `auto_save_frequency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V18__convert_goals_enums_to_varchar.sql` | 8 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V18__convert_goals_enums_to_varchar.sql` | 9 | ALTER COLUMN | `goal_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V19__fix_debts_counterparty_name_nullable.sql` | 3 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V19__fix_debts_counterparty_name_nullable.sql` | 4 | ALTER COLUMN | `counterparty_name` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 31 | CREATE TYPE | `system_role_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 32 | CREATE TYPE | `subscription_tier_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 33 | CREATE TYPE | `user_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 34 | CREATE TYPE | `account_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 35 | CREATE TYPE | `transaction_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 36 | CREATE TYPE | `transaction_source_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 37 | CREATE TYPE | `category_kind_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 38 | CREATE TYPE | `category_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 39 | CREATE TYPE | `share_role_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 40 | CREATE TYPE | `ocr_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 41 | CREATE TYPE | `period_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 42 | CREATE TYPE | `goal_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 43 | CREATE TYPE | `goal_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 44 | CREATE TYPE | `goal_priority_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 45 | CREATE TYPE | `frequency_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 46 | CREATE TYPE | `recur_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 47 | CREATE TYPE | `reminder_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 48 | CREATE TYPE | `debt_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 49 | CREATE TYPE | `debt_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 50 | CREATE TYPE | `split_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 51 | CREATE TYPE | `settlement_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 52 | CREATE TYPE | `spend_request_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 53 | CREATE TYPE | `child_privacy_level_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 54 | CREATE TYPE | `chore_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 55 | CREATE TYPE | `message_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 56 | CREATE TYPE | `activity_type_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 62 | CREATE TYPE | `notification_channel_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 63 | CREATE TYPE | `notification_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 64 | CREATE TYPE | `job_status_enum` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 71 | CREATE TABLE | `core.currencies` | code CHAR(3), name VARCHAR(100), symbol VARCHAR(10), decimal_digits SMALLINT, is_active BOOLEAN |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 80 | CREATE TABLE | `core.exchange_rates` | id BIGSERIAL, base_code CHAR(3), quote_code CHAR(3), rate NUMERIC(18,8), rate_date DATE, source VARCHAR(50) · FK → core.currencies, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 91 | CREATE TABLE | `core.banks` | id UUID, code VARCHAR(20), name VARCHAR(150), short_name VARCHAR(50), bin VARCHAR(10), logo_url TEXT, kind VARCHAR(20), is_active BOOLEAN |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 107 | CREATE TABLE | `core.users` | id UUID, email email_addr, email_verified_at TIMESTAMPTZ, password_hash VARCHAR(255), phone VARCHAR(20), status user_status_enum, system_role system_role_enum, subscription_tier subscription_tier_enum, subscription_expires_at TIMESTAMPTZ, base_currency currency_code, timezone VARCHAR(64), locale VARCHAR(10), failed_login_count SMALLINT, locked_until TIMESTAMPTZ, last_login_at TIMESTAMPTZ, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 133 | CREATE UNIQUE INDEX | `idx_users_email_active` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 134 | CREATE UNIQUE INDEX | `idx_users_phone_active` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 137 | CREATE TABLE | `core.user_profiles` | user_id UUID, full_name VARCHAR(150), display_name VARCHAR(80), avatar_key TEXT, date_of_birth DATE, gender VARCHAR(20), occupation VARCHAR(100), monthly_income_estimate money_nonneg, financial_literacy_level SMALLINT · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 150 | CREATE TABLE | `core.user_settings` | user_id UUID, month_start_day SMALLINT, week_start_day SMALLINT, budget_alert_threshold percentage, is_ai_enabled BOOLEAN, is_ai_training_consent BOOLEAN, is_auto_categorize BOOLEAN, auto_categorize_min_confidence confidence, notification_prefs JSONB, quiet_hours_start TIME, quiet_hours_end TIME · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 165 | CREATE TABLE | `core.user_sync_state` | user_id UUID, seq BIGINT · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 171 | CREATE TABLE | `core.auth_tokens` | id UUID, user_id UUID, kind VARCHAR(20), token_hash CHAR(64), expires_at TIMESTAMPTZ, used_at TIMESTAMPTZ, created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 182 | CREATE TABLE | `core.oauth_accounts` | id UUID, user_id UUID, provider VARCHAR(30), provider_user_id VARCHAR(191), email_at_provider VARCHAR(255), linked_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 193 | CREATE TABLE | `core.refresh_tokens` | id UUID, user_id UUID, token_hash CHAR(64), device_id VARCHAR(128), device_name VARCHAR(100), ip_address INET, user_agent TEXT, expires_at TIMESTAMPTZ, revoked_at TIMESTAMPTZ, replaced_by_id UUID, created_at TIMESTAMPTZ · FK → core.users, core.refresh_tokens |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 208 | CREATE TABLE | `core.mfa_credentials` | user_id UUID, totp_secret_enc BYTEA, backup_codes_hash TEXT, confirmed_at TIMESTAMPTZ, last_used_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 217 | CREATE TABLE | `core.groups` | id UUID, name VARCHAR(120), owner_id UUID, base_currency currency_code, avatar_key TEXT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 234 | CREATE TABLE | `core.group_members` | group_id UUID, user_id UUID, role share_role_enum, joined_at TIMESTAMPTZ, contribution_ratio percentage · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 244 | CREATE TABLE | `core.group_invitations` | id UUID, group_id UUID, invited_email VARCHAR(255), invited_by UUID, role share_role_enum, token_hash CHAR(64), expires_at TIMESTAMPTZ, accepted_at TIMESTAMPTZ · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 256 | CREATE TABLE | `core.shared_resources` | id UUID, group_id UUID, resource_type VARCHAR(20), resource_id UUID, shared_by UUID, permission share_role_enum, shared_at TIMESTAMPTZ · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 267 | CREATE INDEX | `idx_shared_resources_lookup` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 274 | CREATE TABLE | `core.group_expenses` | id UUID, group_id UUID, paid_by UUID, description VARCHAR(255), total_amount money_pos, currency_code currency_code, expense_date DATE, category_id UUID, split_type split_type_enum, is_settled BOOLEAN, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.groups, core.users, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 290 | CREATE TABLE | `core.group_expense_splits` | id UUID, expense_id UUID, user_id UUID, amount money_nonneg, shares NUMERIC(10,2), percentage percentage, is_paid BOOLEAN · FK → core.group_expenses, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 301 | CREATE TABLE | `core.group_settlements` | id UUID, group_id UUID, payer_id UUID, payee_id UUID, amount money_pos, currency_code currency_code, status settlement_status_enum, settled_at TIMESTAMPTZ, created_at TIMESTAMPTZ · FK → core.groups, core.users, core.users, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 314 | CREATE TABLE | `core.transaction_comments` | id UUID, entity_type VARCHAR(50), entity_id UUID, user_id UUID, comment_text TEXT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 324 | CREATE INDEX | `idx_transaction_comments_entity` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 327 | CREATE TABLE | `core.group_activities` | id UUID, group_id UUID, user_id UUID, activity_type activity_type_enum, entity_type VARCHAR(50), entity_id UUID, details JSONB, created_at TIMESTAMPTZ · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 338 | CREATE INDEX | `idx_group_activities_group` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 341 | CREATE TABLE | `core.group_messages` | id UUID, group_id UUID, sender_id UUID, message_type message_type_enum, content TEXT, related_expense_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 352 | CREATE INDEX | `idx_group_messages_group` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 355 | CREATE TABLE | `core.group_message_attachments` | id UUID, message_id UUID, storage_key TEXT, file_name VARCHAR(255), mime_type VARCHAR(100), file_size_bytes INTEGER, uploaded_at TIMESTAMPTZ · FK → core.group_messages |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 366 | CREATE TABLE | `core.group_message_reads` | message_id UUID, user_id UUID, read_at TIMESTAMPTZ · FK → core.group_messages, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 374 | CREATE TABLE | `core.child_wallets` | id UUID, group_id UUID, child_user_id UUID, parent_user_id UUID, balance money_nonneg, weekly_allowance money_nonneg, privacy_level child_privacy_level_enum, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.groups, core.users, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 387 | CREATE TABLE | `core.child_spend_requests` | id UUID, wallet_id UUID, amount money_pos, description VARCHAR(255), status spend_request_status_enum, requested_at TIMESTAMPTZ, reviewed_by UUID, reviewed_at TIMESTAMPTZ · FK → core.child_wallets, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 399 | CREATE TABLE | `core.child_chores` | id UUID, wallet_id UUID, chore_name VARCHAR(200), reward_amount money_nonneg, status chore_status_enum, assigned_at TIMESTAMPTZ, completed_at TIMESTAMPTZ, verified_at TIMESTAMPTZ · FK → core.child_wallets |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 415 | CREATE TABLE | `core.accounts` | id UUID, user_id UUID, name VARCHAR(100), type account_type_enum, bank_id UUID, account_number_masked VARCHAR(30), currency_code currency_code, initial_balance money, current_balance money, credit_limit money_nonneg, statement_day SMALLINT, due_day SMALLINT, icon VARCHAR(50), color CHAR(7), is_included_in_total BOOLEAN, is_archived BOOLEAN, display_order SMALLINT, sync_seq BIGINT, account_type VARCHAR(20), balance NUMERIC(15,2), account_number VARCHAR(50), phone_number VARCHAR(20), card_number_last4 VARCHAR(4), billing_cycle_day INTEGER, payment_due_day INTEGER, description VARCHAR(500), is_active BOOLEAN, is_synced BOOLEAN, last_synced_at TIMESTAMP, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.banks, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 451 | CREATE UNIQUE INDEX | `idx_accounts_user_name` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 454 | CREATE TABLE | `core.account_balance_snapshots` | id BIGSERIAL, account_id UUID, user_id UUID, snapshot_date DATE, closing_balance money, total_inflow money_nonneg, total_outflow money_nonneg, transaction_count INTEGER · FK → core.accounts, core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 467 | CREATE TABLE | `core.assets` | id UUID, user_id UUID, name VARCHAR(150), asset_type VARCHAR(30), quantity NUMERIC(18,6), unit VARCHAR(20), purchase_price money_nonneg, purchase_date DATE, current_value money_nonneg, currency_code currency_code, is_liquid BOOLEAN, linked_account_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.currencies, core.accounts |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 487 | CREATE TABLE | `core.asset_valuations` | id BIGSERIAL, asset_id UUID, valued_at DATE, value money_nonneg, source VARCHAR(30) · FK → core.assets |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 501 | CREATE TABLE | `core.categories` | id UUID, user_id UUID, parent_id UUID, code VARCHAR(50), name VARCHAR(100), kind category_kind_enum, icon VARCHAR(50), color CHAR(7), is_system BOOLEAN, is_essential BOOLEAN, default_budget_ratio percentage, display_order SMALLINT, sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.categories |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 522 | CREATE UNIQUE INDEX | `idx_categories_user_parent_name` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 525 | CREATE TABLE | `core.merchants` | id UUID, user_id UUID, name VARCHAR(150), normalized_name VARCHAR(150), aliases TEXT, default_category_id UUID, mcc CHAR(4), logo_url TEXT, usage_count INTEGER, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.users, core.categories |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 540 | CREATE TABLE | `core.tags` | id UUID, user_id UUID, name VARCHAR(50), color CHAR(7), sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 552 | CREATE UNIQUE INDEX | `idx_tags_user_name` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 559 | CREATE TABLE | `core.receipts` | id UUID, user_id UUID, storage_key TEXT, file_size_bytes INTEGER, mime_type VARCHAR(50), image_hash CHAR(64), ocr_status ocr_status_enum, ocr_attempt_count SMALLINT, ocr_queued_at TIMESTAMPTZ, ocr_started_at TIMESTAMPTZ, ocr_finished_at TIMESTAMPTZ, ocr_engine VARCHAR(50), ocr_model_id UUID, ocr_raw JSONB, ocr_confidence confidence, ocr_field_confidences JSONB, ocr_error TEXT, merchant_name_raw VARCHAR(200), merchant_id UUID, total_amount money_nonneg, tax_amount money_nonneg, purchased_at TIMESTAMPTZ, currency_code currency_code, is_confirmed BOOLEAN, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.merchants, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 592 | CREATE TABLE | `core.receipt_items` | id BIGSERIAL, receipt_id UUID, line_no SMALLINT, item_name VARCHAR(200), quantity NUMERIC(12,3), unit_price money_nonneg, line_total money_nonneg, suggested_category_id UUID, confidence confidence · FK → core.receipts, core.categories |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 606 | CREATE TABLE | `core.transactions` | id UUID, user_id UUID, account_id UUID, to_account_id UUID, category_id UUID, merchant_id UUID, receipt_id UUID, type VARCHAR(30), amount money_pos, currency_code currency_code, exchange_rate NUMERIC(18,8), is_rate_estimated BOOLEAN, base_amount money_pos, fee_amount money_nonneg, base_fee money_nonneg, to_amount money_pos, occurred_at TIMESTAMPTZ, occurred_date DATE, note TEXT, description_raw TEXT, source transaction_source_enum, is_excluded_from_report BOOLEAN, location JSONB, category_source VARCHAR(20), category_status category_status_enum, ai_confidence confidence, external_id VARCHAR(191), client_uuid UUID, sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.accounts, core.accounts, core.categories, core.merchants, core.receipts, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 647 | CREATE INDEX | `idx_transactions_user_date` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 648 | CREATE INDEX | `idx_transactions_user_category` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 649 | CREATE INDEX | `idx_transactions_user_sync` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 650 | CREATE UNIQUE INDEX | `idx_transactions_receipt` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 651 | CREATE UNIQUE INDEX | `idx_transactions_external` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 652 | CREATE UNIQUE INDEX | `idx_transactions_client_uuid` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 655 | CREATE TABLE | `core.transaction_tags` | transaction_id UUID, tag_id UUID · FK → core.transactions, core.tags |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 661 | CREATE INDEX | `idx_transaction_tags_tag` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 664 | CREATE TABLE | `core.attachments` | id UUID, transaction_id UUID, storage_key TEXT, file_name VARCHAR(255), mime_type VARCHAR(100), file_size_bytes INTEGER, uploaded_at TIMESTAMPTZ · FK → core.transactions |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 679 | CREATE TABLE | `core.budgets` | id UUID, user_id UUID, group_id UUID, category_id UUID, name VARCHAR(100), amount money_pos, total_amount NUMERIC(15,2), spent_amount NUMERIC(15,2), remaining_amount NUMERIC(15,2), percentage_used DOUBLE, status VARCHAR(20), currency_code currency_code, period_type VARCHAR(20), start_date DATE, end_date DATE, rollover_enabled BOOLEAN, alert_threshold_pct percentage, alert_threshold_percentage INTEGER, last_calculated_at TIMESTAMP, sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.groups, core.categories, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 706 | CREATE INDEX | `idx_budgets_user_period` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 707 | CREATE INDEX | `idx_budgets_category` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 710 | CREATE TABLE | `core.budget_items` | id UUID, budget_id UUID, category_id UUID, name VARCHAR(100), allocated_amount money_pos, amount NUMERIC(15,2), spent_amount NUMERIC(15,2), remaining NUMERIC(15,2), percentage_used DOUBLE, alert_level VARCHAR(20), alert_threshold_percentage INTEGER, transaction_count INTEGER, last_calculated_at TIMESTAMP, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, version INTEGER · FK → core.budgets, core.categories |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 735 | CREATE TABLE | `core.goals` | id UUID, user_id UUID, group_id UUID, name VARCHAR(255), goal_type goal_type_enum, target_amount money_pos, current_amount money_nonneg, currency_code currency_code, target_date DATE, status goal_status_enum, priority goal_priority_enum, auto_save_enabled BOOLEAN, auto_save_amount money_nonneg, auto_save_frequency frequency_type_enum, linked_account_id UUID, description TEXT, sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.groups, core.currencies, core.accounts |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 759 | CREATE INDEX | `idx_goals_user_status` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 760 | CREATE INDEX | `idx_goals_target_date` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 763 | CREATE TABLE | `core.goal_contributions` | id UUID, goal_id UUID, transaction_id UUID, amount money_pos, contribution_date DATE, note TEXT, created_at TIMESTAMPTZ · FK → core.goals, core.transactions |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 773 | CREATE INDEX | `idx_goal_contributions_goal` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 780 | CREATE TABLE | `core.schedules` | id UUID, user_id UUID, template_name VARCHAR(255), transaction_type transaction_type_enum, account_id UUID, to_account_id UUID, category_id UUID, merchant_id UUID, amount money_pos, currency_code currency_code, description TEXT, frequency frequency_type_enum, frequency_interval SMALLINT, start_date DATE, end_date DATE, next_occurrence DATE, auto_create BOOLEAN, status recur_status_enum, sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.accounts, core.accounts, core.categories, core.merchants, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 806 | CREATE INDEX | `idx_schedules_next_occurrence` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 807 | CREATE INDEX | `idx_schedules_user` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 810 | CREATE TABLE | `core.schedule_occurrences` | id UUID, schedule_id UUID, scheduled_date DATE, transaction_id UUID, is_completed BOOLEAN, completed_at TIMESTAMPTZ, is_skipped BOOLEAN, created_at TIMESTAMPTZ · FK → core.schedules, core.transactions |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 821 | CREATE INDEX | `idx_schedule_occurrences_schedule` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 828 | CREATE TABLE | `core.debts` | id UUID, user_id UUID, debt_type debt_type_enum, counterparty_name VARCHAR(255), principal_amount money_pos, remaining_amount money_nonneg, currency_code currency_code, interest_rate NUMERIC(5,2), start_date DATE, due_date DATE, status debt_status_enum, linked_account_id UUID, description TEXT, sync_seq BIGINT, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.currencies, core.accounts |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 849 | CREATE INDEX | `idx_debts_user_status` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 850 | CREATE INDEX | `idx_debts_due_date` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 853 | CREATE TABLE | `core.debt_payments` | id UUID, debt_id UUID, transaction_id UUID, payment_amount money_pos, principal_amount money_nonneg, interest_amount money_nonneg, payment_date DATE, note TEXT, created_at TIMESTAMPTZ · FK → core.debts, core.transactions |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 865 | CREATE INDEX | `idx_debt_payments_debt` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 872 | CREATE TABLE | `core.monthly_summaries` | id UUID, user_id UUID, category_id UUID, period_start DATE, period_end DATE, total_income money_nonneg, total_expense money_nonneg, net_amount money, transaction_count INTEGER, currency_code currency_code, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.users, core.categories, core.currencies |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 888 | CREATE INDEX | `idx_monthly_summaries_user_period` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 895 | CREATE TABLE | `core.features` | id UUID, code VARCHAR(50), name VARCHAR(100), description TEXT, is_active BOOLEAN |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 906 | CREATE TABLE | `core.subscription_features` | tier subscription_tier_enum, feature_code VARCHAR(50), limit_value INTEGER · FK → core.features |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 917 | CREATE TABLE | `core.feature_usage` | user_id UUID, feature_code VARCHAR(50), usage_count INTEGER, reset_at TIMESTAMPTZ · FK → core.users, core.features |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 928 | CREATE INDEX | `idx_feature_usage_reset` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 935 | CREATE TABLE | `ops.notifications` | id UUID, user_id UUID, channel notification_channel_enum, title VARCHAR(255), body TEXT, data JSONB, status notification_status_enum, sent_at TIMESTAMPTZ, read_at TIMESTAMPTZ, created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 948 | CREATE INDEX | `idx_notifications_user_status` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 951 | CREATE TABLE | `ops.device_tokens` | id UUID, user_id UUID, device_id VARCHAR(255), token VARCHAR(500), platform VARCHAR(20), is_active BOOLEAN, last_used_at TIMESTAMPTZ, created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 964 | CREATE TABLE | `ops.audit_logs` | id UUID, user_id UUID, action VARCHAR(100), entity_type VARCHAR(50), entity_id UUID, old_values JSONB, new_values JSONB, ip_address INET, user_agent TEXT, created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 977 | CREATE INDEX | `idx_audit_logs_user` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 978 | CREATE INDEX | `idx_audit_logs_entity` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 981 | CREATE TABLE | `ops.outbox_events` | id UUID, aggregate_type VARCHAR(50), aggregate_id UUID, event_type VARCHAR(100), payload JSONB, status job_status_enum, retry_count SMALLINT, processed_at TIMESTAMPTZ, created_at TIMESTAMPTZ |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 993 | CREATE INDEX | `idx_outbox_events_status` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 996 | CREATE TABLE | `ops.export_jobs` | id UUID, user_id UUID, export_type VARCHAR(50), filters JSONB, status job_status_enum, file_path TEXT, error_message TEXT, started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ, created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1009 | CREATE INDEX | `idx_export_jobs_user` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1012 | CREATE TABLE | `ops.backup_jobs` | id UUID, user_id UUID, backup_type VARCHAR(50), status job_status_enum, backup_path TEXT, file_size_bytes BIGINT, error_message TEXT, started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ, created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1025 | CREATE INDEX | `idx_backup_jobs_user` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1028 | CREATE TABLE | `ops.sync_tombstones` | id UUID, user_id UUID, entity_type VARCHAR(50), deleted_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1035 | CREATE INDEX | `idx_sync_tombstones_user` |  |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1038 | CREATE TABLE | `ops.reconciliation_logs` | id UUID, entity_type VARCHAR(50), entity_id UUID, field_name VARCHAR(50), expected_value NUMERIC(19,4), actual_value NUMERIC(19,4), difference NUMERIC(19,4), is_resolved BOOLEAN, created_at TIMESTAMPTZ |
| `backend/src/main/resources/db/migration/V1__init_schema.sql` | 1050 | CREATE INDEX | `idx_reconciliation_logs_unresolved` |  |
| `backend/src/main/resources/db/migration/V20__fix_debts_remaining_amount_nullable.sql` | 3 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V20__fix_debts_remaining_amount_nullable.sql` | 4 | ALTER COLUMN | `remaining_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V21__create_goal_milestones_table.sql` | 3 | CREATE TABLE | `core.goal_milestones` | id UUID, goal_id UUID, name VARCHAR(100), percentage INTEGER, target_amount NUMERIC(15,2), achieved BOOLEAN, achieved_at TIMESTAMP, reward VARCHAR(500), created_at TIMESTAMP, version INTEGER · FK → core.goals |
| `backend/src/main/resources/db/migration/V21__create_goal_milestones_table.sql` | 15 | CONSTRAINT | `fk_goal_milestone_goal` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V21__create_goal_milestones_table.sql` | 20 | CREATE INDEX | `idx_goal_milestone_goal_id` |  |
| `backend/src/main/resources/db/migration/V21__create_goal_milestones_table.sql` | 23 | CREATE INDEX | `idx_goal_milestone_achieved` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 3 | RENAME COLUMN | `and` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 4 | ALTER TABLE | `core.goal_contributions` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 5 | RENAME COLUMN | `contribution_date` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 7 | ALTER TABLE | `core.goal_contributions` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 8 | ALTER COLUMN | `contributed_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 11 | ALTER TABLE | `core.goal_contributions` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 12 | ALTER COLUMN | `contributed_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 15 | DROP INDEX | `core.idx_goal_contributions_goal` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 16 | CREATE INDEX | `idx_goal_contribution_goal_id` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 17 | CREATE INDEX | `idx_goal_contribution_contributed_at` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 28 | ADD COLUMN | `source_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 28 | ALTER TABLE | `core.goal_contributions` |  |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 41 | ADD COLUMN | `version` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V22__fix_goal_contributions_column_names.sql` | 41 | ALTER TABLE | `core.goal_contributions` |  |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 4 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 4 | RENAME COLUMN | `payment_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 5 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 5 | RENAME COLUMN | `principal_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 6 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 6 | RENAME COLUMN | `interest_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 9 | ADD COLUMN | `account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 9 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 12 | ADD COLUMN | `payment_method` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 12 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 15 | ADD COLUMN | `version` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V23__fix_debt_payments_columns.sql` | 15 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 11 | CREATE TABLE | `core.notifications` | id UUID, user_id UUID, type VARCHAR(50), priority VARCHAR(20), title VARCHAR(255), body TEXT, icon_url VARCHAR(500), action_url VARCHAR(500), action_text VARCHAR(100), data TEXT, is_read BOOLEAN, read_at TIMESTAMP, created_at TIMESTAMP, updated_at TIMESTAMP, deleted_at TIMESTAMP, version BIGINT · FK → core.users |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 29 | CONSTRAINT | `fk_notifications_user` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 34 | CREATE INDEX | `idx_notifications_user_id` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 35 | CREATE INDEX | `idx_notifications_user_created` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 36 | CREATE INDEX | `idx_notifications_is_read` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 37 | CREATE INDEX | `idx_notifications_type` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 38 | CREATE INDEX | `idx_notifications_priority` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 39 | CREATE INDEX | `idx_notifications_deleted_at` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 42 | CREATE INDEX | `idx_notifications_user_unread` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 44 | CREATE INDEX | `idx_notifications_user_type` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 48 | CREATE TABLE | `core.notification_devices` | id UUID, user_id UUID, device_token VARCHAR(500), device_type VARCHAR(20), device_name VARCHAR(255), app_version VARCHAR(50), is_active BOOLEAN, last_used_at TIMESTAMP, registered_at TIMESTAMP, updated_at TIMESTAMP, version BIGINT · FK → core.users |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 61 | CONSTRAINT | `fk_notification_devices_user` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 63 | CONSTRAINT | `chk_notification_devices_type` | CHECK |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 68 | CREATE INDEX | `idx_notification_devices_user_id` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 69 | CREATE INDEX | `idx_notification_devices_token` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 70 | CREATE INDEX | `idx_notification_devices_active` |  |
| `backend/src/main/resources/db/migration/V24__create_notifications_tables.sql` | 73 | CREATE INDEX | `idx_notification_devices_user_active` |  |
| `backend/src/main/resources/db/migration/V25__create_group_invitations_table.sql` | 2 | CREATE TABLE | `core.group_invitations` | id UUID, group_id UUID, inviter_id UUID, invitee_id UUID, role VARCHAR(20), status VARCHAR(20), created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.groups, core.users, core.users |
| `backend/src/main/resources/db/migration/V25__create_group_invitations_table.sql` | 13 | CREATE INDEX | `idx_group_invitations_group` |  |
| `backend/src/main/resources/db/migration/V25__create_group_invitations_table.sql` | 14 | CREATE INDEX | `idx_group_invitations_invitee` |  |
| `backend/src/main/resources/db/migration/V25__create_group_invitations_table.sql` | 15 | CREATE INDEX | `idx_group_invitations_inviter` |  |
| `backend/src/main/resources/db/migration/V26__add_user_id_to_child_wallets.sql` | 2 | ADD COLUMN | `user_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V26__add_user_id_to_child_wallets.sql` | 2 | ALTER TABLE | `core.child_wallets` | FK → core.users |
| `backend/src/main/resources/db/migration/V26__add_user_id_to_child_wallets.sql` | 3 | ADD COLUMN | `child_username` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V26__add_user_id_to_child_wallets.sql` | 3 | ALTER TABLE | `core.child_wallets` |  |
| `backend/src/main/resources/db/migration/V26__add_user_id_to_child_wallets.sql` | 5 | CREATE INDEX | `idx_child_wallets_user` |  |
| `backend/src/main/resources/db/migration/V27__add_debt_collection_category.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V28__add_is_recalled_to_group_messages.sql` | 2 | ADD COLUMN | `is_recalled` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V28__add_is_recalled_to_group_messages.sql` | 2 | ALTER TABLE | `core.group_messages` |  |
| `backend/src/main/resources/db/migration/V29__create_group_message_reactions_table.sql` | 2 | CREATE TABLE | `core.group_message_reactions` | message_id UUID, user_id UUID, reaction VARCHAR(20), created_at TIMESTAMPTZ · FK → core.group_messages, core.users |
| `backend/src/main/resources/db/migration/V29__create_group_message_reactions_table.sql` | 10 | CREATE INDEX | `idx_message_reactions_message` |  |
| `backend/src/main/resources/db/migration/V2__add_username_to_users.sql` | 2 | ADD COLUMN | `username` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V2__add_username_to_users.sql` | 2 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V2__add_username_to_users.sql` | 5 | CREATE INDEX | `idx_users_username` |  |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 4 | CREATE TABLE | `core.group_funds` | id UUID, group_id UUID, currency CHAR(3), balance NUMERIC(19,4), created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, version BIGINT · FK → core.groups, core.currencies |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 14 | CREATE TABLE | `core.group_fund_contributions` | id UUID, fund_id UUID, contributor_user_id UUID, source_account_id UUID, personal_transaction_id UUID, amount NUMERIC(19,4), contributed_at DATE, note TEXT, created_at TIMESTAMPTZ · FK → core.group_funds, core.users, core.accounts, core.transactions |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 31 | ALTER TABLE | `core.group_expenses` | FK → core.accounts, core.transactions |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 32 | ADD COLUMN | `payment_source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 34 | ADD COLUMN | `source_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 35 | ADD COLUMN | `personal_transaction_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 37 | CREATE INDEX | `idx_group_fund_contributions_fund` |  |
| `backend/src/main/resources/db/migration/V30__add_group_funds_and_expense_sources.sql` | 38 | CREATE INDEX | `idx_group_expenses_payment_source` |  |
| `backend/src/main/resources/db/migration/V31__add_private_settlement_accounts.sql` | 1 | ALTER TABLE | `core.group_settlements` | FK → core.accounts, core.accounts, core.transactions, core.transactions |
| `backend/src/main/resources/db/migration/V31__add_private_settlement_accounts.sql` | 2 | ADD COLUMN | `from_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V31__add_private_settlement_accounts.sql` | 3 | ADD COLUMN | `to_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V31__add_private_settlement_accounts.sql` | 4 | ADD COLUMN | `outgoing_transaction_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V31__add_private_settlement_accounts.sql` | 5 | ADD COLUMN | `incoming_transaction_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V32__fix_group_invitation_pending_uniqueness.sql` | 3 | ALTER TABLE | `core.group_invitations` |  |
| `backend/src/main/resources/db/migration/V32__fix_group_invitation_pending_uniqueness.sql` | 4 | DROP CONSTRAINT | `uq_group_invitee_pending` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V32__fix_group_invitation_pending_uniqueness.sql` | 6 | DROP INDEX | `core.uq_group_invitee_pending` |  |
| `backend/src/main/resources/db/migration/V32__fix_group_invitation_pending_uniqueness.sql` | 8 | CREATE UNIQUE INDEX | `uq_group_invitee_pending` |  |
| `backend/src/main/resources/db/migration/V33__allow_comments_on_fund_contributions.sql` | 1 | ALTER TABLE | `core.transaction_comments` |  |
| `backend/src/main/resources/db/migration/V33__allow_comments_on_fund_contributions.sql` | 2 | DROP CONSTRAINT | `transaction_comments_commentable_type_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V33__allow_comments_on_fund_contributions.sql` | 4 | ALTER TABLE | `core.transaction_comments` |  |
| `backend/src/main/resources/db/migration/V33__allow_comments_on_fund_contributions.sql` | 5 | ADD CONSTRAINT | `transaction_comments_commentable_type_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V34__add_updated_at_to_child_chores.sql` | 1 | ALTER TABLE | `core.child_chores` |  |
| `backend/src/main/resources/db/migration/V34__add_updated_at_to_child_chores.sql` | 2 | ADD COLUMN | `updated_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V35__add_allowance_source_to_child_wallets.sql` | 1 | ALTER TABLE | `core.child_wallets` | FK → core.accounts |
| `backend/src/main/resources/db/migration/V35__add_allowance_source_to_child_wallets.sql` | 2 | ADD COLUMN | `allowance_source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V35__add_allowance_source_to_child_wallets.sql` | 3 | ADD COLUMN | `allowance_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 5 | DROP TABLE | `core.receipt_items` |  |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 6 | DROP TABLE | `core.receipts` |  |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 8 | CREATE TABLE | `core.receipts` | id UUID, user_id UUID, image_url TEXT, kind VARCHAR(20), merchant_name VARCHAR(500), transaction_date DATE, transaction_time TIME, total_amount BIGINT, currency VARCHAR(10), raw_text TEXT, confidence DECIMAL(3,2), needs_review BOOLEAN, ai_category_id VARCHAR(100), ai_category_name VARCHAR(200), ai_category_confidence DECIMAL(3,2), ai_category_source VARCHAR(50), transaction_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.users, core.transactions |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 30 | CREATE INDEX | `idx_receipts_user_id` |  |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 31 | CREATE INDEX | `idx_receipts_created_at` |  |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 33 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 34 | DROP CONSTRAINT | `transactions_receipt_id_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 36 | ALTER TABLE | `core.transactions` | FK → core.receipts |
| `backend/src/main/resources/db/migration/V36__create_receipts_table.sql` | 37 | ADD CONSTRAINT | `transactions_receipt_id_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V37__add_receipt_url_to_transactions.sql` | 2 | ADD COLUMN | `receipt_url` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V37__add_receipt_url_to_transactions.sql` | 2 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V38__allow_auth_tokens_null_user_and_add_email.sql` | 2 | ALTER COLUMN | `user_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V38__allow_auth_tokens_null_user_and_add_email.sql` | 2 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V38__allow_auth_tokens_null_user_and_add_email.sql` | 3 | ADD COLUMN | `email` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V38__allow_auth_tokens_null_user_and_add_email.sql` | 3 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V38__allow_auth_tokens_null_user_and_add_email.sql` | 4 | CREATE INDEX | `idx_auth_tokens_email` |  |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 5 | CREATE TABLE | `core.audit_logs` | id UUID, admin_id UUID, admin_username VARCHAR(100), admin_full_name VARCHAR(255), action VARCHAR(100), target_entity VARCHAR(100), target_id VARCHAR(255), description TEXT, ip_address VARCHAR(50), status VARCHAR(50), created_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 19 | CREATE INDEX | `idx_audit_logs_action` |  |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 20 | CREATE INDEX | `idx_audit_logs_target` |  |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 21 | CREATE INDEX | `idx_audit_logs_created_at` |  |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 23 | CREATE TABLE | `core.feedbacks` | id UUID, user_id UUID, title VARCHAR(255), content TEXT, category VARCHAR(50), priority VARCHAR(50), status VARCHAR(50), admin_reply TEXT, replied_at TIMESTAMPTZ, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.users |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 37 | CREATE INDEX | `idx_feedbacks_user_id` |  |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 38 | CREATE INDEX | `idx_feedbacks_status` |  |
| `backend/src/main/resources/db/migration/V39__create_audit_logs_and_feedbacks_tables.sql` | 39 | CREATE INDEX | `idx_feedbacks_created_at` |  |
| `backend/src/main/resources/db/migration/V3__add_avatar_url_to_users.sql` | 2 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V3__add_avatar_url_to_users.sql` | 3 | ADD COLUMN | `avatar_url` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V3__add_avatar_url_to_users.sql` | 6 | CREATE INDEX | `idx_users_avatar_url` |  |
| `backend/src/main/resources/db/migration/V40__create_notification_templates_table.sql` | 5 | CREATE TABLE | `core.notification_templates` | id UUID, code VARCHAR(100), title VARCHAR(255), body_template TEXT, trigger_event VARCHAR(100), schedule_cron VARCHAR(50), target_audience VARCHAR(50), priority VARCHAR(50), is_active BOOLEAN, total_dispatched BIGINT, last_dispatched_at TIMESTAMPTZ, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ |
| `backend/src/main/resources/db/migration/V41__create_system_settings_table.sql` | 5 | CREATE TABLE | `core.system_settings` | setting_key VARCHAR(100), setting_value TEXT, setting_group VARCHAR(50), description VARCHAR(500), updated_at TIMESTAMPTZ |
| `backend/src/main/resources/db/migration/V42__add_daily_evening_notification_template.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V43__fix_super_admin_username.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V44__clean_email_as_username.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql` | 2 | CREATE TABLE | `core.ai_chat_sessions` | id UUID, user_id UUID, title VARCHAR(255), created_at TIMESTAMP, updated_at TIMESTAMP · FK → core.users |
| `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql` | 8 | CONSTRAINT | `fk_ai_chat_sessions_user` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql` | 11 | CREATE TABLE | `core.ai_chat_messages` | id UUID, session_id UUID, author VARCHAR(20), text TEXT, kind VARCHAR(50), created_at TIMESTAMP · FK → core.ai_chat_sessions |
| `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql` | 18 | CONSTRAINT | `fk_ai_chat_messages_session` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql` | 21 | CREATE INDEX | `idx_ai_chat_sessions_user` |  |
| `backend/src/main/resources/db/migration/V45__create_ai_chat_history_tables.sql` | 22 | CREATE INDEX | `idx_ai_chat_messages_session` |  |
| `backend/src/main/resources/db/migration/V46__add_schedule_occurrence_notification_tracking.sql` | 1 | ALTER TABLE | `core.schedule_occurrences` |  |
| `backend/src/main/resources/db/migration/V46__add_schedule_occurrence_notification_tracking.sql` | 2 | ADD COLUMN | `notification_sent_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V47__create_user_notification_settings_table.sql` | 10 | CREATE TABLE | `core.user_notification_settings` | id UUID, user_id UUID, reminders_enabled BOOLEAN, debt_due_reminder BOOLEAN, schedule_due_reminder BOOLEAN, remind_advance_days INT, budget_alert_enabled BOOLEAN, budget_threshold_80 BOOLEAN, budget_threshold_100 BOOLEAN, balance_forecast_alert BOOLEAN, transaction_success_notify BOOLEAN, group_expense_notify BOOLEAN, weekly_report_notify BOOLEAN, monthly_report_notify BOOLEAN, sound_enabled BOOLEAN, vibrate_enabled BOOLEAN, created_at TIMESTAMP, updated_at TIMESTAMP · FK → core.users |
| `backend/src/main/resources/db/migration/V47__create_user_notification_settings_table.sql` | 41 | CONSTRAINT | `fk_user_notification_settings_user` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V47__create_user_notification_settings_table.sql` | 45 | CREATE INDEX | `idx_user_notification_settings_user_id` |  |
| `backend/src/main/resources/db/migration/V48__add_notification_enabled_to_group_members.sql` | 9 | ALTER TABLE | `core.group_members` |  |
| `backend/src/main/resources/db/migration/V48__add_notification_enabled_to_group_members.sql` | 10 | ADD COLUMN | `notification_enabled` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V49__add_2fa_and_login_alert_to_users.sql` | 10 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V49__add_2fa_and_login_alert_to_users.sql` | 11 | ADD COLUMN | `login_alert_enabled` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V4__insert_system_categories.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V50__include_group_fund_and_settlement_in_reports.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V51__expand_goals_icon_column_length.sql` | 2 | ALTER COLUMN | `icon` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V51__expand_goals_icon_column_length.sql` | 2 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V51__expand_goals_icon_column_length.sql` | 5 | ALTER COLUMN | `target_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V51__expand_goals_icon_column_length.sql` | 5 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V52__allow_negative_goal_contributions.sql` | 2 | ALTER COLUMN | `amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V52__allow_negative_goal_contributions.sql` | 2 | ALTER TABLE | `core.goal_contributions` |  |
| `backend/src/main/resources/db/migration/V53__add_savings_withdrawal_income_category.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V54__add_transaction_id_to_goal_contributions.sql` | 10 | ADD COLUMN | `transaction_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V54__add_transaction_id_to_goal_contributions.sql` | 10 | ALTER TABLE | `core.goal_contributions` | FK → core.transactions |
| `backend/src/main/resources/db/migration/V54__add_transaction_id_to_goal_contributions.sql` | 11 | CREATE INDEX | `idx_goal_contribution_transaction_id` |  |
| `backend/src/main/resources/db/migration/V55__update_weekly_report_notification_template_cron.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V56__add_idempotency_table.sql` | 6 | CREATE TABLE | `ops.idempotency_keys` | id UUID, idempotency_key VARCHAR(255), user_id UUID, endpoint VARCHAR(255), http_method VARCHAR(10), request_hash TEXT, status VARCHAR(50), response_body TEXT, response_status_code INT, resource_id UUID, resource_type VARCHAR(50), error_message TEXT, retry_count INT, created_at TIMESTAMP, completed_at TIMESTAMP, last_retry_at TIMESTAMP, expires_at TIMESTAMP |
| `backend/src/main/resources/db/migration/V56__add_idempotency_table.sql` | 43 | CONSTRAINT | `unique_idempotency_key_per_user` | UNIQUE |
| `backend/src/main/resources/db/migration/V56__add_idempotency_table.sql` | 47 | CREATE INDEX | `idx_idempotency_key_lookup` |  |
| `backend/src/main/resources/db/migration/V56__add_idempotency_table.sql` | 52 | CREATE INDEX | `idx_idempotency_expires` |  |
| `backend/src/main/resources/db/migration/V56__add_idempotency_table.sql` | 57 | CREATE INDEX | `idx_idempotency_created_at` |  |
| `backend/src/main/resources/db/migration/V56__add_idempotency_table.sql` | 61 | CREATE INDEX | `idx_idempotency_user_id` |  |
| `backend/src/main/resources/db/migration/V57__merge_duplicate_system_categories.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 44 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 44 | DROP CONSTRAINT | `users_preferred_currency_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 45 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 45 | DROP CONSTRAINT | `users_base_currency_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 46 | ALTER TABLE | `core.groups` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 46 | DROP CONSTRAINT | `groups_base_currency_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 47 | ALTER TABLE | `core.group_funds` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 47 | DROP CONSTRAINT | `group_funds_currency_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 48 | ALTER TABLE | `core.group_expenses` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 48 | DROP CONSTRAINT | `group_expenses_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 49 | ALTER TABLE | `core.group_settlements` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 49 | DROP CONSTRAINT | `group_settlements_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 50 | ALTER TABLE | `core.accounts` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 50 | DROP CONSTRAINT | `accounts_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 51 | ALTER TABLE | `core.receipts` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 51 | DROP CONSTRAINT | `receipts_currency_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 52 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 52 | DROP CONSTRAINT | `budgets_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 53 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 53 | DROP CONSTRAINT | `goals_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 54 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 54 | DROP CONSTRAINT | `debts_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 57 | ALTER TABLE | `core.schedules` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 57 | DROP CONSTRAINT | `schedules_template_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 58 | ALTER TABLE | `core.monthly_summaries` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 58 | DROP CONSTRAINT | `monthly_summaries_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 59 | ALTER TABLE | `core.assets` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 59 | DROP CONSTRAINT | `assets_currency_code_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 62 | ALTER COLUMN | `preferred_currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 62 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 63 | ALTER COLUMN | `base_currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 63 | ALTER TABLE | `core.groups` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 64 | ALTER COLUMN | `currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 64 | ALTER TABLE | `core.group_funds` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 65 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 65 | ALTER TABLE | `core.accounts` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 66 | ALTER COLUMN | `currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 66 | ALTER TABLE | `core.receipts` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 67 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 67 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 68 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 68 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 69 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 69 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 70 | ALTER COLUMN | `currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 70 | ALTER TABLE | `core.child_wallets` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 76 | ALTER COLUMN | `template_currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 76 | ALTER TABLE | `core.schedules` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 83 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 83 | ALTER TABLE | `core.monthly_summaries` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 90 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 90 | ALTER TABLE | `core.assets` |  |
| `backend/src/main/resources/db/migration/V58__remove_currency_support.sql` | 95 | DROP TABLE | `core.currencies` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 5 | ALTER TABLE | `core.group_members` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 6 | ADD COLUMN | `can_view_family_expenses` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 7 | ADD COLUMN | `is_child_profile` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 8 | ADD COLUMN | `linked_child_wallet_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 11 | ALTER TABLE | `core.group_members` | FK → core.child_wallets |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 12 | ADD CONSTRAINT | `fk_group_members_linked_child_wallet` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 18 | CREATE INDEX | `idx_group_members_linked_child_wallet` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 23 | CREATE TABLE | `core.child_data_sharing_requests` | id UUID, child_wallet_id UUID, child_user_id UUID, requested_by_user_id UUID, group_id UUID, requested_level VARCHAR(20), status VARCHAR(20), request_reason TEXT, rejection_reason TEXT, requested_at TIMESTAMP, responded_at TIMESTAMP, expires_at TIMESTAMP, revoked_at TIMESTAMP, updated_at TIMESTAMP, notes TEXT, ON DELETE, ON DELETE, ON DELETE, ON DELETE · FK → core.child_wallets, core.users, core.users, core.groups |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 41 | CONSTRAINT | `fk_sharing_requests_child_wallet` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 46 | CONSTRAINT | `fk_sharing_requests_child_user` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 51 | CONSTRAINT | `fk_sharing_requests_requested_by` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 56 | CONSTRAINT | `fk_sharing_requests_group` | FOREIGN KEY |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 63 | CREATE INDEX | `idx_sharing_requests_child_wallet` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 66 | CREATE INDEX | `idx_sharing_requests_child_user` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 69 | CREATE INDEX | `idx_sharing_requests_requested_by` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 72 | CREATE INDEX | `idx_sharing_requests_group` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 75 | CREATE INDEX | `idx_sharing_requests_status` |  |
| `backend/src/main/resources/db/migration/V59__add_child_data_sharing_features.sql` | 80 | CREATE INDEX | `idx_sharing_requests_active` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 3 | DROP TABLE | `core.schedule_occurrences` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 4 | DROP TABLE | `core.schedules` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 7 | CREATE TABLE | `core.schedules` | id BIGSERIAL, user_id UUID, schedule_type VARCHAR(20), name VARCHAR(255), recurrence_rule VARCHAR(500), recurrence_text VARCHAR(255), start_date DATE, end_date DATE, next_occurrence_date DATE, status VARCHAR(20), template_transaction_type VARCHAR(20), template_account_id UUID, template_to_account_id UUID, template_amount NUMERIC(19, 4), template_currency_code VARCHAR(3), template_category_id UUID, template_merchant_id UUID, template_description TEXT, template_note TEXT, reminder_message TEXT, auto_execute BOOLEAN, notification_enabled BOOLEAN, notification_time_before_minutes INTEGER, notification_channels VARCHAR(100), total_occurrences INTEGER, executed_count INTEGER, skipped_count INTEGER, failed_count INTEGER, last_executed_at TIMESTAMP, paused_at TIMESTAMP, pause_reason TEXT, created_at TIMESTAMP, updated_at TIMESTAMP, deleted_at TIMESTAMP, version INTEGER · FK → core.users, core.accounts, core.accounts, core.categories, core.merchants |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 45 | CREATE INDEX | `idx_schedules_user_id` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 46 | CREATE INDEX | `idx_schedules_status` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 47 | CREATE INDEX | `idx_schedules_type` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 48 | CREATE INDEX | `idx_schedules_next_occurrence` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 49 | CREATE INDEX | `idx_schedules_user_status` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 52 | CREATE TABLE | `core.schedule_occurrences` | id BIGSERIAL, schedule_id BIGINT, scheduled_date DATE, status VARCHAR(20), transaction_id UUID, executed_at TIMESTAMP, actual_execution_date DATE, skip_reason TEXT, skipped_at TIMESTAMP, failure_reason TEXT, failed_at TIMESTAMP, retry_count INTEGER, note TEXT, created_at TIMESTAMP, version INTEGER · FK → core.schedules, core.transactions |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 70 | CREATE INDEX | `idx_occurrences_schedule_id` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 71 | CREATE INDEX | `idx_occurrences_status` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 72 | CREATE INDEX | `idx_occurrences_scheduled_date` |  |
| `backend/src/main/resources/db/migration/V5__fix_schedules_tables_schema.sql` | 73 | CREATE INDEX | `idx_occurrences_schedule_status` |  |
| `backend/src/main/resources/db/migration/V60__add_dimensions_to_group_message_attachments.sql` | 2 | ALTER TABLE | `core.group_message_attachments` |  |
| `backend/src/main/resources/db/migration/V60__add_dimensions_to_group_message_attachments.sql` | 3 | ADD COLUMN | `width` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V60__add_dimensions_to_group_message_attachments.sql` | 4 | ADD COLUMN | `height` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 1 | CREATE TABLE | `core.finai_pending_actions` | id UUID, user_id UUID, conversation_id UUID, plan_id UUID, tool_name VARCHAR(100), arguments_json TEXT, preview_json TEXT, status VARCHAR(30), idempotency_key VARCHAR(100), created_at TIMESTAMPTZ, expires_at TIMESTAMPTZ, confirmed_at TIMESTAMPTZ, executed_at TIMESTAMPTZ, result_json TEXT, error TEXT, version BIGINT, status IN · FK → core.users, core.ai_chat_sessions |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 18 | CONSTRAINT | `ck_finai_pending_action_status` | CHECK |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 23 | CREATE INDEX | `idx_finai_actions_user_created` |  |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 25 | CREATE INDEX | `idx_finai_actions_conversation` |  |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 27 | CREATE INDEX | `idx_finai_actions_pending_expiry` |  |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 30 | CREATE TABLE | `core.finai_action_audit_logs` | id UUID, action_id UUID, user_id UUID, tool_name VARCHAR(100), event VARCHAR(50), status VARCHAR(30), detail TEXT, created_at TIMESTAMPTZ · FK → core.finai_pending_actions, core.users |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 41 | CREATE INDEX | `idx_finai_action_audit_action` |  |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 44 | ALTER TABLE | `core.ai_chat_messages` |  |
| `backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql` | 45 | ADD COLUMN | `metadata_json` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V62__add_date_of_birth_to_users.sql` | 2 | ADD COLUMN | `date_of_birth` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V62__add_date_of_birth_to_users.sql` | 2 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V63__fix_users_username_partial_unique.sql` | 3 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V63__fix_users_username_partial_unique.sql` | 3 | DROP CONSTRAINT | `users_username_key` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V63__fix_users_username_partial_unique.sql` | 6 | DROP INDEX | `core.idx_users_username` |  |
| `backend/src/main/resources/db/migration/V63__fix_users_username_partial_unique.sql` | 9 | CREATE UNIQUE INDEX | `idx_users_username_active` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 5 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 5 | DROP CONSTRAINT | `transactions_merchant_id_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 6 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 6 | DROP COLUMN | `merchant_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 8 | ALTER TABLE | `core.schedules` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 8 | DROP CONSTRAINT | `schedules_template_merchant_id_fkey` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 9 | ALTER TABLE | `core.schedules` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 9 | DROP COLUMN | `template_merchant_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 12 | DROP TABLE | `core.transaction_tags` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 13 | DROP TABLE | `core.tags` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 14 | DROP TABLE | `core.merchants` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 16 | DROP TABLE | `core.goal_milestones` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 18 | DROP TABLE | `core.asset_valuations` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 19 | DROP TABLE | `core.assets` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 22 | DROP TABLE | `core.mfa_credentials` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 23 | DROP TABLE | `core.attachments` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 24 | DROP TABLE | `core.exchange_rates` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 25 | DROP TABLE | `core.user_profiles` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 27 | DROP TABLE | `ops.notifications` |  |
| `backend/src/main/resources/db/migration/V64__remove_abandoned_and_legacy_tables.sql` | 28 | DROP TABLE | `ops.device_tokens` |  |
| `backend/src/main/resources/db/migration/V65__drop_orphaned_legacy_enums.sql` | 6 | ALTER COLUMN | `source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V65__drop_orphaned_legacy_enums.sql` | 6 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 6 | ALTER TABLE | `core.accounts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 7 | ALTER COLUMN | `credit_limit` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 8 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 9 | ADD CONSTRAINT | `chk_accounts_credit_limit_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 9 | ALTER TABLE | `core.accounts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 10 | ADD CONSTRAINT | `chk_accounts_currency_code_iso` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 10 | ALTER TABLE | `core.accounts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 13 | ALTER TABLE | `core.budget_items` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 14 | ALTER COLUMN | `allocated_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 15 | ADD CONSTRAINT | `chk_budget_items_allocated_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 15 | ALTER TABLE | `core.budget_items` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 18 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 19 | ALTER COLUMN | `alert_threshold_pct` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 20 | ALTER COLUMN | `amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 21 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 22 | ADD CONSTRAINT | `chk_budgets_alert_threshold_pct` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 22 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 23 | ADD CONSTRAINT | `chk_budgets_amount_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 23 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 24 | ADD CONSTRAINT | `chk_budgets_currency_code_iso` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 24 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 27 | ALTER TABLE | `core.categories` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 28 | ALTER COLUMN | `default_budget_ratio` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 29 | ADD CONSTRAINT | `chk_categories_default_budget_ratio` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 29 | ALTER TABLE | `core.categories` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 32 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 33 | ALTER COLUMN | `amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 34 | ALTER COLUMN | `interest_paid` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 35 | ALTER COLUMN | `principal_paid` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 36 | ADD CONSTRAINT | `chk_debt_payments_amount_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 36 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 37 | ADD CONSTRAINT | `chk_debt_payments_interest_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 37 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 38 | ADD CONSTRAINT | `chk_debt_payments_principal_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 38 | ALTER TABLE | `core.debt_payments` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 41 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 42 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 43 | ALTER COLUMN | `principal_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 44 | ALTER COLUMN | `remaining_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 45 | ADD CONSTRAINT | `chk_debts_currency_code_iso` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 45 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 46 | ADD CONSTRAINT | `chk_debts_principal_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 46 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 47 | ADD CONSTRAINT | `chk_debts_remaining_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 47 | ALTER TABLE | `core.debts` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 50 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 51 | ALTER COLUMN | `auto_save_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 52 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 53 | ALTER COLUMN | `current_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 54 | ALTER COLUMN | `target_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 55 | ADD CONSTRAINT | `chk_goals_auto_save_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 55 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 56 | ADD CONSTRAINT | `chk_goals_currency_code_iso` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 56 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 57 | ADD CONSTRAINT | `chk_goals_current_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 57 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 58 | ADD CONSTRAINT | `chk_goals_target_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 58 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 61 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 62 | ALTER COLUMN | `ai_confidence` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 63 | ALTER COLUMN | `amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 64 | ALTER COLUMN | `base_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 65 | ALTER COLUMN | `base_fee` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 66 | ALTER COLUMN | `currency_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 67 | ALTER COLUMN | `fee_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 68 | ALTER COLUMN | `to_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 69 | ADD CONSTRAINT | `chk_transactions_ai_confidence` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 69 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 70 | ADD CONSTRAINT | `chk_transactions_amount_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 70 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 71 | ADD CONSTRAINT | `chk_transactions_base_amount_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 71 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 72 | ADD CONSTRAINT | `chk_transactions_base_fee_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 72 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 73 | ADD CONSTRAINT | `chk_transactions_currency_code_iso` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 73 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 74 | ADD CONSTRAINT | `chk_transactions_fee_nonneg` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 74 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 75 | ADD CONSTRAINT | `chk_transactions_to_amount_pos` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 75 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 78 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 79 | ALTER COLUMN | `email` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 80 | ALTER COLUMN | `preferred_currency` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 81 | ADD CONSTRAINT | `chk_users_email_format` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 81 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 82 | ADD CONSTRAINT | `chk_users_preferred_currency_iso` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V66__align_domain_columns_for_hibernate_validation.sql` | 82 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V67__add_transaction_balance_before_after.sql` | 2 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V67__add_transaction_balance_before_after.sql` | 3 | ADD COLUMN | `balance_before` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V67__add_transaction_balance_before_after.sql` | 4 | ADD COLUMN | `balance_after` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 25 | ALTER TABLE | `ops.audit_logs` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 26 | ALTER COLUMN | `entity_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 27 | ALTER COLUMN | `ip_address` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 30 | ALTER TABLE | `ops.audit_logs` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 31 | ADD COLUMN | `event_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 32 | ADD COLUMN | `occurred_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 33 | ADD COLUMN | `event_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 34 | ADD COLUMN | `event_category` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 35 | ADD COLUMN | `severity` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 36 | ADD COLUMN | `outcome` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 37 | ADD COLUMN | `actor_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 38 | ADD COLUMN | `actor_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 39 | ADD COLUMN | `actor_role` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 40 | ADD COLUMN | `subject_user_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 41 | ADD COLUMN | `source` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 42 | ADD COLUMN | `related_resource_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 43 | ADD COLUMN | `group_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 44 | ADD COLUMN | `request_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 45 | ADD COLUMN | `correlation_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 46 | ADD COLUMN | `http_method` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 47 | ADD COLUMN | `endpoint` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 48 | ADD COLUMN | `changed_fields` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 49 | ADD COLUMN | `metadata` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 50 | ADD COLUMN | `reason_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 51 | ADD COLUMN | `error_code` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 54 | CREATE INDEX | `idx_ops_audit_occurred_at` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 57 | CREATE INDEX | `idx_ops_audit_actor_occurred` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 60 | CREATE INDEX | `idx_ops_audit_event_type_occurred` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 63 | CREATE INDEX | `idx_ops_audit_resource_occurred` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 66 | CREATE INDEX | `idx_ops_audit_request_id` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 70 | CREATE INDEX | `idx_ops_audit_correlation_id` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 74 | CREATE INDEX | `idx_ops_audit_security_high` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 78 | CREATE UNIQUE INDEX | `idx_ops_audit_event_id_unique` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 83 | CREATE OR REPLACE FUNCTION | `ops.prevent_audit_log_mutation` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 95 | DROP TRIGGER | `trg_ops_audit_logs_append_only` |  |
| `backend/src/main/resources/db/migration/V68__extend_ops_audit_logs.sql` | 96 | CREATE TRIGGER | `trg_ops_audit_logs_append_only` |  |
| `backend/src/main/resources/db/migration/V69__add_user_session_version.sql` | 1 | ADD COLUMN | `session_version` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V69__add_user_session_version.sql` | 1 | ALTER TABLE | `core.users` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 7 | DROP TABLE | `core.transaction_comments` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 8 | DROP TABLE | `core.child_chores` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 9 | DROP TABLE | `core.child_spend_requests` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 10 | DROP TABLE | `core.child_wallets` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 11 | DROP TABLE | `core.group_activities` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 12 | DROP TABLE | `core.group_invitations` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 13 | DROP TABLE | `core.group_message_reads` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 14 | DROP TABLE | `core.group_message_attachments` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 15 | DROP TABLE | `core.group_messages` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 16 | DROP TABLE | `core.group_settlements` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 17 | DROP TABLE | `core.group_expense_splits` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 18 | DROP TABLE | `core.group_expenses` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 19 | DROP TABLE | `core.shared_resources` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 20 | DROP TABLE | `core.group_members` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 21 | DROP TABLE | `core.groups` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 26 | CREATE TABLE | `core.groups` | id UUID, name VARCHAR(120), description VARCHAR(500), group_type VARCHAR(20), owner_id UUID, base_currency CHAR(3), avatar_key TEXT, status VARCHAR(20), settings JSONB, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.users, core.currencies |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 42 | CREATE INDEX | `idx_groups_owner` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 43 | CREATE INDEX | `idx_groups_status` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 48 | DROP TABLE | `core.group_members` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 50 | CREATE TABLE | `core.group_members` | group_id UUID, user_id UUID, role VARCHAR(20), contribution_ratio NUMERIC(5,2), joined_at TIMESTAMPTZ · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 59 | CREATE INDEX | `idx_group_members_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 64 | CREATE TABLE | `core.group_expenses` | id UUID, group_id UUID, description VARCHAR(300), amount NUMERIC(19,4), currency CHAR(3), paid_by_user_id UUID, category_id UUID, split_method VARCHAR(20), expense_date DATE, notes TEXT, receipt_key TEXT, location JSONB, created_by_user_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.groups, core.users, core.categories, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 84 | CREATE INDEX | `idx_group_expenses_group` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 85 | CREATE INDEX | `idx_group_expenses_paid_by` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 86 | CREATE INDEX | `idx_group_expenses_category` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 91 | CREATE TABLE | `core.group_expense_splits` | id UUID, expense_id UUID, user_id UUID, amount NUMERIC(19,4), percentage NUMERIC(5,2), shares NUMERIC(10,2) · FK → core.group_expenses, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 100 | CREATE INDEX | `idx_expense_splits_expense` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 101 | CREATE INDEX | `idx_expense_splits_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 106 | CREATE TABLE | `core.group_settlements` | id UUID, group_id UUID, from_user_id UUID, to_user_id UUID, amount NUMERIC(19,4), currency CHAR(3), payment_method VARCHAR(50), settlement_date DATE, notes TEXT, proof_key TEXT, status VARCHAR(20), created_at TIMESTAMPTZ, confirmed_at TIMESTAMPTZ, rejected_at TIMESTAMPTZ, rejection_reason TEXT · FK → core.groups, core.users, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 125 | CREATE INDEX | `idx_settlements_group` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 126 | CREATE INDEX | `idx_settlements_from_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 127 | CREATE INDEX | `idx_settlements_to_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 128 | CREATE INDEX | `idx_settlements_status` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 133 | CREATE TABLE | `core.transaction_comments` | id UUID, group_id UUID, commentable_type VARCHAR(20), commentable_id UUID, user_id UUID, content TEXT, parent_comment_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ · FK → core.groups, core.users, core.transaction_comments |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 145 | CREATE INDEX | `idx_comments_commentable` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 146 | CREATE INDEX | `idx_comments_parent` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 147 | CREATE INDEX | `idx_comments_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 152 | CREATE TABLE | `core.group_activities` | id UUID, group_id UUID, activity_type VARCHAR(50), user_id UUID, description VARCHAR(500), metadata JSONB, created_at TIMESTAMPTZ · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 162 | CREATE INDEX | `idx_activities_group` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 163 | CREATE INDEX | `idx_activities_type` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 164 | CREATE INDEX | `idx_activities_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 169 | CREATE TABLE | `core.group_messages` | id UUID, group_id UUID, sender_id UUID, message_type VARCHAR(20), content TEXT, reply_to_message_id UUID, expense_id UUID, mentioned_user_ids JSONB, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ · FK → core.groups, core.users, core.group_messages, core.group_expenses |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 183 | CREATE INDEX | `idx_messages_group` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 184 | CREATE INDEX | `idx_messages_sender` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 185 | CREATE INDEX | `idx_messages_expense` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 190 | CREATE TABLE | `core.group_message_attachments` | id UUID, message_id UUID, file_key TEXT, file_name VARCHAR(255), mime_type VARCHAR(100), file_size BIGINT, thumbnail_key TEXT · FK → core.group_messages |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 200 | CREATE INDEX | `idx_message_attachments_message` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 205 | CREATE TABLE | `core.group_message_reads` | message_id UUID, user_id UUID, read_at TIMESTAMPTZ · FK → core.group_messages, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 212 | CREATE INDEX | `idx_message_reads_user` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 217 | CREATE TABLE | `core.child_wallets` | id UUID, group_id UUID, child_name VARCHAR(150), date_of_birth DATE, avatar_key TEXT, balance NUMERIC(19,4), currency CHAR(3), weekly_allowance NUMERIC(19,4), next_allowance_date DATE, privacy_level VARCHAR(20), spend_limit_daily NUMERIC(19,4), spend_limit_weekly NUMERIC(19,4), allowed_categories JSONB, require_approval_above NUMERIC(19,4), settings JSONB, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, deleted_at TIMESTAMPTZ, version BIGINT · FK → core.groups |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 239 | CREATE INDEX | `idx_child_wallets_group` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 244 | CREATE TABLE | `core.child_spend_requests` | id UUID, wallet_id UUID, amount NUMERIC(19,4), category_id UUID, description VARCHAR(300), notes TEXT, image_key TEXT, status VARCHAR(20), responded_by_user_id UUID, responded_at TIMESTAMPTZ, response_notes TEXT, rejection_reason TEXT, transaction_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, cancelled_at TIMESTAMPTZ · FK → core.child_wallets, core.categories, core.users, core.transactions |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 263 | CREATE INDEX | `idx_spend_requests_wallet` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 264 | CREATE INDEX | `idx_spend_requests_status` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 269 | CREATE TABLE | `core.child_chores` | id UUID, wallet_id UUID, title VARCHAR(200), description TEXT, reward_amount NUMERIC(19,4), frequency VARCHAR(20), due_date DATE, difficulty VARCHAR(20), estimated_minutes INTEGER, icon VARCHAR(10), status VARCHAR(20), proof_image_key TEXT, completion_notes TEXT, completed_at TIMESTAMPTZ, approved_by_user_id UUID, approved_at TIMESTAMPTZ, feedback TEXT, rejected_at TIMESTAMPTZ, rejection_reason TEXT, created_at TIMESTAMPTZ · FK → core.child_wallets, core.users |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 292 | CREATE INDEX | `idx_chores_wallet` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 293 | CREATE INDEX | `idx_chores_status` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 294 | CREATE INDEX | `idx_chores_due_date` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 301 | CREATE OR REPLACE FUNCTION | `update_groups_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 309 | CREATE TRIGGER | `trg_groups_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 315 | CREATE OR REPLACE FUNCTION | `update_group_expenses_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 323 | CREATE TRIGGER | `trg_group_expenses_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 329 | CREATE OR REPLACE FUNCTION | `update_child_wallets_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 337 | CREATE TRIGGER | `trg_child_wallets_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 343 | CREATE OR REPLACE FUNCTION | `update_comments_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 351 | CREATE TRIGGER | `trg_comments_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 357 | CREATE OR REPLACE FUNCTION | `update_messages_updated_at` |  |
| `backend/src/main/resources/db/migration/V6__create_groups_tables.sql` | 365 | CREATE TRIGGER | `trg_messages_updated_at` |  |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 1 | ALTER TABLE | `core.feedbacks` | FK → core.users |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 2 | ADD COLUMN | `processed_by` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 3 | ADD COLUMN | `processed_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 5 | CREATE TABLE | `core.feedback_history` | id uuid, feedback_id uuid, processed_by uuid, previous_status varchar(50), next_status varchar(50), request_hash varchar(64), created_at timestamptz · FK → core.feedbacks, core.users |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 15 | CREATE TABLE | `core.broadcast_campaigns` | id uuid, created_by uuid, title varchar(255), body text, audience varchar(20), priority varchar(20), action_url varchar(500), action_text varchar(100), expected_count bigint, notification_count bigint, last_user_id uuid, status varchar(20), created_at timestamptz, completed_at timestamptz · FK → core.users |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 32 | ALTER TABLE | `core.notifications` | FK → core.broadcast_campaigns |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 33 | ADD COLUMN | `broadcast_campaign_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V70__admin_feedback_and_broadcast_workflows.sql` | 34 | ADD CONSTRAINT | `uq_broadcast_notification_recipient` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V71__service_request_metrics.sql` | 1 | CREATE TABLE | `ops.service_request_metrics` | id bigint, request_id varchar(64), operation varchar(32), subject_hash char(64), dedup_key char(64), started_at timestamptz, duration_ms bigint, outcome varchar(12), error_code varchar(40), response_type varchar(24), provider varchar(24), model varchar(80), input_tokens bigint, output_tokens bigint, model_rounds integer, provider_calls integer, provider_retries integer, provider_ms bigint, provider_errors jsonb, provider_last_success timestamptz, tool_calls jsonb, engine varchar(24), engine_calls integer, engine_ms bigint, confidence numeric(5,4), needs_review boolean, receipt_saved boolean, attempts integer |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 3 | CREATE TABLE | `core.group_finance_configs` | group_id UUID, use_shared_fund BOOLEAN, use_contribution_periods BOOLEAN, allow_member_splits BOOLEAN, allow_debt_simplification BOOLEAN, allow_fund_reimbursements BOOLEAN, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, version BIGINT · FK → core.groups |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 13 | CONSTRAINT | `chk_finance_config_simplification` | CHECK |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 15 | CONSTRAINT | `chk_finance_config_periods` | CHECK |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 17 | CONSTRAINT | `chk_finance_config_reimbursements` | CHECK |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 32 | CREATE TABLE | `core.contribution_periods` | id UUID, group_id UUID, name VARCHAR(160), description TEXT, start_date DATE, due_date DATE, allocation_method VARCHAR(20), frequency VARCHAR(20), required_total NUMERIC(19,4), fundraising_target NUMERIC(19,4), status VARCHAR(20), recurrence_key VARCHAR(180), created_by_user_id UUID, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, closed_at TIMESTAMPTZ, cancelled_at TIMESTAMPTZ, version BIGINT · FK → core.groups, core.users |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 54 | CONSTRAINT | `chk_contribution_period_dates` | CHECK |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 55 | CONSTRAINT | `uq_contribution_period_recurrence` | UNIQUE |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 58 | CREATE INDEX | `idx_contribution_period_group_status` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 61 | CREATE UNIQUE INDEX | `uq_contribution_period_one_active` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 64 | CREATE TABLE | `core.member_contribution_obligations` | id UUID, period_id UUID, user_id UUID, required_amount NUMERIC(19,4), allocation_percentage NUMERIC(7,4), exempt BOOLEAN, exemption_reason VARCHAR(300), created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, version BIGINT · FK → core.contribution_periods, core.users |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 76 | CONSTRAINT | `uq_period_member_obligation` | UNIQUE |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 77 | CONSTRAINT | `chk_exempt_obligation_amount` | CHECK |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 80 | CREATE INDEX | `idx_contribution_obligation_user` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 83 | ALTER TABLE | `core.group_fund_contributions` | FK → core.contribution_periods, core.users, core.users |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 84 | ALTER COLUMN | `source_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 85 | ADD COLUMN | `period_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 86 | ADD COLUMN | `source_type` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 88 | ADD COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 90 | ADD COLUMN | `confirmed_by_user_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 91 | ADD COLUMN | `confirmed_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 92 | ADD COLUMN | `rejected_by_user_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 93 | ADD COLUMN | `rejected_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 94 | ADD COLUMN | `rejection_reason` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 95 | ADD COLUMN | `idempotency_key` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 96 | ADD COLUMN | `version` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 102 | CREATE UNIQUE INDEX | `uq_group_contribution_idempotency` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 105 | CREATE INDEX | `idx_group_contribution_period_status` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 108 | ALTER TABLE | `core.group_expense_splits` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 109 | ADD CONSTRAINT | `uq_group_expense_split_member` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 111 | ALTER TABLE | `core.group_expenses` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 112 | ADD COLUMN | `financial_purpose` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 121 | CREATE TABLE | `core.fund_reimbursements` | id UUID, group_id UUID, expense_id UUID, beneficiary_user_id UUID, total_amount NUMERIC(19,4), reimbursed_amount NUMERIC(19,4), status VARCHAR(20), created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, cancelled_at TIMESTAMPTZ, version BIGINT · FK → core.groups, core.group_expenses, core.users |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 134 | CONSTRAINT | `chk_reimbursement_progress` | CHECK |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 137 | CREATE INDEX | `idx_fund_reimbursement_group_status` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 140 | CREATE TABLE | `core.fund_reimbursement_payments` | id UUID, reimbursement_id UUID, amount NUMERIC(19,4), destination_account_id UUID, personal_transaction_id UUID, paid_by_user_id UUID, paid_at TIMESTAMPTZ, note TEXT, idempotency_key VARCHAR(100) · FK → core.fund_reimbursements, core.accounts, core.transactions, core.users |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 150 | CONSTRAINT | `uq_reimbursement_payment_idempotency` | UNIQUE |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 154 | ALTER TABLE | `core.group_settlements` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 155 | ADD COLUMN | `cancelled_at` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 156 | ADD COLUMN | `version` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 158 | ALTER TABLE | `core.group_settlements` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 158 | DROP CONSTRAINT | `group_settlements_status_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 159 | ALTER TABLE | `core.group_settlements` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 160 | ADD CONSTRAINT | `group_settlements_status_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 163 | CREATE OR REPLACE FUNCTION | `core.touch_group_finance_updated_at` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 171 | CREATE TRIGGER | `trg_group_finance_configs_updated_at` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 175 | CREATE TRIGGER | `trg_contribution_periods_updated_at` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 179 | CREATE TRIGGER | `trg_member_obligations_updated_at` |  |
| `backend/src/main/resources/db/migration/V72__group_finance_business_model.sql` | 183 | CREATE TRIGGER | `trg_fund_reimbursements_updated_at` |  |
| `backend/src/main/resources/db/migration/V73__group_reimbursement_wallet_consent.sql` | 1 | ALTER TABLE | `core.fund_reimbursements` | FK → core.accounts |
| `backend/src/main/resources/db/migration/V73__group_reimbursement_wallet_consent.sql` | 2 | ADD COLUMN | `authorized_account_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V74__personal_group_cost_projection.sql` | 2 | CREATE VIEW | `core.personal_report_entries` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 1 | CREATE TABLE | `ops.ai_gateway_state` | id smallint, stream_cursor varchar(40), ingested_at timestamptz |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 8 | CREATE TABLE | `ops.ai_gateway_events` | event_id varchar(40), completed_at timestamptz, request_id varchar(64), logical_id varchar(64), call_id varchar(64), kind varchar(24), service varchar(28), model varchar(80), quota_model varchar(80), alias varchar(80), quota_group varchar(80), attempt smallint, outcome varchar(24), http_status smallint, input_tokens bigint, output_tokens bigint, provider_ms double, queue_ms double, admission_ms double, request_elapsed_ms double, inflight integer, fallback_from varchar(80), cooldown_seconds double, transitions jsonb, test_mode varchar(8) |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 35 | CREATE INDEX | `ai_gateway_events_recent` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 36 | CREATE INDEX | `ai_gateway_events_request` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 37 | CREATE INDEX | `ai_gateway_events_logical` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 38 | CREATE INDEX | `ai_gateway_events_scope` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 39 | CREATE INDEX | `ai_gateway_events_alias` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 41 | CREATE TABLE | `ops.ai_gateway_config_versions` | version bigint, config jsonb, actor_id uuid, change_type varchar(30), created_at timestamptz |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 49 | CREATE TABLE | `ops.ai_gateway_alerts` | id uuid, fingerprint varchar(240), type varchar(40), severity varchar(12), quota_group varchar(80), alias varchar(80), service varchar(28), metric_value double, threshold double, first_detected_at timestamptz, last_detected_at timestamptz, occurrences integer, acknowledged_by uuid, acknowledged_at timestamptz, resolved_at timestamptz |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 66 | CREATE UNIQUE INDEX | `ai_gateway_alerts_open` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 67 | CREATE INDEX | `ai_gateway_alerts_recent` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 69 | CREATE TABLE | `ops.ai_gateway_load_tests` | id uuid, actor_id uuid, mode varchar(8), service varchar(28), status varchar(16), config jsonb, processed integer, result jsonb, reason varchar(80), cancel_requested boolean, created_at timestamptz, started_at timestamptz, finished_at timestamptz |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 84 | CREATE UNIQUE INDEX | `ai_gateway_load_tests_one_active` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 86 | CREATE INDEX | `ai_gateway_load_tests_recent` |  |
| `backend/src/main/resources/db/migration/V75__ai_gateway_management.sql` | 88 | CREATE TABLE | `ops.ai_gateway_rate_limits` | actor_id uuid, operation varchar(24), next_at timestamptz |
| `backend/src/main/resources/db/migration/V76__add_failed_status_to_child_chores.sql` | 17 | ALTER TABLE | `core.child_chores` |  |
| `backend/src/main/resources/db/migration/V76__add_failed_status_to_child_chores.sql` | 18 | ADD CONSTRAINT | `child_chores_status_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V77__messaging_and_schedule_integrity.sql` | 11 | ALTER TABLE | `core.schedule_occurrences` |  |
| `backend/src/main/resources/db/migration/V77__messaging_and_schedule_integrity.sql` | 12 | ADD CONSTRAINT | `uq_schedule_occurrence_date` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V77__messaging_and_schedule_integrity.sql` | 14 | ALTER TABLE | `core.group_messages` |  |
| `backend/src/main/resources/db/migration/V77__messaging_and_schedule_integrity.sql` | 15 | ADD COLUMN | `client_message_key` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V77__messaging_and_schedule_integrity.sql` | 16 | ADD COLUMN | `client_payload_hash` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V77__messaging_and_schedule_integrity.sql` | 18 | CREATE UNIQUE INDEX | `uq_group_message_client_key` |  |
| `backend/src/main/resources/db/migration/V78__messaging_notification_history_indexes.sql` | 3 | CREATE INDEX | `idx_group_messages_live_history` |  |
| `backend/src/main/resources/db/migration/V78__messaging_notification_history_indexes.sql` | 6 | CREATE INDEX | `idx_notifications_live_history` |  |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 3 | ALTER TABLE | `core.notifications` |  |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 4 | ADD COLUMN | `dedup_key` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 5 | ADD COLUMN | `outbox_event_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 8 | CREATE UNIQUE INDEX | `uq_notifications_recipient_dedup` |  |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 11 | CREATE TABLE | `core.notification_outbox` | id uuid, event_type varchar(48), aggregate_type varchar(40), aggregate_id varchar(100), actor_id uuid, occurred_at timestamptz, schema_version smallint, correlation_id varchar(100), business_key varchar(240), payload jsonb, status varchar(12), attempt_count integer, next_attempt_at timestamptz, claimed_at timestamptz, claimed_by uuid, claim_token uuid, lease_until timestamptz, created_at timestamptz, processed_at timestamptz, last_error_code varchar(48) |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 35 | CREATE INDEX | `idx_notification_outbox_due` |  |
| `backend/src/main/resources/db/migration/V79__notification_outbox_and_dedup.sql` | 37 | CREATE INDEX | `idx_notification_outbox_retention` |  |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 23 | ALTER TABLE | `core.schedule_occurrences` |  |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 23 | DROP COLUMN | `transaction_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 26 | ALTER TABLE | `core.schedule_occurrences` |  |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 27 | ADD COLUMN | `transaction_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 30 | ALTER TABLE | `core.schedule_occurrences` | FK → core.transactions |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 31 | ADD CONSTRAINT | `fk_schedule_occurrences_transaction` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 37 | DROP INDEX | `core.idx_occurrences_transaction_id` |  |
| `backend/src/main/resources/db/migration/V7__ensure_schedule_occurrences_transaction_id_uuid.sql` | 38 | CREATE INDEX | `idx_occurrences_transaction_id` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 4 | CREATE FUNCTION | `core.realtime_signal` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 14 | CREATE FUNCTION | `core.realtime_message_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 33 | CREATE TRIGGER | `realtime_message_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 36 | CREATE FUNCTION | `core.realtime_reaction_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 47 | CREATE TRIGGER | `realtime_reaction_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 50 | CREATE FUNCTION | `core.realtime_receipts_created` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 59 | CREATE TRIGGER | `realtime_receipts_created` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 62 | CREATE FUNCTION | `core.realtime_membership_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 75 | CREATE TRIGGER | `realtime_membership_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 78 | CREATE FUNCTION | `core.realtime_group_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 90 | CREATE TRIGGER | `realtime_group_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 93 | CREATE FUNCTION | `core.realtime_notification_created` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 111 | CREATE TRIGGER | `realtime_notification_created` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 114 | CREATE FUNCTION | `core.realtime_notification_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 133 | CREATE TRIGGER | `realtime_notification_changed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 137 | CREATE FUNCTION | `core.realtime_notification_removed` |  |
| `backend/src/main/resources/db/migration/V80__realtime_commit_signals.sql` | 147 | CREATE TRIGGER | `realtime_notification_removed` |  |
| `backend/src/main/resources/db/migration/V81__track_auth_session_identity.sql` | 1 | ADD COLUMN | `session_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V81__track_auth_session_identity.sql` | 1 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V81__track_auth_session_identity.sql` | 21 | ALTER COLUMN | `session_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V81__track_auth_session_identity.sql` | 21 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V81__track_auth_session_identity.sql` | 23 | CREATE INDEX | `ix_refresh_tokens_active_session` |  |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 1 | ADD COLUMN | `failed_attempts` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 1 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 3 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 3 | DROP CONSTRAINT | `auth_tokens_token_type_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 4 | ADD CONSTRAINT | `auth_tokens_token_type_check` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 4 | ALTER TABLE | `core.auth_tokens` |  |
| `backend/src/main/resources/db/migration/V82__separate_and_limit_auth_challenges.sql` | 11 | CREATE INDEX | `ix_auth_tokens_user_type_created` |  |
| `backend/src/main/resources/db/migration/V83__hash_refresh_tokens.sql` | 1 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V83__hash_refresh_tokens.sql` | 1 | RENAME COLUMN | `token` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V83__hash_refresh_tokens.sql` | 3 | ALTER TABLE | `core.refresh_tokens` |  |
| `backend/src/main/resources/db/migration/V83__hash_refresh_tokens.sql` | 4 | ALTER COLUMN | `token_hash` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V84__add_receipt_processed_flag.sql` | 1 | ALTER TABLE | `core.receipts` |  |
| `backend/src/main/resources/db/migration/V84__add_receipt_processed_flag.sql` | 2 | ADD COLUMN | `is_processed` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V85__record_transaction_receipt_upload_provenance.sql` | 1 | ALTER TABLE | `core.transactions` |  |
| `backend/src/main/resources/db/migration/V85__record_transaction_receipt_upload_provenance.sql` | 2 | ADD COLUMN | `uploaded_receipt_path` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V85__record_transaction_receipt_upload_provenance.sql` | 4 | CREATE UNIQUE INDEX | `idx_transactions_uploaded_receipt_path` |  |
| `backend/src/main/resources/db/migration/V85__record_transaction_receipt_upload_provenance.sql` | 8 | CREATE INDEX | `idx_receipts_image_url_user_id` |  |
| `backend/src/main/resources/db/migration/V86__bind_child_spend_receipts.sql` | 1 | ALTER TABLE | `core.child_spend_requests` | FK → core.receipts |
| `backend/src/main/resources/db/migration/V86__bind_child_spend_receipts.sql` | 2 | ADD COLUMN | `receipt_id` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V86__bind_child_spend_receipts.sql` | 4 | CREATE INDEX | `idx_child_spend_receipt_id` |  |
| `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql` | 1 | CREATE TABLE | `core.financial_briefing_preferences` | user_id uuid, enabled boolean, notify_at_eight boolean · FK → core.users |
| `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql` | 7 | CREATE TABLE | `core.daily_financial_briefings` | id uuid, user_id uuid, local_date date, timezone text, notify_at timestamptz, status text, started_at timestamptz, dismissed_at timestamptz, notified_at timestamptz, cooldown_until timestamptz, focus text · FK → core.users |
| `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql` | 23 | CREATE UNIQUE INDEX | `daily_financial_briefings_single_worker` |  |
| `backend/src/main/resources/db/migration/V87__daily_financial_briefings.sql` | 25 | CREATE INDEX | `daily_financial_briefings_notify_due` |  |
| `backend/src/main/resources/db/migration/V88__daily_financial_briefing_content.sql` | 1 | ALTER TABLE | `core.daily_financial_briefings` |  |
| `backend/src/main/resources/db/migration/V88__daily_financial_briefing_content.sql` | 2 | ADD COLUMN | `insight` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V8__fix_budget_amount_columns.sql` | 3 | ALTER COLUMN | `amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V8__fix_budget_amount_columns.sql` | 3 | ALTER TABLE | `core.budgets` |  |
| `backend/src/main/resources/db/migration/V8__fix_budget_amount_columns.sql` | 4 | ALTER COLUMN | `allocated_amount` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V8__fix_budget_amount_columns.sql` | 4 | ALTER TABLE | `core.budget_items` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 2 | DROP INDEX | `core.idx_goals_target_date` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 3 | DROP INDEX | `core.idx_goals_user_status` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 4 | DROP INDEX | `core.idx_goal_status` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 6 | ALTER COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 6 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 7 | ALTER COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 7 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 8 | ALTER COLUMN | `status` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 8 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 10 | ALTER COLUMN | `priority` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 10 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 11 | ALTER COLUMN | `priority` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 11 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 12 | ALTER COLUMN | `priority` | Đọc kèm ALTER TABLE trong migration |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 12 | ALTER TABLE | `core.goals` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 14 | CREATE INDEX | `idx_goal_status` |  |
| `backend/src/main/resources/db/migration/V9__fix_goals_enum_columns.sql` | 15 | CREATE INDEX | `idx_goal_user_status` |  |
| `database/demo-seed/init-demo.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `database/demo-seed/verify.sql` | 1 | Dữ liệu / SQL khác | — |  |
| `database/demo-seed/verify_runtime.sql` | 1 | Dữ liệu / SQL khác | — |  |

</details>

## Phụ lục C — Kiểm thử và hạ tầng

<details>
<summary>Thống kê test, fixture, harness và artifact theo nhóm</summary>

| Module | Nhóm thư mục | Loại | File |
| --- | --- | --- | --- |
| acceptance-finai | (root/test tree) | project | 2 |
| acceptance-finai | evidence | protected | 166 |
| acceptance-finai | harness | artifact | 5 |
| acceptance-finai | harness | project | 206 |
| acceptance-finai | live-p4 | project | 2 |
| acceptance-finai | recovered | protected | 657 |
| acceptance-finai | secrets | project | 1 |
| acceptance-finai | tools | artifact | 3 |
| acceptance-finai | tools | project | 13 |
| ai | ocr-service | artifact | 3 |
| ai | ocr-service | project | 3 |
| backend | (root/test tree) | artifact | 584 |
| backend | (root/test tree) | project | 74 |
| backend | (root/test tree) | vendor | 481 |
| frontend-app | node_modules | vendor | 424 |
| frontend-web | node_modules | vendor | 481 |
| node_modules | @playwright | vendor | 11 |
| node_modules | playwright | vendor | 9 |
| pfm-ai-service | (root/test tree) | artifact | 43 |
| pfm-ai-service | (root/test tree) | project | 27 |
| pfm-ai-service | (root/test tree) | vendor | 7234 |
| tests | (root/test tree) | project | 5 |
| tests | finai-acceptance | artifact | 19 |
| tests | finai-acceptance | project | 31 |
| tests | finai-p0 | artifact | 1 |
| tests | finai-p0 | project | 6 |
| tests | finai-p1 | artifact | 7 |
| tests | finai-p1 | project | 26 |
| tests | finai-security | project | 1 |
| tests | finai-voice | artifact | 8 |
| tests | finai-voice | project | 26 |
| tests | realtime | project | 1 |

</details>

<details>
<summary>Cấu hình hạ tầng và script có tên nhận diện</summary>

| Đường dẫn | Git |
| --- | --- |
| `acceptance-finai/harness/finai-26-tools/compose.r5.yml` | untracked |
| `acceptance-finai/harness/finai-26-tools/fixture26.py` | untracked |
| `acceptance-finai/harness/finai-26-tools/release/compose.1116.yml` | untracked |
| `acceptance-finai/harness/finai-26-tools/release/rollback.1116.yml` | untracked |
| `acceptance-finai/harness/finai-answer-quality/plain-aq/plain_gate_fixture.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-alert.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-analysis-edge.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-analysis-edge2.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-family.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/clone/seed-large.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/clone/verify60.py` | untracked |
| `acceptance-finai/harness/finai-defect-repair/release/compose.1116.defect.yml` | untracked |
| `acceptance-finai/harness/finai-final-perf/release/compose.1116.final.yml` | untracked |
| `acceptance-finai/harness/finai-final-perf/release/rollback/compose.r1-python.yml` | untracked |
| `acceptance-finai/harness/finai-final-perf/release/rollback/compose.r2-isolated.yml` | untracked |
| `acceptance-finai/harness/finai-phase6-1/release/compose.1116.yml` | untracked |
| `acceptance-finai/harness/finai-phase6-1/release/rollback.1116.yml` | untracked |
| `acceptance-finai/harness/finai-phase6/release/compose.1116.yml` | untracked |
| `acceptance-finai/harness/finai-phase6/release/rollback.1116.yml` | untracked |
| `acceptance-finai/harness/finai-plain-text/compose.yml` | untracked |
| `acceptance-finai/harness/finai-plain-text/plain_gate_fixture.py` | untracked |
| `acceptance-finai/harness/finai-router-improvement/benchmark.py` | untracked |
| `acceptance-finai/harness/finai-router-improvement/clone/compose.override.yml` | untracked |
| `acceptance-finai/harness/finai-security-repair/release/compose.1116.backend.yml` | untracked |
| `acceptance-finai/harness/finai-security-repair/release/compose.1116.yml` | untracked |
| `acceptance-finai/harness/finai-security-repair/release/rollback.1116.backend.yml` | untracked |
| `acceptance-finai/harness/finai-security-repair/release/rollback.1116.yml` | untracked |
| `acceptance-finai/harness/finai-voice-timeline/nginx.conf` | untracked |
| `acceptance-finai/harness/finai-write-resume/write_resume_fixture.py` | untracked |
| `acceptance-finai/tools/playwright.p4.config.ts` | untracked |
| `backend/src/main/resources/application.yml` | tracked |
| `database/demo-seed/seed_ecosystem.py` | tracked |
| `database/demo-seed/verify.sql` | tracked |
| `database/demo-seed/verify_runtime.sql` | tracked |
| `docker-compose.demo.local.yml` | tracked |
| `docker-compose.demo.yml` | tracked |
| `docker-compose.prod.yml` | tracked |
| `docker-compose.voice.local.yml` | untracked |
| `docker-compose.yml` | tracked |
| `frontend-web/e2e/group-finance-fixture.sql` | tracked |
| `frontend-web/nginx.conf` | tracked |
| `nginx/nginx.conf` | tracked |
| `pfm-ai-service/benchmark_ai.py` | tracked |
| `pfm-ai-service/benchmark_ai_gateway.py` | tracked |
| `pfm-ai-service/finai_analysis/verify.py` | untracked |
| `pfm-ai-service/seed_data.py` | tracked |
| `pfm-ai-service/seed_ecosystem.py` | tracked |
| `pfm-ai-service/seed_forecast_data.py` | tracked |
| `pfm-ai-service/seed_real_history.py` | tracked |
| `tests/finai-acceptance/gemini_native_benchmark.py` | untracked |
| `tests/finai-acceptance/verbatim_fixture.py` | untracked |
| `tests/finai-p1/clone_rollback_gate.py` | untracked |
| `tests/finai-voice/voice_phase3_rollback.py` | untracked |
| `tests/finai-voice/voice_timeline_fixture.py` | untracked |

</details>

**Kết thúc Phase 1. Chờ PO phê duyệt trước khi triển khai cleanup.**
