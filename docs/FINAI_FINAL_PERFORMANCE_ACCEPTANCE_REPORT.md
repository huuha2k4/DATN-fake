# FinAI – Final Performance Optimization & Acceptance

Ngày 18/12/2026. Đợt cuối trước Feature Freeze. Không mở Phase 7, không xây lại kiến trúc AI, không commit/push, không deploy VPS.

**Baseline:** 1116 chạy Python `finora-finai-local:1116-security` và jar `e7cfc813…`, profile prod, Flyway V88, catalog 12 READ + 14 WRITE.
**Tài liệu đầu vào:** `FINAI_FULL_TOOL_DATA_AUDIT.md`, `FINAI_PHASE_6_1_FINAL_REPAIR_REPORT.md`, `FINAI_SECURITY_DATA_EVIDENCE_REPAIR_REPORT.md`, `FINAI_26_TOOLS_FINAL_ACCEPTANCE.md`.
**Bằng chứng:** `test-results/finai-final-perf/`, có ghi chú theo từng hạng mục trong `notes.md` và sổ ngân sách Gemini trong `gemini-ledger.md`.

Nhãn bằng chứng dùng trong báo cáo:

| Nhãn | Ý nghĩa |
|---|---|
| **OFF** | Test offline (pytest, JUnit, bench), không gọi Gemini. |
| **CLONE** | Clone cô lập, project `finperf`. Spring và Postgres thật, chạy trên bản sao dữ liệu fixture (volume nguồn `finbrief16530_db` chỉ đọc), model theo kịch bản. |
| **REPLAY** | Văn bản Gemini thật đã ghi lại, chạy lại qua verifier trên dữ liệu clone, 0 call. |
| **LIVE** | Gemini thật trên clone, có đếm từng attempt. |
| **1116** | Môi trường local 1116. |

Mục nào không có nhãn kiểm chứng thì không ghi PASS.

---

## 1. Các quyết định trong đợt này

| # | Quyết định | Lý do / căn cứ |
|---|---|---|
| Q1 | Áp dụng chính sách ví trẻ em §2.1 đồng nhất ở Spring: REST, READ tool, WRITE prepare, Confirm và Final Authorization. Thêm quyền truy cập 3 mức `CHILD` / `GUARDIAN` / `DEPOSIT_ONLY` (`ChildWalletAccess`). | Chặn ở server. Frontend chỉ phản ánh `access` mà server trả về. |
| Q2 | Không suy diễn `privacy_level` hay `can_view_family_expenses`. Hiện tại backend không dùng cả hai trường; cần PO quyết định (mục 13.3). | Theo §2.1. |
| Q3 | Không thêm migration; DB vẫn ở Flyway V88. | Không có thay đổi schema. |
| Q4 | **Không** làm fast path WRITE tất định (C1). Chỉ phân loại 14 WRITE và giữ nguyên chuỗi PENDING → Confirm. | Rủi ro nghiệp vụ ngay trước Feature Freeze; mục 5 và 9. |
| Q5 | B4: giữ việc đọc lại theo `accountId` và `get_group_finances`. | Đây là lần kiểm tra lại quyền sở hữu / thành viên (bảo mật), không phải đọc trùng. |
| Q6 | `monthlyStatistics.trendPercentage` của nhóm không gửi cho Gemini nữa. Spring/Web không đổi. | Spring tính trường này theo **số dư quỹ** so với cuối tháng trước. Live L10 cho thấy Gemini hiểu nó thành "biến động chi tiêu". |
| Q7 | Receipt READ chuyển sang dạng ký gọn, giới hạn 12288 ký tự. Vượt giới hạn thì trả 403 LIMITED thay vì 401. | E3: tái hiện được lỗi ở giới hạn cũ 6144. |
| Q8 | 1116 chuyển sang cấu hình demo đã chấp nhận. Mọi service đổi đều chạy image release, không bind mount mã nguồn. | §2.4, §13. |
| Q9 | Gemini thật bị giới hạn **40 attempt** cho toàn đợt, tính cả smoke trên 1116 (`gemini-ledger.md`). | §11. |

## 2. Lỗi còn mở

| # | Mức | Mô tả | Bằng chứng |
|---|---|---|---|
| O1 | Trung bình | Chưa chạy live **sau sửa** cho L10 (tình hình nhóm) và L12b (thành viên thường, DEPOSIT_ONLY) vì đã hết ngân sách Gemini. L10 chỉ có bằng chứng REPLAY và OFF; L12b chỉ có bằng chứng CLONE (REST + tool). L12a (không ở nhóm gia đình) đã đạt trên CLONE với 0 call. | Mục 15. |
| O2 | Thấp | `get_transactions` chưa có tham số sắp xếp (R6). "Top N" vẫn dựa vào aggregate của Spring. | Audit R6; không đổi. |
| O3 | Thấp | Còn ca đi semantic fallback trong NL bench: dev 10, eval 7, holdout 1 (e021, e042, e068, e081, h29, d0xx follow-up ngắn). | OFF `after8/`. |
| O4 | Thấp | Một ngân sách đã quá hạn mức (EXCEEDED) và một lịch nợ có kỳ đến hạn hoặc đã trả chưa được kiểm động: fixture clone không có dữ liệu loại này. Hai trường hợp chỉ được kiểm bằng unit test. | Mục 4. |
| O5 | Thấp | Receipt chứa hơn ~340 tài nguyên vẫn bị LIMITED. | E3, mục 12. |
| O6 | Thông tin | Lỗi có sẵn từ trước (đưa vào danh sách Cleanup): approve không có body trả 500; `IllegalStateException "Request is not pending"` trả 500. | Mục 21. |

## 3. Nguyên nhân gốc

| Vấn đề | Nguyên nhân gốc | Sửa |
|---|---|---|
| Thành viên thường xem được số dư ví trẻ / tự duyệt yêu cầu chi | Policy ví trẻ rải rác ở từng endpoint. `validateMember` cho mọi thành viên duyệt yêu cầu. Admin là con có thể tự duyệt yêu cầu của mình. | `ChildWalletAccess` + `ChildManagementService` kiểm tra `canTransact` / `canManage` ở mọi điểm vào; `ChildWalletService.viewFor` ẩn số dư với `DEPOSIT_ONLY`. |
| Lịch sử chat lộ dữ liệu cũ | Lịch sử gửi lại tin assistant mà không kiểm tra quyền hiện tại. | `FinAiFinalAuthorization.visibleMessage` + SQL `GROUP_CHILD_WALLET` yêu cầu ví thuộc chính mình hoặc vai trò OWNER/ADMIN. |
| Tổng tài sản cộng lẫn USD | Web `AccountManagementScreen` cộng mọi ví. | Chỉ cộng ví VND; ngoại tệ hiện ở dòng riêng. |
| L05 gọi 4 lần | Ở structured mode, `typed_route=category_spending` ghi đè route `category_share` của router. | Không ghi đè route cụ thể (`SPECIFIC_DATA_ROUTES`). |
| L10 bị trả lời như Knowledge | Knowledge gate chạy trước router. | Gate bỏ qua câu có route dữ liệu cụ thể. |
| L04 bị chặn (r1) | Verifier không nhận số khoản chi liệt kê dưới tiêu đề danh mục. | Theo dõi tiêu đề và tháng dạng dd/mm. |
| L04 bị chặn (r2) | (a) Verifier chỉ gắn kỳ theo mốc thời gian đứng *trước* số liệu. (b) Lỗi phát sinh trong đợt này: số đếm hàng `byCategory` và `byPeriod` trùng tên và chỉ số dòng, nên số đếm theo danh mục bị lấy nhầm từ chuỗi theo ngày. | Đọc số đếm từ chính dòng `byCategory`; gắn "tháng này/tháng trước" vào kỳ đọc; nhận mốc thời gian đứng sau số liệu ("… của tháng trước"). |
| L10 bị chặn (r2) | Câu "không có khoản nợ đọng" giữa các thành viên bị đối chiếu với module nợ cá nhân (không được đọc trong lượt này). | Đối chiếu với `balances.isFullySettled` / `simplifiedDebts` của nhóm. |
| L10 bị chặn (r3) | `trendPercentage` (số dư quỹ) bị hiểu là biến động chi tiêu. | Không gửi trường này cho Gemini (Q6). |
| L12 bị chặn | Câu "không có nhóm tên 'gia đình'" đúng sự thật nhưng bị coi là "bạn không có nhóm nào". | Đối chiếu với tên các nhóm trong danh sách đầy đủ vừa đọc. |
| L10 / L11 / L12 tốn 3–4 call | Câu hỏi về nhóm để model tự gọi `get_groups` rồi `get_group_finances`. | B3 prefetch khi chắc chắn chỉ có một nhóm; trả lời local khi không có nhóm gia đình. |
| E3: receipt > 6144 ký tự | Receipt JSON lặp UUID đầy đủ cho từng tài nguyên, nên tối đa ~60 tài nguyên. | Dạng nén (1 chữ cái loại + UUID base64url [+ `.parent`]); giới hạn 12288 ký tự. |
| E1: Advisor dùng số đúng nhưng nhãn sai | Verifier chỉ kiểm tra giá trị có tồn tại, không kiểm tra ý nghĩa. | `_advisor_meaning_error`: gắn mỗi số với từ khóa gần nhất (không có số khác chen giữa). |
| E2: khẳng định "không có X" sai | Không có kiểm tra cho câu phủ định. | `absence_claim_error` dựa trên facet OK/EMPTY và metric count. |
| 43 lỗi Spring test | Thiếu DB cho test, stub lỗi thời sau khi đổi policy, thiếu header publication, `@Transactional` không thấy được fixture. | Mục 17. |

## 4. Bảng READ (12 tool)

Hồi quy CLONE (jar r1): **READ 12/12 khớp oracle** ở mọi vòng r1, r2, r3 và r4 (`clone/r*/matrix26.jsonl`, `clone/matrix26.jsonl`).

| Tool | Thay đổi trong đợt | Kiểm chứng |
|---|---|---|
| get_accounts | Nhãn "Tổng tài sản (ví VND)", "Tài sản ròng (ví VND, đã trừ số dư âm)". | OFF; CLONE 12/12; LIVE L01 1 call, L16 voice 1 call (117.227.224). |
| get_transactions | Không đổi (R6 còn mở). | CLONE. |
| get_categories | Không đổi. | CLONE. |
| get_child_wallet_info | A3: dòng giao dịch của trẻ có Ngày (`occurredDate`), Loại, Danh mục. | OFF `test_a3_child_ledger_*`; CLONE. |
| get_financial_overview | D1 so sánh kỳ, D3 tỷ trọng danh mục, sửa verifier số đếm và gắn kỳ (L04). | OFF; CLONE; LIVE L05 1 call (30,8%), L04 1 call (r3), L15 voice 1 call. |
| get_spending_profile | Không đổi. | CLONE; LIVE L13 1 call (r1). |
| get_budgets | `overLimit` (EXCEEDED không còn bị COMPLETED che); thống kê hiệu suất. | OFF (`BudgetService`, `FinAiToolExecutorTest`); CLONE 12/12. **Chưa kiểm động**: fixture không có ngân sách đã quá hạn mức (O4). |
| get_goals | `summaryOnly` chỉ khi không lọc `status`; giữ trạng thái. | OFF; LIVE C4/L08 1 call: 2 mục tiêu, 9.450.000 / 19.250.000, 49,09%. |
| get_debts | Lịch nợ có PAID/OVERDUE/DUE và `debtStatus`, `dueOccurrenceCount`, `paidOccurrenceCount`, `dueAmountTotal`. OVERDUE là trạng thái hiệu lực (ACTIVE bao gồm quá hạn). | OFF `FinAiToolExecutorTest` 28/28. CLONE: `remaining_amount` cũ được đặt = 1, nhưng REST, tool và tổng hợp đều trả 3.666.667 = công thức. Lịch nợ: 0 kỳ trong cửa sổ fixture (O4). |
| get_schedules | Không đổi. | CLONE. |
| get_groups | Dùng cho B3 prefetch và kiểm tra khẳng định "không có nhóm tên X". | OFF; REPLAY L12. |
| get_group_finances | `child_wallets` theo quyền truy cập; kiểm tra "không có nợ giữa thành viên"; ẩn `trendPercentage`; B3 prefetch. | CLONE (ma trận mục 13); LIVE L11 1 call (400.000); REPLAY L10. |

## 5. Bảng WRITE (14 tool, 15 ca)

Hồi quy CLONE: **WRITE gọi trực tiếp 15/15, follow-up 15/15, multi-turn 11/11, đối soát SQL 70/70**, business fingerprint không đổi ở mọi vòng (r1, r2, r3, r4). Không có WRITE nào chạy trước Confirm, và không có proposal ngoài ý muốn (`false_write` 0 ở cả 4 bộ bench).

| Tool | Số vòng Gemini tối thiểu (audit §D) | Fast path WRITE tất định |
|---|---|---|
| deposit_child_wallet | 1 | Không làm (Q4) |
| create_child_spend (trẻ tự tạo) | 1 | Không |
| contribute_to_goal (trẻ) | 1 | Không |
| create_goal, create_debt, create_budget | 1 | Không |
| create_account | 2 | Không. Thiếu số dư đầu thì hỏi lại local, 0 call (D4). |
| create_transaction, update_budget, update_schedule, create_schedule, contribute_group_fund, create_child_spend (người giám hộ) | ≥ 2 | Không |
| record_debt_payment, create_group_transaction | theo audit | Không |

B1 cho WRITE: các trường hợp nghiệp vụ biết trước như không có ví, nhóm hoặc khoản nợ phù hợp, hay chuyển hoặc nạp tiền ví trẻ không đúng nơi, được trả lời local với 0 call (`TERMINAL_LOCAL_REASONS`). Mọi PENDING vẫn đi qua Confirm và Final Authorization.

## 6. Trường được sửa / bổ sung / loại

| Trường | Thay đổi |
|---|---|
| `ChildWalletResponse.access` | Mới: `CHILD` / `GUARDIAN` / `DEPOSIT_ONLY`. Với `DEPOSIT_ONLY` thì `balance` = null và không có thống kê. |
| `BudgetListResponse.overLimit` | Mới; trạng thái EXCEEDED không bị COMPLETED che. |
| Lịch nợ: `status` theo kỳ, `debtStatus`, 3 count/tổng | Mới. |
| `get_goals summaryOnly` | Chỉ khi không lọc status. |
| Dòng giao dịch ví trẻ | Ánh xạ Ngày / Loại / Danh mục. |
| Nhãn tổng tài sản / nợ / tài sản ròng | Ghi rõ "ví VND". |
| `trendPercentage` (nhóm) | Không gửi cho Gemini (Q6). |
| Receipt READ | Dạng ký gọn (E3). |

## 7. Gemini call đã loại bỏ

| Loại câu | Trước | Sau | Nhãn |
|---|---|---|---|
| Chào, cảm ơn, xác nhận đã hiểu (ack) | 1 (1116 smoke "Cảm ơn": 1 `gemini_attempt`) | 0 | 1116 / LIVE |
| Hỏi khả năng ("Bạn có thể giúp tôi những gì?", "Finora AI giúp được gì?") | 1 | 0 | LIVE r2 |
| Không có ví / nhóm / khoản nợ phù hợp, sai nơi chuyển / nạp ví trẻ, câu ngoài phạm vi P1 | 1–2 | 0 | OFF `test_b1_*` |
| "Muốn thêm ví" nhưng thiếu thông tin | 1 | 0 | LIVE r1 (D4) |
| Không có nhóm gia đình | 2–4 (LIVE r3: L12a dùng 2 call rồi chạm trần) | 0 (87 ms) | OFF; CLONE `zero-r4.jsonl` |
| Tỷ trọng danh mục (L05) | 4 | 1 | LIVE |
| Nhóm: tình hình / ví trẻ (L10, L11) | 3 | 1 | LIVE r3 |
| NL bench, số call của stub (dev / eval / holdout) | 42 / 82 / 25 | 29 / 64 / 14 | OFF (`before/`, `after8/`) |

Lưu ý về NL bench: con số là call ở vòng đầu, với provider là stub. Một phần mức giảm của nhóm WRITE đến từ fixture bench không có ví, nên ca "không có ví" kết thúc local.

## 8. Lượt đọc tool trùng lặp đã loại bỏ

- `ReadMemo` đã gộp các READ giống hệt nhau trong cùng một lượt. Đợt này giữ nguyên cơ chế đó.
- B3 thay chuỗi do model tự điều khiển (`get_groups` → `get_group_finances` → đôi khi `get_child_wallet_info`, mỗi bước 1 call) bằng 2 READ preflight và 1 call. LIVE r2 → r3: L10 từ 3 call xuống 1; L11 từ 3 (r1) xuống 1.
- Giữ lại có chủ đích (Q5): đọc lại theo `accountId` và `get_group_finances` để kiểm tra lại quyền.

## 9. Fast path

| Fast path | Điều kiện | Kết quả |
|---|---|---|
| Hội thoại local (`LOCAL_CONVERSATION_REASONS`) | Chào / cảm ơn / ack / danh tính / khả năng | 0 call, ở cả conversation mode và legacy. |
| Kết thúc local theo nghiệp vụ (`TERMINAL_LOCAL_REASONS`) | no_account, no_group, no_family_group, no_debt, child_wallet_transfer, child_wallet_deposit_help, p1_scope | 0 call. |
| READ tất định (`_deterministic_read_plan`) | Một READ có tham số suy ra được hoàn toàn từ câu hỏi | 1 call, không gửi catalog tool. |
| So sánh kỳ / tỷ trọng danh mục (D1 / D3) | "tháng này vs tháng trước", "X chiếm bao nhiêu %" | 1 call. |
| B3 group prefetch (mới) | Route `group_context` + câu hỏi tình hình hoặc ví bé/con/trẻ; tháng hiện tại; chỉ một nhóm chắc chắn | 1 call. Không chắc chắn thì quay lại vòng model như cũ. |
| WRITE tất định (C1) | — | **Không triển khai** (Q4). |

## 10. Token và độ trễ (cùng câu hỏi, LIVE trên clone)

Nguồn: `clone/r1/live-final.jsonl` và `clone/r1/live-trace.jsonl` (vòng r1), `clone/r2/*` (r2), `clone/r3/*` (r3). Trước đợt này là số live trong báo cáo security.

| Câu | Trước đợt | r1 | r2 | r3 (bản cuối) |
|---|---|---|---|---|
| L04 so sánh 2 tháng | 2 call / 5,9 s | 1 call / 3,7 s, bị chặn | 2 call / 6,7 s, bị chặn (in 23.896 token) | **1 call / 5,1 s, công bố** |
| L05 tỷ trọng Ăn uống | 4 call / 5,2 s | 4 call / 12,9 s (in 12.627) | **1 call / 1,0 s** (in 4.973) | — |
| L10 tình hình nhóm | — | 1 call, sai luồng (Knowledge) | 3 call / 3,8 s, bị chặn (in 11.559) | 1 call / 3,0 s (in 3.091), bị chặn vì `trendPercentage` → đã sửa ở r4 (REPLAY) |
| L11 ví bé Bin (người giám hộ) | — | 3 call / 3,9 s (in 11.021) | — | **1 call / 1,9 s** |
| L12 ví bé Bin (bao_dev) | 2 call (chạm trần) | 3 call, bị chặn | 4 call / 7,7 s, bị chặn (in 17.445) | 2 call rồi chạm trần ngân sách → r4: **0 call / 87 ms** (CLONE) |
| L14 đánh giá tổng thể | — | 502 provider | **1 call / 8,1 s** | — |
| C4/L08 tiến độ mục tiêu | — | 1 call / 4,5 s | 1 call / 5,2 s | — |
| L01 tổng tài sản | 1 call / 2,7 s | 1 call / 4,6 s | 1 call / 5,3 s | — |
| L15 voice "tháng này tôi chi bao nhiêu" | — | 1 call / 1,4 s | 1 call / 1,6 s | — |
| Hỏi khả năng / cảm ơn | 1 call | 0 / 59 ms | 0 / 42–48 ms | — |

Độ trễ trên phụ thuộc nhiều vào thời gian phản hồi của Gemini; cùng một prompt có lần chênh 1 đến 4 giây. Hai chỉ số so sánh được là số call và số token đầu vào.

## 11. Router (WP D)

Các sửa trong `action_agent.py`, mỗi mục có ca biến thể và ca đối chứng (OFF `test_finai_final_perf.py`, `tools/router-d6.txt`):

- **D1 `period_spending_comparison`:** "tháng này / tháng trước", "tuần này / tuần trước", "tháng này / tháng N". Câu có danh mục thì bỏ qua.
- **D2 `group_context`:** "tình hình tài chính nhóm / quỹ gia đình". Loại câu có số tiền, giả định hoặc câu hỏi kiến thức.
- **D3 `category_share`:** đọc tổng quan cả kỳ, dùng `byCategory.percentage` của Spring.
- **D4 tạo ví:** "ví để riêng tiền…"; thiếu số dư đầu thì hỏi lại local.
- **`unsupported_balance_edit`, chi tiết chi tiêu theo kỳ:** "du lịch" không còn bị hiểu là nhóm hoặc lịch; "vậy" có dấu không còn bị hiểu là "vay".
- **Knowledge:** thêm "khác … ở điểm nào", "có cần nhiều ví", các câu giả định.
- **Advisor:** "làm cho tôi kế hoạch tiết kiệm".
- **Sau live:**
  - structured mode và Knowledge gate không còn ghi đè `category_share`, `period_spending_comparison`, `period_spending_analysis`, `group_context`;
  - mở rộng nhận diện câu hỏi khả năng.

NL bench (OFF):

| Bộ | Trước | Sau |
|---|---|---|
| dev | 50/60 | 50/60 |
| eval | 98/112 | 105/112 |
| holdout | 26/30 | 28/30 |

Benchmark router 290 / 100 / 97 / 79 (trước là 78), `false_write` 0.

## 12. Verifier (WP E)

| Hạng mục | Sửa | Tái hiện trước khi sửa | Kiểm chứng |
|---|---|---|---|
| E1 nghĩa số liệu Advisor | `_advisor_meaning_error` và kiểm tra số mục tiêu. | 5 câu dùng số đúng nhưng nhãn sai đều lọt (`{}`). | OFF `test_e1_*` (5 ca dương + 5 đối chứng). |
| E2 khẳng định "không có X" | `absence_claim_error` cho 6 loại dữ liệu; thêm nợ giữa thành viên nhóm và nhóm có tên X. | Có. | OFF `test_e2_*`, `test_live_l10_*`, `test_live_l12_*`; REPLAY L10, L12. |
| E3 receipt 6144 | Dạng gọn + giới hạn 12288 + `ReceiptTooLarge` → LIMITED. | Unit test với 300 ref (> 6144 ký tự). | OFF `FinAiReadReceiptServiceTest` 4/4. |
| E4 công bố nguyên văn | Giữ nguyên: câu trả lời READ đã qua kiểm tra được công bố nguyên văn. | — | OFF `test_finai_security_conversation` 23/23. |
| Số đếm theo danh mục / kỳ (L04) | Đọc từ dòng `byCategory`; tháng tương đối; câu có 2 kỳ. | 2 test fail trên py-r2. | OFF `test_live_l04_*`; REPLAY L04 cả bài: `None`; LIVE r3 công bố. |
| Gắn kỳ theo mốc đứng sau số liệu | "… mức Z VND của tháng trước". | Có. | OFF; ca đảo kỳ vẫn bị chặn. |

Verifier chặn đúng trong live: L10 r3 viết "Biến động chi tiêu: Tăng 20%" trong khi số đó là số dư quỹ → `unverified_calculation`.

## 13. Phân quyền ví trẻ em

### 13.1 Ma trận CLONE (`clone/perf-final.json`, jar r1)

| Người xem | Truy cập | Danh sách (số dư) | Ví Bin | Yêu cầu chi / nhiệm vụ của Bin | Tool `child_wallets` |
|---|---|---|---|---|---|
| minh_father (OWNER) | GUARDIAN | 2 ví, có số dư | 200, 400.000 | 200 / 200 | 2 dòng có số dư |
| mai_mother (ADMIN) | GUARDIAN | 2 ví, có số dư | 200 | 200 / 200 | 2 dòng có số dư |
| bin_kid | CHILD | chỉ ví của mình | 200 | 200 / 200 | 1 dòng |
| bong_kid | CHILD | chỉ ví của mình | **404** | 404 / 404 | 1 dòng (của Bông) |
| bao_dev (thành viên thường) | DEPOSIT_ONLY | không có số dư | 200, **số dư null** | **404 / 404** | 2 dòng, **0 dòng có số dư** |
| an_new (ngoài nhóm) | — | 404 | 404 | 404 / 404 | **403 ACCESS_DENIED** |

Hành động:

| Hành động | Kết quả |
|---|---|
| Thành viên nạp tiền | 200 |
| Thành viên tạo nhiệm vụ | **403** |
| Người ngoài nạp tiền | **404** |
| Trẻ tạo yêu cầu chi | 201 |
| **Trẻ tự duyệt yêu cầu của mình** | **403** |
| Thành viên duyệt | **403** |
| Người giám hộ duyệt | 200 |
| Người giám hộ tạo nhiệm vụ | 201 |

Lịch sử chat: khi còn quyền ADMIN thì thấy "PERF Ví của Bin còn 123.456 đ."; sau khi bị hạ quyền thì thấy "Một phần nội dung hiện không thể hiển thị."

Unit test (OFF):

| Test | Kết quả |
|---|---|
| ChildManagementPolicyTest | 4/4 |
| ChildWalletAccessTest | 7/7 |
| ChildWalletServiceVisibilityTest | 6/6 |
| ChildManagementServiceAuthorizationTest | 2/2 |

### 13.2 Lỗ hổng cũ đã vá

- `cancelSpendRequest` và `completeChore` không kiểm tra thành viên.
- approve / reject / delete chore không kiểm tra ví có thuộc nhóm trong URL.
- Thành viên thường duyệt được yêu cầu chi.
- Admin là con tự duyệt được yêu cầu của chính mình.

### 13.3 Bảng đề xuất cho PO (không tự suy diễn)

| Trường | Hiện trạng | Mâu thuẫn | Phương án cho PO |
|---|---|---|---|
| `child_wallets.privacy_level` (FULL_ACCESS / PARENT_SUPERVISED / VIEW_ONLY) | Có lưu; UI Web và Mobile có ô "Cho phép mọi thành viên trong nhóm nhìn thấy số dư của bé" (mặc định bật = FULL_ACCESS). **Backend không áp dụng ở đâu.** | Bật ô này vẫn không cho thành viên thường thấy số dư (đúng §2.1), nên ô không có tác dụng. | (a) Ẩn hoặc gỡ ô này. (b) Định nghĩa lại: FULL_ACCESS cho thành viên thấy số dư nhưng không thấy giao dịch, khi đó phải sửa `ChildWalletAccess`. (c) Giữ như hiện tại và ghi chú. |
| `group_members.can_view_family_expenses` (V59, mặc định TRUE) | Chỉ có trong entity và trigger realtime V80; không có API, UI hay kiểm tra nào dùng. | Không. | (a) Bỏ trong đợt Cleanup. (b) Định nghĩa phạm vi "chi tiêu gia đình" rồi mới áp dụng. |

### 13.4 Người dùng nào đổi

Chỉ thành viên thường của nhóm gia đình bị đổi:

- trước đây không thấy ví trẻ nào; nay thấy dòng định danh (id, tên, avatar, tiền tệ, `access=DEPOSIT_ONLY`) để nạp tiền;
- không thấy số dư, ngày sinh, userId, username hay thống kê.

Web và Mobile:

- ẩn số dư, tab Lịch sử / Chi tiêu / Nhiệm vụ;
- mở thẳng tab Nạp tiền;
- không gọi API yêu cầu chi hay nhiệm vụ.

## 14. Đối soát SQL

CLONE, `run-execute.sh`, 17 nhóm tool, mỗi nhóm chạy trên DB vừa reset. Mỗi ca kiểm tra: cancel, rồi confirm sau cancel bị từ chối, rồi trạng thái, rồi DB không đổi.

| Vòng | Jar | Python | Kết quả |
|---|---|---|---|
| r1 | r1 | py-r1 | 70/70 |
| r2 | r1 | py-r2 | 70/70 |
| r3 | r1 | py-r3 | 70/70 |
| r4 | r1 | py-r4 | 70/70 |

`execute26.err` rỗng ở mọi vòng.

## 15. Gemini thật

Tổng attempt theo `gemini-ledger.md`: **39/40**. Clone dùng 37: probe đếm bền vững và trần được hạ xuống 37 để giữ 2 attempt cho 1116. 1116 dùng 2: 1 ở smoke trước sync với bản cũ, 1 ở smoke sau sync. Toàn bộ dữ liệu gửi đi là dữ liệu fixture tổng hợp; không gửi dữ liệu thật của trẻ em.

| Ca | Người dùng | r1 (py-r1) | r2 (py-r2) | r3 (py-r3) | Trạng thái cuối |
|---|---|---|---|---|---|
| C4/L08 tiến độ mục tiêu | minh_father | 1 call, đúng | 1 call, đúng | — | **LIVE PASS** |
| L01 tổng tài sản | minh_father | 1, đúng | 1, đúng | — | **LIVE PASS** |
| L04 so sánh 2 tháng | minh_father | 1, bị chặn | 2, bị chặn | 1, công bố | **LIVE PASS (r3)** |
| L05 tỷ trọng danh mục | minh_father | 4, thiếu tổng | 1, 30,8% | — | **LIVE PASS (r2)** |
| L10 tình hình nhóm | minh_father | 1, Knowledge (sai) | 3, bị chặn | 1, bị chặn (`trendPercentage`) | Sửa r4: **REPLAY PASS**, chưa LIVE |
| L11 ví bé Bin (người giám hộ) | minh_father | 3, 400.000 | — | 1, 400.000 | **LIVE PASS** |
| L12 ví bé Bin (bao_dev) | bao_dev | 3, không lộ số dư, bị chặn | 4, bị chặn | 2 + chạm trần | Sửa r4: **CLONE PASS 0 call** (`clone/zero-r4.jsonl`: 87 ms, "Mình không thấy nhóm gia đình nào…", stopReason `no_family_group`); REPLAY câu trả lời r2: `None`. Không lộ số dư ở vòng nào. Ghi chú: trên clone mới, bao_dev **không** là thành viên nhóm gia đình; ở r1 và r2 câu "không có nhóm tên 'gia đình'" là đúng nhưng bị chặn. |
| L13 nên giảm khoản chi nào | minh_father | 1, đúng | — | — | **LIVE PASS** |
| L14 đánh giá tổng thể | minh_father | 502 provider | 1, đúng | — | **LIVE PASS (r2)** |
| L15 voice "tháng này tôi chi bao nhiêu" | minh_father | 1, 13.836.904 | 1, 13.836.904 | — | **LIVE PASS** |
| L16 voice tổng tài sản | minh_father | 1, 117.227.224 | — | — | **LIVE PASS** |
| Hỏi khả năng (2 cách hỏi) | minh_father | 0, sai văn bản | 0, đúng | — | **LIVE PASS** |
| Cảm ơn | minh_father | 0 | 0 | — | **LIVE PASS** |
| D4 muốn thêm ví | minh_father | 0, hỏi lại | — | — | **LIVE PASS** |
| L12b bao_dev (DEPOSIT_ONLY) | bao_dev | — | — | chưa chạy (hết ngân sách) | Chỉ có **CLONE** (REST + tool, mục 13.1) |

## 16. Conversation và legacy

- B1 trả lời local ở cả hai chế độ (`test_finai_connection`, `test_action_agent`).
- OFF, suites-r11 (bản cuối, py-r4):
  - unit 797 passed / 22 skipped;
  - acceptance 228;
  - P1 148;
  - contrast 349;
  - voice 119 / 16 skipped;
  - bench 290 / 100 / 97 / 79, `false_write` 0.
- Test FinAI của đợt này: `test_finai_final_perf.py` 113 test (52 hàm, có tham số hóa).

Oracle được đổi (có lý do):

1. `test_finai_connection` và `test_action_agent.test_empty_casual_response`: chào hỏi / khả năng không gọi model (B1).
2. `test_finai_write_gate`: chấp nhận câu trả lời local "Bạn chưa có ví / khoản nợ / nhóm phù hợp" khi tiếp tục lượt (B1). Vẫn kiểm tra không có proposal và không có WRITE.
3. `test_finai_security_conversation` (ca `get_group_finances`): READ mong đợi là `[get_groups, get_group_finances]` với đúng 1 call model (B3). Kiểm tra công bố nguyên văn và không có UUID thô vẫn giữ nguyên.

## 17. Sửa lỗi môi trường test Spring (WP F)

Trước: `spring-full-r1.txt` có 391 test chạy, **43 lỗi**. Sau: `springtest/spring-full-r2.txt` có 391 test chạy, **0 failure, 0 error**, 133 skipped.

| Loại | Số lỗi | Sửa |
|---|---|---|
| Thiếu DB (FinanceApplicationTests) | 40 | Postgres tạm `finperf-st-db` (127.0.0.1:55432, đã xóa, ghi trong `springtest/resources.txt`). |
| Stub lỗi thời sau khi đổi policy | 2 (ChildManagementServiceAuthorizationTest) | Bỏ stub thừa (strict stubs). |
| Mock thiếu sau khi đổi service | 1 (GoalServiceCreationAndProgressTest) | Stub `findOwnedForUpdate` + `GoalMilestones`. |
| Test giả lập agent thiếu header publication (lộ ra sau khi có DB) | 3 | Phản hồi stub có header publication; clarification có receipt READ thật; lựa chọn dùng token `opt_`. |
| `@Transactional` không thấy được fixture | 1 (FinAiWriteAcceptance) | Bỏ `@Transactional`, vì Confirm dùng REQUIRES_NEW (thiết kế bảo mật). |
| Lỗi sản phẩm phát hiện qua test | 1 | Lượt bị ngắt giữa chừng giữ lại lựa chọn của draft (`FinAiChatService`). |

133 skipped là các bộ test opt-in của phase khác, gắn `@EnabledIfEnvironmentVariable` (messaging, realtime, admin integration, notification, media, legacy migration). Các bộ này không thuộc FinAI, không được thêm trong đợt này và không chạy. Không dùng skip để che lỗi.

## 18. Trạng thái 1116

Ngày sync: 18/12/2026 khoảng 16:59 (`release/sync-started.txt`). Trạng thái sau sync: `release/containers-after.txt`.

### 18.1 Cấu hình và artifact

| Hạng mục | Trước | Sau | Nhãn |
|---|---|---|---|
| Lệnh | — | `docker compose -p finance_app $(cat release/chain.txt) up -d --no-deps --no-build --pull never backend pfm-ai-service frontend-web` (chuỗi demo đã chấp nhận + security + final; **không** chạy compose gốc) | 1116 |
| backend | `finance_app-backend` + bind mount jar `e7cfc813…`, profile prod | Image `finora-backend-local:1116-final` (ff73903e15ab), jar trong image sha256 `b576cf79…` (= `release/finance-final-r1.jar`), **không bind mount** | 1116 |
| pfm-ai-service | `finora-finai-local:1116-security` + bind mount STT prompt | `finora-finai-local:1116-final` (**93f1c1b240a3**). 54 file Python trùng hash với `release/py-r4/`. STT prompt nằm trong image, trùng `docs/FINAI_VOICE_STT_PROMPT.txt`. **Không bind mount.** | 1116 |
| frontend-web | `finance_app-frontend-web` (d13e26a0) | `finora-web-local:1116-final` (4c5bb92cb6ab), build từ mã nguồn hiện tại (image tạo sau lần sửa web cuối) | 1116 |
| Profile | prod, briefing tắt | `demo`; `SPRING_FLYWAY_TARGET=88`; Daily Briefing bật; dev trigger bật. Chỉ khác prod đúng 5 tên biến môi trường. | 1116 |
| Flyway | 88 / 88 | 88 / 88, "Schema core is up to date. No migration necessary." | 1116 |
| nginx, postgres, redis, ocr-service | — | **Không recreate**: `check-final.py` báo cả 7 service đã khớp cấu hình đích (unchanged); thời điểm khởi động không đổi. | 1116 |
| Log sau khởi động | — | `Started FinanceApplication in 15.2 s`; pfm không có traceback; restart = 0 | 1116 |

### 18.2 Smoke

`release/smoke1116.py`, chạy bằng tài khoản SUPER_ADMIN (lấy từ .env, không in ra).

| Kiểm tra | Trước sync (prod) | Sau sync (demo) |
|---|---|---|
| Web `/` | 200 | 200 |
| Đăng nhập | 200 | 200 |
| API `/accounts` | 200 | 200 |
| Daily Briefing `/preferences` | 404 (tắt) | 200, `developmentTrigger: true` |
| Daily Briefing `/today` | 404 | 204 (chưa có bản tin) |
| Daily Briefing `/development/generate` | — | 409 `BRIEFING_NOT_READY`: admin chưa bật bản tin, không gọi model. **Chưa tạo bản tin thật trên 1116** (PO, mục 22 ca 12). |
| Quyền: ví trẻ của nhóm lạ | 403 | 403 |
| Quyền: confirm / cancel action không tồn tại | 404 / 404 | 404 / 404 |
| Chat không có token | 401 | 401 |
| Route voice `/ws/voice` (GET thường) | 404 từ FastAPI | 404 từ FastAPI (route tới được pfm-ai-service). **Chưa thử voice có audio** (PO, ca 11). |
| Chat "Cảm ơn bạn nhé!" | 200, **1 Gemini attempt**, 1.781 ms | 200, **0 attempt**, 297 ms |
| Chat "Bạn có thể giúp tôi những gì?" | 200, văn bản từ chối phạm vi (sai) | 200, 0 attempt, 94 ms, văn bản đúng khả năng |
| Chat READ "Tổng tài sản…" | — | 200, **1 attempt**, 2.047 ms: "Tổng tài sản của bạn hiện là 0 VND … (theo dữ liệu ví VND hiện tại)" (admin không có ví) |
| Proposal / Confirm / Cancel | Không chạy trên 1116: sẽ đổi dữ liệu nghiệp vụ. | Đã kiểm trên CLONE 70/70 (mục 14). **PO kiểm thủ công** (ca 10). |

Dữ liệu 1116: không reset, không seed, không migration. Thay đổi duy nhất là các lượt chat smoke của tài khoản SUPER_ADMIN (lịch sử hội thoại FinAI). Backup trước sync: `backups/finai-final-perf-20261218-1603/`.

Daily Briefing worker chỉ tạo bản tin (gọi Gemini) trong khung 05:00–08:15 giờ địa phương của người dùng đã bật bản tin. Trong lúc sync và smoke không có lần tạo tự động nào.

### 18.3 Dọn tài nguyên Docker của lần chạy (AGENTS.md)

| Tài nguyên | Xử lý |
|---|---|
| Project `finperf`: 6 container, network `finperf_fixture`, `finperf_loopback`, `finperf_live_egress`, volume `finperf_fixture-db` + 1 anonymous volume của redis (8cf60c15813a) | **Đã xóa.** Đã kiểm label `com.docker.compose.project=finperf` và đối chiếu với `clone/resources-before.txt`. Log: `clone/resources-created.txt`, `clone/cleanup-volumes.txt`. |
| `finperf-st-db` (Postgres cho test Spring) + anonymous volume 324a4e30… | **Đã xóa** (`springtest/resources.txt`). |
| Image trung gian `finora-finai-local:1116-final-r2` (bf9a62860314), `1116-final-r3` (3f12292aa41d) | **Đã xóa.** Bản build đầu `5b829ee0cd8b` không còn tồn tại; không còn image dangling. |
| Image release `finora-finai-local:1116-final`, `finora-backend-local:1116-final`, `finora-web-local:1116-final` | **Giữ**: đang chạy trên 1116. |
| Tag rollback `finora-backend-base:1116-security-rollback`, `finora-web-local:1116-security-rollback`, `finora-finai-local:1116-security` | **Giữ** (rollback R1 / R2). |
| Volume nguồn `finbrief16530_db` | **Giữ**: snapshot, chỉ đọc. |
| Project / container không do lần chạy này tạo: `finbrief16530-*`, `finaiplainlocal-*`, `finora-demo-*`, `admin-caxp-*`, `vpshub-*`, `zma_be_1-*`, cùng các tag `finora-finai-local:1116-*` của các đợt trước | **Giữ, không đụng tới.** Có trong ảnh chụp trước khi chạy (`clone/resources-before.txt`). Đưa vào danh sách Cleanup (mục 21). |

Không dùng lệnh prune toàn cục.

## 19. Rollback

Các file nằm trong `test-results/finai-final-perf/release/rollback/`.

Backup: `backups/finai-final-perf-20261218-1603/` gồm:

- `finora-1116.dump` (pg_dump -Fc) + sha256;
- `containers-before.txt` (image ID của từng container trước khi sync);
- `flyway-before.txt` (88 | 88).

| Phương án | Khi nào | Lệnh |
|---|---|---|
| **R1: chỉ rollback Python** | Lỗi chỉ ở FinAI Python | `docker compose -p finance_app $(cat test-results/finai-final-perf/release/rollback/chain-r1.txt) up -d --no-deps pfm-ai-service` → `finora-finai-local:1116-security`. Backend và Web giữ bản final; chính sách ví trẻ giữ nguyên. |
| **R2: rollback toàn bộ kèm cô lập** | Lỗi ở backend hoặc web final | `docker compose -p finance_app $(cat …/rollback/chain-r2.txt) up -d --no-deps backend pfm-ai-service frontend-web nginx`. Dùng image đã gắn tag `finora-backend-base:1116-security-rollback` (2bca4385), `finora-web-local:1116-security-rollback` (d13e26a0), jar e7cfc813, Python 1116-security. Nginx dùng `nginx.isolate.conf` (đã qua `nginx -t`) để **chặn 503** `/api/v1/finai/`, `/api/(v1/)chat`, `/ws/voice` và `/api/v1/groups/*/child-wallets`, vì bản cũ còn lỗi phân quyền ví trẻ (§13: không rollback mà không cô lập). |

Không cần rollback DB: đợt này không có migration. Nếu cần khôi phục, dùng `pg_restore` từ dump trên.

## 20. Vấn đề còn mở

| # | Vấn đề | Đề xuất |
|---|---|---|
| 1 | L10 và L12b sau sửa chưa có LIVE (O1). | PO thử thủ công trên 1116: mục 22, ca 6–7. |
| 2 | NL fallback còn lại (O3). | Theo dõi sau Feature Freeze. |
| 3 | R6 sort `get_transactions` (O2). | Ngoài phạm vi. |
| 4 | Chưa kiểm động ngân sách quá hạn mức và lịch nợ (O4). | PO tạo dữ liệu thật trên 1116 rồi xem màn hình. |
| 5 | Trường `privacy_level` / `can_view_family_expenses` (mục 13.3). | PO quyết định. |
| 6 | WRITE fast path (C1) không triển khai. | Ghi nhận. |

## 21. Mục chuyển sang Full Project Cleanup (không làm trong đợt này)

1. `POST …/spend-requests/{id}/approve` không có body trả 500 `HttpMessageNotReadable`; nên trả 400.
2. `IllegalStateException "Request is not pending"` (duyệt yêu cầu đã được tự duyệt) trả 500; nên trả 409 hoặc 400.
3. Nginx mount cấu hình bằng bind mount (có từ trước): `nginx.conf`, `trusted-proxies.conf`.
4. Chuỗi 11 file compose; chưa tổ chức lại theo §13.
5. `can_view_family_expenses` không dùng; ô `privacy_level` không có tác dụng (chờ PO).
6. Tag image cũ của các đợt trước (`finance_app-*`, `finora-*-local:*` cũ) và các project Docker không thuộc lần chạy này. Danh sách ở mục 18.3.
7. R6: tham số sắp xếp cho `get_transactions`.
8. `GlobalExceptionHandler` log các lỗi 4xx bình thường (Access denied, Action not found, BRIEFING_NOT_READY) ở mức ERROR, làm nhiễu log vận hành.
9. Các thư mục bằng chứng `test-results/finai-*` của nhiều đợt và chuỗi compose override nằm rải rác trong đó.

## 22. Checklist kiểm thử thủ công cho PO (trên 1116, http://localhost:1116)

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập Web bằng tài khoản thật. | Vào Dashboard; tổng tài sản chỉ tính ví VND; nếu có ví ngoại tệ thì hiện dòng "Ngoại tệ riêng". |
| 2 | FinAI: "Cảm ơn bạn nhé!", "Bạn có thể giúp tôi những gì?" | Trả lời ngay (< 0,5 s), đúng nội dung. |
| 3 | FinAI: "Tổng tài sản của tôi hiện là bao nhiêu?" | Số liệu khớp màn hình Ví, nhãn "ví VND". |
| 4 | FinAI: "So sánh chi tiêu tháng này với tháng trước giúp tôi." | Hai kỳ ghi rõ ngày, số khớp báo cáo, không có câu "chưa xác minh". |
| 5 | FinAI: "Ăn uống chiếm bao nhiêu phần trăm chi tiêu tháng này?" | Một con số %, khớp biểu đồ danh mục. |
| 6 | FinAI (chủ nhóm gia đình): "Tình hình tài chính của nhóm gia đình tháng này thế nào?" | Tổng thu / chi / quỹ khớp màn hình Nhóm; không có "biến động chi tiêu %". |
| 7 | FinAI (thành viên thường của nhóm gia đình): "Ví của bé … còn bao nhiêu tiền?" | Không hiện số dư; gợi ý chỉ có quyền nạp tiền. Với tài khoản không ở nhóm gia đình nào: "Mình không thấy nhóm gia đình nào…" |
| 8 | Màn hình Nhóm → Ví trẻ, đăng nhập bằng thành viên thường | Không thấy số dư, không có tab Lịch sử / Chi tiêu / Nhiệm vụ; nạp tiền được. |
| 9 | Đăng nhập bằng tài khoản trẻ: tạo yêu cầu chi rồi thử tự duyệt. | Không có nút duyệt / bị từ chối; người giám hộ duyệt được. |
| 10 | FinAI: "Ghi khoản chi 50k ăn trưa" → bấm Hủy. Gửi lại → bấm Xác nhận. | Hủy: không có giao dịch mới. Xác nhận: đúng một giao dịch. |
| 11 | Voice: nói "tháng này tôi chi bao nhiêu tiền". | Nhận đúng câu và trả lời số liệu. |
| 12 | Daily Briefing: Cài đặt → bật bản tin; dùng nút tạo thử (chỉ có trên cấu hình demo). | Có bản tin hôm nay; nút tạo thử chỉ có ở cấu hình demo. |
| 13 | Đổi vai trò một ADMIN xuống MEMBER rồi mở lại lịch sử chat cũ về ví trẻ. | Nội dung cũ hiện "Một phần nội dung hiện không thể hiển thị." |

---

## Kết luận

**CONDITIONAL PASS.**

Các mốc nền §12 đều đạt trên bản cuối:

- CLONE, jar r1 + py-r4:
  - READ 12/12;
  - WRITE 15/15 + 15/15;
  - multi-turn 11/11;
  - đối soát SQL 70/70;
  - business fingerprint không đổi;
  - không có WRITE trước Confirm;
  - không có proposal ngoài ý muốn.
- OFF:
  - unit 797 passed / 22 skipped;
  - acceptance 228;
  - P1 148;
  - contrast 349;
  - voice 119 / 16 skipped;
  - bench 290 / 100 / 97 / 79, `false_write` 0;
  - NL eval 105/112, holdout 28/30.
- Spring test: 391 test chạy, 0 lỗi.
- Ma trận quyền ví trẻ em (CLONE): đạt.
- 1116 chạy cấu hình demo với image release đúng hash, không migration, không bind mount ở các service thay đổi.

Điều kiện kèm theo:

1. **L10 (tình hình nhóm) và L12b (thành viên thường hỏi số dư ví trẻ) sau sửa chưa được kiểm bằng Gemini thật** (hết ngân sách 39/40). L10 chỉ có bằng chứng REPLAY / OFF; L12b chỉ có bằng chứng CLONE (REST + tool không trả số dư). PO cần thử các ca 6–7 ở mục 22.
2. PO quyết định về `privacy_level` và `can_view_family_expenses` (mục 13.3). Hiện tại server áp dụng §2.1 chặt nhất.
3. Các mục chưa thử trên 1116: Proposal / Confirm / Cancel, voice có audio, tạo Daily Briefing thật, ngân sách đã quá hạn mức, lịch nợ có kỳ. Đều nằm trong checklist mục 22.

Rollback đã sẵn sàng (mục 19), kể cả phương án cô lập khi phải quay về backend cũ.

Theo §15: dừng tại đây. Không mở thêm phase FinAI, không tự triển khai Full Project Cleanup, không commit / push / deploy VPS. Chờ PO kiểm thử thủ công và quyết định Feature Freeze.
