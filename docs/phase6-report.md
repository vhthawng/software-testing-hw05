# Phase 6 — Stress test

Đã thực hiện đủ lịch **690 giây (11 phút 30 giây)** ngày **30/11/2026, Asia/Bangkok**. **Mức cao nhất đã đo đạt các tiêu chí hiệu năng và phát đủ tải là 20 workflow/s**. Bậc đặt 40 workflow/s vượt SLO read và chạm trần VU. Recovery đạt lại SLO. Toàn test vẫn FAIL nghiệp vụ vì BUG-001; không sửa SUT hay nới threshold.

## Cấu hình và phạm vi

- Run `stress-20261130-phase6`; localhost:3000; Node v24.20.0, k6 v2.2.0. SUT revision `85af3ba875c88283615e22cb108f13e2fccaf0e9`; script revision nền `5185d91`.
- Backend Load đã snapshot/dừng; khởi động mới để seed baseline 2 users, 5 products, 3 categories, 0 orders. Backend Stress PID 23180. Source SUT không đổi.
- Open model; preAllocatedVUs=maxVUs=256; request timeout 5s; gracefulStop 30s; cùng workflow 10 request và think-time trung bình 4s ±20% như Load.
- Dataset stress.csv: 15.000 khách hàng duy nhất, một dòng/iteration, không quay vòng; mỗi người mua một sản phẩm quantity 1, không coupon. Đã dùng 11.240 dòng đầu, mỗi sản phẩm ID 1–5 được gán 2.248 lượt. Không có 15.000 người đồng thời.
- Lịch: baseline 5/s 60s; ramp 5→10 30s; 10/s 120s; ramp 10→20 30s; 20/s 120s; ramp 20→40 30s; 40/s 120s; ramp 40→5 30s; recovery 5/s 120s; ramp 5→0 30s.
- Ngưỡng thực nghiệm từ plan, không phải SLO bắt buộc do đề cung cấp: read p95 ≤300ms, write p95 ≤800ms; HTTP p99 ≤1500ms; workflow p95 gồm think-time ≤8s; HTTP failure ≤1%; purchase completion ≥99%; phát đủ tải (sai số biên 1%) và không dropped ở bậc được công nhận. Correctness yêu cầu 100%, đánh giá riêng.
- Không chụp ảnh, không mở trình duyệt/dashboard theo yêu cầu. Report chính là **Endpoint × Load Stage Aggregate View**.

## Kết quả các bậc và recovery

| Phase | Mục tiêu /s | Bắt đầu | Thực đạt /s | HTTP RPS | Purchase TPS | Read p95 ms | Write p95 ms | Workflow p95 ms | Gate hiệu năng |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 5 | 299 | 4.983 | 48.050 | 4.667 | 9.043 | 19.803 | 4434.1 | Đạt |
| plateau_2x | 10 | 1200 | 10.000 | 99.942 | 9.992 | 11.915 | 18.903 | 4418.1 | Đạt |
| plateau_4x | 20 | 2400 | 20.000 | 199.858 | 19.958 | 21.484 | 26.188 | 4436.0 | Đạt |
| plateau_8x | 40 | 4454 | 37.117 | 368.975 | 36.500 | 576.603 | 613.058 | 7269.0 | Không đạt |
| recovery | 5 | 600 | 5.000 | 50.400 | 5.092 | 7.922 | 18.912 | 4436.0 | Đạt |

HTTP error 0%, purchase completion 100% trong các bậc trên. Counter purchase lấy lúc workflow kết thúc, HTTP phase lúc request bắt đầu; cohort ở biên khác nhau. Recovery TPS có thể cao hơn arrival rate vì hoàn tất workflow từ trước cửa sổ.

**Tại bậc đặt 40/s:** chỉ khởi tạo 4.454/4.800 workflow (37,117/s), HTTP RPS 368,975. Read p95 576,603ms vượt 300ms; write p95 613,058ms vẫn dưới 800ms. Có endpoint GET vượt p95 300ms, chi tiết trong HTML/analysis. Không gọi đây là phép đo phát đủ 40/s.

**Dropped iterations:** tổng 384; phân loại theo thời gian xấp xỉ 348 ở plateau_8x và 36 ở ramp_recovery. Phân loại dùng timestamp điểm drop so với workflow đầu tiên, có sai lệch mốc bắt đầu lập lịch; không thay thế phase tag cho HTTP/workflow. K6 cảnh báo thiếu VU lúc 00:43:17 +07:00 và ghi nhận đỉnh 256 VU. Thời lượng workflow tăng làm nhu cầu VU tăng; chưa đủ bằng chứng quy toàn bộ giới hạn cho riêng SUT hoặc riêng generator. Không tăng VU hoặc rate ngoài plan trong lượt này.

**Recovery ở 5/s:** đạt 600 starts/120s, không drop trong recovery, read p95 7,922ms, write p95 18,912ms. So với baseline lần lượt khoảng 87,61% và 95,50%; các gate SLO đều đạt lại. Đây là kết luận trên cửa sổ recovery gộp hai phút, không phải chứng nhận mọi khoảng nhỏ đã hồi phục hoặc áp dụng tiêu chí ba cửa sổ 30s của phase Spike.

**Kết luận giới hạn:** đã quan sát bậc 20/s phát đủ và đạt SLO; bậc tiếp theo đặt 40/s phát thiếu tải và vượt read SLO. Chưa xác định chính xác breakpoint giữa 20 và 40/s hay capacity tối đa. `execution_complete=true` nghĩa là thu đủ run; `full_target_schedule_delivered=false`/`run_valid=false` trong analysis nghĩa là không phát đủ toàn lịch mục tiêu do drops, không phải raw bị mất.

## Toàn run và correctness

- Starts / iterations / đơn xác minh: **11240/11240/11240**; **112400 HTTP request**, 0 HTTP error, 0 script/data error. Danh nghĩa 11.625 lượt; 11.240 khởi tạo +384 dropped =11.624; còn sai khác một lượt biên lịch như các run trước.
- Checks đạt **382160/393400**. Business correctness 0%; **11.240 cart_not_cleared**. k6 exit **99**, hai threshold native thất bại: read p95 tại plateau_8x và business_correct_rate. Giữ nguyên assertions.
- Snapshot SQLite integrity_check=ok: **11.242 users, 11.240 orders**. Đối chiếu từng email của 11.240 dòng CSV: đúng một user, một order, đúng địa chỉ và tổng tiền. Bảng orders không lưu line items; phân bố sản phẩm là đầu vào, lỗi giỏ được xác minh qua HTTP.

## Tài nguyên và an toàn

- backend: 670 mẫu; working set đỉnh **174.35 MiB**, private đỉnh **211.62 MiB**, CPU mẫu đỉnh **4.97%** trên 16 logical processors.
- k6: 670 mẫu; working set đỉnh **203.28 MiB**, private đỉnh **237.09 MiB**, CPU mẫu đỉnh **15.92%** trên 16 logical processors.
- Available RAM thấp nhất **1813.72 MiB**. Monitoring ~1s, free RAM ~5s; đỉnh giữa các mẫu có thể bị bỏ lỡ.
- Guards: free RAM <768MiB/15s; private process >1,5GiB/30s; backend chết; deadline 735s. HTTP guard đọc raw tăng dần, dùng cửa sổ 30s, yêu cầu tỷ lệ failure >50% duy trì 30s sau khi cửa sổ đầu đủ dữ liệu. Không guard nào kích hoạt; HTTP failure thực tế 0. Guard hoạt động như process phụ, có stderr riêng và stop signal.
- SUT, k6, raw HTTP guard và audit watcher dùng chung máy. CPU tổng thấp không loại trừ nghẽn một thread, SQLite hoặc I/O. Chưa có telemetry DB/GC chi tiết để khẳng định nguyên nhân. Snapshot/source inspection không thay thế profiling.

## Bằng chứng và kiểm tra

- [HTML endpoint × stage](../results/stress-20261130-phase6/report/index.html), [analysis](../results/stress-20261130-phase6/analysis.json), [native summary](../results/stress-20261130-phase6/summary.json).
- [Full raw gzip](../results/stress-20261130-phase6/raw.ndjson.gz), [monitoring](../results/stress-20261130-phase6/monitoring.csv), [console](../results/stress-20261130-phase6/console.log), [stderr](../results/stress-20261130-phase6/stderr.log), [metadata](../results/stress-20261130-phase6/run-metadata.json), [effective options](../results/stress-20261130-phase6/effective-options.json).
- [Verification](../evidence/phase6/verification.json), [snapshot](../evidence/phase6/snapshots/after-stress.sqlite), [environment](../evidence/phase6/environment.json), [checksum manifest](../evidence/phase6/artifact-manifest.json).
- Raw gốc 453.148.111 bytes được giữ local, bản gzip 13.189.855 bytes chứa đủ dữ liệu; đã giải nén và đối chiếu SHA256. Không sửa/cắt raw. Hash và kích thước trong raw-archive.json.
- Counters/rates từ raw khớp native; p95 read/write tại ba plateau khớp native. **13/13** kiểm tra workflow/profile đạt sau run; kiểm tra HTTP guard cho cửa sổ severe, đúng 50% và dữ liệu hết hạn đều đạt. Input hashes không đổi. HTML được kiểm tra cấu trúc/link, không kiểm tra trực quan bằng browser.
- MSSV chưa được cung cấp, vẫn dùng entrypoint kỹ thuật stress.js; helper đặt tên wrapper đã có, không tự điền MSSV.

## Tái lập

Snapshot rồi khởi động session backend mới trước khi chạy lại để tránh trùng email. Dùng RunId mới, không ghi đè run này:

```powershell
./performance/tools/Invoke-Stress.ps1 -SessionFile '<new-session>/session.json' -RunId '<new-stress-run-id>'
```

Phân tích không phát tải:

```text
python -X utf8 performance/tools/summarize_stress.py results/stress-20261130-phase6
python -X utf8 performance/tools/verify_stress.py results/stress-20261130-phase6 evidence/phase6/snapshots/after-stress.sqlite --output evidence/phase6/verification.json
```

Backend giữ chạy tại port 3000, k6 và HTTP guard đã thoát. **Chưa chạy Phase 7**.
