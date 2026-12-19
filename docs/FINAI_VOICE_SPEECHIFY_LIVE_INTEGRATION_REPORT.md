# FinAI Voice — Speechify live và tích hợp local

**Cập nhật sau nghiệm thu.** FinAI Voice hiện dùng Speechify với giọng An Nhiên cố định. Các số đo Edge dưới đây là kết quả lịch sử trước khi loại bỏ adapter.

**Speechify Phase A live PASS về transport, audio và cancellation. Phase B CONDITIONAL PASS cho phát triển local.** Đã cấu hình `simba-3.5`, giọng `an-nhien`, locale `vi-VN`. Chromium phát PCM lấy từ Speechify qua WebSocket giả lập và dừng khi ngắt lời. Lượt hội thoại tích hợp qua tài khoản thật và loa thiết bị Mobile còn cần nghiệm thu.

## 1. Ngân sách và kết quả Speechify thật

Đã dùng **17/20 kết nối**. Gồm 13 lượt trong ma trận chính, 1 lượt HTTP timestamp để đối chiếu phần cuối và 3 lượt qua Gateway trong Docker local. Không retry, không fallback và không phát sinh lượt Groq, Gemini hoặc Edge trong phép thử. Tổng input **4.230 ký tự**, trong đó có hai yêu cầu hủy. Speechify xác nhận 82 ký tự trên WebSocket và 898 ký tự trên bài HTTP timestamp. Chưa đo mức trừ credit thực tế của workspace. Quy đổi 4.230 ký tự theo giá Starter công khai tương đương khoảng **0,063 USD**, nếu áp giá đó cho toàn bộ input. [Giá API](https://speechify.ai/pricing) · [Giới hạn API](https://docs.speechify.ai/build/guides/concepts/api-limits)

| Lượt An Nhiên | Input | TTFA ms | Stream ms | Audio giây | Byte |
| --- | --- | ---: | ---: | ---: | ---: |
| 01 | Chào hỏi | 1.234 | 1.558 | 2,21 | 106.016 |
| 02 | Số tiền 1.606.564 đồng | 352 | 874 | 4,89 | 234.688 |
| 03 | Tiền và tỷ lệ 62,24% | 979 | 1.610 | 5,91 | 283.840 |
| 04 | Kỳ 01/12–16/12/2026 | 944 | 1.710 | 10,01 | 480.448 |
| 05 | Tên ví và hai ngân hàng | 977 | 1.558 | 5,40 | 259.264 |
| 06 | 47 từ | 972 | 1.781 | 11,37 | 545.984 |
| 07 | 107 từ | 344 | 1.751 | 25,20 | 1.209.536 |
| 08 | 203 từ | 346 | 2.914 | 46,53 | 2.233.536 |
| 09 | Lặp tiền và tỷ lệ | 326 | 682 | 5,91 | 283.840 |
| 10 | Lặp ngày tháng | 959 | 1.734 | 10,01 | 480.448 |

**10/10 lượt HTTP PCM liên tiếp hoàn tất** trên cùng HTTP client, một request cho mỗi câu hoặc bài. Tính cả lượt gọi lại sau hủy, TTFA P50/P95 **959/1.234 ms**, thời gian đến EOF P50/P95 **1.610/2.914 ms**, n=11, nearest rank. P95 của mẫu này là giá trị lớn nhất trong mẫu. TTFA đo ở client đến byte đầu, còn thời gian phát ra loa cần đo riêng. Probe live dùng khoảng **1,22 giây CPU** trong **32,9 giây wall**, và **9,8 MiB** allocation đỉnh theo tracemalloc. Các số này chưa đo tải cả hệ thống.

| Đối chứng | Kết quả |
| --- | --- |
| Hủy HTTP trực tiếp | Nhận 729 byte rồi đóng stream. Ghi nhận kết thúc sau 354 ms tính từ dispatch. Lượt kế tiếp thành công. |
| WebSocket Speechify | Nhận 259.264 byte PCM, TTFA 796 ms, hoàn tất 1.650 ms, audio 5,40 giây, terminal thành công. |
| Bài 203 từ có timestamp | Một request, terminal `speech.done`, 2.233.536 byte, audio 46,53 giây. Speechify trả 203 dấu mốc từ. Chín mốc cuối khớp “Cuối cùng, hãy kiểm tra lại ví tiền mặt” và nằm trong thời lượng audio. |
| Audio | Các lượt hoàn chỉnh đóng gói WAV và đọc lại giữ nguyên byte PCM. Dấu mốc từ của provider đối chiếu được phần cuối bài dài. Cảm nhận độ tự nhiên và phát âm từng tên ngân hàng vẫn cần người nghe chấm. |

[Thư mục WAV synthetic](../test-results/speechify-an-nhien-acceptance/) · [Mẫu câu tài chính dài có timestamp](../test-results/speechify-an-nhien-acceptance/long-with-marks.wav)

## 2. Phase B trên Docker local

- Adapter `SpeechifyTTS` dùng lại Gateway, Redis lease, queue, circuit breaker và deadline từ TTS hiện tại. Namespace Speechify riêng. Một key, tối đa ba request đồng thời theo mức công bố của provider và giới hạn cấu hình local. Admission giữ khoảng tối thiểu 1,05 giây giữa các lần cấp quyền gọi upstream. Adapter chuyển HTTP 429 về cooldown theo `Retry-After` dạng giây. Không gửi key, transcript hoặc văn bản TTS vào telemetry.
- Web thương lượng PCM qua Voice WebSocket hiện có. Browser gom khoảng 120 ms mẫu cho một block, phát khi đã có block đầu, nhận tiếp trong lúc phát và ACK dựa trên lifecycle của nguồn audio. Khi ngắt lời, dừng các nguồn đã lên lịch và bỏ chunk thuộc generation cũ. Nếu upstream đứt giữa câu, giữ phần PCM đã nhận và báo phần còn lại không phát được, tránh đọc lại từ đầu.
- Mobile dùng một Speechify MP3 request cho toàn câu. Voice WebSocket gửi MP3 về Expo, app phát khi clip đã hoàn chỉnh. Cùng giao thức control và generation với Web, giữ giọng đọc thiết bị khi được chọn hoặc khi cơ chế phục hồi hiện có dùng được. Giới hạn một câu trên server là 1.800 ký tự theo cấu hình local và playback có deadline 60 giây. Giữ text khi TTS lỗi hoặc phát chưa hết.
- Chat vẫn công bố text qua luồng phân quyền hiện hành trước khi tổng hợp. Chưa thay đổi Groq STT, Chat V2, 26 tool, logic giao dịch hoặc cơ chế Confirm.

| Ca qua Gateway Docker với Speechify thật | TTFA ms | Tổng ms | Byte | Redis lease cuối ca |
| --- | ---: | ---: | ---: | ---: |
| PCM | 1.124 | 1.675 | 234.688 | 0 |
| MP3 | 325 | 982 | 144.813 | 0 |
| Đóng giữa stream PCM | 331 | 334 | 730 | 0 |

## 3. Nghiệm thu client và giới hạn

- **Chạy đạt** 7 test probe, 5 test adapter và 10 test transport Web/Mobile. Web build hoàn tất trên host và Docker. TypeScript Mobile đạt. Chromium phát WAV-derived PCM thật trên bundle local qua WebSocket giả lập, xác nhận bắt đầu trước terminal, ACK kết thúc và dừng khi nhận sự kiện ngắt lời. Chromium giải mã MP3 Gateway thành audio 9,05 giây. [Ảnh Chromium](../test-results/speechify-an-nhien-acceptance/web-voice-pcm.png)
- Web socket và authentication trong Playwright là fixture, audio do Speechify thật tạo. Chưa thực hiện E2E bằng hội thoại Groq/Gemini trên phiên người dùng. Chưa nghiệm thu hai phiên Voice thật đồng thời, 10 lượt trên cùng WebSocket FinAI, AEC qua loa, tai nghe hay phát trên thiết bị Expo/iOS/Android. Số TTFA live có lượt vượt 1 giây. Chưa có latency text → loa đầy đủ để nghiệm thu production.
- Edge được khởi tạo thành công bằng cấu hình rollback trong Python Docker mà không gọi Edge. Không dùng số đo Edge khác câu hoặc mạng để xếp hạng P50/P95 cho Speechify. [Baseline Edge](FINAI_VOICE_SEGMENTED_PLAYBACK_REPORT.md#L80)

## 4. Dùng thử và rollback

Mở [FinAI local](http://localhost:1116/ai-assistant), đăng nhập, bấm **Trò chuyện Voice** và chọn **Giọng đọc máy chủ**. Stack Docker local đang chạy. Có thể mở bản [audio dài](../test-results/speechify-an-nhien-acceptance/an-nhien-08.wav) để nghe độc lập và đối chiếu câu kết.

Để tắt riêng giọng đọc server, đặt `FINAI_TTS_ENABLED=false` trong `.env` local rồi nạp lại service AI. Voice vẫn có thể gửi transcript và công bố câu trả lời văn bản.

```powershell
docker compose -p finance_app up -d --no-deps --no-build pfm-ai-service
```

File chính gồm [adapter Speechify](../pfm-ai-service/voice_speechify.py), [Gateway](../pfm-ai-service/ai_gateway.py), [admission](../pfm-ai-service/voice_admission.py), [Voice WebSocket](../pfm-ai-service/voice_ws.py), [Web playback](../frontend-web/src/modules/ai-assistant/voice/webVoice.tsx), transport Web/Mobile, [màn Voice Mobile](../frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx), [.env.example](../.env.example) và [Compose local](../docker-compose.yml). Có cập nhật probe và bổ sung test adapter, transport, browser. Audio/trace synthetic nằm trong `test-results` đã được Git ignore. Giữ hai service local đã cập nhật để chủ dự án kiểm thử. Không tạo project Docker tạm hoặc thay đổi database, production hay VPS.
