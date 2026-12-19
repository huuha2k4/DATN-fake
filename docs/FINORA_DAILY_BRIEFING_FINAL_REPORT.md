# Daily Briefing trước Feature Freeze

Ngày kiểm chứng 19/12/2026. Phạm vi gồm bản tin tài chính hằng ngày và thông báo trong ứng dụng. Gói source release đang chờ PO nghiệm thu.

## Luồng và thay đổi

| Bước | Trước | Sau |
| --- | --- | --- |
| Nguồn dữ liệu | Spring tạo snapshot tổng hợp theo người dùng. Số dư ghi sổ, ngân sách, mục tiêu, nghĩa vụ và thu chi VND được gửi sang FinAI. | Giữ snapshot, tách hoạt động cá nhân trực tiếp khỏi phần nhóm, các bút toán liên kết góp mục tiêu, trả nợ và điều chỉnh số dư. Kiểm tra VND theo từng nguồn, lọc mục tiêu và ngân sách nhóm. Python dùng phân loại, phát hiện bất thường và chỉ số lịch sử của Financial Analysis Core theo phạm vi cá nhân. |
| Viết bản tin | Gemini tự viết số, ngày, nội dung và có thể đề xuất mức chi. Kiểm tra hình dạng và độ dài. Lỗi provider có thể làm mất bản tin cả ngày. | Python tạo dữ kiện, kiểm tra registry rồi đưa tối đa ba tín hiệu và hai hành động được phép cho từng tín hiệu. Gemini chọn cách trình bày và ưu tiên. Code tự ghép số liệu, ngày và câu đã kiểm chứng. Chọn sai hoặc lỗi provider thì dùng gợi ý mặc định. Spring dùng bản dự phòng bảy ngày nếu FinAI không phản hồi. |
| Lịch và lưu | Một hàng mỗi người/ngày, một worker toàn DB. Cửa sổ 05:00–08:15 giờ địa phương, hàng FAILED chặn ngày đó. | Khởi tạo từ 05:00, tiếp tục trong ngày địa phương để bù gián đoạn. Chỉ thử lại hàng FAILED sau 15 phút với ID claim mới, nên worker cũ mất quyền ghi. Giữ định dạng JSON đã lưu tương thích image rollback. |
| Thông báo | Hộp thư có khóa chống trùng. Chỉ đọc READY trong vòng 15 phút sau giờ nhắc. | Giữ 08:00, tạo thông báo sau khi có READY và trong cùng ngày địa phương. Khóa bản tin, cài đặt và tài khoản trong giao dịch ghi inbox, dùng khóa chống trùng theo người/ngày, rồi đánh dấu đã gửi. Nội dung chỉ mời mở Finora. |
| Web và Mobile | Link inbox mở bản tin hôm nay. Web bỏ qua link khi bản tin chưa có. Phần tổng thu chi hôm qua cập nhật theo sổ. | Web mở khi đi từ inbox cả lúc bản tin chưa có. Hai client phân biệt tổng theo sổ hiện tại và phần nhận xét lúc tạo. API đọc bản tin đã lưu và giữ hợp đồng hiện tại. |

Snapshot trực tiếp dùng các truy vấn được ràng buộc bằng ID principal và view báo cáo cá nhân. Python nhận thêm dữ liệu phân tích nội bộ dưới đường gọi được xác thực giữa hai dịch vụ. Gemini chỉ nhận mã tín hiệu, câu dữ kiện đã chọn và hành động được phép. Tên người dùng, tên mục tiêu/danh mục tự nhập, UUID, dữ liệu giao dịch thô và số dư không cần đến cho tín hiệu được giữ trong hệ thống. Hai lần đọc Spring của snapshot và Core đều dùng snapshot PostgreSQL nhất quán trong giao dịch riêng của mỗi lần đọc. Sửa sổ sau lúc tạo có thể cập nhật các ô tổng hôm qua trong khi nội dung bản tin đã lưu giữ nguyên.

## Mẫu bản tin đã chạy qua Gemini

12/12 hồ sơ tổng hợp có đúng dữ kiện và trạng thái cảnh báo mong đợi. Tổng 12/12 HTTP attempt, không retry, đều HTTP 200. 11 phản hồi đúng hợp đồng. Ca gần hạn mức trả cấu trúc không hợp lệ, nên bản tin dưới đây là bản dự phòng. Thời gian 372–732 ms mỗi hồ sơ. Tiến trình smoke Python đạt 97 MiB RSS đỉnh. Lần đo tại Compose cô lập ghi khoảng 730 MiB cho Backend và 207 MiB cho FinAI.

| Hồ sơ | Phần riêng của bản tin thực tế |
| --- | --- |
| Ổn định | Trong 7 ngày đã khép lại, thu cá nhân VND ghi 2.500.000 ₫ và chi 120.000 ₫. Đối chiếu giao dịch mới với sao kê để giữ dữ liệu thu chi chính xác. |
| Gần hạn mức | Ngân sách 01/12/2026–31/12/2026 đã ghi chi 950.000 ₫ trên hạn mức 1.000.000 ₫, còn 50.000 ₫ trước khi hết kỳ. Rà soát các giao dịch thuộc ngân sách để kiểm tra khoản nào đã dùng hết phần lớn hạn mức. |
| Vượt hạn mức | Ngân sách 01/12/2026–31/12/2026 đã ghi chi 1.120.000 ₫ trên hạn mức 1.000.000 ₫, đã vượt hạn mức. Rà soát các giao dịch thuộc ngân sách để kiểm tra khoản nào đã dùng hết phần lớn hạn mức. |
| Chi bất thường | Khoản chi ngày 17/12/2026 là 1.200.000 ₫; trung vị của danh mục là 100.000 ₫. Đối chiếu khoản chi với hóa đơn để xác nhận số tiền và danh mục. |
| Kỳ trả nợ | Hồ sơ nợ có mốc trả ngày 20/12/2026. Mở khoản nợ để đối chiếu số tiền kỳ này và trạng thái thanh toán. |
| Chi định kỳ | Lịch chi ngày 21/12/2026 ghi 750.000 ₫. Kiểm tra trạng thái lịch chi và ví sẽ dùng để thanh toán. |
| Mục tiêu chậm | Một mục tiêu ghi mức góp trung bình 100.000 ₫/tháng; tiến độ cần khoảng 3.043.750 ₫/tháng. Mở mục tiêu để so các lần góp đã ghi với kế hoạch. |
| Số dư thấp so với lịch chi | Lịch chi ngày 21/12/2026 ghi 750.000 ₫. Số dư ví thanh khoản VND được tính vào tổng đang ghi 200.000 ₫. Đối chiếu lịch chi với ví thanh toán để biết còn thiếu phần nào. |
| Chưa có dữ liệu | Chưa có giao dịch thu chi cá nhân VND được ghi trong tháng này và ba tháng đã khép lại. Ghi các khoản thu chi còn thiếu để có đủ dữ liệu so sánh. |
| Lịch sử ngắn | Trong 7 ngày đã khép lại, thu cá nhân VND ghi 2.500.000 ₫ và chi 120.000 ₫. Đối chiếu giao dịch mới với sao kê để giữ dữ liệu thu chi chính xác. |
| Nhiều phạm vi | Chỉ xuất hiện thu 2.500.000 ₫ và chi 120.000 ₫ từ thu chi cá nhân VND của fixture. Lịch chuyển nội bộ, lịch ngoại tệ và phần nhóm không xuất hiện thành gợi ý. |
| Dự phòng đủ lịch sử | Theo số dư ghi nhận và mức chi thiết yếu của các tháng đã khép lại, ước tính tham khảo là 1,7 tháng nếu không có thu nhập. Đối chiếu khoản đã dành riêng cho dự phòng để biết phần thực sự có thể dùng. |

## Kiểm chứng

- 3 kiểm thử Python với ma trận 12 hồ sơ cùng ca timeout, quota, lỗi provider và output ngoài hợp đồng. 2 kiểm thử Maven nhắm vào FinancialSnapshotService. TypeScript Mobile pass.
- Oracle PostgreSQL chạy các câu SQL trong source và V87/V88. Thu/chi trực tiếp sau loại trừ là 500.000/80.000 ₫. Đã so với các biến thể có nhóm, nợ và góp mục tiêu. Xác nhận chưa thông báo trước 08:00 và trước khi READY, bù trong ngày, khóa claim, ngăn worker cũ ghi sau lần thử lại, opt-out và một dòng inbox khi thử ghi hai lần.
- Volume demo chính thức được mount chỉ đọc và sao vào PostgreSQL tạm. Bản sao có 22 người dùng, 5.497 dòng báo cáo, 126 ngân sách, 26 khoản nợ, 54 lịch và 36 mục tiêu. Replay offline cho ba hồ sơ demo bỏ định danh xác nhận 3/3 phần thu chi bảy ngày khớp truy vấn PostgreSQL. Snapshot demo chưa có schema Daily Briefing và chỉ có VND, nên kiểm thử scheduler và nhiều tiền tệ dùng fixture riêng. Toàn bộ lượt Gemini dùng hồ sơ tổng hợp.
- Compose cô lập cổng 18146 đạt 7/7 healthy, với Flyway chạy trên PostgreSQL trống. Scheduler tạo hai bản tin qua Spring → FinAI → PostgreSQL trong 16.638 ms tính từ lúc bật cài đặt, vì dùng chung giới hạn claim. PostgreSQL đối chiếu 2.500.000 ₫ thu, 1.200.000 ₫ chi, và inbox có lần lượt 1 và 0 thông báo cho hai người. API chặn truy cập ẩn danh, trả 404 khi người thứ hai cố bỏ qua bản tin của người thứ nhất và khi gọi endpoint sinh demo trong profile prod. Đọc lại sau khi chỉnh fixture vẫn trả cùng nội dung và ID đã lưu, với tổng sổ hiện tại tăng lên 1.600.000 ₫.
- Restart Backend trong project cô lập, chờ scheduler hoạt động lại. PostgreSQL tiếp tục có đúng hai bản tin READY và một thông báo inbox.
- Trên Web, đã đăng nhập và mở lại bản tin đã bỏ qua theo đường Hộp thư thông báo → chi tiết thông báo → Xem bản tin. Cảnh báo lúc tạo vẫn giữ 1.200.000 ₫ trên hạn mức 1.000.000 ₫, còn ô tổng sổ hiển thị 1.600.000 ₫. Mobile đã kiểm tra mã dẫn đường inbox và hợp đồng API bearer, TypeScript pass và Expo export Android offline thành công với 3.183 module.

## Đồng bộ localhost:1116

Đã thay Backend `35046f6df875`, FinAI `44c980a28640` và Web `e41693d45709` bằng các image đã kiểm chứng. PostgreSQL, Redis, OCR và nginx giữ nguyên container. nginx được reload. Trang chủ và health trả 200, API bản tin ẩn danh trả 401 và đường dẫn tool nội bộ qua nginx trả 404. Cả bảy service healthy.

Sao lưu trước khi chuyển tại `backups/1116-daily-briefing-20261219-120955/`. Đã kiểm tra khả năng đọc dump, nội dung tar uploads và tính toàn vẹn SQLite OCR. SHA-256 của dump PostgreSQL, uploads và bộ nhớ OCR nằm trong `handover.json` cùng ID image trước/sau. So sánh sau chuyển xác nhận schema, lịch sử Flyway, tổng và số dòng dữ liệu đối chiếu cùng dữ liệu bộ nhớ OCR khớp trước chuyển. Localhost dùng thiết lập Flyway của cấu hình đã bàn giao. Bản Compose cô lập chạy Flyway với profile prod và cơ sở dữ liệu mới.

Chạy lại đúng snapshot 1116 bằng PowerShell từ thư mục repo.

```powershell
$env:WEB_BIND_ADDRESS = '0.0.0.0'
$env:WEB_PORT = '1116'
docker compose -p finance_app -f docker-compose.yml -f backups/1116-daily-briefing-20261219-120955/active.compose.json up -d --no-build --pull never --wait
```

Rollback chỉ thay ba image về cấu hình bàn giao trước đó. PostgreSQL và volume dữ liệu hiện tại tiếp tục được sử dụng.

```powershell
$env:WEB_BIND_ADDRESS = '0.0.0.0'
$env:WEB_PORT = '1116'
docker compose -p finance_app -f docker-compose.yml -f backups/1116-finai-structure-20261219-114040/active.compose.json up -d --no-deps --no-build --pull never --wait --wait-timeout 150 backend pfm-ai-service frontend-web
docker compose -p finance_app -f docker-compose.yml -f backups/1116-finai-structure-20261219-114040/active.compose.json exec -T nginx nginx -s reload
```

## Giới hạn

- Số dư ghi sổ chưa đối soát tiền dành riêng. Bản tin chỉ nêu chênh lệch với một lịch chi VND cụ thể, hoặc ước tính dự phòng có điều kiện, và không gán số dư khả dụng để chi. Không quy đổi ngoại tệ, cộng các loại tiền khác nhau, cộng dư nợ vào kỳ trả hoặc tính trùng lịch chi và kỳ trả nợ. Dữ liệu lịch sử ít không dẫn tới kết luận ổn định dài hạn.
- Liên kết inbox mở bản tin hôm nay. Có thể thấy trạng thái chưa có bản tin khi mở thông báo cũ vào ngày sau.
- Luồng hiện có viết inbox trong ứng dụng. Chưa nghiệm thu push lên màn hình khóa hoặc thao tác trên thiết bị Mobile thật.
- Đã dọn container, network, volume và tag image của project kiểm thử. Giữ project chính, demo, các image đang phục vụ localhost, snapshot rollback và backup.

## PO kiểm tra trên localhost

Đăng nhập Web tại `http://localhost:1116`, mở **Bản tin tài chính** ở Dashboard và kiểm tra tùy chọn **Thông báo lúc 08:00**. Với tài khoản bật tính năng và bật nhắc, chờ scheduler rồi mở **Xem bản tin** từ hộp thư. Đối chiếu mục **Khi tạo bản tin** với số liệu lúc sinh bản tin. Trên Mobile, mở cùng thông báo từ trung tâm thông báo trong ứng dụng để kiểm tra bước cuối trên thiết bị. Source release được cập nhật sau khi PO xác nhận kết quả.

## File thay đổi

| File | Thay đổi |
| --- | --- |
| `backend/src/main/java/com/finance/finance/modules/analytics/controller/DailyBriefingController.java` | Trả 404 trực tiếp cho endpoint sinh demo khi profile không cho phép. |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/FinancialSnapshotService.java` | Snapshot theo phạm vi bản tin, ngân sách cá nhân theo kỳ, lọc nhóm và luồng chuyển nội bộ được ghi dưới dạng thu/chi. |
| `backend/src/main/java/com/finance/finance/modules/analytics/service/DailyBriefingService.java` | Lấy dữ kiện Core, bản dự phòng Spring, claim và thông báo phục hồi trong ngày. |
| `pfm-ai-service/api/main.py` | Nhận thêm dữ kiện Core trong API nội bộ Daily Briefing. |
| `pfm-ai-service/finai/advisor/daily_briefing.py` | Sinh tín hiệu, xác thực lựa chọn của Gemini và định dạng nội dung. |
| `frontend-web/src/modules/financial-briefing/DailyBriefing.tsx`, `frontend-app/src/modules/notifications/screen/DailyBriefing.tsx` | Mở từ inbox Web và ghi rõ thời điểm của dữ liệu hiển thị trên hai client. |
| `pfm-ai-service/tests/test_daily_briefing.py`, `backend/src/test/resources/financial-briefing-oracle.sql`, `backend/src/test/resources/check-financial-briefing-postgres.py` | Hồ sơ thử nghiệm, mô phỏng phản hồi provider và đối chiếu PostgreSQL. |
