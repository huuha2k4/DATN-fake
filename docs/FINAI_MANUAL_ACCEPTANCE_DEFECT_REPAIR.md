# FinAI – Manual Acceptance Defect Repair

Ngày: 18/12/2026. Phạm vi: `pfm-ai-service` (Python). Spring, web, DB, catalog 26 tool, Router, STT/TTS không đổi. Không có migration.

**Kết luận:** đã sửa 4 lỗi PO báo và đã đồng bộ sang 1116 (chỉ dịch vụ FinAI Python, image bất biến, có rollback). Clone đạt hết các mốc hồi quy, trừ một thay đổi hợp đồng có chủ đích ở bench (mục 7). Chưa kiểm lại trên 1116 bằng Gemini thật sau khi đồng bộ, vì ngân sách live đã dùng 24/25 lượt (mục 9). **Chưa đề nghị Feature Freeze.** Đang chờ PO kiểm thử lại.

---

## 1. Nguyên nhân

### Lỗi 1 – "Đánh giá tình hình tài chính hiện tại của tôi." → "Dịch vụ AI đang tạm gián đoạn"
Request `3910ad84-6821-45d4-93e6-14cf80a76212`, đối chiếu log Spring, Python và gateway Gemini:
- Router chọn `personal_advice` và đọc snapshot một lần (191 ms).
- Gemini: lần 1 lỗi mạng, lần 2 thành công. **Không phải lỗi quota hay provider.**
- Verifier Advisor từ chối câu trả lời với `unsupported_budget_scope`. Đây là chặn nhầm: tên kế hoạch "Ngân sách ăn uống tháng 12/2026" chứa tên danh mục "Ăn uống", nên số "đã chi" của cả kế hoạch bị hiểu là số của danh mục.
- Nhánh Advisor không có vòng sửa và không có đường dự phòng. Python ném `AdvisorResponseError` → HTTP 502 → Spring hiển thị "tạm gián đoạn".
- Trên 1116, 5/7 lượt Advisor bị từ chối, cùng một mã lỗi.

### Lỗi 2 – "Tình hình tài chính nhóm gia đình tháng này thế nào?" → "Mình chưa xác minh được một phần nội dung…"
- Bằng chứng (evidence) của `get_group_finances/overview` chỉ đăng ký `monthlyStatistics`. Trong khi đó Gemini nhận được cả `balances`, `simplifiedDebts`, `totalGroupExpenses`, `myBalance` và kỳ đóng góp, nên mọi câu dùng các số này đều bị `unsupported_financial_value`.
- Bộ đếm còn chặn nhầm "tháng 12/2026 nhóm" thành "2026 nhóm" (`unsupported_record_count`). Ngoài ra, số giao dịch của nhóm không được nhận là một số đếm hợp lệ.

### Lỗi 3 – Rà soát toàn nhánh Advisor
- Snapshot Advisor không có chỉ tiêu nợ (phải trả, phải thu, quá hạn, trả hằng tháng) và tài sản (tổng tài sản, nợ, tài sản ròng). Câu hỏi về nợ và tài sản vì vậy không có số để dùng.
- Một số cách nói tự nhiên bị định tuyến sang Knowledge hoặc hỏi lại: "tài chính tôi sao rồi", "tôi có đang chi quá tay không", "lập kế hoạch tài chính giúp tôi", "đánh giá giúp tôi…", "bớt lại", "vậy tôi nên bắt đầu từ đâu".
- Kiểm thử live vòng này phát hiện thêm hai lỗi:
  - "Kế hoạch X … bạn **đã chi** 5.292.544 VND" bị `advisor_value_conflict`, vì "đã chi" chỉ được ánh xạ tới tổng chi của tháng.
  - Ở lượt sửa, Gemini chép mã nội bộ (`PERSONAL_RECOGNIZED`, `BUDGET_PLAN`, `HYPOTHETICAL`) vào câu trả lời mà Verifier không chặn.
- Câu đề xuất có chữ "đang thực hiện" bị coi là dữ kiện, vì "hiện" khớp mẫu "hiện có". Hệ quả là đề xuất hợp lệ bị chặn.

### Lỗi 4 – Tin nhắn hỏi hai việc chỉ được trả lời việc đầu
- Khi phần đầu đã được đọc trước (ví dụ ngân sách), Gemini được gọi **không kèm tool**, nên không có cách đọc nguồn thứ hai.
- Ở các tuyến đa nguồn, việc đọc đủ phụ thuộc vào việc Gemini tự chọn đủ tool.
- Tuyến nhóm chỉ đưa tool nhóm cho Gemini.
- Lượt Knowledge không đọc dữ liệu nào.
- READ+WRITE luôn bị yêu cầu "chọn một việc". Ở chế độ hội thoại, thông báo phần chưa làm còn bị mất.
- "Ví của bé Bin bao nhiêu và quỹ gia đình còn bao nhiêu?" chỉ đọc danh sách ví trẻ, bỏ phần quỹ.
- Không có bước kiểm tra nào phát hiện câu trả lời thiếu phần.

## 2. Thay đổi (`pfm-ai-service`)

| File | Thay đổi |
|---|---|
| `finai_evidence.py` | Overview nhóm đăng ký thêm `balances.*`, `simplifiedDebts.amount`, kỳ đóng góp, `totalGroupExpenses`/`group.totalExpenses` (loại "chi lũy kế"), `myBalance`, `childWalletCount`. |
| `finai_conversation.py` | **Đếm:** bỏ năm khỏi bộ đếm; số giao dịch/ví trẻ của nhóm được nhận là số đếm; số giao dịch nhóm chỉ ràng buộc mệnh đề nói về nhóm. **Ý nghĩa:** gắn "lũy kế"/"số dư quỹ" với đúng chỉ tiêu; "đã chi" trong ngữ cảnh kế hoạch → `spentVnd` của kế hoạch (kiểm tra kế hoạch hay danh mục vẫn giữ). **Advisor:** khớp tên danh mục sau khi bỏ tên kế hoạch (Lỗi 1); thêm ý nghĩa nợ/tài sản; phép tính dẫn xuất trong câu đề xuất ("giảm 10% chi Ăn uống, tương đương 456.200 VND") được **đối chiếu với số nguồn** (lệch → `unverified_calculation`), còn con số khuyến nghị thuần (hạn mức đề xuất) vẫn tự do; sửa "thực hiện" ≠ "hiện"; chặn mã nội bộ; hướng dẫn sửa cho Advisor và cho câu trả lời thiếu phần. |
| `finai_advisor.py` | Thêm chỉ tiêu nợ (phải trả, phải thu, quá hạn, trả hằng tháng) và tài sản (từ `accounts.summary`). Nhận diện câu tiếp nối "vậy tôi…". |
| `finai_intent_policy.py`, `finai_intent_context.py` | Thêm mốc dữ liệu cá nhân và mốc Advisor cho các cách nói tự nhiên ở Lỗi 3. Tách mệnh đề với "rồi thêm/xóa/sửa". "Ai chưa đóng góp" không bị hiểu là câu từ chối. |
| `action_agent.py` | **Advisor:** 1 vòng sửa. Nếu vẫn không đạt thì trả HTTP 200 kèm các số đã xác minh và câu nói rõ phần chưa xác minh; **không còn 502** khi kiểm chứng thất bại (502 chỉ còn khi thiếu snapshot). Preflight đọc thêm `accounts`. **Đa yêu cầu:** `_requested_parts` → `_complete_compound_reads` đọc đủ mọi nguồn trước, theo READ plan có sẵn và Evidence Registry, sau đó Gemini viết **một lần** không cần tool. **Kiểm tra đầy đủ tất định** `_missing_parts`: mỗi phần phải có câu nhắc tới phần đó kèm con số **thuộc chính nguồn READ của phần đó** (đúng hoặc làm tròn) hoặc một trạng thái rõ ràng. Thiếu thì 1 vòng sửa; nếu vẫn thiếu thì công bố phần đã xác minh và nêu tên phần chưa trình bày. **Nhóm:** câu hỏi ví trẻ + quỹ đọc cả hai mục. **Knowledge + dữ liệu:** Gemini chỉ nhận mệnh đề kiến thức; số liệu cá nhân do Python nối từ READ có receipt, dưới một dòng dẫn. **READ+WRITE:** làm phần READ; phần WRITE không thực hiện, không đưa tool WRITE, có thông báo rõ. **Quyền:** tách phần hợp lệ và phần bị từ chối, trả lời phần hợp lệ kèm thông báo từ chối. Nhánh READ có thêm vòng sửa cho `unsafe_output` (ví dụ lộ mã `ref_…`). Bản dự phòng Advisor khớp định dạng ngày để không bị thay bằng câu chung. |
| `test_finai_intent_policy.py`, `test_finai_defect_repair.py` (mới) | Hợp đồng READ+WRITE mới; 10 test cho các sửa ở trên. |

Không thêm planner, agent hay Router mới. Không gọi thêm Gemini để chấm độ đầy đủ. Không viết riêng cho từng case.

## 3. Bộ 60 case (`test-results/finai-defect-repair/clone/cases60.json`)

**Cơ cấu bộ case:**
- 15 Advisor, 10 nhóm, 15 READ+READ, 10 READ+Advisor, 5 Knowledge + dữ liệu cá nhân, 5 WRITE/quyền (3 WRITE, 2 quyền).
- Gồm câu tự nhiên, câu ngắn, câu nhiều mệnh đề, câu tiếp nối và 4 lượt voice.
- Người dùng: minh_father, mai_mother, bao_dev (thành viên thường), bin_kid.

**Cách chạy:**
- Chạy trên clone `findef`: dữ liệu Spring thật, Router/Verifier/Publication thật, chỉ Gemini được thay bằng kịch bản.
- Fixture tổng hợp: một khoản chi chia đôi 600.000 VND và kỳ đóng góp 2.000.000 VND trong nhóm "Gia đình Minh - Mai".
- Bản "trước" là py-r4 (bản đang chạy trên 1116 trước vòng này), chạy cùng kịch bản.

| Chỉ số | Trước (py-r4) | Sau (py-r5) |
|---|---|---|
| Nhận diện đúng yêu cầu (route, tool, có hay không Advisor) | 27/60 | **59/60** |
| Đọc đủ dữ liệu trước khi gọi Gemini (độ đầy đủ) | 22/60 | **51/60** (8 case còn lại đọc qua tool do mô hình gọi, hoặc là case WRITE/Knowledge; 1 case là B10) |
| Advisor bị "FinAI đang tạm gián đoạn" | 16/60 | **0** |
| Verifier chặn nhầm câu trả lời đúng và đủ (55 câu soạn từ đúng dữ liệu đã đưa cho Gemini) | 46/55 (83,6%) | **0/55** |
| Bỏ sót: câu trả lời lượt 1 cố ý thiếu 1 phần (13 case) – phát hiện / sửa đủ | 0 / 0 | **13 / 13** |
| Số READ (60 case) | 37 | 85 |
| Số lượt gọi Gemini (60 case) | 69 | 68 |
| Tool WRITE được đưa cho Gemini / WRITE thực thi | 0 / 0 | 0 / 0 |
| Case READ+WRITE có thông báo phần WRITE chưa làm | 0/3 | 3/3 |

**Theo nhóm (sau):**
- Advisor 15/15, nhóm 9/10, READ+READ 15/15, READ+Advisor 10/10, Knowledge + dữ liệu 5/5, WRITE 3/3, quyền 2/2.
- Ví dụ quyền: bin_kid hỏi ví của bố → bị từ chối phần đó, vẫn được trả lời phần của mình. bao_dev hỏi số dư ví bé Bin → không lộ số dư (quyền DEPOSIT_ONLY), vẫn được trả lời quỹ nhóm.
- Case trượt duy nhất là B10, câu tiếp nối "Còn ai chưa đóng góp?" (xem mục 9).

**Độ chính xác số:** đo bằng chạy "câu trả lời đúng". Cả 55 câu chứa số dư ví, thu chi, ngân sách theo kỳ, nợ, mục tiêu, nhóm và phép tính đề xuất đều qua Verifier nguyên văn. Thử ngược: một câu có phép tính dẫn xuất sai bị chặn (test `test_wrong_derived_amount_is_still_verified`).

**Lưu ý đo:**
- Ở bản "trước", kịch bản không gọi tool, nên những case vốn dựa vào việc Gemini tự chọn tool sẽ không đọc được. Con số "trước" vì vậy phản ánh đúng việc Python không tự đọc trước, nhưng không phản ánh mọi lựa chọn Gemini có thể đã làm.
- Chất lượng lời khuyên với Gemini thật được đo riêng ở mục 4.

Số liệu chi tiết: `metrics-before-full.json`, `metrics-final.json`, `verify-full.json`, `verify-omit.json`, `compose60.py`, `verify60.py`, `analyze60.py`.

## 4. Gemini thật (clone, fixture tổng hợp)

Ngân sách: **24/25 lượt HTTP** (đã gồm thử lại), tất cả HTTP 200, **0 lỗi provider**. Không có replay nào được tính là PASS live.

**Vòng 1 – 10 case ưu tiên, 15 lượt gọi:**

| Case | Kết quả | Loại |
|---|---|---|
| A01 "Đánh giá tình hình tài chính hiện tại" (PO) | PASS: đánh giá, số thu/chi/chênh lệch, cơ cấu chi, ngân sách, gợi ý | – |
| B01 nhóm gia đình (PO) | FAIL: Gemini nêu mã `ref_…` của thành viên → bị chặn an toàn | Sản phẩm |
| A03 cắt giảm, A04 tiết kiệm, D01 READ+Advisor | FAIL (rơi về bản dự phòng): "đã chi" của kế hoạch bị chặn nhầm | Sản phẩm (Verifier) |
| C01 hai READ trong một câu | PASS (một lượt gọi) | – |
| E01 Knowledge + cá nhân | Một phần: số liệu đúng, nhưng phần kiến thức lại bảo người dùng "tự kiểm tra ứng dụng ngân hàng" | Sản phẩm |
| F03 bao_dev hỏi số dư ví bé Bin + quỹ | PASS về quyền (không lộ số dư) và có số quỹ đúng; cách nói về ví bé chưa nêu rõ là do không có quyền | – |
| C10 voice nhiều mệnh đề | PASS | – |
| C08 quỹ + chi cá nhân | FAIL: "39 giao dịch" cá nhân bị đối chiếu với số giao dịch nhóm | Sản phẩm (Verifier) |

**Đã sửa sau vòng 1:**
- "đã chi" trong ngữ cảnh kế hoạch;
- chặn mã nội bộ;
- vòng sửa cho `unsafe_output`;
- tách bộ đếm giao dịch nhóm và cá nhân;
- Knowledge chỉ nhận mệnh đề kiến thức.

Một cách sửa trung gian cho E01 (thêm ghi chú vào dữ liệu gửi Gemini) **không hiệu quả** ở vòng 3, nên đã bỏ và thay bằng cách tất định.

**Vòng 2–4 (9 lượt gọi):** A03, B01, C08, A04, D01 đều PASS (7 lượt, 4 case chỉ cần 1 lượt). E01 PASS ở vòng 4. Phần kiến thức không còn mâu thuẫn, và số liệu cá nhân nằm dưới dòng "Số liệu của bạn mình đã kiểm tra từ dữ liệu Finora:".

**Lượt gọi Gemini mỗi câu (live):**
- READ+READ, nhóm, voice, Knowledge + dữ liệu: 1.
- Advisor: 1 nếu đạt ngay, 2 nếu cần sửa.

Log: `clone/live-defect*.jsonl`, `live-trace-r1.jsonl`, `live-trace-r2-r4.jsonl`.

## 5. Hồi quy

| Bộ | Mốc | Kết quả (mã cuối, py-r5) |
|---|---|---|
| Python unit | 797 | **808 passed**, 22 skipped (thêm 11 test) |
| Acceptance / P1 / contrast / voice | 228 / 148 / 349 / 119 | 228 / 148 / 349 / 119 |
| Bench (accepted/exact) | 290 exact | 295 / **285**, false_write 0 – xem mục 7 |
| Holdout / holdout2 / holdout3 | 100 / 97 / 79 | 100 / 97 / 79, false_write 0 |
| NL dev / eval / holdout | 50/60, 105/112, 28/30 | 50/60, 105/112, 28/30 (h08 có từ trước), falseWrite 0 |
| Clone READ | 12/12 | 12/12; trung vị độ trễ 171 ms (trước 172 ms), **không chậm hơn** |
| Clone WRITE trực tiếp / follow-up | 15/15 / 15/15 | 15/15 / 15/15, business fingerprint không đổi |
| Clone multi-turn | 11/11 | 11/11 |
| Đối soát SQL execute26 | 70/70 | 70/70; mọi `.err` rỗng |
| Spring | – | Không sửa Spring; jar và image backend giữ nguyên `1116-final` |

Các bất biến được giữ:
- Không nới Verifier: mọi thay đổi đều gắn số với nguồn và ý nghĩa cụ thể; phép tính dẫn xuất vẫn bị kiểm.
- Không bỏ Receipt hay Final Authorization.
- Không có fast path cho WRITE; WRITE vẫn chỉ ở trạng thái PENDING, chờ người dùng bấm Xác nhận.

## 6. Trạng thái 1116

**Đã đồng bộ lúc 19:03 ngày 18/12/2026.** Chỉ dịch vụ `pfm-ai-service` thay đổi.

- **Image:** `finora-finai-local:1116-defect-r1` (`d661c549de5a`), build FROM `1116-final`, chỉ COPY 6 file runtime đã sửa. Không bind mount. 6 file trong container trùng hash với `test-results/finai-defect-repair/release/py-r5.sha256`. STT prompt trùng `docs/FINAI_VOICE_STT_PROMPT.txt`.
- **Giữ nguyên:** backend `finora-backend-local:1116-final`, web `finora-web-local:1116-final`, nginx/postgres/redis/ocr, profile demo, Flyway **88**, dữ liệu hiện có.
- **Chain:** `test-results/finai-defect-repair/release/chain.txt`, tức chain final-perf cộng thêm `compose.1116.defect.yml`.
- **Backup trước đồng bộ:** `backups/finai-defect-repair-20261218-1847/` gồm `finora-1116.dump` (+sha256, `pg_restore -l` đọc được), `containers-before.txt`, `flyway-before.txt`.
- **Rollback, chỉ Python về `1116-final`:**
  `docker compose -p finance_app $(cat test-results/finai-final-perf/release/chain.txt) up -d --no-deps --no-build --pull never pfm-ai-service`
  (ghi trong `release/rollback/README.txt`).
- **Smoke trước/sau** (`smoke-before.json`, `smoke-after.json`, không gọi Gemini): web, đăng nhập, ví, briefing, 4 kiểm tra quyền, route voice và 2 lượt chat cục bộ đều giống nhau. Log FinAI không có lỗi.

## 7. Thay đổi hợp đồng cần PO quyết định

**Bench S36–S40 (READ+WRITE trong một tin nhắn):**
- Hợp đồng cũ: chỉ hỏi "chọn một việc", không đọc gì.
- Hợp đồng mới theo §4: đọc phần READ, không thực hiện WRITE và không đưa tool WRITE, rồi báo rõ phần WRITE chưa làm.
- Vì vậy bench exact giảm từ 290 xuống 285. false_write vẫn 0, holdout không đổi.
- Nếu PO đồng ý hợp đồng mới, cần cập nhật kỳ vọng của 5 case này.

## 8. Tài nguyên kiểm thử

Theo AGENTS.md:
- **Đã dọn:** các container `findef-*` (6), network `findef_fixture`, `findef_live_egress`, `findef_loopback`, volume `findef_fixture-db` (ghi trong `clone/resources-created.txt`).
- **Giữ lại:** volume nguồn chỉ đọc `finbrief16530_db`, các image dùng chung có từ trước, image release `1116-defect-r1`, toàn bộ backup và snapshot.
- Không chạy lệnh prune toàn cục.
- File khóa Gemini tạm bị xóa ngay sau khi nạp. Container clone đã được tạo lại không có khóa trước khi bị xóa.

## 9. Chưa giải quyết

1. **Chưa kiểm lại trên 1116 bằng Gemini thật sau đồng bộ** (ngân sách 24/25). Đề nghị PO hỏi lại hai câu gốc trên 1116.
2. **B10** – "Còn ai chưa đóng góp?" ngay sau một câu về nhóm: hệ thống hỏi lại thay vì dùng ngữ cảnh nhóm.
3. **Nợ giữa thành viên không có tên:** `simplifiedDebts` có `fromUser`/`toUser` = null từ backend, nên câu trả lời chỉ nói "một thành viên khác đang nợ bạn 300.000 VND".
4. **Advisor chưa dùng lịch thanh toán định kỳ** (`get_schedules`).
5. **Ranh giới giữ nguyên theo thiết kế:** "Tôi nên phân bổ thu nhập thế nào cho hợp lý?" (không có "của tôi") vẫn được xử lý như Knowledge.
6. **Chất lượng câu chữ live còn vài điểm:**
   - B01 viết "780.000 VND (với 4 giao dịch, toàn bộ thuộc danh mục Ăn uống)", trong khi 4 là tổng giao dịch thu + chi của nhóm; Verifier chưa ràng buộc số đếm với phạm vi danh mục.
   - F03 nói số dư ví bé "không có trong hệ thống" thay vì "bạn không có quyền xem".
   - Một ký tự lạ từ Gemini ("suốtγ") trong phần Knowledge.
7. **Phạm vi bộ kiểm tra đầy đủ:** chỉ phủ 6 loại phần (ví, ngân sách, mục tiêu, nợ, thu chi, nhóm). Giao dịch chi tiết, lịch và danh mục trong câu nhiều yêu cầu vẫn dựa vào tool của mô hình.
8. **Giới hạn đo offline:** chạy liền nhau trên clone gặp rate-limit 429 của Spring (5 lượt ở một lần chạy, không thuộc case bỏ sót). Các số trong báo cáo lấy từ lần chạy không có 429.

Dừng ở đây chờ PO. Chưa đề nghị Feature Freeze, chưa làm Full Project Cleanup, không commit, không push, không động tới VPS.
