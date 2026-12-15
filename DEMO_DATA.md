# Dữ liệu demo Finora

Seeder chính thức nằm tại [database/demo-seed](./database/demo-seed). Bản bàn giao dùng PostgreSQL 15, Flyway V1–V86 và các persona tiếng Việt đã có trong repo. [Bảng coverage](./docs/demo-data/COVERAGE.md) ghi riêng kết quả kiểm tra và phần còn mở.

## Kết quả audit hiện trạng

PostgreSQL đang dùng là `finance_db`. Truy vấn `BEGIN READ ONLY` ngày 11/12/2026 xác nhận 86 migration thành công và 35 người dùng, trong đó 15 người dùng dùng miền `finora.demo` hoặc `finora.kids`. Tập này có 38 tài khoản cá nhân, 1.947 giao dịch từ 01/09 đến 05/12/2026, 36 ngân sách, 15 mục tiêu, 14 khoản nợ, 48 lịch và 3 hóa đơn OCR. Đối soát số dư cuối kỳ của 38 tài khoản cho kết quả 0 lệch. Có 1.923 giao dịch thiếu ít nhất một mốc số dư trước hoặc sau giao dịch.

| Thành phần | Hiện trạng và xử lý |
| --- | --- |
| Seeder chính | Compose dev cũ gọi `database/demo-seed/seed_ecosystem.py` trên cùng dịch vụ PostgreSQL với ứng dụng. Seeder đã xóa theo danh sách UUID và tiền tố nhóm, dùng UUID ngẫu nhiên, khóa lịch sử vào năm 2026 và lưu giá trị ngân sách theo tỷ lệ giả định. Giữ persona, mẫu chi tiêu và quan hệ nhóm, thay phần ghi và đối soát dữ liệu. |
| Seeder cũ ngoài Compose | Có bốn script ở `pfm-ai-service`. `seed_data.py` gọi `seed_forecast_data.py`. `seed_real_history.py` xóa giao dịch theo user ID hardcode trước rồi commit. `seed_ecosystem.py` trong AI là một bản PostgreSQL khác. Các script này là mã lịch sử và đứng ngoài quy trình demo chính thức. |
| Công cụ kiểm thử | `frontend-web/e2e/group-finance-fixture.sql` là fixture E2E. `backend/reset-database.sql` là công cụ reset riêng. `pfm-ai-service/pfm.db` là SQLite cũ. OCR có dữ liệu đánh giá, bộ cache và model. Các mục này không thuộc bộ seed hiện tại. |
| Nghiệp vụ và schema | V67 lưu số dư trước và sau giao dịch. V72–V74 tách mục đích chi nhóm, đối soát hoàn trả và chi phí cá nhân, với view `core.personal_report_entries`. V77 bảo vệ tính duy nhất của kỳ lịch. V84–V86 bổ sung trạng thái xử lý và provenance nhận ảnh OCR. |
| Dịch vụ | Đối chiếu luồng xác thực, giao dịch, ngân sách, mục tiêu, nợ, định kỳ, nhóm, ví trẻ em, OCR, báo cáo và Admin. Khoản chi chia nhóm đi vào báo cáo theo phần của từng thành viên. Dự báo số dư Prophet cần tối thiểu 28 ngày theo cấu hình mặc định. Các thao tác FinAI ghi dữ liệu qua luồng đề xuất và xác nhận của backend. |

Các tài liệu audit cũ trong `docs/demo-data` mô tả dữ liệu của những lần chạy trước.

## Tạo dữ liệu cô lập

Seeder yêu cầu database `finora_demo`, marker `finora.demo_database=isolated-v1` được tạo khi khởi tạo volume, và Flyway qua V86. Một khóa PostgreSQL tuần tự hóa các lượt seed. Marker hoàn thành, fixture và đối soát được ghi trong một transaction. Lượt chạy lại trên cùng volume là no-op. Chọn `--as-of YYYY-MM-DD` để tái tạo lịch sử theo một mốc cố định. Có thể đặt `DEMO_DATE=YYYY-MM-DD` trong môi trường Compose. `--as-of` có ưu tiên cao hơn biến môi trường. Nếu cả hai đều trống, seeder dùng ngày hiện tại theo UTC+7. Ngày tham chiếu tương lai bị từ chối. Nếu seed trong ngày tham chiếu, các mốc đã xảy ra được trải theo thứ tự trong phần ngày đã trôi qua.

1. Dùng PowerShell tại thư mục repo. Đặt mật khẩu demo riêng, tối thiểu 12 byte và tối đa 72 byte.

   ```powershell
   $env:FINORA_DEMO_DB_PASSWORD = [Net.NetworkCredential]::new('', (Read-Host 'Mật khẩu PostgreSQL demo' -AsSecureString)).Password
   $env:FINORA_DEMO_PASSWORD = [Net.NetworkCredential]::new('', (Read-Host 'Mật khẩu tài khoản demo' -AsSecureString)).Password
   $env:FINORA_DEMO_DB_PORT = '15436'
   $env:FINORA_DEMO_REDIS_PORT = '15438'
   docker compose -p finora-demo -f docker-compose.demo.yml up -d --wait demo-db demo-redis
   ```

2. Chạy một phiên backend cục bộ với datasource dưới đây để áp dụng Flyway. Các phiên backend cần dùng cổng HTTP và thư mục lưu ảnh riêng. Dùng cấu hình ứng dụng của môi trường demo cho OAuth, Redis, OCR và FinAI nếu cần các chức năng đó.

   ```powershell
   $env:SPRING_PROFILES_ACTIVE = 'demo'
   $env:SPRING_DATASOURCE_URL = "jdbc:postgresql://127.0.0.1:$env:FINORA_DEMO_DB_PORT/finora_demo"
   $env:SPRING_DATASOURCE_USERNAME = 'postgres'
   $env:SPRING_DATASOURCE_PASSWORD = $env:FINORA_DEMO_DB_PASSWORD
   $env:SERVER_ADDRESS = '127.0.0.1'
   $env:SERVER_PORT = '15437'
   $env:SPRING_DATA_REDIS_HOST = '127.0.0.1'
   $env:SPRING_DATA_REDIS_PORT = $env:FINORA_DEMO_REDIS_PORT
   $env:SUPER_ADMIN_USER = 'admin_demo'
   $env:SUPER_ADMIN_EMAIL = 'admin_demo@finora.demo'
   $env:SUPER_ADMIN_PASSWORD = $env:FINORA_DEMO_PASSWORD
   $env:GOOGLE_CLIENT_ID = 'finora-demo-local'
   $env:GOOGLE_CLIENT_SECRET = 'finora-demo-local'
   $env:FACEBOOK_CLIENT_ID = 'finora-demo-local'
   $env:FACEBOOK_CLIENT_SECRET = 'finora-demo-local'
   mvn -f backend/pom.xml spring-boot:run
   ```

3. Sau khi backend khởi tạo Admin, chạy các lệnh sau từ một terminal khác có cùng biến môi trường demo. Seeder tái sử dụng Admin bootstrap nếu danh tính và mật khẩu khớp chính xác. Để mở Web, chạy Vite với `VITE_BACKEND_URL=http://127.0.0.1:15437`.

   ```powershell
   docker compose -p finora-demo -f docker-compose.demo.yml run --build --rm demo-seeder seed
   docker compose -p finora-demo -f docker-compose.demo.yml run --rm demo-seeder verify
   $env:VITE_BACKEND_URL = 'http://127.0.0.1:15437'
   npm --prefix frontend-web run dev
   ```

### Tạo lại một môi trường sạch

Chọn tên project Compose mới, ví dụ `finora-demo-next`, và chọn cổng PostgreSQL, Redis, backend riêng nếu chạy song song. Lặp lại ba bước trên với project và cổng mới. Compose sẽ cấp volume mới. Dùng lại cùng ngày `--as-of` để tái tạo lịch sử và nội dung, hoặc dùng ngày hiện tại cho buổi bảo vệ. UUID cho dữ liệu persona và giao dịch ổn định với cùng đầu vào. Danh tính do backend bootstrap, hash mật khẩu có salt và sequence PostgreSQL có thể khác.

### OCR

Thư mục [hóa đơn mẫu](./database/demo-seed/receipts) có bảy hóa đơn tổng hợp và một ảnh thông báo để thử trường hợp bị từ chối. Tập hóa đơn gồm siêu thị, nhà hàng, cà phê, nhà thuốc, điện nước, mua sắm và di chuyển. Ảnh ghi ngày 11/12/2026.

Bật OCR Service và đặt `OCR_SERVICE_URL` cho backend demo. Sau khi seed cơ sở và kiểm tra đối soát, chạy lệnh dưới đây từ terminal có `FINORA_DEMO_DB_PORT`, `FINORA_DEMO_DB_PASSWORD` và `FINORA_DEMO_PASSWORD`. Python cần `psycopg2`.

```powershell
python -B database/demo-seed/stage_ocr.py --backend-port 15437
```

Lệnh này kiểm tra marker PostgreSQL và phiên đăng nhập của backend trước khi upload. Kết quả đến từ PaddleOCR hoặc OCR Service đã cấu hình. Hóa đơn siêu thị được xác nhận thành giao dịch 75.000 ₫ từ tài khoản dự phòng của Bảo. Sáu hóa đơn còn lại để chờ xác nhận. Ảnh thông báo được chạy qua OCR và bị từ chối trước khi lưu. Chạy lại trên fixture chưa bị thao tác thêm sẽ nhận diện các bản đã lưu bằng SHA-256 của ảnh tải qua API. Layer OCR tăng riêng số giao dịch của môi trường diễn thử thêm một, so với 5.856 giao dịch nền.

Khi demo OCR, có thể đóng gói bằng `mvn -f backend/pom.xml -DskipTests package` rồi chạy JAR từ một thư mục demo riêng. Backend lưu ảnh theo thư mục chạy. Trên Mobile, dùng địa chỉ phiên backend demo mà thiết bị truy cập được, thay vì trỏ vào backend thông thường.

## Tài khoản demo

Đăng nhập bằng username trong bảng và mật khẩu `FINORA_DEMO_PASSWORD` của môi trường đang mở. Tất cả danh tính và hóa đơn đều là dữ liệu tổng hợp. Thu nhập dưới đây là mức đầu vào theo tháng, có dao động theo hợp đồng hoặc doanh thu ở một số persona.

| Username | Họ tên | Vai trò hoặc bối cảnh | Thu nhập/tháng | Điểm demo |
| --- | --- | --- | ---: | --- |
| `minh_father` | Nguyễn Văn Minh | Phụ huynh, kỹ sư | 28 triệu ₫ | Chủ nhóm gia đình, nạp tiền ví con |
| `mai_mother` | Trần Ngọc Mai | Phụ huynh, kế toán | 19 triệu ₫ | Quản trị nhóm gia đình, ngân sách gần ngưỡng |
| `bin_kid` | Nguyễn Gia Bảo | Trẻ em | Tiền tiêu vặt | Ví trẻ em, nhiệm vụ và yêu cầu chờ duyệt |
| `bong_kid` | Nguyễn Hà My | Trẻ em | Tiền tiêu vặt | Ví trẻ em và lịch sử nạp |
| `bao_dev` | Phạm Quốc Bảo | Lập trình viên | 22 triệu ₫ | Dashboard chính, dự báo, khoản chi bất thường, chia tiền |
| `linh_mkt` | Lê Khánh Linh | Marketing | 16 triệu ₫ | Chi tiêu du lịch, quỹ cặp đôi |
| `huy_student` | Trần Đức Huy | Sinh viên làm thêm | 7 triệu ₫ | Thu nhập thấp, ngân sách và khoản thuê |
| `tuan_office` | Hoàng Anh Tuấn | Nhân viên văn phòng | 14 triệu ₫ | Công nợ nhóm phòng trọ, chi phí định kỳ |
| `trang_freelance` | Đỗ Thu Trang | Thiết kế tự do | khoảng 15 triệu ₫ | Thu nhập theo dự án, mục tiêu mua bảng vẽ |
| `khang_sales` | Nguyễn Minh Khang | Nhân viên kinh doanh | 18 triệu ₫ | Nợ và mô hình chi tiêu theo nghề |
| `vy_student` | Vũ Thảo Vy | Sinh viên | 5 triệu ₫ | Học phí và hạn mức sinh hoạt |
| `nam_merchant` | Phan Hoàng Nam | Chủ cửa hàng | khoảng 30 triệu ₫ | Doanh thu biến động, dự phòng cửa hàng |
| `ha_teacher` | Bùi Thanh Hà | Giáo viên | 13 triệu ₫ | Tiết kiệm cho học bổng |
| `phuc_shipper` | Đặng Đức Phúc | Giao hàng | 11 triệu ₫ | Chi phí xe và dự phòng |
| `duy_tech` | Đặng Hoàng Duy | Kỹ sư thu nhập cao | 36 triệu ₫ | Tài khoản dự phòng và nhóm đồng nghiệp |
| `hanh_office` | Ngô Thu Hạnh | Nhân viên văn phòng | 18,5 triệu ₫ | Chủ nhóm đồng nghiệp |
| `yen_student` | Lý Hải Yến | Sinh viên | 4,3 triệu ₫ | Ngân sách thấp và nhóm thiện nguyện |
| `thao_design` | Võ Minh Thảo | Thiết kế tự do | khoảng 13,4 triệu ₫ | Đối chiếu doanh thu và kế hoạch |
| `son_shop` | Lương Thanh Sơn | Kinh doanh | khoảng 25,5 triệu ₫ | Doanh thu, vay vốn và thiện nguyện |
| `ngoc_teacher` | Lâm Bích Ngọc | Giáo viên | 11,5 triệu ₫ | Chủ nhóm thiện nguyện |
| `an_new` | Đỗ Hoài An | Người dùng mới | Chưa khai báo | Dashboard rỗng, một lời mời chờ phản hồi |
| `admin_demo` | Trịnh Minh Quân hoặc tên Admin bootstrap | Quản trị viên | — | Thống kê, danh sách người dùng, phản hồi |

## Nhóm

| Nhóm | Chủ nhóm | Thành viên khác |
| --- | --- | --- |
| Gia đình Minh - Mai | `minh_father` | `mai_mother` (quản trị nhóm), `bin_kid`, `bong_kid` |
| Cặp đôi Bảo - Linh | `bao_dev` | `linh_mkt` |
| Phòng trọ 302 | `bao_dev` | `huy_student`, `tuan_office` |
| Hội bạn thân Đại học | `bao_dev` | `linh_mkt`, `huy_student`, `trang_freelance` |
| Du lịch Đà Lạt | `bao_dev` | `linh_mkt`, `tuan_office`, `trang_freelance` |
| Đồng nghiệp cuối tuần | `hanh_office` | `duy_tech`, `thao_design`, `tuan_office` |
| Tủ sách cho em | `ngoc_teacher` | `ha_teacher`, `yen_student`, `son_shop` |

## Kịch bản bảo vệ

1. Mở Dashboard của Bảo, lọc tháng hiện tại, xem thu–chi, tài khoản và lịch định kỳ. Mở phân tích để xem khoản màn hình Dell 7,5 triệu ₫.
2. So sánh ngân sách tháng hoặc quý giữa Minh, Mai và Bảo. Mở mục tiêu đã hoàn thành và mục tiêu còn đang góp. Mở sổ nợ để đối chiếu gốc, đã trả và còn lại.
3. Mở Phòng trọ 302. So sánh tiền đã ứng, phần chi phí hiển thị trên báo cáo, công nợ và thanh toán chờ xác nhận. Mở Gia đình Minh - Mai bằng tài khoản Minh và Bin để trình bày phạm vi truy cập.
4. Tải hóa đơn Bách Hóa Mùa Hạ, kiểm tra tổng tiền và dùng tài khoản dự phòng để thử xác nhận. Mở Admin xem thống kê, người dùng, phản hồi và lịch sử OCR.
5. Chuyển sang An để trình bày dashboard mới và lời mời. Chạy FinAI khi môi trường demo đã có cấu hình model.

### Câu hỏi mẫu cho FinAI

- “Tháng này tôi chi bao nhiêu cho ăn uống? Cho tôi xem hai khoản lớn nhất.”
- “Ngân sách nào đang gần vượt?”
- “Những khoản nợ nào sắp đến hạn và còn bao nhiêu tiền gốc?”
- “Dự báo số dư 14 ngày tới và cho tôi biết khoản chi bất thường gần nhất.”
- “Tạo khoản chi 45.000 đồng mua vở từ ví tiền mặt hôm nay.” Kiểm tra đề xuất, đối chiếu tài khoản rồi xác nhận.
- “Chuyển 200.000 đồng từ tài khoản thanh toán sang ví tiền mặt.” Kiểm tra số dư hai phía và báo cáo thu–chi sau khi xác nhận.

Kết quả định lượng và giới hạn kiểm chứng nằm trong [bảng coverage](./docs/demo-data/COVERAGE.md).

## Kịch bản bảo vệ theo thời lượng

Chọn 7 tài khoản có sẵn dưới đây. Mỗi tài khoản dùng mật khẩu của volume demo đang chạy. Trước giờ bảo vệ, đặt `DEMO_DATE` theo ngày chuẩn bị, tạo volume mới nếu cần, chạy `verify` rồi tạo lớp OCR. Kiểm tra tài khoản, nhóm, thông báo và PDF/Excel trên đúng trình duyệt sẽ trình bày.

| Tài khoản | Hồ sơ và màn hình cần mở | Thao tác và kết quả dự kiến | Câu hỏi FinAI |
| --- | --- | --- | --- |
| `bao_dev` | Lập trình viên, 22 triệu/tháng. Dashboard, Ví, Ngân sách, Báo cáo, Phân tích và OCR. | Chuyển tháng ↔ tuần, chỉ khoản màn hình 7,5 triệu, kiểm tra thu vào từ ví nội bộ không thành thu nhập báo cáo. Quét hóa đơn Bếp Nhà, kiểm tra 144.000 ₫ và để chờ duyệt. | “Tháng này tôi chi bao nhiêu cho ăn uống?” hoặc “Ghi chi 45.000 ₫ mua vở từ ví tiền mặt hôm nay.” |
| `linh_mkt` | Nhân viên marketing, 16 triệu/tháng, có chi phí du lịch. Ngân sách, Báo cáo, mục tiêu Quỹ du lịch, khoản nợ. | So sánh với Bảo và mở kỳ tháng trước. Số tiền và danh sách tài khoản đổi theo đúng người. | “Ngân sách nào sắp chạm hạn mức? Khoản vay còn bao nhiêu tiền gốc?” |
| `minh_father` | Phụ huynh, kỹ sư, chủ nhóm Gia đình Minh - Mai. Nhóm, Quỹ, Tin nhắn, Ví trẻ em. | Mở ví Bin và Bông, xem tiền tiêu vặt, lần nạp và yêu cầu 45.000 ₫. Duyệt hoặc nạp tiền trên volume diễn thử. | “Nạp 40.000 ₫ từ ví tiền mặt của tôi cho ví Nguyễn Gia Bảo (Bin).” |
| `bin_kid` | Trẻ em, có ví do phụ huynh quản lý. Ví trẻ em, Việc nhà, Yêu cầu chi. | Mở “Dọn góc học tập” ở trạng thái đã giao và yêu cầu chi đang chờ. Các màn hình ví người lớn bị giới hạn theo vai trò. | “Ví của con còn bao nhiêu? Con có yêu cầu chi nào đang chờ?” |
| `trang_freelance` | Thiết kế tự do, thu nhập theo dự án. Thu chi, Mục tiêu mua bảng vẽ, Dự báo. | So sánh hai tháng để thấy thu nhập thay đổi. Theo dõi lịch sử đóng góp và số tiền còn thiếu. | “Hai tháng gần đây doanh thu khác nhau như thế nào?” |
| `an_new` | Người dùng mới, chưa có ví và giao dịch. Dashboard, Ví, Nhóm. | Xem trạng thái rỗng và một lời mời đang chờ. Nếu tạo ví, đề xuất cần xác nhận trước khi danh sách thay đổi. | “Tôi mới dùng Finora, hướng dẫn tạo ví tiền mặt với số dư ban đầu 0 ₫.” |
| `admin_demo` | Quản trị viên. Tổng quan, Người dùng, OCR, Phản hồi, Audit log. | Đối chiếu 22 tài khoản trước thao tác thử, mở phản hồi Bảo và xem nhật ký từ thao tác thật. Admin dùng màn hình giám sát thay cho luồng FinAI cá nhân. | Không dùng FinAI cá nhân trong phân đoạn Admin. |

| Thời lượng | Phân đoạn |
| --- | --- |
| **10 phút** | 0–2’ Bảo và dashboard. 2–4’ ngân sách, giao dịch và dự báo. 4–6’ Minh và Bin, đối chiếu ví trẻ em. 6–8’ Bảo quét OCR và giải thích trạng thái chờ. 8–10’ Admin thống kê và tổng kết. |
| **15 phút** | 0–3’ Bảo, số dư và kỳ báo cáo. 3–5’ Linh, so sánh tháng và dư nợ. 5–8’ Minh và Bin, quỹ và yêu cầu chi. 8–10’ Bảo, FinAI đề xuất rồi xác nhận một lần. 10–12’ OCR và file báo cáo. 12–15’ An, Admin và nhật ký. |
| **20 phút** | 0–4’ Bảo, dashboard và báo cáo nhiều kỳ. 4–6’ Linh và Trang, so sánh thu nhập và mục tiêu. 6–10’ Nhóm Phòng trọ 302, chia chi và quyết toán, rồi Minh/Bin. 10–13’ FinAI READ, WRITE, hủy hoặc xác nhận. 13–16’ OCR, PDF và Excel. 16–18’ An, trạng thái rỗng và lời mời. 18–20’ Admin và kết quả đối soát. |

### Checklist Mobile trên thiết bị

- Đặt backend demo ở địa chỉ thiết bị truy cập được trên mạng riêng. Xác nhận bản cài dùng URL demo.
- Đăng nhập Bảo, kiểm tra thứ tự danh sách, biểu đồ và số dư. Đổi bộ lọc ngày, tuần, tháng, quý và năm.
- Mở nhóm Phòng trọ 302, kéo phân trang chi phí và tin nhắn. Gửi thử một bình luận trên volume diễn thử.
- Với Minh và Bin, đối chiếu hai số dư và trạng thái duyệt. Thử mở màn hình người lớn từ tài khoản Bin.
- Kiểm tra quyền Camera và thư viện, quét một ảnh giả lập, tải lại ảnh, thử xác nhận và quay lại lịch sử.
- Với An, xác nhận trạng thái rỗng, điều hướng qua lời mời. Kiểm tra avatar, thumbnail, định dạng VND và giao diện khi mất mạng.
- Thử chia sẻ hoặc mở file từ Mobile ở những màn có nút xuất. Web PDF và Excel là luồng riêng.

## Nghiệm thu Phase 3 ngày 11/12/2026

Ảnh chụp `DEMO_DATE=2026-12-11` có 22 người dùng, 5.856 giao dịch, 67 tài khoản cá nhân, 2 ví trẻ em và 7 nhóm. Đã dùng phiên backend demo để đăng nhập từng tài khoản. 18 hồ sơ người lớn có lịch sử giao dịch. Hai hồ sơ trẻ em dùng ví do phụ huynh quản lý, An minh họa trạng thái người dùng mới, và Admin dùng cho nghiệp vụ vận hành.

- [Danh sách 22 tài khoản và 7 nhóm](docs/demo-data/DEMO_INVENTORY.md)
- [Chi tiết thu chi nhóm, quyết toán, tin nhắn và bình luận](docs/demo-data/DEMO_GROUP_ACTIVITY.csv)
- [Các kết quả Web, Mobile, FinAI và giới hạn nghiệm thu](docs/demo-data/COVERAGE.md#nghiệm-thu-phase-3)
- [Cấu hình demo VPS, reset, backup và rollback](DEMO_DEPLOYMENT.md)

Để tái tạo mốc nghiệm thu sau khi reset, chạy staging với tham số `--pending-only` rồi chạy lại `verify`. Bảy ảnh được đọc từ OCR thật và kiểm tra SHA-256 khi tải qua API. Kết quả xác nhận hóa đơn thành giao dịch nên trình diễn trên phiên diễn tập.

### Chạy Mobile với backend demo

Từ `frontend-app`, đặt biến môi trường URL API vào backend demo. Địa chỉ mẫu Android Emulator dưới đây ánh xạ cổng demo trên máy chủ phát triển.

~~~bash
EXPO_PUBLIC_API_URL=http://10.0.2.2:15637/api/v1 npx expo start
~~~

Thiết bị thật cần truy cập URL HTTPS demo hoặc backend demo trên mạng riêng. Build và chạy development client khi tính năng cần native module. Kiểm tra khóa và mở app lại, khôi phục phiên qua SecureStore, refresh token hết hạn ngắn, thao tác thông báo sau khi đăng xuất, rồi chạy checklist Mobile ở trên. Với bản cũ từng lưu token dự phòng dưới dạng tệp, đăng nhập lại nếu credential trong SecureStore không còn dùng được.

## Nghiệm thu Phase 4 ngày 11/12/2026

Hai phép kiểm tra dùng chung dữ liệu demo và có mục đích riêng. Chạy cả hai trên PostgreSQL demo cô lập.

1. Chạy `demo-seeder verify` sau khi seed và nạp bảy OCR ở chế độ chờ xác nhận. 23 phép kiểm tra xác nhận snapshot gốc trước khi diễn tập.
2. Chạy [verify_runtime.sql](database/demo-seed/verify_runtime.sql) sau khi thực hiện nghiệp vụ qua app hoặc API. File chạy trong transaction chỉ đọc, kiểm tra marker và database `finora_demo`, rồi in số bản ghi lệch trên từng dòng. Kết quả đạt khi mọi giá trị đều bằng 0.

~~~bash
docker compose --env-file .env.demo -p finora-demo -f docker-compose.demo.yml \
  exec -T demo-db psql -U postgres -d finora_demo -v ON_ERROR_STOP=1 \
  < database/demo-seed/verify_runtime.sql
~~~

Dùng snapshot hoặc restore sạch để quay về danh sách 5.856 giao dịch sau diễn tập. Xem [kết quả Phase 4](docs/demo-data/COVERAGE.md#nghiệm-thu-phase-4) và [quy trình triển khai](DEMO_DEPLOYMENT.md).

Trên Mobile, đặt `EXPO_PUBLIC_API_URL` trỏ backend demo trước khi chạy Expo. Kiểm tra đổi tài khoản khi request đang tải, khóa và mở app, refresh token, tạo/sửa giao dịch, chọn ảnh và xác nhận OCR, đề xuất FinAI, đóng quỹ nhóm và nạp ví trẻ em. Với Android Emulator dùng IP `10.0.2.2` và cổng backend demo. Với thiết bị thật dùng địa chỉ API demo mà thiết bị truy cập được.
