# FinAI Voice — Đối chiếu độ trễ Voice và Chat văn bản

## Kết luận

- **Chênh lệch nền đến từ VAD và STT trước khi Chat bắt đầu.** Trong 10 cặp offline, VAD chiếm 784–818 ms, trung vị 795 ms. Từ lúc kết thúc câu synthetic đến lúc giao diện hiển thị transcript mất trung vị 905 ms. Từ lúc nhận kết quả STT đến khi đưa vào hàng đợi Chat chỉ mất 1,8–4,5 ms. Mốc gọi Spring submit đi trước lúc transcript hiển thị 4–16 ms trong các trace này.
- **Ở lõi Chat V2, Voice và Text chạy cùng đường nghiệp vụ trong tập kiểm thử.** 10/10 cặp khớp Router, danh sách tool, số READ, hash đối số, số lượt model, cửa sổ 5 tin nhắn, số byte message model và nội dung trả về. Không phát hiện lượt Gemini bổ sung do Voice. Chênh lệch vào lõi đến commit có trung vị **+14 ms**. Hai lượt Voice chạy trước bị dao động lớn ở READ. Khi đảo thứ tự, sai biệt giảm mạnh.
- **Log live hiện có xác định phần chậm kéo dài nhiều giây nằm ở Gemini.** Lượt Voice mất 28,58 giây để ra khỏi bước Chat đã dùng 28,45 giây cho các lần gọi Gemini, gồm một lần timeout 18,11 giây rồi thử lại. Lượt 23,70 giây dùng 23,58 giây cho ba lần gọi Gemini. Gateway ghi thời gian chờ 0 ms ở cả hai lượt. Đây là đối soát log thực tế, chưa có cặp live Voice/Text cùng câu để xác định độ chênh giữa hai đường với provider thật.
- **TTS nằm sau text.** Mốc từ text đến lịch phát trên Chromium stub có trung vị 156 ms. Ba lượt live trong cùng phiên do người dùng chạy có 1,19–1,29 giây từ text publish đến ACK bắt đầu phát.

Tác vụ này không sửa nghiệp vụ hay thêm rule. Chưa có bằng chứng Voice chạy một luồng Chat khác, hoặc lớp chuẩn hóa và công bố quyền gây ra phần trễ hàng chục giây.

## Điều kiện đối chứng

Chạy năm câu qua Voice→Text, sau đó chạy lại cùng năm câu theo Text→Voice để giảm nhầm lẫn với yêu cầu đầu hoặc READ đầu trên process. Lượt Text dùng nguyên văn transcript đã lấy từ Voice. Hai luồng dùng cùng một tài khoản demo synthetic, cùng JWT và quyền, cùng snapshot DB, múi giờ Việt Nam, ngày 16/12/2026 và sáu bản ghi lịch sử giống hệt trước lượt. Prompt dùng năm tin gần nhất, được kiểm ở trace. Các conversation ID riêng giúp lượt đi trước không làm đổi history hoặc revision của lượt đối chứng. Các phiên đi tuần tự, không cố ý tạo cạnh tranh với lượt người dùng khác. Test barge-in chạy riêng.

Chromium chạy bundle Finora và Voice WebSocket thật. Spring, PostgreSQL, Redis, Tool Executor, FinAI Gateway và Silero ONNX chạy trong clone cô lập. Groq trả transcript fixture sau 75 ms, Gemini có delay 30 ms tại biên SDK, Speechify trả PCM synthetic sau 70 ms. Hệ thống vẫn chạy admission, circuit logic, READ, kiểm chứng và lưu hội thoại. Model cấu hình giống local là `gemini-flash-lite-latest`. Chỉ lời gọi provider được giả lập. Đợt này tạo **0 lượt Gemini, Groq hoặc Speechify thật**. Log live ở phần dưới là đọc log có sẵn.

Một WAV tiếng Việt synthetic được dùng lại để kích hoạt VAD. Transcript fixture khác theo ca. Đây là phép đo transport và pipeline, chưa đánh giá độ chính xác STT hoặc tốc độ VAD trên nhiều kiểu câu và môi trường micro. Lượt đăng nhập đầu dùng JWT thật từ Spring clone. Playwright chuyển JWT đó vào app qua fixture bootstrap, giữ cùng token cho cả hai luồng. Không lưu JWT trong artifact kết quả.

- Spring JAR của clone có SHA-256 `58867afceaa048e098de32fed7f3c83f37dff5cf5eb9c74d56d0e3d955ea311a`. Bản copy Java riêng bật trace cho `chatVoice` và đánh dấu mốc vào Chat, khóa conversation. Đã tắt scheduling trong bản copy đó để dữ liệu không trôi trong lúc đo.
- Python chạy source workspace với image `sha256:42a095a3b55377219826ddf9e97bc2c0f276b8dc4b60d5d62635b8b28c189a61`. Các hook timestamp và stub nằm trong test entrypoint.
- Fingerprint của 6.036 giao dịch, 67 ví và 126 ngân sách giống nhau trước và sau. Các bản ghi ghi mới là history/idempotency thử nghiệm trong clone.
- Đã dọn sáu container, hai network và một volume mang nhãn project clone. Giữ artifact đo và [diff instrumentation chỉ áp dụng trong clone](../test-results/finai-voice-timeline/spring-clone-only.patch). Stack chính được dùng để đọc log hiện có.

## Timeline theo lượt

Đơn vị ms, tính từ T0. Voice ID là UUID của lượt Voice, được dùng làm trace Spring/Python trong clone. Bảng dùng tám ký tự đầu. File JSON có UUID đầy đủ, timestamp epoch ms, các span con và đối chiếu Text.

| Ký hiệu | Điểm đo |
| --- | --- |
| T0 | Cuối vùng speech của WAV synthetic theo ngưỡng năng lượng. |
| T1, T2, T3 | VAD phát hiện kết câu, Groq mock nhận request, Groq mock trả response chứa transcript. Parse và enqueue có mốc riêng. |
| T4, T5, T6 | Transcript xuất hiện trong DOM, Voice gọi Spring submit, Spring vào Chat V2. |
| T7, T8, T9 | Router hoàn thành, READ/Gemini attempt cuối hoàn thành, Spring commit sau kiểm chứng và final authorization. |
| T10, T11, T12, T13 | Client nhận event text, adapter dispatch TTS, nhận byte PCM đầu, Web Audio lên lịch phát block đầu. T13 đo lịch phát trên Chromium, chưa có đo đầu ra loa vật lý. |

Đồng hồ Windows và container được đối chiếu qua HTTP theo mẫu RTT nhỏ nhất. Ước lượng lệch khoảng 4–5 ms, RTT khoảng 3–4 ms trong lượt đầu. Các chênh lệch rất nhỏ giữa UI và server có sai số truyền tải và đồng hồ. Thứ tự enqueue trước UI cũng có thể kiểm tra trực tiếp trong source.

| Thứ tự | Câu thử | Voice trace | Text trace | T0 | T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V→T | Tổng chi tháng này + danh mục lớn nhất | 2ccd7499 | 4b38f076 | 0 | 814 | 828 | 904 | 961 | 945 | 1.088 | 1.165 | 1.568 |
| V→T | Đếm ngân sách tháng này | 6db57cc8 | 6381666d | 0 | 794 | 815 | 891 | 917 | 907 | 923 | 936 | 1.156 |
| V→T | Số dư ví tiền mặt | 590651ef | c75d1f4c | 0 | 801 | 815 | 891 | 910 | 903 | 914 | 923 | 984 |
| V→T | So sánh tháng 10 và 11 | 075d11e7 | 8e11d512 | 0 | 784 | 796 | 872 | 894 | 884 | 896 | 905 | 1.030 |
| V→T | Giải thích 50/30/20 | 26b0ecd7 | 0109725f | 0 | 791 | 803 | 880 | 898 | 890 | 901 | 911 | 945 |
| T→V | Tổng chi tháng này + danh mục lớn nhất | 7d307455 | cde13279 | 0 | 812 | 827 | 903 | 924 | 919 | 936 | 953 | 1.029 |
| T→V | Đếm ngân sách tháng này | 9c5a5940 | e3274e0a | 0 | 795 | 807 | 884 | 900 | 895 | 905 | 914 | 1.013 |
| T→V | Số dư ví tiền mặt | c111ca32 | b8b08305 | 0 | 795 | 808 | 883 | 900 | 895 | 905 | 913 | 975 |
| T→V | So sánh tháng 10 và 11 | f2541ef9 | 9776e93a | 0 | 818 | 828 | 905 | 924 | 917 | 927 | 938 | 1.041 |
| T→V | Giải thích 50/30/20 | d68cdd89 | 858c6920 | 0 | 791 | 803 | 879 | 898 | 892 | 899 | 907 | 941 |

| Thứ tự | Câu thử | T9 | T10 | T11 | T12 | T13 | T4→T5 | T5→T10 | Text HTTP | Δ lõi Voice−Text | T10→T13 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V→T | Tổng chi + danh mục | 1.721 | 1.830 | 1.879 | 1.951 | 2.020 | −16 | 885 | 218 | +466 | 190 |
| V→T | Đếm ngân sách | 1.189 | 1.230 | 1.252 | 1.323 | 1.392 | −10 | 323 | 144 | +140 | 163 |
| V→T | Số dư ví | 1.008 | 1.037 | 1.053 | 1.124 | 1.191 | −7 | 134 | 91 | +17 | 154 |
| V→T | So sánh hai tháng | 1.055 | 1.083 | 1.097 | 1.169 | 1.235 | −9 | 198 | 161 | +13 | 153 |
| V→T | Giải thích 50/30/20 | 968 | 993 | 1.007 | 1.078 | 1.146 | −8 | 102 | 70 | +12 | 153 |
| T→V | Tổng chi + danh mục | 1.062 | 1.094 | 1.119 | 1.191 | 1.255 | −5 | 175 | 200 | −50 | 160 |
| T→V | Đếm ngân sách | 1.037 | 1.062 | 1.082 | 1.153 | 1.217 | −5 | 167 | 169 | −9 | 156 |
| T→V | Số dư ví | 1.010 | 1.054 | 1.090 | 1.160 | 1.224 | −4 | 159 | 98 | +26 | 170 |
| T→V | So sánh hai tháng | 1.062 | 1.091 | 1.114 | 1.185 | 1.247 | −7 | 174 | 135 | +16 | 156 |
| T→V | Giải thích 50/30/20 | 959 | 977 | 995 | 1.065 | 1.127 | −6 | 85 | 83 | +3 | 150 |

Δ lõi lấy thời gian vào Chat V2 đến commit ở hai đường. Text HTTP tính từ client gửi POST đến nhận và đọc response. Vì Voice T5 bắt đầu ở Python, hai cột độ trễ transport có bề mặt đo khác nhau. Dùng Δ lõi để so việc xử lý nghiệp vụ và dùng T5→T10 để đo trải nghiệm bên Voice.

Ở cặp tổng chi chạy Voice trước sau khởi động Spring, READ mất 274 ms so với 75 ms của Text, và submit→lõi mất 142 ms. Khi đảo thứ tự với Spring đã được làm nóng, READ tương ứng 39/34 ms và submit→lõi Voice còn 16 ms. Cặp ngân sách lần đầu cũng có READ 148/30 ms. Khi đảo thứ tự, READ là 27/40 ms. Dữ liệu chỉ xác định sự khác biệt ở các span này và hiện tượng phụ thuộc thứ tự/tải khởi động. Chưa quy được mỗi mili giây cho JVM, kết nối DB hay hệ điều hành. Với tám cặp bỏ hai ngoại lệ Voice-first lớn ở trên, phần lõi Voice−Text có trung vị +12 ms, dao động −50 đến +26 ms.

## Tool, model và publication

| Ca | Router/kế hoạch | READ thật trong clone | Lượt model Voice/Text | Bytes message trước SDK, Voice khớp Text |
| --- | --- | --- | --- | --- |
| Tổng chi + danh mục | `single_module`, business recipe | 1 `get_financial_overview`, `cashflow`, 01–16/12 | 1/1 ở cả hai thứ tự | 14.834 |
| Đếm ngân sách | `single_module`, business recipe | 1 `get_budgets`, tháng 12/2026 | 2/2 ở cả hai thứ tự | 15.475, sau đó 16.623 hoặc 16.045 |
| Số dư ví | `single_module`, business recipe | 1 `get_accounts`, `accountType=CASH` | 1/1 ở cả hai thứ tự | 7.977 |
| So sánh hai tháng | `single_module` | 1 `get_financial_overview`, kỳ 01–31/10 và 01–30/11, `cashflow` | 2/2 ở lượt đầu, 1/1 ở lượt đảo | 27.160, lượt sửa fixture đầu 28.353 |
| Giải thích 50/30/20 | `financial_knowledge` | 0 | 1/1 ở cả hai thứ tự | 6.972 |

- Đo được 0 retry và 0 ms hàng đợi Gemini trong cả 10 cặp. Stub gắn 1.800/90 input/output token trên mỗi lượt model. Chúng chỉ dùng để đối chiếu luồng đếm token. Các cột byte là nội dung message trước SDK, không gồm kích thước wire đầy đủ của 26 schema.
- 10/10 cặp trả cùng nội dung, trong đó ba lượt đối chứng xuất thông báo an toàn ở cả Voice/Text vì candidate mock thiếu fact bắt buộc. Hai lần thử ngân sách và lần đầu so sánh chịu giới hạn fixture đó. Lượt so sánh đảo thứ tự dùng candidate đã chọn fact thích hợp và được công bố ở cả hai đường. Không dùng các kết quả parity làm điểm chính xác nghiệp vụ của Gemini.
- Voice chuẩn hóa mất 0,05–0,65 ms. Hàng đợi Voice đưa vào ngay, rồi thực hiện `authorized()` trước HTTP submit. Từ lúc enqueue đến submit trung vị khoảng 10 ms, bao gồm lên lịch task và kiểm tra phiên qua Redis/Spring, chưa tách riêng hai phần trong span này.
- Text vào public `POST /api/v1/finai/chat`. Voice gọi `/api/internal/v1/voice/chat/submit` để claim lượt và kiểm phiên, rồi cùng đi vào `FinAiChatService.chatTurn` và `/api/v1/agent/chat`. Voice có deadline, gate trước/sau persist và kiểm lại publication. Cả hai giữ khóa conversation khi ghi và kiểm revision. Span acquire của các lượt nóng nằm ở vài mili giây, không thấy contention.
- Sau commit, Voice đọc lại kết quả trong submit rồi kiểm quyền công bố qua status trước khi gửi WebSocket. Mốc commit→client của Voice 18,5–108,8 ms, Text 1,3–11,1 ms. Riêng status công bố 6,6–30,4 ms. Đây là chi phí đã đo. Trạng thái submit cả 10 lượt đều `COMMITTED`, không thấy polling `UNKNOWN/PROCESSING` hoặc bước chờ 100 ms chen vào đường thành công. Các lần status của playback xảy ra sau text.
- **TTS lượt trước.** Ở ca riêng, stub cố ý đứng lại ba giây sau khi gửi PCM đầu. Người dùng bắt đầu nói trong lúc stream cũ còn treo. Stream cũ đóng sau khoảng 493 ms kể từ lúc bị giữ, client nhận `play.stop`, lượt mới có transcript rồi trả text và phát xong. Không có `play.completed` cho lượt cũ. Kết quả xác nhận lượt mới hủy playback cũ. Khi lượt hiện tại vẫn đang STT/Chat thì audio mới vẫn bị chặn theo chính sách lượt nói hiện có.

## Đối chiếu log thực tế đã có

Chỉ đọc log local của phiên Voice `86f69a25529c`. Với từng lượt, cửa sổ STT xong→Chat kết thúc có một request ID FinAI. Request ID đó khớp log Spring và Python. Không thu raw câu hỏi, kết quả tài chính, token đăng nhập hay khóa API. TTS live đo từ mốc server công bố text đến ACK từ trình phát.

| Lượt | Trạng thái | Groq ms | Chat ms | Gemini mỗi attempt ms | Gateway queue | READ | Text→bắt đầu phát |
| --- | --- | ---: | ---: | --- | --- | --- | ---: |
| 1 · cafd1425 | COMMITTED | 1.166 | 11.649 | 5.780 + 5.718 | 0 ms | Tổng quan, 72 ms | 1.291 ms |
| 2 · a6f06a5e | FAILED | 901 | 7.281 | 1.487 + 3.215 lỗi mạng + 2.328 retry lỗi mạng | 0 ms | Giao dịch, 66 ms | — |
| 3 · 8e250c92 | COMMITTED | 734 | 28.579 | 18.106 timeout + 5.466 retry + 4.875 | 0 ms | Tổng quan, 49 ms | 1.192 ms |
| 4 · bb56d001 | COMMITTED | 872 | 23.697 | 5.392 + 5.617 + 12.574 | 0 ms | Giao dịch, 24 ms + một cache hit | 1.205 ms |

- Ở lượt 3, Gemini chiếm khoảng **99,5%** khoảng xử lý Chat của Voice. Một lần timeout chiếm 18,1 giây. Bước đọc và lưu hội thoại của Spring chỉ 18 và 14 ms.
- Ở lượt 4, Gemini gọi lại cùng tool giao dịch. Lượt đọc đó lấy cache, nên không có DB READ thứ hai. Vòng model vẫn phát sinh và cuối cùng cần vòng thứ ba 12,57 giây. Tổng input log là 23.578 token, output 881 token. Đủ bằng chứng về vòng lặp model này, nhưng thiếu đúng transcript và cặp Text live để kết luận nó chỉ xảy ra ở Voice.
- Lượt 2 thất bại vì hai lần gọi Gemini liên tiếp gặp lỗi mạng. STT đã trả transcript trước lỗi đó. Không thấy Voice queue hoặc Gateway queue là nguồn trễ ở các mẫu live trên.

## Điều kiện kiểm chứng tiếp

Có thể chốt kết quả offline cho mục tiêu **Voice dùng cùng pipeline Chat V2 và không thêm thời gian chờ theo giây sau transcript**. Những điểm còn mở gồm giọng nói và mạng thực tế, latency đầu ra loa vật lý, các ca nhiều context hơn và khác biệt Gemini thật khi cùng câu hỏi.

Nếu cần nối chính xác một mẫu live của người dùng, đề xuất **5 cặp trên clone, 5 lượt Groq, trần 30 Gemini provider attempts cộng cả retry/lỗi và tối đa 5 lượt Speechify**. Đóng băng snapshot, giờ truy vấn và history như mẫu offline. Dừng ngay khi chạm ngân sách hoặc gặp giới hạn provider. Tập trung vào timeout/retry và việc model gọi lại cùng READ, rồi mới chọn tối ưu bảo toàn chất lượng. Đợt này chưa dùng ngân sách đó.

- [Timeline đầy đủ T0–T13, trace ID, latency, tool và payload](../test-results/finai-voice-timeline/paired-timelines.json)
- [Trace log live lọc dữ liệu nhạy cảm](../test-results/finai-voice-timeline/live-existing-log.json)
- [Chromium harness](../tests/finai-voice/voice_timeline_browser.mjs) · [Clone fixture](../tests/finai-voice/voice_timeline_fixture.py) · [Bộ kết hợp timestamp](../tests/finai-voice/voice_timeline_report.py)
- [Luồng Voice enqueue/submit](../pfm-ai-service/voice_chat.py#L93) · [STT tới enqueue](../pfm-ai-service/voice_ws.py#L684) · [Barge-in](../pfm-ai-service/voice_ws.py#L635) · [Chat chung Spring](../backend/src/main/java/com/finance/finance/modules/finai/service/FinAiChatService.java#L69)
