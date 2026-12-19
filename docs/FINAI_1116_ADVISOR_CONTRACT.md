# Financial Advisor · Luồng đọc và kiểm chứng riêng

## Thay đổi

- Router vào Advisor cho nhu cầu đánh giá tài chính, thói quen, xu hướng, lập kế hoạch và mô phỏng. Câu tiếp nối có thể giữ chủ đề Advisor từ hội thoại. Kỳ và tài nguyên vẫn được đọc lại theo lượt hiện tại.
- Advisor dùng một `get_financial_overview` với Snapshot. Backend bổ sung dòng tiền VND của kỳ được hỏi và kỳ so sánh trong cùng lần đọc, giữ receipt và kiểm lại quyền công bố như trước. Hồ sơ chi theo ngành hàng lấy theo kỳ đã chọn. Khi tổng nhóm chi không đối soát được với Snapshot VND, Advisor giữ số liệu dòng tiền có căn cứ và bỏ phần phân bổ đó.
- Gemini nhận gói chỉ tiêu gọn và viết nhận định, gợi ý. Giá trị tài chính hiển thị từ các chỉ tiêu Backend đã chuẩn bị. Câu diễn giải không phải gắn quote hay mã vào từng câu. Nếu có mã lạ, đoạn chứa số do model viết hoặc output sai hình dạng, vẫn trả các dữ kiện xác minh được. Việc kiểm một dữ kiện không chứng minh mọi nhận xét định tính. Các nhận định còn lại vẫn phải qua bộ lọc nội dung và quyền công bố.
- Một vòng sinh với catalog trống khi Snapshot có receipt. Không gọi lại để kiểm hay sửa câu. Yêu cầu gọi tool do model tự thêm bị bỏ qua. Chỉ thay Python và Spring trên 1116. Không thay giao diện, migration, Financial Assistant, WRITE, Confirm, Cancel hay đặc tả Voice.

## Nghiệm thu

| Kiểm tra | Kết quả |
| --- | --- |
| Ba câu lỗi, biến thể và tiếp nối | Playwright chạy cả năm câu trên clone 16531. Mỗi câu dùng một READ và một lượt sinh stub. Thứ tự intent là `overview, habits, trend, overview, overview`. Câu tiếp nối “Thế còn tháng trước?” dùng dữ liệu tháng trước trong cùng hội thoại. |
| SQL độc lập | Tài khoản fixture có chi tháng 12 đến ngày 17 là **7.186.542 đ**, danh mục chi nhiều nhất **3.494.950 đ**, chi tăng **882.177 đ** so với cùng số ngày tháng 11 và tổng chi tháng 11 **9.380.942 đ**. Cả bốn chỉ tiêu khớp dữ liệu Backend. Đây là số của tài khoản synthetic, khác tài khoản trong báo cáo điều tra. |
| Kiểm chứng và WRITE | Thử candidate có mã lạ, lời khẳng định khả năng mua và tool WRITE tự chèn. Không thực thi WRITE. Bảng ma trận đánh dấu **12/12 READ**, **14/14 WRITE trực tiếp**, **14/14 WRITE hỏi tiếp**, với Proposal PENDING và dấu vân tay bảng nghiệp vụ giữ nguyên. |
| Hồi quy | **537 test Python, 103 subtest đạt**, 22 skip theo điều kiện môi trường. **73/73 Spring** và **18/18 Voice** trên clone đạt. |
| Provider thật | Lượt 1 của ca tổng quan nhận **HTTP 503** từ Gemini sau **2.211 ms**, Web báo lỗi sau **2.442 ms**. Dừng theo cổng an toàn của batch, không retry. Không có output/token live để chấm chất lượng. Các lượt live còn lại chưa chạy. Không dùng kết quả stub để suy ra độ trễ Gemini. |

Năm lượt ở clone với stub mất 136–218 ms trong vòng kiểm cuối. Mức này đo toàn bộ đường Web trên clone không có thời gian Gemini thật.

[Web với stub](../test-results/finai-advisor-contract/web-offline.jsonl) · [Kiểm tra SQL](../test-results/finai-advisor-contract/oracle-check.txt) · [Ma trận READ/WRITE](../test-results/finai-advisor-contract/matrix.log) · [Voice](../test-results/finai-advisor-contract/voice.log) · [Trace HTTP 503](../test-results/finai-advisor-contract/dispatch.jsonl)

## Runtime và rollback

Đồng bộ Python và Spring theo bản đã qua kiểm thử an toàn và nghiệp vụ. Trạng thái **CONDITIONAL PASS local** vì batch Gemini thật trên clone dừng ở lỗi provider. Web bundle, cấu hình Gemini, PostgreSQL V88 và dữ liệu cũ vẫn dùng hiện trạng. 1116 dùng Gateway Gemini hiện có.

Rollback về bản ngay trước sửa Advisor bằng cùng project `finance_app`, bỏ lớp override `test-results/finai-advisor-contract/compose.1116.yml` khỏi lệnh. Các file Compose còn lại dùng image và JAR của [bản 1116 trước đợt này](FINAI_1116_LOCAL_RELEASE.md). Sau khi Spring lên, kiểm tra health và reload Nginx. Không rollback schema.


Đã đối chiếu SHA-256 của hai module Python và Spring JAR trong container với artifact kiểm thử. Cổng 1116 trả HTTP 200. Đăng nhập, API tùy chọn Daily Briefing và cấp ticket Voice đều trả HTTP 200. WebSocket Voice nhận `session.ready`. Smoke test này không phát sinh lượt Gemini. Đã kiểm tra không còn container, network hoặc volume mang nhãn project clone `finadvisorcontract`.
