# FinAI Chat V2 — Đối chứng Gemini sau Fast Path

## Kết luận

Fast Path lấy dữ liệu trước khi gọi Gemini. Ở ba ca đã kiểm, request đầu tiên của nhánh hiện tại vẫn gửi **26 schema nghiệp vụ và schema `request_clarification`**, không đặt `functionCallingConfig.mode=NONE`. Khi Gemini yêu cầu lại đúng READ đã cung cấp, memo tránh lần gọi Spring thứ hai. FinAI vẫn gửi `ALREADY_PROVIDED` vào ngữ cảnh và gọi Gemini thêm một vòng để lấy câu trả lời. Log live đã lưu có một ca giao dịch theo đường này với một cache hit, ba lượt Gemini, 23.578 input token, 881 output token và 23,697 giây trong Chat. [Trace live đã lọc](../test-results/finai-voice-timeline/live-existing-log.json)

Hai nguyên nhân khác được tái hiện riêng. Một số bộ lọc hợp lệ bị đổi thành `null` khi đóng gói READ cho Gemini. Nếu model sao chép các đối số đó, kiểm tra schema trả `INVALID_ARGUMENTS` trước HTTP sang Spring. Ngoài ra, output sai dữ kiện vẫn cần một lượt repair ngay cả khi không gửi tool. Phép thử không quy mọi lượt bổ sung cho Fast Path hoặc catalog.

## Payload tại biên Gemini

Harness bắt JSON ngay tại `httpx.Client.send`, sau khi LangChain và Google GenAI SDK chuyển đổi messages, tool declarations và cấu hình sinh. Chỉ sử dụng dữ liệu tài chính synthetic. Artifact không chứa request header, query string, API key, JWT hoặc authorization receipt. Trường opaque `thoughtSignature` được che nếu có.

| Thành phần | A · hiện tại | B · tắt schema cho ca đủ dữ liệu |
| --- | --- | --- |
| Model và cấu hình | `gemini-flash-lite-latest`, `temperature=0.2`, `candidateCount=1` | Giống A |
| System Prompt | Bản workspace hiện tại, có hướng dẫn bổ sung tool nếu dữ liệu sai hoặc thiếu | Giống A |
| Messages | Năm tin synthetic giống nhau, ngữ cảnh thời gian, route/preliminary, câu hỏi gốc | Giống A |
| READ | Cùng kết quả, coverage và các fact/claim reference, giữ chung validator | Giống A. Reference được cấp mới theo lượt như trong thực tế |
| Schema tool ở lượt sinh đầu | 27 function declarations | Không có trường `tools` |
| Hợp đồng output | `kind`, `text`, `claims[{quote,ref}]` mô tả trong System Prompt. JSON wire quan sát được không có `responseMimeType` hoặc `responseSchema` | Giống A |

Hash ghép cặp của system, nội dung message và tập fact trùng ở từng ca sau chuẩn hóa reference sinh ngẫu nhiên. Mỗi cặp dùng một READ synthetic đầy đủ đối chiếu với đáp án định trước. Chỉ harness thay cách bind tool ở nhánh B. Python vẫn chạy router, memo, Typed Claim và kiểm proof. Spring được thay bằng fixture READ trong cả hai nhánh. Không chạy public HTTP, SQL, persistence hay kiểm quyền Spring thật trong phép đo này. Source agent và prompt ở container local khớp SHA-256 với workspace lúc kiểm tra. [Harness](../test-results/finai-fastpath-ab/run.py) · [Payload A](../test-results/finai-fastpath-ab/offline-rank-A-1.json) · [Payload B](../test-results/finai-fastpath-ab/offline-rank-B-1.json)

### Dữ liệu đủ nhưng bộ lọc hiển thị sai

Ở cả A và B, READ tổng quan dùng kỳ 01–16/12/2026 và `sections=["cashflow"]`, `groupBy="day"`, `timezone="Asia/Ho_Chi_Minh"`. `read_packet()` gọi `tool_projection(..., complete=True)` cho cả arguments. Projector loại chuỗi không khớp grammar `TYPED_STRING`, vì vậy bản wire thành `sections:[null]`, `groupBy:null`, `timezone:null`. Coverage và dữ liệu `cashflow` vẫn hiện diện. Điều này giải thích một đường tạo lỗi nếu model sao chép arguments từ packet. Chưa có raw payload của lượt live cũ để chứng minh Gemini thật đã làm vậy trong lượt đó. [Đóng gói READ](../pfm-ai-service/finai_conversation.py#L93) · [Projector](../pfm-ai-service/finai_read_safety.py#L59) · [Wire chứa INVALID_ARGUMENTS](../test-results/finai-fastpath-ab/offline-rank-A-3.json)

## Đối chứng offline

| Câu hỏi | Byte wire đầu A → B | Lượt model stub A/B | READ thực thi fixture A/B | Kết quả xuất bản |
| --- | ---: | ---: | ---: | --- |
| Tổng chi tháng này | 30.280 → 12.513 | 1/1 | 1/1 | Cả hai trả 1.606.564 đồng |
| Tổng chi và danh mục chi nhiều nhất | 30.344 → 12.577 | 3/1 | 1/1 | Cả hai nêu 1.606.564 đồng và Nhà ở 1.000.000 đồng |
| Số dư ví Tiền mặt | 29.528 → 11.761 | 2/2 | 1/1 | Cả hai chặn 845.001 đồng, sửa một lượt rồi trả 845.000 đồng |

Nhánh B giảm **17.767 byte wire mỗi lượt đầu**, tương đương 58,6–60,2% trên ba ca. Stub ca danh mục cố ý mô phỏng hai quyết định ở nhánh A. Vòng một lặp READ cùng đối số và nhận `ALREADY_PROVIDED`. Vòng hai chép bộ lọc có `null` và nhận `INVALID_ARGUMENTS`. Vòng ba sinh văn bản. Stub ở nhánh B trả văn bản ngay vì không có tool declaration. Số vòng này chứng minh cơ chế thực thi khi sự kiện xảy ra. Tần suất Gemini thật chọn hành vi đó chưa đo được. Ca số dư cô lập lượt sửa output và xác nhận cả hai nhánh cùng giữ kiểm chứng. Byte wire không suy ra số token. [Tổng hợp kết quả](../test-results/finai-fastpath-ab/offline-summary.json) · [Wire chứa ALREADY_PROVIDED](../test-results/finai-fastpath-ab/offline-rank-A-2.json)

## Đối chứng live lần đầu

Chạy một cặp cho câu tổng chi, cùng model và fixture, tối đa một dispatch mỗi nhánh. **Hai provider attempts**, 0 retry hoặc failover sau lỗi, rồi dừng. Mỗi nhánh chỉ thực hiện READ fixture trước dispatch.

| Nhánh | HTTP provider | Thời gian HTTP | Tổng thời gian probe | Input/output token | Chất lượng |
| --- | --- | ---: | ---: | --- | --- |
| A | 503 | 1.840,51 ms | 3.010,48 ms | Không có usage | Không có candidate |
| B | 503 `UNAVAILABLE` | 2.699,28 ms | 3.670,93 ms | Không có usage | Không có candidate |

Thời gian ở bảng là thời gian nhận lỗi. Đợt đầu dừng sau cặp tổng chi. [Log A](../test-results/finai-fastpath-ab/live-summary.json) · [Log B](../test-results/finai-fastpath-ab/live-paired-summary.json)

## Chạy lại sau khi Gemini phản hồi

Giữ nguyên ba câu, fixture, System Prompt, năm tin gần nhất, model và cổng kiểm chứng. Provider báo phiên bản phục vụ `gemini-3.5-flash-lite` cho alias `gemini-flash-lite-latest` trên mọi lượt thành công. Chạy theo thứ tự A→B cho tổng chi, B→A cho danh mục, A→B cho số dư. Đợt chạy lại dùng 10 HTTP dispatch gồm 9 HTTP 200 và 1 HTTP 504. Cộng hai HTTP 503 của đợt đầu là **12/12 dispatch A/B**. Lượt cuối chạy riêng nhánh B của số dư sau 504, giữ kết quả lỗi trong thống kê. [Trace chạy lại](../test-results/finai-fastpath-ab/live-rerun-summary.json) · [Lượt số dư B bổ sung](../test-results/finai-fastpath-ab/live-rerun-wallet-summary.json)

| Câu hỏi | Lượt model A / B | Tổng input token A / B | Tổng output token A / B | Thời gian probe A / B | Câu trả lời công bố |
| --- | --- | --- | --- | --- | --- |
| Tổng chi tháng này | 2 / 2 | 9.145 / 4.583 | 475 / 276 | 6,56 / 6,63 giây | A bị chặn. B trả 1.606.564 đồng sau repair. |
| Tổng chi và danh mục lớn nhất | 1 / 2 | 6.606 / 4.600 | 354 / 427 | 1,81 / 13,66 giây | A trả đủ tổng chi, Nhà ở 1.000.000 đồng và tỷ trọng 62,24%. B bị chặn. |
| Số dư ví tiền mặt | 1 / 2 lượt thử độc lập | 6.214 / 1.787 có usage | 126 / 123 có usage | 3,32 / 15,78 giây khi B nhận 504, 4,42 giây ở lần B bổ sung | A và lần B bổ sung cùng trả 845.000 đồng. |

Thời gian probe gồm pipeline Python, READ fixture, Gateway và provider. Không tính Spring hoặc PostgreSQL. Lượt 504 không có usage, nên token của B ở hàng số dư chỉ là số đo lượt 200. Ở HTTP 200 đầu tiên của mỗi nhánh cho từng câu, input token lần lượt là **6.579→2.163**, **6.606→2.182** và **6.214→1.787**, tức bớt **4.416–4.427 token**, khoảng **67–71%** khi bỏ catalog. Hai nhánh đều công bố đúng **2/3 câu** nếu tính cả lần bổ sung. Trong chuỗi chạy đầu tiên sau khi phục hồi, A công bố 2/3 và B công bố 1/3.

**Không có function call trong toàn bộ lượt live trả HTTP 200.** Các lượt model bổ sung trong đợt này đều là repair. Nhánh A của tổng chi trả đúng số tiền nhưng `quote` khác nguyên văn `text` ở cả hai lượt. Nhánh B của danh mục có đủ số liệu ngay trong văn bản, song lần đầu gửi `claims` dưới dạng mảng chuỗi, lần sửa lại để các đoạn mang nội dung tài chính ở `ref:null`. Hai nguyên nhân này khác với vòng lặp READ qua cache đã tái hiện offline. Không có bằng chứng trên mẫu nhỏ này rằng bỏ tool giúp giảm lượt model, tăng tỷ lệ công bố hoặc giảm độ trễ.

## Phạm vi kết luận và bước kiểm chứng tiếp

Source và wire xác nhận đường lặp READ qua cache, đường đối số bị projection làm mất giá trị và đường repair độc lập. Kết quả live xác nhận lợi ích input token, đồng thời cho thấy repair là yếu tố quyết định số vòng trong mẫu đã chạy. Ba cặp và một lần bổ sung chưa đủ để chốt thay đổi runtime hoặc ước lượng P95. Nếu đối chứng tiếp, chỉ xét bỏ schema ở những lượt có bằng chứng đủ mọi nghĩa vụ dữ liệu, đúng kỳ, scope và bộ lọc. Giữ ca thiếu nguồn và ca cần tool bổ sung để kiểm không mất khả năng trả lời.

Chưa sửa source nghiệp vụ, prompt, Gateway, quyền hoặc tiêu chí kiểm chứng. Không đề xuất WRITE, không tạo giao dịch. Đã dọn các container tạm của phép thử. Stack chính và database không bị thay đổi.
