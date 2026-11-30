# Phase 8 — Soak test và endurance threshold quan sát

Sinh viên: **Võ Hữu Thắng — 23120355**. Ngày chạy **30/11/2026**, Asia/Bangkok.

**Đã thực thi đủ lịch 15 phút, gồm 12 phút measurement tại 20 workflow/s. Các tiêu chí hiệu năng và purchase completion đều đạt; toàn test vẫn FAIL correctness vì BUG-001.** Không cần lượt Soak thứ hai ở tải thấp hơn. Mức 20/s được xác nhận trong khoảng quan sát này, chưa phải công suất tối đa hoặc chứng minh ổn định nhiều giờ.

## Báo cáo

- **[Dashboard HTML gốc của k6](../results/soak-20261130-phase8-20/k6-dashboard.html)** — export trong run thật, 212.588 bytes, không cần browser khi chạy; [verification](../evidence/phase8/dashboard-verification.json) đối chiếu counters cuối với native summary.
- **[Soak Sustained Report](../results/soak-20261130-phase8-20/report/index.html)** — bảng từng phút, từng endpoint, biểu đồ CPU/working set/private memory và dữ liệu database.
- [Kết quả chọn endurance](../performance/config/endurance-result.json), [analysis đầy đủ](../results/soak-20261130-phase8-20/analysis.json), [native summary](../results/soak-20261130-phase8-20/summary.json).

## Restart, môi trường và dữ liệu

- Run `soak-20261130-phase8-20`; entrypoint thực thi `performance/scripts/23120355_Soak_20261130.js`, re-export soak.js. Hash script/profile/data trong metadata.
- Backend cũ PID 3284 đã không còn tồn tại khi bắt đầu. Start-Sut đã backup database trước khi khởi động SUT mới, PID **18656**. Không dừng tiến trình không thuộc session, không mất bằng chứng Spike.
- Backend startup tự drop/reseed bảng, baseline kỳ vọng 2 users, 5 products, 3 categories, 0 orders. Không restart/reset trong run. Snapshot cuối xác nhận số user bằng 2 seed cộng toàn bộ khách hàng mới.
- SUT revision `85af3ba875c88283615e22cb108f13e2fccaf0e9`, Node v24.20.0, k6 v2.2.0. SUT và generator trên cùng Windows host, 16 logical processors, RAM vật lý khoảng 7,35GiB. Không sửa source SUT.
- `S=20 workflow/s`: mức cao nhất đạt tiêu chí và phát đủ tải tại Stress. Không chọn 40/s vì Stress/Spike đã chạm trần VU và vượt read SLO.
- `soak.csv` có **40.000 khách hàng duy nhất**; mỗi iteration dùng một dòng mới, không quay vòng. Thực tế dùng **15.854 dòng đầu**, còn 24.146 dự phòng.
- Có **5 sản phẩm**, mỗi workflow mua quantity 1; ID 1–4 mỗi loại 3.171 lượt gán, ID 5 có 3.170 lượt. Không coupon, cùng workflow 10 HTTP calls, token/order correlation và think-time trung bình 4s ±20% như các phase trước.
- `preAllocatedVUs=maxVUs=256`, timeout request 5s, gracefulStop 30s. Native dashboard period 5s, port=-1, open=false, lưu thêm event gzip. Không browser, không screenshots.

| Phase | Thời lượng | Tải workflow/s |
|---|---:|---|
| Warm-up | 60s | 1 → 20 |
| Measurement | 720s | 20 |
| Ramp recovery | 30s | 20 → 5 |
| Recovery | 90s | 5 |
| Tổng lịch tải | 900s | Có thêm thời gian drain các workflow cuối |

Thêm threshold dropped_iterations count==0 cho Soak **trước chạy**, phù hợp yêu cầu phát đủ tải. Không đổi ngưỡng sau run. Guard HTTP được cấp timeout 950s thay vì mặc định 740s của các lượt ngắn, nên không tự hết hạn trước Soak kết thúc.

## Kết quả 12 phút measurement

| Chỉ số | Giá trị | Tiêu chí | Kết quả |
|---|---:|---|---|
| Workflow khởi tạo | **14.400** | 20/s ×720s | Đạt |
| Arrival rate thực | **20,000 workflow/s** | Mục tiêu 20/s, sai số biên ≤1% | Đạt |
| HTTP requests | **143.989** | Số thực, không điền 144.000 danh nghĩa | Quan sát |
| HTTP RPS | **199,985** | Quan sát tải thực | |
| Successful purchase TPS | **19,997** | Counter hoàn tất /720s | |
| HTTP failure | **0/143.989 (0%)** | ≤1% | Đạt |
| Purchase completion | **14.398/14.398 (100%)** | ≥99% | Đạt |
| Read p95 | **23,210ms**, n=86.391 | ≤300ms | Đạt |
| Write p95 | **27,811ms**, n=57.598 | ≤800ms | Đạt |
| HTTP p99 | **38,433ms** | ≤1500ms | Đạt |
| Workflow p95 gồm think-time | **4449ms** | ≤8000ms | Đạt |
| Dropped toàn run | **0** | 0 | Đạt |
| Business correctness | **0%** | 100% | **Không đạt** |

Ngưỡng trên là proposal của plan, không phải SLO do đề cung cấp. Cả 10 endpoint đều đạt p95 theo nhóm read/write. Percentile tính lại từ mẫu gốc cùng phase, gồm mọi response; không lấy trung bình p95. Read/write p95, counters và rates đối chiếu khớp native k6.

HTTP phase tag được gán lúc request bắt đầu; kết quả workflow lúc hoàn tất. Vì vậy 14.400 starts và 14.398 purchases hoàn tất trong measurement thuộc population khác ở ranh giới; không phải hai đơn bị mất. Toàn run mọi workflow đã khởi tạo đều hoàn tất.

## Diễn biến từng phút

Windows neo tại workflow-start đầu tiên có phase measurement; HTTP theo timestamp phát metric và lọc phase. Phút cuối có thể thiếu rất ít thời gian ở ranh giới; gate chính dùng toàn bộ mẫu phase measurement. Số đếm 1.201 hoặc 1.199 ở biên không thay bằng 1.200 danh nghĩa.

| Phút | Starts | HTTP RPS | Purchase TPS | Read p95 ms | Write p95 ms | HTTP lỗi | Purchase completion |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1201 | 199.833 | 20.017 | 21.545 | 26.208 | 0% | 100% |
| 2 | 1200 | 200.167 | 19.950 | 21.756 | 26.127 | 0% | 100% |
| 3 | 1200 | 199.850 | 20.000 | 23.689 | 29.676 | 0% | 100% |
| 4 | 1200 | 200.067 | 20.000 | 21.343 | 26.936 | 0% | 100% |
| 5 | 1200 | 200.033 | 20.033 | 21.161 | 26.111 | 0% | 100% |
| 6 | 1200 | 200.017 | 20.000 | 22.578 | 26.904 | 0% | 100% |
| 7 | 1200 | 200.083 | 20.017 | 23.376 | 27.309 | 0% | 100% |
| 8 | 1200 | 200.033 | 20.000 | 21.950 | 26.241 | 0% | 100% |
| 9 | 1200 | 199.833 | 19.967 | 25.011 | 28.820 | 0% | 100% |
| 10 | 1200 | 199.833 | 19.967 | 24.694 | 28.465 | 0% | 100% |
| 11 | 1200 | 200.083 | 20.017 | 24.648 | 30.861 | 0% | 100% |
| 12 | 1199 | 199.983 | 20.000 | 25.349 | 30.020 | 0% | 100% |

Read p95 phút cuối so với phút đầu tăng khoảng **17.66%**; write tăng khoảng **14.55%**. Có dao động, không tăng đơn điệu; từng phút vẫn dưới SLO. Đây là mô tả xu hướng, chưa chứng minh nguyên nhân từ database hoặc memory leak.

## CPU, bộ nhớ và database

- backend: **879** mẫu; working set đỉnh **179.82 MiB**, private đỉnh **217.41 MiB**, CPU mẫu đỉnh **4.18%** trên tổng 16 logical processors.
- k6: **879** mẫu; working set đỉnh **245.38 MiB**, private đỉnh **286.01 MiB**, CPU mẫu đỉnh **15.55%** trên tổng 16 logical processors.
- VU đỉnh ghi nhận **89**, trần 256; available RAM thấp nhất **2148.71 MiB**.

So sánh median theo cửa sổ khoảng một phút, đã dịch mốc theo workflow đầu tiên để tách thời gian init k6:

| Process / cửa sổ | Working set median MiB | Private median MiB | DB bytes lớn nhất |
|---|---:|---:|---:|
| backend / measurement_first_minute | 127.50 | 213.63 | 2056192 |
| backend / measurement_last_minute | 128.91 | 148.06 | 2658304 |
| backend / recovery_last_minute | 128.95 | 147.95 | 2809856 |
| k6 / measurement_first_minute | 205.76 | 233.59 | 2056192 |
| k6 / measurement_last_minute | 244.25 | 285.92 | 2658304 |
| k6 / recovery_last_minute | 244.63 | 285.98 | 2809856 |

- Backend working set median gần tương đương đầu/cuối/recovery; private giảm so với đầu measurement và không tăng đều một chiều. Working set không trở về thấp hơn phút đầu trong phút recovery cuối, nên không khẳng định đã trả hết bộ nhớ về baseline. Không có bằng chứng đủ để kết luận memory leak, cũng chưa chứng minh không có leak dài hạn.
- Bộ nhớ k6 tăng trong run và chưa giảm rõ khi recovery; có SharedArray 40.000 dòng, metrics/dashboard/event recording. Chưa đo heap riêng để xác định thành phần giữ bộ nhớ; không quy tăng RAM của generator thành leak backend.
- SQLite sampler read-only bắt đầu khoảng **134s sau launch**, sau đó lấy mẫu mỗi phút; dữ liệu đầu run chưa có trong CSV này. Mỗi lần đếm users/orders dùng cùng read transaction. Không reset bảng trong run. Final snapshot là nguồn số đếm cuối cùng, không dùng mẫu live trước drain làm số cuối.
- File database đầu measurement đã có kích thước **2.056.192 bytes** sau restart; số record tăng trước khi file cần tăng thêm. Snapshot cuối **2.809.856 bytes**. Phân tích đồng thời số record và file size, không xem kích thước file là số lượng dữ liệu logic.
- Monitoring process ~1s, free RAM ~5s, DB counts ~60s. CPU chuẩn hóa 16 logical processors; peak CPU tổng thấp không loại trừ nghẽn một thread. Raw HTTP guard, DB sampler, audit và dashboard cùng máy có overhead.
- Workflow đầu tiên xuất hiện khoảng **7,222s** sau mốc metadata, do init/setup trước lịch tải. Resource windows/charts đã hiệu chỉnh theo mốc quan sát đó; vẫn có scheduling offset nhỏ. Cửa sổ HTTP/workflow dùng phase tags là nguồn gate chính.

## Toàn run, dữ liệu và correctness

- Starts = iterations = purchases = **15854**; **158540 HTTP requests**; HTTP failure 0%, purchase completion 100%, script/data error 0/0, dropped 0. Danh nghĩa 15.855 lượt, thực tế 15.854; giữ nguyên sai khác một lượt biên lịch.
- Checks đạt **539036/554890**. Có **15.854 cart_not_cleared**, correctness 0%; **k6 exit 99**, threshold duy nhất thất bại là business_correct_rate. Giữ nguyên assertion và source SUT.
- SQLite snapshot integrity_check=ok: **15.856 users = 2 seed +15.854 mới**, **15.854 orders**, 5 products, 3 categories. Đã đối chiếu từng email CSV: đúng một user, đúng một order với tổng tiền theo giá ×quantity và địa chỉ checkout. Hash input không đổi.
- Orders không lưu line items, giỏ nằm trong RAM; phân bổ sản phẩm là đầu vào, correctness giỏ được kiểm tra bằng HTTP chứ không suy từ snapshot.

## Endurance threshold trong phạm vi đã đo

**Trong môi trường đã ghi nhận, mức 20 workflow/giây đạt khoảng 19,997 successful purchase TPS và 199,985 HTTP RPS trong 12 phút duy trì; read p95 23,210ms, write p95 27,811ms, không HTTP failure và không dropped iteration.**

Đây là mức cao nhất từ các bậc Stress đã đạt và được Soak xác nhận trong thời lượng này. Không phải capacity tối đa hay cam kết vận hành nhiều giờ/ngày. Defect nghiệp vụ nền vẫn tồn tại; không chứng nhận hệ thống đúng toàn bộ nghiệp vụ. Không chạy lại 10/s vì 20/s đạt gate hiệu năng/purchase, còn hạ tải không giải quyết BUG-001.

## Bằng chứng, kiểm tra và tái lập

- [Full raw gzip](../results/soak-20261130-phase8-20/raw.ndjson.gz), [console](../results/soak-20261130-phase8-20/console.log), [stderr](../results/soak-20261130-phase8-20/stderr.log), [metadata](../results/soak-20261130-phase8-20/run-metadata.json), [effective options](../results/soak-20261130-phase8-20/effective-options.json).
- [Monitoring CPU/RAM/DB size](../results/soak-20261130-phase8-20/monitoring.csv), [live DB counts](../results/soak-20261130-phase8-20/database-monitoring.csv), [dashboard events](../results/soak-20261130-phase8-20/dashboard-events.ndjson.gz).
- [DB snapshot](../evidence/phase8/snapshots/after-soak-20.sqlite), [verification](../evidence/phase8/verification.json), [environment](../evidence/phase8/environment.json), [checksum manifest](../evidence/phase8/artifact-manifest.json).
- Raw gốc **637.032.311 bytes** được giữ local; gzip **19.613.201 bytes** lưu Git; đã giải nén đối chiếu SHA256, không cắt/sửa raw. Native dashboard có stop event; counters khớp summary. Dashboard không phát metric dropped khi không có drop; native summary xác nhận count 0.
- **13/13** kiểm tra workflow/profile đạt trước chạy. Raw counters/rates và p95 nhóm measurement khớp native. HTML tables, SVG và local links đã kiểm tra cấu trúc; không mở browser để kiểm tra trực quan, không screenshots.
- Guards không kích hoạt: free RAM <768MiB/15s; private process >1,5GiB/30s; backend chết; rolling HTTP failure >50% duy trì 30s sau khi đủ cửa sổ 30s; deadline 945s. HTTP guard timeout 950s, theo dõi trọn run.

Chạy lại phải dùng session backend đã snapshot/reset và RunId mới. Không ghi đè run này:

```powershell
./performance/tools/Invoke-Soak.ps1 -SessionFile '<new-session>/session.json' -RunId '<new-soak-run-id>' -SoakRate 20
```

Runner thu CPU/RAM/DB size và native dashboard. Nếu cần bảng đếm SQLite live, chạy thêm `python -X utf8 performance/tools/monitor_soak_database.py results/<new-soak-run-id>` sau khi run directory tồn tại; sampler tự dừng khi thấy guard-stop.signal hoặc hết timeout 950s.

Phân tích lại không phát tải:

```text
python -X utf8 performance/tools/summarize_soak.py results/soak-20261130-phase8-20
python -X utf8 performance/tools/verify_soak.py results/soak-20261130-phase8-20 evidence/phase8/snapshots/after-soak-20.sqlite --output evidence/phase8/verification.json
```

Backend được giữ chạy tại port 3000; k6, HTTP guard và DB sampler đã thoát. Chỉ thực hiện Phase 8, chưa thực hiện các phần tổng hợp/nộp bài tiếp theo.
