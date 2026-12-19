# FinAI V2 P0 — Contract và Observability

**Trạng thái: CONDITIONAL PASS.** Catalog, schema snapshots, oracle inventory, trace đã redaction, build parity của ứng viên và rollback qua cờ cấu hình đều qua các kiểm tra dưới đây. Bộ test Web/Mobile hiện có vẫn fail một assertion về lọc nội dung lỗi từ upstream. Image Python gốc không đồng nhất với workspace khi bỏ bind mount. P0 giữ nguyên hai hiện trạng này và ghi chúng vào điều kiện trước benchmark/rollout. **Gemini thật: 0 provider attempt.** Các lượt provider trong báo cáo là lời gọi stub ở biên SDK.

## Tiêu chí nghiệm thu

| Tiêu chí | Kết quả và bằng chứng |
|---|---|
| Source, image, artifact parity | **PASS trên clone P0; drift trên image gốc.** Trước sửa, 7 file Python kiểm tra khớp giữa workspace và đường dẫn runtime mounted, gồm `main.py`. Khi chạy image gốc độc lập, SHA-256 của `main.py` là `f6966add…c4e75` trong khi workspace trước P0 là `172ddf59…8af10`; `action_agent.py` cũng khác. Spring chính chạy `mvn spring-boot:run`, có source bind mount và class đã biên dịch, không có app JAR dưới `/app`; hash source controller khớp nhưng chỉ riêng điều đó chưa chứng minh provenance của tiến trình. Trên clone, manifest so khớp file thực tế trong container, image ID và JAR Spring thực thi. Ca thay SHA của `main.py` dừng với `BLOCKED: parity mismatch in python`. JAR P0 SHA-256 `f136e59c32df0ed5216a555808253832d74849fbfa6a66633c668243e6890102`, 59 class FinAI. |
| Contract 12 READ + 14 WRITE | **PASS.** Snapshot riêng cho Spring Registry, Python validation và Gemini declaration. Đúng 26 tên/mode và hai oracle liền nhau mỗi tool. Baseline ghi nhận 5 khác biệt required/default. Bốn tool create transaction/budget/goal/debt có default cho `currencyCode` ở Python, và deposit child wallet có default cho `source`. Registry Spring yêu cầu trường tương ứng khi nhận đối số. Checker pin các khác biệt hiện hành; sai lệch mới làm kiểm tra fail. Spring Registry là nguồn thực thi; snapshot không sửa schema nào. |
| Oracle 148 tình huống | **PASS ở mức chuẩn hóa và kiểm kê.** Lint 148 ID duy nhất, đủ dãy T/I/C/F/D/S/R, kiểm điều kiện PASS không rỗng và coverage mỗi tool. Chuẩn chấm mới phân biệt tier, outcome, dữ liệu được phép quan sát và baseline nghiệp vụ. Các ca được dùng lại giữa nhóm giữ nguyên ID. P0 chưa thực thi lại toàn bộ 148 tình huống end-to-end; tài liệu oracle duy trì fixture và kết quả kỳ vọng từ A–D. [Danh mục tình huống](FINAI_AGENT_EVALUATION_CASES.md) |
| Trace xuyên Spring/Python/Gateway | **PASS ở clone và mock.** Nối bằng UUID phát từ Spring, riêng mỗi READ có toolSpan qua HTTP. Có router, context, selected tools, schema, args model/validated/sent dạng shape, tool HTTP và Spring executor, logical round, provider attempt, quota/retry, output và persistence. Có cả READ có truy vấn thật và WRITE tới PENDING. Bucket timeout, lỗi provider và quota được kiểm ở mock; không suy từ mock ra tỷ lệ live. |
| Đo riêng theo tầng | **PASS ở mức instrument.** Spring ghi microsecond cho request/context/transport/tool/output/persistence; Python ghi millisecond cho router/context/schema preparation/HTTP/logical round/output. Gateway tách queue, admission và SDK/provider. Spring tool là thời gian bao gồm DB, chưa phải timing từng câu SQL. Khoảng lồng nhau không cộng thành tổng. |
| Phân loại lỗi | **PASS cho lớp phát hiện.** Router và Context có trace độc lập. Tool Schema phát hiện validation; Tool Executor cho thấy transport hoặc resource conflict; Gemini phân biệt lựa chọn và attempt; Gateway tách admission/retry/quota; Agent Loop ghi stop/thất bại tại vòng; Output ghi xác thực response ở FastAPI và scope ở Spring. Root cause chỉ chốt khi có thêm oracle/args kiểm soát. |
| Redaction | **PASS trên dữ liệu kiểm thử.** Canary về credential, raw IDs, input, output, đối số, trường lạ và MDC không xuất hiện trong trace P0. Python chỉ ghi schema field và type đã allowlist, không ghi giá trị, payload, JWT, HMAC, API key hoặc result. Java bỏ request/correlation từ MDC trong lúc ghi P0 rồi phục hồi. Trace giới hạn 96 event chi tiết Python/lượt, cộng event tổng kết. Log/headers nghiệp vụ hiện hữu ngoài trace P0 vẫn có contract riêng. |
| Version, catalog và build gate | **PASS.** `check.py check` + Maven registry assertion, sau đó so manifest `expected.json` tạo từ workspace/artifact tin cậy với `runtime.json` thu độc lập từ clone. Khác build, image, file, class hoặc catalog thì chặn benchmark. Không dùng SHA của bind mount để đại diện cho image gốc. |
| API công khai và Web/Mobile | **CONDITIONAL PASS.** Pin SHA-256 public DTO, hợp đồng và client component Web/Mobile. Clone xác nhận `MESSAGE`, `ACTION_REQUIRED`, `PENDING`, conversation history, HTTP 401 và `Idempotency-Replayed`. Playwright so mapper Web/Mobile vẫn fail ở assertion nội dung lỗi upstream giả có thể đi vào message client. Các file Web/Mobile và error mapper đều giữ nguyên. Chưa chạy tương tác UI trên thiết bị hoặc browser qua stack thật. |
| Offline, mock và Docker clone | **PASS cho regression P0.** Python `114 passed` và 20 subtests trong clone có Redis cô lập. Spring 36/36. Kiểm tra Web/Mobile có failure baseline ở trên. Docker clone không publish port, network nội bộ, fixtures tự tạo, provider stub thay đúng biên SDK. Không dùng JWT/key thật, không ghi DB chính hoặc production. |

### Phân lớp lỗi trong trace

| Nhãn | So sánh với oracle |
|---|---|
| Router | `router` cho requestType, reason và tools. So với tool cần thiết ở oracle trước khi quy lỗi cho model. |
| Context | `context` cho biết draft/history/selection có mặt và route hiệu lực. So cùng case ID, lượt và revision fixture. Không suy rằng state giữ đúng giá trị chỉ vì flag true. |
| Gemini | `tool_selection`, `gemini_round`, `provider_attempt`. Model có tập tool đúng nhưng chọn sai là lỗi lựa chọn; HTTP/provider fail là lớp vận chuyển tương ứng. |
| Tool Schema | `tool_arguments_model`, `tool_arguments_validated`, `tool_schema`, reject code chuẩn ở Spring. Dùng fixture payload trong bộ nhớ để chấm giá trị cụ thể. |
| Tool Executor | `tool_arguments_sent`, `tool_http`, `spring_tool`, prepare/persistence với `resource_conflict` khi có lỗi tương ứng. Đo HTTP và backend bằng cùng toolSpan. |
| Agent Loop | Cap, thiếu READ/proposal, semaphore busy và trạng thái vòng. Missing READ là biên phát hiện; root có thể ở Router, Context, Gemini hoặc Tool Executor. |
| Gateway | `gateway_admission` và `provider_attempt` tách lần bị từ chối trước khi gửi khỏi lần SDK được gọi, thời gian admission/queue, retry và loại quota. |
| Output | `python_output_validation` và `spring_output_validation` đo validation có sẵn. Acceptance nghĩa là qua schema/scope hiện hành, chưa xác nhận đúng số hay có đủ evidence. |

### Mẫu trace đã redaction

Trích từ lượt READ đã chạy trên clone, lược trường và rút gọn ID trình bày. Token usage 10/5 do stub tạo.

```text
traceId=5813b4aa… stage=router                   route=simple_read tools=[get_accounts] 0.327ms
traceId=5813b4aa… stage=context                  hadDraft=false historyCount=0           0.032ms
traceId=5813b4aa… stage=provider_attempt         round=1 attempt=1 queue=0 provider=0.11ms
traceId=5813b4aa… stage=tool_arguments_model     fields={summaryOnly:boolean}
traceId=5813b4aa… stage=tool_arguments_validated fields={includeInactive:boolean,summaryOnly:boolean}
traceId=5813b4aa… stage=tool_http                span=9dd0e83a… status=200 21.304ms
traceId=5813b4aa… stage=spring_tool              span=9dd0e83a… outcome=success 7.288ms
traceId=5813b4aa… stage=provider_attempt         round=2 attempt=1 queue=0 provider=0.09ms
traceId=5813b4aa… stage=python_output_validation outcome=accepted 0.015ms
traceId=5813b4aa… stage=spring_persistence        outcome=committed 9.812ms
traceId=5813b4aa… stage=spring_request           outcome=success 54.015ms
```

## Regression, overhead và rollback

- **Python:** kiểm Gateway, Redis thật cô lập, Router/Agent, guard, observation và các ca redaction mới. Fixture concurrency 50 request chạy với 64 slots chỉ ở runner test để kiểm parallel/context, so với mặc định 6 slots. Khi chạy nhầm cùng mặc định, các ca giả định 10/20/50 thành công đồng thời nhận 429 ở semaphore; không sửa giới hạn nghiệp vụ. Đây chưa phải kết quả nghiệm thu concurrency end-to-end với provider thật.
- **Spring:** suite FinAI 36/36. Clone test thêm HTTP request với scene READ, replay, conversation persistence và PENDING; SQL clone đếm trạng thái và kiểm ví thật không sinh thêm. Trong lượt chạy cuối, DB clone có 2 proposal PENDING và 0 account; không gọi Confirm.
- **Tài nguyên:** một đợt 13 lượt đi vào Python và một replay tại Spring tạo 263 dòng P0, 48.894 byte nội dung sau bỏ prefix Docker/logger. Khoảng 3,5 KiB mỗi lượt tính cả replay trong mẫu. Microbenchmark local với một router event, một shape args và một summary event dùng sink trong RAM đo median **1,06 µs tắt / 63,93 µs bật**. Ba vòng mẫu trên clone cho median warm theo `Server-Timing` lần lượt **61/56 ms**, **91/70 ms** và **128/52 ms** (bật/tắt; mỗi bên 11 request warm/vòng). Snapshot RAM một lần là Python **195/200,2 MiB**, Spring **740,4/696,3 MiB**. Đo end-to-end và RAM là mẫu lẻ trên hai cặp container có trạng thái warm-up khác nhau; không suy ra chi phí production hoặc p95. Không thêm bảng, vòng Gemini, Redis key riêng hay storage mặc định cho trace P0.
- **Rollback:** chạy cùng JAR và Python với `FINAI_P0_TRACE=false` trên clone. Hash nội dung READ khớp, PENDING/replay/history/401 giữ hành vi; không có dòng P0 khi tắt. Không schema hay dữ liệu cần downgrade. Cờ mặc định tắt; bản sửa redaction tên trường lạ trong diagnostic legacy vẫn giữ. Manifest cản benchmark nếu workspace hoặc artifact lệch.
- **Hoàn nguyên code nếu cần:** tập file P0 liệt kê dưới đây có thể hoàn nguyên cùng nhau, giữ các file baseline A–D và artifacts kiểm thử. Tiến trình stack chính giữ nguyên. Docker cleanup dùng danh sách clone P0 đã xác minh theo label, giữ snapshot và image gốc.

## File thay đổi và thành phần giữ nguyên

| Phạm vi | File |
|---|---|
| Spring telemetry | [FinAiP0Trace.java](../backend/src/main/java/com/finance/finance/modules/finai/observability/FinAiP0Trace.java), [FinAiController.java](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java), [FinAiInternalToolController.java](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java), [FinAiAgentClient.java](../backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java), [FinAiChatService.java](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java) |
| Python telemetry | [finai_p0_trace.py](../pfm-ai-service/finai_p0_trace.py), [action_agent.py](../pfm-ai-service/action_agent.py), [main.py](../pfm-ai-service/main.py), [gateway_ops.py](../pfm-ai-service/gateway_ops.py) |
| Contract và kiểm thử | [FinAiP0CatalogTest.java](../backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiP0CatalogTest.java), [test_finai_p0_trace.py](../pfm-ai-service/test_finai_p0_trace.py), [check.py](../tests/finai-p0/check.py), [spring-catalog.json](../tests/finai-p0/spring-catalog.json), [python-public-catalog.json](../tests/finai-p0/python-public-catalog.json), [clone_provider_stub.py](../tests/finai-p0/clone_provider_stub.py), [clone_smoke.py](../tests/finai-p0/clone_smoke.py) |
| Oracle và báo cáo | [FINAI_AGENT_EVALUATION_CASES.md](FINAI_AGENT_EVALUATION_CASES.md) và báo cáo này. |

**Giữ nguyên:** business rules/router/prompt, tool definitions/Executor và quyền tài nguyên, lifecycle Confirm/Cancel, phiên và dữ liệu lịch sử, Gateway quota policy, DTO/public routes, code và giao diện Web/Mobile, DB schema, cấu hình triển khai. P0 chỉ bọc phép đo quanh các bước đang có. Không có module P1–P4, Voice, STT/TTS hoặc Spending Recommendation.

## Sáu vấn đề vẫn mở

1. **Indirect prompt injection live.** Canaries kiểm thử an toàn của trace và mock. Chưa có Gemini live theo đúng ngân sách P0.
2. **JWT/HMAC hết hạn.** Có HTTP 401 ở ca không đăng nhập và logging boundary ở HMAC. Biên expiry/skew, thu hồi và request muộn chưa được nghiệm thu đầy đủ.
3. **Concurrency.** Mock HTTP/Gateway và Redis có coverage. Thiếu suite đầy đủ draft/ownership/Confirm-Cancel trên clone và Gemini thật cho các điều kiện release.
4. **Mismatch version.** P0 có thể phân loại conflict. Chưa có replay live/trace giá trị version để quy nguyên nhân 409 lịch sử Batch D.
5. **Telemetry tham số.** Quan sát presence/type, names và nơi biến đổi; chưa đối soát giá trị ngày, số tiền, UUID/version từ log. Đối chiếu giá trị chỉ qua mock/fixture đã cấp quyền.
6. **Độ phủ live của 26 tool.** Đã pin 26 hợp đồng và 52 case. P0 không có attempt thật nên không tăng coverage live.

Bật telemetry chi tiết bằng `FINAI_P0_TRACE=true` ở cả Spring và Python trong clone. Lệnh `python tests/finai-p0/check.py --help` mô tả các bước kiểm contract, tạo manifest và so parity. Các manifest của lượt chạy cuối nằm trong `backend/target/finai-p0/`, dùng cho đối chiếu tại máy này.

Trạng thái CONDITIONAL PASS dành cho P0. P1–P4 vẫn chờ chủ dự án phê duyệt.
