#!/usr/bin/env python3
"""Summarize HTTP k6 NDJSON without conflating requests, checks and iterations."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be an ISO 8601 string')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.utcoffset() is None:
        raise ValueError('timestamp must include a timezone')
    return parsed.astimezone(timezone.utc)


def quantile(ordered, fraction):
    # Report this method explicitly instead of averaging precomputed percentiles.
    position = (len(ordered) - 1) * fraction
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def distribution(values):
    ordered = sorted(values)
    return {
        'n': len(ordered),
        'min_ms': ordered[0],
        'avg_ms': math.fsum(ordered) / len(ordered),
        'p50_ms': quantile(ordered, 0.50),
        'p95_ms': quantile(ordered, 0.95),
        'p99_ms': quantile(ordered, 0.99),
        'max_ms': ordered[-1],
    }


def rate_summary(values):
    if not values:
        return None
    nonzero = sum(value != 0 for value in values)
    return {'n': len(values), 'nonzero': nonzero, 'rate': nonzero / len(values)}


def analyze(path, tags=None, start=None, end=None, counters=(), rates=(), trends_ms=()):
    filters = tags or {}
    selected = list(counters) + list(rates) + list(trends_ms)
    builtins = {'http_req_duration', 'http_reqs', 'http_req_failed', 'checks',
                'iterations', 'dropped_iterations'}
    if len(selected) != len(set(selected)) or any(not name or name in builtins for name in selected):
        raise ValueError('custom metric names must be non-empty, unique and distinct from built-ins')
    if (start is None) != (end is None):
        raise ValueError('start and end must be supplied together')
    if start is not None and end <= start:
        raise ValueError('end must be later than start')
    durations = []
    groups = defaultdict(list)
    statuses = Counter()
    points = defaultdict(list)
    digest = hashlib.sha256()
    matched = 0
    with Path(path).open('rb') as stream:
        for line_number, raw in enumerate(stream, 1):
            digest.update(raw)
            if not raw.strip():
                continue
            try:
                item = json.loads(raw)
                if not isinstance(item, dict) or item.get('type') not in ('Metric', 'Point'):
                    raise ValueError('expected a k6 Metric or Point record')
                if item['type'] == 'Metric':
                    continue
                data = item['data']
                metric = item['metric']
                if not isinstance(data, dict) or not isinstance(metric, str):
                    raise ValueError('invalid Point schema')
                when = timestamp(data['time'])
                value = data['value']
                point_tags = data.get('tags')
                if point_tags is None:
                    point_tags = {}
                if not isinstance(point_tags, dict):
                    raise ValueError('tags must be an object or null')
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError('Point value must be a finite number')
                if any(point_tags.get(key) != expected for key, expected in filters.items()):
                    continue
                if start is not None and not (start <= when < end):
                    continue
                matched += 1
                if metric == 'http_req_duration':
                    if value < 0:
                        raise ValueError('HTTP duration must be non-negative')
                    durations.append(value)
                    key = (
                        point_tags.get('scenario', '(untagged)'),
                        point_tags.get('phase', '(untagged)'),
                        point_tags.get('operation', '(untagged)'),
                        point_tags.get('name', '(unnamed)'),
                        point_tags.get('method', '(untagged)'),
                    )
                    if not all(isinstance(part, str) for part in key):
                        raise ValueError('group tags must be strings')
                    groups[key].append(value)
                    statuses[str(point_tags.get('status', '(untagged)'))] += 1
                elif metric in ('http_reqs', 'http_req_failed', 'checks', 'iterations', 'dropped_iterations'):
                    if metric in ('http_req_failed', 'checks'):
                        if value not in (0, 1):
                            raise ValueError('built-in Rate sample must be 0 or 1')
                    elif value < 0:
                        raise ValueError('counter increments must be non-negative')
                    points[metric].append(value)
                elif metric in selected:
                    if (metric in counters or metric in trends_ms) and value < 0:
                        raise ValueError('custom counter/duration samples must be non-negative')
                    points[metric].append(value)
            except (ValueError, TypeError, KeyError, OverflowError) as error:
                raise ValueError(f'line {line_number}: {error}') from error
    if not durations:
        raise ValueError('no matching HTTP duration samples; this tool requires HTTP k6 NDJSON')
    seconds = (end - start).total_seconds() if start is not None else None
    warnings = [
        'This output does not evaluate thresholds or establish run completeness.',
        'Latency includes all matching responses, including errors; timestamps are metric emission times.',
    ]
    if seconds is None:
        warnings.append('Rates per second omitted: supply the actual measurement start and end.')
    if len(durations) < 100:
        warnings.append('Fewer than 100 latency samples: tail percentiles may be unstable.')
    if not points.get('http_req_failed'):
        warnings.append('HTTP failure samples missing; error rate is unknown, not zero.')
    group_summaries = []
    for (scenario, phase, operation, name, method), values in sorted(groups.items()):
        group_summaries.append({
            'scenario': scenario, 'phase': phase, 'operation': operation,
            'name': name, 'method': method,
            'latency': distribution(values),
            'tail_sample_warning': len(values) < 100,
        })

    def total(metric):
        return math.fsum(points[metric]) if points.get(metric) else None

    request_total = total('http_reqs')
    iteration_total = total('iterations')
    custom = {}
    for name in counters:
        count = total(name)
        custom[name] = {
            'type': 'counter', 'count': count,
            'per_second': count / seconds if count is not None and seconds else None,
        }
    for name in rates:
        custom[name] = {'type': 'rate', 'samples': rate_summary(points[name])}
    for name in trends_ms:
        custom[name] = {
            'type': 'trend_ms',
            'distribution': distribution(points[name]) if points.get(name) else None,
            'tail_sample_warning': len(points[name]) < 100,
        }
    return {
        'source': str(Path(path)), 'source_sha256': digest.hexdigest(),
        'selection': {
            'tags': filters, 'start_inclusive': start.isoformat() if start else None,
            'end_exclusive': end.isoformat() if end else None, 'window_seconds': seconds,
        },
        'percentile_method': 'linear interpolation at (n-1)*p',
        'matched_points': matched, 'latency_all_responses': distribution(durations),
        'latency_groups': group_summaries, 'status_from_duration_samples': dict(sorted(statuses.items())),
        'http_requests': request_total,
        'http_rps': request_total / seconds if request_total is not None and seconds else None,
        'http_failure': rate_summary(points['http_req_failed']),
        'check_success': rate_summary(points['checks']),
        'completed_iterations': iteration_total,
        'completed_iterations_per_second': iteration_total / seconds if iteration_total is not None and seconds else None,
        'dropped_iterations': total('dropped_iterations'), 'custom_metrics': custom,
        'warnings': warnings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='Uncompressed raw k6 --out json file')
    parser.add_argument('--tag', action='append', default=[], metavar='KEY=VALUE')
    parser.add_argument('--start', help='Inclusive timestamp with timezone')
    parser.add_argument('--end', help='Exclusive timestamp with timezone')
    parser.add_argument('--counter', action='append', default=[], metavar='NAME',
                        help='Custom counter to total and rate over the explicit window')
    parser.add_argument('--rate', action='append', default=[], metavar='NAME',
                        help='Custom Rate metric to summarize by non-zero samples')
    parser.add_argument('--trend-ms', action='append', default=[], metavar='NAME',
                        help='Custom Trend whose samples are known to be milliseconds')
    args = parser.parse_args()
    try:
        filters = {}
        for pair in args.tag:
            key, separator, value = pair.partition('=')
            if not key or not separator or key in filters:
                raise ValueError('each --tag must have a unique non-empty KEY and a VALUE')
            filters[key] = value
        start = timestamp(args.start) if args.start else None
        end = timestamp(args.end) if args.end else None
        result = analyze(args.input, filters, start, end, args.counter, args.rate, args.trend_ms)
    except (OSError, ValueError) as error:
        print(f'error: {error}', file=sys.stderr)
        return 2
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False, allow_nan=False)
    sys.stdout.write('\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
