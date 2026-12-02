Mình sẽ lập kế hoạch theo workflow đã chốt của bạn, dùng **k6 cho toàn bộ phần tạo tải, thu thập raw log và xuất báo cáo**. Phần phân chia workflow được xem là đã hoàn tất.

Kế hoạch bên dưới có thông số cụ thể để bắt đầu, đồng thời có một lượt calibration để điều chỉnh tải trước khi chạy chính thức. **Các mức tải, latency và tỷ lệ lỗi dưới đây là thông số dự kiến hoặc tiêu chí đề xuất; chưa phải kết quả đo.** Mình mới kiểm tra project và source SUT, chưa khởi động backend hay chạy performance test.

**1. Cơ sở lập kế hoạch từ project hiện tại**

Những thông tin đã xác nhận:

| Thành phần | Trạng thái hiện tại |
|---|---|
| Repo bài tập | Đã init Git, hiện có commit `43a7c51` |
| Repo SUT | Đã clone tại `eshop-sut` |
| Revision SUT | `85af3ba875c88283615e22cb108f13e2fccaf0e9` |
| Backend | Node.js + Express + SQLite, port `3000` |
| k6 | `v2.2.0` |
| Node.js | `v24.20.0` |
| CPU | AMD Ryzen 7 5700U, 8 nhân / 16 luồng |
| RAM hệ điều hành nhận được | Khoảng **7,35 GiB** |
| Hệ điều hành | Windows 11 |
| Dung lượng trống ổ D | Khoảng **78,78 GiB** |

Có một số đặc điểm của SUT ảnh hưởng trực tiếp đến cách chạy test:

- **Mỗi lần khởi động backend, database bị xóa và seed lại.** Vì vậy phải lưu bằng chứng, số liệu database và snapshot trước khi restart. Hành vi này nằm trong [database.js](D:/university/software-testing/HW05/eshop-sut/backend/database.js:13).
- **Giỏ hàng được lưu trong RAM của process backend.** Restart sẽ làm mất giỏ hàng.
- **Checkout hiện nhận `total_amount` từ client và không có bước xóa giỏ hàng trong handler.** Đây là những điểm cần kiểm chứng thực tế và ghi nhận theo đặc tả, không sửa SUT trước lượt đo baseline. Xem [server.js](D:/university/software-testing/HW05/eshop-sut/backend/server.js:297).
- **Login lockout trong code có dấu hiệu lệch đặc tả:** bộ đếm tăng `2` và thời gian khóa là `180.000 ms`, trong khi README yêu cầu tăng `1`, khóa sau ba lần sai trong 30 giây. Cần tái hiện trước khi kết luận issue. Xem [server.js](D:/university/software-testing/HW05/eshop-sut/backend/server.js:54).

---

**2. Quy ước chung cho toàn bộ các lượt test**

**Một iteration là một khách hàng mới thực hiện trọn workflow**

```text
Đăng ký tài khoản mới
→ Đăng nhập
→ Xem danh mục / danh sách sản phẩm
→ Xem chi tiết sản phẩm
→ Thêm sản phẩm vào giỏ
→ Checkout
→ Kiểm tra lịch sử đơn hàng
```

Mỗi iteration sử dụng một tài khoản mới. Không đăng ký tài khoản một lần trong `setup()` rồi dùng lại cho toàn bộ VU, vì như vậy phần tải chính sẽ không còn đại diện cho hành trình khách hàng mới.

**Workflow triển khai dự kiến gồm 10 HTTP request**

Các request đọc giỏ hàng được bổ sung để xác minh nghiệp vụ, vẫn giữ nguyên bảy bước chính bạn đã nhận.

| STT | Request | Mục đích và kiểm tra chính |
|---:|---|---|
| 1 | `POST /api/register` | Đăng ký bằng dữ liệu CSV; nhận được user ID |
| 2 | `POST /api/login` | Đăng nhập đúng tài khoản vừa tạo; nhận token và đúng user |
| 3 | `GET /api/categories` | Danh sách danh mục hợp lệ |
| 4 | `GET /api/products` | Danh sách chứa sản phẩm được chọn |
| 5 | `GET /api/products/:id` | ID và dữ liệu sản phẩm đúng |
| 6 | `POST /api/cart` | Thêm một sản phẩm, số lượng `1` |
| 7 | `GET /api/cart` | Giỏ chứa đúng sản phẩm và số lượng |
| 8 | `POST /api/checkout` | Nhận `orderId`; gửi tổng tiền tính từ sản phẩm, không gửi giá trị tùy tiện |
| 9 | `GET /api/orders/my-orders` | Tìm thấy đúng `orderId`, đúng user, tổng tiền và trạng thái |
| 10 | `GET /api/cart` | Kiểm tra giỏ đã được xóa sau checkout theo FR-08 |

Các endpoint này đã được đối chiếu với source backend. Payload và assertion cuối cùng sẽ được xác nhận lại bằng smoke test.

**Think-time dùng nhất quán**

| Vị trí | Khoảng nghỉ trung bình |
|---|---:|
| Sau đăng ký | 0,5 giây |
| Sau đăng nhập | 0,5 giây |
| Sau xem danh sách | 1 giây |
| Sau xem chi tiết | 1 giây |
| Sau kiểm tra giỏ, trước checkout | 1 giây |
| **Tổng** | **Khoảng 4 giây / workflow** |

Mỗi khoảng có thể dao động ±20% để tránh mọi người dùng thao tác đồng loạt. Không thêm sleep cuối iteration để điều khiển arrival rate.

**Mô hình tải**

- Smoke dùng số iteration cố định để kiểm tra tính đúng.
- Load, Stress, Spike dùng **open model**, chủ yếu với `ramping-arrival-rate`.
- Soak dùng arrival rate cố định trong khoảng duy trì tải.

Với mô hình này, **5 workflow/giây** nghĩa là khởi tạo năm hành trình khách hàng mới mỗi giây. Nếu cả mười request đều chạy đủ, tải danh nghĩa khoảng **50 HTTP request/giây**. Số thực tế có thể thấp hơn vì lỗi sớm, iteration bị ngắt hoặc thiếu VU. k6 hỗ trợ lập lịch này độc lập với thời gian hoàn thành iteration, trong giới hạn VU được cấp. [Tài liệu ramping arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/ramping-arrival-rate/)

---

**3. Chuyển các yêu cầu JMeter sang đầu ra k6**

Theo lựa chọn của bạn, kế hoạch sẽ sử dụng các đầu ra k6 dưới đây, không tạo file JMeter giả.

| Yêu cầu diễn đạt theo JMeter | Đầu ra dùng trong bài này |
|---|---|
| Test plan `.jmx` | Script k6 `.js` |
| Thread / Thread Group | VU và `options.scenarios` |
| Ramp-up | Các stage của `ramping-arrival-rate` |
| CSV Data Set Config | CSV + parser + `SharedArray` + cơ chế cấp dòng dữ liệu riêng |
| Assertion | `check()`, metric nghiệp vụ và thresholds |
| Raw `.jtl` | **`raw.ndjson`** từ `k6 --out json` |
| Summary / Aggregate Report | `summary.json`, bảng aggregate CSV và HTML |
| HTML report folder | Một thư mục HTML report riêng cho từng scenario |
| AI phân tích `.jtl` | AI phân tích raw NDJSON, đối chiếu với thống kê tính lại từ raw |

Raw JSON của k6 chứa từng dòng `Metric` và `Point`, phù hợp để lưu mẫu đo và tính lại chỉ số; nó khác với JSON summary đã tổng hợp. [Tài liệu raw JSON](https://grafana.com/docs/k6/latest/results-output/real-time/json/)

**Ba loại report view sẽ được phân biệt rõ**

| Scenario | Report view chính | Nội dung |
|---|---|---|
| **Load** | **Run Summary View** | Tổng request, throughput, latency, lỗi, checks và kết quả threshold |
| **Stress** | **Endpoint × Load Stage Aggregate View** | Chỉ số từng endpoint tại từng bậc tải; mức bắt đầu suy giảm |
| **Spike** | **Timeline & Recovery View** | Tải, VU, latency, lỗi theo thời gian; thời điểm spike và hồi phục |

Đây là ba góc nhìn khác nhau, không chỉ ba bản cùng một mẫu HTML.

Mỗi scenario vẫn có raw log, console log và summary chung để phục vụ phân tích. `handleSummary()` có thể xuất các đầu ra văn bản như JSON hoặc HTML; dashboard tích hợp của k6 cũng hỗ trợ xuất HTML. [Custom summary](https://grafana.com/docs/k6/latest/results-output/end-of-test/custom-summary/), [Web dashboard](https://grafana.com/docs/k6/latest/results-output/web-dashboard/)

---

**Phase 0 — Chốt cấu trúc bài làm, version và nhật ký AI**

**Mục tiêu:** mọi artifact và kết quả sau này truy được nguồn gốc.

Công việc:

1. Ghi revision của repo bài tập và repo SUT.
2. Ghi phiên bản k6, Node.js, OS và cấu hình máy.
3. Chốt tài liệu workflow, API mapping, phạm vi assertion và cách chuyển output JMeter → k6.
4. Bắt đầu AI Audit ngay từ phase này, ghi nguyên văn prompt/output thay vì đợi cuối bài nhớ lại.
5. Chuẩn bị `.gitignore` để loại dependency, file tạm và dữ liệu nhạy cảm.
6. Giữ SUT là repo riêng; repo bài làm lưu thông tin remote/revision và các artifact kiểm thử. Không đưa toàn bộ `node_modules` hoặc dữ liệu runtime vào Git.

Các thư mục dự kiến:

```text
D:\university\software-testing\HW05\
├── performance\
│   ├── scripts\
│   ├── workflows\
│   ├── data\
│   ├── config\
│   └── tools\
├── results\
├── reports\
├── evidence\
├── docs\
├── ai-audit\
└── submission\
```

Tên ba script chính:

```text
<StudentID>_Load_<YYYYMMDD>.js
<StudentID>_Stress_<YYYYMMDD>.js
<StudentID>_Spike_<YYYYMMDD>.js
```

Ngày trong tên file là ngày thực hiện tương ứng. MSSV sẽ được điền trước khi chạy chính thức.

**Điều kiện kết thúc phase:** có bản mô tả môi trường, workflow, artifact mapping và nhật ký AI đã bắt đầu.

**Commit dự kiến:** `docs: define HW05 scope and k6 artifact mapping`.

---

**Phase 1 — Chuẩn bị môi trường và dữ liệu**

**Mục tiêu:** các lượt đo bắt đầu từ trạng thái có thể so sánh.

**Môi trường chạy**

- Backend và k6 chạy trên máy hiện tại.
- Chỉ chạy backend cần thiết; không cần chạy toàn bộ frontend/admin/mobile khi đo API.
- Backend khởi động từ thư mục backend bằng `node server.js`, sau khi cài dependency bằng lockfile.
- Máy cắm nguồn, giữ cùng power mode, tránh cập nhật hệ điều hành hoặc tải file lớn trong thời gian đo.
- Ghi rõ SUT và generator cùng máy, vì chúng cạnh tranh tài nguyên.

**Dữ liệu**

Mỗi run có `run_id` riêng và bộ email riêng, chẳng hạn:

```text
perf.<run_id>.<row_id>@example.com
```

CSV khách hàng dự kiến chứa:

```text
row_id,name,email,password,shipping_address,product_id,quantity
```

Quy tắc:

- Mật khẩu hợp lệ theo FR-01.
- Mỗi dòng chỉ dùng cho một khách hàng mới trong run.
- Cấp dòng theo iteration ID, không chọn ngẫu nhiên tài khoản rồi vô tình dùng trùng.
- Khi hết CSV phải ghi rõ lỗi dữ liệu và dừng phù hợp, không quay vòng âm thầm.
- Chọn đều năm sản phẩm seed, mỗi workflow mua một sản phẩm, quantity `1`.
- Không dùng coupon để tránh mở rộng workflow và làm thay đổi điều kiện giữa các scenario.
- Giá dùng cho checkout lấy từ dữ liệu sản phẩm vừa đọc, chuyển đổi số có kiểm tra hợp lệ.

**Dung lượng dữ liệu chuẩn bị**

| Run | Số dòng khách hàng chuẩn bị |
|---|---:|
| Smoke | 100 |
| Calibration | 2.000 |
| Load | 5.000 |
| Stress | 15.000 |
| Spike | 6.000 |
| Soak | 40.000 |

Đây là lượng dự phòng cho profile mặc định bên dưới. Trước mỗi run sẽ kiểm tra lại số lượt khởi tạo dự kiến và kích thước CSV.

**Reset giữa các run**

Do SUT tự seed lại khi khởi động:

1. Hoàn tất và lưu output của run hiện tại.
2. Lưu số lượng user/order, kích thước database và snapshot nhất quán.
3. Dừng backend.
4. Khởi động lại, chờ seed hoàn tất và xác minh API.
5. Chạy lượt tiếp theo với `run_id` mới.

Không restart giữa các stage trong cùng một run.

**Điều kiện kết thúc phase:** backend có thể chạy, CSV hợp lệ, cơ chế reset và lưu snapshot được xác nhận.

**Commit dự kiến:** `test: prepare performance data and environment configuration`.

---

**Phase 2 — Viết workflow chung, assertion và metric**

**Mục tiêu:** ba test plan khác profile tải nhưng dùng cùng logic nghiệp vụ.

Workflow được đặt trong một module dùng chung. Các script Load/Stress/Spike chỉ cấu hình scenario, thresholds và đầu ra.

**Các metric sẽ thu thập**

| Metric | Ý nghĩa |
|---|---|
| `http_req_duration` | Latency từng HTTP request |
| `http_req_failed` | Tỷ lệ lỗi HTTP theo expected status |
| `http_reqs` | Tổng request; dùng tính achieved RPS |
| `iterations` | Số iteration hoàn thành |
| `dropped_iterations` | Lượt không khởi chạy được theo lịch |
| `vus` | VU đang hoạt động |
| `workflow_started` | Số workflow bắt đầu |
| `purchase_completed` | Tạo được đơn và xác nhận được trong lịch sử |
| `purchase_completion_rate` | Tỷ lệ workflow hoàn thành chuỗi mua hàng chính |
| `business_correct_rate` | Tỷ lệ đáp ứng đầy đủ assertion nghiệp vụ |
| `workflow_duration` | Thời gian end-to-end, gồm think-time |
| `workflow_active_duration` | Thời gian workflow sau khi trừ thời gian nghỉ được chủ động thêm |
| `step_failures` | Số lỗi phân loại theo bước và nguyên nhân |

Các request dùng tên tĩnh như `register`, `login`, `product_detail`, `checkout`. Không dùng email hoặc order ID làm metric label.

**Tách hai loại kết luận**

Điểm này cần thiết với SUT hiện tại:

- **Hoàn thành chuỗi mua hàng:** đăng ký, login, tạo đơn và tìm thấy đúng đơn.
- **Đúng toàn bộ nghiệp vụ:** ngoài chuỗi trên, còn phải đáp ứng các yêu cầu như xóa giỏ sau checkout.

Nếu checkout tạo được đơn nhưng giỏ không được xóa:

- `purchase_completed` vẫn ghi nhận đơn đã tạo và xác minh.
- `business_correct_rate` ghi thất bại.
- Report thể hiện lỗi nghiệp vụ, không kết luận toàn bộ test “pass”.
- Lượt đo vẫn tiếp tục để thu đủ dữ liệu hiệu năng, trừ khi chạm điều kiện dừng an toàn.

**Tiêu chí hiệu năng đề xuất ban đầu**

Đây là các ngưỡng cho bài thực nghiệm trên máy hiện tại, không phải SLO do đề cung cấp:

| Chỉ số trong khoảng tải ổn định | Ngưỡng dự kiến |
|---|---:|
| p95 của API đọc | ≤ 300 ms |
| p95 của register/login/cart write/checkout | ≤ 800 ms |
| p99 HTTP toàn bộ | ≤ 1.500 ms |
| p95 workflow end-to-end, gồm think-time | ≤ 8 giây |
| HTTP failure rate | ≤ 1% |
| Purchase completion rate | ≥ 99% |
| Dropped iterations trong Load | 0 |
| Correctness nghiệp vụ | Mục tiêu 100%; lỗi thực phải được báo riêng |

Các ngưỡng được ghi trước khi chạy chính thức. Nếu cần điều chỉnh sau calibration, sẽ ghi lý do và giữ lại bản cũ; không thay ngưỡng sau run để biến kết quả fail thành pass.

**Điều kiện kết thúc phase:** script ghi đủ mẫu ở cả đường thành công và lỗi sớm; không tiếp tục checkout bằng token hoặc ID rỗng.

**Commit dự kiến:** `test: implement new-customer purchase workflow and metrics`.

---

**Phase 3 — Smoke test và kiểm chứng chức năng nền**

**Mục tiêu:** chứng minh script đúng trước khi tạo tải lớn.

**Thông số:**

| Tham số | Giá trị |
|---|---:|
| VU | 1 |
| Iteration | 5 |
| Khách hàng mới | 5 |
| Request dự kiến nếu chạy đủ | 50 |
| Think-time | Cùng cấu hình các lượt chính |
| Thời gian tối đa | 2 phút |

Kiểm tra từng user:

- Register trả user ID.
- Login trả đúng user và token.
- Sản phẩm tồn tại, giá hợp lệ.
- Giỏ chứa đúng sản phẩm.
- Checkout trả order ID.
- Lịch sử chứa đúng order ID và đúng tổng tiền.
- Kiểm tra giỏ sau checkout.

Các lỗi phát hiện ở smoke được phân loại:

1. **Lỗi script/data:** sửa trước khi chạy tải.
2. **Lỗi SUT:** tái hiện, lưu bằng chứng, giữ trong báo cáo.
3. **Hạn chế môi trường:** xử lý hoặc ghi rõ trước khi chạy tiếp.

Thực hiện một probe riêng cho lockout bằng tài khoản test chuyên dụng, ngoài số liệu performance chính. Đối chiếu số lần sai và thời gian khóa thực tế với đặc tả; không dùng đăng nhập sai trong workflow mua hàng thông thường.

**Điều kiện kết thúc phase:** chuỗi mua hàng chính thực hiện được; các defect nghiệp vụ nền đã được nhận diện và không bị nhầm thành lỗi do tải.

**Commit dự kiến:** `test: validate smoke flow and document baseline defects`.

---

**Phase 4 — Calibration để chốt tải chính thức**

**Mục tiêu:** chọn mức Load phù hợp thay vì áp một con số chưa kiểm chứng lên máy.

Profile calibration dự kiến:

| Stage | Thời lượng | Arrival rate |
|---|---:|---:|
| C1 | 2 phút | 1 workflow/giây |
| C2 | 30 giây | Tăng 1 → 2 |
| C3 | 2 phút | 2 workflow/giây |
| C4 | 30 giây | Tăng 2 → 5 |
| C5 | 2 phút | 5 workflow/giây |
| **Tổng** | **7 phút** | |

- `preAllocatedVUs`: **32**
- `maxVUs`: **64**
- Khoảng chờ hoàn tất sau lịch tải: tối đa **30 giây**
- Số workflow khởi tạo danh nghĩa: khoảng **1.110**
- Request danh nghĩa nếu mọi workflow chạy đủ: khoảng **11.100**

**Quy tắc chọn mức Load `L`:**

- Nếu mức 5 đạt các tiêu chí hiệu năng, tải thực đạt và chuỗi mua hàng chính hợp lệ → `L = 5`.
- Nếu 5 không đạt nhưng 2 đạt → `L = 2`.
- Nếu chỉ 1 đạt → `L = 1`.
- Nếu 1 cũng không đạt → điều tra nguyên nhân trước; có thể đo bổ sung ở 0,5 workflow/giây để xác định baseline.

Những defect nghiệp vụ nền được giữ nguyên trong report. Chúng không được bỏ qua để tuyên bố hệ thống hoàn toàn đúng.

**Các bảng tiếp theo trình bày profile mặc định `L = 5`.** Nếu calibration chọn mức khác, mọi rate liên quan được điều chỉnh theo công thức đã nêu và lưu vào cấu hình trước khi chạy chính thức.

**Đầu ra:** bảng calibration, giá trị `L`, latency workflow, VU cần thiết, tài nguyên và lý do chọn tải.

---

**Phase 5 — Load test chính thức**

**Mục tiêu:** đánh giá hệ thống ở tải mua hàng dự kiến, duy trì đủ lâu để có số liệu ổn định.

**Profile mặc định:**

| Stage | Thời lượng | Rate |
|---|---:|---:|
| L1 — Ramp-up | 1 phút | 1 → 5 workflow/giây |
| L2 — Warm-up ở tải mục tiêu | 1 phút | 5 workflow/giây |
| L3 — Measurement | 8 phút | 5 workflow/giây |
| L4 — Ramp-down | 1 phút | 5 → 0 |
| **Tổng lịch tải** | **11 phút** | |

**Cấu hình:**

- Executor: `ramping-arrival-rate`.
- `preAllocatedVUs = 64`.
- `maxVUs = 128`.
- Request timeout ban đầu: **5 giây**.
- `gracefulStop = 30 giây`.
- CSV: **5.000 khách hàng**.

**Số liệu danh nghĩa:**

- Toàn run: khoảng **3.030 workflow được khởi tạo**.
- Riêng measurement: **2.400 workflow**.
- Measurement: khoảng **24.000 request**, nếu mỗi workflow đủ mười request.
- Tải HTTP danh nghĩa: khoảng **50 RPS**.

Các số đếm thực tế phải lấy từ raw, không điền bằng số tính toán này.

**Đánh giá chính trên tám phút measurement:**

- p50/p95/p99 từng endpoint.
- HTTP failure và purchase completion.
- Achieved RPS và successful purchase TPS.
- Tải thực có đáp ứng lịch yêu cầu không.
- Backend CPU/RAM và mức dùng tài nguyên của k6.
- Correctness nghiệp vụ được thể hiện riêng.

**Report chính:** Run Summary View.

**Bằng chứng:** ảnh trong khoảng measurement, console log, raw NDJSON, summary JSON, HTML report, monitoring CSV và snapshot cuối run.

**Commit dự kiến:** `test: add and execute load scenario`.

---

**Phase 6 — Stress test chính thức**

**Mục tiêu:** xác định bậc tải bắt đầu vượt tiêu chí, hành vi quá tải và khả năng hồi phục.

Các bậc là `L`, `2L`, `4L`, `8L`; với `L = 5`:

| Stage | Thời lượng | Rate |
|---|---:|---:|
| S1 — Baseline | 1 phút | 5 workflow/giây |
| S2 — Tăng tải | 30 giây | 5 → 10 |
| S3 — Giữ tải | 2 phút | 10 |
| S4 — Tăng tải | 30 giây | 10 → 20 |
| S5 — Giữ tải | 2 phút | 20 |
| S6 — Tăng tải | 30 giây | 20 → 40 |
| S7 — Giữ tải | 2 phút | 40 |
| S8 — Giảm tải | 30 giây | 40 → 5 |
| S9 — Recovery | 2 phút | 5 |
| S10 — Dừng phát tải | 30 giây | 5 → 0 |
| **Tổng lịch tải** | **11 phút 30 giây** | |

**Cấu hình:**

- `preAllocatedVUs = 256`.
- `maxVUs = 256`.
- Request timeout: **5 giây**.
- `gracefulStop = 30 giây`.
- CSV: **15.000 khách hàng**.

Cấp VU trước nhằm giảm ảnh hưởng của việc cấp thêm runtime ngay tại lúc tăng tải. Mức này vẫn phải qua kiểm tra bộ nhớ ở calibration/preflight.

**Số liệu danh nghĩa nếu chạy đầy đủ:**

- Khoảng **11.625 workflow**.
- Khoảng **116.250 HTTP request**.
- Tải đỉnh danh nghĩa: **400 RPS**.
- Riêng plateau 40 workflow/giây: khoảng **4.800 workflow**.

**Cách đánh giá:**

- Tổng hợp từng endpoint tại từng plateau.
- Xác định mức cao nhất đã đo đáp ứng tiêu chí.
- Ghi bậc tiếp theo đã vượt tiêu chí, nếu có.
- Phân biệt request error, workflow failure và dropped iteration.
- Đánh giá recovery ở mức 5 workflow/giây so với baseline đầu run.

Nếu chạm trần VU hoặc generator bão hòa, kết quả phải ghi là giới hạn của phép đo với cấu hình này. Không tự kết luận đó chính là capacity tối đa của SUT.

Nếu 40 workflow/giây vẫn ổn định, báo cáo “đã xác nhận đến mức 40 trong điều kiện đo”, chưa tuyên bố đã tìm được giới hạn tuyệt đối.

**Report chính:** Endpoint × Load Stage Aggregate View.

**Commit dự kiến:** `test: add and execute stress scenario`.

---

**Phase 7 — Spike test chính thức**

**Mục tiêu:** kiểm tra phản ứng khi cùng mức tải cao xuất hiện đột ngột, thay vì được tăng dần như Stress.

Đỉnh dự kiến là `8L`, bằng 40 workflow/giây khi `L = 5`.

| Stage | Thời lượng | Rate |
|---|---:|---:|
| P1 — Baseline | 2 phút | 5 workflow/giây |
| P2 — Spike-up | 5 giây | 5 → 40 |
| P3 — Peak | 1 phút | 40 |
| P4 — Spike-down | 5 giây | 40 → 5 |
| P5 — Recovery | 3 phút | 5 |
| P6 — Ramp-down | 30 giây | 5 → 0 |
| **Tổng lịch tải** | **6 phút 40 giây** | |

**Cấu hình:**

- `preAllocatedVUs = 256`.
- `maxVUs = 256`.
- Request timeout: **5 giây**.
- CSV: **6.000 khách hàng**.
- Khoảng chờ hoàn tất: tối đa **30 giây**.

**Số liệu danh nghĩa:**

- Khoảng **4.200 workflow**.
- Khoảng **42.000 HTTP request**.
- Peak có khoảng **2.400 workflow được khởi tạo**.

**Số liệu phân tích thêm:**

- Latency, request rate, lỗi và VU theo các bucket thời gian.
- Khi nào latency bắt đầu tăng.
- Khi nào xuất hiện lỗi hoặc dropped iterations.
- Sau khi giảm tải, hệ thống mất bao lâu để trở lại gần baseline.

Tiêu chí recovery đề xuất: trong ba phút recovery, đạt ba cửa sổ liên tiếp, mỗi cửa sổ 30 giây, thỏa:

- p95 không cao hơn **120% baseline trước spike**.
- HTTP error ≤ **1%**.
- Purchase completion ≥ **99%**.
- Không có dropped iteration trong các cửa sổ đó.

Nếu không đạt, ghi rõ “chưa hồi phục trong cửa sổ quan sát”.

Nếu Stress trước đó đã làm backend crash hoặc chạm giới hạn an toàn, peak Spike sẽ được hạ trước khi chạy và ghi lý do. Không lặp lại một mức đã biết gây mất khả năng đo chỉ để giữ con số ban đầu.

**Report chính:** Timeline & Recovery View. Dashboard dự kiến cập nhật mỗi giây để thấy đoạn tăng/giảm tải năm giây.

**Commit dự kiến:** `test: add and execute spike scenario`.

---

**Phase 8 — Soak test và xác nhận endurance threshold**

**Mục tiêu:** kiểm tra một mức tải ứng viên trong khoảng duy trì dài hơn các plateau Stress.

Gọi `S` là mức cao nhất trong Stress đáp ứng tiêu chí hiệu năng, chuỗi mua hàng chính và không bị giới hạn bởi generator.

Ví dụ: nếu 20 đạt nhưng 40 không đạt, chọn `S = 20 workflow/giây`.

| Stage | Thời lượng | Rate |
|---|---:|---:|
| E1 — Warm-up | 1 phút | 1 → S |
| E2 — Sustained measurement | **12 phút** | S |
| E3 — Giảm tải | 30 giây | S → L |
| E4 — Recovery observation | 1 phút 30 giây | L |
| **Tổng lịch tải** | **15 phút** | |

**Cấu hình:**

- Tối đa **256 VU**.
- CSV: **40.000 khách hàng**.
- Cùng workflow và think-time với các scenario chính.
- Không reset dữ liệu hoặc restart trong run.

**Khối lượng danh nghĩa với `L = 5`:**

| S | Workflow toàn run dự kiến | Workflow trong 12 phút duy trì | Request trong khoảng duy trì |
|---:|---:|---:|---:|
| 10/s | 8.205 | 7.200 | 72.000 |
| 20/s | 15.855 | 14.400 | 144.000 |
| 40/s | 31.155 | 28.800 | 288.000 |

**Cần theo dõi:**

- p95/error/TPS theo từng phút.
- Backend RSS/Private Bytes, CPU và database size.
- Số user/order phát sinh.
- Latency có tăng dần khi dữ liệu lớn lên không.
- Bộ nhớ có trở về mức thấp hơn sau giảm tải không.

Với SUT này, user, order và cấu trúc giỏ trong RAM tăng theo số khách hàng mới. Vì vậy, bộ nhớ tăng chưa đủ chứng minh memory leak; phải phân tích cùng số lượng dữ liệu và hành vi lưu trữ.

Nếu `S` không giữ được trong soak:

- Lưu đầy đủ run thất bại.
- Chọn mức thấp hơn, ưu tiên bậc Stress đã đạt hoặc khoảng `0,8 × S`.
- Chạy lại sau khi reset có kiểm soát.
- Dự trù tối đa hai lượt soak trong ngân sách ban đầu.

Kết luận dự kiến sẽ có dạng:

> “Trong môi trường đã ghi nhận, mức X workflow/giây đạt Y successful purchase TPS và Z HTTP RPS trong 12 phút duy trì, với p95…, lỗi…, bộ nhớ đỉnh…”.

Nếu vẫn có defect nghiệp vụ nền, phải nêu rõ kết luận trên chỉ nói về các chỉ số hiệu năng và chuỗi mua hàng đã đo.

**Commit dự kiến:** `test: measure endurance at sustained workload`.

---

**Điều kiện dừng áp dụng cho các run tải lớn**

Các giới hạn ban đầu phù hợp với máy khoảng 7,35 GiB RAM:

| Tình huống | Hành động |
|---|---|
| Available RAM dưới **768 MiB trong 15 giây** | Dừng tạo tải, lưu bằng chứng |
| Process k6 hoặc backend vượt khoảng **1,5 GiB trong 30 giây** | Dừng để đánh giá giới hạn bộ nhớ |
| Backend crash / không thể tiếp tục workflow | Kết thúc run, giữ log và snapshot có thể thu được |
| Lỗi request trên **50% trong 30 giây**, gần như không còn đơn hoàn tất | Dừng phần tăng tải, ghi run quá tải |
| Generator CPU duy trì gần bão hòa cùng dropped iteration | Phân loại phép đo bị giới hạn bởi generator |
| CSV cạn, token/correlation sai do script | Đánh dấu run không hợp lệ để đánh giá capacity |

Việc CPU backend cao tự nó chưa phải lý do dừng; nó có thể là kết quả cần quan sát. Các giới hạn này được ghi lại trước run, không dùng để loại bỏ kết quả xấu.

---

**Phase 9 — Phân tích số liệu và phản biện AI**

**Mục tiêu:** đáp ứng Task 2 bằng bằng chứng truy ngược được về raw.

Quy trình:

1. Kiểm tra tính đầy đủ của raw, console, exit code và monitoring.
2. Tính thống kê độc lập bằng công cụ phân tích, bao gồm công cụ trong skill đã tạo.
3. Cho AI đọc raw hoặc các phần raw có phạm vi rõ, cùng metadata.
4. Yêu cầu AI phân tích latency, errors, throughput, breakpoint và recovery.
5. Đối chiếu từng kết luận định lượng với số liệu tính lại.
6. Phân loại các đề xuất tối ưu theo stack thực tế.
7. Viết phần review của sinh viên và AI Critique.

Các điểm sẽ kiểm tra kỹ trong phân tích AI:

- Có nhầm iteration/giây với request/giây hoặc successful TPS không.
- Có nhầm check failure rate với HTTP failure rate không.
- Có gộp warm-up, peak và recovery rồi gọi đó là steady-state không.
- Có lấy trung bình các p95 không.
- Có gọi dropped iteration là request lỗi không.
- Có kết luận memory leak hoặc database bottleneck khi thiếu bằng chứng không.
- Có đề xuất tối ưu không phù hợp SQLite/Express hoặc không đúng cách code đang sử dụng không.

Bảng phản biện dự kiến:

| Kết luận AI | Phạm vi raw | Giá trị tính lại | Đánh giá | Bản sửa và giải thích |
|---|---|---|---|---|

Không đặt số lượng lỗi AI bắt buộc. Nếu AI đúng ở một nhận định thì ghi đúng; chỉ đưa vào misinterpretation hunt những sai sót thực sự có bằng chứng.

**Đầu ra:**

- Phân tích hiệu năng.
- Bảng misinterpretation hunt.
- Bảng đánh giá đề xuất tối ưu.
- AI Critique **200–300 từ**.
- AI Audit theo mẫu sẵn có trong project.

**Commit dự kiến:** `docs: analyze raw results and critique AI findings`.

---

**Phase 10 — Continuous performance testing proposal và demo skill**

**Cập nhật 30/11/2026:** đã viết proposal, tài liệu input/output và kịch bản quay demo skill; có script demo 120s để sử dụng khi quay. Xem [báo cáo Phase 10](docs/phase10-report.md). Chưa quay/upload video skill hoặc demo chính, chưa triển khai CI. Các thông số dưới đây là phác thảo ban đầu; proposal mới giải thích bổ sung advisory gate phù hợp latency B.

**Proposal Task 3**

Mô hình dự kiến:

```mermaid
flowchart TD
    A[Commit vào SUT] --> B{Thay đổi ảnh hưởng backend, DB hoặc workflow?}
    B -- Không --> C[Bỏ qua performance run dài]
    B -- Có --> D[Triển khai môi trường test và chuẩn bị dữ liệu]
    D --> E[Smoke test]
    E --> F{Workflow hợp lệ?}
    F -- Không --> G[Lưu artifact và báo run không hợp lệ]
    F -- Có --> H[Performance test tại tải baseline]
    H --> I[Đối chiếu correctness, SLO và baseline p95]
    I --> J[Lưu artifact và kết luận regression]
```

Thông số đề xuất cho pipeline:

- Smoke: **1 VU, 3 iteration**.
- Performance check: **1 phút warm-up + 3 phút measurement tại L**.
- Soak/Stress: chạy định kỳ hoặc theo yêu cầu trên môi trường riêng.
- Cảnh báo regression khi p95 tăng đồng thời:
  - Trên **20%** so với baseline hợp lệ.
  - Và tăng tuyệt đối trên **100 ms**.
- Phải so cùng endpoint, workload, dataset và khoảng đo.
- Một lượt xác nhận bổ sung tối đa khi nghi noise; giữ cả kết quả ban đầu.
- Không cập nhật baseline từ run có lỗi môi trường hoặc workflow không hợp lệ.

Các giá trị 20% và 100 ms là cấu hình proposal cần thảo luận trade-off, không phải quy định của đề.

**Demo Agent Skill**

Skill đã có, nhưng cần minh họa sử dụng thực tế:

- Dùng `$k6-performance-testing` để thiết kế hoặc kiểm tra một phần workflow.
- Chạy một lượt nhỏ, dự kiến **1–2 phút tại 1 workflow/giây**.
- Dùng skill phân tích raw và chỉ ra kết quả thực.
- Quay toàn bộ quá trình đủ để thấy skill được dùng từ đầu đến kết quả.

**Commit dự kiến:** `docs: propose continuous performance testing and demonstrate skill`.

---

**Phase 11 — Video và hoàn thiện tài liệu**

**Video chính dự kiến khoảng 8–10 phút**

| Nội dung | Thời lượng dự kiến |
|---|---:|
| Môi trường và workflow | 1 phút |
| Load và tài nguyên backend | 2 phút |
| Stress và các bậc tải | 2 phút |
| Spike và recovery | 2 phút |
| Soak, ngưỡng quan sát và kết luận | 1–3 phút |

Quay trong khi chạy thật, để k6 và resource monitor trong cùng khung hình. Bạn thuyết minh tiếng Việt bằng giọng của mình. Không cần phát toàn bộ thời lượng run trong video, nhưng phần cắt phải giữ được ngữ cảnh và liên hệ với raw.

Video skill có thể là clip riêng hoặc một phần riêng trong playlist, miễn có link và nội dung end-to-end rõ ràng.

**Báo cáo chính dự kiến gồm:**

- Môi trường, SUT revision và workflow.
- Chuyển đổi artifact JMeter → k6.
- Thiết kế dữ liệu, tải, assertion và thresholds.
- Kết quả Load, Stress, Spike, Soak.
- Monitoring và cấu hình phần cứng.
- Issues đã tái hiện.
- Phân tích AI và phần sinh viên sửa.
- Continuous testing proposal.
- Hạn chế của phép đo và kết luận.

Xuất Markdown + PDF; AI Critique và AI Audit cũng có Markdown + PDF theo yêu cầu.

**Commit dự kiến:** `docs: complete performance report and execution evidence`.

---

**Phase 12 — Kiểm tra gói nộp**

Một run chính sẽ có cấu trúc bằng chứng tương tự:

```text
results/<run_id>/
├── raw.ndjson
├── summary.json
├── console.log
├── exit-code.txt
├── run-metadata.json
├── effective-options.json
├── monitoring.csv
├── analysis.json
└── report/
    └── index.html
```

Các screenshot, database snapshot và video link được liên kết từ metadata/report.

Trước khi đóng ZIP sẽ kiểm tra:

- Ba script chính đúng tên.
- Đủ CSV và module workflow dùng chung.
- Đủ raw của Load/Stress/Spike, thêm raw soak.
- Đủ ba thư mục report HTML với ba view đã chọn.
- Có ảnh process backend và báo cáo phần cứng.
- Các con số trong report khớp raw, không còn số dự kiến nằm lẫn trong phần kết quả.
- Link GitHub công khai chứa test plan và data.
- Link YouTube truy cập được ở trạng thái unlisted.
- Có AI Critique, AI Audit, commit log và issue evidence nếu có.
- README có self-assessment và test summary.
- ZIP đúng mẫu `<StudentID>_HW05_AI_Performance_<SelfAssessedGrade>.zip`.

Raw lớn sẽ được giữ đầy đủ trong bộ nộp; không cắt bớt để giảm dung lượng. GitHub ưu tiên chứa script, CSV, cấu hình, tài liệu và report phù hợp; report có manifest để xác định đúng raw tương ứng.

**Commit dự kiến:** `chore: finalize submission manifest and self-assessment`.

---

**4. Ngân sách thời gian dự kiến**

| Phase | Thời gian dự kiến |
|---|---:|
| 0 — Scope, version, AI audit | 20 phút |
| 1 — Môi trường và dữ liệu | 40 phút |
| 2 — Workflow, assertion, metric | 80 phút |
| 3 — Smoke và sửa script | 40 phút |
| 4 — Calibration | 20 phút |
| 5 — Load | 25 phút |
| 6 — Stress | 30 phút |
| 7 — Spike | 20 phút |
| 8 — Soak, có dự phòng một lượt xác nhận | 45 phút |
| 9 — Phân tích và phản biện AI | 55 phút |
| 10 — Proposal và demo skill | 45 phút |
| 11 — Video và báo cáo | 60 phút |
| 12 — Kiểm tra gói nộp | 20 phút |
| **Tổng** | **600 phút, khoảng 10 giờ** |

