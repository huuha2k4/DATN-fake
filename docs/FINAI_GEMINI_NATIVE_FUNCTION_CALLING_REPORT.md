# Thử nghiệm Gemini Function Calling nguyên bản và FinAI Chat V2

**Đã chạy đủ bốn nhóm với 14/20 provider attempts.** Gemini trực tiếp dùng 10 lượt. FinAI dùng 4 lượt, gồm một lần nhận HTTP 403 rồi failover thành công. Có 12 câu trả lời được ghi nguyên văn bên dưới.

Trong phép đo này, **ca tổng chi của FinAI mất 10,13 giây**, phần xử lý liên quan đến hai vòng Gemini chiếm **9,41 giây**, còn READ Spring/PostgreSQL mất **341 ms**. Với câu hỏi gộp tổng chi và danh mục cao nhất, **FinAI trả đúng trong 131 ms với 0 lượt Gemini**, còn Function Calling nguyên bản mất **8,21 giây** cho hai lượt gọi. Đây là kết quả từng ca, chưa đủ mẫu để ước lượng P50/P95 hay quy kết tốc độ cho riêng prompt.

## Điều kiện đo

| Hạng mục | Thiết lập |
| --- | --- |
| Model | Alias cấu hình `gemini-flash-lite-latest`. Metadata thực tế từ cả API trực tiếp và adapter FinAI là `gemini-3.5-flash-lite`. |
| Generation | `temperature=0.2`, timeout model 18 giây mỗi lượt. Không đặt `thinkingConfig`, output cap riêng hoặc yêu cầu trả thought. Provider trực tiếp không trả `thoughtsTokenCount`. Adapter FinAI cũng không trả số thinking trong mẫu này. Vì vậy giá trị là chưa quan sát được. |
| Các nhánh | Chat nguyên bản dùng REST SSE. Function Calling dùng `generateContent` cho lượt chọn tool, rồi `streamGenerateContent` cho lượt có function response. Với R và W, Gemini tự trả lời ngay từ lịch sử trong lượt chọn tool, nên lượt đó không có phép đo streaming. FinAI giữ endpoint Chat và adapter không stream. |
| Fixture | PostgreSQL clone với dữ liệu synthetic, 6.036 giao dịch, tài khoản demo `bao_dev`. Oracle SQL chỉ đọc `core.personal_report_entries`. Tool trực tiếp tra một kỳ trong fixture đã chụp từ SQL, trả toàn bộ JSON của kỳ đó. FinAI đọc lại cùng PostgreSQL qua Spring. |
| Prompt và lịch sử | Prompt trực tiếp gồm chỉ dẫn tiếng Việt ngắn và ngày kiểm thử. Ca chat M được cấp cả JSON ngay trong system prompt. Ba follow-up trực tiếp nhận chính xác 5 message synthetic trước câu hỏi hiện tại. FinAI dùng lịch sử thật từ các lượt API trước đó. Nội dung và hình thức lịch sử khác nhau giữa hai nhánh. Các ca follow-up vì thế so hành vi của hai phiên làm việc hữu hạn, chưa cô lập tác động riêng của model. |
| Giới hạn | Trần riêng 12 trực tiếp và 8 FinAI, một sổ đồng bộ tại biên HTTP để đếm từng dispatch, kể cả lỗi. HTTP trực tiếp không retry. FinAI dùng nguyên gateway trong clone với Redis riêng, thông số pool hiện tại. Gọi tuần tự. |
| Parity | `action_agent.py` và `gemini_models.py` khớp SHA-256 workspace. Spring JAR `6a09a558f3c97a9e936a39e01e49e3df01621159dedc74e1eabe1bb3cb46f1bc`. Python và Spring không dùng bind mount. |

`first_text_ms` là thời gian tới chunk văn bản hiển thị đầu tiên kể từ khi gửi lượt API tương ứng. Với Function Calling, để có độ trễ đầu-cuối, cộng thời gian lượt chọn tool và thực thi tool vào mốc này. Một chunk có thể chứa nhiều token. Thời gian chọn tool bao gồm mạng và toàn bộ lượt sinh nội dung, không tách được thời gian suy luận nội bộ. Usage dùng số provider trả về. Kích thước body trực tiếp được đo từ JSON UTF-8 tương đương; kích thước FinAI tính từ messages và tool declarations đã serialize trước lớp SDK. [GenerateContent và SSE](https://aistudio.google.com/api-reference/generate-content) · [Gemini thinking](https://aistudio.google.com/docs/thinking)

### Oracle PostgreSQL

| Kỳ | Tổng chi | Danh mục đầu và thứ hai |
| --- | ---: | --- |
| 01–16/12/2026 | 15.746.571 ₫ | Mua sắm 8.337.714 ₫. Nhà ở 3.500.000 ₫. |
| 01–30/11/2026 | 11.119.570 ₫ | Ăn uống 3.796.571 ₫. Nhà ở 3.500.000 ₫. |

Ăn uống và Nhà ở chiếm khoảng **65,62%** tổng chi tháng 11. Tổng tháng 11 thấp hơn tháng 12 trong fixture. Câu “sao lại nhiều thế” được đánh giá khả năng giải thích cơ cấu và giữ đúng mốc tham chiếu, chưa có dữ liệu cho nguyên nhân từng giao dịch.

## Kết quả và chất lượng

### Ca ghép cặp

| Ca | Gemini trực tiếp | FinAI Chat V2 | Nhận xét |
| --- | --- | --- | --- |
| S · Tổng chi tháng này | Function Calling **1.594 ms**, 2 lượt. | **10.131 ms**, 2 vòng, 3 attempts. | Cả hai đúng số và kỳ. Gemini trực tiếp liệt kê thêm 8 danh mục dù câu chỉ hỏi tổng. FinAI ngắn gọn. |
| M · Tổng chi và danh mục đứng đầu | Chat có JSON **4.230 ms**, 1 lượt. Function Calling **8.209 ms**, 2 lượt. | **131 ms**, 1 READ, 0 lượt Gemini. | Ba câu trả lời cùng khớp SQL. Bản nguyên bản có JSON trực tiếp đã được cấp sẵn dữ liệu đầu vào. |
| P · “Thế còn tháng trước?” | **3.812 ms**, 2 lượt. Tool chọn đúng `previous`. | **163 ms**, 1 READ, 0 lượt Gemini. | Cả hai kế thừa đúng kỳ và trả đúng tổng. Gemini liệt kê toàn bộ bảng nhỏ. FinAI giữ hai yêu cầu từ câu trước. |
| R · “Cái thứ hai thì sao?” | **2.241 ms**, 1 lượt. Trả Nhà ở 3.500.000 ₫ từ danh sách có thứ tự trong lịch sử. | **51 ms**, 0 lượt Gemini. Hỏi lại. | Danh sách của Gemini có mục thứ hai rõ ràng. Lượt trước của FinAI chỉ công bố danh mục đứng đầu, nên hỏi lại ở đây có căn cứ. Chưa chứng minh FinAI mất quy chiếu khi đã công bố danh sách có thứ tự tương đương. |
| W · “Sao lại nhiều thế?” | **4.828 ms**, 1 lượt. Nêu đúng hai thành phần lớn nhất và tỷ trọng hơn 65%. | **1.233 ms**, 1 lượt. Hỏi lại. Trace `invalid_candidate` tại semantic fallback. | Câu Gemini tự nhiên và số liệu khớp fixture. Nó mô tả tỷ trọng, thiếu dữ liệu để giải thích nguyên nhân từng giao dịch. FinAI chưa nối được câu hỏi với tình huống tài chính trước đó. |

Ca S0 hỏi thẳng Gemini khi không cấp fixture. Gemini tự nêu thiếu dữ liệu, không bịa số. Câu trả lời “trong hệ thống” diễn đạt chưa sát vì nhánh trực tiếp không có kho dữ liệu để tra.

### Nguyên nhân gây chậm quan sát được

- **Hai lượt mạng tới Gemini chiếm phần lớn ca S của FinAI.** Vòng chọn tool 4.552 ms. Vòng tiếp theo 4.853 ms, gồm một HTTP 403 mất 205 ms và một attempt thành công mất khoảng 4.640 ms. Gateway ghi thời gian hàng đợi 0 ms cho cả ba dispatch. Chưa có bằng chứng xác định chính sách cụ thể phía Google gây 403.
- **Đầu vào FinAI lớn hơn trong ca S.** System prompt của Agent dài 7.306 ký tự. Hai vòng có 2.059 và 4.092 input token. Native Function Calling S dùng 172 và 442, tổng **614** so với **6.151** input token. Đây là chênh lệch đo được. Với một mẫu cho mỗi tổ hợp, lần chạy này chưa tách ảnh hưởng của prompt, mạng, thời điểm hay credential. Native M với prompt nhỏ vẫn có lượt tổng hợp mất 4,77 giây.
- **Fast Path thay đổi kết quả so sánh nhiều nhất.** M và P của FinAI hoàn thành với một READ lần lượt khoảng 71 và 64 ms. Chi phí gần 0 ms của tool nguyên bản là thao tác tra fixture trong RAM. Số đó không đại diện PostgreSQL hoặc HTTP Spring thật và không được lấy làm ước lượng tăng tốc truy vấn.
- **Streaming cải thiện thời điểm thấy chữ.** Ví dụ S nguyên bản nhận chữ đầu sau khoảng **1,11 giây** tính từ đầu ca, hoàn tất sau **1,59 giây**. M phải chờ khoảng **8,01 giây** mới có chữ đầu vì mất thời gian chọn tool và chờ phần tổng hợp. Lần S0 là request đầu tiên của client trực tiếp, các request sau dùng chung client. Chưa xác định cold/warm ở phía Gemini.

Không có mẫu so sánh nhà cung cấp theo thinking vì dữ liệu đếm thinking đều thiếu. Không thay đổi pipeline, prompt hoặc cấu hình ứng dụng trong thử nghiệm.

## Chi tiết thời gian và token

Thời gian theo ms. Dấu — biểu thị trường chưa đo hoặc không áp dụng.

| Nhánh / ca | Lượt | HTTP | Đầu vào UTF-8 (B) | System (ký tự) | Message gửi | Thời gian | Chữ đầu | Input | Output | Thinking |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| native_chat S0 | chat | 200 | 531 | 259 | 1 | 1606.62 | 1444.0 | 86 | 26 | — |
| native_chat M | chat | 200 | 1388 | 945 | 1 | 4230.42 | 4014.75 | 383 | 61 | — |
| native_function S | select | 200 | 942 | 259 | 1 | 541.92 | — | 172 | 16 | — |
| native_function S | synthesis | 200 | 2149 | 259 | 3 | 1051.63 | 570.77 | 442 | 208 | — |
| native_function M | select | 200 | 994 | 259 | 1 | 3437.3 | — | 182 | 16 | — |
| native_function M | synthesis | 200 | 2201 | 259 | 3 | 4771.3 | 4572.2 | 452 | 63 | — |
| native_function P | select | 200 | 1573 | 259 | 6 | 1466.1 | — | 386 | 16 | — |
| native_function P | synthesis | 200 | 2782 | 259 | 8 | 2345.19 | 1918.12 | 657 | 186 | — |
| native_function R | select | 200 | 1574 | 259 | 6 | 2240.49 | — | 387 | 16 | — |
| native_function W | select | 200 | 1574 | 259 | 6 | 4827.81 | — | 385 | 90 | — |

FinAI tính kích thước messages và tool declarations riêng. Lượt tổng hợp S bao gồm thời gian failover. 

| Ca | Lượt | Messages (B) | Tool schema (B) | System (ký tự) | Message gửi | Thời gian | Input | Output | Thinking |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | Chọn tool | 7564 | 1386 | 7306 | 2 | 4548.8 | 2059 | 42 | — |
| S | Tổng hợp | 11820 | 1386 | 7306 | 4 | 4852.25 | 4092 | 51 | — |
| W | Semantic classifier | 854 | 2 | 761 | 2 | 1180.2 | 169 | 24 | — |

READ fixture S/M/P mất lần lượt 0,00 / 0,02 / 0,00 ms theo độ phân giải của phép đo. JSON function response tương ứng 790 / 790 / 791 byte. Hai ca R/W không gọi tool trực tiếp. FinAI S/M/P lần lượt có một READ 341 / 71 / 64 ms. FinAI R/W không thực hiện READ.

## Câu trả lời nguyên văn

### native_chat · S0

Tổng chi tiêu tháng này là bao nhiêu?

~~~text
Dạ, hiện tại tôi chưa có dữ liệu giao dịch của tháng này trong hệ thống để tính tổng chi tiêu cho bạn.
~~~

### native_chat · M

Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?

~~~text
Tính đến ngày 16/12/2026, tổng chi tiêu tháng này của bạn là **15.746.571 VND**.

Danh mục chiếm nhiều nhất là **Mua sắm** với **8.337.714 VND**.
~~~

### native_function · S

Tổng chi tiêu tháng này là bao nhiêu?

~~~text
Tổng chi tiêu tháng này (từ 01/12/2026 đến 16/12/2026) của bạn là **15.746.571 VND**. 

Chi tiết theo các danh mục (từ cao đến thấp):
1. **Mua sắm:** 8.337.714 VND
2. **Nhà ở:** 3.500.000 VND
3. **Ăn uống:** 2.445.857 VND
4. **Giải trí:** 524.000 VND
5. **Giáo dục:** 262.000 VND
6. **Y tế, sức khỏe:** 262.000 VND
7. **Hóa đơn, tiện ích:** 250.000 VND
8. **Đi lại:** 165.000 VND
~~~

### native_function · M

Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?

~~~text
Tính đến ngày 16/12/2026, tổng số tiền bạn đã chi trong tháng này là **15.746.571 VND**.

Danh mục chiếm nhiều nhất là **Mua sắm** với **8.337.714 VND**.
~~~

### native_function · P

Thế còn tháng trước?

~~~text
Tháng trước (2026-11-01 – 2026-11-30), tổng chi 11.119.570 đ.
1. Ăn uống: 3.796.571 đ.
2. Nhà ở: 3.500.000 đ.
3. Giải trí: 1.245.428 đ.
4. Mua sắm: 971.857 đ.
5. Giáo dục: 786.857 đ.
6. Đi lại: 406.000 đ.
7. Hóa đơn, tiện ích: 250.000 đ.
8. Y tế, sức khỏe: 162.857 đ.
~~~

### native_function · R

Cái thứ hai thì sao?

~~~text
Nhà ở: 3.500.000 đ.
~~~

### native_function · W

Sao lại nhiều thế?

~~~text
Tháng trước, chi phí của bạn cao nhất ở hai khoản: **Ăn uống** (3.796.571 đ) và **Nhà ở** (3.500.000 đ), chiếm hơn 65% tổng chi tiêu. 

Bạn có muốn xem chi tiết các khoản cụ thể trong hai danh mục này hoặc so sánh với tháng này để tìm cách tối ưu lại không?
~~~

### finai · S

Tổng chi tiêu tháng này là bao nhiêu?

~~~text
Từ 01/12/2026 đến 16/12/2026, chi tiêu: 15.746.571đ.
~~~

### finai · M

Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?

~~~text
Từ 01/12/2026 đến 16/12/2026, tổng chi tiêu: 15.746.571đ.
Từ 01/12/2026 đến 16/12/2026, chi nhiều nhất là Mua sắm với 8.337.714đ.
~~~

### finai · P

Thế còn tháng trước?

~~~text
Từ 01/11/2026 đến 30/11/2026, tổng chi tiêu: 11.119.570đ.
Từ 01/11/2026 đến 30/11/2026, chi nhiều nhất là Ăn uống với 3.796.571đ.
~~~

### finai · R

Cái thứ hai thì sao?

~~~text
Bạn muốn mình kiểm tra khoản nào, trong kỳ nào hoặc ở ví nào?
~~~

### finai · W

Sao lại nhiều thế?

~~~text
Bạn muốn xem dữ liệu tài chính nào hay hỏi cách sử dụng FinAI?
~~~

## Artifact và phạm vi

[Script độc lập](../tests/finai-acceptance/gemini_native_benchmark.py) · [Kết quả JSONL](../backend/target/finai-native-gemini/results.jsonl) · [Oracle SQL đã chụp](../backend/target/finai-native-gemini/fixture.json) · [Sổ attempts](../backend/target/finai-native-gemini/attempts.jsonl) · [Trace đã lọc](../backend/target/finai-native-gemini/trace-redacted.txt)

Lần chạy đầu bị automatic approval review chặn vì chưa chứng minh hai nhánh cộng lại nằm trong trần 20. Sau khi giới hạn cứng từng nhánh và kiểm thử offline, lần gọi được phép hoàn thành với 14 dispatch. Đã xác nhận 6.036 giao dịch trước và sau benchmark, dọn 5 container và 2 network có nhãn thử nghiệm. Không tạo image hoặc volume tạm mới. Không ghi secret hoặc dữ liệu production. Không thay đổi luồng FinAI hay Voice, không migration trên hệ thống chính, không commit hoặc deploy.
