"""Build a <20,000,000-byte Moodle ZIP with three intact lossless XZ raw logs."""
import hashlib
import importlib.util
import json
import lzma
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import unquote
import zipfile

ROOT=Path(__file__).resolve().parents[2]
NAME='23120355_HW05_AI_Performance_100'
FULL=ROOT/'submission'/NAME
OUT=ROOT/'submission/compact'
STAGE=OUT/NAME
ZIP=OUT/(NAME+'.zip')
CORE=['load-20261130-0008','stress-20261130-phase6','spike-20261130-phase7']
KEEP_RUNS=set(CORE+['soak-20261130-phase8-20','smoke-20261129-2323','calibration-20261129-2340'])


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def keep(path):
    parts=path.relative_to(FULL).parts
    if parts[0]=='results' and parts[1] not in KEEP_RUNS:
        return False
    if parts[0] in ['resources','templates']:
        return False
    if 'raw.ndjson' in path.name or path.name=='package-manifest.json' or path.name=='dashboard-events.ndjson.gz':
        return False
    return not path.name.endswith(('.sqlite','.sqlite-wal','.sqlite-shm'))


def main():
    if STAGE.exists() or ZIP.exists():
        raise FileExistsError('Compact delivery exists; refusing overwrite.')
    revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    published=set(subprocess.check_output(['git','-C',str(ROOT),'ls-files','-z']).decode().split('\0'))
    STAGE.mkdir(parents=True)
    for path in FULL.rglob('*'):
        if path.is_file() and keep(path):
            target=STAGE/path.relative_to(FULL)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(path,target)
    raw_receipts=[]
    for run in CORE:
        source=ROOT/'submission/compact-cache'/run/'raw.ndjson.xz'
        source.parent.mkdir(parents=True,exist_ok=True)
        if not source.exists():
            with (ROOT/'results'/run/'raw.ndjson').open('rb') as raw,lzma.open(source,'wb',preset=6) as output:
                shutil.copyfileobj(raw,output)
        checksum=hashlib.sha256()
        with lzma.open(source,'rb') as stream:
            while chunk:=stream.read(1048576):checksum.update(chunk)
        expected=json.loads((ROOT/'results'/run/'analysis.json').read_bytes())['raw_uncompressed_sha256']
        assert checksum.hexdigest()==expected,run
        target=STAGE/'results'/run/'raw.ndjson.xz'
        shutil.copy2(source,target)
        raw_receipts.append(dict(run_id=run,archive=target.relative_to(STAGE).as_posix(),
                                 original_raw_sha256=json.loads((target.parent/'analysis.json').read_bytes())['raw_uncompressed_sha256'],
                                 archive_sha256=sha(target)))
    changes=[]

    def new_target(path,target):
        if not target or target.startswith(('#','//')) or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:',target):
            return target
        plain=unquote(target.split('#')[0]).strip('<>')
        local=re.sub(r':\d+$','',plain)
        resolved=(path.parent/local).resolve()
        if resolved.exists():
            return target
        if resolved.name in ['raw.ndjson','raw.ndjson.gz'] and resolved.parent.name in CORE:
            replacement=target.replace('raw.ndjson.gz','raw.ndjson.xz').replace('raw.ndjson','raw.ndjson.xz')
            if replacement.endswith('.xz.xz'):
                replacement=replacement[:-3]
            return replacement
        relative=resolved.relative_to(STAGE).as_posix()
        if relative not in published:
            original=FULL/relative
            if not original.exists():
                raise FileNotFoundError((path,target))
            if original.is_file():
                resolved.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(original,resolved)
            return target
        changes.append(dict(document=path.relative_to(STAGE).as_posix(),target=relative))
        return f'https://github.com/vhthawng/software-testing-hw05/blob/{revision}/{relative}'

    # Rebase only presentation links; frozen audit Markdown/JSONL stay byte-identical.
    for path in list(STAGE.rglob('*.md')):
        if path.name=='ai-audit.md':
            continue
        lines=[];fence=None
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            marker=re.match(r'^\s*(`{3,})',line)
            if marker:
                if fence is None:fence=marker[1]
                elif len(marker[1])>=len(fence):fence=None
            elif fence is None:
                line=re.sub(r'(!?\[[^]]*\]\()([^)]+)(\))',lambda m:m[1]+new_target(path,m[2])+m[3],line)
                line=line.replace('NDJSON gzip','NDJSON XZ (lossless)')
            lines.append(line)
        path.write_bytes(('\n'.join(lines)+'\n').encode())
    for path in STAGE.rglob('*.html'):
        text=path.read_text(encoding='utf-8-sig')
        text=re.sub(r'(href=[\"\'])([^\"\']+)([\"\'])',lambda m:m[1]+new_target(path,m[2])+m[3],text)
        path.write_bytes(text.encode())
    unpack='''"""Materialize the three exact original k6 NDJSON logs. Python standard library only."""
from pathlib import Path
import hashlib, json, lzma, shutil
root=Path(__file__).resolve().parent
for p in (root/'results').glob('*/raw.ndjson.xz'):
    raw=p.with_suffix('')
    expected=json.loads((p.parent/'analysis.json').read_bytes())['raw_uncompressed_sha256']
    if not raw.exists():
        with lzma.open(p,'rb') as source,raw.open('xb') as target:shutil.copyfileobj(source,target)
    with raw.open('rb') as source:actual=hashlib.file_digest(source,'sha256').hexdigest()
    assert actual==expected,p
    print('Verified full raw:',raw)
'''
    (STAGE/'unpack_raw.py').write_bytes(unpack.encode())
    guide='''# Bản nộp Moodle dưới 20 MB

Đây là bản gọn từ hồ sơ đầy đủ. Giữ README, báo cáo Markdown/PDF, AI Critique, AI Audit/attachments, skill, code/CSV, ba HTML views và **toàn bộ raw Load/Stress/Spike A**. Mỗi raw được nén lossless thành `raw.ndjson.xz`; không cắt mẫu, đổi giá trị, rút gọn hoặc biến raw thành summary.

Giải nén ZIP, sau đó dùng Python 3.11+ chạy `python unpack_raw.py` tại thư mục này để tạo ba `raw.ndjson` gốc và tự đối chiếu SHA256 với analysis.json. Tổng raw giải nén khoảng 738 MB. Có thể dùng công cụ hỗ trợ XZ để giải nén thủ công. `unpack_raw.py` chỉ đọc XZ và tạo raw trong chính thư mục results, không khởi động backend.

Raw retest B, raw demo, raw Soak/Calibration/Smoke và snapshot không bắt buộc cho ba logs chính được giữ trong repo công khai và ZIP đầy đủ. Bản gọn vẫn giữ báo cáo/phân tích Soak để trình bày endurance. Các liên kết trình bày tới file đã lược được trỏ sang commit GitHub có bằng chứng gốc; không gọi đó là file đính kèm offline. Tải repo đầy đủ nếu cần chạy verifier toàn hồ sơ hoặc tái lập mọi thử nghiệm bổ sung.

Manifests lịch sử mô tả bộ evidence đầy đủ và không được viết lại để giả bộ không thiếu file; `COMPACT-MANIFEST.json` mới mô tả chính xác nội dung gói này. Frozen audit Markdown/JSONL giữ nguyên bytes. Video, repo và self-assessment nằm trong README.md.
'''
    (STAGE/'README_MOODLE.md').write_bytes(guide.encode())
    readme=STAGE/'README.md'
    readme.write_bytes(('> **BẢN MOODLE GỌN:** xem [README_MOODLE.md](README_MOODLE.md). Ba raw chính nén XZ lossless, giải nén bằng `unpack_raw.py`. Bằng chứng bổ sung dẫn link GitHub.\n\n'+readme.read_text(encoding='utf-8')).encode())
    spec=importlib.util.spec_from_file_location('submission_pdf',ROOT/'performance/tools/build_submission_pdfs.py')
    renderer=importlib.util.module_from_spec(spec);spec.loader.exec_module(renderer);renderer.ROOT=STAGE
    renderer.build('report.md');renderer.build('docs/phase10-continuous-performance-proposal.md')
    assert sha(STAGE/'ai-audit.md')==sha(FULL/'ai-audit.md')
    assert sha(STAGE/'ai-audit/conversation.jsonl')==sha(FULL/'ai-audit/conversation.jsonl')
    files=[dict(path=p.relative_to(STAGE).as_posix(),sha256=sha(p),bytes=p.stat().st_size)
           for p in sorted(STAGE.rglob('*')) if p.is_file()]
    (STAGE/'COMPACT-MANIFEST.json').write_bytes((json.dumps(dict(files=files,raw_logs=raw_receipts,
        external_evidence_commit=revision,relinked_optional_evidence=changes),ensure_ascii=False,indent=2)+'\n').encode())
    with zipfile.ZipFile(ZIP,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(STAGE.rglob('*')):
            if p.is_file():z.write(p,arcname=NAME+'/'+p.relative_to(STAGE).as_posix())
    with zipfile.ZipFile(ZIP) as z:
        assert z.testzip() is None
        for item in files:
            assert hashlib.sha256(z.read(NAME+'/'+item['path'])).hexdigest()==item['sha256'],item['path']
    receipt=dict(zip=str(ZIP),bytes=ZIP.stat().st_size,under_20MB=ZIP.stat().st_size<20_000_000,
                 raw_core_lossless=True,raw_archives=raw_receipts,files=len(files)+1,
                 full_zip_preserved=True,zip_crc_verified=True)
    (OUT/'compact-verification.json').write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(receipt,ensure_ascii=False,indent=2))
    if not receipt['under_20MB']:
        raise ValueError('Candidate exceeds strict 20,000,000-byte limit; do not submit it.')


if __name__=='__main__':main()
