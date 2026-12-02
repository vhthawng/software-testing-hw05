# HW05 — Performance Testing bằng k6

**Võ Hữu Thắng — 23120355**, FIT–HCMUS. Hồ sơ tổng hợp ngày **02/12/2026**.

Repository công khai: [vhthawng/software-testing-hw05](https://github.com/vhthawng/software-testing-hw05).

## Báo cáo và video

- **Báo cáo chính:** [Markdown](report.md) · [PDF](report.pdf).
- **Demo performance testing:** [YouTube](https://youtu.be/Zlo52LXuqNM).
- **Demo Agent Skill:** [YouTube](https://youtu.be/siVMF85FNkk).
- **AI Critique đã được sinh viên review:** [Markdown](docs/ai-critique.md) · [PDF](docs/ai-critique.pdf).
- **AI Audit phụ lục:** [Markdown](ai-audit.md) · [PDF](ai-audit.pdf). Review, kết luận, lời khai và chữ ký họ tên đánh máy đã cập nhật theo xác nhận sinh viên 02/12; transcript giữ nguyên.
- **Continuous Performance Testing:** [proposal](docs/phase10-continuous-performance-proposal.md).
- **Các mục cần sinh viên kiểm tra trước nộp:** [checklist](docs/submission-review-checklist.md).
- **Cây thư mục bài nộp:** [submission-structure.md](docs/submission-structure.md), gói 23120355_HW05_AI_Performance_100.
- **Git commit log:** [git-log.txt](git-log.txt), chỉ gồm output Git log.
- **Ảnh phần cứng đã có:** [dxdiag](evidence/screenshots/hardware-dxdiag.png) · [nguồn ảnh](evidence/screenshots/README.md). Sinh viên không bổ sung các ảnh monitor/scenario/bug riêng.
- **Giải trình review số liệu:** [student-metric-review.md](docs/student-metric-review.md).

Sinh viên đã xác nhận hai video đạt ngày 02/12 và không yêu cầu kiểm tra lại. Phần minh họa performance dùng Load/Stress; Spike được lược vì tương đồng và lý do đã trình bày trong video. Không tuyên bố có run Spike quay mới. Thư mục nộp và ZIP được tạo theo yêu cầu mới nhất; không tự nộp Moodle.

## Test summary

Workflow chung: **đăng ký → đăng nhập → xem catalog/sản phẩm → thêm giỏ → checkout → lịch sử đơn hàng → kiểm tra giỏ**. Bao phủ auth-heavy (FR-01/02), read-heavy (FR-05/06), transactional (FR-07/08/11). CSV độc lập cho mỗi iteration, 5 sản phẩm/3 danh mục, think-time ~4s ±20%; open model, 10 HTTP/workflow khi đầy đủ.

| Scenario | Tải và khoảng đo | Kết quả chính |
|---|---|---|
| Load | 5 workflow/s, measurement 480s | A đạt latency nhưng correctness fail; B đạt latency/correctness |
| Stress | Bậc 10/20/40, mỗi bậc 120s | A đặt 40 chỉ phát 37,117/s, read SLO fail và 384 drops; B đạt 40/s, 0 drop |
| Spike | 5→40/s trong 5s, peak 60s | A phát 38,733/s, read SLO fail và 76 drops; B đạt 40/s, SLO tuyệt đối đạt nhưng recovery tương đối chưa đạt |
| Soak | 20 workflow/s, measurement 720s | Endurance quan sát ~200 HTTP RPS trong 12 phút; B retest liên tục đạt; giữ run B đầu bị gián đoạn |

SLO thực nghiệm: read/write p95 ≤300/800ms; HTTP p99 ≤1500ms; workflow p95 ≤8s; HTTP lỗi ≤1%; completion ≥99%; correctness 100%. **Không gọi tất cả run PASS** hoặc 40/s là capacity tối đa.

**Bug count: 2 lỗi chức năng**, đã đăng [#1 giỏ không xóa](https://github.com/vhthawng/software-testing-hw05/issues/1) và [#2 lockout sai](https://github.com/vhthawng/software-testing-hw05/issues/2). BUG-001 đã sửa/retest cục bộ trên B và cập nhật bằng chứng lên issue #1 ngày 02/12, issue vẫn mở; BUG-002 chưa sửa và đã cập nhật issue #2. Performance degradation ở A được báo trong kết quả, không tạo thêm issue hiệu năng riêng.

## Test plans, raw và ba report views

| Scenario | Test plan | View riêng A | Raw A |
|---|---|---|---|
| Load | [23120355_Load_20261130.js](performance/scripts/23120355_Load_20261130.js) | [Run Summary](results/load-20261130-0008/report/index.html) | [NDJSON gzip](results/load-20261130-0008/raw.ndjson.gz) |
| Stress | [23120355_Stress_20261130.js](performance/scripts/23120355_Stress_20261130.js) | [Endpoint × Stage Aggregate](results/stress-20261130-phase6/report/index.html) | [NDJSON gzip](results/stress-20261130-phase6/raw.ndjson.gz) |
| Spike | [23120355_Spike_20261130.js](performance/scripts/23120355_Spike_20261130.js) | [Timeline & Recovery](results/spike-20261130-phase7/report/index.html) | [NDJSON gzip](results/spike-20261130-phase7/raw.ndjson.gz) |

Ba view tùy biến là output tương đương bên k6; native dashboard là artifact thêm. Raw gzip lossless là toàn bộ point samples, không phải summary, không đổi đuôi thành JTL. Load/Stress A dùng entrypoint kỹ thuật trước khi có MSSV; named wrapper bổ sung sau có mapping minh bạch ở [test-plan-files.md](docs/test-plan-files.md).

Bốn run B và native dashboards: [Load](results/optimized-load-20261130/k6-dashboard.html), [Stress](results/optimized-stress-20261130/k6-dashboard.html), [Spike](results/optimized-spike-20261130/k6-dashboard.html), [Soak retest](results/optimized-soak-retest-20261130/k6-dashboard.html). [Báo cáo A/B](docs/optimization-bundle-report.md), [raw Soak A](results/soak-20261130-phase8-20/raw.ndjson.gz), [Soak B đầu bị gián đoạn](results/optimized-soak-20261130/interrupted-run.json).

Hai run quay ngày 02/12 được giữ riêng: [Load demo](results/video-load-20261202-092731-430/report/index.html) và [Stress demo](results/video-stress-20261202-094920-745/report/index.html). Load demo thiếu native exit code (null), không đọc thành exit 0; các số liệu vẫn được lưu. Sinh viên chủ động không quay Spike vì tương đồng và đã giải thích trên video; Spike chính thức vẫn đầy đủ.

## Cấu trúc và tái lập

- `performance/scripts/`, `config/`, `workflows/`, `data/`: cần đi cùng nhau; named entrypoint không phải script standalone.
- `results/<run>/`: raw gzip, summary/options/metadata, console/exit code, monitoring, HTML.
- `evidence/phase*/`, `evidence/optimization/`: snapshot, hashes và verification; `evidence/demo/` có provenance/patch demo.
- `docs/`: báo cáo chi tiết, proposal, critique, bugs và checklist.
- `.agents/skills/k6-performance-testing/`: skill generic kèm references/assets/analyzer; [input/output](docs/k6-skill-input-output.md).

Source SUT clone local bị ignore; để tái tạo B, checkout A `85af3ba...` rồi áp [bundle.patch](evidence/optimization/bundle.patch). Cài backend dependencies theo lockfile của SUT; backend reset bảng mỗi startup nên chỉ dùng database test disposable và snapshot trước reset. Công cụ Start/Stop/Invoke trong `performance/tools/` quản lý phiên có PID và output riêng; cấu hình Python local trong `performance/config/machine.local.json` phải trỏ interpreter thật trên máy chạy. Khi chỉ phân tích, giải nén raw gzip ra NDJSON theo yêu cầu analyzer, không cần khởi động backend. Không chạy lại bằng RunId đã có.

HTML nên mở local để xem đầy đủ; GitHub thường hiển thị source HTML. Các file PDF không thay thế raw và dependencies. Repository bàn giao là [vhthawng/software-testing-hw05](https://github.com/vhthawng/software-testing-hw05); trạng thái đồng bộ được ghi trong checklist.

## Self-assessment — sinh viên chốt 100/100

| STT | Tiêu chí | Điểm tối đa | Điểm tự đánh giá |
|---|---|---:|---|
| 1 | Task 1 — Load testing | 30 | 30 |
| 2 | Task 1 — Stress testing | 20 | 20 |
| 3 | Task 1 — Spike testing | 20 | 20 |
| 4 | Task 2 — AI analysis và misinterpretation hunt | 10 | 10 |
| 5 | Task 3 — Continuous Performance Testing proposal | 10 | 10 |
| 6 | Agent Skills | 10 | 10 |
| | **Tổng** | **100** | **100** |

Điểm 100/100 được điền theo yêu cầu trực tiếp của sinh viên, không phải AI tự chấm. Audit đã được double-check, báo cáo tối ưu và proposal đã được sinh viên duyệt; chữ ký audit là họ tên đánh máy theo yêu cầu trực tiếp. Sinh viên đã đọc báo cáo bản cuối, chốt điểm tự đánh giá, không yêu cầu đối chiếu hostname thêm và xác nhận Moodle còn hạn. Trạng thái hồ sơ xem [checklist](docs/submission-review-checklist.md). Ghi chat tự động vẫn tạm dừng; lần này chỉ cập nhật review/thông tin, không nối transcript.
