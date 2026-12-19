# FinAI Voice — Phát theo đoạn và điều phối lượt nói

**Kết luận nghiệm thu.** Bản local đã hỗ trợ phát theo đoạn và đạt kiểm thử offline. Tốc độ và tỷ lệ thành công của Edge trên chuỗi 10 lượt thật, khả năng chống vọng loa trên thiết bị thật và playback của Expo trên Android/iOS vẫn cần nghiệm thu.

## Hai lượt thật trước sửa trên cùng WebSocket

| Thời điểm giờ Việt Nam | STT | Chat V2 | Công bố | Gateway | Edge |
| --- | ---: | ---: | ---: | ---: | --- |
| 21:06:52 đến 21:07:06 | 1.572 ms | 13.091 ms | 11 ms | 2 ms hàng chờ | Byte đầu 572 ms, hoàn tất 917 ms, 61.632 byte |
| 21:07:22 đến 21:07:42 | 1.341 ms | 7.649 ms | 8 ms | 2 ms hàng chờ | Kết nối 208 ms, 0 byte, `first_audio_timeout` sau 12.004 ms |

Cả hai lượt đều công bố text. Lượt hai đã qua admission và mở kết nối Edge, nên lần mất tiếng này dừng ở giai đoạn đợi byte audio đầu tiên, trước playback và sau Gateway. Log cũ ghi socket đóng sau khi hoàn tất hai dispatch STT và không có lượt rơi khỏi hàng đợi. Một phiên trước đó đóng khi Chat lượt hai chưa công bố, khác với sự cố Edge của phiên này. Các probe này đã có sẵn từ lúc người dùng thử giao diện. Đợt triển khai không tự gọi Groq, Gemini hoặc Edge thật.

Trước sửa, Web/Mobile chỉ gọi player khi thấy `play.completed`. Ngoài thời gian Edge chờ audio đầu, frontend còn chờ đến byte cuối của cả câu. Writer cũng chỉ lên lịch TTS nếu hàng đợi và các tác vụ khác đều rỗng. Điều này có thể khiến câu trả lời đã công bố bị bỏ qua audio khi hội thoại gối lượt. Không gán lần Edge timeout ở bảng trên cho điều kiện lịch này.

## Luồng phát và giới hạn

- Sau khi Chat đã lưu và công bố, Gateway Voice dùng đúng nội dung đã được kiểm quyền. Câu ngắn dùng một request. Câu dài ưu tiên cụm đầu khoảng 13 từ và cụm sau khoảng 28 từ. Điểm cắt dựa vào dấu câu hoặc xuống dòng, tránh tách cụm số tại dấu thập phân, ngày tháng hoặc chỗ viết tắt dạng chữ hoa. Giới hạn bốn đoạn và 600 ký tự mỗi đoạn theo cấu hình adapter. Nếu không tìm được ranh giới đáp ứng giới hạn, vẫn giữ text và báo audio không sẵn sàng.
- Web và Mobile thương lượng khả năng phát theo đoạn trên WebSocket. Server gửi MP3 hoàn chỉnh của đoạn đầu, rồi tổng hợp đoạn kế tiếp trong khi client phát. Client giữ tối đa một đoạn chờ, gửi ACK theo thứ tự và chỉ chạy một player. Server chỉ mở thêm tổng hợp khi còn chỗ trong buffer. Các bản client cũ vẫn dùng sự kiện kết thúc luồng kiểu cũ.
- State phía server giữ một turn từ VAD end qua STT, Chat và công bố. PCM đến trong lúc xử lý vẫn được kiểm tra framing và thứ tự rồi bỏ qua, không vào VAD hoặc STT. Phát hiện giọng nói sau khi công bố text có thể hủy TTS ngay từ lúc chờ byte đầu. Lượt mới giữ pre-roll, còn dữ liệu của generation cũ bị loại bỏ.
- Mỗi synthesis dùng deadline riêng, bị giới hạn thêm bởi deadline của lượt và tuổi phiên. Gateway vẫn áp dụng quota, concurrency, cooldown, circuit breaker và giới hạn attempt. Nếu một đoạn lỗi, hệ thống hủy phần còn lại của audio và quay về lắng nghe. Text và proposal đã lưu vẫn có thể đọc và cần xác nhận thủ công như trước.
- Server ghi mã trace cục bộ, VAD end, thời gian STT/Chat/công bố, thời gian tổng hợp, lần bắt đầu/kết thúc phát, thời gian giữa hai đoạn, underrun, số kết nối và số lease cục bộ trước/sau. Độ trễ hủy playback được đo bằng thời gian khứ hồi từ server phát lệnh dừng đến client gọi dừng player và gửi ACK. Telemetry không lưu nội dung câu trả lời, transcript, audio, credential hoặc session ID nghiệp vụ. Thiết bị thực có thể báo thời điểm bắt đầu ở callback trình phát, gần đúng với lúc loa phát.

## Streaming trực tiếp và phương án hiện tại

Streaming MP3 trực tiếp từ một kết nối Edge có lợi thế giữ một lần handshake và có thể bắt đầu sớm sau khi nhận đủ frame. Web hiện dùng `decodeAudioData`, API này cần dữ liệu file đủ để giải mã. Một phương án dùng MediaSource cần kiểm tra hỗ trợ định dạng và quản lý bộ đệm riêng. Mobile dùng Expo Audio với nguồn theo URI hoặc file và phát theo trạng thái native. Cả hai cần thêm nghiệm thu để trực tiếp nhận và phát các fragment WebSocket một cách nhất quán. [Web Audio decodeAudioData](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData) · [MediaSource](https://developer.mozilla.org/en-US/docs/Web/API/MediaSource) · [Expo Audio SDK 58](https://docs.expo.dev/versions/v58.0.0/sdk/audio/)

Phát theo đoạn dùng được decoder của cả hai client với clip MP3 hoàn chỉnh. Đổi lại, câu dài dùng 2–4 kết nối Edge tuần tự, mỗi kết nối có thể gặp lỗi riêng và góp vào quota. Nếu Edge tổng hợp đoạn sau chậm hơn thời lượng đoạn trước, người dùng vẫn có thể nghe khoảng nghỉ. Trần một tác vụ tổng hợp và một đoạn chờ giữ mức tài nguyên dự đoán được khi hai phiên Voice chạy đồng thời.

## Kiểm thử và hiệu năng

- Docker và Redis cô lập kiểm tra 10 lượt trên một socket, quyền và tuổi phiên, audio đến trong lúc xử lý, hai socket, hủy trước byte đầu và khi đang phát, lỗi một phần và lượt mới sau lỗi. Các test đọc trực tiếp active lease để đối chiếu trạng thái giữa lượt. Bộ chạy cùng regression Chat V2 Python đạt 139 test và 70 subtest. Kiểm thử giao thức Web/Mobile đạt 8 test. Mobile TypeScript và Web build đạt.
- Chromium trên bundle local, cùng MP3 fixture lấy từ đợt chẩn đoán trước. Fixture đặt mốc một đoạn sẵn sàng ở 320 ms, mốc kết thúc tổng hợp ở 720 ms. Đường cũ phát sau khoảng **735 ms**. Đường theo đoạn phát sau khoảng **342 ms**, khoảng nghỉ đo được **15 ms**, phát đủ hai clip đúng thứ tự. Đây là phép đo decoder và hàng đợi client với thời điểm cấp audio do fixture đặt. Hai đường không dùng để suy ra TTFA, tốc độ hoặc độ ổn định của Edge thật. Kết quả khi dùng tai nghe và loa ngoài cần kiểm tra riêng.
- Thiết bị Web yêu cầu echo cancellation theo cấu hình có sẵn. Kiểm thử VAD dùng fixture synthetic để xác minh lệnh ngắt lời và việc giữ âm đầu. Chưa đo tỷ lệ tự ngắt do vọng loa trên laptop hoặc Mobile thật. Nghiệm thu Mobile hiện có bằng giao thức và compiler, chưa có xác nhận loa trên Android/iOS.

## Phạm vi file

- `pfm-ai-service/voice_ws.py`, `voice_segments.py`, `voice_chat.py` và `voice_admission.py` cho trạng thái, chia đoạn, theo dõi và telemetry release.
- `frontend-web/src/modules/ai-assistant/voice/voiceTransport.ts` và `webVoice.tsx` cho hàng đợi và tín hiệu player. Bản `voiceTransport.ts` của Mobile dùng cùng giao thức, `NativeVoiceScreen.tsx` xác nhận callback từ Expo và chặn callback của player cũ.
- `tests/finai-voice/test_voice_streaming.py`, `test_voice_phase1.py`, `voice_phase4_client.test.mjs` và các fixture Spring/Voice smoke liên quan.

## Đề xuất live và local

Đề xuất tối đa **24 kết nối Edge thật**, tính cả lỗi và kết nối đã mở rồi hủy. Dùng Chat/STT fixture cho 10 lượt cơ sở với tối đa 16 kết nối, hai ca ngắt lời tối đa 3, một cặp phiên đồng thời 2 và dự phòng 3 để xác minh ca quan trọng. Giữ một attempt cho mỗi đoạn. Dừng khi bị giới hạn hoặc Edge gặp chuỗi lỗi upstream rõ ràng. Không cộng quota cũ và chưa chạy ngân sách này. Ca nghiệm thu cần ghi text-to-play, TTFA, khoảng nghỉ, lỗi và các lần AEC kích nhầm giữa Web và thiết bị Mobile thật.

Ứng dụng local chạy tại [FinAI](http://localhost:1116/ai-assistant). Tải lại trang để nạp giao thức client mới. Nếu cần vô hiệu hóa audio trong khi kiểm tra, có thể tắt cờ TTS local và nạp lại service Python. Câu trả lời text vẫn sử dụng luồng Chat V2 hiện tại.

## Đối chiếu phiên người dùng sau triển khai

Hai lượt dưới cùng trace `1a32fe263f9d`, ngày 16/12/2026, giờ Việt Nam.

| Quan sát | Lượt 1 | Lượt 2 |
| --- | ---: | ---: |
| Công bố text | 21:25:23 | 21:25:52 |
| Generation | 1 | 1 |
| Chờ Gateway | 2 ms | 2 ms |
| Inflight trong lượt | 1 | 1 |
| Inflight sau release | 0 | 0 |
| Kết nối Edge | 1 | 1 |
| TCP/TLS | 179 ms | 186 ms |
| Audio | 61.632 byte | 0 byte |
| Kết quả | Byte đầu 897 ms, tổng 1.197 ms | `ConnectionClosedBeforeAudio`, close 1000 sau 2.944 ms |

Cả hai release Redis ghi `store_completed=True`. Sau phiên, Redis có 0 lease hoạt động, breaker ghi nhận một lỗi và cooldown không mở. Lượt hai không bị Gateway từ chối, không ghi cancellation, và kết thúc trước ngưỡng đợi audio 12 giây. Adapter cấp một `Communicate` và một connector cho mỗi đoạn hoặc attempt. SDK tạo `ClientSession` trong ngữ cảnh stream, còn adapter đóng connector do nó cấp trong finally. Log phiên cũ không ghi object identity để xác nhận việc cấp phát ngoài việc đối chiếu với source và số kết nối. Generation được giữ khi không có ngắt lời, các lượt vẫn phân biệt bằng turn ID.

Lượt đầu hoàn tất audio mà không có trace ACK phát theo đoạn. Ở đường đã thương lượng chế độ chia đoạn, server chỉ hoàn tất sau ACK. Bằng chứng cho thấy phiên này đã dùng đường phát tương thích hoặc không có ACK theo đoạn. Chưa xác định lý do thương lượng ở client. Lượt hai không có audio để đưa vào queue hoặc phát, nên cả hai chế độ playback đều im lặng trong trường hợp này.

Probe có sẵn từ đợt trước với Hoài My tái hiện close 1000 sau `turn.start` và `response` ngay cả với SDK nguyên bản ngoài FinAI. Đối chứng đó dùng giọng khác, nên chưa chứng minh cùng điều kiện với lỗi Nam Minh trong phiên mới. Ma trận live mới cần hai lượt độc lập, hai lượt qua Gateway và năm lượt trên một socket FinAI, với STT/Chat synthetic và Edge thật. Lệnh trần chín dispatch bị cơ chế duyệt lệnh chặn vì ngân sách đã ghi nhận là tám. Chưa có dispatch mới từ lệnh bị chặn.

Một phiên thật tiếp theo, trace `73f0843604f5`, cho thứ tự **lỗi → thành công → lỗi** trong ba lượt đầu. Lượt 1 và 3 đều close 1000 trước audio sau 2.941 ms và 2.871 ms. Lượt 2 trả 61.632 byte, byte đầu sau 701 ms. Cả ba lượt đều mở một kết nối Edge sau 2–3 ms chờ Gateway. Đối chứng này loại trừ giả thuyết rằng cứ đến lượt thứ hai thì Gateway hoặc player không thể tiếp tục.

## Nghiệm thu live cơ chế chia đoạn

**Chưa đạt tiêu chí ba đoạn phát liên tiếp.** Phiên Web thật `76c4a7802e46` đã gửi `play.started` của đoạn 1 trong hai lượt. Edge nhận kết nối mới cho đoạn sau nhưng đóng mã 1000 trước khi gửi audio. Web đang tải bundle `AIAssistantScreen-C60Knxw8.js`. SHA-256 của file tải qua HTTP, file trong container đang chạy và file build từ workspace đều khớp `ef430ad5fe1193114a6b0757e9099b6f0cc17467bdf6caf8f331f911acfc56a5`.

Ca đối chứng dùng cùng văn bản synthetic 65 từ và 297 ký tự. Trình duyệt Chromium chạy giao diện ứng dụng thật từ stack local. WebSocket được nối tới handler FinAI thật qua cầu kiểm thử, với auth, STT và Chat synthetic để cô lập TTS. Audio của ca này đến từ Edge thật ngay trong lượt đo. Không phát fixture MP3 đã lưu.

| Đường | Đoạn | Từ | Ký tự | Giờ dispatch | TTFA | Audio | Kết quả |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| Edge nguyên văn | 1/1 | 65 | 297 | 21:34:37.827 | 5.339 ms | 101.664 byte | Tổng hợp xong sau 16.153 ms |
| Chia đoạn độc lập | 1/3 | 13 | 56 | 21:34:53.980 | 3.812 ms | 22.464 byte | Hoàn tất |
| Chia đoạn độc lập | 2/3 | 26 | 126 | 21:34:58.780 | 9.290 ms | 39.024 byte | Hoàn tất |
| Chia đoạn độc lập | 3/3 | 26 | 113 | 21:35:10.413 | — | 0 byte | Close 1000 sau 2.911 ms |
| FinAI | 1/3 | 13 | 56 | 21:35:17.440 | 747 ms | 22.464 byte | Chromium phát hết |
| FinAI | 2/3 | 26 | 126 | 21:35:18.404 | 544 ms | 39.024 byte | Chromium bắt đầu phát |
| FinAI | 3/3 | 26 | 113 | 21:35:22.185 | — | 0 byte | Close 1000 sau 3.072 ms |

Trong trace `4a3caa51f523`, trình duyệt gửi `chat.bind` với `segmentedAudio=true`, Python chấp nhận và lập kế hoạch ba đoạn cùng generation 1. Đoạn 1 đến ở 21:35:18.402 và bắt đầu phát ở 21:35:18.428, khoảng 26 ms sau khi sẵn sàng. Trình duyệt ACK `play.finished` đoạn 1 ở 21:35:22.182. Producer mở kết nối tổng hợp đoạn 3 ba mili giây sau ACK. Đoạn 2 bắt đầu phát sau đoạn 1 khoảng 16 ms. Khi đoạn 3 lỗi, Python gửi `play.unavailable`, client dừng phát đoạn 2 đang chạy. Ca thử không có `play.completed` cho toàn lượt. Redis kết thúc với 0 lease hoạt động. Lỗi đoạn 3 cũng xuất hiện ngoài FinAI với đúng nội dung, nên hàng đợi và ACK không giải thích việc đoạn 3 trả 0 byte.

Compatibility được chọn lúc bind nếu client không yêu cầu chế độ chia đoạn hoặc server không có TTS. Độ dài không chuyển một phiên đã thương lượng thành công về compatibility. Nếu không tìm được điểm cắt hợp lệ trong giới hạn, hoặc synthesis, quyền phát, ACK hay phiên hết hạn gặp lỗi, hệ thống có thể kết thúc audio. Chuỗi từ trong từng đoạn mang tính mục tiêu vì splitter ưu tiên ranh giới dấu câu. Văn bản thử đạt 13, 26 và 26 từ.

Tổng 9/9 kết nối Edge thật. Bảy kết nối trong bảng dùng tiếng Việt nguyên bản. Hai lượt kiểm tra bổ sung qua stdin bị PowerShell chuyển chữ có dấu sang ASCII, nên loại khỏi đối chiếu cùng văn bản và vẫn tính vào ngân sách. Không chạy lại khi đã hết trần. Phần telemetry bổ sung trong `voice_ws.py` ghi mode, số đoạn, số từ, ký tự, generation, dispatch, byte audio và ACK. Đã sử dụng telemetry này trong bridge live và chạy đạt 6 test Voice streaming. Service local đang phục vụ người dùng chưa restart để nạp phần log bổ sung.

## Phục hồi khi một đoạn Edge thất bại

Chế độ chia đoạn hiện phân biệt lỗi tổng hợp với ngắt lời và hủy lượt. Khi Edge lỗi, server đợi ACK của mọi đoạn MP3 hợp lệ đứng trước. Sau đó server chuyển đúng phần văn bản đã kiểm quyền từ đoạn hỏng trở đi cho bộ đọc thiết bị, từng đoạn một. Các frame MP3 chưa hoàn thiện của đoạn lỗi không được phát. Nếu client không hỗ trợ giọng thiết bị, server vẫn đợi các clip hợp lệ phát xong rồi mới báo lỗi. Barge-in hoặc hủy lượt dừng player và giọng đọc thiết bị ngay, hủy tác vụ còn lại và loại callback thuộc generation cũ.

Tùy chọn **Giọng đọc** trong Voice cho phép chọn Edge TTS hoặc giọng thiết bị. Thay đổi áp dụng từ lượt tiếp theo. Sau hai lượt Edge lỗi cần phục hồi, nếu thiết bị thực sự đọc được phần phục hồi thì phiên chuyển tạm sang giọng thiết bị. Nút **Thử lại Edge TTS** trả phiên về Edge. Lựa chọn trên Web được lưu trong trình duyệt. Mobile giữ lựa chọn khi màn hình Voice đang mở. Tiêu chí chuyển tạm chỉ theo phiên, không ghi đè lựa chọn đã lưu.

Web chỉ chọn giọng tiếng Việt có `localService`. Mobile dùng giọng tiếng Việt do Expo Speech và hệ thống liệt kê. API Expo không cung cấp cờ tương đương để xác nhận giọng đã cài chạy hoàn toàn offline. Khi thiếu giọng phù hợp, client báo rõ và giữ nguyên văn bản. Kiểm tra Chromium trên máy này không tìm thấy giọng tiếng Việt cục bộ. Đã xác minh nhánh có giọng và nhánh thiếu giọng bằng fixture Web Speech, chưa nghiệm thu âm giọng hệ điều hành trên thiết bị thật. [Web Speech localService](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService) · [Expo Speech SDK 58](https://docs.expo.dev/versions/v58.0.0/sdk/speech/)

Regression Docker và Redis cô lập đạt **143 test và 70 subtest**, gồm lỗi ở đoạn đầu, giữa, cuối, hủy lúc dùng giọng thiết bị, chọn nguồn đọc và nhiều lượt. **9 test giao thức Web/Mobile đạt**. Chromium trên bundle local với fixture kiểm tra clip trước phát hết, giọng thiết bị chỉ nhận phần còn lại, tùy chọn nguồn đọc và thông báo thiếu giọng. Mobile TypeScript và Web build đạt. Phiên này không gọi provider thật. Đã dọn tài nguyên Docker test và nạp Web/Python vào stack local để nghiệm thu.
