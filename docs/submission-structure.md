# Cấu trúc bài nộp HW05

Tên gói nộp: **23120355_HW05_AI_Performance_100.zip**. Thư mục staging và ZIP được tạo theo cấu trúc dưới đây trong thư mục submission/. Giữ cấu trúc đường dẫn tương đối hiện có để report/import không bị hỏng.

```text
23120355_HW05_AI_Performance_100/
├── README.md                         # Repo, video, summary, self-assessment 100/100
├── report.md
├── report.pdf                        # Báo cáo tổng hợp
├── git-log.txt                       # Chỉ Git commit log
├── ai-audit.md
├── ai-audit.pdf
├── ai-audit/
│   ├── conversation.jsonl
│   ├── manifest.json
│   └── attachments/
├── .agents/skills/k6-performance-testing/
│   ├── SKILL.md
│   ├── references/
│   ├── assets/
│   ├── scripts/
│   └── agents/
├── performance/
│   ├── scripts/                     # Named Load/Stress/Spike/Soak và modules
│   ├── config/
│   ├── workflows/
│   ├── data/                        # CSV và manifest
│   ├── tools/
│   └── tests/
├── results/
│   ├── load-20261130-0008/
│   ├── stress-20261130-phase6/
│   ├── spike-20261130-phase7/
│   ├── soak-20261130-phase8-20/
│   ├── optimized-load-20261130/
│   ├── optimized-stress-20261130/
│   ├── optimized-spike-20261130/
│   ├── optimized-soak-20261130/
│   ├── optimized-soak-retest-20261130/
│   ├── video-load-20261202-092731-430/
│   ├── video-stress-20261202-094920-745/
│   └── ...                          # Smoke/calibration và artifact bổ trợ
├── evidence/
│   ├── phase1/ ... phase10/
│   ├── optimization/                # Patch B, snapshot, checksums, comparison
│   ├── demo/                        # Provenance và patch demo
│   ├── github-issues/
│   ├── screenshots/                 # Ảnh dxdiag gốc và nguồn/hash
│   └── submission/                  # Review confirmations và verification
├── docs/
│   ├── ai-critique.md
│   ├── ai-critique.pdf
│   ├── phase10-continuous-performance-proposal.md
│   ├── phase10-continuous-performance-proposal.pdf
│   ├── optimization-bundle-report.md
│   ├── phase9-misinterpretation-hunt.md
│   ├── phase9-optimization-review.md
│   ├── student-metric-review.md
│   ├── issues/
│   └── ...                          # Báo cáo phase, checklist, hướng dẫn
└── ...                              # Đề, plan, lecture/template tham khảo
```

Một thư mục run đầy đủ có `raw.ndjson.gz` (hoặc raw nhỏ chưa nén), `summary.json`, options/metadata, console/stderr/exit code, `monitoring.csv`, `report/index.html`; native dashboard/snapshot/verification được giữ nếu run đó có. Không giả file thiếu: Stress A không có native dashboard, Soak gián đoạn có diagnostic riêng, Load demo có native exit null. Raw lớn giữ bản gzip lossless, không nộp lặp cả raw gốc lẫn gzip khi không cần.

Trong README có link repo công khai, hai video YouTube và ba report views. Không cần tải video về hoặc đặt file MP4 trong gói. Không đưa `.git/`, `tmp/`/worktree demo, `node_modules/`, runtime đang chạy, audit backups hoặc machine.local.json vào gói nộp. Source SUT B tái tạo bằng patch/provenance; repo tác giả SUT được dẫn link trong báo cáo.

Self-assessment 100/100 là lựa chọn đã được sinh viên xác nhận. Thư mục/ZIP đã được yêu cầu tạo; chưa nộp Moodle.
