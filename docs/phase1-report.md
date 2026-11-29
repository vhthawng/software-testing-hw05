# Phase 1 — Chuẩn bị môi trường và dữ liệu

Trạng thái: **HOÀN THÀNH**, ngày 29/11/2026, múi giờ Asia/Bangkok.

## Phạm vi đã thực hiện

Áp dụng Phase 1 trong `plan.md` và skill `k6-performance-testing`. Chuẩn bị dependency, cấu hình, CSV, công cụ lưu snapshot và quản lý backend. Chỉ kiểm tra readiness bằng API đọc và một bản ghi đánh dấu reset; chưa chạy workflow mua hàng, smoke, calibration, Load, Stress, Spike hoặc Soak. Các bước này thuộc những phase sau.

## Môi trường thực tế

| Thành phần | Giá trị |
| --- | --- |
| Hostname | DESKTOP-3TLJCRH |
| CPU | AMD Ryzen 7 5700U; 8 nhân / 16 luồng |
| RAM | 7.893.950.464 byte, khoảng 7,35 GiB |
| OS | Windows 11 Home Single Language, 10.0.26200 |
| Node.js / npm | v24.20.0 / 11.19.0 |
| k6 | v2.2.0 |
| SUT revision | 85af3ba875c88283615e22cb108f13e2fccaf0e9 |
| Backend | Node.js + Express + SQLite, http://127.0.0.1:3000 |
| Vị trí chạy | Backend và k6 trên cùng máy |
| Nguồn điện | Đang cắm nguồn khi kiểm tra; pin 47% |
| Power mode | Balanced, GUID 381b4222-f694-41f0-9685-ff5bb260df2e |

Bằng chứng máy đọc được: [environment.json](../evidence/phase1/environment.json).

Đã chạy `npm.cmd ci --no-audit --no-fund`, cài 135 package theo lockfile. Đã thực sự `require('sqlite3')` thành công và khởi động backend hai lần; native binding hoạt động. npm có cảnh báo deprecation của `prebuild-install` và thông tin allowScripts của sqlite3; việc tải native binding và chạy backend đã được xác minh. Danh sách dependency thực tế: [backend-dependencies.json](../evidence/phase1/backend-dependencies.json).

## Dữ liệu sẵn sàng

| CSV | Khách hàng | Số dòng cho mỗi sản phẩm |
| --- | ---: | ---: |
| smoke.csv | 100 | 20 |
| calibration.csv | 2.000 | 400 |
| load.csv | 5.000 | 1.000 |
| stress.csv | 15.000 | 3.000 |
| spike.csv | 6.000 | 1.200 |
| soak.csv | 40.000 | 8.000 |
| Tổng | **68.100** | |

- File nằm trong `performance/data/`, gồm thêm `products.csv` và `manifest.json`.
- Header: `row_id,name,email,password,shipping_address,product_id,quantity`.
- Có 68.100 email duy nhất trên toàn bộ sáu CSV. Mật khẩu là dữ liệu test giả lập, đáp ứng độ dài/chữ hoa/chữ thường/số/ký tự đặc biệt.
- Mỗi dòng quantity = 1, product ID từ 1 đến 5, phân bổ đều. Không dùng coupon.
- Prefix bộ dữ liệu: `p1-20261129-1502`; mỗi scenario có run ID riêng trong manifest. Khi chạy lại một scenario mà giữ database, phải cấp bộ email/prefix mới; công cụ từ chối ghi đè dataset đã có.
- Dữ liệu hiện **chỉ nằm trong CSV**, chưa đăng ký sẵn 68.100 tài khoản vào SUT. Tài khoản sẽ được đăng ký bên trong từng iteration ở phase thực thi.
- Giá seed trong `products.csv` là tham chiếu; script workflow sau này phải đọc giá từ response sản phẩm khi chạy, không cố định giá checkout từ CSV.

| Product ID | Tên | Giá seed (VND) |
| --- | --- | ---: |
| 1 | iPhone 15 Pro Max | 30.000.000 |
| 2 | Samsung Galaxy S24 Ultra | 28.000.000 |
| 3 | MacBook Pro M3 | 45.000.000 |
| 4 | Tai nghe AirPods Pro 2 | 6.000.000 |
| 5 | Bàn phím cơ Keychron Q1 | 4.000.000 |

Đã đọc API `/api/products` và `/api/categories`, đối chiếu đúng 5 sản phẩm và 3 danh mục. Xem [products-response.json](../evidence/phase1/products-response.json), [categories-response.json](../evidence/phase1/categories-response.json) và [data-validation.json](../evidence/phase1/data-validation.json).

## Snapshot, start/stop và reset đã kiểm chứng

Công cụ:

- `performance/tools/phase1_data.py`: tạo/kiểm tra CSV, SQLite backup qua connection read-only và kiểm tra `PRAGMA integrity_check`.
- `performance/tools/Start-Sut.ps1`: từ chối khi port 3000 đang được dùng; snapshot trước khi khởi động; chỉ chạy backend; chờ đủ 5 sản phẩm và 3 danh mục; ghi PID, thời điểm, stdout/stderr.
- `performance/tools/Stop-Sut.ps1`: kiểm tra đúng PID, thời điểm khởi động và đường dẫn server trước khi dừng; lưu snapshot trước stop; không dừng process khác.

Trình tự thực tế:

1. Snapshot database trước lần khởi động kiểm tra đầu tiên.
2. Backend PID 16288 khởi động, seed đủ dữ liệu, API đọc sẵn sàng.
3. Thêm đúng một user đánh dấu `phase1-reset-canary@example.com` trực tiếp vào database để kiểm chứng reset: số user tăng từ 2 lên 3. Đây là fixture kiểm tra hạ tầng, không phải một lượt performance.
4. Snapshot khi backend còn chạy, sau đó dừng đúng process.
5. Khởi động backend lần hai, PID 2296.
6. Xác nhận canary đã biến mất; database trở về đúng seed. Xác nhận không có tài khoản thuộc bộ CSV đã được đăng ký.
7. Thử start lần nữa khi backend đang chạy: công cụ từ chối trước khi thay đổi database.
8. Snapshot cuối, dừng PID 2296 và xác nhận port 3000 không còn listener.

Khi kiểm thử công cụ, đã phát hiện PowerShell tự parse timestamp JSON thành DateTime làm phép so chuỗi trong kiểm tra process không đúng. Đã đổi sang so sánh UTC ticks; kiểm tra stop/start lại thành công. Đây là lỗi công cụ chuẩn bị đã sửa, không phải bug hiệu năng SUT.

Kết quả cuối:

| Bảng | Số bản ghi |
| --- | ---: |
| users | 2 |
| categories | 3 |
| products | 5 |
| orders | 0 |
| coupons | 4 |
| coupon_usage | 0 |

Snapshot cuối có integrity check `ok`. Xem [reset-verification.json](../evidence/phase1/reset-verification.json) và [final-database-summary.json](../evidence/phase1/final-database-summary.json).

Snapshot SQLite và session logs được giữ cục bộ trong `performance/runtime/` và `evidence/phase1/snapshots/` (Git ignore). Không xóa những thư mục này khi cần giữ bằng chứng gốc. Khi đóng bộ nộp sau này phải đưa snapshot cần thiết vào gói bằng chứng, không chỉ dựa vào GitHub.

## Trạng thái bàn giao trước khi reboot

- Backend đã **dừng**, port 3000 trống, không có k6 test đang chạy do Phase 1 tạo ra.
- Các file CSV/config/dependency và bằng chứng nằm trên ổ D, vẫn còn sau reboot.
- Không sửa `server.js`, `database.js`, `package.json`, `package-lock.json` của SUT. `database.sqlite` thay đổi do hành vi seed/runtime; `node_modules` mới được cài trong clone SUT. Đây không phải thay đổi mã ứng dụng.
- AI Audit tiếp tục ghi chat theo workflow đã thiết lập; watcher của từng lượt là hữu hạn, không phải dịch vụ phải giữ qua reboot.
- Chưa có con số hiệu năng hay test plan thực thi hoàn chỉnh. Bước tiếp theo là **Phase 2 — viết workflow, assertion và metric**, sau đó Phase 3 smoke.

## Sau khi khởi động lại máy

1. Mở lại project này, cắm nguồn, giữ power mode Balanced như đã ghi; tránh tải nặng/cập nhật trong lúc đo.
2. Không cần chạy lại `npm ci` nếu `node_modules` vẫn còn. Nếu cần cài lại, dùng `npm.cmd ci --no-audit --no-fund` trong `eshop-sut/backend`.
3. Kiểm tra CSV bằng Python thật:

   ```powershell
   $pythonExe = (Get-Content .\performance\config\machine.local.json -Raw | ConvertFrom-Json).python
   & $pythonExe -B -X utf8 .\performance\tools\phase1_data.py validate --data .\performance\data
   ```

4. Chỉ khi chuẩn bị bước tiếp theo mới khởi động backend:

   ```powershell
   .\performance\tools\Start-Sut.ps1
   ```

   Python executable được lấy từ `performance/config/machine.local.json` (cấu hình cục bộ không commit). Nếu Codex runtime đã cập nhật và đường dẫn đó hết tồn tại, truyền `-PythonPath` trỏ đến Python thật có trên máy.

5. Trước khi kết thúc run/restart, dừng qua đúng session file mà lệnh start trả về:

   ```powershell
   .\performance\tools\Stop-Sut.ps1 -SessionFile '<duong-dan-session.json>'
   ```

Không start lại backend khi chưa lưu kết quả/snapshot của run trước, vì startup SUT tự xóa các bảng và giỏ hàng trong RAM.
