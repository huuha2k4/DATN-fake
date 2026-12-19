# Chẩn đoán Edge TTS trên FinAI Voice

**Kết quả.** Nam Minh tạo được MP3 qua Gateway và đã được đặt làm giọng mặc định trong cấu hình local. Chromium phát hết MP3 qua Voice Playback trong kiểm thử tích hợp. Hoài My vẫn lỗi ở upstream. Chưa kiểm tra loa của người dùng trong phiên đăng nhập thật.

## Nguyên nhân

Log của stack trước sửa ghi `websocket_closed_before_audio`, 0 byte audio và tổng thời gian 6.072 ms cho giọng mặc định Hoài My. Probe Windows Python, Docker Python và Gateway đều tái hiện. Edge chấp nhận WebSocket rồi đóng mã 1000 trước byte audio đầu tiên. Hai probe native có `turn.start` và `response`. Bằng chứng xác định giai đoạn lỗi ở đường cấp audio của Edge. Nguyên nhân dịch vụ xử lý khác nhau giữa hai giọng chưa được xác minh.

Adapter dùng `max(2, settings.attempts)`, cho phép mở lượt thứ hai dù cấu hình một attempt. Đã sửa để tuân theo giới hạn. Telemetry bổ sung attempt, trạng thái retry và mã đóng WebSocket dạng số khi SDK cung cấp. Connector tiếp tục hạn chế reconnect. Log không ghi nội dung, credential, URL đầy đủ hoặc raw response. Test mới kiểm tra đúng một attempt khi Edge đóng mã 1000.

Chuyển `FINAI_TTS_DEFAULT_VOICE=vi-VN-NamMinhNeural` trong `.env` local và nạp lại riêng service Python. Hai giọng vẫn thuộc allowlist. Container chạy với TTS, Voice WebSocket và Voice Chat đều bật. Redis admission của stack đã khởi tạo và có lịch sử lỗi breaker. Probe kiểm tra qua namespace Redis riêng. Lần preflight ở namespace mới chưa khởi tạo trả lỗi admission và thực hiện 0 dispatch. Namespace probe được khởi tạo trước lần gọi thật rồi được dọn theo đúng key.

## Phiên bản và kết quả Edge

| Môi trường | Python | OpenSSL | edge-tts | aiohttp |
| --- | --- | --- | --- | --- |
| Windows | 3.10.11 | 1.1.1t | 7.4.2 | 3.14.5 |
| Docker | 3.10.22 | 3.5.7 | 7.4.2 | 3.14.5 |

SDK kết nối WSS tới `speech.platform.bing.com/consumer/speech/synthesize/readaloud/edge/v1`, gửi cấu hình và SSML, nhận sự kiện điều khiển và frame MP3. Release 7.4.2 là bản mới nhất đã đối chiếu và có bản sửa quyền sở hữu connector. Issue #512 mô tả hiện tượng đóng trước audio. Issue #490 ghi nhận HTTP 403 và thay đổi DRM trong quá khứ. Probe đợt này nâng cấp WebSocket thành công và không gặp HTTP 403 từ Edge. [Releases](https://github.com/rany2/edge-tts/releases) · [7.4.2](https://github.com/rany2/edge-tts/releases/tag/7.4.2) · [#512](https://github.com/rany2/edge-tts/issues/512) · [#490](https://github.com/rany2/edge-tts/issues/490)

Cùng câu “Xin chào, đây là bản kiểm tra giọng nói FinAI.” Mỗi ô dùng đúng một kết nối thật. CLI chạy entrypoint chính thức, hai yêu cầu reconnect bị chặn trước khi kết nối. Tổng 8 dispatch. TTFA đo đến byte audio đầu tiên.

| Môi trường | Giọng | Upgrade | TTFA | Tổng | Kết quả |
| --- | --- | ---: | ---: | ---: | --- |
| Windows CLI | Hoài My | 484 ms | — | 4.047 ms | 0 byte, reconnect bị chặn |
| Windows CLI | Nam Minh | 391 ms | — | 3.859 ms | 0 byte, reconnect bị chặn |
| Windows Python | Hoài My | 406 ms | — | 2.906 ms | Đóng trước audio, mã 1000 |
| Windows Python | Nam Minh | 407 ms | 3.313 ms | 3.954 ms | 22.320 byte |
| Docker Python | Hoài My | 475 ms | — | 3.012 ms | Đóng trước audio, mã 1000 |
| Docker Python | Nam Minh | 363 ms | 552 ms | 765 ms | 22.320 byte |
| Docker FinAI Gateway | Hoài My | 401 ms | — | 2.899 ms | Đóng trước audio, mã 1000 |
| Docker FinAI Gateway | Nam Minh | 422 ms | 577 ms | 829 ms | 22.320 byte |

Probe Gateway Nam Minh ghi 2 ms hàng chờ, 39 ms DNS, 205 ms kết nối TCP/TLS và 571 ms đến audio đầu tiên tính sau admission. Config local giới hạn connect 3 giây, first audio 12 giây, idle 8 giây, deadline 25 giây và 2 request đồng thời. Dữ liệu chỉ có một mẫu mỗi ô. Nam Minh vẫn có một lượt CLI không ra audio. Không gọi Groq hay Gemini.

## Kiểm chứng playback

- Test FastAPI chạy WebSocket FinAI, auth và Chat fixture cùng stub truyền MP3 thật từ Edge qua adapter. Text đi trước audio. Chuỗi frame có format MP3, ghép đúng 22.320 byte và kết thúc bằng `play.completed`.
- Chromium chạy Web transport và audio class từ source với chuỗi sự kiện thu từ test trên. Sau thao tác bấm nút, AudioContext ở trạng thái running với chính sách autoplay mặc định. `decodeAudioData` giải mã 3,72 giây, tín hiệu ra đỉnh 0,627 và callback phát xong sau 3.721 ms. Đường này truyền MP3 qua Base64 trong WebSocket và giải mã trực tiếp, không dùng MIME header của response HTTP.
- Khi fixture phát hiện tiếng nói mới, WebSocket gửi `play.stop`, bỏ output cũ chưa hoàn tất và giữ transcript mới với generation mới. Provider lỗi thì client vẫn nhận text và sự kiện `play.unavailable`. Chưa đo AEC trong phòng thật, loa vật lý hay nghiệm thu playback Mobile. Lượt nói có câu trả lời dài hơn 600 ký tự vẫn chịu giới hạn hiện hành của adapter.
- Docker regression Voice đạt 121 test và 28 subtest với Redis cô lập. Kiểm thử giao thức Web/Mobile đạt 7/7. Đã dọn container và network kiểm thử. Web local HTTP 200 và WebSocket qua Nginx từ chối handshake không có ticket theo dự kiến.

## Thử và rollback local

Stack được giữ tại [Finora AI Assistant](http://localhost:1116/ai-assistant). Mở một phiên Trò chuyện Voice mới để thử Nam Minh. Muốn đổi lại giọng, cập nhật `FINAI_TTS_DEFAULT_VOICE` trong `.env` rồi chạy `docker compose up -d --no-deps --no-build pfm-ai-service`. Lỗi upstream của Hoài My có thể tái hiện khi đổi lại giọng này.
