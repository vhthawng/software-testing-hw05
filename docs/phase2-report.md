# Phase 2 — Workflow, assertion và metric k6

Trạng thái: **HOÀN THÀNH** ngày 29/11/2026. Áp dụng `k6-performance-testing` và Phase 2 trong `plan.md`.

## Artifact đã triển khai

| File/thư mục | Vai trò |
| --- | --- |
| `performance/workflows/new-customer-core.js` | Logic chung 10 request, assertion và correlation; có thể kiểm chứng độc lập với runtime |
| `performance/workflows/new-customer.js` | Adapter HTTP k6, SharedArray/CSV, think-time, checks, custom metrics và summary |
| `performance/workflows/csv.js` | Parser CSV có quoted field/dấu phẩy/newline, kiểm tra dữ liệu và cấp dòng không quay vòng |
| `performance/config/profiles.js` | Profile Smoke, Calibration, Load, Stress, Spike, Soak và thresholds |
| `performance/scripts/*.js` | Sáu entrypoint gọi cùng một workflow |
| `performance/tools/name_test_plans.py` | Sinh ba tên `<StudentID>_<Scenario>_<YYYYMMDD>.js` khi có MSSV và ngày chạy thật |
| `performance/tests/` | Kiểm tra logic và adapter với API giả lập độc lập, không phải kết quả test SUT |

## Workflow và assertion

| Bước | API | Assertion chính |
| --- | --- | --- |
| 1 | POST /api/register | HTTP 200, JSON object, ID nguyên dương |
| 2 | POST /api/login | HTTP 200, token không rỗng, user ID/email khớp đăng ký |
| 3 | GET /api/categories | Mảng danh mục không rỗng |
| 4 | GET /api/products | Mảng sản phẩm chứa ID từ CSV |
| 5 | GET /api/products/:id | Đúng ID, tên không rỗng, giá chuyển số hợp lệ và dương, danh mục tồn tại |
| 6 | POST /api/cart | Xác nhận thêm thành công; gửi ID/tên/giá vừa đọc, quantity 1 |
| 7 | GET /api/cart | Đúng một dòng sản phẩm, đúng ID, quantity và giá |
| 8 | POST /api/checkout | Gửi items, tổng tiền tính từ giá API và địa chỉ CSV; nhận orderId nguyên dương |
| 9 | GET /api/orders/my-orders | Không có đơn user khác; tìm đúng orderId, tổng tiền, pending, địa chỉ |
| 10 | GET /api/cart | Mảng giỏ rỗng theo FR-08 |

Mỗi iteration đăng ký một khách hàng mới từ một dòng CSV. `exec.scenario.iterationInTest` cấp dòng, không modulo/retry khi hết dữ liệu. Parser chạy trong init qua SharedArray. Không đăng ký hoặc login chung trong setup. Token và ID lấy từ response hiện tại.

Các lỗi HTTP/403, JSON không hợp lệ, thiếu token, sai user, sai giỏ, thiếu/sai đơn làm dừng nhánh phụ thuộc. Không retry hoặc reset lockout trong workflow. Lỗi script và dữ liệu có counter riêng; hết CSV abort run sau khi ghi mẫu thất bại.

Think-time trung bình 0,5 + 0,5 + 1 + 1 + 1 = 4 giây, jitter ±20%. Không sleep cuối iteration. Request timeout 5 giây; redirects bị tắt để giữ rõ số request/status. HTTP expected status là 200 theo implementation đang kiểm thử.

## Metric và ý nghĩa

Ngoài metric dựng sẵn của k6, đã triển khai:

- `workflow_started`: tăng ở đầu mỗi iteration.
- `purchase_completed`: tăng khi đơn vừa tạo được xác minh trong lịch sử.
- `purchase_completion_rate`: mẫu Boolean cho kết quả chuỗi mua hàng chính.
- `business_correct_rate`: mẫu Boolean cho toàn bộ yêu cầu nghiệp vụ được kiểm tra.
- `workflow_duration`: ms end-to-end, gồm think-time.
- `workflow_active_duration`: wall-clock duration trừ thời gian thực tế nằm trong các sleep chủ động.
- `step_failures`: counter với tag bước/reason hữu hạn.
- `script_errors`, `dataset_errors`: lỗi công cụ/dữ liệu, tách khỏi lỗi SUT.

Mỗi workflow kết thúc bình thường hoặc qua nhánh lỗi được ghi một mẫu completion/correctness và duration. Nếu k6 bị kill hoặc iteration bị ngắt cưỡng bức, phải đối chiếu `workflow_started` với số mẫu Rate/raw và interrupted iterations; không coi những lượt chưa phát được kết quả là thành công. `gracefulStop` 30 giây giúp drain, không bảo đảm sống qua kill/crash.

Nếu checkout đã tạo và xác minh đơn nhưng giỏ chưa được xóa, purchase completion vẫn true, business correctness false. Threshold nghiệp vụ thất bại và k6 exit non-zero; không gộp thành một kết luận pass. Lỗi nghiệp vụ không có `abortOnFail`, nên vẫn thu dữ liệu cho đủ lịch tải nếu không chạm điều kiện dừng của lần chạy.

Tags `name`, `step`, `operation`, `phase` là tên tĩnh/ít giá trị. Không đưa email, token, địa chỉ, user/order ID vào metric tags hoặc console. Bảng kiểm thử không lưu payload có token.

HTTP phase tag được chọn tại thời điểm bắt đầu request; custom result metric phase được chọn khi workflow hoàn tất. Request/iteration có thể đi qua ranh giới stage. Khi phân tích raw theo thời gian kết thúc metric, cần ghi rõ cách lọc; không trộn số khởi tạo một phase với số hoàn tất của phase khác để suy TPS.

## Cấu hình theo plan

| Profile | Lịch tải | VU |
| --- | --- | --- |
| Smoke | 1 VU, 5 iteration, maxDuration 2m | 1 |
| Calibration | 1/s 120s; ramp 1→2 30s; 2/s 120s; ramp 2→5 30s; 5/s 120s | pre 32, max 64 |
| Load | ramp 1→L 60s; warmup L 60s; measurement L 480s; ramp L→0 60s | pre 64, max 128 |
| Stress | baseline L 60s; ramp/hold 2L, 4L, 8L; recovery L; tổng 690s | pre/max 256 |
| Spike | L 120s; tăng lên 8L trong 5s; peak 60s; giảm trong 5s; recovery 180s; ramp-down 30s | pre/max 256 |
| Soak | warmup 60s; S 720s; giảm về L 30s; recovery 90s | pre/max 256 |

Mặc định `BASE_RATE=5`; cho phép 0,1 đến 5 theo bước 0,1 để hỗ trợ baseline thấp hơn. `SOAK_RATE` mặc định L và có giới hạn 40; trước lượt soak phải đặt theo kết quả Stress thực tế. `timeUnit: '10s'` nên target trong options bằng 10 lần rate workflow/giây. Đây không phải tăng tải gấp mười so với plan.

Threshold ban đầu:

- p95 API read ≤300 ms và write ≤800 ms, lọc theo phase đo của từng profile.
- p99 HTTP toàn run ≤1500 ms; HTTP failure toàn run ≤1%.
- Purchase completion ≥99%; business correctness 100%.
- p95 workflow toàn run ≤8000 ms; Load/Soak có thêm gate theo phase measurement cho duration, completion và HTTP failure.
- Load yêu cầu dropped iterations =0; script/dataset errors =0.
- Smoke yêu cầu toàn bộ checks đạt 100%.

Stress/Spike giữ exit code fail khi vượt threshold, không abort vì threshold SLO. Báo cáo các plateau/recovery riêng ở phase phân tích. Các ngưỡng là tiêu chí đề xuất trong plan, không phải kết quả đo hoặc SLO của giảng viên.

## Kiểm chứng đã hoàn tất

1. **13/13 Node behavioral tests đạt**: toàn workflow, token/user/correlation, lỗi HTTP/JSON/403, giỏ sai, đơn sai/thiếu, giỏ không xóa, CSV có quote/newline, không quay vòng, đọc đủ 68.100 dòng và đối chiếu lịch tải/phase.
2. **6/6 entrypoint được `k6 inspect` thành công**; JSON options được lưu tại `evidence/phase2/inspect/`. Dùng `import.meta.resolve()` để đường dẫn CSV không phụ thuộc vị trí entrypoint.
3. **3/3 case bằng k6 thật trên API giả lập ở port localhost ngẫu nhiên đạt kỳ vọng**, mỗi case chỉ một iteration:

| Case giả lập | HTTP request | Purchase rate | Business rate | k6 exit |
| --- | ---: | ---: | ---: | ---: |
| Thành công đầy đủ | 10 | 100% | 100% | 0 |
| Checkout xong nhưng giỏ chưa xóa | 10 | 100% | 0% | 99 |
| Login HTTP 200 nhưng thiếu token | 2 | 0% | 0% | 99 |

Đã kiểm tra custom metric trực tiếp từ raw NDJSON, không chỉ dựa vào stdout. `handleSummary` xuất được summary JSON trên k6 v2.2.0. Những raw/summary/console này là **bằng chứng kiểm tra công cụ với dữ liệu giả lập**, không được dùng làm raw kết quả EShop của bài tập.

Chưa khởi động lại hoặc chạy request mua hàng với EShop trong Phase 2. Không sửa code SUT. Backend EShop vẫn dừng, port 3000 trống khi bàn giao.

## Cách tiếp tục

Phase 3 chạy `smoke.js` với EShop thật, năm khách hàng mới; không bỏ qua bước này để chạy tải lớn. Trước run tạo thư mục output riêng, khởi động backend qua công cụ Phase 1 và ghi monitoring theo kế hoạch.

Ví dụ lệnh **dành cho Phase 3, chưa thực thi với SUT** tại project root:

```powershell
$out = Join-Path (Get-Location) 'results/smoke-<run-id>'
New-Item -ItemType Directory -Path $out
$env:OUTPUT_DIR = $out
$env:RUN_AUTHORIZED = '1'
k6 run --out "json=$out/raw.ndjson" .\performance\scripts\smoke.js
$testExitCode = $LASTEXITCODE
# Lưu console, exit code, metadata và snapshot trước khi reset; không ghi đè output run cũ.
```

`RUN_AUTHORIZED=1` là cấu hình tránh vô tình chạy profile tải lớn khi đang inspect, không thay thế phạm vi kiểm thử đã thống nhất. `setup()` chỉ kiểm tra cờ này, không tạo dữ liệu. Khi không có OUTPUT_DIR, summary in ra stdout; khi có, thư mục phải tồn tại và nhận `summary.json`.

HTML ba view, monitoring/resource guard, lệnh điều phối lưu đủ artifact và phân tích recovery sẽ được hoàn thiện ở các phase chạy/thu thập kết quả. Không coi script Phase 2 là đã hoàn thành toàn bộ bằng chứng của các phase đó.

MSSV chưa được cung cấp nên chưa tạo tên file chính thức giả. Trước chạy chính thức, dùng Python thật:

```text
python performance/tools/name_test_plans.py --student-id <MSSV> --date <YYYYMMDD>
```

Công cụ tạo ba wrapper đúng tên, giữ nguyên cùng workflow/profile và từ chối ghi đè. Chọn ngày chạy thực tế. Hiện tại ba entrypoint kỹ thuật là `load.js`, `stress.js`, `spike.js`.
