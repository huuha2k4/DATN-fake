# FinAI Voice 1 – Thiết kế tầng provider và AI Gateway

Ngày 16/12/2026. **Chờ phê duyệt trước khi triển khai.** Đợt này chỉ đọc source và đối chiếu tài liệu. Các giá trị cấu hình, ngưỡng kiểm thử và ngân sách dưới đây là đề xuất, chưa phải số đo hoặc hạn mức đã xác nhận của tài khoản.

## Phạm vi đã chốt

STT dùng Groq `whisper-large-v3`, `language=vi`, `temperature=0`. Prompt là file [FINAI_VOICE_STT_PROMPT.txt](FINAI_VOICE_STT_PROMPT.txt), 218 token theo lần kiểm thử trước, SHA-256 `4a14cfdebaee922e25d78f90489e28adfcf94ad8dbb2bffe6b4283d33bfe6a20`. Đọc UTF-8 và giữ nguyên byte nội dung khi điền trường multipart `prompt`. TTS dùng Edge TTS tiếng Việt qua `edge-tts`, giọng `vi-VN-HoaiMyNeural` và `vi-VN-NamMinhNeural`. Gemini và toàn bộ luồng FinAI Chat V2 tiếp tục theo kiến trúc hiện tại.

Phase 1 bàn giao interface Python cho hai provider và harness nghiệm thu nội bộ. WebSocket Voice, VAD, UI, chuẩn hóa số tiền, giao tiếp Spring ↔ Voice và điều phối hội thoại thuộc giai đoạn sau. Không thêm route public hoặc parser HTTP upload cho Voice ở phase này.

## Gateway hiện tại

| Thành phần | Source và hành vi quan sát được | Áp dụng cho Voice 1 |
|---|---|---|
| Credential pool | `Credential` có alias, quota group và secret ẩn trong repr. `_pool` nhận JSON group → alias → secret, từ chối alias và secret trùng, hỗ trợ Gemini legacy key. `gateway()` dùng factory cache có khóa khi khởi tạo để tránh nhiều bộ đếm local. [Pool](../pfm-ai-service/ai_gateway.py#L522) | Dùng lại kiểu credential và quy tắc định danh. Factory Groq có cấu hình riêng, yêu cầu quota khai báo đầy đủ và không chia thêm group khi quyền sở hữu chưa xác minh. |
| Quota và vòng quyết định | `_reserve` đặt chỗ cho một model quota trong một giao dịch, xét RPM/TPM, RPD, concurrency, cooldown và policy. RPD theo ngày Pacific. Chọn key qua áp lực group, tải key, lịch sử lỗi, độ trễ và lần dùng gần nhất. `_release` giải phóng inflight, điều chỉnh token ước tính theo usage. [Reserve](../pfm-ai-service/ai_gateway.py#L250) · [Release](../pfm-ai-service/ai_gateway.py#L341) | Tái sử dụng nguyên tắc lọc, xếp hạng và lease nguyên tử. Thêm profile cho audio-second và cửa sổ riêng. Giữ nguyên cách lấy ngày Pacific và đối soát token của Gemini. |
| Redis và local | `StateStore.update` dùng WATCH, MULTI và Redis TIME, giữ state JSON với TTL 48 giờ. Khi không cấu hình Redis, factory tạo local store theo process. Khi đã cấu hình Redis mà Redis lỗi, Gateway báo `store` và chặn admission. Local store không tự thay thế Redis đang lỗi. [StateStore](../pfm-ai-service/ai_gateway.py#L164) | Dùng lại giao dịch, fake clock và TTL. Voice có client pool, namespace và lock riêng. STT/TTS live có quota chia sẻ yêu cầu Redis. Local store dùng trong test đơn tiến trình với provider giả lập. |
| Admission và deadline | `_acquire` giới hạn số waiter per process, poll với jitter và ngân sách chờ. Khi đã reserve mà deadline hết trước send, `_cancel` trả lại bộ đếm. `generate` chỉ điều phối một lần send tại một thời điểm cho mỗi request. [Admission](../pfm-ai-service/ai_gateway.py#L406) · [Dispatch](../pfm-ai-service/ai_gateway.py#L443) | Tách primitive thử reserve và release cho adapter async. Không đưa sleep đồng bộ của Gemini lên event loop. Đặt trần waiter, deadline và concurrency riêng cho STT/TTS. |
| Cooldown, breaker, retry | 429 của Gemini khóa group có backoff và jitter, 401/403 khóa key ngắn, timeout/network tăng failure counter và giới hạn probe khi phục hồi. `generate` điều phối tối đa số attempts đã cấu hình. Adapter Gemini dùng `max_retries=1` theo SDK hiện tại. [Phân loại](../pfm-ai-service/ai_gateway.py#L110) · [Gemini adapter](../pfm-ai-service/gemini_models.py) | Dùng cùng mô hình state. Tách phân loại Groq/Edge khỏi phân tích ngoại lệ Google. Làm rõ `open → half-open → closed` cho Voice. Chỉ retry khi biết kết nối chưa gửi upload. |
| Telemetry và quản trị | `gateway_ops` phát sự kiện allowlist qua ContextVar và Redis Stream, nhưng queue/writer là biến dùng chung. `gateway_admin` gọi factory Gemini và chỉ hiểu dimension RPM/TPM/RPD/concurrency. Spring nhận bộ tổng hợp riêng từ `operation_observation`. [Ops](../pfm-ai-service/gateway_ops.py) · [Admin](../pfm-ai-service/gateway_admin.py) · [Observation](../pfm-ai-service/operation_observation.py) | Dùng lại schema sự kiện cố định và cơ chế queue có giới hạn. Voice có buffer và worker riêng, giữ nguyên Stream, schema admin và header của FinAI. |
| Biên tài nguyên hiện tại | `main.py` bảo vệ `/api/` bằng secret nội bộ. Chat dùng `finai_chat_slots` và chạy worker qua `asyncio.to_thread`. Slot Chat giữ đến khi worker kết thúc dù request timeout. OCR cũng dùng cùng module Gateway và copy hai file Gateway/Ops vào image riêng. [FastAPI](../pfm-ai-service/main.py#L47) · [Chat](../pfm-ai-service/main.py#L828) · [OCR](../ai/ocr-service/Dockerfile#L35) | Voice chạy trong Python AI Service hiện tại. Các import dependency Voice đặt trong module riêng để OCR không phải cài Edge hoặc bị hỏng import. Không dùng semaphore hay executor mặc định của Chat cho Voice. |

## Kiến trúc đề xuất

Một codebase AI Gateway với ba profile điều phối. Gemini giữ nguyên facade, state key và semantics. Groq dùng profile quota audio. Edge dùng profile tổng hợp giọng nói không có credential. Hai profile mới nằm trong Python AI Service hiện tại, chia sẻ Redis vật lý với các namespace tách biệt. `ai_gateway.py` bổ sung primitive dùng lại và profile mới theo đường gọi riêng, không dựng service Gateway thứ hai.

```mermaid
flowchart LR
    A[Caller nội bộ tương lai] --> S[Groq STT adapter]
    A --> T[Edge TTS adapter]
    F[FinAI Chat V2 và OCR] --> G[Gemini adapter hiện tại]
    S --> SV[Gateway profile STT]
    T --> TV[Gateway profile TTS]
    G --> GV[Gateway profile Gemini]
    GV --> R[(Redis hiện tại)]
    SV --> R
    TV --> R
    S --> W[Groq Whisper Large V3]
    T --> E[Edge TTS stream]
    G --> M[Gemini]
```

| File dự kiến | Trách nhiệm |
|---|---|
| `pfm-ai-service/ai_gateway.py` | Primitive lease, quota theo dimension và breaker cho Voice. Có đầu vào quota group, lượng dự kiến, deadline và trạng thái dispatch. Giữ các chữ ký và hành vi đang được Gemini/OCR sử dụng. |
| `pfm-ai-service/voice_settings.py` | Đọc cấu hình lazy, kiểm trùng key, mapping group, pattern voice/prosody, giới hạn. Khởi tạo lỗi được cô lập vào capability Voice tương ứng. |
| `pfm-ai-service/voice_stt.py` | Kiểm định dạng/duration, dựng multipart, gọi Groq bằng HTTP client async, xử lý metadata duration và rate limit, trả transcript nguyên văn cho caller. |
| `pfm-ai-service/voice_tts.py` | Interface async generator, Edge adapter, giới hạn stream, timeout, cancellation và đóng kết nối. |
| `pfm-ai-service/gateway_ops.py` hoặc lớp bọc Voice nhỏ | Bổ sung sink Voice hữu hạn theo pattern hiện có. Dùng buffer riêng, không đẩy vào biến queue toàn cục của Gemini. |
| `pfm-ai-service/requirements.txt`, `.env.example`, Compose local/demo liên quan | Phase triển khai mới pin `edge-tts` và khai báo `httpx` trực tiếp nếu cần. Compose đưa biến Voice vào đúng service AI. Không dùng config anchor chung Gemini/OCR để truyền Groq key. |
| `tests/finai-voice/` | Test quota theo Redis clock, mock HTTP/Edge stream, redaction, cancellation, cô lập workload và rollback. |

Console Gemini hiện tại giữ nguyên. Không đưa Voice vào control-plane UI hoặc dùng cơ chế probe Gemini để gọi provider Voice trong phase này.

## Cấu hình môi trường đề xuất

Mặc định các tính năng tắt. Hai cờ provider phục vụ kiểm tra khả năng adapter trên clone. Cờ tổng `FINAI_VOICE_ENABLED` là điểm chặn sử dụng Voice về sau. Khi bật cờ tổng, chỉ capability có cả cờ provider và cấu hình hợp lệ mới được sử dụng. Harness test import trực tiếp adapter và tiêm cấu hình test. Phase 1 chưa thêm public route.

| Biến | Giá trị đề xuất |
|---|---|
| `FINAI_VOICE_ENABLED`, `FINAI_STT_ENABLED`, `FINAI_TTS_ENABLED` | `false` cho từng biến. Tắt tính năng ngăn admission mới, request đang chạy được hủy hoặc hoàn tất trong deadline của nó. |
| `GROQ_API_KEY_1` … `GROQ_API_KEY_5` | Trống trong `.env.example`. Chỉ server load. Không chuyển vào Spring, frontend, OCR hoặc dashboard. |
| `GROQ_STT_KEY_GROUPS` | JSON ánh xạ alias → group, ví dụ `{"key_1":"org_a","key_2":"org_a","key_3":"org_a","key_4":"org_a","key_5":"org_a"}`. Alias `key_N` tham chiếu biến tương ứng. Dùng alias ổn định khi thay key. Một group là lựa chọn bảo thủ khi chưa xác minh chính xác phạm vi quota. |
| `GROQ_STT_QUOTAS` | JSON group → `{rpm,rpd,ash,asd,concurrency}`. Không mặc định giá trị công khai của Free/Developer là quota của tài khoản. Kiểm đủ số nguyên dương theo Limits của tổ chức và model trước khi cho live admission. Ví dụ schema chỉ để mô tả, file mẫu để trống. |
| `FINAI_STT_MODEL`, `FINAI_STT_LANGUAGE`, `FINAI_STT_TEMPERATURE` | `whisper-large-v3`, `vi`, `0`. Startup của capability từ chối giá trị lệch phạm vi này ở Phase 1. |
| `FINAI_STT_PROMPT_FILE` | `/run/finai/voice/stt-prompt.txt` trong Compose, mount read-only từ file đã chốt. Harness local nhận đường dẫn thực tế. Kiểm kích thước, UTF-8 và SHA-256 khi khởi tạo capability. |
| `FINAI_STT_MAX_AUDIO_BYTES`, `FINAI_STT_MAX_AUDIO_SECONDS` | `1048576`, `30`. Đề xuất hợp đồng nội bộ WAV PCM16 mono 16 kHz. Kiểm duration và byte thực tế. Phase 1 không transcode hoặc nhận URL. |
| `FINAI_STT_MAX_CONCURRENT`, `FINAI_STT_MAX_WAITERS`, `FINAI_STT_QUEUE_TIMEOUT_MS` | `2`, `2`, `350`. Concurrency tổng theo namespace STT trên Redis và trần tương ứng mỗi process. |
| `FINAI_STT_CONNECT_TIMEOUT_MS`, `FINAI_STT_ATTEMPT_TIMEOUT_MS`, `FINAI_STT_DEADLINE_MS`, `FINAI_STT_MAX_ATTEMPTS` | `3000`, `12000`, `15000`, `1`. Cho phép tối đa 2 khi bật chính sách retry an toàn đã test. Client transport không retry tự động. |
| `FINAI_STT_BREAKER_FAILURES`, `FINAI_STT_BREAKER_COOLDOWN_SECONDS` | `3`, `30`. Chỉ lỗi transient được tính vào breaker. Auth, quota và cấu hình có state riêng. |
| `FINAI_TTS_PROVIDER`, `FINAI_TTS_VOICE_ALLOWLIST`, `FINAI_TTS_DEFAULT_VOICE` | `edge`, hai giọng đã chốt phân cách bằng dấu phẩy, mặc định `vi-VN-HoaiMyNeural`. |
| `FINAI_TTS_DEFAULT_RATE_PCT`, `FINAI_TTS_DEFAULT_VOLUME_PCT`, `FINAI_TTS_DEFAULT_PITCH_HZ` | `0`, `0`, `0`. Giới hạn override đề xuất lần lượt trong `[-30,30]`, `[-40,20]`, `[-30,30]`. Adapter chuyển giá trị đã kiểm thành chuỗi đơn vị Edge. |
| `FINAI_TTS_MAX_TEXT_CHARS`, `FINAI_TTS_MAX_AUDIO_BYTES` | `600`, `1048576`. Chặn văn bản rỗng hoặc quá dài. Cắt stream khi vượt ngân sách byte, trả lỗi thay vì báo thành công với đoạn âm thanh dở. |
| `FINAI_TTS_MAX_CONCURRENT`, `FINAI_TTS_MAX_WAITERS`, `FINAI_TTS_QUEUE_TIMEOUT_MS`, `FINAI_TTS_LOCAL_RPM` | `2`, `2`, `350`, `12`. RPM là trần vận hành nội bộ tổng trên Redis; không phải quota Edge công bố. |
| `FINAI_TTS_CONNECT_TIMEOUT_MS`, `FINAI_TTS_FIRST_AUDIO_TIMEOUT_MS`, `FINAI_TTS_IDLE_TIMEOUT_MS`, `FINAI_TTS_DEADLINE_MS`, `FINAI_TTS_MAX_ATTEMPTS` | `3000`, `6000`, `4000`, `15000`, `1`. Không retry sau khi đã phát byte đầu. Thời gian kết nối, first byte và idle phải tuân deadline còn lại. |
| `FINAI_TTS_BREAKER_FAILURES`, `FINAI_TTS_BREAKER_COOLDOWN_SECONDS` | `3`, `30`. Dùng breaker của Edge riêng với Groq và Gemini. |
| `FINAI_STT_REDIS_NAMESPACE`, `FINAI_TTS_REDIS_NAMESPACE`, `FINAI_VOICE_STATE_WORKERS`, `FINAI_VOICE_TELEMETRY_ENABLED` | `finora:voice:stt:v1`, `finora:voice:tts:v1`, `2` worker cho mỗi profile, `true` với metadata tối thiểu. Từ chối namespace trùng nhau hoặc trùng Gemini. Dùng địa chỉ/cổng/mật khẩu Redis sẵn có `AI_GATEWAY_REDIS_HOST/PORT/PASSWORD` qua client pool riêng. |

Compose phát triển đang bind `pfm-ai-service` vào `/app`, vì vậy prompt được mount ở đường dẫn riêng thay vì dựa vào file nằm ngoài build context. Khi làm clone, dùng snapshot/artifact có hash và mount prompt read-only. Mục `expose: 8000` giữ nguyên. Không sửa public proxy. Không cập nhật Compose production ở Phase 1. [Compose local](../docker-compose.yml#L81) · [Dockerfile](../pfm-ai-service/Dockerfile) · [Proxy FinAI](../nginx/nginx.conf#L182)

## STT – Thuật toán quota, retry và dispatch

Groq công bố giới hạn theo tổ chức, gồm RPM, RPD, audio seconds mỗi giờ (ASH) và mỗi ngày (ASD). Mapping group theo miền thực sự chia sẻ quota, tối thiểu coi các key cùng tổ chức chung group. Key tạo ở project khác nhau không tự chứng minh quota độc lập. Chỉ tách group khi có bằng chứng từ Groq Console. Header request limit trong tài liệu là **RPD**, header token là **TPM**. Không diễn giải lại thành RPM, ASH hoặc ASD. Giá trị audio tối thiểu tính phí là 10 giây, tài liệu tính phí không xác nhận cách tính đúng quota audio của tổ chức cụ thể. [Rate limits](https://console.groq.com/docs/rate-limits) · [Speech to Text](https://console.groq.com/docs/speech-to-text)

1. Sau kiểm tra flag và giới hạn tài nguyên, parse WAV PCM bằng stdlib, xác thực cấu trúc, mẫu và số byte data khớp, từ chối thiếu audio hoặc vượt thời lượng. Duration tính từ frame thực với đơn vị mili giây nguyên và làm tròn lên. Không dùng duration khai báo của client hoặc kích thước file nén để đặt chỗ. Audit hiện không cần giữ audio. Giới hạn byte được kiểm tại biên tương lai trước khi đọc toàn bộ payload.
2. Cấp lease nguyên tử theo Redis TIME. Cùng group dùng một state cho model đã chốt, gồm bốn cửa sổ trượt bảo thủ 60 giây, 24 giờ, 1 giờ và 24 giờ. Dùng bucket giây cho RPM và bucket phút có chặn biên bảo thủ cho cửa sổ dài. Cộng các bucket chạm cửa sổ để tránh thiếu đếm. Debit một request và `max(duration thực làm tròn lên, 10 giây)` cho mỗi attempt đã dispatch. Đây là **đặt chỗ nội bộ bảo thủ**, không coi là billing hay đo quota upstream. Không tự áp ngày Pacific hoặc ấn định thời điểm reset phía Groq. Hiệu chỉnh cửa sổ sau khi có bằng chứng tài khoản.
3. Loại group/credential hết quota, cooldown, circuit hoặc concurrency. Chọn group còn sức chứa theo áp lực hạn mức cao nhất và inflight. Trong group ưu tiên key ít inflight, ít lỗi, gần như luân phiên khi ngang bằng. Khoản đặt chỗ dùng chung group dù đổi alias. Group độc lập đã xác minh có thể nhận yêu cầu mới, nhưng mặc định một yêu cầu bị 429 sẽ dừng, không xoay key để tiếp tục. Một lease có một send tại một thời điểm.
4. Giữ reservation và trạng thái `reserved → dispatch_started → released`. Nếu timeout hoặc cancel chắc chắn trước khi gửi, hoàn đúng từng bucket của lease và theo ID một lần. Sau khi đã gửi hoặc chưa chắc upstream nhận chưa, giữ chi phí đặt chỗ. Mọi exit giải phóng inflight sau khi transport kết thúc. Lease có TTL và thu hồi sau deadline cộng biên dọn dẹp. Lỗi Redis admission ngăn send. Nếu lỗi ghi release/observation sau dispatch thì không gửi lại và để lease hết hạn. Sau mất dữ liệu Redis, hạn mức nội bộ có thể không còn đầy đủ, vì vậy không tự khởi tạo lại trạng thái như chưa có traffic. Giữ cờ STT tắt cho tới khi đối chiếu trạng thái/quota hoặc hết cửa sổ bảo thủ liên quan.
5. Gọi multipart HTTPS vào một endpoint Groq cố định bằng `httpx.AsyncClient` dùng lại kết nối với pool riêng. Tắt redirect và retry transport. Gửi file WAV, model, language, temperature, prompt nguyên văn và `response_format=verbose_json`. Trả transcript nguyên văn cùng metadata duration nếu có; không chuẩn hóa tên, số tiền hoặc tạo nghiệp vụ. So duration upstream với duration cục bộ và chỉ sử dụng số upstream lớn hơn nếu đúng kiểu và trong phạm vi hợp lệ để tăng reservation khi cần. Không giảm reservation theo usage chưa có bằng chứng. [Groq API](https://console.groq.com/docs/api-reference)
6. Đọc các header đã biết dưới dạng metadata số/ngày-giờ hữu hạn. `retry-after` trên 429 giữ cooldown toàn group. Dùng limit/remaining/reset RPD nếu response STT thật xác nhận ngữ nghĩa, được phép siết ngưỡng cấu hình. Không nâng ngưỡng vì response đến muộn, tăng quota tự động hoặc đoán audio từ header token. Dấu thời gian lưu theo chiều siết chặt hơn trong cùng cửa sổ. Bỏ qua giá trị thiếu, không hợp lệ hoặc không biết đơn vị. Quota đối với client ngoài Gateway vẫn do Groq bảo vệ.

| Trường hợp STT | Quyết định |
|---|---|
| 401 | Đánh dấu alias không hợp lệ và yêu cầu thay/kiểm key. Dừng request hiện tại mặc định. Những request sau có thể dùng key đang hợp lệ, cùng quota group. |
| 403 | Dừng request, phân biệt policy model/tổ chức và chặn mạng theo tín hiệu an toàn đã nhận diện. Không xoay key, không giả mạo client. Bài lab đã quan sát Cloudflare 1010 với client cũ và kết nối thành công bằng HTTPX. |
| 429 | Khóa group theo Retry-After/reset đáng tin hoặc backoff có jitter. Không retry trên key khác của group. Đưa tín hiệu quá tải sạch cho caller. |
| Timeout/read error hoặc lỗi mạng sau send | Hủy transport, giữ debit và trả mã timeout/network. Không phát lại cùng audio vì provider có thể đã nhận. |
| Connect error chắc chắn chưa send | Hoàn reservation nếu chưa dispatch. Có thể đặt lease mới tuần tự trong deadline khi bật max attempts 2. Nếu không chứng minh được chưa gửi, xử lý như kết quả không chắc chắn. |
| 5xx/provider hoặc response sai schema | Không trả transcript giả. Dừng theo mặc định, ghi lỗi transient riêng và cập nhật breaker. 400/413 là lỗi yêu cầu, không tính vào breaker. |

Breaker khác cooldown quota. Lỗi transient liên tiếp có thể mở mạch ở miền provider/group phù hợp. Sau cooldown chỉ một probe có lease được chạy trên miền đó, theo Redis nguyên tử. Một lỗi chưa đủ bằng chứng để khóa tất cả group. Request đang chạy từ trước không được đóng breaker mới mở qua response đến muộn. Không dùng alias mới để né breaker của cả tổ chức.

## TTS – Stream và huỷ

1. Interface `synthesize(text, voice, rate, volume, pitch, deadline)` trả iterator async các chunk MP3 cùng metadata kỹ thuật. Kiểm allowlist, prosody và độ dài trước admission, encode thành tham số `edge_tts.Communicate`. Voice phase sau chỉ đưa văn bản đã qua kiểm tra quyền và đủ điều kiện gửi tới provider.
2. Cấp lease tách riêng theo profile Edge, số stream process, toàn cụm, RPM nội bộ và breaker. Adapter chỉ nhả chunk audio; bỏ qua metadata từ hoặc câu. Tiêu thụ iterator theo backpressure, buffer có giới hạn và không thu toàn bộ audio vào RAM. Xử lý đếm byte, first-audio timeout, idle timeout và deadline tổng ngay cả khi upstream cứ gửi metadata.
3. Dùng timeout async tương thích Python 3.10, lấy thời gian còn lại nhỏ nhất ở từng bước mở kết nối và `anext()`. Theo dõi từ lúc request vào đến byte đầu, tách thêm queue time và thời gian từ provider dispatch đến byte audio đầu. Đo tổng thời gian tạo/stream và mã hoàn tất, thất bại hoặc hủy. Khi caller hủy hoặc consumer ngừng đọc thì cancel tác vụ, gọi `aclose()` và giải phóng lease sau khi stream đóng. Nếu đã có audio rồi stream đứt, trả trạng thái thất bại một phần, không nối một lượt synth lại vào stream cũ.
4. Pin phiên bản `edge-tts` có hành vi timeout/retry phù hợp sau smoke trên clone. Nếu phiên bản đã chọn có tùy chọn retry, đặt 0 và kiểm số lần kết nối thực tế. Nếu còn reconnect nội bộ của thư viện, bao trong deadline và xác nhận hành vi trước khi nghiệm thu. Hai giọng được chốt từ brief, khả dụng thực tế cần một smoke cho mỗi giọng. Thư viện dùng dịch vụ online của Edge, không có key trong adapter. Không dựa vào SLA hoặc quota không giới hạn. [edge-tts](https://github.com/rany2/edge-tts) · [Stream implementation](https://github.com/rany2/edge-tts/blob/master/src/edge_tts/communicate.py)

## Cô lập và tác động đến Chat V2

- STT và TTS có semaphore, hàng đợi ngắn, timeout, breaker, HTTP/AIO connector và quota Redis theo namespace riêng. Dùng executor riêng có trần ở từng profile cho phần Redis đồng bộ. Hàng đợi executor cũng bị chặn trước khi submit, vì `max_workers` chỉ giới hạn worker. Khi cancel giữa lúc đặt chỗ, đợi kết quả reservation trong ngân sách cleanup để hoàn lease chưa gửi. Không đưa audio decode nặng, sleep đồng bộ hoặc phép tính dài vào event loop.
- Redis, CPU, RAM, egress và event loop vẫn là tài nguyên chung. Namespace chỉ ngăn nhiễu bộ đếm. Giới hạn tổng số slot/byte/waiter, reuse socket, TTL và bộ đếm bucket hữu hạn. Đo Redis timeouts, CPU, RSS và loop lag khi chạy tải hỗn hợp. Hạ concurrency hoặc giữ cờ Voice tắt nếu Chat chạm ngưỡng hồi quy. Không sửa Chat để bù hiệu năng Voice.
- Telemetry allowlist gồm provider, alias nội bộ, group, mã lỗi, số attempts, queue/provider/total latency, audio duration/byte count, thời gian tới audio đầu và chuyển trạng thái breaker. Dùng correlation ID do server tạo. Không log audio, transcript, văn bản TTS, prompt, headers auth, raw response/exception hoặc query chứa thông tin người dùng. Không đưa metrics Voice vào header `X-Finora-Ai-Metrics` hay buffer Gemini. Log drop có giới hạn, lỗi telemetry không làm dispatch lần hai.
- Các module Voice được khởi tạo lazy. Không mở kết nối Groq/Edge khi flag tắt. Lỗi provision key, Redis hay Edge chỉ làm capability Voice tương ứng unavailable. Giữ API JSON Chat, luồng quyền READ/WRITE, receipt, evidence, draft và proposal/Confirm. Phase sau cần check ở biên Spring trước khi gửi nội dung tài chính cho TTS. Egress, lưu giữ dữ liệu bên thứ ba và chấp thuận dữ liệu thực là điều kiện release, chưa được xác minh ở đợt thiết kế. [Groq Your Data](https://console.groq.com/docs/your-data)

## Kế hoạch kiểm thử, nghiệm thu và rollback

| Lớp | Ca và tiêu chí |
|---|---|
| Unit quota | Fake clock ở ranh giới phút/giờ/ngày. Cùng group 5 key chia sẻ cả 4 quota; hai group đã xác minh cách ly. Test alias trùng, thiếu quota, duration giả, số dư quota chính xác, lease cancel trước send, không hoàn sau dispatch, TTL, response đến muộn và một half-open probe. |
| Mock provider | Assert model, language, temperature, prompt khớp byte. Verify cùng audio không bị gửi song song. Test 401, 403, 429, 5xx, DNS/connect/read timeout, response thiếu field, header retry/reset sai đơn vị. TTS stream đủ chunk, đóng socket khi cancel, first byte/idle/deadline timeout, partial stream không retry và bộ đếm tài nguyên về đúng mức. |
| Tích hợp clone | Dùng Redis/PostgreSQL clone khi cần test Chat, bật flags riêng và chạy stub. Test 2 process cùng chạm ASH/ASD, Redis outage fail closed, state recovery, ảnh hưởng queue, deadline và max bytes. Đối chiếu namespace và quét canary cho log/telemetry. Python/OCR build import chạy khi môi trường OCR không có edge-tts. |
| Chat / hiệu năng | Chạy bộ hồi quy Gateway, FinAI Python/Spring liên quan và các tập Fast Path/Bounded Planning. So baseline cùng artifact, fixture và tài nguyên với Voice tắt/bật dưới tải hỗn hợp. Mục tiêu đề xuất trước đo là không tăng timeout/429 Chat, không sai READ/WRITE và P95 Chat không tăng quá 10% với tập đo đủ mẫu. Nếu thiếu mẫu, ghi rõ và bổ sung chạy trước khi mở Voice rộng. Theo dõi queue, semaphore, loop lag, RSS, CPU, Redis latency và watchdog. |
| Smoke thật sau phê duyệt | Dùng fixture synthetic và khóa đã được cấu hình. Đề xuất 5 lượt STT để kiểm từng key, dùng cùng file ngắn trên 10 giây. Tổng tối đa 5 dispatch, không retry tự động. Kiểm header STT, model thật, transcript trả về và bằng chứng quota group ở Console. TTS tối đa 2 lượt, mỗi giọng một câu, đo first-audio/total và verify MP3. Không dùng smoke này để suy ra chất lượng số tiền hay SLA. Chưa dùng credential hoặc gọi provider trong đợt thiết kế. |
| Rollback | Tắt `FINAI_VOICE_ENABLED` và cờ STT/TTS, chặn admission, drain/cancel trong deadline. Kiểm Chat/OCR vẫn chạy với namespace Gemini cũ. Nếu cần rollback artifact thì dùng bản Python/JAR đã qua parity trước Voice, giữ kho state Gemini và prompt. Để namespace Voice tự hết TTL khi ngưng; giữ bộ đếm hiện có nếu bật lại trong cùng cửa sổ quota. Không xóa Redis toàn cục, không migration. Dọn clone theo danh sách tài nguyên có nhãn riêng. |

### Điểm cần xác nhận khi phê duyệt

- Cung cấp mapping alias → quota group từ tổ chức/project và hạn mức thật ghi trên Console. Các con số mặc định công khai chỉ dùng tham khảo.
- Chốt WAV PCM16 mono 16 kHz là hợp đồng adapter Phase 1. Quyết định đường thu/đổi định dạng Web/Mobile thuộc bước tích hợp sau. Nếu song song giữa các process làm Redis hoặc egress ảnh hưởng Chat, giữ giới hạn bảo thủ và dùng dữ liệu đo để quyết định.
- Duyệt riêng ngân sách smoke thật và chỉ dùng fixture phi cá nhân. Ngưỡng hiệu năng và điều kiện release vẫn cần kết quả clone.

**Trạng thái** · Thiết kế chờ duyệt. Chưa thay đổi source, dependency, môi trường, Docker Compose, dữ liệu hoặc runtime.
