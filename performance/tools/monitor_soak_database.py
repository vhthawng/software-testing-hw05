"""Bounded read-only SQLite counts during a soak run; no database mutations."""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
import time

directory=Path(sys.argv[1]).resolve()
database=Path(__file__).resolve().parents[2]/'eshop-sut/backend/database.sqlite'
metadata=json.loads((directory/'run-metadata.json').read_text(encoding='utf-8-sig'))
started=datetime.fromisoformat(metadata['started_at_utc'].replace('Z','+00:00')).timestamp()
next_sample=0
with (directory/'database-monitoring.csv').open('x',encoding='utf-8',newline='') as output:
    writer=csv.DictWriter(output,fieldnames=['timestamp_utc','elapsed_seconds','users','orders','database_bytes'])
    writer.writeheader();output.flush()
    while time.time()-started<950 and not (directory/'guard-stop.signal').exists():
        elapsed=time.time()-started
        if elapsed>=next_sample:
            with sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True,timeout=1) as db:
                db.execute('BEGIN')
                users=db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
                orders=db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
                db.commit()
            writer.writerow(dict(timestamp_utc=datetime.now(timezone.utc).isoformat(),elapsed_seconds=elapsed,users=users,orders=orders,database_bytes=database.stat().st_size));output.flush()
            next_sample=(int(elapsed//60)+1)*60
        time.sleep(1)
