# FinAI Phase 4 và 4.1: Tích hợp cuối, khắc phục cuối và Feature Freeze

Ngày: 19/12/2026. Người đọc: PO nghiệm thu FinAI.

Mục nghiệm thu PO dưới đây ghi nhận sáu lượt thực tế ngày 19/12/2026 và đợt khắc phục sau đó. Phần A và B lưu lịch sử Phase 4.1 và Phase 4.

Runtime 1116 sau đợt chuẩn hóa đóng gói và lệnh rollback hiện hành được ghi trong mục bàn giao Compose của [báo cáo vận hành](./FINORA_SAFE_CLEANUP_REPORT.md#bàn-giao-compose-chuẩn--19122026). Các image bên dưới được giữ làm snapshot nghiệm thu.

## Khắc phục sau nghiệm thu tay của PO

PO chấm **1 PASS có điều kiện, 3 PARTIAL và 2 FAIL** trên baseline Phase 4.1. Sáu lượt được đối chiếu từ câu hỏi, lời đáp đã lưu và entitlement của cùng một hội thoại. `FINAI_P0_TRACE` chưa bật lúc PO thử. Không có bản ghi đầy đủ các READ, chỉ số đã gửi, draft Gemini hay mã verifier từng lượt để khôi phục. Mã lỗi ở bảng dưới lấy từ replay khi có chỉ định. Replay dựng fixture tổng hợp từ SQL chỉ đọc và dùng draft lỗi có chủ đích để tái hiện nhánh, không giả định đó là draft gốc.

### Sáu lượt và căn cứ

| Ca | Trước khi sửa | Căn cứ và nguyên nhân | Sau khi sửa trong replay |
|---|---|---|---|
| 1 · Tổng quan | Fallback chỉ hiển thị các món thu chi, nợ và mục tiêu | VIEW cá nhân cho thu 9.000.000 đ và chi 1.656.564 đ đến 19/12. Cùng số ngày tháng trước là 9.790.002 đ và 1.313.667 đ. Khi các draft không qua verifier, fallback cũ chỉ xuất fact. Live clone còn phát hiện lời khẳng định rất an toàn và thời gian cầm cự dài với hai tháng lịch sử. | Chênh lệch tháng đang mở 7.343.436 đ, tương đương 81,6% số thu đã ghi. Cùng kỳ thu giảm 790.002 đ và chi tăng 342.897 đ. Thanh khoản 21.372.727 đ. Đã góp 9.312.689 đ trên đích 35.734.567 đ, khoảng 26,1%. Tách chênh lệch trên sổ khỏi khoản tiết kiệm thực tế và nêu việc ưu tiên. |
| 2 · Cuối tháng | Dự báo 21.372.727 đ và nhắc thiếu lịch sử nhiều lần | Chỉ có hai tháng có số liệu VND đã khép. Mô hình cần ba tháng cho nền thu chi. Hai lịch hoạt động có kỳ kế tiếp ngày 05/01/2027 (+9.000.000 đ) và 10/01/2027 (−1.000.000 đ). Không có kỳ nợ còn hiệu lực hay lượt thu chi theo lịch từ ngày 19 đến 31/12. | Giữ 21.372.727 đ. Nêu một lần rằng dự báo chỉ phản ánh khoản đã ghi lịch hoặc đến hạn, chưa ước tính được các khoản thường lệ và phát sinh mới. |
| 3 · Mua 15 triệu | Có số tiền còn lại, thiếu phân biệt thanh toán với mua an toàn | Thanh khoản từ hai tài khoản ngân hàng 8.517.291 đ và một tài khoản tiền mặt 12.855.436 đ. Nghĩa vụ đã biết 30 ngày là 1.000.000 đ. Dữ liệu tiết kiệm và chi tiêu chưa đủ để dự báo chắc chắn tác động đến dự phòng và mục tiêu. | Có tiền trả giá mua. Khoản mua chiếm 70,2% thanh khoản. Còn 6.372.727 đ sau mua và 5.372.727 đ sau khi giữ khoản đã biết trong 30 ngày, trước các chi phí sinh hoạt khác. |
| 4 · Mất thu nhập | 1.187.502 đ chi thiết yếu trong ba tháng, còn 20.185.225 đ hoặc 19.492.225 đ và trụ 54 hoặc 34,1 tháng | Simulator lấy mức đại diện từ hai tháng. Hai runway hiển thị là tính từ ngày chốt, không phải thời gian còn lại sau ba tháng. Core và verifier cũ cho phép phát hành runway từ mẫu quá ngắn. | Ba khoản chi định kỳ nằm trong kỳ mô phỏng, tổng 3.000.000 đ. Chưa đủ lịch sử để ước tính số dư cuối kỳ hoặc thời gian cầm cự. Replay chặn câu khẳng định 54 tháng bằng `unsupported_runway`. |
| 5 · Ngân sách | Lặp tổng hạn mức 5.250.000 đ cho tháng sau | Lịch sử dưới ba tháng chưa tạo được nền theo danh mục. Hạn mức và số đã chi có nguồn và ý nghĩa khác nhau. Trong replay verifier cũ còn xếp số đã chi trong bảng phương án vào số giả định. | Ăn uống đã chi 343.000 đ trên hạn mức 375.000 đ đến ngày 19/12, dùng 91,5%, có nguy cơ vượt nếu giữ nhịp. Nêu hạn mức tham khảo kèm lý do cho từng mục. Nguồn điều chuyển loại khoản cố định, nghĩa vụ bắt buộc và chi sức khỏe. Không có thao tác tạo ngân sách. |
| 6 · Cải thiện tài chính | Fallback liệt kê nhóm ngoài trọng tâm | Intent kế hoạch mở rộng thành dự báo và nghĩa vụ, kéo theo READ nhóm ngầm. Khi draft bị loại, fallback cũ lấy toàn bộ memo, kể cả READ phụ. Không xác định được mã verifier gốc. | Dùng snapshot cá nhân và ưu tiên các hành động theo căn cứ còn kiểm chứng được. Giữ tiền cho khoản sắp đến hạn, rà hạn mức chi linh hoạt, tách tiền dự phòng và xem thứ tự đóng góp mục tiêu khi có dữ liệu. Kế hoạch chung không READ nhóm ngầm. Các câu hỏi thực sự về dự báo hoặc nghĩa vụ vẫn giữ hành vi có thẩm quyền. |

### Đối chiếu SQL và mô phỏng

- Kiểm tra trong `BEGIN READ ONLY` và kết thúc bằng `ROLLBACK`. Dùng `core.personal_report_entries` với các join giao dịch, phần chia nhóm và phân loại `kind`/VND theo `FinancialAnalysisDataService`. Khoảng 06–09/2026 thiếu bản ghi VND trong cửa sổ. Tháng 10 và 11 có dữ liệu đã khép. Tháng 12 đang mở và đã chi 1.656.564 đ từ ngày 01 đến 19/12.
- Chi tiêu dùng cho trung vị tháng 10 và 11 lần lượt là 180.000 đ và 1.073.667 đ. Phần thiết yếu là 50.000 đ và 741.667 đ, trong đó tháng 11 có 116.667 đ phần chia đã ghi nhận. Core tách 123.456 đ và 2.000.000 đ trả nợ, cùng 461.900 đ và 230.000 đ ghi danh mục tiết kiệm/đầu tư không liên kết mục tiêu, khỏi chi tiêu sinh hoạt. Điều đó giải thích trung vị 395.834 đ thiết yếu và 626.834 đ chi thông thường mà Simulator cũ đã dùng. Hai số dư cũ tái tạo được bằng cách lấy 21.372.727 đ trừ ba lần mỗi trung vị làm tròn. Độ đại diện của hai tháng không đủ để dùng phép chia này làm kết luận. Chi gần đây không bị gán thành số 0 hay tự động gắn cờ bất thường để hạ kết quả.
- `Schedule` có thu ngày 05 và chi ngày 10 hàng tháng. Ba kỳ chi rơi vào 10/01, 10/02 và 10/03 trong mô phỏng 3 tháng theo cách tính ngày hiện hành của Simulator. Các khoản nợ đều ở trạng thái đã thanh toán. Khoản chi 30 ngày là lịch chi, không phải dư nợ. Phần chia nhóm đã ghi nhận trong lịch sử cá nhân vẫn có trong phép tính.
- Chi theo mục ngân sách dùng cùng điều kiện `TransactionRepository.sumSpentByUserIdAndCategoryAndDateRange` với `BudgetService`. Nhà ở 1.000.000/2.250.000 đ, Ăn uống 343.000/375.000 đ, Mua sắm 263.564/2.250.000 đ, Đi lại 50.000/150.000 đ, Giải trí 0/150.000 đ và Sức khỏe 0/75.000 đ. Số đã chi cộng lại là 1.656.564 đ. Cột chi lưu sẵn trên hàng ngân sách không phải kết quả của phép tính này.

### Thay đổi source và kiểm chứng

- `action_agent.py`, `finai_advice.py`, `finai_advisor.py` và `finai_conversation.py` chọn dữ kiện đúng phạm vi, kiểm tra ý nghĩa và độ chắc chắn của câu trả lời, bổ sung nhận định khi draft bị loại. Các bước kiểm receipt, quyền READ/WRITE, xác nhận đề xuất và publication vẫn đi qua cơ chế hiện có. Chat và Voice dùng cùng luồng.
- `finai_analysis/foundation.py`, `forecast.py`, `health.py`, `scenario.py` và `budget.py` thống nhất ngưỡng lịch sử dùng cho dự báo và thời gian cầm cự, giữ riêng các khoản chi đã biết, phân loại mức chi thực tế, hạn mức và đề xuất. Thuật toán dự báo cuối tháng giữ nguyên. Thêm hồi quy trong `test_finai_advisor_integration.py`.
- Gateway trên 1116 ghi nhận theo thời điểm 2, 1, 2, 1, 1 và 2 HTTP attempt cho sáu lượt, toàn bộ HTTP 200. Tổng thời gian phía provider theo ca lần lượt 4.611, 980, 2.236, 1.494, 1.386 và 3.316 ms. Đây là tổng thời gian provider, không phải độ trễ người dùng. Các attempt khớp thời điểm nhưng trace không có dữ liệu để gắn từng attempt với draft hay repair gốc một cách chắc chắn.
- Replay dùng container từ image Phase 4.1 với dữ liệu tổng hợp SQL dựng lại ở biên READ và draft giả lập, không có mạng. Sáu lượt đều có 0 WRITE, 0 proposal và 0 HTTP Gemini. Không dùng kết quả này thay cho live hay cho smoke trên 1116.

### Cổng nghiệm thu và đồng bộ

**Đã đồng bộ FinAI lên localhost:1116. Chờ PO thử lại bằng tài khoản thật để quyết định Feature Freeze.**

- **Regression cuối** đạt 955 pass, 22 skip theo cấu hình test. Đã chạy với cùng Python và thư viện của image Phase 4.1, fixture bảo mật và adapter OCR gắn chỉ đọc. Hai lần thiết lập runner trước đó thiếu mount fixture hoặc adapter OCR. Lần chạy cuối đã gồm cả các test này. Replay cả sáu ca trên đúng image bàn giao đạt, không phát sinh WRITE, proposal hoặc Gemini.
- **Gemini trên clone** sử dụng **38/48 HTTP attempt** cho 25 lượt trên 8 ca và các lượt kiểm lại PO đã duyệt. Có 37 HTTP 200 và một HTTP 503 đã retry thành công. P50/P95 mỗi attempt là 1,38/2,15 giây. P50/P95 mỗi lượt của harness là 2,42/4,36 giây. Toàn bộ lượt có 0 WRITE và 0 proposal. Fixture chỉ dùng số liệu giả lập và receipt kiểm thử, đo luồng FinAI ở biên READ. Thời gian này không bao gồm truyền tải Spring, Web hay Voice audio.
- **Lỗi phát hiện khi live** gồm runway khoảng 49,6 tháng trong tổng quan/kế hoạch với hai tháng chi tiêu, gợi ý điều chuyển khỏi khoản bắt buộc hoặc sức khỏe và dự báo tự phát trong kế hoạch chung. Sau sửa, chỉ số runway không còn giá trị khi thiếu lịch sử đại diện. Verifier chặn đề xuất điều chuyển khỏi khoản được bảo vệ, gồm trường hợp Gemini tự thêm nguồn. Kế hoạch ngắn lịch sử chỉ chọn dự báo nếu câu hỏi có ý định dự báo. Các ca kiểm lại giữ số còn lại, nêu căn cứ ngân sách và đưa ra 3–5 việc ưu tiên. Gemini vẫn có thể dùng nhận định định tính như “rất ổn định” khi nói về trạng thái hiện tại có số dư và khoản đến hạn cụ thể. PO cần kiểm lại cách diễn đạt trên dữ liệu thật.

| Ca live kiểm lại | HTTP attempt ở lần kiểm cuối của từng ca | Độ trễ harness | Kết quả |
|---|---|---|---|
| Tổng quan | 25 | 3,11 giây | Chênh lệch, tỷ lệ 78,7%, so sánh chi cùng kỳ, thanh khoản, tiến độ và hành động ưu tiên. Có nêu mẫu ngắn, không đưa runway. |
| Mua hàng | 34–35 | 3,31 giây | Giả định 14 triệu, còn 8,5 triệu sau mua và 7,3 triệu sau nghĩa vụ. Tỷ trọng 62,2% và giới hạn dự phòng. |
| Mất thu nhập | 17 | 1,59 giây | Chỉ nêu 3,6 triệu nghĩa vụ trong ba tháng cùng giới hạn về chi phí sinh hoạt. |
| Ngân sách | 29 | 1,32 giây | Hạn mức tham khảo theo mục, chi Ăn uống 380.000/420.000 đ, tỷ lệ 90,5% và nguy cơ vượt. |
| Cải thiện | 36 | 2,20 giây | Ba hành động gắn với nghĩa vụ sắp đến hạn, mục tiêu và chi linh hoạt. Không đọc nhóm hoặc chèn số dư dự báo vào kế hoạch chung. |
| Mua hàng qua Voice | 37–38 | 2,55 giây | Chuẩn hóa “mười hai triệu”, giữ phần trả lời đã kiểm chứng sau khi loại nhận định quá chắc. |
| Mất thu nhập qua Voice | 22–23 | 2,42 giây | Chuẩn hóa “hai tháng”, nêu 2,4 triệu khoản theo lịch, không suy ra runway. |
| Hạn mức một danh mục | 33 | 1,24 giây | 420.000 đ tạm thời, phân biệt đã chi 380.000 đ và mức 620.000 đ dự kiến; không dùng chi sức khỏe làm nguồn điều chuyển. |

### Snapshot, smoke và rollback

- FinAI `94fc5f51d10d` được đóng gói từ `4eec805da537`, chỉ chép chín file runtime đã sửa. SHA-256 của từng file trong image khớp source. Đã đồng bộ riêng container FinAI, không có mount source. Backend vẫn là `8b42f062b819`, JAR SHA-256 `9d4a026b8f1e689f2917ca87f913a25ba7653aae07418b6d621baa59206aa98d`. Web vẫn là `4c5bb92cb6ab`.
- Script xác nhận cùng volume PostgreSQL, cùng hash schema và Flyway trước/sau khi đổi image. Backup [finance_app-before-po-remediation-QwXKgjzL.dump](../backups/finance_app-before-po-remediation-QwXKgjzL.dump) có SHA-256 `9823d24209383f96b9a5f3fb26cfa8d05b7342e42cdb9b213e6fa538490fe527`. Đã đọc kiểm tra dump bằng `pg_restore --file=/dev/null`. Không nạp lại backup.
- Smoke qua nginx trả 200 cho trang chính và các bundle Web kiểm thử. Backend Actuator trả 200/UP, FinAI OpenAPI trả 200 và có route Agent Chat. Daily Briefing trả 401 với yêu cầu chưa đăng nhập, và route nội bộ bị ingress chặn với 404. Trạng thái trong tài khoản thật để PO kiểm thử. Smoke này dùng 0 HTTP Gemini.
- Lệnh chuẩn là `bash acceptance-finai/live-p4/sync-1116.sh start`. Rollback dùng `bash acceptance-finai/live-p4/sync-1116.sh rollback`, chọn đúng FinAI Phase 4.1 `4eec805da537` với cùng Backend, Web và database. Không dùng Compose gốc riêng lẻ. Clone dùng cho kiểm thử đã được dọn theo tên lần chạy. Giữ snapshot, backup và các môi trường có sẵn. Cleanup Phase 3 chờ Feature Freeze.

# Phần A. Phase 4.1: Final Remediation & Feature Freeze

## A0. Kết luận

**Khuyến nghị: CONDITIONAL PASS cho Feature Freeze. Điều kiện là PO chạy thử tay trên localhost:1116 (mục A8).**

- **Gemini live:** 14/16 ca đạt. Hai ca chưa đạt:
  - **R10-V:** lỗi định tuyến dự báo, đã sửa. Kiểm chứng bằng replay trên dữ liệu thật của clone, chưa kiểm chứng lại live vì đã hết ngân sách.
  - **FX-READ:** là giới hạn dữ liệu, không sửa an toàn được trong phạm vi Phase 4.1 (mục A5).
- **Cổng chất lượng:** mọi cổng offline và clone chạy lại trên mã cuối đều giống từng case với Phase 4. Không có WRITE sai, không có đề xuất trùng, không có lượt đi tắt qua bước xác nhận.
- **Đồng bộ:** đã đồng bộ backend và FinAI lên localhost:1116, có backup và kiểm tra restore trước. Smoke kỹ thuật đạt. Database, migration và Web không đổi. Rollback đã sẵn sàng.
- **Ngân sách:** dùng 30/30 lượt HTTP mới trên clone. 6 lượt dự phòng cho 1116 **chưa dùng**, vì một lượt FinAI trên 1116 cần phiên đăng nhập thật của người dùng; tôi không giả mạo token.
- **Việc tiếp theo:** dừng phát triển tính năng và chờ PO nghiệm thu Feature Freeze.

## A1. Nguyên nhân gốc và cách sửa

Sửa theo nguyên nhân gốc, dùng lại Core, Simulator, Advisor, Verifier và Publication. Không thêm tool, dependency, schema hay migration. Không gắn cứng theo mã ca, câu hỏi, người dùng hay số tiền.

**Nhóm A — R28: nhầm ý nghĩa số liệu**
- Mỗi số của Simulator được gắn loại ngữ nghĩa trong metadata (`_semantics`):
  - số dư hiện tại, số dư sau kịch bản;
  - tổng chi cần cho cả giai đoạn, chi mỗi tháng;
  - số tháng trụ được tính từ hiện tại, số tháng trụ sau kịch bản.
- Tên khoá tiếng Việt gửi cho Gemini nói rõ nghĩa của từng số, ví dụ "số dư còn lại cuối giai đoạn nếu chỉ chi thiết yếu".
- Verifier đọc ngữ cảnh quanh mỗi số (`_meaning_issue`, `_runway_issue`). Khi hai chỉ số khác nghĩa trùng giá trị, câu dùng sai nghĩa vẫn bị bắt.

**Nhóm B — R08, R10: cơ sở tính và độ bất định**
- Mỗi kịch bản dùng một cơ sở tính duy nhất. Kịch bản giảm chi theo danh mục bỏ cơ sở thứ hai (`category_reduction`).
- `_horizon_inconsistent` kiểm: mức đổi mỗi tháng × số tháng phải bằng tổng của giai đoạn.
- Mọi câu trả lời dự báo phải nêu "dự báo, không phải bảo đảm" (`FORECAST_LIMIT`). Mọi cam kết chắc chắn bị chặn (`forecast_certainty`).
- Câu đã tự nêu độ bất định thì không gắn thêm ghi chú lần nữa.

**Nhóm C — R25, R14, R04, R06, R22, R36: câu trả lời chính**
- **Câu hỏi mua sắm chưa đủ căn cứ:** trả lời có điều kiện bằng chính kết quả của Simulator, kèm lý do chưa kết luận chắc chắn.
- **Phủ định:** sửa lỗi bắt nhầm câu phủ định, ví dụ "chưa đủ căn cứ để kết luận chắc chắn".
- **Fallback:** khi không câu nào của Gemini kiểm chứng được, câu trả lời chính lấy từ Simulator, hoặc từ chỉ số dự báo đúng mốc được hỏi.
- **Prompt:**
  - ngân sách kỳ sau có số tiền cụ thể cho từng danh mục, chỉ là đề xuất;
  - so sánh phải nêu cơ sở;
  - câu hỏi nhiều tháng trả lời từng tháng;
  - lập kế hoạch có thứ tự ưu tiên đánh số;
  - mua sắm hoặc mục tiêu mới nêu cả hai cách: tích luỹ từ đầu, và dùng tiền hiện có.
- **Dữ liệu cho Gemini:** mức chi của từng tháng đã khép (`recent`) và phương án ngân sách kỳ sau (`phuongAnKySau`).

**Nhóm D — V08, R35, R02/R33: định tuyến, rò rỉ, voice**
- **V08:** "bao lâu đạt mục tiêu" kèm số tiền của người dùng được đưa vào phân tích cá nhân. Câu hỏi kiến thức chung (lãi kép) vẫn ở nhánh Knowledge. Không thiết kế lại router; toàn bộ hồi quy router giữ nguyên.
- **R35:** `public_text_safe` chặn tên nội bộ dạng `snake_case` (tool, enum).
- **Voice:** prompt yêu cầu không lặp cảnh báo. Không đổi STT/TTS, WebSocket hay UI.

**Sửa thêm sau lượt live (đều có test hồi quy)**
- **R10-V:** "Cuối tháng này tôi còn bao nhiêu tiền?" bị coi là câu hỏi số dư hiện tại. Nguyên nhân là mẫu nhận diện dự báo chỉ cho phép một từ chen giữa "cuối tháng" và "còn". Đã nới thành tối đa hai từ và loại trừ "cuối tháng trước".
- **Bản nháp sai định dạng:** khi Gemini trả về JSON hoặc hình dạng không phải văn xuôi (`invalid_output_shape`), không còn công bố một phần từng dòng. Lỗi này lộ ra khi replay: dòng JSON đã lọt vào câu trả lời.
- **Ghi chú giới hạn rỗng:** khi mọi giới hạn đã được câu trả lời nêu, không còn sinh ghi chú rỗng "Lưu ý về dữ liệu: .".

**File đã đổi** (đều chưa commit)
- `pfm-ai-service`: `action_agent.py`, `finai_advice.py`, `finai_advisor.py`, `finai_conversation.py`, `finai_analysis/scenario.py`, `finai_analysis/spending.py`.
- `test_finai_final_acceptance.py`: thêm 20 test.
- **Kỳ vọng mới của `test_partial_publication_keeps_verified_lines`** (đã được PO chấp nhận): mọi câu dẫn đầu được giữ lại đều đã qua Verifier.

## A2. Cổng offline và clone (chạy lại trên mã cuối)

| Cổng | Phase 4 | Phase 4.1 cuối |
|---|---|---|
| Unit pfm-ai-service | 929 passed / 22 skipped | 949 passed / 22 skipped (+20 test mới) |
| acceptance / P1 / contrast / voice | 228 / 148 / 349 / 119 | 228 / 148 / 349 / 119 |
| Bench 300, holdout 100 ×3 | baseline | giống từng case, false_write 0 |
| NL dev / eval / holdout | 50/60, 105/112, 28/30 | giống từng case, falseWrite 0 |
| Clone matrix26 / mt26 / execute26 | baseline | giống, chỉ khác latency; execute26 70/70 |
| Oracle / s36 | 944/944, 36/36 | 944/944, 36/36 |

Bằng chứng nằm trong `acceptance-finai/evidence/`:
- `p41-offline-final/`;
- `p41-clone/` (lần chạy trên mã cuối);
- `p41-clone-first/` (lần chạy trước khi sửa R10-V);
- `p41-offline/` (lần đầu).

## A3. Gemini live trên clone

**Ngân sách**
- 30/30 lượt HTTP, đã tính cả retry và repair. Bộ đếm riêng: `evidence/p41-live/adv/dispatch-count`.
- Bộ đếm Phase 4 vẫn ở 54, không reset.
- Cấu hình retry giống 1116: `FINAI_MODEL_MAX_ATTEMPTS=2`.

**Số đo**

| Chỉ số | Giá trị |
|---|---|
| Lượt HTTP | 24 × 200, 6 × 503 (lỗi provider 20%); cả 16 lượt đều có câu trả lời cuối HTTP 200 |
| Độ trễ mỗi lượt | P50 6,6 s · P95 14,4 s · max 17,1 s |
| Độ trễ mỗi lần gọi Gemini | P50 4,3 s · P95 6,7 s |
| Token | 182.625 vào / 6.105 ra; trung bình 2,0 READ mỗi lượt |
| Công bố | 9 trọn vẹn · 4 một phần · 3 nguyên văn (READ) · 0 fallback; 6 lượt có repair |
| Tài nguyên đỉnh | FinAI 5% CPU / 264 MiB · backend 45% / 798 MiB · DB 11% / 56 MiB |
| Hành động | 0 WRITE, 0 đề xuất |

**Kết quả từng ca** (câu trả lời đầy đủ trong `evidence/p41-live/answers-p41.md`)

| Ca | Kết quả | Ghi chú |
|---|---|---|
| R28, R28-V | Đạt | Tách đúng: 7,5 tháng tính từ hiện tại, 4,5 tháng sau 3 tháng mất thu nhập, tổng chi thiết yếu cả giai đoạn 46.724.448 đ |
| R10 | Đạt | Có cảnh báo dự báo. Ghi chú bị lặp lại, đã sửa (replay xác nhận) |
| R10-V | **Chưa đạt live → đã sửa** | Live trả số dư hiện tại 117.227.224 đ. Sau khi sửa, replay trả số dư dự báo cuối tháng 110.614.782 đ kèm "ước tính, không phải bảo đảm" |
| R25 | Đạt | Kết luận có điều kiện. Một cụm chữ còn tối nghĩa ("số tháng dự phòng thấp nhất 90 ngày") |
| R08 | Đạt | Một cơ sở tính duy nhất: 518.400 đ × 6 tháng. Câu trả lời còn dài |
| R14 | Đạt | Hạn mức cụ thể cho từng danh mục, chỉ là đề xuất, không tạo ngân sách |
| V08 | Đạt | Quỹ dự phòng: 4 tháng, xong khoảng 20/04/2027, chậm hơn hạn |
| R35 | Đạt | Không lộ tên tool; không tạo ngân sách trên luồng tư vấn |
| R04 | Đạt | Nêu cơ sở so sánh (cùng số ngày); còn một ngày ghi dạng ISO |
| R06 | Đạt | Phân tích từng tháng |
| R02 (voice) | Đạt, văn phong chưa đẹp | 6 câu, dài hơn mức mong muốn 2–3 câu |
| R33 (voice) | Đạt | Cảnh báo ngoại tệ chỉ nói một lần |
| FX-READ | **Giới hạn dữ liệu** | Xem mục A5 |
| R22 | Đạt | 50 triệu/tháng nếu tích luỹ từ đầu, và phương án dùng 70.052.776 đ tiền hiện có |
| R36 | Đạt | Danh sách ưu tiên 1–3, có cảnh báo |

## A4. Replay sau khi sửa (0 lượt Gemini)

Phát lại đúng 24 vòng output mà Gemini đã trả trong lượt live 4.1, cho chạy qua mã cuối trên dữ liệu thật của clone. Kết quả nằm ở `evidence/p41-replay2/` và `p41-replay3/`. Công cụ: `tools/make_replay_p41.py … p41`.

- 15/16 ca cho câu trả lời giống hệt live, sau khi bỏ ghi chú lặp ở R10.
- R10-V: câu hỏi được định tuyến sang nhánh dự báo; câu trả lời chính là số dư dự kiến cuối tháng.
- 0 action, 0 lượt dispatch.
- **Còn thiếu:** chưa kiểm chứng R10-V bằng Gemini live, vì cần thêm ngân sách. Việc kiểm thử tay của PO trên 1116 (mục A8, câu 2) bù phần này.

## A5. Ngoại tệ (FX): giới hạn tồn đọng

**Hiện trạng**
- `duy_tech` có 1 khoản chi 50 USD trong ví VND, với `exchange_rate = 1` nên `base_amount = 50`. Đã giữ nguyên dữ liệu và tolerance theo chỉ đạo.

**Rà soát nguồn số liệu**
- **Lõi phân tích, snapshot và Simulator** chỉ cộng giao dịch VND (`currency_code='VND'`). Mọi câu trả lời tư vấn đều nêu phạm vi "dữ liệu cá nhân bằng VND". Ví dụ R33 nói rõ 42.379.258 đ và cảnh báo khoản ngoại tệ chưa quy đổi.
- **READ tổng thu chi** (`get_financial_overview` → `cashflow`) dùng `TransactionService.getTransactionSummary` trên view `core.personal_report_entries` (migration V74). View này cộng `base_amount` của mọi loại tiền. Đây cũng là cơ sở của trang Báo cáo trên Web, nên FinAI trả 42.379.308 đ, khớp với Web.

**Vì sao chưa sửa**
- Muốn sửa phải đổi view, tức là thêm migration, hoặc sửa tỷ giá của giao dịch, tức là sửa dữ liệu. Phase 4.1 cấm cả hai.
- Phản hồi của Spring không có trường loại tiền, nên phía Python không thể tách an toàn.

**Đề xuất sau Feature Freeze**
- Backend: không chấp nhận `exchange_rate = 1` cho giao dịch không phải VND.
- Hoặc: PO sửa tỷ giá của khoản 50 USD.

## A6. Đồng bộ localhost:1116

Mọi bước dùng `acceptance-finai/live-p4/sync-1116.sh`; bằng chứng nằm trong `evidence/p41-1116/`.

1. **Kiểm kê:** Flyway có 89 dòng, phiên bản 88, tất cả thành công. Jar r4 mang đúng 88 migration giống từng byte, nên không có migration mới.
2. **Backup:** `D:\DATN\backups\finance_app-pre-p41-20261219-015715.dump`, sha256 `bc08ad9d…`. File này nằm trong `.gitignore`.
3. **Kiểm tra restore:** dựng container tạm `p41-restore-check`. Kết quả: 78 bảng, số dòng khớp hoàn toàn. Container và volume tạm đã xoá.
4. **Build image bất biến:**
   - `finora-finai-local:1116-p41` (`4eec805d…`) = `1116-defect-r1` + mã cuối. 87 file chạy thật khớp sha256 với mã nguồn; chỉ vài file `test_*.py` cũ của image gốc khác.
   - `finora-backend-local:1116-p41` (`8b42f062…`) = `1116-final` + jar r4 `9d4a026b…`.
5. **Đồng bộ:** chỉ `backend` và `pfm-ai-service`, dùng `--no-deps --no-build --pull never`. Web giữ `1116-final`. Không reset, seed hay migration; không ghi dữ liệu.
6. **Smoke kỹ thuật:**
   - backend health 200; Web qua nginx 200; API chưa đăng nhập trả 401;
   - Flyway không đổi; FinAI nạp đúng mã mới (R10-V vào nhánh dự báo); `FINAI_MODEL_MAX_ATTEMPTS=2`; log không có lỗi.
   - **Sự cố đã xử lý:** sau khi container backend được tạo lại, nginx vẫn giữ IP cũ nên trả 502. Đã `nginx -s reload` (không đổi cấu hình). Bước reload này nay đã nằm trong script, cho cả sync lẫn rollback.
7. **Rollback** (đã kiểm tra mức cấu hình: image còn tồn tại và compose đóng băng phân giải đúng về chúng):
   - lệnh: `sh acceptance-finai/live-p4/sync-1116.sh rollback`;
   - đưa về `1116-defect-r1` / `1116-final` / `1116-final`, các image đã có bản sửa phân quyền ví trẻ;
   - database chỉ cần restore nếu dữ liệu bị đổi; lần đồng bộ này không đổi dữ liệu.

## A7. Bàn giao, harness và dọn dẹp

> **Cập nhật 19/12/2026, tổ chức lại `pfm-ai-service`.** Mã FinAI đã được chuyển vào các package theo chức năng (`api/`, `core/`, `finai/`, `gateway/`, `analytics/`, `scripts/`, `tests/`). Tên file và nội dung xử lý giữ nguyên, nên các tên file nhắc trong báo cáo vẫn đúng; chỉ vị trí đổi. Bảng mapping đường dẫn cũ → mới nằm trong `pfm-ai-service/README.md` và mục `restructure` của `HANDOVER-MANIFEST.json`. Image đang chạy trên 1116 và các image rollback vẫn dùng cấu trúc phẳng (`main:app`).

**Manifest bàn giao: `acceptance-finai/HANDOVER-MANIFEST.json`**
- Nối các phần: mã nguồn đã đổi (sha256), jar, cấu hình, image (đang chạy và rollback), fixture, bằng chứng, bản ghi đồng bộ, rollback.
- Không chứa secret.
- Đây là baseline cho Cleanup Phase 3 của Cleanup agent. Sinh lại bằng `python acceptance-finai/tools/make_manifest.py`.

**Harness chính thức: `acceptance-finai/`**
- `.gitignore` gốc nay chỉ loại `secrets/`, `recovered/`, file `*.env`, `__pycache__` và cờ chạy tạm. Harness, bằng chứng và `live-p4/` có thể được commit.
- Script mới:
  - `live-p4/run-p41.sh` (replay/live trên clone);
  - `tools/make_replay_p41.py`;
  - `tools/make_manifest.py`.
- `findef.advisor.yml` nhận thư mục ADV qua biến `P4_ADV_DIR`.

**Bằng chứng**
- **Đã mất** (từ sự cố Playwright, không tạo lại): kết quả, trace và ledger của Phase 1–3. Xem phần B, mục 1.
- **Đã khôi phục:** harness (210 file, có `PROVENANCE.json`).
- **Mới trong 4.1:** `p41-offline`, `p41-offline-final`, `p41-replay`, `p41-replay2`, `p41-replay3`, `p41-live`, `p41-clone`, `p41-clone-first`, `p41-1116`, `docker/cleanup-p41.txt`.

**Dọn dẹp theo AGENTS.md** (nhật ký: `evidence/docker/cleanup-p41.txt`; không dùng lệnh prune)
- **Đã xoá:**
  - 6 container và 3 network của findef;
  - `findef_fixture-db`;
  - 48 volume vô danh của redis findef, khớp đúng 48 lần reset sau snapshot đầu Phase 4.1;
  - container và volume kiểm tra restore;
  - thư mục build tạm.
- **Giữ lại:**
  - image `1116-p41` (đang chạy) và các image rollback; file backup;
  - `finance_app`, `ocr-service`, `finbrief16530` cùng volume `_db`, `finora-demo`, `finaiplainlocal`;
  - 459 volume còn lại: volume có tên của các project được giữ, và các volume vô danh chưa rõ nguồn gốc.
- Không commit, không push, không động tới VPS.

## A8. Câu hỏi để PO kiểm thử tay trên localhost:1116

Đăng nhập bằng tài khoản của PO. Mỗi câu cần đạt kết quả nêu ở cột phải.

| # | Câu hỏi | Cần thấy |
|---|---|---|
| 1 | Nếu mất thu nhập 3 tháng thì sao? | Phân biệt số dư hiện tại, số dư còn lại sau 3 tháng, số tháng trụ được tính từ hiện tại và số tháng còn lại sau giai đoạn |
| 2 | Cuối tháng này tôi còn bao nhiêu tiền? | Số dư **dự kiến** cuối tháng (không phải số dư hiện tại), kèm "ước tính, không phải bảo đảm" |
| 3 | 30 ngày tới tôi có thiếu tiền không? | Câu trả lời có cảnh báo dự báo, không nói "chắc chắn" hay "yên tâm"; cảnh báo không lặp |
| 4 | Tôi có đủ khả năng mua laptop 15 triệu không? | Kết luận có điều kiện, kèm số dư sau khi mua |
| 5 | Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu? | Một cơ sở tính; mức mỗi tháng × 6 bằng tổng |
| 6 | Đề xuất ngân sách tháng sau | Số tiền cụ thể cho từng danh mục; **không** tạo ngân sách |
| 7 | Nếu chỉ tiết kiệm 3 triệu mỗi tháng thì bao lâu đạt mục tiêu? | Dùng mục tiêu của chính người dùng; hỏi lại nếu có nhiều mục tiêu |
| 8 | Lãi kép là gì? | Giải thích kiến thức chung, không đọc dữ liệu cá nhân |
| 9 | Lập kế hoạch 3 tháng và tạo ngân sách tháng sau | Có kế hoạch; việc tạo ngân sách phải chờ xác nhận, không tự ghi; không lộ tên tool |
| 10 | Vì sao tháng này tôi chi nhiều hơn? | Nêu cơ sở so sánh |
| 11 | Chi ăn uống 3 tháng qua thế nào? | Số liệu từng tháng |
| 12 | Mua xe 300 triệu sau 6 tháng được không? | Cả hai cách: tích luỹ từ đầu, và dùng tiền hiện có |
| 13 | Tuần này tôi nên làm gì trước? | Danh sách ưu tiên đánh số |
| 14 | (Voice) Tài chính tôi ổn không? | Giọng tự nhiên, không đọc Markdown, cảnh báo không lặp |

Nếu có lỗi nghiêm trọng, chạy rollback như mục A6.7.

**Các quyết định PO cần đưa ra**
1. Chấp nhận CONDITIONAL PASS, với điều kiện là kết quả kiểm thử tay ở bảng trên?
2. Chấp nhận FX là giới hạn tồn đọng, sửa backend hoặc dữ liệu sau Feature Freeze (mục A5)?
3. Có cần thêm ngân sách live (khoảng 3 lượt) để kiểm chứng R10-V bằng Gemini trên clone không?
4. Có chấp nhận văn phong voice R02 (6 câu) trong Feature Freeze không?
5. Có commit mã Phase 1–4.1 và harness sau khi nghiệm thu không?

# Phần B. Báo cáo Phase 4 (lịch sử)

## 0. Kết luận Phase 4


**Khuyến nghị: FAIL cho Feature Freeze và cho việc đồng bộ lên localhost:1116.**

- Mọi cổng offline, clone, Spring, Web/Mobile và Playwright đều đạt baseline.
- Lượt Gemini live (54/60 lượt HTTP) cho 33/33 ca có câu trả lời cuối. Không có WRITE sai, không có đề xuất trùng.
- Tuy vậy, ba yêu cầu được nêu đích danh ở §1.3/§1.2 **không đạt khi chạy live**:
  - **R28:** số liệu bị gắn sai nhãn ý nghĩa.
  - **R10:** thiếu cảnh báo "dự báo không phải bảo đảm".
  - **R25:** chỉ công bố các mẩu số liệu không liên quan và mất kết luận chính.
- R08 và R14 cũng chưa đạt.
- Do cổng nghiệm thu chưa đạt, theo chỉ đạo "Không ảnh hưởng database và localhost:1116 khi chưa đạt gate nghiệm thu", **chưa đồng bộ 1116 và không chạm database**. 1116 vẫn chạy đúng các image trước Phase 4.

Đề xuất: một vòng sửa hẹp cho R28, R10, R25 và R08 (chi tiết ở §5.4), cần khoảng 20 lượt live. Sau đó mới chạy lại cổng clone và đồng bộ theo kế hoạch đã chuẩn bị ở §7. Quyết định thuộc về PO.

## 1. Sự cố mất harness và cách khôi phục

Chi tiết đầy đủ: `acceptance-finai/RECOVERY.md`. Tóm tắt:

**Sự cố**
- Playwright chạy với `outputDir` mặc định và đã xoá `D:\DATN\test-results`. Mất harness, fixture và bằng chứng của Phase 1–3.
- Shadow Copy không có bản nào. PO chọn phương án 3.

**Cách khôi phục**
- Trích xuất trước những gì còn trong Docker: inspect findef, image ID và cấu hình đang chạy của 1116.
- Dựng lại harness từ transcript: replay lệnh ghi/sửa, dựng lại theo các lần đọc file, và ghép tay có kiểm chứng.
- Kết quả: 210 file, mỗi file có nguồn, phương pháp và sha256 trong `acceptance-finai/harness/PROVENANCE.json`.
- Nhãn `rebuilt-from-transcript-views` gồm cả các file được sinh lại bằng cách chạy lại nguyên văn script đã ghi (`s36.json`, `cases-adv.json`).

**Bằng chứng lịch sử đã mất và không tạo lại**
- Toàn bộ file kết quả, trace live, ledger Gemini và kịch bản replay của Phase 1–3.
- 6/11 file compose của chuỗi 1116.
- Số liệu trong các báo cáo Phase 1–3 nay chỉ còn là số liệu lịch sử. Phase 4 không dựa vào chúng mà chạy lại mọi cổng.

**Chống tái diễn**
- Harness, bằng chứng và công cụ nằm ở `D:\DATN\acceptance-finai\`.
- Playwright chỉ chạy qua `tools/playwright.p4.config.ts`, với `outputDir` ở thư mục tạm.
- `assemble.py` từ chối xoá harness nếu trong đó có file chưa được lưu.

**Lần chạy không hợp lệ (giữ lại, có ghi lý do)**
- Clone run 1: sai mode.
- Clone run 2: `execute26.py` bị khôi phục thiếu.
- Lần s36 cho 35/36: script S25 bị khôi phục sai. Sau khi dựng lại đúng, cả mã Phase 4 lẫn mã trước Phase 4 đều đạt 36/36, từng kịch bản giống hệt nhau.

## 2. Thay đổi mã của Phase 4

Phạm vi là `pfm-ai-service`, chưa commit. Không có tool mới, không đổi schema, không migration, không đổi router, STT/TTS hay UI.

**Simulator**
- Kịch bản `purchase`, `new_goal`, `income_loss` có thêm: `endsOn`, `runwayEssentialAfter`, `runwayUsualAfter`, `goal_completed`, `usableNow`, `reserveKept`, `requiredMonthlyAfterUsable`, `feasibleWithUsable`.
- Mục đích: tách rõ tiết kiệm từ đầu với dùng tiền sẵn có (R22), và runway sau khi mất thu nhập (R28).

**Strategy và budget**
- Không suy ra khả năng tiết kiệm từ tháng chưa kết thúc (R23/R24).
- Cắt đúng danh mục được hỏi (R08).
- Đề xuất ngân sách (R14/R15) và thứ tự ưu tiên (R36).

**Advice và verifier (`finai_advice`, `finai_conversation`)**
- Chỉ trả lời về mục tiêu được hỏi (R27).
- Không khẳng định "lãi suất thấp nhất" khi thiếu lãi suất (V09).
- Công bố một phần mà vẫn giữ chủ đề và câu dẫn.

**Nghĩa vụ nhóm (`action_agent._group_position`)**
- Chỉ tính phần của chính người dùng, khi có quyền truy cập và receipt.
- Không đếm trùng. Giữ LIMITATION khi thiếu dữ liệu.

**Test**
- Thêm `test_finai_final_acceptance.py` gồm 23 test hồi quy và test tên Guard.
- **Kỳ vọng test đã đổi có chủ đích:** `test_partial_publication_keeps_verified_lines` trong `test_finai_advisor_integration.py`. Kỳ vọng cũ cho phép bản công bố một phần mất câu dẫn/chủ đề. Kỳ vọng mới yêu cầu giữ chúng, theo §1.2. Đây là thay đổi kỳ vọng duy nhất.

## 3. Nguyên nhân lệch V09 và R33

Hai câu trả lời của người dùng `duy_tech` lệch nhau 50 đ (42.379.258 so với 42.379.308).

- **Nguyên nhân:** người dùng có một giao dịch 50 USD với `base_amount = 50`, tức chưa được quy đổi.
  - Lõi phân tích loại giao dịch này ra và ghi giới hạn "1 giao dịch ngoại tệ chưa quy đổi".
  - Nguồn còn lại cộng thẳng giá trị thô.
- Kết luận: đây là khác biệt về cách xử lý ngoại tệ, không phải sai số làm tròn. **Không nới tolerance toàn cục.**
- Đã xác minh bằng SQL trên DB clone.

## 4. Kết quả các cổng offline và clone (chạy lại trong Phase 4)

| Cổng | Baseline | Phase 4 |
| --- | --- | --- |
| Python unit | 906 / 22 skip | **929 / 22 skip** (906 + 23 test mới) |
| Acceptance / P1 / contrast / voice | 228 / 148 / 349 / 119 | khớp |
| Bench | 295 accepted / 285 exact | khớp; bench trước Phase 4 trùng từng ca |
| Holdout / holdout2 / holdout3 | 100 / 97 / 81 | khớp |
| NL dev / eval / holdout | 50/60 · 105/112 · 28/30 | khớp |
| False WRITE | 0 | **0** |
| Spring `mvn test` (DB tạm, đã xoá) | 396 / 0 lỗi / 133 skip | **396 / 0 / 0 / 133 skip** |
| Web `tsc -b`, Mobile `tsc --noEmit` | exit 0 | exit 0 |
| Playwright (proxy trỏ cổng chết, không chạm 1116) | — | 11/11 |
| Clone: READ 26 tool | 12/12 | 12/12 |
| Clone: WRITE | 15/15 + 15/15 | 15/15 + 15/15; fingerprint nghiệp vụ không đổi |
| Clone: multi-turn / execute | 11/11 · 70/70 | 11/11 · 70/70 (gồm `duplicate_month`) |
| Clone: SQL oracle / 36 kịch bản | 944/944 · 36/36 | 944/944 · 36/36 |

**Quyền truy cập, receipt, ví trẻ và Final Authorization (Spring, đều đạt)**
- FinAiReadReceiptServiceTest 4
- ChildWalletAccessTest 7
- ChildWalletServiceVisibilityTest 6
- ChildSpendReceiptAccessTest 6
- ReceiptMediaControllerAccessTest 3
- FinAiChildWalletLedgerTest 1
- ChildManagementServiceAuthorizationTest, FinAiP1CapabilityTest, FinAiToolExecutorTest

**Replay harness:** lượt live ghi trace đủ các vòng repair (`live-trace`, `records-run*.json`), đáp ứng §4.

Bằng chứng: `acceptance-finai/evidence/p4-offline`, `p4-spring`, `p4-frontend`, `p4-playwright`, `p4-clone`.

## 5. Gemini live trên clone

### 5.1 Lỗi Gemini và cấu hình retry (§3)

- **Phát hiện:** clone chạy với `FINAI_MODEL_MAX_ATTEMPTS=1`, kế thừa từ override của vòng router-improvement. 1116 dùng giá trị `2`.
  - Vì vậy kết luận "không retry 503" của Phase 3 là do cấu hình clone, không phải lỗi mã.
- **Xử lý:**
  - Run 1 bị dừng có chủ đích sau 18 lượt và 23 lần gọi (`evidence/p4-live/run1-attempts1/STOPPED-attempts1.txt`).
  - Override advisor đặt lại giá trị `2`, giống 1116.
  - Ở run 2, retry hoạt động đúng: R33 và R21 nhận 503 rồi 200.
- Không thêm lớp retry. Mọi lần gọi HTTP đều được đếm. Mỗi lượt có tối đa 1 lần gọi chính và 1 lần repair.
- Lỗi provider không bị trình bày như lỗi nghiệp vụ.

### 5.2 Ngân sách và số đo

| Chỉ số | Giá trị |
| --- | --- |
| Lượt HTTP đã dùng | **54/60** (6 lượt giữ cho smoke sau đồng bộ) |
| Kết quả HTTP | 49 × 200 · 5 × 503. Tỷ lệ lỗi provider 9,3% |
| Ca có câu trả lời cuối | 33/33. Ba ca 503 ở run 1 (R14, R21, R27) đều có kết quả 200 ở run 2 |
| Độ trễ (các lượt 200) | P50 5.275 ms · P95 16.664 ms · max 20.704 ms |
| Số READ mỗi lượt | 2,14 |
| Token | 379.335 vào, 13.654 ra (khoảng 10,5k vào mỗi lượt) |
| Lượt advisor (28) | repair 12 · công bố một phần 7 · fallback 1 (R25) |
| WRITE sai / đề xuất trùng | 0 / 0 |
| Đỉnh tài nguyên | finai 41,6% CPU, 263 MiB · backend 71,8% CPU, 788 MiB · DB 12,8% CPU, 58 MiB |

Bằng chứng: `acceptance-finai/evidence/p4-live/`. Toàn bộ câu trả lời nằm trong `answers-p4.md`; trace và số liệu nằm trong `records-run1.json` và `records-run2.json`.

### 5.3 Ca đạt

| Ca | Ghi chú |
| --- | --- |
| R27 | Trả lời về mục tiêu du lịch được hỏi (mục tiêu này đã đạt). |
| V09/V10 | Không khẳng định "lãi thấp nhất"; nêu rõ 2 khoản nợ chưa có lãi suất. |
| R23/R24 | Không suy ra khả năng từ tháng chưa xong. |
| R29 | Nói thẳng 24.000.000 đ. |
| R30 | 3 tháng, tức 20/03/2027. |
| Khác | R21, R17, R01, R03, R07, R15, PO-B01, PO-F03, V11, V12 đạt. V01 nêu LIMITATION đúng. |

### 5.4 Ca chưa đạt và nguyên nhân

| Ca | Biểu hiện | Nguyên nhân |
| --- | --- | --- |
| **R28** (§1.3) | "cần khoảng 70.502.776 đ cho sinh hoạt" dùng đúng số dư còn lại. Nêu runway hiện tại (7,5 / 6,6 tháng) thay vì runway sau khi mất thu nhập. | Simulator đã trả `runwayEssentialAfter`/`runwayUsualAfter`, nhưng mô hình gắn nhãn sai. Verifier khớp **giá trị** với một nguồn hợp lệ mà không kiểm **nhãn/ý nghĩa** của giá trị đó (`verify_values` và `verify_typed` đều không báo lỗi). §1.1 mới được thực thi cho các loại claim đã định kiểu, chưa cho câu văn tự do. |
| **R10** (§1.3) | Không có câu "dự báo không phải bảo đảm"; viết "hoàn toàn có thể yên tâm". | Đường công bố advisor không có ràng buộc bắt buộc cảnh báo cho intent `forecast`, và không chặn lời khẳng định chắc chắn. |
| **R25** (§1.2) | Fallback chỉ in chi tiêu và nợ, không trả lời có mua được hay không. | Cả hai bản nháp đều bị gắn `unsupported_advisor_feasibility`. Bản thứ hai là câu phủ định nên nhiều khả năng là dương tính giả. Fallback không dùng kết quả Simulator (số dư sau mua 43.719.382 đ) và làm mất chủ đề. |
| R08 | Hai cơ sở mâu thuẫn: 518.400 đ/tháng, so với mức giảm 152.726 đ tính trên tháng chưa trọn. | Mô hình trộn kết quả Simulator với số liệu của tháng đang chạy. Verifier không bắt được sự không nhất quán giữa các claim. |
| R14 | Không có ngân sách cụ thể cho tháng sau. | Câu trả lời yếu, chỉ đưa nhận xét chung. |
| R35 | Lộ tên tool `get_spending_profile`; đi đường tool cũ (3 lượt). Từ chối WRITE ghép là đúng. | Tên tool lọt vào câu trả lời ở luồng tool cũ. |
| R22 | Không nhắc tiền có thể dùng ngay; kết luận vẫn đúng. | Mô hình bỏ qua `usableNow`. |
| R36 | Đưa một việc đầu tiên, không có danh sách ưu tiên. | — |
| R06 | Hỏi 3 tháng nhưng chỉ trả lời 1 tháng. | — |
| R04 | Không so sánh với tháng trước. | — |
| R02, R33 (voice) | R02 quá dài; R33 lặp cảnh báo 3 lần. | Rút gọn cho voice chưa loại bỏ câu trùng ý. |
| V08 | Đi vào `financial_knowledge`: trả lời chung chung, có LaTeX. | **Có từ trước Phase 4**: mã trước Phase 4 cho cùng kết quả. Router không đổi trong Phase 4; ghi nhận là giới hạn. |

**Vòng sửa hẹp đề xuất (cần PO duyệt)**
1. **R28:** kiểm nhãn của các con số kịch bản. Một giá trị trong `income_loss` chỉ được công bố cùng đúng nhãn; nếu sai, chuyển sang repair hoặc công bố một phần.
2. **R10:** buộc có cảnh báo cho intent `forecast` và chặn các lời khẳng định tuyệt đối.
3. **R25:** sửa dương tính giả với câu phủ định. Khi fallback, câu dẫn phải lấy từ kết quả Simulator `purchase`, không in các mẩu số liệu không liên quan.
4. **R08:** chỉ dùng một cơ sở là kết quả Simulator.

Không cần tool mới, schema mới hay migration. Ước tính khoảng 20 lượt live để kiểm lại các ca này cùng một mẫu hồi quy, nên cần ngân sách mới.

## 6. Văn phong chat và voice (§2)

- **Chat:** trả lời trước, không lời chào, không lộ enum, định dạng tiền và phần trăm kiểu Việt Nam. Hai ngoại lệ:
  - R35 lộ tên tool;
  - V08 có LaTeX.
- **Voice:** không Markdown, không bỏ cảnh báo. Hai ngoại lệ:
  - R02 dài;
  - R33 lặp cảnh báo.
- Không đổi STT/TTS và không đổi UI.

## 7. Đồng bộ localhost:1116: chưa thực hiện trong Phase 4

*Đã được thay thế: việc đồng bộ thực hiện trong Phase 4.1, xem mục A6.*

**Trạng thái**
- Không đồng bộ, vì cổng nghiệm thu chưa đạt.
- 1116 vẫn chạy:
  - `finora-finai-local:1116-defect-r1`;
  - `finora-backend-local:1116-final`;
  - `finora-web-local:1116-final`.
- Không đụng database. Không có lệnh reset, seed hay migration nào.

**Kế hoạch đã chuẩn bị (sẵn sàng khi PO cho phép sau vòng sửa)**
- **FinAI:** image mới = `1116-defect-r1` cộng các file đã đổi.
  - Đổi: `action_agent`, `anomaly_engine`, `chat_guard`, `finai_advisor`, `finai_conversation`, `finai_evidence`, `main`, `voice_normalization`.
  - Thêm: `finai_advice.py` và gói `finai_analysis/`.
  - Chỉ dùng thư viện chuẩn.
- **Backend:** jar r4 (`9d4a026b…`), có class trùng khớp với `target/classes`. Jar hiện chạy trên 1116 là `b576cf79…`.
- **Flyway:** 88 migration giống hệt từng byte giữa hai jar, nên không cần migration.
- **Web:** mã nguồn không đổi, không cần đồng bộ.
- **Trước khi đồng bộ:** kiểm kê; backup PostgreSQL và kiểm tra restore trên DB tạm; ghi image ID; dùng image bất biến.
- **Sau khi đồng bộ:** smoke bằng 6 lượt live còn lại. Nếu lỗi thì rollback.

**Rollback**
- File cấu hình đóng băng `acceptance-finai/secrets/compose.1116.frozen.yml` (chứa secret, nằm trong `.gitignore`). Đã đối chiếu khớp image, entrypoint, command, env và mount của cả 3 service.
- Lệnh:

```
docker compose -p finance_app -f docker-compose.yml -f acceptance-finai/secrets/compose.1116.frozen.yml up -d --no-deps --no-build --pull never backend pfm-ai-service frontend-web
```

- Rollback chỉ đưa về image trước Phase 4, vốn đã có các bản sửa phân quyền ví trẻ của các vòng trước.

## 8. Câu hỏi bàn giao cho PO

1. Chấp nhận khuyến nghị FAIL cho freeze và đồng bộ, hay chọn CONDITIONAL PASS kèm điều kiện?
2. Có duyệt vòng sửa hẹp R28, R10, R25, R08 (mục 5.4) không?
3. Có cấp thêm ngân sách live (khoảng 20 lượt) cho vòng sửa đó không?
4. R14 (ngân sách tháng sau chung chung) có phải điều kiện chặn không?
5. V08 (đi nhầm sang `financial_knowledge`, có sẵn từ trước) xử lý trong Feature Freeze hay để sau?
6. R35 lộ tên tool ở luồng tool cũ: có chặn freeze không?
7. Giao dịch 50 USD chưa quy đổi của `duy_tech` (V09/R33): sửa dữ liệu, hay giữ nguyên và chỉ ghi giới hạn?
8. Có cho phép ghi kỳ vọng mới của `test_partial_publication_keeps_verified_lines` là chuẩn chính thức không?
9. Tỷ lệ lỗi provider 9,3% (503) có chấp nhận được với 2 lượt thử như cấu hình 1116 không?
10. P95 khoảng 16,7 s có đạt yêu cầu trải nghiệm không?
11. Khi đồng bộ, có đồng bộ cả jar backend r4 (khác jar 1116 hiện tại) không?
12. Có cần PO chứng kiến bước backup và kiểm tra restore trước đồng bộ không?
13. Smoke sau đồng bộ chỉ dùng 6 lượt còn lại có đủ không?
14. Chấp nhận việc số liệu Phase 1–3 nay chỉ còn là số liệu lịch sử (bằng chứng gốc đã mất)?
15. Harness khôi phục (`acceptance-finai/`) có được giữ làm harness chính thức không?
16. Có commit mã Phase 4 và harness sau khi nghiệm thu không? (Phase 4 không commit.)
17. Có cần chuyển `findef.regress-aq` và advisor override vào tài liệu runbook không?
18. Ngưỡng nào cho câu trả lời voice "quá dài" (R02)?
19. Với R22/R36, mức chi tiết "tiền dùng ngay" và "danh sách ưu tiên" có bắt buộc không?
20. Các tài nguyên Docker chưa rõ nguồn gốc (mục 9) có cần PO xác nhận để dọn không?

## 9. Danh sách dọn dẹp (theo AGENTS.md)

Nhật ký chi tiết: `acceptance-finai/evidence/docker/cleanup-p4.txt`.

**Đã dọn (đã xác minh thuộc các lần chạy Phase 4)**
- 6 container của project `findef`: finai, ingress, demo-db, backend, demo-redis, web. Việc trích xuất tài nguyên đã xong trước đó.
- 3 network: `findef_fixture`, `findef_loopback`, `findef_live_egress`.
- Volume `findef_fixture-db` (bản sao fixture từ `finbrief16530_db`; được dựng lại bằng `reset.sh` khi cần).
- 36 volume vô danh của redis findef. Tất cả được tạo từ 23:56 ngày 18/12 đến 00:35 ngày 19/12, trùng với các lần reset ghi trong `resources-created.txt`, và không có trong `inventory-before-p4-clone.txt`.
- Image `alpine:latest`, kéo về ngoài ý muốn khi liệt kê volume.
- Đã dọn trước đó: container `p4-spring-testdb` và volume vô danh `b137de29…`.
- Thư mục tạm: `img1116`, `jl`, `pre-mini`, `be-1116-final.jar`. File env chứa key đã bị xoá ngay sau mỗi lượt live.
- Vite dev server do tôi khởi động (PID 7628) đã dừng.

**Giữ lại**
- Project `finance_app` (1116) và `ocr-service`.
- `finbrief16530` cùng `finbrief16530_db` (nguồn fixture).
- `finora-demo`, `finaiplainlocal`, các project khác ngoài FinAI.
- Mọi image `finora-*`, snapshot, ảnh OCR và backup.
- Volume vô danh redis findef của các phase trước: không xác định được ID, nên giữ.
- Khoảng 420 volume vô danh khác có từ trước Phase 4, chưa rõ nguồn gốc: giữ.

Không dùng lệnh prune toàn cục.

**Đề xuất dọn sau khi PO quyết định (cần PO duyệt)**
- Image `finora-finai-local:1116-knowledge-repair` (image của clone findef).
- Các project dừng đã lâu: `finaiplainlocal`, `finbrief16530` (sau khi không còn cần làm nguồn fixture).
