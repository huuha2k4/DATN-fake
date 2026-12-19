# FinAI Voice Phase 3 — Báo cáo nghiệm thu

**CONDITIONAL PASS cho phát triển có kiểm soát.** Luồng Voice dùng chung Chat V2 qua Spring, giữ default tắt và tối đa 2 phiên trong cấu hình phát triển. Báo cáo này giới hạn kết luận trong Docker clone, PostgreSQL synthetic và provider giả lập.

## Kết quả ba lát cắt

| Lát cắt | Bằng chứng |
| --- | --- |
| Normalization và READ | Raw transcript giữ nguyên trong WebSocket và history. Chuẩn hóa “ba lăm nghìn”, “một củ hai”, “hai củ rưỡi”, số có dấu phân cách. Không biến “năm lít xăng” thành tiền, yêu cầu rõ đơn vị với số trần ở WRITE. Phủ định và từ đính chính được giữ trong văn bản chuyển tiếp. Có đối chiếu cụm “ví mờ bê” với ứng viên READ được cấp quyền trong luồng có `get_accounts`. SQL clone kiểm khớp ví MB Bank duy nhất có số dư 423.456 VND và hỏi lại khi có hai ứng viên. Không gọi thêm Gemini để chuẩn hóa. Oracle số dư 1.234.567 VND khớp câu Voice và Chat văn bản. |
| Hội thoại, WRITE và cancellation | Cùng conversation, history, revision và persistence của Chat V2. Sáu submit đồng thời cùng khóa cho một cặp message, replay trả bản đã lưu, payload khác cùng khóa bị từ chối. Đã kiểm cancel trước claim, trong Agent, khi chờ khóa conversation, commit thắng race và thu hồi session. Ca Voice tạo ví với 35.000 VND đi qua Agent, Spring tạo PENDING, SQL xác nhận số lượng ví/số dư giữ nguyên. Câu “đồng ý” chỉ hướng dẫn dùng nút Confirm. |
| Output và hồi quy | Barge-in qua WebSocket và ONNX thật với STT/TTS stub. Dừng playback cũ, lượt mới giữ audio để có transcript và trả đúng thứ tự. Text commit và publish trước audio. Đã gây lỗi TTS sau byte đầu để xác minh text còn dùng được. Khi chuẩn bị phát hoặc đang nhận chunk, kiểm lại phiên và định kỳ so text theo entitlement hiện hành. Race hủy trong khi status publication trả muộn có test riêng. |

### Catalog và phạm vi nghiệp vụ

Python báo **12 READ + 14 WRITE**. Test catalog Spring so khớp catalog chuẩn từng tool. Voice đi chung Agent và Executor, dùng cùng kiểm quyền, receipt, evidence, proposal và preview. Nghiệm thu PostgreSQL của đợt này đi sâu vào READ tổng tài sản, WRITE tạo ví, shared history, idempotency và cancellation. READ tổng tài sản và số dư ví cùng chứng minh `get_accounts`. Độ phủ Voice theo từng tool còn thiếu dữ liệu end-to-end cho 11 READ và 13 WRITE. Các chuyển scope và follow-up phức tạp vẫn cần bộ ca riêng qua Voice. Nghiệm thu nghiệp vụ WRITE trước đó dùng làm baseline, chưa gọi Confirm trong Phase 3.

### Lỗi tìm thấy và đã sửa

Câu hỏi số dư dùng tên ví phát âm đã READ đúng nhưng đi tiếp qua nhánh diễn đạt chung và trả 502 với stub không gọi thêm tool. Định tuyến số dư đã xác định giờ dùng renderer hiện có ngay sau READ. Câu hỏi khi trùng tên ban đầu bị cổng evidence thay bằng thông báo chung do thiếu phần publication. Bản sửa gửi câu hỏi làm rõ qua Unified Finalize, không công bố số dư hoặc tự chọn ID. Ca thiếu đơn vị kiểu “ghi thêm 35 tiền phở” cũng đã được bổ sung vào test.

## Kiểm thử và đo tải

- Python **268 PASS, 14 skip**. Gồm test Phase 1,2,3, Chat và Gemini Gateway. Ca opt-in sử dụng provider thật hoặc fixture analytics/legacy nằm ngoài đợt chạy.
- Spring **55/55** nhóm FinAI, session realtime và OCR input. Maven package thành công.
- Kiểm thử clone có JWT thật cho fixture, HTTP/WSS qua HTTP/WS trong network Docker kín của clone, Spring, PostgreSQL, Redis, model Silero thật và provider stub. **0 lượt gọi Groq, Gemini hoặc Edge TTS thật.**
- Parity đối chiếu năm file Python trên image cuối `37704f4d74c4`, JAR SHA-256 `e94d6616d787fa9093bef4a685011a576c148ee7080fe3a4a7d232081f66630e` và model SHA-256 ở Docker build. OCR đã chạy regression input và kiểm tra lớp adapter Gateway, chưa nghiệm thu PaddleOCR trên ảnh trong đợt này.

| Phiên Voice | Chat đúng | Chat P50 / P95 | VAD end → transcript P50 / P95 | VAD end → text P50 / P95 | CPU | RSS cuối |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 52/52 | 43,50 / 53,06 ms | — | — | 2,91% | 316,0 MiB |
| 1 | 52/52 | 43,98 / 57,65 ms | 103,49 / 109,04 ms | 180,96 / 235,76 ms | 8,51% | 316,3 MiB |
| 2 | 52/52 | 42,00 / 48,83 ms | 98,53 / 103,77 ms | 164,91 / 177,24 ms | 12,02% | 316,6 MiB |

Ở 1 và 2 phiên thu được 3 và 6 kết quả đúng thứ tự. Chín lỗi TTS được phát sau text. VAD P95 gồm thời gian chờ lần lượt 2,20 và 2,13 ms. Không thấy deadlock hoặc mất request Chat trong 156 mẫu. Probe trước đó có P95 Chat 83,58 ms ở 2 phiên, vì vậy chưa chốt trần suy giảm latency từ các block ngắn. Dữ liệu chính chạy trên image f1cf9c2ab11c trước bản sửa chỉ áp dụng cho câu hỏi số dư với alias phát âm.

Telemetry lọc từ clone ở lượt tải và barge-in ghi các cặp P50 / P95 theo ms. STT adapter **78 / 81** (11), normalization **0,07 / 0,48** (28 gồm HTTP Voice), chờ hàng đợi Chat **0 / 0** (11, làm tròn ms), gọi vòng Spring→Agent và lưu **64 / 73** (11), kiểm lại quyền trước publish **8 / 62** (11). Các số không cộng thẳng thành P95 toàn lượt.

Cách đo dùng các block tải ngắn cùng câu tiếng Việt synthetic, một request Chat văn bản khoảng mỗi 350 ms, tối đa một hoặc hai WebSocket đồng thời. CPU là phần trăm một lõi và RSS của process Python. Số liệu từ VAD endpoint đến transcript/text, chưa cộng khoảng im lặng để nhận diện kết câu và thời gian người dùng nói. P95 từ vài lượt Voice chỉ để quan sát. Provider stub STT có delay 75 ms, Gemini stub khoảng 15 ms. Kết quả không đại diện VPS hay thời gian provider live.

## File và cấu hình

| Thành phần | File |
| --- | --- |
| Python Voice | `pfm-ai-service/voice_ws.py`, `voice_chat.py`, `voice_normalization.py`. |
| Python Chat | `pfm-ai-service/main.py`, `action_agent.py`. Tích hợp schema Voice, deadline, cancellation, giới hạn admission Voice và chốt slot tiền chưa rõ. |
| Spring | `modules/voice/VoiceChatController.java`, `modules/finai/service/FinAiChatService.java`, `modules/finai/client/FinAiAgentClient.java`, `common/repository/IdempotencyKeyRepository.java`, `common/config/SecurityConfig.java`. |
| Cấu hình | `.env` phát triển, `.env.example`, `docker-compose.voice.local.yml`. |
| Kiểm thử và báo cáo | `tests/finai-voice/test_voice_phase3.py`, `voice_phase3_clone.py`, `voice_phase3_load.py`, `voice_phase3_acceptance_app.py`, `voice_phase3_rollback.py`, báo cáo này. |

- `FINAI_VOICE_CHAT_ENABLED=false` mặc định ở cả Spring lẫn Python. Bật đồng nhất ở cả hai service của clone khi kiểm thử Voice→Chat.
- `FINAI_VOICE_CHAT_DEADLINE_MS=30000` mặc định. Tái sử dụng secret nội bộ và Origin allowlist của Phase 2. Không cần key mới. Giữ Edge TTS tắt mặc định. `FINAI_VOICE_WS_MAX_SESSIONS=2` đã có trong `.env` phát triển.
- Protocol Voice→Chat yêu cầu `chat.bind` với `conversationId` thuộc sở hữu hoặc `null` để tạo mới. `turn.transcript` là preview, `turn.chat_result` là DTO public đã lưu. Client giữ `turn_id`/generation và bỏ audio cũ khi nhận `play.stop`. Chưa có UI hoàn chỉnh.

## Rollback và điều kiện còn mở

**PASS cho flag Python trong clone.** Tắt `FINAI_VOICE_CHAT_ENABLED` chuyển về transcript-only và Chat văn bản vẫn hoạt động. Khi rollback cả cặp triển khai, tắt cờ ở Spring/Python, chặn đường Voice Chat nội bộ theo hiện trạng ingress, drain và khởi động lại clone. Giữ conversation và proposal đã commit. Namespace idempotency Voice dùng TTL và key riêng. Kiểm tương thích cặp binary cũ/mới trước khi rollback production.

Giữ rollout giới hạn. Kiểm thêm các biến thể tên ví, sửa lời và giọng người dùng, từng tool Voice trong ma trận chưa chạy, kiểm quyền publication tại môi trường đích, playback/AEC trên thiết bị, ngân sách provider live và tải 4 phiên ở Phase 5. Hủy và commit có thứ tự quyết định ở PostgreSQL. Khi commit đã thắng, history/proposal còn đọc được theo quyền hiện tại, output cũ chưa công bố bị loại khỏi socket. Không có cơ chế thu hồi audio hoặc text phía client đã nhận.

Đã dọn 12 container, network, các image tạm và WAV synthetic của project `finora-voicep3-accept`. Kiểm lại còn 0 container, network, volume hoặc image tag thuộc đợt chạy. Kết quả đã lọc nằm tại `backend/target/voicep3-accept/`. Không migration, không Confirm, không commit, không deploy, không tác động stack chính.
