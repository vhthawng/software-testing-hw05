"""Build a Spike timeline and recovery report from native k6 point samples."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import gzip
import hashlib
import html
import json
from pathlib import Path
from summarize_smoke import distribution


def summarize(directory):
    raw = directory / 'raw.ndjson.gz'
    if not raw.exists():
        raw = directory / 'raw.ndjson'
    opener = gzip.open if raw.suffix == '.gz' else open
    trends = {'http_req_duration', 'workflow_duration', 'workflow_active_duration'}
    counters = {'workflow_started', 'purchase_completed', 'iterations', 'http_reqs', 'script_errors', 'dataset_errors'}
    rates = {'http_req_failed', 'purchase_completion_rate', 'business_correct_rate', 'checks'}
    groups = defaultdict(lambda: defaultdict(list))
    endpoints = defaultdict(lambda: defaultdict(list))
    operations = defaultdict(lambda: defaultdict(list))
    failures = Counter()
    peak_vus = 0
    first_start = None
    recovery_samples = []
    recovery_origin = None
    drop_points = []
    series = defaultdict(Counter)
    latency_buckets = defaultdict(list)
    digest = hashlib.sha256()
    with opener(raw, 'rb') as stream:
        for line in stream:
            digest.update(line)
            record = json.loads(line)
            if record.get('type') != 'Point':
                continue
            metric = record['metric']
            point = record['data']
            value = point['value']
            if metric == 'dropped_iterations':
                drop_points.append((datetime.fromisoformat(point['time'].replace('Z', '+00:00')).timestamp(), value))
            tags = point.get('tags') or {}
            phase = tags.get('phase', 'untagged')
            if phase == 'recovery':
                stamp = datetime.fromisoformat(point['time'].replace('Z', '+00:00')).timestamp()
                if metric == 'workflow_started' and recovery_origin is None:
                    recovery_origin = stamp
                if metric in {'http_req_duration','http_req_failed','purchase_completion_rate'}:
                    recovery_samples.append((stamp,metric,value,tags.get('operation')))

            if metric in trends | counters | rates:
                groups['all'][metric].append(value)
                groups[phase][metric].append(value)
            if metric == 'http_req_duration':
                endpoints[phase][tags['name']].append(value)
                operations[phase][tags['operation']].append(value)
                if first_start is not None:
                    stamp=datetime.fromisoformat(point['time'].replace('Z','+00:00')).timestamp()
                    latency_buckets[int(stamp-first_start)].append(value)
            if metric == 'step_failures':
                failures[(tags.get('step'), tags.get('reason'))] += value
            if metric == 'vus':
                peak_vus = max(peak_vus, value)
                if first_start is not None:
                    stamp=datetime.fromisoformat(point['time'].replace('Z','+00:00')).timestamp()
                    series[int(stamp-first_start)]['vus']=value
            if metric in {'workflow_started', 'purchase_completed', 'http_reqs', 'http_req_failed'}:
                stamp = datetime.fromisoformat(point['time'].replace('Z', '+00:00')).timestamp()
                if metric == 'workflow_started' and first_start is None:
                    first_start = stamp
                if first_start is not None:
                    series[int(stamp-first_start)][metric] += value
    native = json.loads((directory / 'summary.json').read_text(encoding='utf-8'))
    metadata = json.loads((directory / 'run-metadata.json').read_text(encoding='utf-8-sig'))

    def describe(points):
        result = {name: sum(points[name]) for name in counters}
        for name in rates:
            values = points[name]
            result[name] = {'n': len(values), 'true': sum(v != 0 for v in values),
                            'rate': sum(v != 0 for v in values)/len(values) if values else None}
        for name in trends:
            result[name + '_ms'] = distribution(points[name])
        return result

    all_run = describe(groups['all'])
    phases = {}
    for phase, seconds in [('baseline',120),('spike_up',5),('peak',60),('spike_down',5),('recovery',180),('ramp_down',30),('drain',None)]:
        result = describe(groups[phase])
        # These native/custom points have no phase tag; keep their counts only at run scope.
        for untagged in ('iterations', 'script_errors', 'dataset_errors'):
            result.pop(untagged)
        result.update(duration_seconds=seconds,
                      achieved_starts_per_second=result['workflow_started']/seconds if seconds else None,
                      http_rps=result['http_reqs']/seconds if seconds else None,
                      purchase_tps=result['purchase_completed']/seconds if seconds else None,
                      endpoint_latency_ms={name: distribution(v) for name, v in sorted(endpoints[phase].items())},
                      operation_latency_ms={name: distribution(v) for name, v in operations[phase].items()})
        phases[phase] = result
    dropped = sum(groups['all'].get('dropped_iterations', []))
    # Native count is authoritative when no zero-valued raw counter is emitted.
    dropped = native['metrics'].get('dropped_iterations', {}).get('values', {}).get('count', dropped)
    for name in counters:
        if native['metrics'][name]['values']['count'] != all_run[name]:
            raise ValueError('Raw/native counter mismatch: '+name)
    for name in rates:
        if abs(native['metrics'][name]['values']['rate']-all_run[name]['rate']) > 1e-9:
            raise ValueError('Raw/native rate mismatch: '+name)
    measured = [('baseline',5),('peak',40),('recovery',5)]
    boundaries=[(120,'baseline'),(125,'spike_up'),(185,'peak'),(190,'spike_down'),(370,'recovery'),(400,'ramp_down')]
    drop_stages=Counter()
    for stamp,value in drop_points:
        phase=next((label for end,label in boundaries if stamp-first_start<end),'drain')
        drop_stages[phase]+=value
    assert sum(drop_stages.values())==dropped
    for phase, target in measured:
        p = phases[phase]
        p['target_rate'] = target
        p['performance_gates'] = dict(
            achieved_arrivals=abs(p['achieved_starts_per_second']/target-1)<=.01,
            no_stage_drops=drop_stages[phase]==0,
            http_error=p['http_req_failed']['rate'] is not None and p['http_req_failed']['rate']<=.01,
            completion=p['purchase_completion_rate']['rate'] is not None and p['purchase_completion_rate']['rate']>=.99,
            http_p99=bool(p['http_req_duration_ms']) and p['http_req_duration_ms']['p99']<=1500,
            workflow_p95=bool(p['workflow_duration_ms']) and p['workflow_duration_ms']['p95']<=8000,
            endpoint_p95=len(p['endpoint_latency_ms'])==10 and all(v['p95']<=(300 if n.startswith('GET ') else 800) for n,v in p['endpoint_latency_ms'].items()),
            read_p95=bool(p['operation_latency_ms'].get('read')) and p['operation_latency_ms']['read']['p95']<=300,
            write_p95=bool(p['operation_latency_ms'].get('write')) and p['operation_latency_ms']['write']['p95']<=800)
        p['performance_pass'] = all(p['performance_gates'].values())
        if phase in ('baseline','peak','recovery'):
            for op in ('read','write'):
                key=f'http_req_duration{{phase:{phase},operation:{op}}}'
                assert abs(native['metrics'][key]['values']['p(95)']-p['operation_latency_ms'][op]['p95'])<1e-6
    native_failed={n:[k for k,v in m.get('thresholds',{}).items() if not v['ok']] for n,m in native['metrics'].items() if any(not t['ok'] for t in m.get('thresholds',{}).values())}
    monitor=list(csv.DictReader((directory/'monitoring.csv').open(encoding='utf-8-sig',newline='')))
    resources={}
    resource_timeline={}
    for role in ('backend','k6'):
        rows=[r for r in monitor if r['role']==role]
        cpu=[max(0,float(b['cpu_seconds_total'])-float(a['cpu_seconds_total']))/(float(b['elapsed_seconds'])-float(a['elapsed_seconds']))/16*100 for a,b in zip(rows,rows[1:])]
        resource_timeline[role]=[dict(elapsed_s=float(r['elapsed_seconds']),ram_MiB=int(r['working_set_bytes'])/1048576,cpu_percent=cpu[i-1] if i else 0) for i,r in enumerate(rows)]
        resources[role]=dict(samples=len(rows),peak_working_set_MiB=max(int(r['working_set_bytes']) for r in rows)/1048576,peak_private_MiB=max(int(r['private_bytes']) for r in rows)/1048576,peak_cpu_percent_of_16_processors=max(cpu))
    valid=not metadata.get('safety_stop') and dropped==0 and all_run['script_errors']==all_run['dataset_errors']==0 and all_run['workflow_started']==all_run['iterations']==all_run['purchase_completion_rate']['n']
    capture_complete=not metadata.get('safety_stop') and all_run['script_errors']==all_run['dataset_errors']==0 and all_run['workflow_started']==all_run['iterations']==all_run['purchase_completion_rate']['n']
    highest=max((rate for phase,rate in measured[:4] if phases[phase]['performance_pass']),default=None) if capture_complete else None
    recovery={op:phases['recovery']['operation_latency_ms'][op]['p95']/phases['baseline']['operation_latency_ms'][op]['p95'] for op in ('read','write')}
    result=dict(run_id=metadata['run_id'],raw_uncompressed_sha256=digest.hexdigest(),exit_code=metadata['exit_code'],safety_stop=metadata.get('safety_stop'),run_valid=valid,all_run=all_run,phases=phases,highest_measured_passing_rate=highest,recovery_p95_ratio_to_baseline=recovery,recovery_meets_slo=phases['recovery']['performance_pass'],dropped_iterations=dropped,peak_vus=peak_vus,native_failed_thresholds=native_failed,resources=resources,min_available_ram_MiB=min(int(r['available_ram_bytes']) for r in monitor)/1048576,step_failures=[dict(step=k[0],reason=k[1],count=v) for k,v in failures.items()],timeline_1s=[dict(start_s=k,**v) for k,v in sorted(series.items())],limitations=['HTTP phases use request start; workflow results use completion. Boundary populations differ.','All-response percentiles from original samples; raw counters/rates and plateau operation p95 cross-checked against native summary.','CPU normalized over 16 logical processors. Same host generator/SUT and live raw HTTP guard add overhead.','Monitoring approximately 1s; free RAM approximately 5s. Unobserved peaks possible.','Highest passing level is an observed bound, not maximum capacity. Correctness remains a separate gate.'])
    result.update(execution_complete=capture_complete,full_target_schedule_delivered=valid,drops_by_approximate_stage=dict(drop_stages),drop_stage_timing_note='Dropped points assigned by time relative to first workflow start; boundaries approximate within initial scheduling/startup offset. HTTP/workflow phase tags remain authoritative for their metrics.')
    result['resource_timeline']=resource_timeline
    windows=[]
    streak=0; recovery_confirmed=None
    for i in range(6):
        start=recovery_origin+i*30; end=start+30
        selected=[r for r in recovery_samples if start<=r[0]<end]
        durations=[r[2] for r in selected if r[1]=='http_req_duration']
        error=[r[2] for r in selected if r[1]=='http_req_failed']
        purchases=[r[2] for r in selected if r[1]=='purchase_completion_rate']
        latency=distribution(durations)
        ops={op:distribution([r[2] for r in selected if r[1]=='http_req_duration' and r[3]==op]) for op in ('read','write')}
        drops=sum(value for stamp,value in drop_points if start<=stamp<end)
        complete=i<5  # Last bucket may cross the phase boundary by initial scheduling offset.
        conditions=dict(full_30s_window=complete,overall_p95=bool(latency) and latency['p95']<=phases['baseline']['http_req_duration_ms']['p95']*1.2,operation_p95=all(ops[op] and ops[op]['p95']<=phases['baseline']['operation_latency_ms'][op]['p95']*1.2 for op in ops),http_error=bool(error) and sum(error)/len(error)<=.01,purchase_completion=bool(purchases) and sum(purchases)/len(purchases)>=.99,no_drops=drops==0)
        # plan.md defines recovery p95 without an operation filter: use all HTTP.
        # Retain the stricter per-operation comparison as a separate diagnostic.
        operation_diagnostic=conditions.pop('operation_p95')
        passed=all(conditions.values());streak=streak+1 if passed else 0
        if streak>=3 and recovery_confirmed is None:recovery_confirmed=(i+1)*30
        windows.append(dict(start_seconds_after_observed_recovery=i*30,end_seconds_after_observed_recovery=(i+1)*30,conditions=conditions,passed=passed,operation_p95_diagnostic_pass=operation_diagnostic,http_latency_ms=latency,operation_latency_ms=ops,http_errors=sum(error),http_samples=len(error),purchase_samples=len(purchases),purchase_successes=sum(purchases),dropped_iterations=drops))
    result.update(recovery_windows_30s=windows,recovery_three_consecutive_windows_pass=recovery_confirmed is not None,recovery_confirmed_seconds_after_observed_recovery=recovery_confirmed,observed_recovery_origin_seconds_after_first_start=recovery_origin-first_start,recovery_window_note='Origin is first workflow-start point tagged recovery. HTTP windows use emission timestamps and phase filter. Last bucket excluded from gate as potentially partial; origin differs from exact scenario boundary by scheduling offset.')
    result['first_drop_seconds_after_first_start']=min((stamp-first_start for stamp,_ in drop_points),default=None)
    for bucket in result['timeline_1s']:
        bucket['http_latency_ms']=distribution(latency_buckets[bucket['start_s']])
    (directory/'analysis.json').write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    report=directory/'report';report.mkdir(exist_ok=True)
    body='<meta charset="utf-8"><title>Spike Timeline & Recovery</title><style>body{font:15px system-ui;margin:35px}table{border-collapse:collapse}td,th{border:1px solid #aaa;padding:8px}pre{white-space:pre-wrap}</style><h1>Spike — Timeline & Recovery</h1>'
    def chart(title, series, xkey, ykey):
        maximum=max((p[ykey] for points in series.values() for p in points),default=1) or 1
        colors=['#2563eb','#dc2626']
        out=f'<h2>{title}</h2><p>Time: 0–400s; vertical scale: 0–{maximum:.2f}. Blue=backend, red=k6. Resource time uses runner elapsed clock.</p><svg viewBox="0 0 1000 220" style="width:100%;max-width:1200px;border:1px solid #aaa" role="img" aria-label="{title}">'
        for color,(name,points) in zip(colors,series.items()):
            coords=' '.join(f'{p[xkey]/400*980+10:.2f},{210-p[ykey]/maximum*200:.2f}' for p in points)
            out+=f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="1.5"/>'
        for seconds in (120,125,185,190,370):
            pos=seconds/400*980+10;out+=f'<line x1="{pos}" x2="{pos}" y1="0" y2="220" stroke="#aaa" stroke-dasharray="4 4"/>'
        return out+'</svg>'
    body+=chart('CPU % across 16 logical processors',resource_timeline,'elapsed_s','cpu_percent')
    body+=chart('Process working set, MiB',resource_timeline,'elapsed_s','ram_MiB')
    body+=f'<p>Highest measured passing rate: {highest}. Exit {metadata["exit_code"]}. Business correctness: {all_run["business_correct_rate"]["rate"]}. Recovery meets SLO: {result["recovery_meets_slo"]}.</p>'
    body+='<p>Native dashboard: <a href="../k6-dashboard.html">Open k6 HTML dashboard</a></p><table><tr><th>Stage</th><th>Target/s</th><th>Achieved starts/s</th><th>HTTP RPS</th><th>Purchase TPS</th><th>HTTP failure</th><th>Read p95 ms</th><th>Write p95 ms</th><th>Performance gates</th></tr>'
    for phase,rate in measured:
        p=phases[phase];body+=f'<tr><td>{phase}</td><td>{rate}</td><td>{p["achieved_starts_per_second"]}</td><td>{p["http_rps"]}</td><td>{p["purchase_tps"]}</td><td>{p["http_req_failed"]["rate"]}</td><td>{p["operation_latency_ms"]["read"]["p95"]}</td><td>{p["operation_latency_ms"]["write"]["p95"]}</td><td>{p["performance_pass"]}</td></tr>'
    body+='</table><h2>Endpoint × stage latency, ms</h2><table><tr><th>Stage</th><th>Endpoint</th><th>n</th><th>p50</th><th>p95</th><th>p99</th><th>max</th></tr>'
    for phase,_ in measured:
        for endpoint,v in phases[phase]['endpoint_latency_ms'].items():
            body+=f'<tr><td>{phase}</td><td>{html.escape(endpoint)}</td><td>{v["n"]}</td>'+''.join(f'<td>{v[k]:.3f}</td>' for k in ('p50','p95','p99','max'))+'</tr>'
    body+='</table><h2>30-second recovery windows</h2><pre>'+html.escape(json.dumps(windows,indent=2))+'</pre><h2>Timeline / resources / all metrics</h2><pre>'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre><a href="../raw.ndjson.gz">Full raw gzip</a> | <a href="../summary.json">Native summary</a> | <a href="../monitoring.csv">Monitoring</a>'
    (report/'index.html').write_text('<!doctype html>'+body,encoding='utf-8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('directory',type=Path)
    data=summarize(parser.parse_args().directory)
    print(json.dumps({k:data[k] for k in ('run_id','run_valid','all_run','highest_measured_passing_rate','recovery_p95_ratio_to_baseline','native_failed_thresholds','resources')},indent=2))
