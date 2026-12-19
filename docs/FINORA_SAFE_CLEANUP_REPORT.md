# Finora — Safe Removal & Repository Cleanup

**Tạm dừng Cleanup Phase 3. Bản build từ Compose chuẩn đang chạy tại localhost:1116. PO triển khai VPS sau khi duyệt nội dung release.**

## Bàn giao Compose chuẩn — 19/12/2026

Các lệnh ở mục này lưu mốc trước khi sắp xếp package FinAI. Lệnh hiện hành cho 1116 nằm trong [mục Release cuối](./FINORA_RELEASE_READINESS.md#release-cuối-sau-khi-sắp-xếp-finai).

- [`docker-compose.yml`](../docker-compose.yml) build Backend, Web, FinAI và OCR trực tiếp từ source. PostgreSQL, Redis và Nginx dùng image upstream. Production dùng profile `prod`, không nạp dữ liệu demo, secret hay file trong `acceptance-finai`. Cấu hình local cũ chỉ được giữ trong bộ rollback nằm ngoài Git. Hướng dẫn và biến môi trường nằm trong [README](../README.md#triển-khai-production) và [`.env.example`](../.env.example).
- FinAI source-built khớp SHA-256 của 60 file runtime chung với `94fc5f51d10d`, gồm model Voice, và bộ package Python khớp phiên bản. Các script thử, seed và SQLite cục bộ nằm ngoài image. Web build theo cấu hình 1116 có cả 152 file tĩnh khớp SHA-256 với `4c5bb92cb6ab`. Backend có 132 JAR thư viện và 88 file migration khớp từng byte với `8b42f062b819`. Chênh lệch bytecode tập trung ở `FinancialAnalysisDataService`, `FinAiToolExecutor` và các class lồng nhau, có dấu hiệu sinh từ compiler khác. Bộ test ToolExecutor, receipt và Voice chạy **49/49 đạt**.
- Stack cô lập chạy đủ bảy service. Flyway cài mới lên V88, kiểm tra nghiêm ngặt đạt. Smoke qua ingress có đăng nhập thử, FinAI Chat xác định và READ hội thoại, Daily Briefing, Voice ticket và WebSocket `session.ready`. Ảnh hóa đơn tổng hợp qua PaddleOCR trả HTTP 200 với loại `paid`. Câu Chat cần suy luận trên clone thiếu khóa Gemini đi tới backend READ rồi trả lỗi provider. Phiên kiểm thử đóng gói dùng **0 HTTP Gemini** và không gửi audio đến Groq/Speechify.
- Bản sao riêng của database 1116 khởi động Backend mới với Hibernate validate và kết nối chỉ đọc. Lịch sử Flyway của DB cũ có khác biệt đã tồn tại so với các migration chính thức, dù không có migration mới trong JAR. Khi chuyển 1116 chỉ tắt Flyway ở override local. Production cài mới vẫn bật validate và không tự baseline. Không chạy `flyway repair` trên DB đang dùng.
- 1116 chạy FinAI `644a1eba946f`, Backend `7a1a91c66ccd`, Web `6075ddfbda49`, OCR `ed2b89d4920f` và Nginx `25a0ee122bb0`. PostgreSQL và Redis giữ container và volume cũ. Upload giữ volume và quyền hiện tại, nên override 1116 giữ UID backend cũ. Backend trên bản cài production mới chạy non-root. Bộ nhớ OCR chuyển nguyên trạng sang `finance_app_ocr_memory`. Schema, lịch sử Flyway và đối soát số liệu nghiệp vụ trước/sau khớp.
- [Bộ bàn giao và rollback 1116](../backups/1116-standard-compose-20261219-104950/handover.json) ghim cả image mới và bản nghiệm thu trước đó, ghi checksum PostgreSQL, bản sao upload và SQLite OCR. Test container, network và volume chỉ thuộc project xác minh đã được dọn. Chạy hai lệnh dưới đây từ thư mục gốc khi cần khởi động lại ứng dụng hoặc quay lui image. PostgreSQL và Redis hiện có tiếp tục phục vụ.

```bash
# Khởi động lại bộ image Compose đã bàn giao
WEB_BIND_ADDRESS=0.0.0.0 WEB_PORT=1116 docker compose -p finance_app \
  -f docker-compose.yml -f backups/1116-standard-compose-20261219-104950/active.compose.json \
  up -d --no-deps --no-build --pull never --wait backend pfm-ai-service frontend-web ocr-service nginx

# Quay lại bộ image trước khi chuẩn hóa
WEB_BIND_ADDRESS=0.0.0.0 WEB_PORT=1116 docker compose -p finance_app \
  -f docker-compose.yml -f backups/1116-standard-compose-20261219-104950/rollback.compose.json \
  up -d --no-deps --no-build --pull never --wait backend pfm-ai-service frontend-web ocr-service nginx
```

**Trước khi xuất bản repository.** Source dùng để build nằm trong working tree. Một số file cần cho bản clone vẫn chưa được đưa vào Git, gồm migration V87/V88, package FinAI, mã Daily Briefing/Voice, model Silero, prompt STT và constraints Python. Đưa các thay đổi nghiệp vụ đã nghiệm thu và file build cần thiết vào bản release sau khi duyệt. Git đã track `ai/ocr-service/classify_data/user_memory.db`, `pfm-ai-service/pfm.db` và venv từ trước. Hai SQLite từng xuất hiện trong lịch sử. Cần tách dữ liệu cá nhân và các artifact khỏi kênh xuất bản trước khi chia sẻ repository. Các file này đã bị loại khỏi image. Backup, override có thể chứa cấu hình local và hồ sơ nghiệm thu thật phải ở ngoài bản release công khai. Chưa commit, push hoặc SSH vào VPS.

## Khôi phục baseline Phase 4.1 — 19/12/2026, 10:03 (UTC+7)

**PASS cho khôi phục runtime và smoke kỹ thuật.** PO chọn bộ Phase 4.1 trong HANDOVER-MANIFEST.json làm baseline nghiệm thu. Cổng 1116 đã trở về đúng bộ image bàn giao, chờ PO kiểm thử tay và xác nhận Feature Freeze. Phần truy nguyên bên dưới ghi lại trạng thái trước khôi phục.

### Cổng dữ liệu trước khi chuyển

- PostgreSQL 15.19 sẵn sàng qua TCP trong network hiện có. Backend và FinAI theo Compose đóng băng đều trỏ tới postgres:5432/finance_db. Database có 78 bảng nghiệp vụ/schema ngoài system catalog, dùng volume **finance_app_postgres_data**. PostgreSQL, Redis, OCR và Nginx giữ nguyên container ID và thời điểm khởi động. Backend vẫn dùng volume **finance_app_upload_data**.
- Lần đối chiếu đầu thấy 7 phiên bản Flyway có checksum hoặc tên khác JAR (**V11, V35, V36, V51, V57, V58, V59**). Đã dừng trước khi chuyển và xác minh **toàn bộ 89 dòng lịch sử Flyway**, gồm các trường của mỗi dòng, giống backup ngay trước đồng bộ Phase 4.1. DDL toàn schema sau chuẩn hóa cũng khớp backup, SHA-256 **8e3d6c56e989a4a1e0e6f8c325daeb595552f251ac9b70c29b5da1b0cdedbc32**. Các khác biệt metadata đã có từ trước trên baseline đã chạy. Cấu hình artifact giữ **validate-on-migrate=false**, target **88**, và mọi phiên bản V1–V88 đã có trong lịch sử.
- Đã tạo backup mới trước chuyển runtime. Archive PostgreSQL custom có **78 mục TABLE DATA**, đọc và giải nén toàn bộ bằng pg_restore qua stdout vào /dev/null, không nạp dữ liệu. SHA-256 **cbbedcf629ccd11843c99c0f3ba0d92fd58219da3885d4d9e845ce1d422c4bb4**. [Backup trước khôi phục](../backups/finance_app-before-p41-restore-20261219-100153-389600.dump.sha256)
- Sau chuyển, kiểm tra lại cùng fingerprint lịch sử Flyway **72b82c04ec965175be13db6363604623498bd8fdc962e5361f9f9470682ee1b6** và fingerprint schema. Cả hai khớp. Log Backend ghi “No migration necessary”. Không reset, seed hoặc ghi đè dữ liệu bằng backup.

### Runtime và smoke sau khi chuyển

| Service | Image ID rút gọn | Xác minh |
| --- | --- | --- |
| FinAI | 4eec805da537 | Image bàn giao, không dùng bind mount /app. Cờ attempts/timeout/deadline reserve là 2/18/2. Health nội bộ HTTP 200. |
| Backend | 8b42f062b819 | Chạy JAR /opt/finora/finora.jar, SHA-256 **9d4a026b8f1e689f2917ca87f913a25ba7653aae07418b6d621baa59206aa98d**. Profile demo, giữ volume uploads, health nội bộ UP. |
| Web | 4c5bb92cb6ab | Nginx trả trang gốc HTTP 200. SHA-256 index.html **ce1723acb9459140cff8a91a904df754c22cf133916aa2741a935780644d1e0d**. Entry JS index-CeOdR0VY.js và CSS index-CBThMkm_.css trả 200, khớp bản bàn giao và chứa route/UI Daily Briefing. |

Đã kiểm cấu hình Nginx và reload để cập nhật upstream. GET qua 1116 đến actuator, accounts và Daily Briefing (today, preferences) trả **401** khi chưa đăng nhập. Kết quả xác nhận ingress nối đúng tới Backend và Web đang phục vụ bundle có Daily Briefing. Luồng Daily Briefing với phiên người dùng còn thuộc kiểm thử tay của PO. Smoke chỉ dùng health, GET và hash. Không gọi Gemini, không chạy bộ regression/unit test, không build hoặc kéo image.

### Lệnh chuẩn và rollback

Từ gốc D:\DATN, chạy bằng Git Bash:

~~~sh
bash acceptance-finai/live-p4/sync-1116.sh start
~~~

Lệnh kiểm ID của ba image, xác minh PostgreSQL volume, lịch sử Flyway và schema, tạo và kiểm tra một backup mới rồi chạy Compose gốc **kèm cấu hình đóng băng và override chọn đúng ba image**. Chỉ chọn backend, pfm-ai-service, frontend-web với no-deps/no-build/pull never. Lượt này dùng cùng lệnh với đối số là đường dẫn backup vừa kiểm tra. Với localhost:1116, dùng lệnh này thay cho up từ Compose gốc. [Script khởi động](../acceptance-finai/live-p4/sync-1116.sh)

Nếu PO yêu cầu rollback về bộ rollback trong manifest:

~~~sh
bash acceptance-finai/live-p4/sync-1116.sh rollback
~~~

Rollback đã ghim FinAI **1116-defect-r1**, Backend **1116-final** và Web **1116-final**, kiểm tra Flyway/schema trước và sau, giữ volumes và reload Nginx. Chỉ đổi runtime, không restore backup. Lệnh rollback được chuẩn bị và kiểm cú pháp, chưa chạy trên 1116.

**Sẵn sàng để PO kiểm thử tay trên 1116. Cleanup Phase 3 vẫn chờ xác nhận Feature Freeze.**

## Cập nhật bàn giao FinAI Phase 4.1 — 19/12/2026, khoảng 09:50 (UTC+7)

## Truy nguyên chênh lệch image trên localhost:1116

**Kết luận.** Cổng 1116 hiện phục vụ một bộ runtime khác bản bàn giao. Ba container được tạo lại vào khoảng **09:47:55–09:47:57 ngày 19/12/2026 (UTC+7)** và khởi động khoảng **09:48:12–09:48:13**. Cả ba mang label Compose chỉ tới **D:\DATN\docker-compose.yml**, không có override đóng băng và override chọn image Phase 4.1. Mount và biến môi trường của chúng khớp cấu hình Compose gốc khi đối chiếu trên máy. Ngày build trong image history có trước lần tạo lại, cho thấy Compose đã dùng lại các image sẵn có. Lịch sự kiện Docker cho cửa sổ này không còn trả bản ghi liên quan, nên chưa xác định được ai đã chạy lệnh cụ thể hoặc từ công cụ nào.

| Service | Ngày build image đang chạy (UTC+7) | Ngày build image bàn giao (UTC+7) | Hệ quả của việc dùng Compose gốc |
| --- | --- | --- | --- |
| FinAI | 16/12 22:46:45 | 19/12 01:57:40 | Image nền cũ, nhưng thư mục /app và prompt STT đọc từ bind mount. |
| Backend | 29/11 10:04:38 | 19/12 01:57:46 | Maven chạy từ source mount và /app/target/classes, thay cho artifact JAR cố định. |
| Web | 16/12 22:37:49 | 18/12 15:41:11 | Nginx đọc bundle cũ đóng trong image, không có mount đè nội dung Web. |

### FinAI — Python khớp ở mount hiện tại

- So SHA-256 từng file của **68 module Python ngoài test** tại /app và finai_analysis giữa container đang chạy và image bàn giao. **68/68 khớp**, không có file thừa hoặc thiếu trong phạm vi này. SHA-256 của danh mục tên file/hash chuẩn hóa ở cả hai phía là **a4cc77031988903bfe80919dd5e13ca8d1ceddf29f15e08c277895c91d2aea43**. Hai manifest requirements, model ONNX và prompt STT cũng khớp theo byte. Tên và phiên bản của **105 Python distributions** đều khớp. Đây là đối chiếu phiên bản package, chưa băm từng file đã cài của mỗi package.
- Image hiện tại khi bỏ mount có **49 module Python ngoài test**. So với image Phase 4.1, **35 giống, 14 khác, thiếu 19**. Các file khác gồm main.py, action_agent.py, finai_conversation.py, finai_evidence.py, finai_read_safety.py và các file Voice. Phần thiếu gồm Daily Briefing, advisor/advice, toàn bộ finai_analysis và intent policy. Các khác biệt này nằm trong image nền, hiện được mount /app che phủ.
- Khi gộp biến mặc định của image và cấu hình service, toàn bộ **97 tên/giá trị môi trường** cấu hình FinAI khớp cấu hình Phase 4.1 được tái dựng. Ba cờ model attempts, timeout và deadline reserve lần lượt là **2, 18 giây, 2 giây**. Không in các giá trị bí mật. Bind mount có thể đổi theo workspace, nên phép băm xác nhận file đang nhìn thấy ở thời điểm kiểm tra, không thay việc xác nhận bộ image/manifest nghiệm thu.

### Backend — class Maven và profile chạy khác

- JAR cục bộ và **/opt/finora/finora.jar** bên trong image bàn giao có cùng SHA-256 **9d4a026b8f1e689f2917ca87f913a25ba7653aae07418b6d621baa59206aa98d**. Backend đang chạy bằng **mvn spring-boot:run**. Tiến trình FinanceApplication xác nhận classpath **/app/target/classes**, chưa thấy JAR ứng dụng được dùng. /app/src và /app/pom.xml là bind mount, /root/.m2 và /app/uploads là volume.
- So **1.222** class/resource của runtime Maven với **1.224** trong BOOT-INF/classes của JAR bàn giao. **1.214 khớp, 8 khác hash, 2 chỉ có trong JAR**. Tập khác nằm ở **FinancialAnalysisDataService.class**, **FinancialAnalysisDataService$Window.class**, **FinAiToolExecutor.class**, **FinAiToolExecutor$PreparedAction.class** và **FinAiToolExecutor$3–$6.class**. **FinAiToolExecutor$7.class** và **$8.class** chỉ có trong JAR. SHA-256 danh mục class/resource là **4197489f63545bf67fa4ed2ec5857cd51c8fd54c06599743504924e97518e196** hiện tại và **b8456492dc64e337517a849edd8c7f7f5664ae8990c60d4f6575ed2988511f5d** cho JAR.
- Chênh lệch chạm hai vùng **dữ liệu phân tích** (recent rows, nợ, mục tiêu, lịch) và **FinAI tool execution** (READ, WRITE, prepare, tài chính nhóm). Javap cho thấy khác cách đặt tên lambda, sinh class phụ và hạ switch. Với các method chính đã đối chiếu, tập hằng chuỗi và call site có tên trùng. Đây là dấu hiệu có chênh lệch do biên dịch; chưa có bằng chứng đủ để quy các byte khác đó thành thay đổi nghiệp vụ hay khẳng định hai binary tương đương hoàn toàn.
- Trong **132 JAR** của classpath hiện tại và **132 JAR** của JAR bàn giao, **131 khớp SHA-256**. Classpath Maven có **lombok-1.18.46.jar**, gói bàn giao có **spring-boot-jarmode-tools-4.1.1.jar**.
- Runtime Backend có khác biệt cấu hình đã xác nhận. **SPRING_PROFILES_ACTIVE=prod** hiện tại, bản bàn giao dùng **demo**. **SPRING_FLYWAY_ENABLED** và **SPRING_FLYWAY_TARGET** đang unset, đối chiếu override bàn giao là **true** và **88**. Hai cờ **APP_ANALYTICS_DAILY_BRIEFING_ENABLED** và **APP_ANALYTICS_DAILY_BRIEFING_DEVELOPMENT_TRIGGER** cũng khác. JVM hiện tại không có tham số timezone riêng của lệnh chạy JAR, dù biến TZ cả hai là Asia/Ho_Chi_Minh. Kiểm tra này chỉ đọc cấu hình, không suy ra có migration đã chạy và không truy cập database.

### Web — bundle khác nội dung chức năng

- So **152 file Web** và **1 cấu hình Nginx** mỗi phía. **105/153** khớp cả đường dẫn lẫn SHA-256. Sau khi chuẩn hóa tên asset có hash, vẫn có **24 file khác nội dung**. SHA-256 danh mục Web bundle là **3f96fd14addab183b29cd8d609c7744f48574df2e3835b7dfee9fd1445463f83** hiện tại và **fe42c940d0f28a7007e9b6a7bc410b3e56bf4385df9be118f0b143bf24fc9347** ở bản bàn giao.
- **index.html** hiện tại có SHA-256 **7565fb33f82a888c8c8f9cd05f65f7b5e6bd40dd2dda5f3b25b91451182a68f2**, bản bàn giao là **ce1723acb9459140cff8a91a904df754c22cf133916aa2741a935780644d1e0d**. Entry JS là **index-DvaD1LnL.js** hiện tại và **index-CeOdR0VY.js** ở bản bàn giao. Bundle bàn giao có route **/financial-briefings** và nhóm CSS **daily-briefing-*** cho entry, dialog, settings và totals; bundle hiện tại thiếu các dấu vết đó.
- **GroupManagementScreen-CcxeVTTX.js** hiện tại có lời nhắc bấm giao dịch để xem hoặc bình luận. **GroupManagementScreen-BC9pKN9Z.js** của bản bàn giao có nhãn **+ Thêm ví** xuất hiện riêng trong so sánh chuỗi. Một số chunk khác cũng đổi hash, gồm trợ lý AI, quản lý ví, dashboard và các màn hình nhóm. Với các chunk đó, chưa quy mọi thay đổi minified thành khác biệt nghiệp vụ. Nginx **default.conf** khớp SHA-256; các chunk lõi React, utilities, icons, runtime và API được entry HTML tải đều khớp.

### Điều kiện mở Cleanup Phase 3

PO cần chỉ định bộ runtime để nghiệm thu Feature Freeze. Nếu chọn bộ đang phục vụ 1116, ghi nhận rõ Python mount, Backend Maven/profile và Web bundle nói trên trong baseline. Nếu chọn bộ trong manifest, ghi nhận kết quả nghiệm thu gắn với đúng bộ artifact và cấu hình đó. Lịch sử đồng bộ trong manifest vẫn có giá trị tại mốc đã ghi. Nó chưa chứng nhận bộ container hiện tại.

Phiên này chỉ đọc metadata, filesystem và classpath. Các probe có tên riêng, chạy image đã có với root filesystem read-only, network none, không publish cổng và tự xóa. Đã kiểm tra các probe không còn container; các image được probe không khai báo volume và không có image nào được kéo hoặc build. Container FinAI, Backend và Web giữ nguyên ID/start time qua các phép đối chiếu. Chưa gọi Gemini, chạy regression, rollback, rebuild, restart, sync hay thực hiện batch cleanup.

### Kết quả kiểm tra bàn giao trước truy nguyên

**CONDITIONAL PASS cho chuẩn bị Cleanup Phase 3.** Đã có manifest Phase 4.1 và đã xác minh baseline trên đĩa. PO vẫn đang nghiệm thu Feature Freeze. Phần dưới là kết quả kiểm tra hiện tại; các mục 1–7 giữ nguyên để đọc lại mốc chuẩn bị ban đầu.

### Baseline trên đĩa và bản đang phục vụ

| Hạng mục | Đối chiếu |
| --- | --- |
| Manifest và Git | Manifest tạo lúc 19:02:47 UTC ngày 18/12. SHA-256 của manifest bắt đầu bằng **9771a51f31e4**. HEAD khớp **85128435d3c1186fb95ed5e2c59b184d25b72282**. |
| Source và cấu hình | **69/69** file Python, **3/3** cấu hình có hash và **5/5** seed fixture khớp. Cấu hình chứa secret không có hash trong manifest. Mục Web/Mobile không có manifest source để đối chiếu từng file. |
| Artifact và evidence | JAR bàn giao và backup cùng khớp SHA-256. **247/247** mục evidence kê trong manifest hiện có trên đĩa; đây là kiểm tra tồn tại, không phải xác minh hash mọi log hay chạy lại test. |
| Image bàn giao | Cả năm tag bàn giao/rollback được kiểm tra đều còn trên máy và đúng ID. |
| Stack phục vụ cổng 1116 | Nginx vẫn công bố cổng 1116. Ba container thuộc finance_app hiện dùng image ID khác snapshot trong manifest, xem bảng dưới. Manifest ghi lịch sử đồng bộ tại thời điểm trước đó. Metadata đang thấy chưa chứng minh bản hiện tại tương đương về nội dung. |
| Git index | 4.126 đường dẫn đang track, gồm 1.459 dưới venv. Có 10 staged deletion bytecode từ trước, 92 path có diff unstaged và 1.069 path untracked ở mốc đọc. Chỉ kiểm tra trạng thái, không stage. |

| Container | Image ID trong manifest, rút gọn | Image ID đang chạy, rút gọn |
| --- | --- | --- |
| pfm-ai-service | 4eec805da537 | 42a095a3b553 |
| backend | 8b42f062b819 | 2bca43854b1a |
| frontend-web | 4c5bb92cb6ab | d13e26a0bbf1 |

Trước khi mở batch, PO cần xác nhận lần kiểm thử tay gắn với bộ image nào. Nếu nghiệm thu trên bộ đang chạy, ghi bộ ID và bằng chứng artifact/source tương ứng vào bàn giao đã xác nhận. Nếu nghiệm thu trên snapshot trong manifest, chủ môi trường xác nhận trạng thái bản đó. Phiên cleanup chỉ đọc metadata Docker; chưa chạy smoke, gửi request tới 1116 hay đổi stack.

Đối chiếu với [manifest Phase 4.1](../acceptance-finai/HANDOVER-MANIFEST.json) và [báo cáo nghiệm thu](FINAI_FINAL_INTELLIGENT_ADVISOR_ACCEPTANCE_REPORT.md).

### Batch sẵn sàng và ứng viên giữ lại

| Thứ tự | Quyết định | Phạm vi và cách quay lui |
| --- | --- | --- |
| 1. Python analytics và import Java | **713 LOC sẵn sàng cho batch hẹp sau Freeze.** Forecast 247, anomaly 172, behavior 290 và bốn import. Ba adapter vẫn bind lại tên sang engine, class/factory/singleton vẫn giữ. Giữ riêng forecast danh mục/mục tiêu và get_spending_profile. | Bỏ đúng span của A1/A2, chạy import/analytics contract và compile Java có liên quan trên cây cô lập. Lưu patch ngược đúng hunk. Kiểm AST và caller lần nữa ngay trước áp dụng. |
| 2. Helper UI | **29 LOC sẵn sàng sau Freeze.** So lại hai cặp helper Mobile Group và thân formatter Web Reports, vẫn khớp từng dòng sau bỏ indent. | Bỏ hai helper lồng ở Mobile, dùng formatter ngoài ở Web. Hồi quy Group nickname/email fallback và export theo locale. Quay lui hai patch độc lập. |
| 3. Những ứng viên còn điều kiện | **F-01 giữ chờ hồi quy.** Sau Phase 4.1 vẫn có 31 LOC ở budget_at_limit 617–636, WriteIntentDecision 694–696, parse_write_intent 699–705 và SEMANTIC_INTENTS 655. AST và tìm tham chiếu hiện chỉ cho thấy parse dùng model của chính nó. **W-01/W-02, J-02 và AN-04** tiếp tục giữ đến khi xác minh consumer ngoài, Expo OTA/deep link, Spring wiring hoặc Python public exports tương ứng. | Xử lý từng mục riêng với patch ngược và test contract. **verified_reply** vẫn có caller trong publication ở action_agent.py dòng 5821 và 5965; giữ renderer, evidence/receipt, authorization, proposal và fallback. |
| 4. Dependency | **Chưa có gói đạt điều kiện gỡ.** Guava, Commons Lang, gói Python google-generativeai trực tiếp và expo-application là ứng viên xác minh thêm. LangGraph còn route legacy, LangChain Gemini còn trong adapter, Streamlit có OCR demo. ONNX Voice đang được code và Docker dùng. | Đối chiếu dependency tree, CLI/runtime/build/native autolink trong môi trường cô lập sau Freeze. Nếu bỏ được một gói, xử lý manifest/lockfile theo một batch riêng và giữ diff ngược. |
| 5. Venv và đóng gói | **1.459 file venv** đủ căn cứ để tách khỏi danh sách publish. Cần xác minh dựng môi trường sạch rồi mới bỏ track; giữ venv trên đĩa. **10 bytecode staged deletion** thuộc trạng thái có sẵn. | Ghi path, mode và blob của từng mục venv. Sau khi được phép, chỉ thay index cho tập đó. Bản gỡ track mới không loại file đã nằm trong lịch sử 143 commit chưa push. Nếu GitHub cần lịch sử sạch, lập nhánh xuất bản riêng từ origin/main sau khi PO chọn phạm vi; giữ main và lịch sử local. |
| 6. Tài liệu và tài nguyên | Các hướng dẫn group API ngắn/đầy đủ, quick reference và README frontend là nhóm có thể hợp nhất mục lục. Tài liệu chat/sync lịch sử cần nhãn phiên bản. Handover, recovery, nghiệm thu, backup, fixture gốc và rollback giữ nguyên provenance. | Di chuyển tài liệu sau khi dựng danh sách link tới nguồn và kiểm đích. Metadata không thấy container/network/volume có label project findef tại lần đọc. Các image bàn giao/rollback đang được giữ. Artifact trùng và tài nguyên không rõ chủ sở hữu chỉ đánh dấu; chưa có mục Docker nào được duyệt dọn từ kết quả này. |

AN-05 vẫn dùng ứng viên baseline **4b23c4b35b0e9bc283e0ec4d3abd022d134aa945**. Kết luận hiện tại chỉ xác minh implementation trước và sau khác nhau bằng AST, chưa có số đo mới.

### Kiểm tra trước khi chuẩn bị commit

- Đọc theo phạm vi **1.171 đường dẫn** staged, unstaged hoặc untracked có thể được đưa vào commit và **4.851 blob** lịch sử đủ điều kiện quét. Quét theo mẫu thông dụng của private key, token, JWT, URL credential, email và số điện thoại được gắn nhãn. Báo cáo chỉ giữ vị trí và loại mẫu. Binary và vendor được kiểm theo tên/kích thước. Quét mẫu không thay cho rà dữ liệu cá nhân và secret thủ công.
- **Credential cần đối chiếu.** Quét tìm **4 URL dạng user/password** trong working tree xuất bản được, tại docker-compose.yml:153, docker-compose.prod.yml:49, docker-compose.demo.local.yml:82 và acceptance-finai/harness/finai-plain-text/compose.yml:66. Lịch sử chưa push còn các mẫu lặp trong Compose và pfm-ai-service/database.py. Xác minh chúng là giá trị fixture hay credential thực trước khi đưa lên GitHub; nếu là credential thực, giữ ngoài nhánh xuất bản và xử lý theo quy trình credential của dự án. Không thấy token/private key khớp nhóm mẫu đã quét.
- **Evidence và dữ liệu cá nhân.** Có **32 file** khớp mẫu email ở working tree, gồm fixture, log, báo cáo và source. Lịch sử cũng có mẫu email và số điện thoại gắn nhãn. Các match chưa xác định người thật hay dữ liệu synthetic. Giữ nguyên evidence tại chỗ, chỉ chuẩn bị bản rút gọn đã rà cho GitHub. Hiện **534 file evidence** và **213 file harness** còn xuất hiện dưới diện có thể add; quy tắc ignore hiện tại không loại toàn bộ hai thư mục này.
- **Artifact lớn.** Bốn file reads.jsonl thuộc replay/dry-run có kích thước khoảng 1,1–2,2 MB, giữ ở bản nghiệm thu cục bộ. Model **silero-v6.2.2.onnx** khoảng 2,33 MB được Voice nạp và Docker kiểm SHA, nên thuộc diện artifact runtime cần giữ. JAR phục hồi và backup nằm ở diện giữ cục bộ theo quy tắc ignore hiện tại; .env và thư mục secrets cũng đã được kiểm ignore. Lịch sử còn model OCR, corpus và ảnh avatar cần xác minh provenance/quyền công bố nếu xuất bản nguyên 143 commit.
- **Cách chuẩn bị commit.** Dùng danh sách path chọn lọc cho source, test, tài liệu đã rà và cấu hình mẫu. Coi manifest, provenance, harness, raw logs, payload tài chính và tài liệu nghiệm thu là nhóm cần kiểm từng file trước khi chia sẻ. Giữ riêng bản nguyên vẹn dùng rollback. So staged diff và danh sách blob xuất bản trước commit; tránh gom mới toàn repo bằng một lệnh.

**Kết quả tại mốc này.** Chuẩn bị được baseline trên đĩa, danh sách batch và rollback. Chưa xác nhận parity giữa image manifest và image hiện phục vụ 1116. Chờ PO xác nhận Feature Freeze và runtime dùng để nghiệm thu trước khi thực hiện batch đầu. Các kiểm tra trên không sửa source runtime, Git index, Docker hoặc database, và không chạy regression.

## Mốc chuẩn bị ban đầu

PO đã phê duyệt phạm vi cleanup. Điều kiện bắt đầu thực thi chưa được xác minh tại mốc kiểm tra **19/12/2026, 00:42–00:43 (UTC+7)**. Có kết quả offline, clone và live của FinAI Phase 4, nhưng chưa tìm thấy hồ sơ nghiệm thu cuối liên kết tập source đã chốt, cấu hình có hiệu lực, artifact và kết quả kiểm thử. Báo cáo này bàn giao kế hoạch theo điều kiện PO đặt ra. Mức giảm thực tế thuộc phiên cleanup hiện tại là **0 file, 0 LOC**.

## 1. Kiểm tra điều kiện bắt đầu

- **Source.** HEAD vẫn là **85128435d3c1186fb95ed5e2c59b184d25b72282**. Working tree có thay đổi sẵn ở Spring, Python, Web, Mobile, tests và Compose. Git index đã có 10 dòng staged deletion của bytecode Python trước cleanup. Các thay đổi đó là trạng thái có sẵn, chưa dùng làm baseline đã nghiệm thu và không tính là cleanup.
- **Nghiệm thu đã có.** Mục 5 của **acceptance-finai/RECOVERY.md** ghi các lượt phục hồi và kiểm thử offline/clone, tách các lần chạy không hợp lệ. **acceptance-finai/evidence/p4-live/answers-p4.md** và records của hai lượt live được ghi nhận đến khoảng **00:38:57**. Đây là kết quả của phiên FinAI. Báo cáo cleanup chưa chạy lại các kiểm thử đó.
- **Bằng chứng còn thiếu.** Thư mục **acceptance-finai/evidence/p4-1116/** tại mốc kiểm tra chỉ có **freeze-check.json**. Hồ sơ phục hồi mô tả phương án rollback và backup trước đồng bộ. Chưa tìm thấy kết luận nghiệm thu FinAI Phase 4 gắn với manifest source/config/artifact cuối trong các báo cáo và thư mục bằng chứng đã kiểm tra. Báo cáo P4 của Bounded Planning và báo cáo Voice Phase 4 thuộc các lát cắt riêng, không được dùng để xác nhận snapshot hiện hành.
- **Phạm vi đã thực hiện.** Đọc lại hai báo cáo kiểm toán, so lịch sử analytics bằng Git/AST, đếm venv và kiểm tra bằng chứng nghiệm thu. Chỉ tạo báo cáo này. Build, test, benchmark runtime, Docker, Gemini, dữ liệu, migration, localhost:1116, source và Git index đều nằm ngoài thao tác của phiên này.

Tài liệu đối chiếu gồm [kiểm kê Phase 1](FINORA_FULL_PROJECT_CLEANUP_AUDIT.md), [kiểm toán sâu Phase 2](FINORA_DEEP_CODE_CLEANUP_REPORT.md), [hồ sơ khôi phục harness](../acceptance-finai/RECOVERY.md) và [kết quả live Phase 4](../acceptance-finai/evidence/p4-live/answers-p4.md).

## 2. Baseline và rollback sau khi FinAI Phase 4 chốt

1. Dùng xác nhận bàn giao của FinAI Phase 4 kèm mã snapshot. Ghi SHA của source hoặc manifest file/hash nếu phần đã nghiệm thu còn nằm ở working tree. Ghi kèm config có hiệu lực đã lọc bí mật, digest image/JAR/bundle, dataset/fixture, manifest evidence, kết quả từng cổng và rollback artifact.
2. Chụp riêng trạng thái Git staged, unstaged, untracked và dấu vân tay Git index. Đánh dấu file cùng được hai phiên sửa. Các hunk cleanup phải xuất phát từ đúng bản đã nghiệm thu và chỉ áp dụng khi dấu vân tay đầu vào còn khớp. Giữ riêng các thay đổi đã staged từ trước và file không rõ chủ sở hữu.
3. Chuẩn bị cây thử cô lập từ baseline đã nghiệm thu, bao gồm các file hợp lệ chưa track. Dùng project Compose riêng, port khác 1116, cấu hình test và fixture riêng. Kiểm thử baseline trước khi áp dụng patch đầu tiên. Giữ artifact trước cleanup để so API và behavior sau từng nhóm.
4. Bản rollback cleanup gồm patch thuận/ngược theo nhóm, danh sách path xóa hoặc chuyển, manifest hash trước/sau và danh sách path venv từng được track. Rollback source bằng patch ngược của cleanup đã kiểm tra khớp, tránh đảo cả working tree. Rollback thao tác index bằng bản ghi path/blob/mode của riêng nhóm venv, giữ nguyên nội dung venv trên đĩa và staged thay đổi của phiên khác. Artifact thử nghiệm chỉ phục hồi trong môi trường thử; cấu hình 1116 và hồ sơ rollback FinAI giữ nguyên phạm vi của phiên FinAI.

## 3. Thứ tự cleanup đã phê duyệt

| Đợt | Ứng viên | Phạm vi và cổng xác minh |
| --- | --- | --- |
| A1 | AN-01, AN-02, AN-03, AN-06 | Gỡ 247 LOC forecast, 172 LOC AnomalyDetector, 290 LOC BehaviorProfiler và một import theo Phase 2. Giữ đường dẫn module, alias, chữ ký, factory và singleton engine. Giữ forecast danh mục/mục tiêu, recommendation, provenance và get_spending_profile. So chức năng import/cold start/API, fallback, ngày giờ, quyền và kết quả trên cùng fixture. |
| A2 | J-01 | Gỡ ba import đã xác minh ở AccountController và AdminReplyFeedbackRequest sau khi rà lại annotation, IDE/compiler và test account/admin. |
| C | W-03, W-05 | Dùng lại helper ngoài của Mobile Group và Web Reports, dự kiến 29 LOC. So binding, nickname/email fallback, lỗi ngày trống, locale/timezone, nội dung export và tên file. Lượt này không gom các formatter xuyên ứng dụng. |
| B1 | W-01 và W-02 | Rà 8 file UI/API và 4 export Web qua Vite/Expo, barrel, lazy import, deep link, OTA, consumer ngoài repo và hợp đồng auth/admin. Giữ ứng viên thiếu dữ liệu phiên bản hoặc telemetry. Chỉ xóa phần đã có regression đạt. |
| B2 | J-02 và AN-04 | Rà 3 file DTO/enum Java và 68 LOC helper analytics. Kiểm Spring beans, Jackson/JPA binding, Springdoc, import Python bên ngoài, pickle/notebook, lệnh thủ công và fixture. Giữ các tên đã xuất ở facade nếu chưa chứng minh có thể bỏ. |
| B3 | F-01 | Rà lại 31 LOC trên snapshot FinAI Phase 4 đã chốt. Phân tích import động, config, test contract và policy thực tế. Giữ verified_reply, evidence, verifier, receipt, authorization, WRITE confirmation và fallback hiện đang dùng. |
| Git | PY-01 | Kiểm clean checkout có thể dựng venv từ requirements và build context. Sau đó bỏ theo dõi đúng tập path đã xác nhận bằng thao tác chỉ thay index, giữ venv local. Chuẩn hóa ignore nếu cần, tránh ghi đè hunk đã tồn tại. |
| Tài liệu | Danh mục chính thức và archive | Kiểm kê lại Markdown sau FinAI Phase 4. Tạo chỉ mục hiện hành và archive có provenance, cập nhật mọi link chịu ảnh hưởng. Giữ báo cáo nghiệm thu, kết quả benchmark, evidence và rollback. |

**Venv tại thời điểm lập kế hoạch.** Git index có **1.459 file** dưới **pfm-ai-service/venv/**, với **19.164.736 byte** file có trên đĩa. **.gitignore** đã có **venv/** và **.venv/**. Cần đối chiếu rule hiện hành trong Docker context, requirements thường và Voice, phiên bản Python/OS và việc dựng sạch trước khi bỏ theo dõi. Giảm footprint của checkout mới là mục tiêu riêng, dung lượng venv đang dùng trên máy được giữ.

### Tài liệu

Danh mục chính thức nên truy cập từ README và index, lần lượt dẫn tới kiến trúc, backend/nghiệp vụ, database/API, FinAI Chat/Voice/Advisor, Web/Mobile, bảo mật, triển khai/rollback, test/acceptance, hướng dẫn sử dụng và hồ sơ bảo vệ đồ án. Dùng khoảng 30–50 đầu mục chính nếu bộ tài liệu vẫn đủ nội dung. Chỉ hợp nhất hướng dẫn khi đã chọn bản chính và đối chiếu các hướng dẫn khác biệt theo môi trường. Archive giữ bản gốc theo phase và nguồn; recheck liên kết tương đối, entry point từ README và provenance bên ngoài repository trước khi chuyển path.

## 4. Benchmark analytics — AN-05

Git cho thấy **8a4d83b01e2f2b5ed2dcdd85fe0d5c74071c3c92** là commit thêm ba engine analytics. Parent **4b23c4b35b0e9bc283e0ec4d3abd022d134aa945** là ứng viên baseline trước tối ưu. Kiểm tra AST xác nhận ba định nghĩa trước tối ưu tồn tại và không có import cuối file bind đè chúng tại commit này. AST của ba implementation hiện có trong working tree khác từng trường hợp:

| Thành phần | SHA-256 AST rút gọn trước tối ưu | SHA-256 AST rút gọn engine hiện có |
| --- | --- | --- |
| forecast_balance | 101ab8bef575c3a0 | 371e5ba3519f7ace |
| AnomalyDetector | b36e1b3de4adf2ee | b03e200b0986f145 |
| BehaviorProfiler | 58710a91f21fc6f0 | a56b650b5bd25853 |

Sau khi chốt Phase 4, benchmark cần ghim hai SHA/snapshot riêng, nạp mỗi phía trong tiến trình tương ứng với dependencies đã ghi nhận, lưu fixture và thiết lập cache/cold-warm. Xác nhận function/class thực được gọi có fingerprint đúng và khác nhau trước khi đo. Kết quả lịch sử dùng HEAD hiện tại cho cả hai phía vẫn **chưa xác minh**, vì runtime và benchmark chưa chạy đối chứng trong cleanup.

## 5. Cổng hồi quy sau khi được thực thi

| Khối | Baseline và pass condition |
| --- | --- |
| Spring và API | Compile, unit và integration Spring Boot với database test. So mapping, schema/code phản hồi, JWT/membership và compatibility trước/sau. Thực hiện giao dịch, tài khoản, ngân sách, mục tiêu, nợ, recurring, nhóm, chat nhóm và ví trẻ. |
| Python analytics/OCR | Dựng môi trường sạch, import từ facade, unit/integration; so analytics cold/warm, timezone, provenance, response và OCR upload/receipt trên fixture. Chạy AN-05 riêng sau khi ghim baseline. |
| Web/Mobile | Web typecheck và build; Mobile typecheck và Android export. So routes, onboarding, child/parent, admin, report/export, locale và fallback. |
| FinAI | 12 READ + 14 WRITE theo catalog dự án, Chat/Voice, proposal, confirm, cancel, receipts, publication và authorization. Chạy test offline bằng stub/fixture hiện có. Gemini live cần ngân sách riêng được PO phê duyệt. |
| Docker và tài liệu | Build và startup trên project cô lập, healthcheck và API contract. Kiểm toàn bộ liên kết bị ảnh hưởng. Ghi tài nguyên riêng trước khi chạy rồi thu hồi đúng container/network/volume/image tạm theo AGENTS.md. Giữ project chính, demo chính thức, snapshot, ảnh OCR, backup và tài nguyên chưa rõ nguồn gốc. |

Chạy hồi quy hẹp sau từng nhóm patch rồi mới chạy toàn bộ regression. Các lỗi baseline được ghi riêng, có bằng chứng và nguyên nhân; không sửa expected output hay giảm coverage để tuyên bố sạch.

## 6. Định lượng và trạng thái hiện tại

| Chỉ số | Số tham chiếu hoặc xác minh được | Delta thực tế do cleanup |
| --- | --- | --- |
| LOC runtime/test/script/SQL | Phase 2 ghi 259.651 / 31.951 / 15.174 / 4.453 | 0 |
| File runtime | Phase 2 ghi 970 | 0 |
| File Git track | Phase 2 ghi 4.126 tổng; tại mốc kiểm tra venv vẫn có 1.459 file trong index | 0 |
| Dung lượng checkout | Chưa chụp toàn checkout theo snapshot đã nghiệm thu. Venv đang track có 19.164.736 byte file logic | 0 byte dọn thực tế |
| Dependency | Phase 2 liệt kê 25 khai báo Maven, 36 khai báo requirements và 52 khai báo npm | 0 thay đổi |
| Tài liệu | Phase 2 đọc 208 mục gốc và 2 mục bổ sung. Chưa phân phối lại thành chính thức/archive | 0 di chuyển, 1 báo cáo mới |
| Ứng viên | 713 LOC nhóm A, 29 LOC nhóm C, nhóm B cần xác minh theo từng ID | 0 mục xóa, 0 mục hợp nhất; tất cả tiếp tục giữ |
| Build/test và thời gian | Chỉ thực hiện kiểm tra tĩnh và lập kế hoạch. Không có lượt build/test cleanup để đo thời gian runtime | Chưa chạy |

Sau khi mở điều kiện, đo cùng tiêu chí Phase 2 trên hai snapshot đã xác định. Báo rõ file/LOC thực sự xóa, di chuyển, tái cấu trúc, dependency, thay đổi tài liệu và footprint sạch so với venv local. Không lấy thay đổi do phiên song song làm kết quả cleanup.

## 7. Đề xuất Cleanup Phase 4 — Structural Refactoring

Dựa trên danh sách 30 file lớn của Phase 2, có thể ưu tiên ba lát cắt sau khi nghiệm thu Safe Cleanup. Đầu tiên tách các miền **group membership/chat, quỹ và ví trẻ** trong GroupScreen/GroupManagementScreen, với test ranh giới member/child, media và realtime. Sau đó tách **truy vấn báo cáo, formatter và export** khỏi màn hình Web/Mobile, giữ parity của ngày, tiền và file xuất. Cuối cùng xem xét **điều phối FinAI và projection** theo contract qua action_agent, finai_conversation và FinAiToolExecutor, chỉ tiếp tục khi có parity cho tool catalog, proposal lifecycle và publication. Mỗi lát cắt có baseline và rollback riêng; chờ PO phê duyệt phạm vi refactor.

**Kết luận — CONDITIONAL PASS cho kế hoạch.** Cleanup chưa được thực thi hoặc nghiệm thu. Điều kiện còn lại là bàn giao hoàn tất của FinAI Phase 4 với snapshot, manifest artifact/config và kết quả kiểm thử đã chốt.
