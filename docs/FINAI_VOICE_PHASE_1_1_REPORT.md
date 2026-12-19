# FinAI Voice Phase 1.1 – Nghiệm thu provider thật

**CONDITIONAL PASS.** Đã xác minh cấu hình key có đủ và Compose chuyển đúng phạm vi. Groq live chưa được phép chạy vì thiếu xác nhận quota. Edge Nam Minh cho MP3 giải mã được trên Windows và Docker. Hoài My chưa có lượt thành công trong ngân sách này.

## Groq

- Đọc lại `D:/DATN/.env` sau khi người dùng lưu. Có **5/5 key đánh số, cả 5 khác nhau**. Có mapping đủ 5 alias tới 5 nhóm. Tất cả nhóm được tham chiếu đều có record quota và 5 trường số nguyên dương `rpm`, `rpd`, `ash`, `asd`, `concurrency` đều hợp lệ.
- Cả **5/5 record đều thiếu `verified: true`**. Chưa có bằng chứng rằng năm nhóm cấu hình tương ứng với năm miền quota độc lập thực tế. Không tự thay cờ hoặc dùng key để suy ra quota. Nếu các key cùng một miền quota, đưa các alias về chung một nhóm trước khi đánh dấu quota đã xác minh.
- Đã render Compose local và demo overlay trong subprocess, so sánh giá trị ngay trong bộ nhớ và chỉ in kết quả boolean. Cả hai YAML đưa đúng key, mapping và quota vào Python AI Service. Không có biến key đánh số ở các service khác.
- **0/5 request Groq thật**. Chưa có transcript, latency, reservation/release live hoặc telemetry live của Groq ở đợt này. Smoke harness hiện yêu cầu `--wav` chứa audio synthetic tiếng Việt và dùng lại cùng byte audio khi gọi qua Gateway. Giữ nguyên adapter, model và prompt.

## Edge TTS

Toàn bộ các lượt dùng cùng câu synthetic, cấu hình timeout cũ và adapter có giới hạn một kết nối. Windows và Docker cùng dùng `edge-tts 7.4.2`, `aiohttp 3.14.5`. Windows dùng Python 3.10.11/OpenSSL 1.1.1t, Docker dùng Python 3.10.22/OpenSSL 3.5.7. Kết quả cho thấy lỗi không chỉ xảy ra ở Docker.

| Lượt | Môi trường | Giọng | DNS / connect (ms) | First audio (ms) | Tổng (ms) | Bytes | Kết quả |
|---|---|---|---:|---:|---:|---:|---|
| 1 | Windows | Hoài My | 16 / 172 | — | 2.969 | 0 | Kết nối xong, thất bại trước audio ở giai đoạn WebSocket. |
| 2 | Windows | Nam Minh | 0 / 156 | — | 2.766 | 0 | Kết nối xong, thất bại trước audio ở giai đoạn WebSocket. |
| 3 | Docker | Hoài My | 7 / 171 | — | 2.950 | 0 | Kết nối xong, thất bại trước audio ở giai đoạn WebSocket. |
| 4 | Docker | Nam Minh | 3 / 182 | 5.450 | 6.139 | 18.000 | MP3 giải mã được, 3.000 ms PCM có tín hiệu. |
| 5 | Windows | Nam Minh | 0 / 266 | 954 | 1.266 | 18.000 | MP3 giải mã được, 3.000 ms PCM có tín hiệu. |
| 6 | Docker | Hoài My | 13 / 186 | — | 3.055 | 0 | `ConnectionClosedBeforeAudio`, WebSocket đóng trước khi nhận audio. |

Cột connect đo từ connector vào đến khi TCP/TLS sẵn sàng, bao gồm DNS. First audio và tổng tính từ khi gọi adapter. Các lượt lỗi ghi thời gian kết thúc lỗi. Cả 6 lượt chỉ mở một kết nối/lượt, không có reconnect phát sinh hay bị chặn. FFmpeg giải mã MP3 trong bộ nhớ bằng fixture synthetic, không ghi file âm thanh.

**Khoanh vùng.** Ở lượt Hoài My cuối, lỗi là thư viện nhận thấy stream WebSocket đóng trước byte audio đầu, sau khi đã qua DNS và TCP/TLS. Mốc khoảng 3 giây không phải connect timeout ở lượt này. Ba lỗi ban đầu trong đợt chẩn đoán có cùng vị trí trước audio, nhưng chưa có tên ngoại lệ chi tiết nên không quy cả ba về cùng nguyên nhân. Không thấy HTTP 403 hoặc bằng chứng nhánh DRM reconnect đã chạy. Connector cho một kết nối là đủ ở cả hai lượt Nam Minh tạo MP3. Chưa xác định nguyên nhân phía dịch vụ làm WebSocket đóng, hoặc Hoài My có hồi phục ở thời điểm khác hay không. [Mã xử lý đóng stream của edge-tts 7.4.2](https://github.com/rany2/edge-tts/blob/7.4.2/src/edge_tts/communicate.py)

## Thay đổi và kiểm thử

- `voice_tts.py` bổ sung stage và thời gian DNS/kết nối, số kết nối/reconnect bị chặn, mã HTTP số khi có và mã lỗi cố định cho TLS, DNS, timeout, WebSocket hoặc stream audio. Không ghi nội dung ngoại lệ, raw response, key hoặc văn bản TTS. Giữ nguyên timeout, concurrency và giới hạn reconnect.
- `tests/finai-voice/smoke_voice.py` hỗ trợ chọn một giọng để kiểm soát ngân sách, giải mã MP3 trong bộ nhớ và yêu cầu WAV synthetic truyền rõ khi chạy Groq. `test_voice_phase1.py` thêm test phân loại lỗi an toàn và chặn kết nối thứ hai.
- Unit Voice và Redis đa tiến trình **26/26 đạt**. Hồi quy Linux **321 test + 62 subtest đạt**, gồm Voice, Gateway, Chat, ca quota OCR và Redis đa tiến trình.
- Không thay đổi `.env`, luồng Chat V2, logic Gateway quota, Web/Mobile hay production. Không triển khai VAD, Voice WebSocket hoặc Voice UI.

## Điểm còn mở

Xác minh và ghi cờ quota của Groq theo từng miền đã kiểm chứng rồi mới chạy tối đa 5 lượt live đã duyệt. Edge đã dùng đủ **6/6 lượt** bổ sung. Chưa thể nghiệm thu Hoài My hoặc độ ổn định provider, nên dừng gọi Edge ở đây.

Đã dọn Redis clone, network và image chẩn đoán theo nhãn. Giữ lại kết quả đo đã lọc trong backend/target/voicep11. Không commit hoặc deploy.
