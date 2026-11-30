"""Build a Soak Sustained Run Summary from native k6 point samples, without changing evidence."""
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
    measurement_origin = None
    minute_samples = []
    series = defaultdict(Counter)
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
            tags = point.get('tags') or {}
            phase = tags.get('phase', 'untagged')
            if phase == 'measurement':
                stamp = datetime.fromisoformat(point['time'].replace('Z','+00:00')).timestamp()
                if metric=='workflow_started' and measurement_origin is None:measurement_origin=stamp
                if metric in {'workflow_started','http_req_duration','http_req_failed','purchase_completion_rate','purchase_completed','workflow_duration'}:
                    minute_samples.append((stamp,metric,value,tags.get('operation')))

            if metric in trends | counters | rates:
                groups['all'][metric].append(value)
                groups[phase][metric].append(value)
            if metric == 'http_req_duration':
                endpoints[phase][tags['name']].append(value)
                operations[phase][tags['operation']].append(value)
            if metric == 'step_failures':
                failures[(tags.get('step'), tags.get('reason'))] += value
            if metric == 'vus':
                peak_vus = max(peak_vus, value)
            if metric in {'workflow_started', 'purchase_completed', 'http_reqs', 'http_req_failed'}:
                stamp = datetime.fromisoformat(point['time'].replace('Z', '+00:00')).timestamp()
                if metric == 'workflow_started' and first_start is None:
                    first_start = stamp
                if first_start is not None:
                    series[int((stamp-first_start)//10)*10][metric] += value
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
    for phase, seconds in [('warmup', 60), ('measurement', 720), ('ramp_recovery', 30), ('recovery', 90), ('drain', None)]:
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
    measurement = phases['measurement']
    target = metadata['soak_rate']
    dropped = native['metrics'].get('dropped_iterations', {}).get('values', {}).get('count')
    native_failed = {name: [key for key, value in metric.get('thresholds', {}).items() if not value['ok']]
                     for name, metric in native['metrics'].items() if any(not t['ok'] for t in metric.get('thresholds', {}).values())}
    # Cross-check independently aggregated raw counts/rates and measurement tails.
    verified = []
    for name in counters:
        actual = native['metrics'][name]['values']['count']
        if actual != all_run[name]:
            raise ValueError(f'Native/raw count mismatch: {name}')
        verified.append(name)
    for name in rates:
        if abs(native['metrics'][name]['values']['rate'] - all_run[name]['rate']) > 1e-9:
            raise ValueError(f'Native/raw rate mismatch: {name}')
        verified.append(name)
    for operation in ('read', 'write'):
        key = f'http_req_duration{{phase:measurement,operation:{operation}}}'
        if abs(native['metrics'][key]['values']['p(95)'] - measurement['operation_latency_ms'][operation]['p95']) > 1e-6:
            raise ValueError(f'Native/raw p95 mismatch: {operation}')
        verified.append(key)
    conditions = {
        'measurement_arrivals_achieved': abs(measurement['workflow_started'] - target*720) <= target*720*.01,
        'no_dropped_iterations': dropped == 0,
        'no_script_or_dataset_errors': all_run['script_errors'] == all_run['dataset_errors'] == 0,
        'all_started_workflows_finished': all_run['workflow_started'] == all_run['iterations'] == all_run['purchase_completion_rate']['n'],
        'no_safety_stop': metadata.get('safety_stop') is None,
        'measurement_http_error_rate_at_most_1pct': measurement['http_req_failed']['rate'] <= .01,
        'measurement_purchase_completion_at_least_99pct': measurement['purchase_completion_rate']['rate'] >= .99,
        'measurement_read_p95_at_most_300ms': measurement['operation_latency_ms']['read']['p95'] <= 300,
        'measurement_write_p95_at_most_800ms': measurement['operation_latency_ms']['write']['p95'] <= 800,
        'measurement_each_endpoint_p95': all(d['p95'] <= (300 if n.startswith('GET ') else 800) for n, d in measurement['endpoint_latency_ms'].items()),
        'measurement_http_p99_at_most_1500ms': measurement['http_req_duration_ms']['p99'] <= 1500,
        'measurement_workflow_p95_at_most_8000ms': measurement['workflow_duration_ms']['p95'] <= 8000,
        'no_other_native_threshold_failures': set(native_failed) <= {'business_correct_rate'},
    }
    with (directory / 'monitoring.csv').open(encoding='utf-8-sig', newline='') as stream:
        monitoring = list(csv.DictReader(stream))
    resources = {}
    for role in ('backend', 'k6'):
        rows = [r for r in monitoring if r['role'] == role]
        if len(rows) < 2:
            raise ValueError('Insufficient monitoring: ' + role)
        cpu = []
        for before, after in zip(rows, rows[1:]):
            dt = float(after['elapsed_seconds'])-float(before['elapsed_seconds'])
            if dt > 0:
                cpu.append(max(0, float(after['cpu_seconds_total'])-float(before['cpu_seconds_total']))/dt/16*100)
        resources[role] = {'samples': len(rows), 'peak_working_set_MiB': max(int(r['working_set_bytes']) for r in rows)/1048576,
                           'peak_private_MiB': max(int(r['private_bytes']) for r in rows)/1048576,
                           'peak_cpu_percent_of_16_processors': max(cpu)}
    result = {'run_id': metadata['run_id'], 'raw_uncompressed_sha256': digest.hexdigest(), 'exit_code': metadata['exit_code'],
              'all_run': all_run, 'phases': phases, 'dropped_iterations_native': dropped, 'peak_vus': peak_vus,
              'native_failed_thresholds': native_failed, 'raw_native_cross_checks': verified,
              'performance_conditions': conditions, 'performance_pass': all(conditions.values()),
              'business_correctness_pass': all_run['business_correct_rate']['rate'] == 1,
              'resources': resources, 'min_available_ram_MiB': min(int(r['available_ram_bytes']) for r in monitoring)/1048576,
              'step_failures': [{'step': k[0], 'reason': k[1], 'count': v} for k, v in failures.items()],
              'timeline_10s': [dict(start_s=k, **v) for k, v in sorted(series.items())],
              'limitations': ['HTTP phase is assigned at request start; workflow result phase at completion. Measurement populations differ at boundaries.',
                              'Percentiles use all original samples, including failed responses; no percentile averaging.',
                              '10-second timeline buckets use point emission time, relative to first workflow start; last bucket can be partial.',
                              'CPU/RAM sampling is approximately 1 second; free RAM approximately 5 seconds. Peaks between samples can be missed.',
                              'Backend and k6 share this 16-logical-processor machine. Background activity and dashboard/evidence tools may affect results.',
                              'This single 12-minute measurement is an observed endurance bound, not maximum capacity or proof of long-term stability.']}
    minutes=[]
    for i in range(12):
        start=measurement_origin+i*60;end=start+60
        rows=[r for r in minute_samples if start<=r[0]<end]
        durations=[r[2] for r in rows if r[1]=='http_req_duration']
        errors=[r[2] for r in rows if r[1]=='http_req_failed']
        purchases=[r[2] for r in rows if r[1]=='purchase_completion_rate']
        minute=dict(minute=i+1,started=sum(r[2] for r in rows if r[1]=='workflow_started'),http_requests=len(durations),http_rps=len(durations)/60,purchase_tps=sum(r[2] for r in rows if r[1]=='purchase_completed')/60,http_failure_rate=sum(errors)/len(errors) if errors else None,purchase_completion_rate=sum(purchases)/len(purchases) if purchases else None,http_latency_ms=distribution(durations),workflow_duration_ms=distribution([r[2] for r in rows if r[1]=='workflow_duration']),operation_latency_ms={op:distribution([r[2] for r in rows if r[1]=='http_req_duration' and r[3]==op]) for op in ('read','write')})
        minutes.append(minute)
    result.update(target_rate=target,measurement_minutes=minutes,minute_window_note='Windows anchored at first workflow-start tagged measurement; HTTP uses emission time and phase filter. Final minute may be slightly partial at phase end. Whole-phase gates use authoritative tags.')
    resource_timeline={}
    for role in ('backend','k6'):
        rows=[r for r in monitoring if r['role']==role]
        resource_timeline[role]=[dict(elapsed_s=float(r['elapsed_seconds']),working_set_MiB=int(r['working_set_bytes'])/1048576,private_MiB=int(r['private_bytes'])/1048576,database_size_bytes=int(r['database_size_bytes']),cpu_percent=(max(0,float(r['cpu_seconds_total'])-float(rows[i-1]['cpu_seconds_total']))/(float(r['elapsed_seconds'])-float(rows[i-1]['elapsed_seconds']))/16*100 if i else 0)) for i,r in enumerate(rows)]
    result['resource_timeline']=resource_timeline
    origin_offset=first_start-datetime.fromisoformat(metadata['started_at_utc'].replace('Z','+00:00')).timestamp()
    result['first_workflow_offset_from_metadata_seconds']=origin_offset
    result['resource_comparison']={role:{period:dict(samples=len(selected),median_working_set_MiB=distribution([int(r['working_set_bytes'])/1048576 for r in selected])['p50'],median_private_MiB=distribution([int(r['private_bytes'])/1048576 for r in selected])['p50'],database_size_bytes=max(int(r['database_size_bytes']) for r in selected)) for period,lo,hi in [('measurement_first_minute',60,120),('measurement_last_minute',720,780),('recovery_last_minute',840,900)] if (selected:=[r for r in monitoring if r['role']==role and lo+origin_offset<=float(r['elapsed_seconds'])<hi+origin_offset])} for role in ('backend','k6')}
    database_monitor=directory/'database-monitoring.csv'
    if database_monitor.exists():
        result['database_growth_samples']=list(csv.DictReader(database_monitor.open(encoding='utf-8',newline='')))
    (directory / 'analysis.json').write_bytes((json.dumps(result, ensure_ascii=False, indent=2)+'\n').encode())
    report = directory / 'report'
    report.mkdir(exist_ok=True)
    body = '<!doctype html><meta charset="utf-8"><title>EShop Soak Sustained Run Summary</title><style>body{font:16px system-ui;max-width:1200px;margin:40px auto;padding:20px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:9px;text-align:left}pre{white-space:pre-wrap;background:#f3f4f6;padding:20px}</style>'
    body += f'<h1>Soak Sustained Run Summary — {html.escape(metadata["run_id"])}</h1><p>Measurement: 720 seconds, target {target} workflows/s. Performance: {result["performance_pass"]}. Business correctness: {result["business_correctness_pass"]}. Native k6 exit: {metadata["exit_code"]}.</p>'
    def chart(title,key):
        maximum=max((p[key] for rows in resource_timeline.values() for p in rows),default=1) or 1
        out=f'<h2>{title}</h2><p>0–900 seconds since first workflow (approximate scenario origin); vertical scale 0–{maximum:.2f}. Blue=backend, red=k6.</p><svg viewBox="0 0 1000 220" style="width:100%;max-width:1200px;border:1px solid #aaa" role="img" aria-label="{title}">'
        for color,(role,rows) in zip(('#2563eb','#dc2626'),resource_timeline.items()):
            points=' '.join(f'{max(0,p["elapsed_s"]-origin_offset)/900*980+10:.2f},{210-p[key]/maximum*200:.2f}' for p in rows)
            out+=f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="1.5"/>'
        for second in (60,780,810):
            pos=second/900*980+10;out+=f'<line x1="{pos}" x2="{pos}" y1="0" y2="220" stroke="#aaa" stroke-dasharray="4 4"/>'
        return out+'</svg>'
    body+=chart('CPU % over 16 logical processors','cpu_percent')
    body+=chart('Working set MiB','working_set_MiB')
    body+=chart('Private memory MiB','private_MiB')
    body += f'<p>Measured arrivals: {measurement["workflow_started"]}; HTTP RPS: {measurement["http_rps"]:.3f}; purchase TPS: {measurement["purchase_tps"]:.3f}; dropped iterations: {dropped}.</p>'
    body += '<h2>Stage summary</h2><table><tr><th>Phase</th><th>Seconds</th><th>Started</th><th>HTTP requests</th><th>HTTP RPS</th><th>Completed purchases</th><th>Purchase TPS</th></tr>'
    for phase, values in phases.items():
        body += f'<tr><td>{phase}</td><td>{values["duration_seconds"]}</td><td>{values["workflow_started"]}</td><td>{values["http_reqs"]}</td><td>{values["http_rps"]}</td><td>{values["purchase_completed"]}</td><td>{values["purchase_tps"]}</td></tr>'
    body += '</table><p>HTTP phase tags use request start; purchase counters use workflow completion. Arrivals and completions near stage boundaries belong to different populations.</p>'
    body += '<p><a href="../k6-dashboard.html">Native k6 dashboard</a></p><h2>Per-minute sustained workload</h2><table><tr><th>Minute</th><th>Started</th><th>HTTP RPS</th><th>Purchase TPS</th><th>Read p95 ms</th><th>Write p95 ms</th><th>HTTP failure</th><th>Purchase completion</th></tr>'
    for minute in minutes:
        body+=f'<tr><td>{minute["minute"]}</td><td>{minute["started"]}</td><td>{minute["http_rps"]:.3f}</td><td>{minute["purchase_tps"]:.3f}</td><td>{minute["operation_latency_ms"]["read"]["p95"]:.3f}</td><td>{minute["operation_latency_ms"]["write"]["p95"]:.3f}</td><td>{minute["http_failure_rate"]}</td><td>{minute["purchase_completion_rate"]}</td></tr>'
    body+='</table>'
    body += '<h2>Measurement endpoint latency (milliseconds)</h2><table><tr><th>Endpoint</th><th>n</th><th>p50</th><th>p95</th><th>p99</th><th>max</th></tr>'
    for name, values in measurement['endpoint_latency_ms'].items():
        body += f'<tr><td>{html.escape(name)}</td><td>{values["n"]}</td>' + ''.join(f'<td>{values[k]:.3f}</td>' for k in ('p50', 'p95', 'p99', 'max')) + '</tr>'
    body += '</table><h2>All measurements, gates and limitations</h2><pre>'+html.escape(json.dumps(result, ensure_ascii=False, indent=2))+'</pre>'
    body += f'<p><a href="../{raw.name}">Full raw data</a> | <a href="../summary.json">Native k6 summary</a> | <a href="../monitoring.csv">Process monitoring</a></p>'
    (report / 'index.html').write_text(body, encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    data = summarize(args.directory)
    print(json.dumps({k: data[k] for k in ('run_id', 'performance_pass', 'business_correctness_pass', 'performance_conditions', 'resources')}, indent=2))
