# HW05 — Performance Testing với k6

**Võ Hữu Thắng — MSSV 23120355**
Môn học/lớp: **Kiểm thử phần mềm - CQ2023/3**, FIT, HCMUS.

Giảng viên: **Lâm Quang Vũ**.
Ngày tổng hợp: **02/12/2026**, Asia/Bangkok (UTC+7).
Repository: [vhthawng/software-testing-hw05](https://github.com/vhthawng/software-testing-hw05).

## 1. Tóm tắt kết quả

Bài làm kiểm thử backend EShop bằng k6, dùng cùng workflow khách hàng mới đăng ký và mua hàng cho Load, Stress, Spike và Soak. AI hỗ trợ thiết kế, triển khai, phân tích; sinh viên đã review các nội dung Phase 9 theo xác nhận lưu trong hồ sơ. Ngày 02/12, sinh viên xác nhận đã verify báo cáo tối ưu, chấp nhận proposal và double-check audit. Sinh viên cũng đã xác nhận đọc báo cáo tổng hợp và chốt self-assessment 100/100.

Ở phiên bản gốc A, Load 5 workflow/s và Soak 20 workflow/s đạt các ngưỡng hiệu năng trong cửa sổ quan sát. Stress/Spike đặt 40/s phát thiếu tải và vượt read SLO. Cả bốn run A thất bại correctness do giỏ không được xóa sau checkout. Hai lỗi chức năng đã đăng GitHub: giỏ không xóa và login lockout sai chính sách.

Phiên bản B áp dụng cùng lúc index orders, SQLite WAL, cache catalog và sửa giỏ. Bốn lượt B hợp lệ có HTTP failure 0%, completion/correctness 100%, không drop; Stress/Spike phát được 40/s. Tuy nhiên Spike B **chưa đạt recovery tương đối**, dù đạt SLO tuyệt đối. Soak B đầu bị gián đoạn được giữ nguyên; chỉ dùng một lượt retest liên tục để so endurance. Không quy phần trăm cải thiện cho từng tối ưu hoặc coi 40/s là capacity tối đa.

## 2. Môi trường và phiên bản

| Thành phần | Cấu hình |
|---|---|
| Hostname | DESKTOP-3TLJCRH |
| CPU | AMD Ryzen 7 5700U, 8 nhân /16 logical processors |
| RAM lắp đặt / hệ thống sử dụng được | 8192MB trên dxdiag (~8GiB) / 7.893.950.464 bytes (~7,35GiB) từ CIM |
| OS | Windows 11 Home Single Language, 10.0.26200 |
| Runtime | Node.js v24.20.0, npm 11.19.0, k6 v2.2.0 |
| Backend | Node.js/Express, sqlite3 binding, SQLite |
| Topology | SUT và k6 cùng máy Windows; có tranh chấp CPU/RAM/I/O |
| Revision A | 85af3ba875c88283615e22cb108f13e2fccaf0e9 |
| Revision B | 98405519ba0f85285dadc75cc91c256a8599cbc9 |
| URL các run chính | http://127.0.0.1:3000 |
| URL demo performance 02/12 | http://127.0.0.1:3002, database riêng |

Nguồn: [environment Phase 1](evidence/phase1/environment.json), [báo cáo chuẩn bị](docs/phase1-report.md), [cấu hình demo](docs/demo-environment.md). Binding SQLite Node thực tế của B là 3.52.0. SQLite Python dùng để đọc snapshot là công cụ khác, không thay cho phiên bản binding Node. Hostname trong ảnh khớp environment HW05; sinh viên không yêu cầu đối chiếu thêm với bài trước. Ảnh phần cứng đã được sinh viên cung cấp, lưu nguyên bytes. Sinh viên quyết định không bổ sung ảnh resource monitor/scenario/bug riêng, dùng video và bằng chứng số liệu hiện có.

![Ảnh dxdiag do sinh viên cung cấp, hiển thị 02/12/2026 11:31:04](evidence/screenshots/hardware-dxdiag.png)

Ảnh: DESKTOP-3TLJCRH, Dell Inspiron 5515, Ryzen 7 5700U (16 CPUs), RAM 8192MB, Windows 11 build 26200. [Nguồn và checksum ảnh](evidence/screenshots/hardware-image-provenance.json).

## 3. Phạm vi và workflow

Workflow: **register → login → categories → product listing → product detail → add cart → view cart → checkout → order history → cart after checkout**. Mỗi iteration là một khách hàng mới, một sản phẩm quantity 1, không coupon, gồm 10 HTTP requests nếu đi đủ các bước.

| Nhóm | API được sử dụng | Yêu cầu chức năng |
|---|---|---|
| Auth-heavy | POST /api/register, POST /api/login | FR-01, FR-02 |
| Read-heavy | GET /api/categories, /api/products, /api/products/:id | FR-05, FR-06 và dữ liệu danh mục |
| Transactional | POST/GET /api/cart, POST /api/checkout, GET /api/orders/my-orders | FR-07, FR-08, FR-11 |

Source và API thực được đọc trước khi tạo payload. Token/user/order ID lấy từ response; không chia sẻ token giữa khách hàng. Assertion xác nhận HTTP, JSON, user/token, sản phẩm/giá, giỏ trước checkout, order đúng user/tổng tiền/địa chỉ/trạng thái và giỏ sau checkout. Bước phụ thuộc dừng nếu dữ liệu trước đó không hợp lệ; lỗi nghiệp vụ vẫn được ghi nhận. HTTP 200 chưa đủ chứng minh thành công nghiệp vụ.

Workflow mua hàng dùng login hợp lệ; không cố tình gây lockout trong tải đo. Probe chức năng riêng đã phát hiện BUG-002. Snapshot/reset có kiểm soát giữa run khôi phục seed và attempts; không retry sai mật khẩu hoặc reset lockout bên trong measurement để che lỗi.

## 4. Dữ liệu, model và calibration

Đầu mỗi run sạch: **5 sản phẩm, 3 danh mục, 2 seed users, 0 orders**. CSV gồm row_id, name, email, password, shipping_address, product_id, quantity. Mỗi iteration lấy một dòng độc lập, không modulo; có parser/validation và hash. Phân bố đều trên 5 product IDs, không hiểu số dòng CSV là số người dùng đồng thời.

| Dataset | Số khách hàng chuẩn bị | Mục đích |
|---|---:|---|
| smoke.csv | 100 | Xác minh workflow; run chính dùng 5 dòng |
| calibration.csv | 2.000 | Thử 1, 2, 5 workflow/s |
| load.csv | 5.000 | Load |
| stress.csv | 15.000 | Stress |
| spike.csv | 6.000 | Spike |
| soak.csv | 40.000 | Soak |

Chọn **open arrival model** để duy trì tốc độ bắt đầu workflow theo lịch và quan sát thiếu tải qua dropped_iterations. Workflow/s là starts/s, không phải HTTP RPS hay purchase TPS. Think-time trung bình 4s ±20%; HTTP timeout 5s, graceful stop 30s. VU là tài nguyên để thực hiện iterations đang diễn ra, không phải toàn bộ lượng khách CSV.

Calibration read p95 ở 1/2/5 workflow/s lần lượt khoảng 3,319/2,959/7,918ms; write 20,332/18,941/19,632ms. Mỗi mức chỉ đo một lần; độ trễ thấp hơn ở 2/s chưa chứng minh tăng tải làm hệ thống nhanh hơn. L=5 được chọn làm tải cơ sở thực nghiệm, không phải tải thị trường đã có telemetry. Xem [Phase 4](docs/phase4-report.md).

## 5. Test plans và SLO

| Scenario | Profile | VU pre/max |
|---|---|---:|
| Load — 660s | Ramp 60s 1→5/s; warm-up 60s tại 5; đo 480s tại 5; ramp-down 60s | 64/128 |
| Stress — 690s | Baseline 60s tại 5; ramp 30s tới 10/20/40, giữ mỗi bậc 120s; ramp 30s về 5, recovery 120s; ramp-down 30s | 256/256 |
| Spike — 400s | Baseline 120s tại 5; tăng 5s lên 40; peak 60s; giảm 5s về 5; recovery 180s; ramp-down 30s | 256/256 |
| Soak — 900s | Warm-up 60s 1→20; đo 720s tại 20; ramp 30s về 5; recovery 90s | 256/256 |

| Metric | Ngưỡng đã chọn |
|---|---|
| Read/write p95 | ≤300/800ms trong các phase đo đã định nghĩa |
| HTTP p99 | ≤1.500ms |
| Workflow p95, gồm think-time | ≤8s |
| HTTP failure / purchase completion | ≤1% / ≥99% |
| Business correctness | 100%, gate riêng |
| Script/dataset errors | 0 |
| Drops | Load/Soak không drop; Stress/Spike báo tải thực và drops |

Đây là SLO thực nghiệm của bài, không do đề cung cấp và chưa là SLA production. Stress/Spike phân biệt bậc vượt SLO với guards an toàn. Spike recovery bổ sung yêu cầu ba cửa sổ 30s đầy đủ liên tiếp: HTTP tổng p95 ≤120% baseline của chính run, lỗi ≤1%, completion ≥99%, không drop. Không dùng read/write diagnostic thay thế HTTP tổng gate hoặc ngược lại.

Guards: free RAM <768MiB trong 15s, private process >1,5GiB trong 30s, backend chết, HTTP failure >50% trong 30s và deadline từng scenario. Collector theo dõi cả backend/k6, free RAM và DB/WAL/SHM ở B. Snapshot dùng SQLite backup API trước reset, không copy riêng database live trong WAL.

Các named entrypoints là [Load](performance/scripts/23120355_Load_20261130.js), [Stress](performance/scripts/23120355_Stress_20261130.js), [Spike](performance/scripts/23120355_Spike_20261130.js), [Soak](performance/scripts/23120355_Soak_20261130.js). Load/Stress A ban đầu chạy entrypoint kỹ thuật trước khi có MSSV; named wrappers được thêm sau, không đổi metadata lịch sử. Spike/Soak và B dùng named wrappers. Dependencies trong performance/config, workflows, data cần đi kèm. [Mapping đầy đủ](docs/test-plan-files.md).

## 6. Kết quả phiên bản gốc A

Percentile tính từ mẫu gốc cùng operation/phase, gồm mọi response, không lấy trung bình p95. HTTP phát metric ở thời điểm hoàn tất; phase tag được chọn khi bắt đầu request. Starts và completion tại biên phase thuộc population khác nhau.

| Cửa sổ | Starts/s thực | HTTP RPS | Read p95 ms | Write p95 ms |
|---|---:|---:|---:|---:|
| Load, 480s | 5,000 | 49,990 | 7,835 | 19,416 |
| Stress 10, 120s | 10,000 | 99,942 | 11,915 | 18,903 |
| Stress 20, 120s | 20,000 | 199,858 | 21,484 | 26,188 |
| Stress 40, 120s | 37,117 | 368,975 | 576,603 | 613,058 |
| Spike peak, 60s | 38,733 | 374,883 | 459,698 | 468,151 |
| Soak, 720s | 20,000 | 199,985 | 23,210 | 27,811 |

Load/Soak đạt gate hiệu năng, Stress/Spike peak vượt read p95 300ms. Stress có 384 drops, Spike 76, đều chạm 256 VU; không đồng nhất drop với HTTP 5xx. Chưa tách generator khỏi SUT, nên cảnh báo thiếu VU chưa chứng minh bottleneck chỉ nằm ở backend.

HTTP failure bằng 0 và purchase completion 100%, nhưng business correctness bằng 0 vì BUG-001. Không gọi toàn test A là PASS. Native exit code fail được giữ nguyên; không bỏ assertion giỏ để lấy kết quả xanh. [Phân tích đầy đủ và nguồn raw](docs/phase9-report.md).

Stress recovery read/write p95 7,922/18,912ms, đạt SLO. Spike A xác nhận recovery HTTP tổng khoảng 120s; read/write diagnostic riêng chưa có ba bucket liên tiếp đạt. Mức endurance quan sát là **20 workflow/s, khoảng 200 HTTP RPS, trong 12 phút measurement**. Đây là mức đã đo ổn định về hiệu năng, vẫn có lỗi correctness A, không phải trần tuyệt đối hoặc chứng minh ổn định nhiều giờ.

## 7. Tối ưu cùng gói và retest B

Theo lựa chọn sinh viên, áp dụng cùng một phiên bản: index orders(user_id,id DESC), WAL giữ synchronous FULL/timeout 1000ms, cache catalog TTL 60s/256 entries có invalidation, và chỉ xóa các item đã checkout sau INSERT thành công. Bảo vệ item mới thêm khi checkout đang chờ, giữ giỏ nếu INSERT lỗi. Không sửa lockout BUG-002 hoặc tổng tiền client ngoài scope.

Đã có preflight, smoke 1 VU/5 workflow, 15 kiểm tra API cuối và 16/16 unit tests. Query plan xác nhận dùng index trên Node SQLite binding. Cấu hình cache/index/WAL, snapshot và [patch tái tạo](evidence/optimization/bundle.patch) được lưu trong [báo cáo gói tối ưu](docs/optimization-bundle-report.md).

| Cửa sổ B | Starts/s | Read p95 ms | Write p95 ms | Drop toàn run |
|---|---:|---:|---:|---:|
| Load measurement | 5 | 2,148 | 7,174 | 0 |
| Stress plateau 40 | 40 | 6,310 | 11,902 | 0 |
| Spike peak | 40 | 4,855 | 9,745 | 0 |
| Soak retest measurement | 20 | 3,709 | 8,449 | 0 |

Bốn run hợp lệ exit 0, completion/correctness 100%, HTTP lỗi 0%. Toàn run có lần lượt 3.029/11.624/4.199/15.854 workflows và orders được snapshot kiểm chứng. A/B là trước/sau lịch sử một lượt, không random hóa; tại peak A không phát đủ còn B phát đủ nên khác throughput thực. Chỉ đánh giá hiệu quả tổng gói, không quy hiệu quả riêng từng thành phần.

**Ngoại lệ Spike B:** baseline HTTP p95 5,246ms; trần recovery 6,296ms. Các bucket recovery đều cao hơn trần, chưa xác nhận ba bucket đạt. Recovery toàn phase vẫn dưới SLO tuyệt đối. Không thay gate hoặc chạy lại Spike để có PASS.

**Soak B đầu bị gián đoạn:** gap collector 128,281s và EOF/reset, exit 99, 2.387 drops; chưa chứng minh nguyên nhân. Giữ [run bị gián đoạn](results/optimized-soak-20261130/interrupted-run.json), không dùng để kết luận endurance liên tục. Chỉ chạy lại một lần, cùng profile; retest không gap lớn và đạt. Retest có yêu cầu tạm ES_SYSTEM_REQUIRED, không đổi power plan; công khai khác biệt này.

## 8. CPU/RAM và cách đọc monitoring

Số sau là sampled peak toàn run của backend B, không chỉ measurement. CPU chuẩn hóa trên tổng 16 logical processors; một thread bận có thể chỉ chiếm khoảng 6,25% tổng. Working set và private bytes là hai đại lượng khác nhau; không cộng chúng thành tổng RAM.

| Run B | Backend CPU peak % | Working set MiB | Private MiB |
|---|---:|---:|---:|
| Load | 1,54 | 117,32 | 140,04 |
| Stress | 5,70 | 121,61 | 143,35 |
| Spike | 4,25 | 130,55 | 144,41 |
| Soak retest | 3,79 | 122,11 | 144,18 |

B collector max gap khoảng 1,15–1,25s. WAL peak khoảng 4,13–4,15MB, SHM 32.768 bytes. Chưa đo trực tiếp checkpoint latency, IOPS hoặc GC, không suy nguyên nhân từ file size/working set. Native k6 dashboard chứa metrics k6; CPU/RAM backend đến từ monitoring.csv/report riêng. Sinh viên sử dụng Task Manager trong video làm bằng chứng trình bày tài nguyên và quyết định không bổ sung ảnh monitor riêng.

## 9. Ba report views và artifact

| Scenario | View riêng theo k6 | Bản A | Bản B |
|---|---|---|---|
| Load | Run Summary: stages, throughput, latency/SLO | [HTML](results/load-20261130-0008/report/index.html) | [HTML](results/optimized-load-20261130/report/index.html) |
| Stress | Endpoint × Load Stage Aggregate | [HTML](results/stress-20261130-phase6/report/index.html) | [HTML](results/optimized-stress-20261130/report/index.html) |
| Spike | Timeline & Recovery: timeline/resource/recovery windows | [HTML](results/spike-20261130-phase7/report/index.html) | [HTML](results/optimized-spike-20261130/report/index.html) |

Ba view là ba báo cáo tùy biến từ dữ liệu k6; native dashboard là artifact thêm, không tính ba bản cùng dashboard thành ba report types. Stress A không có native dashboard vì thiếu sót đã ghi nhận, nhưng có Aggregate HTML; B có native dashboard đầy đủ. Không giả bổ sung native dashboard A.

Mỗi thư mục run có raw NDJSON đầy đủ nén gzip lossless, native summary, exit/metadata, monitoring và HTML. Đây là output tương đương dành cho k6, không đổi đuôi thành JTL. Snapshot/checksum/verification nằm trong evidence từng phase và evidence/optimization. Giải nén raw khi công cụ yêu cầu NDJSON chưa nén; giữ source/context để tái lập.

## 10. Bugs, AI analysis và human review

- [BUG-001 — GitHub #1](https://github.com/vhthawng/software-testing-hw05/issues/1): giỏ không xóa sau checkout. Tái hiện trên A, đã sửa và retest cục bộ trên B; issue đã được cập nhật retest ngày 02/12 theo yêu cầu sinh viên và vẫn mở.
- [BUG-002 — GitHub #2](https://github.com/vhthawng/software-testing-hw05/issues/2): attempts tăng 2, khóa sau hai lần sai, khoảng 180s thay vì chính sách ba lần/30s. Probe ngoài tải; chưa sửa, issue vẫn mở.

Hai issues có steps/expected/actual và bằng chứng file; sinh viên quyết định không bổ sung screenshot bug. [Danh mục bug](docs/issues/README.md).

AI analysis đã kiểm tra 124 artifact lịch sử và đối chiếu 295 endpoint-phase populations bằng analyzer của skill; báo [verification](evidence/phase9/verification.json). Các sai sót thực gồm bỏ native Stress dashboard dù chỉ được yêu cầu bỏ ảnh, và thiếu CPU/RAM trong tổng kết đầu. Chúng là thiếu sót thực thi/bàn giao, không phải lỗi đọc metric. Các nhận định metric định lượng đã đối chiếu là đúng; không tạo lỗi metric giả để đủ số lượng. Xem [misinterpretation hunt](docs/phase9-misinterpretation-hunt.md) và [phân loại đề xuất khả thi/hallucinated](docs/phase9-optimization-review.md).

Sinh viên giải trình đã có kinh nghiệm seminar về performance testing, có thể đọc/đối chiếu metric và đã chủ động đặt prompt thảo luận với AI để làm rõ, hiểu đúng số liệu. Sinh viên xác nhận các trao đổi này có trong audit và không yêu cầu kiểm tra lại. Việc review giữ những nhận định đúng là đúng, không tạo lỗi đọc raw giả; xem [giải trình của sinh viên](docs/student-metric-review.md). Các bản Phase 9/AI Critique đã được sinh viên review theo M212. Ngày 02/12, sinh viên xác nhận đã đọc/verify báo cáo tối ưu, proposal và double-check các kết quả audit; đây là xác nhận của sinh viên, không phải AI tự đánh giá thay.

## 11. Continuous Performance Testing proposal

Đề xuất controller kiểm tra SHA SUT mỗi 30 phút hoặc nhận repository_dispatch nếu có quyền webhook. Repo SUT và repo test riêng, nên push repo test không tự theo dõi thay đổi SUT. Pin target/test SHA và hash data, đọc diff: backend/DB/auth/cache/dependency hoặc workload đổi thì chạy; tài liệu thuần túy bỏ qua, diff không rõ vẫn chạy. Runner độc quyền, môi trường disposable, seed/cấu hình tương thích; giữ actual trigger time vì lịch có thể trễ.

```mermaid
flowchart TD
    A[Commit SUT hoặc test] --> B{Có ảnh hưởng hiệu năng?}
    B -- Không --> C[Ghi lý do bỏ qua]
    B -- Có --> D[Pin SHA, khóa runner, reset dữ liệu]
    D --> E[Readiness và smoke 1 VU /3 iterations]
    E --> F{Hợp lệ và đúng nghiệp vụ?}
    F -- Không --> G[Giữ failure và artifact]
    F -- Có --> H[Warm-up 60s + đo 180s tại 5 workflow/s]
    H --> I[Kiểm tra tải thực, correctness, SLO và p95 regression]
    I --> J[PASS /FAIL /INCONCLUSIVE, lưu raw và monitoring]
```

PR check đề xuất 1 phút warm-up +3 phút measurement tại 5 workflow/s, VU 64/128; profile CI mới cần được code/inspect và tạo reference mới. Không gọi load.js measurement 480s rồi giả là 180s. Stress/Spike trước release hoặc thay đổi lớn; Soak khi có thay đổi liên quan/lịch riêng, không chạy bộ dài trên mọi commit.

Reference lấy từ ba run hợp lệ cùng runner/profile, median của ba run p95 từng endpoint, không gọi là p95 gộp. Cảnh báo lớn khi p95 tăng đồng thời >20% và >100ms. Vì B chỉ vài ms, thêm advisory >20% và delta >5ms read/>10ms write, cần calibration noise trước khi block release. Giữ các absolute SLO/correctness gates. Một lượt xác nhận tối đa khi nghi regression; hai lượt mâu thuẫn là inconclusive, không retry tới xanh. Human review trước promote reference; đổi runner/profile/data cần reference version mới.

Trade-off: lọc diff giảm chi phí nhưng có thể bỏ sót dependency/config; runner riêng giảm noise nhưng có queue/chi phí máy; test ngắn phản hồi nhanh nhưng bỏ sót leak/endurance; relative gate nhạy với p95 nhỏ, absolute floor giảm false alarm nhưng bỏ sót chênh lệch nhỏ. Giữ cả raw/failure và một lượt xác nhận làm tăng storage/thời gian nhưng giúp kiểm chứng. Proposal chưa triển khai CI hoặc có benchmark noise. [Thiết kế chi tiết và flowchart đầy đủ](docs/phase10-continuous-performance-proposal.md).

## 12. Agent skill và video demo

Skill generic: [k6-performance-testing](.agents/skills/k6-performance-testing/SKILL.md). Input gồm source/API contract, workflow, data/auth, workload/SLO/phạm vi chạy hoặc raw/metadata khi chỉ phân tích. Output theo yêu cầu: test plan/script/assertions/data, raw/summary/dashboard/monitoring nếu thực thi, và phân tích/report có giới hạn. Analyzer Python trong skill xuất JSON; dashboard và resource collector cần được cấu hình riêng. Không đồng nhất gọi skill với việc đã thực thi test. [Input/output chi tiết](docs/k6-skill-input-output.md).

| Video do sinh viên cung cấp | Link |
|---|---|
| Agent skill demo | [YouTube — siVMF85FNkk](https://youtu.be/siVMF85FNkk) |
| Performance testing demo | [YouTube — Zlo52LXuqNM](https://youtu.be/Zlo52LXuqNM) |

Sinh viên đã xác nhận ngày 02/12 rằng hai video đạt và không yêu cầu kiểm tra lại. Phần performance minh họa Load/Stress; Spike không quay thêm vì tương đồng và lý do này đã được sinh viên giải thích trong video. Ghi nhận theo xác nhận của sinh viên, không mô tả như có run Spike quay mới hoặc như AI đã xem video.

## 13. Dữ liệu quay ngày 02/12, tách khỏi run chính

Đã bảo toàn hai run thực từ worktree video trong repo chính, giữ metadata/provenance, raw gzip, report và monitoring. Không có run Spike quay mới: sinh viên chủ động lược phần này vì tương đồng và đã giải thích trên video; Spike A/B chính thức vẫn được giữ đầy đủ.

| Run quay | Tải chính | Read/write p95 ms | Correctness | Native exit |
|---|---|---|---|---|
| [Load](results/video-load-20261202-092731-430/report/index.html) | 5/s, 480s đo | 2,222 /12,179 | 100% | null: chưa thu được mã |
| [Stress](results/video-stress-20261202-094920-745/report/index.html) | 40/s plateau | 5,970 /11,579 | 100% | 0 |

Load demo có 2.400 starts/480s, 50,0125 HTTP RPS, 0 drops/lỗi, các metric gates đạt; không nói exit 0 khi metadata là null. Report đã ghi giới hạn đó và thêm bảng/biểu đồ CPU/RAM từ CSV. Stress demo có 11.624 workflows/116.240 HTTP toàn run, 0 drops/lỗi, peak VU 185, recovery đạt SLO. [Provenance và patch demo](evidence/demo/provenance.json). Backend video đã snapshot và tắt; không khởi động lại trong lượt tổng hợp báo cáo.

<!-- pagebreak -->

## 14. AI Critique — 243 từ

Đoạn dưới giữ nguyên bản sinh viên đã đọc/review theo M212. Bản riêng: [Markdown](docs/ai-critique.md), [PDF](docs/ai-critique.pdf).

AI giúp tổ chức workload, tạo script k6 và tổng hợp nhiều phép đo, nhưng chất lượng đầu ra vẫn phụ thuộc cách xác định phạm vi. Một thiếu sót thực tế là AI tắt dashboard Stress khi yêu cầu chỉ loại bỏ ảnh chụp. Việc xuất HTML không cần mở trình duyệt, nên quyết định đó làm thiếu một artifact hữu ích. Trong phân tích số liệu, cần phân biệt HTTP failure, check failure và correctness nghiệp vụ. Các lượt mua hàng có HTTP thành công nhưng giỏ không được xóa; chỉ nhìn latency hoặc mã trạng thái sẽ bỏ sót lỗi. Tương tự, tải đặt 40 workflow mỗi giây không đồng nghĩa đã phát đủ tải khi k6 chạm trần VU. Kết luận capacity phải dùng tốc độ thực đạt và dropped iterations. Việc kiểm tra độc lập bằng raw, summary và snapshot giúp hạn chế suy diễn. Tuy nhiên, cùng một dữ liệu được hai chương trình xử lý không thay thế một lượt thử độc lập. Snapshot cho thấy thiếu index chỉ hỗ trợ đề xuất kiểm chứng, chưa xác nhận database là nguyên nhân chính. Bài học của tôi là vừa xem báo cáo vừa hỏi lại AI để kiểm chứng những vấn đề chưa rõ và hiểu bài toán. Cần yêu cầu AI giải thích population, đơn vị, giả định và giới hạn, rồi đối chiếu bằng chứng trước khi chấp nhận kết luận hoặc tối ưu.

## 15. Khai báo AI, giới hạn và hồ sơ cần xác nhận

AI đã hỗ trợ thiết kế, tạo script/data, phân tích và biên soạn báo cáo. Nguồn raw/process telemetry/snapshot đến từ thực thi công cụ. Video và lời thuyết minh do sinh viên cung cấp; không tạo giả self-assessment hoặc bằng chứng. [AI Audit Markdown](ai-audit.md) và [PDF](ai-audit.pdf) đã cập nhật theo xác nhận double-check ngày 02/12: lớp/giảng viên, review, kết luận theo ý sinh viên, Mandatory Disclosure và chữ ký họ tên đánh máy được điền theo yêu cầu trực tiếp. Không tạo ảnh chữ ký tay/chữ ký số; transcript và phụ lục nguyên văn giữ nguyên, không bật watcher hoặc nối chat.

Giới hạn: cùng máy, catalog nhỏ, một bộ B so với A lịch sử, soak chỉ 12 phút measurement, chưa có profiling nguyên nhân sâu, ảnh monitor/scenario/bug riêng không được bổ sung theo quyết định sinh viên; ảnh dxdiag đã có, video được sinh viên xác nhận đạt với phạm vi Load/Stress nêu trên. Nhận định chưa có đủ bằng chứng được giữ ở mức giả thuyết. Không tuyên bố tất cả test đạt, không gọi 40/s là capacity tối đa.

README có self-assessment 100/100 theo lựa chọn sinh viên; [checklist rà soát](docs/submission-review-checklist.md) ghi nhận báo cáo đã đọc, điểm tự chấm đã chốt và Moodle còn hạn; phạm vi ảnh/log đã được sinh viên chốt. [Git log dạng text](git-log.txt) ghi các bước thực hiện. Thư mục nộp và ZIP tên 23120355_HW05_AI_Performance_100 được tạo theo yêu cầu mới nhất; không tự nộp Moodle.

## Tài liệu nguồn

- [Đề HW05](2026.HW05.Performance%20Testing_En.pdf), đặc biệt Task 1–3 và Submission Regulations.
- [SUT EShop](https://github.com/ttbhanh/eshop-sut), source revision ghi trong metadata.
- [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/) và [web dashboard](https://grafana.com/docs/k6/latest/results-output/web-dashboard/), tham khảo trong proposal.
- [Hướng dẫn skill và tài liệu tham chiếu](.agents/skills/k6-performance-testing/SKILL.md), [verification Phase 9](evidence/phase9/verification.json), [comparison A/B](evidence/optimization/comparison.csv).
