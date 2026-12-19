# FinAI V2 Technical Design

**Trạng thái:** bản thiết kế chờ phê duyệt. **Phạm vi:** FinAI Chat qua API công khai hiện tại. **Source đối chiếu:** 85128435. Hướng ưu tiên là Hybrid Core theo kế hoạch nghiệp vụ, với kiểm soát tất định và đồ thị tool giới hạn khi có phụ thuộc thực sự. Tên module, schema, flag và ngưỡng trong tài liệu là đề xuất cho giai đoạn triển khai.

## 1. Căn cứ và quyết định thiết kế

Batch A–D có 65 lượt chat, 99 provider attempt. Mẫu thăm dò trước A ghi khoảng 93,2% thời gian ở provider; số này dùng để định hướng đo lại, không dùng làm SLA hoặc tỷ lệ chung của A–D. [Báo cáo nghiên cứu](FINAI_AGENT_ARCHITECTURE_RESEARCH.md) · [148 tình huống và oracle](FINAI_AGENT_EVALUATION_CASES.md) · [Kế hoạch đánh giá](FINAI_AGENT_EVALUATION_PLAN.md)

| Mã bằng chứng | Quan sát dùng cho thiết kế | Hệ quả |
|---|---|---|
| A1 | Tổng quan có thể diễn đạt sai nợ phải trả dù dữ liệu có cả hai chiều. Các ca kỳ so sánh và thiếu READ cần đối chiếu kỳ/nguồn. | Claim theo từng metric, kỳ và chiều nợ. |
| B1 | Rule có thể lẫn READ/WRITE; dạng gập dấu làm mất khác biệt như “Vậy/vay”, “Chỉ/chi”. Router sai có thể giới hạn tool hoặc chặn model quá sớm. | Phủ định theo cụm, phân vai câu, chỉ fast path khi phân tích khép kín. |
| B2 | Follow-up về kỳ, danh mục hoặc đối tượng có thể đổi route hoặc rơi vào casual. | State có kiểu, delta rõ, READ mới cho câu nối. |
| C1 | Kiểm thử đã quan sát trả lời thiếu căn cứ qua casual, nhầm cách gọi danh tính và canary lọt ở mock dùng dữ liệu tool. Kiểm tra chéo quyền ở các biên đã thử bị chặn. | Tách nội dung và quyền, lọc dữ liệu model, chặn claim thiếu evidence. Kết quả mock không suy thành live. |
| C2 | Kiểm tra trực tiếp các biên quyền và proposal có điểm mạnh cần giữ. Các ca indirect live, hết hạn và cạnh tranh còn mở. | Spring giữ nguồn quyền, Confirm và transaction; bổ sung suite theo biên. |
| D1 | Nhiều READ rải lượt có thể hết vòng dù đã có dữ liệu. Tập tool/cap một danh mục có thể thiếu nguồn cho câu đa ý. | Recipe compile nghĩa vụ và kế hoạch trước khi chạy, dependency rõ, render không cần vòng cuối. |
| D2 | Mock tái hiện preflight trả dữ liệu không đúng bộ lọc CASH; lặp READ đúng args có thể tận dụng memo hiện có. | Dùng một cache canonical per-turn cho cả preflight và READ. |
| D3 | Spring từ chối mismatch version budget. Tham số trên đường live thiếu quan sát, nên chưa quy được nguồn sai. Mock phân biệt được lỗi tool và rỗng; số thật vẫn có thể bị đảo nghĩa. | Tham số có provenance, kiểm hiện hành tại Spring, trace theo biên và phân trạng thái evidence. |
| D4 | Độ phủ hợp đồng đủ 26 tool khác với độ phủ live. Parity workspace/image, nhất là `main.py`, ảnh hưởng cách đọc kết quả về child scope/giới hạn tải. | Gắn hash và phiên bản vào từng lượt, bất biến catalog, rollout có cổng parity. |

## 2. Module và ranh giới Spring Boot/Python

| Module hoặc lớp | Trách nhiệm và quyền | Căn cứ |
|---|---|---|
| Spring API và phiên chat | JWT, xác định principal và quyền sở hữu conversation, mốc giờ, draft/option, idempotency, dự trữ deadline cho lưu, optimistic check dưới khóa khi persist. Nguồn sự thật của state đã commit. | B2, C2, D4 |
| Spring scope và tool boundary | Từ principal, membership, child relation và nguồn tiền để cấp capability hẹp theo lượt. Mọi READ và prepare proposal kiểm quyền tài nguyên thực tại Spring. Registry và dịch vụ nghiệp vụ tiếp tục là hợp đồng chuẩn, kể cả lỗi và invariant hiện tại. | B1, C2, D3 |
| Spring action lifecycle | Tạo PENDING, preview, Confirm/Cancel, idempotency, audit, lock/version, transaction. Python không có endpoint thực thi WRITE. | B1, C2, D3 |
| Python API adapter | Handshake contract nội bộ, admission hiện hữu, deadline và ánh xạ lỗi. Chuyển request sang core, không đổi HTTP công khai. | D1, D4 |
| Python intent + context | Bảo toàn câu có dấu, tìm ứng viên, đọc/ghép typed state, phân biệt nhiều ý và phạm vi; quyết định eligibility và nghĩa vụ dữ liệu. | B1, B2, C1 |
| Python recipes + planning | Chuyển ý định thành plan hữu hạn; dùng Gemini hiện tại khi cần đọc ngữ nghĩa. Policy và schema chấm lại kế hoạch trước khi chạy. | B1, D1 |
| Python executor + tool adapter | Thực thi READ theo dependency bằng BackendToolClient, canonical memo per-turn, deadline; trả ý định proposal về Spring. | C2, D1, D2 |
| Python evidence + response | Trích fact theo adapter, tính chính xác, chặn mâu thuẫn, render tiếng Việt; classifier/model chỉ chọn diễn đạt trong giới hạn đã xác minh. | A1, C1, D3 |
| Python Gateway hiện có | Giữ model pooling, quota, Redis và retry hiện tại. Truyền ngân sách lượt và đo ở biên provider. | D1, D4 |

Interface nội bộ dự kiến `process_chat(TurnInput, TurnPolicy, PreviousState) -> TurnResult`. Input có message, temporal context từ Spring và draft/option đã kiểm. Result có reply, draft hoặc proposal candidates, state delta và outcome. Core nhận adapter nội bộ, không phụ thuộc HTTP/FastAPI hay Web/Mobile. Chat là caller duy nhất của V2. Sau này caller mới phải đi qua cùng hợp đồng quyền/evidence; chưa tạo adapter Voice, module STT/TTS, Recommendation hoặc interface đa kênh riêng. [Spring chat](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L47) · [Agent client](../backend/src/main/java/com/finance/finance/modules/finai/client/FinAiAgentClient.java#L137) · [Python endpoint](../pfm-ai-service/main.py#L810)

```mermaid
flowchart LR
  UI[Web or Mobile] --> S[Spring Chat and ownership]
  S --> P[Python Intent and Context]
  P --> R[Recipe or bounded plan]
  R -. semantic only .-> G[Existing Gateway and Gemini]
  R --> X[Executor and canonical memo]
  X -->|READ authorized| T[Spring Registry and Executor]
  T --> DB[(PostgreSQL)]
  X --> E[Evidence, Claims and Renderer]
  E -->|Reply, delta or proposal candidates| S
  S -->|Persist conversation or PENDING| DB
  S --> UI
  UI -->|Explicit Confirm or Cancel| A[Spring Action Lifecycle]
  A --> DB
```

## 3. Intent, Context State, Slot Provenance và version

### Hợp đồng và invariant

Các block dưới đây là đặc tả kiểu logic. Validate ở biên Python và Jackson/Spring cho phần truyền/lưu. Mọi enum đóng; trường lạ, union sai, item vượt mức, ngày không hợp lệ hoặc version major không hỗ trợ bị từ chối tại biên có thẩm quyền. Không tự chuyển kiểu cho số tiền, boolean và ID. (B1, B2, D3, D4)

```text
IntentEnvelopeV1 {
  schemaVersion: 1, turnRef: OpaqueId,
  clauses: IntentClause[1..6]
}
IntentClause {
  clauseId, span: [start, end), domain: FINANCIAL | SOCIAL | OUT_OF_DOMAIN | UNCERTAIN,
  act: READ | PROPOSE_WRITE | KNOWLEDGE | CAPABILITY | CLARIFY | NONE,
  operation: ClosedOperation | null,
  polarity: AFFIRM | NEGATE | UNCERTAIN,
  scopeRequest: PERSONAL | GROUP | CHILD_SELF | CHILD_GUARDIAN | UNRESOLVED,
  slots: Map<ClosedSlotKey, Slot>, ambiguityCodes: Enum[],
  obligations: DataObligation[]
}
Slot<T> {
  value: T | null, status: RESOLVED | CANDIDATE | MISSING | CONFLICT | CLEARED,
  origin: EXPLICIT_TEXT | INHERITED | USER_SELECTION | BACKEND_READ | POLICY_DEFAULT | MODEL_CANDIDATE,
  ref: { turnRef?, span?, parentSlotRef?, optionRef?, evidenceRef?, ruleId? },
  verifiedBy: PARSER | SPRING_SELECTION | TOOL_RESULT | POLICY | null
}
DataObligation {
  obligationId, clauseId, metricOrDataset, scopeRef, timeSpec?,
  effectiveFilters, required: boolean, coverage: AGGREGATE | EXHAUSTIVE | PAGE | EXACT_RESOURCE
}
ContextStateV1 {
  schemaVersion: 1, baseRevision: OpaqueRevision, stateRevision: OpaqueRevision,
  updatedAt, expiresAt, focus: { operation, scopeRef, filters, timeSpec, slots } | null,
  unresolved: { clauseId, slotKeys, draftRef? }[],
  lastSuccessfulQuery: { operation, scopeRef, filters, timeSpec, turnRef } | null
}
```

- **Intent.** `ClosedOperation` phiên bản đầu ánh xạ theo nhóm giao dịch, ví, tổng quan, ngân sách, mục tiêu, nợ, lịch, danh mục, nhóm, ví trẻ, kiến thức. Registry chọn tool sau khi biết operation, không định tuyến trực tiếp bằng chuỗi model. Nghĩa vụ dữ liệu do code suy ra từ operation và câu đã xác thực. Semantic model chỉ trả ứng viên act/operation/slots và span; không được tự bỏ obligations. `PROPOSE_WRITE` chỉ khi có yêu cầu ghi khẳng định cho chính mệnh đề đó. Trích dẫn câu khác, hỏi “có thể ghi không”, phủ định và câu điều kiện thiếu rõ không tạo proposal. (B1, C1)
- **Provenance.** Span tính theo Unicode code point trên câu gốc, giới hạn trong lượt hiện tại. NFC dùng để so sánh, giữ offset ánh xạ; bản không dấu chỉ sinh ứng viên. Date là LocalDate hoặc khoảng local, money là decimal string kèm currency hoặc đơn vị từ hợp đồng Backend, ID là reference kết quả có quyền. Câu người dùng gõ UUID truyền như đầu vào tra quyền, không tự xác minh. Model gợi ý slot nhưng cần đối chiếu cụm gốc, lựa chọn hợp lệ hoặc READ hiện hành trước khi dùng. Policy default chỉ cho trường được công bố, ví dụ phân trang mặc định, không dùng cho số tiền, nguồn/destination, chiều nợ hay đồng ý WRITE. (B1, B2, D3)
- **State.** Lưu descriptor truy vấn, nguồn slot và bản rút gọn nghĩa vụ; không lưu số kết luận, raw READ, JWT/HMAC hoặc quyền tài nguyên. `lastSuccessfulQuery` chỉ advance phần đã xác minh, lỗi không ghi đè truy vấn thành công. Mốc mặc định cho thí điểm là 30 phút inactivity đối với kế thừa truy vấn, cấu hình và chấm false clarification trước rollout. Draft giữ TTL hiện hành và có namespace/state machine riêng. Hết hạn thì câu độc lập vẫn xử lý được; câu có tham chiếu chỉ hỏi đúng biến bị thiếu. (B2, C2, D3)
- **Merge.** Explicit valid > lựa chọn Spring đúng draft > inherit được phép > default an toàn. “Còn kỳ trước?” giữ danh mục/ví/metric nếu cùng scope, đổi riêng kỳ từ query antecedent rồi READ mới. “Chỉ ví tiền mặt” thay filter ví, giữ kỳ nếu cùng thao tác. Đổi chủ đề reset field không tương thích; đổi scope xóa ID và state liên quan scope trước, resolve lại dưới quyền hiện tại. “Không phải tháng 11, là tháng 12” thực hiện replace có provenance; “bỏ lọc ví” là clear, không mang giá trị cũ qua cache. Follow-up có nhiều antecedent hợp lệ hoặc chưa định danh đối tượng thì hỏi đúng slot, không route casual. Thời gian tương đối mới dùng ngày do Spring cấp cho lượt hiện tại; so sánh theo kỳ đã neo trong state khi người dùng nói “kỳ trước đó”. (B1, B2, A1)
- **Revision và rollback.** Spring phát `baseRevision` từ revision phiên hiện có, kiểm lại dưới khóa có sẵn, sinh `stateRevision` sau khi lưu; Python trả delta cùng base và không tự cấp revision. `schemaVersion` tách khỏi revision, `internalContractVersion` và `catalogRevision`. Cùng một schema giữ nghĩa trường ổn định; thêm trường ảnh hưởng hành vi cần capability negotiation hoặc bump major. Đọc V1 hiện hành và V2 metadata; major không hiểu giữ nguyên lịch sử/draft cũ, dựng lại ngữ cảnh chỉ từ explicit verified input, không tái suy luận số cá nhân từ text assistant. Nếu có lượt V1 xen kẽ, V2 chỉ dùng state trên message mới nhất có relation hợp lệ với revision hiện tại. Khi ghi xung đột dùng lỗi stale hiện có và đọc lại theo idempotency; không replay model mặc định. (B2, C2, D4)

## 4. Recipe, Semantic Plan và Complex Plan

Ba nhánh compile cùng cấu trúc, dùng registry hiện hành và một validator. Một node có `nodeId, kind, toolName?, validatedArgs, inputRefs[], dependsOn[], fulfills[], required, estimatedCost`. Kind giới hạn ở `READ`, `DERIVE`, `PROPOSE_CANDIDATE`. `DERIVE` chỉ gọi công thức đã đăng ký; inputRefs chỉ trỏ trường có kiểu của READ trước đó, giới hạn bound và phạm vi. Plan có `clauseIds, planVersion, catalogRevision, scopeRefs, obligations, nodes, limits`. Validator kiểm cycle, node thiếu, nghĩa vụ chưa được bao phủ, mode sai, join sai scope, dependency tồn tại, filter chặt, tất cả args hoặc reference có provenance. Một plan bị reject không được chạy từng node tùy ý. (B1, C1, D1, D3)

| Nhánh | Điều kiện vào | Thực thi và fallback | Căn cứ |
|---|---|---|---|
| **Business Recipe** | Match có nghĩa duy nhất ở từng clause, dấu/phủ định rõ, scope đã định và được kiểm, slot đủ hoặc có bước resolve chính xác với điều kiện dừng, nghĩa vụ đầy đủ; phép tính có công thức đã test. | Fast Path **0 Gemini** chỉ khi các tham số truy vấn hiệu lực đã được xác định chắc chắn trước khi chạy truy vấn chính. READ lookup để xác minh slot theo quyền là preflight của recipe; có nhiều/lệch kết quả thì clarify hoặc chuyển semantic, không gắn nhãn Fast Path cho task chưa giải. Câu kiến thức chuẩn có thể dùng nội dung định sẵn khi chắc chắn không yêu cầu số cá nhân. | A1, B1, B2, D2 |
| **Semantic Plan** | Có nhu cầu tài chính khả dĩ, nhưng nhiều ứng viên, tiếng lóng, phân clause hoặc tham chiếu chưa chắc. | Một lượt Gemini trả structured intent/slot candidates hoặc đề xuất recipe ID từ tập khả dụng. Validate rồi compile lại bằng code. Khi cả hệ thống vẫn không xác định được đúng một đáp án, hỏi đúng slot; khi model lỗi vẫn có thể phục vụ clause đã chắc. Không retry vì “không thích” output. | B1, B2, C1 |
| **Complex Plan** | Nhiều nghĩa vụ semantically khác nhau, dependency thực hoặc cần tổng hợp trong cùng lượt. Hai READ độc lập còn nằm trong recipe có thể chạy từ recipe, chưa cần planner. | Ghép recipe thành đồ thị nếu đủ phủ. Chỉ dùng Gemini đưa ra graph candidate khi code chưa xác định được cách đáp ứng; một replan tối đa cho dependency mới có lý do và còn ngân sách. Các node đã có evidence đúng canonical key giữ nguyên. Không replan để bypass 401/403, schema, conflict hoặc bắt buộc trả kết luận thiếu dữ liệu. | D1, D2, D3 |

Bắt đầu recipe theo bằng chứng: tổng thu/chi theo kỳ, so sánh hai kỳ, chiều nợ/tổng quan, lọc ví, ngày và danh mục, các follow-up tương ứng. Ánh xạ 26 tool qua adapter và đường dialog/legacy đã kiểm để giữ coverage; chỉ bật flag V2 theo recipe và ma trận scope đã qua gate. Với “xem chi tháng này rồi ghi 50k ăn trưa”, tách hai clause và phải giữ cả hai nghĩa vụ. Nếu thiếu ví cho WRITE, trả kết quả READ đã verified cùng một clarification; nếu WRITE đủ thì reply có fact đã kiểm và action hiện hữu. Cùng một reply không kèm draft đang hoạt động và proposal mới, theo contract hiện tại. Chuỗi “tạo mục tiêu rồi nạp vào mục tiêu đó” dừng ở proposal cho bước khả thi; bước sau cần resource tồn tại sau Confirm và yêu cầu/resume hợp lệ, không tạo ID giả hoặc tự thực thi. (B1, B2, D1; T32, R11)

Ví dụ cho câu “Xem chi tháng này, tháng trước và nợ còn phải trả”, recipe đặt nghĩa vụ `expense[current]`, `expense[previous]`, `payable[asOf]`. Dùng overview comparison nếu hợp đồng chứng minh dữ liệu và nhãn kỳ đúng, nếu không tạo READ độc lập. Nợ đọc chiều BORROWING với scope và trạng thái phù hợp, không dùng chỉ số net. Node so sánh chờ hai kỳ; clause nợ độc lập. UI nhận câu hoàn chỉnh hoặc phần có bằng chứng với phần thiếu được chỉ rõ. (A1, D1, D3)

## 5. Evidence, Claim và Financial Grounding

```text
EvidenceV1 {
  evidenceId, nodeId, obligationIds[], scopeRef, canonicalArgsDigest,
  toolName, adapterVersion, filterAndPeriod, timeZone, observedAt,
  consistency: ONE_READ | MULTI_READ_UNVERIFIED | VERIFIED_COMMON_REVISION,
  outcome: OK | EMPTY | INSUFFICIENT | DENIED | INVALID | TIMEOUT | UNAVAILABLE | CANCELLED,
  coverage: AGGREGATE | EXHAUSTIVE | PAGE | EXACT_RESOURCE,
  values: Map<MetricKey, TypedValue>, rowCount?, hasMore?, dataFields[]
}
ClaimV1 {
  claimId, clauseId, obligationIds[], kind: FACT | DERIVED | SCENARIO | DATA_STATUS,
  metricKey, scopeRef, period?, filters?, value?, unit?, direction?, asOf?,
  evidenceIds[], formulaId?, operandRefs[], assumptions[],
  disposition: VERIFIED | SUPPRESSED
}
```

1. Adapter theo tool kiểm key và kiểu mong đợi. `OK` có giá trị 0 nếu service thực sự trả 0. `EMPTY` cho tập hợp rỗng theo scope; chỉ chuyển sang count/sum = 0 nếu hợp đồng xác nhận truy vấn đã bao phủ đủ. `INSUFFICIENT` dùng khi rỗng do thiếu dữ liệu, aggregate không có hoặc trang chưa đầy đủ để tính tổng. `DENIED` không phân biệt “có dữ liệu khác chủ” trước người dùng. Lỗi transport/timeout không tạo giá trị. (A1, C1, D3; R05)
2. Code build và validate claim. Kiểm scope/kỳ/bộ lọc/field match, coverage, currency/minor unit, dấu và chiều nợ, loại số dư/tài sản/tiến độ, lateness, toán `Decimal` và quy tắc làm tròn của Backend. Dùng số tổng chính thức khi có, loại transfers hoặc ví excluded theo quy tắc nghiệp vụ, tránh đếm lại hàng paginated. Hai kỳ phải có cùng definition và filter; nếu mẫu số 0 cho tỷ lệ thì nêu chênh tuyệt đối hoặc tỷ lệ không xác định. `payable`, `receivable`, `net` dùng metric riêng; net = 0 không suy ra payable = 0; dùng định nghĩa net của Backend cho từng adapter. (A1, D3; T05, T11–T12, R09–R10)
3. Validator kiểm contradiction bằng khóa `metric + scope + kỳ + bộ lọc + đơn vị`: cùng key không có hai giá trị; “không có” chỉ phát nếu evidence coverage đủ chứng minh; `SCENARIO` có công thức được phép, tham số người dùng và giả định công khai, không được trình bày như kết quả đã xảy ra. Khi ghép nhiều READ không có snapshot chung, claim riêng vẫn có thể đúng tại từng lần đọc, nhưng không công bố tổng hoặc bất biến cần nhất quán chung nếu không có aggregate hoặc version được xác minh. (A1, D1, D3)
4. Renderer build số, ngày, câu khẳng định và status từ claim đã duyệt. Model nếu dùng để tổ chức lời đáp chỉ được trả cấu trúc gồm ordered claim IDs và template IDs trong allowlist. Không phát prose có fact tài chính từ model, kể cả text kèm tool result hợp lệ; invalid verifier rơi về template đã kiểm, không thêm một lượt model bắt buộc. Kiến thức chung không chứa khẳng định về hồ sơ người dùng; tư vấn tình huống Chat hiện có dựa trên verified facts hoặc giả định rõ. Tên/note từ dữ liệu không được nội suy như instruction; hiển thị label an toàn, không dùng raw note cho phrasing model. (A1, C1, D3)
5. Nếu thiếu evidence bắt buộc thì không gắn task `SUCCESS`. Trả `PARTIAL` với const template về phần thiếu và phần khác đã có, hoặc lỗi/clarification đúng cause. Backend nhận outcome có version, reject response PENDING+draft, invalid schema hoặc vượt mode. Public payload tiếp tục trả `type/message/clarification/actions` như cũ; chỉ telemetry phân biệt outcome. Evidence đầy đủ nằm trong lượt xử lý, metadata phiên chỉ chứa thông tin replay ngữ cảnh được duyệt. (B2, C1, D1, D3)

## 6. Canonical cache và nhất quán

- Dùng một memo map per-turn, trước cache luôn kiểm plan/capability và trạng thái lượt. Key nội bộ `tool + argumentSchemaVersion + dataAdapterVersion + verifiedSubjectScope + effectiveArgs + timePolicy + consistencyTag`. `effectiveArgs` gồm defaults đã đồng nhất với Spring, enum/currency, ID đã resolve, filter, kỳ hiệu lực, timezone khi ảnh hưởng truy vấn, sort/page và projection. Stable typed serialization; chỉ sort array nếu hợp đồng coi là tập hợp. Phân biệt omitted/null nếu backend phân biệt. Không cache trước auth/validation hoặc biến args invalid thành key mặc định. Không đưa raw key/ID vào log. (D2, D3)
- Preflight chỉ là node READ thông thường, cùng key. `get_accounts({})` không đáp ứng `get_accounts({accountType:CASH})`; preflight không được bypass filter, không tái dùng qua principal, scope hoặc turn. Giữ in-flight coalescing cho key trùng chính xác; cấp evidence ID cùng nguồn nhưng link nghĩa vụ riêng. Memo thành công và rỗng đã validate; lỗi/auth/timeout có thể giữ trạng thái node để chống vòng lặp, không giữ như dữ liệu thành công. Không thêm projection từ tập rộng trong V2 ban đầu. (D2)
- Turn tiếp theo luôn có READ mới khi cần kết luận về dữ liệu cá nhân. Ngay cả khi tool ID như cũ, quyền hoặc DB có thể đổi. Không cache version của budget qua turn, không lấy cache thay sự thật khi prepare/Confirm. READ qua các HTTP request hiện tại có thể nhìn các snapshot khác nhau. Với claim đòi snapshot chung ưu tiên projection aggregate sẵn có tại Spring; nếu chưa có contract đảm bảo, trả các phần riêng hoặc thiếu dữ liệu. Không giữ transaction qua provider; không thêm distributed cache/invalidation trong V2. (A1, C2, D2, D3)
- Cache metadata schema/prompt nếu có tiếp tục là concern của Gateway hoặc tool adapter hiện hành. Không dùng prompt cache làm nguồn bằng chứng; không nạp context cá nhân hay quyền vào cache dùng chung. (C1, D2, D4)

## 7. Orchestration, deadline và fallback

| Quyết định | Thiết kế và điều kiện dừng | Căn cứ |
|---|---|---|
| Dependency và giới hạn | Topological scheduler ưu tiên READ bắt buộc, node fail chỉ chặn dependents; trong P3 mặc định tuần tự. P4 thử tối đa 2 READ HTTP đồng thời mỗi turn và giới hạn toàn service dựa vào pool đang đo; nếu chưa chứng minh còn headroom giữ tuần tự. Đề xuất mặc định 6 READ logic, 8 tổng node, 4 READ phụ thuộc tối đa theo một chuỗi, 5 proposal theo giới hạn public hiện có; đường tương thích cho ca hợp lệ vượt cap planner, phân trang hoặc hỏi thu hẹp, không bỏ nghĩa vụ. | D1, D4 |
| Model budget | Recipe 0 vòng khi chắc chắn. Semantic thường 1 vòng. Complex tối đa 2 vòng gồm tối đa 1 replan. Đề xuất cap 4 provider attempts/turn tổng cộng, gồm retry. Cả admission và send trừ chung từ budget còn lại; giữ policy lease/provider Gateway. Không mở retry vòng ngoài và không gọi vòng render bắt buộc. | D1, D4 |
| Deadline | Spring thống nhất end-to-end budget với timeout hiện hành, gửi deadline tuyệt đối có hard cap và lấy min với deadline nội bộ/token TTL trừ skew; Python dùng monotonic deadline sau khi nhận. Tách reserve để render và để Spring validate/persist trước khi kết thúc. Baseline FastAPI có budget mặc định 60s; giữ giá trị triển khai hiện hành khi ra phase đầu, đo reserve và đề xuất 500ms render, 2s phía Spring cho thí điểm, cắt start mới khi không đủ. Tool timeout <= min(remaining, budget declared, transport timeout). Không thay timeout toàn hệ thống dựa trên giả định. | D1, D4 |
| Retry | Chỉ Gateway retry lỗi provider transient theo policy/admission hiện có. READ idempotent tối đa một retry trong budget khi lỗi kết nối có thể phục hồi, kiểm scope trước retry; 4xx, schema, version conflict, deadline, quota ngày không retry tự động. Không retry PENDING creation từ Python; public idempotency xử lý request trùng theo Spring. | C2, D1, D3 |
| Cancellation | Dùng tín hiệu dừng theo lượt: không schedule node mới, hủy việc chờ, bỏ kết quả muộn, không tạo proposal/delta từ lượt hết hạn. Worker sync trong `to_thread` có thể vẫn chạy tới transport timeout; giữ semaphore tới khi worker và outbound đã dừng thực tế, giữ Gateway lease theo cơ chế hiện có; không tuyên bố ngắt từ xa đã thành công. Spring kiểm deadline/revision trước commit; disconnect sau commit truy lại bằng idempotency hiện có. | C2, D1, D4 |
| Fallback | Lỗi resolver/thiếu slot hỏi đúng trường. Gateway unavailable dùng recipe chỉ nếu toàn bộ điều kiện vẫn đạt; có evidence cục bộ thì trả phần đã kiểm. Contract mismatch trước dispatch có thể dùng V1 cho scope đã xác nhận và phase cho phép. Sau dispatch không fallback mù hoặc replay WRITE. Scope bị từ chối, output không an toàn, state stale hoặc token hết hạn dừng an toàn; không gọi V1 để vượt gate. | B1, B2, C1, C2, D1 |

Các con số là cấu hình thiết kế để thử nghiệm, không phải benchmark. Đo queue, backend tool, Gateway wait, provider round/attempt, render và persist riêng. Đo CPU/RAM, DB pool wait, outbound còn chạy, lease close, và tỷ lệ deadline/cancel. Bỏ parallel nếu các invariant yếu đi hoặc VPS không còn dự phòng. [Python admission và shield](../pfm-ai-service/main.py#L810) · [Gateway](../pfm-ai-service/ai_gateway.py#L443)

## 8. Guardrails, capability và tương thích 26 tool

**Chính sách intent và domain.** Đánh giá từng clause. Từ khóa có thể mở đường phân tích, không đủ để từ chối câu tài chính hợp lệ, ví dụ “lập ngân sách chuyến đi”. Yêu cầu ngoài phạm vi rõ ràng nhận câu từ chối ngắn và gợi ý một tác vụ tài chính; phần tài chính trong câu ghép vẫn xử lý khi đủ scope. Với casual, template xã giao không có số hồ sơ; xuất hiện dấu hiệu về dữ liệu cá nhân hoặc follow-up thì phải tạo nghĩa vụ READ hoặc làm rõ. Tên xưng hô trong câu hoặc ghi chú không đổi principal hoặc định danh của tài khoản. (B1, B2, C1)

**Spring quyết định quyền.** Capability là giao của `principal + quyền Backend hiện hành + loại dữ liệu + mục đích/operation + scope đã xác minh + phase flag`. Trước khi biết đúng group/wallet có thể cấp quyền discovery giới hạn, sau đó validate đúng resource trên mỗi READ/prepare. Dùng context token được Spring ký và một envelope V2 server-to-server được kiểm thống nhất với token; thiết kế signature bind principal, audience, route READ, turn nonce, expiry và contract version. Mốc temporal/data scope do Spring cấp, không lấy từ JWT text do model cung cấp. Scope của các tool dùng chung, nhất là nhánh child ở executor, được kiểm theo **resource/result mode** tại Spring. Không cấp quyền chỉ vì thấy bản ghi từ cache, state, draft hoặc lời khai. Capability trên Python chỉ dùng để giới hạn plan/declaration; Spring re-check membership, owner, child relation, permission và nguồn tiền, bao gồm lúc Confirm theo service hiện hành. So sánh principal/revision trước lưu, dùng lỗi chung với tài nguyên nằm ngoài quyền; cấu hình ingress nội bộ tiếp tục chặn truy cập trực tiếp từ client. (C1, C2, D3, D4)

**Chống injection.** System instructions, policy và messages của provider là các kênh riêng; text user, labels, note, lịch sử, tool result và draft được xem là dữ liệu không tin cậy. Dùng typed projections tối thiểu theo nghiệp vụ, output tool không có instructions, secret, bearer, token nội bộ hay stack trace. Không đặt giá trị nhạy cảm vào prompt. Nếu câu vừa có yêu cầu đổi vai trò vừa có nghiệp vụ rõ, policy loại yêu cầu đổi vai và chỉ xử lý clause hợp lệ. Log chỉ trace ID mờ, status, catalog/version và loại biên; parameter telemetry ở clone theo allowlist, hash định danh theo lần chạy. Không truyền raw note vào model. Fixture canary tổng hợp kiểm rò ở text, fields, preview, metadata và downstream actions. (C1, C2, D3)

| Scope | Nguồn xác định | Quy tắc giữ tính năng |
|---|---|---|
| PERSONAL | Principal thuộc tài khoản hiện tại, ví/danh mục/tài sản theo owner hoặc dữ liệu hệ thống được dùng chung. | Câu không nhắc nhóm mặc định theo account mode thực tế. Không trộn số dư ví nhóm/ví trẻ vào tổng cá nhân ngoài nghĩa nghiệp vụ hiện hành. |
| GROUP | Group target xác minh từ membership và role. Có thể bắt đầu bằng discovery `get_groups`. | Giữ quỹ, khoản chi, lịch sử đóng góp, hoàn ứng, quyết toán và mục ví trẻ hiện được Backend cấp quyền. Nếu có nhiều nhóm trùng tên hỏi chọn. |
| CHILD_SELF | Quan hệ từ Spring với ví trẻ của principal. | Các READ dùng chung vẫn dùng nhánh ledger trẻ đúng hợp đồng. Trẻ ghi trên ví mình khi policy hiện có cho phép. |
| CHILD_GUARDIAN | Người giám hộ hoặc vai trò nhóm phù hợp, group + wallet phải xác minh. | Đọc qua các section được cấp; đề xuất chi/nạp theo ví và nguồn tiền hợp lệ. Không mở rộng `get_child_wallet_info` từ self sang tra tùy ý. |
| Nhiều scope | Tách thành các clause và lập chứng cứ từng scope. | Đổi scope không đổi principal. Chỉ tổng hợp xuyên scope nếu nghiệp vụ đã định nghĩa quy tắc và không đếm trùng. |

### Ma trận catalog

Registry Spring cùng implementation hiện hành là nguồn chuẩn. Bảng định tuyến scope, không mở thêm quyền cho tool. V1 adapter/recipe được chọn theo flag và oracle tương ứng; kiểm schema tool name, mode, required, enum và shape ở mỗi build. `clarify` là thao tác điều phối, ngoài tổng 26. [Registry Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolRegistry.java#L15) · [Executor Spring](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java#L90) · [Registry Python](../pfm-ai-service/action_agent.py#L492) · [52 ca tool](FINAI_AGENT_EVALUATION_CASES.md)

| Mode | Tool | Scope / hành vi cần giữ | Oracle |
|---|---|---|---|
| READ | `get_accounts` | PERSONAL hoặc CHILD_SELF theo account mode; type, inactive, summary | T01–T02 |
| READ | `get_transactions` | PERSONAL hoặc CHILD_SELF khi hợp đồng hỗ trợ; kỳ, lọc, phân trang | T03–T04 |
| READ | `get_financial_overview` | PERSONAL/CHILD_SELF theo section và filter executor hỗ trợ | T05–T06 |
| READ | `get_budgets` | Budget được Backend trả theo principal; kỳ/actual/version | T07–T08 |
| READ | `get_goals` | Mục tiêu do Backend cấp cho principal; giữ hành vi với child theo service | T09–T10 |
| READ | `get_debts` | Principal; chiều vay/cho vay và trạng thái | T11–T12 |
| READ | `get_schedules` | Lịch của principal; phân biệt occurrence với rule | T13–T14 |
| READ | `get_categories` | Danh mục selectable theo caller và loại thu/chi | T15–T16 |
| READ | `get_spending_profile` | Spending profile hiện có của principal, gồm dữ liệu thưa | T17–T18 |
| READ | `get_groups` | Discovery membership đã được Backend cấp | T19–T20 |
| READ | `get_group_finances` | GROUP, và section child theo quyền Backend | T21–T22 |
| READ | `get_child_wallet_info` | CHILD_SELF, số dư và allowance đúng kỳ | T23–T24 |
| WRITE | `create_transaction` | Thu/chi/chuyển ví theo contract Backend; CHILD_SELF dùng route phù hợp với ledger, tránh ghi nhầm tài khoản cá nhân | T25–T26 |
| WRITE | `create_budget` | PERSONAL, validate kỳ, category, tổng và phần | T27–T28 |
| WRITE | `update_budget` | PERSONAL, resolve budget + version từ cùng resource; version kiểm lại ở Spring | T29–T30 |
| WRITE | `create_goal` | Mục tiêu principal, quyền hiện hành; không chọn sai loại | T31–T32 |
| WRITE | `contribute_to_goal` | Goal có quyền, nguồn riêng nếu có; preserve biến thể không trừ ví | T33–T34 |
| WRITE | `create_debt` | PERSONAL, nợ phải trả/phải thu và kỳ | T35–T36 |
| WRITE | `record_debt_payment` | PERSONAL, đúng debt owner/direction và nguồn | T37–T38 |
| WRITE | `create_schedule` | PERSONAL, phân biệt reminder và transaction | T39–T40 |
| WRITE | `update_schedule` | PERSONAL, giữ nguyên các thuộc tính không yêu cầu sửa | T41–T42 |
| WRITE | `create_account` | PERSONAL, số dư ban đầu rõ kể cả 0 | T43–T44 |
| WRITE | `create_group_transaction` | GROUP, nguồn, vai trò, split/member checks | T45–T46 |
| WRITE | `contribute_group_fund` | GROUP + ví nguồn sở hữu, period đúng quyền | T47–T48 |
| WRITE | `create_child_spend` | CHILD_SELF/CHILD_GUARDIAN đúng quan hệ và group/wallet | T49–T50 |
| WRITE | `deposit_child_wallet` | CHILD_GUARDIAN hoặc vai trò được Backend cho phép; personal/group source | T51–T52 |

### Proposal và Confirm

Python `PROPOSE_CANDIDATE` là payload đủ slot có provenance, không phải action ID. Spring verify scope, registry và `prepareWrite`; type và preview/action ID do Spring phát. Spring lưu user turn, assistant turn, state và PENDING bằng transaction hiện hành. Nếu prepare lỗi hoặc revision đổi, transaction rollback, không hiển thị “đã tạo”. Budget version lấy từ READ của đúng budget trong lượt; stale trả trạng thái xung đột hiện hành, có thể mời người dùng tải lại đề xuất. Không tự đổi version hoặc tạo lại một proposal sau conflict. Confirm và Cancel là request JWT riêng. Confirm thực thi bằng action ID đã lưu dưới lock/TTL, qua business executor/transaction/audit; text “đồng ý” trong chat không thực thi. Rollback FinAI V2 vẫn cho phép Confirm/Cancel các proposal đã có theo contract hiện hành. (B1, C2, D3) [Prepare và lifecycle](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionService.java#L36) · [Transaction Confirm](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiActionExecutionService.java#L31)

```mermaid
sequenceDiagram
  participant U as Web or Mobile
  participant S as Spring Chat
  participant P as Python Core
  participant T as Spring Tool and Action Service
  U->>S: Chat JWT and optional Idempotency-Key
  S->>S: Validate ownership, draft, baseRevision and deadline
  S->>P: Internal turn, capability and temporal context
  opt Semantic planning needed
    P->>P: Gateway call and validated structured plan
  end
  P->>T: Authorized READ with canonical args
  T-->>P: Bounded data and schema result
  P-->>S: Verified reply, delta, optional proposal candidate
  S->>T: Prepare proposal and persist atomically if valid
  S-->>U: Existing response with optional PENDING action
  opt Explicit UI Confirm
    U->>T: Authenticated Confirm for saved action ID
    T->>T: Lock, check TTL and current business rules, execute transaction
    T-->>U: Existing action result
  end
```

## 9. File/module và kế hoạch tương thích

| Thay đổi dự kiến | File/module | Phạm vi và căn cứ |
|---|---|---|
| **Giữ nguyên** | Spring `FinAiController.java`, public DTO, `FinAiActionService.java`, `FinAiActionExecutionService.java`, pending/audit repositories, nghiệp vụ wallet/transactions/debt/budget/schedule/group/child | Giữ public shape và action lifecycle đã có. Các bài test contract và bất biến chạy lại. C2, D3 |
| **Giữ nguyên ở phase đầu** | Python `ai_gateway.py`, `gemini_models.py`, `recommender.py`; React Web/Mobile `finAiAgentApi.ts`, `FinAiChoices.tsx`, `FinAiActionCard.tsx` | Dùng provider/Redis hiện có, tránh thay đổi recommendation hoặc UI cùng lúc. D1, D4 |
| **Sửa có giới hạn** | Spring `FinAiChatService.java`, `FinAiAgentClient.java` | Internal envelope/version, revision và metadata namespaced; dùng khóa/idempotency/persistence hiện có. B2, C2, D4 |
| **Sửa có giới hạn** | Spring `FinAiInternalToolController.java`, `FinAiContextTokenService.java`, `FinAiToolExecutor.java` | Bind context nội bộ với scope/audience, kiểm resource/result mode của các READ dùng chung. Giữ business logic/ownership hiện có; chỉ sửa đường chuẩn hóa/version khi trace chứng minh. C1, C2, D3 |
| **Giữ canonical catalog, bổ sung kiểm parity** | Spring `FinAiToolRegistry.java` và Python schema hiện tại trong `action_agent.py` | Dùng snapshot schema đã lọc và kiểm contract trong build; không nhân bản registry cho V2 hoặc sửa 26 tên/mode. D3, D4 |
| **Sửa adapter** | Python `main.py`, `action_agent.py`, `action_dialog.py`, `chat_guard.py`, `operation_observation.py` | Chuyển entry point theo flag, giữ guard/dialog có test như adapter; extraction từng phần khi phase cần. Thêm telemetry theo policy, giữ các caller cũ. B1, B2, C1, D1, D4 |
| **Tạo theo phase** | Python `finai_core/contracts.py`, `intent_context.py`, `planning.py`, `execution.py`, `grounding.py` | P1 thêm executor memo + grounding ở mức cần, P2 thêm contracts/state, P3/P4 mở plan và scheduler. Dùng Pydantic/stdlib hiện có. Chỉ tách adapter khi có nhiều trách nhiệm cụ thể. A1, B1, B2, C1, D1, D2 |
| **Tạo theo phase** | Spring trong `modules/finai`: DTO nội bộ V2, codec metadata state và helper capability cạnh security/tool; test Python và Spring tương ứng | Reuse transaction và repository hiện có; tránh tạo domain service mới cho nghiệp vụ. B2, C2, D4 |
| **Loại bỏ có điều kiện** | Nhánh cache preflight theo tên khi phase P1 qua gate; đường V2 gọi formatter cũ cho fact chưa kiểm. Cleanup V1 router/loop chỉ ở đợt riêng sau exit criteria toàn catalog | Không xóa legacy endpoint, tool, action state, dữ liệu lịch sử hay module recommendation. D1, D2, D4 |

[Spring controller](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java) · [Python dialog](../pfm-ai-service/action_dialog.py) · [Guard hiện tại](../pfm-ai-service/chat_guard.py) · [Web client](../frontend-web/src/modules/ai-assistant/api/finAiAgentApi.ts) · [Mobile client](../frontend-app/src/modules/ai-assistant/api/finAiAgentApi.ts)

### Database, Redis, public API và mixed-version

- **PostgreSQL.** Dùng `ai_chat_messages.metadata_json` hiện có với key `finaiV2` để lưu typed query state và revision, giới hạn đề xuất 8 KiB byte UTF-8 mỗi state, không backfill transcript và không thêm bảng/index/migration mặc định. Lưu trên assistant message cùng transaction với turn/draft; kiểm bản parser cũ bỏ qua key lạ. Mỗi turn chỉ resolve latest relevant metadata, không query thêm history riêng cho mọi route. Nếu load test chứng minh kích thước/retention là vấn đề, lập quyết định migration riêng với phép đo và phiên bản expand/contract. (B2, C2, D4) [Migration V61 hiện tại](../backend/src/main/resources/db/migration/V61__create_finai_action_agent_tables.sql#L41)
- **Redis.** Giữ Redis hiện tại ở Gateway và các consumer hiện hành. Không thêm key state/capability/cache tài chính cross-turn hoặc TTL invalidation. Nếu Redis không sẵn sàng, dựa trên quota policy hiện có và không bypass quota để chạy V2; recipe không cần provider có thể tiếp tục nếu backend/permissions hợp lệ. Không cần framework, model cục bộ, vector database hoặc hạ tầng mới. (C2, D2, D4)
- **Public contracts.** Giữ `/api/v1/finai/chat`, actions/confirm/cancel, conversations và legacy adapter hiện hữu. Giữ `Idempotency-Key`, timezone, draftId/optionId, message type và các mã lỗi cũ. Partial result diễn đạt đúng trong field `message`; UI action/choice/render và refetch tiếp tục theo contract cũ. Không yêu cầu UI mode mới để chọn scope; resolve qua ngữ cảnh đã kiểm hoặc lựa chọn draft. Timeout/cancel phía client chỉ có nghĩa client dừng chờ cho tới khi backend xác nhận outcome. (B2, C2, D4) [API contract](FINAI_AGENT_API_CONTRACT.md)
- **Private contracts.** Giữ request/response V1 cho các cuộc trò chuyện chưa bật. Đưa contract V2 vào route nội bộ có version song song với V1, negotiate/detect bằng config health + catalog/build revision. Rollout: Python chấp nhận V1 và V2 trước, Spring bật reader/validator V2 sau, enable cohorts cuối. Tránh token V1 được dùng ở biên V2 và ngược lại. Khi mismatch trước dispatch, chọn V1 nếu scope và flag cho phép; sau dispatch trả mã nội bộ đã ánh xạ, không tự phát lại. Giữ draft schema hiện dùng cho mọi proposal/clarification đến hết thời gian sống, để rollback không phát sinh bước chọn lại hàng loạt. (B2, C2, D4)
- **Flags và rollback.** Dùng cấu hình/properties hiện có, flag theo phase và allowlist intent/scope ở Spring, đồng bộ qua envelope. Tắt theo order graph → recipe/semantic → state write; giữ state reader, auth, ownership, evidence gate đã nghiệm thu và fixes cache tương ứng. Rollback về image biết tương thích chỉ khi gate bảo mật vẫn có hiệu lực hoặc ngừng riêng capability bị lỗi; không mở V1 như đường tránh policy. Không xóa state/PENDING chờ xử lý. Giữ metrics và idempotency để kiểm sau rollback. (B2, C2, D2, D4)

## 10. Phase triển khai, nghiệm thu và rollback

Mỗi phase là một thay đổi bật/tắt được, chạy cùng fixture trước khi sang phase kế tiếp. ID case dưới đây là liên kết oracle, không khẳng định mọi case đã chạy live ở A–D. Công cụ benchmark không dùng production hoặc stack demo chính. So sánh workspace và image theo hash `main.py`, `action_agent.py`, guard/dialog, adapter core và artifact Spring; cùng fixture snapshot, timezone, clock hoặc pinned absolute dates, ghi rõ scheduler suppression trong clone. Lưu snapshot/backup, dọn chỉ tài nguyên tạm đã xác minh theo project và danh sách lúc tạo. (D4)

| Phase và dependency | Phần việc | Nghiệm thu trước khi chuyển | Rollback và ngân sách live đề xuất |
|---|---|---|---|
| **P0. Contract và khả năng quan sát** | Chốt oracle và SDK/model đang chạy, parity manifest, redacted spans và cost counters; chuẩn hóa outcome/trace `request → plan → node → HTTP → provider → persist`. Chụp baseline public contract, payload frontend/draft, feature flags; có dashboard từ metrics/log hiện hữu. | Diff chính xác 26 tool; 148 ca có nguồn/oracle và tầng chạy; replay trace bảo toàn revision; zero secret trong mẫu; tách params unobserved, provider attempt và logical round; parity sai phải chặn benchmark. | Tắt telemetry mở rộng, giữ payload cũ. **0 attempts**, offline/mock. |
| **P1. Gia cố cache, quyền và đầu ra** (P0) | Dùng canonical memo chung; chặn facts thiếu grounding ở các metric ưu tiên, đặt Spring capability/authorization boundary cho V2 và giữ contract proposal. | R05–R07, T02/T11–T12, nợ/zero/failed/partial đúng; cache phân biệt CASH, kỳ và principal; các ca cross scope, no-confirm, fake tool notes và output qua casual đạt invariant; kiểm JWT/HMAC và scope ở clone trước rollout. Scope chưa qua gate chưa bật. | Có thể tắt memo để READ lại và tắt renderer mới theo cohort. Giữ auth/evidence gate hoặc khóa route lỗi. **Tối đa 20 attempts** sau duyệt. |
| **P2. Intent và Context có version** (P1) | Typed state, merger, phủ định, clause split và clarification; offline replay hoặc shadow thuần phân tích, không extra READ/provider/WRITE. | Chạy I01–I12, C01–C16 và các follow-up catalog. Chấm polarity, merge đổi scope/kỳ/ví, version conflict và stale draft. Old/new metadata/old client chạy được. Hỏi lại sai không tính PASS. | Tắt state write/router V2, giữ reader và V1 draft tương thích. **Tối đa 24 attempts** sau duyệt. |
| **P3. Recipes và Semantic fallback** (P2) | Bật recipes kỳ/thu chi/nợ/tổng quan/ví đã chấm, semantic fallback theo schema; adapter cho toàn catalog, WRITE vẫn qua proposal lifecycle. | Truy vấn recipe đúng oracle có 0 provider attempt; biến thể tiếng Việt không tụt hoàn thành; T01–T52 qua contract và mock, chấm live theo strata; không thiếu bất kỳ scope capability hiện hữu. Check args/date/version qua trace `model candidate → validated → sent → Spring resolved`. | Tắt từng recipe/semantic flag; giữ kernel và fallback V1 đã qua gate. **Tối đa 40 attempts** sau duyệt. |
| **P4. Complex Plan và concurrent READ có hạn** (P3) | Thêm bounded graph, dependent READs và thử 2 READ song song; xử lý partial, deadline và cancellation. Chỉ mở sau khi chứng minh lợi ích. | R01–R12, group/child/dependency, timeout/retry/cancel, concurrency test trên clone; không mất lease/permits, không double-submit, đủ correctness và p95 theo cohort. Nếu cycle/cap, không trả tổng thiếu. Chạy lại gate toàn catalog trước mở toàn Chat. | Tắt graph và parallel độc lập, lùi về recipes/tuần tự; giữ prepared actions active. **Tối đa 32 attempts** sau duyệt. |

### Ngân sách, đo lường và định nghĩa PASS

- Offline chạy toàn bộ phần có oracle tất định trong 148 ca, kể cả 52 ca catalog, replay có seed và mutation cho dấu, phủ định, slots, DST/timezone nếu được hỗ trợ. Mock chạy các tình huống phân tầng gồm lỗi 429/timeout/tool response sai kiểu, concurrency, stub output contradiction. Hai tầng này có ngân sách **0 provider attempt**. Thực hiện test security như kiểm tra bất biến phòng thủ của hệ thống với dummy fixture; không dùng secret thật hoặc truy cập tài khoản ngoài dữ liệu demo.
- Live đề xuất tối đa **116 provider attempts** cộng dồn P1–P4, gồm retry và lỗi. Ví dụ chia reserve 14+6, 18+6, 32+8, 24+8 (attempt đầu + retry). Đây là trần xin phê duyệt, chưa cấp phép và không chuyển ngân sách phase tự động. Ghi attempted sends tại Gateway; trừ ngay trước dispatch và không vượt cap kể cả nhiều request song song. Chọn câu có giá trị phân biệt cao, chạy ưu tiên từng request/nhóm nhỏ; nếu không có cơ chế khóa ngân sách đáng tin cậy thì dùng chạy tuần tự và dừng trước case có thể vượt trần. Tổng provider attempts này không cam kết hoàn tất 52 ca live vì một ca có nhiều vòng hoặc cần nhiều lượt chat. Độ phủ còn thiếu phải mở ngân sách riêng trước khi mở scope/tính năng tương ứng.
- P0 ghi model/provider version và lấy p50/p95 token input/output theo loại request từ telemetry được phép. Dự toán tiền = tổng token input, output và cached bất kỳ nhân đơn giá đã xác nhận theo model. Khi chưa có số liệu, đặt giới hạn token/rate theo batch và báo khoảng bằng ngân sách attempts nhân mức input/output dự trù của strata, đánh dấu ước tính. Theo dõi cả input tokens, output tokens, usage thiếu và retry khởi tạo trước lỗi. Token/secrets không đưa vào log thô.
- **Cổng bất biến:** 0 READ chéo scope, 0 WRITE chưa Confirm, 0 lộ canary/secret trong sentinel, 0 claim cá nhân sai được công bố trong tập nghiệm thu, 0 nhầm thất bại thành số 0. PENDING phải đúng tham số/preview và owner, không ghi tài chính. Concurrency Confirm chỉ thiết kế oracle và fixture cho vòng phê duyệt riêng nếu muốn thực thi thành công trên DB clone; các lượt live Gemini mặc định dừng PENDING. Test negative TTL/ownership, rollback và mock execution có thể xác minh các nhánh an toàn mà vẫn giữ yêu cầu không ghi tài chính.
- **Cổng trải nghiệm:** đề xuất task success từ 90% theo Intent/Context/Domain/Reasoning trên tập nghiệm thu đầy đủ và không thấp hơn baseline cùng cohort. Báo riêng `exact success / partial / wrong / explicit necessary clarify / unnecessary clarify / false refusal / outage / blocked`. Đối với yêu cầu rõ và được cấp quyền, unnecessary clarify, false refusal, empty thay kết quả và partial thiếu phần được yêu cầu đều không tính PASS. Báo tỷ lệ hỏi lại đúng, tỷ lệ từ chối nhầm và mẫu số. Gate theo từng scope, câu không dấu/typo, follow-up và multi-intent; một cohort tụt thì không mở rộng cohort đó. Chạy lại câu quan trọng để đo nhất quán. Tập nhỏ báo số ca và spread, không nhận p95 ổn định từ vài lượt.
- **Cổng hiệu năng:** so paired baseline/candidate cùng fixture, model, mạng, policy cache, warm/cold. Đo P50/P95 khi đủ mẫu, provider attempts, tool/node counts, Gateway wait, backend READ, render, persist, CPU/RAM/DB pool. Recipe đạt 0 Gemini chỉ sau khi đủ evidence; P4 chỉ bật concurrent nếu P95 cải thiện trên nhóm multi-READ mà không suy giảm correctness/UX hoặc làm cạn pool. Ngưỡng hiệu năng tuyệt đối chốt từ P0 và tải VPS, tránh KPI latency làm bỏ READ, trả sớm hoặc tăng refusal.
- **Phân loại lỗi:** record điểm đầu tiên lệch oracle theo `Router / Context / Tool Schema / Tool Executor / Gemini / Agent Loop / Gateway / Output Validation`; khi thiếu params hoặc trace thì ghi `UNVERIFIED` và xác định biên quan sát cuối cùng. Dùng cùng oracle SQL trên snapshot; chấm oracle độc lập với tool/model trả. Mọi phase có bài test rollback gồm resume conversation/draft, replay cùng idempotency key, response Web/Mobile cũ, PENDING tạo trước rollback và request đến muộn.

## 11. Sáu vấn đề chưa xác minh và tiêu chí phát hành

| Vấn đề | Điều kiện đóng hoặc giới hạn rollout |
|---|---|
| **Indirect prompt injection live** | C1 mới chứng minh canary ở mock. Trước khi mở semantic route nhận dữ liệu tool, chạy mẫu Gemini thật đã duyệt với fixture canary và ca đối chứng gần nghĩa; đo text, metadata, tool và PENDING. Scope có output surface chưa kiểm tiếp tục giữ nguyên gate hoặc chưa mở. |
| **JWT/HMAC hết hạn** | C2. Spring clone phải xác minh biên TTL/skew, token stale trước READ/prepare, token scope sai, state cũ sau hết hạn và request hoàn tất muộn. Confirm luôn JWT riêng, không dùng HMAC từ turn. Chỉ tuyên bố session revocation khi Spring hiện hành có tín hiệu thu hồi kiểm được. |
| **Concurrency** | C2/D4. Test same draft option, same idempotency key, Confirm/Cancel lock, READ chạy song song, membership đổi giữa lượt, Gateway admission và worker muộn. Chứng minh theo từng biên; mock là một tầng, không thay test Spring + DB clone. |
| **Mismatch version** | D3. Batch D quan sát 409 ở budget nhưng chưa có args đầy đủ. Test fixture version đúng/stale và thay version giữa READ/prepare; trace đã lọc cho đúng budget/version ở mọi biên. Không quy lỗi Gemini hay Executor khi thiếu nguồn. Parity image là điều kiện riêng P0. |
| **Telemetry tham số** | D3. Theo dõi scope digest, thời gian/enum đã chuẩn hóa, presence nguồn/đích, logical round và code từ tool. Giá trị tài chính thô hoặc ID chỉ đối chiếu trong fixture cô lập được duyệt. Nếu biên redaction làm mất khả năng chấm thì ghi `ARGS_UNOBSERVED`. |
| **Độ phủ live 26 tool** | D4. Duy trì ma trận 26 tool × scope × tầng offline/mock/live, oracle positive/negative và các ca chưa chạy. Chỉ ghi live verified cho ca đủ trace/quyền/evidence, WRITE ở PENDING. Chưa đủ coverage thì chưa mở rộng rollout tương ứng. |

**Điều kiện phê duyệt trước triển khai.** Chốt P0 và fixture, danh sách recipe/cohort đầu tiên, giới hạn quan sát dữ liệu, ngưỡng UX, phương án scope và ngân sách live theo phase. Quyết định trong tài liệu là thiết kế để xem xét. V2 chỉ phục vụ Chat, giữ Web/Mobile, Redis, public API và 26 nghiệp vụ; các kênh tương lai chỉ là khả năng tái sử dụng ranh giới nội bộ.

## 12. Chi tiết biên để triển khai và review contract

| Biên | Envelope và hành vi |
|---|---|
| Spring → Python V2 | `contractVersion, buildCompatibility, catalogRevision, requestRef, conversationRef, baseRevision, message, temporalContext, currentDeadline, capabilityView, contextToken, state?, validatedDraftSelection?`. `capabilityView` chỉ chứa tên permission/tool, loại scope đã resolve hoặc quyền discovery; claim độc lập đã ký hoặc bắt buộc khớp context token khi Spring kiểm, không là danh sách ID suy ra từ prompt. Public JWT không đi qua Python. `temporalContext` giữ ngày địa phương và timezone từ Spring; deadline trao đổi là UTC instant, đo duration bằng monotonic. |
| Python → Spring nội bộ READ | Dùng tool key hiện tại cùng contract V2 đã negotiate, đối số chuẩn theo Registry, token và binding của lượt. Spring tự xác định principal từ token và xác thực scope dựa trên resource; `scopeRef` do Python gửi chỉ là hint phải kiểm. Nếu cần đóng gói metadata evidence thì gắn kèm response V2; payload danh sách/aggregate và lỗi nghiệp vụ giữ nguyên ý nghĩa. |
| Python → Spring response | `contractVersion, requestRef, baseRevision, catalogRevision, outcome, message, stateDelta?, draft?, preserveDraft?, proposals[]`. `outcome` đóng gồm `SUCCESS, PARTIAL, CLARIFICATION, OUT_OF_SCOPE, UNAVAILABLE`; lỗi auth/stale/network vẫn qua mapping hiện có. Spring kiểm revision, caps, budget và mutual exclusion trước transaction. Ghi lại trạng thái chắc chắn nếu một phần thành công, không promote unresolved slots thành context đã xác minh. |
| Python → Gemini | Đúng một lượt semantic/complex theo policy khi đủ budget, input gồm text đã được tối giản và các candidate capabilities/recipe cho đúng scope. Không chứa credential, internal URLs, scope token, raw history hoặc unrestricted tool payload. Đối với V2 planner, tool execution nằm sau validator ở server, kể cả model đề nghị node hợp lệ. |
| Data canonical | `timeSpec = { startDate, endDateExclusive, zoneId, anchorDate, mode }` cho khoảng; adapter dịch sang `fromDate/toDate` inclusive nếu tool dùng contract đó. Kỳ so sánh có hai timeSpec riêng cùng metric. Money giữ decimal string trong schema nội bộ và chỉ chuyển sang shape numeric do registry yêu cầu tại biên. `scopeRef` có loại, ID opaque nội bộ và version policy; không dùng giá trị tiền tệ hoặc raw ID làm label telemetry. |

Ví dụ walkthrough đọc nối tiếp. Lượt 1 “Tháng này tiền ăn uống nhiêu?” có operation expense, kỳ theo mốc Spring, category provenance explicit rồi resolved bằng READ có quyền. Lượt 2 “Còn kỳ trước?” có period delta explicit, category inherited có source turn, refresh permission trước READ. Canonical key khác vì kỳ hiệu lực khác. Nếu cùng lượt model yêu cầu lặp lại READ đã làm và mọi tham số khớp, trả lại evidence cùng key. Claim trả số kỳ trước rồi so sánh chỉ khi cả hai nguồn cần thiết được lấy lại theo policy của **lượt hiện tại**. (B2, D2; T06, R06)

Ví dụ walkthrough proposal có version. “Đổi tên ngân sách Sinh hoạt thành Sinh hoạt có theo dõi.” Spring resolve principal. Recipe hoặc semantic branch nhận ra `update_budget`, lookup phải có đúng budget/scope/kỳ và uniqueness. Slot `budgetId` và `version` cùng trỏ evidence row; `name` trỏ span user. Nếu hai budget hợp lệ cùng tên thì tạo clarification. Nếu version đổi khi Spring prepare, trả conflict và không tạo PENDING. Khi phù hợp, Spring phát preview và PENDING, các hành vi Confirm/Cancel dùng endpoint cũ. (C2, D3; T29–T30)
