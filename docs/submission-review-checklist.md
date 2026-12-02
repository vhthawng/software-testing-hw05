# Checklist cần sinh viên rà soát trước nộp

Ngày rà soát: **02/12/2026**. Sinh viên: **Võ Hữu Thắng — 23120355**. Không tạo ZIP theo yêu cầu; không tự đánh dấu human review hay ký. Dấu chưa chọn là việc còn cần xác nhận, không có nghĩa mọi nội dung đó đều sai.

## 1. Đọc và xác nhận nội dung mới

- [ ] Đọc [báo cáo chính](../report.md) và [PDF](../report.pdf): phân biệt A/B/demo, correctness fail trên A, Spike B recovery tương đối chưa đạt, Soak gián đoạn giữ nguyên và giới hạn capacity/endurance.
- [ ] Đọc [báo cáo tối ưu](optimization-bundle-report.md): chấp nhận bằng chứng validation/retest và giới hạn trước/sau lịch sử. Chưa có lời xác nhận review mới cho tài liệu này trong hồ sơ.
- [ ] Đọc [continuous testing proposal](phase10-continuous-performance-proposal.md): scope là proposal, chưa có CI thật; advisory 5/10ms chưa calibration. Review này chưa được ghi nhận.
- [ ] Đọc [README](../README.md) và điền self-assessment từng hàng/tổng; không cần tự chấm đủ 100 nếu còn thiếu bằng chứng.
- [ ] Kiểm tra PDF hiển thị đúng tiếng Việt, bảng/flowchart và liên kết; kiểm tra lại sau mọi chỉnh sửa Markdown bằng công cụ build PDF.

AI Critique, misinterpretation hunt và phân loại tối ưu Phase 9 **đã có xác nhận M212**; không yêu cầu bạn xác nhận lại như thể chưa từng review. Tuy nhiên mục Task 2 đang chỉ ra hai lỗi thực về bàn giao/tổng kết, chưa có ví dụ AI thực sự đọc sai số raw; tự cân nhắc mức đáp ứng yêu cầu và giải thích trung thực, không tạo lỗi giả.

## 2. Audit hiện có — chưa thay đổi ở lượt này

- [ ] Điền lớp/khóa trong [ai-audit.md](../ai-audit.md:21).
- [ ] Xử lý 10 verdict còn chờ: **A14, A25, A42, A44, A45, A46, A47, A48, A49, A50**. A14/A25 không có output ghi nhận, nên chú thích lượt bị ngắt thay vì tự coi VALID.
- [ ] Hoàn thiện cột lý do/dẫn chiếu kỹ thuật và bản SV sửa: hiện **49 dòng** còn placeholder. Với artifact dùng nguyên, ghi rõ dùng nguyên và lý do; không nhất thiết phải sửa mọi artifact.
- [ ] Mục 5: viết **80–150 chữ** kết luận dùng AI; khác AI Critique 243 từ đã có.
- [ ] Mục 6: thay placeholder Mandatory Disclosure bằng lời khai đúng thực tế; không khai tự viết phần không thực sự tự viết.
- [ ] Phần chữ ký: họ tên, MSSV, lớp/khóa, giảng viên, ngày, chữ ký; giữ thông tin chính xác của bạn.
- [ ] Sau khi chốt review, cập nhật bảng thống kê verdict rồi xuất **AI Audit PDF**. Chưa tạo PDF audit từ bản còn thiếu để tránh nhầm đã hoàn tất.
- [ ] Đề yêu cầu log toàn bộ quá trình AI; audit hiện kết thúc ở M258 ngày 30/11 vì bạn đã yêu cầu dừng lưu. Quyết định cách đáp ứng phần log sau thời điểm này trước nộp. Không tự nối lại, không trigger skill hoặc sửa transcript khi bạn chưa yêu cầu.

## 3. Hai video đã có link — kiểm tra nội dung thật

| Video | Link sinh viên cung cấp |
|---|---|
| Agent Skill | [siVMF85FNkk](https://youtu.be/siVMF85FNkk) |
| Performance testing | [Zlo52LXuqNM](https://youtu.be/Zlo52LXuqNM) |

- [ ] Mở bằng cửa sổ chưa đăng nhập để xác nhận link xem được và chế độ **unlisted**.
- [ ] Video performance tổng **ít nhất 6 phút**, giọng thuyết minh tiếng Việt của chính bạn.
- [ ] Có đủ Load/Stress/Spike và **tool + resource monitor cùng khung hình**, đúng PID/backend, thời điểm và run được giải thích. Hiện project chỉ tìm thấy hai run quay mới Load/Stress; không thấy run Spike quay mới, cần kiểm tra cảnh Spike trong video.
- [ ] Video skill thấy input/source, gọi skill thật, sinh/kiểm tra load test và kết quả/giới hạn; workflow nhỏ khác workflow chính cần được nói đúng như thực tế đã quay, không mô tả script 120s cũ là nội dung video nếu không dùng nó.
- [ ] Không nhầm số liệu A/B lịch sử với run quay mới. Demo Load native exit null phải nói thiếu mã, không nói exit 0.

Công cụ web không fetch được nội dung YouTube; hai URL không đủ để tự chứng nhận các điều kiện trên.

## 4. Ảnh và phần cứng

- [ ] Bổ sung ảnh resource monitor/hardware theo yêu cầu đề, hoặc hỏi giảng viên xác nhận nếu muốn dùng video/CSV thay thế. Hiện không có ảnh riêng các phần này; không giả bằng chứng lịch sử.
- [ ] Kiểm tra hostname **DESKTOP-3TLJCRH** có khớp các bài trước như đề yêu cầu không. Bảng cấu hình và environment JSON đã có, nhưng chưa có dữ liệu đối chiếu bài trước.
- [ ] Hai GitHub issues chưa có screenshot; bổ sung ảnh thật nếu yêu cầu nộp vẫn áp dụng. Ảnh workflow trong audit không phải ảnh bug.

User đã yêu cầu không chụp ảnh trong các lượt trước; tác vụ tổng hợp này không tự mở tool chụp hoặc tạo ảnh giả.

## 5. Tính đầy đủ và đồng bộ hồ sơ

- [ ] Review rồi **push các commit mới lên repo public**; lúc kiểm tra remote main còn ở `7abe870`, chưa có toàn bộ retest/proposal/báo cáo mới. Tác vụ này không tự push hoặc sửa/đóng GitHub issue.
- [ ] BUG-001 đã sửa/retest B cục bộ nhưng issue #1 còn mở; việc đóng/đăng retest là lựa chọn riêng cần yêu cầu, không bắt buộc đóng chỉ để nộp. BUG-002 vẫn chưa sửa và phải ghi đúng.
- [ ] Bảo đảm gửi kèm `ai-audit.md`, `ai-audit/` (attachments/transcript) và các file cần thiết dù hiện còn **untracked**. Chỉ dùng git archive sẽ bỏ sót chúng.
- [ ] Giữ performance/config/workflows/data cùng named test plans; raw gzip đầy đủ và ba HTML report folders. Mở thử report offline và kiểm tra link.
- [ ] Git log text đã xuất; cập nhật nếu thêm bước đáng kể sau export. Không rewrite lịch sử hoặc tạo commit giả cho các bước trước.
- [ ] Sau sửa nội dung, xuất lại PDF main/critique/proposal nếu liên quan. Audit PDF chỉ xuất khi bạn chốt phần audit; Markdown và PDF phải cùng nội dung.
- [ ] Kiểm tra Moodle về hạn nộp và giới hạn dung lượng. ZIP hiện **không tạo theo yêu cầu**, không coi đây là thiếu sót của lượt này; thực hiện đóng gói sau khi bạn yêu cầu.

## Phần đã có, tránh làm lại không cần thiết

- Bốn scenario, CSV, full raw gzip, options/metadata/native summary, monitoring và reports.
- Ba report views khác nhau, native dashboards B, snapshot và kiểm chứng A/B.
- Hai GitHub bugs đã đăng; repo đã public.
- Skill generic, proposal có flowchart và trade-off; hai link video do bạn cung cấp.
- AI Critique 243 từ đã được bạn review; bản phân tích Phase 9 có nguồn raw đối chiếu.
- README, báo cáo chính Markdown/PDF, AI Critique PDF và Git log text đã được tổng hợp trong lượt này.
