# Phase 10 — Proposal và chuẩn bị demo Agent Skill

> **Sinh viên xác nhận 02/12/2026:** Võ Hữu Thắng đã đọc, verify và chấp nhận proposal continuous performance testing; không yêu cầu CI thật vì đề yêu cầu đề xuất. Nguồn: [xác nhận sinh viên](../evidence/submission/student-confirmation-20261202.json).

Sinh viên: **Võ Hữu Thắng — 23120355**. Ngày thực hiện: **30/11/2026**, Asia/Bangkok.

**Cập nhật 02/12/2026:** sinh viên đã cung cấp [video Agent Skill](https://youtu.be/siVMF85FNkk) và [video performance testing](https://youtu.be/Zlo52LXuqNM). Trạng thái “chưa quay” dưới đây mô tả thời điểm chuẩn bị 30/11; không phải trạng thái mới nhất. Kịch bản 120s là phương án chuẩn bị, không tự coi đó là nội dung video thực. Xem [báo cáo tổng hợp](../report.md) và [checklist](submission-review-checklist.md) để kiểm tra nội dung video, review và hồ sơ cuối. Proposal vẫn là thiết kế, chưa triển khai CI.

## Kết quả bàn giao

1. [Continuous Performance Testing proposal](phase10-continuous-performance-proposal.md): trigger đúng repository SUT, flowchart, lựa chọn test theo diff, môi trường/dữ liệu, thông số từng lượt, SLO và p95 regression gate, reference/promotion, retention, chi phí và false alarms. Có đoạn kết luận để đưa vào báo cáo chính. Chưa triển khai CI hoặc schedule thật; yêu cầu hiện tại là proposal.
2. [Input/output của skill](k6-skill-input-output.md): đầu vào theo mục tiêu, output theo phạm vi, công cụ analyzer Python cụ thể, công dụng/giới hạn và prompt generic dùng lại cho SUT khác.
3. [Kịch bản quay demo skill](skill-demo-script.md): timeline 7–9 phút, chuẩn bị, lời thuyết minh gợi ý, ba prompt review → run → analyse, lệnh foreground tùy chọn, checklist artifact và human review. Video chưa quay/upload; không tạo link hoặc chứng nhận review thay sinh viên.
4. [Script demo k6](../performance/scripts/skill-demo.js): reuse workflow/CSV/assertions, open 1 workflow/s trong 120s, warm-up 30s + measurement 90s, VU 8/16, không đổi profiles của bốn test chính thức. Inspect không phát HTTP.

## Quyết định đáng chú ý

- Phác thảo 20% +100ms được giữ làm cảnh báo lớn; proposal thêm advisory 20% +5ms read /10ms write vì latency B hiện chỉ vài ms. Các floor advisory chưa được calibration trên CI và không được coi là gate release đã xác nhận.
- Reference CI cần thu mới trên cùng profile 60+180s/runner, không biến kết quả lịch sử có correctness lỗi hoặc duration khác thành baseline CI hợp lệ.
- Skill generic không tự đảm bảo tạo mọi loại artifact. Script analyzer xuất JSON từ raw; report/dashboard/monitoring là các bước bổ sung theo yêu cầu và thực thi thực tế.
- Demo chỉ minh họa quy trình có reuse công khai. Không tuyên bố sinh code cũ trong lúc quay, không giả kết quả demo đã chạy, không chạy lại bốn scenario.

## Verification và trạng thái còn lại

Kiểm tra cấu hình bằng `k6 inspect performance/scripts/skill-demo.js`, đối chiếu profile 120s/1s/8–16VU và thresholds; kiểm tra liên kết tài liệu. Receipt tại [evidence/phase10](../evidence/phase10/). Chỉ inspect, không tạo giao dịch hoặc reset backend trong Phase 10 này.

**Hoàn tất phần proposal và chuẩn bị demo theo yêu cầu lượt này.** Sinh viên cần đọc proposal/kịch bản, thực hiện quay demo skill thật và bổ sung link sau đó. Demo chính, báo cáo tổng hợp/PDF, README tự chấm và đóng gói vẫn thuộc Phase 11–12. Không ghi audit ở lượt này theo chỉ dẫn mới nhất của người dùng.
