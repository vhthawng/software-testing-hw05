# Phase 5 — Load test

Đã thực thi đủ lịch Load ngày **30/11/2026**, Asia/Bangkok. **Hiệu năng đạt các ngưỡng đã đặt trong khoảng measurement; toàn bộ test vẫn FAIL nghiệp vụ**, k6 exit **99**, vì checkout chưa xóa giỏ hàng (BUG-001). Không sửa SUT, bỏ assertion hoặc đổi threshold để làm kết quả pass.

## Môi trường và dữ liệu

- Run ID: `load-20261130-0008`. Thời gian process theo metadata: **00:03:31.865–00:14:33.078 +07:00**. Run ID là định danh; metadata là nguồn thời gian thực thi.
- SUT revision: `85af3ba875c88283615e22cb108f13e2fccaf0e9`. Script/workflow nền từ commit `c0484cd`; hash input thực tế lưu trong `run-metadata.json` và được kiểm tra lại sau chạy.
- Backend Node **v24.20.0**, k6 **v2.2.0** trên cùng máy Windows, **16 logical processors**, RAM vật lý khoảng **7,35 GiB**. Backend PID **10140**, localhost port **3000**.
- Đã snapshot/dừng backend calibration, sau đó khởi động mới qua `Start-Sut.ps1`. Mỗi startup SUT tự drop/reseed bảng; dữ liệu calibration không dùng làm baseline Load. Snapshot trước restart nằm trong runtime của phiên SUT.
- Bộ Load có **5.000 khách hàng duy nhất**, mỗi iteration dùng một dòng CSV, không quay vòng. Thực tế đã dùng **3.029 khách hàng mới**.
- Catalog có **5 sản phẩm, 3 danh mục**. Mỗi workflow mua quantity **1**, không coupon. Phân bổ sản phẩm theo CSV đã dùng: ID 1–4 mỗi sản phẩm **606 lượt**, ID 5 **605 lượt**. Đây là phân bổ đầu vào; bảng orders của SUT không lưu line items.
- Luồng có 10 HTTP request: đăng ký, đăng nhập, danh mục, danh sách sản phẩm, chi tiết, thêm giỏ, xem giỏ trước checkout, checkout, lịch sử đơn, xem giỏ sau checkout. Token/order ID/giá/owner/address được tương quan và kiểm tra từ response thật.

## Lịch tải thực thi

Open model `ramping-arrival-rate`, `BASE_RATE=5` đã chọn từ calibration; `preAllocatedVUs=64`, `maxVUs=128`, timeout **5s**, graceful stop **30s**. Think-time tổng trung bình **4s/workflow**, jitter ±20% như các phase trước.

| Phase | Thời lượng | Lịch khởi tạo | Workflow bắt đầu thực | HTTP request | Purchase hoàn tất trong phase |
| --- | ---: | --- | ---: | ---: | ---: |
| Ramp-up | 60s | 1 → 5 workflow/s | 179 | 1.681 | 159 |
| Warm-up | 60s | 5 workflow/s | 300 | 3.000 | 301 |
| Measurement | 480s | 5 workflow/s | 2.400 | 23.995 | 2.399 |
| Ramp-down | 60s | 5 → 0 workflow/s | 150 | 1.614 | 170 |
| Tổng | 660s | | **3.029** | **30.290** | **3.029** |

Diện tích lịch tải danh nghĩa là 3.030 workflow. Thực tế khởi tạo 3.029; native dropped_iterations **0**, mọi lượt đã khởi tạo đều hoàn tất. Sai khác một lượt ở biên lịch được giữ nguyên trong kết quả.

HTTP phase tag được gán lúc bắt đầu request; kết quả/counter purchase được gán lúc hoàn tất workflow. Vì vậy 2.400 lượt bắt đầu trong measurement và 2.399 purchase hoàn tất trong measurement là hai population khác nhau ở ranh giới; không phải một purchase bị mất. Tương tự, 23.995 request là số đo thật, không thay bằng 24.000 danh nghĩa. Native iterations/script/data error không có phase tag nên chỉ báo số đếm ở phạm vi toàn run.

## Kết quả chính trong tám phút measurement

| Chỉ số | Giá trị thực | Tiêu chí | Kết quả |
| --- | ---: | --- | --- |
| Workflow bắt đầu / giây | **5,000** | Khoảng 5/s, sai khác ≤1% | Đạt |
| HTTP RPS | **49,990** | Quan sát tải thực; danh nghĩa khoảng 50 | Đạt tải dự kiến |
| Purchase TPS | **4,998** | Purchase hoàn tất trong cửa sổ /480s | Quan sát |
| HTTP failure | **0/23.995 (0%)** | ≤1% | Đạt |
| Purchase completion | **2.399/2.399 (100%)** | ≥99% | Đạt |
| Read p95 | **7,835 ms**, n=14.397 | ≤300 ms | Đạt |
| Write p95 | **19,416 ms**, n=9.598 | ≤800 ms | Đạt |
| HTTP p99 | **22,050 ms**, n=23.995 | ≤1.500 ms | Đạt |
| Workflow p95 có think-time | **4.428,1 ms**, n=2.399 | ≤8.000 ms | Đạt |
| Workflow active p95, trừ think-time | **71 ms**, n=2.399 | Quan sát | |
| Business correctness | **0/2.399 (0%)** | 100% | **Không đạt** |

Percentile tính trực tiếp trên toàn bộ mẫu duration gốc đúng phase, gồm cả response lỗi nếu có; không trung bình các percentile. Read/write p95 đã đối chiếu với native k6 summary. Các endpoint đều có trên 2.000 mẫu, nhưng một run vẫn chưa cho biết độ biến thiên giữa các lần chạy.

| Endpoint | n | p50 ms | p95 ms | p99 ms |
| --- | ---: | ---: | ---: | ---: |
| POST /api/register | 2.400 | 12,466 | 21,231 | 25,945 |
| POST /api/login | 2.400 | 2,639 | 11,266 | 17,886 |
| GET /api/categories | 2.400 | 1,839 | 9,226 | 16,168 |
| GET /api/products | 2.400 | 1,465 | 2,716 | 12,535 |
| GET /api/products/:id | 2.400 | 1,859 | 9,623 | 15,961 |
| POST /api/cart | 2.399 | 1,651 | 2,465 | 3,457 |
| GET /api/cart before | 2.399 | 1,129 | 2,041 | 3,453 |
| POST /api/checkout | 2.399 | 13,021 | 22,256 | 27,138 |
| GET /api/orders/my-orders | 2.399 | 2,047 | 12,004 | 15,310 |
| GET /api/cart after | 2.399 | 1,116 | 2,148 | 4,889 |

Checkout có p95 cao nhất trong các endpoint, **22,256ms**, vẫn dưới ngưỡng write 800ms. Không suy ra nguyên nhân nghẽn hoặc capacity tối đa từ thứ tự này.

## Kết quả toàn run và đối chiếu database

- Workflow bắt đầu = iterations hoàn tất = purchase đã xác minh = **3.029**. HTTP request **30.290**, HTTP lỗi **0**, dropped **0**, script/data error **0/0**.
- Checks đạt **102.986/106.015**, khoảng **97,14%**. Có đúng **3.029** failure `cart_after: cart_not_cleared`; business correctness **0%**. Threshold native duy nhất thất bại: `business_correct_rate: rate==1`.
- Snapshot SQLite sau chạy đạt `integrity_check=ok`: **3.031 users** (2 seed + 3.029 mới), **3.029 orders**, 5 products, 3 categories.
- Đã đối chiếu từng email CSV đã dùng: mỗi người có đúng một user và một order, đúng tổng tiền theo giá sản phẩm × quantity và đúng địa chỉ checkout. Đã xác minh **3.029/3.029** order trong snapshot.
- Database chỉ lưu tổng tiền/địa chỉ đơn, không lưu line items hoặc giỏ in-memory. Kết luận giỏ chưa xóa dựa trên HTTP assertion, không suy từ snapshot.

## Tài nguyên và giới hạn

- Backend working set đỉnh **166,04 MiB**, private bytes đỉnh **209,26 MiB**, CPU mẫu đỉnh **1,84%** trên tổng 16 logical processors.
- k6 working set đỉnh **81,87 MiB**, private bytes đỉnh **112,99 MiB**, CPU mẫu đỉnh **7,89%** trên tổng 16 logical processors.
- VU đỉnh ghi nhận **22**, trần cấu hình 128; available RAM thấp nhất **916,75 MiB**. Có **638 mẫu/process**, xấp xỉ 1s/mẫu; RAM khả dụng cập nhật khoảng 5s. Các đỉnh giữa mẫu có thể bị bỏ lỡ.
- Guard đang có: available RAM <768MiB trong 15s; private bytes >1,5GiB trong 30s; backend chết; deadline 705s. **Không guard nào kích hoạt**. Guard HTTP failure >50%/30s chưa được runner triển khai; cần hoàn thiện trước Stress/Spike. Không coi tính năng chưa có là đã hoạt động.
- SUT và generator dùng chung máy; audit watcher, kiểm tra file/process và soạn mã report vẫn hoạt động. Không chạy phân tích raw hoặc bộ unit test trong measurement. Firefox không được mở thành công; bộ xem tài nguyên đã dừng theo yêu cầu bỏ ảnh.
- CPU tổng thấp không loại trừ nghẽn một thread. Kết quả xác nhận tải 5 workflow/s trong tám phút quan sát này; chưa chứng minh capacity tối đa, khả năng chịu spike hoặc ổn định dài hạn.

## Artifact, kiểm tra và tái lập

- [Run Summary HTML](../results/load-20261130-0008/report/index.html), [dashboard k6 xuất ra file](../evidence/phase5/k6-dashboard.html), [native summary](../results/load-20261130-0008/summary.json), [phân tích](../results/load-20261130-0008/analysis.json).
- [Full raw NDJSON nén lossless](../results/load-20261130-0008/raw.ndjson.gz), [console](../results/load-20261130-0008/console.log), [stderr](../results/load-20261130-0008/stderr.log), [monitoring CSV](../results/load-20261130-0008/monitoring.csv), [effective options](../results/load-20261130-0008/effective-options.json), [metadata](../results/load-20261130-0008/run-metadata.json).
- Raw gốc **121.597.371 bytes** được giữ tại local `results/load-20261130-0008/raw.ndjson`; bản gzip lưu trong Git **3.951.662 bytes**, chứa đầy đủ raw gốc. Đã giải nén kiểm tra SHA256 khớp `4ce6d4b05906249f835050b1d8eed9f9a7e9d98764ec96297e623bbbd366c98b`. Không cắt mẫu hoặc sửa bytes raw.
- [Snapshot cuối run](../evidence/phase5/snapshots/after-load.sqlite), [database summary](../evidence/phase5/final-database-summary.json), [verification](../evidence/phase5/verification.json), [môi trường](../evidence/phase5/environment.json), [checksum manifest](../evidence/phase5/artifact-manifest.json).
- **13/13** kiểm tra logic/profile đạt sau khi measurement kết thúc. PowerShell runner đã parse không lỗi. Counts/rates và p95 read/write độc lập từ raw khớp native k6; hashes input không đổi. Report HTML đã kiểm tra cấu trúc/liên kết cục bộ; không kiểm tra trực quan bằng trình duyệt.
- Theo yêu cầu mới của người dùng, **không chụp ảnh**; bằng chứng giao ở dạng file báo cáo/log.

Chạy lại phải snapshot rồi dùng backend mới để tránh trùng email; dùng RunId mới, không ghi đè run này. Ví dụ sau khi đã có SUT session mới:

```powershell
$env:K6_WEB_DASHBOARD='true'
$env:K6_WEB_DASHBOARD_HOST='127.0.0.1'
$env:K6_WEB_DASHBOARD_PORT='5665'
$env:K6_WEB_DASHBOARD_EXPORT='<new-existing-evidence-directory>/k6-dashboard.html'
./performance/tools/Invoke-Load.ps1 -SessionFile '<new-session>/session.json' -RunId '<new-load-run-id>'
# Runner giữ exit code k6 trong exit-code.txt/run-metadata.json; luôn đọc hai file này.
```

Phân tích lại không phát tải:

```text
python -X utf8 performance/tools/summarize_load.py results/load-20261130-0008
python -X utf8 performance/tools/verify_load.py results/load-20261130-0008 evidence/phase5/snapshots/after-load.sqlite --output evidence/phase5/verification.json
```

MSSV chưa có nên vẫn dùng entrypoint kỹ thuật `performance/scripts/load.js`. Helper `name_test_plans.py` đã có để tạo wrapper tên chính thức khi bổ sung MSSV; chưa tự điền thông tin sinh viên.

Backend được giữ chạy ở port 3000, k6 đã thoát. **Chưa chạy Phase 6**. Phase 5 đã hoàn tất việc thực thi, đo đạc và báo cáo; BUG-001 vẫn mở.
