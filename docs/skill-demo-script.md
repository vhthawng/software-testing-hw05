# Kịch bản quay demo skill k6-performance-testing

**Cập nhật 02/12:** đã nhận [link video skill](https://youtu.be/siVMF85FNkk) từ sinh viên. Nội dung bên dưới là kịch bản dự kiến ngày 30/11, không phải bản chép nội dung đã quay; không dùng thông số 120s để mô tả video nếu thực tế sử dụng workflow/catalog 60s. Nội dung và quyền xem video cần được sinh viên kiểm tra theo [checklist](submission-review-checklist.md).

Sinh viên: **Võ Hữu Thắng — 23120355**. Trạng thái: **đã chuẩn bị kịch bản và script; chưa quay video, chưa chạy lượt demo này**. Không có link YouTube để điền ở thời điểm soạn. Demo chính Load/Stress/Spike/Soak được làm sau theo yêu cầu người dùng.

## Mục tiêu và nội dung phải nhìn thấy

Cho thấy skill được dùng từ input → đọc/kiểm tra contract → script/data/assertions → chạy k6 thật → phân tích raw → sinh viên kiểm chứng kết luận. Dùng workflow mua hàng đã có để bao phủ đủ auth-heavy, read-heavy và transactional, thay vì chỉ demo GET một URL.

Script mới [skill-demo.js](../performance/scripts/skill-demo.js) dùng lại workflow hiện có và load.csv, không sửa test plan chính thức. Đây là demo khả năng **review/reuse + execute + analyse**, không tuyên bố skill sinh toàn bộ code cũ trong lúc quay. Những gì được viết trước cần nói rõ trong video; prompt và phản hồi mới phải thực sự xuất hiện khi quay.

| Thông số demo | Giá trị |
|---|---|
| SUT | Local bản B đã tối ưu; ghi actual revision và trạng thái khi quay |
| Dữ liệu đầu run | 5 products, 3 categories, 2 seed users, 0 orders trong session demo riêng |
| Tài khoản | load.csv 5.000 dòng đã kiểm tra; dùng khoảng 120 dòng đầu, không quay vòng |
| Model và tải | Open, constant arrival rate **1 workflow/s**, khoảng 10 HTTP RPS steady-state |
| Thời gian | 120s phát tải: 30s warm-up, 90s measurement; graceful stop 30s |
| VU | Pre 8, max 16; khoảng 4–5 VU đủ giữ think-time ~4s khi SUT nhanh, phần còn lại là headroom |
| Assertions | Toàn bộ register/login/catalog/cart/checkout/history/cart-after hiện có, không bỏ assertion cho dễ đạt |
| Gates | Measurement read p95 ≤300ms, write p95 ≤800ms; HTTP p99 ≤1500ms, workflow p95 ≤8s, HTTP error ≤1%, completion ≥99%, correctness 100%, script/data errors 0, no drops |
| Lưu file | Run ID mới; raw, summary, console/exit code, dashboard HTML và analysis/report sau chạy |

Danh nghĩa 120 starts/1.200 HTTP nếu mọi workflow đi đủ bước. Số thực có thể khác một start tại biên hoặc ít HTTP khi có failure; đọc raw, không ghi trước rằng sẽ đủ hoặc sẽ PASS. Measurement mỗi endpoint chỉ khoảng 90 mẫu nên p95/p99 mang tính minh họa, không chứng minh capacity hay endurance.

## Chuẩn bị trước khi bấm quay

1. Kiểm tra mic, font terminal và tắt thông báo riêng tư. Không để token/credentials thật trên màn hình. Mở project, file skill, script demo và Task Manager tab Details.
2. Yêu cầu agent chuẩn bị **session local disposable riêng**, snapshot trước khi dừng backend hiện có và khởi động demo sạch bằng công cụ Start/Stop-Sut. Không restart trong lúc run. Không chạy demo với CSV đã dùng trên backend chưa reset; email có thể trùng và làm sai workload.
3. Pin source B và ghi version/hash. Không restore các snapshot formal run lên backend demo. Cho máy cắm điện; chỉ có một test đang chạy. Không thay power plan hoặc nới guards vì muốn video xanh.
4. Xếp cửa sổ k6 terminal và Task Manager cùng khung hình; chọn đúng backend PID từ session.json và k6 PID thực. CPU/RAM Task Manager là quan sát trong video, không được mô tả như đã có monitoring.csv nếu chưa thu collector.
5. Quay bằng công cụ của bạn, giọng tiếng Việt của bạn. Không cần screenshot riêng để thực hiện kịch bản này; nếu bổ sung ảnh cho gói nộp thì đó là đầu việc khác. Không dùng số liệu cũ làm kết quả demo mới.

## Timeline gợi ý: 7–9 phút

| Mốc gợi ý | Thao tác trên màn hình | Lời thuyết minh gợi ý bằng giọng của bạn |
|---|---|---|
| 0:00–0:45 | Mở SKILL.md và tài liệu input/output | “Đây là skill hỗ trợ agent làm performance testing bằng k6. Tôi cung cấp SUT, workflow, dữ liệu, tải và tiêu chí. Skill hướng dẫn thiết kế, thực thi và phân tích; kết quả phải có log thật.” |
| 0:45–1:45 | Gửi prompt 1, cho thấy agent đọc source và kiểm tra | “Tôi dùng lại workflow đã chuẩn bị, có đăng ký, đăng nhập, xem catalog, mua hàng và kiểm tra giỏ. Tôi yêu cầu agent xác minh endpoint và assertion trước khi chạy.” |
| 1:45–2:45 | Mở skill-demo.js, CSV và các assertion quan trọng | “Một workflow bắt đầu mỗi giây, không phải một HTTP mỗi giây. CSV cấp tài khoản độc lập. Tôi kiểm tra cả nội dung đơn hàng và giỏ sau checkout, không chỉ HTTP 200.” |
| 2:45–5:00 | Gửi prompt 2 hoặc chạy lệnh đã kiểm tra; giữ k6 và resource monitor cùng khung | “Run có 30 giây warm-up và 90 giây đo. VU là tài nguyên thực hiện workload; máy chậm thì cần nhiều VU hơn. Tôi sẽ xem achieved rate, drop, lỗi và CPU/RAM.” |
| 5:00–6:15 | Mở summary/exit code/dashboard xuất ra; gửi prompt 3 | “Đây là artifact của chính run vừa quay. Dashboard lưu file, không bắt buộc mở browser trong khi phát tải. Tôi nhờ skill phân tích raw theo phase và operation.” |
| 6:15–7:30 | Đối chiếu raw analysis với native summary, giải thích một giá trị và một check | “Tôi kiểm tra count và correctness trước khi tin p95. HTTP thành công chưa chứng minh đơn/giỏ đúng. Nếu có drop, không gọi nó là HTTP lỗi.” |
| 7:30–8:30 | Nêu kết quả thực, giới hạn và các file output | “Demo này minh họa quy trình dùng skill, không đo công suất tối đa. Tôi chỉ kết luận trong 120 giây ở tải đã chạy; kết quả chi tiết nằm trong raw, summary và report.” |

Thời gian agent phản hồi có thể thay đổi. Có thể cắt đoạn chờ, nhưng giữ trình tự, actual run ID, timestamps và failure nếu có; không ghép cảnh run khác thành một run. Không đọc các câu “đạt” trước khi kiểm tra kết quả thực.

## Prompt 1 — Cho skill kiểm tra đầu vào và thiết kế

```text
$k6-performance-testing
Tôi đang quay demo skill trên project EShop local. Không bật audit.
Hãy đọc SUT và các file hiện có: performance/scripts/skill-demo.js,
performance/workflows/new-customer.js, new-customer-core.js và data/load.csv.
Xác minh workflow bao phủ auth-heavy, read-heavy, transactional;
chỉ rõ input CSV, token/ID correlation, assertions và thresholds.
Demo dùng bản B, 1 workflow/s trong 120s, 30s warm-up và 90s measurement,
8 preallocated /16 max VU, giữ think-time hiện có. Chỉ inspect và review,
chưa chạy HTTP hoặc reset backend trong bước này.
Nêu điều cần kiểm tra ở session demo sạch và giải thích output sẽ tạo.
Không nói rằng bạn vừa sinh toàn bộ script có sẵn trong lúc quay.
```

Ở đây cần thấy agent đọc đúng skill và source; chỉ nói tên skill mà không dùng nó chưa đủ minh họa. Bạn đọc phần review và kiểm tra ít nhất CSV uniqueness, bearer token lấy từ response login và assertion cart-after.

## Prompt 2 — Thực thi demo thật

```text
$k6-performance-testing
Không bật audit. Hãy chuẩn bị session demo local riêng cho bản B;
snapshot trước khi dừng session backend hiện tại theo công cụ project,
không ảnh hưởng snapshot/raw của các test chính thức.
Xác nhận seed sạch 5 products/3 categories/2 seed users/0 orders.
Chạy đúng performance/scripts/skill-demo.js, RunId mới, một lần 120s.
Giữ thresholds và không retry để lấy PASS. Xuất raw NDJSON, summary,
effective options, source/data hashes, stdout/stderr/exit code,
native k6 dashboard HTML; thu CPU/RAM backend và generator vào CSV.
Không mở browser, không screenshot, không push GitHub.
Tôi đang quay màn hình, hãy báo PID/session/run directory để tôi hiển thị
k6 và Task Manager đúng process. Nếu SUT không sẵn sàng, dừng và báo lý do.
```

Prompt này là lúc thực sự ủy quyền chạy demo; tài liệu hiện tại chưa thực thi nó. Khi muốn thấy progress k6 rõ trên video, bạn có thể chạy k6 ở terminal foreground sau khi agent chuẩn bị session và collector. Không chạy thêm một bản song song nếu agent đã bắt đầu run.

### Lệnh k6 foreground tham khảo

Chỉ chạy **sau khi session sạch và monitoring collector đã được chuẩn bị**. Một terminal tại thư mục gốc project; nếu agent đã chạy prompt 2 thì bỏ qua đoạn này.

```powershell
$demoRun = 'skill-demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$demoOutput = Join-Path (Get-Location) ('results/' + $demoRun)
New-Item -ItemType Directory -Path $demoOutput -ErrorAction Stop | Out-Null
$env:K6_WEB_DASHBOARD = 'true'
$env:K6_WEB_DASHBOARD_PORT = '-1'
$env:K6_WEB_DASHBOARD_OPEN = 'false'
$env:K6_WEB_DASHBOARD_PERIOD = '5s'
$env:K6_WEB_DASHBOARD_EXPORT = Join-Path $demoOutput 'k6-dashboard.html'
$env:K6_WEB_DASHBOARD_RECORD = Join-Path $demoOutput 'dashboard-events.ndjson.gz'
k6 inspect performance/scripts/skill-demo.js | Set-Content (Join-Path $demoOutput 'effective-options.json') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; do not run' }
k6 run --no-usage-report --out "json=$demoOutput/raw.ndjson" -e RUN_AUTHORIZED=1 -e "OUTPUT_DIR=$demoOutput" -e BASE_URL=http://127.0.0.1:3000 performance/scripts/skill-demo.js 2>&1 | Tee-Object -FilePath (Join-Path $demoOutput 'console.log')
$demoExit = $LASTEXITCODE
$demoExit | Set-Content (Join-Path $demoOutput 'exit-code.txt') -Encoding utf8
Write-Host "Actual k6 exit: $demoExit; files: $demoOutput"
```

Đoạn foreground lưu console kết hợp, không tự tạo monitoring.csv/metadata/snapshot. Agent phải chuẩn bị collector và bổ sung provenance khi dùng cách này. Tính năng export HTML không cần mở browser, theo [k6 Web dashboard](https://grafana.com/docs/k6/latest/results-output/web-dashboard/). Dashboard chỉ chứa metrics k6, không chứa CPU/RAM backend nếu chưa tích hợp nguồn đó.

## Prompt 3 — Phân tích và kiểm chứng output

Thay `<actual-run-dir>` bằng thư mục thực vừa tạo, không dùng lại một thư mục baseline cũ.

```text
$k6-performance-testing
Không bật audit. Phân tích raw của <actual-run-dir> bằng analyzer trong skill,
đối chiếu native summary, exit code, effective options và monitoring CSV.
Xuất skill-analysis.json và demo-report.md trong chính thư mục run đó.
Tách 30s warm-up/90s measurement theo mốc thời gian thực và tags;
nêu rõ HTTP timing/counter ở ranh giới phase và số mẫu mỗi endpoint.
Báo starts thực/giây, HTTP RPS, successful TPS, p95 read/write và endpoint,
HTTP failure, purchase completion, business correctness, drops và VU.
Nếu thiếu mốc đủ chính xác để tính RPS/TPS, nêu thiếu thay vì lấy 120s
chia mọi counter. Metric không có mẫu phải báo thiếu, không tự điền zero.
Cho tôi một đối chiếu raw-summary cụ thể để kiểm chứng trên video.
Phân biệt PASS SLO với giới hạn của demo ngắn; giữ mọi failure,
không gọi mức 1 workflow/s là capacity và không gán nguyên nhân khi thiếu bằng chứng.
```

## Checklist sau quay

- Có cảnh gọi skill và agent thực sự sử dụng tài nguyên của skill.
- Thấy đủ nhóm auth/read/transactional trong một workflow; có CSV và correlation.
- Có run thật và màn hình monitor đúng PID; tiếng Việt bằng giọng sinh viên.
- Artifact cùng actual run ID: script/options/hash/raw/summary/exit code/dashboard/monitoring/analysis/report; thiếu file nào phải nói rõ và bổ sung bằng chứng thực.
- Có human review trực tiếp: bạn đối chiếu một metric/count và một assertion, không chỉ đọc câu AI kết luận.
- Nêu giới hạn 1/s/120s và không sửa SLO cho xanh. Nếu fail, giải thích và giữ artifact; demo không bắt buộc phải giả thành PASS.
- Upload YouTube **unlisted**, kiểm tra người ngoài mở link được; bổ sung link vào báo cáo/README sau khi quay. Không điền URL giả hoặc đánh dấu video đã hoàn thành trước bước này.

Đây là demo skill riêng. Yêu cầu video chính ít nhất 6 phút và các bằng chứng nộp bài khác vẫn được xử lý ở Phase 11; tài liệu này không tuyên bố đã hoàn tất phần video đó.
