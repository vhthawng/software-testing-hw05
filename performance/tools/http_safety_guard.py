"""Observe live raw output; request a stop after sustained severe HTTP failures."""
from collections import deque
import json
from pathlib import Path
import sys
import time


def observe(window, now, failures, first):
    while window and window[0][0] < now - 30:
        failures -= window.popleft()[1]
    severe = now - first >= 30 and bool(window) and failures / len(window) > .5
    return failures, severe


if __name__ == '__main__':
    directory = Path(sys.argv[1])
    window = deque()
    failures = 0
    first = time.monotonic()
    severe_since = None
    stream = None
    pending = ''
    timeout = float(sys.argv[2]) if len(sys.argv)>2 else 740
    while time.monotonic()-first < timeout and not (directory/'guard-stop.signal').exists():
        if stream is None and (directory/'raw.ndjson').exists():
            stream = (directory/'raw.ndjson').open(encoding='utf-8')
        now = time.monotonic()
        if stream:
            pending += stream.read()
            lines = pending.split('\n')
            pending = lines.pop()
            for line in lines:
                if 'http_req_failed' not in line:
                    continue
                point = json.loads(line)
                if point.get('type') == 'Point' and point['metric'] == 'http_req_failed':
                    failed = int(point['data']['value'] != 0)
                    window.append((now, failed))
                    failures += failed
        failures, severe = observe(window, now, failures, first)
        if severe:
            severe_since = severe_since if severe_since is not None else now
            if now-severe_since >= 30:
                (directory/'http-safety-stop.json').write_text(json.dumps(dict(reason='rolling_30s_HTTP_failure_rate_above_50pct_for_30s', samples=len(window), failures=failures)), encoding='utf-8')
                break
        else:
            severe_since = None
        time.sleep(1)
