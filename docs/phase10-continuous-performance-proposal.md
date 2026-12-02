# Đề xuất Continuous Performance Testing cho EShop

> **Sinh viên xác nhận 02/12/2026:** Võ Hữu Thắng đã đọc, verify và chấp nhận proposal continuous performance testing; không yêu cầu CI thật vì đề yêu cầu đề xuất. Nguồn: [xác nhận sinh viên](../evidence/submission/student-confirmation-20261202.json).

Sinh viên: **Võ Hữu Thắng — 23120355**. Ngày soạn: **30/11/2026**, Asia/Bangkok.

## Mục tiêu và phạm vi

Đề xuất xây dựng pipeline kiểm thử hiệu năng liên tục cho backend EShop: theo dõi thay đổi mã nguồn, lựa chọn phép thử phù hợp, phát hiện suy giảm p95 và lưu bằng chứng để hỗ trợ quyết định chấp nhận thay đổi. Pipeline kết hợp kiểm tra tính đúng nghiệp vụ, SLO tuyệt đối và so sánh với baseline có phiên bản.

Phạm vi gồm cơ chế kích hoạt, môi trường thực thi, dữ liệu, lịch tải, tiêu chí đánh giá, quản lý baseline và chi phí vận hành. Các cấu hình dưới đây là thiết kế đề xuất; cần triển khai thử và đo độ nhiễu trên runner trước khi dùng làm release gate.

Đề xuất dùng lại workflow New Customer Registration & Purchase, bao phủ auth-heavy, read-heavy và transactional. Mỗi workflow có 10 HTTP requests, sử dụng một dòng CSV và tài khoản độc lập, có assertion cho token, sản phẩm, giỏ, order history và giỏ sau checkout. Xem [kết quả A/B](optimization-bundle-report.md) và [phân tích baseline A](phase9-report.md).

## Vì sao cần pipeline này?

Các run thủ công cho thấy HTTP thành công chưa đủ để kết luận đúng: A có purchase completion 100% nhưng business correctness 0% vì BUG-001. Stress A đặt 40 workflow/s chỉ phát 37,117/s; đọc p95 mà bỏ qua drops sẽ làm sai so sánh. B cải thiện latency và correctness, nhưng Spike B chưa đạt recovery tương đối. Pipeline phải đánh giá correctness, tải thực đạt, môi trường và latency riêng, đồng thời giữ bằng chứng của các lượt thất bại.

Mục tiêu PR check là phát hiện regression ở tải đại diện thấp, không tự động tìm capacity trên mỗi commit. Stress/Spike/Soak phục vụ đánh giá sức chịu tải và ổn định được tách sang lượt có kiểm soát.

## Theo dõi commit đúng repository

Mã nguồn SUT và bộ kiểm thử nằm ở hai repository riêng. Pipeline cần theo dõi revision của cả hai để xác định chính xác phiên bản ứng dụng và workload được đo. Đề xuất một controller kiểm tra SHA của nhánh SUT được cấu hình mỗi 30 phút; so với SHA cuối đã xử lý, lấy diff và pin SHA đích khi triển khai test. Nếu có quyền cấu hình sự kiện từ repository SUT, có thể dùng webhook gọi `repository_dispatch` để giảm độ trễ.

Push/PR trong repo test cũng được xét nếu thay workflow, assertion, dữ liệu hoặc cấu hình runner. Tài liệu thuần túy có thể bỏ qua tải. Nếu đổi schema/SQL, backend handlers, auth, dependencies/lockfile, cache hoặc workload thì chạy. Diff không phân loại được hoặc chạm file cấu hình chung thì chạy thay vì đoán không ảnh hưởng. Cho phép chạy tay khi cần xác nhận.

GitHub hỗ trợ workflow theo sự kiện, lịch hoặc trigger thủ công; `repository_dispatch` dùng cho sự kiện từ bên ngoài repo. Đây là lựa chọn triển khai được tham khảo từ [GitHub Workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows) và [Events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows). Lịch có thể trễ, nên lưu actual trigger time và target SHA; không cam kết thời điểm chạy chính xác.

## Flowchart

```mermaid
flowchart TD
    A[Poll SUT SHA hoặc nhận sự kiện / chạy tay] --> B{SHA mới hoặc đổi test?}
    B -- Không --> C[Ghi lý do bỏ qua]
    B -- Có --> D{Diff ảnh hưởng backend / DB / workload?}
    D -- Không --> C
    D -- Có / chưa chắc --> E[Pin SHA và lấy khóa runner độc quyền]
    E --> F[Deploy test riêng, reset seed, ghi môi trường]
    F --> G{Readiness và collector hợp lệ?}
    G -- Không --> X[ENVIRONMENT INVALID: giữ bằng chứng]
    G -- Có --> H[Smoke 1 VU, 3 iterations]
    H --> I{Assertions đạt?}
    I -- Không --> Y[FUNCTIONAL FAIL: dừng tải dài, giữ bằng chứng]
    I -- Có --> J[Warm-up 60s + đo 180s tại 5 workflow/s]
    J --> K{Run liên tục và tải phát đủ?}
    K -- Không --> Z[Phân loại drop / interruption / generator limit]
    K -- Có --> L{Correctness và SLO đạt?}
    L -- Không --> N[PERFORMANCE hoặc BUSINESS FAIL]
    L -- Có --> M{Có baseline tương thích?}
    M -- Không --> O[Chưa kết luận regression; thu reference]
    M -- Có --> P[So p95 theo endpoint và ngưỡng delta]
    P --> Q{Có nghi regression?}
    Q -- Không --> R[PASS trong phạm vi đã đo]
    Q -- Có --> S[Tối đa 1 lượt xác nhận; giữ cả hai]
    S --> T[Confirmed / inconclusive; human review]
    X --> U[Lưu artifact và cleanup]
    Y --> U
    Z --> U
    N --> U
    O --> U
    R --> U
    T --> U
```

## Môi trường và dữ liệu

1. Runner chuyên dụng hoặc máy test có khóa độc quyền, một job performance tại một thời điểm. Không chạy hai backend dùng cùng SQLite/port. Cấu hình so sánh phải cùng OS, CPU/RAM, Node/k6/SQLite binding, power mode và topology. Có thể dùng self-hosted runner nếu kiểm soát được tải nền; GitHub-hosted runner cần reference riêng, không dùng trực tiếp p95 của laptop này.
2. Pin SUT SHA, test SHA, lockfile và hash CSV. Deploy trong workspace test riêng; việc SUT hiện reset/seed mỗi startup chỉ phù hợp môi trường disposable, không áp dụng startup này lên dữ liệu thật.
3. Mỗi run bắt đầu 5 products, 3 categories, 2 seed users, 0 orders; dùng CSV cùng schema/phân bố 5 sản phẩm. Smoke và load có tập email độc lập, hoặc reset sạch giữa hai lượt; không modulo tái dùng tài khoản và không reset lockout trong measurement.
4. Ghi database readiness/WAL/synchronous/cache configuration. Baseline và candidate cùng policy warm-up; giữ TTL 60s nếu đo bản cache hiện tại. Không prewarm riêng candidate.
5. Thu backend và generator CPU/private/working set, free RAM, DB/WAL/SHM khoảng 1s/lần. CPU chuẩn hóa theo logical processors nhưng vẫn cần cảnh giác saturation của một thread. Theo dõi max sample gap; gap >5s làm run không đủ bằng chứng liên tục và cần phân loại, không tự gọi SUT chậm.

## Lịch test và budget đề xuất

| Lượt | Cấu hình | Dữ liệu / lượng giao dịch | Mục đích |
|---|---|---|---|
| Smoke | 1 VU, **3 iterations**, tối đa 2 phút | 3 tài khoản; tối đa 30 HTTP nếu workflow đủ bước | Kiểm tra auth/correlation/assertions và xuất artifact |
| PR regression check | 60s warm-up + 180s measurement tại **5 workflow/s**, graceful stop 30s; pre/max VU **64/128** | Danh nghĩa 1.200 starts, 900 trong measurement; CSV ít nhất 1.500 dòng, có thể dùng load.csv 5.000 dòng hiện có | p95/error/correctness ở tải ổn định |
| Stress / Spike | Giữ profile đã đo: Stress 690s và Spike 400s, peak 40/s, 256/256 VU | Dùng stress.csv 15.000 và spike.csv 6.000 | Theo yêu cầu hoặc trước release, sau thay đổi DB/cache/auth lớn |
| Soak | Giữ profile 900s, measurement 720s tại 20/s, 256/256 VU | soak.csv 40.000; danh nghĩa 15.855 starts | Nightly khi có thay đổi liên quan; nếu không đổi có thể bỏ qua |

Tạo profile CI riêng để cố định thời lượng và dữ liệu của pipeline. Các script thủ công hiện có dùng measurement 480s cho Load và 5 iterations cho Smoke, nên cần điều chỉnh cấu hình riêng thành 180s/3 iterations và kiểm tra effective options trước khi tích hợp. Các run lịch sử là cơ sở chọn L=5; baseline CI cần được thu bằng chính profile mới.

Budget nominal một PR: smoke khoảng 12–15s nếu mỗi workflow ~4s, cộng 240s load và thời gian drain/setup. Khoảng 4–6 phút là ước lượng lập kế hoạch, không là số đo pipeline. Một lượt xác nhận tăng thêm khoảng 4–6 phút. Stress+Spike+Soak có lịch tải tổng 1.990s (~33 phút 10s), chưa tính reset/drain; không chạy tất cả trên mọi commit.

Giữ guards từ test hiện tại: free RAM <768MiB trong 15s, private process >1,5GiB trong 30s, backend chết, HTTP failure >50% trong 30s và deadline theo profile. Chạm guard phải giữ nguyên safety reason. Không tăng VU tự động để che drop, không retry vô hạn. Các giá trị là budget của máy đã đo, phải đánh giá lại khi đổi runner.

## Gate và so p95

### Gate tuyệt đối và tính hợp lệ

Trong measurement: read p95 ≤300ms, write p95 ≤800ms, HTTP p99 ≤1500ms, workflow p95 có think-time ≤8s, HTTP failure ≤1%, purchase completion ≥99%, **business correctness 100%**, script/dataset errors bằng 0. PR check yêu cầu không drop và số starts tương ứng lịch; phân biệt thiếu một start ở biên lập lịch với drops thực và không lấy nominal thay raw. Snapshot/counters kiểm chứng dữ liệu khi schema hỗ trợ.

Lỗi assertion do SUT trả dữ liệu sai là **business/functional failure**, không được đổi nhãn thành environment invalid để loại khỏi gate. Gap collector, backend ngoài ý muốn, thiếu CSV hoặc generator bị tranh chấp là các lý do cần điều tra riêng; drop do SUT chậm vẫn là thất bại phân phối workload ở cấu hình đã chọn. Chỉ khi phân loại đủ bằng chứng mới nói nguyên nhân.

Thresholds của k6 liên kết với exit code; `check()` một mình không khiến test fail. Artifact upload luôn chạy dù k6 fail, nhưng bước upload không được ghi đè exit status. Tham khảo [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

### Baseline tương thích

Khởi tạo reference từ **3 lượt hợp lệ** trên revision đã chấp nhận, cùng profile CI 60+180s và cùng runner. A lịch sử có correctness lỗi, còn B mới đo profile khác, nên không dùng trực tiếp làm reference CI đã xác nhận. B có thể là revision ứng viên cho bước tạo reference sau review.

Tính p95 mỗi endpoint/method/phase từ raw của chính run. Reference là median của ba p95 tương ứng, được gọi đúng là **median của run p95**, không gọi là p95 gộp. Lưu cả ba raw và độ dao động. So cùng tags, phase, n, response population và workload; không trộn warm-up, không lấy trung bình endpoint p95 thành read p95. Endpoint measurement dự kiến ~900 mẫu trong profile này; nếu thiếu nhiều mẫu thì đánh giá tính hợp lệ trước khi so tail.

### Hai mức cảnh báo đề xuất

Với `A` là reference p95 >0, `B` là candidate p95: delta = B−A, ratio = (B−A)/A. Hai điều kiện trong mỗi hàng phải đồng thời đúng:

| Mức | Tương đối | Tuyệt đối | Cách xử lý |
|---|---|---|---|
| Cảnh báo lớn theo plan ban đầu | >20% | >100ms | Cần xác nhận tối đa 1 run trước kết luận regression tương đối |
| Cảnh báo sớm cho EShop hiện tại | >20% | >5ms cho read; >10ms cho write | Advisory, human review; chưa dùng làm release blocker trước khi đo noise |

Giữ mức 20% +100ms của plan làm cảnh báo lớn, nhưng bổ sung mức advisory vì B read p95 chỉ vài ms: từ 3ms lên 15ms là tăng 400% nhưng delta 12ms nên mức 100ms sẽ bỏ sót. Ngược lại từ 2ms lên 3ms là tăng 50%, có thể là noise nhỏ; absolute floor giúp hạn chế cảnh báo này. Mức 5/10ms là **đề xuất cần calibration trên runner CI**, chưa được chứng minh từ một cặp A/B lịch sử. Không thay các SLO đã dùng để làm test cũ đạt.

Một candidate vượt relative gate được chạy xác nhận **tối đa một lần**, giữ cả hai. Hai lần cùng vượt trên cùng endpoint/phạm vi → confirmed regression cần review; một vượt/một không → inconclusive, không tự biến thành PASS hoặc cập nhật baseline. SLO/correctness fail vẫn được báo ngay; rerun không xóa failure cũ. Reference bằng 0 hoặc không tương thích → không tính phần trăm, báo cần reference mới.

Spike recovery là gate riêng: ba bucket 30s đầy đủ liên tiếp với HTTP p95 ≤120% baseline **của chính Spike run**, error ≤1%, completion ≥99%, không drop. Không dùng CI relative gate 100ms thay cho tiêu chí này. B hiện chưa đạt gate recovery đó.

## Artifact, báo cáo và baseline promotion

Mỗi job lưu run ID, trigger/target/test SHA, thời gian UTC, hardware/runtime/dependency versions, input hash, options, raw NDJSON gzip lossless, native summary/exit code/stdout/stderr, native dashboard HTML, monitoring và snapshot theo budget. Lưu thêm bảng endpoint `reference/candidate/n/p95/delta/ratio/verdict`, lý do skip/invalid/fail và hash liên kết report. Dashboard là k6 metrics; CPU/RAM backend nằm trong monitoring/report riêng.

Đề xuất retention: raw và report của PR pass 14 ngày; failure/confirmation/reference/release 90 ngày, tùy quota lưu trữ. Baseline đã pin giữ tới khi có bản thay thế được duyệt. Khi áp dụng retention, chỉ xóa artifact trong phạm vi được quản lý và giữ reference đang dùng. Không đưa token/session credentials vào log công khai. Phần lớn raw lặp lại nén tốt nhưng vẫn cần budget I/O/upload; native HTML không thay raw.

Chỉ promote baseline sau review, môi trường tương thích, correctness/SLO đạt và bộ reference được thu đủ. Không promote tự động sau mỗi commit, vì chấp nhận từng suy giảm nhỏ sẽ khiến baseline trôi. Đổi runner/profile/data/Node/WAL/cache policy phải tạo reference version mới. Nếu sửa lỗi nghiệp vụ làm workload khác, ghi khác biệt thay vì so như không đổi.

## Trade-off và giới hạn

| Quyết định | Lợi ích | Chi phí / rủi ro và biện pháp |
|---|---|---|
| Diff-based selection | Giảm số run vô ích | Có thể bỏ sót tác động dependency/config; file không phân loại được vẫn chạy, có lịch và chạy tay |
| Poll repo SUT riêng | Không cần quyền sửa repo SUT | Trễ tới lần poll, API quota; kiểm tra SHA trước, pin revision, không giả push repo test là push SUT |
| Runner riêng, khóa một job | Giảm noise và tranh chấp SQLite | Tốn máy, có queue; hợp nhất commit đang chờ nhưng lưu SHA nào thực sự được test |
| Check 4 phút | Feedback sớm | Không phát hiện leak dài hạn/capacity; giữ Stress/Spike/Soak riêng |
| Gate tương đối + absolute floor | Giảm false alarm do p95 rất nhỏ | Floor lớn bỏ sót regression nhỏ; advisory 5/10ms cần đo noise trước khi block |
| Một lượt xác nhận | Giảm kết luận từ một nhiễu ngẫu nhiên | Tốn thời gian, không đủ thống kê mạnh; kết quả mâu thuẫn giữ inconclusive |
| Giữ FULL/WAL và seed cố định | Không lấy tốc độ bằng giảm durability | Dataset nhỏ chưa đại diện production; cần profile dữ liệu lớn nếu mục tiêu thay đổi |
| Human review trước promote | Tránh baseline trôi/che bug | Thêm công sức review; bảng endpoint và link raw giúp giảm thời gian |

AI hỗ trợ đọc diff, đề xuất scope, sinh script và giải thích số liệu. Code/runner quyết định gate theo quy tắc có phiên bản; AI không được tự nới SLO, loại failure hoặc ký review. Proposal có thể áp dụng cho endpoint khác bằng cách thay contract/workload/data/SLO, vẫn giữ nguyên nguyên tắc bằng chứng.

## Kết luận

Continuous performance testing nên theo dõi đúng commit SUT, chỉ chạy tải khi thay đổi có khả năng tác động, kiểm tra correctness trước latency và so p95 trên reference tương thích. Với EShop, đề xuất check 5 workflow/s trong 3 phút measurement sau 1 phút warm-up, giữ raw/monitoring và dùng gate tuyệt đối cùng cảnh báo tương đối có absolute floor. Stress/Spike/Soak chạy theo thay đổi lớn hoặc lịch riêng. Chi phí runner, độ trễ poll và false alarms được đánh đổi bằng diff filtering, runner độc quyền, một lượt xác nhận và human review trước đổi baseline. Đây là proposal cần đo noise và tạo reference mới trước khi triển khai làm release gate.
