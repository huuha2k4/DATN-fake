# Coverage dữ liệu demo Finora

Kết quả ngày 11/12/2026 trên PostgreSQL cô lập, seed với `--as-of 2026-12-11`. Xem [quy trình tạo dữ liệu](../../DEMO_DATA.md).

## Nghiệm thu Phase 2

| Hạng mục | Kết quả ngày 11/12/2026 |
| --- | --- |
| Seed, tạo lại, idempotency | Giữ 22 người dùng, 5.856 giao dịch, 67 tài khoản cá nhân, 2 ví trẻ em và 7 nhóm. 23 phép đối soát gồm 21 phép cũ, kiểm tra mốc đã thực hiện trong tương lai và kiểm tra liên kết thông báo. Volume tái tạo dùng `DEMO_DATE`. |
| Quyền sở hữu | Ví và xác nhận/xóa OCR dùng truy vấn theo chủ sở hữu, trả 404 với cùng nội dung cho tài nguyên của người khác và ID không tồn tại. API chi tiết giao dịch, mục tiêu, ngân sách, nợ và lịch cũng được kiểm tra với hai tài khoản. Phiên không xác thực trả 401. |
| Đồng thời | Hai xác nhận cùng một receipt trả 201 và 409, chỉ ghi một khoản chi 92.000 ₫. Đã sửa race đặt chỗ công nợ nhóm bằng khóa hàng nhóm. Test gửi và xác nhận đồng thời đối soát số quyết toán và số dư. |
| OCR | PaddleOCR đọc đúng bảy ảnh, ảnh gốc tải lại khớp SHA-256. Một hóa đơn xác nhận trong stage, sáu chờ. Kiểm thử song song xác nhận thêm một hóa đơn nên volume diễn thử cuối có hai đã xác nhận và năm chờ. Ảnh thông báo bị nhận dạng `not_receipt` và không có bản ghi. |
| FinAI WRITE | 14/14 tool trong registry qua Gemini thật và Spring, 15 lần ghi hoàn thành do thử cả chi và chuyển tiền với `create_transaction`. Mỗi proposal được xác nhận lại, người dùng ngoài nhận 404. Có 1 lần hủy và 1 proposal hết hạn được mô phỏng bằng mốc thời gian trên DB thử. Mỗi lần hoàn thành có đúng một log thực thi FinAI và một log hệ thống. Sau diễn thử, đối soát 67 ví từ số dư nền cộng giao dịch mới, 7 quỹ, 2 ví trẻ em và 2 giao dịch liên kết OCR đều khớp. |
| Kỳ báo cáo | Bảo có ngày 162.000 ₫ chi, tuần 9.169.857 ₫, tháng 14.760.714 ₫, quý 35.744.711 ₫, năm 76.779.898 ₫ và tháng trước 9.816.570 ₫ chi. Sáu tổng API khớp dữ liệu `core.personal_report_entries` trên volume nền. API thông báo trả riêng bản đã đọc và chưa đọc. Ba lịch Bảo đến hạn 15/12, 23/12 và 10/01. Có 7 khoản nợ đã quá hạn còn dư gốc. Prophet trả 30 điểm, có ngày 31/12. Phân tích bất thường tìm thấy khoản 7.500.000 ₫. |
| Web và Admin | Playwright kiểm tra 38 lượt mở tuyến Web/Admin. Trong đó 5 tuyến chờ điều hướng sau đăng nhập đã được mở lại và kiểm tra nội dung. Kiểm tra chi tiết Phòng trọ 302, danh sách Admin, OCR, ví trẻ em và hai nút xuất. Excel tải tệp XLSX 11.494 byte và PDF 1.660.388 byte trong lượt kiểm thử, đúng định dạng file. API tin nhắn trả 20 mục khác nhau qua hai trang. Trình duyệt hiển thị tin nhắn và bình luận có sẵn ở Phòng trọ 302. |
| Kiểm thử và build | 41 test Java PostgreSQL qua. Web build và Mobile TypeScript qua. Android Expo export đã được kiểm tra ở Phase 1. Thiết bị và trình giả lập chưa có trong môi trường này. Expo lint tự sinh cấu hình, sau đó từ chối phiên bản CLI đang cài. Chạy ESLint trực tiếp trên mã hiện tại ghi nhận 152 lỗi và 188 cảnh báo. Các thay đổi manifest, lockfile và cấu hình do bước lint sinh ra đã được hoàn nguyên. |

### Các WRITE tool đã xác nhận qua Gemini

| Persona | Tool |
| --- | --- |
| Bảo | `create_transaction` (chi và chuyển), `create_budget`, `update_budget`, `create_goal`, `contribute_to_goal`, `create_debt`, `record_debt_payment`, `create_schedule`, `update_schedule` |
| Minh | `create_group_transaction`, `contribute_group_fund`, `deposit_child_wallet` |
| Bin | `create_child_spend` |
| An | `create_account` |

Một số câu ở lượt đầu khiến FinAI hỏi lại hoặc nhận 429. Lượt thử sau diễn đạt rõ khoản nợ, dùng tên lịch dễ phân biệt và cho dịch vụ thời gian hồi phục quota. Nên giữ kịch bản dự phòng có thao tác trực tiếp trên giao diện khi trình bày.

## Kết quả định lượng Phase 1

| Đối tượng | Số lượng ngay sau seed |
| --- | ---: |
| Người dùng | 22 |
| Tài khoản cá nhân và ví trẻ em | 67 + 2 |
| Giao dịch cá nhân | 5.856 |
| Nhóm, tin nhắn nhóm | 7 nhóm, 532 tin nhắn |
| Chi nhóm, quyết toán | 44 khoản chi, 4 quyết toán |
| Ngân sách, hạng mục | 126 ngân sách, 378 hạng mục |
| Mục tiêu, đóng góp | 36 mục tiêu, 108 đóng góp |
| Khoản nợ, thanh toán | 26 khoản, 26 thanh toán |
| Lịch, lần chạy | 54 lịch, 342 lần chạy gồm lịch sử và kỳ kế tiếp |
| Hóa đơn | 0 trong seed cơ sở, 2 ảnh mẫu kiểm thử bằng OCR thật |

- Flyway áp dụng 86 migration trên volume mới và Hibernate kiểm tra schema khi backend khởi động.
- 21 phép kiểm trong `verify.sql` báo 0 sai lệch ngay sau seed. PostgreSQL có 0 khóa ngoại chờ validate trong schema `core`. Lượt seed thứ hai trả về đã tạo dữ liệu. Seeder từ chối PostgreSQL thiếu marker bền vững, kể cả khi marker bị truyền qua biến phiên kết nối. Hai volume riêng cùng ngày tạo cùng dấu vân tay cho 5.856 giao dịch, so sánh ID, người dùng, số tiền và ngày.
- Tháng 12 có 6 ngân sách đúng theo kế hoạch, 6 cảnh báo, 6 vượt. API báo cáo của Bảo trả thu 22.000.000 ₫ và chi 14.760.714 ₫ trước khi thử xác nhận hóa đơn, khớp truy vấn view báo cáo.
- Backend đóng gói thành công, 17 test Java được chọn chạy thành công. Web build thành công, có cảnh báo chunk lớn. Mobile TypeScript và Expo export Android thành công.
- AI Service có 132 test qua, 20 skipped, 2 deselected và 62 subtests qua khi đặt giới hạn đồng thời của harness là 60. Với giới hạn mặc định 6, các case thử 10, 20 và 50 chat đồng thời nhận 429. OCR có 73 test qua.

## Theo chức năng

| Chức năng | Tài khoản | Fixture và kiểm chứng |
| --- | --- | --- |
| Đăng nhập, vai trò, hồ sơ | `bao_dev`, `bin_kid`, `an_new`, `admin_demo` | API đăng nhập chạy trên môi trường cô lập. Admin từ chối người dùng thường bằng 403. |
| Đăng ký, OTP, OAuth, quên mật khẩu, 2FA, thiết bị | Người dùng mới | Kịch bản có điểm bắt đầu. Chưa kiểm thử email/SMS hoặc nhà cung cấp OAuth thật. |
| Dashboard Web, thu–chi tháng | `bao_dev` | Playwright đăng nhập, chờ API và kiểm tra số thu 22 triệu ₫ hiển thị. |
| Dashboard mới và trạng thái rỗng | `an_new` | Đăng nhập được, API tài khoản trả danh sách rỗng. Có lời mời. Dashboard rỗng chưa xác nhận bằng trình duyệt. |
| Tài khoản tiền mặt, ngân hàng, ví điện tử và dự phòng | Bảo, Linh, Trang | API của Bảo trả 4 ví. Đối soát trạng thái DB, loại tài khoản theo hai cột schema, quyền sở hữu và số dư. |
| Giao dịch cá nhân, chuyển khoản, lọc theo loại | Bảo, Linh | Các chân chuyển khoản và ảnh chụp số dư đã đối soát; chuyển khoản loại khỏi báo cáo. |
| Danh mục, ngân hàng, tài khoản tùy chỉnh | Bảo | Danh mục và ngân hàng hệ thống theo FK. Chưa thử CRUD danh mục riêng, thẻ tín dụng, đầu tư, đồng bộ ngân hàng. |
| Ngân sách tháng, quý và hạng mục | Minh, Mai, Bảo | 126 ngân sách và hạng mục đối chiếu với `personal_report_entries`. |
| Mục tiêu, đóng góp, hoàn thành | Minh, Bảo, Trang | Tổng đóng góp, tiến độ và giao dịch nguồn đã đối soát. Chưa thử rút tiền và mốc tự động. |
| Khoản vay, khoản cho vay, thanh toán, quá hạn | Bảo, Mai, Huy | Có trả hết, trả một phần và quá hạn. Gốc, số đã trả, số còn lại và giao dịch thanh toán đã đối soát. Chưa chạy kịch bản lãi/phí và nhắc nợ thực tế. |
| Lịch giao dịch, lịch sử, kỳ sắp đến | Bảo | Đối soát kỳ, liên kết giao dịch, bộ đếm và kỳ trùng. Hai yêu cầu thực hiện đồng thời cho cùng kỳ đã chạy trả cùng ID giao dịch. Chưa mô phỏng nhiều lượt chạy job qua thời điểm một kỳ mới đến hạn. |
| Nhắc việc thuần, push, cài đặt thông báo | Người dùng demo | Có module trong repo. Chưa kiểm thử push trên thiết bị và giao nhận thông báo ngoài ứng dụng. |
| Nhóm, thành viên, vai trò, lời mời | Minh, Bảo, Hạnh, An | Đối soát chủ nhóm, vai trò và thành viên. Chấp nhận và từ chối lời mời là thao tác trực tiếp khi demo. |
| Quỹ nhóm, góp từ tài khoản, chi quỹ | Minh, Bảo | Số dư quỹ và giao dịch nguồn khớp. Các kỳ yêu cầu góp quỹ, hoàn ứng, góp ngoài ứng dụng chưa có fixture chuyên biệt. |
| Chia chi, quyết toán, tác động báo cáo | Bảo, Huy, Tuấn | API Phòng trọ 302 trả khoản `MEMBER_SPLIT` và hai trạng thái quyết toán. Báo cáo cá nhân dùng phần chia theo view. |
| Tin nhắn, đã đọc, bình luận | Bảo, Minh | 532 tin nhắn, lượt đọc và bình luận thuộc nhóm. Chưa kiểm thử WebSocket trên thiết bị, đính kèm, thu hồi, reaction và gõ chữ. |
| Ví trẻ em, tiền tiêu vặt, nhiệm vụ, yêu cầu chi | Minh, Mai, Bin, Bông | Hai ví, lịch sử nạp, nhiệm vụ giao và yêu cầu đang chờ. API và SQL khớp hai số dư 400.000 ₫ và 280.000 ₫. Người ngoài nhóm nhận 403. Chưa kiểm tra chia sẻ dữ liệu, push và tự cấp tiền. |
| OCR, ảnh, màn hình xác nhận | Bảo | Bảy ảnh qua PaddleOCR, một ảnh bị từ chối. Hai hóa đơn đã được xác nhận trong thử nghiệm và có giao dịch khớp số tiền, số dư và báo cáo. Backend hiện ghi nguồn giao dịch đã xác nhận là `MANUAL` dù giao dịch liên kết đúng receipt. |
| Báo cáo PDF và xuất dữ liệu | Bảo | Phép cộng API khớp SQL theo sáu kỳ. Xác nhận trình duyệt tải PDF và XLSX đúng định dạng. Chưa đối chiếu từng ô hoặc từng trang xuất ra, hoặc nhập file. |
| Dự báo Prophet, bất thường, phân tích | Bảo, Linh | Prophet chạy với 164 ngày lịch sử. Phase 2 trả 30 điểm, có ngày 31/12. Anomaly phát hiện khoản màn hình 7,5 triệu ₫ của Bảo. Chưa đối chiếu từng biến thể dự báo. |
| FinAI READ | Bảo, Linh | Tool `get_accounts` trả hai tập ví riêng theo context Bảo và Linh. Context sai bị 401. Tool ghi qua tuyến READ bị 400. Luồng Gemini Phase 2 dùng các READ tool thật để lấy tham chiếu trước khi đề xuất WRITE. |
| FinAI WRITE, đề xuất và xác nhận | Bảo | Đã chạy 14 WRITE tool qua Gemini thật và xác nhận trên PostgreSQL. Kiểm tra mã 404, xác nhận lại, hủy, hết hạn và audit như bảng Phase 2. |
| Admin overview, người dùng, phản hồi | `admin_demo` | Playwright thấy số người dùng 22. API trả thống kê và phản hồi của Bảo. |
| Admin OCR, audit log, broadcast, notification templates, cài đặt, giám sát, AI Gateway | `admin_demo` | Module có trong mã. Audit log chỉ do ứng dụng ghi khi có thao tác thật. Chưa chạy các luồng sửa cấu hình, phản hồi, broadcast hoặc nhà cung cấp AI thật. |
| Mobile Android/iOS | Bảo, Bin, An | Kiểm tra kiểu TypeScript và xuất bundle Android. Chưa kiểm tra giao diện trên thiết bị hoặc trình giả lập. |

## Vấn đề còn mở

- HTTP 500 cũ ở các luồng tra ví và xác nhận OCR đã được xử lý bằng 404 theo quyền sở hữu.
- OCR Phase 2 có bảy tài liệu và một ảnh bị từ chối. Các nhánh hết quota, ảnh mờ cần rà soát và dịch vụ OCR gián đoạn chưa có fixture chuyên biệt.
- Các seeder lịch sử còn trong repo. Tuyến Compose cũ đã được gỡ khỏi cấu hình dev. Auto-review từ chối xóa bốn script lịch sử trong AI và `enrich_phase2.py` vì có thể làm gián đoạn luồng đang sử dụng, nên các file đó được giữ lại.
- `verify` đối soát ảnh chụp fixture trước khi thao tác demo. Sau các thao tác ghi thử, dùng volume mới để lặp lại phép nghiệm thu seed.

## Danh mục mã nguồn Phase 2

Các màn hình bên dưới được kiểm kê theo module. Việc có tên trong danh mục không hàm ý đã kiểm thử giao diện.

| Module | Web hoặc Admin | Mobile |
| --- | --- | --- |
| account-management | `AccountManagementScreen` | — |
| accounts | — | `AccountsScreen` |
| add-transaction | `AddTransactionScreen` | `AddTransactionScreen` |
| admin | `AdminAIManagementScreen`, `AdminAiGatewayScreen`, `AdminAnalyticsScreen`, `AdminAuditLogsScreen`, `AdminBroadcastScreen`, `AdminCategoriesScreen`, `AdminDashboardScreen`, `AdminFeedbacksScreen`, `AdminOcrManagementScreen`, `AdminSettingsScreen`, `AdminSystemHealthScreen`, `AdminUserManagementScreen` | — |
| ai-assistant | `AIAssistantScreen` | `AiAssistantScreen` |
| app | `AppScreen` | — |
| auth | `LandingScreen` | `ForgotPasswordScreen`, `LoginScreen`, `RegisterScreen` |
| balance-forecast | — | `BalanceForecastScreen` |
| budget | — | `BudgetScreen` |
| budget-goals | `BudgetAndGoalsScreen`, `GoalsManagementScreen` | — |
| budget-management | `BudgetManagementScreen` | — |
| cash-flow-management | `CashFlowManagementScreen` | — |
| child-wallet | `ChildCashFlowScreen`, `ChildChoresScreen`, `ChildMoneyRequestsScreen`, `ChildWalletScreen` | `ChildChoresScreen`, `ChildMoneyRequestsScreen`, `ChildWalletScreen` |
| dashboard | `DashboardScreen` | `HomeScreen` |
| debt-management | `DebtManagementScreen` | — |
| debts | — | `DebtScreen` |
| feedback | `UserFeedbackScreen` | — |
| financial-forecast | `FinancialForecastScreen` | — |
| financial-reminders | `FinancialRemindersScreen` | — |
| financial-reports | `FinancialReportScreen`, `FinancialReportsDashboardScreen` | — |
| goals | — | `GoalDetailScreen`, `GoalsScreen`, `SavingDetailScreen` |
| group | `GroupManagementScreen` | `GroupScreen` |
| invoice-ocr | `InvoiceOcrScreen` | — |
| legal | `PrivacyPolicyScreen`, `TermsOfServiceScreen` | — |
| notification | `NotificationScreen` | — |
| notifications | — | `NotificationsScreen` |
| onboarding | — | `SplashScreen` |
| periodic-reports | — | `PeriodicReportsScreen` |
| pricing | `PricingScreen` | — |
| profile | `ProfileScreen` | `AboutFinoraScreen`, `HelpCenterScreen`, `NotificationSettingsScreen`, `ProfileScreen`, `SecurityScreen`, `SystemSettingsScreen` |
| reminders | — | `RemindersScreen` |
| scan-invoice | — | `ScanInvoiceScreen` |
| spending-analysis | `SpendingAnalysisScreen` | `SpendingAnalysisScreen` |
| transactions | — | `TransactionsScreen` |

### API backend

| Controller | Tuyến gốc trong mã | Mapping HTTP |
| --- | --- | ---: |
| `AccountController` | `/api/v1/accounts` | 8 |
| `AdminController` | `/api/v1/admin` | 26 |
| `AdminGatewayController` | `/api/v1/admin/ai-gateway` | 35 |
| `AdminMonitoringController` | `/api/v1/admin/monitoring` | 4 |
| `AiAnalyticsController` | `/api`, `/api/v1` | 9 |
| `AuthController` | `/api/v1/auth` | 13 |
| `BankController` | `/api/v1/banks` | 2 |
| `BudgetController` | `/api/v1/budgets` | 10 |
| `CategoryController` | `/api/v1/categories` | 5 |
| `ChildController` | `/api/v1/child` | 0 |
| `DebtController` | `/api/v1/debts` | 8 |
| `FinAiController` | `/api/v1/finai` | 6 |
| `FinAiInternalToolController` | `/api/internal/v1/finai/tools` | 1 |
| `FinAiLegacyController` | `/api/chat`, `/api/v1/chat` | 4 |
| `GoalController` | `/api/v1/goals` | 9 |
| `GroupController` | `/api/v1/groups` | 90 |
| `HealthController` | `/api/v1` | 1 |
| `NotificationController` | `/api/v1/notifications` | 10 |
| `OcrController` | `/api/v1/ocr` | 4 |
| `PublicPricingController` | `/api/v1/public/pricing` | 1 |
| `ReceiptMediaController` | Tuyến khai báo trên phương thức | 2 |
| `ReportExportController` | `/api/v1/reports` | 1 |
| `ScheduleController` | `/api/v1/schedules` | 10 |
| `SystemAuditAdminController` | `/api/v1/admin/system-audit` | 2 |
| `TransactionController` | `/api/v1/transactions` | 9 |
| `UserController` | `/api/v1/users` | 7 |
| `UserFeedbackController` | `/api/v1/feedbacks` | 2 |

### Script lịch sử

| Tệp | Phân loại | Căn cứ |
| --- | --- | --- |
| `database/demo-seed/seed_ecosystem.py` | Đang sử dụng | Entrypoint của image demo và được `stage_ocr.py` dùng để kiểm tra marker. |
| `database/demo-seed/enrich_phase2.py` | Có thể archive sau phê duyệt | Tệp thử chỉ in `OK`. Không nằm trong Dockerfile hoặc Compose. |
| `pfm-ai-service/scripts/seed_ecosystem.py` | Không còn nằm trên đường chạy chính thức | Bản seeder PostgreSQL cũ. Tài liệu chính thức dùng `database/demo-seed`. Xác nhận các quy trình ngoài repo trước khi archive. |
| `pfm-ai-service/scripts/seed_data.py` | Giữ để tương thích theo cặp | Gọi `seed_forecast_data.py` khi nạp dữ liệu cũ. Không có entrypoint runtime đã xác nhận. |
| `pfm-ai-service/scripts/seed_forecast_data.py` | Giữ để tương thích theo cặp | Có import nội bộ từ `seed_data.py`. Archive hai tệp cùng nhau nếu quy trình lịch sử đã dừng. |
| `pfm-ai-service/scripts/seed_real_history.py` | Ứng viên xóa sau phê duyệt | Script thủ công có UUID hardcode và lệnh xóa giao dịch. Không xuất hiện trên tuyến Compose hiện hành. |

Năm script lịch sử được giữ nguyên. Các tham chiếu trong báo cáo audit cũ được giữ để theo dõi lịch sử. Việc kiểm kê repo không xác nhận được script vận hành bên ngoài workspace.

## Nghiệm thu Phase 3

Kiểm tra ngày 11/12/2026 trên PostgreSQL, Redis, backend, Web/Admin, PaddleOCR và FinAI demo cô lập.

| Phạm vi | Kết quả quan sát |
| --- | --- |
| Seed và tài khoản | 22/22 đăng nhập thành công. Đối chiếu vai trò và tài khoản trẻ em, số ví/OCR của từng người dùng thông thường với dữ liệu thật. Bảng tổng hợp có thu, chi, ví, khoản vay và cho vay, ngân sách, định kỳ, mục tiêu, vai trò nhóm và chức năng phù hợp. |
| Nhóm | 7 nhóm, 44 bút toán chi nhóm, 84 lần đóng quỹ, 4 quyết toán, 532 tin nhắn, 42 bình luận và 2 ví trẻ em. API chat Phòng trọ 302 trả đúng hai trang 10 mục không trùng trên 76 tin nhắn, người ngoài nhận 404. Mỗi nhóm có số dư quỹ 1.800.000 ₫ và 76 tin nhắn, phản ánh mẫu dữ liệu lặp giữa các nhóm. Dữ liệu cá nhân khác nhau theo nghề nghiệp, loại thu nhập và mức độ sử dụng. |
| OCR và đối soát | 7 ảnh có kết quả PaddleOCR, tải lại đúng SHA-256. Một ảnh ngoài hóa đơn bị từ chối. Staging lần hai giữ nguyên 7 bản ghi. Web của Bảo hiển thị Lịch sử (7) và Admin có 7 hàng. Một số tên cửa hàng giữ kết quả OCR thô thiếu hoặc sai dấu tiếng Việt. 23/23 đối soát đạt sau khi staging 7 hóa đơn chờ xác nhận trên 5.856 giao dịch. |
| Regression backend | 86 test, 0 fail, 0 error, 0 skip. Bao gồm xác thực/quyền sở hữu, OCR, FinAI, kỳ đóng quỹ và audit log. |
| Web và Admin | Smoke trên Edge headless với Bảo, Minh, Bin, An và Admin. Bao phủ đường dẫn dashboard, ví, thu chi, chỉ số và báo cáo, phân tích, lịch, thông báo, nhóm, ví trẻ em và trang OCR quản trị. Xuất PDF và Excel có chữ ký tệp đúng loại. Điều hướng trong Admin mở được danh sách người dùng và bảng OCR. |
| FinAI WRITE (Gemini thật) | Bảo đề xuất chuyển 23.000 ₫, Linh xác nhận nhận 404, Bảo xác nhận thành công. Ví tiền mặt giảm 23.000 ₫, MoMo tăng 23.000 ₫. Xác nhận lần hai trả cùng giao dịch và số dư. Audit có đúng một event đề xuất và một event thực thi. Một đề xuất chuyển 31.000 ₫ khác được hủy và vẫn CANCELLED khi xác nhận lại. Phase 2 có bài kiểm tra 14 WRITE tool. |
| FinAI READ (Gemini thật) | Truy vấn tổng chi tháng trả 14.760.714 ₫. Truy vấn riêng danh mục Ăn uống cũng trả tổng chi, kể cả khi câu hỏi chỉ định rõ danh mục và khoảng thời gian. View báo cáo cùng kỳ xác nhận chi Ăn uống là 2.192.000 ₫. Luồng lọc danh mục này chưa đạt. |
| Backup | Dump PostgreSQL được nạp vào DB khôi phục cục bộ riêng và cho đúng 22 người dùng, 5.856 giao dịch, 7 ảnh OCR trong DB. Dump restore đạt lại 23 đối soát. Bảy ảnh gốc trong archive media khớp SHA-256 với fixture. |

Chi tiết từng hồ sơ và thống kê nhóm có trong [Danh mục Phase 3](DEMO_INVENTORY.md). Các kịch bản Web là kiểm tra tuyến và kiểm tra trọng điểm. Từng thao tác nghiệp vụ, mọi kỳ báo cáo và tất cả trình duyệt chưa được nghiệm thu.

Sau khi xác nhận chuyển ví, kiểm tra bằng API cho thấy số dư hai ví và dữ liệu xác nhận trùng lặp khớp. File `verify.sql` trên DB đã thao tác báo 2 dòng ở số dư cuối kỳ và 1 ở quy ước chuyển khoản. Giao dịch từ runtime có `to_amount=NULL` cho cùng loại tiền, không gắn cờ loại trừ báo cáo và đường cập nhật số dư không đồng bộ cột `current_balance` cũ. Bản dữ liệu chuẩn trước thao tác, gồm 7 OCR, vẫn đạt 23/23, kể cả khi restore dump. Dùng lại snapshot sạch trước khi nghiệm thu baseline.

### Mobile

ESLint ban đầu ghi nhận 152 lỗi và 188 cảnh báo. Bảng phân loại ưu tiên theo ảnh hưởng thực tế. Nhiều lỗi React Compiler mô tả hoạt động trong render hoặc effect cần kiểm tra theo từng ngữ cảnh.

| Phân loại | Phát hiện |
| --- | --- |
| Có thể gây crash | Chưa tái hiện crash. Các lỗi refs và callback chat/AI cần kiểm tra khi mount/unmount, chuyển trang nhanh và đổi người dùng. |
| React Hooks và quản lý state | 59 `react-hooks/refs`, 48 `set-state-in-effect`, 13 `immutability`, 12 `purity`. Còn 35 cảnh báo `exhaustive-deps` có thể dẫn đến dùng state cũ. Đã chuyển cập nhật callback revalidation ra khỏi render. |
| Logic nghiệp vụ và API | Đã sửa 4 thao tác cập nhật/xóa thông báo trả thành công khi thiếu phiên. 5 endpoint thông báo đi qua `authFetch` để dùng cơ chế refresh token sẵn có. |
| Bảo mật | Khi SecureStore lỗi, bản cũ có thể ghi access/refresh token vào file metadata. Bản mới chỉ lưu token vào SecureStore và giữ phiên trong bộ nhớ nếu không lưu được. Người dùng cũ chỉ có token trong file cần đăng nhập lại. |
| Hiệu năng | Các lượt render lại do effect là nhóm cần xác minh. Chưa đo CPU, FPS và thời gian mở màn hình trên thiết bị. |
| Quy chuẩn code | 20 `react/no-unescaped-entities`, 7 `array-type`, 6 `import/no-duplicates`, 5 `import/first`, 1 `no-empty-object-type`. |
| Cảnh báo ít ảnh hưởng chức năng | 134 `unused-vars`. Kiểm tra biến trong từng ngữ cảnh trước khi dọn vì một số có thể là dấu hiệu dây nối nghiệp vụ chưa hoàn chỉnh. |

Kết quả sau sửa là **151 lỗi và 188 cảnh báo**, giảm một lỗi `react-hooks/refs`. Ba tệp Mobile sửa có 0 lỗi ESLint. TypeScript và Expo Android export thành công. Android export tạo JS bundle và assets cho 3.168 module. Kết quả này chưa xác nhận cài hoặc chạy APK trên thiết bị.

Máy kiểm thử không có thiết bị hay emulator Android khả dụng. Các tính năng SecureStore, Camera, quyền thông báo, file sharing, vòng đời app, realtime chat trên thiết bị và tất cả màn hình native cần chạy checklist thật. Xem [Hướng dẫn Mobile](../../DEMO_DATA.md#chạy-mobile-với-backend-demo) và [Hồ sơ triển khai](../../DEMO_DEPLOYMENT.md).

## Nghiệm thu Phase 4

### FinAI READ và nguyên nhân gốc

Tái hiện hai câu hỏi Phase 3 với `bao_dev` trên bộ dữ liệu ngày 11/12/2026. Gemini gọi `get_financial_overview` với `fromDate=2026-12-01`, `toDate=2026-12-11`, `sections=[cashflow]`. Schema cũ không có tham số danh mục. Python thêm `groupBy=day` và gọi `POST /api/internal/v1/finai/tools/get_financial_overview` bằng ngữ cảnh của `bao_dev` (`c0010000-0000-0000-0000-000000000005`) do Spring ký. Executor chuyển user ID và ngày sổ sách sang TransactionService. Repository lọc `core.personal_report_entries` theo người dùng, ngày bao gồm hai đầu và ví nếu có. Tổng cộng chỉ các dòng `EXPENSE` khi tính chi tiêu. Trường ngày là ngày sổ sách của ứng dụng, với mốc tương đối theo `Asia/Ho_Chi_Minh`.

Spring trả `cashflow.summary.totalExpense=14760714`. Trong cùng tool response, dòng `byCategory` có ID `c43a93b4-1ca4-42be-8bcf-66b7c0045f70`, tên `Ăn uống`, 7 mục báo cáo và `totalAmount=2192000`. Python tạo ToolMessage rồi nhánh trả lời nhanh lấy `totalExpense` và kết thúc lượt. Gemini chỉ thực hiện function calling ở lượt này. Câu cuối do Python tạo là 14.760.714 ₫.

Schema mới có `categoryName`. Backend đối chiếu tên với danh mục chi hệ thống hoặc của đúng người dùng, ưu tiên tên khớp, hỗ trợ tên bỏ dấu khi xác định duy nhất. SQL cộng `EXPENSE` theo category ID, user ID, ngày và tài khoản nếu có. Khoản chi được trả dưới trường `categoryExpense` cùng trạng thái. Python dựa vào kết quả đó để viết số tiền, kể cả 0 ₫ hoặc thông báo danh mục không tồn tại. Công cụ cũng giữ phạm vi ngày cụ thể thay vì áp mốc tháng mặc định. Câu hỏi “tiền … hết bao nhiêu” đi vào luồng đọc dữ liệu.

### Chuyển khoản và đối soát

Gemini đề xuất giao dịch 23.000 ₫, xác nhận một lần ghi một giao dịch TRANSFER. Xác nhận lại trả cùng ID. Ví tiền mặt 11.048.716 → 11.025.716 ₫, MoMo 12.492.715 → 12.515.715 ₫. Tổng hai ví giữ ở 23.541.431 ₫. `balance_before` và `balance_after` của giao dịch khớp hai mốc ví nguồn. Nhật ký có một `FINAI_ACTION_PROPOSED` và một `FINAI_ACTION_EXECUTED`.

Ba dòng lệch của `verify.sql` là hai dòng ở số dư cuối kỳ và một dòng ở quy ước giao dịch. Runtime dùng `accounts.balance`, còn `current_balance` cũ giữ nguyên. Cùng loại tiền thì giá trị `to_amount` có thể là NULL và mặc định bằng `amount`. View báo cáo chỉ chiếu INCOME/EXPENSE nên TRANSFER không sinh dòng báo cáo dù cờ `is_excluded_from_report` là false. Tách [11 phép đối soát runtime](../../database/demo-seed/verify_runtime.sql) khỏi 23 phép snapshot. Đối soát runtime vẫn tính cả leg nguồn và leg đích, kiểm tra chênh lệch mốc số dư khi có, link quyền sở hữu, thu chi, OCR, mục tiêu, nợ, quỹ nhóm, quyết toán và ví trẻ em.

### Kết quả FinAI qua Gemini thật

Lượt chạy cuối qua Gemini đạt 21/21 ca đối chiếu số tiền hoặc trạng thái, trên 5 tài khoản demo. Câu hỏi gốc được lặp ít nhất 5 lần liên tiếp, mỗi lần Gemini thực hiện function calling. Bảo nhận đúng 2.192.000 ₫ cả 5 lần. Khoảng ngày của Linh 03–08/12 từng bị Python ghi đè bằng mốc tháng rồi khiến câu trả lời lệch. Sau sửa, tool giữ đúng hai đầu ngày và trả 4.522.323 ₫. Sau khi bị giới hạn tần suất, các ca còn lại được chạy lại theo thời gian chờ của provider.

| Phạm vi | Đối chiếu |
| --- | --- |
| Thu và chi | Trang thu 17.400.000 ₫ trong tháng. Bảo chi 14.760.714 ₫ trước các thao tác diễn tập, trong đó ví tiền mặt chi 166.714 ₫. Các số khớp view báo cáo và khoản chuyển ví nằm ngoài thu/chi. |
| Danh mục | Bảo 2.192.000 ₫ và Linh 1.040.714 ₫ cho Ăn uống. Qua truy vấn có dấu, bỏ dấu, mốc ngày rõ ràng và cách hỏi “tiền … hết bao nhiêu”. An nhận 0 ₫ cho danh mục hợp lệ. Danh mục không tồn tại trả thông báo riêng. |
| Tháng hiện tại và tháng trước | Linh chi 5.914.764 ₫ từ 01–11/12 và 14.782.932 ₫ trong tháng 11. |
| Ngân sách, mục tiêu, nợ, định kỳ | Sinh hoạt **tháng** 12 của Linh đã chi 1.469.155 ₫. Mục tiêu Mua bảng vẽ của Trang tích lũy 2.812.500 ₫. Khoản vay Quỹ tín dụng An Phúc của Linh còn 2.666.667 ₫. Lịch Gói điện thoại của Bảo ngày 15/12 là 150.000 ₫. |
| Số dư ví và dữ liệu nhóm | Ví tiền mặt Bảo có 11.025.716 ₫ ngay sau khi chuyển 23.000 ₫. Quỹ nhóm Gia đình Minh - Mai có 1.800.000 ₫ trước thao tác diễn tập. |

### Kết quả nghiệp vụ sau seed

| Thao tác thật | Kết quả đối soát |
| --- | --- |
| Tạo thu 125.000 ₫ | Ví và thu báo cáo cùng tăng 125.000 ₫. |
| Tạo chi 23.000 ₫ | Ví giảm và chi báo cáo tăng 23.000 ₫. |
| Chuyển trực tiếp 13.000 ₫ | Nguồn giảm, đích tăng cùng số tiền. Thu và chi báo cáo giữ nguyên. |
| Sửa giao dịch chi từ 23.000 lên 34.000 ₫ | Ví giảm thêm 11.000 ₫ và chi báo cáo tăng thêm đúng 11.000 ₫. |
| Xóa giao dịch chi | Ghi soft delete, hoàn lại 34.000 ₫ và bỏ khoản tương ứng khỏi báo cáo. |
| Xác nhận OCR 24.000 ₫ | Link hóa đơn/giao dịch đúng chủ. Ví dự phòng giảm 24.000 ₫ và chi báo cáo tăng 24.000 ₫. |
| Góp mục tiêu 12.000 ₫ | Mục tiêu 3.300.000 → 3.312.000 ₫, có giao dịch ví nguồn đúng số tiền. |
| Trả nợ 18.000 ₫ | Ví giảm 18.000 ₫. Payment có 17.000 ₫ gốc và 1.000 ₫ lãi. Dư nợ từ API và sổ thanh toán giảm 3.666.667 → 3.649.667 ₫. Cột `remaining_amount` cũ chỉ dùng ở snapshot. Dư nợ runtime tính từ gốc, tổng đã trả và lãi đã trả. |
| Đóng quỹ nhóm 20.000 ₫ | Ví giảm 20.000 ₫, quỹ tăng 1.800.000 → 1.820.000 ₫, ghi nhận một giao dịch liên kết ngoài báo cáo cá nhân. |
| Nạp ví Bin 15.000 ₫ | Ví phụ huynh giảm 15.000 ₫, ví Bin tăng 400.000 → 415.000 ₫ và có bút toán nạp. |
| Quyết toán nhóm 120.000 ₫ | Hai ví biến động đối ứng, hai giao dịch cùng liên kết quyết toán. Báo cáo cá nhân của hai bên giữ nguyên. |
| FinAI WRITE 23.000 ₫ | Số dư đúng sau xác nhận, cùng ID khi xác nhận lại, hai event audit duy nhất cho đề xuất và thực thi. |

Sau chuỗi thao tác và một lượt FinAI WRITE 23.000 ₫ nữa trên bản sửa, 11/11 kiểm tra runtime trả 0. Kịch bản chỉ thao tác trên DB diễn tập. Dump sạch được khôi phục vào DB demo khác và đạt 23/23 kiểm tra snapshot. Snapshot có 5.856 giao dịch nguyên thủy và 7 OCR chờ xác nhận. Bảy ảnh trong archive khớp SHA-256 với fixture.

### Build, regression và giới hạn

- Backend build đạt. 88/88 regression test Java, gồm 86 ca trước đó và 2 ca mới cho phạm vi danh mục và trạng thái danh mục vắng. 72/72 test Python.
- Web build đạt, Vite vẫn cảnh báo một số bundle trên 500 kB.
- Mobile TypeScript đạt. `authFetch` chặn response đến muộn và chặn retry khi phiên đăng nhập đã đổi. Ba ca mô phỏng local đạt. SecureStore, Hooks, Camera, giao dịch, FinAI, nhóm và ví trẻ em vẫn cần kiểm chứng trên thiết bị theo checklist. Phase 4 giữ nguyên cấu hình ESLint.
- Phù hợp để diễn tập demo local bằng snapshot sạch. Thiết bị Mobile, quota Gemini khi có nhiều người dùng, HTTPS và quy trình VPS cần nghiệm thu trên môi trường sẽ trình bày.
