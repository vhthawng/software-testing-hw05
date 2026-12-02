# Bản nộp gọn dưới giới hạn Moodle 20 MB

Bản đầy đủ 123,25MB vẫn giữ tại `submission/23120355_HW05_AI_Performance_100.zip`. Bản để nộp Moodle là `submission/compact/23120355_HW05_AI_Performance_100.zip`, **19.574.313 bytes**, nhỏ hơn cả giới hạn 20.000.000 bytes. Không thay đổi hoặc xóa bằng chứng gốc.

## Giữ trong gói gọn

- README/repo/video/self-assessment, báo cáo chính Markdown/PDF, AI Critique và AI Audit Markdown/PDF cùng transcript/ảnh đính kèm.
- Skill k6 generic, scripts/workflow/config/CSV và ba report views Load/Stress/Spike.
- **Toàn bộ raw Load/Stress/Spike A**, nén XZ lossless; hash của dữ liệu sau giải nén khớp raw gốc đã được ghi nhận.
- Báo cáo/phân tích/monitoring Soak để trình bày endurance, ảnh dxdiag, proposal, giải trình và Git commit log.

## Không đính kèm các payload bổ sung

| Payload bỏ khỏi ZIP gọn | Nơi vẫn giữ |
|---|---|
| Raw và thư mục kết quả retest B | Repo GitHub và ZIP đầy đủ |
| Raw và thư mục kết quả video demo | Repo GitHub và ZIP đầy đủ |
| Raw Soak, calibration, smoke | Repo GitHub và ZIP đầy đủ; bản gọn giữ summary/report liên quan |
| Snapshot SQLite, WAL/SHM | Repo GitHub và ZIP đầy đủ |
| Dashboard event recordings | Repo GitHub và ZIP đầy đủ |
| Lecture PDF/template tham khảo | Repo GitHub và ZIP đầy đủ |

Ba raw bắt buộc ở định dạng gzip đã chiếm 21.127.820 bytes trong ZIP cũ, nên chỉ bỏ các phần bổ sung vẫn chưa đủ. Đã nén lại đúng bytes NDJSON bằng XZ, không rút mẫu hoặc sửa metric:

| Raw | XZ bytes |
|---|---:|
| Load | 2.763.716 |
| Stress | 9.820.044 |
| Spike | 3.557.428 |
| Tổng | 16.141.188 |

## Cách đọc raw

Giải nén ZIP, chạy `python unpack_raw.py` với Python 3.11+ trong thư mục bài nộp. Script dùng thư viện chuẩn `lzma`, tạo lại ba `raw.ndjson` nguyên gốc và kiểm tra SHA256; tổng dữ liệu raw giải nén khoảng 738MB. Có thể giải nén XZ bằng công cụ hỗ trợ định dạng này.

Các link tài liệu trình bày tới payload đã lược được đổi sang commit GitHub có bằng chứng đầy đủ. Audit Markdown/JSONL giữ nguyên bytes. PDF trình bày được xuất lại từ Markdown của bản gọn, không parse/render PDF. `README_MOODLE.md` và `COMPACT-MANIFEST.json` trong ZIP giải thích phạm vi và hash hiện tại; các manifest lịch sử vẫn mô tả bộ đầy đủ, không giả như toàn bộ payload còn nằm offline trong bản gọn.

Đã kiểm tra CRC/hash từng entry, ba XZ raw giải nén khớp hash gốc và không có link cục bộ Markdown/HTML bị thiếu. ZIP gọn có 315 files, không kèm Git/dependencies/runtime. Hai video vẫn dùng link YouTube, không có MP4 đính kèm.
