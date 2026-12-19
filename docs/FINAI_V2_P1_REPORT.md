# FinAI V2 P1 — Safety & Correctness

**Trạng thái: FAIL ở cổng nghiệm thu P1.** Các thay đổi đã có trong workspace và phần lớn kiểm thử offline, mock và Docker clone đã hoàn tất. Regression Python còn sáu ca đỏ và độ phủ grounding chưa đủ cho toàn bộ luồng READ. **0/20 provider attempt Gemini thật.** Chưa có số liệu token hoặc độ trễ Gemini thật trong P1.

## Kết quả theo tiêu chí

| Tiêu chí | Kết quả và bằng chứng |
|---|---|
| Cache và Batch D | **PASS trong bộ test P1.** Fixture trước sửa chỉ thấy một READ không có `accountType` khi Gemini tiếp theo yêu cầu CASH. Sau sửa thấy hai READ độc lập, lần thứ hai có `accountType=CASH`. Preflight và Agent Loop dùng chung memo theo turn, với khóa tên tool và tham số thực tế gửi Spring. Khóa giữ khác biệt bộ lọc, kỳ, scope biểu diễn bằng ID, phân trang, trường thiếu và null trừ các trường của `get_accounts` đã xác minh tương đương. Envelope sai, lỗi và timeout không được cache như thành công. Case R06 có đối chứng bật/tắt memo và turn mới. |
| Nợ và grounding | **PASS ở các ca đã chạy, FAIL ở cổng đầy đủ.** Trước sửa, mock có nợ phải thu và phải trả bằng nhau nhưng câu trả lời nói không có khoản phải trả. Sau sửa, câu trả lời dùng dư nợ phải trả, nợ phải thu và phép trừ cho nợ ròng. Có ca mâu thuẫn giữa hai nguồn, sai kỳ, sai đơn vị, kết quả rỗng, giá trị 0, thiếu payload và thành công một phần rồi timeout. Python phát số từ kết quả READ được kiểm và từ một số formatter tất định hiện có, với kiểm tra kiểu số và kỳ được bổ sung. Chưa có độ phủ claim theo mọi bộ lọc, mọi section nhóm và mọi đường formatter. Ca lịch tài chính lịch sử vẫn đỏ. |
| Casual, lịch sử và dữ liệu từ tool | **PASS ở fixture, UNVERIFIED ở live.** Trước sửa, một lượt ngắn có thể công bố số mock dù không READ. Sau sửa, lượt đó không công bố số cũ hoặc số do provider tự đưa. Model không nhận câu trả lời cũ của assistant làm dữ liệu, projection bỏ note và description và lọc canary trong label. Bộ mock kiểm marker tổng hợp ở đầu vào và dữ liệu trả về. Giải pháp lọc chuỗi và các fixture đã chạy chưa chứng minh chặn mọi dạng indirect injection hay mọi cách diễn đạt số liệu cá nhân. |
| Principal, quyền và capability | **PASS một phần.** Spring ký capability READ theo principal và scope đã xác định, kiểm trạng thái liên kết ví trẻ, kiểm lại hạn trước khi trả READ và trước khi lưu turn. TTL tối đa 120 giây, giới hạn thêm theo hạn JWT, đồng hồ tương lai bị từ chối trong unit test. Có mock kiểm signer sai, scope trẻ không còn hợp lệ, request đến muộn và membership nhóm bị từ chối. Clone TTL ngắn trả 200 trước hạn JWT và 401 sau hạn. Clone hai principal trả số dư riêng, từ chối xem chat/history/proposal của principal kia bằng 404, từ chối draft chéo bằng 409 và từ chối JWT sau logout bằng 401. Còn kiểm thu hồi phiên đang xử lý và expiry/skew xuyên suốt HTTP nội bộ. |
| Nguồn nạp ví trẻ | **PASS ở unit, mock và hai proposal end-to-end trên clone.** Python và Spring yêu cầu nguồn. Python hỏi đúng trường khi thiếu hoặc mâu thuẫn, lấy ID từ lựa chọn trong draft và danh sách có quyền. Spring kiểm group membership, ví trẻ thuộc nhóm, tài khoản nguồn thuộc principal hoặc quỹ nhóm, cùng số dư nguồn. Hai proposal hợp lệ `GROUP_FUND` và `PERSONAL_ACCOUNT` có cùng nguồn trong arguments và preview, liên kết đúng group/wallet và ví cá nhân thuộc owner. Fixture provider bỏ trống nguồn và dùng ID giả. Các ca nguồn mơ hồ, lỗi READ và kiểm quyền có unit/mock. Bốn default `currencyCode=VND` giữ nguyên. |
| Parity và contract | **PASS cho artifact đã kiểm.** Image Python độc lập không bind source. Khớp manifest Python, Spring JAR, class, image ID và snapshot catalog trên cả hai clone. Bốn manifest đối chứng sai ở source, JAR, catalog và image đều bị chặn. Catalog đủ 12 READ và 14 WRITE, kiểm kê 148 oracle. Public contract hash qua gate. Chưa chạy 148 oracle hoặc 26 tool end-to-end trong P1. |
| Proposal, rollback và redaction | **PASS trong phạm vi clone.** Tắt memo vẫn giữ evidence và capability checks. Khi tắt đồng thời telemetry và memo, 12 READ mỗi cấu hình cho fingerprint `3d18af237151481e`, replay và history hợp lệ, WRITE dừng PENDING, 401 và lỗi upstream giả giữ contract. PostgreSQL ở cuối lượt đo có 4 đề xuất nạp ví trẻ và 6 đề xuất tạo ví, tất cả PENDING, 0 confirmed và 0 executed. Số dư fixture là 700.000đ ở ví cá nhân, 800.000đ ở quỹ nhóm và 0đ ở ví trẻ. Lượt ownership sau đó có thêm một proposal PENDING. Rollback này kiểm cờ memo và telemetry, chưa có phép rollback binary giữa hai phiên bản capability. |

## Regression và độ trễ

| Phép kiểm | Kết quả |
|---|---|
| Python trên image độc lập | **173 pass, 6 fail, 20 subtest pass.** Bộ riêng P1 **43/43**, chạy với `--network none`. Regression bao gồm Gateway mock và Redis clone, với 64 slot trong runner concurrency theo P0. |
| Spring | **44/44** trong `FinAi*Test` bằng Maven offline, gồm các test quyền, expiry, request muộn và preview. |
| Web/Mobile | **2/2 Playwright** cho mapper lỗi Web và Mobile. Đây là kiểm contract lỗi qua code hai client. |
| Độ trễ mock | Lượt đầu theo Server-Timing **251 ms bật / 255 ms tắt**. Median 11 lượt warm **63 ms bật / 59 ms tắt**. Hai clone dùng stub, thứ tự chạy tuần tự và bật/tắt đồng thời hai cờ. Chênh lệch không đủ để quy riêng cho cache hoặc telemetry. |
| Gemini thật | **0 attempts**, **0 retry thực**, token và latency thực không đo. Cổng offline không đạt nên không mở live. |

### Sáu test Python còn đỏ

- `test_advice_can_be_adopted_by_an_explicit_budget_request` đòi dùng số trong câu trả lời AI cũ để lập proposal. Với P1, hệ thống hỏi lại số tiền người dùng muốn dùng.
- `test_calendar_answer_waits_until_both_sources_are_read` đòi câu trả lời chứa “2 lich”. Fixture lịch chỉ có ID và fixture nợ thiếu kỳ đã xác minh. Renderer trả thiếu dữ liệu. Cần chạy thêm với đủ dữ liệu lịch và kỳ rồi kiểm số và câu trả lời end-to-end.
- `test_duplicate_read_call_is_served_from_request_cache` dùng envelope `status: ok` và đòi trả nguyên văn `Done`. Spring dùng `SUCCESS`. Test canonical memo với envelope đúng contract đã pass trong suite P1.
- Ba ca `test_p01_tool_defaults.py` kiểm default nguồn cũ hoặc giả định proposal không cần READ xác minh group, child wallet và tài khoản. Các assertion lịch sử được giữ để thể hiện khác biệt. Suite P1 kiểm hành vi mới và bốn ca default VND vẫn qua.

Chín fixture trong `test_action_agent.py` được bổ sung `status` và tên tool theo envelope Spring. Assertion hiện có được giữ. Bộ đối chứng 4 câu kiến thức tài chính ghi nhận **0 từ chối nhầm và 0 hỏi lại** sau khi bổ sung cách hỏi “dùng làm gì”. Hai câu nạp có nguồn rõ chạy qua clone, cả hai ra proposal. Ba fixture nguồn thiếu, xung đột hoặc phủ định hỏi lại trường nguồn theo kỳ vọng. Những mẫu nhỏ này chưa đại diện cho tỷ lệ false refusal hoặc unnecessary clarification trên 148 oracle.

## Trace đã redaction

Quét **231** sự kiện Python bật trace, gồm **12** sự kiện claim validation. Không thấy các marker đã quét cho synthetic secret, bearer, canary, nhãn yêu cầu hoặc giá trị số dư fixture. Chế độ tắt ghi **0** dòng `FINAI_P0`. Đây là kiểm mẫu và marker, chưa phải kiểm đầy đủ mọi log của ứng dụng.

```json
{"version":1,"traceId":"[ref]","stage":"tool_arguments_sent","tool":"get_accounts","toolSpan":"[ref]","argumentType":"object","fields":{"includeInactive":"boolean","summaryOnly":"boolean"},"unknownFields":0}
{"version":1,"traceId":"[ref]","stage":"tool_http","component":"Tool Executor","tool":"get_accounts","toolSpan":"[ref]","outcome":"http_success","status":200,"durationMs":111.666}
{"version":1,"traceId":"[ref]","stage":"p1_claim_validation","outcome":"grounded"}
```

## File thay đổi trong P1

| Vị trí | Thay đổi |
|---|---|
| [action_agent.py](../pfm-ai-service/action_agent.py), [action_dialog.py](../pfm-ai-service/action_dialog.py), [finai_read_safety.py](../pfm-ai-service/finai_read_safety.py) | Cache, evidence, claim validation, xử lý dữ liệu không tin cậy, luồng nguồn nạp ví trẻ và fallback. |
| [JwtAuthenticationFilter.java](../backend/src/main/java/com/finance/finance/common/security/JwtAuthenticationFilter.java), [FinAiContextTokenService.java](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiContextTokenService.java), [FinAiInternalToolController.java](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiInternalToolController.java), [FinAiChatService.java](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java), [FinAiToolExecutor.java](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java) | Hạn JWT tại ranh giới Spring, capability nội bộ, kiểm phạm vi READ, kiểm quyền và preview nguồn nạp. |
| [Kiểm parity và catalog](../tests/finai-p0/check.py), [snapshot Python](../tests/finai-p0/python-public-catalog.json), [stub](../tests/finai-p0/clone_provider_stub.py), [smoke](../tests/finai-p0/clone_smoke.py) | Manifest bổ sung module P1. Bản chụp catalog chỉ đổi yêu cầu trường `deposit_child_wallet.source`. Stub và smoke hỗ trợ clone P1. |
| [test_action_agent.py](../pfm-ai-service/test_action_agent.py), [P1 Python và clone fixtures](../tests/finai-p1/), [FinAiP1CapabilityTest.java](../backend/src/test/java/com/finance/finance/modules/finai/security/FinAiP1CapabilityTest.java), [FinAiToolExecutorTest.java](../backend/src/test/java/com/finance/finance/modules/finai/tool/FinAiToolExecutorTest.java) | Regression, kiểm TTL và quyền, proposal và kiểm ownership hai tài khoản. |

Artifact và log kiểm thử cục bộ nằm ở `backend/target/finai-p1/`. Image đã kiểm là `sha256:7d1a112d4b0580f3d0dafc8a1b12a021b5aea6f765595a104a1895cec66bc2e1`. SHA-256 JAR là `5196d8775fa0b914b692a80e28fd98fae71aba387f35c172977fae16a4247b43`. Web/Mobile, DTO công khai, Confirm/Cancel và audit hiện có, database schema và hạ tầng giữ nguyên trong P1. Các thay đổi P0/P0.1 vẫn nằm trong workspace.

## Sáu vấn đề còn mở

1. **Indirect prompt injection live.** Fixture canary offline và mock đã qua. Gemini thật chưa kiểm.
2. **JWT/HMAC expiry.** JWT công khai trước và sau expiry đã xác minh trên clone. HMAC TTL và future-issued skew đã qua unit, late response đã qua mock controller. Còn kiểm skew qua HTTP nội bộ và logout/revocation trong điều kiện race.
3. **Concurrency.** Regression Gateway/Redis đã chạy. Cạnh tranh draft, thay đổi quyền trong thời gian xử lý và Confirm/Cancel còn mở.
4. **Mismatch version.** Build parity đã qua. Nguyên nhân thật của ca lịch sử 409 version ngân sách vẫn chưa xác minh.
5. **Telemetry tham số.** Trace ghi trường, kiểu và hiện diện. Giá trị kỳ, số tiền, ID và version chỉ được đối chiếu trên fixture cho phép.
6. **Độ phủ live 26 tool.** Catalog qua cả hai phía và kiểm khai báo đủ 26. Độ phủ live không đổi.

## Ownership và dọn clone

Lượt chạy hai principal ban đầu bị hệ thống duyệt tự động chặn vì workspace hết credits. Lần chạy lại được duyệt, `clone_ownership.py` qua S03–S07 và đối chứng số dư của hai principal. Các tài nguyên Docker tạm mang nhãn `finora.test=p1dec15` đã được dọn theo danh sách của lượt chạy. Kiểm cuối không còn container, network, volume hay image mang nhãn này. DB và Redis dùng tmpfs. Stack chính được giữ nguyên. Chưa commit, deploy hoặc chuyển sang P2.
