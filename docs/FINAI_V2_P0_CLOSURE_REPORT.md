# FinAI V2 P0.1 — Closure

**Đánh giá lại P0: PASS trong phạm vi Contract và Observability.** Image ứng viên chạy độc lập và qua cổng parity. Assertion Playwright từng fail nay qua trên cả Web lẫn Mobile. Đợt này ghi nhận một vấn đề về lựa chọn nguồn tiền khi nạp ví trẻ để xử lý ở P1 theo phê duyệt riêng. Không dùng Gemini thật. [Báo cáo P0](FINAI_V2_P0_REPORT.md) · [Technical Design](FINAI_V2_TECHNICAL_DESIGN.md)

## 1. Docker image và build parity

| Kiểm tra | Bằng chứng |
|---|---|
| Build cô lập từ workspace | Tạo tag `finai-p01-python:closure` bằng Docker với `--network none`. Dùng lớp dependency từ image local đã pin, sau khi xác minh SHA-256 của `requirements.txt` trong image gốc khớp workspace. Xóa cây ứng dụng cũ trong lớp build rồi copy source workspace theo `.dockerignore`. Phép thử kiểm tính độc lập của source đóng gói với dependency hiện có, chưa phải một phép cài lại dependency từ registry. |
| Khởi động không có bind mount | Chạy CMD mặc định của image trên network `none`, **0 mount**. `GET /internal-health` trả 200. SHA-256 của **41 file Python** trong `/app` khớp workspace. Clone tích hợp chỉ mount bộ fixture test, toàn bộ ứng dụng Python lấy từ image. |
| Parity clone | Image Python `sha256:08d9499421a3bedfeb113d2f02adaa860661a0d66feaed74dcb30413cc165f0e`. Image dùng để chạy Spring `sha256:2bca43854b1a0df362dea7273fa45b1e21b69e1fc35e861c970f28a12bbe7e10`. JAR copy lại từ container có SHA-256 `03688cf40158a88c288ae68a6771d21ea13878bb1331e4badb45da78233e98fc`, gồm **60 class FinAI** khớp artifact build. Snapshots 26 tool, public DTO và oracle 148 ca qua kiểm contract. |
| Chặn benchmark | Tạo bốn manifest sai lệch độc lập cho một file Python, Spring JAR, catalog và image ID. Cả bốn trả mã thoát 1 với `BLOCKED` đúng mục lệch. Manifest runtime được lấy độc lập từ container, source và artifact kỳ vọng lấy từ workspace/build. |
| Cách ly | Không đổi tag hoặc restart container của stack chính. Không publish port clone. Provider SDK được thay bằng stub trên mạng nội bộ Docker, dùng thông tin xác thực tổng hợp. |

Manifest và Dockerfile build kiểm thử nằm dưới `backend/target/finai-p01/`. Lệnh manifest/verify hiện hữu là `python tests/finai-p0/check.py --help`. Snapshot file checksum mới chỉ đổi ở hai mapper Web/Mobile. [Trình kiểm parity](../tests/finai-p0/check.py) · [Snapshot Python và public contract](../tests/finai-p0/python-public-catalog.json) · [Snapshot Spring](../tests/finai-p0/spring-catalog.json)

## 2. Web/Mobile upstream error handling

**Nguyên nhân gốc.** Hai mapper dùng `isSafeUserMessage` để lọc một số từ khóa rồi hiển thị gần như nguyên văn `body.message` cho HTTP 400/409/422. Tên host, URL nội bộ, chuỗi xác thực, lỗi provider một dòng hoặc dữ liệu cá nhân không nhất thiết chứa từ khóa bị lọc. Playwright quan sát hostname giả lọt qua nhánh 400 ở cả hai mapper. [Test hợp đồng lỗi](../tests/finai-error-contract.spec.ts)

**Đường truyền đã xác minh.** Gateway phân loại lỗi SDK. FastAPI trả lỗi HTTP có mã chức năng. `FinAiAgentClient` chỉ đọc mã lỗi và thời gian retry phục vụ ánh xạ, dùng message cố định khi đưa lỗi provider lên Spring. `GlobalExceptionHandler` trước đây còn chuyển trực tiếp detail của một số exception nghiệp vụ/đối số. Ngoài HTTP error, trạng thái action `FAILED` cũng có trường `error` lấy từ detail lưu trong DB. Web lấy payload lỗi qua Axios, Mobile qua Fetch; hai mapper tạo message để UI hiện hữu hiển thị. Proxy/gateway có thể tạo payload HTTP riêng, nên mapper vẫn cần bảo vệ lớp hiển thị dù Spring đã chuẩn hóa. [Spring transport](../backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java) · [Exception handler](../backend/src/main/java/com/finance/finance/common/exception/GlobalExceptionHandler.java) · [Action response](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java)

**Thay đổi.** Chỉ cho phép thông báo cố định đã duyệt; phần còn lại dùng thông báo an toàn theo status/mã hiện hành. Phạm vi server giới hạn ở endpoint FinAI công khai và chat legacy. Chi tiết action trả ra qua DTO được chuẩn hóa ở cùng ranh giới, giữ nguyên trạng thái và xử lý nghiệp vụ. Web/Mobile giữ công thức ánh xạ mã lỗi, request ID hợp lệ, retry metadata và UI. Request ID mang hình thức một số credential phổ biến bị bỏ qua; ID opaque hợp lệ vẫn hoạt động như metadata định tuyến. Lỗi nghiệp vụ có detail động sẽ hiển thị lời giải thích tổng quát để tránh đưa dữ liệu riêng vào thông báo. [Policy server](../backend/src/main/java/com/finance/finance/modules/finai/dto/FinAiPublicError.java) · [Mapper Web](../frontend-web/src/modules/ai-assistant/api/aiHttpError.ts) · [Mapper Mobile](../frontend-app/src/modules/ai-assistant/api/aiHttpError.ts)

| Phép thử | Kết quả |
|---|---|
| Playwright assertion cũ | PASS nguyên vẹn, cùng mã/status mapping trên Web và Mobile. |
| Fixture mới ở hai mapper | PASS cho 6 loại payload tại 6 status trên mỗi mapper. Bao gồm stack trace, URL nội bộ, Bearer/API key giả, raw provider detail và email giả. Test thêm field lồng, request-ID giả dạng credential và retry payload sai kiểu, cùng các thông báo nghiệp vụ đã duyệt để đối chứng. |
| Spring | PASS cho response business/argument error với sentinel, status/code/requestId/retry được giữ. Kiểm field action error có fallback và xác nhận route nghiệp vụ ngoài FinAI giữ hành vi cũ. |
| Clone với provider stub | Provider stub ném lỗi 503 có detail nội bộ giả, cả hai chế độ trace bật/tắt trả HTTP 503 / `AI_PROVIDER_UNAVAILABLE` với message an toàn. Kiểm ở biên HTTP và client mapper. Chưa chạy thủ công trên màn hình trình duyệt hoặc thiết bị Mobile. |

## 3. Năm khác biệt contract tool

Python dựng Gemini declaration từ schema Pydantic. Hàm chuẩn hóa giữ metadata `default`; năm trường này vắng khỏi `required` ở declaration nhưng có mặt trong danh sách bắt buộc của Spring Registry. Khi Gemini hoặc stub bỏ trường, Python thực thi `model_validate(raw_arguments).model_dump(exclude_none=True)`. Lệnh này giữ giá trị default khác null. Agent đưa map đó vào proposal; Spring chuyển nguyên map vào `createPending` và `prepareWrite`, nơi Registry kiểm trường bắt buộc trước khi tạo preview. Vì vậy, với proposal được Python validate và phát ra theo đường hiện tại, default có mặt khi tới Spring. Điều này không khẳng định vòng Agent luôn tạo được proposal. Null tường minh và enum không hỗ trợ bị Python từ chối trong fixture. Không cần Gemini thật để kiểm các phép biến đổi này. [Python schemas, declaration và serialization](../pfm-ai-service/action_agent.py) · [Spring proposal](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java) · [Spring Registry](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java)

| Tool / trường | Kết luận | Quyết định |
|---|---|---|
| `create_transaction.currencyCode` | Vắng ở model args → `VND` trong proposal. Phù hợp tài khoản Finora hiện tạo với VND và enum VND ở Registry. | Giữ default. |
| `create_budget.currencyCode` | Vắng ở model args → `VND` trong proposal. Khớp đơn vị duy nhất tại contract tool và DTO nhận currency từ FinAI. | Giữ default. |
| `create_goal.currencyCode` | Vắng ở model args → `VND` trong proposal. Contract tool là VND và request Spring cho mục tiêu nhận giá trị đó. | Giữ default. |
| `create_debt.currencyCode` | Vắng ở model args → `VND` trong proposal. Khớp Registry và fallback VND hiện có ở DebtService. | Giữ default. |
| `deposit_child_wallet.source` | Vắng ở model args → `PERSONAL_ACCOUNT`. `GROUP_FUND` tường minh được giữ. Stub hỏi dùng quỹ nhóm nhưng bỏ `source` vẫn sinh proposal candidate từ ví cá nhân. Khi thiếu `sourceAccountId`, Spring prepare từ chối candidate này. Default không chứng minh người dùng chọn nguồn cá nhân. | Giữ nguyên P0.1. Chuyển vấn đề phân biệt nguồn sang P1. |

**Mục P1 — Chọn nguồn tiền cho nạp ví trẻ.** Tác động đã xác minh bằng mock là yêu cầu quỹ nhóm có thể sinh candidate ví cá nhân rồi thất bại ở Spring vì thiếu tài khoản nguồn. Nếu một tài khoản hợp lệ được cung cấp đồng thời, default tự nó không bảo đảm preview phản ánh lựa chọn của người dùng. Chưa đo tần suất với Gemini thật và chưa quan sát ghi tài chính sai. Điều kiện đóng ở P1 gồm ràng buộc nguồn tiền theo ý định/lựa chọn đã xác minh; đối chiếu case quỹ nhóm, ví cá nhân, thiếu nguồn, nguồn mâu thuẫn và quyền nhóm/ví. Chấm đúng nguồn trong proposal `PENDING` và giữ xác nhận tại Spring. [Kiểm thử 7 ca offline](../tests/finai-p0/test_p01_tool_defaults.py) · [Kiểm nguồn và prepare tại Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java)

## 4. Regression, overhead và rollback

| Hạng mục | Kết quả |
|---|---|
| Python | **121 passed, 20 subtests** trên image ứng viên. Gồm regression P0, Redis thật cô lập với provider stub, redaction và 7 ca mới cho tool defaults. Có 3 cảnh báo deprecation hiện hữu. |
| Spring | **38/38**, gồm 36 ca P0 và hai ca mới về ranh giới thông báo lỗi công khai. Không đổi assertion cũ. |
| Web/Mobile | **2/2 Playwright**. Typecheck Web/Mobile và lint hai file mapper PASS. Expo lint toàn repo báo **151 lỗi, 188 cảnh báo** trong file ngoài thay đổi, ví dụ quy tắc React Hooks trong màn hình chat/scan/transactions. Đây vẫn là việc bảo trì ngoài phạm vi P0.1. Cấu hình lint được Expo sinh tạm trong lần kiểm đã được dọn. |
| Luồng clone bật/tắt | Mỗi chế độ chạy 12 READ, replay, history, 401, một WRITE tới PENDING và case lỗi provider giả. Hash nội dung READ giống nhau, hai proposal trong DB đều PENDING và **0 account** được tạo. Không gọi Confirm. |
| Redaction/rollback | Bật trace tạo 191 dòng Python và 82 dòng Spring, tổng **50.659 byte** nội dung trace. Quét mẫu: 0 hit với secret/host/canary giả. Tắt cờ `FINAI_P0_TRACE=false` ở cả hai service cho **0** dòng P0, giữ hợp đồng lỗi an toàn, status WRITE và fingerprint câu trả lời. Việc tắt cờ không cần đổi schema hoặc dữ liệu. |
| Overhead | Microbenchmark sink trong RAM, median cho 3 event là **1,36 µs khi tắt** và **84,79 µs khi bật**. Mẫu clone theo `Server-Timing`, mỗi bên 11 lượt warm, median **117 ms bật / 60 ms tắt**. Hai clone chạy tuần tự, warm-up và tải host không cân bằng, nên chênh này chưa phải chi phí nhân quả của telemetry hay p95 trên VPS. Snapshot RAM một lần là Python **202/202,5 MiB**, Spring **951,7/611,7 MiB** bật/tắt; số Spring có cùng giới hạn diễn giải. |
| Tài nguyên | Đã dọn container, network và image chỉ mang label closure. Không có volume tạm có label còn lại. Giữ nguyên image/tag và thời điểm khởi động của stack chính. Giữ manifest, JAR và kết quả kiểm thử local dưới `backend/target/finai-p01/`. |

## 5. Các vấn đề chưa xác minh được giữ lại

1. **Indirect prompt injection live.** Chỉ có mock trong P0.1. Cần suite live được duyệt trước khi kết luận.
2. **JWT/HMAC hết hạn.** Smoke 401 cho ca thiếu JWT. TTL/skew, request muộn và thu hồi phiên chưa nghiệm thu đầy đủ.
3. **Concurrency.** Có regression Gateway/Redis trong clone. Chưa nghiệm thu cạnh tranh draft/ownership/Confirm-Cancel và provider live theo cổng phát hành.
4. **Mismatch version.** Build parity đã đóng. Ca lịch sử 409 version ngân sách vẫn thiếu trace giá trị ở toàn bộ biên để quy nguyên nhân.
5. **Telemetry tham số.** Trace giữ schema field/type/presence. Giá trị ngày, số tiền, ID và version chỉ đối chiếu được trong fixture được phép.
6. **Độ phủ live 26 tool.** Baseline contract đầy đủ. Không tăng live coverage vì P0.1 không gọi provider thật.

**Điều kiện trước khi chuyển pha.** Nguồn tiền nạp ví trẻ là mục P1 cần nghiệm thu bằng oracle riêng; full lint Mobile cần xử lý nếu đợt phát hành đặt nó làm cổng bắt buộc. Hai điểm này không làm mất bằng chứng closure của image, trace hoặc HTTP error contract. Chưa commit, deploy, thay migration, sửa Router/Context/Agent orchestration hay logic tài chính. Dừng chờ phê duyệt P1.

## 6. File thay đổi trong P0.1

- Backend public error boundary: [GlobalExceptionHandler.java](../backend/src/main/java/com/finance/finance/common/exception/GlobalExceptionHandler.java), [FinAiPublicError.java](../backend/src/main/java/com/finance/finance/modules/finai/dto/FinAiPublicError.java), [FinAiActionService.java](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java).
- Client mappers: [Web aiHttpError.ts](../frontend-web/src/modules/ai-assistant/api/aiHttpError.ts), [Mobile aiHttpError.ts](../frontend-app/src/modules/ai-assistant/api/aiHttpError.ts).
- Kiểm thử: [FinAiPublicErrorTest.java](../backend/src/test/java/com/finance/finance/modules/finai/dto/FinAiPublicErrorTest.java), [finai-error-contract.spec.ts](../tests/finai-error-contract.spec.ts), [clone_provider_stub.py](../tests/finai-p0/clone_provider_stub.py), [clone_smoke.py](../tests/finai-p0/clone_smoke.py), [test_p01_tool_defaults.py](../tests/finai-p0/test_p01_tool_defaults.py).
- Baseline/documentation: [python-public-catalog.json](../tests/finai-p0/python-public-catalog.json) và báo cáo này.
