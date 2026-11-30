"""Independent Phase 9 cross-check using the project skill, without generating load."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3

ROOT=Path(__file__).resolve().parents[2]
SKILL=ROOT/'.agents/skills/k6-performance-testing/scripts/analyze_k6.py'
spec=importlib.util.spec_from_file_location('independent_skill_analysis',SKILL)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
OUT=ROOT/'evidence/phase9';OUT.mkdir(parents=True,exist_ok=True)


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())


def verify_immutable_artifacts():
    checked=[]
    for phase in range(3,9):
        manifest=json.loads((ROOT/f'evidence/phase{phase}/artifact-manifest.json').read_bytes())
        for item in manifest['files']:
            name=item['path']
            # Exclude shared source/docs that are intentionally versioned by later phases.
            if not name.startswith(('results/',f'evidence/phase{phase}/')):continue
            path=ROOT/name
            assert path.stat().st_size==item['bytes'],name
            assert hashlib.file_digest(path.open('rb'),'sha256').hexdigest()==item['sha256'],name
            checked.append(name)
    save(OUT/'artifact-integrity.json',dict(verified_files=checked,count=len(checked),shared_source_and_docs_excluded=True))
    print(f'Immutable historical artifacts verified: {len(checked)}',flush=True)


def main():
    verify_immutable_artifacts()
    receipts=[]
    for directory in sorted((ROOT/'results').iterdir()):
        if not directory.is_dir() or not (directory/'summary.json').exists():continue
        raw=directory/'raw.ndjson'
        # Original uncompressed files are retained locally; do not replace original evidence.
        if not raw.exists():raise FileNotFoundError(f'Decompress preserved raw gzip to {raw} before analysis')
        print('Analyzing '+directory.name,flush=True)
        result=module.analyze(raw,counters=('workflow_started','purchase_completed','script_errors','dataset_errors'),rates=('purchase_completion_rate','business_correct_rate'),trends_ms=('workflow_duration',))
        save(OUT/'independent'/f'{directory.name}.json',result)
        native=json.loads((directory/'summary.json').read_bytes())
        prior=json.loads((directory/'analysis.json').read_bytes())
        metadata=json.loads((directory/'run-metadata.json').read_text(encoding='utf-8-sig'))
        assert result['http_requests']==native['metrics']['http_reqs']['values']['count']
        assert result['completed_iterations']==native['metrics']['iterations']['values']['count']
        for name in ('workflow_started','purchase_completed','script_errors','dataset_errors'):
            assert result['custom_metrics'][name]['count']==native['metrics'][name]['values']['count']
        for name in ('purchase_completion_rate','business_correct_rate'):
            assert abs(result['custom_metrics'][name]['samples']['rate']-native['metrics'][name]['values']['rate'])<1e-12
        assert result['http_failure']['rate']==native['metrics']['http_req_failed']['values']['rate']
        expected_sha=next(prior[k] for k in ('raw_uncompressed_sha256','raw_sha256','source_sha256') if k in prior)
        assert expected_sha==result['source_sha256']
        comparisons=0
        for group in result['latency_groups']:
            expected=None
            if 'phases' in prior:expected=prior['phases'].get(group['phase'],{}).get('endpoint_latency_ms',{}).get(group['name'])
            elif 'levels' in prior:
                level=next((v for v in prior['levels'] if v['phase']==group['phase']),None)
                if level:expected=level['endpoint_latency_ms'].get(group['name'])
            elif 'endpoint_latency_ms' in prior:expected=prior['endpoint_latency_ms'].get(group['name'])
            if expected:
                assert expected['n']==group['latency']['n']
                for q in ('p50','p95','p99'):assert abs(expected[q]-group['latency'][q+'_ms'])<1e-6,(directory.name,group['name'],q)
                comparisons+=1
        required=('summary.json','console.log','stderr.log','exit-code.txt','monitoring.csv','run-metadata.json')
        assert all((directory/f).is_file() for f in required)
        assert int((directory/'exit-code.txt').read_text(encoding='utf-8-sig').strip())==metadata['exit_code']==99
        native_drop=native['metrics'].get('dropped_iterations',{}).get('values',{}).get('count',0)
        if result['dropped_iterations'] is not None:assert result['dropped_iterations']==native_drop
        checks=dict(raw_sha_matches_recorded_analysis=True,skill_counts_rates_match_native=True,matched_endpoint_distributions=comparisons,files_present=list(required),raw_dropped_counter=result['dropped_iterations'],native_dropped_count=native_drop,raw_line_schema_validated_by_skill=True)
        receipts.append(dict(run=directory.name,checks=checks,http_requests=result['http_requests'],iterations=result['completed_iterations'],exit_code=99,raw_sha256=result['source_sha256']))
        print('Verified '+directory.name+f': {comparisons} endpoint populations',flush=True)
    snapshot=ROOT/'evidence/phase8/snapshots/after-soak-20.sqlite'
    with sqlite3.connect(snapshot.resolve().as_uri()+'?mode=ro',uri=True) as db:
        inspection=dict(source=str(snapshot.relative_to(ROOT)),sqlite_library_version=sqlite3.sqlite_version,read_only=True,journal_mode=db.execute('PRAGMA journal_mode').fetchone()[0],indexes={t:list(db.execute(f'PRAGMA index_list({t})')) for t in ('users','orders')},query_plans={
            'login_by_email':list(db.execute('EXPLAIN QUERY PLAN SELECT * FROM users WHERE email=?',('perf@example.com',))),
            'order_history':list(db.execute('EXPLAIN QUERY PLAN SELECT * FROM orders WHERE user_id=? ORDER BY id DESC',(3,)))})
    save(OUT/'sqlite-inspection.json',inspection)
    save(OUT/'verification.json',dict(runs=receipts,skill_script_sha256=hashlib.sha256(SKILL.read_bytes()).hexdigest(),notes=['No request sent; all processing uses recorded files.','Missing raw dropped points are kept as null; native counters supply recorded zeros.','Historical documentation/source files may change between phases; raw hashes are verified against their recorded analyses.','Independent skill groups compare endpoint percentiles; aggregate read/write percentiles remain cross-checked against native summary, never averaged from endpoint p95.']))


if __name__=='__main__':main()
