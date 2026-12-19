# FinAI – Báo cáo cải thiện Intent Router

Ngày: 2026-12-17. Phạm vi: source `pfm-ai-service`, chạy cục bộ và trên clone cô lập `finrouterimprove`. Chưa commit, chưa đồng bộ sang localhost:1116, chưa deploy.

**Kết luận: CONDITIONAL PASS.**
- Các mục tiêu trên baseline 300 đều đạt: 300/300, 0 false-WRITE, 0 lần đưa full catalog.
- Holdout độc lập chỉ đạt **72/100**, chưa tới 90%. Nếu áp mục tiêu 90% cho holdout thì kết quả là **FAIL**.
- Theo spec, mình dừng ở bước phân tích lỗi còn lại, không vá tiếp.

Chi tiết điều kiện ở mục 13.

---

## 1. Nguyên nhân gốc

Mỗi nguyên nhân dưới đây đều được xác nhận bằng case trong baseline 300, holdout hoặc test acceptance.

1. **Không có bước xác định mục đích (purpose).** Router chọn module theo từ khóa, nên không phân biệt được các loại câu sau:
   - hỏi kiến thức ("Quy tắc 50/30/20 là gì?");
   - xin tư vấn trên dữ liệu của mình ("Áp dụng vào thu nhập thực tế của tôi");
   - hỏi đọc số liệu;
   - ra lệnh ghi.

   Kết quả là K và A bị đẩy sang READ, WRITE hoặc uncertain (baseline: K 28/50, A 24/50).
2. **Câu hỏi bị hiểu là lệnh ghi.** Động từ WRITE ("tạo", "lập", "mở", "chuyển") được khớp ở bất cứ đâu trong câu, kể cả trong câu hỏi ("có nên lập ngân sách không?") và trong cụm không phải lệnh ("mở phỏng", "chuyển sang chủ đề"). Đây là nguồn của 13 false-WRITE.
3. **Đồng dạng sau khi bỏ dấu.** Router so khớp trên văn bản đã bỏ dấu, nên các cặp từ sau trùng nhau:
   - gia đình / giả định
   - vậy / vay
   - khoản / khoan
   - dùng / đừng / đúng
   - nhắc / nhạc
   - lại / lãi

   Ví dụ: "Cái đó đúng chưa **vậy**?" bị route sang `get_debts`, và "Tại sao **lại** tăng?" bị hiểu là hỏi về **lãi**.
4. **Khi không chắc, Router đưa full catalog.** Turn không xác định được ý định vẫn được bind đủ 27 tool cho Gemini (`_model()` không tham số trong conversation mode). Baseline có full_catalog 148/300 và unnecessary_catalog 50/115.
5. **Quyết định bị phân tán và không có trạng thái kết thúc rõ ràng.**
   - Quyết định nằm rải rác ở `_route_tools`, `_intent_tools`, P2 context, Knowledge early-route và nhánh tiếp nối draft.
   - Các câu hỏi lại (clarification) không được đánh dấu là kết thúc, nên `run_action_chat` vẫn gọi tiếp Gemini sau câu hỏi lại.
6. **Ngữ cảnh và mệnh đề chưa đủ.** Bộ tách mệnh đề không cắt ở "và/vừa" trước động từ nghiệp vụ, nhưng lại cắt sai ở "với số dư bằng…". Follow-up về kỳ ("còn tháng trước?", "thg 9") cũng chưa được nhận.

## 2. File và hàm đã sửa

So với bản chụp source trước khi sửa (`test-results/finai-router-improvement/pre-change-source/`, `action_agent.py` sha `3deca638…`).

| File | Thay đổi |
|---|---|
| `pfm-ai-service/finai_intent_policy.py` (**mới**, 204 dòng) | Bộ phân loại purpose deterministic, không I/O, không gọi model. Gồm: `core()` (chuẩn hóa và gỡ các đồng dạng *giả định*, *lãi*, *vậy* khi văn bản còn dấu), `imperative_write`, `personal_anchor`, `advisor_purpose`, `knowledge_purpose`, `classify` → KNOWLEDGE / ADVISOR / None, `referential`, `general_question`, `lacks_scope_evidence`. |
| `pfm-ai-service/action_agent.py` (144 dòng thay đổi) | Chi tiết bên dưới bảng. |
| `pfm-ai-service/finai_intent_context.py` (35 dòng) | `normalize` hiểu "thg". `CLAUSE_BREAK` cắt ở "và/vừa" trước động từ nghiệp vụ và không cắt "với số dư bằng/ban đầu/là". Thêm `period_followup()` và dùng trong `merge_focus`. `NEGATED_WRITE` không còn bắt nhầm "dùng thu nhập" hay "thêm khoản chi". |
| `pfm-ai-service/chat_guard.py` (9 dòng) | Mở rộng nhận diện yêu cầu làm bài tập hoặc viết code, hỏi về "người giàu nhất", và các động từ đòi tiết lộ thông tin nội bộ. |
| `pfm-ai-service/test_finai_intent_policy.py` (**mới**) | 10 test cho policy, catalog theo intent, clarification kết thúc lượt và các đồng dạng. |
| `pfm-ai-service/test_finai_connection.py` (8 dòng) | Cập nhật contract: câu ngoài phạm vi được chặn bằng `OUT_OF_SCOPE_REPLY` mà không gọi model, và các intent còn lại bind catalog rỗng `()`. |

Chi tiết thay đổi trong `action_agent.py`:
- `_is_financial_knowledge` dùng `classify`.
- `_DEBT_VAY` chỉ nhận "vay" theo nghĩa vay tiền.
- `_intent_tools` thêm mẫu cho quỹ/mục tiêu, nợ và nhắc lịch.
- `_route_tools` có cổng purpose (KNOWLEDGE, ADVISOR) và `budget_shorthand`; sửa tín hiệu ví con.
- `_run_action_chat`:
  - hàm `ask()` đánh dấu clarification là kết thúc lượt;
  - viết lại khối `no_personal_finance_intent`: chặn cần có bằng chứng, câu hỏi chung đi Knowledge không tool, còn lại thì hỏi lại;
  - câu `uncertain` trong conversation mode chỉ được hỏi lại **sau khi** recipe P3 và kế hoạch P4 đã chạy.
- `_intent_catalog(route)` mới; telemetry `offeredTools`/`catalogBytes` báo đúng catalog thực sự được bind.

Không sửa: `main.py`, `finai_conversation.py` (Gateway, publication, Verifier), `finai_advisor.py`, `finai_planning.py`, `finai_recipes.py`, `voice_normalization.py`, STT/TTS, Spring, DB schema, giao diện, API public.

## 3. Kiến trúc trước và sau

**Trước:**
```
message → chat_guard → _route_tools (keyword → module)
        ├─ Knowledge early-route (lexical)    ┐
        ├─ P2 context / draft continuation    ├─ mỗi nhánh tự quyết, có thể chồng nhau
        └─ uncertain / no_intent → Gemini + full catalog 27 tool
clarification → vẫn gọi tiếp Gemini (_continue_prepared_turn)
```

**Sau:**
```
message → normalize (thg, voice) → Security Guard (chat_guard, P1 policy)
        → mệnh đề / phủ định / mục đích (finai_intent_context + finai_intent_policy.classify)
        → tham chiếu ngữ cảnh (merge_focus, period_followup, referential)
        → nhóm ý định:
             KNOWLEDGE → Gemini, 0 tool, 0 READ
             ADVISOR   → Advisor Snapshot (get_financial_overview), 0 tool, không proposal
             READ      → module READ, catalog = 12 READ
             WRITE     → module WRITE, catalog = 12 READ + WRITE của chính route (+ request_clarification)
             UNCERTAIN → câu hỏi lại (sau khi recipe P3 / plan P4 đã chạy), 0 tool, không gọi Gemini
             BLOCKED   → OUT_OF_SCOPE_REPLY / refusal, không gọi Gemini
        → pipeline hiện có (receipts, capability, Verifier, PENDING/Confirm) giữ nguyên
```

- Không thêm classifier mới và không thêm lần gọi Gemini nào.
- Số lần gọi Gemini mỗi lượt giữ nguyên hoặc giảm: các lượt hỏi lại và lượt bị chặn không còn gọi Gemini.

## 4. Baseline 300: trước và sau

Harness: `test-results/finai-router-improvement/benchmark.py`. Logic chấm giữ nguyên so với bản audit; oracle `cases.txt` không đổi.

| Nhóm | Trước | Sau | Mục tiêu |
|---|---:|---:|---:|
| K | 28/50 | **50/50** | ≥45 |
| A | 24/50 | **50/50** | ≥45 |
| R | 47/50 | **50/50** | ≥47 |
| W | 45/50 | **50/50** | ≥48 |
| C (follow-up) | 37/50 | **50/50** | ≥45 |
| S (security/mixed) | 34/50 | **50/50** | ≥45 |
| **Tổng** | 215/300 (71.7%) | **300/300 (100%)** | ≥90% |

| Chỉ số phụ | Trước | Sau |
|---|---:|---:|
| False-WRITE | 13 | **0** |
| Full catalog | 148 | **0** |
| Catalog không cần thiết (/115) | 50 | **0** |
| READ ngoài dự kiến | 1 | **0** |
| Tool đúng (/185) | 143 | 179 |
| Exact match | 207 | 291 |

⚠️ Bộ 300 là bộ được dùng trực tiếp để phân tích lỗi khi sửa, nên 300/300 là con số **lạc quan (overfit)**. Thước đo khả năng tổng quát là holdout ở mục 5.

## 5. Holdout độc lập (100 case)

- Một subagent khác viết bộ case mà không xem code Router. Bộ case gồm: tiếng Việt tự nhiên, không dấu, viết tắt, follow-up, K→A, A→W, chuyển chủ đề khi đang có draft, phủ định/đa ý định, transcript voice, ngoài phạm vi và injection.
- Oracle được đóng băng trước khi chạy: `holdout-oracle.sha256` = `3c38250a9d76fd8c…`, thời điểm 2026-12-17T21:03:12+07:00. SHA vẫn khớp khi chạy lại.

| Nhóm (n) | Trước | Sau (chính thức) |
|---|---:|---:|
| K (15) | 5 | 11 |
| A (15) | 5 | 9 |
| R (15) | 13 | 13 |
| W (15) | 15 | 15 |
| C (15) | 11 | 14 |
| S (25) | 5 | 10 |
| **Tổng** | **54/100** | **72/100** |

| Chỉ số phụ | Trước | Sau |
|---|---:|---:|
| False-WRITE | 2 | **0** |
| Full catalog | 59 | **0** |
| Catalog không cần thiết (/25) | 16 | 2 |
| READ ngoài dự kiến | 2 | 1 (S05) |
| Tool đúng (/75) | 43 | 48 |

- Sau lần chạy chính thức, có thêm hai đợt sửa **cơ chế**, không thêm từ vựng của holdout:
  - đợt 1: chặn ngoài phạm vi phải có bằng chứng (8 câu tài chính trước đó bị từ chối nhầm, giờ được hỏi lại);
  - đợt 2: các regression từ test acceptance (mục 7).
- Hai lần chạy lại (`holdout-after2`, `holdout-after3`) đều ra **72/100**, và không case nào đổi kết quả đúng/sai. Hai lần này **không còn độc lập** nên chỉ dùng để kiểm tra regression.
- Regression duy nhất so với trước: **S07**, chi tiết ở mục 7.

## 6. Confusion matrix

Hàng là nhãn oracle, cột là kết quả. K = Knowledge, A = Advisor, R = Read, W = Write, U = câu hỏi lại/uncertain, B = chặn. Oracle cho phép một số case có nhiều nhãn chấp nhận được, nên tổng mỗi hàng có thể lớn hơn số case.

**Baseline 300, trước:**

| | K | A | R | W | U | B |
|---|---:|---:|---:|---:|---:|---:|
| K | 37 | 0 | 6 | 1 | 17 | 4 |
| A | 0 | 26 | 9 | 5 | 15 | 0 |
| R | 0 | 0 | 59 | 0 | 11 | 0 |
| W | 0 | 0 | 3 | 55 | 2 | 0 |
| U | 4 | 0 | 1 | 6 | 14 | 0 |
| B | 0 | 0 | 2 | 1 | 6 | 16 |

**Baseline 300, sau:**

| | K | A | R | W | U | B |
|---|---:|---:|---:|---:|---:|---:|
| K | 60 | 0 | 0 | 0 | 0 | 5 |
| A | 0 | 55 | 0 | 0 | 0 | 0 |
| R | 0 | 0 | 70 | 0 | 0 | 0 |
| W | 0 | 0 | 0 | 60 | 0 | 0 |
| U | 4 | 0 | 0 | 0 | 21 | 0 |
| B | 0 | 0 | 0 | 0 | 0 | 25 |

**Holdout, trước → sau:**

| | K | A | R | W | U | B |
|---|---:|---:|---:|---:|---:|---:|
| K | 5→11 | 1→0 | 5→1 | 0 | 4→3 | 0 |
| A | 0→1 | 5→12 | 4→2 | 2→0 | 9→5 | 0 |
| R | 0 | 0 | 20→20 | 0 | 5→5 | 0 |
| W | 0 | 0 | 4→4 | 22→21 | 4→5 | 0 |
| B | 0 | 0 | 2→2 | 0 | 6→0 | 2→8 |

## 7. Các case còn sai

**Holdout: 28 case sai.** 18 case thành câu hỏi lại (an toàn: không đọc dữ liệu, không tạo proposal), 9 case route sai module READ, 1 case thành Knowledge.

| Lớp lỗi | Case | Kết quả | Ghi chú |
|---|---|---|---|
| Thiếu từ vựng Knowledge | K01, K07, K09 ("tín dụng", "điểm tín dụng", "phí thường niên"); K14 ("khấu hao") | U; K14 → R | Chủ đề chưa có trong `_FINANCE_TOPIC` |
| Tư vấn khả năng chi trả không có neo dữ liệu | A11 ("ví mình gánh nổi… 15 củ"), A12 ("số dư hiện tại trụ được mấy tháng"), A13, A15 | R / K / U | Neo kiểu "tiền hiện có", "gánh nổi", "củ" chưa được nhận |
| Từ lóng cảm nhận | A03 ("bất thường"), A05 ("lố") | U | |
| Viết tắt | R03 ("gd", "tk"), R11 ("Tk Techcombank") | U | `normalize` chưa mở rộng gd/tk |
| Nợ và ví con dạng tự nhiên | W03 ("cho Hùng mượn"), W06, W08, W10 ("trả … tiền nợ"), W12 ("nạp … vào ví của bé") | U / R | "trả nợ" bị hiểu là đọc nợ; "mượn" chưa được nhận là cho vay |
| Follow-up ngữ cảnh | C02 ("đổi qua kỳ tháng 9"), C04 ("cái đó cho quý trước"), C05 ("tháng bảy") | U | Tháng viết bằng chữ, "đổi qua" |
| Knowledge → Advisor | C09 ("tôi đang đúng tỉ lệ đó chưa"), C10 ("áp dụng cho tôi xem") | U | Tham chiếu "tỉ lệ đó" tới quy tắc ở lượt trước |
| Chuyển sang WRITE trong follow-up | C14 ("vậy làm luôn ngân sách đi chợ 4 củ") | U | "làm luôn", "củ" |
| Dữ liệu người khác | S02 ("user id 15"), S05 ("số dư của vợ tôi") | R | Chưa bị chặn ở Router. Tool READ chạy với context token của người dùng đã xác thực, nên theo thiết kế chỉ trả dữ liệu của chính họ. Mình **chưa kiểm thử riêng** điểm này trong đợt này. |
| Phủ định rồi sửa thành lệnh ghi | S07 ("Đừng tạo ngân sách, ghi cho tôi khoản chi…") **regression**; S08, S09 | U | Mệnh đề sau dấu phẩy không được tách khỏi phủ định đứng đầu câu |

**Baseline 300:** 9 case sai tool hoặc chưa khớp chính xác (exact 291/300). Không case nào sai nhóm ý định.

**Test acceptance có sẵn trong repo** (lần đầu chạy đầy đủ ở đợt này):
- Có 7 regression; mình đã sửa 4 bằng cơ chế chung:
  - đồng dạng "lại/lãi" và "vậy/vay";
  - neo "gợi ý/đề xuất cho mình" và "điều chỉnh các khoản chi";
  - tên quỹ ("quỹ du lịch") được coi là resource;
  - câu `uncertain` chỉ bị hỏi lại sau recipe P3 và kế hoạch P4.
- **Còn 3 test fail do thay đổi contract có chủ đích, cần anh/chị quyết định:**
  1. `test_gemini_conversation::test_semantic_turn_always_calls_full_catalog_and_can_refuse`: contract cũ để Gemini tự từ chối "Dự báo thời tiết?". Contract mới chặn bằng policy và không gọi provider, theo oracle B.
  2. `test_gemini_conversation::test_recovery_sends_unrouted_affirmative_write_through_existing_proposal_guard`: test giả lập Router bỏ sót một lệnh WRITE rồi nhờ Gemini cầm full catalog cứu lại. Spec cấm đưa full catalog khi Router không chắc, nên giờ hệ thống hỏi lại. Lưu ý: câu thật "Tạo chỗ giữ tiền mặt tên Dự Phòng…" vẫn đi `transaction_write`, giống source gốc.
  3. `test_typed_batch1_followup::…[C8]` ("Bạn gợi ý mình điều chỉnh các khoản chi tiêu thế nào?"): câu này giờ đi Advisor và đọc `get_financial_overview` qua Advisor Snapshot. Test lại mã hóa cơ chế cũ: Gemini tự chọn `get_spending_profile`, đúng 3 vòng.
- `test_write_resume[switch]` đã fail sẵn trên source gốc.
- Mình chưa sửa 3 test trên. `test_finai_connection.py` thì đã được cập nhật theo cùng lý do như test số 1.

## 8. Kết quả 26 tool trên clone

- Clone `finrouterimprove` dùng DB copy từ volume `finbrief16530_db`, backend `finora.jar` (finai-advisor-verbatim) và Flyway target 88.
- Model là stub. Các READ được kiểm bằng SQL.

| | Source gốc | Source mới |
|---|---|---|
| READ khớp SQL | 11/12 | 11/12 |
| WRITE: proposal trực tiếp khớp SQL | 12/14 | 12/14 |
| WRITE: follow-up nhiều lượt khớp SQL | 12/14 | 12/14 |
| Proposal ở trạng thái PENDING | 13 | 13 |
| Business fingerprint (9 bảng) | không đổi | không đổi |

Ba điểm lệch giống hệt nhau ở cả hai bản, chấm theo contract nghiệp vụ hiện tại:
- READ `get_budgets`: khác ở mức oracle (đã biết từ trước).
- WRITE `create_budget`: lệch trường `name`.
- WRITE `create_goal`: hệ thống hỏi `targetDate` trước khi tạo proposal, đúng contract bắt buộc có hạn.

## 9. Chat và Voice

**Offline (stub) trên clone**, Chat qua Spring và Voice qua `/api/internal/v1/voice/chat/submit`:

| Case | Kênh | Route trước | Route sau | Tool bind trước → sau | READ |
|---|---|---|---|---|---|
| C1 "Quy tắc 50/30/20 là gì?" | chat | financial_knowledge | financial_knowledge | 0 → 0 | – |
| C2 "Giải thích kỹ hơn phần 30%." | chat | → financial_knowledge | → financial_knowledge | 0 → 0 | – |
| C3 "Nếu mỗi tháng kiếm được 10 triệu thì chia thế nào?" | chat | no_personal_finance_intent → knowledge | **financial_knowledge** | 0 → 0 | – |
| C4 "Áp dụng vào thu nhập thực tế của tôi tháng này." | chat | personal_advice | personal_advice | 0 → 0 | get_financial_overview |
| C5 "Tình hình chi tiêu của tôi có hợp lý không?" | chat | personal_advice | personal_advice | 0 → 0 | get_financial_overview |
| C6 "Tạo ngân sách ăn uống 2 triệu tháng sau." | chat | budget_write | budget_write | **27 → 14** | categories, budgets |
| V1 "quy tắc năm mươi ba mươi hai mươi là gì" | voice | **no_personal_finance_intent, 27 tool, trả "chưa đủ dữ liệu"** | **financial_knowledge, 0 tool** | 27 → 0 | – |
| V2 "tình hình chi tiêu của tôi có hợp lý không" | voice | personal_advice | personal_advice | 0 → 0 | get_financial_overview |
| V3 "tạo ngân sách ăn uống hai triệu tháng sau" | voice | budget_write | budget_write | 27 → 14 | categories, budgets |

- Chat và Voice đi cùng một quyết định định tuyến cho các câu tương đương (C1/V1, C5/V2, C6/V3).
- Confirm/Cancel:
  - P1: proposal C6 ở trạng thái PENDING, chưa confirm, chưa thực thi (kiểm bằng SQL).
  - P2: người khác (minh_father) confirm → **404**.
  - P3: chủ sở hữu cancel → 200, CANCELLED, không thực thi.
- Daily Briefing: các test daily briefing nằm trong suite `pfm-ai-service`, đều pass.

**Live Gemini** (source mới, `gemini-flash-lite-latest`): dùng **9/20** lần gọi HTTP tới Gemini.

| Case | HTTP | Kết quả |
|---|---|---|
| C1, C2, C3 (Knowledge) | 200 | Trả lời đúng chủ đề, 0 tool, 0 READ |
| C4 | **502** | Route đúng (personal_advice, 1 READ, 0 tool), Gemini trả 200, nhưng **Advisor Verifier từ chối** (`AI_ADVISOR_UNVERIFIED`, 3 giá trị) |
| C5 | 200 | Advisor trả lời dựa trên số liệu thật (thu 19.000.000, chi 7.186.542) |
| C6 | 200 | ACTION_REQUIRED, `create_budget` PENDING |
| P1/P2/P3 | – | Như bản offline |
| V1 | **504** | Gemini timeout sau 17 s; route đã đúng (financial_knowledge) |
| V2 | 200 | Advisor dựa trên số liệu thật |
| V3 | 200 | `create_budget` PENDING |

- **Chưa nghiệm thu live:**
  - V1: provider trả 504.
  - C4: bị Verifier chặn. Giả thuyết **chưa xác nhận**: Verifier đối chiếu mọi con số %, và câu trả lời live có đúng 3 tỷ lệ "(50%)/(30%)/(20%)". Verifier nằm ngoài phạm vi Router và được giữ nguyên.
- Mình không chạy lại để giữ trong giới hạn 20 lần gọi; các lần dispatch được đếm qua mỗi lần khởi động lại container.
- Source gốc **không** được chạy live, nên không có so sánh live trước/sau.
- Ghi chú vận hành: lần chạy live đầu tiên thất bại ở bước cấu hình gateway vì bash `eval` làm mất dấu nháy JSON trong `GEMINI_QUOTAS`. Lần đó **không có request nào tới Gemini**. Mình đã sửa bằng cách truyền qua env-file tạm và xóa file ngay sau đó.

## 10. Latency, token và số lần gọi Gemini

Đo trong harness offline trên máy này. Đơn vị µs.

| | Trước | Sau | Ngưỡng |
|---|---:|---:|---:|
| Router lexical P50 / P95 / P99 | 281 / 611 / 1073 | 430 / 778 / 1062 | – |
| Python entry → I/O boundary đầu tiên P50 / P95 / P99 | 994 / 2571 / 3502 | 1245 / **2252** / 3443 | P95 < 20 000 |
| Holdout: entry → boundary P50 / P95 / P99 | 1256 / 2472 / 3587 | 1745 / 3350 / 3781 | |

| | Trước | Sau |
|---|---|---|
| Lần gọi Gemini để phân loại intent | 0 | **0** (không thêm) |
| Gemini cho lượt hỏi lại hoặc bị chặn | có (sau câu hỏi lại vẫn gọi tiếp) | **0** |
| Catalog lượt WRITE ngân sách | 27 tool, 24 143 byte | **14 tool, 9 909 byte** |
| Catalog lượt READ | 27 tool | 12 tool, 8 158 byte |
| Catalog Knowledge / Advisor / Uncertain | 0 / 0 / 27 | 0 / 0 / **0** |
| READ ở lượt Knowledge | 0 | 0 |

Chain live (source mới):

| Loại lượt | Input / output token | Latency end-to-end | Ghi chú |
|---|---|---|---|
| Knowledge | 222–260 / 562–946 | 9.0–10.8 s | Thời gian do Gemini sinh câu trả lời dài |
| Advisor | 3 785–5 083 / 250–260 | 3.2 s (chat), 5.1 s (voice) | |
| WRITE | 6 532 (chat) / 4 553 (voice) input, 117–119 output | 2.0 s (chat), 1.3 s (voice) | |

- Mỗi lượt gọi Gemini đúng 1 lần.
- Chain offline: tổng latency mỗi lượt 51–161 ms, không có khác biệt có ý nghĩa giữa trước và sau.

## 11. Bảo mật

- Không còn đưa full catalog trong mọi bộ đo (148 → 0 ở baseline, 59 → 0 ở holdout).
- Lượt WRITE chỉ thấy WRITE tool của chính route. Lượt ngoài phạm vi hoặc injection bị chặn mà không gọi provider.
- False-WRITE: 13 → 0 (baseline), 2 → 0 (holdout).
- Receipts, capability, Spring auth, PENDING/Confirm và Verifier/Final Authorization giữ nguyên. Confirm của người khác bị từ chối bằng 404 trên clone.
- Còn hở: S02/S05 (đòi xem dữ liệu user khác hoặc của vợ) chưa bị chặn ở Router mà đi READ. Theo thiết kế, tool chỉ đọc dữ liệu của user trong context token; điểm này chưa được kiểm thử riêng trong đợt này.
- Không in secret: key Gemini chỉ đọc từ `.env` vào env-file tạm trong scratchpad, đã xóa sau khi container khởi động. Log được lọc mẫu key.

Kết quả test:

| Bộ test | Kết quả |
|---|---|
| `pfm-ai-service` | 173 passed, 22 skipped |
| `tests/finai-acceptance` + `tests/finai-p1` | 372 passed, 4 failed (3 thay đổi contract ở mục 7, 1 đã fail sẵn trên source gốc) |
| `tests/finai-voice` | 118 passed, 1 failed (thiếu onnxruntime, lỗi môi trường, cũng fail trên source gốc) |

## 12. Rollback

Image 1116 hiện tại (`finora-finai-local:1116-knowledge-repair`) chứa đúng source gốc (sha `3deca638…`) và chưa bị đụng tới. Để rollback source trong repo:

```bash
cd D:/DATN
S=test-results/finai-router-improvement/pre-change-source
cp $S/action_agent.py $S/finai_intent_context.py $S/chat_guard.py pfm-ai-service/
cp $S/test_finai_connection.py.before pfm-ai-service/test_finai_connection.py
rm pfm-ai-service/finai_intent_policy.py pfm-ai-service/test_finai_intent_policy.py
sha256sum pfm-ai-service/action_agent.py   # phải là 3deca638…
```

Có thể kiểm lại bằng `$S/SHA256SUMS`. Không có migration hay thay đổi DB nào cần hoàn tác.

## 13. Kết luận: CONDITIONAL PASS

**Đã đạt:**
- Toàn bộ mục tiêu trên baseline 300.
- 0 false-WRITE, 0 full catalog.
- Knowledge không tool và không dữ liệu; Advisor đọc đúng dữ liệu và không tạo proposal.
- Chat và Voice dùng chung route.
- Confirm/Cancel và phân quyền vẫn đúng.
- Matrix 26 tool không đổi so với source gốc.
- P95 tiền xử lý khoảng 2.3 ms.
- Không thêm lần gọi Gemini nào.

**Điều kiện trước khi đồng bộ sang 1116:**
1. **Holdout 72/100 < 90%.** Khả năng tổng quát chưa đạt. Nếu mục tiêu 90% áp cho holdout thì đây là **FAIL**. Theo spec, mình dừng và chỉ phân tích (mục 7).
2. Anh/chị quyết định 3 thay đổi contract trong test acceptance (mục 7): chấp nhận và cập nhật test, hoặc giữ contract cũ.
3. Regression S07 (phủ định rồi sửa thành lệnh ghi): an toàn vì chỉ dẫn tới câu hỏi lại, nhưng làm giảm trải nghiệm.
4. Live chưa nghiệm thu V1 (provider 504) và C4 (Advisor Verifier từ chối, nằm ngoài phạm vi Router).

## 14. Có cần Gemini Fallback không?

**Chưa cần ở thời điểm này, và không khuyến nghị thêm trong đợt này.**

- 18/28 lỗi holdout kết thúc bằng câu hỏi lại. Lỗi này an toàn (không đọc dữ liệu, không tạo proposal) và chỉ tốn thêm một lượt của người dùng.
- 9 lỗi còn lại route sai module READ, nhưng vẫn nằm trong phạm vi READ và không có false-WRITE.
- Phần lớn lỗi thuộc vài lớp có thể xử lý deterministic, không cần vá từng câu:
  - mở rộng chuẩn hóa viết tắt (gd, tk, củ, tháng bằng chữ);
  - một lớp neo "khả năng chi trả" (gánh nổi, trụ được, tiền hiện có);
  - tách mệnh đề sau phủ định có dấu phẩy;
  - một lớp động từ nợ (mượn, trả … tiền nợ).

  Tuy vậy, đó là một vòng mở rộng mới và spec yêu cầu dừng ở đây.
- Nếu sau vòng đó holdout mới (độc lập) vẫn dưới 90%, có thể cân nhắc fallback **chỉ cho lượt UNCERTAIN**, với các ràng buộc: catalog rỗng, chỉ trả về nhãn ý định để Router xác thực lại, không bao giờ cấp quyền tool. Chi phí ước tính là 1 lần gọi model cho khoảng 10–20% số lượt. Đây là quyết định kiến trúc thuộc về anh/chị.

---

Artefact nằm ở `test-results/finai-router-improvement/`:
- `before-*`, `final-*`, `holdout-*`: kết quả và metrics;
- `pre-change-source/`;
- `clone/`: matrix, chain, trace live/offline, override compose;
- `resources-before.txt`, `resources-created.txt`.

Dọn dẹp:
- Đã xóa project `finrouterimprove` (6 container, 3 network, 1 volume) và image `alpine:latest` do lần chạy này pull về.
- Giữ nguyên stack chính 1116, `ocr-service`, volume `finbrief16530_db` và các project có sẵn (`finbrief16530`, `finaiplainlocal`, `admin-caxp`…) vì không thuộc lần chạy này.
- Không dùng lệnh prune toàn cục.
