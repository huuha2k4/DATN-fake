# FinAI Voice — Speechify TTS Phase A

[Nghiệm thu live An Nhiên và tích hợp Gateway local](FINAI_VOICE_SPEECHIFY_LIVE_INTEGRATION_REPORT.md)

**PASS cho công cụ kiểm thử offline. Chưa nghiệm thu Speechify thật hoặc playback Web/Mobile.** Đã chạy 7 test, 18 ca synthetic qua transport giả lập và đọc log Voice local hiện có. Số lượt gọi Speechify, Gemini, Groq và Edge mới của đợt này bằng **0**. Giữ nguyên provider, cấu hình ứng dụng và stack local.

## Hợp đồng API và cấu hình

| Hạng mục | Giá trị |
| --- | --- |
| Model, locale | Simba 3.5, `simba-3.5`, `vi-VN` |
| Giọng nữ | `thanh-diep`, `an-nhien` |
| Giọng nam | `lam`, `ngon` |
| HTTP | `POST https://api.speechify.ai/v1/audio/stream`, khóa trong Authorization header, audio trả theo stream |
| WebSocket tùy theo workspace | `wss://api.speechify.ai/v1/audio/stream/ws`, nhận text theo message, trả audio Base64 và sự kiện kết thúc |
| PCM | `pcm_24000`, PCM16 little-endian, 24 kHz mono, 48.000 byte/giây |
| MP3 | `mp3_24000_64` hoặc `mp3_24000_128`, khoảng 8 hoặc 16 KB/giây |
| Opus | Ogg Opus. Cần thử bộ giải mã và trình phát trên các thiết bị đích |

[Model](https://docs.speechify.ai/build/guides/concepts/models) · [Tiếng Việt và giọng đọc](https://docs.speechify.ai/build/guides/text-to-speech/language-support) · [HTTP streaming](https://docs.speechify.ai/build/guides/text-to-speech/streaming) · [WebSocket](https://docs.speechify.ai/build/api-reference/v1/audio/stream/ws) · [Định dạng audio](https://docs.speechify.ai/build/guides/concepts/audio-formats)

Free công bố 500.000 ký tự quy đổi mỗi tháng, tương đương khoảng 333.000 ký tự Simba 3.5, hết mức thì tạm dừng đến kỳ sau. Giới hạn công bố là 1 request/giây duy trì và 3 request đồng thời, dùng chung theo tài khoản. Giá Simba 3.5 ở Starter là 15 USD/triệu ký tự. Khoản 5 USD người dùng thấy trên dashboard cần đối chiếu với plan, số dư, kỳ reset, phiên bản API và quyền WebSocket tại workspace trước khi dispatch. Ghi usage trước/sau để đo số trừ thật, gồm ca hủy. [Pricing](https://speechify.ai/pricing) · [API limits](https://docs.speechify.ai/build/guides/concepts/api-limits) · [Dashboard](https://platform.speechify.ai/)

Phase A chỉ đọc biến `SPEECHIFY_API_KEY` khi chạy live đã được duyệt. Model và giọng của probe đi theo ma trận cố định. Nếu duyệt Phase B, đề xuất dùng biến provider có sẵn trong repo. Các biến dưới đây chưa được áp dụng vào app hoặc Compose.

```dotenv
FINAI_TTS_PROVIDER=speechify
SPEECHIFY_API_KEY=
SPEECHIFY_TTS_MODEL=simba-3.5
SPEECHIFY_TTS_VOICE=thanh-diep
```

[Biến provider hiện hành](../.env.example#L155)

## Kết quả offline và đối chiếu Edge

- **16/16 HTTP**, **1/1 WebSocket** hoàn tất và **1/1 hủy HTTP** đóng stream sau chunk đầu. Request kế tiếp chạy thành công. Mỗi lượt hoàn tất có 4.800 byte PCM, tương đương 100 ms audio stub. WAV đọc lại được, giữ đúng thứ tự chunk và đoạn cuối.
- Suite kiểm MIME sai, HTTP 429, thiếu byte khi có chiều dài khai báo, PCM rỗng/im lặng/lẻ byte, body treo, thiếu terminal WebSocket và terminal lỗi. Python 3.10.11, httpx 0.28.1, websockets 16.1.1. CLI từ chối trần 21 trước khi nạp key hoặc mở kết nối.
- HTTP stub P50/P95 đến byte đầu **14,87/15,70 ms**, đến khi stream hoàn tất **46,19/47,12 ms**, n=16. Một lần chạy đo tài nguyên trên Windows được **750,64 ms wall**, **187,5 ms CPU**, **27,2 MiB peak working set** của Python và khoảng **224 KiB** cấp phát Python đỉnh theo tracemalloc. Số đo gồm stub và lịch chạy của Windows.
- Fixture có năm câu được yêu cầu, ba bài dài 47/107/203 từ theo khoảng trắng và đoạn kết cố định. Audio stub là sóng tổng hợp. Phát âm số tiền, tỷ lệ, ngày và Vietcombank/VietinBank cần chấm bằng audio thật.
- HTTP PCM có thể hết stream ở ranh giới sample mà vẫn mất phần cuối câu nếu không có độ dài dự kiến. `pcm_received` ghi nhận khả năng đọc dữ liệu PCM. Live cần nghe đủ nội dung và câu cuối. WebSocket còn phải có terminal `speech.done` với lý do `closed`. [Hành vi lỗi HTTP](https://docs.speechify.ai/build/guides/text-to-speech/streaming) · [Sự kiện WebSocket](https://docs.speechify.ai/build/guides/text-to-speech/streaming-text-input)

```powershell
python -m unittest discover -s tests/finai-voice -p test_speechify_probe.py -v
python tests/finai-voice/speechify_probe.py --include-ws
python tests/finai-voice/speechify_probe.py --show-plan --include-ws
```

| Chỉ số | Edge từ đợt trước | Speechify Phase A |
| --- | --- | --- |
| Bài 65 từ, 297 ký tự, nguyên văn | 5.339 ms đến byte đầu, 16.153 ms tổng, 101.664 byte | Chưa đo live |
| Cùng bài chia ba đoạn qua FinAI | Hai đoạn đầu 747 và 544 ms đến byte đầu, đoạn ba 0 byte, lượt phát chưa hoàn tất | Chưa tích hợp |
| Chi phí đợt này | 0 request | 0 request, 0 ký tự tính phí, 0 credit |
| Web/Mobile | Chromium đã có lượt phát Edge thực tế chưa hoàn tất | Đã đọc đường phát Web/Mobile trong source. Chưa phát Speechify trên thiết bị |
| P50/P95 provider và CPU/RAM tích hợp | Mẫu cũ quá nhỏ để so P95 | Chưa đo live hoặc tải tích hợp |

[Đối chứng Edge](FINAI_VOICE_SEGMENTED_PLAYBACK_REPORT.md#L80)

## Độ trễ Voice và Chat văn bản

Hai đường vào cùng gọi `FinAiChatService.chatTurn`. Voice còn nhận audio, đợi VAD, chạy STT, xếp hàng, claim lượt bằng idempotency, kiểm session/deadline và kiểm quyền trước khi phát text. TTS bắt đầu sau công bố text. [Voice WebSocket](../pfm-ai-service/voice_ws.py#L410) · [Python Voice Chat](../pfm-ai-service/voice_chat.py#L159) · [Spring Voice submit](../backend/src/main/java/com/finance/finance/modules/voice/VoiceChatController.java#L79) · [Chat chung](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L64)

Đối chiếu timestamp log Docker local ngày 16/12, trace `05a03fa0a6f8`. Số ms từ timestamp làm tròn.

| Lượt | VAD end → STT xong | Queue Voice | Chat submit/status | Kiểm publication | VAD end → text | Text → TTS dispatch | Edge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 3 | 757 ms | 0 ms | 7.971 ms | 6 ms | 8.741 ms | 14 ms | 0 byte, lỗi sau 3.580 ms |
| 5 | 584 ms | 0 ms | 10.674 ms | 7 ms | 11.270 ms | 12 ms | 0 byte, lỗi sau 3.789 ms |
| 6 | 1.299 ms | 0 ms | 13.787 ms | 5 ms | 15.099 ms | 12 ms | 0 byte, lỗi sau 3.878 ms ở đoạn đầu |

- Trong ba lượt này, khoảng **7,97–13,79 giây** chủ yếu nằm trong bước Chat submit/status, trước khi TTS bắt đầu. `chat_ms` bao gồm biên Spring và công việc bên trong. STT→enqueue chưa có mốc độc lập. Mốc VAD end xảy ra sau ngưỡng xác định im lặng, mặc định 704 ms. [Cấu hình VAD](../.env.example#L195)
- Sau text, TTS dispatch trong 12–14 ms nhưng Edge trả 0 byte. Các lượt trên chưa có mốc byte đầu để tính đến loa hoặc khoảng nghỉ giữa đoạn.
- Log chưa ghép được chờ Gateway, Router, READ, số vòng và thời gian Gemini, Evidence Gate và Final Authorization theo một cặp Chat/Voice cùng điều kiện. Clone Phase 3 đã dùng cùng câu hỏi synthetic với provider stub. Khi có một phiên Voice, Chat văn bản P50 43,98 ms, Voice từ VAD end đến transcript 103,49 ms và đến text 180,96 ms. Đây là đối chứng tải cũ, chưa cố định cùng tài khoản và lịch sử ở hai đường. Test `test_voice_chat_isolation.py` chưa chạy lại được qua Python Windows vì môi trường thiếu `langgraph`. [Số liệu clone Phase 3](FINAI_VOICE_PHASE_3_REPORT.md#L25)
- Phép đo ghép cặp còn thiếu cần clone cùng tài khoản, quyền, snapshot DB, timezone, thời điểm và lịch sử ban đầu giống nhau. Đưa câu giống nhau qua transcript stub và endpoint Chat, xen kẽ cold/warm. Ghép trace transport với Router, READ, Spring, Gemini/Gateway, evidence và final authorization. Với playback, ghi mốc byte đầu, ACK khi loa bắt đầu và underrun. Bằng chứng hiện có chưa quy được khác biệt cùng câu hỏi cho tầng con nào, nên chưa sửa đường Chat.

## Phương án tích hợp sau nghiệm thu live

- Ưu tiên **một HTTP PCM stream cho toàn bộ text đã được kiểm chứng và công bố**. Dùng Gateway hiện tại, tái sử dụng quota/lease theo tài khoản, giới hạn đồng thời, timeout, cancellation, circuit breaker và telemetry. Speechify có profile riêng với Edge, STT và Gemini. TTS lỗi vẫn giữ text và proposal.
- **Web.** AudioWorklet sẵn có dùng để thu mic. Phase B cần sink PCM riêng, giới hạn buffer, đồng bộ tốc độ 24 kHz với audio context và ghi underrun. Web hiện gọi `decodeAudioData` trên một đoạn hoàn chỉnh. MP3/Opus streaming cần bộ giải mã hoặc container phù hợp và thử từng thiết bị. [Web source](../frontend-web/src/modules/ai-assistant/voice/webVoice.tsx#L32) · [decodeAudioData](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData) · [AudioWorklet](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet)
- **Mobile.** Kiểm thử MP3 progressive qua URL nội bộ được cấp quyền nếu Expo player đọc được trước khi response kết thúc, vẫn dùng WebSocket Voice cho control và generation. Nếu thiết bị chỉ phát file hoàn chỉnh, kiểm thử adapter phát đoạn kín. Ưu tiên tổng hợp một lần nếu có thể đóng gói lại stream. Nếu phải tổng hợp từng đoạn, dùng khoảng 10–15 từ cho đoạn đầu và 25–30 từ cho các đoạn sau, tránh cắt giữa số/ngày/tên, giới hạn queue và giữ đoạn hợp lệ khi đoạn kế tiếp lỗi. Expo Go/iOS/Android chưa được kiểm chứng. [Mobile source](../frontend-app/src/modules/ai-assistant/voice/NativeVoiceScreen.tsx#L118) · [Expo Audio](https://docs.expo.dev/versions/latest/sdk/audio/)
- Giữ chặn lượt mới trong STT/Chat. Khi text đã công bố, barge-in hủy stream và loại chunk cũ theo generation, giữ pre-roll của lượt mới. Đo AEC với loa thật. Rollback qua provider `edge` hoặc tắt TTS và giữ text. Fallback sang Edge chỉ có khi được cấu hình cho phép.

## Kế hoạch xin duyệt live Phase A

| Nhóm | Kết nối | Ký tự input |
| --- | ---: | ---: |
| Bốn giọng với cùng câu mở đầu | 4 | 96 |
| Tiền, tỷ lệ, ngày và tên ngân hàng | 4 | 307 |
| Bài 47/107/203 từ | 3 | 1.595 |
| Lượt liên tiếp trên cùng HTTP client | 4 | 307 |
| Hủy rồi gọi lại | 2 | 922 |
| WebSocket một câu ngắn, nếu workspace hỗ trợ | 1 | 24 |
| **Tổng dự kiến** | **17–18** | **3.227–3.251** |

Đề xuất trần **20 kết nối**, gồm lỗi và reconnect. Script chạy tuần tự, giãn ít nhất 1,1 giây, không retry hoặc redirect và dừng 401/402/403/429. Hai kết nối dưới trần chưa được phân bổ. Nếu phải chia đợt, cộng sổ lượt trước khi chạy tiếp. Ca WebSocket chỉ dùng một câu để tránh phát sinh nhiều synthesis billable trên cùng kết nối. Nếu quy đổi theo Starter công khai thì 3.251 ký tự khoảng **0,049 USD**. Credit thực tế chưa đo.

Chấm live bằng cách nghe WAV, đối chiếu số tiền, phần trăm, ngày, tên và nội dung cuối; lưu first byte, tổng thời gian, duration, byte count và usage. So Edge cùng mạng, văn bản và điểm đo nếu được duyệt đối chứng riêng. Phase B còn cần 10 lượt phát liên tiếp trong một phiên, hai phiên đồng thời, barge-in khi chờ và đang phát, phục hồi sau lỗi, kiểm lease/socket, text giữ nguyên và regression Chat. Mục tiêu text → byte đầu dưới 1 giây và text → loa dưới 1,5 giây sẽ đo trên Web/Mobile thật.

Các file mới gồm [probe](../tests/finai-voice/speechify_probe.py), [bộ kiểm thử](../tests/finai-voice/test_speechify_probe.py) và báo cáo này. Đợt này không tạo tài nguyên Docker tạm.
