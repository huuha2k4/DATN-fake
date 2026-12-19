# FinAI Voice Phase 2 — Nghiệm thu

**CONDITIONAL PASS cho phát triển có kiểm soát.** Phase 2 triển khai tuyến Voice từ WebSocket đến transcript, sau feature flag mặc định tắt. Các cổng chức năng, xác thực, replay, thu hồi và hồi quy đã đạt trong clone. Với 4 phiên, P95 Chat tăng 26,8% trong phép đo chính, vượt mục tiêu 10% của thiết kế.

## Hành vi đã triển khai

- Spring Boot xác thực access JWT và phiên Finora trước khi cấp ticket opaque dùng một lần. Python dùng Redis để tiêu thụ ticket nguyên tử, giữ một lease mỗi user trên nhiều replica, gia hạn có kiểm token, và kiểm lại phiên trước khi gửi WAV và trước khi công bố transcript. Đường dẫn nội bộ bị chặn ở ingress thử nghiệm.
- Silero v6.2.2 chạy bằng ONNX Runtime 1.23.2 CPU. Model được kiểm SHA-256 lúc build và lúc load. Mỗi process dùng một model, mỗi socket giữ state riêng. Giữ mặc định pre-roll 320 ms, xác nhận bắt đầu 224 ms, kết câu 704 ms. Mỗi frame 512 mẫu, mỗi lượt tối đa 937 frame, tương đương 29,984 giây và tối đa 959.532 byte WAV.
- VAD tiếp tục nhận PCM trong lúc lượt trước chờ STT. Mỗi socket có một lượt STT đang chạy, một lượt FIFO chờ và một vùng capture. Lượt mới vượt hàng đợi nhận `busy`. Khi ngắt lời, writer ưu tiên `play.stop` và loại bỏ output chưa gửi thuộc lượt cũ. PCM đầu câu mới được giữ. Test hủy riêng cả trường hợp STT đã xong nhưng writer còn kiểm quyền trước khi gửi transcript.
- Adapter giữ nguyên model, prompt và cơ chế quota Phase 1. Lớp WebSocket không thêm retry. Transcript còn khoảng trắng và cách biểu đạt của provider. Phase 2 không phân tích nội dung tài chính hay gửi transcript sang Agent. TTS thật vẫn tắt mặc định.

## Bằng chứng kiểm thử

| Kiểm thử | Kết quả |
| --- | --- |
| Unit và tích hợp Voice với Redis thật trong clone | **18/18 PASS** trên image cuối d7cded6d18c3. Bao gồm ngắt kết nối lúc thu hoặc STT, hai câu liên tiếp, backlog, ngắt lời giả lập, cancel sau STT, giới hạn message, stale epoch, cap phiên, cách ly audio, replay, expiry, lease takeover và không trả kết quả khi quyền/lease đã mất. |
| Spring, PostgreSQL clone, Nginx và WebSocket | **PASS** qua JWT thật của tài khoản synthetic. Không JWT bị từ chối, ingress trả 404 cho đường nội bộ, Origin sai bị chặn, ticket tiêu thụ một lần và logout Spring đóng WebSocket. |
| Replay qua hai instance, user lease và redaction | **PASS** trên hai Python instance chia sẻ Redis. Hai handshake đồng thời cùng ticket chỉ một thành công. Ticket khác cùng user không vượt lease. Query canary bị từ chối và không xuất hiện trong log Uvicorn. |
| Regression Python, Gemini Gateway, Phase 1 và lớp adapter OCR | **246 PASS**, 15 skip trong lần chạy suite. Test Phase 1 đa process và mất Redis state được chạy bổ sung và **PASS**. 14 skip còn lại thuộc analytics/legacy cần fixture riêng hoặc Gemini live ngoài ngân sách. Các test OCR ở đây bao gồm lớp tích hợp Gateway Python, chưa chạy PaddleOCR trên ảnh thật. |
| Regression Spring FinAI, session chat nhóm và kiểm tra đầu vào OCR | **55/55 PASS**, không skip trong nhóm đã chọn. Maven package thành công. |
| Parity và rollback | Hash file Python trên image chạy độc lập khớp workspace. SHA-256 Spring JAR `2ca502c14f5e3e46b6162ae9309aa1d1ed5d06e16b674d5740dbcecd482a61f2` khớp clone. Khi tắt cờ WebSocket, socket bị từ chối, ORT không load và Chat **60/60** đúng. Compose override qua kiểm tra cú pháp, Nginx qua `nginx -t`. |

### VAD với tiếng Việt tổng hợp

Một câu synthetic tạo bằng eSpeak NG tại 150 từ/phút, resample 16 kHz. PCM đưa vào VAD dài 6.176 ms gồm khoảng lặng hai đầu. Dùng nhiễu trắng cố định seed và SNR trên RMS toàn fixture. Mốc onset là lúc VAD đủ số frame xác nhận, không phải lúc bắt đầu phát âm. Với bản sạch, frame đầu có RMS >80 bắt đầu ở 384 ms. Cửa sổ PCM giữ lại bắt đầu ở 384 ms khi dùng pre-roll, nên không mất frame này trong mẫu đã kiểm. Kiểm thử pause và bảo toàn prefix dùng fixture frame có oracle riêng.

| Fixture | Onset xác nhận | Đóng lượt | Kết quả |
| --- | ---: | ---: | --- |
| Tiếng Việt synthetic sạch | 928 ms | 5.696 ms | 1 lượt |
| Cùng câu, SNR 20 dB | 672 ms | 5.760 ms | 1 lượt |
| Cùng câu, SNR 10 dB | 704 ms | 5.856 ms | 1 lượt |
| Cùng câu, SNR 0 dB | 704 ms | 5.824 ms | 1 lượt |
| Cùng câu, chèn dừng 448 ms | 928 ms | 6.144 ms | 1 lượt |
| Nhiễu trắng riêng, mô phỏng quạt và im lặng | — | — | 0 lượt ở mỗi mẫu |

STT stub trả chuỗi cố định để kiểm nguyên văn, thứ tự và đường truyền. Các số trên đo phân đoạn của VAD và không đo chất lượng Whisper. Tiếng ồn đời thực, AEC, thiết bị thật và độ đa dạng giọng nói chưa đủ mẫu để chốt ngưỡng phát hành.

### CPU, RAM và latency

Phép đo chính khoảng 75 giây mỗi mức, một lần gọi Chat mỗi 250 ms và audio gửi theo nhịp thực. Qua ingress Nginx, Spring/PostgreSQL clone, Redis và Groq adapter với HTTP transport stub 75 ms. Phép này dùng image 719066086b9a, concurrency STT thử nghiệm 4. Image cuối bổ sung xử lý cancel khi transcript còn chờ phát. Đo lại riêng trên image cuối với concurrency STT mặc định 2. Một thử nghiệm khởi động dồn 4 kết nối sau 4 lần mint cùng IP chạm ingress 429, nên kịch bản đo mở các socket lệch nhau 350 ms rồi chạy đồng thời. Khởi tạo quota namespace Phase 1 đúng một lần trên Redis clone mới trước lần đo hợp lệ.

| Phiên Voice | Chat đúng | Chat P50/P95 | CPU | RSS cuối | Frame đo | VAD P95 thuần / gồm chờ | Đóng lượt → transcript P50/P95 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 299/299 | 25,27 / 30,33 ms | 3,72% | 315,4 MiB | 0 | — | — |
| 1 | 299/299 | 25,71 / 31,90 ms | 9,26% | 316,3 MiB | 2.345 | 1,35 / 2,42 ms | 109,75 / 138,81 ms |
| 2 | 299/299 | 25,69 / 31,14 ms | 11,74% | 316,8 MiB | 4.690 | 1,16 / 3,41 ms | 111,21 / 119,98 ms |
| 4 | 300/300 | 26,30 / 38,45 ms | 21,26% | 317,6 MiB | 9.449 | 1,20 / 3,12 ms | 102,37 / 120,65 ms |

CPU tính theo phần trăm của một lõi từ process CPU time. RSS chỉ tính Python server, không gồm Spring, Redis, client hay Docker overhead. VAD hàng đợi + inference bao gồm chờ executor. Độ trễ từ `turn.ended` tới transcript gồm adapter/Gateway, stub và kiểm quyền, không gồm 704 ms cấu hình endpoint. Chat đo qua HTTP nội bộ của AI Service, dùng xử lý Chat V2 thật và Gemini stub. Chỉ so sánh trong điều kiện clone này.

Một, hai và bốn phiên lần lượt có 12, 24 và 48 transcript đúng thứ tự trong probe chính. Cold load VAD 116,53 ms trong probe chính. Docker clone có 16 CPU khả dụng và chưa áp quota CPU/RAM cgroup, nên không dùng số này để suy ra sức chứa VPS. P95 Chat ở 1 và 2 phiên tăng lần lượt 5,2% và 2,7%. Mức 4 phiên vượt ngưỡng dù P95 VAD gồm chờ vẫn dưới 32 ms.

Kiểm tra ngắn trên **image cuối, STT concurrency 2**. Mỗi mức 18,1 giây, 72/72 phản hồi Chat đúng. Socket nối trực tiếp vào Python trên network clone để dùng đúng artifact cuối, ticket vẫn đi qua Spring và Nginx. Mẫu này kiểm khả năng chạy lại, chưa thay thế phép đo 75 giây qua ingress.

| Phiên Voice | Chat P50/P95 | CPU | RSS cuối | P95 VAD gồm chờ | Transcript đúng thứ tự |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 25,14 / 31,91 ms | 4,53% | 314,8 MiB | — | 0 |
| 1 | 24,68 / 31,81 ms | 8,16% | 315,6 MiB | 2,10 ms | 3 |
| 2 | 24,19 / 30,65 ms | 11,83% | 315,8 MiB | 1,83 ms | 6 |
| 4 | 24,55 / 30,47 ms | 16,01% | 316,0 MiB | 2,51 ms | 12 |

Cold load VAD 261,20 ms trong lượt này. Khi tắt WS, probe 15 giây không load VAD, RSS khoảng 275,6 MiB và Chat P95 33,90 ms. Peak RSS theo bộ đếm process khoảng 316,7 MiB ở lượt 4 phiên của phép đo chính và 315,3 MiB ở lượt ngắn. Chênh lệch giữa hai lượt có cả thay đổi STT concurrency, đường ingress và thời lượng, nên chưa xác định nguyên nhân riêng của P95 Chat tăng ở lượt chính.

## File bàn giao

- Python `pfm-ai-service/main.py`, `voice_ws.py`, `voice_vad.py` và `voice_session_auth.py`.
- Image `pfm-ai-service/Dockerfile`, `requirements-voice.txt` và `models/silero-v6.2.2.onnx`, SHA-256, license của model.
- Spring `backend/src/main/java/com/finance/finance/modules/voice/VoiceTicketController.java` và matcher POST nội bộ trong `common/config/SecurityConfig.java`.
- Cấu hình `.env` phát triển, `.env.example`, `docker-compose.voice.local.yml` và `nginx/voice-demo-local.conf`.
- Kiểm thử `tests/finai-voice/test_voice_phase2.py`, `voice_phase2_acceptance_app.py`, `voice_phase2_load.py` và `voice_phase2_fixture_vi.txt`. ASGI harness chỉ dùng trong clone để thay transport provider. Fixture được tái tạo bằng `espeak-ng -v vi -s 150 -f voice_phase2_fixture_vi.txt -w voice_fixture.wav`.

## Cấu hình cần tự điền

| Biến | Giá trị cần điền khi mở ở môi trường phát triển |
| --- | --- |
| `FINAI_VOICE_INTERNAL_SECRET` | Secret ngẫu nhiên độc lập tối thiểu 32 byte, giống nhau ở Spring và Python. Giá trị mẫu để trống. |
| `FINAI_VOICE_WS_ALLOWED_ORIGINS` | Origin đầy đủ của client, gồm scheme và port nếu có, phân cách bằng dấu phẩy. Allowlist mặc định rỗng. |
| `FINAI_VOICE_SPRING_INTERNAL_URL` | URL Spring nhìn từ Python. Compose override đã có mặc định `http://backend:8080`, cấu hình trực tiếp cần tự điền. |
| `FINAI_VOICE_WS_ENABLED` | Mặc định `false` ở cả hai service. Chỉ bật trên cùng clone/cặp artifact đã kiểm tra. Sử dụng `FINAI_VOICE_ENABLED` và `FINAI_STT_ENABLED` hiện có để bật STT. |
| Cấu hình Groq/Redis của Phase 1 | Dùng pool và quota mapping đã xác minh. Redis mới hoàn toàn cần khởi tạo namespace STT bằng thao tác `initialize_empty_namespace()` của Phase 1 trước smoke test. Giữ quota store đang tồn tại, không reset để xử lý lỗi. |

Các biến tuning đã có mặc định trong hai file env. Thêm biến còn thiếu, giữ các giá trị cũ. Compose Voice chỉ là override local. Nếu dùng với demo cần JAR mới chứa controller ticket (demo local hiện mount JAR có sẵn), URL giữa hai service, và các biến DB/JWT/service secret demo vốn có. Chạy ở project hoặc cổng cô lập, tránh thay JAR đang phục vụ stack chính. TTS tiếp tục tắt mặc định.

## Rollback, tồn đọng và phạm vi phát hành

Tắt `FINAI_VOICE_WS_ENABLED` ở Spring và Python, gỡ tuyến ingress Voice, rồi để socket đóng và lease/ticket hết hạn. Có thể dùng lại cặp artifact trước Phase 2. Không cần migration hoặc reset quota. Mọi thao tác ghi trong clone chỉ phục vụ fixture người dùng và session thử nghiệm.

**Điều kiện mở tải 4 phiên.** Đo lại P95 Chat với CPU/RAM giới hạn theo VPS, nhiều lượt ghép cặp và traffic đại diện. Trong lúc chưa đạt, giữ WS tắt mặc định. Nếu bật cho kiểm thử phát triển, dùng tối đa 1–2 phiên/process theo bằng chứng hiện có. Cổng production còn cần kiểm WSS nội bộ, IP/rate limit khi có NAT, heartbeat và rollback tại ingress đích. Playback thực tế, AEC và nghiệm thu provider qua WebSocket thuộc bước tiếp theo cần phê duyệt.

**0 Groq, 0 Edge TTS, 0 Gemini thật.** Các provider được giả lập trong Docker network nội bộ. Mã Chat V2, READ/WRITE, Confirm/Cancel, OCR và quota Gateway Phase 1 giữ nguyên. Đã dọn 16 container, network, image thử nghiệm và WAV synthetic của project `finora-voicep2-accept`. Không còn container, network, volume hoặc image tag của project. Log thống kê đã lọc lưu ở `backend/target/voicep2-accept/`. Chưa commit, deploy hoặc mở Phase 3.
