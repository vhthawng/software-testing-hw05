# Phase 4 — Calibration và chọn mức Load

**HOÀN THÀNH** ngày 29/11/2026, Asia/Bangkok. Chọn **L = 5 workflow/giây** cho Phase 5. Đây là mức tải khởi điểm trong các mức đã thử; chưa phải capacity tối đa hoặc endurance threshold.

## Cấu hình thực thi

- SUT revision: `85af3ba875c88283615e22cb108f13e2fccaf0e9`. Backend Phase 3 đã được snapshot/dừng, sau đó khởi động lại để seed baseline sạch.
- Run: `calibration-20261129-2340`; entrypoint `performance/scripts/calibration.js`; backend PID 2368.
- Open model, preAllocatedVUs 32, maxVUs 64, request timeout 5s, gracefulStop 30s; think-time trung bình 4s/workflow với jitter ±20% như smoke.
- Profile 420s: 1/s 120s, ramp 1→2 trong 30s, 2/s 120s, ramp 2→5 trong 30s, 5/s 120s.
- CSV 2.000 khách hàng, không quay vòng. Hash input, mốc thời gian và options lưu cùng raw.
- Thêm threshold dropped_iterations count==0 cho calibration **trước chạy** để có số đếm native rõ ràng; giữ nguyên các ngưỡng lỗi nghiệp vụ.

## Kết quả từng plateau

| Mục tiêu workflow/s | Workflow bắt đầu | Bắt đầu thực /s | HTTP RPS | Read p95 ms | Write p95 ms | Workflow p95 ms | Purchase completion | HTTP lỗi | Đủ điều kiện Load |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 119 | 0.992 | 9.767 | 3.319 | 20.332 | 4451.75 | 100% | 0% | Có |
| 2 | 240 | 2.000 | 20.033 | 2.959 | 18.941 | 4395.05 | 100% | 0% | Có |
| 5 | 600 | 5.000 | 49.942 | 7.918 | 19.632 | 4397.90 | 100% | 0% | Có |

Mỗi plateau giữ 120s. Kiểm tra p95 từng endpoint ngoài nhóm read/write để tránh endpoint chậm bị che. Gate: read p95 ≤300ms, write p95 ≤800ms, HTTP p99 ≤1500ms, workflow p95 ≤8s, HTTP error ≤1%, purchase completion ≥99%, không drop/lỗi script/data/safety stop. Tải khởi tạo cho phép sai khác biên lập lịch trong 1%; mức 2 và 5 đạt đúng số lượt khởi tạo mục tiêu.

HTTP phase tag được chọn lúc bắt đầu request; kết quả workflow được tag lúc hoàn tất. HTTP RPS/TPS trong phase chịu ảnh hưởng pipeline ở ranh giới. Kiểm tra achieved arrival rate bằng số workflow bắt đầu/120s, không bằng số đơn hoàn tất.

## Toàn run và correctness

- Workflow bắt đầu / iteration / đơn đã xác minh: **1109/1109/1109**. HTTP request: **11090**.
- HTTP lỗi **0**, dropped **0**, script/data error **0/0**. Check đạt **37706/38815**.
- Purchase completion **100%**; business correctness **0%**, do **1109 lần cart_not_cleared** đã biết từ Phase 3.
- k6 exit **99**, chỉ business_correct_rate thất bại. Không bỏ assertion hoặc thay threshold sau chạy để làm kết quả xanh.
- 1.110 workflow là dự kiến theo diện tích profile; thực tế khởi tạo 1.109. Giữ nguyên số thực tế. Native dropped counter là 0, toàn bộ lượt khởi tạo có kết quả và iteration hoàn tất; không có bằng chứng mất raw hoặc ngắt iteration.

## Tài nguyên

- backend: working set đỉnh **108.27 MiB**; private bytes đỉnh **139.36 MiB**; CPU đỉnh chuẩn hóa trên 16 logical processors **1.64%**.
- k6: working set đỉnh **54.36 MiB**; private bytes đỉnh **85.94 MiB**; CPU đỉnh chuẩn hóa trên 16 logical processors **4.16%**.
- VU đỉnh ghi nhận: **22**, trần 64; available RAM thấp nhất **1270.15 MiB**.
- Monitoring khoảng 1s, RAM khả dụng cập nhật mỗi 5 vòng. Guard: RAM <768MiB/15s; private bytes >1,5GiB/30s; backend chết; deadline 465s. Không guard nào kích hoạt.
- Guard HTTP failure >50%/30s chưa được runner này triển khai; run được theo dõi và raw xác nhận HTTP error 0. Cần hoàn thiện guard điều phối trước Stress/Spike, không coi tính năng chưa có là đã hoạt động.
- CPU tổng thấp không loại trừ nghẽn một thread; dữ liệu hai phút không chứng minh ổn định dài hạn.

## Chốt Phase 5 và bằng chứng

- `performance/config/calibration-result.json` lưu mức **BASE_RATE=5**, khoảng 50 HTTP RPS danh nghĩa khi đủ 10 request/workflow. Giữ Load 11 phút, preAllocatedVUs 64/maxVUs 128 theo plan để có headroom.
- Kết quả lựa chọn chỉ áp dụng hiệu năng/chuỗi mua hàng, không phải pass toàn bộ nghiệp vụ. BUG-001 vẫn còn.
- Chưa chạy Phase 5. Trước Load cần snapshot rồi reset backend, dùng load.csv; không xem database sau calibration là baseline sạch.
- Backend giữ chạy tại port 3000; k6 đã thoát. Không sửa source SUT.
- [HTML report](../results/calibration-20261129-2340/report/index.html), [raw](../results/calibration-20261129-2340/raw.ndjson), [summary](../results/calibration-20261129-2340/summary.json), [analysis](../results/calibration-20261129-2340/analysis.json), [monitoring](../results/calibration-20261129-2340/monitoring.csv).
- Environment, dataset validation, snapshot sau run và manifest checksum nằm trong `evidence/phase4/`.
- Các percentile nhóm read/write tính lại từ raw đã khớp native k6. 13 kiểm tra logic/profile được chạy lại **sau measurement**. Selector được thử trên fixture tạm cho các trường hợp chọn 5, hạ về 2, từ chối drops và unfinished workflow; số fixture không trộn vào kết quả SUT.
