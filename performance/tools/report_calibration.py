"""Verify recorded calibration against k6 and write the Phase 4 handoff."""
from pathlib import Path
import argparse,json

ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);args=p.parse_args()
    run=args.directory
    a=json.loads((run/'analysis.json').read_text(encoding='utf-8'))
    summary=json.loads((run/'summary.json').read_text(encoding='utf-8'))
    meta=json.loads((run/'run-metadata.json').read_text(encoding='utf-8-sig'))
    for level in a['levels']:
        for op in ['read','write']:
            name='http_req_duration{phase:'+level['phase']+',operation:'+op+'}'
            assert abs(summary['metrics'][name]['values']['p(95)']-level['operation_latency_ms'][op]['p95'])<1e-6
    assert a['workflow_started']==a['iterations']==a['purchase_completed']
    assert a['http_requests']==10*a['workflow_started']
    assert a['http_failure']['rate']==0 and a['purchase_completion']['rate']==1
    assert a['script_errors']==a['dataset_errors']==0 and a['dropped_iterations_native']==0
    assert a['step_failures']==[{'step':'cart_after','reason':'cart_not_cleared','count':a['workflow_started']}]
    selection={'selected_at_utc':meta['finished_at_utc'],'base_rate_workflows_per_second':a['selected_load_rate'],
      'source_run':meta['run_id'],'raw_sha256':a['raw_sha256'],'performance_and_purchase_completion_eligible':a['global_run_valid'],
      'business_correctness_pass':False,'native_exit_code':a['exit_code'],
      'reason':'Highest tested eligible plateau; known cart-not-cleared defect retained.',
      'next_phase':5,'next_load_profile_seconds':660,'preallocated_vus':64,'max_vus':128,
      'limitation':'Two minutes per plateau; not endurance or maximum-capacity certification.'}
    (ROOT/'performance/config/calibration-result.json').write_bytes((json.dumps(selection,indent=2)+'\n').encode('utf-8'))
    checks={'native_percentiles_match_raw':True,'all_started_workflows_completed':True,'no_drops':True,
      'no_http_errors':True,'only_known_cart_defect':True,'selector_checks':['eligible -> 5','slow level 5 -> 2','drops -> no selection','unfinished -> no selection']}
    (ROOT/'evidence/phase4/verification.json').write_text(json.dumps(checks,indent=2)+'\n',encoding='utf-8')
    text=f'''# Phase 4 — Calibration và chọn mức Load

**HOÀN THÀNH** ngày 29/11/2026, Asia/Bangkok. Chọn **L = {a['selected_load_rate']} workflow/giây** cho Phase 5. Đây là mức tải khởi điểm trong các mức đã thử; chưa phải capacity tối đa hoặc endurance threshold.

## Cấu hình thực thi

- SUT revision: `{meta['sut_revision']}`. Backend Phase 3 đã được snapshot/dừng, sau đó khởi động lại để seed baseline sạch.
- Run: `{meta['run_id']}`; entrypoint `performance/scripts/calibration.js`; backend PID {meta['backend_pid']}.
- Open model, preAllocatedVUs 32, maxVUs 64, request timeout 5s, gracefulStop 30s; think-time trung bình 4s/workflow với jitter ±20% như smoke.
- Profile 420s: 1/s 120s, ramp 1→2 trong 30s, 2/s 120s, ramp 2→5 trong 30s, 5/s 120s.
- CSV 2.000 khách hàng, không quay vòng. Hash input, mốc thời gian và options lưu cùng raw.
- Thêm threshold dropped_iterations count==0 cho calibration **trước chạy** để có số đếm native rõ ràng; giữ nguyên các ngưỡng lỗi nghiệp vụ.

## Kết quả từng plateau

| Mục tiêu workflow/s | Workflow bắt đầu | Bắt đầu thực /s | HTTP RPS | Read p95 ms | Write p95 ms | Workflow p95 ms | Purchase completion | HTTP lỗi | Đủ điều kiện Load |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
'''
    for l in a['levels']:
        text+=f'| {l["target_workflows_per_second"]} | {l["started"]} | {l["achieved_starts_per_second"]:.3f} | {l["http_rps"]:.3f} | {l["operation_latency_ms"]["read"]["p95"]:.3f} | {l["operation_latency_ms"]["write"]["p95"]:.3f} | {l["workflow_duration_ms"]["p95"]:.2f} | {l["purchase_completion"]["rate"]:.0%} | {l["http_failure"]["rate"]:.0%} | {"Có" if l["eligible_for_load"] else "Không"} |\n'
    text+='''
Mỗi plateau giữ 120s. Kiểm tra p95 từng endpoint ngoài nhóm read/write để tránh endpoint chậm bị che. Gate: read p95 ≤300ms, write p95 ≤800ms, HTTP p99 ≤1500ms, workflow p95 ≤8s, HTTP error ≤1%, purchase completion ≥99%, không drop/lỗi script/data/safety stop. Tải khởi tạo cho phép sai khác biên lập lịch trong 1%; mức 2 và 5 đạt đúng số lượt khởi tạo mục tiêu.

HTTP phase tag được chọn lúc bắt đầu request; kết quả workflow được tag lúc hoàn tất. HTTP RPS/TPS trong phase chịu ảnh hưởng pipeline ở ranh giới. Kiểm tra achieved arrival rate bằng số workflow bắt đầu/120s, không bằng số đơn hoàn tất.

## Toàn run và correctness

'''
    text+=f'- Workflow bắt đầu / iteration / đơn đã xác minh: **{a["workflow_started"]}/{a["iterations"]}/{a["purchase_completed"]}**. HTTP request: **{a["http_requests"]}**.\n'
    text+=f'- HTTP lỗi **0**, dropped **0**, script/data error **0/0**. Check đạt **{a["checks"]["true"]}/{a["checks"]["n"]}**.\n'
    text+=f'- Purchase completion **100%**; business correctness **0%**, do **{a["workflow_started"]} lần cart_not_cleared** đã biết từ Phase 3.\n'
    text+='''- k6 exit **99**, chỉ business_correct_rate thất bại. Không bỏ assertion hoặc thay threshold sau chạy để làm kết quả xanh.
- 1.110 workflow là dự kiến theo diện tích profile; thực tế khởi tạo 1.109. Giữ nguyên số thực tế. Native dropped counter là 0, toàn bộ lượt khởi tạo có kết quả và iteration hoàn tất; không có bằng chứng mất raw hoặc ngắt iteration.

## Tài nguyên

'''
    for role,r in a['resources'].items():
        text+=f'- {role}: working set đỉnh **{r["peak_working_set_bytes"]/1048576:.2f} MiB**; private bytes đỉnh **{r["peak_private_bytes"]/1048576:.2f} MiB**; CPU đỉnh chuẩn hóa trên 16 logical processors **{r["peak_cpu_percent_of_16_logical_processors"]:.2f}%**.\n'
    text+=f'- VU đỉnh ghi nhận: **{a["peak_vus"]}**, trần 64; available RAM thấp nhất **{a["min_available_ram_bytes"]/1048576:.2f} MiB**.\n'
    text+='''- Monitoring khoảng 1s, RAM khả dụng cập nhật mỗi 5 vòng. Guard: RAM <768MiB/15s; private bytes >1,5GiB/30s; backend chết; deadline 465s. Không guard nào kích hoạt.
- Guard HTTP failure >50%/30s chưa được runner này triển khai; run được theo dõi và raw xác nhận HTTP error 0. Cần hoàn thiện guard điều phối trước Stress/Spike, không coi tính năng chưa có là đã hoạt động.
- CPU tổng thấp không loại trừ nghẽn một thread; dữ liệu hai phút không chứng minh ổn định dài hạn.

## Chốt Phase 5 và bằng chứng

- `performance/config/calibration-result.json` lưu mức **BASE_RATE=5**, khoảng 50 HTTP RPS danh nghĩa khi đủ 10 request/workflow. Giữ Load 11 phút, preAllocatedVUs 64/maxVUs 128 theo plan để có headroom.
- Kết quả lựa chọn chỉ áp dụng hiệu năng/chuỗi mua hàng, không phải pass toàn bộ nghiệp vụ. BUG-001 vẫn còn.
- Chưa chạy Phase 5. Trước Load cần snapshot rồi reset backend, dùng load.csv; không xem database sau calibration là baseline sạch.
- Backend giữ chạy tại port 3000; k6 đã thoát. Không sửa source SUT.
- [HTML report](../results/calibration-20261129-2340/report/index.html), [raw](../results/calibration-20261129-2340/raw.ndjson), [summary](../results/calibration-20261129-2340/summary.json), [analysis](../results/calibration-20261129-2340/analysis.json), [monitoring](../results/calibration-20261129-2340/monitoring.csv).
- Environment, dataset validation, snapshot sau run và manifest checksum nằm trong `evidence/phase4/`.
- Các percentile nhóm read/write tính lại từ raw đã khớp native k6. 13 kiểm tra logic/profile được chạy lại **sau measurement**. Selector được thử trên fixture tạm cho các trường hợp chọn 5, hạ về 2, từ chối drops và unfinished workflow; số fixture không trộn vào kết quả SUT.
'''
    (ROOT/'docs/phase4-report.md').write_text(text,encoding='utf-8')
    print('PASS: native/raw verification; saved calibration selection and Phase 4 report.')

if __name__=='__main__':main()
