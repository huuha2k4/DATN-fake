# FINAI Voice Phase 2 — Thiết kế kỹ thuật

**Trạng thái: chờ phê duyệt triển khai.** Phase 2 kết thúc tại transcript nguyên văn. Spring Boot xác thực phiên và cấp ticket, Python giữ WebSocket và phân đoạn audio, còn Groq STT sử dụng Gateway đã nghiệm thu ở Phase 1. Việc phát audio chỉ được mô phỏng để kiểm tra ngắt lời. Edge TTS tiếp tục tắt mặc định. Chưa có phép đo CPU, RAM, chất lượng VAD hay độ trễ Phase 2.

## Điểm nối hiện tại

| Thành phần | Bằng chứng trong source | Cách dùng ở Phase 2 |
| --- | --- | --- |
| Xác thực Spring | [JwtAuthenticationFilter.java](../backend/src/main/java/com/finance/finance/common/security/JwtAuthenticationFilter.java#L27) xác thực access JWT, so phiên bản phiên của user, kiểm tra phiên refresh còn hoạt động và đưa session ID cùng hạn access token vào request. [RefreshTokenRepository.java](../backend/src/main/java/com/finance/finance/modules/auth/repository/RefreshTokenRepository.java#L36) có truy vấn theo cả user và session ID. | Tái sử dụng filter và truy vấn phiên. Tạo endpoint cấp ticket tách khỏi controller Chat. |
| WebSocket hiện có | [SecurityConfig.java](../backend/src/main/java/com/finance/finance/common/config/SecurityConfig.java#L85) và [nginx.conf](../nginx/nginx.conf#L206) định tuyến `/ws/realtime` về Spring. [RealtimeAccess.java](../backend/src/main/java/com/finance/finance/modules/realtime/RealtimeAccess.java) kiểm tra phiên cho realtime hiện có. | Dùng tuyến `/ws/voice` riêng về FastAPI. Chat nhóm tiếp tục sử dụng Spring STOMP. |
| AI Service | [main.py](../pfm-ai-service/main.py#L46) xử lý service secret ở middleware HTTP. [Chat](../pfm-ai-service/main.py#L828) có giới hạn riêng. Cấu hình [Dockerfile](../pfm-ai-service/Dockerfile#L18) hiện chưa đặt giới hạn WebSocket cụ thể. | Gắn router Voice có xác thực WebSocket riêng. Dùng tài nguyên capture và VAD riêng trong process hiện tại. |
| STT Gateway | [voice_stt.py](../pfm-ai-service/voice_stt.py#L82) nhận WAV, nhận deadline và trả `Transcription`. [voice_admission.py](../pfm-ai-service/voice_admission.py) sở hữu quota và lease, [voice_settings.py](../pfm-ai-service/voice_settings.py) sở hữu model và prompt. | Dùng một adapter theo lifecycle của process. Chuyển WAV theo deadline của lượt, để adapter quản lý cred, quota và release. Giữ Whisper Large V3, `vi`, temperature 0 và prompt đã nghiệm thu. |
| Redis và ingress | Compose dùng Redis 7. Nginx chính chặn `/api/internal/`. [demo-local.conf](../nginx/demo-local.conf) cần chặn truy cập công khai vào các endpoint Voice nội bộ trước khi bật tuyến thử. | Cùng Redis, namespace ticket và lease riêng. Voice fail closed khi Redis unavailable. Chế độ fallback của Gateway Phase 1 tiếp tục áp dụng trong phạm vi provider của nó. |

Kết quả provider dùng lại từ [nghiệm thu Phase 1](FINAI_VOICE_PHASE_1_FINAL_ACCEPTANCE.md). Phase 2 dùng provider stub và fixture, ngân sách provider thật bằng 0.

## Kiến trúc và xác thực

```mermaid
sequenceDiagram
    participant C as Client kiểm thử
    participant S as Spring Boot
    participant P as Voice WebSocket FastAPI
    participant R as Redis
    participant G as Gateway STT Phase 1
    C->>S: POST /api/v1/finai/voice/tickets + JWT
    S->>S: Xác thực principal và phiên
    S->>P: Đăng ký digest ticket qua HTTP nội bộ
    P->>R: Lưu metadata có TTL
    S-->>C: Ticket opaque, TTL 30 giây, no-store
    C->>P: WSS /ws/voice + subprotocol và ticket
    P->>R: GETDEL ticket, giữ lease theo user
    P->>S: Kiểm lại user, session, version và hạn
    P-->>C: session.ready
    loop Mic tiếp tục mở
        C->>P: PCM16 nhị phân
        P->>P: VAD từng phiên, đóng utterance, đóng gói WAV
        P->>S: Kiểm quyền phiên trước khi gửi
        P->>G: transcribe(WAV, deadline)
        G-->>P: Transcript nguyên văn
        P->>S: Kiểm quyền ngay trước khi phát transcript
        P-->>C: turn.transcript và turn.completed nếu còn quyền
    end
```

- **Cấp ticket.** Spring tạo 32 byte ngẫu nhiên bằng CSPRNG, mã hóa base64url. Chỉ digest SHA-256 được gửi tới `POST /api/internal/v1/voice/tickets/register` trên FastAPI. Bản ghi Redis chứa version, purpose, user ID, session ID, session version và hạn JWT do Spring lấy từ phiên đã xác thực. Lưu bằng `SET NX EX`; ticket sống tối đa 30 giây và tối đa đến hạn JWT. Spring chỉ trả ticket sau khi nhận ack, response có `Cache-Control: no-store`. Hạn chế cấp ticket theo user và IP tin cậy từ ingress.
- **Tiêu thụ một lần.** Client đưa hai giá trị vào `Sec-WebSocket-Protocol`, `finai.voice.v1` và `ticket.<opaque>`. Server chỉ echo `finai.voice.v1`. Kiểm tra flag, Origin allowlist chính xác, schema và giới hạn handshake trước khi `GETDEL` digest. Một ticket chỉ thắng một lần trên nhiều instance. Ticket đã tiêu thụ được thay bằng ticket mới nếu reconnect hoặc thất bại sau bước này. Giai đoạn thử yêu cầu Origin hợp lệ từ client fixture. Chính sách native thiếu Origin sẽ được duyệt khi tích hợp client thật. Query string, access log, reverse-proxy log và tracing không chứa ticket, JWT hoặc API key. [API WebSocket của trình duyệt](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/WebSocket), [Redis GETDEL](https://redis.io/docs/latest/commands/getdel/)
- **Biên nội bộ.** Python gọi `POST /api/internal/v1/voice/session/validate` trên Spring. Hai endpoint nội bộ dùng secret Voice riêng, so sánh constant-time, đường dẫn và phương thức chính xác, request body nhỏ, deadline và network riêng. Endpoint đăng ký Python tiếp tục qua middleware service secret HTTP hiện tại với cấu hình tương ứng. Secret Voice chỉ truyền qua liên kết nội bộ được bảo vệ; ở clone giới hạn bằng network cô lập, khi phát hành cần xác minh bảo vệ đường truyền và không cho truy cập trực tiếp từ client. Chặn cả hai endpoint ở ingress kể cả demo. Spring kiểm lại user còn hoạt động và chưa bị khóa, phiên khớp user và version, access expiry và refresh session còn hiệu lực. Không cho client khai user ID, version hoặc quyền nghiệp vụ.
- **Trong phiên.** Kiểm lại khi mở, mỗi 10 giây, trước khi gửi WAV và trước khi phát transcript. Lookup lỗi, timeout hoặc revoke thì đóng socket, hủy lượt và loại bỏ kết quả đến muộn. Mỗi lần kiểm trước submit hoặc publish có deadline 750 ms. Giới hạn socket tính từ lúc mở và tối đa đến hạn JWT. Vẫn có cửa sổ giữa lần kiểm quyền và I/O. Audio đã gửi provider không thể thu hồi, transcript đã phát không thể thu hồi. Khi có bằng chứng revoke, không gửi thêm audio hoặc transcript. Phase 2 không tạo capability tài chính hoặc gọi nghiệp vụ.
- **Giới hạn phiên.** Giữ slot cục bộ bằng semaphore và một lease theo user trên toàn bộ replica bằng Redis, khóa theo user với token sở hữu ngẫu nhiên. Gia hạn và xóa bằng so sánh token nguyên tử. Heartbeat lease có TTL 45 giây, worker dừng nhận/phát ngay khi mất hoặc không gia hạn được lease. Test takeover sau crash và disconnect cũ đến muộn để bảo vệ lease mới. Thêm giới hạn kết nối và tốc độ mở tuyến Voice tại ingress. Dùng IP từ chain proxy tin cậy. Không cho kết nối thẳng vào cổng AI Service từ public.

## Giao thức WebSocket v1

Audio client luôn là PCM signed 16-bit little-endian mono 16 kHz, không bọc WAV trên dây. Client resample trước khi gửi. WAV chỉ được tạo ở server sau khi đóng lượt. Mỗi message nhị phân gồm header 12 byte little-endian `epoch:u32, seq:u32, sample_count:u16, reserved:u16`, rồi `sample_count × 2` byte PCM. Chấp nhận 1–4 frame hoàn chỉnh, nghĩa là 512, 1024, 1536 hoặc 2048 mẫu, tối đa 4108 byte. `reserved=0`. Khuyến nghị gửi 1 frame hoặc tối đa 2 frame để tránh chờ thêm 96 ms do gom 4 frame. Giới hạn data frame bằng kích thước application và giới hạn message vận chuyển 8 KiB. Giới hạn JSON 2 KiB theo chiều client. Tắt nén WebSocket cho tuyến audio và giới hạn inbound queue. Chọn backend Uvicorn hỗ trợ các cờ tương ứng, xác nhận version bằng build/test trước khi bật. [Uvicorn WebSocket settings](https://uvicorn.dev/settings/#implementation)

| Chiều | Loại | Dữ liệu và hành vi |
| --- | --- | --- |
| Server → client | `session.ready`, `session.state` | Version 1, epoch hiện tại, định dạng audio, giới hạn và trạng thái tổng hợp. Client bắt đầu gửi audio sau ready. |
| Server → client → server | `session.ping`, `session.pong` | JSON với nonce. Ping mỗi 15 giây, đóng khi quá 35 giây từ phản hồi hợp lệ cuối. Ping hoặc silence không gia hạn idle nói. |
| Client → server | Audio binary | `seq` bắt đầu 0 cho một epoch, tăng mỗi message. Epoch cũ bị bỏ. Seq sai, epoch tương lai, header sai hoặc sai kích thước là lỗi giao thức, không bù bằng silence. |
| Server → client | `turn.started`, `turn.state`, `turn.ended` | `turn_id`, `generation`, và state hoặc `reason` như `silence` hay `max_duration`. `turn_id` tăng trong một connection. |
| Server → client | `turn.transcript`, `turn.completed` | Transcript giữ nguyên code point, khoảng trắng, đơn vị tiền và tên riêng. Một transcript hoàn chỉnh/lượt, không gửi partial. Khi transcript quá giới hạn output đã định thì trả lỗi an toàn thay vì cắt văn bản. |
| Client → server | `turn.cancel` | Chỉ áp dụng cho `turn_id` và `generation` đang mở. Hủy công việc và bỏ kết quả cũ. Khi reset capture, server ACK với epoch mới, client bỏ batch PCM cũ và bắt đầu seq 0. |
| Server → client | `play.stop`, `turn.interrupted` | Chỉ thị cho client dừng playback ngay và xóa queue gắn với cặp turn/generation cũ. `play.stopped` là ack tùy chọn phục vụ đo, luồng thu mới tiếp tục. |
| Server → client | `turn.dropped`, `turn.error` | Chỉ gửi mã an toàn như `busy`, `stt_timeout` hoặc `stt_unavailable`, không đưa raw provider error. Transport có thể đóng với 1008 do policy, 1009 do quá cỡ, 1013 do quá tải. Trước upgrade mọi lỗi auth được trả chung. |

Dùng một writer cho mỗi kết nối với hàng đợi hữu hạn. Ưu tiên sự kiện điều khiển, bỏ output gắn với generation đã hủy ngay trước khi gửi. Giới hạn thời gian chờ ghi, đóng client chậm thay vì tích hàng đợi. Khi ingress queue VAD bão hòa, đọc chậm theo backpressure của transport trong hạn ngắn, sau đó đóng hoặc reset theo lỗi protocol đã công bố. Không âm thầm bỏ frame nằm giữa câu. Hai lượt bình thường liên tiếp giữ cùng epoch để không mất đầu câu sau. Reconnect mở phiên mới, không replay buffer hoặc transcript.

## Silero VAD và pipeline

Đề xuất **Silero v6.2.2**, commit `60b7ffa243625ebdc1070275a29f18c87843786a`, artifact `silero_vad.onnx` 2.327.524 byte, SHA-256 `1a153a22f4509e292a94e67d6f9b85e8deb25b4988682b7e174c65279d8788e3`. Pin `onnxruntime==1.23.2` CPU và khóa hash artifact dependency theo kiến trúc deploy khi tích hợp. Kiểm hash khi build và trước khi load, thêm license và provenance vào manifest. Đóng model trong image, không tải tại runtime. Dùng một `InferenceSession` mỗi process khi Voice WS bật. Lỗi load, sai hash hoặc sai I/O signature làm Voice không ready và từ chối ticket/socket, giữ Chat/OCR hoạt động. Xác minh CPU provider, Python 3.10 và nền tảng image thực tế trong clone. Không cài PyTorch hoặc gói Silero kéo Torch. [Artifact Silero](https://raw.githubusercontent.com/snakers4/silero-vad/60b7ffa243625ebdc1070275a29f18c87843786a/src/silero_vad/data/silero_vad.onnx), [Wrapper ONNX Silero](https://github.com/snakers4/silero-vad/blob/60b7ffa243625ebdc1070275a29f18c87843786a/src/silero_vad/utils_vad.py), [ONNX Runtime 1.23.2](https://pypi.org/project/onnxruntime/1.23.2/)

- **Mỗi frame 512 mẫu, 1024 byte, 32 ms.** Đổi PCM16 sang float32 bằng chia 32768. Nối 64 mẫu context trước với 512 mẫu mới thành `[1,576]`. Cấp `state float32 [2,1,128]` và `sr int64` scalar bằng 16000. Giữ state mới và 64 mẫu cuối theo phiên. Cài mới hoặc reset sau discontinuity, hủy capture và disconnect. Sau endpoint bình thường giữ recurrent state cho luồng audio liên tục và xóa PCM đã gửi khỏi vùng có thể đưa vào lượt kế tiếp.
- **CPU.** Khởi đầu intra-op và inter-op bằng 1. Hàng đợi riêng trước executor với concurrency 1, chỉ một inference đang chạy trên mỗi phiên. Dùng worker định mức và fairness theo kết nối, giới hạn số job chờ trước khi submit. Khi framework hủy await, kernel ONNX có thể còn chạy hết frame. Bỏ kết quả theo generation và giữ slot đến khi kernel hoàn tất. Không chia sẻ mảng recurrent/context giữa các phiên.
- **Khởi phát và kết câu.** Giữ 10 frame trước frame ứng viên đầu tiên, tương đương 320 ms, cộng vùng xác nhận onset riêng. Bắt đầu với 7 frame liên tiếp xác suất ≥ 0,50, tương đương 224 ms. Khi đã nói, kết câu sau 22 frame liên tiếp dưới 0,35, tương đương 704 ms. Ngưỡng và frame đếm sẽ được hiệu chỉnh theo fixture. Khoảng dừng ngắn giữ cùng lượt. Im lặng và burst ngắn không tạo STT. Đo false dispatch của tiếng ồn dài trước khi khóa ngưỡng, vì VAD xác suất vẫn có thể báo nhầm.
- **Đóng lượt.** Chốt buffer ở silence hoặc hard limit, tạo WAV PCM16 mono với metadata đúng 16 kHz và kiểm lại giới hạn Phase 1 tính cả header. Tối đa 937 frame đầy đủ tương đương 29.984 giây, 959.488 byte PCM, 959.532 byte với WAV header chuẩn 44 byte. Ở hard limit gửi phần hợp lệ đã xác nhận tiếng nói, khai báo lý do và chờ yên lặng trước khi arm câu tiếp theo để tránh spam từ một âm liên tục. Không gửi WAV rỗng hoặc chỉ có pre-roll.
- **Backpressure.** Tách capture khỏi STT. Mỗi socket có một STT đang xử lý, một utterance chờ FIFO và một vùng capture đang thu. Khi vượt dung lượng hoặc lượt đã hết deadline thì bỏ lượt mới nhất có thông báo rõ. Deadline tính từ lúc đóng lượt và bị chặn bởi hạn socket, bao gồm thời gian chờ STT và kiểm lại quyền. Một dispatch theo lượt, không thêm retry vào lớp WebSocket. Để Gateway Phase 1 quyết định retry hoặc quota theo cấu hình của adapter. Khi cancel trước dispatch có thể release reservation theo chính sách hiện hành; sau dispatch giữ debit theo kết quả bảo thủ của Gateway.
- **Bộ nhớ và telemetry.** PCM chỉ tồn tại trong RAM. Với 4 phiên, bốn bản PCM tương đương mỗi phiên (capture, pending, thông tin active và bản sao WAV tối đa) chiếm khoảng 14,7 MiB phần payload. Đây là phép tính kích thước buffer, chưa gồm multipart, vận chuyển, Python, ORT hay model. Tránh giữ bản sao dư và đo peak RSS. Chỉ log mã lỗi, state, count, dropped, duration, queue/VAD/authorization/STT latency đã tổng hợp. Không log PCM, WAV, transcript, ticket, JWT, provider key hay định danh người dùng. Tắt body recording ở route liên quan.

## State machine và ngắt lời

```mermaid
stateDiagram-v2
    [*] --> LISTENING: ticket hợp lệ
    LISTENING --> RECORDING: onset hợp lệ
    RECORDING --> TRANSCRIBING: đóng lượt, xếp hàng STT
    TRANSCRIBING --> LISTENING: transcript hoàn tất hoặc STT lỗi
    TRANSCRIBING --> PROCESSING: harness mô phỏng sau transcript
    PROCESSING --> SPEAKING: playback giả lập
    SPEAKING --> LISTENING: phát xong
    SPEAKING --> INTERRUPTED: VAD xác nhận onset mới
    INTERRUPTED --> RECORDING: giữ onset và pre-roll mới
    RECORDING --> LISTENING: hủy capture
    TRANSCRIBING --> LISTENING: hủy lượt
    LISTENING --> CLOSED: kết thúc kết nối
    CLOSED --> [*]
```

Sơ đồ mô tả vòng đời của một lượt. Capture có thể tiếp tục quan sát audio khi lượt cũ còn `TRANSCRIBING`. Client dùng `turn.state` để theo dõi từng lượt. Khi cần trạng thái tổng hợp, `CLOSED` và sự kiện `INTERRUPTED` được ưu tiên trước `RECORDING`, rồi `SPEAKING`, `PROCESSING`, `TRANSCRIBING`, `LISTENING`. Mọi trạng thái đều có thể đi tới `CLOSED` khi mất kết nối, hết hạn hoặc mất quyền.

Khi `SPEAKING` và onset được xác nhận, tăng generation, ưu tiên `play.stop`, hủy task phát giả lập và loại chunk cũ trong queue. Giữ đủ pre-roll và onset của câu ngắt lời đang thu. Nếu phiên vẫn thu liên tục qua barge-in, giữ epoch và sequence của luồng mic, chỉ xóa output playback cũ bằng generation. Với cancel cần reset capture, cấp epoch mới và bỏ toàn bộ audio đến muộn thuộc epoch cũ. Kiểm generation ở cả producer và writer, client cũng lọc playback trước khi phát. Giải phóng lease khi socket đóng, sử dụng cleanup có deadline và TTL dự phòng. Phase 2 đo ngắt lời bằng TTS giả lập. Độ trễ playback, AEC, tiếng loa kích nhầm VAD và khả năng dùng microphone trên Web/Mobile cần kiểm chứng khi có client thật.

## File dự kiến và cấu hình

| File hoặc module | Thay đổi sau khi được duyệt |
| --- | --- |
| `pfm-ai-service/main.py` và `voice_ws.py` mới | Đăng ký router, lifecycle và mức readiness Voice. Module WS giữ giao thức, auth handshake, reader/writer và điều phối lượt. |
| `pfm-ai-service/voice_vad.py`, `voice_session_auth.py` mới | Inference và segmenter. Quản lý ticket, lease, gọi kiểm tra phiên Spring và namespace/cleanup. |
| `pfm-ai-service/voice_settings.py`, `requirements-voice.txt`, `Dockerfile`, `models/silero-v6.2.2.*` | Validate cấu hình Voice WS riêng, artifact/hash/license và dependency pin. Dùng cùng Python image/service. VAD optional khi triển khai image có Voice WS. |
| `backend/src/main/java/com/finance/finance/modules/voice/` mới và `common/config/SecurityConfig.java` | Endpoint cấp ticket và validate session, client đăng ký ticket nội bộ. Matcher nội bộ giới hạn theo method/path và verifier bắt buộc. Tái sử dụng principal và truy vấn refresh token hiện có. |
| `.env.example`, compose override local, `nginx/demo-local.conf` | Tài liệu cấu hình, chuyển env cần thiết cho hai service, tuyến WSS test có rate/connection limit và block internal. Xác minh network chung tới upstream AI trong clone. |
| `tests/finai-voice/`, Python tests Voice và Spring tests Voice | Fixture audio, client WS, STT/TTS stub, Redis/PostgreSQL clone, test auth, lifecycle và regression. |

API cấp ticket mới là `POST /api/v1/finai/voice/tickets`. API chat, tool catalog, Confirm/Cancel, mã Edge TTS, OCR và giao diện Web/Mobile nằm ngoài danh sách chỉnh sửa. Các biến dưới đây là mặc định thử nghiệm. Đơn vị, khoảng hợp lệ và quan hệ giữa giới hạn được validate khi khởi động Voice.

| Biến | Giá trị đề xuất |
| --- | --- |
| `FINAI_VOICE_ENABLED`, `FINAI_STT_ENABLED`, `FINAI_TTS_ENABLED` | Dùng flag hiện có. WS yêu cầu Voice và STT cùng bật. TTS vẫn tắt mặc định và mock qua injection trong test. |
| `FINAI_VOICE_WS_ENABLED` | `false` ở cả Spring và Python. |
| `FINAI_VOICE_WS_ALLOWED_ORIGINS`, `FINAI_VOICE_INTERNAL_SECRET`, `FINAI_VOICE_SPRING_INTERNAL_URL` | Allowlist mặc định rỗng, secret Voice độc lập tối thiểu 32 byte ngẫu nhiên và Spring base URL nội bộ. Giữ URL Spring→Python hiện có. |
| `FINAI_VOICE_TICKET_TTL_S`, `FINAI_VOICE_WS_MAX_AGE_S`, `FINAI_VOICE_WS_IDLE_S` | 30, 600, 90 giây, rút ngắn theo JWT. Idle dựa trên lời nói hợp lệ và tiến độ lượt đang xử lý. |
| `FINAI_VOICE_WS_PING_S`, `FINAI_VOICE_WS_HEARTBEAT_TIMEOUT_S`, `FINAI_VOICE_WS_LEASE_TTL_S` | 15, 35, 45 giây. Ingress timeout dài hơn heartbeat. |
| `FINAI_VOICE_AUTH_RECHECK_S`, `FINAI_VOICE_AUTH_TIMEOUT_MS` | 10 giây, 750 ms. |
| `FINAI_VOICE_WS_MAX_SESSIONS`, `FINAI_VOICE_VAD_WORKERS`, `FINAI_VOICE_WS_STT_DEADLINE_MS` | 4 socket/process, 1 worker VAD, 15.000 ms mỗi lượt. Tối đa 1 socket/user toàn replica ở v1. |
| `FINAI_VOICE_VAD_PREROLL_MS`, `FINAI_VOICE_VAD_START_MS`, `FINAI_VOICE_VAD_END_MS` | 320, 224, 704. Quy đổi rõ theo frame 32 ms. |
| `FINAI_VOICE_VAD_START_THRESHOLD`, `FINAI_VOICE_VAD_END_THRESHOLD` | 0,50 và 0,35. Đòi onset threshold lớn hơn end threshold. |

Giữ profile Redis hiện có cho transport nội bộ, phân tách key `finai:voice:ws:v1:ticket:*` và `finai:voice:ws:v1:lease:*` khỏi quota Phase 1. Dùng một timeout ngắn riêng cho Redis và HTTP Voice, giới hạn message/queue cụ thể ở tầng transport. Các giới hạn audio lấy mức nhỏ hơn giữa profile Phase 1 và trần giao thức. Chỉ công bố ready khi routing, health và smoke test qua ingress đều đạt.

## Kế hoạch kiểm thử và tiêu chí chấp nhận

| Tầng | Kiểm thử | Điều kiện nghiệm thu |
| --- | --- | --- |
| VAD unit, ONNX thật offline | Sequence xác suất giả lập cho onset/endpoint, ranh giới số frame và caps. Fixture WAV synthetic và tiếng Việt có đồng ý sử dụng, prepend âm đầu nhẹ, pause ngắn, hai câu, silence, burst và noise traffic/quạt ở nhiều SNR. Cố định fixture/hash và điểm đánh dấu onset/endpoint của câu. | Pause ngắn hơn ngưỡng không tách. Không mất 320 ms pre-roll khả dụng. Bộ silence/noise đã định không gọi stub STT. Báo số split/merge, onset delay, false dispatch và các mức SNR thất bại riêng. |
| WS + provider stub | Client gửi PCM theo nhịp thời gian thực, chèn jitter, gửi sai epoch/seq, frame/JSON quá cỡ, capture vượt 30 giây, hai câu khi lượt trước chậm, backlog đầy, writer chậm, disconnect khi thu và khi STT đang chờ. Kiểm transcript chứa khoảng trắng và số tiền nguyên văn. | Một câu đủ điều kiện tạo đúng một WAV và một dispatch. Không gửi WAV rỗng. Âm cũ không tái xuất hiện, hủy và lỗi giải phóng buffer/lease/task. Các cap hữu hạn được kiểm bằng số đếm. Đo riêng thời gian VAD end → enqueue → submit → transcript. |
| Barge-in giả lập | Playback sentinel, onset mới, output chunk cũ đến muộn, cancel nhiều lần và disconnect khi phát. | `play.stop` ưu tiên, writer loại chunk cũ, pre-roll mới còn nguyên. Ghi số đo onset → stop, chưa công bố kết quả playback/AEC thật. |
| Spring + Redis + Nginx clone | Ticket expiry, replay đồng thời trên hai replica, JWT thiếu/sai, revoke, user khóa, version thay đổi, Origin sai, Redis lỗi, ticket bị lấy lại sau disconnect, giới hạn user/process. Kiểm session hết hạn trong STT, simulate auth trả chậm và lease takeover. | Tối đa một kết nối dùng ticket. Quyền mất trước submit/publish thì chặn tương ứng. Kết quả đến muộn bị loại. API nội bộ từ ingress bị chặn, không lộ dữ liệu trong log và trace. |
| Tải và hồi quy | 1, 2, 4 phiên/process, thử thêm kết nối vượt cap và hai replica. Chạy cold load và warm ít nhất 5 phút, đo CPU theo mức cgroup, peak RSS, VAD p50/p95 và queue, event loop lag, proxy deadline và pooled HTTP. Chạy Chat V2, Gateway Gemini và OCR với Voice off/on/đang tải. | P95 frame inference + chờ VAD <32 ms tại max phiên được chọn, buffer/queue không tăng theo thời gian. Ghi throughput, số frame/lượt bỏ, RAM và cold/warm. Chạy số mẫu đủ để so P95 Chat, lấy mục tiêu ban đầu P95 tăng tối đa 10% so đối chứng cùng tải, kèm RSS trong budget VPS sau khi xác nhận giới hạn triển khai. Nếu vượt, hạ cap hoặc giữ WS tắt, đo lại trước khi đề nghị phát hành. |
| Parity và rollback | So image ID, SHA-256 model, phiên bản ORT, Spring artifact và cấu hình đã lọc. So clone có flags on/off và artifact trước Phase 2. | Cùng artifact không cần bind mount che mismatch, route Voice được khóa khi tắt, Chat/Gemini/OCR giữ hành vi. Dọn đúng container, network, volume và image clone theo danh sách lúc tạo. |

Regression giữ [test_voice_phase1.py](../tests/finai-voice/test_voice_phase1.py), [test_voice_chat_isolation.py](../tests/finai-voice/test_voice_chat_isolation.py), [test_finai_connection.py](../pfm-ai-service/test_finai_connection.py), [test_ai_gateway.py](../pfm-ai-service/test_ai_gateway.py), Spring Chat/STOMP và OCR hiện có. Chặn outbound provider trong clone nghiệm thu để số attempt thật bằng 0. Khi dùng stub STT qua adapter, dùng cùng reservation/release path và kiểm cả trường hợp hủy trước hoặc sau dispatch.

## Rollback và điều kiện trước khi mở

Đóng ingress Voice và tắt `FINAI_VOICE_WS_ENABLED` ở cả Spring và Python. Ngừng cấp/consume ticket, drain ngắn rồi đóng các socket còn lại, hủy task và để TTL dọn ticket/lease cũ. Xác minh Chat text, Gemini Gateway, chat nhóm và OCR. Có thể đổi về cặp artifact trước Phase 2 vì thiết kế không có migration và namespace Voice WS có TTL. Redis hỏng thì khóa Voice WS tại chỗ, không bật fallback cấp ticket hoặc tạo thêm quota. Khôi phục sau khi chạy lại smoke auth, parity và hồi quy trên clone.

Gate để xem xét mở tuyến Voice gồm kiểm checksum và pin build, auth/replay và revoke, phục hồi backend khi hết lease, tài nguyên và tải hỗn hợp, ngưỡng VAD đủ tốt theo fixture, cùng kế hoạch giám sát và rollback. Mức độ nhận tiếng Việt thực tế, AEC, trải nghiệm frontend và STT qua WebSocket với provider live cần đợt nghiệm thu riêng được phê duyệt. Phase 2 không có transcript→Agent, money normalization, Voice UI hoặc WRITE qua giọng nói.
