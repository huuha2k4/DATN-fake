# Báo cáo dữ liệu demo Finora — DEMO_3M_2026

Tạo và đối chiếu ngày 20/12/2026, giờ Việt Nam, qua API công khai Finora trong phiên Playwright do chủ tài khoản tự đăng nhập. Kỳ giao dịch từ 01/09 đến 30/11/2026, đơn vị VND.

## Trạng thái trước và sau

| Dữ liệu | Trước | Sau |
| --- | --- | --- |
| Ví | 0 | 1 |
| Số dư ví demo | Chưa có ví | 7.800.000 |
| Ngân sách | 0 | 3 |
| Mục tiêu | 0 | 2 |
| Khoản nợ | 0 | 2 |
| Lần ghi nhận trả nợ | 0 | 1 |
| Lịch định kỳ | 0 | 3 |
| Giao dịch có marker | 0 | 76 |

Tổng tài sản trong snapshot ban đầu là 0 vì tài khoản chưa có ví. Ví mới `70f9ecc9-11b2-4882-934c-db0cb52a607d` mang tên **VCB Demo 3 tháng**, loại `BANK_ACCOUNT`, ngân hàng Vietcombank, có tính vào tổng tài sản. Số dư khởi tạo 2.000.000 ₫, số dư sau seed 7.800.000 ₫. Mô tả `DEMO_3M_2026`.

## Tổng giao dịch

| Tháng | Số giao dịch trước | Thu sau | Chi sau | Chênh lệch sau | Số giao dịch sau |
| --- | --- | --- | --- | --- | --- |
| 09/2026 | 0 | 8.000.000 | 5.800.000 | +2.200.000 | 25 |
| 10/2026 | 0 | 8.000.000 | 6.280.000 | +1.720.000 | 25 |
| 11/2026 | 0 | 8.000.000 | 6.120.000 | +1.880.000 | 26 |
| Cộng | 0 | 24.000.000 | 18.200.000 | +5.800.000 | 76 |

Trước seed, ba kỳ đều có 0 ₫ thu và 0 ₫ chi. Báo cáo và sổ giao dịch theo ví khớp từng tháng.

| Danh mục | 09/2026 | 10/2026 | 11/2026 |
| --- | --- | --- | --- |
| Lương | 8.000.000 | 8.000.000 | 8.000.000 |
| Nhà ở | 2.500.000 | 2.500.000 | 2.500.000 |
| Ăn uống | 1.450.000 | 1.650.000 | 1.520.000 |
| Hóa đơn, tiện ích | 520.000 | 480.000 | 550.000 |
| Đi lại | 480.000 | 580.000 | 510.000 |
| Mua sắm | 350.000 | 520.000 | 420.000 |
| Giải trí | 250.000 | 300.000 | 280.000 |
| Y tế, sức khỏe | 150.000 | 100.000 | 220.000 |
| Chi phí khác | 100.000 | 150.000 | 120.000 |

Điện, nước và Internet có ba giao dịch riêng mỗi tháng, thuộc danh mục có sẵn Hóa đơn, tiện ích. 23 danh mục ban đầu được tái sử dụng ở nơi phù hợp.

## Ngân sách, mục tiêu, khoản nợ và lịch

| Tên ngân sách trả từ API | ID | Kỳ | Hạn mức | Chi thuộc các hạng mục |
| --- | --- | --- | --- | --- |
| Ngân sách tháng 09/2026 | `a2649f73-7103-476d-940f-333b58b0a6a5` | 2026-09-01 – 2026-09-30 | 6.400.000 | 5.700.000 |
| Ngân sách tháng 10/2026 | `41294967-966f-49d9-8598-41928d21bf3b` | 2026-10-01 – 2026-10-31 | 6.400.000 | 6.130.000 |
| Ngân sách tháng 11/2026 | `185d53ee-e75a-4c37-8704-9f3c2fd866bd` | 2026-11-01 – 2026-11-30 | 6.400.000 | 6.000.000 |

API tự đặt tên theo mẫu Ngân sách tháng MM/YYYY và schema tạo ngân sách tháng không có ô note. Các ID xác định chính xác ba ngân sách demo. Chi trong ngân sách thấp hơn tổng chi tháng vì không phân bổ hạn mức cho danh mục Chi phí khác.

| Hạng mục | Hạn mức mỗi tháng | ID hạng mục tháng 09 | ID hạng mục tháng 10 | ID hạng mục tháng 11 |
| --- | --- | --- | --- | --- |
| Nhà ở | 2.500.000 | `8213cfe4-53e4-4ced-9fbe-52bddb95f19e` | `26add54f-1c54-4cd3-ab50-e6a2f03954b9` | `aaeb82fe-babc-42cb-9935-7cd1afb14f45` |
| Ăn uống | 1.700.000 | `71e44c0a-4777-4f1c-9318-f20bf8171e1c` | `88f4e5bf-7114-46fd-a11b-98fd8d5dc1b7` | `365a5487-6397-45fa-a0f1-ce6686d98348` |
| Hóa đơn, tiện ích | 600.000 | `d6ddc16d-78f7-4f7b-859c-53167f5c2756` | `928eba13-a23e-46be-9424-9929309cefdb` | `1a0a7d54-1de9-41b5-bc58-730b482e391e` |
| Đi lại | 600.000 | `647067f3-3f0d-446b-a14d-8e11f2cfe2cd` | `094481cf-95ce-4178-af62-b7e908799270` | `b5b1c850-2dec-4118-a399-833536e6b53f` |
| Mua sắm | 500.000 | `0c0ee616-5519-4f08-8644-df79d9766ea0` | `2a885c0b-a7a6-43dd-a5a5-6bdc395cb2bc` | `7bbadebc-e8ad-4689-8799-6c095ed9b2be` |
| Giải trí | 300.000 | `ef74e039-3fec-447c-a4c5-e16c8d9b31f3` | `a2ac533a-daf1-4032-9839-5c552281dafa` | `f1b47a25-a75a-4ace-93bc-ec9aef0fba4d` |
| Y tế, sức khỏe | 200.000 | `13e48cf1-dc16-46ef-917a-6591411c8e24` | `b65d5fc6-f843-4768-921f-36bc8667ed15` | `6b8b35e9-385e-4326-8c8c-8e768e4b37ac` |

| Mục tiêu | ID | Đích | Hạn | Ưu tiên | Đã góp |
| --- | --- | --- | --- | --- | --- |
| Quỹ dự phòng demo | `b02a63b7-7540-4e21-891b-191a1000c510` | 18.000.000 | 2027-06-30 | HIGH | 0 |
| Mua laptop demo | `e080e69b-1d88-4040-bd8d-70272c51630c` | 20.000.000 | 2027-08-31 | MEDIUM | 0 |

| Khoản nợ | Loại | ID | Gốc | Còn lại | Ngày bắt đầu | Hạn | Nhắc |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Khoản vay mua laptop demo | BORROWING | `b5522c4e-904e-482e-bc24-072d0e38ca3c` | 4.000.000 | 3.000.000 | 2026-10-12 | 2027-02-28 | 2 ngày trước hạn |
| Minh - khoản cho mượn demo | LENDING | `0f727a82-a778-45e5-b1c6-e51983710110` | 1.500.000 | 1.500.000 | 2026-11-10 | 2027-01-15 | Tắt |

Lần trả nợ `aa3d6e09-6ac3-4db7-aec3-4bfebf64a691` ngày 2026-11-25 có số tiền và gốc 1.000.000 ₫, lãi 0 ₫. Đã xác nhận bản ghi có marker và không có account ID hay transaction ID. Hai khoản nợ có lãi suất 0% và note `DEMO_3M_2026`.

| Lịch | ID | Loại | Số tiền | Bắt đầu | Kỳ đầu | Nhắc |
| --- | --- | --- | --- | --- | --- | --- |
| Nhận lương hàng tháng | `17` | INCOME | 8.000.000 | 2027-01-01 | 2027-01-05 | Đúng ngày đến hạn |
| Thanh toán tiền phòng | `18` | EXPENSE | 2.500.000 | 2027-01-01 | 2027-01-02 | 2 ngày trước hạn |
| Thanh toán Internet | `19` | EXPENSE | 250.000 | 2027-01-01 | 2027-01-15 | 2 ngày trước hạn |

Cả ba lịch gắn với ví demo, template có note `DEMO_3M_2026`, nhắc bật ở cấp lịch và auto-execute tắt. Chưa thực thi lịch. Daily Briefing và nhắc 08:00 đang tắt trong kết quả đọc lại.

## ID từng giao dịch

### Tháng 09/2026

| Ngày | Loại | Danh mục | Mô tả | Số tiền | ID |
| --- | --- | --- | --- | --- | --- |
| 2026-09-01 | EXPENSE | Ăn uống | Ăn sáng và cà phê | 85.000 | `2d029782-a530-48c7-af3d-a1d68a60af25` |
| 2026-09-02 | EXPENSE | Nhà ở | Tiền phòng tháng 9 | 2.500.000 | `4e9673ba-edcb-4e8a-809d-f5036b3d3928` |
| 2026-09-05 | INCOME | Lương | Lương tháng 9 | 8.000.000 | `065cf2b8-743e-41cf-899d-2a519ae3dcb2` |
| 2026-09-05 | EXPENSE | Đi lại | Đổ xăng | 110.000 | `9e01a4f6-3ec9-4f78-8ef9-0f7d50178f6e` |
| 2026-09-06 | EXPENSE | Ăn uống | Cơm trưa đi làm | 115.000 | `67005f9e-e871-4fef-ac57-b28c76e26ea7` |
| 2026-09-08 | EXPENSE | Ăn uống | Đi chợ mua đồ nấu ăn | 175.000 | `e1ee66c2-1f70-4233-9a8b-65d7ee512c09` |
| 2026-09-09 | EXPENSE | Mua sắm | Mua đồ vệ sinh nhà | 190.000 | `805fdff7-f61d-4a8b-8609-25184e2d53e9` |
| 2026-09-10 | EXPENSE | Đi lại | Đi Grab về nhà | 95.000 | `f7fba0d1-ce8c-40b1-9bfb-ee856a608766` |
| 2026-09-10 | EXPENSE | Hóa đơn, tiện ích | Tiền điện phòng trọ | 180.000 | `072b4f32-a23c-47b3-ae69-d0683ad16287` |
| 2026-09-11 | EXPENSE | Ăn uống | Ăn trưa cuối tuần | 130.000 | `3dbfd390-4532-417e-9730-20d2f8842333` |
| 2026-09-13 | EXPENSE | Hóa đơn, tiện ích | Tiền nước tháng 9 | 90.000 | `a328252b-678f-491a-9c62-084cbb7e0feb` |
| 2026-09-14 | EXPENSE | Ăn uống | Mua rau, thịt ở siêu thị | 240.000 | `25a77159-ad26-4944-a7f0-fda201ca4246` |
| 2026-09-16 | EXPENSE | Đi lại | Gửi xe và đổ xăng | 125.000 | `dd66e85a-8dff-470c-ae20-8b5176cf399c` |
| 2026-09-16 | EXPENSE | Hóa đơn, tiện ích | Cước Internet tháng 9 | 250.000 | `6422c2cc-470b-4721-84fe-24eaa8d9d49a` |
| 2026-09-17 | EXPENSE | Ăn uống | Bún bò và nước uống | 95.000 | `606a9a08-3920-46d6-8006-d848f409d915` |
| 2026-09-19 | EXPENSE | Giải trí | Xem phim cuối tuần | 150.000 | `3dcd028b-104a-4a0b-b1c2-fbd6fa906631` |
| 2026-09-20 | EXPENSE | Ăn uống | Ăn tối với bạn | 165.000 | `f3ac6bd6-74d8-42a1-b9a7-f0e642dcd890` |
| 2026-09-21 | EXPENSE | Y tế, sức khỏe | Mua thuốc cảm | 150.000 | `b75dede9-aec7-4241-8f73-01e4ac5f6ddb` |
| 2026-09-22 | EXPENSE | Đi lại | Đi Grab đi làm | 80.000 | `729b6b48-500e-427d-bd19-c08f8f22d88b` |
| 2026-09-23 | EXPENSE | Mua sắm | Mua móc áo và khăn | 160.000 | `da674110-31a4-494f-9b6c-b04213cede7f` |
| 2026-09-24 | EXPENSE | Ăn uống | Siêu thị cuối tuần | 245.000 | `dc5fd47e-f098-4165-9865-f724545c6ddc` |
| 2026-09-26 | EXPENSE | Giải trí | Cà phê gặp bạn | 100.000 | `36be9fa3-0df5-4c35-a4eb-be9f5b12cbd2` |
| 2026-09-27 | EXPENSE | Đi lại | Gửi xe cuối tuần | 70.000 | `21caf35a-be9a-46ca-8ee6-f5c01a0b7dad` |
| 2026-09-28 | EXPENSE | Ăn uống | Ăn trưa và cà phê | 200.000 | `446e343b-d564-43da-bdb6-93b98540772c` |
| 2026-09-29 | EXPENSE | Chi phí khác | In hồ sơ và gửi bưu điện | 100.000 | `7c54164f-8dc5-47de-b6bb-1246427b566b` |

### Tháng 10/2026

| Ngày | Loại | Danh mục | Mô tả | Số tiền | ID |
| --- | --- | --- | --- | --- | --- |
| 2026-10-03 | EXPENSE | Nhà ở | Tiền phòng tháng 10 | 2.500.000 | `cc9f96db-636a-420e-905d-d35938011eae` |
| 2026-10-04 | EXPENSE | Ăn uống | Mua thực phẩm đầu tháng | 225.000 | `47cf63f9-b049-4a7f-949c-ed2807383603` |
| 2026-10-05 | INCOME | Lương | Lương tháng 10 | 8.000.000 | `ef1caa3e-ff56-41c9-b39a-8c2dc480f04e` |
| 2026-10-06 | EXPENSE | Ăn uống | Ăn sáng và cà phê | 95.000 | `7a8b4d19-cc40-4624-bc98-8dc1e6ac87af` |
| 2026-10-06 | EXPENSE | Đi lại | Đổ xăng đầu tháng | 130.000 | `6e0c48da-464d-4630-a767-0d3c109b3c06` |
| 2026-10-08 | EXPENSE | Mua sắm | Mua đồ dùng nhà bếp | 285.000 | `164d6ad8-374b-41d9-94ee-998604961f50` |
| 2026-10-09 | EXPENSE | Ăn uống | Cơm trưa đi làm | 125.000 | `dc7acf6c-91b5-47f2-bc96-190f95c084a4` |
| 2026-10-09 | EXPENSE | Hóa đơn, tiện ích | Tiền nước tháng 10 | 75.000 | `3e86989d-c3c9-4904-9534-1859a3fda2ea` |
| 2026-10-11 | EXPENSE | Đi lại | Đi Grab lúc trời mưa | 110.000 | `2ca35b20-75ff-4e34-83ff-94268b9e7124` |
| 2026-10-12 | EXPENSE | Hóa đơn, tiện ích | Tiền điện phòng trọ | 155.000 | `238ffc4c-417a-4087-ae4d-7b0c9bd51ac7` |
| 2026-10-12 | EXPENSE | Ăn uống | Ăn tối cùng bạn | 180.000 | `78adf020-4fac-43cd-8550-ad5c1716fcdd` |
| 2026-10-15 | EXPENSE | Ăn uống | Đi chợ mua đồ nấu ăn | 190.000 | `687d2d7e-e1c5-4e8b-ac18-2b352e8d1580` |
| 2026-10-16 | EXPENSE | Giải trí | Xem phim và bắp nước | 185.000 | `3a556903-e2db-4de8-96cc-e427c305d621` |
| 2026-10-17 | EXPENSE | Hóa đơn, tiện ích | Cước Internet tháng 10 | 250.000 | `e21a29b9-6bab-47b9-ab9f-ba9fde8b3f41` |
| 2026-10-18 | EXPENSE | Đi lại | Đổ xăng giữa tháng | 120.000 | `f6640c6f-41ac-4879-9ddc-4ec2f4294c7c` |
| 2026-10-18 | EXPENSE | Ăn uống | Mua đồ ăn tại siêu thị | 260.000 | `cea91210-6778-478b-ab27-c5e89e9581bf` |
| 2026-10-20 | EXPENSE | Y tế, sức khỏe | Mua thuốc đau họng | 100.000 | `018dc3bd-05ae-40bd-a776-19e52a9974ac` |
| 2026-10-21 | EXPENSE | Ăn uống | Cơm trưa và nước uống | 110.000 | `4f778d94-656b-46c2-ae54-be7c9b2f5a0e` |
| 2026-10-22 | EXPENSE | Mua sắm | Mua chăn mỏng | 235.000 | `6aed7da2-89f7-4b8e-876b-9278d3faa7ae` |
| 2026-10-23 | EXPENSE | Đi lại | Đi Grab đi làm | 145.000 | `3d5d08b3-259a-4ae8-a26d-971298df41d4` |
| 2026-10-25 | EXPENSE | Ăn uống | Ăn tối cuối tuần | 215.000 | `958f26df-7774-4990-abd4-068f807acf97` |
| 2026-10-27 | EXPENSE | Chi phí khác | Gửi bưu kiện | 150.000 | `7aa833ba-92d6-49d0-b617-d50f48761971` |
| 2026-10-28 | EXPENSE | Giải trí | Cà phê cuối tuần | 115.000 | `d4b6f014-6924-4c80-b35c-41bbf4666374` |
| 2026-10-29 | EXPENSE | Ăn uống | Siêu thị bổ sung thực phẩm | 250.000 | `f35bc5d3-176f-49a2-9630-ef32c4afec5f` |
| 2026-10-30 | EXPENSE | Đi lại | Gửi xe và vé xe buýt | 75.000 | `39f5fa1b-6f8f-4590-b862-4beec3ac599c` |

### Tháng 11/2026

| Ngày | Loại | Danh mục | Mô tả | Số tiền | ID |
| --- | --- | --- | --- | --- | --- |
| 2026-11-02 | EXPENSE | Nhà ở | Tiền phòng tháng 11 | 2.500.000 | `97d0ea24-166d-419f-b1f4-dcfa1b0db938` |
| 2026-11-03 | EXPENSE | Ăn uống | Ăn sáng gần nhà | 75.000 | `43a18e74-8555-43e6-9cc4-c5712435bdb6` |
| 2026-11-04 | EXPENSE | Đi lại | Đổ xăng đầu tháng | 105.000 | `362468c4-51b4-488c-83f0-a854455db6b2` |
| 2026-11-05 | INCOME | Lương | Lương tháng 11 | 8.000.000 | `57084de6-cbb6-46e2-bd9a-1cee6d4246ef` |
| 2026-11-06 | EXPENSE | Ăn uống | Cơm trưa và cà phê | 120.000 | `abc4cbdd-97f8-40d9-b439-09443080e692` |
| 2026-11-08 | EXPENSE | Hóa đơn, tiện ích | Tiền điện phòng trọ | 205.000 | `36eecc13-5fee-4267-b958-a71eb4f76783` |
| 2026-11-09 | EXPENSE | Đi lại | Đi Grab đi làm | 92.000 | `5656dcfa-49c0-4e6b-8436-3e7c4ca91d5a` |
| 2026-11-09 | EXPENSE | Ăn uống | Đi chợ mua thực phẩm | 200.000 | `80e660b4-b105-4ac7-98db-05b4ce30418d` |
| 2026-11-11 | EXPENSE | Mua sắm | Mua bóng đèn và ổ cắm | 205.000 | `fe46b481-f8bb-42b2-8d0c-8c219f8092d6` |
| 2026-11-12 | EXPENSE | Ăn uống | Ăn trưa đi làm | 135.000 | `3724b8d0-a9b1-40e1-aa81-373294199941` |
| 2026-11-13 | EXPENSE | Y tế, sức khỏe | Mua thuốc dị ứng | 130.000 | `33b35492-a5ea-4bf1-9028-f55e283b9670` |
| 2026-11-14 | EXPENSE | Hóa đơn, tiện ích | Cước Internet tháng 11 | 250.000 | `5b07de6c-1d9d-45d0-9ace-ba68701097b3` |
| 2026-11-15 | EXPENSE | Đi lại | Đổ xăng giữa tháng | 118.000 | `b83aaeb1-57a3-4b65-bb79-b2f6ff02d38b` |
| 2026-11-16 | EXPENSE | Ăn uống | Siêu thị cuối tuần | 255.000 | `5bf745a9-1ce8-4eea-857d-b47fe408bcd3` |
| 2026-11-17 | EXPENSE | Giải trí | Xem phim cuối tuần | 165.000 | `5d4ba61e-44d9-4322-808a-9d3c951a75f8` |
| 2026-11-18 | EXPENSE | Hóa đơn, tiện ích | Tiền nước tháng 11 | 95.000 | `62f8f139-a5ec-46f5-83ad-ca3f51ada120` |
| 2026-11-19 | EXPENSE | Ăn uống | Ăn tối với đồng nghiệp | 180.000 | `0e8b7616-de6b-4b25-a0e3-6f3d28f8b5c1` |
| 2026-11-21 | EXPENSE | Đi lại | Đi Grab ghé siêu thị | 125.000 | `a23f5462-7655-431e-b7bf-7fad1851ff3a` |
| 2026-11-22 | EXPENSE | Ăn uống | Cơm trưa và nước uống | 105.000 | `fb2454ce-f899-4b91-ac85-e515efd000c4` |
| 2026-11-23 | EXPENSE | Y tế, sức khỏe | Mua băng cá nhân và thuốc | 90.000 | `b2c9957d-d573-4ee9-a13c-aef941f45098` |
| 2026-11-24 | EXPENSE | Mua sắm | Mua hộp đựng đồ | 215.000 | `db4bf963-b671-440c-9a00-6cf63bee710b` |
| 2026-11-26 | EXPENSE | Ăn uống | Mua thịt, rau và trái cây | 235.000 | `a4852a89-d010-4424-9ab5-357ab558158f` |
| 2026-11-27 | EXPENSE | Giải trí | Cà phê và đọc sách | 115.000 | `28714238-6204-48e1-a5f3-c581eee481f1` |
| 2026-11-28 | EXPENSE | Đi lại | Gửi xe cuối tuần | 70.000 | `69b43501-3e76-456d-adaf-f72be823706a` |
| 2026-11-29 | EXPENSE | Ăn uống | Ăn tối cuối tháng | 215.000 | `e1dcc325-bd1b-41e6-8486-5f1117f3f24d` |
| 2026-11-30 | EXPENSE | Chi phí khác | In tài liệu và chuyển phát | 120.000 | `9c3035d6-4544-4f2d-bb53-97bb4a8d6b8e` |

## Kiểm chứng và phạm vi

- Đã đọc lại sổ và báo cáo theo ví, đối chiếu toàn bộ 76 ID, giá trị, danh mục, mô tả và marker. Không phát hiện giao dịch trùng hoặc giao dịch của ví demo ngoài ba kỳ.
- Với sự đồng ý của chủ tài khoản, đã đổi ngày duy nhất của giao dịch Ăn sáng và cà phê 85.000 ₫ từ 04/09 sang 01/09. ID giữ nguyên. Đã đọc lại ngày sớm nhất và tổng thu chi tháng 9 sau khi đổi. Theo quy tắc độ phủ trong mã nguồn Advisor, ba kỳ đủ điều kiện đóng khi ngày dữ liệu đầu tiên là 01/09 và cả ba kỳ có giao dịch.
- Hệ thống đã nhận ba ngân sách kỳ quá khứ. Tên và ID thực tế được ghi ở trên. Có marker trên ví, giao dịch, mục tiêu, nợ, lần trả nợ và mẫu giao dịch định kỳ.
- Dữ liệu tài chính ban đầu trống ở các module được khảo sát. Không tạo danh mục, góp tiền mục tiêu hoặc đổi tùy chọn thông báo toàn tài khoản. Không gọi FinAI/Gemini để tạo hay kiểm chứng.
- Để đối chiếu khi dọn sau nghiệm thu, dùng marker theo từng loại dữ liệu và ID trong báo cáo, đặc biệt với ba ngân sách không có trường note. Lô demo vẫn được giữ trên Finora.

## Bổ sung giao dịch 01–20/12/2026

Phần này được tạo sau khi người dùng xác nhận bổ sung tháng 12. Các bảng phía trên mô tả lô tháng 09–11 tại thời điểm đối chiếu ban đầu. Tháng 12 đang mở, nên phần bổ sung dùng để kiểm thử chi tiêu tháng hiện tại.

Trước khi bổ sung, ví có 7.800.000 ₫ và chưa có giao dịch từ 01–20/12. Sau khi bổ sung, ví có **11.000.000 ₫**. API báo cáo và sổ giao dịch đều trả 8.000.000 ₫ thu, 4.800.000 ₫ chi, chênh lệch +3.200.000 ₫ và 19 giao dịch.

| Danh mục chi | Số tiền (VND) | Số khoản |
|---|---:|---:|
| Nhà ở | 2.500.000 | 1 |
| Ăn uống | 820.000 | 7 |
| Hóa đơn, tiện ích | 490.000 | 3 |
| Đi lại | 300.000 | 3 |
| Mua sắm | 210.000 | 1 |
| Gia đình & Con cái | 200.000 | 1 |
| Y tế, sức khỏe | 140.000 | 1 |
| Giáo dục | 140.000 | 1 |
| **Tổng chi** | **4.800.000** | **18** |

| Ngày | Loại | Danh mục | Mô tả | Số tiền (VND) | ID |
|---|---|---|---|---:|---|
| 2026-12-01 | EXPENSE | Nhà ở | Tiền phòng tháng 12 | 2.500.000 | `53d2aeb9-46c1-412b-8f1f-29b33dcac616` |
| 2026-12-02 | EXPENSE | Ăn uống | Bánh mì và cà phê mang đi | 85.000 | `21e3850a-7d92-47c2-9a57-cc7637990a4f` |
| 2026-12-04 | EXPENSE | Ăn uống | Cơm trưa cùng đồng nghiệp | 120.000 | `fe28a742-296b-48ae-bed5-9f0378f6c6b3` |
| 2026-12-04 | EXPENSE | Đi lại | Đổ xăng đầu tháng | 105.000 | `1822e873-5732-4cdd-8c95-2e2f74dcac08` |
| 2026-12-05 | INCOME | Lương | Lương tháng 12 | 8.000.000 | `5e5c40f6-5eb4-47c7-853b-c91097e38974` |
| 2026-12-06 | EXPENSE | Gia đình & Con cái | Mua trái cây mang về thăm nhà | 200.000 | `90316d9f-221c-4a9a-a365-5c9b550196b9` |
| 2026-12-07 | EXPENSE | Hóa đơn, tiện ích | Tiền điện phòng trọ tháng 12 | 155.000 | `0e31ddd9-0232-4d84-a0ac-8d80e218eb98` |
| 2026-12-07 | EXPENSE | Ăn uống | Mua trứng và rau ở chợ | 175.000 | `b7a2bd5b-064a-4fd5-bc33-6a86cce5ec8e` |
| 2026-12-08 | EXPENSE | Mua sắm | Mua pin và khăn lau nhà | 210.000 | `cd8235cd-d9e0-489d-a7e6-43624ba76c51` |
| 2026-12-09 | EXPENSE | Đi lại | Đi Grab lúc trời mưa | 72.000 | `33fb8689-e7f7-4805-b1e3-c5d017e92e16` |
| 2026-12-10 | EXPENSE | Ăn uống | Phở sáng và nước uống | 90.000 | `18f53229-974d-4dd6-b22c-dbd8dead7d28` |
| 2026-12-12 | EXPENSE | Hóa đơn, tiện ích | Tiền nước phòng trọ tháng 12 | 85.000 | `de880114-d270-4319-a3fe-efcaf6cf2512` |
| 2026-12-13 | EXPENSE | Ăn uống | Cơm tối cuối tuần | 130.000 | `c4f03f39-ced3-41ac-b725-6079458783fa` |
| 2026-12-14 | EXPENSE | Giáo dục | Mua sách học tiếng Anh | 140.000 | `0c9f6eca-c1c4-4924-a5bc-fabfd4f2df92` |
| 2026-12-16 | EXPENSE | Đi lại | Đổ xăng và gửi xe | 123.000 | `396e29be-9938-440e-b97c-6c3c65277e8c` |
| 2026-12-17 | EXPENSE | Ăn uống | Bún và cà phê trưa | 115.000 | `6c5de9e2-9817-4b02-9bb6-f2a95ef46dac` |
| 2026-12-18 | EXPENSE | Y tế, sức khỏe | Mua thuốc dị ứng và nước muối | 140.000 | `f8904676-cd5a-4c41-8895-6aa5095bfc95` |
| 2026-12-19 | EXPENSE | Hóa đơn, tiện ích | Thanh toán Internet tháng 12 | 250.000 | `094c87eb-45d3-467e-b1e9-7cbd8e7bcd52` |
| 2026-12-20 | EXPENSE | Ăn uống | Siêu thị mua đồ nấu bữa tối | 105.000 | `2d119d18-a133-45aa-8f43-b6296fb5d057` |

Đã đối soát đủ 95 ID giao dịch của hai lô. Không phát hiện giao dịch trùng, thay đổi ở 76 giao dịch ban đầu, hoặc giao dịch của ví từ 21–31/12. Mọi giao dịch bổ sung có note `DEMO_3M_2026`. Ngân sách tháng 12 được điền riêng sau khi người dùng xác nhận.

### Ngân sách tháng 12/2026

Người dùng xác nhận điền hạn mức vào ngân sách tháng 12 đang trống sau khi đối chiếu. Giữ ID ngân sách `876a9210-72fa-4dcf-882d-e8fc2b2c81c7`. Kỳ ngân sách từ 01–31/12, giao dịch demo chỉ từ 01–20/12.

| Danh mục | Hạn mức (VND) | Đã dùng (VND) | ID hạn mức |
|---|---:|---:|---|
| Nhà ở | 2.500.000 | 2.500.000 | `eba30672-8b4e-43a3-bb62-4a4974c491f5` |
| Ăn uống | 1.700.000 | 820.000 | `787b71f6-28cf-4fc5-8833-5b1ac71c9dfc` |
| Hóa đơn, tiện ích | 600.000 | 490.000 | `def13185-e599-4046-a46b-85f0fd1aa4c2` |
| Đi lại | 600.000 | 300.000 | `73e9504b-fbfb-4ee5-b0fe-9f9c6493086a` |
| Mua sắm | 500.000 | 210.000 | `480f8d4e-5867-4076-91b4-cc23418f192a` |
| Giải trí | 300.000 | 0 | `53a8a7f1-4485-418a-a32a-f5b60c961d65` |
| Y tế, sức khỏe | 200.000 | 140.000 | `8b154fb9-6600-4d6b-b98c-e0a705603b9d` |
| **Tổng** | **6.400.000** | **4.460.000** | |

Còn lại **1.940.000 ₫**. Ngân sách chỉ cộng các danh mục được phân bổ. Chi Gia đình & Con cái và Giáo dục nằm ngoài mẫu này, nên tổng chi sổ ví vẫn là 4.800.000 ₫ trên 19 giao dịch gồm cả khoản thu. Số dư ví giữ nguyên 11.000.000 ₫.
