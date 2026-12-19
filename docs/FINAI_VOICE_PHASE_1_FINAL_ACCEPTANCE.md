# FinAI Voice Phase 1 – Kết quả nghiệm thu cuối

**CONDITIONAL PASS. Groq STT đạt 5/5 lượt thật. Edge TTS chưa đạt điều kiện mở mặc định.** Cổng Chat văn bản vẫn đạt. Không có thay đổi ở adapter đang chạy, FinAI Chat V2, OCR, frontend, dữ liệu hay môi trường production trong đợt này.

## Groq STT – PASS

Đọc `.env` từ đĩa. Có đủ năm key khác nhau, mapping đủ năm alias và năm quota group có `verified: true` do người dùng cấu hình. Bộ kiểm tra chỉ xác nhận schema và cờ xác minh; không tự chứng nhận các tổ chức độc lập hoặc sửa hạn mức.

Cả năm lượt gọi qua `GroqSTT` và Gateway trên Redis clone, dùng cùng WAV tổng hợp tiếng Việt PCM16 mono 16 kHz, **5,547 giây**. Mẫu tạo cục bộ bằng eSpeak NG và chuyển về WAV bằng FFmpeg. Giữ `whisper-large-v3`, `language=vi`, `temperature=0`, prompt 218 token đã kiểm mã SHA-256. Chỉ phát một attempt với mỗi alias, không retry.

| Alias | Elapsed adapter trước release (ms) | Provider (ms) | Kết quả |
|---|---:|---:|---|
| key_1 | 859 | 843 | PASS |
| key_2 | 672 | 672 | PASS |
| key_3 | 687 | 687 | PASS |
| key_4 | 453 | 453 | PASS |
| key_5 | 797 | 797 | PASS |

Năm transcript giống nhau, gồm nguyên văn “Hôm qua tôi mua phở hết 35 nghìn đồng. À nhầm, chỉ hỏi thôi.” Có khoảng trắng đầu do provider trả về. Duration Groq khớp duration adapter ở cả năm lượt. Redis giữ debit **1 request và 10.000 ms dự phòng** cho từng group sau lượt đã gửi, còn inflight trở về **0**. Khoản dự phòng 10 giây là chính sách Gateway, không phải duration bản ghi. Telemetry ghi alias, group, kết quả, attempt, queue time và provider time. Số liệu của một audio synthetic dùng để nghiệm thu đường truyền, không đại diện chất lượng với giọng người dùng.

## Edge TTS – So sánh nguyên bản và adapter

Cả hai nhánh chạy tuần tự trong cùng image Docker và cùng mạng clone, với `edge-tts 7.4.2`, `aiohttp 3.14.5`, Python 3.10.22 và OpenSSL 3.5.7. Cùng câu đọc synthetic và prosody mặc định, connect timeout 3 giây, first-audio timeout 6 giây, idle 4 giây, deadline 15 giây, `max_retries=0`. Nhánh nguyên bản gọi trực tiếp `edge_tts.Communicate.stream()` và chỉ gắn bộ đếm kết nối để giữ ngân sách. Nhánh adapter dùng Gateway, connector giới hạn kết nối và circuit breaker hiện có. Trình tự hai nhánh được đảo giữa các cặp.


| Nhánh | Vòng | Giọng | Kết quả | Tổng tới khi lỗi (ms) |
|---|---:|---|---|---:|
| original | 1 | Hoài My | first_audio_timeout | 6007 |
| adapter | 1 | Hoài My | websocket_closed_before_audio | 2867 |
| adapter | 1 | Nam Minh | websocket_closed_before_audio | 2974 |
| original | 1 | Nam Minh | websocket_closed_before_audio | 3094 |
| adapter | 2 | Hoài My | websocket_closed_before_audio | 2795 |
| original | 2 | Hoài My | websocket_closed_before_audio | 3081 |
| original | 2 | Nam Minh | websocket_closed_before_audio | 2799 |
| original | 3 | Hoài My | websocket_closed_before_audio | 2757 |
| original | 3 | Nam Minh | websocket_closed_before_audio | 2864 |
| adapter | 2 | Nam Minh | websocket_closed_before_audio | 2960 |
| adapter | 3 | Hoài My | websocket_closed_before_audio | 2913 |
| adapter | 3 | Nam Minh | websocket_closed_before_audio | 2759 |

- Sáu kết nối nguyên bản và sáu kết nối adapter, **12/12 kết nối đã dùng**, **0 reconnect**. Cả hai nhánh đều thử mỗi giọng ba kết nối. Adapter từ chối ba yêu cầu khi mạch mở ở loạt xen kẽ đầu. Ba lượt tương ứng chỉ được gửi tiếp sau khi hết cooldown hiện hành, nên không dùng các lượt sau để so chênh lệch độ trễ theo cặp. Không reset breaker hoặc tăng timeout.
- **0/6 MP3 thành công ở mỗi nhánh**. Không có first-audio latency để báo cáo cho loạt này. Total trong bảng là thời gian kết thúc lỗi. Ở các đợt trước Nam Minh đã tạo MP3 phát được, cho thấy kết quả Edge biến động theo lượt thử.
- **Khoanh vùng**. Mười một kết nối báo `ConnectionClosedBeforeAudio`, nghĩa là phiên WebSocket đã mở nhưng kết thúc trước byte audio đầu theo SDK. Một lượt nguyên bản không nhận audio trước hạn 6 giây. DNS và TCP/TLS không phải điểm thất bại của các lượt adapter: thời gian connect được ghi riêng và tất cả qua bước này. Không có dấu hiệu chặn reconnect làm hỏng lần kết nối đầu. Lỗi tái hiện cả khi bỏ lớp adapter, do đó chưa có bằng chứng adapter là nguyên nhân. Hai nhánh cùng dùng một thư viện và một dịch vụ, nên dữ liệu này chưa tách được nguyên nhân nội bộ của Edge, đường truyền WebSocket hoặc phần protocol trong SDK. [Mã nguồn xử lý đóng WebSocket của edge-tts 7.4.2](https://github.com/rany2/edge-tts/blob/7.4.2/src/edge_tts/communicate.py)

## Chat văn bản và hồi quy

**322 test + 62 subtest đạt** trong container kiểm thử. Có thêm một test tạm trong harness nghiệm thu: gọi API Chat nội bộ với Agent giả lập, nhận text HTTP 200, sau đó ép Edge đóng WebSocket. Text đã trả vẫn nguyên vẹn, không có proposal và lease TTS về 0. Phase 1 chưa có caller Voice tích hợp. Khi tích hợp sau này, gửi và giữ text trước khi khởi động TTS; TTS lỗi chỉ cập nhật trạng thái phát âm. Với Edge chưa ổn định, giữ TTS tắt mặc định và giữ nguyên breaker. Đợt này không còn ngân sách kết nối Edge.

Đã dọn Redis clone, network, image kiểm thử và WAV synthetic. Giữ kết quả chấm đã lọc trong `backend/target/voicep1-close`. Không sửa cấu hình runtime, mã ứng dụng hoặc production. Không commit, deploy hoặc triển khai VAD, WebSocket Voice hay giao diện.
