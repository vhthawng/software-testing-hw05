# Thực thi, phân tích và regression

## Run có thể tái lập

Lưu metadata theo nhu cầu: run ID, build/commit, phiên bản k6, script/data hash hoặc revision, OS/hardware/container limits, generator riêng hay cùng máy, dataset/cache, workload, start/end có timezone, timeout/grace và trạng thái dịch vụ phụ thuộc. Ghi các thay đổi làm phép so sánh khác điều kiện.

Ví dụ chạy starter sau khi sao chép vào project đích và tạo thư mục output; URL phải là môi trường đã được phép. Các con số sau chỉ là ví dụ kiểm tra script:

```bash
k6 run --out json=results/run-01/raw.ndjson -e TARGET_URL=http://127.0.0.1:8080/health -e EXPECTED_STATUS=200 -e DURATION=10s -e VUS=1 scripts/http-smoke.js
```

Starter mặc định 1 VU, 10 giây, pause 1 giây, không có latency SLO. `P95_MS` chỉ thêm gate nếu người dùng cung cấp; `EXPECTED_BODY_TEXT` thêm kiểm tra nội dung đơn giản. Điều chỉnh assertion nghiệp vụ cho SUT. Nó không tự tạo thư mục output hoặc chọn endpoint.

Giữ stdout/stderr và exit code bằng cách phù hợp shell. Failure của threshold phải được giữ nguyên khi tạo report hoặc upload artifact; không để bước cuối thành công ghi đè exit code test. Nếu test không phát mẫu, bị crash hoặc auth sai thì kết luận run không hợp lệ thay vì đạt SLO.

Raw `--out json` là **NDJSON** gồm dòng định nghĩa Metric và dòng Point; không phải JSON summary hay JMeter JTL. Console/`handleSummary()` là aggregate, không chứa toàn bộ mẫu. Nếu cần HTML/dashboard, kiểm tra tính năng của phiên bản đang dùng hoặc công cụ xuất báo cáo đã chấp thuận; giữ raw bên cạnh, không tự thêm plugin/cloud service nếu chưa cần.

Theo dõi cùng timeline:

- SUT: CPU, RAM/RSS, GC, network/I/O, crash/restart; database connection/locks/query latency; dependency latency và queue depth khi có.
- Generator: CPU/RAM/network và giới hạn socket/file descriptor. Nếu generator bão hòa, kết quả chưa chứng minh capacity SUT.
- Với open model: achieved iteration rate, `dropped_iterations`, VU thực dùng và trần VU. Thiếu VU từ đầu có thể là cấu hình; iteration chậm dần có thể cần thêm VU, nhưng vẫn phải kiểm tra telemetry trước khi kết luận.

## Đọc metric đúng

| Metric | Ý nghĩa và giới hạn |
| --- | --- |
| `http_req_duration` | ms cho sending + waiting + receiving; không bao gồm DNS/connect/TLS ban đầu. Không tự đại diện toàn transaction hoặc UI |
| `http_req_waiting` | TTFB trong request, không phải riêng thời gian chờ queue của server |
| `http_reqs` | Counter request, RPS = tổng request / thời gian đo xác định |
| `iterations` | Counter iteration hoàn thành; không đồng nghĩa transaction nghiệp vụ thành công |
| `http_req_failed` | Rate failure theo response callback/expected status, không bao phủ mọi lỗi business |
| `checks` | Rate check thành công; nhiều check/request khiến denominator khác số request |
| `vus`, `vus_max` | VU đang hoạt động và giới hạn tài nguyên VU; `__VU` là ID |
| `dropped_iterations` | Iteration không khởi chạy theo lịch/giới hạn executor; không phải HTTP request lỗi |
| `data_sent`, `data_received` | Byte tích lũy; chia thời gian để tính throughput byte/s, không phải bandwidth tối đa mạng |

Phân tích theo scenario/operation/phase trước khi gộp. Một endpoint nhanh chiếm phần lớn traffic có thể che endpoint chậm. Báo cả all-response latency và success-only khi cần, nêu bộ lọc. So sánh status/error, functional checks và workflow thành công; lỗi nhanh có thể làm p95 giảm trong khi chất lượng giảm.

Percentile: sắp xếp mẫu duration gốc cùng population. Không trung bình p95 giữa run, endpoint hoặc time bucket. Nếu cần gộp, tính lại trên mẫu gốc. Nêu n và cách tính; ít mẫu làm tail percentile kém ổn định. Nếu dataset quá lớn, dùng backend phân tích/streaming quantile có sai số công bố thay vì âm thầm lấy mẫu.

## Công cụ phân tích đi kèm

```bash
python <skill-dir>/scripts/analyze_k6.py results/run-01/raw.ndjson
python <skill-dir>/scripts/analyze_k6.py results/run-01/raw.ndjson --tag scenario=load --start 2026-01-01T00:00:00Z --end 2026-01-01T00:01:00Z
python <skill-dir>/scripts/analyze_k6.py results/run-01/raw.ndjson --counter transaction_success_total --rate workflow_success --trend-ms workflow_duration --start 2026-01-01T00:00:00Z --end 2026-01-01T00:01:00Z
```

Thay `<skill-dir>` bằng đường dẫn thực của skill. `--tag` có thể lặp, so khớp chính xác và kết hợp AND; mẫu thiếu tag sẽ bị loại. `--start` và `--end` phải đi cùng nhau, có timezone; cửa sổ là `[start,end)`. Timestamp HTTP được k6 ghi khi request kết thúc; mẫu băng qua ranh giới được phân nhóm theo thời điểm phát metric, không theo lúc bắt đầu request.

Output có SHA256 của file raw, bộ lọc, số mẫu, percentile ms toàn bộ response và theo nhóm `(scenario, phase, operation, name, method)`, histogram status từ duration points, HTTP failure rate, check pass rate, iteration/dropped counters. Rate HTTP và checks giữ denominator riêng. Không có metric được hiển thị là `null`, không suy thành 0 lỗi hoặc pass. Tag thiếu được đánh dấu untagged/unnamed; nhóm không suy từ URL. Đặt `name` tĩnh trong script, vì k6 có thể mặc định name bằng URL chứa dữ liệu động.

Chọn metric nghiệp vụ bằng `--counter`, `--rate`, `--trend-ms` (đều có thể lặp); xác minh kiểu và đơn vị từ khai báo metric trong script. Tên ví dụ trên không phải metric k6 tự tạo. Counter thành công phải tăng đúng một lần sau khi nghiệp vụ hoàn tất; `custom_metrics.transaction_success_total.per_second` là successful TPS trong cửa sổ. `--rate` đếm mẫu khác 0 là true, denominator là số mẫu metric đó; không trộn với check hoặc request. Thiếu metric trả `null`, không suy thành 0. `tail_sample_warning` của từng nhóm/trend nhắc khi n < 100; con số này chỉ là heuristic, không bảo đảm độ tin cậy khi n lớn hơn.

RPS/iteration rate chỉ xuất khi có cửa sổ start/end rõ, không suy thời lượng run từ khoảng giữa mẫu đầu và cuối. `iterations` là iteration hoàn thành, không phải TPS nghiệp vụ. Để xem tải duy trì/suy giảm/hồi phục, chạy các cửa sổ liên tiếp bằng start/end hoặc dùng time-series backend; một trung bình toàn cửa sổ không bảo đảm mọi giây đều đạt TPS đó. Giao dịch khởi tạo trước cửa sổ nhưng hoàn tất trong cửa sổ được đếm theo thời điểm phát counter; ghi rõ semantics khi so với arrival rate.

Công cụ không đánh giá SLO, không xác nhận file không bị cắt giữa các dòng hợp lệ, không nối các metric thành request, và không suy luận nguyên nhân nghẽn. Nó fail với JSON lỗi, Point sai schema hoặc không có mẫu HTTP duration phù hợp. Công cụ giữ duration trong RAM để tính percentile chính xác; dùng backend khác nếu kích thước raw vượt bộ nhớ.

## Điều tra và retest

Ghi từng kết luận theo dạng: quan sát có giá trị/số mẫu/cửa sổ -> giả thuyết -> bằng chứng bổ sung -> thử nghiệm xác nhận. Đồ thị RAM tăng không đủ kết luận leak; cần trạng thái sau GC/tải dừng và dữ liệu nền. p95 tăng không tự chứng minh thiếu index, connection pool hoặc thread pool. Xác minh DB/framework/config trước khi đề xuất thay đổi cụ thể, không khuyên bật SQLite WAL khi chưa biết database.

Với capacity, ghi mức cao nhất đã đo đạt tiêu chí, mức vượt tiêu chí đã đo, tải phát thực, trần generator và thời gian hồi phục. Không gán giới hạn chính xác giữa các bậc chưa thử. Sau tối ưu, retest với workload, dataset, cache, hạ tầng và cửa sổ so sánh được; thay đổi một nhóm yếu tố có lý do.

## CI khi người dùng cần

- Pin phiên bản k6 và test/data; secrets lấy từ cơ chế CI, không đưa vào repo/raw labels.
- Chọn smoke/performance nhỏ theo thay đổi liên quan; test dài hoặc stress chạy theo lịch/on-demand trên môi trường kiểm soát. Không mặc định mỗi commit chạy soak hoặc stress.
- Warm-up, reset/seed và đo trong điều kiện tương đương; lưu baseline từ build hợp lệ. Ghi thay đổi hardware và dataset để tránh so sánh sai.
- Gate gồm correctness/error budget, achieved load và SLO tuyệt đối khi có; relative regression như `(candidate_p95 / baseline_p95 - 1)` chỉ khi baseline > 0 và population/window tương đương. Cả run và endpoint quan trọng cần đủ mẫu; không lấy trung bình p95 nhiều run thành p95 gộp.
- Có thể yêu cầu vượt cả delta tuyệt đối và tương đối để giảm noise; chọn số lần lặp/độ biến thiên theo dữ liệu. Rerun có giới hạn để xác nhận noise và lưu mọi lần failure, không retry tới khi xanh.
- Phân biệt fail SLO, môi trường lỗi và bằng chứng thiếu. Publish artifact trong bước always-run nhưng giữ trạng thái test; không đưa run lỗi vào baseline.

## Tài liệu chính thức

- [Built-in metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/)
- [Checks](https://grafana.com/docs/k6/latest/using-k6/checks/) và [Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [JSON output](https://grafana.com/docs/k6/latest/results-output/real-time/json/)
- [Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/)
- [Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
