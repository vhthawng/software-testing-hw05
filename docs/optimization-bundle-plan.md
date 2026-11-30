# Plan — Đánh giá chung gói tối ưu EShop

Sinh viên: **Võ Hữu Thắng — 23120355**. Phạm vi đã được người dùng chốt: áp dụng **index orders + SQLite WAL + cache danh mục/sản phẩm**, đồng thời **sửa BUG-001 xóa giỏ sau checkout thành công**.

**Trạng thái ngày 30/11/2026:** đã triển khai O1–O7 và chạy bốn scenario B. Xem [báo cáo triển khai và retest](optimization-bundle-report.md). Native k6 gates đạt; tiêu chí bổ sung Spike recovery tương đối chưa đạt. Soak đầu bị gián đoạn được bảo toàn, dùng một lượt retest liên tục để so sánh. Các thông số bên dưới được giữ làm kế hoạch gốc.

## Mục tiêu và cách diễn giải

Đánh giá một phiên bản có toàn bộ gói thay đổi, không chạy biến thể chỉ index, chỉ WAL hoặc chỉ cache. Kết quả cho biết hiệu quả tổng thể và regression của gói; không dùng một cặp trước/sau để khẳng định phần trăm cải thiện riêng của từng thành phần.

Baseline A là SUT revision `85af3ba875c88283615e22cb108f13e2fccaf0e9`. Các run Phase 5–8 được giữ nguyên làm baseline lịch sử. Phiên bản B chứa cả bốn thay đổi. Vì B sửa giỏ, chênh lệch RAM/latency có thể đến từ cả thay đổi nghiệp vụ và tối ưu; báo cáo phải công khai điều này.

## Phase O1 — Cố định baseline và bảo toàn bằng chứng

1. Snapshot SQLite bằng backup API trước khi dừng backend. Xác minh PID/session, lưu SUT commit, Node/k6 version, cấu hình máy và hash dataset/scripts.
2. Tạo nhánh SUT riêng, đề xuất `codex/eshop-bundle-optimization`; không sửa đè revision A hoặc rewrite lịch sử.
3. Vì clone eshop-sut hiện bị ignore ở repo bài tập, lưu diff/patch cùng commit nguồn A/B trong artifact của repo bài tập để có thể tái tạo B. Không tự push thay đổi vào repository SUT của giảng viên.
4. Giữ nguyên raw, summary, dashboard, monitoring của A. Run B dùng RunId/thư mục riêng, không ghi đè kết quả cũ.

**Output:** snapshot, environment/provenance, diff dự kiến và mapping A/B. Điều kiện qua phase: rollback về A có thể thực hiện mà không mất raw.

## Phase O2 — Triển khai toàn bộ gói trong một phiên bản

### Index orders

- Tạo index `orders(user_id, id DESC)` trong quá trình init/migration sau khi bảng tồn tại. SUT hiện drop/recreate bảng mỗi startup nên không chỉ tạo index thủ công một lần ngoài lifecycle.
- Readiness chỉ đạt khi index tồn tại; kiểm tra `PRAGMA index_list` và `EXPLAIN QUERY PLAN` cho query history thực tế.
- Không thêm index users/email hoặc đổi schema khác ngoài phạm vi đã chốt. Theo dõi cả checkout vì index tăng công việc mỗi lần ghi order.

### SQLite WAL

- Kiểm tra `sqlite_version()`, journal_mode, synchronous, busy_timeout trên **connection Node thực sự dùng**, không lấy phiên bản thư viện Python làm thay thế.
- Bật và xác nhận `journal_mode=WAL` trước khi chấp nhận traffic. Không tự hạ synchronous/durability để lấy tốc độ. Ghi cấu hình trước/sau và giữ budget timeout 5s của HTTP.
- Thu size của database, `-wal`, `-shm` và thông tin checkpoint có phạm vi rõ. Không chạy checkpoint cưỡng bức trong measurement nếu không phải hành vi đã định nghĩa.
- Snapshot/restore qua SQLite backup API; không copy riêng file .sqlite trong lúc WAL còn dữ liệu chưa checkpoint. Bảo toàn cả dữ liệu đã commit.

### Cache catalog

- Cache in-process cho GET categories, GET products không có search và GET product detail. Bản đầu không cache search query để giữ phạm vi nhỏ và tránh key tăng theo input tùy ý; route search giữ hành vi hiện tại.
- Tham số đề xuất: TTL **60s**, tối đa **256 entries**, loại entry hết hạn và giới hạn kích thước cache. Catalog test ban đầu vẫn 5 sản phẩm/3 categories.
- Không cache cart, orders, token hoặc dữ liệu cá nhân. Giữ nguyên status/payload/kiểu dữ liệu response hiện tại; không sửa các defect ngoài scope trong quá trình thêm cache.
- Sau khi POST/PUT/DELETE product hoặc import-products thực sự ghi thành công, invalidate toàn bộ product list/detail cache. Import có partial success cũng invalidate nếu đã thêm dữ liệu. Sau POST category thành công, invalidate category cache.
- Ngăn query đang in-flight ghi lại cache cũ sau invalidation, ví dụ dùng generation counter khi query bắt đầu và trước cache-set. Error response và product không tồn tại không được cache như dữ liệu thành công.
- Ghi cache hit/miss/eviction theo metric ít cardinality; không log email/token làm label. Cache lạnh khi process mới khởi động, ấm dần trong warm-up; không chủ động làm ấm riêng B để so với A đang lạnh.

### Sửa giỏ sau checkout

- Chỉ thay đổi giỏ sau khi INSERT order thành công. Nếu checkout lỗi, giữ nguyên giỏ.
- Xóa đúng các item đã checkout; bảo vệ trường hợp item mới được thêm trong lúc checkout đang in-flight, không xóa giỏ của user khác.
- Không sửa lockout BUG-002 hoặc tổng tiền/authorization ngoài phạm vi trong gói này. Những bug ngoài scope được báo riêng, không xem là đã sửa.

**Output:** một bản B chứa toàn bộ gói, patch/source revision, tham số WAL/cache. Không benchmark từng tối ưu. Nếu kiểm tra chức năng phát hiện lỗi, sửa lỗi trong cùng gói trước khi đo chính thức.

## Phase O3 — Kiểm tra chức năng và instrumentation trước tải

1. Kiểm tra schema/index và query plan thực tế; xác nhận Node connection đang WAL với synchronous đã công khai.
2. Test checkout: thành công thì giỏ đúng trạng thái mới, thất bại không làm mất giỏ; hai user độc lập; concurrent add/checkout không mất item mới.
3. Test cache: lần đọc đầu miss, lần sau hit; hết TTL phải đọc lại; create/update/delete/import category/product làm dữ liệu mới xuất hiện đúng; không trả dữ liệu sai user hoặc lưu response lỗi.
4. Chạy smoke **1 VU, 5 workflow**, cùng assertions nghiệp vụ hiện có. Kỳ vọng BUG-001 không còn và business correctness của workflow mua hàng đạt 100%.
5. Các bước kiểm tra catalog có thể thêm/xóa sản phẩm, nên snapshot/reset có kiểm soát sau validation để formal run trở lại **5 products, 3 categories, 2 seed users, 0 orders**.
6. Xác minh raw, summary, native dashboard HTML và monitoring xuất thành công, không mở browser và không screenshots.

**Gate:** không chạy bốn scenario chính khi functional tests/smoke/readiness thất bại. Đây là validation của một gói, không phải thử nghiệm hiệu năng riêng từng tối ưu.

## Phase O4 — Chạy bộ bốn test cho B

Giữ open model, 10 HTTP calls/workflow, think-time trung bình 4s ±20%, timeout 5s, gracefulStop 30s, product distribution và dữ liệu CSV tương đương baseline. Mỗi run dùng backend reset riêng và WAL/index/cache được khởi tạo đúng; không reset/restart bên trong run.

| Scenario | Profile giữ nguyên | VU pre/max | Dataset | Danh nghĩa và phạm vi so sánh |
|---|---|---:|---:|---|
| Load | 60s ramp 1→5; 60s warm-up 5; 480s measurement 5; 60s ramp-down | 64/128 | 5.000 khách hàng | 3.030 workflow toàn run; 2.400 starts measurement; khoảng 50 HTTP RPS |
| Stress | 60s baseline 5; ramp 30s lên 10/20/40; mỗi plateau 120s; ramp 30s về 5; recovery 120s; ramp-down 30s | 256/256 | 15.000 | 11.625 workflow toàn run; 4.800 starts danh nghĩa tại plateau 40; kiểm tra thiếu VU/read SLO |
| Spike | baseline 120s tại 5; tăng 5s lên 40; peak 60s; giảm 5s về 5; recovery 180s; ramp-down 30s | 256/256 | 6.000 | 4.200 workflow toàn run; 2.400 starts peak; dashboard period 1s |
| Soak | warm-up 60s 1→20; measurement 720s tại 20; ramp 30s về 5; recovery 90s | 256/256 | 40.000 | 15.855 workflow toàn run; 14.400 starts measurement; khoảng 200 HTTP RPS |

Tổng lịch tải **44 phút 10 giây**, chưa tính setup, drain, snapshot, kiểm tra và phân tích. Dùng số đếm thực tế trong báo cáo, không điền số danh nghĩa thay raw.

Nguồn script/profile phải ghi đúng phiên bản đã chạy. Tên file chính thức theo MSSV **23120355** và ngày thực thi thực tế. Baseline và optimized variant lưu ở thư mục riêng để tránh cùng ngày ghi đè tên test plan hoặc nhầm source; không tự dùng ngày 30/11 nếu test diễn ra ngày khác.

## Phase O5 — Điều kiện đo và an toàn

- Snapshot/reset giữa các run để email không trùng, dung lượng dữ liệu logic ban đầu tương đương. Có thể dùng lại cùng CSV sau reset sạch; không dùng modulo để tái chế tài khoản trong run.
- Với cache, ghi rõ cold/warm và các lần TTL expiry. Với WAL, giữ durability tương đương và thu I/O/file sizes. Giữ hình dạng workload và cỡ catalog như A.
- Theo dõi backend, k6, available RAM, database/WAL size và số user/order. Không coi CPU tổng trên 16 logical processors là mức bão hòa từng thread.
- Giữ guards đã dùng: available RAM <768MiB/15s, private process >1,5GiB/30s, backend chết, severe HTTP failure theo cửa sổ hiện có và deadline theo từng scenario. Collector phải sống hết run; timeout guard Soak cần đủ trên 15 phút.
- Nếu chạm VU ở 40/s, giữ nguyên kết quả. Không tăng VU giữa run hoặc bỏ assertion/đổi SLO để đạt pass.

## Phase O6 — So sánh A/B và tiêu chí chấp nhận

Gate nghiệp vụ: BUG-001 phải được xác minh hết trên B; checkout failure không làm mất giỏ, cache không stale sai và không ảnh hưởng dữ liệu cá nhân. Không tự đóng BUG-001 ngay sau khi code xong; chỉ đóng sau khi retest và đăng bằng chứng được người dùng yêu cầu.

Gate hiệu năng giữ nguyên: read p95 ≤300ms, write p95 ≤800ms, HTTP p99 ≤1500ms, workflow p95 ≤8s, HTTP failure ≤1%, purchase completion ≥99%; Load/Soak không drop. So sánh theo đúng phase/endpoint, không gộp warm-up/peak/recovery hoặc trung bình p95.

| Câu hỏi | Baseline lịch sử | Điều cần đọc ở B |
|---|---|---|
| Load có regression không? | 5/s; read/write p95 7,835/19,416ms | p95 từng endpoint, RPS/TPS và business correctness; một chênh lệch nhỏ chưa chứng minh cải thiện |
| Bậc 40 Stress có tốt hơn không? | Thực đạt 37,117/s; 384 drop toàn run; read p95 576,603ms | Starts thực, drop, read SLO, checkout/history latency, VU; không chỉ nhìn RPS cao hơn |
| Spike phản ứng/hồi phục thế nào? | Peak thực 38,733/s; 76 drop; read p95 459,698ms; xác nhận recovery HTTP tổng ~120s | Cùng peak/ramp, cùng ba cửa sổ 30s; báo riêng diagnostic read/write ≤120% baseline |
| Soak có giữ lợi ích không? | 20/s trong 12 phút; read/write p95 23,210/27,811ms; 0 drop | p95/error/TPS từng phút, RAM/GC nếu có, DB/WAL/checkpoint và giỏ; không kết luận leak từ RAM tăng |

Tính thay đổi latency = (B−A)/A×100%, cùng population; nêu cả ms tuyệt đối, count và giới hạn. Khi A đã bị drop ở peak, A/B không chịu đúng cùng throughput thực: phải báo điều đó, không dùng phần trăm latency một mình như hiệu quả thuần.

Một lượt B so với A lịch sử chỉ là bằng chứng trước/sau có giới hạn. Nếu muốn kết luận nhân quả mạnh hoặc chênh lệch nhỏ/nghi noise, chạy thêm **cặp A/B cùng thời điểm và điều kiện**; mỗi phiên bản vẫn chứa toàn bộ gói tương ứng, không tạo biến thể từng tối ưu. Không bắt buộc thêm lượt ngay từ đầu; quyết định theo kết quả và lưu mọi run.

Nếu B đạt hết bậc 40, chỉ kết luận cải thiện đến mức đã đo. Tìm capacity cao hơn là một kế hoạch mới, không tăng tải tự động. Nếu Soak 20 không giữ được, bảo toàn run fail và cân nhắc mức thấp hơn theo plan endurance; không xóa run thất bại.

## Phase O7 — Artifact và báo cáo

- Source A/B, patch tái lập, cấu hình WAL/cache/index và validation results.
- Bốn raw đầy đủ (gzip lossless nếu lớn), console/stderr/exit code, options, metadata, native k6 dashboard HTML, CPU/RAM/DB/WAL monitoring và snapshots.
- Bảng before/after từng phase/endpoint, correctness, dropped, recovery và endurance; kết luận về **toàn bộ gói**, không chia phần trăm cải thiện cho index/WAL/cache/giỏ.
- Cập nhật evidence retest cho BUG-001 và ghi BUG-002 vẫn ngoài scope. Không sửa lịch sử audit; ghi prompt/output thực tế và để sinh viên xác nhận review mới.

Định nghĩa hoàn tất: gói B tái tạo được; validation/smoke đạt; đủ bốn scenario hoặc có lý do dừng được ghi nhận; bằng chứng/so sánh truy ngược được; mọi giới hạn được công khai. Việc thực thi đã hoàn tất theo phạm vi này; không đồng nghĩa mọi tiêu chí đo đều đạt. Kết quả và ngoại lệ được ghi tại [báo cáo](optimization-bundle-report.md).
