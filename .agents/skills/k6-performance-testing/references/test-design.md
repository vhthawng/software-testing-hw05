# Thiết kế phép thử

## Chọn câu hỏi và loại test

| Loại | Điều muốn biết | Thiết kế phù hợp |
| --- | --- | --- |
| Smoke | Script, dữ liệu và instrumentation có đúng? | Rất ít VU/iteration, thời gian ngắn, xác nhận nghiệp vụ |
| Load | SLO có đạt ở tải dự kiến? | Warm-up, tải đại diện và khoảng đo ổn định, sau đó giảm tải |
| Stress/capacity | Khi nào vượt SLO, quá tải và hồi phục ra sao? | Các bậc tăng với hold đủ đo, trần an toàn, khoảng hồi phục |
| Spike | Phản ứng và thời gian hồi phục khi tải đột biến? | Baseline, tăng nhanh, peak phù hợp sự kiện, giảm nhanh, quan sát hồi phục |
| Endurance/soak | Có suy giảm tích lũy ở tải duy trì? | Duy trì tải đã xác định, theo dõi bộ nhớ/GC, connection, queue và tốc độ tăng dữ liệu |
| Volume | Dung lượng dữ liệu ảnh hưởng thế nào? | Giữ workload so sánh được, thay đổi kích thước/phân bố dữ liệu nền; không chỉ tăng VU |
| Scalability | Thêm tài nguyên có cải thiện khả năng phục vụ? | Thay đổi tài nguyên có kiểm soát, so throughput ở cùng SLO và chi phí, chú ý bottleneck chung |

Không diễn giải một soak ngắn thành bằng chứng không có memory leak, hoặc một mức tải duy nhất thành giới hạn tối đa. Tăng độ dài dựa trên chu kỳ GC, hết hạn token, background job và hiện tượng cần quan sát.

## Mô hình tải

- `constant-vus` / `ramping-vus`: VU hoàn thành iteration rồi mới tiếp tục. Với workflow tuần tự, ước lượng throughput iteration bằng VU / (thời gian phục vụ + think-time); đây là ước lượng, không phải bảo đảm. Khi SUT chậm, tải phát ra có thể giảm (coordinated omission).
- `constant-arrival-rate` / `ramping-arrival-rate`: lập lịch iteration độc lập thời gian hoàn thành, trong giới hạn VU được cấp. `rate: 10, timeUnit: '1s'` nghĩa là 10 iteration/giây. Workflow 4 request có thể tạo khoảng 40 RPS, nhưng redirect, retry, nhánh và failure làm thay đổi thực tế.
- Cấp `preAllocatedVUs` theo rate × thời gian iteration quan sát và headroom có lý do; đặt `maxVUs` hữu hạn. Không dựa vào mở rộng VU liên tục để che thiếu tài nguyên bộ phát tải.
- Think-time giữa các hành động mô phỏng người dùng là tùy mục tiêu. Với arrival-rate executor, không thêm `sleep()` cuối iteration để điều khiển rate; executor đã làm việc đó. Sleep vẫn có thể cần giữa các bước nghiệp vụ thực.
- Đặt timeout request, `gracefulStop`/`gracefulRampDown` có chủ đích. Nêu cách tính request đang chạy qua ranh giới phase và iteration bị ngắt khi dừng.

Khi cần một profile khác, chỉnh `options.scenarios` trong script hiện có thay vì tạo framework cấu hình lớn không cần thiết. Không ghép `stages`, `vus/duration` và `scenarios` theo cách xung đột. Kiểm tra options cuối cùng và tác dụng của CLI overrides trên phiên bản đang dùng.

## Dữ liệu và state

1. Đọc contract để biết auth là cookie hay bearer, token nằm ở đâu và cần refresh/CSRF không. Không giả định luôn có `body.token`.
2. Chọn rõ login nằm trong tải đo hay chỉ là prerequisite. `setup()` chạy một lần cho test, không phải một lần/VU; dùng chung token có thể làm sai workload auth và gây tranh chấp giỏ hàng/session.
3. Với workflow có state, cấp tài khoản/tài nguyên độc lập theo VU hoặc iteration tùy semantics. Có thể dùng `exec.vu.idInTest` (1-based) hoặc `exec.scenario.iterationInTest` (0-based), nhưng phải kiểm tra phạm vi dữ liệu và uniqueness giữa scenario. Modulo chỉ tái sử dụng dữ liệu, không bảo đảm độc lập.
4. CSV: dùng parser hỗ trợ quote/delimiter đúng, `header: true`, bỏ dòng rỗng, phát hiện parse error và kiểm tra các cột bắt buộc. Vị trí `open()` tương đối script gọi nó; file nằm trong `scripts/` thường cần đường dẫn như `../data/users.csv`.
5. Với dữ liệu JSON, gọi `JSON.parse(open(path))` trong init, có thể bọc trong `SharedArray`; kiểm tra mảng không rỗng và cấu trúc từng dòng. Không mở file mỗi iteration.
6. Đọc kết quả bằng parse có xử lý lỗi. Nếu status/body/correlation thất bại, ghi metric lỗi nghiệp vụ và dừng nhánh phụ thuộc, tránh tạo request với token/ID rỗng. Ghi workflow thất bại kể cả khi chưa đến checkout; không chỉ đo các iteration thành công.
7. Inventory, coupon, quota, số điện thoại/email, idempotency key, session và lockout là các nguồn biến dạng tải. Dự trù số giao dịch và dữ liệu cạn. Chỉ tạo/reset/cleanup trong phạm vi tài nguyên test đã được cho phép và có định danh rõ; không xóa rộng theo phỏng đoán.
8. Không tự retry login sai, 429 hoặc checkout liên tục. Nếu retry là hành vi client thực, giới hạn số lần/backoff và đo cả attempts lẫn logical transaction. Failure do test data không hợp lệ cần được phân loại, không gọi ngay là bottleneck SUT.

## Phạm vi đo và tiêu chí

Một tiêu chí hữu ích nêu: operation, population, phase, load, metric/đơn vị, giới hạn và cửa sổ đo. Ví dụ minh họa, không phải mặc định: "ở tải đại diện trong steady-state, p95 của operation read dưới SLO đã thống nhất, lỗi nghiệp vụ trong error budget và achieved throughput đáp ứng mục tiêu".

- Latency: phân biệt thời gian một HTTP request, cả workflow và thời gian người dùng nhìn thấy trang. `k6/http` không render UI hoặc chạy JavaScript trang; dùng `k6/browser` và metric trình duyệt nếu mục tiêu thực sự là UX/frontend, tính cả chi phí bộ phát tải.
- Error budget: status được coi là expected cần dựa vào contract. Có thể dùng `http.expectedStatuses()` cho response mong đợi; giữ checks nghiệp vụ riêng. Không chấp nhận 500 để làm đẹp `http_req_failed`.
- Workflow: tạo `Rate` thành công với đúng một mẫu mỗi lần bắt đầu workflow, kể cả đường lỗi; `Counter` thành công để tính TPS; duration ms đo cả nhánh thất bại khi phù hợp mục tiêu.
- Threshold có thể dùng filter theo tags như `http_req_duration{operation:read}`. Muốn chỉ xét steady-state phải phát tag thích hợp, tách scenario đo hoặc phân tích cửa sổ; không suy ra tag phase từ tên stage.
- Capacity gồm giới hạn SLO, trạng thái môi trường, mức tải thực đạt và thời gian giữ tải; recovery có thể gồm thời gian hết queue, latency/error trở về baseline và xác nhận dữ liệu còn đúng.

## Nguồn và phạm vi

Khung môi trường -> tiêu chí -> thiết kế -> cấu hình -> triển khai -> chạy -> phân tích/retest và phân loại load/endurance/stress/volume/spike/scalability được tham khảo từ bài giảng **S11.2 Performance Testing**, trang 8-10, 17-23, 25-30. Tài liệu đó không phải dependency của skill và các ví dụ số liệu trong bài giảng không được chuyển thành SLO mặc định.

Chi tiết k6 cần đối chiếu phiên bản cài đặt:

- [Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/)
- [Executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/)
- [Test lifecycle](https://grafana.com/docs/k6/latest/using-k6/test-lifecycle/)
- [SharedArray](https://grafana.com/docs/k6/latest/javascript-api/k6-data/sharedarray/)
- [open in init context](https://grafana.com/docs/k6/latest/javascript-api/init-context/open/)
- [Execution context variables](https://grafana.com/docs/k6/latest/using-k6/execution-context-variables/)
