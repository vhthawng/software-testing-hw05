# Hướng dẫn bổ sung ảnh và phần cứng làm bằng chứng

> **Cập nhật phạm vi:** sinh viên đã gửi ảnh dxdiag và chốt không bổ sung các ảnh CPU/RAM/scenario/bug hoặc dxdiag.txt. Nội dung bên dưới là hướng dẫn tham khảo trước quyết định này, không phải các đầu việc còn thiếu. Xem [checklist hiện tại](submission-review-checklist.md).

Repository: [vhthawng/software-testing-hw05](https://github.com/vhthawng/software-testing-hw05). Chưa chụp ảnh trong lượt soạn hướng dẫn này, không tự khởi động lại hạ tầng.

## 1. Ảnh phần cứng — có thể chụp ngay, không cần backend

1. Nhấn **Win+R**, nhập `dxdiag`, Enter, đợi thông tin tải xong.
2. Ở tab **System**, giữ rõ Computer Name, Operating System, Processor và Memory.
3. Nhấn **Win+Shift+S**, chọn vùng có cả cửa sổ, lưu PNG tại `evidence/screenshots/hardware-dxdiag.png`.
4. Chọn **Save All Information...**, lưu `evidence/screenshots/dxdiag.txt` để có bản text đối chiếu.
5. Mở Task Manager bằng **Ctrl+Shift+Esc**, tab **Performance → CPU**. Chụp thêm `hardware-cpu.png` để thấy CPU, Cores và Logical processors. Có thể chụp tab Memory thành `hardware-memory.png` nếu cần thấy dung lượng RAM rõ hơn.

Thông số đã ghi trong báo cáo: hostname **DESKTOP-3TLJCRH**, Ryzen 7 5700U, 8 nhân/16 luồng, RAM hệ thống khoảng 7,35GiB, Windows 11 Home Single Language. Đối chiếu ảnh mới với cấu hình thật; nếu máy hoặc hostname đã đổi thì ghi khác biệt, không sửa ảnh. So với hostname các bài trước nếu còn bằng chứng.

Tham khảo chính thức: [Microsoft Snipping Tool](https://support.microsoft.com/en-us/windows/apps/use-snipping-tool-to-capture-screenshots), [Microsoft dxdiag](https://support.microsoft.com/en-us/windows/hardware/display-graphics/which-version-of-directx-is-on-your-pc).

## 2. Ảnh tool và resource monitor — cùng một khung hình

| File cần có | Thời điểm và nội dung |
|---|---|
| load-tool-resource.png | Load đang ở measurement 5 workflow/s; terminal k6/runner và Task Manager đúng backend PID |
| stress-tool-resource.png | Plateau cao, ưu tiên 40 workflow/s; thấy stage/tải và process Node/k6 |
| spike-tool-resource.png | Spike peak hoặc chuyển tiếp/recovery; thấy phase/tải và resource monitor |

Đặt terminal bên trái, Task Manager **Details** bên phải. Bật cột **PID, CPU, Memory (working set)**; xác định backend Node.js và k6 bằng PID in trên terminal, không chọn nhầm process Node khác. Giữ run ID hoặc mốc thời gian đủ để liên hệ với raw/report. Chụp **cả hai cửa sổ trong một ảnh**, không ghép hai thời điểm.

Video Load/Stress đã có cảnh phù hợp thì có thể trích **frame gốc** tại đúng đoạn đó, giữ nguyên khung hình và ghi rõ video/timestamp là nguồn. Không thêm số liệu, ghép monitor hoặc chú thích thành “ảnh chụp live mới” nếu là frame video.

Video không có Spike, nên không thể lấy ảnh Spike từ đó. Nếu cần bổ sung ảnh live Spike, thực hiện một lượt quay/chụp bổ sung bằng worktree `tmp/performance-video-demo`, lệnh `./Run-Demo.ps1 -Kind spike`; dùng RunId/ngày mới mà runner tạo. Đây là bằng chứng bổ sung riêng, không thay ảnh/ngày của run 30/11. Sau đó snapshot và tắt backend demo bằng Stop-Sut theo session mới. Không chạy lại Load/Stress chỉ để chụp nếu frame thật đã đủ nội dung.

Hạ tầng đã tắt: ảnh Task Manager hiện đang idle **không thể chứng minh** CPU/RAM trong run cũ. Mở report cũ cạnh monitor idle cũng không phải ảnh tài nguyên của run đó. CSV/biểu đồ thật vẫn là bằng chứng số liệu, ảnh bổ sung giúp đáp ứng hình thức nộp.

## 3. Ảnh bug/Issues

- Mở [BUG-001](https://github.com/vhthawng/software-testing-hw05/issues/1), giữ rõ title/URL và phần expected/actual hoặc bằng chứng retest, chụp `bug-001-github.png`.
- Mở [BUG-002](https://github.com/vhthawng/software-testing-hw05/issues/2), chụp title/URL và bảng attempts/lockout thành `bug-002-github.png`.
- Nếu cần ảnh hành vi lỗi, hiển thị probe response/log thực đã lưu cùng revision A, ghi đúng đây là bằng chứng lịch sử. BUG-001 đã sửa ở B, không gọi ảnh B hiện tại là tái hiện lỗi A.
- Ảnh trang GitHub chứng minh bug đã được đăng; response/probe/raw mới là căn cứ hành vi lỗi. Không tự chỉnh payload/ảnh để tạo lỗi giả.

## 4. Ghi chú nguồn và bàn giao ảnh

Lưu ảnh vào `evidence/screenshots/` và điền nguồn trong README của thư mục: file, ngày chụp thực, hostname hoặc RunId, scenario/phase; nếu là frame thì video ID và timestamp. Các tên trên là tên dự kiến, chưa là bằng chứng đã có.

Khi bổ sung xong: cập nhật checklist, liên kết ảnh vào báo cáo/issue phù hợp, xuất lại PDF từ Markdown, commit/push ảnh và giữ nguyên ngày tháng thực tế. Không cần tạo ZIP trong bước này.
