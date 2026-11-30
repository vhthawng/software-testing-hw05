"""Verify a completed Soak run against its saved SQLite snapshot and input hashes."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sqlite3


def verify(project, directory, snapshot):
    analysis = json.loads((directory / 'analysis.json').read_bytes())
    metadata = json.loads((directory / 'run-metadata.json').read_text(encoding='utf-8-sig'))
    actual_hashes = {name: hashlib.sha256((project / name).read_bytes()).hexdigest().upper()
                     for name in metadata['input_sha256']}
    if actual_hashes != metadata['input_sha256']:
        raise ValueError('Recorded test inputs changed')
    count = int(analysis['all_run']['workflow_started'])
    with (project / 'performance/data/soak.csv').open(encoding='utf-8', newline='') as stream:
        customers = list(csv.DictReader(stream))[:count]
    if len(customers) != count:
        raise ValueError('Not enough unique CSV rows')
    with sqlite3.connect(snapshot.resolve().as_uri() + '?mode=ro', uri=True) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Snapshot integrity failure')
        users = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        orders = db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
        products = dict(db.execute('SELECT id,price FROM products'))
        if orders != analysis['all_run']['purchase_completed'] or users != count + 2:
            raise ValueError('Persisted order/user counts do not match completed run')
        user_map={}
        for ident,email,address in db.execute('SELECT id,email,shipping_address FROM users'):
            user_map.setdefault(email,[]).append((ident,address))
        order_map={}
        for uid,total,address in db.execute('SELECT user_id,total_amount,shipping_address FROM orders'):
            order_map.setdefault(uid,[]).append((total,address))
        verified_orders = 0
        for customer in customers:
            matches = user_map.get(customer['email'],[])
            if len(matches) != 1:
                raise ValueError('Expected exactly one newly registered CSV customer')
            rows = order_map.get(matches[0][0],[])
            expected = (products[int(customer['product_id'])] * int(customer['quantity']), customer['shipping_address'])
            if rows != [expected]:
                raise ValueError('Persisted order total/address mismatch')
            verified_orders += 1
    result = dict(input_hashes_unchanged=True, sqlite_integrity='ok', users=users, orders=orders,
                  unique_csv_customers_verified=len(customers), persisted_orders_verified=verified_orders,
                  assigned_product_distribution=dict(Counter(c['product_id'] for c in customers)),
                  raw_native_cross_checks=analysis['raw_native_cross_checks'],
                  note='Product distribution is CSV assignment. Orders store totals/addresses, not line items; cart correctness is verified by HTTP assertions.')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = verify(args.project, args.directory, args.snapshot)
    args.output.write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())
    print(json.dumps(data, ensure_ascii=False, indent=2))
