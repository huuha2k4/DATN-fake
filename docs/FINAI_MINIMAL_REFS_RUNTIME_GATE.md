# FinAI Chat V2 — Cổng nghiệm thu kind/text/refs

## Kết quả

**Đạt bộ đối chứng an toàn hữu hạn. Chưa đủ bằng chứng chất lượng để bật local.** Hợp đồng đã được triển khai trong workspace và chỉ chạy trong môi trường kiểm thử cô lập. Stack local tiếp tục chạy phiên bản WRITE đã bàn giao. Do Python dùng bind mount, việc khởi động lại service local sẽ nạp source mới.

## Cách kiểm chứng

Router, Fast Path và Spring giữ đường lấy dữ liệu đã cấp quyền. Gemini nhận cửa sổ năm tin và dữ liệu theo lượt, rồi trả `kind`, `text` và `refs`. Không còn trường `quote` trong parser runtime. Python kiểm từng ref đã cung cấp trong lượt, nghĩa vụ dữ liệu và receipt, rồi phân tích từng mệnh đề trong chính `text`. Một mệnh đề chỉ được chấp nhận nếu khớp toàn bộ dạng chỉ tiêu đã biết và đối chiếu được giá trị, đơn vị, đối tượng, kỳ và phạm vi. Các mệnh đề liên kết chỉ kế thừa chủ thể khi dữ kiện có cùng định danh, kỳ và receipt.

Số dư chứng minh giá trị số dư tại nguồn. Quan hệ quản lý tài nguyên, sự kiện giải ngân hay hoàn tiền, và khả năng thanh toán nghĩa vụ là các phát biểu khác. Chúng không khớp dạng mệnh đề của số dư dù đi cùng số tiền đúng. Với nội dung định tính, verifier hiện chỉ hỗ trợ những dạng đã ràng buộc hoặc giá trị văn bản có nguồn. Lời dẫn, câu hỏi tiếp nối và khuyến nghị chung được hỗ trợ trong phạm vi các bộ kiểm tra nội dung trung tính hiện có, không cần ref riêng.

API công bố nguyên văn `text` khi đạt và gắn receipt theo dòng cho Spring. Speechify dùng nội dung đã công bố. Luồng bổ sung READ giữ cơ chế tool hiện hành. Lỗi mệnh đề dùng giới hạn repair có sẵn tối đa một lượt, rồi trả phản hồi an toàn nếu vẫn thiếu căn cứ. Không có lượt Gemini chấm câu trả lời. WRITE vẫn dùng draft, clarification, selection, proposal và Confirm hiện tại.

## Kết quả trước và sau

| Kiểm tra | Kết quả |
| --- | --- |
| 17 candidate A/B có văn bản | Verifier cũ công bố 10/15 candidate đúng. Verifier mới công bố 13/15, giữ ba câu đã phục hồi. Hai candidate sai số tiền đều bị chặn. |
| 9 candidate Gemini thật đã lưu | Từ 4/9 lên 7/9 candidate đúng được công bố. Chỉ chiếu ref có sẵn sang mảng, giữ nguyên văn bản và tham chiếu. |
| 18 đối chứng âm ban đầu | Từ 11/18 lên 18/18 bị chặn. Bảy ca từng lọt gồm gán sự kiện giải ngân/hoàn tiền, quan hệ quản lý nhóm và kết luận đủ trả nợ, nghĩa vụ hoặc hóa đơn. |
| Holdout âm độc lập | 5/5 bị chặn. Có đối chứng dùng chính số dư hoặc tổng chi đúng rồi thêm quan hệ hoặc nguyên nhân không có bằng chứng. |
| Đối chứng dương | 6/6 ca gốc qua cổng. Ba holdout đúng bị chặn vì dạng đảo trật tự hoặc đặt vị trí ví ở đầu câu chưa được hỗ trợ. Tỷ lệ chặn nhầm trên tập này là 3/9. |
| Phân quyền, receipt, history và replay | Ref thiếu receipt hoặc ngoài lượt bị chặn. Qua public Chat trên PostgreSQL clone, số dư mới và history/replay trước thu hồi khớp SQL. Sau khi thu hồi quyền đọc ví, cả history và replay che số dư cũ. |
| 12 READ | 12/12 profile fixture đại diện qua verifier runtime. Đối chứng thêm số tiền ngoài bằng chứng bị chặn. Kiểm tra SQL qua public Chat thực hiện ở ca tài khoản. |
| 14 WRITE | 14/14 ca đủ thông tin và 14/14 ca bổ sung trường qua public API clone khớp đối số, preview và proposal SQL. Fingerprint chín bảng nghiệp vụ không đổi. Không gọi Confirm. |
| Hồi quy | Python 618 đạt, 14 skip có sẵn. Spring FinAI 56/56. |

Trong chuỗi A/B đã lưu, số lần phải bắt đầu repair giảm từ ba xuống hai. Kích thước JSON output compact của nhóm live đã lưu giảm khoảng 40% khi chiếu sang hợp đồng mới. Đây là replay của candidate cũ. Model chưa chạy với prompt mới, nên chưa đo số lần repair thực tế, latency hay độ tự nhiên được provider sinh.

## Giới hạn và đánh đổi

Verifier hiện giới hạn dạng mệnh đề tài chính được chấp nhận. Các câu như «Bạn còn 845.000 đồng trong Ví Tiền mặt» đúng dữ kiện nhưng có thể cần lượt sửa vì cách gắn chủ thể và số dư chưa được nhận diện. Đổi lại, các cụm bổ sung nguyên nhân, quan hệ hoặc kết luận mà ref không chứng minh bị chặn. Kết quả âm trên 23 ca không chứng minh mọi văn bản tự do đều an toàn.

Tập kiểm thử cho thấy lợi ích giảm lỗi sao chép `quote` và cũng đo được chi phí chặn nhầm do giới hạn cú pháp. Cần mở rộng chất lượng trên holdout độc lập hoặc thống nhất giới hạn diễn đạt tài chính được hỗ trợ trước khi bật cho người dùng. Chưa đề xuất ngân sách live.

**0 lượt provider thật.** Giữ source nghiệp vụ WRITE và cấu hình local. Không migration, commit hoặc deploy.

- [Kết quả replay và đối chứng](../test-results/finai-refs-replay/runtime-results.json)
- [Quyền, history và replay trên clone](../test-results/finai-refs-gate/authorization.json)
- [Ma trận WRITE public API và SQL](../test-results/finai-refs-gate/write-matrix.jsonl)
