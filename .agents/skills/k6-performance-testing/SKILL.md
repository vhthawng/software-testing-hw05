---
name: k6-performance-testing
description: Thiết kế, triển khai, chạy và phân tích performance test bằng k6 cho API và luồng nghiệp vụ; dùng khi cần đo tải, sức chịu đựng, độ ổn định, khả năng mở rộng hoặc regression hiệu năng. Không dùng cho kiểm thử chức năng đơn thuần hay microbenchmark mã nguồn.
---

# Performance testing với k6

Tạo phép thử có thể tái lập, đo đúng mục tiêu và phân biệt giới hạn của SUT với giới hạn của bộ phát tải. Làm phần người dùng yêu cầu: thiết kế, viết script, thực thi, phân tích hoặc tích hợp CI; không bắt buộc chạy toàn bộ quy trình khi chỉ cần một phần. Trình bày bằng ngôn ngữ người dùng.

## Chọn tài nguyên cần đọc

- Thiết kế workload, chọn loại test, dữ liệu và authentication: đọc [references/test-design.md](references/test-design.md).
- Thực thi, đo đạc, phân tích hoặc CI: đọc [references/execution-analysis.md](references/execution-analysis.md).
- Cần một script HTTP tối thiểu: sao chép và điều chỉnh [assets/http-smoke.js](assets/http-smoke.js). Đây là smoke test GET, không đại diện sẵn cho workflow nghiệp vụ.
- Cần thống kê raw JSON của k6: dùng [scripts/analyze_k6.py](scripts/analyze_k6.py). Công cụ dùng Python chuẩn, xuất JSON và không thay thế kết luận từ thresholds của k6.

## Xác lập phép thử

1. Đọc tài liệu, code, OpenAPI và cấu hình hiện có để xác định endpoint, payload, quyền, dữ liệu và hành vi thực tế. Không đoán endpoint hoặc coi ví dụ là hợp đồng API.
2. Xác định mục tiêu: đáp ứng tải dự kiến, tìm giới hạn, hồi phục sau spike, ổn định dài hạn, ảnh hưởng dung lượng dữ liệu hoặc mở rộng tài nguyên. Chọn test phục vụ mục tiêu, không mặc định phải làm mọi loại test.
3. Ghi môi trường SUT, bộ phát tải, mạng, phiên bản build/k6, cấu hình tài nguyên, dữ liệu nền và các dịch vụ phụ thuộc. Nếu cùng máy, ghi nhận tranh chấp CPU/RAM/I/O.
4. Xác định workload và tiêu chí: workflow/mix, concurrency hoặc arrival rate, đơn vị, think-time, warm-up, thời gian đo, thời gian hồi phục; SLO về latency, lỗi, giao dịch thành công và throughput đạt được. Tham số phải có cơ sở từ yêu cầu, telemetry hoặc phép đo thử.
5. Nếu chưa có SLO, thiết kế phép đo baseline hoặc nêu ngưỡng tạm với lý do; không biến các số như 500 ms, 100 VU, 1% lỗi thành chuẩn chung. Chỉ hỏi thông tin còn thiếu thực sự chặn quyết định; các giả định còn lại phải được ghi rõ.

Trước khi chạy tải lớn, xác định phạm vi được phép, trần tải/thời gian, điều kiện dừng và cách khôi phục dữ liệu. Yêu cầu kiểm thử không tự cấp quyền tạo giao dịch thật, gửi email/SMS, dùng dịch vụ tính phí hoặc thay đổi production. Tiếp tục phần thiết kế/kiểm tra cục bộ trong lúc thiếu quyền chạy. Khi đã có quyền cho phạm vi cụ thể, không hỏi lại cho từng bước thông thường.

## Thiết kế và triển khai bằng k6

- Chọn **closed model** khi cần mô phỏng người dùng đồng thời; chọn **open model** khi cần duy trì tốc độ khởi tạo iteration. Arrival rate là iteration/đơn vị thời gian, không tự động là request/giây. Theo dõi tải thực đạt, không chỉ tải cấu hình.
- Dùng một hàm workflow tái sử dụng khi so sánh các dạng tải trên cùng nghiệp vụ; nếu cần mix hoặc workflow khác nhau, ghi rõ lý do và trọng số. Không chia nhỏ một transaction khiến mất tương quan dữ liệu/session.
- Dùng token, cookie, CSRF và ID lấy từ response thực. Cô lập tài khoản/tài nguyên khi có state; xử lý expiry, rate limit, lockout và dữ liệu cạn theo hành vi SUT. Không dùng retry vô hạn hoặc reset tài khoản tự động để che lỗi.
- Kiểm tra dữ liệu trước khi tạo tải. CSV cần parser đúng, bỏ hàng trống, kiểm tra cột và số lượng bản ghi. Dùng `SharedArray` khi phù hợp; `open()` là hàm global chỉ dùng trong init context, không import từ `k6`.
- Kiểm tra cả HTTP và kết quả nghiệp vụ. `check()` ghi nhận kết quả nhưng tự nó không làm cả test thất bại. Liên kết checks/metric nghiệp vụ với threshold phù hợp; một HTTP 200 có thể vẫn là giao dịch lỗi. Không tiếp tục bước phụ thuộc nếu login hoặc tạo tài nguyên thất bại.
- Đặt tags ít giá trị phân biệt như `name`, `scenario`, `operation` và phase khi cần. Không dùng ID đơn hàng, token hoặc email làm label. Khi phân tích phase, cần tag được sinh đúng thời điểm hoặc mốc thời gian ghi lại; k6 không tự tạo tag phase.
- Tách lỗi HTTP, lỗi nghiệp vụ và lỗi script. Xử lý response không phải JSON mà không làm mất mẫu lỗi. Nếu bỏ qua bước, vẫn ghi thất bại của workflow; dùng rate một mẫu/iteration và counter giao dịch thành công nếu cần tính TPS.
- Dùng `http_req_duration` cho HTTP timing; metric duration tự định nghĩa phải có đơn vị rõ, ví dụ `new Trend('workflow_duration', true)` với giá trị ms. Dùng `vus` cho số VU đang hoạt động, không dùng `__VU` làm bộ đếm người dùng.
- Thiết lập thresholds theo endpoint/workflow quan trọng và theo phạm vi đo đã chọn. Threshold toàn run gồm warm-up, peak và recovery có thể không trả lời SLO steady-state. Cho phép test khám phá chỉ quan sát khi chưa có tiêu chí chấp nhận, nhưng ghi rõ chưa thể kết luận pass/fail hiệu năng.
- Với stress/spike, phân biệt SLO thông thường, điểm vượt SLO, giới hạn an toàn và tiêu chí hồi phục; lỗi tại mức quá tải dự kiến không tự động là bug. Không để cơ chế abort cho SLO bình thường dừng phép thử trước khi đạt mục tiêu khám phá, nhưng luôn giữ điều kiện dừng an toàn.

## Thực thi và lưu bằng chứng

Kiểm tra `k6 version` và khả năng của bản đang dùng. Kiểm tra syntax/config với `k6 inspect` nếu phù hợp, rồi chạy smoke nhỏ có assertion thực trước khi tăng tải. Smoke phải xác nhận dữ liệu, auth, correlation, nhánh lỗi và đầu ra đo đạc; cấu hình hợp lệ chưa chứng minh workflow đúng.

Tăng tải theo kế hoạch, không tự tăng vô hạn sau failure. Spike được phép tăng tải đột ngột theo mục tiêu; soak cần đủ lâu cho hiện tượng cần đo, không có thời lượng cố định cho mọi hệ thống. Theo dõi backend, database, dependencies và bộ phát tải trong cùng cửa sổ thời gian. Dừng khi đạt giới hạn đã xác định hoặc khi môi trường/dữ liệu không còn hợp lệ.

Lưu raw output, console/exit code, cấu hình thực dùng, mốc thời gian, monitoring và thay đổi dữ liệu trong thư mục riêng cho từng run. Giữ raw gốc; báo cáo tổng hợp không thay thế raw. Bằng chứng phải là quan sát thực, phân biệt rõ dữ liệu giả lập dùng để kiểm tra công cụ. Không đổi đuôi JSON thành JTL hoặc khẳng định một định dạng tương đương nếu không có phép chuyển đổi được kiểm chứng.

## Phân tích và kết luận

- Tính percentile từ mẫu gốc cùng population; không lấy trung bình các p95. Nêu n, khoảng đo, đơn vị, endpoint/scenario và có tính response lỗi hay không. Đánh dấu p99/p95 thiếu tin cậy khi ít mẫu.
- Báo cả latency, tải thực đạt, lỗi và thành công nghiệp vụ. Latency thấp do fail nhanh hoặc throughput giảm theo latency có thể che suy giảm. `dropped_iterations` cần phân biệt thiếu VU với SUT chậm; không cộng nó vào lỗi HTTP.
- Xác định mức tải cao nhất **đã đo** đáp ứng tiêu chí trong khoảng quan sát. Nếu chưa có mức thất bại kề trên hoặc phép thử đủ dài, chỉ kết luận giới hạn dưới/giới hạn quan sát, không tuyên bố công suất tối đa hoặc độ bền dài hạn.
- Tách sự kiện quan sát, giả thuyết nguyên nhân và bằng chứng xác nhận. Memory tăng có thể do cache/GC/dữ liệu; latency tăng có thể do mạng, queue, DB hoặc bộ phát tải. Chỉ đề xuất tối ưu phù hợp stack đã xác minh, kèm cách đo lại.
- Khi retest, giữ các biến có ảnh hưởng tương đương hoặc nêu rõ khác biệt. Dùng [references/execution-analysis.md](references/execution-analysis.md) cho baseline và CI gate.

## Bàn giao vừa đủ

Trả phần phù hợp yêu cầu: kế hoạch với lý do chọn tải; script/data cần chạy; lệnh và điều kiện tái lập; kết quả có liên kết tới raw/monitoring; hạn chế và bước kiểm chứng tiếp theo. Tạo báo cáo/CI khi được yêu cầu hoặc cần để đánh giá kết quả. Không áp đặt tên file theo môn học, số lượng báo cáo, video, AI audit hay quy định nộp bài.
