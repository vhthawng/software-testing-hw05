# Test plan nộp bài

Sinh viên: **Võ Hữu Thắng — 23120355**.

| Scenario | File test plan k6 | Run thực tế | Ngày chạy (Asia/Bangkok) |
| --- | --- | --- | --- |
| Load | [23120355_Load_20261130.js](../performance/scripts/23120355_Load_20261130.js) | `load-20261130-0008` | 30/11/2026 |
| Stress | [23120355_Stress_20261130.js](../performance/scripts/23120355_Stress_20261130.js) | `stress-20261130-phase6` | 30/11/2026 |
| Spike | [23120355_Spike_20261130.js](../performance/scripts/23120355_Spike_20261130.js) | `spike-20261130-phase7` | 30/11/2026 |
| Soak | [23120355_Soak_20261130.js](../performance/scripts/23120355_Soak_20261130.js) | `soak-20261130-phase8-20` | 30/11/2026 |

Các file có tên chính thức là entrypoint re-export cùng default workflow, options, setup và handleSummary của load.js/stress.js/spike.js/soak.js. Wrapper Load/Stress được thêm sau khi sinh viên cung cấp MSSV; hai run đó đã thực thi qua entrypoint kỹ thuật. Metadata/raw gốc giữ nguyên, không ghi lại như thể wrapper đã dùng trong các run trước. Spike và Soak thực thi trực tiếp qua named entrypoint trong bảng trên. `k6 inspect` xác nhận cấu hình; thao tác inspect không phát tải.

Giữ nguyên cấu trúc performance/config, workflows và data khi nộp vì entrypoint có import các tài nguyên này. File .js không phải bản script độc lập chứa toàn bộ dependencies.

Spike đã thực hiện ngày 30/11/2026. Helper tạo wrapper theo ngày thực thi, từ chối ghi đè file đã có:

```text
python -X utf8 performance/tools/name_test_plans.py --student-id 23120355 --student-name "Võ Hữu Thắng" --date <YYYYMMDD> --scenario Spike
```

Các ghi chú chưa có MSSV trong báo cáo Phase 2/5/6 phản ánh thời điểm thực hiện; thông tin bổ sung hiện tại nằm ở tài liệu này.
