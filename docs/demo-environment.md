# Thông tin môi trường và cấu hình demo Performance Testing

> Bản cấu hình được sao từ worktree trước khi quay ngày 02/12. Trạng thái “chưa chạy” bên dưới là trạng thái lúc chuẩn bị. Hiện đã có hai run Load/Stress trong báo cáo tổng hợp và backend demo đã dừng; xem [báo cáo](../report.md#13-dữ-liệu-quay-ngày-0212-tách-khỏi-run-chính).

Sinh viên: **Võ Hữu Thắng — 23120355**. Ngày chuẩn bị: **02/12/2026**, UTC+7.

## Môi trường thực tế

| Thành phần | Giá trị |
|---|---|
| Hostname | DESKTOP-3TLJCRH |
| CPU | AMD Ryzen 7 5700U with Radeon Graphics |
| Nhân / luồng | 8 / 16 |
| RAM hệ thống báo | 7,893,950,464 bytes (~7.35 GiB) |
| OS | Microsoft Windows 11 Home Single Language, version 10.0.26200 |
| Node / k6 | v24.20.0 / v2.2.0 |
| Backend | Node.js + Express + SQLite |
| Topology | Backend và k6 cùng máy; có tranh chấp CPU/RAM/I/O |
| URL demo | http://127.0.0.1:3002 |
| Database | eshop-sut/backend/database.sqlite riêng trong worktree |
| Source SUT nền | 98405519ba0f85285dadc75cc91c256a8599cbc9 (B); cổng demo đổi thành 3002 |
| SQLite binding | 3.52.0 theo readiness của bản B; log session demo xác nhận cấu hình live |
| Tối ưu | Index orders(user_id,id DESC); WAL; synchronous FULL; busy_timeout 1000ms; catalog cache TTL 60s, tối đa 256 entries; sửa xóa giỏ sau checkout thành công |

## Workflow và dữ liệu

**Đăng ký → đăng nhập → danh mục → danh sách sản phẩm → chi tiết sản phẩm → thêm giỏ → xem giỏ → checkout → lịch sử đơn hàng → kiểm tra giỏ sau checkout.**

- Auth-heavy: register/login; read-heavy: catalog; transactional: cart/checkout/order history.
- Một workflow đầy đủ gồm **10 HTTP requests**, think-time trung bình **4s ±20%**. Workflow/s khác HTTP request/s.
- Mỗi iteration một tài khoản CSV độc lập; token/ID lấy từ response thực, không modulo tái dùng dữ liệu trong run.
- Đầu mỗi session: **5 sản phẩm, 3 danh mục, 2 tài khoản mẫu, 0 đơn hàng**. Quantity=1, không coupon.
- Assertions: HTTP, token/user, sản phẩm/giỏ, đúng đơn/user/tổng tiền/địa chỉ, giỏ rỗng sau checkout.

## Profile tải

| Scenario | Thời gian | Lịch tải (workflow/s) | VU pre / max | CSV |
|---|---:|---|---:|---:|
| Load | 660s /11 phút | Ramp 60s 1→5; warm-up 60s tại 5; đo 480s tại 5; ramp-down 60s | 64 /128 | 5.000 |
| Stress | 690s /11 phút 30s | Baseline 60s tại 5; ramp 30s tới mỗi bậc 10/20/40, giữ mỗi bậc 120s; ramp 30s về 5; recovery 120s; ramp-down 30s | 256 /256 | 15.000 |
| Spike | 400s /6 phút 40s | Baseline 120s tại 5; tăng 5s lên 40; peak 60s; giảm 5s về 5; recovery 180s; ramp-down 30s | 256 /256 | 6.000 |
| Soak bổ sung | 900s /15 phút | Warm-up 60s 1→20; đo 720s tại 20; ramp 30s về 5; recovery 90s | 256 /256 | 40.000 |

**Open arrival model**, L=5 workflow/s; peak Stress/Spike=40/s. Timeout HTTP=5s; graceful stop=30s. Tổng lịch Load+Stress+Spike: **29 phút 10 giây**, chưa tính setup/drain.

## SLO và tiêu chí đánh giá

| Metric | Tiêu chí |
|---|---|
| Read p95 | ≤300ms trong phase đo |
| Write p95 | ≤800ms trong phase đo |
| HTTP p99 | ≤1500ms |
| Workflow p95 (có think-time) | ≤8s |
| HTTP failure | ≤1% |
| Purchase completion | ≥99% |
| Business correctness | 100% |
| Script / dataset errors | 0 |
| Drops | Load/Soak không drop; Stress/Spike báo drop và tải thực đạt để đánh giá bậc tải |
| Spike recovery bổ sung | 3 bucket 30s đầy đủ liên tiếp: HTTP tổng p95 ≤120% baseline chính run, error ≤1%, completion ≥99%, không drop |

SLO là ngưỡng thực nghiệm đã chọn, không phải SLA production hoặc ngưỡng bắt buộc do đề cung cấp. Native k6 exit code và gate recovery bổ sung được đánh giá riêng.

## Monitoring và guards

Process được quan sát: **backend Node.js** và **k6**, phân biệt bằng PID. CSV thu process CPU time, working set/private bytes, free RAM, DB/WAL/SHM size khoảng mỗi giây. CPU phân tích chuẩn hóa trên 16 logical processors; CPU tổng thấp không loại trừ bão hòa một thread. Dashboard HTML chứa metric k6; CPU/RAM backend là nguồn riêng.

Guards: free RAM <768MiB trong 15s; private process >1,5GiB trong 30s; backend chết; HTTP failure >50% trong 30s; deadline riêng theo scenario.

## Trạng thái và giới hạn kết luận

Worktree chuẩn bị cho **run quay mới**, không ghi audit. Chưa chạy Load/Stress/Spike mới khi soạn INFO. Ngày test plan/timestamps phản ánh ngày thực thi thực tế.

Results có sẵn từ revision gốc là **bằng chứng lịch sử 30/11**, không phải run quay ngày 02/12. Run mới được định danh video- và lưu metadata/raw/report/monitoring riêng.

B có thể đạt peak 40/s, không cần tạo failure. Trong kết quả lịch sử, B đạt SLO tuyệt đối nhưng Spike chưa đạt recovery tương đối. Những giá trị đó là bối cảnh, không thay kết quả run mới.

Endurance lịch sử đã đo: 20 workflow/s trong 12 phút measurement; chưa chứng minh capacity tối đa hay ổn định nhiều giờ. CPU/RAM/latency một lượt chưa đủ xác nhận bottleneck hoặc memory leak.
