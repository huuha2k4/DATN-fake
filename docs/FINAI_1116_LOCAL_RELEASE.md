# FinAI trên cổng 1116

**CONDITIONAL PASS cho môi trường phát triển local.** Python, Spring Boot và Web đã đồng bộ. Mở [http://localhost:1116](http://localhost:1116) bằng tài khoản Finora hiện có.

- **Financial Advisor.** Mở **AI Thông minh → Tư vấn tiết kiệm**. Kiểm tra câu hỏi trong ô soạn rồi gửi. Có thể hỏi tiếp “Tôi muốn mua laptop giá 20 triệu trong 5 tháng tới, hãy giúp tôi lập kế hoạch.”
- **Daily Briefing.** Mở **Tổng quan → Bản tin tài chính**, chọn **Bật bản tin hằng ngày**, rồi chọn **Tạo bản tin thử ngay**. Nếu hôm nay đã có bản tin, mở lại bản tin đã lưu. **Mở FinAI** chuyển sang Chat với câu hỏi có thể chỉnh sửa.
- **Voice.** Dùng origin `http://localhost:1116`, hiện nằm trong cấu hình Voice. Kiểm thử qua WebSocket đạt `session.ready` ở chế độ `conversation`. Đợt smoke không ghi âm, phát thử audio hay xác nhận giao dịch.

### Kiểm tra sau đồng bộ

| Hạng mục | Kết quả |
| --- | --- |
| PostgreSQL | Bản sao lưu khôi phục thành công trên clone. Flyway áp dụng V87 và V88 trên clone trước khi áp dụng trên 1116. Số bản ghi được đối chiếu giữ nguyên, gồm 35 tài khoản người dùng và 2.026 giao dịch. |
| Artifact | Hash Python thực chạy khớp workspace. Hash JAR và Web thực chạy khớp artifact phát hành. Trang chủ và actuator health trả 200. Registry Python có 12 READ và 14 WRITE. |
| Đăng nhập | Tài khoản quản trị đã cấu hình đăng nhập 200 và phiên smoke đã được đăng xuất. Thông tin đăng nhập demo cũ không dùng được trên 1116. |
| Gemini | FinAI dùng Gateway thật và `gemini-flash-lite-latest`. Ca Chat kiến thức gặp HTTP 503 ở attempt đầu. Gateway hiện hành thực hiện attempt thứ hai qua Gemini thật, nhận HTTP 200. Ca Advisor đọc `get_financial_overview`, nhận Gemini HTTP 200 ở một attempt sau 2,78 giây và không tạo proposal. Không chuyển sang stub. |
| Daily Briefing | Preferences trả 200 với `developmentTrigger=true`. Endpoint hôm nay trả 204 cho tài khoản chưa có bản tin. Không tạo bản tin thay tài khoản người dùng trong đợt smoke. |

Profile `demo` cùng cờ phát triển chỉ được đặt trong Compose override local của 1116 để bật nút tạo ngay. API vẫn yêu cầu đăng nhập. Cấu hình key và provider, bộ giới hạn Voice và cơ chế Confirm/Cancel giữ nguyên. Không reset, seed lại hoặc chuyển artifact ra VPS.

### Artifact và rollback

- [Bản sao lưu PostgreSQL trước V88](../test-results/finai-1116-briefing-release/finance_db-before-v88.dump), SHA-256 `405E11A3E12DD7F4A1A9A75EE45A110B72CAC3EE8B0590C5C9B44DCEE9BEE758`.
- Artifact cũ gồm image Python `finora-finai-local:1116-before-briefing-v88`, [JAR cũ](../test-results/finai-1116-briefing-release/rollback-finora.jar) và bundle Web trong `test-results/finai-1116-briefing-release/rollback-web`.
- Đã xác minh JAR cũ khởi động và actuator health đạt trên clone V88 với Flyway tắt. Clone, network và volume diễn tập đã dọn. Chưa rollback stack 1116.
- Từ workspace, chạy rollback qua đúng Compose project `finance_app`. Chỉ thay ba dịch vụ và reload Nginx sau khi Spring lên. Giữ schema V88 để giữ dữ liệu bản tin. Bản sao lưu dành cho sự cố dữ liệu cần phục hồi riêng.

```powershell
docker compose -p finance_app -f docker-compose.yml -f test-results/finai-goal-repair/compose.local.yml -f test-results/finai-1116-briefing-release/rollback.local.yml up -d --no-deps --no-build --pull never pfm-ai-service backend frontend-web
docker exec backend curl -fsS http://127.0.0.1:8080/actuator/health
docker exec nginx nginx -t
docker exec nginx nginx -s reload
```
