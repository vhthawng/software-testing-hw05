# Báo cáo triển khai và retest gói tối ưu EShop

Sinh viên: **Võ Hữu Thắng — 23120355**. Ngày thực hiện: **30/11/2026**, múi giờ Asia/Bangkok (UTC+7); timestamp máy trong artifact dùng UTC.

## Kết luận và trạng thái chấp nhận

Đã triển khai cùng một phiên bản B chứa index orders, SQLite WAL, cache catalog và sửa giỏ sau checkout. Đã hoàn tất validation, smoke và bốn scenario theo [kế hoạch](optimization-bundle-plan.md), không benchmark riêng từng thành phần. Bốn lượt B hợp lệ có native k6 exit code **0**, HTTP failure **0%**, purchase completion và business correctness **100%**, không có dropped iteration được ghi nhận trong raw. Snapshot sau mỗi lượt xác nhận đủ đơn hàng và khách hàng CSV tương ứng.

**Chưa đạt toàn bộ tiêu chí:** Spike không đạt recovery tương đối (ba cửa sổ 30s liên tiếp với HTTP tổng p95 ≤120% baseline của chính lượt chạy). Recovery vẫn đạt SLO tuyệt đối. Không đổi ngưỡng hoặc chạy lại Spike để lấy kết quả xanh.

Soak đầu bị gián đoạn monitoring 128,281s, exit 99, không được dùng để kết luận endurance liên tục. Đã bảo toàn lượt này và chạy lại đúng một lần, cùng profile 20 workflow/s; retest đạt và là lượt Soak B trong bảng so sánh. Nguyên nhân gián đoạn chưa được chứng minh.

## Source, cấu hình và phạm vi thay đổi

| Nội dung | Giá trị / bằng chứng |
|---|---|
| Source A | `85af3ba875c88283615e22cb108f13e2fccaf0e9` |
| Source B | `98405519ba0f85285dadc75cc91c256a8599cbc9`, nhánh SUT `codex/eshop-bundle-optimization` |
| Patch tái tạo | [bundle.patch](../evidence/optimization/bundle.patch), reverse apply check thành công trên B |
| Provenance | [source.json](../evidence/optimization/source.json); mỗi run có metadata và SHA256 script/data |
| SQLite Node thực tế | 3.52.0, WAL, synchronous FULL (`2`), busy_timeout `1000ms` |
| Index | `idx_orders_user_id_id ON orders(user_id, id DESC)`; [query plan](../evidence/optimization/node-query-plan.json) xác nhận index được dùng |
| Cache | In-process, TTL 60s, tối đa 256 entries; cold khi backend mới khởi động |

`backend/database.js` khởi tạo WAL/index trong lifecycle reset/seed hiện có. Server chỉ listen sau khi readiness xác nhận cấu hình. Không hạ durability: FULL và timeout tương đương giá trị mặc định A được kiểm tra qua cùng Node SQLite driver ([bằng chứng](../evidence/optimization/node-baseline-pragmas.log)).

`backend/catalog-cache.js` cache GET categories, product listing không search và product detail hợp lệ; giữ kiểu JSON, bỏ qua response lỗi và product không tồn tại. Product CRUD/import có ghi dữ liệu làm invalidate product cache; category CRUD invalidate category cache. Generation counter ngăn response query cũ đang in-flight tái điền cache sau invalidation. Backend log thống kê HIT/MISS/eviction/invalidation mỗi phút; response có `X-Catalog-Cache`.

`backend/server.js` chụp các item đã checkout, chỉ loại chúng sau INSERT order thành công. Item mới thêm trong khi INSERT đang chờ được giữ lại; lỗi INSERT giữ nguyên giỏ, user khác độc lập. Không sửa BUG-002 lockout hoặc cách tin tưởng tổng tiền từ client. BUG-001 được xác minh cục bộ, chưa tự đóng GitHub issue #1; không push thay đổi lên repository SUT của giảng viên.

## Validation trước và sau tải

- [Preflight](../evidence/optimization/functional-preflight.json): 13 kiểm tra chức năng trước formal runs.
- [Validation cuối](../evidence/optimization/functional-validation.json): 15 kiểm tra API, gồm category create/update/delete, product create/update/delete/partial import, search bypass, cache HIT/MISS, checkout lỗi/thành công, concurrent add và cách ly giỏ giữa user. Thử lỗi INSERT dùng fixture trigger trong session riêng; không đưa fixture vào phép đo tải.
- [Unit tests cuối](../evidence/optimization/final-unit-tests.log): **16/16 đạt**, gồm 13 kiểm tra workflow sẵn có và 3 kiểm tra cache (TTL, lỗi, giới hạn entries, invalidation khi query đang chạy).
- [Smoke](../results/optimization-smoke-20261130/summary.json): **1 VU, 5 workflow, 50 HTTP**, correctness 100%, exit 0.
- Schema/readiness/query plan được kiểm tra trên Node driver thực. Mỗi formal run khởi động lại với **5 products, 3 categories, 2 seed users, 0 orders**; không giữ dữ liệu validation làm nền tải.

## Workload và SLO giữ nguyên

Open arrival model; một iteration là một workflow gồm 10 HTTP calls, tài khoản mới từ CSV riêng từng iteration, think-time trung bình 4s ±20%, HTTP timeout 5s, graceful stop 30s. k6 và backend chạy cùng máy, 16 logical processors; thông tin máy/version và input hashes nằm trong artifact baseline và metadata từng run. Không chủ động warm cache riêng B ngoài luồng readiness/warm-up hiện có.

| Scenario | Lịch tải | VU pre/max | Khách CSV | Sản phẩm / danh mục |
|---|---|---:|---:|---:|
| Load | 660s; ramp 60s 1→5, warm-up 60s, đo 480s tại 5/s, ramp-down 60s | 64/128 | 5.000 | 5 / 3 |
| Stress | 690s; baseline 5/s; các plateau 10, 20, 40/s dài 120s, ramp 30s; recovery 120s tại 5/s | 256/256 | 15.000 | 5 / 3 |
| Spike | 400s; baseline 120s tại 5/s, ramp 5s, peak 60s tại 40/s, ramp về 5s, recovery 180s, ramp-down 30s | 256/256 | 6.000 | 5 / 3 |
| Soak | 900s; warm-up 60s 1→20, đo 720s tại 20/s, ramp 30s về 5, recovery 90s | 256/256 | 40.000 | 5 / 3 |

SLO: read p95 ≤300ms, write p95 ≤800ms, HTTP p99 ≤1500ms, workflow p95 ≤8s, HTTP failure ≤1%, purchase completion ≥99%; Load/Soak không drop. Stress/Spike giữ guards và giới hạn VU cũ. Tiêu chí recovery tương đối là phép phân tích bổ sung sau run, không nằm trong native exit code; phải đọc cả hai.

## Kết quả A/B

Percentile tính từ mẫu duration gốc trong cùng phase/operation, gồm mọi response, không lấy trung bình các p95. RPS và TPS dùng thời gian cửa sổ; request/purchase hoàn thành có thể khởi tạo trước ranh giới. Dữ liệu đầy đủ, count, endpoint và từng phase nằm trong `analysis.json`/report của mỗi run và [comparison.csv](../evidence/optimization/comparison.csv).

| Phạm vi | Workflow/s thực A → B | Read p95 A → B (ms) | Write p95 A → B (ms) | Thay đổi read / write |
|---|---:|---:|---:|---:|
| Load measurement | 5 → 5 | 7,835 → 2,148 | 19,416 → 7,174 | −72,59% / −63,05% |
| Stress plateau 10 | 10 → 10 | 11,915 → 2,323 | 18,903 → 6,981 | −80,50% / −63,07% |
| Stress plateau 20 | 20 → 20 | 21,484 → 3,065 | 26,188 → 7,436 | −85,73% / −71,60% |
| Stress plateau 40 | 37,117 → 40 | 576,603 → 6,310 | 613,058 → 11,902 | −98,91% / −98,06% |
| Spike peak | 38,733 → 40 | 459,698 → 4,855 | 468,151 → 9,745 | −98,94% / −97,92% |
| Soak measurement | 20 → 20 | 23,210 → 3,709 | 27,811 → 8,449 | −84,02% / −69,62% |

Ở peak Stress/Spike, A không phát đủ tải còn B đạt 40/s: đây không phải hai phép đo có throughput thực bằng nhau. A có 384/76 drops toàn run, B không có drop trong raw; không diễn giải riêng phần trăm latency là hiệu quả thuần của tối ưu. Chỉ kết luận đạt đến **40 workflow/s đã đo**, chưa xác định capacity tối đa.

| Lượt B hợp lệ | Workflow / orders toàn run | HTTP toàn run | VU peak | HTTP lỗi | Business correctness |
|---|---:|---:|---:|---:|---:|
| optimized-load-20261130 | 3.029 | 30.290 | 22 | 0% | 100% |
| optimized-stress-20261130 | 11.624 | 116.240 | 168 | 0% | 100% |
| optimized-spike-20261130 | 4.199 | 41.990 | 166 | 0% | 100% |
| optimized-soak-retest-20261130 | 15.854 | 158.540 | 85 | 0% | 100% |

Số bắt đầu thực ít hơn danh nghĩa một iteration ở mỗi lịch; dùng raw, không thay bằng số dự kiến. Verification đối chiếu snapshot với CSV: số user bằng số workflow +2 seed; SQLite integrity `ok`; input hashes không đổi. Order schema không lưu line items nên distribution sản phẩm là assignment CSV; tính đúng của giỏ được xác nhận bằng HTTP assertions. A có business correctness 0% do BUG-001, mặc dù purchase completion có thể đạt; B đã khắc phục khác biệt này.

## Spike recovery: SLO tuyệt đối đạt, tiêu chí tương đối chưa đạt

Baseline HTTP tổng p95 B = **5,246375ms**, trần 120% = **6,29565ms**. HTTP tổng p95 của sáu cửa sổ recovery 30s lần lượt **9,968; 11,475; 9,114; 7,738; 9,641; 7,503ms**; cửa sổ cuối có thể thiếu thời lượng và bị loại khỏi gate. Không có ba cửa sổ đầy đủ liên tiếp đạt, nên thời gian xác nhận recovery là **null**, không phải 0s.

Từng cửa sổ vẫn không lỗi/drop và completion 100%. Recovery read/write p95 toàn phase = **2,155 / 12,930ms**, dưới SLO tuyệt đối; write bằng khoảng **2,20 lần** baseline write B. A xác nhận recovery tương đối ở ~120s với baseline A chậm hơn. Không dùng baseline A để nới gate B; chưa có profiling chứng minh nguyên nhân write recovery tăng (checkpoint/GC/scheduling chỉ là các khả năng, không phải kết luận).

## CPU, RAM, WAL và độ liên tục của monitoring

| B | Backend peak working set / private (MiB) | Backend CPU peak (%) | k6 peak working set / private (MiB) | k6 CPU peak (%) |
|---|---:|---:|---:|---:|
| Load | 117,32 / 140,04 | 1,54 | 84,73 / 115,62 | 10,67 |
| Stress | 121,61 / 143,35 | 5,70 | 231,70 / 263,20 | 13,08 |
| Spike | 130,55 / 144,41 | 4,25 | 189,75 / 217,26 | 10,95 |
| Soak retest | 122,11 / 144,18 | 3,79 | 242,61 / 283,68 | 15,15 |

CPU là phần trăm tổng 16 logical processors theo delta process CPU/time; một thread bận có thể chỉ chiếm khoảng 6,25% tổng. Đây là peak quan sát theo collector, không chứng minh mọi thread còn dư. Không suy memory leak từ working set; lượt Soak chỉ đo 12 phút steady-state, chưa chứng minh endurance nhiều giờ.

WAL peak lần lượt **4.128.272 / 4.136.512 / 4.136.512 / 4.152.992 bytes**, SHM 32.768 bytes. Collector ghi DB/WAL/SHM size, không đo trực tiếp thời gian checkpoint hay disk IOPS; giữ cơ chế auto-checkpoint hiện có, không checkpoint cưỡng bức trong measurement. Snapshot dùng SQLite backup API. Log cache được lưu cùng run; không có metric cache theo từng request trong k6 để phân rã đóng góp latency.

[Monitoring continuity](../evidence/optimization/monitoring-continuity.json) xác nhận max gap bốn lượt hợp lệ **1,166 / 1,251 / 1,153 / 1,206s**. Monitoring cùng máy nên vẫn có overhead và tranh chấp tài nguyên với generator/backend.

## Soak đầu bị gián đoạn và retest

Lượt `optimized-soak-20261130` có gap từ **08:55:46,173Z đến 08:57:54,454Z** (15:55:46–15:57:54 UTC+7), sau đó xuất hiện EOF/reset. Backend PID không đổi; chưa có bằng chứng đủ xác nhận sleep hay backend crash. Native exit 99, **47 HTTP failures / 134.486 HTTP**, **2.387 dropped iterations**, purchase completion **13.420 / 13.467**. Không xóa hoặc trộn lượt này với retest.

[interruption.json](../evidence/optimization/interruption.json) và [interrupted-run.json](../results/optimized-soak-20261130/interrupted-run.json) lưu quan sát, counters, snapshot và lý do loại khỏi so sánh endurance. Native dashboard, console, monitoring và toàn bộ raw vẫn được lưu.

Retest dùng backend reset sạch, cùng profile/dataset/VU/SLO; thêm yêu cầu tạm thời `ES_SYSTEM_REQUIRED` có thời hạn để tránh idle sleep. Không đổi power plan. Retest không có gap lớn, exit 0 và đủ 14.400 starts trong measurement 720s. Đây là khác biệt môi trường được công khai, không chứng minh nguyên nhân sự cố cũ.

## Artifact và tái lập

| Scenario | Native k6 dashboard | Báo cáo phân tích | Raw / kiểm chứng |
|---|---|---|---|
| Load B | [HTML](../results/optimized-load-20261130/k6-dashboard.html) | [report](../results/optimized-load-20261130/report/index.html) | [gzip](../results/optimized-load-20261130/raw.ndjson.gz), [verification](../results/optimized-load-20261130/verification.json) |
| Stress B | [HTML](../results/optimized-stress-20261130/k6-dashboard.html) | [report](../results/optimized-stress-20261130/report/index.html) | [gzip](../results/optimized-stress-20261130/raw.ndjson.gz), [verification](../results/optimized-stress-20261130/verification.json) |
| Spike B | [HTML](../results/optimized-spike-20261130/k6-dashboard.html) | [report](../results/optimized-spike-20261130/report/index.html) | [gzip](../results/optimized-spike-20261130/raw.ndjson.gz), [verification](../results/optimized-spike-20261130/verification.json) |
| Soak B retest | [HTML](../results/optimized-soak-retest-20261130/k6-dashboard.html) | [report](../results/optimized-soak-retest-20261130/report/index.html) | [gzip](../results/optimized-soak-retest-20261130/raw.ndjson.gz), [verification](../results/optimized-soak-retest-20261130/verification.json) |
| Soak bị gián đoạn | [HTML](../results/optimized-soak-20261130/k6-dashboard.html) | [diagnostic](../results/optimized-soak-20261130/interrupted-run.json) | [gzip](../results/optimized-soak-20261130/raw.ndjson.gz) |

Mỗi thư mục có metadata/options, summary/exit code, console/stderr, monitoring, backend log, snapshot và dashboard events. Bốn dashboard hợp lệ đã đối chiếu stop event và counters với native summary. Raw gzip được giải nén và kiểm tra SHA256 bằng raw gốc; raw gốc vẫn giữ cục bộ và được ignore trong Git. [Manifest artifact](../evidence/optimization/artifact-manifest.json) ghi hash các file bàn giao. Không mở browser hoặc chụp ảnh.

Để tái tạo source B: checkout A trong clone SUT rồi `git apply` patch (hoặc checkout commit B cục bộ). Cài dependency theo SUT; khởi động bằng `performance/tools/Start-Sut.ps1` với session mới. Chạy `Invoke-OptimizedRun.ps1 -SessionFile <session.json> -Kind <load|stress|spike|soak> -RunId <id-mới>`, snapshot bằng `phase1_data.py snapshot`, dừng/reset giữa các scenario. Runner từ chối ghi đè thư mục cũ. `Invoke-OptimizationSuite.ps1` và `Invoke-OptimizationSoakRetest.ps1` là recipe chính xác theo tên/ngày của phiên này, không chạy lại nguyên xi khi các output đã tồn tại.

`report_optimization.py` xử lý bốn run đã hoàn tất, giữ raw/exit code, kiểm tra archive, gọi summarizer/verifier và xuất comparison; không phát tải hoặc đổi SUT. Khi chỉ có gzip, giải nén về `raw.ndjson` trước khi chạy lại công cụ phân tích. Trong metadata, `script_revision` là commit bài tập trước khi runner mới được commit; `input_sha256` là căn cứ chính xác cho workload/profile/data đã chạy. Thay đổi console label runner sau run không thay workload.

Backend bàn giao đang chạy B tại `http://127.0.0.1:3000`, session `performance/runtime/optimized-ready-20261130/session.json`, với dữ liệu sạch 5 products/3 categories/2 seed users/0 orders. Không restore dữ liệu formal run vào backend đang phục vụ; snapshot đã lưu riêng.

## Giới hạn và việc chưa kết luận

Đây là một bộ B so với A lịch sử, không random hóa hoặc lặp nhiều cặp A/B cùng thời điểm. Hiệu quả quan sát thuộc **toàn bộ gói**, gồm cả sửa giỏ; không quy phần trăm riêng cho index/WAL/cache. Catalog chỉ 5 sản phẩm và không có workload ghi catalog trong formal runs; invalidation được kiểm tra chức năng riêng. Chưa đo capacity trên 40/s, soak nhiều giờ, profiling GC/DB checkpoint, hoặc hiệu năng search/lockout. Chưa xác nhận recovery tương đối của Spike. Các giới hạn này được giữ nguyên khi kết luận hoàn tất thực thi kế hoạch.
