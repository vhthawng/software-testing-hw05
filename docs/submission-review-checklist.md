# Checklist cần sinh viên rà soát trước nộp

Cập nhật **02/12/2026**, Võ Hữu Thắng — 23120355. Lớp: **Kiểm thử phần mềm - CQ2023/3**. Giảng viên: **Lâm Quang Vũ**. Dấu [x] dưới đây ghi theo xác nhận trực tiếp của sinh viên hoặc bước kỹ thuật đã thực hiện, không phải AI tự chấm. Đã yêu cầu tạo thư mục và ZIP; không bật ghi chat.

## 1. Nội dung và human review

- [x] Sinh viên xác nhận đã đọc bản cuối [báo cáo chính Markdown](../report.md); PDF được xuất trực tiếp từ Markdown.
- [x] **Báo cáo tối ưu/retest:** sinh viên đã đọc, verify và xác nhận oke; giữ nguyên kết quả/ngoại lệ, không chuyển Spike recovery fail thành PASS.
- [x] **Continuous proposal:** sinh viên đã verify và chấp nhận. Không cần triển khai CI thật vì đề yêu cầu proposal.
- [x] **Audit:** sinh viên đã double-check các kết quả và xác nhận đạt; cập nhật các verdict còn chờ của output có thật.
- [x] AI Critique, misinterpretation hunt và phân loại tối ưu Phase 9 đã có review M212. Sinh viên bổ sung: đã có kinh nghiệm seminar performance, tự đọc số liệu và prompt thảo luận với AI; xác nhận trao đổi có trong audit, không cần kiểm tra lại. [Giải trình](student-metric-review.md).
- [x] Sinh viên yêu cầu self-assessment đầy đủ: 30/30, 20/20, 20/20, 10/10, 10/10, 10/10; tổng **100/100**, đã điền trong [README](../README.md).

## 2. Audit đã cập nhật theo yêu cầu

- [x] Điền lớp/khóa, giảng viên, họ tên, MSSV, ngày xác nhận.
- [x] 48 lượt có output đã được sinh viên xác nhận: 47 VALID, A43 giữ INCOMPLETE để ghi nhận chấp nhận sau sửa. Không còn output đang chờ verdict.
- [x] A14/A25 được xử lý là **không có output**, giữ prompt và không tạo kết quả giả; không tính hai lượt này vào độ chính xác AI.
- [x] Bổ sung lý do/căn cứ và cách dùng/sửa từng hàng theo xác nhận double-check; không khai sinh viên tự viết toàn bộ mã do AI hỗ trợ.
- [x] Kết luận **126 từ**: dùng AI cho tác vụ lặp lại/implement, con người chịu trách nhiệm review đúng dữ liệu, đúng ý mình và đạt yêu cầu.
- [x] Mandatory Disclosure được điền dựa trên vai trò thực tế của sinh viên/AI và nguồn bằng chứng.
- [x] Chữ ký là **VÕ HỮU THẮNG đánh máy**, được điền theo yêu cầu trực tiếp. Không tạo ảnh chữ ký tay hoặc chứng thư số.
- [x] [AI Audit PDF](../ai-audit.pdf) được xuất từ Markdown đã cập nhật. Phụ lục M001–M258 và JSONL giữ nguyên; chỉ sửa phần review/thông tin.
- [x] Đã kiểm tra cấu trúc bảng Markdown audit và thông tin điền; xuất lại PDF trực tiếp từ Markdown, không parse/render PDF theo yêu cầu mới nhất.
- [x] Phạm vi log đã chốt theo sinh viên: lấy **Git commit log**, không lấy thêm chat log sau M258. Audit/transcript giữ nguyên, không bật ghi chat.

## 3. Video — đã được sinh viên xác nhận, không kiểm tra lại

| Video | Link |
|---|---|
| Agent Skill | [siVMF85FNkk](https://youtu.be/siVMF85FNkk) |
| Performance testing | [Zlo52LXuqNM](https://youtu.be/Zlo52LXuqNM) |

- [x] Sinh viên xác nhận **video đạt** và không yêu cầu AI verify lại; ghi nhận theo xác nhận này về phần trình bày tool/resource monitor, giọng thuyết minh và điều kiện video.
- [x] Ghi đúng phạm vi: phần demo performance minh họa **Load/Stress**, không quay thêm Spike vì tương đồng; sinh viên cho biết đã nói rõ lý do trên video. Không khai có run Spike quay mới.
- [x] Ba scenario chính thức Load/Stress/Spike vẫn có đủ script/raw/report; phạm vi video minh họa không xóa kết quả Spike A/B.

Nguồn xác nhận: [student-confirmation-20261202.json](../evidence/submission/student-confirmation-20261202.json). Không đổi mô tả thành “AI đã xem và xác minh video”.

## 4. Ảnh và phần cứng — đã cập nhật theo quyết định sinh viên

- [x] Đã nhận và lưu nguyên [ảnh dxdiag](../evidence/screenshots/hardware-dxdiag.png): hostname DESKTOP-3TLJCRH, Dell Inspiron 5515, Ryzen 7 5700U (16 CPUs), RAM lắp đặt 8192MB, Windows 11 build 26200. [Nguồn và hash](../evidence/screenshots/hardware-image-provenance.json).
- [x] Không bổ sung ảnh CPU/RAM: sinh viên chọn dùng video demo đã có.
- [x] Không bổ sung ảnh Load/Stress: sinh viên chọn dùng báo cáo và video.
- [x] Không bổ sung ảnh Spike: sinh viên chốt phạm vi video demo, không yêu cầu chạy/chụp thêm.
- [x] Không bổ sung ảnh bug issues theo quyết định sinh viên; issues và bằng chứng file vẫn được giữ.
- [x] Sinh viên không yêu cầu đối chiếu hostname thêm; ảnh hiện tại khớp hostname environment HW05, không tự khai đã kiểm tra bài trước.

Các dấu [x] về không bổ sung là ghi nhận quyết định phạm vi của sinh viên, không khẳng định các ảnh không có đã được tạo. Không khởi động lại hạ tầng.

## 5. Hồ sơ, đồng bộ và nộp bài

- [x] Đã push main và nhánh codex/performance-video-demo lên [repo bàn giao](https://github.com/vhthawng/software-testing-hw05), cập nhật issues #1/#2 ngày 02/12 theo yêu cầu; các receipt/log cuối được đồng bộ cùng hồ sơ.
- [x] Audit Markdown/PDF, transcript/attachments và manifest được đưa vào commit main cục bộ trong lần cập nhật này; không còn phụ thuộc file untracked để đính kèm audit.
- [x] Hai GitHub bugs đã đăng và cập nhật: BUG-001 bổ sung kết quả retest B/patch, BUG-002 ghi rõ chưa sửa. Cả hai vẫn OPEN; không tạo issue trùng hoặc tự đóng.
- [x] Test plans, CSV/dependencies, full raw gzip và ba report views đã có; dữ liệu demo được giữ riêng.
- [x] Git log text, báo cáo chính, critique và proposal PDF đã có; cập nhật checksum/PDF sau thay đổi lần này.
- [x] Sinh viên xác nhận **Moodle còn hạn**. Đã yêu cầu đóng gói thư mục và ZIP; không tự khai đã nộp Moodle hoặc đã kiểm tra quota upload.

- [x] Đóng gói 23120355_HW05_AI_Performance_100 với thư mục nguồn và ZIP; kiểm tra copy hashes, ZIP CRC và hash từng entry. Receipt trong submission/package-verification.json.
