# FinAI Voice Phase 1 – Báo cáo bàn giao

**CONDITIONAL PASS.** Adapter và Gateway đạt kiểm thử offline, Redis đa tiến trình và hồi quy FinAI. Groq thật chưa chạy vì thiếu key đã đánh số và quota đã xác minh. Hai lượt Edge thật kết thúc với lỗi provider trước byte đầu.

## File và cấu hình

| File | Vai trò |
|---|---|
| `pfm-ai-service/ai_gateway.py` | Thêm factory Voice dùng chung Credential/StateStore. Gemini giữ API, namespace và TTL mặc định. |
| `pfm-ai-service/voice_admission.py`, `voice_settings.py` | Lease Redis, quota theo group, credential, breaker, queue và telemetry riêng. |
| `pfm-ai-service/voice_stt.py`, `voice_tts.py` | Groq async, WAV validation và multipart prompt nguyên văn. Edge MP3 async iterator, giới hạn đầu vào, deadline và dọn stream. |
| `pfm-ai-service/requirements.txt` | Pin `httpx==0.28.1` và `edge-tts==7.4.2`. Edge dùng connector giới hạn một request để chặn cả reconnect DRM của thư viện. |
| `.env.example`, `.env`, `docker-compose.yml`, `docker-compose.demo.local.yml` | Thêm 48 biến còn thiếu vào mỗi file môi trường, giữ nguyên dữ liệu cũ. Chỉ truyền biến mới vào Python AI Service và mount prompt read-only. |
| `tests/finai-voice/` | Unit, Redis đa tiến trình, đo tải hỗn hợp và smoke harness. |

File cần điền là **`D:/DATN/.env`**. Điền `GROQ_API_KEY_1` đến `GROQ_API_KEY_5` và giữ bí mật các giá trị. Các biến legacy `STT_ENABLED`, `TTS_ENABLED` và `GROQ_API_KEY_POOL` được giữ nguyên nhưng không điều khiển adapter mới. Ba cờ `FINAI_VOICE_ENABLED`, `FINAI_STT_ENABLED`, `FINAI_TTS_ENABLED` đang tắt.

Nếu cả năm key dùng chung quota, dùng `GROQ_STT_KEY_GROUPS={"key_1":"org_a","key_2":"org_a","key_3":"org_a","key_4":"org_a","key_5":"org_a"}`. Trong `GROQ_STT_QUOTAS`, khai báo object `org_a` với `rpm`, `rpd`, `ash`, `asd`, `concurrency` dạng số nguyên dương và `verified:true` sau khi xác nhận qua Console. Chỉ tách nhóm khi đã xác minh quota độc lập. [Thiết kế và bảng biến môi trường](FINAI_VOICE_PHASE_1_DESIGN.md) · [Hạn mức Groq](https://console.groq.com/docs/rate-limits)

## Điều phối và cô lập

Redis TIME và WATCH/MULTI đặt chỗ theo một state mỗi profile. STT lọc group/key đang bị quota, inflight, cooldown hoặc circuit breaker. Xếp hạng theo áp lực quota, tải key, lỗi và lượt dùng gần nhất. Bốn cửa sổ RPM/RPD/ASH/ASD dùng bucket trượt bảo thủ. Tính thời lượng từ PCM trước admission, đặt chỗ ít nhất 10 giây audio mỗi dispatch và ghi nhận header RPD khi có. 401 khóa alias; 403 và 429 giữ group lại. Audio gặp 429 không được gửi lại qua key khác. Mặc định một attempt; nếu cấu hình hai, chỉ lỗi connect chắc chắn chưa upload được thử tuần tự trong deadline. STT đọc đúng SHA-256 của file prompt 218 token và chuyển chuỗi gốc qua multipart.

Voice có namespace Redis, concurrency, deadline, executor và telemetry riêng cho STT/TTS. Mất Redis hoặc mất state đã khởi tạo sẽ chặn admission. Harness có khởi tạo tường minh một lần trong namespace clone mới. Không khởi tạo lại để xóa quota đang còn hiệu lực. Hai adapter là interface Python nội bộ chưa mở HTTP route. Caller tương lai giữ một adapter lâu dài mỗi process, đóng HTTP client STT qua `aclose()` và đóng iterator TTS qua `aclosing` khi hủy. Không ghi audio, transcript, text TTS, prompt, key hoặc raw response vào telemetry.

## Kết quả kiểm thử

| Hạng mục | Bằng chứng |
|---|---|
| Voice unit và mock | **24 đạt**. Kiểm 5 alias, key trùng, bốn chiều quota dùng chung, 429 khóa group, breaker half-open, WAV sai định dạng, transcript nguyên văn, timeout và cancellation. |
| Redis đa tiến trình | Hai process tranh 1 RPM cùng group có đúng 1 lease và 1 quota reject. Xóa state fixture xác nhận fail closed. |
| Python FinAI/Gemini/OCR | **295 test + 62 subtest đạt** trong image AI clone, gồm ca OCR chia quota với Chat. OCR ảnh thật chưa chạy. |
| Spring và public API | **53/53 Spring**, **11/11 Fast Path**, **6/6 Bounded Planning**. Hai tập sau chạy qua PostgreSQL clone với provider giả lập. |
| Tải hỗn hợp Chat | **64/64 HTTP 200 mỗi nhánh**. Baseline P50/P95 **22,49/26,19 ms**, với Voice **22,51/24,92 ms**. Mẫu ASGI cùng process dùng Gemini, Groq và Edge giả lập, gồm 32 STT và 24 TTS. Số này không đại diện cho latency production. |
| Tài nguyên | Peak RSS của process benchmark khoảng **280 MiB**. Snapshot clone ghi AI **197,7 MiB**, Redis **5,3 MiB**, Spring **651,9 MiB** và PostgreSQL **110,6 MiB**. Snapshot không tách overhead riêng của Voice. |
| Groq thật | **0/5 dispatch**. 0/5 biến key đánh số có giá trị và quota chưa được cấu hình. Chưa có latency STT thật. |
| Edge thật | **2/2 lượt đã thử**, một lượt mỗi giọng và không retry. Hoài My kết thúc lỗi sau **3.141 ms**, Nam Minh sau **3.000 ms**. Cả hai có 0 byte audio, mã `provider`, không có first-audio latency hoặc total latency thành công. DNS và TCP 443 kiểm tra được, chưa xác định được lỗi tại kết nối WebSocket. |
| Compose và dọn dẹp | Local và base + overlay demo qua `config --quiet`. Đã dọn 4 container và 1 network có nhãn của clone. Giữ snapshot và artifact kết quả. |

### Blocker và rollback

Sau khi có cấu hình Groq đã xác minh, chạy tối đa một smoke trên từng key hợp lệ, qua namespace clone có state đã khởi tạo. Harness [smoke_voice.py](../tests/finai-voice/smoke_voice.py) chỉ nhận namespace clone, dùng audio hoặc câu nói synthetic và khóa số attempt về một. Edge cần khoanh vùng WebSocket và ngân sách smoke mới nếu chạy thêm. Latency TTS lỗi ở trên là thời gian tới lỗi, không phải latency tạo audio.

Rollback bằng ba flag `FINAI_*` và reload duy nhất AI Service ở môi trường đã bật thử. Dừng admission, hủy hoặc hoàn tất request theo deadline. Giữ namespace Gemini, quota Voice còn hiệu lực và prompt đã chốt. Nếu cần, khôi phục artifact trước Voice trên clone. Không có schema để rollback.

Giai đoạn này chưa triển khai WebSocket, VAD, giao diện, điều phối hội thoại hoặc thay đổi READ/WRITE. Không commit, deploy hay sửa production.