# Phase 3 — Smoke test EShop thật và kiểm chứng chức năng nền

**HOÀN THÀNH PHASE 3**, ngày 29/11/2026, Asia/Bangkok. Chuỗi mua hàng chính hoạt động; smoke thất bại về correctness do một defect nghiệp vụ nền đã tái hiện. Không kết luận toàn bộ SUT đạt.

## Những gì đã khởi động

- Backend Node.js/Express + SQLite tại `http://127.0.0.1:3000`, PID 26200.
- k6 chạy một lượt smoke rồi thoát; không chạy frontend, admin, mobile, calibration hoặc tải lớn.
- Bộ thu monitoring lấy mẫu process backend/k6 khoảng 0,5 giây một lần.
- Session backend: `performance/runtime/phase3-smoke-20261129-232147/session.json`.
- Startup đã lưu snapshot trước khi SUT tự drop/seed database.

Backend được giữ chạy khi bàn giao. Nếu cần reset cho Phase 4, lưu snapshot rồi stop/start bằng công cụ Phase 1; không restart trong một run.

## Cấu hình đã thực thi

| Mục | Giá trị |
| --- | --- |
| Run ID | smoke-20261129-2323 |
| SUT revision | 85af3ba875c88283615e22cb108f13e2fccaf0e9 |
| Workflow/script revision | 366c5485d74de785b9ba49ac82408d53618bac9a |
| Entry point | performance/scripts/smoke.js |
| VU / iteration | 1 / 5 |
| Khách hàng | 5 dòng đầu smoke.csv, email riêng |
| Sản phẩm | ID 1–5, mỗi sản phẩm được mua một lần, quantity 1 |
| Think-time | Khoảng 4 giây/workflow, jitter ±20% |
| Request timeout | 5 giây |
| Giới hạn scenario | 2 phút; gracefulStop 30 giây |
| Bắt đầu process window UTC | 2026-11-29T16:23:04.7549439Z |
| Kết thúc process window UTC | 2026-11-29T16:23:24.8445574Z |
| Process window | 20,089614 giây |
| k6 testRunDuration | 19,8348258 giây |
| k6 exit code | **99 — threshold failure, giữ nguyên** |

## Kết quả từ raw, đã đối chiếu summary gốc

| Chỉ số | Quan sát |
| --- | ---: |
| Workflow bắt đầu / iteration hoàn tất | 5 / 5 |
| Đơn tạo và xác minh thành công | 5/5, **100%** |
| Tổng HTTP request | **50** |
| HTTP failure | **0/50, 0%** |
| Check thành công | **170/175, 97,142857%** |
| Business correctness | **0/5, 0%** |
| Script errors / dataset errors | 0 / 0 |
| Lỗi assertion | 5 × cart_after / cart_not_cleared |
| HTTP latency trung bình | 4,804254 ms |
| HTTP p95 / p99 | 15,414215 / 25,713409 ms |
| Workflow trung bình, gồm think-time | 3.966,4 ms |
| Workflow p95, gồm think-time | 4.493,6 ms |
| Workflow active trung bình | 51,8 ms |
| Working set đỉnh backend được lấy mẫu | 64.425.984 byte, khoảng 61,44 MiB |
| Working set đỉnh k6 được lấy mẫu | 32.940.032 byte, khoảng 31,41 MiB |

Request đi hết cả 10 bước trong từng iteration. Token/user/product/cart/order correlation đều vượt qua các assertion tương ứng. Năm check thất bại đều là giỏ không rỗng sau checkout. Không tắt assertion hoặc nới threshold để biến run thành pass.

RPS tính trên process window là khoảng 2,489 và purchase TPS khoảng 0,249. Đây là một VU có think-time, không phải tải mục tiêu của Load; không dùng các số này làm capacity hoặc endurance threshold. Mỗi endpoint chỉ có 5 mẫu nên các tail percentile chỉ có giá trị mô tả lượt smoke.

## Defect nghiệp vụ nền

1. [BUG-001 — Giỏ không được xóa sau checkout](issues/BUG-001-cart-not-cleared.md): tái hiện 5/5 workflow. Order tạo thành công nhưng giỏ vẫn chứa sản phẩm.
2. [BUG-002 — Login lockout sai số lần và thời gian](issues/BUG-002-login-lockout-policy.md): probe bằng tài khoản riêng; sai hai lần đã khóa, sau 31 giây vẫn khóa, sau 181 giây mở. DB ghi bộ đếm tăng 2 mỗi lần và locked_until khoảng 180 giây.

Probe lockout và một lượt đọc witness giỏ/đơn chạy **sau smoke**, có file evidence riêng. Chúng không nằm trong HTTP request count/rate của k6. Token/password không được ghi vào probe-results.json. Probe dùng dữ liệu giả lập nhưng request được gửi đến EShop thật; không phải fixture của Phase 2.

Các issue hiện là báo cáo local, chưa publish lên GitHub và chưa có screenshot. Khi hoàn thiện hồ sơ nộp cần bổ sung bằng chứng hình ảnh/issue theo yêu cầu đề; raw JSON không được trình bày là screenshot.

## Artifact

Run thật nằm trong `results/smoke-20261129-2323/`:

- [Raw NDJSON đầy đủ](../results/smoke-20261129-2323/raw.ndjson).
- [Summary nguyên gốc k6](../results/smoke-20261129-2323/summary.json).
- [Phân tích tính lại từ raw](../results/smoke-20261129-2323/analysis.json).
- [HTML report](../results/smoke-20261129-2323/report/index.html).
- [Monitoring process](../results/smoke-20261129-2323/monitoring.csv).
- [Metadata và version/hash](../results/smoke-20261129-2323/run-metadata.json).
- Console, stderr, exit-code.txt và effective-options.json cùng thư mục.

Evidence bổ sung ở `evidence/phase3/`: environment, functional-probes, snapshot sau toàn phase, database summary và manifest checksum. Snapshot sau toàn phase gồm cả tài khoản probe; không gọi nó là snapshot đúng khoảnh khắc kết thúc k6.

## Điều kiện kết thúc phase

- Chuỗi mua hàng chính đã chạy được bằng script trên SUT thật.
- Đủ mẫu cho 5 workflow và 50 request; số liệu độc lập khớp summary k6.
- Không có lỗi script/data cần sửa trước khi tăng tải.
- Defect nền đã được tách khỏi lỗi HTTP/hiệu năng, có bước tái hiện.
- Không sửa code SUT, không bỏ check lỗi nền.

**Bước tiếp theo: Phase 4 — Calibration.** Có thể đo hiệu năng chuỗi mua hàng trong khi giữ defect đã biết và báo cáo correctness riêng; kết quả không được diễn giải là toàn bộ nghiệp vụ đúng. Phải chuẩn bị baseline mới theo quy trình snapshot/reset trước calibration; chưa thực thi phase đó trong lượt này.
