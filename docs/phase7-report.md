# Phase 7 — Spike test

Sinh viên: **Võ Hữu Thắng — 23120355**. Thực hiện ngày **30/11/2026, Asia/Bangkok**.

**Đã thực thi đủ lịch 6 phút 40 giây và xuất dashboard HTML gốc của k6.** Peak đặt 40 workflow/s phát thiếu tải, chạm 256 VU và vượt read SLO. Recovery đạt tiêu chí p95 HTTP tổng của plan sau khoảng 120 giây quan sát; correctness nghiệp vụ vẫn FAIL do BUG-001.

## Báo cáo và dashboard

- **[Dashboard HTML gốc của k6](../results/spike-20261130-phase7/k6-dashboard.html)** — export trực tiếp từ k6 trong run thật, không dựng lại từ summary. File 258.212 bytes, self-contained; có thể mở offline.
- [Timeline & Recovery HTML](../results/spike-20261130-phase7/report/index.html) — phân tích phase/cửa sổ recovery và biểu đồ CPU/RAM backend/k6 từ monitoring. CPU/RAM backend không tự xuất hiện trong native dashboard k6.
- [Dashboard verification](../evidence/phase7/dashboard-verification.json) — có stop event; counters cuối dashboard khớp native summary: 41.230 HTTP requests, 4.123 workflows/iterations/purchases, 76 drops.
- Native dashboard cập nhật **1s**, `PORT=-1`, `OPEN=false`; không mở browser, không screenshots, không dùng CLI đã bị Windows chặn. Lưu thêm dashboard-events.ndjson.gz để giữ event gốc.
- Native dashboard là góc nhìn aggregate/timeline; dùng native summary và raw analysis để đối chiếu threshold theo phase/operation. Percentile hiển thị trên dashboard có thể làm tròn; số chi tiết trong bảng dưới tính từ raw gốc.

## Cấu hình thực thi

- Run `spike-20261130-phase7`; entrypoint `performance/scripts/23120355_Spike_20261130.js`, re-export spike.js. Đây là named entrypoint thực sự được chạy; hashes wrapper/script/data lưu trong metadata.
- SUT revision `85af3ba875c88283615e22cb108f13e2fccaf0e9`, backend PID 3284, localhost:3000. Node v24.20.0, k6 v2.2.0; Windows host chung, 16 logical processors, RAM vật lý khoảng 7,35GiB.
- Đã snapshot/dừng backend Stress rồi khởi động mới, baseline seed 2 users, 5 products, 3 categories, 0 orders. Không sửa source SUT.
- Open model; preAllocatedVUs=maxVUs=256; request timeout 5s; gracefulStop 30s. CSV **6.000 khách hàng duy nhất**, không quay vòng; workflow giữ nguyên 10 HTTP requests, think-time trung bình 4s ±20%; một sản phẩm quantity 1/người, không coupon.
- Đã dùng 4.123 dòng CSV đầu: sản phẩm 1/2/3 mỗi loại 825 lượt, sản phẩm 4/5 mỗi loại 824. Đó là phân bố đầu vào; database không lưu line items.

| Phase | Thời lượng | Tải workflow/s |
|---|---:|---|
| Baseline | 120s | 5 |
| Spike-up | 5s | 5 → 40 |
| Peak | 60s | 40 |
| Spike-down | 5s | 40 → 5 |
| Recovery | 180s | 5 |
| Ramp-down | 30s | 5 → 0 |

Stress trước đó không crash hoặc chạm guard an toàn nên giữ đỉnh 40/s và 256 VU theo plan. Đã biết nguy cơ thiếu VU ở 40/s; không diễn giải run này là chứng nhận phát đủ 40/s hoặc capacity tối đa.

## Kết quả từng phase

Ngưỡng thực nghiệm giữ nguyên: read p95 ≤300ms; write p95 ≤800ms; HTTP p99 ≤1500ms; workflow p95 gồm think-time ≤8s; HTTP failure ≤1%; purchase completion ≥99%. Đây là proposal của plan, không phải SLO do đề cung cấp. Correctness mục tiêu 100%, đánh giá riêng.

| Phase | Starts | Achieved starts/s | HTTP requests | HTTP RPS | Purchase TPS | Read p95 ms | Write p95 ms | Workflow p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 599 | 4.992 | 5878 | 48.983 | 4.817 | 7.551 | 15.870 | 4426.30 |
| peak | 2324 | 38.733 | 22493 | 374.883 | 36.267 | 459.697 | 468.151 | 6986.25 |
| recovery | 900 | 5.000 | 9432 | 52.400 | 5.489 | 11.223 | 19.399 | 4833.55 |

- Peak: **2.324/2.400** lượt khởi tạo, **38,733 workflow/s**, **374,883 HTTP RPS**. Read p95 **459,698ms** vượt 300ms; write p95 **468,151ms** vẫn dưới 800ms. HTTP failure 0%, purchase completion 100% với các workflow đã chạy.
- Có **76 dropped iterations**, tất cả được phân loại xấp xỉ trong peak. VU đỉnh **256**. Drop đầu tiên khoảng **143,04s** sau workflow đầu tiên; k6 warning thiếu VU lúc **01:16:05 +07:00**.
- Bucket một giây đầu tiên sau khi spike bắt đầu có HTTP tổng p95 >300ms nằm ở khoảng **136s**. Đây là chỉ dấu timeline, không phải thời điểm chính xác một bottleneck xuất hiện; p95 bucket ít mẫu biến động và không đồng nhất với read SLO của cả phase.
- HTTP phase tag gán lúc request bắt đầu; counter purchase gán lúc workflow hoàn tất. HTTP RPS/TPS ở biên phase có pipeline fill/drain. Recovery 900 starts nhưng 988 purchases hoàn tất gồm backlog từ peak; không lấy purchase TPS làm arrival rate.

## Recovery: ba cửa sổ liên tiếp 30 giây

Plan ghi p95 ≤120% baseline mà không chỉ định operation, nên gate chính dùng **HTTP tổng** cùng population. Baseline HTTP tổng p95 **13,655ms**, ngưỡng recovery **16,386ms**. Kèm HTTP error ≤1%, purchase completion ≥99%, dropped=0.

Phân tích bổ sung so p95 read và write riêng với 120% baseline được giữ như **diagnostic**, không thêm vào gate chính hoặc thay đổi threshold native sau chạy. Gate chính và diagnostic đều được lưu trong analysis.json.

Cửa sổ lấy gốc từ workflow-start đầu tiên có phase recovery; HTTP dùng timestamp phát metric và lọc phase recovery. Gốc này ở khoảng 189,800s sau workflow đầu tiên; sai khác với mốc danh nghĩa do scheduling offset. Năm cửa sổ đầu là đủ 30s; cửa sổ thứ sáu được báo nhưng loại khỏi gate vì có thể thiếu một phần ở biên cuối. Thời gian hồi phục là thời điểm xác nhận đủ ba cửa sổ, không phải độ trễ phục hồi tức thời.

| Cửa sổ sau đầu recovery | HTTP p95 ms | HTTP lỗi | Purchase thành công | Dropped | Gate chính | Diagnostic read/write |
|---|---:|---:|---:|---:|---|---|
| 0–30s | 22.362 | 0/1939 | 240/240 | 0 | Không đạt / chưa đủ cửa sổ | Chưa đạt |
| 30–60s | 16.262 | 0/1494 | 148/148 | 0 | Đạt | Chưa đạt |
| 60–90s | 15.234 | 0/1507 | 151/151 | 0 | Đạt | Chưa đạt |
| 90–120s | 16.278 | 0/1502 | 152/152 | 0 | Đạt | Chưa đạt |
| 120–150s | 15.129 | 0/1493 | 148/148 | 0 | Đạt | Đạt |
| 150–180s | 13.145 | 0/1496 | 149/149 | 0 | Không đạt / chưa đủ cửa sổ | Đạt |

**Kết luận gate chính:** ba cửa sổ 30–60, 60–90, 90–120s đạt liên tiếp; xác nhận recovery sau khoảng **120s** từ đầu recovery quan sát. Cả phase recovery cũng đạt lại SLO tuyệt đối.

**Diagnostic chặt hơn:** read/write riêng chưa có ba cửa sổ liên tiếp cùng ≤120% baseline. Vì vậy không khẳng định mọi nhóm endpoint đã trở lại gần baseline theo tiêu chí này, dù HTTP tổng và SLO tuyệt đối đã đạt.

## Toàn run, correctness và snapshot

- Starts = iterations = purchases = **4123**; **41230 HTTP requests**, 0 HTTP failure, 0 script/data error. 4.123 starts +76 drops =4.199 so với 4.200 lượt danh nghĩa; giữ nguyên sai khác một lượt biên lập lịch.
- Checks **140182/144305**; business correctness 0%, **4.123 cart_not_cleared**. k6 exit **99**, native thresholds fail: read p95 tại peak và business_correct_rate. Không bỏ assertion hoặc nới ngưỡng.
- Snapshot SQLite integrity_check=ok: **4.125 users**, **4.123 orders**, 5 products, 3 categories. Từng email CSV đã dùng có đúng một user và một order, đúng tổng tiền/địa chỉ; input hashes không đổi. Giỏ in-memory được kiểm tra qua HTTP, không suy từ snapshot.
- `execution_complete=true`: mọi lượt đã khởi tạo đều có kết quả. `full_target_schedule_delivered=false`/`run_valid=false`: không phát đủ toàn lịch mục tiêu vì dropped, không có nghĩa raw hỏng hoặc toàn run vô giá trị.

## CPU/RAM và giới hạn

- backend: **388** mẫu; working set đỉnh **176.69 MiB**; private đỉnh **214.90 MiB**; CPU đỉnh mẫu **4.86%** trên tổng 16 logical processors.
- k6: **388** mẫu; working set đỉnh **191.77 MiB**; private đỉnh **221.77 MiB**; CPU đỉnh mẫu **13.05%** trên tổng 16 logical processors.
- RAM khả dụng thấp nhất **1591.66 MiB**. Theo dõi process khoảng 1s, free RAM khoảng 5s; có thể bỏ lỡ đỉnh giữa mẫu.
- Guard: free RAM <768MiB/15s; private process >1,5GiB/30s; backend chết; HTTP failure cửa sổ 30s >50% duy trì 30s sau khi cửa sổ đầu đủ dữ liệu; deadline 445s. Không guard nào kích hoạt.
- Backend/k6/dashboard/raw guard/audit cùng máy. Chưa có profiling CPU thread/DB/I/O để xác định nguyên nhân chính; VU thiếu và latency cao phải được xét cùng nhau. CPU tổng thấp không loại trừ nghẽn một thread.
- Spike và Stress khác hình dạng tải, thời lượng peak, dung lượng database tích lũy và dashboard overhead. Không quy chênh lệch percentile giữa hai run chỉ cho tốc độ tăng tải.

## Artifact và kiểm tra

- [Native summary](../results/spike-20261130-phase7/summary.json), [analysis](../results/spike-20261130-phase7/analysis.json), [raw gzip đầy đủ](../results/spike-20261130-phase7/raw.ndjson.gz), [monitoring](../results/spike-20261130-phase7/monitoring.csv).
- [Dashboard events gốc](../results/spike-20261130-phase7/dashboard-events.ndjson.gz), [console](../results/spike-20261130-phase7/console.log), [stderr](../results/spike-20261130-phase7/stderr.log), [metadata](../results/spike-20261130-phase7/run-metadata.json), [effective options](../results/spike-20261130-phase7/effective-options.json).
- [Snapshot](../evidence/phase7/snapshots/after-spike.sqlite), [DB verification](../evidence/phase7/verification.json), [environment](../evidence/phase7/environment.json), [checksum manifest](../evidence/phase7/artifact-manifest.json).
- Raw gốc **163.681.893 bytes** giữ tại local; gzip **4.800.236 bytes** lưu Git. Đã giải nén đối chiếu SHA256, không cắt/sửa raw. Counters/rates từ raw và read/write p95 baseline/peak/recovery khớp native summary.
- **13/13** kiểm tra workflow/profile đạt sau run. Preflight dashboard dùng fixture 5s không HTTP, tách khỏi dữ liệu SUT và giữ trong runtime; không trộn fixture vào báo cáo thật. HTML/links/SVG được kiểm tra cấu trúc; không kiểm tra trực quan bằng browser.

Tái lập: snapshot rồi khởi động session backend mới, dùng RunId mới. Runner tự bật dashboard export/record, chu kỳ 1s, không browser:

```powershell
./performance/tools/Invoke-Spike.ps1 -SessionFile '<new-session>/session.json' -RunId '<new-spike-run-id>'
```

Phân tích lại không phát tải:

```text
python -X utf8 performance/tools/summarize_spike.py results/spike-20261130-phase7
python -X utf8 performance/tools/verify_spike.py results/spike-20261130-phase7 evidence/phase7/snapshots/after-spike.sqlite --output evidence/phase7/verification.json
```

Backend giữ chạy tại port 3000; k6 và HTTP guard đã thoát. **Chưa chạy Phase 8**.
