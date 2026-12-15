# Kiểm kê thực tế Finora Phase 3

Ảnh chụp PostgreSQL demo cô lập ngày 11/12/2026. OCR đã nạp ở trạng thái chờ xác nhận.
Đăng nhập bằng username hoặc email demo trong bảng và giá trị `FINORA_DEMO_PASSWORD` do người vận hành đặt.
Thu và chi lũy kế toàn kỳ, đơn vị VND, từ view báo cáo cá nhân. Giao dịch gồm cả các bút toán chuyển nội bộ. Cột Ví ghi số tài khoản cá nhân + ví trẻ em. OCR ghi đã xác nhận/tổng.

## 22 tài khoản

| Đăng nhập | Họ tên | Vai trò | Hoàn cảnh | Ví | Thu | Chi | Giao dịch | Ngân sách | Mục tiêu | Vay/cho vay | Lịch | Nhóm | OCR | Luồng demo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `admin_demo` / `admin_demo@finora.demo` | Hệ Thống Admin | ADMIN | Quản trị hệ thống | 0 + 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | — | 0/0 | Thống kê, danh sách người dùng, phản hồi |
| `an_new` / `an_new@finora.demo` | Đỗ Hoài An | USER | Người mới | 0 + 0 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | — | 0/0 | Dashboard rỗng, một lời mời chờ phản hồi |
| `bao_dev` / `bao.dev@finora.demo` | Phạm Quốc Bảo | USER | Lập trình viên (User Demo Chính) | 4 + 0 | 133.833.333 | 76.779.898 | 351 | 7 | 2 | 1/1 | 3 | Cặp đôi Bảo - Linh (OWNER), Du lịch Đà Lạt (OWNER), Hội bạn thân Đại học (OWNER), Phòng trọ 302 (OWNER) | 0/7 | Dashboard chính, dự báo, khoản chi bất thường, chia tiền |
| `bin_kid` / `bin.kid@finora.kids` | Nguyễn Gia Bảo (Bin) | USER · trẻ em | Con trai lớn, 12 tuổi | 0 + 1 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | Gia đình Minh - Mai (MEMBER) | 0/0 | Ví trẻ em, nhiệm vụ và yêu cầu chờ duyệt |
| `bong_kid` / `bong.kid@finora.kids` | Nguyễn Hà My (Bông) | USER · trẻ em | Con gái út, 9 tuổi | 0 + 1 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0 | Gia đình Minh - Mai (MEMBER) | 0/0 | Ví trẻ em và lịch sử nạp |
| `duy_tech` / `duy_tech@finora.demo` | Đặng Hoàng Duy | USER | Kỹ sư, thu nhập cao | 4 + 0 | 225.000.000 | 82.474.084 | 327 | 7 | 2 | 0/1 | 3 | Đồng nghiệp cuối tuần (MEMBER) | 0/0 | Tài khoản dự phòng và nhóm đồng nghiệp |
| `ha_teacher` / `ha.teacher@finora.demo` | Bùi Thanh Hà | USER | Giáo viên trung học chu đáo | 4 + 0 | 78.000.000 | 54.549.225 | 327 | 7 | 2 | 1/0 | 3 | Tủ sách cho em (MEMBER) | 0/0 | Tiết kiệm cho học bổng |
| `hanh_office` / `hanh_office@finora.demo` | Ngô Thu Hạnh | USER | Nhân viên văn phòng | 4 + 0 | 111.000.000 | 56.406.344 | 327 | 7 | 2 | 1/0 | 3 | Đồng nghiệp cuối tuần (OWNER) | 0/0 | Chủ nhóm đồng nghiệp |
| `huy_student` / `huy.student@finora.demo` | Trần Đức Huy | USER | Sinh viên làm thêm part-time | 3 + 0 | 42.000.000 | 35.856.488 | 322 | 7 | 2 | 2/0 | 3 | Hội bạn thân Đại học (MEMBER), Phòng trọ 302 (MEMBER) | 0/0 | Thu nhập thấp, ngân sách và khoản thuê |
| `khang_sales` / `khang.sales@finora.demo` | Nguyễn Minh Khang | USER | Nhân viên kinh doanh & hoa hồng | 4 + 0 | 108.000.000 | 74.249.898 | 322 | 7 | 2 | 2/0 | 3 | — | 0/0 | Nợ và mô hình chi tiêu theo nghề |
| `linh_mkt` / `linh.mkt@finora.demo` | Lê Khánh Linh | USER | Nhân viên Marketing năng động | 4 + 0 | 97.333.333 | 68.747.174 | 341 | 7 | 2 | 1/1 | 3 | Cặp đôi Bảo - Linh (MEMBER), Du lịch Đà Lạt (MEMBER), Hội bạn thân Đại học (MEMBER) | 0/0 | Chi tiêu du lịch, quỹ cặp đôi |
| `mai_mother` / `mai.mother@finora.demo` | Trần Ngọc Mai | USER | Mẹ, Kế toán trưởng chu đáo | 4 + 0 | 114.000.000 | 62.088.215 | 328 | 7 | 2 | 2/0 | 3 | Gia đình Minh - Mai (ADMIN) | 0/0 | Quản trị nhóm gia đình, ngân sách gần ngưỡng |
| `minh_father` / `minh.father@finora.demo` | Nguyễn Văn Minh | USER | Bố, Kỹ sư phần mềm cấp cao | 4 + 0 | 175.000.000 | 115.805.960 | 336 | 7 | 2 | 1/1 | 3 | Gia đình Minh - Mai (OWNER) | 0/0 | Chủ nhóm gia đình, nạp tiền ví con |
| `nam_merchant` / `nam.merchant@finora.demo` | Phan Hoàng Nam | USER | Chủ cửa hàng phụ kiện điện thoại | 4 + 0 | 187.000.000 | 131.104.151 | 321 | 7 | 2 | 0/1 | 3 | — | 0/0 | Doanh thu biến động, dự phòng cửa hàng |
| `ngoc_teacher` / `ngoc_teacher@finora.demo` | Lâm Bích Ngọc | USER | Giáo viên và thiện nguyện | 3 + 0 | 69.000.000 | 51.262.505 | 321 | 7 | 2 | 1/0 | 3 | Tủ sách cho em (OWNER) | 0/0 | Chủ nhóm thiện nguyện |
| `phuc_shipper` / `phuc.shipper@finora.demo` | Đặng Đức Phúc | USER | Nhân viên giao hàng công nghệ | 3 + 0 | 66.000.000 | 36.327.710 | 315 | 7 | 2 | 1/0 | 3 | — | 0/0 | Chi phí xe và dự phòng |
| `son_shop` / `son_shop@finora.demo` | Lương Thanh Sơn | USER | Chủ cửa hàng | 4 + 0 | 152.235.000 | 129.505.836 | 321 | 7 | 2 | 1/0 | 3 | Tủ sách cho em (MEMBER) | 0/0 | Doanh thu, vay vốn và thiện nguyện |
| `thao_design` / `thao_design@finora.demo` | Võ Minh Thảo | USER | Thiết kế tự do | 4 + 0 | 78.032.666 | 58.352.764 | 321 | 7 | 2 | 0/1 | 3 | Đồng nghiệp cuối tuần (MEMBER) | 0/0 | Đối chiếu doanh thu và kế hoạch |
| `trang_freelance` / `trang.freelance@finora.demo` | Đỗ Thu Trang | USER | Freelancer thiết kế đồ họa | 4 + 0 | 103.850.000 | 60.970.771 | 322 | 7 | 2 | 1/1 | 3 | Du lịch Đà Lạt (MEMBER), Hội bạn thân Đại học (MEMBER) | 0/0 | Thu nhập theo dự án, mục tiêu mua bảng vẽ |
| `tuan_office` / `tuan.office@finora.demo` | Hoàng Anh Tuấn | USER | Nhân viên văn phòng ổn định | 4 + 0 | 85.166.666 | 51.487.554 | 324 | 7 | 2 | 1/1 | 3 | Du lịch Đà Lạt (MEMBER), Phòng trọ 302 (MEMBER), Đồng nghiệp cuối tuần (MEMBER) | 0/0 | Công nợ nhóm phòng trọ, chi phí định kỳ |
| `vy_student` / `vy.student@finora.demo` | Vũ Thảo Vy | USER | Sinh viên đại học năm 3 | 3 + 0 | 30.000.000 | 24.895.702 | 315 | 7 | 2 | 1/0 | 3 | — | 0/0 | Học phí và hạn mức sinh hoạt |
| `yen_student` / `yen_student@finora.demo` | Lý Hải Yến | USER | Sinh viên, ngân sách thấp | 3 + 0 | 25.800.000 | 21.978.329 | 315 | 7 | 2 | 1/0 | 3 | Tủ sách cho em (MEMBER) | 0/0 | Ngân sách thấp và nhóm thiện nguyện |

## 7 nhóm

Chi nhóm và quyết toán được đếm riêng. [CSV hoạt động nhóm](DEMO_GROUP_ACTIVITY.csv) liệt kê các khoản chi, góp quỹ, quyết toán, tin nhắn và bình luận.

| Nhóm | Loại | Quỹ (VND) | Đóng quỹ | Chi nhóm | Quyết toán | Tin nhắn | Bình luận | Ví trẻ em |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Cặp đôi Bảo - Linh | COUPLE | 1.800.000 | 12 | 6 | 0 | 76 | 6 | 0 |
| Du lịch Đà Lạt | TRAVEL | 1.800.000 | 12 | 7 | 2 | 76 | 6 | 0 |
| Gia đình Minh - Mai | FAMILY | 1.800.000 | 12 | 6 | 0 | 76 | 6 | 2 |
| Hội bạn thân Đại học | OTHER | 1.800.000 | 12 | 6 | 0 | 76 | 6 | 0 |
| Phòng trọ 302 | ROOMMATE | 1.800.000 | 12 | 7 | 2 | 76 | 6 | 0 |
| Tủ sách cho em | OTHER | 1.800.000 | 12 | 6 | 0 | 76 | 6 | 0 |
| Đồng nghiệp cuối tuần | PROJECT | 1.800.000 | 12 | 6 | 0 | 76 | 6 | 0 |

### Thành viên và ví trẻ em

| Nhóm | Thành viên và vai trò | Ví trẻ em |
| --- | --- | --- |
| Cặp đôi Bảo - Linh | Lê Khánh Linh (`linh_mkt`, MEMBER), Phạm Quốc Bảo (`bao_dev`, OWNER) | — |
| Du lịch Đà Lạt | Lê Khánh Linh (`linh_mkt`, MEMBER), Đỗ Thu Trang (`trang_freelance`, MEMBER), Hoàng Anh Tuấn (`tuan_office`, MEMBER), Phạm Quốc Bảo (`bao_dev`, OWNER) | — |
| Gia đình Minh - Mai | Trần Ngọc Mai (`mai_mother`, ADMIN), Nguyễn Gia Bảo (Bin) (`bin_kid`, MEMBER), Nguyễn Hà My (Bông) (`bong_kid`, MEMBER), Nguyễn Văn Minh (`minh_father`, OWNER) | Nguyễn Gia Bảo (Bin) (400.000 ₫), Nguyễn Hà My (Bông) (280.000 ₫) |
| Hội bạn thân Đại học | Trần Đức Huy (`huy_student`, MEMBER), Lê Khánh Linh (`linh_mkt`, MEMBER), Đỗ Thu Trang (`trang_freelance`, MEMBER), Phạm Quốc Bảo (`bao_dev`, OWNER) | — |
| Phòng trọ 302 | Trần Đức Huy (`huy_student`, MEMBER), Hoàng Anh Tuấn (`tuan_office`, MEMBER), Phạm Quốc Bảo (`bao_dev`, OWNER) | — |
| Tủ sách cho em | Bùi Thanh Hà (`ha_teacher`, MEMBER), Lương Thanh Sơn (`son_shop`, MEMBER), Lý Hải Yến (`yen_student`, MEMBER), Lâm Bích Ngọc (`ngoc_teacher`, OWNER) | — |
| Đồng nghiệp cuối tuần | Đặng Hoàng Duy (`duy_tech`, MEMBER), Võ Minh Thảo (`thao_design`, MEMBER), Hoàng Anh Tuấn (`tuan_office`, MEMBER), Ngô Thu Hạnh (`hanh_office`, OWNER) | — |

18 tài khoản người lớn có lịch sử tài chính. Bin và Bông dùng ví do phụ huynh quản lý. An là ca trạng thái rỗng, còn Admin là ca vận hành. Mỗi tài khoản đã đăng nhập thành công trên phiên backend demo.
