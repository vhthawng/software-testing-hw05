"""Copy the approved submission layout and create a verified ZIP; no SUT/audit logging."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import unquote
import zipfile

ROOT=Path(__file__).resolve().parents[2]
NAME='23120355_HW05_AI_Performance_100'
OUTPUT=ROOT/'submission'
STAGE=OUTPUT/NAME
ARCHIVE=OUTPUT/(NAME+'.zip')
DIRECTORIES=['docs','evidence','performance','resources','results','templates','ai-audit',
             '.agents/skills/k6-performance-testing']
ROOT_FILES=['README.md','report.md','report.pdf','git-log.txt','ai-audit.md','ai-audit.pdf',
            'plan.md','AGENTS.md','2026.HW05.Performance Testing_En.md','2026.HW05.Performance Testing_En.pdf']


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def allowed(path):
    relative=path.relative_to(ROOT)
    if any(part in ['.git','node_modules','__pycache__'] for part in relative.parts):
        return False
    name=relative.as_posix()
    if name.startswith(('performance/runtime/','ai-audit/backups/')):
        return False
    if name in ['performance/config/machine.local.json','ai-audit/.sync.lock',
                'ai-audit/watch-status.json','ai-audit/watcher.log'] or path.suffix=='.tmp':
        return False
    if path.name=='raw.ndjson' and path.with_name('raw.ndjson.gz').exists():
        return False
    return True


def verify_markdown_links():
    count=0
    missing=[]
    for path in STAGE.rglob('*.md'):
        fence=None
        for line in path.read_text(encoding='utf-8-sig',errors='replace').splitlines():
            marker=re.match(r'^\s*(`{3,})',line)
            if marker:
                if fence is None:
                    fence=marker[1]
                elif len(marker[1])>=len(fence):
                    fence=None
                continue
            if fence:
                continue
            for target in re.findall(r'!?\[[^]]*\]\(([^)]+)\)',line):
                if target.startswith(('http','#','mailto:','D:','C:')):
                    continue
                local=re.sub(r':\d+$','',unquote(target.split('#')[0]).strip('<>'))
                if local:
                    resolved=path.parent/local
                    count+=1
                    if not resolved.exists():
                        missing.append((path.relative_to(STAGE).as_posix(),target))
    if missing:
        raise ValueError(f'Missing packaged Markdown links: {missing}')
    return count


def main():
    if STAGE.exists() or ARCHIVE.exists():
        raise FileExistsError('Submission folder or ZIP already exists; refusing to overwrite.')
    assert STAGE.resolve().is_relative_to(ROOT.resolve())
    paths={ROOT/name for name in ROOT_FILES}
    for directory in DIRECTORIES:
        paths.update(path for path in (ROOT/directory).rglob('*') if path.is_file() and allowed(path))
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(path)
    STAGE.mkdir(parents=True)
    manifest=[]
    for path in sorted(paths):
        relative=path.relative_to(ROOT)
        target=STAGE/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target)
        checksum=sha(path)
        assert sha(target)==checksum,relative
        manifest.append(dict(path=relative.as_posix(),bytes=path.stat().st_size,sha256=checksum))
    links=verify_markdown_links()
    package_manifest=STAGE/'evidence/submission/package-manifest.json'
    package_manifest.write_bytes((json.dumps(dict(
        name=NAME,source_head=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
        scope='Approved files, original evidence and lossless raw gzip. Manifest excludes itself.',
        files=manifest,packaged_markdown_links_checked=links,
    ),ensure_ascii=False,indent=2)+'\n').encode())
    with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                archive.write(path,arcname=NAME+'/'+path.relative_to(STAGE).as_posix())
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None,'ZIP CRC failure'
        assert len(archive.infolist())==len(manifest)+1
        for entry in manifest:
            digest=hashlib.sha256()
            with archive.open(NAME+'/'+entry['path']) as source:
                while chunk:=source.read(1048576):
                    digest.update(chunk)
            assert digest.hexdigest()==entry['sha256'],entry['path']
    receipt=dict(folder=str(STAGE),zip=str(ARCHIVE),zip_bytes=ARCHIVE.stat().st_size,
                 zip_sha256=sha(ARCHIVE),files=len(manifest)+1,
                 uncompressed_bytes=sum(e['bytes'] for e in manifest)+package_manifest.stat().st_size,
                 copy_hashes_verified=True,zip_crc_verified=True,zip_entry_hashes_verified=True,
                 packaged_markdown_links_checked=links,
                 excludes=['.git','tmp/worktrees','node_modules','runtime','audit backups/watchers',
                           'machine.local.json','uncompressed raw when gzip exists'])
    (OUTPUT/'package-verification.json').write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(receipt,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
