"""Post-process completed bundle runs only; no SUT requests or mutations."""
import csv
from datetime import datetime
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[2]
BASE={'load':'load-20261130-0008','stress':'stress-20261130-phase6','spike':'spike-20261130-phase7','soak':'soak-20261130-phase8-20'}
RUNS={kind:f'optimized-{kind}-20261130' for kind in BASE}
RUNS['soak']='optimized-soak-retest-20261130'
def save(path,value):path.write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())
def archive_interrupted():
    directory=ROOT/'results/optimized-soak-20261130'
    raw=directory/'raw.ndjson';archive=directory/'raw.ndjson.gz'
    if not archive.exists():
        with raw.open('rb') as src,gzip.GzipFile(filename=str(archive),mode='wb',compresslevel=6,mtime=0) as dst:shutil.copyfileobj(src,dst)
    digest=hashlib.sha256()
    with gzip.open(archive,'rb') as src:
        while chunk:=src.read(1048576):digest.update(chunk)
    assert digest.hexdigest()==hashlib.file_digest(raw.open('rb'),'sha256').hexdigest()
    native=json.loads((directory/'summary.json').read_bytes());snapshot=json.loads((directory/'after.json').read_bytes())
    save(directory/'interrupted-run.json',dict(continuous_endurance_claim_valid=False,reason='128-second sample gap, EOF/reset; cause not proven',raw_sha256=digest.hexdigest(),lossless_archive_verified=True,raw_bytes=raw.stat().st_size,gzip_bytes=archive.stat().st_size,native_values={n:native['metrics'].get(n,{}).get('values') for n in ('workflow_started','purchase_completed','http_req_failed','purchase_completion_rate','business_correct_rate','dropped_iterations')},snapshot_counts=snapshot['counts']))
    runtime=ROOT/'performance/runtime'/directory.name
    for name in ('backend.stdout.log','backend.stderr.log','session.json'):shutil.copyfile(runtime/name,directory/name)
    print('Interrupted Soak preserved with full raw',flush=True)
def monitoring_receipt():
    result={}
    for kind,name in RUNS.items():
        directory=ROOT/'results'/name
        rows=[r for r in csv.DictReader((directory/'monitoring.csv').open(encoding='utf-8-sig')) if r['role']=='backend']
        gap=max(float(b['elapsed_seconds'])-float(a['elapsed_seconds']) for a,b in zip(rows,rows[1:]))
        result[kind]=dict(run=name,maximum_monitoring_gap_seconds=gap,no_large_interruption=gap<5,peak_wal_bytes=max(int(r['wal_size_bytes']) for r in rows),peak_shm_bytes=max(int(r['shm_size_bytes']) for r in rows))
        assert gap<5,(name,gap)
    save(ROOT/'evidence/optimization/monitoring-continuity.json',result)
def main():
    archive_interrupted()
    monitoring_receipt()
    comparisons=[]
    for kind,baseline in BASE.items():
        directory=ROOT/'results'/RUNS[kind]
        meta=json.loads((directory/'run-metadata.json').read_text(encoding='utf-8-sig'))
        assert 'finished_at_utc' in meta and not meta.get('safety_stop')
        raw=directory/'raw.ndjson';archive=directory/'raw.ndjson.gz'
        if not archive.exists():
            with raw.open('rb') as src,gzip.GzipFile(filename=str(archive),mode='wb',compresslevel=6,mtime=0) as dst:shutil.copyfileobj(src,dst)
        digest=hashlib.sha256()
        with gzip.open(archive,'rb') as src:
            while chunk:=src.read(1048576):digest.update(chunk)
        assert digest.hexdigest()==hashlib.file_digest(raw.open('rb'),'sha256').hexdigest()
        save(directory/'raw-archive.json',dict(raw_sha256=digest.hexdigest(),raw_bytes=raw.stat().st_size,gzip_bytes=archive.stat().st_size,lossless_verified=True))
        current=importlib.import_module('summarize_'+kind).summarize(directory)
        verification=importlib.import_module('verify_'+kind).verify(ROOT,directory,directory/'after.sqlite')
        save(directory/'verification.json',verification)
        runtime=ROOT/'performance/runtime'/directory.name
        for name in ('backend.stdout.log','backend.stderr.log','session.json'):
            shutil.copyfile(runtime/name,directory/name)
        assert (directory/'k6-dashboard.html').stat().st_size>1000
        with gzip.open(directory/'dashboard-events.ndjson.gz','rt') as src:events=[json.loads(line) for line in src if line.strip()]
        assert events[-1]['event']=='stop'
        names=sorted({k for e in events if e['event']=='metric' for k in e['data']});values=[e['data'] for e in events if e['event']=='cumulative'][-1]
        native=json.loads((directory/'summary.json').read_bytes())
        for name in ('http_reqs','workflow_started','purchase_completed','iterations'):
            assert values[names.index(name)][0]==native['metrics'][name]['values']['count']
        save(directory/'dashboard-verification.json',dict(stop_event_present=True,counters_match_native=True,html_bytes=(directory/'k6-dashboard.html').stat().st_size))
        old=json.loads((ROOT/'results'/baseline/'analysis.json').read_bytes())
        phases=['measurement'] if kind in ('load','soak') else ['plateau_2x','plateau_4x','plateau_8x','recovery'] if kind=='stress' else ['baseline','peak','recovery']
        for phase in phases:
            a=old['phases'][phase];b=current['phases'][phase]
            row=dict(scenario=kind,phase=phase,A_run=baseline,B_run=directory.name,A_starts_s=a['achieved_starts_per_second'],B_starts_s=b['achieved_starts_per_second'],A_http_rps=a['http_rps'],B_http_rps=b['http_rps'],A_tps=a['purchase_tps'],B_tps=b['purchase_tps'])
            for op in ('read','write'):
                av=a['operation_latency_ms'][op]['p95'];bv=b['operation_latency_ms'][op]['p95']
                row.update({f'A_{op}_p95_ms':av,f'B_{op}_p95_ms':bv,f'{op}_p95_change_percent':(bv-av)/av*100})
            comparisons.append(row)
        print(kind,'exit',meta['exit_code'],'verified',verification['persisted_orders_verified'],'orders',flush=True)
    out=ROOT/'evidence/optimization'
    save(out/'comparison.json',comparisons)
    with (out/'comparison.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(comparisons[0]));writer.writeheader();writer.writerows(comparisons)
    save(out/'source.json',dict(baseline_revision='85af3ba875c88283615e22cb108f13e2fccaf0e9',optimized_revision=subprocess.check_output(['git','-C',str(ROOT/'eshop-sut'),'rev-parse','HEAD'],text=True).strip(),patch='evidence/optimization/bundle.patch',interpretation='Combined package effect only; historical A and B are not randomized contemporary repetitions. Cart correctness differs.'))
if __name__=='__main__':main()
