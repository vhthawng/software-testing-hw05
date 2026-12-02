"""Read-only evidence checks plus submission receipts; does not log chat or run SUT."""
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def main():
    documents=['README.md','report.md','docs/submission-review-checklist.md','docs/demo-environment.md',
               'docs/phase10-report.md','docs/skill-demo-script.md','docs/issues/README.md']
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
    for name in ['report.pdf','docs/ai-critique.pdf','docs/phase10-continuous-performance-proposal.pdf']:
        reader=PdfReader(ROOT/name)
        text='\n'.join(page.extract_text() or '' for page in reader.pages)
        assert 'Võ Hữu Thắng' in text and '\ufffd' not in text,name
        pdfs.append(dict(file=name,pages=len(reader.pages),sha256=digest(ROOT/name),vietnamese_extracts=True))
    receipt=dict(local_links_checked=checked_links,historical_artifact_hashes_verified=len(historical),
                 bundle_deliverable_hashes_verified=len(bundle),demo=demo,pdfs=pdfs,
                 videos='User-provided links; content and visibility not independently verified',
                 pending_review='docs/submission-review-checklist.md',
                 audit_transcript_modified=False,audit_logging_invoked=False,submission_zip_created=False)
    directory=ROOT/'evidence/submission'
    directory.mkdir(exist_ok=True)
    (directory/'verification.json').write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    paths={ROOT/name for name in documents+['git-log.txt','performance/tools/build_submission_pdfs.py','performance/tools/verify_submission.py']}
    paths.update(ROOT/name for name in ['docs/phase10-continuous-performance-proposal.md','report.pdf','docs/ai-critique.pdf','docs/phase10-continuous-performance-proposal.pdf'])
    for base in [ROOT/'evidence/demo',directory,ROOT/'results/video-load-20261202-092731-430',ROOT/'results/video-stress-20261202-094920-745']:
        paths.update(p for p in base.rglob('*') if p.is_file() and p.name!='artifact-manifest.json')
    manifest=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(paths)]
    (directory/'artifact-manifest.json').write_bytes((json.dumps(dict(files=manifest,scope='Consolidated reports, PDFs and copied demo evidence; existing baselines verified separately'),ensure_ascii=False,indent=2)+'\n').encode())
    print(f'PASS: {checked_links} local links, {len(historical)} historical hashes, {len(bundle)} bundle hashes, 2 full demo archives, 3 PDFs')


if __name__=='__main__':
    main()
