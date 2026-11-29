"""Select a load rate from a completed, recorded calibration; never alter raw data."""
from collections import defaultdict,Counter
from datetime import datetime
from pathlib import Path
import argparse,csv,hashlib,html,json
from summarize_smoke import distribution

LEVELS={'level_1':(1,120),'level_2':(2,120),'level_5':(5,120)}

def summarize(directory):
    groups=defaultdict(lambda:defaultdict(list));all_points=defaultdict(list)
    raw=directory/'raw.ndjson'
    for line in raw.open(encoding='utf-8'):
        record=json.loads(line)
        if record.get('type')!='Point':continue
        metric=record['metric'];point=record['data'];phase=(point.get('tags') or {}).get('phase','untagged')
        groups[phase][metric].append(point);all_points[metric].append(point)
    summary=json.loads((directory/'summary.json').read_text(encoding='utf-8'))
    meta=json.loads((directory/'run-metadata.json').read_text(encoding='utf-8-sig'))
    def total(points,name):return sum(p['value'] for p in points.get(name,[]))
    def rate(points,name):
        v=[p['value'] for p in points.get(name,[])]
        return {'n':len(v),'true':sum(x!=0 for x in v),'rate':sum(x!=0 for x in v)/len(v)} if v else None
    def trend(points,name):return distribution([p['value'] for p in points.get(name,[])])
    monitor=list(csv.DictReader((directory/'monitoring.csv').open(encoding='utf-8-sig',newline='')))
    resources={}
    cpu_count=16
    for role in ['backend','k6']:
        rows=[r for r in monitor if r['role']==role]
        if not rows:raise ValueError('Missing monitoring for '+role)
        cpu=[]
        for before,after in zip(rows,rows[1:]):
            dt=(datetime.fromisoformat(after['timestamp_utc'].replace('Z','+00:00'))-datetime.fromisoformat(before['timestamp_utc'].replace('Z','+00:00'))).total_seconds()
            if dt>0:cpu.append(max(0,float(after['cpu_seconds_total'])-float(before['cpu_seconds_total']))/dt/cpu_count*100)
        resources[role]={'samples':len(rows),'peak_working_set_bytes':max(int(r['working_set_bytes']) for r in rows),'peak_private_bytes':max(int(r['private_bytes']) for r in rows),'peak_cpu_percent_of_16_logical_processors':max(cpu,default=0)}
    min_free=min(int(r['available_ram_bytes']) for r in monitor)
    dropped_native=summary['metrics'].get('dropped_iterations',{}).get('values',{}).get('count')
    complete=(total(all_points,'workflow_started')==total(all_points,'iterations')==len(all_points['purchase_completion_rate'])==len(all_points['business_correct_rate']))
    global_valid=(not meta.get('safety_stop') and complete and total(all_points,'script_errors')==0 and total(all_points,'dataset_errors')==0 and dropped_native==0)
    levels=[]
    for phase,(target,seconds) in LEVELS.items():
        p=groups[phase];http=p.get('http_req_duration',[])
        operations={op:distribution([v['value'] for v in http if v.get('tags',{}).get('operation')==op]) for op in ['read','write']}
        endpoint=defaultdict(list)
        for point in http:endpoint[point['tags']['name']].append(point['value'])
        errors=rate(p,'http_req_failed');completion=rate(p,'purchase_completion_rate');workflow=trend(p,'workflow_duration')
        started=total(p,'workflow_started');ended=total(p,'purchase_completed');latency=trend(p,'http_req_duration')
        conditions={
          'sufficient_samples':bool(completion and completion['n']>=100 and len(endpoint)==10),
          'arrival_rate_achieved':started>=target*seconds*.99 and started<=target*seconds*1.01+1,
          'http_error_rate':bool(errors and errors['rate']<=.01),
          'purchase_completion_rate':bool(completion and completion['rate']>=.99),
          'read_p95':bool(operations['read'] and operations['read']['p95']<=300),
          'write_p95':bool(operations['write'] and operations['write']['p95']<=800),
          'each_endpoint_p95':bool(endpoint) and all(distribution(v)['p95'] <= (300 if name.startswith('GET ') else 800) for name,v in endpoint.items()),
          'http_p99':bool(latency and latency['p99']<=1500),
          'workflow_p95':bool(workflow and workflow['p95']<=8000),
          'global_run_valid_no_drops':global_valid,
        }
        levels.append({'phase':phase,'target_workflows_per_second':target,'duration_seconds':seconds,'started':started,
          'achieved_starts_per_second':started/seconds,'completed_in_phase':ended,'completion_tps_in_phase':ended/seconds,
          'http_requests':total(p,'http_reqs'),'http_rps':total(p,'http_reqs')/seconds,'http_failure':errors,
          'purchase_completion':completion,'business_correctness':rate(p,'business_correct_rate'),
          'http_latency_ms':latency,'operation_latency_ms':operations,'endpoint_latency_ms':{k:distribution(v) for k,v in sorted(endpoint.items())},
          'workflow_duration_ms':workflow,'workflow_active_duration_ms':trend(p,'workflow_active_duration'),
          'conditions':conditions,'eligible_for_load':all(conditions.values())})
    # Choose the highest measured level with passing lower levels as well.
    selected=None
    for level in levels:
        if not level['eligible_for_load']:break
        selected=level['target_workflows_per_second']
    failures=Counter((p.get('tags',{}).get('step'),p.get('tags',{}).get('reason')) for p in all_points['step_failures'])
    result={'raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'run_id':meta['run_id'],'exit_code':meta['exit_code'],
      'safety_stop':meta.get('safety_stop'),'global_run_valid':global_valid,'workflow_started':total(all_points,'workflow_started'),
      'iterations':total(all_points,'iterations'),'purchase_completed':total(all_points,'purchase_completed'),
      'http_requests':total(all_points,'http_reqs'),'http_failure':rate(all_points,'http_req_failed'),
      'checks':rate(all_points,'checks'),'purchase_completion':rate(all_points,'purchase_completion_rate'),
      'business_correctness':rate(all_points,'business_correct_rate'),'script_errors':total(all_points,'script_errors'),
      'dataset_errors':total(all_points,'dataset_errors'),'dropped_iterations_native':dropped_native,
      'peak_vus':max((p['value'] for p in all_points['vus']),default=None),'resources':resources,
      'min_available_ram_bytes':min_free,'levels':levels,'selected_load_rate':selected,
      'step_failures':[{'step':k[0],'reason':k[1],'count':v} for k,v in failures.items()],
      'limitations':['HTTP phase tags are assigned at request start; workflow result phase at completion. Cohorts differ at stage boundaries.',
       'Completion TPS includes pipeline fill/drain effects; configured load is validated using workflow starts, not completion TPS.',
       'Known cart-not-cleared defect is retained. Eligible-for-load concerns performance and purchase completion, not full business correctness.',
       'Two minutes per plateau selects a starting load; this is not an endurance/capacity certification.',
       'CPU normalized across this machine\'s 16 logical processors; low total CPU does not exclude a single-thread bottleneck.']}
    (directory/'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report=directory/'report';report.mkdir(exist_ok=True)
    body='<meta charset="utf-8"><title>EShop Calibration</title><style>body{font:16px system-ui;max-width:1200px;margin:40px auto;padding:20px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #999;padding:8px}pre{white-space:pre-wrap;background:#f3f4f6;padding:20px}</style><h1>EShop — Calibration</h1>'
    body+=f'<p>Selected Load rate: {selected} workflows/s. Native k6 exit: {meta["exit_code"]}. Business correctness remains a separate result.</p><table><tr><th>Target /s</th><th>Started</th><th>Achieved /s</th><th>HTTP RPS</th><th>HTTP error</th><th>Read p95 ms</th><th>Write p95 ms</th><th>Eligible</th></tr>'
    for level in levels:
        op=level['operation_latency_ms'];err=level['http_failure']
        body+=f'<tr><td>{level["target_workflows_per_second"]}</td><td>{level["started"]}</td><td>{level["achieved_starts_per_second"]:.3f}</td><td>{level["http_rps"]:.3f}</td><td>{err["rate"] if err else "unknown"}</td><td>{op["read"]["p95"] if op["read"] else "unknown"}</td><td>{op["write"]["p95"] if op["write"] else "unknown"}</td><td>{level["eligible_for_load"]}</td></tr>'
    body+='</table><pre>'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre><a href="../raw.ndjson">Raw</a> | <a href="../summary.json">k6 summary</a> | <a href="../monitoring.csv">Monitoring</a>'
    (report/'index.html').write_text('<!doctype html>'+body,encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);args=p.parse_args()
    print(json.dumps(summarize(args.directory),ensure_ascii=False,indent=2))
