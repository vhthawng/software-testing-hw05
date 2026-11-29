"""Summarize a recorded smoke run, retaining raw evidence and explicit denominators."""
from collections import defaultdict,Counter
from pathlib import Path
from datetime import datetime
import argparse,csv,hashlib,html,json

def distribution(values):
    if not values:return None
    a=sorted(values)
    def percentile(p):
        pos=(len(a)-1)*p;lo=int(pos);hi=min(lo+1,len(a)-1)
        return a[lo]+(a[hi]-a[lo])*(pos-lo)
    return {'n':len(a),'min':a[0],'avg':sum(a)/len(a),'p50':percentile(.5),'p95':percentile(.95),'p99':percentile(.99),'max':a[-1]}

def summarize(directory):
    raw=directory/'raw.ndjson';metrics=defaultdict(list);endpoints=defaultdict(list)
    for line in raw.read_text(encoding='utf-8').splitlines():
        r=json.loads(line)
        if r.get('type')=='Point':
            metrics[r['metric']].append(r['data'])
            if r['metric']=='http_req_duration':endpoints[r['data']['tags']['name']].append(r['data']['value'])
    meta=json.loads((directory/'run-metadata.json').read_text(encoding='utf-8-sig'))
    def values(name):return [p['value'] for p in metrics[name]]
    def total(name):return sum(values(name)) if metrics[name] else None
    def rate(name):
        v=values(name)
        return {'n':len(v),'true':sum(x!=0 for x in v),'rate':sum(x!=0 for x in v)/len(v)} if v else None
    elapsed=(datetime.fromisoformat(meta['finished_at_utc'].replace('Z','+00:00'))-datetime.fromisoformat(meta['started_at_utc'].replace('Z','+00:00'))).total_seconds()
    monitoring=list(csv.DictReader((directory/'monitoring.csv').open(encoding='utf-8-sig',newline='')))
    resources={role:{'samples':len(rows),'peak_working_set_bytes':max(int(r['working_set_bytes']) for r in rows),'peak_private_bytes':max(int(r['private_bytes']) for r in rows)} for role in ['backend','k6'] if (rows:=[r for r in monitoring if r['role']==role])}
    failed=Counter((p.get('tags',{}).get('step'),p.get('tags',{}).get('reason')) for p in metrics['step_failures'])
    result={'source_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'exit_code':meta['exit_code'],
      'workflow_started':total('workflow_started'),'purchase_completed':total('purchase_completed'),'iterations':total('iterations'),
      'http_requests':total('http_reqs'),'http_failure':rate('http_req_failed'),'checks':rate('checks'),
      'purchase_completion':rate('purchase_completion_rate'),'business_correctness':rate('business_correct_rate'),
      'script_errors':total('script_errors'),'dataset_errors':total('dataset_errors'),
      'http_latency_ms':distribution(values('http_req_duration')),'workflow_duration_ms':distribution(values('workflow_duration')),
      'workflow_active_duration_ms':distribution(values('workflow_active_duration')),
      'process_window_seconds':elapsed,'rps_over_process_window':total('http_reqs')/elapsed,
      'purchase_tps_over_process_window':total('purchase_completed')/elapsed,
      'endpoint_latency_ms':{k:distribution(v) for k,v in sorted(endpoints.items())},'resources':resources,
      'step_failures':[{'step':k[0],'reason':k[1],'count':v} for k,v in failed.items()],
      'limitations':['Smoke only: five samples per endpoint; tail percentiles are descriptive, not a capacity/SLO claim.','Process window includes startup/shutdown overhead; it is not steady-state load.','Monitoring sampled every ~0.5 seconds; peaks between samples may be missed.']}
    (directory/'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report=directory/'report';report.mkdir(exist_ok=True)
    body='<meta charset="utf-8"><title>EShop Phase 3 smoke</title><style>body{font:16px system-ui;max-width:1100px;margin:40px auto;padding:20px}pre{white-space:pre-wrap;background:#f3f4f6;padding:20px}table{border-collapse:collapse;width:100%}td,th{padding:8px;border:1px solid #aaa;text-align:left}</style><h1>EShop Phase 3 — Smoke</h1><p>Real SUT execution. Business correctness FAILED; inspect the raw evidence. Not a load/capacity test.</p>'
    body+='<table><tr><th>Endpoint</th><th>n</th><th>avg ms</th><th>p95 ms</th><th>max ms</th></tr>'
    for name,d in result['endpoint_latency_ms'].items():body+=f'<tr><td>{html.escape(name)}</td><td>{d["n"]}</td><td>{d["avg"]:.3f}</td><td>{d["p95"]:.3f}</td><td>{d["max"]:.3f}</td></tr>'
    body+='</table><h2>Recorded metrics and limitations</h2><pre>'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre><p><a href="../raw.ndjson">Raw NDJSON</a> | <a href="../summary.json">k6 summary</a> | <a href="../monitoring.csv">Process monitoring</a></p>'
    (report/'index.html').write_text('<!doctype html>'+body,encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);args=p.parse_args()
    print(json.dumps(summarize(args.directory),ensure_ascii=False,indent=2))
