# Triển khai môi trường Finora Demo

Phase 3 nghiệm thu trên máy phát triển ngày 11/12/2026 (UTC+7). Các bước VPS dưới đây dành cho người vận hành sau khi phê duyệt. Kiểm tra trước cấu hình trên VPS và dùng hostname riêng cho demo.

## Kiến trúc

| Thành phần | Môi trường demo |
| --- | --- |
| Compose | Dùng tên project `finora-demo-blue` hoặc `finora-demo-green`. Mỗi project có network và volume riêng theo mặc định của Compose. |
| PostgreSQL | Dùng `demo-db:5432/finora_demo` trong Compose. Dùng role và mật khẩu demo riêng. `init-demo.sql` đặt marker `finora.demo_database=isolated-v1` trên DB đích. |
| Redis | Dùng `demo-redis:6379` trên network demo. FinAI và OCR dùng cùng `AI_GATEWAY_REDIS_NAMESPACE=finora:demo:gemini:v1` để phối hợp giới hạn demo. Dùng khóa Gemini và quota riêng khi có thể. |
| Backend và OCR | Mount volume riêng vào `/app/uploads` (ảnh OCR, ảnh đính kèm), một cache Paddle riêng và vùng trạng thái OCR riêng nếu cấu hình có ghi nhận phân loại theo người dùng. Các backend demo/backend hiện tại có JWT, secret FinAI và chữ ký URL riêng. |
| Web và Admin | Cùng bản build frontend phục vụ qua HTTPS trên hostname demo. Dùng API cùng origin và quy tắc proxy upload từ repo. Proxy biên hiện tại chỉ cần thêm vhost riêng. |
| Mobile | Trỏ bản thử nghiệm vào hostname HTTPS demo và đường dẫn `/api/v1`. |

`docker-compose.prod.yml` dùng tên container cố định và cổng tại proxy. Dùng `docker-compose.demo.yml` làm cấu hình gốc. Chuẩn bị một file bổ sung cùng thư mục sau phê duyệt, lấy các block build, healthcheck và cấu hình runtime cần thiết từ Compose production cho `backend`, `frontend-web`, `pfm-ai-service`, `ocr-service` và `nginx`. Sửa mọi hostname và `depends_on` của DB/Redis thành `demo-db` / `demo-redis`. Bỏ các thuộc tính `container_name` khi chép các block và dùng network mặc định của project. Chỉ publish proxy demo, ví dụ `127.0.0.1:15680:80`, và backend ở `127.0.0.1:15637:8080` cho OCR staging trên máy quản trị. Chọn bộ cổng khác cho green. DB/Redis hiện bind loopback theo file demo. Các worker FinAI/OCR dùng DNS nội bộ. Xác nhận vhost có hỗ trợ các route Admin, WebSocket nếu bật chat realtime, proxy ảnh OCR và cả cookie HTTPS. Bật `WEB_AUTH_COOKIE_SECURE=true` trên profile phục vụ HTTPS.

Tách file env theo release và giới hạn quyền đọc. Các biến tối thiểu gồm `FINORA_DEMO_DB_PASSWORD`, `FINORA_DEMO_PASSWORD`, `FINORA_DEMO_DB_PORT`, `FINORA_DEMO_REDIS_PORT`, `DEMO_DATE`, `JWT_SECRET`, `FINAI_SERVICE_SECRET`, `FINAI_INTERNAL_SECRET`, `AUDIT_HMAC_SECRET`, `ATTACHMENT_URL_SIGNING_SECRET` và khóa Gemini nếu chạy FinAI. Đặt timezone cho app và container là `Asia/Ho_Chi_Minh`. Kiểm tra chính sách truy cập hostname demo, cổng đang nghe, volume và network trước khi khởi động.

## Tài nguyên

Trong lần chạy cục bộ, PostgreSQL demo dùng khoảng 110 MiB RAM, Redis 6 MiB, FinAI 199 MiB và OCR đã làm nóng khoảng 1,18 GiB. Backend production trên máy kiểm thử dùng khoảng 862 MiB tại thời điểm lấy mẫu. Đây là số đo tức thời. Dự trù ban đầu cho demo là 2 vCPU, 4 GiB RAM và 15–25 GiB ổ đĩa cho Docker images, model, logs và các bản sao lưu. Nếu chạy cùng Finora hiện tại hoặc có người dùng đồng thời, dự trù 4 vCPU và 8 GiB RAM cho máy rồi đo RAM/CPU khi OCR, FinAI và xuất báo cáo chạy đồng thời. Dùng lại image layers, proxy biên và model chỉ đọc nếu đã tách trạng thái ghi của OCR. Giới hạn OCR một lượt đồng thời khi diễn tập.

## Triển khai và reset

Ví dụ Bash khi đã có file `docker-compose.demo.runtime.yml` và env riêng. File runtime mô tả ở trên là hạng mục cần cấu hình và xác minh trên VPS sau phê duyệt.

```bash
compose_demo() {
  docker compose --env-file .env.demo-blue -p finora-demo-blue \
    -f docker-compose.demo.yml -f docker-compose.demo.runtime.yml "$@"
}
compose_demo config --quiet
compose_demo up -d demo-db demo-redis
compose_demo up -d --wait --build backend pfm-ai-service ocr-service frontend-web nginx
compose_demo run --rm demo-seeder seed
compose_demo run --rm demo-seeder verify
```

Chọn `DEMO_DATE` theo ngày chạy và lịch bảo vệ. Ngày tham chiếu trong tương lai sẽ bị seeder từ chối. Dùng Python có `psycopg2 (hoặc psycopg2-binary)` cho bước OCR, nạp các biến demo cần thiết từ file env vào shell, và chỉ chạy khi backend/OCR đã sẵn sàng.

```bash
python database/demo-seed/stage_ocr.py --backend-port 15637 --pending-only
compose_demo run --rm demo-seeder verify
```

Bước OCR chạy Paddle trên các ảnh Việt ngữ trong repo và kiểm tra ảnh tải lại qua API. Chạy lại staging nhận diện ảnh đã có. `--pending-only` dựng 7 hóa đơn chờ xác nhận để giữ mốc nghiệm thu 5.856 giao dịch và chạy đủ 23 phép đối soát. Hóa đơn đã xác nhận có thể trình diễn trực tiếp rồi reset lại bộ demo.

Sau diễn tập, tạo project green với env/cổng khác và volume rỗng, seed lại, chạy OCR và verify, đăng nhập Web/Admin và kiểm tra ảnh. Chuyển upstream demo ở proxy biên sau khi green đạt. Giữ project blue ở trạng thái có thể khôi phục đến khi duyệt.

## Backup và rollback

Đưa hostname demo vào chế độ bảo trì và dừng các nguồn ghi (backend, worker OCR/FinAI nếu cấu hình có ghi). Giữ DB chạy để xuất snapshot. Đặt thư mục sao lưu dưới quyền của người vận hành.

```bash
umask 077
backup_dir="./backup-finora-demo-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$backup_dir"
compose_demo exec -T demo-db pg_dump -U postgres -d finora_demo   --format=custom --no-owner --no-privileges > "$backup_dir/finora_demo.dump"
compose_demo run --rm -T --no-deps --entrypoint tar backend   -C /app/uploads -czf - . > "$backup_dir/uploads.tar.gz"
sha256sum "$backup_dir/finora_demo.dump" "$backup_dir/uploads.tar.gz" > "$backup_dir/SHA256SUMS"
```

Xác minh dung lượng tệp và quyền đọc. Nếu có volume trạng thái OCR ghi riêng, sao lưu cùng thời điểm. File runtime cần cung cấp `tar` sẵn hoặc dùng container backup nhỏ gắn cùng volume. Diễn tập rollback bằng cách khởi tạo DB và volume media rỗng trong project khác. Kiểm tra marker DB từ init script, rồi nạp dữ liệu bằng `pg_restore --exit-on-error --no-owner --no-privileges` vào `finora_demo` trong project khôi phục. Dùng DB rỗng chưa chạy migration backend nếu khôi phục dump cả schema. Giải nén media vào volume riêng của project đó, khởi động backend, chạy verify và thử tải một ảnh OCR với chủ tài khoản. Nếu release mới sai, chuyển vhost về project cũ hoặc project đã restore và kiểm tra lại tài khoản, ảnh, số dư và báo cáo. Chỉ dọn release cũ khi đã phê duyệt.

Ví dụ lệnh restore khi `compose_restore` trỏ tới project khôi phục với cổng, network và volume riêng.

~~~bash
sha256sum -c "$backup_dir/SHA256SUMS"
compose_restore up -d --wait demo-db demo-redis
compose_restore exec -T demo-db psql -U postgres -d finora_demo \
  -Atc "SHOW finora.demo_database"
compose_restore exec -T demo-db pg_restore -U postgres -d finora_demo \
  --exit-on-error --no-owner --no-privileges < "$backup_dir/finora_demo.dump"
compose_restore run --rm -T --no-deps --entrypoint tar backend \
  -C /app/uploads -xzf - < "$backup_dir/uploads.tar.gz"
compose_restore up -d --wait backend pfm-ai-service ocr-service frontend-web nginx
compose_restore run --rm demo-seeder verify
~~~

Đã thử khôi phục dump cục bộ vào DB test khác. Kết quả là 22 người dùng, 5.856 giao dịch, 7 hóa đơn và 23 phép đối soát đều đạt. Bảy ảnh gốc bên trong archive có SHA-256 khớp fixture OCR.

## Tài khoản và checklist bảo vệ

Bảng 22 tên đăng nhập, vai trò, số ví, thu chi, nghiệp vụ và 7 nhóm nằm trong [Danh mục dữ liệu Phase 3](docs/demo-data/DEMO_INVENTORY.md). Dùng giá trị `FINORA_DEMO_PASSWORD` của môi trường demo. Kịch bản 10, 15 và 20 phút dùng các tài khoản đại diện trong [Kịch bản demo](docs/demo-data/DEMO_SCRIPT.md).

### Tên đăng nhập

Mật khẩu chung do người vận hành đặt trong `FINORA_DEMO_PASSWORD`.

| Vai trò | Tên đăng nhập |
| --- | --- |
| Quản trị | `admin_demo` |
| Trẻ em | `bin_kid`, `bong_kid` |
| Người dùng mới | `an_new` |
| Người dùng có lịch sử tài chính | `bao_dev`, `duy_tech`, `ha_teacher`, `hanh_office`, `huy_student`, `khang_sales`, `linh_mkt`, `mai_mother`, `minh_father`, `nam_merchant`, `ngoc_teacher`, `phuc_shipper`, `son_shop`, `thao_design`, `trang_freelance`, `tuan_office`, `vy_student`, `yen_student` |

- Seed sát ngày bảo vệ. Kiểm tra 23 phép đối soát và 7 ảnh OCR có thể mở bằng tài khoản Bảo, sau đó kiểm tra màn hình OCR quản trị.
- Đăng nhập Admin và tài khoản thường. Mở Dashboard, báo cáo, lịch định kỳ, nhóm, ảnh đính kèm, ví trẻ em và kiểm tra tải Excel/PDF.
- Hỏi FinAI một câu truy vấn tháng, thử một đề xuất chuyển ví, kiểm tra số dư sau xác nhận rồi reset nếu cần giữ nguyên mốc nghiệm thu.
- Chạy checklist Mobile trên thiết bị với URL demo, gồm đăng nhập lại sau khi đóng ứng dụng, phiên hết hạn, push/thông báo, phân trang, chat, ví trẻ em và chụp ảnh OCR.
- Kiểm tra truy cập bằng HTTPS từ mạng phòng bảo vệ, backup mới nhất, vận hành rollback và quota Gemini. Giữ sẵn ảnh chụp hoặc dữ liệu đã tải nếu mạng gián đoạn.

Các giới hạn nghiệm thu, lỗi ESLint còn lại và chức năng cần xác nhận trên thiết bị được liệt kê trong [Coverage](docs/demo-data/COVERAGE.md).

## Cổng nghiệm thu tài chính trước khi chuyển sang demo

- Trên project sạch sau seed và OCR, chạy 23 phép đối soát snapshot. Trên project diễn tập đã ghi giao dịch, chạy [đối soát runtime](database/demo-seed/verify_runtime.sql) và kiểm tra từng dòng trả về bằng 0.
- Thử FinAI hỏi chi tháng và chi theo một danh mục. Đối chiếu với báo cáo cùng ngày, cùng ví và cùng người dùng. Với WRITE, đối chiếu hai ví và xác nhận lặp lại để kiểm tra idempotency.
- Dùng snapshot sạch làm bản backup trước diễn tập. PostgreSQL restore Phase 4 đã trả lại 22 tài khoản, 5.856 giao dịch, 67 tài khoản cá nhân và 7 OCR. Bảy tệp ảnh gốc lưu trong archive khớp fixture.
- Kiểm chứng Mobile trên thiết bị, các giới hạn FinAI và trạng thái deploy được cập nhật trong [Coverage](docs/demo-data/COVERAGE.md#nghiệm-thu-phase-4).

## Demo local chính thức

Project `finora-demo` dùng chung image ứng dụng với bản local hiện có, nhưng chạy bằng container, network, volume và cấu hình PostgreSQL/Redis riêng. Web và API chỉ công bố trên loopback. Web ở `http://127.0.0.1:15739/`. API trực tiếp ở `http://127.0.0.1:15737/api/v1`. Danh sách tài khoản demo và biến mật khẩu dùng chung có trong [DEMO_DATA.md](DEMO_DATA.md).

Thư mục local `.finora-demo-local/` chứa `demo.env`, JAR Phase 4, Web build, model OCR và snapshot PostgreSQL kèm archive ảnh. Các tệp `phase4-seed.dump`, `phase4-seed-uploads.tar.gz` và `SHA256SUMS` nằm ngoài Docker. Dùng `finora-demo-seeder:phase4` để kiểm tra snapshot. Lưu manifest dọn dẹp vào `docker-test-cleanup-manifest.json` trong cùng thư mục.

Từ PowerShell ở gốc repo:

~~~powershell
function dc {
  docker compose --env-file .finora-demo-local/demo.env -p finora-demo `
    -f docker-compose.demo.yml -f docker-compose.demo.local.yml @args
}
dc up -d
dc run --rm demo-seeder verify
~~~

Khi cần chạy lại từ snapshot, đối chiếu SHA-256, xác minh tên database là `finora_demo` và marker là `isolated-v1`. Dừng ba dịch vụ có thể ghi trước khi khôi phục. Lệnh dưới đây thay nội dung database của project demo đã chỉ định. Snapshot copy lại các ảnh gốc. Khi cần dọn cả ảnh phát sinh trong một buổi diễn tập, dùng volume media rỗng dành riêng cho lần khôi phục.

~~~powershell
$marker = dc exec -T demo-db psql -U postgres -d finora_demo -Atc "SHOW finora.demo_database"
if ($LASTEXITCODE -or $marker -ne 'isolated-v1') { throw 'Sai database demo' }
dc stop web backend finai
docker cp .finora-demo-local/phase4-seed.dump finora-demo-demo-db-1:/tmp/phase4-seed.dump
dc exec -T demo-db pg_restore --clean --if-exists --single-transaction --exit-on-error `
  --no-owner --no-privileges -U postgres -d finora_demo /tmp/phase4-seed.dump
$archive = Join-Path (Get-Location) '.finora-demo-local/phase4-seed-uploads.tar.gz'
dc run --rm --no-deps --entrypoint tar -v "${archive}:/demo-media.tar.gz:ro" backend -C /demo -xzf /demo-media.tar.gz
dc start finai backend web
dc run --rm demo-seeder verify
~~~

Kiểm tra mã thoát mỗi lệnh. Nếu khôi phục PostgreSQL lỗi, transaction được rollback. Khởi động lại dịch vụ sau khi xác minh trạng thái database. Khi kiểm thử phát sinh project tạm, ghi lại danh tính tài nguyên trước khi chạy và dọn đúng danh sách sau khi hoàn tất theo [AGENTS.md](AGENTS.md).
