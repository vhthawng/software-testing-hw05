"""Generate/validate synthetic CSV and back up the SQLite SUT without booting it."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ['row_id', 'name', 'email', 'password', 'shipping_address', 'product_id', 'quantity']

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def config():
    return json.loads((ROOT/'performance/config/environment.json').read_text(encoding='utf-8'))

def validate(directory):
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    emails = set()
    summary = {}
    for scenario, count in config()['dataset_counts'].items():
        path = directory / f'{scenario}.csv'
        distribution = Counter()
        with path.open(encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != FIELDS:
                raise ValueError(f'{scenario}: invalid CSV header')
            n = 0
            for n, row in enumerate(reader, 1):
                if list(row) != FIELDS or any(value is None or value == '' for value in row.values()):
                    raise ValueError(f'{scenario}/{n}: missing field or malformed CSV')
                if int(row['row_id']) != n or int(row['quantity']) != 1:
                    raise ValueError(f'{scenario}/{n}: wrong index/quantity')
                if not re.fullmatch(r'[a-z0-9.\-]+@example\.com', row['email']) or row['email'] in emails:
                    raise ValueError(f'{scenario}/{n}: invalid or duplicate email')
                emails.add(row['email'])
                password = row['password']
                if len(password)<8 or not all(re.search(pattern,password) for pattern in ['[a-z]', '[A-Z]', '[0-9]', r'[@$!%*?&]']):
                    raise ValueError(f'{scenario}/{n}: invalid password')
                product = int(row['product_id'])
                if product not in range(1,6):
                    raise ValueError(f'{scenario}/{n}: unknown product')
                distribution[product] += 1
        if n != count or set(distribution.values()) != {count//5}:
            raise ValueError(f'{scenario}: wrong count/product distribution')
        if sha(path) != manifest['datasets'][scenario]['sha256']:
            raise ValueError(f'{scenario}: checksum changed')
        summary[scenario] = {'rows': n, 'product_distribution': dict(distribution), 'sha256': sha(path)}
    return {'valid': True, 'unique_emails': len(emails), 'datasets': summary}

def generate(directory, prefix):
    if not re.fullmatch(r'[a-z0-9-]{1,32}', prefix):
        raise ValueError('run-prefix must contain 1-32 lowercase letters, digits or hyphens')
    directory.mkdir(parents=True, exist_ok=True)
    targets = [directory/f'{key}.csv' for key in config()['dataset_counts']]+[directory/'manifest.json']
    if any(path.exists() for path in targets):
        raise ValueError('Data files already exist; select another output directory to preserve prior runs')
    manifest = {'generated_at_utc': datetime.now(timezone.utc).isoformat(), 'run_prefix': prefix,
                'synthetic_test_data': True, 'allocation': 'one CSV row per iteration; no modulo recycling', 'datasets': {}}
    for scenario, count in config()['dataset_counts'].items():
        path = directory/f'{scenario}.csv'
        with path.open('w',encoding='utf-8',newline='') as stream:
            writer = csv.DictWriter(stream,fieldnames=FIELDS)
            writer.writeheader()
            for index in range(1,count+1):
                writer.writerow(dict(row_id=index, name=f'Perf {scenario} {index:06d}',
                    email=f'perf.{prefix}.{scenario}.{index:06d}@example.com', password='Perf2026!Pass',
                    shipping_address=f'{index} Duong Kiem Thu, TP Ho Chi Minh', product_id=(index-1)%5+1, quantity=1))
        manifest['datasets'][scenario] = {'file': path.name, 'rows': count, 'run_id': f'{prefix}-{scenario}', 'sha256': sha(path)}
    (directory/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return validate(directory)

def snapshot(destination):
    source = ROOT/'eshop-sut/backend/database.sqlite'
    if destination.exists():
        raise ValueError('Snapshot destination already exists')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source.resolve().as_uri()+'?mode=ro', uri=True, timeout=10) as src:
        with sqlite3.connect(destination) as dst:
            src.backup(dst)
            integrity = dst.execute('PRAGMA integrity_check').fetchone()[0]
            if integrity != 'ok':
                raise ValueError('SQLite snapshot integrity check failed')
            tables = {row[0] for row in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            counts = {table: dst.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in config()['expected_seed_counts'] if table in tables}
            products = [dict(zip(['id','name','price','category_id'], row)) for row in dst.execute('SELECT id,name,price,category_id FROM products ORDER BY id')] if 'products' in tables else []
    result = {'captured_at_utc': datetime.now(timezone.utc).isoformat(), 'snapshot': str(destination.resolve()),
              'source_size_bytes': source.stat().st_size, 'snapshot_size_bytes': destination.stat().st_size,
              'snapshot_sha256': sha(destination), 'integrity_check': integrity, 'counts': counts, 'products': products}
    destination.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    create=sub.add_parser('generate');create.add_argument('--output',type=Path,required=True);create.add_argument('--run-prefix',required=True)
    check=sub.add_parser('validate');check.add_argument('--data',type=Path,required=True)
    backup=sub.add_parser('snapshot');backup.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result = generate(args.output,args.run_prefix) if args.command=='generate' else validate(args.data) if args.command=='validate' else snapshot(args.output)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
