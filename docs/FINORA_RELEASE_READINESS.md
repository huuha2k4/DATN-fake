# Finora — Phương án xuất bản release

Ngày 19/12/2026. Bản release được chuẩn bị để PO duyệt commit/push. Kho Git phát triển và runtime 1116 vẫn phục vụ đồ án.

## Bản chốt bảo vệ đồ án (19/12, 14:50)

Bản này thay thế "Release cuối sau khi sắp xếp FinAI" ở mục dưới.

- [ZIP release](../backups/finora-release-defense-19dec/finora-source-release.zip) có **1.477 file**, SHA-256 `b4d25af733ca1c99343e83b41878a3858ee4f9a9ef3610320db1f83089887690`. Kèm theo: [danh sách file](../backups/finora-release-defense-19dec/RELEASE_FILES.txt), [manifest](../backups/finora-release-defense-19dec/RELEASE_MANIFEST.json) và [chênh lệch với bản trước](../backups/finora-release-defense-19dec/RELEASE_DELTA.tsv).
- **So với bản trước:** sửa 22 file và thêm 6 file.
  - Daily Briefing: backend, web và mobile.
  - Knowledge fix của FinAI.
  - Giao diện Voice mới: `MiniVoiceDock` và 4 ảnh trạng thái.
  - `docker-compose.yml` thêm `container_name`.
- **Giữ nguyên quy tắc lọc của bản trước:** `README.md`, `.gitignore` và `backend/mvnw.cmd` dùng bản đã duyệt cho release; tài liệu nội bộ và `.env` nằm ngoài ZIP.
- **Quét secret:** không có mẫu credential. Các giá trị trùng với `.env` đều là cấu hình công khai, gồm tên model, đường dẫn, OAuth client ID và email liên hệ.
- **Build và smoke:** 4 image build từ checkout sạch trong project cô lập ([log build](../backups/finora-release-defense-19dec/BUILD.log)). Kết quả:
  - 7/7 service healthy;
  - Web và Actuator trả 200, Daily Briefing trả 401 khi chưa đăng nhập;
  - Flyway có 89 mục, đến V88, tất cả thành công;
  - FinAI chạy `api.main:app`;
  - OCR import được `gateway`, và ba file gateway giống hệt trong FinAI và OCR.

  Chi tiết trong [SMOKE_CHECKS.log](../backups/finora-release-defense-19dec/SMOKE_CHECKS.log). Do compose có `container_name`, project kiểm tra dùng [override chỉ dành cho kiểm tra](../backups/finora-release-defense-19dec/verify.override.yml) để bỏ tên cố định. Override này không nằm trong release.
- **1116 chạy đúng bản này:** project `finance_app` chỉ dùng `docker-compose.yml`, không có override. Nội dung image release khớp với container trên 1116:
  - FinAI: 68 file `.py`;
  - OCR: 21 file `.py`;
  - backend: 1.460 entry của `app.jar`;
  - web: 153 file, khi build với cùng biến `VITE_*`.

  Image ID, entrypoint và tag rollback ở [VERIFIED_IMAGES_1116.json](../backups/finora-release-defense-19dec/VERIFIED_IMAGES_1116.json).
- **Rollback đã kiểm tra trên project cô lập** ([log](../backups/finora-release-defense-19dec/ROLLBACK_VERIFY.log)): lùi về bộ Daily Briefing lúc 12:09 rồi tiến lại bộ hiện tại. Cả hai chiều đều 7/7 healthy, HTTP đúng và Flyway không đổi. Bộ image 1116 hiện tại đã được gắn tag cố định `finora-1116-defense/*:20261219`.

```bash
# Quay lại bộ Daily Briefing (chưa có Voice UI mới và bản sửa "50 30 20")
WEB_BIND_ADDRESS=0.0.0.0 WEB_PORT=1116 docker compose -p finance_app \
  -f docker-compose.yml -f backups/finora-release-defense-19dec/ROLLBACK_1116.compose.json \
  up -d --no-deps --no-build --pull never --wait backend pfm-ai-service frontend-web ocr-service

# Trở lại bản chốt
WEB_BIND_ADDRESS=0.0.0.0 WEB_PORT=1116 docker compose -p finance_app \
  -f docker-compose.yml -f backups/finora-release-defense-19dec/ACTIVE_1116.compose.json \
  up -d --no-deps --no-build --pull never --wait backend pfm-ai-service frontend-web ocr-service
```

Không chạy `docker compose up -d --build` trên 1116 khi chỉ muốn khởi động lại. Lệnh đó sẽ build lại từ working tree. Sau mọi thao tác compose, cần đối chiếu image ID của từng container với `VERIFIED_IMAGES_1116.json`, không chỉ xem trạng thái healthy. Chưa commit, push hay deploy VPS.

## Release cuối sau khi sắp xếp FinAI

- [ZIP release cuối](../backups/finora-release-final-19dec/finora-source-release.zip) có **1.471 file**. [Danh sách file](../backups/finora-release-final-19dec/RELEASE_FILES.txt), [manifest SHA-256](../backups/finora-release-final-19dec/RELEASE_MANIFEST.json), [checksum ZIP](../backups/finora-release-final-19dec/finora-source-release.zip.sha256) và [chênh lệch với release trước](../backups/finora-release-final-19dec/RELEASE_DELTA.tsv).
- Snapshot lấy danh sách đã duyệt của bản trước và cập nhật các package FinAI, entrypoint, dependency và phần OCR import gateway. Loại SQLite, venv, cache, secret, dữ liệu cá nhân, seed vận hành và harness live. Quét theo giá trị với 18 chuỗi cấu hình cục bộ và kiểm các mẫu credential trong file mới hoặc sửa. Không phát hiện chuỗi tương ứng trong release cuối. Việc xoay OAuth secret phát hiện trong lịch sử vẫn chờ xử lý trước khi công bố.
- Compose chính thức dùng CMD của image FinAI mới với `api.main:app`. OCR dùng named build context `finora_ai` để chép `gateway/__init__.py`, `gateway/ai_gateway.py` và `gateway/gateway_ops.py`. Các cấu hình rollback cũ tiếp tục dùng CMD phù hợp với image cũ. Bốn image build từ Git checkout sạch với toàn bộ build context và bind mount nằm trong checkout. [Log build](../backups/finora-release-final-19dec/BUILD.log)
- Project cô lập đạt **7/7 service healthy**. Web và Actuator trả HTTP 200. Flyway có 89 mục lịch sử, đạt V88 và mọi mục thành công. Kiểm tra SHA-256 xác nhận ba file gateway dùng chung giống nhau trong image FinAI và OCR. OCR import được gateway, FinAI chạy `api.main:app`. [Log smoke](../backups/finora-release-final-19dec/SMOKE.log), [image đã xác minh](../backups/finora-release-final-19dec/VERIFIED_IMAGES.json)
- Đã đồng bộ FinAI `33f13f758ac1` và OCR `145113c151f2` lên 1116. Cả 7 service healthy. Backend, Web, Nginx, PostgreSQL và Redis tiếp tục chạy với cùng container. Kiểm tra trước và sau xác nhận schema, lịch sử Flyway, số liệu tổng hợp nghiệp vụ và bộ nhớ OCR khớp. Dump PostgreSQL, tar upload và bản sao SQLite OCR được xác minh trước khi chuyển. [Handover 1116 và SHA-256 backup](../backups/finora-release-final-19dec/1116_HANDOVER.json)
- Smoke 1116 trả HTTP 200 cho trang chính và Actuator, 401 ở Daily Briefing khi chưa đăng nhập, và 404 ở đường dẫn nội bộ qua ingress. Đợt này không gọi Gemini và không chạy toàn bộ regression.

Bộ local mới chỉ thay hai image FinAI và OCR. Các lệnh ghim image sau đây dùng cho localhost:1116 từ thư mục gốc. VPS tiếp tục dùng Compose chuẩn với `docker compose up -d --build`.

```bash
# Khởi động bộ image mới trên 1116
WEB_BIND_ADDRESS=0.0.0.0 WEB_PORT=1116 docker compose -p finance_app \
  -f docker-compose.yml -f backups/1116-finai-structure-20261219-114040/active.compose.json \
  up -d --no-deps --no-build --pull never --wait pfm-ai-service ocr-service

# Quay lại bộ image trước khi sắp xếp package
WEB_BIND_ADDRESS=0.0.0.0 WEB_PORT=1116 docker compose -p finance_app \
  -f docker-compose.yml -f backups/1116-standard-compose-20261219-104950/active.compose.json \
  up -d --no-deps --no-build --pull never --wait pfm-ai-service ocr-service
```

## Hồ sơ lần chuẩn bị trước

## Bản bàn giao để duyệt

- [ZIP source release](../backups/finora-release-prep-19dec/finora-source-release.zip) chứa 1.458 file. [SHA-256 của ZIP](../backups/finora-release-prep-19dec/finora-source-release.zip.sha256) và [manifest SHA-256 từng file](../backups/finora-release-prep-19dec/RELEASE_MANIFEST.json) dùng để xác minh nguyên vẹn bản đã build.
- [Danh sách file sẽ commit](../backups/finora-release-prep-19dec/RELEASE_FILES.txt), [danh sách loại khỏi release](../backups/finora-release-prep-19dec/RELEASE_EXCLUDED.tsv) và [bảng đối chiếu trạng thái Git](../backups/finora-release-prep-19dec/WORKTREE_REVIEW.tsv). Các file bàn giao này nằm ngoài ZIP.
- Lúc bắt đầu có 10 thay đổi staged, đều là xóa cache Python, 102 file thay đổi unstaged và 208 file untracked. Các bản sửa runtime, 88 migration gồm V87/V88, các lockfile, cấu hình Compose/Nginx, Python constraints, model Silero kèm license/checksum, prompt STT và các model OCR dùng khi chạy đã có trong ZIP. Các file untracked cần cho build đã được đưa vào Git index riêng của bản release.
- Venv đã track, node_modules, cache, hai SQLite, file upload đã track, tập ảnh và dữ liệu đánh giá OCR, backup, demo, cấu hình địa phương và hồ sơ nghiệm thu nằm ngoài ZIP. Bản README đi kèm giữ các lệnh triển khai chính thức và bỏ liên kết tới tài liệu chỉ có ở máy local.

## SQLite và credential

| File | Nội dung đã xác minh | Phạm vi lịch sử |
| --- | --- | --- |
| `ai/ocr-service/classify_data/user_memory.db` | Một quy tắc cá nhân hóa có `user_id` và khóa tra cứu đã ghi. Có khả năng liên kết với người dùng. | Một blob duy nhất ở các ref đã kiểm tra, có tại `36c5fe99ebb8`. Working tree, index và HEAD cùng nội dung. |
| `pfm-ai-service/pfm.db` | Có số dư tài khoản, ngân sách, mục tiêu, số tiền và ghi chú giao dịch liên kết qua `user_id`. Bản hiện tại có 237 giao dịch. | Hai blob đã xác minh. Bản `081f96e34821` có 233 giao dịch, bản `dd75715d001f` có 237. Working tree, index và HEAD cùng nội dung bản sau. |

Gitleaks báo 14 kết quả heuristic trong lịch sử các ref và 16 trong checkout release. Các điểm trong checkout nằm ở biến mẫu để trống, ví dụ token bị cắt ngắn và fixture Java. Cảnh báo frontend trong lịch sử nằm ở danh sách nhãn múi giờ. Rà trực tiếp theo giá trị đã đối chiếu 18 chuỗi cấu hình cục bộ với 6.853 blob từ ref và reflog. **Phát hiện giá trị đang cấu hình cho `GOOGLE_CLIENT_SECRET` có trong lịch sử của `backend/src/main/resources/application.yml`**, thấy tại `6f4f3a897fd3` dòng 145. Checkout release không chứa giá trị trùng. Kết quả không xác định phạm vi ai từng truy cập blob đó.

PO cần xoay `GOOGLE_CLIENT_SECRET`, thu hồi giá trị cũ và đặt khóa mới qua cấu hình riêng trước khi công bố. Không đưa bản sao lịch sử cũ lên remote mới. [Hướng dẫn quản lý secret OAuth của Google](https://developers.google.com/workspace/guides/manage-credentials), [hướng dẫn xử lý dữ liệu nhạy cảm trong repository GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## Kiểm chứng build và đóng gói

Bản test được xuất từ Git index mới ở thư mục cô lập. Kiểm tra Compose xác nhận tất cả build context và bind mount đều trỏ vào checkout này. Backend, Web, FinAI và OCR build thành công từ source. Mobile cài dependency theo lockfile và đạt `tsc --noEmit` khi chạy theo đúng bố cục monorepo. Trong lượt khởi động nguội đầu, Backend hoàn tất sau khoảng 127 giây, vượt cửa sổ healthcheck cũ. Dockerfile release dùng địa chỉ IPv4 loopback và thời gian khởi động 180 giây. Lượt chạy lại trên volume test mới có 7/7 service healthy, HTTP 200 ở trang Web và Actuator. Flyway ghi nhận 89 mục lịch sử đến V88, toàn bộ thành công. Chỉ cấu hình healthcheck được sửa ở repository gốc trong đợt chuẩn bị này. [Log build](../backups/finora-release-prep-19dec/BUILD.log), [log smoke cuối](../backups/finora-release-prep-19dec/SMOKE_FINAL.log), [log TypeScript Mobile](../backups/finora-release-prep-19dec/MOBILE_FINAL.log).

**Trạng thái kỹ thuật đạt.** Việc xuất bản còn chờ PO xác nhận phương án Git và xử lý OAuth secret lịch sử. Đợt này chỉ kiểm build, khởi động và TypeScript. Không chạy toàn bộ regression hoặc gọi nhà cung cấp AI.

## Phương án xuất bản sau khi PO duyệt

Tạo repository GitHub mới, rỗng, và commit snapshot từ ZIP đã kiểm. Kho phát triển hiện tại được giữ riêng với branch, lịch sử, dữ liệu và hồ sơ nghiệm thu. Không dùng remote công bố cho kho phát triển.

```bash
sha256sum -c finora-source-release.zip.sha256
unzip finora-source-release.zip -d release-work
cd release-work/finora
git init -b main
git add -- .
git diff --cached --name-only
```

Đối chiếu danh sách staged với `RELEASE_FILES.txt` trước khi PO cho phép commit. Các lệnh tiếp theo dành cho người xuất bản đã được duyệt.

```bash
git commit -m "Publish Finora deployment source"
git remote add origin <URL_REPOSITORY_MOI>
git push -u origin main
```

## Triển khai VPS

```bash
git clone <URL_REPOSITORY_MOI> finora
cd finora
install -m 600 .env.example .env
# Điền cấu hình VPS và credential mới theo README.
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS http://127.0.0.1:1116/actuator/health
docker compose logs --tail=100 backend nginx
```

Trên VPS đã có dữ liệu, giữ đúng tên project và volume. Sao lưu, đối chiếu lịch sử Flyway và thực hiện các bước update/rollback trong [README](../README.md#cập-nhật-và-quay-lui). Các override của localhost:1116 không nằm trong quy trình VPS.
