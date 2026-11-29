# Test plan nộp bài

Sinh viên: **Võ Hữu Thắng — 23120355**.

| Scenario | File test plan k6 | Run thực tế | Ngày chạy (Asia/Bangkok) |
| --- | --- | --- | --- |
| Load | [23120355_Load_20261130.js](../performance/scripts/23120355_Load_20261130.js) | `load-20261130-0008` | 30/11/2026 |
| Stress | [23120355_Stress_20261130.js](../performance/scripts/23120355_Stress_20261130.js) | `stress-20261130-phase6` | 30/11/2026 |

Các file có tên chính thức là entrypoint re-export cùng default workflow, options, setup và handleSummary của load.js/stress.js. Chúng được thêm sau khi sinh viên cung cấp MSSV; run trước đã thực thi qua entrypoint kỹ thuật. Metadata/raw gốc giữ nguyên, không ghi lại như thể wrapper này đã dùng trong các run trước. `k6 inspect` xác nhận options của từng wrapper khớp entrypoint kỹ thuật; không chạy lại test.

Giữ nguyên cấu trúc performance/config, workflows và data khi nộp vì entrypoint có import các tài nguyên này. File .js không phải bản script độc lập chứa toàn bộ dependencies.

Spike chưa chạy nên chưa tạo file mang ngày thực thi. Khi thực hiện Spike, dùng ngày chạy thực tế với helper:

```text
python -X utf8 performance/tools/name_test_plans.py --student-id 23120355 --student-name "Võ Hữu Thắng" --date <YYYYMMDD> --scenario Spike
```

Các ghi chú chưa có MSSV trong báo cáo Phase 2/5/6 phản ánh thời điểm thực hiện; thông tin bổ sung hiện tại nằm ở tài liệu này.
