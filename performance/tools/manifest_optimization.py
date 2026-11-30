"""Hash bundle deliverables without altering historical baseline artifacts."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'evidence/optimization/artifact-manifest.json'


def main():
    paths = set((ROOT / 'evidence/optimization').rglob('*'))
    for directory in (ROOT / 'results').glob('optimiz*'):
        paths.update(directory.rglob('*'))
    paths.update((ROOT / 'performance/tools').glob('*Optimiz*.ps1'))
    paths.update(ROOT / relative for relative in (
        'performance/tools/hold_test_awake.py',
        'performance/tools/report_optimization.py',
        'performance/tools/validate_bundle.py',
        'performance/tools/manifest_optimization.py',
        'performance/tests/catalog-cache.test.cjs',
        'docs/optimization-bundle-plan.md',
        'docs/optimization-bundle-report.md',
    ))
    files = []
    for path in sorted(paths):
        if not path.is_file() or path == OUTPUT:
            continue
        if path.name == 'raw.ndjson' and path.parent.name.startswith('optimized-'):
            continue
        with path.open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        files.append(dict(path=path.relative_to(ROOT).as_posix(), bytes=path.stat().st_size, sha256=digest))
    OUTPUT.write_text(json.dumps(dict(
        algorithm='SHA256',
        scope='Bundle deliverables; manifest excludes itself and local original raw where lossless gzip is included',
        files=files,
    ), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Manifest: {len(files)} files, {sum(row["bytes"] for row in files):,} bytes')


if __name__ == '__main__':
    main()
