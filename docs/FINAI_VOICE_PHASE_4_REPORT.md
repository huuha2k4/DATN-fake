# FinAI Voice Phase 4 — Báo cáo nghiệm thu

**CONDITIONAL PASS cho phát triển có kiểm soát.** Hai chế độ đã được triển khai. Chromium chạy qua Voice WebSocket trên Docker clone. Ma trận nghiệp vụ từ biên Voice Chat đạt **8/12 READ và 13/14 WRITE**. Mobile đã có màn hình riêng và bundle Android/iOS. Nghiệm thu trên thiết bị và năm ca nghiệp vụ chưa đạt vẫn là điều kiện trước khi mở rộng sử dụng.

## Hành vi đã triển khai

| Chế độ | Web | Mobile |
| --- | --- | --- |
| Voice Input | Chuyển transcript nguyên văn vào ô Chat. Người dùng sửa và bấm gửi theo luồng Chat hiện có. | Mở màn ghi âm, nhận transcript rồi trả về ô Chat để người dùng sửa. |
| Voice Conversation | Hai cột gồm điều khiển Voice và nội dung Chat. Lịch sử, kết quả tài chính và thẻ proposal dùng giao diện Chat hiện tại. | Màn hình riêng có điều khiển microphone, ngắt lời và kết thúc. Kết quả, transcript và thẻ proposal hiển thị trong màn này. Có nút quay về bàn phím. |

Spring cấp ticket một lần, gắn mục đích `input` hoặc `conversation`. Python kiểm mode khi dùng ticket. Input không được bind Chat. Conversation dùng lại conversation, revision, normalization, evidence, receipt và quyền của Chat V2. Có khóa các thế hệ audio theo lượt, yêu cầu ticket mới khi kết nối lại, và dừng microphone khi đóng màn hình hoặc đưa ứng dụng ra nền.

Voice WRITE chỉ công bố proposal PENDING. Người dùng phải thao tác với thẻ proposal hiện có nếu muốn xác nhận. Câu trả lời văn bản được lưu và trả trước khi phát âm thanh. TTS lỗi giữ text và proposal. Client có buffer audio giới hạn và bắt đầu phát sau `play.completed`. Lựa chọn này dùng chung được MP3 trên hai client nhưng cộng thời gian đợi hoàn tất audio vào độ trễ nghe thấy.

## Kết quả kiểm thử

| Hạng mục | Kết quả và phạm vi |
| --- | --- |
| Chromium qua WebSocket và clone | Đạt xử lý từ chối quyền microphone, Input điền bản nháp có thể chỉnh sửa, không tự gửi, Conversation trả text và phát MP3 fixture, ngắt, kết nối lại sau khi socket đóng, bố cục hẹp. Ca proposal hiển thị thẻ xác nhận thủ công khi TTS được giả lập lỗi. Audio đầu vào dùng WAV synthetic qua AudioWorklet và Silero thật. |
| WebSocket và quyền | Đạt tách mode, ticket replay bị từ chối, kiểm Origin mặc định, 2 socket được nhận và socket thứ 3 bị từ chối, conversation của tài khoản khác bị từ chối. |
| Client Web/Mobile | Web build thành công. 7/7 test Node, gồm đồng nhất transport, PCM framing, endpoint, Input không bind và bỏ chunk thuộc lượt cũ. |
| Python | 268 PASS, 14 skip. Skip gồm ca opt-in provider live và fixture legacy/analytics ngoài đợt chạy. |
| Spring | 55/55, gồm FinAI, session realtime và OCR input. Không gọi xác nhận WRITE. |
| Mobile | TypeScript và bundle JavaScript Android/iOS. Component chạy qua React Native Web đã hiển thị và báo từ chối quyền microphone từ fixture. Chưa có thiết bị hoặc giả lập native để đo quyền microphone, speaker, reconnect qua đổi mạng, cancellation và AEC trên OS thật. |
| Provider | 0 lượt Groq, Gemini hoặc Edge TTS thật. |
| Parity | AI image `23c440b4573a343bddd059b225762a430dc59f17e60db144d99cb36559c319b5`, ba hash source Voice khớp workspace. Spring JAR SHA-256 `c137c673fa49ab84ac0bdd192538c1541f16274de9e5edf86a82268a9aaede6a` khớp workspace. Python/Spring không dùng source bind mount. |

## PostgreSQL và nghiệp vụ

Dùng PostgreSQL/Redis riêng, dựng từ seed demo synthetic hiện có của Finora. Clone có 22 người dùng và 6.036 giao dịch. Không sao chép secret hoặc dữ liệu người dùng thật. So sánh dấu vân tay của chín bảng nghiệp vụ trước và sau ma trận. Kết quả giống nhau. Các ca WRITE chỉ tạo proposal trong clone.

[Ma trận 26 tool, câu hỏi, SQL oracle và kết quả](FINAI_VOICE_PHASE_4_TOOL_MATRIX.md) chấm cả nội dung trả lời, không dựa vào HTTP 200. Bốn lượt bổ sung cùng conversation kiểm chuyển nhóm → cá nhân, phủ định/đính chính, và câu hỏi tiếp nối về thời gian. Tiền dạng “ba lăm nghìn” được kiểm qua preview. Regression Phase 3 kiểm tên ví phát âm gần đúng với ứng viên được phép. Ma trận lần này dùng transcript tại biên Voice Chat nội bộ để lượng hóa từng tool. Các ca Chromium dùng WebSocket và WAV, với phạm vi nghiệp vụ nhỏ hơn.

| Ca chưa đạt | Bằng chứng |
| --- | --- |
| `get_categories` | HTTP 502, trace chưa thấy lời gọi READ. Chưa đủ bằng chứng quy lỗi cho model hoặc Router. |
| `get_debts` | Tổng nợ phải trả trùng SQL. Phản hồi thiếu khoản nợ cụ thể dù người dùng yêu cầu liệt kê. |
| `get_schedules` | Có số lượng lịch. Phản hồi thiếu dòng lịch cụ thể đã yêu cầu. |
| `get_spending_profile` | Có lời gọi READ rồi HTTP 502. Chưa chốt oracle số học riêng cho profile. |
| `create_child_spend` | Cụm chỉ ví trẻ và tên nhóm đi vào nhánh hỏi nguồn chi nhóm. Không sinh proposal. |

Sửa một lỗi tại lớp chuẩn hóa Voice. “Từ” trong “từ ví” hoặc “từ quỹ” từng bị nhận là từ chỉ số “tư”, làm phát sinh hỏi lại đơn vị ở WRITE. Test đối chứng giữ hành vi làm rõ số tiền không có đơn vị. Các lỗi nghiệp vụ trong bảng được ghi nhận để xử lý theo bằng chứng, mọi thay đổi đợt này tập trung ở client và biên Voice.

## Ảnh từ bản chạy

- [Web Voice Conversation](finai-voice-phase-4/web-voice-conversation.png)
- [Web Voice Input với bản nháp](finai-voice-phase-4/web-voice-input.png)
- [Web proposal PENDING khi TTS lỗi](finai-voice-phase-4/web-voice-proposal.png)
- [Web ở viewport điện thoại](finai-voice-phase-4/web-voice-narrow.png)
- [Màn hình Mobile từ component React Native chạy trên trình duyệt với adapter giả lập](finai-voice-phase-4/mobile-component-preview.png)

## File và cấu hình

| Khu vực | Thay đổi |
| --- | --- |
| Spring | `modules/voice/VoiceTicketController.java` thêm mục đích ticket. |
| Python | `voice_session_auth.py`, `voice_ws.py`, `voice_normalization.py`. |
| Web | `frontend-web/src/modules/ai-assistant/voice/`, `AIAssistantScreen.tsx`, `vite.config.ts`. |
| Mobile | `frontend-app/src/modules/ai-assistant/voice/`, `AiAssistantScreen.tsx`, `app.json`, `package.json`, `package-lock.json`. Dùng `expo-audio` theo SDK hiện tại. Voice được tải khi người dùng mở màn. |
| Cấu hình và test | `.env`, `.env.example`, `docker-compose.voice.local.yml`, `tests/finai-voice/*phase4*` và ca chuẩn hóa trong `test_voice_phase3.py`. |

Mặc định `FINAI_VOICE_CHAT_ENABLED=false`, `VITE_FINAI_VOICE_ENABLED=false` và `EXPO_PUBLIC_FINAI_VOICE_ENABLED=false`. Trần runtime là 2 phiên mỗi process. Edge TTS giữ tắt mặc định. Khi thử local, bật UI theo nền tảng và bật các cờ Voice tương ứng trên clone. Web cần Origin được allowlist. Bật `FINAI_VOICE_WS_ALLOW_NATIVE=true` chỉ ở môi trường phát triển kiểm soát nếu WebSocket native không gửi Origin. Ticket một lần và phiên được kiểm ở cả hai trường hợp. WebSocket live cần ingress TLS và origin đúng môi trường.

Rollback bằng cách tắt cờ UI khi build lại Web/Mobile, tắt Voice Conversation tại Spring/Python và đóng các phiên đang mở. Nếu cần tắt luôn Voice Input, tắt WebSocket Voice. Giữ nguyên conversation và proposal đã lưu. Không có schema mới.

## Điều kiện chuyển Phase 5

- Xác minh và xử lý năm ca nghiệp vụ còn đỏ trên fixture đã chốt. Mở rộng SQL oracle để kiểm các field quan trọng của preview và phân tích chi tiêu.
- Chạy Android/iOS với thiết bị hoặc giả lập phù hợp. Kiểm quyền microphone, capture, tình huống ra nền/đổi mạng, playback, AEC và barge-in thực tế.
- Phê duyệt ngân sách provider riêng trước khi đo chất lượng transcript, phản hồi, first-audio latency và độ ổn định TTS.
- Giữ trần 2 phiên đến khi có số đo 4 phiên ở Phase 5. Theo dõi CPU, RAM, latency Chat, connection pool và kiểm giới hạn phát hành trước khi tăng.
- Chạy nghiệm thu ingress HTTPS/WSS, cấu hình origin native và rollback trên môi trường phát hành dự kiến.

Đã dọn 7 container, 2 network, 3 image tạm, hai tiến trình frontend và WAV/MP3 synthetic của project kiểm thử. Kiểm tra lại không còn tài nguyên Docker mang nhãn của đợt chạy.

Không migration, không Confirm, không commit, không deploy, không tác động stack chính. Đợt này chưa đủ bằng chứng để mở Voice production.
