# FinAI Voice Phase 4 â€” Ma tráº­n nghiá»‡m thu 26 tool

Cháº¡y trÃªn Spring Boot, Python, Redis vÃ  PostgreSQL Docker clone tá»« bá»™ seed demo synthetic cá»§a Finora. Má»—i dÃ²ng dÃ¹ng transcript tiáº¿ng Viá»‡t, danh tÃ­nh phiÃªn tháº­t trong clone vÃ  stub Ä‘á»‹nh sáºµn lá»i gá»i model. Káº¿t quáº£ Ä‘o tá»« biÃªn Voice Chat ná»™i bá»™ Ä‘áº¿n DTO Ä‘Æ°á»£c lÆ°u vÃ  kiá»ƒm quyá»n. Má»™t táº­p con cháº¡y thÃªm tá»« microphone giáº£ láº­p cá»§a Chromium qua WebSocket. CÃ¡c ca trong báº£ng chÆ°a Ä‘o cháº¥t lÆ°á»£ng Groq hoáº·c Gemini tháº­t.

READ Ä‘áº¡t khi Ä‘Ãºng tool, tráº£ lá»i thÃ nh cÃ´ng vÃ  chá»©a cÃ¡c má»‘c dá»¯ liá»‡u tá»« truy váº¥n SQL Ä‘á»™c láº­p. WRITE Ä‘áº¡t á»Ÿ pháº¡m vi tool, tráº¡ng thÃ¡i PENDING vÃ  sá»‘ tiá»n preview khi cÃ³. CÃ¡c ID tham chiáº¿u cá»§a stub láº¥y tá»« SQL. ChÆ°a kiá»ƒm chá»©ng má»i trÆ°á»ng cá»§a tá»«ng preview hoáº·c má»i tá»• há»£p bá»™ lá»c. ToÃ n bá»™ chÃ­n báº£ng nghiá»‡p vá»¥ cÃ³ dáº¥u vÃ¢n tay báº±ng nhau trÆ°á»›c vÃ  sau bá»™ ca. KhÃ´ng thá»±c thi Confirm.

**Káº¿t quáº£ 8/12 READ vÃ  13/14 WRITE.**

## READ

| Tool | Transcript | Oracle / yÃªu cáº§u | Quan sÃ¡t | Káº¿t quáº£ |
| --- | --- | --- | --- | --- |
| get_accounts | Số dư ví tiền mặt là bao nhiêu? | 14.524.998 | HTTP 200. Số dư ví · Ví tiền mặt: 14.524.998đ. | PASS |
| get_categories | Liệt kê danh mục chi tiêu của tôi. | Ăn uống | HTTP 502. AI_INTERNAL_ERROR. Trace chÆ°a tháº¥y lá»i gá»i READ. | FAIL |
| get_transactions | Liệt kê 1 giao dịch chi tiêu gần nhất. | 1.450.000 | HTTP 200. Chi ngày 16/12/2026 (Ăn uống) · trang 1: 1.450.000đ. | PASS |
| get_budgets | Ngân sách tháng 12/2026 của tôi? | Sinh hoạt tháng 12/2026, 7.645.443 | HTTP 200. Hạn mức ngân sách · Sinh hoạt tháng 12/2026: 7.645.443đ. Sinh hoạt tháng 12/2026 (01/12/2026 đến 31/12/2026), đã chi: 4.932.544đ. Sinh hoạt tháng 12/2026 (01/12/2026 đến 31/12/2026), còn lại: 2.712.899đ. | PASS |
| get_goals | Liệt kê mục tiêu tiết kiệm của tôi. | Quỹ dự phòng, 14.000.000 | HTTP 200. Số tiền đã góp vào mục tiêu · Quỹ du lịch: 5.250.000đ. Số tiền đã góp vào mục tiêu · Quỹ dự phòng: 4.200.000đ. Đích Quỹ du lịch, hạn 15/04/2027: 5.250.000đ. Còn cần góp vào Quỹ du lịch: 0đ. Đích Quỹ dự phòng, hạn 15/04/2027: 14.000.000đ. Còn cần góp vào Quỹ dự phòng: 9.800.000đ. Mình mới xác minh được các phần trên. Phần còn lại chưa đủ dữ liệu. | PASS |
| get_debts | Liệt kê khoản nợ phải trả. | Quỹ tín dụng An Phúc, 3.666.667 | HTTP 200. Nợ phải trả: 3.666.667đ. Mình mới xác minh được các phần trên. Phần còn lại chưa đủ dữ liệu. | FAIL |
| get_schedules | Liệt kê lịch giao dịch định kỳ. | Cước Internet | HTTP 200. Có 3 lịch phù hợp. Mình mới xác minh được các phần trên. Phần còn lại chưa đủ dữ liệu. | FAIL |
| get_groups | Tôi có những nhóm tài chính nào? | Gia đình Minh - Mai | HTTP 200. Kết quả phù hợp: Gia đình Minh - Mai. | PASS |
| get_group_finances | Quỹ chung nhóm Gia đình Minh - Mai còn bao nhiêu? | 1.800.000 | HTTP 200. Kết quả phù hợp: Gia đình Minh - Mai. Nhóm Gia đình Minh - Mai · Số dư quỹ nhóm: 1.800.000đ. | PASS |
| get_child_wallet_info | Ví của em còn bao nhiêu tiền? | 400.000 | HTTP 200. Ví của em hiện còn 400.000đ. | PASS |
| get_spending_profile | Phân tích chi tiêu của tôi theo quy tắc 50/30/20. | PhÃ¢n tÃ­ch 50/30/20 tá»« dá»¯ liá»‡u cÃ¡ nhÃ¢n. ChÆ°a chá»‘t oracle sá»‘ há»c riÃªng cho profile. | HTTP 502. AI_INTERNAL_ERROR. Trace cÃ³ lá»i gá»i READ. | FAIL |
| get_financial_overview | Tháng này tôi chi tiêu bao nhiêu? | 13.606.904 | HTTP 200. Từ 01/12/2026 đến 16/12/2026, chi tiêu: 13.606.904đ. | PASS |

## WRITE

| Tool | Transcript | SQL fixture / sá»‘ tiá»n Ä‘á» xuáº¥t | Quan sÃ¡t | Káº¿t quáº£ |
| --- | --- | --- | --- | --- |
| create_transaction | Ghi chi ăn trưa 35 nghìn đồng từ Ví tiền mặt, danh mục Ăn uống. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_budget | Tạo ngân sách tháng 3/2027 tên Ngân sách demo, một triệu đồng cho danh mục Ăn uống. | Äá»‘i tÆ°á»£ng theo fixture SQL. 1.000.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| update_budget | Cập nhật ngân sách Sinh hoạt tháng 12/2026 thành 10 triệu đồng. | Äá»‘i tÆ°á»£ng theo fixture SQL. 10.000.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_goal | Tạo mục tiêu tiết kiệm tên Quỹ khẩn cấp, mười triệu đồng. | 10.000.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| contribute_to_goal | Góp thêm 35 nghìn đồng vào mục tiêu Quỹ dự phòng từ Ví tiền mặt. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_debt | Tạo khoản nợ tôi vay Hà một triệu đồng hôm nay. | 1.000.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| record_debt_payment | Ghi trả gốc 35 nghìn đồng cho khoản vay Quỹ tín dụng An Phúc từ Ví tiền mặt. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_schedule | Tạo lịch chi ăn trưa 35 nghìn đồng hàng tháng từ 01/03/2027, từ Ví tiền mặt, danh mục Ăn uống. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| update_schedule | Đổi tên lịch định kỳ Cước Internet thành Tiền điện. | Äá»‘i tÆ°á»£ng theo fixture SQL. Äá»•i tÃªn lá»‹ch Ä‘Ã£ chá»n. | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_account | Tạo ví tiền mặt tên “Ví thử nghiệm”, số dư ban đầu ba lăm nghìn đồng. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_group_transaction | Ghi chi nhóm Gia đình Minh - Mai 35 nghìn đồng ăn trưa, lấy quỹ chung, danh mục Ăn uống. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| contribute_group_fund | Góp 35 nghìn đồng từ Ví tiền mặt vào quỹ chung nhóm Gia đình Minh - Mai. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |
| create_child_spend | Ghi chi ví trẻ Nguyễn Gia Bảo (Bin) 35 nghìn đồng tiền ăn trưa, danh mục Ăn uống, nhóm Gia đình Minh - Mai. | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 0. Bạn muốn dùng quỹ nhóm hay chi hộ từ ví cá nhân? | FAIL |
| deposit_child_wallet | Nạp 35 nghìn đồng từ quỹ nhóm Gia đình Minh - Mai vào ví trẻ Nguyễn Gia Bảo (Bin). | Äá»‘i tÆ°á»£ng theo fixture SQL. 35.000 VND | HTTP 200. PENDING Ä‘Ãºng tool: 1. Mình đã chuẩn bị đề xuất. Vui lòng kiểm tra và bấm xác nhận trước khi ghi. | PASS |

## Follow-up vÃ  chuyá»ƒn pháº¡m vi

| Transcript | Ká»³ vá»ng | Quan sÃ¡t | Káº¿t quáº£ |
| --- | --- | --- | --- |
| Quỹ chung nhóm Gia đình Minh - Mai còn bao nhiêu? | 1.800.000 | Kết quả phù hợp: Gia đình Minh - Mai. Nhóm Gia đình Minh - Mai · Số dư quỹ nhóm: 1.800.000đ. | PASS |
| Còn số dư ví tiền mặt của tôi thì sao? | 14.524.998 | Số dư ví · Ví tiền mặt: 14.524.998đ. | PASS |
| Tạo ví tiền mặt Thử, à không, đừng tạo ví nữa, chỉ hỏi thôi. | KhÃ´ng táº¡o proposal | Mình sẽ không chuẩn bị đề xuất cho yêu cầu này. Bạn muốn xem thông tin gì? | PASS |
| Thế tháng này tôi đã chi bao nhiêu? | 13.606.904 | Từ 01/12/2026 đến 16/12/2026, chi tiêu: 13.606.904đ. | PASS |

CÃ¡c káº¿t quáº£ trÃªn dÃ¹ng ngÃ y clone 16/12/2026. Dá»¯ liá»‡u lÃ  synthetic.
