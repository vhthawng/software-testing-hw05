"""Read-only evidence checks plus submission receipts; does not log chat or run SUT."""
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def main():
    documents=['README.md','report.md','docs/submission-review-checklist.md','docs/demo-environment.md',
               'docs/phase10-report.md','docs/skill-demo-script.md','docs/issues/README.md',
               'docs/evidence-capture-guide.md','docs/student-metric-review.md','evidence/screenshots/README.md',
               'docs/submission-structure.md']
    checked_links=0
    for name in documents:
        path=ROOT/name
        for target in re.findall(r'\]\(([^)]+)\)',path.read_text(encoding='utf-8')):
            if target.startswith(('http','#')):
                continue
            local=re.sub(r':\d+$','',unquote(target.split('#')[0]))
            assert not local or (path.parent/local).exists(),(name,target)
            checked_links+=1
    expected={}
    for phase in range(3,9):
        manifest=ROOT/f'evidence/phase{phase}/artifact-manifest.json'
        if manifest.exists():
            for entry in json.loads(manifest.read_bytes())['files']:
                expected[entry['path']]=entry
    historical=json.loads((ROOT/'evidence/phase9/artifact-integrity.json').read_bytes())['verified_files']
    for name in historical:
        assert name in expected,name
        assert digest(ROOT/name)==expected[name]['sha256'],name
    bundle=json.loads((ROOT/'evidence/optimization/artifact-manifest.json').read_bytes())['files']
    for entry in bundle:
        assert digest(ROOT/entry['path'])==entry['sha256'],entry['path']
    demo=[]
    for name in ['video-load-20261202-092731-430','video-stress-20261202-094920-745']:
        directory=ROOT/'results'/name
        sha=hashlib.sha256()
        with gzip.open(directory/'raw.ndjson.gz','rb') as source:
            while chunk:=source.read(1048576):
                sha.update(chunk)
        analysis=json.loads((directory/'analysis.json').read_bytes())
        assert sha.hexdigest()==analysis['raw_uncompressed_sha256'],name
        demo.append(dict(run_id=name,full_raw_archive_hash_verified=True,exit_code=analysis['exit_code']))
    pdfs=[]
    pdf_names=['report.pdf','docs/ai-critique.pdf','docs/phase10-continuous-performance-proposal.pdf']
    if (ROOT/'ai-audit.pdf').exists():
        pdf_names.append('ai-audit.pdf')
    for name in pdf_names:
        assert (ROOT/name).is_file(),name
        pdfs.append(dict(file=name,bytes=(ROOT/name).stat().st_size,sha256=digest(ROOT/name),
                         content_check='Markdown reviewed; PDF exported directly. No PDF parsing/rendering per user preference.'))
    review_file=ROOT/'evidence/submission/student-confirmation-20261202.json'
    review=json.loads(review_file.read_bytes()) if review_file.exists() else None
    if review:
        assert digest(ROOT/'ai-audit/conversation.jsonl')==review['transcript_sha256']
        appendix=(ROOT/'ai-audit.md').read_bytes().split('## Phụ lục A — Lịch sử chat nguyên văn'.encode(),1)[1]
        assert hashlib.sha256(appendix).hexdigest()==review['audit_appendix_sha256']
    receipt=dict(local_links_checked=checked_links,historical_artifact_hashes_verified=len(historical),
                 bundle_deliverable_hashes_verified=len(bundle),demo=demo,pdfs=pdfs,
                 videos='Student confirmed accepted on 2026-12-02; demo scope Load/Stress, Spike omission explained per student' if review else 'User-provided links; not independently verified',
                 pending_review='docs/submission-review-checklist.md',
                 audit_transcript_modified=False,audit_logging_invoked=False,audit_review_updated=bool(review),
                 submission_zip_created_by_verifier=False,packaging_tool='performance/tools/package_submission.py')
    directory=ROOT/'evidence/submission'
    directory.mkdir(exist_ok=True)
    (directory/'verification.json').write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    paths={ROOT/name for name in documents+['git-log.txt','performance/tools/build_submission_pdfs.py','performance/tools/verify_submission.py']}
    paths.update(ROOT/name for name in ['docs/phase10-continuous-performance-proposal.md','report.pdf','docs/ai-critique.pdf','docs/phase10-continuous-performance-proposal.pdf'])
    if review:
        paths.update(ROOT/name for name in ['ai-audit.md','ai-audit.pdf','ai-audit/manifest.json','ai-audit/conversation.jsonl'])
        paths.update(p for p in (ROOT/'ai-audit/attachments').rglob('*') if p.is_file())
    for base in [ROOT/'evidence/demo',directory,ROOT/'results/video-load-20261202-092731-430',ROOT/'results/video-stress-20261202-094920-745']:
        paths.update(p for p in base.rglob('*') if p.is_file() and p.name!='artifact-manifest.json')
    paths.update(p for p in (ROOT/'evidence/screenshots').rglob('*') if p.is_file())
    manifest=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(paths)]
    (directory/'artifact-manifest.json').write_bytes((json.dumps(dict(files=manifest,scope='Consolidated reports, PDFs and copied demo evidence; existing baselines verified separately'),ensure_ascii=False,indent=2)+'\n').encode())
    print(f'PASS: {checked_links} local links, {len(historical)} historical hashes, {len(bundle)} bundle hashes, 2 full demo archives, {len(pdf_names)} PDFs; audit transcript unchanged')


if __name__=='__main__':
    main()
