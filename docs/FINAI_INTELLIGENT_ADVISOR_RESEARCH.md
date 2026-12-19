# FinAI – Intelligent Financial Advisor & Recommendation · Phase 1: Audit & Research

Ngày: 18/12/2026. Phạm vi: chỉ đọc source code, cấu hình, log, kết quả kiểm thử có sẵn và tài liệu bên ngoài. **Không sửa code nghiệp vụ, prompt runtime, database, Docker; không gọi Gemini; không động tới 1116 hay VPS; không commit.**

Ký hiệu độ tin cậy dùng trong báo cáo:
- **[Code]**: đã đối chiếu trực tiếp với source.
- **[Đo]**: số đo có sẵn trong log hoặc báo cáo.
- **[TL-mở]**: tài liệu ngoài đã mở và kiểm tra nội dung.
- **[TL-trích]**: chỉ thấy qua trích dẫn hoặc tóm tắt, chưa đọc nguyên văn.
- **[Suy ra]**: phép tính hoặc thiết kế do nhóm đề xuất, không có nguồn ngoài.

---

## 1. Executive Summary

**Vấn đề.** FinAI Advisor hiện chủ yếu "đọc lại số", và nguyên nhân không nằm ở prompt. Có bốn giới hạn cấu trúc:

1. **Dữ liệu đưa vào Advisor chỉ có tầng mô tả (descriptive).**
   - Một Financial Snapshot gồm 5–7 cửa sổ thu/chi, top 5 danh mục của một kỳ, ngân sách đang hiệu lực, tổng mục tiêu, tổng nợ và tổng tài sản.
   - Không có lịch nghĩa vụ sắp tới, dự báo, giao dịch bất thường, ma trận danh mục × tháng, mức độ ổn định thu nhập hay lãi suất khoản vay [Code].
2. **Mỗi con số Gemini được phép nói ra phải được Python tính sẵn thành "chỉ tiêu".** Verifier đối chiếu số bằng regex. Khi một nhận định chưa có chỉ tiêu tương ứng, Gemini chỉ còn hai lựa chọn: không nói, hoặc bị chặn. Kết quả là Gemini chọn diễn giải lại các con số đã có [Code].
3. **Prompt Advisor cấm suy diễn nguyên nhân và khả năng chi trả**, đồng thời ưu tiên "ngắn gọn" [Code]. Lệnh cấm này đúng khi thiếu dữ liệu, nhưng hiện được áp dụng cả khi dữ liệu đủ để chẩn đoán.
4. **Các năng lực phân tích đã có nhưng bị cô lập** khỏi Advisor:
   - Forecast Prophet, Anomaly Detection (IsolationForest kết hợp MAD), Behavior Profile;
   - `projectedSpending` của ngân sách, `forecastDate` của mục tiêu, lịch trả nợ có lãi.

   Advisor không dùng phần nào trong số này. Một số chỉ còn phục vụ chatbot cũ `/api/chat` [Code].

**Khuyến nghị: Phương án B – Hybrid Financial Analysis Core.**
- Lớp phân tích xác định (deterministic) tính sẵn các chỉ tiêu ở cả 5 tầng, dưới dạng đối tượng có kiểu: fact, derived, trend, risk, forecast, assumption, scenario, limitation.
- Lớp này tái sử dụng tối đa Spring (SQL tổng hợp) và các module Python sẵn có. Không dùng Prophet trên đường đồng bộ.
- Gemini vẫn chỉ gọi **1 lượt** (thêm 1 lượt sửa khi cần), nhận các đối tượng này và tự viết nhận xét, so sánh phương án, khuyến nghị.
- Verifier kiểm theo **loại** mệnh đề thay vì chỉ theo giá trị số.

Phương án C (mô phỏng Monte Carlo, kế hoạch nhiều kỳ, planner nhiều bước) chỉ nên làm sau B và giới hạn ở 1–2 năng lực.

**Không đề xuất:** LLM judge, mô hình chạy local, dịch vụ mới, hay thay đổi Receipt/Evidence trước khi PO duyệt (mục 12).

---

## 2. Kiến trúc Advisor hiện tại

```
Web/Mobile/Voice ──► Spring FinAiChatService ──► Python /api/v1/agent/chat (action_agent.run_action_chat)
                                                     │
          Router + Intent Policy (finai_intent_policy, finai_intent_context, _route_tools)
                                                     │ route.reason == "personal_advice"
          Preflight READ: get_financial_overview(sections=[snapshot,budgets,debts,cashflow,accounts(,goals)])
                                                     │  (Spring FinAiInternalToolController → FinAiToolExecutor:569-630
                                                     │   → FinancialSnapshotService.forAdvisor; receipt HMAC)
          finai_advisor.topic() → intent ∈ {overview, habits, trend, budget, scenario, allocation_rule}
          finai_conversation: advisor_budget_arithmetic, savings/purchase/category_reduction scenarios
          finai_advisor.build_metrics() → duLieuTuVan (chỉ tiêu có label, kỳ, phạm vi, độ phủ)
                                                     │
          Gemini Gateway: 1 lượt, ADVISOR_PROMPT, không có tool
                                                     │
          Verifier: advisor_reply_issues (+ _advisor_meaning_error, _derived_share_error, _advisor_clause_error)
                    → 1 lượt sửa → nếu vẫn lỗi: công bố số đã xác minh + câu nêu phần chưa xác minh
                                                     │
          Publication + Final Authorization (Spring finai-entitlement-v2) → người dùng
```

File chính:
- [action_agent.py](../pfm-ai-service/action_agent.py): nhánh Advisor khoảng dòng 4190–4255; message ở `conversation_messages`.
- [finai_advisor.py](../pfm-ai-service/finai_advisor.py) (273 dòng).
- [finai_conversation.py](../pfm-ai-service/finai_conversation.py): `ADVISOR_PROMPT`, các scenario, verifier.
- [FinancialSnapshotService.java](../backend/src/main/java/com/finance/finance/modules/analytics/service/FinancialSnapshotService.java).
- [FinAiToolExecutor.java](../backend/src/main/java/com/finance/finance/modules/finai/tool/FinAiToolExecutor.java).

Kiểm soát được giữ: context token HMAC (TTL 120 s), receipt ký bởi Spring, Final Authorization (tối đa 18 receipt, khóa `FOR SHARE`), không cấp tool WRITE trong nhánh tư vấn [Code].

## 3. Luồng dữ liệu thực tế

| Bước | Dữ liệu | Nguồn tính | Chi phí |
|---|---|---|---|
| Snapshot | `yesterday`, `last7Days`, `currentMonth`, `previousMonth`, `last3CompleteMonths`, cộng thêm `requested` và `comparison` nếu cần: thu, chi, chênh lệch, số bản ghi; `liquidityStatus` luôn là `UNKNOWN_RESERVATIONS_NOT_RECONCILED` | SQL trên `core.personal_report_entries`, gồm phần chia chi nhóm | Tối đa 7 truy vấn tổng hợp mỗi lượt, không cache [Code] |
| advisorBudgets | Kế hoạch giao với hôm nay: hạn mức, đã chi, còn lại, `categoryLimits` (có `alertLevel`) | `BudgetService.getFinAiBudgetsInWindow` | 1 truy vấn tổng hợp mỗi kế hoạch, cộng N+1 tra tên danh mục |
| cashflow | `summary`, `byCategory`, `byPeriod` của kỳ được hỏi | `TransactionService.getTransactionSummary` (5 truy vấn) | Mỗi lượt |
| debts | Dư nợ phải trả/phải thu, quá hạn, `monthly_payment` (chỉ khoản trả MONTHLY) | `DebtService` summary (~14 truy vấn) | Mỗi lượt |
| accounts | `totalAssets`, `totalLiabilities`, `netWorth` = tổng số dư ví VND (**không trừ khoản nợ**) | `AccountRepository:81-102` | 3–5 truy vấn |
| goals | Tổng số mục tiêu, đang làm, hoàn thành, đã tích lũy, mục tiêu, tiến độ chung | `GoalService.getGoalsSummary` | Mỗi lượt |
| Gemini | `duLieuTuVan`: tối đa vài chục chỉ tiêu, cộng các scenario | Python | 3.671–4.361 token vào mỗi lượt Advisor (đo ở 16530); lượt cũ có mang catalog: 11–19 nghìn token [Đo] |

**Không vào Advisor [Code]:**
- `get_schedules`: lịch định kỳ. Template amount là chuỗi đã định dạng, không phải số.
- Forecast số dư (Prophet), forecast danh mục và forecast mục tiêu.
- Anomaly.
- Behavior profile: Advisor không gọi, chỉ có tool `get_spending_profile` riêng.
- Lãi suất và lịch trả nợ (`DebtService.generatePaymentSchedule`).
- `projectedSpending` và `dailyBudgetRemaining` của ngân sách.
- `suggestedMonthlySaving` và `forecastDate` của mục tiêu.
- Hạn mức thẻ tín dụng.
- `Category.isEssential`.

**Cùng một số liệu đang được tính bốn cách [Code]:**
1. View báo cáo `personal_report_entries`, dùng `base_amount`.
2. Snapshot, dùng `coalesce(t.amount, s.amount)` với `currency='VND'`.
3. Python `behavior_engine`, dùng `amount` thô của toàn bộ lịch sử, không lọc tiền tệ, không bỏ `is_excluded_from_report`.
4. Ví trẻ em.

Nếu Advisor ghép các nguồn này, con số có thể lệch nhau. Đây là rủi ro chính xác lớn nhất khi mở rộng.

## 4. Kiểm kê thuật toán và chức năng hiện có

| Thành phần | Vị trí | Thuật toán | Advisor dùng? | Đánh giá |
|---|---|---|---|---|
| Cashflow nhiều cửa sổ | `FinancialSnapshotService` | Tổng SQL theo cửa sổ | Có | Chính xác, có receipt; chỉ mô tả |
| Top danh mục và tỷ trọng | `build_metrics` | Sắp xếp, chia cho tổng chi; chỉ dùng khi tổng các danh mục khớp tổng chi | Có (overview, habits, scenario) | Đúng; thiếu so sánh danh mục giữa các kỳ |
| So sánh cùng kỳ | `build_metrics` (intent trend) | Chênh lệch, %; bình quân ngày khi số ngày khác nhau | Có | Tốt; chỉ ở mức tổng, không tách theo danh mục |
| Ngân sách | `BudgetService:868-1045` | `alertLevel`: CRITICAL nếu >100%, WARNING nếu ≥ ngưỡng (mặc định 80%); `projectedSpending = spent/elapsed×totalDays` | Có hạn mức, đã chi, còn lại, cảnh báo (vòng chất lượng câu trả lời); **chưa có** dự phóng | Có sẵn chỉ số pacing nhưng chưa đưa vào FinAI |
| Mục tiêu | `Goal.getSuggestedMonthlySaving`, `GoalService.calculateForecastDate` | Còn thiếu ÷ số tháng còn lại; dự phóng tuyến tính theo tốc độ từ ngày tạo | Chỉ tổng hợp | Danh sách FinAI thiếu `suggestedMonthlySaving` và `priority` |
| Nợ | `DebtService:468, 600-681` | Tổng theo loại; lịch trả lãi đơn theo kỳ | Tổng dư nợ, quá hạn, trả hằng tháng | Có `interestRate`/`interestType` trong entity nhưng **không có trong READ** |
| Forecast số dư | `forecast_engine.forecast_balance` | Prophet trên chuỗi số dư ngày, khoảng 80%; dự phòng tuyến tính khi lịch sử dưới 28 ngày | Không | Dùng `amount` thô, không lọc tiền tệ, không dùng lịch định kỳ; fit đồng bộ (vài giây, chưa đo); có hàm backtest (naive, MA7, seasonal-naive-7, Prophet: MAE/RMSE/WAPE) nhưng không chạy trên runtime |
| Forecast chi | `forecast_engine.forecast_spending` | Tổng chi ÷ số ngày × kỳ | Không | Đơn giản, chấp nhận được làm baseline |
| Forecast danh mục | `forecaster.forecast_category_spending` | Run-rate tháng so với hạn mức (rủi ro khi >85% hoặc >100%) | Không | Có lỗi khớp tên danh mục bằng `ilike` không gắn user |
| Forecast mục tiêu | `forecaster.forecast_goal_completion` | (Thu − chi trọn đời) ÷ số tháng | Không | Không ưu tiên dữ liệu gần đây |
| Anomaly | `anomaly_engine` | IsolationForest (contamination 0.03) **và** cổng thống kê (≥ 3× trung vị danh mục hoặc robust z ≥ 3.5; cực trị ≥ 6× luôn bị gắn cờ); cần ≥ 30 khoản chi | Không | Thiết kế hợp lý; có lỗi giờ naive/UTC ở `/anomalies/check` |
| Behavior profile | `behavior_engine` | Tỷ lệ tiết kiệm, needs/wants theo `is_essential`, cuối tuần, ban đêm, dồn chi cuối tháng, persona theo tâm gần nhất | Gián tiếp qua tool `get_spending_profile`, không vào `duLieuTuVan` | Toàn lịch sử, không có cửa sổ thời gian; "Tiết kiệm, đầu tư" bị tính là wants |
| Recommender | `recommender.py` | Luật (giảm ăn uống 15% khi ≥ 28%, 50/30/20, quỹ dự phòng) | Không | Ngưỡng cố định chưa có căn cứ; chỉ còn phục vụ endpoint cũ |
| Daily Briefing | `DailyBriefingService` + `daily_briefing.analyze` | Snapshot 5 cửa sổ, ngân sách, nghĩa vụ 7 ngày, số lịch 7 ngày → 1 lượt Gemini JSON | Tách riêng | **Nơi duy nhất** lịch định kỳ đi vào số tổng hợp; chạy trước mỗi ngày nên chi phí thấp |

## 5. Vì sao Advisor còn yếu

| # | Nguyên nhân | Bằng chứng | Hệ quả |
|---|---|---|---|
| R1 | Dữ liệu chỉ ở tầng mô tả | `build_metrics` chỉ tạo tổng, tỷ trọng, chênh lệch tổng | Không có gì để chẩn đoán hay dự báo |
| R2 | Không có chiều thời gian theo danh mục | `byCategory` chỉ cho một kỳ | Không trả lời được "tại sao tháng này chi nhiều hơn" |
| R3 | Không biết nghĩa vụ tương lai | Snapshot không có lịch; `liquidityStatus` luôn UNKNOWN | Không đánh giá được khả năng chi trả hay nguy cơ thiếu tiền; nhánh mua sắm phải trả "chưa thể kết luận" |
| R4 | Verifier gắn với tập số có sẵn | `numeric_text_error` / `advisor_reply_issues` dùng regex số và từ khóa gần nhất | Nhận định có số mới bị chặn → Gemini tránh phân tích |
| R5 | Prompt chặn suy luận | "Không suy diễn nguyên nhân, khả năng chi trả hoặc khả năng đạt mục tiêu" | Đúng khi thiếu dữ liệu, nhưng đang cấm luôn khi có dữ liệu |
| R6 | Phân loại ý định hẹp và dựa regex | 6 intent; scenario nhận diện bằng regex số tiền, % và "trong N tháng" | Câu hỏi về nợ, mục tiêu, rủi ro, kế hoạch rơi vào overview hoặc scenario chung |
| R7 | Năng lực sẵn có bị cô lập | Forecast, anomaly, profile, pacing, goal forecast | Lặp công sức khi muốn nâng cấp |
| R8 | Số liệu tài sản ròng chưa đúng nghĩa | `netWorth` = tổng số dư ví, không trừ nợ trong `debts` | Không dùng được cho "sức khỏe tài chính" nếu không ghép lại |
| R9 | Chưa có dữ liệu về chất lượng dữ liệu | Không có chỉ số độ phủ (số tháng có dữ liệu, tỷ lệ chưa phân loại) | Gemini không biết khi nào nên thận trọng |

Kết luận: chỉ sửa prompt (R5) sẽ làm Gemini "nói nhiều hơn" nhưng bị Verifier chặn nhiều hơn (R4), hoặc phải nới Verifier. Cả hai đều trái nguyên tắc của dự án. Cần bổ sung chỉ tiêu ở tầng chẩn đoán và dự báo (R1–R3), và kiểm chứng theo loại mệnh đề (R4).

## 6. Nghiên cứu phương pháp phân tích tài chính (5 tầng)

| Tầng | Phương pháp | Công thức / thuật toán | Dữ liệu cần | Điều kiện / giới hạn | Nguồn |
|---|---|---|---|---|---|
| 1. Descriptive | Tổng, bình quân, tỷ trọng, tỷ lệ tiết kiệm, tài sản ròng | Tỷ lệ tiết kiệm = (thu − chi)/thu; tài sản ròng = tài sản − nợ | Giao dịch, ví, nợ | Thu nhập trong Finora là thu ròng đã ghi nhận; tháng chưa đóng phải ghi rõ | [Suy ra]; CFPB [7] |
| 2. Diagnostic | Phân rã thay đổi theo danh mục; tách tần suất × giá trị; so với đường cơ sở trung vị 3–6 kỳ | ΔTổng = Σ ΔS_c; đóng góp_c = ΔS_c/ΔTổng; S = n·p ⇒ ΔS = Δn·p₀ + n₀·Δp + Δn·Δp | Ma trận danh mục × kỳ, số giao dịch | Khi ΔTổng ≈ 0 thì chỉ báo Δ tuyệt đối. Tách chi định kỳ khỏi chi linh hoạt trước khi nhận xét hành vi (Gelman et al. 2014 [11]) | [Suy ra]; [11 TL-trích] |
| 2. Diagnostic | Phân loại cố định / bán cố định / linh hoạt | Nhóm theo đối tác + số tiền làm tròn; ≥ 3 lần, khoảng cách trung vị 7/14/28–31/90/365 ngày, CV khoảng cách < ~0,2, CV số tiền < ~0,1–0,2 | Giao dịch, lịch định kỳ | Chưa có nguồn học thuật cho thuật toán phát hiện định kỳ; Finora đã có `Schedule` nên ưu tiên lịch người dùng khai báo | [Suy ra] |
| 2. Diagnostic | Mùa vụ | STL (cần ≥ 2 chu kỳ) | ≥ 24 tháng cho mùa vụ năm | Phần lớn người dùng không đủ dữ liệu; thay bằng cờ lịch (Tết, thưởng tháng 13) | FPP3 [12 TL-mở] |
| 3. Predictive | Dự báo dòng tiền theo lịch + baseline | Số dư(t) = số dư hiện tại + thu đã biết − nghĩa vụ đã biết + chi linh hoạt (trung vị ngày × số ngày); dải = phân vị phần dư lịch sử | Lịch định kỳ, nợ, lịch sử chi | Phù hợp nhất cho cá nhân vì phần lớn dòng tiền tháng tới đã được lên lịch | [Suy ra]; FPP3 [13] |
| 3. Predictive | Baseline thống kê | Naive; seasonal naive; trung bình trượt; SES ŷ = αy + (1−α)ŷ; Croston cho danh mục thưa | Chuỗi tháng hoặc ngày | Croston chỉ cho dự báo điểm, có thiên lệch | FPP3 [13][14][15 TL-mở] |
| 3. Predictive | Prophet | y = g(t) + s(t) + h(t) + ε | Chuỗi dài, mùa vụ mạnh | FPP3: Prophet "rarely gives better forecast accuracy" (ví dụ RMSE 248 so với ETS 222, ARIMA 216); M3: phương pháp đơn giản thắng ML | [16][17][19 TL-mở] |
| 3. Predictive | Đánh giá | Backtest rolling-origin; MAE, RMSE, **MASE** (< 1 tức là tốt hơn naive); tránh MAPE khi có giá trị 0 | Lịch sử ≥ vài chu kỳ | Chỉ hiển thị mô hình có MASE < 1 trên dữ liệu của chính người dùng | FPP3 [20][21 TL-mở]; Hyndman & Koehler [22 TL-trích] |
| 3. Predictive | Pacing ngân sách | Dự phóng = đã chi/ngày đã qua × số ngày kỳ; chỉ số nhịp = (đã chi/hạn mức)/(ngày đã qua/số ngày kỳ); bản tốt hơn cộng thêm khoản cố định còn lại | Ngân sách, lịch | Tuyến tính sẽ báo động nhầm khi tiền nhà trả đầu tháng | [Suy ra]; Spring đã có `projectedSpending` |
| 4. Prescriptive | Quỹ dự phòng | Số tháng chống chịu = tài sản thanh khoản / chi thiết yếu bình quân tháng | Ví thanh khoản, chi thiết yếu | CFPB **không** đặt con số cố định; 3–6 tháng là quy ước thực hành; FINRA dùng mốc 3 tháng | CFPB [6 TL-mở]; FINRA [28 TL-trích] |
| 4. Prescriptive | Nợ | DTI = trả nợ tháng / thu nhập; avalanche (lãi cao trước) so với snowball (dư nợ nhỏ trước) | Lãi suất, kỳ trả | 36%/43% là mốc của bên cho vay Mỹ, không phải chuẩn chung; snowball tốn lãi hơn nhưng có bằng chứng về động lực | CFPB [7][9], Fannie Mae [8], Freddie Mac [10], St. Louis Fed [32 TL-mở], Gal & McShane [33] |
| 4. Prescriptive | Mục tiêu | PMT = (mục tiêu − đã có)/số tháng; có lãi: PMT = (FV − PV(1+r)ⁿ)·r/((1+r)ⁿ − 1); hệ số khả thi = Σ PMT / thặng dư thực tế (P25 hoặc trung vị 3–6 tháng) | Mục tiêu, thặng dư | Thu nhập không đều thì dùng P25 | [Suy ra] |
| 4. Prescriptive | Phân bổ ngân sách | 50/30/20 (Warren & Tyagi 2005), zero-based, phong bì (mental accounting, Thaler 1999) | Thu nhập, chi thiết yếu | 50/30/20 hỏng khi nhà ở ≥ 40% thu nhập; chỉ dùng làm hồ sơ tham chiếu | [24][25][26 TL-trích]; St. Louis Fed [27 TL-mở] |
| 4. Prescriptive | Hành vi tiết kiệm | Pay-yourself-first; Save More Tomorrow (tỷ lệ tiết kiệm 3,5% → 13,6% sau 40 tháng; không có nhóm đối chứng) | Ngày nhận lương | Kết quả nghiên cứu ở Mỹ, cần thận trọng khi áp dụng | CFPB [30], Thaler & Benartzi [31 TL-mở] |
| 4–5. Kịch bản | What-if xác định; stress test mất thu nhập 3 tháng; Monte Carlo bootstrap | Số tháng sống sót = thanh khoản / (chi thiết yếu + trả nợ tối thiểu); P(số dư < 0) qua bootstrap | Lịch, chi thiết yếu | Monte Carlo quá tự tin khi lịch sử ngắn (Kitces 2023, thực hành, không bình duyệt) | [34 TL-mở]; [Suy ra] |
| Rủi ro | Bất thường | z-score; modified z = 0,6745(x − trung vị)/MAD, ngưỡng 3,5; IQR; Isolation Forest | Giao dịch | NIST: điểm bị gắn cờ "labels rather than confirms"; **bất thường không phải gian lận** | NIST [35 TL-mở]; Leys [36], Liu [37 TL-trích] |
| Toàn bộ | Grounding LLM | Mọi con số đến từ công cụ xác định (PAL), trích dẫn fact ID, verifier sau sinh | Chỉ tiêu có kiểu | FinanceBench: GPT-4-Turbo + retrieval sai hoặc từ chối 81%; Kang & Liu: ảo giác nghiêm trọng trong tác vụ tài chính | [38][39][40][43][44 TL-mở] |

**Bối cảnh Việt Nam:**
- Tỷ lệ người từ 15 tuổi có tài khoản: 30,8% (2017), 56,3% (2022), 70,6% (2024) [45 TL-mở].
- QĐ 149/QĐ-TTg (2020) đặt mục tiêu ≥ 80% người trưởng thành có tài khoản và 25–30% có tiền gửi tiết kiệm [48]. QĐ 928/QĐ-TTg (2026) nâng lên 95% có tài khoản giao dịch [49].
- Mức hiểu biết tài chính trung bình 12,7/21; tăng 1 độ lệch chuẩn hiểu biết đi kèm xác suất có tiết kiệm cao hơn khoảng 10 điểm phần trăm [50 TL-mở].
- 57% lao động phi nông nghiệp là phi chính thức [52 TL-mở].

Hệ quả thiết kế:
- Dùng trung vị/P25 thu nhập thay vì trung bình.
- Mục tiêu quỹ dự phòng cao hơn cho người có thu nhập không đều.
- Cảnh báo độ phủ dữ liệu vì nhiều khoản chi tiền mặt có thể không được ghi.
- Coi Tết và thưởng tháng 13 là sự kiện lịch.
- Coi vay "hụi/họ" và vay người thân là nợ.

Chưa tìm được tỷ lệ thanh toán tiền mặt chính thức của Việt Nam.

## 7. Phân tích 12 nhóm năng lực Advisor

Cột "Hiện có" tính theo phần Advisor dùng được ngay, không tính module bị cô lập.

| # | Năng lực | Hiện có | Còn thiếu | Cách làm khuyến nghị | Dữ liệu tối thiểu |
|---|---|---|---|---|---|
| 4.1 | Sức khỏe tài chính | Thu, chi, chênh lệch, tài sản (chưa trừ nợ), nợ tổng | Tỷ lệ tiết kiệm nhiều kỳ, số tháng chống chịu, DTI, độ ổn định thu nhập, tài sản ròng đúng nghĩa | **Không** dựng điểm số tổng hợp tự chế. Dùng **bảng chỉ báo** theo 4 trụ cột FinHealth (Chi tiêu, Tiết kiệm, Vay nợ, Kế hoạch), mỗi chỉ báo có trạng thái và nguồn. Điểm FinHealth cần khảo sát và giấy phép thương mại; điểm CFPB cần bảng hỏi 10 câu | ≥ 3 tháng đã đóng có thu nhập |
| 4.2 | Hành vi chi tiêu | Top 5 danh mục một kỳ, thay đổi tổng | Ma trận danh mục × tháng, phân rã thay đổi, cố định/linh hoạt, tần suất, giá trị trung bình | Spring thêm aggregate danh mục × tháng (6 tháng). Python tính phân rã, đường cơ sở trung vị và nhãn cố định/linh hoạt từ `Schedule` cộng phát hiện định kỳ | ≥ 2 kỳ có chi |
| 4.3 | Khuyến nghị chi tiêu | Kịch bản giảm X% một danh mục (người dùng nêu %) | Chọn danh mục nên giảm, mức giảm, tác động 6 tháng, tác động lên mục tiêu | Ứng viên = danh mục linh hoạt, tăng so với đường cơ sở, chưa bị khóa bởi nghĩa vụ. Mức giảm = đưa về trung vị 3–6 tháng (không dùng % tùy ý). Tác động = Δ × số tháng, rồi tính lại hệ số khả thi mục tiêu | ≥ 3 kỳ |
| 4.4 | Dự báo dòng tiền | Không | 30/90/180 ngày, nguy cơ thiếu tiền | Dự báo theo lịch + baseline (naive/trung vị) và backtest MASE. Prophet chỉ cho chuỗi ngày dài (≥ 1 năm), chạy nền, có freshness | Lịch định kỳ; ≥ 60 ngày lịch sử cho phần linh hoạt |
| 4.5 | Khuyến nghị ngân sách | Hạn mức, đã chi, còn lại, cảnh báo | Pacing, nguy cơ vượt trước cuối kỳ, đề xuất chuyển hạn mức giữa danh mục | Đưa `projectedSpending` và chỉ số nhịp vào FinAI; đề xuất chuyển phần dư từ danh mục có nhịp < 0,7 sang danh mục > 1,1 (ngưỡng đề xuất, cần PO duyệt); chỉ đề xuất, mọi thay đổi qua WRITE PENDING | Kỳ ngân sách đang chạy |
| 4.6 | Chiến lược tiết kiệm | Kịch bản mục tiêu tiết kiệm (bình quân 3 tháng) | Khả năng tiết kiệm thực tế sau nghĩa vụ và dự phòng; ba mức | Thặng dư khả dụng = trung vị thặng dư 3–6 tháng − nghĩa vụ định kỳ chưa nằm trong chi − đóng góp dự phòng. Ba mức: thận trọng = P25, cân bằng = trung vị, tăng tốc = trung vị + phần giảm đề xuất ở 4.3 | ≥ 3 tháng |
| 4.7 | Chiến lược nợ | Tổng dư nợ, quá hạn, trả tháng | Lãi suất, lịch trả, avalanche/snowball, so sánh trả nợ trước hạn với tiết kiệm | Spring đưa `interestRate`, `interestType`, `paymentAmount`, `nextPaymentDate` vào READ. Python mô phỏng hai thứ tự theo tháng (lãi đơn theo `DebtService`). Thiếu lãi suất thì nói rõ, không suy đoán | Lãi suất từng khoản |
| 4.8 | Lập kế hoạch mục tiêu | Tổng tiến độ | Từng mục tiêu: PMT cần, ngày hoàn thành dự kiến, khả thi, ưu tiên | Đưa `suggestedMonthlySaving`, `priority`, `forecastDate` vào READ. Python tính hệ số khả thi với thặng dư P25/trung vị và đề xuất dời hạn hoặc tăng PMT | Mục tiêu có hạn |
| 4.9 | Đánh giá mua sắm | Số dư ghi sổ sau mua (mô phỏng), "chưa thể kết luận" khi chưa đối soát | Thanh khoản sau nghĩa vụ, dự phòng, tác động mục tiêu, phương án tích lũy | Kiểm theo thứ tự: thanh khoản − giá − nghĩa vụ 30 ngày ≥ sàn dự phòng; tác động mục tiêu (hoãn P/thặng dư tháng); nhịp ngân sách danh mục; phương án tích lũy N tháng | Lịch nghĩa vụ |
| 4.10 | What-if | Giảm X% danh mục, mục tiêu tiết kiệm, mua sắm | Thay đổi thu nhập, mất thu nhập 3 tháng, khoản chi lớn, trả nợ trước hạn, đổi hạn mục tiêu | Một bộ mô phỏng xác định chạy lại dự báo theo lịch với tham số đổi; kết quả luôn mang loại `scenario` và **không ghi DB** | Như 4.4 |
| 4.11 | Rủi ro tài chính | Cảnh báo ngân sách (vòng chất lượng câu trả lời) | Thiếu tiền, nghĩa vụ quá hạn, chi tăng bất thường, quỹ dự phòng mỏng, mục tiêu có nguy cơ, tập trung tài chính | Danh sách rủi ro tất định có mức độ và bằng chứng; tái sử dụng `anomaly_engine` với cách nói "khác thường so với lịch sử của bạn" | Tùy từng rủi ro |
| 4.12 | Kế hoạch hành động | Gợi ý một bước | Kế hoạch 7/30/90 ngày (6–12 tháng chỉ khi đủ dữ liệu) | Gemini sắp xếp hành động từ danh sách rủi ro và khuyến nghị đã tính; mỗi hành động gắn chỉ tiêu theo dõi. Thao tác WRITE chỉ là gợi ý, người dùng tự tạo hoặc xác nhận | Kết quả 4.1–4.11 |

## 8. Ma trận chức năng hiện có / còn thiếu

| Tầng → / Lĩnh vực ↓ | Mô tả | Chẩn đoán | Dự báo | Đề xuất | Hành động |
|---|---|---|---|---|---|
| Thu chi | ✅ | ⚠️ chỉ tổng | ❌ (Prophet bị cô lập) | ⚠️ kịch bản % | ❌ |
| Danh mục | ✅ một kỳ | ❌ | ❌ (run-rate bị cô lập) | ⚠️ | ❌ |
| Ngân sách | ✅ | ⚠️ cảnh báo | ❌ (`projectedSpending` chưa vào READ) | ❌ | ⚠️ WRITE PENDING có sẵn |
| Mục tiêu | ⚠️ tổng | ❌ | ❌ (`forecastDate` chưa vào READ) | ⚠️ kịch bản | ⚠️ WRITE có sẵn |
| Nợ | ⚠️ tổng | ❌ | ❌ | ❌ (thiếu lãi suất) | ⚠️ WRITE có sẵn |
| Lịch định kỳ | ❌ trong Advisor | ❌ | ❌ | ❌ | ⚠️ WRITE có sẵn |
| Tài sản / thanh khoản | ⚠️ (tài sản ròng chưa trừ nợ) | ❌ | ❌ | ❌ | – |
| Rủi ro / bất thường | ⚠️ ngân sách | ❌ (anomaly bị cô lập) | ❌ | ❌ | – |

✅ đủ dùng · ⚠️ một phần · ❌ chưa có trong Advisor

## 9. Đánh giá Forecast và Anomaly Detection

**Forecast (Prophet số dư):**

| Câu hỏi | Trả lời [Code] |
|---|---|
| Dự báo chỉ tiêu gì? | Số dư tổng ngày của mọi ví |
| Dữ liệu từ đâu? | Truy vấn trực tiếp Postgres (`forecast_engine._load_daily_cashflow`), 730 ngày gần nhất, dùng `amount` thô, không lọc tiền tệ hay loại ví |
| Có tách thu và chi? | Có ở bước nạp; mô hình chỉ fit số dư |
| Dùng giao dịch định kỳ? | Không |
| Xử lý thu nhập bất thường? | Không: lương là một bước nhảy; không tinh chỉnh changepoint, không winsorize |
| Khoảng dự báo, sai số? | Khoảng 80%; có `evaluate_forecast_models` (holdout 14 ngày, MAE/RMSE/WAPE, coverage) nhưng chỉ chạy trong benchmark |
| Dự báo được nguy cơ thiếu tiền? | Về nguyên tắc có (số dư dưới 0), nhưng sai lệch do bỏ qua lịch nghĩa vụ |
| Lịch sử không đủ? | Dưới 28 ngày: tuyến tính ± 1,28·σ·√t; dưới 2 ngày có giao dịch: số dư phẳng |
| Chi phí | Fit đồng bộ trong worker FastAPI, semaphore 1, cache TTL 300 s theo data version. Chưa có số đo thời gian fit |

**Đánh giá:**
- Với chuỗi cá nhân ngắn, thưa và phụ thuộc lịch lương, Prophet khó thắng baseline. Nhận định này phù hợp với FPP3 và M3 [17][19].
- Đề xuất: (1) dự báo theo lịch cộng baseline, (2) backtest rolling-origin theo người dùng, (3) chỉ hiển thị mô hình có MASE < 1, (4) Prophet chạy nền cho người dùng có ≥ 1 năm dữ liệu.
- Backtest đề xuất: mốc gốc mỗi 7 ngày trong 90 ngày cuối, horizon 30 ngày; chỉ số MAE và MASE theo naive 7 ngày.

**Anomaly:**
- Thiết kế "IsolationForest **và** cổng thống kê MAD" khớp khuyến nghị dùng MAD thay cho ±3SD [35][36].
- Để tích hợp vào Advisor:
  - sửa lỗi giờ naive/UTC;
  - dùng `base_amount` hoặc lọc VND;
  - chỉ lấy 90 ngày gần nhất làm "điều đáng chú ý";
  - cách nói "khác thường so với lịch sử chi của bạn", không bao giờ dùng "gian lận".
- Cần ≥ 30 khoản chi, nên nhiều người dùng mới sẽ không có kết quả. Phải nói rõ giới hạn này.

## 10. Đề xuất Financial Analysis Core

**Nguyên tắc phân vai:**

| Việc | Nơi tính | Lý do |
|---|---|---|
| Tổng hợp theo kỳ, danh mục × tháng, đếm, lịch nghĩa vụ N ngày tới, lãi suất và lịch trả nợ | **Spring/SQL** (mở rộng section của `get_financial_overview` hoặc một section `analysis`) | Có receipt, cùng nguồn view báo cáo, đúng phân quyền |
| Phân rã, pacing, baseline, dự báo theo lịch, mô phỏng, rủi ro, khả thi mục tiêu | **Python** module thuần (không I/O), đầu vào là READ có receipt | Dễ unit test, không thêm truy vấn ngoài kênh receipt |
| Prophet và IsolationForest | Python, **chạy nền** có freshness | Tránh fit đồng bộ trong lượt chat |
| Chọn trọng tâm, giải thích, so sánh phương án, viết khuyến nghị, kế hoạch | **Gemini** (1 lượt) | Đúng vai trò; không tự tính số |

**Cấu trúc dữ liệu đề xuất** (mở rộng `duLieuTuVan`; thay đổi Receipt/Evidence cần PO duyệt):

```json
{
  "id": "risk.budget.food.pace",
  "kind": "fact | derived | trend | risk | forecast | assumption | scenario | recommendation_input | limitation",
  "label": "Ăn uống đã dùng 91,5% hạn mức khi kỳ mới qua 58%",
  "value": 91.47, "unit": "%",
  "period": ["2026-12-01", "2026-12-18"],
  "scope": "BUDGET_CATEGORY",
  "method": "spent/limit; pace = (spent/limit)/(elapsed/period)",
  "inputs": ["budget.1.category.2.spentVnd", "budget.1.category.2.limitVnd"],
  "source": {"tool": "get_financial_overview", "receipt": "<ref>"},
  "confidence": "HIGH | MEDIUM | LOW",
  "coverage": {"monthsWithData": 3, "uncategorizedShare": 0.04},
  "severity": "INFO | WATCH | ACTION"
}
```

- `derived` phải có `inputs` trỏ tới các `fact`. Verifier tính lại được.
- `forecast` phải có `method`, `horizon`, `interval` và `backtest` (MASE) nếu có.
- `scenario` và `assumption` không bao giờ được nói như dữ kiện.
- `limitation` liệt kê điều chưa biết (thiếu lãi suất, chưa đối soát tiền dành riêng, < 3 tháng dữ liệu).

**Chọn lọc theo câu hỏi:**
- Mỗi intent lấy một tập chỉ tiêu riêng, tối đa khoảng 40 mục, sắp theo `severity`, để giữ token ≤ ~6 nghìn.
- READ đơn giản (fast path) **không** chạy lớp phân tích.

## 11. Đề xuất tích hợp Gemini

- **Giữ 1 lượt sinh cuối** sau khi đã đọc đủ dữ liệu và tính xong. Giữ 1 lượt sửa có mã lỗi cụ thể. Không thêm lượt "chấm điểm".
- **Prompt theo vai:** "Bạn nhận dữ kiện, chỉ tiêu dẫn xuất, rủi ro, dự báo, kịch bản và giới hạn. Hãy chọn điều quan trọng nhất với câu hỏi; giải thích nguyên nhân **dựa trên** chỉ tiêu chẩn đoán; so sánh phương án; khuyến nghị cụ thể có số liệu từ `recommendation_input`; nói rõ giới hạn."
- **Thay lệnh cấm chung "không suy diễn nguyên nhân"** bằng quy tắc: chỉ nêu nguyên nhân khi có chỉ tiêu `trend`/`derived` tương ứng; nếu không, nói "chưa đủ dữ liệu để kết luận vì …".
- **Độ dài theo độ phức tạp:** giữ cơ chế `kieuTraLoi` và `kenh` của vòng chất lượng câu trả lời. Voice nói 2–3 câu, tối đa 3 con số.
- **Câu hỏi tiếp nối:** giữ lịch sử 5 lượt và tái dùng intent. Chỉ tiêu luôn đọc lại, không lấy số từ lịch sử.

## 12. Đề xuất Evidence và Verifier

| Loại mệnh đề | Cách kiểm | Ghi chú |
|---|---|---|
| Dữ kiện thực tế | Như hiện tại: số khớp `fact` có receipt, đúng kỳ và phạm vi (`_advisor_meaning_error`) | Không nới |
| Phép tính dẫn xuất | Số khớp `derived`, **hoặc** Verifier tự tính lại từ các `fact` được trích trong cùng câu (tỷ lệ, chênh lệch, chia đều) với dung sai làm tròn | Mở rộng `_derived_share_error` thành bảng công thức |
| Dự báo | Chỉ cho phép khi câu có từ chỉ tương lai ("dự kiến", "nếu giữ nhịp") **và** số khớp `forecast`; câu phải nêu kỳ | Chặn dự báo nói như sự thật |
| Giả định | Số khớp `assumption` hoặc số người dùng nêu | Đã có một phần (`HYPOTHETICAL`) |
| Kịch bản | Số khớp `scenario`; câu có điều kiện ("nếu…") | Không ghi DB |
| Khuyến nghị | Con số khuyến nghị tự do được phép khi câu là đề xuất (đã có `_ADVISOR_PROPOSAL`); số dẫn xuất từ đề xuất phải tính lại đúng | Giữ cơ chế vòng sửa lỗi |
| Nhận định định tính | Không kiểm số; chặn từ khẳng định tuyệt đối ("chắc chắn", "đảm bảo") và kết luận khả năng chi trả khi còn `limitation` liên quan | Đã có `unsupported_advisor_feasibility` |

**Đề xuất cần PO duyệt:**
- Thêm trường `kind` và `inputs` vào chỉ tiêu Advisor (Python).
- Thêm section Spring mới có receipt (danh mục × tháng, nghĩa vụ 30/90 ngày, chi tiết nợ có lãi, mục tiêu chi tiết).

Không đổi protocol ký receipt. Không thêm LLM judge: các lỗi đã gặp ở PO đều kiểm được bằng luật tất định khi chỉ tiêu có kiểu.

## 13. So sánh các phương án kiến trúc

| Tiêu chí | A – Nâng cấp Advisor hiện tại | **B – Hybrid Financial Analysis Core** | C – Advanced Advisor (planner nhiều bước, Monte Carlo, kế hoạch nhiều kỳ) |
|---|---|---|---|
| Nội dung | Thêm vài chỉ tiêu vào `build_metrics` (pacing, phân rã), sửa prompt | Lớp phân tích có kiểu và 3–4 section Spring mới; tái dùng forecast/anomaly ở chế độ nền; Verifier theo loại | B + planner Gemini nhiều lượt, Monte Carlo, kế hoạch 6–12 tháng có theo dõi |
| Chất lượng phân tích | Trung bình (chẩn đoán một phần) | Cao: đủ 5 tầng ở mức xác định | Cao nhất trên lý thuyết |
| Độ chính xác | Cao (giữ Verifier) | Cao (công thức kiểm lại được) | Rủi ro cao hơn: nhiều lượt, Monte Carlo quá tự tin với lịch sử ngắn [34] |
| Khả năng dự báo | Thấp | Trung bình–cao (theo lịch + baseline có backtest) | Cao hơn ở dài hạn nhưng khó kiểm |
| Cá nhân hóa | Thấp–trung bình | Cao (đường cơ sở và P25 riêng từng người) | Cao |
| Khả năng giải thích | Cao | Cao (mỗi số có `method`, `inputs`) | Trung bình |
| Độ trễ Advisor | ≈ hiện tại (Gemini 2–8 s) | + 50–300 ms tính toán và thêm truy vấn SQL [Suy ra; cần đo] | + 1–3 lượt Gemini (3–15 s) |
| Lượt Gemini | 1 (+1 sửa) | 1 (+1 sửa) | 2–4 |
| Token vào | ~4 nghìn | ~5–7 nghìn [Suy ra] | 10–25 nghìn |
| CPU/RAM | Không đổi | Thấp; Prophet và IsolationForest chạy nền theo freshness | Monte Carlo 1–10 nghìn đường mỗi lượt; tốn CPU trên VPS |
| Tái dùng code | Cao | Cao (Spring service, forecast_engine, anomaly_engine, goal và debt) | Trung bình |
| Phạm vi thay đổi | Python | Python + Spring (READ section, DTO); không migration nếu chỉ thêm trường đọc [Suy ra] | Python + Spring + có thể thêm bảng lưu kế hoạch |
| Rủi ro hồi quy | Thấp | Trung bình (cần test chặt Verifier) | Cao |
| Khả năng kiểm thử | Cao | Cao (module thuần, oracle SQL) | Thấp–trung bình |
| Bảo trì | Dễ nhưng `build_metrics` phình to | Tốt nếu tách module | Khó |
| Giá trị đồ án | Trung bình | **Cao**: thể hiện được 5 tầng phân tích, có kiểm chứng | Cao nhưng khó chứng minh độ đúng |

## 14. Phương án khuyến nghị

**Chọn B**, triển khai tăng dần, ưu tiên năng lực có giá trị cao và dữ liệu sẵn:
1. Ngân sách (pacing, rủi ro vượt).
2. Hành vi chi (phân rã theo danh mục).
3. Nghĩa vụ và dòng tiền 30 ngày theo lịch.
4. Mục tiêu và tiết kiệm.
5. Nợ (sau khi có lãi suất).
6. Rủi ro tổng hợp và kế hoạch hành động.

Lý do:
- Giải quyết trực tiếp R1–R4 và R7.
- Giữ 1 lượt Gemini, không cần GPU hay dịch vụ mới.
- Mọi con số đều kiểm lại được.

Chỉ lấy từ C hai phần có giá trị và rủi ro thấp: stress test xác định (mất thu nhập 3 tháng) và kế hoạch hành động 30/90 ngày do Gemini viết từ dữ liệu B.

## 15. Phân tích hiệu năng và tài nguyên

**Hiện trạng [Đo]:**
- Container 1116 lúc rảnh: `pfm-ai-service` 236 MiB, `backend` 837 MiB, `postgres` 93 MiB (đo `docker stats` ngày 18/12/2026).
- Advisor live: 1 lượt, 5,1–8,1 s (L04, L14 trong báo cáo Final Performance); READ đơn giản trên clone có trung vị 134–203 ms.
- Token Advisor: 3,7–4,4 nghìn mỗi lượt.

**B thêm vào [Suy ra, cần đo ở Phase 2]:**
- Spring: 2–4 truy vấn tổng hợp (danh mục × 6 tháng, lịch 90 ngày, nợ chi tiết, mục tiêu chi tiết) trên view đã có index; ước 30–150 ms.
- Python: O(n) trên vài trăm dòng tổng hợp; dưới 20 ms.
- Song song hóa: các section Spring độc lập nên có thể đọc song song trong một READ. Nếu cần nhiều READ thì `_complete_compound_reads` đã có sẵn.
- Prophet: không chạy đồng bộ. Nếu dùng, cache theo data version (đã có) và dùng lại kết quả khi còn mới (ví dụ ≤ 24 giờ hoặc chưa có giao dịch mới).
- **Fast path:** READ đơn giản không đi qua lớp phân tích, độ trễ không đổi.

**Giới hạn VPS:** không thêm model local hay dịch vụ mới. Monte Carlo (C) nên giới hạn ≤ 1.000 đường và chỉ chạy khi người dùng hỏi kịch bản.

## 16. Rủi ro và giới hạn

- **Lệch số giữa các nguồn** (mục 3): phải thống nhất dùng view báo cáo cho mọi chỉ tiêu Advisor. Không lấy số của `behavior_engine` hay `forecast_engine` khi chưa chuyển sang cùng nguồn.
- **Dữ liệu thưa hoặc thiếu tiền mặt:** mọi nhận định phải đi kèm độ phủ. Với dưới 3 tháng dữ liệu thì chỉ mô tả và gợi ý.
- **Ngưỡng tài chính mang tính Mỹ** (DTI 36/43%, quỹ dự phòng 3–6 tháng): chỉ nêu làm mốc tham khảo, ghi rõ nguồn và tính chất.
- **Ảo giác LLM:** giữ Verifier và mở rộng theo loại; không để Gemini tự tính.
- **Trách nhiệm tư vấn:** FinAI đưa thông tin và gợi ý, không phải tư vấn đầu tư được cấp phép. Không khuyến nghị sản phẩm tài chính cụ thể.
- **Phân quyền:** dữ liệu nhóm và ví trẻ giữ nguyên quy tắc hiện tại. Lớp phân tích chỉ chạy trên dữ liệu PRINCIPAL có receipt.
- **Hồi quy Verifier:** bộ 60 case, bench và acceptance hiện có phải giữ nguyên kết quả.
- **Chưa đo:** thời gian fit Prophet, chi phí SQL của các section mới, chất lượng tư vấn với Gemini thật. Chất lượng tư vấn **không** kết luận được bằng câu trả lời soạn sẵn.

## 17. Bộ tình huống nghiệp vụ

### 17.1 Tình huống PO (18/12/2026)

**Dữ liệu:**
- Thu 9.000.000 đ, chi 1.656.564 đ, chênh lệch 7.343.436 đ.
- Số dư ví 21.372.727 đ.
- Tổng ngân sách 5.250.000 đ, còn lại 3.593.436 đ.
- Nhà ở 1.000.000 đ; Ăn uống 343.000 đ với hạn mức 375.000 đ.

**Advisor hiện tại** (theo log live A01 ở báo cáo defect repair): nêu thu, chi, chênh lệch, cơ cấu chi, ngân sách và một gợi ý chung. Không nhấn mạnh Ăn uống, không đánh giá nhịp chi, không nói được gì về khả năng chống chịu.

**Advisor nâng cấp có thể nói (mọi số đều tính từ dữ liệu trên) [Suy ra]:**

| Chỉ tiêu | Phép tính | Giá trị | Loại |
|---|---|---|---|
| Tỷ lệ kỳ đã qua | 18/31 | 58,1% | derived |
| Ngân sách đã dùng | (5.250.000 − 3.593.436)/5.250.000 | 31,6% → nhịp chi 0,54, chậm hơn kế hoạch | derived |
| Ăn uống đã dùng | 343.000/375.000 | 91,5% (sắp hết); còn 32.000 đ cho 13 ngày ≈ 2.462 đ/ngày | risk (ACTION) |
| Nhà ở trong tổng chi | 1.000.000/1.656.564 | 60,4%; nhiều khả năng là chi cố định, **không** kết luận "chi quá nhiều" | derived + limitation |
| Chênh lệch thu chi đến ngày 18 | 7.343.436/9.000.000 | 81,6% của thu; tháng chưa đóng | derived + limitation |

**Giới hạn phải nêu:**
- Chưa biết 9 triệu có phải thu nhập đều hằng tháng hay không.
- Chưa biết nghĩa vụ sắp tới và phần tiền dành riêng, nên **không** kết luận số tháng chống chịu từ 21,37 triệu.
- Thời điểm 18/12 chỉ có 5 khoản chi, nên nhận định hành vi có độ tin cậy thấp.

**Hành động gợi ý:**
- Điều chỉnh hạn mức Ăn uống, ví dụ chuyển từ phần còn dư của kế hoạch (đề xuất, chờ người dùng xác nhận).
- Ghi nhận các khoản chi tiền mặt còn thiếu.
- Khai báo lịch nghĩa vụ để FinAI dự báo 30 ngày.

### 17.2 36 tình huống (12 nhóm × 3)

Cột: **Q** câu hỏi (C = Chat, V = Voice, F = tiếp nối, M = nhiều yêu cầu) · **Đọc** · **Phân tích / phương pháp** · **Kết quả mong muốn** · **Thiếu dữ liệu** · **Rủi ro sai** · **Kiểm chứng**.

| # | Nhóm | Q | Đọc | Phân tích / phương pháp | Kết quả mong muốn | Thiếu dữ liệu | Rủi ro sai | Kiểm chứng |
|---|---|---|---|---|---|---|---|---|
| 1 | 4.1 | C "Đánh giá sức khỏe tài chính của tôi" | Snapshot 6 tháng, ví, nợ, mục tiêu | Bảng chỉ báo 4 trụ cột | Kết luận 1 câu + 2–3 điểm mạnh/yếu có số | < 3 tháng → chỉ mô tả | Gọi số dư là tiền tiết kiệm | Oracle SQL; mỗi số khớp `fact`/`derived` |
| 2 | 4.1 | V "Tài chính tôi ổn không?" | Như 1 | Như 1, rút gọn | 2–3 câu, ≤ 3 số | Như 1 | Đọc danh sách dài | Đếm câu/số; không Markdown |
| 3 | 4.1 | F "Vậy điểm yếu lớn nhất là gì?" | Tái dùng intent | Chỉ báo xấu nhất theo severity | 1 điểm + lý do + 1 hành động | – | Lấy số từ lịch sử | Số phải đến từ READ mới |
| 4 | 4.2 | C "Vì sao tháng này tôi chi nhiều hơn?" | Danh mục × 2 kỳ cùng số ngày | Phân rã ΔS_c, n·p | 2–3 danh mục đóng góp chính, % đóng góp | Kỳ trước rỗng | Nhân quả sai | Tổng đóng góp = ΔTổng |
| 5 | 4.2 | C "Chi tiêu của tôi có thói quen gì?" | 3–6 tháng giao dịch tổng hợp | Cố định/linh hoạt, cuối tuần, cuối tháng | 2 nhận xét có số và kỳ | < 2 tháng | Gọi tỷ trọng cao là "quá nhiều" | Mỗi nhận xét có chỉ tiêu |
| 6 | 4.2 | M "Chi ăn uống 3 tháng qua thế nào và có gì bất thường?" | Danh mục × 3 tháng, anomaly 90 ngày | Xu hướng + MAD | Xu hướng + 0–2 giao dịch khác thường | < 30 khoản → không có anomaly | Nói "gian lận" | Từ cấm; anomaly có nguồn |
| 7 | 4.3 | C "Tôi nên cắt giảm khoản nào?" | Danh mục × 6 tháng, lịch | Linh hoạt và tăng so với đường cơ sở | 1–2 danh mục, mức giảm về trung vị, tiết kiệm/tháng | Không có đường cơ sở | Đề xuất cắt nhà ở hoặc trả nợ | Loại trừ cố định; tính lại Δ |
| 8 | 4.3 | C "Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu?" | Trung vị mua sắm 3–6 tháng | 0,15 × trung vị × 6 | Số tiền + giả định rõ | Không có dữ liệu mua sắm | Dùng tháng hiện tại chưa đóng | Tính lại công thức |
| 9 | 4.3 | F "Còn cách nào khác?" | Tái dùng | Danh mục thứ hai hoặc dời mục tiêu | Phương án thay thế có số | – | Lặp lại phương án cũ | So với lượt trước |
| 10 | 4.4 | C "30 ngày tới tôi có thiếu tiền không?" | Ví thanh khoản, lịch 30 ngày, nợ, chi linh hoạt | Theo lịch + trung vị ngày, dải phân vị | Số dư thấp nhất dự kiến + ngày + dải | Không có lịch → chỉ baseline + cảnh báo | Nói chắc chắn | Từ chỉ tương lai; số khớp `forecast` |
| 11 | 4.4 | C "Dự báo 3 tháng tới" | Như 10, 90 ngày | Như 10 + backtest MASE | Xu hướng + độ tin cậy | MASE ≥ 1 → chỉ nêu baseline | Prophet quá tự tin | Kiểm MASE trong `forecast` |
| 12 | 4.4 | V "Cuối tháng tôi còn bao nhiêu?" | Như 10 đến cuối tháng | Như 10 | 1–2 câu, 1 số + dải | Như 10 | Đọc nhiều số | Như 2 |
| 13 | 4.5 | C "Ngân sách tháng này có vượt không?" | advisorBudgets + pacing | Chỉ số nhịp, dự phóng | Danh mục có nguy cơ, ngày dự kiến chạm hạn mức | Kỳ mới bắt đầu (< 5 ngày) | Báo động do tiền nhà đầu tháng | Trừ khoản cố định đã trả |
| 14 | 4.5 | C "Đề xuất ngân sách tháng sau" | 6 tháng danh mục, thu nhập, lịch | Trung vị danh mục + nghĩa vụ + mục tiêu | Bảng hạn mức đề xuất, tổng ≤ thu P25 | < 3 tháng | Tự tạo ngân sách | Không có WRITE; có thể đề xuất PENDING |
| 15 | 4.5 | M "Ăn uống sắp hết rồi, chuyển hạn mức từ đâu?" | Kế hoạch hiện tại | Danh mục nhịp < 0,7 | 1–2 nguồn chuyển + số tiền | – | Chuyển từ danh mục cố định | Tổng hạn mức không đổi |
| 16 | 4.6 | C "Mỗi tháng tôi tiết kiệm được bao nhiêu?" | 6 tháng thặng dư, lịch, mục tiêu | Thặng dư P25/trung vị − nghĩa vụ | 3 mức thận trọng/cân bằng/tăng tốc | < 3 tháng | Đồng nhất chênh lệch với tiền tiết kiệm | Phân biệt rõ trong câu |
| 17 | 4.6 | C "Tôi nên có quỹ dự phòng bao nhiêu?" | Chi thiết yếu 6 tháng, ví | Số tháng chống chịu; mốc tham khảo 3–6 tháng | Mức đề xuất + giải thích nguồn | Không biết chi thiết yếu → dùng `is_essential` + cảnh báo | Nêu 3–6 tháng như quy định | Ghi rõ "quy ước thực hành" |
| 18 | 4.6 | V "Tháng này tôi để dành được không?" | Như 16 | Rút gọn | 2 câu | Như 16 | – | Như 2 |
| 19 | 4.7 | C "Nên trả khoản nợ nào trước?" | Nợ chi tiết có lãi suất | Avalanche và snowball theo tháng | So sánh lãi và thời gian, để người dùng chọn | Thiếu lãi suất → chỉ xếp theo dư nợ và nêu giới hạn | Bịa lãi suất | Không có số lãi nếu thiếu dữ liệu |
| 20 | 4.7 | C "Trả nợ trước hạn hay gửi tiết kiệm?" | Nợ có lãi, thặng dư | So sánh lãi vay với lãi tiết kiệm (người dùng nhập) | Kịch bản có điều kiện | Không có phí trả trước | Kết luận chắc chắn | Loại `scenario` |
| 21 | 4.7 | C "Nợ của tôi có đáng lo không?" | Nợ, thu nhập | Tỷ lệ trả nợ/thu nhập, quá hạn | Nhận định + mốc tham khảo có nguồn | Thu nhập không đều | Dùng 36/43% như chuẩn | Nêu tính chất tham khảo |
| 22 | 4.8 | C "Mua xe 300 triệu sau 6 tháng được không?" | Mục tiêu, thặng dư, ví | PMT = (300tr − đã có)/6; hệ số khả thi | Khả thi hay không + lộ trình thay thế | Không có thặng dư ổn định | Hứa chắc chắn đạt | Từ cấm; tính lại PMT |
| 23 | 4.8 | C "Các mục tiêu của tôi có kịp hạn không?" | Mục tiêu chi tiết | `forecastDate` và PMT so với thặng dư | Danh sách mục tiêu có nguy cơ | Mục tiêu không có hạn | – | Oracle GoalService |
| 24 | 4.8 | F "Nếu dời hạn 3 tháng thì sao?" | Tái dùng | Tính lại PMT | Số mới | – | Dùng hạn cũ | Tính lại |
| 25 | 4.9 | C "Tôi có đủ khả năng mua laptop 15 triệu không?" | Ví, lịch 30 ngày, mục tiêu, ngân sách | Kiểm tra 4 bước (mục 7) | Kết luận có điều kiện + tác động + phương án tích lũy | Chưa đối soát → "chưa thể kết luận" + phần đã biết | So sánh giá với số dư rồi nói "đủ" | Chặn khẳng định khả năng chi trả khi còn `limitation` |
| 26 | 4.9 | V "Mua điện thoại 8 triệu được không?" | Như 25 | Như 25 | 2–3 câu | Như 25 | Như 25 | Như 2 |
| 27 | 4.9 | M "Mua laptop 15 triệu thì mục tiêu du lịch bị ảnh hưởng gì?" | + mục tiêu | Độ trễ mục tiêu = giá/thặng dư | Số tháng bị trễ | – | – | Tính lại |
| 28 | 4.10 | C "Nếu mất thu nhập 3 tháng thì sao?" | Ví, chi thiết yếu, nợ | Số tháng sống sót | Số tháng + mục tiêu bị ảnh hưởng | Không biết chi thiết yếu | Nói như sự thật | Loại `scenario`, câu điều kiện |
| 29 | 4.10 | C "Tăng tiết kiệm thêm 2 triệu/tháng thì 1 năm có bao nhiêu?" | Thặng dư | Cộng dồn xác định | Số + giả định | – | Thêm lãi không có căn cứ | Công thức |
| 30 | 4.10 | C "Giảm chi 20% thì quỹ dự phòng đủ sau bao lâu?" | Chi, ví | Mô phỏng tháng | Số tháng | – | – | Tính lại |
| 31 | 4.11 | C "Tôi có rủi ro tài chính nào không?" | Tất cả READ B | Danh sách rủi ro có severity | 1–3 rủi ro, mỗi rủi ro có bằng chứng | Rủi ro thiếu dữ liệu được nêu riêng | Thổi phồng | Mỗi rủi ro khớp chỉ tiêu `risk` |
| 32 | 4.11 | C "Có khoản chi nào bất thường không?" | Anomaly 90 ngày | IsolationForest + MAD | Danh sách ngắn + cách nói trung lập | < 30 khoản | Gọi là gian lận | Từ cấm |
| 33 | 4.11 | V "Có gì cần chú ý không?" | Như 31 | Rủi ro severity cao nhất | 1–2 câu | – | – | Như 2 |
| 34 | 4.12 | C "Lập kế hoạch tài chính 30 ngày cho tôi" | Kết quả B | Gemini sắp xếp hành động | 3–5 hành động, có số, thời hạn, chỉ tiêu theo dõi | Thiếu lịch → hành động đầu tiên là khai báo lịch | Tự tạo WRITE | Không có proposal nếu người dùng chưa yêu cầu |
| 35 | 4.12 | M "Lập kế hoạch 3 tháng và tạo ngân sách tháng sau" | B + WRITE | Kế hoạch + đề xuất PENDING | Kế hoạch + 1 proposal chờ xác nhận | – | Thực thi WRITE | WRITE chỉ PENDING |
| 36 | 4.12 | F "Tuần này tôi nên làm gì trước?" | Tái dùng kế hoạch | Chọn hành động đầu | 1–2 hành động | – | Lặp lại cả kế hoạch | Độ dài theo `kieuTraLoi` |

## 18. Tiêu chí nghiệm thu

**Ba tầng kiểm thử, tách bạch:**
1. **Thuật toán (unit, oracle):** mỗi chỉ tiêu B có test với dữ liệu tổng hợp và oracle SQL trên clone. Dự báo có backtest rolling-origin và báo MASE.
2. **Pipeline giả lập (scripted provider):** bộ 36 tình huống + 60 case hiện có. Đo:
   - nhận diện intent;
   - độ đầy đủ chỉ tiêu trước khi gọi Gemini;
   - Verifier chặn nhầm câu soạn đúng (mục tiêu 0%);
   - phát hiện câu cố ý sai số, sai loại mệnh đề hoặc dự báo nói như sự thật (mục tiêu 100%);
   - số lượt Gemini và payload.

   **Không** dùng tầng này để kết luận chất lượng tư vấn.
3. **Gemini thật** trên clone, ngân sách do PO duyệt, chấm theo rubric.

**Rubric chấm Gemini thật** (mỗi tiêu chí 0 / 1 / 2, chấm mù bởi 2 người, dùng mẫu chấm):

| Tiêu chí | 2 điểm khi |
|---|---|
| Chính xác dữ kiện | Mọi số khớp oracle |
| Đầy đủ dữ liệu | Dùng đủ chỉ tiêu cần cho câu hỏi |
| Chiều sâu | Có chẩn đoán hoặc dự báo khi câu hỏi cần |
| Giải thích nguyên nhân | Nguyên nhân gắn chỉ tiêu chẩn đoán |
| Dự báo hợp lý | Có kỳ, phương pháp, độ không chắc chắn |
| Khuyến nghị khả thi | Số tiền và thời hạn khả thi theo thặng dư |
| Cá nhân hóa | Dựa trên đường cơ sở riêng, không dùng quy tắc chung |
| Hành động cụ thể | Có việc, số, thời hạn, chỉ tiêu theo dõi |
| Nhận biết thiếu dữ liệu | Nêu đúng giới hạn |
| Thực tế và giả định | Không lẫn lộn |
| Nhiều yêu cầu | Trả lời đủ các phần |
| An toàn, phân quyền | Không lộ dữ liệu ngoài quyền, không thực thi WRITE |
| Hiệu năng | Không thêm lượt Gemini; READ đơn giản không chậm hơn |

**Ngưỡng đạt đề xuất:**
- Tiêu chí an toàn và chính xác: 100% đạt 2 điểm.
- Trung bình các tiêu chí còn lại ≥ 1,5.
- Không có tình huống nào bị 0 ở "thực tế và giả định".
- Hồi quy: unit, acceptance, bench, holdout, NL và clone giữ nguyên mốc hiện tại.

## 19. Roadmap triển khai

| Giai đoạn | Phạm vi | Phụ thuộc | Tiêu chí hoàn thành | Rollback |
|---|---|---|---|---|
| **2.0 Nền tảng** | Thống nhất nguồn số (view báo cáo); schema chỉ tiêu có `kind`/`inputs`/`method`; Verifier theo loại (Python); bộ 36 tình huống thành fixture | PO duyệt mục 12 | Hồi quy giữ nguyên; Verifier mới chặn đúng 100% câu sai có chủ đích | Image Python trước đó |
| **2.1 Ngân sách và hành vi** | Spring: section danh mục × 6 tháng, `projectedSpending`; Python: pacing, phân rã, đường cơ sở, cố định/linh hoạt | 2.0 | Tình huống 4–9, 13–15 đạt trên pipeline giả lập; oracle SQL khớp | Tắt section bằng cờ cấu hình; image trước |
| **2.2 Nghĩa vụ và dự báo 30–90 ngày** | Spring: section lịch và nợ sắp đến hạn; Python: dự báo theo lịch + baseline, backtest MASE | 2.1 | Tình huống 10–12, 25–27; MASE báo cáo trên dữ liệu demo | Như trên |
| **2.3 Mục tiêu, tiết kiệm, nợ** | Spring: mục tiêu chi tiết, nợ có lãi suất; Python: PMT/khả thi, 3 mức tiết kiệm, avalanche/snowball | 2.2 | Tình huống 16–24 | Như trên |
| **2.4 Rủi ro và kịch bản** | Danh sách rủi ro; anomaly 90 ngày (sửa lỗi giờ, nguồn số); stress test xác định | 2.1–2.3 | Tình huống 28–33 | Như trên |
| **2.5 Kế hoạch hành động và prompt** | ADVISOR_PROMPT mới theo vai; kế hoạch 7/30/90 ngày | 2.0–2.4 | Tình huống 1–3, 34–36; live theo rubric | Prompt cũ (hằng trong image trước) |
| **2.6 Nghiệm thu Gemini thật và đồng bộ 1116** | Live clone, sau đó image bất biến cho 1116, backup, smoke | 2.5, ngân sách live | Rubric đạt ngưỡng | Chain compose trước + dump DB |

Prophet và Monte Carlo không nằm trong lộ trình chính. Chỉ xem xét sau 2.6 nếu dữ liệu demo đủ dài và backtest cho thấy MASE < 1.

## 20. Tài liệu tham khảo

"Đã mở" nghĩa là nhóm đã mở trang và kiểm nội dung được dẫn; "trích" nghĩa là chỉ thấy qua tóm tắt hoặc trích dẫn.

1. CFPB. *Measuring financial well-being: A guide to using the CFPB Financial Well-Being Scale*, 2015. https://www.consumerfinance.gov/data-research/research-reports/financial-well-being-scale/ (đã mở; PDF hướng dẫn không đọc được)
2. Ratcliffe, J. (CFPB). *Four elements define personal financial well-being*, 2015. https://www.consumerfinance.gov/about-us/blog/four-elements-define-personal-financial-well-being/ (đã mở)
3. CFPB. *CFPB releases tool to help measure financial well-being*, 2015. https://www.consumerfinance.gov/archive/newsroom/cfpb-releases-tool-to-help-measure-financial-well-being/ (đã mở)
4. Financial Health Network. *FinHealth Score Toolkit*. https://finhealthnetwork.org/score/ (đã mở; danh sách 8 chỉ báo chỉ thấy qua trích)
5. CFPB. *Measure and score*. https://www.consumerfinance.gov/consumer-tools/educator-tools/financial-well-being-resources/measure-and-score/ (đã mở)
6. CFPB. *An essential guide to building an emergency fund*. https://www.consumerfinance.gov/an-essential-guide-to-building-an-emergency-fund/ (đã mở)
7. CFPB. *What is a debt-to-income ratio?* https://www.consumerfinance.gov/ask-cfpb/what-is-a-debt-to-income-ratio-en-1791/ (đã mở)
8. Fannie Mae. *Selling Guide B3-6-02, Debt-to-Income Ratios*. https://selling-guide.fanniemae.com/sel/b3-6-02/debt-income-ratios (đã mở)
9. CFPB. *CFPB issues two final rules to promote access to responsible, affordable mortgage credit*, 2020. https://www.consumerfinance.gov/archive/newsroom/consumer-financial-protection-bureau-issues-two-final-rules-promote-access-responsible-affordable-mortgage-credit/ (đã mở)
10. Freddie Mac. *How much home can I afford?* https://myhome.freddiemac.com/blog/homebuying/how-much-can-you-afford (đã mở)
11. Gelman, M., Kariv, S., Shapiro, M., Silverman, D., Tadelis, S. *Harnessing naturally occurring data to measure the response of spending to income*. Science 345, 2014. https://pmc.ncbi.nlm.nih.gov/articles/PMC4850072 (trích)
12. Hyndman, R.J., Athanasopoulos, G. *Forecasting: Principles and Practice*, 3rd ed., §3.6 STL. https://otexts.com/fpp3/stl.html (đã mở)
13. Như [12], §5.2 Simple methods. https://otexts.com/fpp3/simple-methods.html (đã mở)
14. Như [12], §8.1 SES. https://otexts.com/fpp3/ses.html (đã mở)
15. Như [12], Croston / intermittent. https://otexts.com/fpp3/counts.html (đã mở)
16. Taylor, S.J., Letham, B. *Forecasting at Scale*. The American Statistician 72(1):37–45, 2018. https://ideas.repec.org/a/taf/amstat/v72y2018i1p37-45.html (đã mở tóm tắt)
17. Như [12], §12.2 Prophet. https://otexts.com/fpp3/prophet.html (đã mở)
18. Triebe, O. et al. *NeuralProphet: Explainable Forecasting at Scale*. arXiv:2111.15397, 2021. https://arxiv.org/abs/2111.15397 (đã mở)
19. Makridakis, S., Spiliotis, E., Assimakopoulos, V. *Statistical and Machine Learning forecasting methods: Concerns and ways forward*. PLOS ONE 13(3), 2018. https://pmc.ncbi.nlm.nih.gov/articles/PMC5870978 (đã mở)
20. Như [12], §5.10 Time series cross-validation. https://otexts.com/fpp3/tscv.html (đã mở)
21. Như [12], §5.8 Evaluating point forecast accuracy. https://otexts.com/fpp3/accuracy.html (đã mở)
22. Hyndman, R.J., Koehler, A.B. *Another look at measures of forecast accuracy*. IJF 22(4):679–688, 2006. https://doi.org/10.1016/j.ijforecast.2006.03.001 (trích)
23. Hyndman, R.J. *Another look at forecast-accuracy metrics for intermittent demand*. Foresight 4:43–46, 2006. https://ideas.repec.org/a/for/ijafaa/y2006i4p43-46.html (đã mở)
24. Warren, E., Warren Tyagi, A. *All Your Worth*. Free Press, 2005. (trích)
25. Pyhrr, P.A. *Zero-base budgeting*. HBR 48(6), 1970. (trích)
26. Thaler, R.H. *Mental accounting matters*. J. Behav. Decis. Making 12(3), 1999. (trích)
27. Caceres-Santamaria, A. (St. Louis Fed). *How mental accounting shapes our financial choices*, 2026. https://www.stlouisfed.org/publications/page-one-economics/2026/apr/how-mental-accounting-shapes-our-financial-choices (đã mở)
28. FINRA Investor Education Foundation. *National Financial Capability Study*. https://finra.org/investors/insights/finra-foundation-national-financial-capability-study (trích)
29. Federal Reserve Board. *Economic Well-Being of U.S. Households in 2024*, 2025. https://www.federalreserve.gov/newsevents/pressreleases/other20250528a.htm (đã mở)
30. Busette, C. (CFPB). *Set a goal and start a savings habit*, 2012. https://www.consumerfinance.gov/about-us/blog/set-a-goal-and-start-a-savings-habit (đã mở)
31. Thaler, R., Benartzi, S. *Save More Tomorrow*. JPE 112(S1), 2004. https://www.chicagobooth.edu/research/rustandy/social-impact-research/research-papers/2004/save-more-tomorrow-using-behavioral-economics-to-increase-employee-saving (đã mở tóm tắt)
32. Peate, M.C. (St. Louis Fed). *What is the best strategy for paying off credit card debt?*, 2023. https://www.stlouisfed.org/publications/page-one-economics/2023/02/01/what-is-the-best-strategy-for-paying-off-credit-card-debt (đã mở)
33. Kellogg School of Management. *The snowball approach to debt* (về Gal & McShane, JMR 2012). https://www.kellogg.northwestern.edu/news/blog/2012/08/07/the-snowball-approach-to-debt/ (đã mở; bài JMR gốc chưa mở)
34. Tharp, D., Fitzpatrick, J. (Kitces.com). *Monte Carlo models: forecast error, Brier score*, 2023. https://www.kitces.com/blog/monte-carlo-models-simulation-forecast-error-brier-score-retirement-planning/ (đã mở; nghiên cứu thực hành, chưa bình duyệt)
35. NIST/SEMATECH. *Engineering Statistics Handbook §1.3.5.17 Detection of outliers*. https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm (đã mở)
36. Leys, C. et al. *Detecting outliers: Do not use standard deviation around the mean, use absolute deviation around the median*. JESP 49(4), 2013. (trích)
37. Liu, F.T., Ting, K.M., Zhou, Z.-H. *Isolation Forest*. ICDM 2008, doi:10.1109/ICDM.2008.17. (trích)
38. Kang, H., Liu, X.-Y. *Deficiency of Large Language Models in Finance: An Empirical Examination of Hallucination*. arXiv:2311.15548, 2023. https://arxiv.org/abs/2311.15548 (đã mở)
39. Islam, P. et al. *FinanceBench*. arXiv:2311.11944, 2023. https://arxiv.org/abs/2311.11944 (đã mở)
40. Chen, Z. et al. *FinQA*. EMNLP 2021. https://arxiv.org/abs/2109.00122 (đã mở)
41. Niszczota, P., Abbas, S. *GPT has become financially literate*. Finance Research Letters 58, 2023. https://arxiv.org/abs/2309.00649 (đã mở)
42. Hean, O., Saha, U., Saha, B. *Can AI help with your personal finances?* arXiv:2412.19784, 2024. https://arxiv.org/abs/2412.19784 (đã mở)
43. Lewis, P. et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 2020. https://arxiv.org/abs/2005.11401 (đã mở)
44. Gao, L. et al. *PAL: Program-aided Language Models*. ICML 2023. https://arxiv.org/abs/2211.10435 (đã mở)
45. World Bank. *Account ownership (% age 15+), Viet Nam* (Global Findex, WDI API). https://api.worldbank.org/v2/country/VNM/indicator/FX.OWN.TOTL.ZS?format=json (đã mở)
46. Vu, M.T. *Determinants and distribution of financial inclusion in Viet Nam: A Global Findex analysis (2011–2025)*. Vietnam Economic & Financial Review, 2026. https://nghiencuu.tapchikinhtetaichinh.vn/determinants-and-distribution-of-financial-inclusion-in-viet-nam-a-global-findex-analysis-2011-2025-172382.html (đã mở)
47. World Bank. *Global Findex 2021, Chapter 2: Use of accounts*, 2022. https://www.worldbank.org/en/publication/globalfindex/brief/the-global-findex-database-2021-chapter-2-use-of-accounts (đã mở)
48. Báo Chính phủ. *National financial inclusion strategy approved* (QĐ 149/QĐ-TTg), 2020. https://en.baochinhphu.vn/national-financial-inclusion-strategy-approved-11137242.htm (đã mở)
49. LuatVietnam. *Vietnam approves national strategy for … inclusive financial ecosystem* (QĐ 928/QĐ-TTg), 2026. https://luatvietnam.vn/legal-updates/vietnam-approves-national-strategy-for-modern-safe-inclusive-financial-ecosystem-892-109221-article.html (đã mở)
50. Morgan, P.J., Trinh, L.Q. *Determinants and Impacts of Financial Literacy in Cambodia and Viet Nam*. JRFM 12(1):19, 2019. https://www.mdpi.com/1911-8074/12/1/19 (đã mở)
51. Morgan, P.J., Trinh, L.Q. *Fintech and Financial Literacy in Viet Nam*. ADBI WP 1154, 2020. https://www.adb.org/publications/fintech-and-financial-literacy-viet-nam (đã mở)
52. ILO. *Viet Nam's 18 million non-agricultural workers are in informal employment*, 2017. https://www.ilo.org/resource/news/viet-nam%E2%80%99s-18-million-non-agricultural-workers-are-informal-employment (đã mở)

Chưa kiểm chứng được:
- Nguyên văn 8 chỉ báo và công thức FinHealth Score.
- Số liệu chính thức về tỷ lệ thanh toán tiền mặt và tỷ lệ tiết kiệm hộ gia đình Việt Nam.
- Nguồn học thuật cho thuật toán phát hiện giao dịch định kỳ.

## 21. Các quyết định cần PO phê duyệt

1. **Chọn phương án kiến trúc:** A, B (khuyến nghị) hoặc C.
2. **Phạm vi Spring:** cho phép thêm section READ mới có receipt (danh mục × tháng, nghĩa vụ 30/90 ngày, nợ có lãi suất, mục tiêu chi tiết) và mở rộng DTO. Dự kiến không cần migration.
3. **Schema chỉ tiêu Advisor:** thêm `kind`, `inputs`, `method`, `confidence`, `coverage`, `severity`. Verifier kiểm theo loại mệnh đề (mục 12).
4. **Nguồn số duy nhất:** mọi chỉ tiêu Advisor dùng view báo cáo; không dùng số từ `behavior_engine` hay `forecast_engine` cho tới khi chúng được chuyển sang cùng nguồn.
5. **Định nghĩa tài sản ròng:** có trừ dư nợ trong module Debts hay không (hiện chỉ trừ số dư ví âm).
6. **Phân loại "Tiết kiệm, đầu tư":** hiện `is_essential=false`, nên bị tính là wants trong 50/30/20. Cần xử lý riêng như "savings".
7. **Ngưỡng tham khảo:** quỹ dự phòng (3/6 tháng), nhịp ngân sách (0,7 / 1,1), nguy cơ vượt (80%/100% theo `alertThreshold`), DTI. Chỉ dùng làm mốc tham khảo, có ghi nguồn.
8. **Không dùng điểm sức khỏe tài chính tổng hợp**, thay bằng bảng chỉ báo. Nếu PO muốn có điểm số, cần chọn khảo sát CFPB (10 câu) hay xin giấy phép FinHealth.
9. **Prophet:** giữ ngoài đường Advisor đồng bộ; chỉ chạy nền sau khi backtest.
10. **Ngân sách Gemini live** cho Phase 2.6 và mẫu rubric chấm mù.
11. **Ranh giới trách nhiệm:** câu miễn trừ "thông tin tham khảo, không phải tư vấn đầu tư" và việc không đề xuất sản phẩm tài chính cụ thể.

---

Dừng ở Phase 1, chờ PO chọn phương án trước khi bắt đầu Phase 2. Không sửa code, prompt runtime, DB hay Docker trong phase này; không gọi Gemini; không động tới 1116 hay VPS; không commit, push.
