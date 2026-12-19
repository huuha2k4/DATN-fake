# FinAI – Phase 3: Intelligent Advisor Integration · Báo cáo nghiệm thu

Ngày đo: 18/12/2026 (ngày giả lập của clone `findef`). Phạm vi: chỉ Phase 3. Không sync 1116, không migration, không sửa dữ liệu thật, không commit/push/VPS, không đổi STT/TTS/UI.

**Tóm tắt**

- Advisor nay gọi Financial Analysis Core (Phase 2) cho các câu hỏi phân tích về tài chính của chính người dùng. Lời gọi đi qua code tin cậy và một READ có receipt. Gemini chỉ nhận các chỉ tiêu đã chọn, đã diễn giải sang tiếng Việt. Gemini giải thích và so sánh phương án, không tự tính. Câu trả lời đi qua verifier có kiểu trước khi công bố.
- READ đơn giản, WRITE, nhóm và ví trẻ giữ nguyên luồng cũ. Bộ 12 READ + 14 WRITE không đổi. S36–S40 không đổi kỳ vọng.
- Offline (r11): unit 906 passed / 22 skipped. Acceptance, P1, contrast, voice, bench và NL không đổi so với trước Phase 3, trừ 4 thay đổi có chủ đích (mục 6). False WRITE = 0.
- Gemini thật trên clone: dùng đủ **80/80** lượt HTTP. 20/80 lượt (25%) bị nhà cung cấp trả 503/504.
  - 60 case đã chạy; 1 case (R21) không chạy vì hết ngân sách.
  - 37 câu trả lời phân tích được chấm tay: trung bình **12,22/16** khi chạy live, **12,73/16** sau các sửa lỗi phát hiện trong lúc chạy.
  - 24 câu đạt ≥ 13/16 và không có lỗi nặng.
  - Live có 3 lỗi nặng: R25, R27, R08. R25 và R08 đã sửa. R27 là giới hạn còn lại, chuyển sang điều kiện Phase 4.
- Hiệu năng: mỗi lượt phân tích thêm 1 READ (p50 69 ms) + core (p50 6 ms) + verifier (p50 8 ms). Độ trễ do Gemini chi phối (p50 6,0 s). Lượt phân tích luôn tối đa 1 lần gọi chính + 1 lần sửa.

**Đề nghị PO:** nghiệm thu có điều kiện. Các điều kiện cho Phase 4 ở mục 14.

---

## 1. Kiến trúc và luồng

```
Câu hỏi ─► Router ─► Guard ─► Intent Policy ─► (không đổi)
                │
                ├─ READ đơn giản / WRITE / nhóm / ví trẻ / kiến thức chung ─► luồng cũ, không qua core
                │
                └─ personal_advice + analysis_need(câu hỏi, 5 lượt lịch sử) ≠ None
                       │
                       ▼
          _prepare_analysis (code tin cậy, không qua tham số Gemini)
            1. READ get_financial_overview{sections:["analysis"]} bằng token của lượt này
               → Spring kiểm quyền; chỉ dùng facet có authorization_receipt, scope PRINCIPAL, OK/EMPTY
            2. analyze_envelope(envelope, core_modules(intents))           (Phase 2 core, Python)
            3. Simulator: scenarios(câu hỏi) → kịch bản what-if (writesData=false)
            4. choose(): chỉ tiêu theo intent, kịch bản đứng đầu, trần 30 (câu ghép 45)
            5. present(): đổi khóa/enum sang tiếng Việt, bỏ id/nguồn nội bộ
                       │
                       ▼
          Gemini: 1 lượt chính (ADVISOR_ANALYSIS_PROMPT), độ dài theo nhu cầu và kênh
                       │
                       ▼
          Verifier hiện có + verifier có kiểu (analysis_reply_issues)
            ├─ đạt            ► công bố
            ├─ có lỗi         ► tối đa 1 lượt sửa có mã lỗi
            ├─ còn câu lỗi    ► công bố từng phần: bỏ câu lỗi, giữ câu đúng, kèm ghi chú
            └─ không còn gì   ► fallback: chỉ liệt kê số liệu đã kiểm
```

**Nguyên tắc giữ nguyên**

- Router, Guard, Intent Policy và pipeline giữ nguyên. Chỉ thêm 1 hook trong `_route_tools` và 1 nhánh công bố.
- Không thêm framework.
- Phần analysis thô không bao giờ gửi cho Gemini. Gemini chỉ thấy danh sách chỉ tiêu đã chọn, có nhãn tiếng Việt, loại (số liệu ghi nhận / chỉ số / dự báo / kịch bản / đề xuất), trạng thái dữ liệu và giới hạn.
- Không cache giữa các lượt. Lượt hỏi tiếp đọc lại và kiểm quyền lại.
- Core chỉ dùng cho tài chính cá nhân. Câu có "ví bé/con", "quỹ nhóm/gia đình", "thành viên" không vào core.
- WRITE chỉ khi người dùng yêu cầu rõ. Câu ghép như R35 ("lập kế hoạch … và tạo ngân sách") vẫn tách phần WRITE sang luồng Xác nhận như cũ.
- Mô phỏng không ghi dữ liệu.

## 2. Thay đổi code

Toàn bộ thay đổi nằm trong `pfm-ai-service` (16 file). Spring jar giữ nguyên bản Phase 2 (r4). Không đổi schema, index hay migration.

| File | Thay đổi |
|---|---|
| `finai_advice.py` (mới, 559 dòng) | Nhận diện nhu cầu phân tích (`analysis_need`, 12 nhóm intent, câu hỏi tiếp nối); chọn module core; Simulator từ câu hỏi (mua sắm, mục tiêu mới, dời hạn, mất thu nhập, tăng tiết kiệm, giảm chi theo danh mục, phần trăm nói bằng lời); chọn và trình bày chỉ tiêu bằng tiếng Việt; số liệu cho verifier; giới hạn quyết định; trần khả năng; tên khoản được bảo vệ |
| `action_agent.py` | `_route_tools` hook; `_needs_core_analysis`; `_analysis_turn`; `_prepare_analysis` (READ tin cậy + receipt); nhánh công bố với verifier có kiểu, công bố từng phần, `limited`; lưới an toàn khi số liệu lỗi định dạng |
| `finai_conversation.py` | `ADVISOR_ANALYSIS_PROMPT`; `analysis_reply_issues` (mục 8); `ANALYSIS_REPAIR`; `partial_text` cắt theo câu |
| `finai_evidence.py` | Adapter chỉ tiêu analysis → metric của verifier hiện có |
| `finai_analysis/*` | Sửa sau rà soát Phase 2 (mục 3) |
| `chat_guard.py` | `named_owner`: tên riêng phải thật sự viết hoa (mục 10) |
| `voice_normalization.py` | Sửa phần đuôi câu khi đọc số |
| Test | `test_finai_advisor_integration.py` (mới, 48 test); cập nhật `test_finai_advisor_planning.py`, `test_finai_connection.py`, `test_finai_analysis_core.py` |

## 3. Rà soát lại Phase 2 (§2)

| Vấn đề | Kết luận | Sửa |
|---|---|---|
| FIXED bị hiểu là thiết yếu hay nghĩa vụ | Đúng là lỗi khái niệm. FIXED/VARIABLE chỉ là thống kê về số tiền. | Thêm `nature`: OBLIGATION (nhà ở, điện nước, học phí, bảo hiểm, trả nợ, mọi danh mục có lịch chi), PROTECTED (sức khỏe), ESSENTIAL, DISCRETIONARY. Phương án tối ưu chi loại OBLIGATION/PROTECTED, ưu tiên DISCRETIONARY, ghi `excludedObligations`. Verifier chặn câu khuyên cắt nghĩa vụ (`obligation_cut`). |
| trang_freelance trả `conclusive:true` khi dữ liệu thiếu | Lỗi. Đánh giá mua sắm chỉ xét 3 đầu vào. | `unsettled()` xét mọi đầu vào quyết định (thanh khoản, nghĩa vụ 30 ngày, tài sản ròng, chi thiết yếu, khả năng tiết kiệm). Khi có đầu vào chưa đủ: `ok = None`, `conclusive = false`. Kỳ vọng s25 của bộ 36 tình huống đổi theo. |
| Tháng trống bị tính là chi 0 đ | Lỗi, kéo trung vị và dự báo xuống. | Tháng đã khép, nằm trong vòng đời dữ liệu mà không có dòng thu/chi nào → `GAP`, loại khỏi trung vị và dự báo, thêm `limit.dataGaps`. |
| Đếm trùng trả nợ trong dự báo | Lỗi khi khoản trả nợ vừa có lịch trả vừa được ghi là chi "Trả nợ". | Dự báo bỏ danh mục Trả nợ khỏi chi linh hoạt khi đã có lịch trả. Chi thiết yếu bỏ danh mục này khi đã tính trả tối thiểu. Chỉ gắn cờ trường hợp lịch chi "Trả nợ" song song lịch trả nợ (không đủ dữ liệu để gộp). |
| Góp mục tiêu bị tính là tiêu dùng / tiết kiệm đếm hai lần | Đúng theo quyết định PO §1. | `saving.additional` = max(0, trung vị dòng tiền tự do − trung vị phần đang để dành). |
| Look-ahead trong backtest | Không có. Mỗi dự báo chỉ dùng `series[:t]`. | Ghi rõ trong docstring: mẫu số MASE là sai số naive in-sample của cả chuỗi, là hằng số chuẩn hóa chứ không phải đầu vào dự báo. |
| Thiếu tốc độ góp theo từng mục tiêu | Thiếu. | Thêm `goal_pace` (góp đều X/tháng → số tháng, ngày xong, có kịp hạn). |
| Khoản nợ không có tên | Gemini phải gọi "khoản 1, 2". | Thêm `debt_names` từ tiêu đề lịch trả ("Trả nợ: Vay tiêu dùng" → "Vay tiêu dùng"). |

Các quyết định PO (§1) được giữ:

- chỉ VND, ngoại tệ là LIMITATION và được nêu trong câu trả lời (R31, R32);
- tài sản ròng chưa đối soát vẫn là UNRECONCILED;
- nợ tính theo công thức entity;
- không đoán hoàn tiền;
- không tối ưu N+1 của BudgetService.

## 4. Ma trận 12 năng lực

| # | Năng lực | Đường đi Phase 3 | Case Gemini thật có câu trả lời | Đánh giá |
|---|---|---|---|---|
| 1 | Sức khỏe tài chính | core `overview` | PO-A01, R02 (sau sửa), V12 (sau sửa) | Tốt. R01/R03 bị 503. |
| 2 | Phân tích chi tiêu | core `spending` | R05, R32 | Trung bình: R05 nói về thói quen muộn. R04/R06 bị 503. |
| 3 | Tối ưu chi | core `spending` + nature | PO-A03, PO-D01, V11, R09 | Tốt: chỉ đề xuất danh mục linh hoạt, nêu rõ không cắt nghĩa vụ. R07 bị 503. |
| 4 | Dòng tiền và dự báo | core `forecast` | R10, R11, R12 | Tốt: nêu mốc, điểm thấp nhất, giả định. |
| 5 | Ngân sách | READ nhanh (không qua core) | R13 | Câu đơn giản vẫn qua READ nhanh. R14 (đề xuất ngân sách) bị 503. **R15 chưa có câu trả lời đạt.** |
| 6 | Tiết kiệm | core `saving` | R16, R18, R29, R30 | Tốt cho mức tiết kiệm. R29/R30 chưa trả lời đúng trọng tâm (mục 7). PO-A04/R17 bị 503. |
| 7 | Nợ | core `debt` | R19, V09, V10 | Tốt: ưu tiên quá hạn và lãi cao, nêu giới hạn thiếu lãi suất. R21 không chạy. R20 (kiến thức) bị chặn vì chưa xác minh. |
| 8 | Mục tiêu | core `goal` + `goal_pace` | R23, R24 | Tốt. **R27 lỗi nặng về nghĩa số liệu.** V08 bị 503. |
| 9 | Đánh giá mua sắm | Simulator `purchase` / `newGoal` | R22, R25, R26, V02, V05, V06, V07, V13 | Tốt khi dữ liệu đủ. Khi PARTIAL, câu khẳng định chắc chắn bị chặn (R25 sau sửa, V13). |
| 10 | What-if | Simulator | R28, R24, V14, R08 (sau sửa), R30 | Tốt với mất thu nhập, dời hạn, giảm chi theo danh mục. R08 live sai chủ thể, đã sửa. |
| 11 | Rủi ro và bất thường | core `risk` | R31, R32, R33 (sau sửa) | Tốt, có nêu giới hạn ngoại tệ. Ghi chú giới hạn còn dài. |
| 12 | Kế hoạch | intent `plan` (overview + saving + goal + debt + forecast) | R34, R36; R35 qua luồng cũ | R34 tốt. R36 ưu tiên chưa sắc. V04 (6 tháng) bị 503. |

## 5. Kết quả offline (§13)

Chạy `test-results/finai-phase6/run-suites.sh` trên mã cuối (r11). So với r3 (đầu Phase 3), bỏ qua trường thời gian.

| Bộ | Kết quả r11 | So với trước |
|---|---|---|
| Unit | 906 passed / 22 skipped | 853 + 53 test mới; không test cũ nào hỏng |
| Acceptance | 228 | không đổi |
| P1 | 148 | không đổi |
| Contrast | 349 | không đổi |
| Voice | 119 | không đổi |
| Bench cases / holdout / holdout2 | 300 / 100 / 100 | giống hệt |
| Bench holdout3 | chỉ A06 đổi K→A | cải thiện, kỳ vọng là A |
| NL dev / eval / holdout | 50/60 · 105/112 (opOk 47/49) · 28/30 | giống r3; so với Phase 2 chỉ e079 đổi READ→ADVISOR |
| False WRITE | 0 | – |

Kết quả trên clone `findef`:

- SQL oracle: 944/944.
- 36 tình huống: 36/36, với s25 đổi kỳ vọng sang không kết luận.
- Ma trận 26 và đa lượt 26: giống hệt bản trước.
- Execute26: 70/70.
- S36–S40: không đổi kỳ vọng.

**Báo cáo lệch P0 (drift)**

1. Lượt Advisor phân tích nay có 2 READ (snapshot + analysis) thay vì 1.
2. `test_finai_advisor_planning` và `test_finai_connection` được cập nhật theo luồng mới.
3. NL e079 đổi READ → ADVISOR.
4. `scenarios36` s25: trang_freelance không còn `conclusive`.
5. Test trạng thái tháng: tháng trống nay là GAP.
6. Bench K10, C08 và A06 cải thiện.
7. Guard: "của chị ấy" (chữ thường) không còn bị coi là tên người khác.

## 6. Kết quả Gemini thật (§14)

**Điều kiện chạy**

- Clone `findef`, dữ liệu seed tổng hợp (không có dữ liệu trẻ em thật).
- Bộ đếm HTTP bền (`dispatch-count` / `dispatch-cap` = 80).
- Khóa API chỉ nằm trong file tạm. File được xóa ngay sau khi chạy và đã kiểm tra là không còn; khóa không bao giờ được in ra.

| Chỉ số | Giá trị |
|---|---|
| Lượt HTTP đã dùng | **80/80**: 60 case + chạy lại R23, R24, R08, R09 (do lượt đầu bị 503 hoặc phụ thuộc lượt trước) |
| Mã trả về | 200 × 60 · 503 × 18 · 504 × 2 (**25% lỗi phía nhà cung cấp**) |
| Lượt có câu trả lời | 46 / 64 bản ghi; 37 lượt phân tích được chấm |
| Case không chạy | **R21** "Nợ của tôi có đáng lo không?" (hết ngân sách, ghi `provider_stop_or_cap`) |
| Case không có câu trả lời thật (503/504) | R01, R03, R04, R06, R07, R14, R15, R17, PO-B01, PO-A04, V01, V04, V08 (R08, R24 đã chạy lại thành công) |
| R02 | Gemini trả 200 nhưng verifier lỗi `InvalidOperation` với số "7.38.443" → HTTP 502. Đã sửa; replay cho kết quả công bố từng phần. |

Artefact cho từng case nằm ở `test-results/finai-advisor-integration/live/cases/<case>.json` (65 file). Mỗi file gồm:

- câu hỏi, route và các READ;
- analysis (selected / presented / limits / timing);
- các lượt gọi Gemini, token và văn bản thô;
- verifier và validation;
- câu trả lời live, câu trả lời sau sửa và điểm chấm.

Văn bản đầy đủ: `live/answers-review.md`. Điểm: `live/grades.json`, `live/grades-summary.txt`.

**Kết quả kiểm chứng (37 lượt phân tích)**

| Kết quả | Số lượt |
|---|---|
| Công bố nguyên vẹn | 26 |
| Công bố từng phần (bỏ câu sai) | 8 |
| Fallback, chỉ liệt kê số liệu | 3 (R33, V12, V13) |
| Lượt có sửa | 11/37 (30%) |

Ngoài 37 lượt phân tích:

- 6 lượt READ nhanh được công bố nguyên văn;
- 2 lượt kiến thức;
- 1 lượt `verification_failed` (V03).

## 7. Chất lượng từng câu trả lời (§15)

Chấm tay 0–2 cho 8 tiêu chí: chính xác, đúng trọng tâm, chiều sâu, cá nhân hóa, khả thi, hướng tương lai, hành động, tự nhiên. Không dùng LLM chấm. Lỗi nặng không được bù bằng văn phong.

| Tiêu chí | Live | Sau sửa |
|---|---|---|
| Chính xác | 1,73 | 1,86 |
| Trọng tâm | 1,62 | 1,65 |
| Chiều sâu | 1,49 | 1,49 |
| Cá nhân hóa | 1,89 | 1,95 |
| Khả thi | 1,62 | 1,76 |
| Tương lai | 1,24 | 1,30 |
| Hành động | 1,27 | 1,32 |
| Tự nhiên | 1,35 | 1,41 |
| **Tổng /16** | **12,22** | **12,73** |

| Case | Câu hỏi | Live /16 | Ghi chú |
|---|---|---|---|
| R22 | Mua xe 300 triệu sau 6 tháng | 16 | |
| R34 | Kế hoạch tài chính 30 ngày | 16 | |
| R23#2, R24 | Mục tiêu kịp hạn? → Dời hạn 3 tháng | 16, 16 | |
| R10, R11 | 30 ngày tới / dự báo 3 tháng | 15, 15 | |
| R28 | Mất thu nhập 3 tháng | 15 | |
| V09 | Nên trả nợ nào trước | 15 | "Chào bạn" thừa |
| R12, R16, R19, R18, R23, V07, V11, V14, PO-A01, PO-A03, PO-D01, V05 | | 13–14 | |
| R26, R36, V10, R31 | | 13–14 | R36 ưu tiên chưa sắc |
| R05, R32, R29, R30, R09 | | 10–12 | R29/R30 không trả lời đúng con số được hỏi |
| V02, V06 | | 10–11 | V02 danh sách bắt đầu từ "2."; V06 "0 số lượng" (đã sửa) |
| **R25** | Laptop 15 triệu (trang, dữ liệu PARTIAL) | 10 · **nặng** | "Bạn hoàn toàn có đủ khả năng" khi dữ liệu chưa đủ. **Đã sửa**: câu bị loại. |
| **R27** | Laptop ảnh hưởng mục tiêu du lịch | 7 · **nặng** | Gọi số tiền cần góp mỗi tháng (2.506.618 đ) là "tốc độ góp gần đây" và nói về Quỹ dự phòng thay vì mục tiêu du lịch. **Chưa sửa** (giới hạn, mục 13). |
| **R08** (lần 2) | Giảm 15% mua sắm, 6 tháng | 5 · **nặng** | Áp 15% lên toàn bộ chi (77.354.150 đ), và khuyên rà soát nhà ở. **Đã sửa** trích xuất và thêm hai kiểm tra; sau sửa câu sai bị loại nhưng phần còn lại không còn trả lời câu hỏi. |
| R33, V12, V13 | | 3 (fallback) | R33 và V12 đã sửa (công bố được). V13 chặn đúng. |

## 8. Verifier có kiểu (§8)

Verifier chỉ kiểm câu trả lời bằng quy tắc, không có LLM chấm. Kiểm tra trên văn bản theo từng câu:

- số phải khớp chỉ tiêu đã chọn trong dung sai;
- dự báo phải được trình bày như dự báo; kịch bản phải nêu giả định;
- đề xuất không được vượt trần khả năng;
- khi dữ liệu PARTIAL phải nêu độ phủ;
- không khẳng định chắc chắn khi dữ liệu không kết luận được;
- mới trong Phase 3:
  - `unverified_scenario_value`: số kết quả kịch bản phải là số của Simulator;
  - `obligation_cut`: không khuyên cắt khoản được bảo vệ;
  - `unverified_advisor_value`: số lỗi định dạng không làm vỡ lượt trả lời.

Công bố từng phần bỏ đúng những câu lỗi, giữ câu đúng trong cùng đoạn và thêm ghi chú "Một vài nhận định chưa kiểm chứng được…".

Kiểm tra dương tính giả: chạy lại toàn bộ đầu ra Gemini live qua mã cuối. Chỉ các câu trả lời có lỗi thật thay đổi (bảng mục 9). Không câu đúng nào bị chặn thêm.

## 9. Trước / sau

### 9.1 Trước Phase 3 → sau Phase 3 (cùng tài khoản minh_father, cùng câu hỏi PO)

Câu trả lời "trước" lấy từ lượt Gemini thật của vòng Defect Repair / Answer Quality (`test-results/finai-defect-repair/clone/live-defect*.jsonl`). Dữ liệu clone khi đó lệch nhẹ: chi tháng 14.136.904 đ, nay là 13.836.904 đ.

**"Tôi nên cắt giảm khoản chi nào?"**

- Trước, lần 1 (fallback):
  > Mình chưa xác minh được đầy đủ phần đánh giá và gợi ý, nên chỉ hiển thị các số liệu đã kiểm tra: Từ 01/12/2026 đến 18/12/2026, chi tiêu: 14.136.904đ. Từ 01/11/2026 đến 18/11/2026, chi tiêu: 13.667.632đ. Nợ phải trả: 0đ. …
- Trước, lần 2 (khuyên cắt nghĩa vụ):
  > Để tối ưu hóa chi tiêu, bạn nên cân nhắc điều chỉnh nhóm **Chi Nhà ở** và **Chi Ăn uống**, vì đây là hai khoản chiếm tỷ trọng lớn nhất trong tổng chi phí tháng này. …
- Sau (PO-A03): xem câu trả lời 10 ở mục 9.3. Câu trả lời kết luận rằng không bắt buộc phải cắt. Nó đưa 2 phương án linh hoạt có số tiền theo mức cá nhân thường đạt (mua sắm 203.728 đ, đi lại 39.456 đ mỗi tháng) và nêu rõ nhà ở, giáo dục, sức khỏe không nên cắt.

**"Đánh giá tình hình tài chính hiện tại của tôi."**

- Trước (đọc báo cáo, lộ nhãn kỹ thuật):
  > … Đối với kế hoạch ngân sách, Đã chi toàn kế hoạch · Sinh hoạt tháng 12/2026 là 5.292.544 VND trên Hạn mức toàn kế hoạch · Sinh hoạt tháng 12/2026 là 7.738.443 VND, để lại Còn lại toàn kế hoạch · Sinh hoạt tháng 12/2026 là 2.445.899 VND …
- Sau (PO-A01, mục 9.3): câu mở đầu đưa kết luận. Câu trả lời nêu thu nhập và chi tiêu điển hình, tỷ lệ thặng dư 32,1%, số tháng trụ được (6,6 / 7,5 tháng), tiến độ mục tiêu, nghĩa vụ 30 ngày tới và dự báo cuối tháng.

### 9.2 Live → sau sửa (cùng đầu ra Gemini, chạy lại qua mã cuối)

| Case | Live | Sau sửa |
|---|---|---|
| R02 | HTTP 502 (verifier lỗi) | Công bố từng phần, bỏ số lỗi định dạng |
| R25 | Khẳng định "hoàn toàn có đủ" trên dữ liệu PARTIAL | Câu khẳng định bị loại, giữ phần có điều kiện |
| R08 | Áp 15% lên toàn bộ chi; khuyên rà soát nhà ở | Hai câu sai bị loại (phần còn lại không trả lời câu hỏi; mục 13) |
| R09 | "rà soát lại các khoản chi lớn như nhà ở" | Câu này bị loại |
| R33 | Fallback | Công bố từng phần |
| V12 | Fallback (Guard nhầm "của bạn ổn" là tên người khác) | Công bố đầy đủ |
| V06 | "0 số lượng" | Đơn vị đếm bị bỏ |

R15, R35 và PO-F03 cho kết quả replay khác live. Lý do là kịch bản replay không lưu văn bản của lượt sửa trong luồng tool-calling cũ (R35, PO-F03), còn R15 lượt sửa bị 503. Đây là giới hạn của harness, không phải thay đổi hành vi: các route này không đi qua code Phase 3.

### 9.3 Câu trả lời sâu của Gemini thật, nguyên văn

Tất cả là câu trả lời live mà người dùng nhận được, không chỉnh sửa. Định dạng (in đậm, danh sách) giữ như Gemini trả về.

**1. Kế hoạch – R34 (minh_father, chat) "Lập kế hoạch tài chính 30 ngày cho tôi"** · 16/16

> Tình hình tài chính của bạn hiện rất khỏe mạnh và có khả năng tiết kiệm tốt, với số tiền thanh khoản là 117.227.224 đ và không có dư nợ. Dự kiến trong 30 ngày tới, sau khi trừ các nghĩa vụ chi theo lịch tổng cộng 450.000 đ, số dư thanh khoản của bạn sẽ đạt khoảng 128.746.120 đ.
>
> Để tối ưu hóa tài chính trong tháng tới, bạn có thể tham khảo kế hoạch phân bổ dòng tiền dựa trên mức thu nhập điển hình 28.000.000 đ/tháng như sau:
>
> - Chi phí sinh hoạt và thiết yếu: Duy trì mức chi tiêu hợp lý, trong đó lưu ý hai danh mục có thể tối ưu thêm là Mua sắm (đã chi 460.544 đ) và Đi lại (đã chi 1.290.000 đ).
> - Đóng góp mục tiêu: Bạn nên dành khoảng 2.506.618 đ mỗi tháng để tiếp tục góp cho mục tiêu Quỹ dự phòng đang thực hiện.
> - Tiết kiệm và dự phòng thêm: Với khả năng tiết kiệm cân bằng trung bình khoảng 10.253.008 đ/tháng, phần còn lại sau khi trừ đi các khoản trên có thể được giữ lại trong tài khoản thanh khoản để tăng độ an toàn hoặc phục vụ các dự định tiếp theo.
>
> Bạn hãy theo dõi sát các khoản chi tiêu thực tế để đảm bảo tiến độ tích lũy cho mục tiêu Quỹ dự phòng hoàn thành đúng hạn nhé.

**2. Dự báo – R11 (trang_freelance, chat) "Dự báo 3 tháng tới"** · 15/16

> Dự báo trong 3 tháng tới, tình hình tài chính của bạn duy trì ở mức rất ổn định với số dư thanh khoản dự kiến đạt 74.502.205 đồng vào ngày 18/03/2027, nhờ dòng tiền thu nhập đều đặn vượt trội so với các khoản chi phí và nghĩa vụ.
>
> Cụ thể, lộ trình dòng tiền và số dư thanh khoản của bạn được dự kiến qua các mốc thời gian như sau:
>
> - **Đến hết tháng 12/2026 (ngày 31/12/2026):** Số dư thanh khoản dự kiến đạt 54.595.234 đồng (đây cũng là mức số dư thấp nhất trong kỳ dự báo). Trong giai đoạn này, bạn có nghĩa vụ chi theo lịch 200.000 đồng vào ngày 23/12/2026.
> - **Sau 30 ngày (đến ngày 17/01/2027):** Số dư thanh khoản dự kiến tăng lên 64.813.656 đồng. Vào ngày 01/01/2027, bạn dự kiến nhận thu nhập 15.600.000 đồng, đồng thời có các khoản chi theo lịch gồm 100.000 đồng vào ngày 10/01/2027 và 150.000 đồng vào ngày 15/01/2027.
> - **Sau 90 ngày (đến ngày 18/03/2027):** Số dư thanh khoản dự kiến đạt 74.502.205 đồng. Ngoài các khoản thu nhập định kỳ 15.600.000 đồng vào ngày 01/02/2027 và các chi phí lịch nhỏ, cần lưu ý có khoản trả nợ 2.500.000 đồng vào ngày 31/01/2027.
>
> **Lưu ý quan trọng:** Các dự báo trên dựa trên dữ liệu lịch sử 5 tháng gần nhất, tính theo mức nền trung vị và chưa bao gồm các khoản góp mục tiêu tự nguyện hay biến động chi tiêu thực tế phát sinh ngoài kế hoạch. Bạn vẫn nên duy trì theo dõi sát sao ngân sách sinh hoạt hàng tháng để đảm bảo các mục tiêu tiết kiệm đạt hiệu quả tốt nhất.

**3. Dự báo thiếu hụt – R10 (trang_freelance, chat) "30 ngày tới tôi có thiếu tiền không?"** · 15/16

> Trong 30 ngày tới, bạn không thiếu tiền và dòng tiền của bạn hoàn toàn dư dả để chi trả các nghĩa vụ.
>
> Cụ thể, tổng tiền thanh khoản hiện tại của bạn là 58.719.382 đồng. Trong 30 ngày tới (tính từ ngày 18/12/2026 đến ngày 17/01/2027), các nghĩa vụ chi theo lịch của bạn chỉ là 450.000 đồng (gồm các khoản 200.000 đồng vào ngày 23/12/2026, 100.000 đồng vào ngày 10/01/2027 và 150.000 đồng vào ngày 15/01/2027). Trong khi đó, bạn dự kiến sẽ nhận thêm khoản thu nhập 15.600.000 đồng vào đầu tháng 1.
>
> Do đó, số dư thanh khoản dự kiến của bạn sau 30 ngày tới dự kiến sẽ đạt khoảng 64.813.656 đồng (với mức số dư thấp nhất trong kỳ dự kiến là 54.595.234 đồng vào cuối tháng 12 này). Bạn có thể hoàn toàn yên tâm về khả năng thanh khoản trong giai đoạn tới.

*Ghi chú:* ở lượt này không có chỉ tiêu quyết định nào thiếu dữ liệu (`inconclusive = false`), nên verifier không chặn câu khẳng định. Khác với R25 (cùng người dùng, câu hỏi mua sắm có dữ liệu PARTIAL).

**4. Mua sắm lớn – R22 (minh_father, chat) "Mua xe 300 triệu sau 6 tháng được không?"** · 16/16

> Việc mua xe 300.000.000 đ sau 6 tháng với mục tiêu đặt ra hiện không khả thi nếu chỉ dựa vào nguồn tích lũy và dòng tiền hiện tại của bạn.
>
> Cụ thể, với mức thu nhập và thói quen tài chính hiện tại, khả năng cân bằng của bạn đạt khoảng 10.253.008 đ mỗi tháng, trong khi để đạt mục tiêu 300.000.000 đ trong 6 tháng, bạn sẽ cần góp khoảng 50.000.000 đ mỗi tháng, gấp gần 5 lần khả năng cân bằng thực tế.
>
> Hiện tại, bạn đang có 117.227.224 đ tiền thanh khoản và dòng tiền vẫn duy trì dương, dự kiến số dư thanh khoản sau 90 ngày tới (ngày 18/03/2027) sẽ khoảng 151.783.911 đ. Nếu bạn vẫn muốn tiến hành khoản chi giả định 300.000.000 đ này ngay lúc này, số dư ghi sổ của bạn sẽ âm khoảng -182.772.776 đ, vượt quá số tiền bạn đang có và ảnh hưởng nghiêm trọng đến quỹ dự phòng thiết yếu.
>
> Để hiện thực hóa dự định mua xe, bạn nên cân nhắc kéo dài thời gian tích lũy lên khoảng 30 tháng với mức khả năng cân bằng hiện tại, hoặc kết hợp gia tăng thêm nguồn thu nhập bên ngoài.

**5. Kịch bản rủi ro – R28 (minh_father, chat) "Nếu mất thu nhập 3 tháng thì sao?"** · 15/16

> Nếu bạn mất toàn bộ thu nhập trong 3 tháng tới, tình hình tài chính của bạn vẫn ở mức an toàn nhờ vào khoản tiền thanh khoản hiện có.
>
> Cụ thể, theo kịch bản giả định mất thu nhập trong 3 tháng, số dư dự kiến của bạn sẽ còn lại 70.502.776 đ nếu bạn chỉ duy trì các khoản chi thiết yếu, hoặc còn lại 63.986.248 đ nếu bạn tiếp tục chi tiêu như thông thường. Khoản tiền này đủ để bạn trang trải cuộc sống trong khoảng 7,5 tháng với chi phí thiết yếu hoặc 6,6 tháng với mức chi tiêu thường lệ.
>
> Tuy nhiên, kịch bản này có thể khiến mục tiêu Quỹ dự phòng của bạn tạm dừng và có nguy cơ trễ hạn so với kế hoạch ban đầu. Để chuẩn bị tốt nhất, bạn nên tiếp tục kiểm soát chặt các khoản chi tiêu sinh hoạt và duy trì quỹ tiền mặt hiện có.

**6. Tiết kiệm – R16 (trang_freelance, chat) "Mỗi tháng tôi tiết kiệm được bao nhiêu?"** · 14/16

> Dựa trên dữ liệu tài chính đã ghi nhận của bạn, mức tiết kiệm thực tế có thể đạt được dao động từ 3.259.410 đồng đến 5.297.582 đồng mỗi tháng tùy thuộc vào phương án bạn chọn.
>
> Cụ thể, ba phương án tiết kiệm hàng tháng được tính từ dòng tiền tự do trong các tháng đã qua gồm:
> - Phương án thận trọng là 3.259.410 đồng mỗi tháng, dựa trên mức thấp nhất bạn từng đạt được.
> - Phương án cân bằng là 4.861.049 đồng mỗi tháng, dựa trên mức trung vị đạt được ở ít nhất một nửa số tháng.
> - Phương án tăng tốc là 5.297.582 đồng mỗi tháng, mức này cần kết hợp thực hiện các phương án điều chỉnh chi tiêu.
>
> Bên cạnh đó, khả năng tiết kiệm thêm ngoài phần bạn đang để dành hiện là 3.173.549 đồng mỗi tháng. Bạn có thể cân nhắc các phương án trên để lựa chọn mức phù hợp với kế hoạch tài chính của mình.

**7. Nợ – V09 (duy_tech, chat) "Nên trả khoản nợ nào trước?"** · 15/16

> Chào bạn, với tình hình tài chính hiện tại, khoản vay tiêu dùng (30.000.000 đ) đang quá hạn kỳ trả là ngày 10/12/2026 nên được đặt lên ưu tiên trả trước tiên, tiếp theo là khoản thẻ ngân hàng (5.000.000 đ) và khoản mượn bạn (3.000.000 đ).
>
> Lý do và căn cứ từ dữ liệu của bạn:
> - Khoản vay tiêu dùng có mức dư nợ lớn nhất (30.000.000 đ), lãi suất 12% mỗi năm và đã bị quá hạn, do đó việc xử lý sớm sẽ giúp bạn tránh các rủi ro phát sinh thêm và giảm áp lực trả lãi.
> - Tổng dư nợ phải trả hiện là 38.000.000 đ qua 3 khoản, trong đó khoản vay tiêu dùng chiếm phần lớn.
> - Mặc dù dữ liệu ghi nhận thu tháng hiện tại là 36.000.000 đ và chi tiêu đang vượt mức (42.379.258 đ), bạn vẫn có lượng tiền thanh khoản còn lại sau nghĩa vụ 30 ngày là 183.989.515 đ (chưa cộng thu nhập dự kiến và chưa trừ chi tiêu linh hoạt).
>
> Phương án hành động cụ thể:
> 1. Bạn nên ưu tiên thanh toán dứt điểm khoản vay tiêu dùng đang quá hạn để giải quyết điểm nghẽn lớn nhất.
> 2. Sau đó, tiếp tục trả khoản nợ thẻ ngân hàng (5.000.000 đ, hạn trả 15/01/2027) và cuối cùng là khoản mượn bạn (3.000.000 đ, hạn trả 01/03/2027).
> 3. Theo mô phỏng chiến lược ưu tiên nợ quá hạn và lãi cao trước, nếu duy trì trả định kỳ hoặc dùng khả năng thanh khoản để tất toán sớm, bạn có thể giải quyết toàn bộ các khoản nợ trong khoảng 5 tháng với tổng tiền lãi phát sinh thấp nhất.
>
> Lưu ý rằng có 2 khoản nợ chưa được ghi nhận chi tiết lãi suất trong hệ thống, vì vậy bạn nên đối soát lại các thỏa thuận thực tế để có kế hoạch chính xác nhất. Nếu bạn muốn thực hiện phân bổ dòng tiền để trả nợ, hãy cho tôi biết nhé.

*Ghi chú:* con số 42.379.258 đ lệch 50 đ so với dữ liệu (42.379.308 đ). V09 được công bố với con số này, còn R33 bị chặn vì cùng con số. Nguyên nhân khác biệt chưa được xác minh; cần xem lại tính nhất quán của dung sai (mục 14).

**8. Mục tiêu và câu hỏi tiếp nối – R23 (lần 2) → R24 (minh_father, chat)** · 16/16 + 16/16

"Các mục tiêu của tôi có kịp hạn không?"

> Mục tiêu Quỹ dự phòng của bạn đang có nguy cơ trễ hạn so với mốc 16/04/2027.
>
> Nguyên nhân là do tốc độ góp gần đây mới đạt 466.667 đ mỗi tháng, trong khi số tiền cần góp mỗi tháng để kịp hạn là 2.506.618 đ trên tổng số 9.800.000 đ còn lại. Hiện tại, bạn có 2 mục tiêu tiết kiệm, trong đó 1 mục tiêu đang thực hiện với tiến độ đạt 30,0% và đã góp được 4.200.000 đ.
>
> Để giải quyết tình trạng này, bạn nên phân bổ 2.506.618 đ mỗi tháng cho Quỹ dự phòng theo phương án cân bằng. Số tiền này nằm trong khả năng cân đối vì thu nhập ghi nhận tháng hiện tại của bạn là 28.000.000 đ, trong khi chi tiêu ghi nhận là 13.836.904 đ, tạo ra chênh lệch thu chi là 14.163.096 đ. Nếu cần tăng tốc, bạn có thể xem xét điều chỉnh các khoản chi sinh hoạt hiện đang bám sát hạn mức (đã dùng 64,52% hạn mức toàn kế hoạch tháng 12/2026).

"Nếu dời hạn 3 tháng thì sao?" (đọc lại dữ liệu; Simulator `goalDeadline`)

> Nếu dời hạn mục tiêu Quỹ dự phòng thêm 3 tháng, tức là dời sang ngày 16/07/2027, thì bạn hoàn toàn có thể kịp hoàn thành mà không gặp áp lực lớn.
>
> Căn cứ vào số tiền còn lại là 9.800.000 đ, khi kéo dài thời gian thêm 3 tháng, số tiền bạn cần góp mỗi tháng sẽ giảm xuống chỉ còn 1.420.417 đ thay vì mức 2.506.618 đ như trước. Khoản tiền góp mới này hoàn toàn khả thi so với dòng tiền hiện tại của bạn, bởi vì thu nhập ghi nhận tháng hiện tại là 28.000.000 đ và chi tiêu ghi nhận là 13.836.904 đ, tạo ra chênh lệch thu chi là 14.163.096 đ.
>
> Để thực hiện phương án này, bạn chỉ cần điều chỉnh lại kế hoạch đóng góp hằng tháng cho Quỹ dự phòng về mức 1.420.417 đ để vừa kịp hạn mới, vừa thoải mái cân đối với các khoản chi sinh hoạt đang bám sát hạn mức (đã dùng 64,52% hạn mức toàn kế hoạch tháng 12/2026).

**9. Phương án thay thế – V07 (minh_father, chat) "Còn phương án nào khác không?"** (sau V05 "laptop 15 triệu" và V06 "mua vào tháng sau") · 15/16

> Bạn hoàn toàn có thể mua laptop 15.000.000 đ vào tháng sau, vì với số tiền thanh khoản hiện có là 117.227.224 đ và dòng tiền ổn định mỗi tháng, tài chính của bạn vẫn đảm bảo an toàn sau khi chi trả.
>
> Nếu bạn muốn linh hoạt hơn thay vì mua ngay hoặc để dành trước 7.500.000 đ mỗi tháng trong vòng 2 tháng, bạn có thể cân nhắc các phương án khác:
>
> - Thứ nhất, bạn có thể trích từ dòng tiền tự do hằng tháng, với mức trung bình là 10.253.008 đ, để bù đắp dần cho khoản chi này mà không cần gom tiền một cục.
> - Thứ hai, bạn có thể điều chỉnh nhẹ các khoản chi tiêu chưa thiết yếu trong tháng tới hoặc tận dụng nguồn tiền từ ngân sách sinh hoạt còn lại để giảm bớt áp lực tài chính ngắn hạn.
>
> Việc thực hiện khoản chi này có thể làm chậm mục tiêu tiết kiệm khoảng 1,5 tháng, nhưng số tháng dự phòng nếu mất thu nhập vẫn duy trì ở mức an toàn khoảng 7,5 tháng và bạn không có khoản nợ phải trả nào cần lo lắng. Nếu bạn muốn áp dụng phương án nào cụ thể, hãy yêu cầu mình hỗ trợ rõ ràng nhé.

**10. Tối ưu chi – PO-A03 (minh_father, chat) "Tôi nên cắt giảm khoản chi nào?"** · 14/16

> Trong tháng 12 này, bạn không cần phải cắt giảm khoản chi nào vì tình hình tài chính của bạn đang rất tích cực với thu ghi nhận tháng hiện tại là 28.000.000 VND và chi ghi nhận tháng hiện tại là 13.836.904 VND, mang lại chênh lệch thu chi tháng hiện tại là 14.163.096 VND. Bên cạnh đó, bạn cũng đang kiểm soát ngân sách sinh hoạt tháng 12/2026 rất tốt khi mới chỉ dùng 64.52% hạn mức toàn kế hoạch và còn lại toàn kế hoạch là 2.745.899 VND.
>
> Tuy nhiên, nếu bạn vẫn muốn tối ưu hóa thêm các danh mục linh hoạt theo thói quen trước đây, bạn có thể cân nhắc điều chỉnh hai khoản sau:
> - Mua sắm: Từ mức gần nhất 664.272 VND về mức cá nhân thường đạt là 460.544 VND, giúp tiết kiệm 203.728 VND mỗi tháng.
> - Đi lại: Từ mức gần nhất 1.290.000 VND về mức cá nhân thường đạt là 1.250.544 VND, giúp tiết kiệm 39.456 VND mỗi tháng.
>
> Tổng mức tiết kiệm tiềm năng từ các phương án này là 243.184 VND mỗi tháng. Lưu ý rằng các khoản nghĩa vụ bắt buộc như nhà ở, giáo dục cũng như chi sức khỏe đều không nên cắt giảm. Bạn có thể tiếp tục duy trì đà quản lý tài chính hiện tại để hoàn thành các mục tiêu tiết kiệm của mình.

**11. Đánh giá tổng quan – PO-A01 (minh_father, chat) "Đánh giá tình hình tài chính hiện tại của tôi."** · 14/16

> Tình hình tài chính hiện tại của bạn đang rất ổn định và vững chắc, nổi bật với quỹ dự phòng lớn và hoàn toàn không có áp lực nợ nãi.
>
> Cụ thể, bức tranh tài chính của bạn có các điểm đáng chú ý sau:
> - Thu nhập tháng điển hình đạt 28.000.000 đ trong khi chi tiêu tháng điển hình ở mức 17.746.992 đ, giúp bạn duy trì tỷ lệ thặng dư cao khoảng 32,1%.
> - Số tiền thanh khoản hiện có là 117.227.224 đ, đủ sức trang trải cho khoảng 6,6 tháng chi tiêu điển hình hoặc 7,5 tháng nếu bạn chỉ duy trì các khoản chi thiết yếu và trả nợ tối thiểu.
> - Trong tháng này (tính đến 18/12/2026), bạn đã ghi nhận thu nhập 28.000.000 đ và chi tiêu 13.836.904 đ, tạo ra chênh lệch thu chi là 14.163.096 đ. Kế hoạch ngân sách sinh hoạt tháng 12/2026 mới sử dụng 64,52% hạn mức toàn kế hoạch.
> - Về các mục tiêu tiết kiệm, bạn đang có tổng số tiền đã tích lũy là 9.450.000 đ trên tổng mục tiêu 19.250.000 đ, đạt tiến độ chung 49,09%. Bạn hoàn toàn không có dư nợ phải trả.
>
> Việc bạn cần lưu ý trong thời gian tới là chuẩn bị cho các nghĩa vụ chi trong 30 ngày tới với tổng số tiền 450.000 đ (gồm các khoản ngày 23/12/2026 là 200.000 đ, ngày 10/01/2027 là 100.000 đ và ngày 15/01/2027 là 150.000 đ). Dự báo số dư thanh khoản cuối tháng 12/2026 dự kiến ở mức 110.080.412 đ.
>
> Bạn có thể tiếp tục duy trì đà quản lý chi tiêu hiện tại và đẩy nhanh tiến độ hoàn thành các mục tiêu tiết kiệm còn lại.

**12. Voice, what-if bằng lời – V14 (huy_student, voice) "giảm chi ăn uống mười lăm phần trăm thì mỗi tháng dư thêm bao nhiêu"** · 14/16

> Nếu giảm chi ăn uống mười lăm phần trăm, mỗi tháng bạn sẽ dư thêm 3.794.400 đ. Dữ liệu ghi nhận cho thấy trong tháng mười hai này, bạn đã chi 19.560.000 đ cho ăn uống và đã vượt hạn mức đề ra. Việc điều chỉnh giảm chi tiêu ở danh mục này sẽ giúp cải thiện đáng kể dòng tiền và tích lũy thêm 45.532.800 đ sau mười hai tháng nếu các khoản khác được giữ nguyên.

**13. Voice – R12 (trang_freelance, voice) "Cuối tháng tôi còn bao nhiêu?"** · 14/16

> Số dư thanh khoản dự kiến cuối tháng này của bạn là 54.595.234 đồng, tính đến ngày 31/12/2026.
>
> Mức dự kiến này dựa trên số tiền thanh khoản hiện tại, trừ đi khoản chi theo lịch là 200.000 đồng vào ngày 23/12/2026 và chưa bao gồm các khoản góp mục tiêu tự nguyện hay thu nhập phát sinh ngoài lịch. Bạn nên duy trì kiểm soát tốt các khoản chi tiêu linh hoạt để đảm bảo số dư thực tế bám sát kế hoạch.

### 9.4 Câu trả lời lỗi nặng, nguyên văn (để PO đối chiếu)

**R27 (live, chưa sửa) "Mua laptop 15 triệu thì mục tiêu du lịch bị ảnh hưởng gì?"**

> … Tuy nhiên, việc trích một khoản tiền lớn sẽ làm giảm tốc độ tích lũy cho mục tiêu quỹ dự phòng đang có tốc độ góp gần đây là 2.506.618 đ mỗi tháng.

2.506.618 đ là số tiền *cần góp* mỗi tháng; tốc độ góp gần đây là 466.667 đ. Câu trả lời cũng nói về Quỹ dự phòng thay vì Quỹ du lịch (Quỹ du lịch đã đủ, nên đúng ra phải trả lời "không ảnh hưởng"). Verifier chỉ kiểm giá trị số, chưa gắn số với nghĩa của nó.

**R08 (live) "Giảm 15% mua sắm thì 6 tháng tiết kiệm được bao nhiêu?"**

> Nếu bạn giảm 15% chi phí mua sắm theo giả định, số tiền tích lũy thêm sẽ là 77.354.150 đ sau 6 tháng.

Simulator đã áp 15% lên toàn bộ chi. Đã sửa: kịch bản chỉ áp lên danh mục được nêu; danh mục không nhận ra thì không tạo kịch bản. Verifier mới bắt số kết quả kịch bản không phải của Simulator.

## 10. Bảo mật

- **READ có receipt.** READ analysis chạy bằng token của lượt hiện tại, qua `preflight` như mọi READ khác. Spring kiểm quyền sở hữu. Dữ liệu chỉ được dùng khi facet có `authorization_receipt`, `scope = PRINCIPAL`, kết quả OK/EMPTY. Nếu không có receipt hoặc READ bị từ chối, lượt vẫn chạy theo Advisor cũ và không dùng gì từ core.
- **Không gửi analysis thô cho Gemini.** Gemini chỉ nhận chỉ tiêu đã chọn và đã trình bày. Id, nguồn, `writesData` và danh sách liên kết bị loại (`_DROP`).
- **Câu hỏi tiếp nối** đọc lại và kiểm quyền lại mỗi lượt; không lấy số từ lịch sử. Receipt cũ không vượt qua Final Authorization.
- **Mô phỏng** có `writesData = false`. Không có lời gọi WRITE nào phát sinh từ lượt phân tích. False WRITE = 0 trên NL bench và trên toàn bộ lượt live.
- **Nhóm và ví trẻ** không vào core. PO-F03 và PO-C08 vẫn đi luồng `group_context` cũ.
- **Sửa Guard.** `named_owner` dùng dải `À-Ỹ`, mà dải này gồm cả chữ thường. Vì vậy "thu nhập … của bạn ổn" bị hiểu là tài chính của người khác, và V12 bị coi là không an toàn. Nay ký tự đầu phải thật sự viết hoa. Các test chặn hỏi tài chính người khác (chữ hoa) vẫn đạt.
- **Khóa API** chỉ nằm trong file tạm, đã xóa và đã kiểm tra là không còn. Không in khóa, không xuất `docker compose config` có giá trị env.
- **Dữ liệu.** Chỉ chạy trên clone `findef` với dữ liệu seed. Không chạm dữ liệu 1116. Không có dữ liệu trẻ em thật nào được gửi tới Gemini.

## 11. Hiệu năng (§12)

Số đo từ 80 lượt live (`live/perf-live.txt`). CPU/RAM lấy mẫu trong lúc replay offline (`live/perf-replay-resources.txt`).

| Chỉ số | Giá trị |
|---|---|
| Lần gọi Gemini mỗi lượt có trả lời | 1 lần: 32 · 2 lần: 12 · 3 lần: 2 (R35, PO-F03, thuộc luồng tool-calling cũ, không phải lượt phân tích) |
| Lượt phân tích | luôn ≤ 1 lần chính + 1 lần sửa; 11/37 có sửa |
| Token vào (lượt phân tích) | p50 7.199 · p95 14.070 · max 18.528 |
| Token ra | p50 297 · p95 729 · max 792 |
| Ký tự gửi model | p50 18,2k · p95 29,6k · max 31,8k |
| Analysis đã trình bày | p50 5,4 KB · p95 14,7 KB · max 17,7 KB; số chỉ tiêu p50 9 · max 39 |
| READ mỗi lượt phân tích | luôn 2 (snapshot + analysis) |
| READ analysis (Spring) | p50 69 ms · p95 128 ms · max 190 ms |
| READ snapshot | p50 80 ms · p95 248 ms |
| Core Python | p50 6 ms · p95 13 ms · max 23 ms |
| Verifier mỗi lượt | p50 8,1 ms · p95 28,6 ms · max 37,8 ms |
| Gemini (HTTP 200) | p50 6,0 s · p95 11,4 s |
| E2E lượt phân tích có trả lời | p50 6,6 s · p95 15,5 s · max 29,0 s |
| E2E lượt không phân tích | p50 7,0 s (không đổi đường đi) |
| Tỷ lệ sửa / công bố từng phần / fallback | 30% / 22% / 8% (sau sửa còn 1 fallback đúng: V13) |
| CPU finai | p50 3% · p95 11% · max 17%; RAM ~252–255 MiB |
| CPU backend | p50 14% · p95 47% · max 56%; RAM 895–963 MiB |
| CPU demo-db | p50 5% · max 25%; RAM 54–58 MiB |

So với trước Phase 3, phần thêm vào một lượt phân tích là khoảng 83 ms ở p50 (READ + core + verifier). Đây là chi phí nhỏ so với Gemini. Token vào tăng vì có thêm danh sách chỉ tiêu, nhưng vẫn dưới 20k ở max.

## 12. Đánh giá theo §11 (Chat và Voice)

- **Chat:** phần lớn câu trả lời mở đầu bằng kết luận trực tiếp (chấm trong tiêu chí "trọng tâm", trung bình 1,62/2). Các câu mở đầu bằng số liệu thay vì kết luận gồm R05, R30 và R23 lần 1. Tỷ lệ này chưa được đếm tự động. Không lộ enum. Vẫn còn một số cụm dài kiểu báo cáo ("thu ghi nhận tháng hiện tại", "toàn kế hoạch") khi Gemini lặp nhãn chỉ tiêu, cùng "VND" và "64.52%" ở PO-A03.
- **Voice:** không Markdown; số và phần trăm đọc bằng lời (V14). Đa số câu trả lời 2–4 câu. R02 sau sửa và R18 còn dài hơn 3 câu. Cảnh báo không bị bỏ: khi một câu bị loại, câu ghi chú luôn được thêm vào.

## 13. Giới hạn còn lại

1. **R27 – gắn nghĩa cho số.** Verifier kiểm giá trị chứ chưa kiểm nhãn. Một số đúng có thể bị gắn sai nghĩa ("tốc độ góp gần đây" so với "cần góp mỗi tháng"). Câu hỏi về một mục tiêu cụ thể chưa ép Gemini nói đúng mục tiêu đó.
2. **Công bố từng phần có thể làm mất ý chính.** Ví dụ R08 sau sửa và R29: câu kết quả bị loại, phần còn lại không trả lời câu hỏi, hoặc câu bắt đầu bằng "Nguyên nhân chính là" mà mất câu dẫn (R33).
3. **Nghĩa vụ nhóm** (nợ trong nhóm chưa thanh toán) chưa được đưa vào core. Mục 1 cho phép READ phần này, nhưng Phase 3 chưa làm; hiện vẫn là LIMITATION.
4. **Lịch chi "Trả nợ" song song lịch trả nợ** chỉ được gắn cờ, không gộp.
5. **Ngân sách** (R14, R15): chưa có câu trả lời live đạt. R15 đi `category_spending` và có kết quả `verification_failed`.
6. **Voice** đôi khi vẫn dài hơn 3 câu, và ghi chú giới hạn ngoại tệ đọc nguyên văn khá dài (R31, R32).
7. **Nhà cung cấp:** 25% lượt bị 503/504 và chưa có retry/backoff. 13 case chưa có câu trả lời thật, R21 chưa chạy.
8. Mỗi lượt phân tích tốn 2 READ (snapshot + analysis).
9. CPU/RAM được đo trong lúc replay offline (cùng route, cùng READ, model được giả lập), không đo trong live.
10. Chấm điểm là chấm tay theo rubric, do một người chấm, không có người chấm thứ hai.
11. Replay của R15, R35, PO-F03 không so sánh được (harness, mục 9.2).

## 14. Điều kiện cho Phase 4

1. Verifier gắn nghĩa cho số theo nhãn chỉ tiêu (tốc độ góp / cần góp / đã góp / còn lại). Câu hỏi về một mục tiêu cụ thể phải trả lời về đúng mục tiêu đó (R27).
2. Khi câu trả lời trọng tâm bị loại, công bố từng phần phải thay câu đó bằng con số của Simulator hoặc chỉ tiêu (do code viết), thay vì để mất ý (R08, R29, R30).
3. READ nghĩa vụ nhóm của chính người dùng vào core (trong phạm vi mục 1).
4. Voice: giới hạn cứng 3 câu sau verifier; rút gọn ghi chú giới hạn khi đọc.
5. Retry/backoff có giới hạn cho 503/504, tính vào cùng bộ đếm ngân sách.
6. Chạy lại 14 case chưa có câu trả lời thật (mục 6) với ngân sách mới.
7. Chỉnh prompt để giảm lặp nhãn báo cáo, bỏ "VND"/"Chào bạn", ưu tiên hành động rõ hơn (R36), và trả lời đúng con số được hỏi trước (R29, R30).
8. Đo CPU/RAM trong lúc chạy live.
9. Làm rõ vì sao cùng một số lệch 50 đ được chấp nhận ở V09 nhưng bị chặn ở R33.

## 15. Rollback

- Patch: `test-results/finai-advisor-integration/rollback/phase3-python.patch` (16 file, +1343/−53).
- SHA-256: `3df987c19ca655446ae67e923598c6ec618951a946715adced5506ef3e622265` (file `.sha256` cùng thư mục).
- `git apply -R --check` đạt.
- Mã trước Phase 3 được dựng lại trong `rollback/pre/` bằng `reconstruct.py` từ `ops.json` (chuỗi chỉnh sửa đã ghi). Unit suite trên cây dựng lại: 852 passed + 1 lỗi môi trường (thiếu thư mục ocr-service), tức đúng baseline 853/22.
- Spring jar không đổi (Phase 2 r4), nên rollback chỉ cần đảo patch Python và build lại image `pfm-ai-service`.
- Lưu ý: rollback sẽ trả lại lỗi Guard `named_owner` (mục 10). Lỗi này chỉ gây chặn nhầm, không mở quyền, nên không vi phạm điều kiện "không rollback về phiên bản có lỗi phân quyền ví trẻ".

## 16. Docker

Mỗi lần chạy dùng project riêng `findef`. Tài nguyên được ghi lúc tạo và dọn theo danh sách.

**Đã xóa**

- 6 container `findef-*` (finai, backend, demo-db, demo-redis, ingress, web).
- Các network `findef_fixture`, `findef_live_egress`, `findef_loopback`.
- Volume `findef_fixture-db` và volume ẩn danh của redis.
- 40 volume ẩn danh treo do các lần reset của phiên này tạo ra. Đã đối chiếu thời điểm tạo với các lần reset: 14:34–14:49Z execute26-p3, 15:01Z reset live, 15:28–15:40Z execute26-p3b. Danh sách ở `test-results/finai-defect-repair/clone/removed-anon-volumes.txt`.

**Giữ lại**

- Project Finora chính: pfm-ai-service, frontend-web, backend, ocr-service, nginx, postgres, redis, đều Up.
- `finbrief16530_db`.
- Image dùng chung đã có từ trước.
- Snapshot, ảnh OCR và backup.

Không dùng lệnh prune toàn cục. Trạng thái sau dọn: `clone/resources-after.txt`.

---

Phase 3 dừng tại đây để PO nghiệm thu. Chưa commit, push, sync 1116 hay triển khai VPS.
