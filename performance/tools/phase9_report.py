"""Build attributable comparison tables and the Phase 9 report from verified evidence."""
import csv
import html
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'evidence/phase9'


def main():
    receipt=json.loads((OUT/'verification.json').read_bytes())
    integrity=json.loads((OUT/'artifact-integrity.json').read_bytes())
    review_file=OUT/'student-review.json'
    reviewed=review_file.exists() and json.loads(review_file.read_bytes()).get('status')=='accepted_with_requested_edits'
    critique=(ROOT/'docs/ai-critique.md').read_text(encoding='utf-8')
    critique_words=len(('AI giúp tổ chức'+critique.split('AI giúp tổ chức',1)[1]).split())
    assert len(receipt['runs'])==6
    rows=[]
    selections=[('Load','load-20261130-0008','measurement',5),('Stress 10','stress-20261130-phase6','plateau_2x',10),('Stress 20','stress-20261130-phase6','plateau_4x',20),('Stress 40','stress-20261130-phase6','plateau_8x',40),('Stress recovery','stress-20261130-phase6','recovery',5),('Spike peak','spike-20261130-phase7','peak',40),('Spike recovery','spike-20261130-phase7','recovery',5),('Soak','soak-20261130-phase8-20','measurement',20)]
    for label,run,phase,target in selections:
        source=json.loads((ROOT/'results'/run/'analysis.json').read_bytes());p=source['phases'][phase]
        rows.append(dict(label=label,run=run,phase=phase,target_workflows_per_second=target,seconds=p['duration_seconds'],started=p['workflow_started'],achieved_workflows_per_second=p['achieved_starts_per_second'],http_requests=p['http_reqs'],http_rps=p['http_rps'],purchase_tps=p['purchase_tps'],read_p95_ms=p['operation_latency_ms']['read']['p95'],write_p95_ms=p['operation_latency_ms']['write']['p95'],http_p99_ms=p['http_req_duration_ms']['p99'],workflow_p95_ms=p['workflow_duration_ms']['p95'],http_failure_rate=p['http_req_failed']['rate'],purchase_completion_rate=p['purchase_completion_rate']['rate'],business_correctness_rate=p['business_correct_rate']['rate']))
    with (OUT/'comparison.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (OUT/'comparison.json').write_bytes((json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
    endpoint_rows=[]
    for file in sorted((OUT/'independent').glob('*.json')):
        source=json.loads(file.read_bytes())
        for group in source['latency_groups']:
            endpoint_rows.append(dict(run=file.stem,phase=group['phase'],operation=group['operation'],endpoint=group['name'],**group['latency'],tail_sample_warning=group['tail_sample_warning']))
    with (OUT/'endpoint-comparison.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(endpoint_rows[0]));writer.writeheader();writer.writerows(endpoint_rows)
    distributions=sum(r['checks']['matched_endpoint_distributions'] for r in receipt['runs'])
    total_http=sum(r['http_requests'] for r in receipt['runs']);total_workflows=sum(r['iterations'] for r in receipt['runs'])
    text=f'''# Phase 9 — Phân tích số liệu và phản biện AI

Sinh viên: **Võ Hữu Thắng — 23120355**. Ngày phân tích: **30/11/2026**, Asia/Bangkok.

**Kết luận:** Load 5/s và Soak 20/s đạt các ngưỡng hiệu năng trong cửa sổ đã đo. Bậc Stress đặt 40/s và peak Spike đặt 40/s vượt read SLO và không phát đủ tải do chạm 256 VU. Mức endurance đã quan sát là **20 workflow/s trong 12 phút**, chưa phải capacity tối đa. Mọi run vẫn FAIL correctness vì giỏ không được xóa sau checkout.

## Phạm vi, tính đầy đủ và phương pháp

- Không phát thêm HTTP request tới SUT, không restart SUT, không screenshots. Chỉ đọc raw/summary/monitoring/snapshot đã lưu; không sửa bytes raw hoặc báo cáo lịch sử.
- Kiểm tra lại SHA256/kích thước **{integrity['count']} file artifact lịch sử bất biến** từ manifest Phase 3–8, gồm raw gzip, summary, monitoring và snapshots; tất cả khớp. [Artifact integrity](../evidence/phase9/artifact-integrity.json). Loại source/docs dùng chung khỏi phép so hash hiện tại vì đã được cập nhật có phiên bản ở phase sau.
- Dùng trực tiếp `.agents/skills/k6-performance-testing/scripts/analyze_k6.py` quét **toàn bộ sáu raw**: Smoke, Calibration, Load, Stress, Spike và Soak. Output độc lập nằm ở [independent](../evidence/phase9/independent/); [verification](../evidence/phase9/verification.json) ghi hash và kết quả đối chiếu.
- Raw SHA256 khớp analysis cũ; mỗi run có console, stderr, exit-code, metadata, summary, monitoring. Counters/rates khớp native, **{distributions} population endpoint-phase** khớp n/p50/p95/p99. Percentile dùng linear interpolation tại (n−1)×p, không trung bình p95 giữa endpoint/run.
- Aggregate read/write p95 trong bảng lấy từ phép tính raw và native filtered summary đã đối chiếu ở mỗi phase. Skill độc lập kiểm tra từng endpoint population, không lấy các endpoint p95 rồi gộp thành group p95.
- Raw không phát dropped point khi không có drop được giữ null trong output skill; số zero được dẫn từ native summary. File/schema hợp lệ chưa tự chứng minh đủ run, nên đối chiếu thêm starts, iterations, purchase samples và snapshot.
- Không ép raw NDJSON thành JTL. Đây là output k6 được dùng thay JMeter theo kế hoạch. Bản gzip là nén lossless, không phải summary thay raw.
- Tài liệu/code dùng chung có thể đã thay đổi qua phase sau; raw được kiểm tra bằng hash đã ghi khi phân tích, không coi hash source hiện tại phải trùng mọi commit cũ.

## Các cửa sổ phân tích chính

| Cửa sổ | Giây | Mục tiêu workflow/s | Thực đạt workflow/s | HTTP RPS | Purchase TPS | Read p95 ms | Write p95 ms | HTTP p99 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
'''
    for r in rows:
        text+=f'| {r["label"]} | {r["seconds"]} | {r["target_workflows_per_second"]} | {r["achieved_workflows_per_second"]:.3f} | {r["http_rps"]:.3f} | {r["purchase_tps"]:.3f} | {r["read_p95_ms"]:.3f} | {r["write_p95_ms"]:.3f} | {r["http_p99_ms"]:.3f} |\n'
    text+='''
HTTP failure 0% và purchase completion 100% trong các cửa sổ trên. SLO proposal: read p95 ≤300ms, write p95 ≤800ms, HTTP p99 ≤1500ms, workflow p95 gồm think-time ≤8s, HTTP failure ≤1%, purchase completion ≥99%. Không có telemetry người dùng thực để chứng minh 5/s là tải thị trường kỳ vọng; đây là baseline thực nghiệm.

## Latency và endpoint

- Load measurement read/write p95 7,835/19,416ms. Endpoint có p95 cao nhất là checkout 22,256ms; không phải mọi API đều cùng latency.
- Stress 20/s giữ được 2.400 starts trong 120s, read/write p95 21,484/26,188ms. Sang bậc đặt 40/s, read p95 tăng lên 576,603ms, vượt 300ms; write p95 613,058ms vẫn dưới 800ms. Endpoint p95 cao nhất tại bậc này là checkout 657,801ms, còn read aggregate vẫn fail: nhóm và endpoint phải được xét cùng nhau.
- Spike peak read/write p95 459,698/468,151ms; order-history p95 516,265ms. Không suy rằng HTTP p99 toàn run thấp hơn 1500ms nghĩa là mọi phase/read gate đều đạt.
- Soak 20/s read/write p95 23,210/27,811ms trong 720s, checkout p95 33,886ms. Các phút có read p95 khoảng 21,16–25,35ms, write 26,11–30,86ms: có dao động và tăng nhẹ cuối run nhưng không tăng đơn điệu, vẫn dưới SLO.
- Calibration read p95 tại 1/2/5 workflow/s là 3,319/2,959/7,918ms; write 20,332/18,941/19,632ms. Chỉ một lần đo mỗi plateau; cache, GC, scheduling và data growth là giả thuyết, không phải nguyên nhân đã xác nhận.

## Throughput, breakpoint và giới hạn bộ phát tải

- Arrival rate là workflow bắt đầu/s; mỗi workflow có 10 HTTP calls, nhưng RPS/TPS trong từng phase chịu pipeline fill/drain. Starts được tag khi bắt đầu, purchase counter khi workflow hoàn tất; không dùng số purchase nhỏ hơn starts ở biên để kết luận mất đơn.
- Stress đặt 40/s chỉ đạt **37,117/s**, có **384 dropped iterations** toàn run. Spike peak đặt 40/s chỉ đạt **38,733/s**, có **76 drops**. Cả hai có warning thiếu VU và peak 256 VU; drop không phải HTTP 5xx hoặc purchase thất bại của lượt đã chạy.
- Chuyển tiếp quan sát là từ bậc đặt 20/s phát đủ/đạt SLO sang bậc đặt 40/s phát thiếu/vượt read SLO. Chưa đo 25/30/35, chưa tách generator khỏi SUT, nên không có một breakpoint capacity chính xác hoặc chứng minh capacity nằm trong một khoảng toán học chặt.
- Soak đạt đúng 14.400 starts trong measurement, không drop, VU đỉnh 89. Mức 20/s là endurance bound trong **12 phút**; không ngoại suy thành vận hành ổn định nhiều giờ/ngày hoặc trần tuyệt đối của hệ thống.
- Tải 40/s cùng workflow 4s đã cần khoảng 160 VU; khi duration tăng, nhu cầu vượt mức đó. 256 VU không mặc nhiên đủ. Tăng VU có thể phát thêm tải, nhưng không tự sửa latency backend.

## Errors và correctness

'''
    text+=f'- Qua sáu run độc lập, cộng số đếm có **{int(total_workflows):,} workflows**, **{int(total_http):,} HTTP requests**, HTTP failure 0. Đây là cộng count qua các lần reset, không phải số user đồng thời hoặc percentile gộp. Probe lockout và fixture không nằm trong tổng này.\n'
    text+='''- Các workflow mua hàng đều gặp check cart_not_cleared; correctness 0%, trong khi purchase completion 100%. Check success khoảng 97,14% không đồng nghĩa HTTP error 2,86%.
- BUG-001 có source/evidence: checkout chỉ INSERT order rồi trả response, không xóa userCarts. Nó có thể giữ thêm giỏ trong RAM; không gọi mọi tăng RAM là leak hoặc bỏ check để làm test xanh.
- BUG-002 lockout là probe chức năng riêng: tăng attempts 2 thay vì 1 và lock khoảng 180s thay vì 30s. Không cộng probe 401/403 vào HTTP error rate của k6 purchase workflow. Hai issue hiện là hồ sơ local, không tự tuyên bố đã đăng GitHub.

## Recovery

- Stress recovery 5/s: read/write p95 7,922/18,912ms, khoảng 87,61%/95,50% baseline cùng run; đạt lại SLO. Đây là aggregate hai phút, không chứng nhận mọi bucket nhỏ đều đạt.
- Spike: baseline HTTP tổng p95 13,655ms, ngưỡng 120% là 16,386ms. Ba bucket 30–60, 60–90, 90–120s liên tiếp đạt latency/errors/completion/no-drops, nên thời điểm **xác nhận** recovery khoảng 120s sau gốc quan sát.
- Diagnostic read/write riêng ≤120% baseline chưa có ba bucket liên tiếp đạt; không diễn giải kết quả HTTP tổng thành mọi operation đã trở lại gần baseline. Gốc bucket là workflow-start recovery đầu quan sát, có scheduling offset; bucket cuối bị loại khỏi gate nếu có khả năng thiếu độ dài.

## CPU/RAM, dung lượng dữ liệu và giả thuyết nguyên nhân

- Các process dùng chung máy, CPU chuẩn hóa trên 16 logical processors. Một core 100% tương đương khoảng 6,25% CPU tổng; CPU backend Stress đỉnh 4,97% không chứng minh còn đủ công suất ở mọi thread.
- Stress backend/k6 peak working set 174,35/203,28MiB; Spike 176,69/191,77MiB; Soak 179,82/245,38MiB. Peak toàn run có startup/GC/cache và dashboard overhead, không so như cùng một population measurement.
- Soak backend working-set median đầu/cuối measurement 127,50→128,91MiB, recovery cuối 128,95MiB; private median 213,63→148,06→147,95MiB. Database cuối có 15.854 orders/15.856 users, file snapshot 2.809.856 bytes. Chưa có bằng chứng đủ về memory leak, cũng chưa có chứng minh không leak dài hạn.
- Snapshot đọc bằng SQLite Python cho SCAN users/SCAN orders và không có secondary index. Cùng với code query email/user_id, đây là cơ sở thử index, chưa xác nhận DB là bottleneck chính ở 40/s. Cần phân tách queue/event loop/SQL/fsync/locking trước khi kết luận.
- Nên thử generator riêng, data size tương đương, SQL/event-loop profiling và lặp có kiểm soát; các thử nghiệm này chưa được chạy. Không sửa SUT hoặc bật WAL trong Phase 9.

## Đề xuất ngưỡng và tối ưu

Giữ ngưỡng 300/800ms và các gate đang dùng để so sánh lịch sử. Chúng khá rộng so với latency Load/Soak đã đo và chưa có yêu cầu business làm cơ sở; không đổi sau run để biến fail thành pass. Muốn dùng cho production cần budget người dùng, workload mix và run lặp hợp lệ. Business correctness vẫn là gate riêng, không đổi thành “HTTP 200 là đạt”.

Xem [bảng đánh giá tối ưu](phase9-optimization-review.md): index có cơ sở, WAL/cache có điều kiện, pool PostgreSQL không áp dụng trực tiếp, tăng VU hoặc bỏ assertion không phải bằng chứng tối ưu. Query planner và WAL có trade-off về ghi, concurrency và checkpoint: [SQLite Query Planning](https://sqlite.org/queryplanner.html), [SQLite WAL](https://sqlite.org/wal.html).

## Phản biện AI và trạng thái human review

- [Misinterpretation hunt](phase9-misinterpretation-hunt.md) tách hai khía cạnh: lỗi/thiếu sót thực có nguồn chat và các kết luận định lượng đã kiểm tra là đúng. Không tạo lỗi metric giả để đủ số lượng.
- [AI Critique](ai-critique.md) ghi số từ và trạng thái review theo xác nhận sinh viên.
- Ai-audit giữ nguyên lịch sử và verdict trước đây; review Phase 9 được ghi riêng theo nguồn xác nhận thực tế, không ký thay sinh viên.

## Artifact và tái lập phân tích

- [Comparison CSV](../evidence/phase9/comparison.csv), [comparison JSON](../evidence/phase9/comparison.json), [endpoint CSV từ skill](../evidence/phase9/endpoint-comparison.csv).
- [Verification](../evidence/phase9/verification.json), [SQLite inspection read-only](../evidence/phase9/sqlite-inspection.json), [checksum manifest](../evidence/phase9/artifact-manifest.json).
- [HTML bảng tổng hợp](../evidence/phase9/report/index.html). Các bảng thay biểu đồ ở Phase 9; biểu đồ CPU/RAM và native dashboards của từng run vẫn nằm trong các artifact gốc.

```text
python -X utf8 performance/tools/phase9_analysis.py
python -X utf8 performance/tools/phase9_report.py
```

Analyzer dùng raw.ndjson gốc còn giữ tại local. Khi chỉ có raw.ndjson.gz trong bản checkout, giải nén lossless thành raw.ndjson trước khi chạy; không đổi hoặc ghi đè dữ liệu gốc. Processing không phát tải; không có cấu hình test mới được thực thi.

Phần kỹ thuật Phase 9 đã có bằng chứng. Human review/AI Critique còn cần sinh viên duyệt; chưa thực hiện Phase 10, chưa thay các yêu cầu video/GitHub/submission bằng kết quả phân tích này.
'''
    if reviewed:
        text=text.replace('- [AI Critique](ai-critique.md) ghi số từ và trạng thái review theo xác nhận sinh viên.',f'- [AI Critique {critique_words} từ](ai-critique.md) đã được **Võ Hữu Thắng — 23120355** đọc và review theo [M212](../ai-audit.md#m212). Đã bỏ mục phản biện closed model theo yêu cầu; bổ sung bài học vừa xem báo cáo vừa hỏi lại AI để kiểm chứng vấn đề và hiểu bài toán. Nội dung do AI hỗ trợ soạn, sinh viên đã duyệt các phần còn lại.')
        text=text.replace('Phần kỹ thuật Phase 9 đã có bằng chứng. Human review/AI Critique còn cần sinh viên duyệt; chưa thực hiện Phase 10, chưa thay các yêu cầu video/GitHub/submission bằng kết quả phân tích này.','Phần kỹ thuật Phase 9 đã có bằng chứng; sinh viên đã đọc và review theo M212, các chỉnh sửa yêu cầu đã cập nhật. Chưa thực hiện Phase 10; review này không thay thế các yêu cầu video/GitHub/submission khác.')
    (ROOT/'docs/phase9-report.md').write_text(text,encoding='utf-8')
    report=OUT/'report';report.mkdir(exist_ok=True)
    body='<!doctype html><meta charset="utf-8"><title>Phase 9 comparison</title><style>body{font:16px system-ui;margin:35px}table{border-collapse:collapse}td,th{border:1px solid #aaa;padding:8px}pre{white-space:pre-wrap}</style><h1>Phase 9 — performance comparison</h1><p>AI analysis; new student review remains pending. No additional load generated. Read SLO=300ms; write SLO=800ms.</p><table><tr><th>Window</th><th>Target workflow/s</th><th>Achieved starts/s</th><th>HTTP RPS</th><th>Purchase TPS</th><th>Read p95 ms</th><th>Write p95 ms</th></tr>'
    for r in rows:body+='<tr><td>'+html.escape(r['label'])+'</td>'+''.join(f'<td>{r[k]:.3f}</td>' for k in ['target_workflows_per_second','achieved_workflows_per_second','http_rps','purchase_tps','read_p95_ms','write_p95_ms'])+'</tr>'
    body+='</table><p>Each row uses its own original population. Do not average these percentiles.</p><p><a href="../../../docs/phase9-report.md">Full analysis</a> | <a href="../../../docs/phase9-misinterpretation-hunt.md">Misinterpretation hunt</a> | <a href="../../../docs/phase9-optimization-review.md">Optimization review</a> | <a href="../verification.json">Independent verification</a></p>'
    if reviewed:
        body=body.replace('AI analysis; new student review remains pending.','AI-assisted analysis reviewed by Võ Hữu Thắng (23120355), with requested edits from message M212 applied.')
    (report/'index.html').write_text(body,encoding='utf-8')
    print(f'Built {len(rows)} comparison rows, {len(endpoint_rows)} endpoint populations; independently matched {distributions}.')


if __name__=='__main__':main()
