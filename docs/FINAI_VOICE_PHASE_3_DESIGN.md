# FinAI Voice Phase 3 — Tích hợp FinAI Chat V2

**Thiết kế chờ phê duyệt.** Phase 3 đưa transcript đã chuẩn hóa vào pipeline Chat V2 dùng chung. Spring tiếp tục quản lý danh tính, hội thoại, quyền công bố và proposal. Python giữ luồng thu âm, STT, thứ tự lượt, chuẩn hóa và phát output. Edge TTS giữ adapter hiện có và tắt mặc định.

Phase 2 đóng ở mức **CONDITIONAL PASS cho phát triển có kiểm soát**. Đã đặt `FINAI_VOICE_WS_MAX_SESSIONS=2` trong `.env` phát triển. Giá trị áp dụng khi khởi động instance có nạp file này. Các source/default khác và instance đang chạy giữ nguyên. Nghiệm thu 4 phiên, tải trộn và điều kiện VPS chuyển sang Phase 5, căn cứ vào P95 Chat 30,33 → 38,45 ms trong phép đo 75 giây. [Báo cáo Phase 2](FINAI_VOICE_PHASE_2_REPORT.md)

## Source hiện tại và điểm tích hợp

| Hiện có | Dùng lại trong Phase 3 |
| --- | --- |
| [FinAiController.java](../backend/src/main/java/com/finance/finance/modules/finai/controller/FinAiController.java#L52) nhận Chat, claim idempotency, trả replay. [FinAiChatRequest.java](../backend/src/main/java/com/finance/finance/modules/finai/dto/FinAiChatRequest.java) nhận conversation ID, message, draft ID và option ID. | Giữ contract công khai. Tách phần gọi Chat/replay dùng chung để HTTP Chat và entry point Voice đều dùng cùng đường kiểm tra, chỉ bổ sung metadata nội bộ cho Voice. |
| [FinAiChatService.java](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L59) tải 20 message, lọc history/draft, chụp revision, tạo temporal context và capability, gọi Agent, khóa conversation và ghi turn, proposal cùng idempotency trong một transaction. Hiện service lấy session ID và hạn JWT từ servlet attributes. | Truyền identity tin cậy tường minh vào lớp dùng chung. Chat text lấy identity từ JWT filter như hiện nay. Voice lấy identity từ ticket phía server, Spring kiểm lại session, user và quyền truy cập. Giữ thứ tự kiểm bằng chứng và lưu. |
| [main.py](../pfm-ai-service/main.py#L841) là entry point Agent nội bộ có hạn xử lý và slot. [action_agent.py](../pfm-ai-service/action_agent.py#L2231) dùng Intent, Context, Fast Path, Bounded Planning, Gemini Gateway, cache theo lượt và logic WRITE. [finai_publication.py](../pfm-ai-service/finai_publication.py) mang bằng chứng và phân phần công bố. | Gọi lại đúng endpoint Agent từ Spring. Chuẩn hóa trước khi chạy Agent. Giữ Gemini Gateway, tool schema, Executor, evidence và renderer trên cùng đường nghiệp vụ. Không thêm Agent Voice hoặc catalog riêng. |
| [action_dialog.py](../pfm-ai-service/action_dialog.py#L20) hiểu số dạng chữ số và hậu tố. Phần chọn ví lấy ứng viên qua READ như `get_accounts`, bỏ ví trẻ khi đang chọn ví nguồn cá nhân. [FinAiFinalAuthorization.java](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java#L33) kiểm receipt và entitlement. | Tái sử dụng grammar/đối chiếu hiện có cho phần đã xác định chắc chắn. Thêm chốt riêng cho dữ liệu STT mơ hồ để parser hoặc Gemini không tự điền đơn vị hay ID. |
| [voice_ws.py](../pfm-ai-service/voice_ws.py#L520) có FIFO STT, generation, hủy lượt và writer ưu tiên. [voice_tts.py](../pfm-ai-service/voice_tts.py#L129) đã có streaming và deadline. | Đưa kết quả STT sang hàng xử lý Chat theo thứ tự. Tách phase playback khỏi việc lưu và công bố text. |

## Luồng xử lý đề xuất

```mermaid
sequenceDiagram
    participant C as Client Voice
    participant V as Voice Gateway
    participant S as Spring Chat V2
    participant A as Python Agent
    participant D as PostgreSQL
    participant T as TTS
    C->>V: PCM vào phiên ticket đã xác thực
    V->>V: VAD, WAV và STT qua Gateway Phase 1
    V-->>C: turn.transcript nguyên văn, hiển thị tạm
    V->>S: Submit voiceTurnId, raw transcript và phiên
    S->>D: Kiểm conversation và claim idempotency
    S->>A: Endpoint Chat hiện tại, kèm VoiceInputV1 nội bộ
    A->>A: Chuẩn hóa đủ căn cứ rồi chạy Chat V2
    A->>S: Typed Response, evidence, receipt, draft/proposal
    S->>D: Chốt quyền, khóa revision và commit một lần
    S-->>V: Kết quả Chat đã lưu
    V->>S: Đọc lại kết quả theo quyền hiện tại trước khi phát
    V-->>C: turn.chat_result, kèm preview nếu có
    opt TTS được bật và lượt còn hiệu lực
        V->>T: Tổng hợp từ text đã công bố
        T-->>C: Audio gắn turn_id và generation
    end
```

- Client chọn conversation rõ trước lượt đầu hoặc yêu cầu hội thoại mới. Spring xác minh ownership, dùng timezone backend và chốt binding từ phiên Voice. Chỉ tạo conversation mới khi turn đầu được lưu. Nếu đang chờ conversation ID mới, các turn sau chờ kết quả lượt trước trong queue hữu hạn. Nếu lượt đầu bị hủy và không lưu, turn sau chỉ tạo conversation mới nếu client đã chọn chế độ tạo mới. Việc đổi conversation có ACK riêng và chỉ thực hiện khi pipeline không còn turn đợi, hoặc sau khi hủy và xong đối soát turn cũ.
- Mỗi câu đủ điều kiện là một lượt gồm một user message và một assistant message khi commit. `turn.transcript` chỉ là nội dung preview, không tự lưu hay gửi lại qua API Chat từ client. Persist raw transcript vào user message cho history. Metadata nội bộ bằng cột JSON hiện có có thể lưu nguồn Voice, mã turn và các slot đã xác nhận theo schema version. Không lưu WAV, prompt provider hoặc các bản sao transcript ngoài Chat. Đọc lịch sử theo chính sách retention/quyền Chat hiện tại.
- Capture, STT và TTS có thể chồng thời gian. Mỗi conversation Voice chỉ có một lượt Chat nghiệp vụ đang chạy, với một lượt đợi trong giới hạn hiện có. Lượt kế tiếp chỉ lấy history và revision sau khi biết trạng thái commit/hủy của lượt trước. Khi backlog đầy, báo rõ `busy`, không ghi trùng hoặc gửi ngầm. Không giữ khóa DB trong lúc gọi Agent. Nếu Chat text đã lưu vào cùng conversation trong lúc Voice đang xử lý, dùng kiểm tra revision sẵn có để phát hiện stale. Đối soát hoặc tải lại history trước khi người dùng thử lại. Không tự retry proposal trên revision mới. Ngắt playback không ngăn người dùng bắt đầu câu tiếp theo.
- Kết quả chính thức dùng API hội thoại hiện có của Spring và cùng history cho Web/Mobile. Dùng `voiceTurnId` để gắn transcript preview với kết quả và tham chiếu các message được Spring lưu. ID persisted nếu cần chỉ thêm vào wrapper Voice nội bộ, không đổi DTO Chat công khai. Không dùng text từ lịch sử AI để suy ra số liệu hiện tại.

## Voice Normalization

Chuẩn hóa tất định trước `run_action_chat`. Mỗi chỉnh sửa chỉ áp dụng cho span nhận diện chắc trong ngữ cảnh, giữ dấu tiếng Việt ở raw transcript và câu xuất. Dùng so khớp casefold/NFC cho từ vựng, tạo khóa phụ bỏ dấu cho tra cứu nhưng chỉ dùng khi khớp duy nhất và vẫn giữ nhãn thật. Dùng decimal/integer và grammar có đơn vị, cách một giá trị số được phân loại thành tiền, ngày, tỷ lệ, số lượng hoặc tên. Bản ghi khi chuẩn hóa phải bảo toàn thứ tự, phạm vi phủ định, đơn vị, tiền tệ và quan hệ giữa giá trị với slot.

| Transcript ví dụ | Xử lý có thể kiểm chứng |
| --- | --- |
| “Ghi ăn phở ba lăm nghìn từ ví Tiền mặt”, “góp một củ hai vào quỹ du lịch” | Sau khi xác định span tiền tệ, chuẩn thành 35.000 VND và 1.200.000 VND. Giữ cụm hành động, ví, mục tiêu và chủ thể. “Hai củ rưỡi” có thể là 2.500.000 VND trong ngữ cảnh tiền. |
| “Mua xăng năm lít”, “ghi phí 500 đồng”, “thêm 35 tiền phở” | Giữ năm lít là thể tích, 500 đồng là 500. Với “35” thiếu đơn vị ở slot Voice WRITE, hỏi đúng số tiền/đơn vị. Không tự nhân 1.000. “Năm lít” chỉ chuyển sang 500.000 VND khi có bằng chứng cụm đó trực tiếp biểu đạt tiền trong ngữ cảnh đã kiểm thử. |
| “Ví MB”, “ví mờ bê”, “ví tiền mặt” | Bản chuẩn có thể đề xuất nhãn cần tra, không phát sinh ID hay quyền. Chỉ chọn khi khớp duy nhất qua READ hiện có. Nếu có nhiều nhãn gần giống, dùng draft và protected choices để hỏi. Nếu READ bị từ chối/timeout thì trả tình trạng thiếu dữ liệu. |
| “Không ghi 50 nghìn. À nhầm, chỉ hỏi hôm qua chi bao nhiêu”, “đừng tạo”, “khoan, hủy bản nháp” | Giữ nguyên phủ định và đính chính. READ và hủy draft dùng semantics Chat V2. Ngắt lượt đang phát dùng control WS. Hủy proposal PENDING cần hành động đúng action ID qua đường Cancel hiện có. |
| “Đồng ý”, “xác nhận đi” khi đang có proposal | Có thể hướng dẫn dùng hành động xác nhận riêng. Không gọi Confirm, không chuyển một lời đồng ý thành lệnh ghi mới. |

Có hai mức đưa dữ liệu vào Chat V2. Span đã xác định chắc cung cấp `canonicalText` hoặc slot hint có provenance rõ cho chính Intent/Context đang dùng. Span thiếu đơn vị, sửa lời mâu thuẫn hoặc khớp nhiều giữ trạng thái `UNRESOLVED`. Với WRITE, chỉ dùng draft/clarification của Chat V2 khi slot nghiệp vụ thực sự bị thiếu. Không để parser số, fallback hay Gemini tự xóa trạng thái mơ hồ. Nếu câu READ độc lập đủ căn cứ, vẫn xử lý phần READ dù có số xuất hiện ngoài nghĩa vụ dữ liệu. Khi đổi ý trong cùng câu, chỉ ghi nhận giá trị mới nếu xác định rõ giá trị thay thế và slot đích. Trường hợp còn mơ hồ hỏi một câu tập trung.

Tra tên ví/danh mục/nhóm ở pipeline được cấp capability với `get_accounts`, `get_groups`, section của `get_group_finances` và các READ hiện có theo nghiệp vụ. Normalizer không gọi DB, không lấy danh sách ví xuyên lượt và không tạo thêm một lượt READ riêng chỉ để viết đẹp transcript. Dùng cache canonical trong cùng turn nếu bước đối chiếu trùng bước nghiệp vụ. Từ viết tắt và tên riêng chỉ là dữ liệu, không đưa vào system prompt dưới dạng chỉ dẫn. Normalizer chạy CPU cục bộ với giới hạn kích thước span và thời gian, số lượt Gemini thêm mặc định bằng 0.

## Hợp đồng dữ liệu và biên tin cậy

| Hợp đồng | Trường và quy tắc |
| --- | --- |
| Python Voice → Spring `VoiceChatTurnV1` | `version`, UUID `voiceTurnId`, `conversationId?`, `rawTranscript` giới hạn tương thích Chat 4.000 ký tự, identity reference server-side gồm user/session/version/hạn, và deadline. Không đính JWT thô vào URL. Endpoint nội bộ riêng, dùng Voice service auth hiện có, chặn ở ingress, xác thực sender, session sống và conversation ownership. Role, owner, scope và capability do Spring xác định. |
| Spring → Python Agent `VoiceInputV1` | `source=VOICE`, `version`, `voiceTurnId` và deadline được Spring cấp cùng payload Chat hiện có. Metadata normalizer nằm trong process Python. Nếu cần chuyển typed slots cho renderer/Agent, dùng schema nội bộ gồm loại slot, span raw, canonical value dạng chuỗi, đơn vị, trạng thái và provenance. Trường sai hoặc không được hỗ trợ fail closed theo error contract hiện hành. Không cấp slot quyền hoặc đưa service token vào model. |
| Spring → Voice Gateway | Wrapper chứa `voiceTurnId`, `conversationId`, trạng thái commit và public `FinAiChatResponse` hiện có. Sau commit, dùng authorization/replay hiện tại để xác minh kết quả còn được hiển thị. Không trả receipt, context token, provider error hoặc ID tài nguyên chưa được phép cho client. |
| WebSocket output | Giữ `turn.transcript` nguyên văn. Thêm `turn.chat_result` cho nội dung đã lưu, gồm `turn_id`, `generation`, `voiceTurnId` và public DTO. Trạng thái an toàn như `turn.chat_conflict`, `turn.interrupted`, `turn.chat_error` và `play.unavailable`. Audio gắn cùng turn và generation, giới hạn chunk/queue. Giữ `turn.cancel` và `play.stop` Phase 2. |

Tái sử dụng kiểm permission READ/WRITE tại Spring Tool Executor và kiểm cuối ở Spring publication. Voice có thể đề xuất cả 14 WRITE theo capability và contract hiện tại. Chỉ Spring có thể tạo proposal PENDING sau khi Agent trả đúng tool và tham số. API Confirm/Cancel giữ nguyên và Voice turn không có quyền gọi chúng. Transcript, tên ví, draft và tool result đều là dữ liệu không tin cậy. Output trước khi phát qua WS tiếp tục phải đạt typed response, evidence và quyền theo từng phần. Quyền đổi sau lần kiểm cuối vẫn có cửa sổ giữa DB và I/O. Audio hoặc văn bản đã phát không thể thu hồi.

## Deadline, idempotency và race với ngắt lời

- **Định danh và replay.** Gateway sinh UUID `voiceTurnId` duy nhất cho một utterance ngay khi đóng buffer. Spring dùng miền khóa nội bộ dành riêng cho Voice, ràng buộc user, session và request hash gồm conversation binding và raw transcript. Dữ liệu khóa canonical giữ ổn định nếu HTTP response thất lạc. Cùng khóa, payload khác bị từ chối. Không tạo khóa mới để thử lại kết quả đang mơ hồ. Khi reconnect, client lấy history hoặc trạng thái theo quyền, không phát lại audio hay truyền lại transcript thành turn mới. Replay chỉ đọc lại kết quả đã commit qua cơ chế Spring hiện tại.
- **Chốt hủy và commit ở Spring.** Tận dụng hàng idempotency và `findLockedByIdempotencyKeyAndUserId`; bổ sung phương thức Voice chuyên biệt dùng cùng transaction với message/proposal. Giữ thứ tự khóa conversation rồi idempotency ở đường commit. Đường hủy chỉ khóa idempotency, tránh vòng khóa với conversation. Nếu hủy đến trước claim, tạo tombstone idempotency cùng identity/turn. Nếu hủy thắng trước commit, chặn ghi message và PENDING. Có thể biểu diễn hủy bằng `FAILED` với mã nội bộ cố định, terminal trong miền Voice. Vì `check()` hiện cho retry `FAILED`, Voice cần chốt riêng, không gọi nhánh đó để tái mở lượt đã hủy. Khóa duy nhất xử lý race insert và kết quả cuối phải được kiểm tra lại dưới khóa sau conflict. Không lưu capability hay credential trong tombstone. Kiểm tối đa thời gian chờ lock và transaction rollback. Kết quả commit thắng race có thể vẫn tồn tại trong history, không tự rollback giao dịch, proposal hoặc Confirm. [IdempotencyService.java](../backend/src/main/java/com/finance/finance/common/service/IdempotencyService.java#L44), [PostgreSQL row-level locks](https://www.postgresql.org/docs/16/explicit-locking.html#LOCKING-ROWS)
- **Hủy output ngay, hủy công việc theo khả năng.** Gateway đánh dấu lượt cũ stale và tăng generation trước khi gửi yêu cầu hủy. Writer loại bỏ text/audio/chunk chưa phát của lượt đó, phát `play.stop` ưu tiên. Trước khi enqueue và trước mỗi send, kiểm cặp turn/generation, quyền phiên và lease. Barge-in giữ buffer và pre-roll của câu mới. Nếu hủy/commit còn chưa xác định do network, queue lượt tiếp theo chờ đối soát đến deadline, sau đó báo trạng thái an toàn và yêu cầu đồng bộ history để tránh hiểu sai “cái đó”. Khi client mất kết nối, yêu cầu hủy best effort, Spring vẫn chặn commit quá deadline.
- **Hạn xử lý xuyên tầng.** Giữ trần STT Phase 2. Cấp ngân sách Chat Voice ban đầu 30 giây tính từ lúc có transcript, bao gồm queue admission, normalization, Spring và Agent. Spring dùng thời gian còn lại nhỏ nhất giữa deadline, phiên/capability, cấu hình Agent và giới hạn HTTP của từng tầng, trừ khoảng dự trữ kiểm quyền và commit. Không gửi monotonic timestamp của process này sang process khác. Mỗi hop tạo deadline monotonic cục bộ từ hạn UTC đã kiểm skew và số ms còn lại. Phiên hết hạn thì dừng; timeout thật được trả riêng với overload hoặc lỗi quyền. Mục tiêu 30 giây là cấu hình khởi điểm cần đo. Khi thu hồi/timeout, backend kiểm lại ở transaction, ngay trước khi commit và trước publication.
- **Cancellation resource.** Spring truyền turn key nội bộ đã xác thực tới Python Agent. Với Voice, Gateway có thể đặt dấu hủy TTL trong namespace Redis Phase 2 theo key này, kể cả khi WS và Agent ở hai replica. Task Voice ở Python theo dõi dấu hủy và kích hoạt cùng cancellation token hiện có. Theo dõi có deadline, không áp dụng cho Chat text. Redis marker giúp ngừng công việc sớm, còn transaction/idempotency ở Spring quyết định commit. Sau khi có tín hiệu hủy, các chốt trong Agent Loop, Bounded Planning và Tool Executor dừng lập thêm kế hoạch hoặc gọi tool. Hủy await HTTP không bảo đảm Gemini hoặc thread `to_thread` dừng ngay. Slot chỉ release khi task thực sự kết thúc. Không chạy lại model chỉ vì bên gửi không nhận được response. Kiểm tra tải gọi vòng Python WS → Spring → Python Agent cùng process, async HTTP không chiếm slot Chat khi chờ. Giới hạn số dispatch Voice và dành dung lượng cho Chat text. [Python asyncio thread execution](https://docs.python.org/3.10/library/asyncio-task.html#asyncio.to_thread)

## Text trước TTS

Persist và authorize text trước. Gateway gửi thành công `turn.chat_result` rồi mới cho playback tùy chọn, tách deadline Chat và TTS. Nếu TTS timeout, provider lỗi, breaker mở hoặc bị hủy, báo `play.unavailable` khi còn đúng lượt. Message, proposal preview và history đã lưu vẫn đọc qua Chat. Không đưa action ID, danh sách lựa chọn nội bộ hoặc raw tool output vào văn bản đọc. Khi đọc tóm tắt proposal, câu đọc lấy từ nội dung đã được Spring cho công bố, không thay thao tác Confirm. TTS flag tiếp tục tắt mặc định. Phase 3 kiểm bằng playback stub, phần timing AEC, playback thiết bị và reconnect audio được kiểm ở phase tương ứng.

## File dự kiến

| File hoặc module | Sửa sau phê duyệt |
| --- | --- |
| `pfm-ai-service/voice_ws.py` và module `voice_chat.py` mới | Điều phối STT → Chat, conversation binding theo lượt, `voiceTurnId`, publication, cancellation và playback tùy chọn. |
| `pfm-ai-service/voice_normalization.py` mới, `main.py`, `action_agent.py`, `action_dialog.py` | Schema VoiceInput nội bộ và grammar số tiếng Việt, guard trên slot thiếu. Kiểm thử sử dụng cùng entry point Chat. Chỉ chỉnh các điểm nối cho Voice, giữ Intent/Context/Recipe/Planner, renderer, tool catalog và Executor. |
| `backend/.../modules/voice/` | Controller nội bộ gọi Chat, status/replay và cancel turn, kết hợp verifier ticket/session đã có. `common/config/SecurityConfig.java` chỉ thêm matcher tối thiểu, ingress chặn đường nội bộ. |
| `FinAiController.java`, `FinAiChatService.java`, `FinAiAgentClient.java`, `IdempotencyService.java` và repository nếu cần | Tách chỗ nhận identity và gọi nghiệp vụ chung, truyền metadata/deadline Voice, định danh idempotency Voice, terminal cancel an toàn. Không đổi dữ liệu Confirm/Cancel hoặc schema DB. |
| `docker-compose.voice.local.yml`, `.env.example`, `tests/finai-voice/` và Spring tests | Thêm flag Voice→Chat tắt mặc định, timeout và wiring nội bộ khi cần, clone harness/provider stub. Giữ 2 phiên/process trong môi trường dev khi nghiệm thu. |

## Kiểm thử, triển khai và rollback

1. **Normalization offline.** Oracle tiếng Việt cho số lẻ, slang, viết tắt, không dấu, đồng/ngoại tệ, ngày, tỷ lệ, số lượng, tên ví và cả trường hợp cần hỏi đơn vị. So raw và canonical span. Có test phủ định, tự đính chính, câu hỏi xã giao và tài chính đọc hợp lệ để đo hỏi lại hoặc từ chối nhầm. Ghi số lượt Gemini do normalization, kỳ vọng 0.
2. **Chat V2 qua clone với provider stub.** Cặp câu text và PCM synthetic cùng ý định, cùng dữ liệu và revision. Chấm nhóm READ đại diện theo oracle PostgreSQL, chat follow-up, chuyển scope, đính chính và chọn ví duy nhất/trùng/không quyền. Kiểm catalog 26 tool và proposal PENDING cho 14 WRITE bằng fixture. Verify không thay số dư trước Confirm, không cung cấp endpoint Confirm cho Voice, câu nói đồng ý không chạy tài chính. Không thực thi Confirm trong nghiệm thu Phase 3.
3. **Nhất quán và authorization.** Hai utterance liên tiếp, Chat text xen giữa, hết TTL draft, mất ACK sau commit, replay trùng hoặc hash khác, cancel trước claim, trong Agent, khi chờ row lock, sau commit và trước playback. Kiểm SQL đếm message, proposal, revision và trạng thái idempotency. Kiểm token hết hạn, session revoke, membership/ownership và child relation trước save hoặc publish. Chỉ phần còn entitlement hợp lệ được đọc lại từ history. Kết quả stale không xuất hiện trên WS sau khi gateway nhận tác vụ hủy.
4. **Resource và TTS.** App đang STT hoặc chạy Agent rồi disconnect. Đo từ VAD end, STT, normalization, queue, Chat, lưu/authorize đến text và byte đầu stub. Kiểm thử load 1 hoặc 2 phiên cùng Chat text; giữ trần 4 phiên trong checklist Phase 5. Kiểm playback stub chậm, chunk đến muộn và lỗi TTS sau text. Báo số retry, queue drops, CPU/RAM và provider attempts. Không gọi Groq, Edge hoặc Gemini thật trong đợt thiết kế hay kiểm thử đã nêu trừ khi có ngân sách được duyệt sau.
5. **Rollback.** `FINAI_VOICE_CHAT_ENABLED=false` dừng nhận Voice→Chat ở cả Python và Spring, vẫn cho phép Phase 2 transcript-only nếu cờ WS/STT hiện có bật. Dừng playback, dọn lượt in-flight và giữ nguyên records đã commit theo history/receipt. Nếu rollback artifact, kiểm trước việc đọc metadata Voice bằng bản cũ, giữ terminal idempotency khỏi API text, sau đó test Chat V2, chat nhóm, OCR và Gateway. Không cần migration. Parity xác minh image, Python, model hash và Spring JAR, chạy ở Docker clone, dọn tài nguyên thử theo project.

Phase 3 có thể triển khai theo ba lát cắt test được độc lập. Chuẩn hóa và nhập transcript vào Chat READ trước. Tiếp theo thêm lưu/cancel/replay/WRITE proposal qua cùng pipeline. Sau cùng nối playback stub và hồi quy tải. Chuyển lát cắt khi các bất biến của lát trước đã được chứng minh. Voice UI hoàn chỉnh, provider live, bật TTS mặc định, deploy và nghiệm thu tải 4 phiên nằm ngoài phạm vi thiết kế này.
