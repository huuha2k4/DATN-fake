# Điều tra HTTP 403 từ Gemini

**Probe đã xác nhận `key_1` hoạt động và tái hiện HTTP 403 với `key_2`. Đợt kiểm tra dừng sau 2/5 dispatch.** Chưa xác định lý do cụ thể phía Google hoặc alias của các lần 403 trong Batch 1. Đợt điều tra offline trước probe dùng 0 provider attempts thật.

## Đối chiếu attempt

| Bằng chứng | HTTP dispatch đầu | HTTP dispatch sau |
| --- | --- | --- |
| Batch 1 chạy lại, cùng public trace R1 | HTTP 200, Gemini vòng 1 · attempt 1, chọn `get_transactions`. Metadata xác nhận `gemini-3.5-flash-lite`. | HTTP 403, Gemini vòng 2 · attempt 1, sau khi Spring READ trả 200. Không có model metadata, Google error body hay candidate hoàn chỉnh. Harness chặn lượt retry trước HTTP. |
| Batch 1 trước sửa, cùng public trace R1 | HTTP 200. | HTTP 403. Harness cũ tiếp tục, và toàn đợt ghi 33 HTTP 200, 6 HTTP 503, 1 HTTP 403. |
| Benchmark Gemini nguyên bản, ca FinAI Function Calling | `key_1`, quota group `project_a`, HTTP 200, attempt 1. | `key_2`, cùng quota group, HTTP 403, attempt 1. Gateway cũ dispatch thêm bằng `key_3`, attempt 2, `fallback=true`, HTTP 200. Cả ba trace ghi model yêu cầu `gemini-flash-lite-latest`. |

**Alias của hai dispatch Batch 1 chưa xác định.** Ledger chỉ lưu thứ tự, trace ID và HTTP status. Span P0 cũ thiếu alias, group và response status. Với Batch 1 chạy lại, `other` trong P0 và `credential` trong trace Agent mô tả cùng lỗi Gateway. `fallbackFrom` chỉ so với attempt trước trong một lượt gọi Gateway. Hai vòng Gemini cận nhau mỗi vòng tự chọn lease mới nên vẫn có thể dùng hai alias khác nhau khi mỗi vòng đều ghi attempt 1. Bằng chứng benchmark nguyên bản xác nhận hành vi đó ở lần chạy riêng. [Batch 1 chạy lại](../backend/target/finai-typed-live-b1-rerun/http.jsonl) · [Trace Batch 1 chạy lại](../backend/target/finai-typed-live-b1-rerun/trace.txt) · [Batch 1 trước sửa](../backend/target/finai-typed-live-b1/http.jsonl) · [Trace benchmark nguyên bản](../backend/target/finai-native-gemini/trace-redacted.txt)

**Endpoint.** Observer của batch chỉ đưa request gửi tới `generativelanguage.googleapis.com` vào ledger nên cả hai dispatch đã được xác nhận cùng host. Adapter dùng Gemini Developer API và SDK local mặc định gọi `/v1beta/models/{model}:generateContent`. Kiểm thử HTTP giả lập qua SDK đã xác minh đường dẫn đó ở cấu hình hiện tại. Ledger lịch sử thiếu path và model được yêu cầu theo từng dispatch. [Observer](../backend/target/finai-typed-live-b1-rerun/entry.py#L96) · [Adapter](../pfm-ai-service/gemini_models.py#L20) · [Kiểm thử HTTP](../pfm-ai-service/test_ai_gateway.py#L228)

## Cấu hình và quyền hiện tại

- `.env` hiện parse được 5 credential có giá trị khác nhau, alias `key_1` đến `key_5` cùng bucket `project_a`. Pool được ưu tiên khi cấu hình này có giá trị. Docker Compose khai báo chuyển pool, quota và model vào cấu hình AI. Không xuất giá trị key.
- Model cấu hình là `gemini-flash-lite-latest`. Bucket có một profile cho alias đó với RPM 75, TPM 1.250.000, RPD 5.000 và concurrency 8. Đây là giới hạn cục bộ của Gateway. Chưa có số liệu quota do Google xác nhận.
- `project_a` là tên nhóm do Finora đặt. Artifact hiện có thiếu đối chiếu alias với project hoặc service account thực tế. Kiểm tra offline xác nhận pool hợp lệ về cấu trúc, chưa xác minh từng key còn hoạt động, project nào sở hữu key, API đã bật, key có bị giới hạn hoặc service account còn quyền và billing có hiệu lực. Chưa xác định được các key hiện nay có đúng là các key đã dùng trong benchmark cũ hay không. [Cấu hình Compose](../docker-compose.yml#L2) · [Đọc pool](../pfm-ai-service/ai_gateway.py#L589) · [Quản lý API key và project](https://ai.google.dev/gemini-api/docs/api-key)

## Phân loại và thay đổi Gateway

| Tín hiệu cấu trúc từ provider | Phân loại chẩn đoán |
| --- | --- |
| `API_KEY_INVALID`, `API_KEY_EXPIRED` | Credential |
| `API_KEY_SERVICE_BLOCKED`, hạn chế IP/referrer, `SERVICE_DISABLED`, `CONSUMER_INVALID` | Cấu hình key hoặc API/project |
| `IAM_PERMISSION_DENIED`, `ACCESS_DENIED`, `CONSUMER_SUSPENDED` | Quyền truy cập |
| `RATE_LIMIT_EXCEEDED`, `QUOTA_EXCEEDED` | Quota |
| `BILLING_DISABLED` | Billing |
| HTTP 403 thiếu lý do nhận diện được | `permission_unconfirmed`. Mã HTTP chưa đủ để kết luận key hỏng, bị hạn chế hay project thiếu quyền. |

- Gateway ghi HTTP status riêng với JSON error code/status/reason. Reason chỉ nhận giá trị đã biết trong `google.rpc.ErrorInfo`. Thông báo trong trace là câu tóm tắt cố định từ mã lỗi. Raw message, metadata provider, nội dung prompt, payload nghiệp vụ, API key và JWT không được đưa vào trường chẩn đoán mới. Trace nối `traceId`, vòng model, `callId`, attempt, alias, quota group, model và endpoint mặc định. Khi có cấu hình override base URL, trace chỉ ghi cờ và ẩn URL.
- Khi nhận HTTP 403, Gateway vẫn giải phóng lease và ghi nhận lỗi, rồi trả lỗi ngay. Kiểm thử qua lớp SDK xác nhận chỉ có một HTTP dispatch dù cấu hình cho phép ba attempt. Cơ chế phân bổ các request độc lập và chính sách lỗi khác giữ nguyên. Thông báo public hiện tại vẫn qua lớp ánh xạ lỗi sẵn có.
- Các trường hợp bị chặn bởi 403 trong bộ nghiệm thu tiếp tục dừng ở Batch 1. Không chạy Batch 2, Voice Phase 5 hoặc workflow nghiệp vụ. [Phân loại](../pfm-ai-service/ai_gateway.py#L133) · [Điểm dừng retry](../pfm-ai-service/ai_gateway.py#L583) · [Trace P0](../pfm-ai-service/finai_p0_trace.py#L108) · [Tra cứu lỗi Gemini](https://ai.google.dev/gemini-api/docs/troubleshooting)

## Kiểm thử và xác minh tiếp

Regression Python service **148 đạt, 22 skipped và 62 subtest đạt**. Test mới kiểm tra dừng sau một dispatch ở lớp HTTP của SDK, phân loại sáu biến thể ErrorInfo, không lộ canary trong log hoặc trace và ghép alias với từng vòng Gemini. Hai test Redis cần instance cô lập nằm trong số skipped. Không tạo tài nguyên Docker trong đợt này. [Fixture Gateway](../pfm-ai-service/test_ai_gateway.py#L187) · [Fixture trace](../pfm-ai-service/test_finai_p0_trace.py)

## Kiểm tra sức khỏe pool Gemini

Probe dùng Gateway hiện tại trong tiến trình Python local cô lập với bộ đếm riêng, đọc cấu hình từ `.env`. Mỗi alias dùng cùng endpoint `generateContent`, model cấu hình `gemini-flash-lite-latest` và prompt synthetic `Reply with OK.` có giới hạn 32 output token. Bộ chạy giới hạn một dispatch mỗi alias và tắt redirect HTTP. Latency đo tại lớp HTTP của tiến trình local. [Probe pin alias](../pfm-ai-service/gateway_admin.py#L272)

| Alias | Quota group | Dispatch | HTTP | Model provider trả về | Error status và reason | Latency | Kết quả |
| --- | --- | ---: | ---: | --- | --- | ---: | --- |
| `key_1` | `project_a` | 1 | 200 | `gemini-3.5-flash-lite` | — | 859 ms | Có candidate. Xác nhận hoạt động với probe tại thời điểm đo. |
| `key_2` | `project_a` | 1 | 403 | — | `PERMISSION_DENIED`, không có reason nhận diện được | 188 ms | Gateway phân loại `permission_unconfirmed`. |
| `key_3` | `project_a` | 0 | — | — | — | — | Chưa kiểm tra. |
| `key_4` | `project_a` | 0 | — | — | — | — | Chưa kiểm tra. |
| `key_5` | `project_a` | 0 | — | — | — | — | Chưa kiểm tra. |

Chẩn đoán đã lọc của `key_2` ghi JSON error code `403` và thông báo `Provider denied the request without a recognized reason.` Việc tái hiện với prompt synthetic xác nhận lỗi có thể xảy ra qua probe độc lập. Nguyên nhân cụ thể cần người có quyền đối chiếu key với project, trạng thái và giới hạn truy cập trong Google AI Studio hoặc Google Cloud Console. [Quản lý project và key](https://ai.google.dev/gemini-api/docs/api-key)

Đã dừng ngay tại HTTP 403. Tổng **2/5 dispatch**, cả hai đều là attempt đầu tiên. Không retry, fallback hoặc chuyển sang alias tiếp theo. Không sửa `.env`, quota hay nghiệp vụ, không gọi workflow FinAI, không commit hoặc deploy. Chờ xác minh quyền và phê duyệt trước khi tiếp tục.

Sau khi chủ dự án thay key, lượt kiểm tra mới trên Docker clone xác nhận 5/5 alias trả HTTP 200, gồm `key_2`. Batch 1 tiếp theo chạy đủ 15 lượt và không gặp HTTP 403 hay 429. [Kết quả sau thay key](FINAI_CHAT_V2_TYPED_CLAIMS_BATCH1_KEY_REFRESH_REPORT.md)
