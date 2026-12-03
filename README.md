# Finora

Finora là hệ thống quản lý tài chính cá nhân và tài chính nhóm trên Web và Mobile, tích hợp trợ lý FinAI và quét hóa đơn bằng OCR.

## Chức năng chính

- **Tài chính cá nhân** · Quản lý ví, giao dịch thu chi và chuyển tiền, danh mục, ngân sách, mục tiêu tiết kiệm, khoản vay và cho vay, giao dịch định kỳ và báo cáo tài chính.
- **Tài chính nhóm** · Quản lý thành viên và quỹ chung, chia chi phí, đối soát công nợ, nhắn tin trong nhóm và quản lý ví của trẻ em.
- **FinAI và OCR** · Hỏi đáp dựa trên dữ liệu tài chính, dự báo, phát hiện giao dịch bất thường và trích xuất thông tin từ hóa đơn. Người dùng xác nhận đề xuất của FinAI trước khi hệ thống thực hiện thao tác ghi dữ liệu.
- **Quản trị** · Quản lý người dùng, phản hồi, thông báo hệ thống, nhật ký kiểm toán và theo dõi trạng thái dịch vụ.

## Kiến trúc

Web và Mobile gửi yêu cầu đến Spring Boot qua Nginx. Nginx phục vụ giao diện Web và chuyển tiếp API dưới `/api/v1`. Backend xử lý xác thực, phân quyền và nghiệp vụ, lưu dữ liệu trên PostgreSQL, sử dụng Redis và gọi các dịch vụ AI qua mạng nội bộ Docker.

| Thư mục | Thành phần |
| --- | --- |
| [backend/](./backend/) | Java 21, Spring Boot, Spring Security và Flyway |
| [frontend-web/](./frontend-web/) | React, TypeScript, Vite và Tailwind CSS cho giao diện người dùng và quản trị |
| [frontend-app/](./frontend-app/) | React Native, Expo và TypeScript cho Android và iOS |
| [pfm-ai-service/](./pfm-ai-service/) | FastAPI, LangGraph và Gemini cho FinAI, dự báo và phát hiện bất thường |
| [ai/ocr-service/](./ai/ocr-service/) | FastAPI, PaddleOCR và mô hình phân loại hóa đơn |
| [nginx/](./nginx/) | Reverse proxy cho Web, API và WebSocket tại `/ws/realtime` khi bật realtime |
| [database/](./database/) | Tập lệnh và dữ liệu phục vụ demo |
| [docs/](./docs/) | Tài liệu kỹ thuật, hợp đồng API và hướng dẫn demo |

PostgreSQL 15, Redis 7, backend, frontend web và hai dịch vụ AI chạy trong Docker Compose. Nginx là dịch vụ duy nhất được ánh xạ cổng ra máy host.

## Chạy hệ thống trên máy local

Cần Git và Docker với Docker Compose hỗ trợ `build.additional_contexts` (Compose 2.17 trở lên). Các lệnh bên dưới chạy từ thư mục gốc của repository, trừ phần ghi rõ thư mục khác.

### 1. Cấu hình môi trường

Sao chép [`.env.example`](./.env.example) thành `.env` nếu chưa có.

```powershell
# PowerShell
Copy-Item .env.example .env
```

```bash
# Bash
cp .env.example .env
```

| Cấu hình | Giá trị cần chuẩn bị |
| --- | --- |
| `POSTGRES_PASSWORD`, `JWT_SECRET` | Thay giá trị mẫu. Có thể tạo JWT secret bằng `openssl rand -base64 64`. |
| `FINAI_SERVICE_SECRET`, `FINAI_INTERNAL_SECRET` | Tạo hai chuỗi ngẫu nhiên riêng để xác thực giữa backend và FinAI. |
| `SUPER_ADMIN_USER`, `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_PASSWORD` | Đặt thông tin tài khoản quản trị khởi tạo. |
| `GEMINI_API_KEY` hoặc `GEMINI_KEY_POOL` | Cấu hình thông tin xác thực để sử dụng các luồng gọi Gemini. |
| `SMTP_*`, `GOOGLE_*` | Cấu hình SMTP cho các luồng gửi email và Google OAuth nếu dùng đăng nhập Google. |
| `WEB_PORT` | Cổng truy cập từ máy host, mặc định theo tệp mẫu là `1116`. |

Giữ `POSTGRES_SERVER=postgres`, `REDIS_HOST=redis` và `VITE_API_URL=/api/v1` khi chạy theo cấu hình Compose mặc định. Giữ thông tin xác thực trong tệp môi trường cục bộ.

### 2. Khởi động và kiểm tra

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

Flyway áp dụng migration khi backend khởi động. Nếu truy cập ngay sau khi khởi động và nhận HTTP 502, kiểm tra log backend và thử lại sau khi ứng dụng sẵn sàng.

| Địa chỉ | Mục đích |
| --- | --- |
| [http://localhost:1116/](http://localhost:1116/) | Giao diện Web |
| [http://localhost:1116/api/v1/health](http://localhost:1116/api/v1/health) | Kiểm tra API Spring Boot qua Nginx |
| [http://localhost:1116/actuator/health](http://localhost:1116/actuator/health) | Trạng thái sức khỏe của backend và các thành phần được Actuator theo dõi |
| [http://localhost:1116/v3/api-docs](http://localhost:1116/v3/api-docs) | Đặc tả OpenAPI dạng JSON |

Nếu đổi `WEB_PORT` trong `.env`, chạy lại `docker compose up -d` và dùng cổng mới trong URL.

## Chạy ứng dụng Mobile

Dùng Node.js 24 (từ 24.3) và phiên bản Expo Go tương thích với SDK khai báo trong [`frontend-app/package.json`](./frontend-app/package.json). Khởi động stack Docker trước, rồi tạo tệp `frontend-app/.env` với URL phù hợp.

```dotenv
EXPO_PUBLIC_API_URL=http://192.168.1.10:1116/api/v1
```

- **Điện thoại thật** · Thay `192.168.1.10` bằng IP LAN của máy chạy Docker và kết nối hai thiết bị vào cùng mạng.
- **Android Emulator** · Dùng `http://10.0.2.2:1116/api/v1`.
- **iOS Simulator** · Dùng `http://localhost:1116/api/v1` nếu simulator và Docker chạy trên cùng máy.

```bash
cd frontend-app
npm ci
npm start
```

Quét mã QR từ Expo CLI trên điện thoại hoặc mở máy ảo bằng `npm run android` hay `npm run ios`. Nếu Mobile không gọi được API, thử mở URL health trên chính thiết bị và kiểm tra IP, cổng và tường lửa của máy host. Cấu hình `EXPO_PUBLIC_API_URL` trỏ đến Spring Boot qua Nginx, bao gồm cả yêu cầu FinAI và OCR.

## Phát triển và dữ liệu demo

- **Web với Vite** · Chạy `npm ci --legacy-peer-deps` rồi `npm run dev` trong `frontend-web/`. Vite chuyển tiếp API đến `http://localhost:1116` theo mặc định. Nếu đổi cổng Nginx, đặt `VITE_BACKEND_URL` trong `frontend-web/.env.local`.
- **Web trong Docker** · Compose phục vụ bản build tĩnh. Sau khi sửa mã Web hoặc biến `VITE_*` dùng lúc build, chạy `docker compose up -d --build frontend-web`.
- **Migration** · Các tệp SQL nằm trong [`backend/src/main/resources/db/migration/`](./backend/src/main/resources/db/migration/). Flyway lưu lịch sử tại `core.flyway_schema_history`. Có thể mở `psql` bằng `docker compose exec postgres psql -U postgres -d finance_db` và thay tên người dùng, cơ sở dữ liệu nếu đã đổi cấu hình.
- **Dữ liệu demo** · Sau khi backend chạy xong migration, chạy `docker compose --profile demo run --rm demo-seeder` trên môi trường demo. Xem tài khoản và quy trình kiểm tra trong [hướng dẫn seed](./docs/demo-data/SEED_INSTRUCTIONS.md).

Để dừng hệ thống và giữ các volume dữ liệu, chạy `docker compose down`. Tùy chọn `-v` xóa các volume của stack, bao gồm cơ sở dữ liệu, Redis và tệp tải lên.

## Triển khai production

Dùng [`docker-compose.prod.yml`](./docker-compose.prod.yml). Tạo `.env.production` từ `.env.example`, thay thông tin xác thực mẫu, cấu hình `REDIS_PASSWORD` và đặt `WEB_PORT` theo môi trường triển khai. Compose production mặc định dùng cookie bảo mật và chỉ công bố cổng HTTP của Nginx. Cấu hình HTTPS ở reverse proxy phía trước Nginx hoặc bổ sung cấu hình TLS cho Nginx trước khi mở dịch vụ cho người dùng.

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml config --quiet
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.production -f docker-compose.prod.yml ps
```

Nếu cần SMTP hoặc đăng nhập Google, khai báo các biến tương ứng cho container `backend` trong cấu hình triển khai. Tệp Compose production hiện chưa truyền các biến này vào backend.

## Tài liệu tham khảo

- [Kiến trúc, nghiệp vụ và cơ sở dữ liệu](./backend/docs/README.md)
- [Danh mục API backend](./backend/docs/api/README.md)
- [Hợp đồng API của FinAI](./docs/FINAI_AGENT_API_CONTRACT.md)
- [Dịch vụ OCR](./ai/ocr-service/README.md)
- [Kịch bản trình diễn](./docs/demo-data/DEMO_SCRIPT.md)
