# FinAI local 16530 — Truy vết lượt 01:25 ngày 17/12/2026

Đã sửa lỗi đối chiếu nhầm số giao dịch theo danh mục với số giao dịch cả kỳ. Gửi lại đúng câu hỏi qua Web sau sửa, hai lượt trên cổng 16530 đều công bố câu trả lời đúng, nguyên văn từ Gemini thật, mỗi lượt dùng một dispatch và không cần sửa câu.

## Request gốc

- Câu hỏi được lấy từ hội thoại đã lưu: “Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?”
- Trace `5d8cf3fe-bb57-4d0b-a571-9a2cd46b6e30`. Spring xử lý khoảng **3.783 ms**. Fast Path gọi một READ `get_financial_overview` thành công, khoảng **368 ms**.
- Hai provider attempt cùng trả HTTP 200 từ `generativelanguage.googleapis.com`, với model được cấu hình là `gemini-flash-lite-latest`. Thời gian provider **1.716 ms** và **1.269 ms**. Đây là Gemini thật.
- Python phát sinh `conversation_repair` rồi `conversation_validation` thất bại cùng mã **`unsupported_transaction_count`**. Thông báo đã lưu là “Mình chưa xác minh được một phần nội dung từ dữ liệu đã đọc. Bạn có thể hỏi riêng số tiền, đối tượng hoặc kỳ cần kiểm tra.”
- Log gốc chỉ lưu loại đối số, kích thước payload, mã lỗi và số token. Vì vậy, chưa thể chỉ ra cụm từ hoặc xuất nguyên văn hai candidate **của đúng lượt 01:25**. Bằng chứng dưới đây phân biệt dữ liệu chuẩn đối chiếu và các candidate thu được ở lần tái hiện qua Web.

## READ và nguyên nhân chặn nhầm

READ tái hiện có scope `PRINCIPAL`, profile `cashflow`, kỳ **01/12/2026–17/12/2026**. File JSON đính kèm chứa toàn bộ payload READ đã gửi tới Gemini, gồm summary, theo ngày, danh mục, các giao dịch gần đây và fact nguồn. File tách riêng dữ liệu backend đã qua projection. Receipt và credential được giữ tại backend.

| Dữ kiện | SQL |
| --- | --- |
| Thu đã ghi nhận | 28.000.000 VND, 1 giao dịch |
| Chi đã ghi nhận | 13.836.904 VND, 37 giao dịch |
| Số giao dịch thu và chi | 38 |
| Nhà ở, đứng đầu theo số tiền | 6.500.000 VND, 46,98%, 1 khoản chi |
| Ăn uống | 4.262.000 VND, 30,80%, 11 khoản chi |

Lượt tái hiện trước sửa `60fec108-ef15-4249-b426-66c2c8d983cf` được gửi qua Web. Cả candidate đầu và candidate sau repair đều nêu đúng Nhà ở có **1 khoản chi** và Ăn uống có **11 khoản chi**. Bộ kiểm tra cũ nhận dạng “khoản chi” rồi so với **37** của cả kỳ. Số lượng khác 37 khiến cả câu bị giữ, dù hai giá trị đúng theo các hàng `byCategory` do Spring cấp quyền. Lượt này tái hiện cùng mã lỗi, còn văn bản gốc 01:25 vẫn thiếu bằng chứng để xác định chính xác cách diễn đạt.

Bản sửa ràng buộc số đếm ở vế có danh mục xác định vào `transactionCount` của danh mục tương ứng trong evidence của kỳ đang xét. Số chi toàn kỳ và số thu/chi toàn kỳ vẫn kiểm theo hai chỉ tiêu riêng. Hai candidate từng bị giữ ở lần tái hiện đều qua kiểm tra khi chạy lại với chính dữ liệu READ đã lưu. Regression tập trung **126 test đạt**, gồm trường hợp từ chối số lượng sai.

## Xác minh sau sửa qua Web

Hai request sau sửa `738e1c83-10bf-4879-b47c-4bff7a200876` và `28149296-8a41-4c1d-b695-b656a4f321f4` đều nhận HTTP 200 từ Gemini và `verbatim_published`. Thời gian Python tương ứng **1.772 ms** và **3.187 ms**. Web hiển thị đủ tổng chi, danh mục dẫn đầu, tiền và tỷ trọng. Đối chiếu hash xác nhận mỗi phản hồi đã lưu trùng nguyên văn trường provider trả về. Cả hai phản hồi đều có quyền công bố do Spring ghi nhận, với ba tài nguyên và một phần văn bản được cấp quyền.

Nguyên văn một phản hồi Gemini sau sửa đã được công bố qua Web:

> Trong tháng này (từ ngày 01/12/2026 đến 17/12/2026), tổng số tiền bạn đã chi tiêu là **13.836.904 VND** (với tổng số 38 giao dịch cả thu và chi, trong đó có tổng thu nhập là 28.000.000 VND).
>
> Danh mục chiếm tỷ trọng chi tiêu nhiều nhất là **Nhà ở** với số tiền **6.500.000 VND**, chiếm **46,98%** tổng chi (gồm 1 khoản chi). Xếp thứ hai là danh mục **Ăn uống** với **4.262.000 VND**, chiếm **30,80%** tổng chi (gồm 11 khoản chi).

Dùng đúng **6/6 HTTP dispatch** đã được duyệt, gồm một HTTP 503 và năm HTTP 200. Đã tháo entrypoint ghi dữ liệu chẩn đoán và trả stack 16530 về runtime thường với bản sửa. Không gọi Confirm, thay đổi dữ liệu tài chính nghiệp vụ, commit hoặc deploy.

- [Toàn bộ READ từ lượt tái hiện](../test-results/finai-plain-text/request-0125/read-complete.json) · [SQL oracle đầy đủ](../test-results/finai-plain-text/request-0125/sql-oracle.csv)
- [Provider nguyên văn trước sửa](../test-results/finai-plain-text/request-0125/before.jsonl) · [Provider nguyên văn sau sửa](../test-results/finai-plain-text/request-0125/after.jsonl)
- [Giao diện Web sau sửa](../test-results/finai-plain-text/request-0125/after-web.yml) · [Đối chiếu quyền và hash phản hồi](../test-results/finai-plain-text/request-0125/publication-check.json) · [Trace sau sửa](../test-results/finai-plain-text/request-0125/after-trace.log)
