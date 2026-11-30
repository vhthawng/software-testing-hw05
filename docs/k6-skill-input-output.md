# Skill k6-performance-testing — Input, output và công dụng

Skill: [SKILL.md](../.agents/skills/k6-performance-testing/SKILL.md). Tài liệu này mô tả khả năng hiện có, không thay đổi skill generic thành skill riêng cho HW05.

## Cách skill hoạt động

Bạn gọi `$k6-performance-testing` trong prompt và giao một mục tiêu cụ thể. Agent đọc hướng dẫn skill, lấy thông tin từ project/API contract, dùng công cụ sẵn có để thiết kế, viết/chạy k6 hoặc phân tích raw theo phạm vi đã giao. Skill không phải một binary tự chạy và không có schema input/output bắt buộc duy nhất. Chất lượng kết quả phụ thuộc contract, workload, SLO và bằng chứng thực tế.

Không phải lần nào cũng cần cung cấp tất cả input. Nếu chỉ phân tích run cũ, không cần khởi động backend. Nếu chỉ viết kế hoạch, không tự động cần chạy test. Khi bạn yêu cầu thiết kế và chạy end-to-end, cần đủ thông tin truy cập, dữ liệu và phạm vi chạy.

## Input cho từng mục tiêu

| Input | Nội dung cần có | Ví dụ trong project |
|---|---|---|
| Mục tiêu | Muốn thiết kế, viết script, chạy, phân tích hay so regression; loại test và câu hỏi cần trả lời | Demo workflow mua hàng 120s ở 1 workflow/s; không đo capacity |
| SUT/contract | Repo/source/OpenAPI hoặc endpoint/payload/response/auth; base URL và môi trường | `eshop-sut/backend/`, `http://127.0.0.1:3000`; token lấy từ login |
| Workflow | Thứ tự bước, correlation, expected result, side effects | Register → login → categories/list/detail → cart → checkout → history → cart rỗng |
| Dữ liệu | CSV/schema, uniqueness, lượng dòng, seed/inventory, cleanup/reset | `performance/data/load.csv`, 5.000 dòng; một dòng/iteration, 5 sản phẩm |
| Workload | Open/closed model, rate/VU, warm-up, measurement, think-time, thời lượng | Demo open 1/s, 30s warm-up +90s measurement, 8/16 VU |
| Tiêu chí | SLO latency/error/correctness và phạm vi áp dụng | read p95 ≤300ms, write p95 ≤800ms, correctness 100%; measurement riêng |
| Môi trường và quyền chạy | Local/test/production; trần tải, deadline, guards, quy tắc khôi phục | Chỉ local, không gửi email/thanh toán thật, snapshot trước reset |
| Artifact hiện có | Raw/summary/exit code/metadata/monitoring/snapshot; baseline nếu so sánh | `results/optimized-load-20261130/`; raw NDJSON hoặc giải nén gzip |
| Output mong muốn | Muốn file gì, vị trí, mức chi tiết, có chạy hay chỉ chuẩn bị | `.js`, raw, HTML dashboard, JSON phân tích và Markdown; không browser/screenshot |

Nếu chưa biết endpoint hoặc auth, agent đọc source/contract trước. Nếu chưa có SLO, skill giúp thiết kế baseline hoặc đề xuất ngưỡng tạm có lý do, không tự xem một con số phổ biến là yêu cầu business. Credentials chỉ dùng trong môi trường test theo cách phù hợp, không dán token thật vào báo cáo công khai.

## Output bạn nhận được

| Bạn giao việc | Output thực tế phù hợp |
|---|---|
| Thiết kế phép thử | Test plan với mục tiêu, workflow, model, dữ liệu, lịch tải, SLO, monitoring/guards và lý do chọn thông số |
| Viết test | Script k6, CSV hoặc bộ tạo/validator dữ liệu khi cần, assertions, thresholds, hướng dẫn chạy và cấu hình |
| Chạy test | Raw NDJSON, native summary, stdout/stderr/exit code, effective options, metadata và monitoring đã thu; dashboard HTML nếu cấu hình xuất |
| Phân tích run | Counts, p50/p95/p99 theo endpoint/phase, RPS/TPS khi có cửa sổ rõ, lỗi HTTP/business, drop/VU, kết luận và giới hạn; JSON/CSV/Markdown theo yêu cầu |
| So trước/sau | Bảng A/B cùng population và workload, delta tuyệt đối/tương đối, correctness/throughput, khác biệt môi trường và độ tin cậy |
| Đề xuất CI | Flowchart, selection/trigger, profile, gate, baseline policy, artifact và trade-off; code CI chỉ khi được yêu cầu |

Các tên file là quy ước của từng lần giao việc. Skill không mặc định luôn tạo PDF, video, dashboard, ZIP hay GitHub issue. HTML và collector CPU/RAM là phần phải cấu hình/thực hiện; chúng không tự có chỉ vì đã gọi tên skill. Không có raw nghĩa là không thể khẳng định đã chạy test.

## Công cụ Python có sẵn bên trong skill

`scripts/analyze_k6.py` có input cụ thể hơn workflow agent:

- Bắt buộc: đường dẫn **raw NDJSON chưa nén** từ k6 `--out json`.
- Tùy chọn: `--tag KEY=VALUE` (lặp được), `--start` và `--end` có timezone, `--counter`, `--rate`, `--trend-ms` cho metric tùy chỉnh.
- Output: JSON trên stdout, gồm hash nguồn, selection/window, số mẫu, phân phối latency tổng và từng nhóm endpoint/scenario/phase/operation, status/error/checks/drop và custom metrics đã chọn.
- Chỉ có RPS/TPS theo thời gian khi truyền cửa sổ start/end rõ. Thiếu metric là null, không mặc nhiên là zero/pass. Custom Trend phải thật sự có đơn vị ms.
- Không tự tạo dashboard HTML, không thu CPU/RAM, không tự đánh giá toàn bộ SLO hoặc chứng minh raw đủ run. Agent phải đối chiếu summary/exit code, metadata và monitoring. Gzip cần giải nén trước, không đổi đuôi thành JTL.

Ví dụ dùng Python thật đã cấu hình trong project:

```powershell
$py = (Get-Content performance/config/machine.local.json -Raw | ConvertFrom-Json).python
& $py -X utf8 .agents/skills/k6-performance-testing/scripts/analyze_k6.py results/<run-id>/raw.ndjson --counter purchase_completed --rate purchase_completion_rate --rate business_correct_rate --trend-ms workflow_duration
```

## Skill giúp được gì và phần bạn phải xác nhận

Skill giúp giảm việc lặp lại khi đọc API, viết workflow/CSV/assertion, cấu hình tải, thu artifact và đọc metric; giúp tránh nhầm workflow/s với HTTP RPS, checks với HTTP error, drop với HTTP 5xx và p95 tổng với p95 từng phase. Nó cũng nhắc đo generator, không suy capacity hoặc nguyên nhân chỉ từ một biểu đồ.

Bạn vẫn quyết định workload có đại diện người dùng thật không, SLO có phù hợp mục tiêu không, phạm vi hệ thống nào được phép test và kết luận có đúng bằng chứng không. Agent không tự xác nhận review thay bạn. Skill không bảo đảm tìm mọi bottleneck, chứng minh không có leak dài hạn, hoặc thay thế video với giọng và thao tác thật của sinh viên.

## Prompt mẫu để dùng lại cho SUT khác

```text
$k6-performance-testing
Mục tiêu: [load/stress/spike/soak/regression hoặc chỉ phân tích].
SUT/contract: [repo/OpenAPI/đường dẫn], base URL [URL môi trường test].
Workflow và expected result: [...].
Dữ liệu và auth: [CSV, schema, token/cookie, uniqueness].
Workload: [model, rate/VU, warm-up, measurement, think-time].
SLO: [metric, population, phase, giới hạn]; nếu thiếu, đề xuất có lý do.
Phạm vi được phép và giới hạn dừng: [...].
Output cần: [script/raw/dashboard/monitoring/report].
Chỉ làm [thiết kế / viết / chạy / phân tích]; lưu tại [...].
Nêu giả định và thông tin chưa đủ, không tạo bằng chứng chưa thực thi.
```
