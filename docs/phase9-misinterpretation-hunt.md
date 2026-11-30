# Misinterpretation hunt và review dự thảo

**Do AI soạn để sinh viên kiểm tra; chưa phải human review hoàn tất của Task 2.** Các verdict VALID đã được sinh viên xác nhận trong ai-audit.md vẫn giữ nguyên. Bảng này không tự thay verdict audit hoặc giả chữ ký. Mỗi hàng phân biệt lỗi diễn giải thực sự, thiếu sót trình bày và nhận định đúng; không dựng số sai để đủ số lượng lỗi.

## Những điểm sai/thiếu có nguồn truy ngược

| Kết luận/hành vi AI đã có | Nguồn và phạm vi | Giá trị/bằng chứng đúng | Đánh giá kỹ thuật của AI ở Phase 9 | Bản sửa đề xuất; SV xác nhận |
|---|---|---|---|---|
| “Closed model cố định số người đang hoạt động” | [M113](../ai-audit.md#m113), phần giải thích mô hình | Closed model quy định mỗi VU chờ iteration trước xong; số VU có thể hằng hoặc thay đổi theo lịch, như ramping-vus. Raw Load dùng ramping-arrival-rate nên không chứng minh phát biểu tổng quát về closed model. | Quá khái quát, INCOMPLETE về khái niệm; không phải lỗi tính p95. | “Closed model điều khiển số VU theo lịch; throughput phụ thuộc iteration duration.” Chờ SV xác nhận. |
| Bỏ native dashboard Stress khi chỉ được yêu cầu không screenshots | [M135](../ai-audit.md#m135) thừa nhận việc tắt; environment Phase 6 dashboard_enabled=false; file report/index.html là report tùy biến | summary.json/raw/monitoring vẫn có thật, nhưng không có native dashboard HTML Stress. Phase 7/8 chứng minh native export không cần browser/screenshot. | Thiếu sót thực hiện/bàn giao; không phải sai raw hay metric. | Tách ba yêu cầu: screenshot, browser và export file. Giữ giới hạn artifact Stress rõ ràng; không giả native dashboard. Chờ SV xác nhận. |
| Tổng kết Stress đầu tiên không nêu CPU/RAM | [M132](../ai-audit.md#m132), bảng tổng kết; bổ sung tại M135 | Backend peak working set 174,35MiB, CPU mẫu đỉnh 4,97%/16 logical processors; k6 203,28MiB và 15,92%, từ monitoring toàn run | Thiếu thông tin trong lời tóm tắt, không phải không thu telemetry. | Nêu topology và normalization, dẫn CSV; không kết luận “CPU thấp nên không nghẽn”. Chờ SV xác nhận. |

Định nghĩa closed/open dựa trên [tài liệu k6](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/). Không áp đặt quota phải tìm được lỗi số liệu: lượt kiểm tra độc lập không phát hiện mâu thuẫn định lượng trong các tổng kết chính được đối chiếu dưới đây.

## Kiểm tra những nhầm lẫn metric thường gặp — không gán cho AI khi chưa xảy ra

| Nhận định AI đã báo | Phạm vi raw/công cụ độc lập | Giá trị tính lại / đối chiếu | Đánh giá | Giới hạn hoặc cách diễn đạt chính xác |
|---|---|---|---|---|
| Load khoảng 50 HTTP RPS với 5 workflow/s | load-20261130-0008, phase measurement; skill HTTP counter và endpoint distributions | 2.400 starts/480s=5/s; 23.995 HTTP/480s=49,9896 RPS; 2.399 purchase/480s=4,9979 TPS | Đúng | Không lấy 10 request/workflow làm số chính xác tại biên phase. |
| Không lỗi HTTP dù checks có failure | Cả 6 raw; skill tách Rate/checks và custom correctness | 0/353.600 HTTP failure; 35.360 workflow có giỏ không xóa. Check failure không phải HTTP failure. | Đúng | Con số cộng chỉ là count qua các run độc lập/reset, không là load đồng thời hay percentile chung. |
| Stress bậc đặt 40 chỉ đạt khoảng 37,12/s | stress raw phase plateau_8x, native dropped counter | 4.454 starts/120s=37,1167/s; 384 drop toàn run; read p95 576,6032ms | Đúng | Không gọi 384 drop là 384 HTTP 5xx; không xác nhận capacity chính xác tại 40. |
| Spike peak chỉ đạt khoảng 38,73/s | spike raw phase peak; native summary | 2.324/60s=38,7333/s; 76 drops; read p95 459,6975ms | Đúng | 256 VU là giới hạn phép phát tải tại run, không tách được nguyên nhân chỉ từ cảnh báo VU. |
| Spike hồi phục sau khoảng 120s | Raw phase recovery, sáu bucket trong analysis; chỉ năm bucket đầu đủ độ dài được dùng gate | Ba bucket 30–60, 60–90, 90–120s đạt p95 HTTP tổng ≤16,386ms, HTTP error ≤1%, purchase ≥99%, drops=0 | Đúng với tiêu chí HTTP tổng đã công khai | Không diễn giải là mọi operation đạt ≤120% baseline: diagnostic read/write chưa có ba bucket liên tiếp đạt. Origin là workflow recovery đầu quan sát, có scheduling offset. |
| Soak xác nhận mức 20 trong 12 phút | soak raw measurement, skill groups và native counters | 14.400 starts/720s=20/s; 143.989 HTTP/720s=199,9847 RPS; 14.398 purchases/720s=19,9972 TPS | Đúng | Không gọi 12 phút là chứng nhận chạy ổn định nhiều giờ/ngày; purchase hoàn tất khác cohort starts. |
| Read/write p95 Soak 23,21/27,81ms | raw measurement, native filtered summary; 10 endpoint populations được skill tính riêng | 23,2102 /27,81067ms | Đúng | Group percentile tính trên mẫu nhóm; không trung bình p95 endpoint. |
| Chưa chứng minh memory leak | soak monitoring, DB CSV/snapshot | Backend private median đầu/cuối measurement 213,63→148,06MiB; user/order tăng đến 15.854; không có heap/GC profiling | Đúng, thận trọng | Không đủ để khẳng định leak, cũng không chứng minh không có leak dài hạn. |
| Calibration 2/s p95 thấp hơn 1/s chưa chứng minh tải cao làm nhanh hơn | calibration level_1/2, source [M089](../ai-audit.md#m089) | Read p95 3,31873→2,95945ms; write 20,33168→18,9409ms; mỗi level đo một lần | Đúng | Cache/GC là giả thuyết, không là nguyên nhân đã xác nhận. |

## Căn cứ và cách dùng bảng này

- [Verification độc lập](../evidence/phase9/verification.json): sáu raw được quét toàn bộ, checksum khớp analysis cũ, counters/rates khớp native, **295 population endpoint-phase** khớp n/p50/p95/p99.
- Output skill giữ nguyên tại `evidence/phase9/independent/`. Group read/write tổng lấy từ phép tính raw/native đã đối chiếu ở từng phase, không suy bằng trung bình các p95 trong skill output.
- Khi raw không phát point dropped=0, skill trả null; native summary được dùng để xác nhận zero. Không đổi null thành “đã quan sát zero trong raw”.
- Sinh viên cần đọc, sửa hoặc bác bỏ các nhận định trong bảng, bổ sung lập luận của mình và xác nhận riêng. Xác nhận 39 artifact trước đó không tự động áp dụng cho Phase 9 mới này.
