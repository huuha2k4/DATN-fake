# FinAI V2 P1.3 — Unified Safety Core

## Kết quả nghiệm thu

**CONDITIONAL PASS cho P1.3.** Các cổng FinAI trong ma trận được duyệt đã đạt ở bản cuối. Maven toàn backend còn lỗi ngoài phạm vi và các điều kiện phát hành production ở cuối báo cáo vẫn mở.

Đợt này hoàn thiện ma trận READ qua public API, quyền trên dữ liệu tổng hợp và phân loại lỗi Maven. Mọi kiểm thử tích hợp chạy trên dữ liệu tổng hợp trong Docker clone có PostgreSQL, Redis, Spring Boot và image Python độc lập. Không gọi Confirm.

| Cổng | Kết quả cuối | Bằng chứng và phạm vi |
|---|---|---|
| Contract và parity | **PASS** | Giữ 12 READ, 14 WRITE, public API và bốn default VND. Source Python, JAR/classes Spring, catalog và ID image khớp manifest. Thay hash `behavior_engine.py` làm parity gate chặn. |
| Evidence Registry và Unified Finalize | **PASS trong phạm vi kiểm thử** | Giữ kiểm currency, phép tính theo dòng, kỳ, scope và kiểm trùng của baseline. Bản cuối từ chối projection tổng hợp có receipt cũ thiếu `sourceClosure`. Nhánh transaction list không gửi kèm phần analysis khác bộ lọc sang model. |
| Tổng quan tài chính | **PASS** | Public API dùng số thu/chi theo SQL của tháng 12/2030 và trả 0 cho tháng 1/2031. Thử thu hồi quyền nguồn nhóm trước công bố, lúc transaction công bố giữ khóa và sau khi trả lời. |
| Ngân sách | **PASS** | PostgreSQL oracle độc lập cho hạn mức, đã chi, phần còn lại và kỳ rỗng. Sau revoke, replay/history ẩn số phụ thuộc chi phí nhóm. Ca version ngân sách 409 đã đạt ở lượt trước. |
| Mục tiêu | **PASS** | Phân biệt danh sách đang thực hiện và danh sách đã đạt rỗng. So sánh đã góp, đích và phần còn lại với SQL. Tổng mục tiêu bị ẩn khi bản ghi nguồn bị xóa trong clone. |
| Phân tích chi tiêu cá nhân | **PASS** | Python thực hiện phân loại PostgreSQL, gồm thu 500.000đ, chi 85.000đ, tỷ lệ thiết yếu 13,2% và cá nhân 3,8%. Chi nhóm trong view báo cáo là nguồn riêng. Ca principal không có lịch sử trả trạng thái thiếu mẫu, tránh diễn giải thành thu/chi bằng 0. |
| Giao dịch nhiều bộ lọc | **PASS** | Loại, khoảng tiền, tìm kiếm, kỳ viết tắt và phân trang. Kỳ “từ 1 đến 31/12/2030” được giữ nguyên hai đầu. Trang 2 chỉ có 16.000đ theo SQL. Tìm từ khóa không khớp trả trang rỗng. |
| Chín section tài chính nhóm | **PASS với ma trận hữu hạn** | Overview theo tháng, expenses, members, balances, fund, settlements, contribution_periods, reimbursements, child_wallets qua public API. Có ca số dư, khoản chi, quyết toán, khoản đóng góp bằng 0 và trang hoàn ứng rỗng. Tên thành viên có dữ liệu bị lọc dùng tên hiển thị hợp lệ hoặc nhãn trung tính. |
| READ baseline ngoài nhóm ưu tiên | **PASS theo fixture đã chạy** | Nợ phải trả/phải thu/ròng 50.000đ/50.000đ/0đ, lịch 0/63/65, allowance và timestamp Java/Python 3.10, danh mục, tài khoản, discovery, capability theo ví trẻ. Ma trận contract nội bộ có đủ 12 adapter. |
| Quyền và race aggregate | **PASS với ca đại diện** | Đã kiểm riêng tổng tài sản từng ví, quỹ từng nhóm, dòng tiền chứa split, ngân sách chứa split, tổng mục tiêu và lịch sử chưa có provenance đầy đủ. Receipt bind principal, session, turn, scope và tài nguyên. Revoke thắng trả 403. Khi transaction publication giữ khóa, revoke chờ qua commit và replay sau đó ẩn số tổng. |
| Compatibility và rollback | **PASS cho các tổ hợp cho phép** | Bản hiện tại và Spring cũ/Python mới được chạy trên clone. Aggregate thiếu source closure trả 403. Spring mới + Python trước receipt đã kiểm ở lượt trước và chặn chat mới. Cùng artifact tắt cache/trace giữ draft, PENDING và replay. Binary Spring cũ không được dùng để rollback route tài chính, vì không có đủ kiểm nguồn. |
| WRITE và version | **PASS kế thừa** | Clone lượt trước kiểm 14/14 proposal PENDING, quyền chéo principal và revoke tài nguyên của 13 tool có tham chiếu. `create_account` kiểm quyền principal. Ca budget đổi version 7 → 8 giữa READ/prepare trả 409, lần đọc version mới vẫn chỉ tạo PENDING. Chưa thực thi proposal. |
| Regression FinAI | **PASS** | Lượt này 209 Python và 20 subtest, 44/44 test Spring phù hợp với giới hạn không Confirm. Hai Playwright Web/Mobile và ma trận WRITE giữ kết quả lượt trước. |
| Maven toàn backend | **FAIL ngoài phạm vi P1.3** | Lần chạy toàn bộ trước đây ghi 318 test, 41 errors, 133 skips. Đối chiếu pre-P1 và hiện tại có cùng hai nguyên nhân trên tập được phép chạy. Chi tiết bên dưới. |
| Gemini thật | **PASS với mẫu đại diện sau sửa nợ ròng** | 5/6 ca đạt ở lượt đầu. Ca nợ ròng đạt khi chạy lại bản cuối bằng một lượt model. 12/20 provider attempts, gồm một timeout. |

## Nguồn và biên công bố

- Dòng tiền cá nhân và chi tiêu ngân sách đọc từ `personal_report_entries`. Projection dùng cùng snapshot với aggregate để truy tập ID ví và nhóm của các khoản split. Spring kiểm các ID trước cấp receipt và giữ khóa trên tài nguyên khi ghi turn. Khoảng so sánh được kiểm cho từng kỳ. Các khoản lịch sử không có tập nguồn đầy đủ được ẩn khi đọc lại. Draft, choice và action còn đi qua quyền riêng hiện hành.
- Profile phân tích chi tiêu FinAI nhận ID ví và danh mục từ chính các dòng Python đã phân tích. Projection này chạy ngoài cache analytics dùng chung và chỉ có ở luồng nội bộ có xác thực, giữ phản hồi mặc định của analytics. Summary mục tiêu, nợ và ngân sách cũng gắn nguồn vào receipt.
- Race được kiểm bằng PostgreSQL row lock kết hợp điểm dừng sau READ. Khi publication thắng, dữ liệu đã trả cho client không thể được thu hồi. Replay và history kiểm quyền hiện hành.
- Ma trận public có **20 ca ngữ nghĩa**, ngoài bốn kiểm tra race và lịch sử. Kết quả chỉ áp dụng cho các fixture, bộ lọc và biến thể định lượng trong ma trận. Hoàn ứng có ca trang rỗng. Ca hoàn ứng dương, đầy đủ các tổ hợp currency và partial được giữ trong coverage cần mở rộng trước khi tuyên bố rộng hơn.

[Ma trận public](../tests/finai-p1/clone_read_semantics.py) · [Compatibility clone](../tests/finai-p1/clone_report_compatibility.py) · [Tập nguồn PostgreSQL](../backend/src/main/java/com/finance/finance/modules/transaction/repository/TransactionRepository.java) · [Spring gate](../backend/src/main/java/com/finance/finance/modules/finai/security/FinAiFinalAuthorization.java)

## Phân loại Maven

- **40 errors môi trường.** Cùng một `FinanceApplicationTests` không khởi tạo vì PostgreSQL mặc định không lắng nghe, các test sau dùng lại context đã lỗi. Lần tái hiện chọn riêng `contextLoads` ở baseline Git `85128435` và workspace hiện tại, cùng JDK, Maven offline và endpoint loopback không phục vụ. Hai bên fail cùng bước kết nối PostgreSQL. Spring artifact hiện tại đã khởi động thành công khi trỏ đến PostgreSQL clone.
- **1 lỗi có từ trước P1.** Cả hai bản chạy `GoalServiceCreationAndProgressTest` cho cùng kết quả 6 pass, 1 error. Fixture `contributeUpdatesAmountRemainingAndTriggersMilestoneNotification` không cung cấp kết quả cho đường lookup mà `GoalService.contribute` gọi, dẫn đến `GoalNotFound`. Không chỉnh module Goal hay assertion.
- **133 skips theo cấu hình có sẵn.** 33 messaging PostgreSQL/benchmark phụ thuộc cổng phase 1, 29 tích hợp admin phụ thuộc DB_NAME, 25 realtime benchmark/PostgreSQL, 16 notification benchmark, 12 soak, 9 benchmark messaging phase 2, 5 media integration và 4 ca migration/restart. Điều kiện được đọc từ XML Surefire. Không bổ sung skip/xfail. Tập đối chiếu không chọn test tích hợp thực thi Confirm.
- Hai nguyên nhân trên không cho thấy hồi quy P1. Kết luận có giới hạn ở tập so sánh tương đương đã chạy và các kiểm thử clone. Bàn giao production vẫn cần pipeline regression backend chuẩn với các cấu hình integration phù hợp.

## Gemini thật

Model `gemini-flash-lite-latest`. Bộ đếm ở trước hàm gửi của Gateway tính **12/20 attempts**, gồm 11 thành công và một timeout. Không có provider retry trong cùng request. Các lượt chạy lại riêng vẫn tính vào ngân sách. Tổng token mà Gateway nhận được là **21.720 input và 410 output**. Attempt timeout không có usage.

| Ca | Đối chiếu oracle | Lượt model / provider attempt | HTTP / latency |
|---|---|---|---|
| Nợ phải trả | Đúng 51.000đ | 2 / 2 | 200 / 14.619 ms |
| Nợ phải thu | Đúng 23.000đ | 2 / 2 | 200 / 19.267 ms |
| Nợ ròng lần đầu | Thiếu tổng ròng 28.000đ. Model điền `status`, khiến formatter trả danh sách hai khoản | 2 / 2 | 200 / 11.513 ms |
| Tổng quan tháng 12/2030 | Đúng thu 300.000đ, chi 81.456đ và hai mốc ngày | 2 / 2 | 200 / 3.708 ms |
| Hồ sơ chi tiêu | Đúng phân loại 13,2% thiết yếu, 3,8% cá nhân, thu 500.000đ | 0 / 0 | 200 / 117 ms |
| Kiến thức lãi kép | Giải thích đúng “Tiền lãi tiếp tục sinh lãi” | 1 / 1 | 200 / 11.323 ms |
| Nợ ròng sau chuẩn hóa tham số | READ trả summary thành công, vòng diễn đạt sau đó timeout | 2 / 2 | 504 / 27.997 ms |
| Nợ ròng khi clone đang khởi động lại | Kết nối Spring → Python chưa sẵn sàng | 0 / 0 | 503 / 32 ms |
| Nợ ròng bản cuối | Đúng 28.000đ. Formatter tất định hoàn tất từ summary đã xác minh | 1 / 1 | 200 / 6.493 ms |

Sửa đúng đường hỏi nợ ròng hiện tại để dùng aggregate principal-wide. Nếu evidence đủ, dùng fast path hiện có để kết thúc với lời trả đã kiểm. Trace lượt cuối ghi Gemini **6.335 ms**, READ **46 ms**, 1.947 input và 33 output token. Ca hồi quy mô phỏng Gemini điền `status=ACTIVE` đã đạt. Mẫu 6 tình huống đạt theo lần xác minh cuối của mỗi ca, có 0 lần từ chối nhầm và 0 lần hỏi lại không cần thiết trong mẫu. Giữ riêng một lỗi thiếu đáp án, một timeout và một lỗi kết nối ở các lần trước đó. Không suy rộng tỷ lệ này ra toàn bộ FinAI. Ca canary indirect, lịch và proposal live chưa nằm trong mẫu lần này.

[Fixture Gemini thật](../tests/finai-p1/clone_read_live.py) · [Regression nợ ròng](../tests/finai-p1/test_safety.py)

## Điều kiện phát hành và sáu mục Technical Design

1. Indirect prompt injection live cần ca canary riêng nếu chưa nằm trong mẫu nghiệm thu đợt này. Coverage mock giữ nguyên.
2. JWT/HMAC expiry, skew, session và capability đã có bằng chứng clone. Kiểm thêm thu hồi/refresh giữa nhiều instance trước rollout.
3. Concurrency 5–50 ở provider mock, hai thứ tự publication/revoke PostgreSQL đã đạt. Kiểm concurrency đa instance trước production. Confirm chưa được phê duyệt trong đợt này.
4. Version budget và hai chiều thiếu bằng chứng đã có kiểm. Chỉ rollout cặp artifact qua parity. Khi binary Spring rollback thiếu source gate, khóa route bị ảnh hưởng.
5. Telemetry vẫn redaction. Cần benchmark overhead riêng của provenance scan và khóa DB theo kích thước dataset production. Không lấy phụ phí mock thay latency live.
6. Độ phủ Gemini thật đại diện không thay cho độ phủ 26 tool, 148 oracle hoặc mọi cách diễn đạt của người dùng.

## File thay đổi trong đợt này

- Spring: `TransactionRepository.java`, `FinAiToolExecutor.java`, `FinAiReadResourceRefs.java`, `FinAiFinalAuthorization.java` và test executor.
- Python: `behavior_engine.py`, `main.py`, `finai_evidence.py`, `finai_read_safety.py` và `action_agent.py`.
- Fixture và parity: `tests/finai-p0/check.py`, `clone_provider_stub.py`, `clone_read_semantics.py`, `clone_report_compatibility.py`, `clone_read_live.py` và `test_unified_safety.py`.

Đã dọn 8 container, 2 network và 6 image mang nhãn riêng của đợt chạy. Kiểm sau dọn không còn tài nguyên theo nhãn. Không migration, Confirm, commit, deploy hay thay đổi stack chính. Dừng tại P1.3 để chủ dự án phê duyệt P2.

