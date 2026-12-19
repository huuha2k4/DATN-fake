# pfm-ai-service

Dịch vụ AI của Finora (FastAPI, Python 3.10). Dịch vụ gồm hai phần tách biệt:

- **FinAI Assistant** (`finai/`): trợ lý hội thoại Chat V2 và Voice. Gemini gọi công cụ READ/WRITE qua Spring, rồi câu trả lời được kiểm chứng trước khi công bố.
- **Dịch vụ phân tích độc lập** (`analytics/`, `finai_analysis/`): dự báo, phát hiện bất thường, hồ sơ hành vi, gợi ý và lõi phân tích tài chính tất định. Các dịch vụ này không phụ thuộc vào hội thoại.

Spring Boot là cổng vào duy nhất. Mọi endpoint `/api/*` yêu cầu header `X-FinAI-Service-Secret` (tối thiểu 32 ký tự). Dịch vụ không mở cổng ra ngoài mạng Docker.

## Cây thư mục

```
pfm-ai-service/
├── api/                    HTTP API
│   ├── main.py             FastAPI app, middleware xác thực nội bộ, mọi endpoint (entrypoint: api.main:app)
│   └── operation_observation.py   Số đo theo request trả cho Spring (X-Finora-Ai-Metrics)
├── core/
│   └── database.py         SQLAlchemy engine, session, ORM model, resolve_user_id
├── finai/                  FinAI Assistant
│   ├── agent/              Điều phối
│   │   ├── action_agent.py        Action Agent: vòng gọi Gemini, 12 READ + 14 WRITE, proposal chờ xác nhận, router, publication
│   │   ├── action_dialog.py       Lựa chọn và hội thoại nghiệp vụ dựa trên kết quả READ đã xác thực
│   │   ├── finai_intent_policy.py Chính sách ý định dùng chung cho Chat và Voice
│   │   ├── finai_p0_trace.py      Trace chẩn đoán (opt-in), không ghi giá trị tham số
│   │   └── agent.py               Chat LangGraph cũ (/api/chat)
│   ├── tools/              Lập kế hoạch READ
│   │   ├── finai_planning.py      Kế hoạch READ có giới hạn cho nghĩa vụ kiểm chứng được
│   │   ├── finai_recipes.py       Biên dịch một READ từ mô tả lượt tin cậy
│   │   └── tools.py               Công cụ của chat LangGraph cũ
│   ├── conversation/       Hội thoại và ngữ cảnh
│   │   ├── finai_conversation.py  Tin nhắn Gemini, kiểm tra câu trả lời (Verifier), repair, partial publication
│   │   ├── finai_intent_context.py Ngữ cảnh ý định và trọng tâm hội thoại
│   │   ├── finai_typed_reply.py   Đối chiếu dữ kiện model chọn với bằng chứng của lượt
│   │   ├── finai_claims.py        Khẳng định tiền tệ gắn với bằng chứng có kiểu
│   │   ├── finai_publication.py   Metadata công bố gửi về Spring
│   │   └── finai_general_templates.py Mẫu câu không chứa dữ liệu cá nhân
│   ├── advisor/            Tư vấn tài chính
│   │   ├── finai_advice.py        Tích hợp Financial Analysis Core vào lượt Advisor (Simulator, câu trả lời trực tiếp)
│   │   ├── finai_advisor.py       Dữ liệu phân tích được phép và hợp đồng đầu ra của Advisor
│   │   └── daily_briefing.py      Bản tin tài chính hằng ngày
│   ├── security/           Guardrail, bằng chứng, an toàn READ
│   │   ├── chat_guard.py          Phạm vi tài chính cá nhân của trợ lý
│   │   ├── finai_evidence.py      Phép chiếu bằng chứng từ hợp đồng READ của Spring
│   │   └── finai_read_safety.py   Read memo và ranh giới đầu ra tất định
│   └── voice/              Voice (STT, TTS, VAD, WebSocket)
│       ├── voice_ws.py            Kết nối WebSocket Voice
│       ├── voice_chat.py          Cầu nối Voice → Chat V2 qua Spring
│       ├── voice_stt.py           Groq Whisper (STT)
│       ├── voice_speechify.py     Speechify (TTS)
│       ├── voice_vad.py           Silero VAD (đọc models/silero-v6.2.2.onnx)
│       ├── voice_normalization.py Chuẩn hoá lời nói tiếng Việt
│       ├── voice_session_auth.py  Ticket và lease phiên Voice
│       └── voice_settings.py      Cấu hình hai profile Voice
├── finai_analysis/         Financial Analysis Core: chỉ số, dự báo, kịch bản (Simulator), rủi ro, chọn và kiểm chứng chỉ số
├── gateway/                Gemini Provider và AI Gateway
│   ├── ai_gateway.py       Admission, quota, failover cho generateContent (OCR cũng dùng)
│   ├── gateway_ops.py      Metadata vận hành dùng chung (OCR cũng dùng)
│   ├── gateway_admin.py    Route quản trị nội bộ của gateway
│   ├── gemini_models.py    Ranh giới LangChain/Gemini: chuyển đổi tin nhắn, gắn tool
│   └── voice_admission.py  Chính sách admission cho provider Voice
├── analytics/              Dịch vụ phân tích độc lập (AI 2–5)
│   ├── forecast_engine.py, forecaster.py         Dự báo số dư, chi tiêu, danh mục, mục tiêu
│   ├── anomaly_engine.py, anomaly_detector.py    Phát hiện giao dịch bất thường
│   ├── behavior_engine.py, behavior_profiler.py  Hồ sơ hành vi chi tiêu
│   ├── recommender.py                            Gợi ý cá nhân hoá
│   └── analytics_runtime.py                      Tiện ích runtime dùng chung
├── scripts/                Script thủ công: seed dữ liệu, benchmark, xem DB, audit tool selection
├── tests/                  Unit và contract test (pytest)
├── models/                 Model Silero VAD và checksum
├── Dockerfile, .dockerignore, requirements*.txt, constraints.txt, pytest.ini
```

Hướng phụ thuộc chính: `api` → `finai`, `analytics`, `gateway`, `core`; `finai.advisor` → `finai_analysis`; `analytics` → `core`, `finai_analysis` (và `gateway` cho gợi ý dùng Gemini); `gateway` không phụ thuộc vào `finai`, trừ một import lười tới `finai.voice.voice_settings` khi bật Voice. Các vòng import có từ trước (ví dụ `action_agent` ↔ `finai_publication`) được giữ nguyên bằng import lười trong hàm.

## Chạy

```bash
# Docker (từ thư mục gốc repository)
docker compose up -d --build pfm-ai-service

# Local, từ pfm-ai-service/
uvicorn api.main:app --port 8000
python -m pytest                      # pytest.ini: pythonpath = ., testpaths = tests
python -m scripts.seed_data           # script chạy dạng module từ pfm-ai-service/
```

Image chỉ chứa `api/`, `core/`, `finai/`, `finai_analysis/`, `gateway/`, `analytics/` và `models/` (xem `.dockerignore`). Test và script không được đóng gói.

Dịch vụ OCR (`ai/ocr-service`) dùng chung AI Gateway: Dockerfile của OCR sao chép `gateway/__init__.py`, `gateway/ai_gateway.py`, `gateway/gateway_ops.py` qua build context `finora_ai`, và `app/gemini_vision.py` import `gateway.ai_gateway`.

## Bảng mapping (tổ chức lại ngày 19/12/2026)

Chỉ đổi vị trí; tên file và nội dung xử lý giữ nguyên. Mỗi `import X` cũ trở thành `from <package> import X`, nên tên được dùng trong code không đổi.

| Đường dẫn cũ | Đường dẫn mới |
|---|---|
| `main.py` | `api/main.py` |
| `operation_observation.py` | `api/operation_observation.py` |
| `database.py` | `core/database.py` |
| `action_agent.py` | `finai/agent/action_agent.py` |
| `action_dialog.py` | `finai/agent/action_dialog.py` |
| `agent.py` | `finai/agent/agent.py` |
| `finai_intent_policy.py` | `finai/agent/finai_intent_policy.py` |
| `finai_p0_trace.py` | `finai/agent/finai_p0_trace.py` |
| `finai_planning.py` | `finai/tools/finai_planning.py` |
| `finai_recipes.py` | `finai/tools/finai_recipes.py` |
| `tools.py` | `finai/tools/tools.py` |
| `finai_claims.py` | `finai/conversation/finai_claims.py` |
| `finai_conversation.py` | `finai/conversation/finai_conversation.py` |
| `finai_general_templates.py` | `finai/conversation/finai_general_templates.py` |
| `finai_intent_context.py` | `finai/conversation/finai_intent_context.py` |
| `finai_publication.py` | `finai/conversation/finai_publication.py` |
| `finai_typed_reply.py` | `finai/conversation/finai_typed_reply.py` |
| `daily_briefing.py` | `finai/advisor/daily_briefing.py` |
| `finai_advice.py` | `finai/advisor/finai_advice.py` |
| `finai_advisor.py` | `finai/advisor/finai_advisor.py` |
| `chat_guard.py` | `finai/security/chat_guard.py` |
| `finai_evidence.py` | `finai/security/finai_evidence.py` |
| `finai_read_safety.py` | `finai/security/finai_read_safety.py` |
| `voice_chat.py` | `finai/voice/voice_chat.py` |
| `voice_normalization.py` | `finai/voice/voice_normalization.py` |
| `voice_session_auth.py` | `finai/voice/voice_session_auth.py` |
| `voice_settings.py` | `finai/voice/voice_settings.py` |
| `voice_speechify.py` | `finai/voice/voice_speechify.py` |
| `voice_stt.py` | `finai/voice/voice_stt.py` |
| `voice_vad.py` | `finai/voice/voice_vad.py` |
| `voice_ws.py` | `finai/voice/voice_ws.py` |
| `ai_gateway.py` | `gateway/ai_gateway.py` |
| `gateway_admin.py` | `gateway/gateway_admin.py` |
| `gateway_ops.py` | `gateway/gateway_ops.py` |
| `gemini_models.py` | `gateway/gemini_models.py` |
| `voice_admission.py` | `gateway/voice_admission.py` |
| `analytics_runtime.py` | `analytics/analytics_runtime.py` |
| `anomaly_detector.py` | `analytics/anomaly_detector.py` |
| `anomaly_engine.py` | `analytics/anomaly_engine.py` |
| `behavior_engine.py` | `analytics/behavior_engine.py` |
| `behavior_profiler.py` | `analytics/behavior_profiler.py` |
| `forecast_engine.py` | `analytics/forecast_engine.py` |
| `forecaster.py` | `analytics/forecaster.py` |
| `recommender.py` | `analytics/recommender.py` |
| `benchmark_ai.py` | `scripts/benchmark_ai.py` |
| `benchmark_ai_gateway.py` | `scripts/benchmark_ai_gateway.py` |
| `inspect_user.py` | `scripts/inspect_user.py` |
| `live_read_tool_selection.py` | `scripts/live_read_tool_selection.py` |
| `seed_data.py` | `scripts/seed_data.py` |
| `seed_ecosystem.py` | `scripts/seed_ecosystem.py` |
| `seed_forecast_data.py` | `scripts/seed_forecast_data.py` |
| `seed_real_history.py` | `scripts/seed_real_history.py` |
| `view_db.py` | `scripts/view_db.py` |
| `guard_contrast_cases.py` | `tests/guard_contrast_cases.py` |
| `write_contrast_cases.py` | `tests/write_contrast_cases.py` |
| `test_*.py` (27 tệp) | `tests/test_*.py` (giữ nguyên tên) |

Thay đổi đi kèm:
- Entrypoint `main:app` → `api.main:app` (Dockerfile).
- Đường dẫn tính theo `__file__`: model Silero, file `.env` của `core/database.py` và `finai/agent/agent.py`, fixture test.
- Compose chính thức dùng `CMD` của image. Image mới chạy `api.main:app`. Cấu hình rollback dành cho image cấu trúc phẳng tiếp tục dùng `main:app`.
