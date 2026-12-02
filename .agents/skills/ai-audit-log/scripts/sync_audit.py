#!/usr/bin/env python3
"""Append recorded Codex chat to an existing audit; preserve human review cells."""
import argparse
import base64
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def sha(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path, data):
    tmp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def read_rows(source):
    raw = source.read_bytes()
    rows = []
    lines = raw.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if index == len(lines)-1 and not line.endswith(b'\n'):
                break  # A writer has not finished its final record yet.
            raise
    return rows


def extract(rows, root):
    messages, images = [], {}
    artifact, current_turn = 0, None
    for ordinal, row in enumerate(rows, 1):
        p = row.get('payload', {})
        if row.get('type') != 'response_item' or p.get('type') != 'message':
            continue
        role = p.get('role')
        if role not in ('user', 'assistant'):
            continue
        blocks = p.get('content', [])
        first = next((b.get('text', '') for b in blocks if b.get('type') in ('input_text', 'output_text')), '')
        if role == 'user' and (first.startswith('<environment_context>') or first.startswith('# AGENTS.md instructions')):
            continue
        context = role == 'user' and first.startswith('<skill>')
        if role == 'user' and not context:
            artifact += 1
        if not artifact:
            raise ValueError('Message without a user request')
        msg = dict(message_id=f'M{len(messages)+1:03d}', source_ordinal=ordinal,
                   source_message_id=p.get('id'), timestamp_utc=row['timestamp'],
                   timestamp_local=datetime.fromisoformat(row['timestamp'].replace('Z', '+00:00')).astimezone(timezone(timedelta(hours=7))).isoformat(),
                   role=role, phase=p.get('phase'), kind='attached_skill_context' if context else 'chat',
                   content=[], artifact_id=f'A{artifact:02d}')
        for b in blocks:
            kind = b.get('type')
            if kind in ('input_text', 'output_text'):
                msg['content'].append(dict(type=kind, text=b['text'], sha256_utf8=sha(b['text'].encode('utf-8'))))
            elif kind == 'input_image':
                match = re.fullmatch(r'data:image/(png|jpeg|webp|gif);base64,(.*)', b['image_url'], re.S)
                if not match:
                    raise ValueError('Unsupported image; preserve the original manually')
                data = base64.b64decode(match[2], validate=True)
                number = len(images)+1
                suffix = 'jpg' if match[1] == 'jpeg' else match[1]
                rel = f'ai-audit/attachments/workflow-image-{number:02d}.{suffix}'
                images[rel] = data
                msg['content'].append(dict(type=kind, path=rel, sha256=sha(data), detail=b.get('detail')))
            else:
                raise ValueError(f'Unsupported chat block: {kind}')
        messages.append(msg)
    return messages, images


def render_message(m):
    mid = m['message_id']
    label = 'Người dùng' if m['role'] == 'user' else 'Codex'
    if m['kind'] == 'attached_skill_context':
        label += ' — ngữ cảnh skill đính kèm'
    elif m['role'] == 'assistant':
        label += ' — ' + ('phản hồi cuối' if m['phase'] == 'final_answer' else 'cập nhật tiến độ')
    out = f'<a id="{mid.lower()}"></a>\n\n### {mid} — {m["artifact_id"]} — {label}\n\n'
    out += f'Thời gian: `{m["timestamp_local"]}` · timestamp gốc: `{m["timestamp_utc"]}`.\n\n'
    for i, block in enumerate(m['content'], 1):
        if 'text' in block:
            text = block['text']
            fence = '`' * max(4, max(map(len, re.findall(r'`+', text)), default=0)+1)
            out += f'<!-- BEGIN VERBATIM {mid} BLOCK {i} -->\n{fence}text\n' + text + f'\n{fence}\n<!-- END VERBATIM {mid} BLOCK {i} -->\n\n'
        else:
            out += f'![Ảnh đính kèm nguyên gốc — {mid}]({block["path"]})\n\nSHA256 ảnh: `{block["sha256"]}`.\n\n'
    return out


def sync(root, source):
    out = root / 'ai-audit'
    report = root / 'ai-audit.md'
    transcript = out / 'conversation.jsonl'
    manifest_path = out / 'manifest.json'
    # Lock released by the OS even if the process is interrupted.
    with (out / '.sync.lock').open('a+b') as lock:
        lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = read_rows(source)
        manifest = json.loads(manifest_path.read_bytes())
        session = next((r['payload'] for r in rows if r.get('type') == 'session_meta'), {})
        if session.get('id') != manifest['thread_id']:
            raise ValueError('Source thread does not match audit manifest')
        old_raw = transcript.read_bytes()
        old = [json.loads(line) for line in old_raw.splitlines() if line.strip()]
        messages, images = extract(rows, root)
        if messages[:len(old)] != old:
            raise ValueError('Saved transcript is not an exact prefix of source; refusing overwrite')
        if len(old) == len(messages):
            return dict(changed=False, messages=len(messages))
        original = report.read_bytes()
        text = original.decode('utf-8')
        for m in old:
            mid = m['message_id']
            for i, b in enumerate(m['content'], 1):
                if 'text' in b:
                    fence = '`' * max(4, max(map(len, re.findall(r'`+', b['text'])), default=0)+1)
                    exact = f'<!-- BEGIN VERBATIM {mid} BLOCK {i} -->\n{fence}text\n' + b['text'] + f'\n{fence}\n<!-- END VERBATIM {mid} BLOCK {i} -->'
                    if exact not in text:
                        raise ValueError(f'Original verbatim block changed: {mid}/{i}; reconcile manually')
        head, appendix = text.split('## Phụ lục A — Lịch sử chat nguyên văn', 1)
        table_start = head.index('| Artifact | (1) Prompt + Công cụ |')
        table_end = head.index('\n## 4.', table_start)
        table = head[table_start:table_end]
        existing = {line.split('|')[1].strip(): line for line in table.splitlines() if re.match(r'^\| A\d+ \|', line)}
        groups = {}
        for m in messages:
            groups.setdefault(m['artifact_id'], []).append(m)
        new_table = table
        for aid, group in groups.items():
            responses = [m for m in group if m['role'] == 'assistant']
            outputs = '<br>'.join(f'[{m["message_id"]} — {"phản hồi cuối" if m["phase"] == "final_answer" else "tiến độ"}](#{m["message_id"].lower()})' for m in responses) or 'Chưa có phản hồi được ghi nhận.'
            if aid in existing:
                cells = existing[aid].split('|')
                if len(cells) != 8:
                    raise ValueError('Audit table structure changed; preserve edits and reconcile manually')
                cells[3] = ' ' + outputs + ' '
                new_table = new_table.replace(existing[aid], '|'.join(cells), 1)
            else:
                p = group[0]
                prompt = f'Codex<br>{p["timestamp_local"]}<br>[Prompt nguyên văn {p["message_id"]}](#{p["message_id"].lower()})'
                for c in group:
                    if c['kind'] == 'attached_skill_context':
                        prompt += f'<br>[Ngữ cảnh đính kèm {c["message_id"]}](#{c["message_id"].lower()})'
                new_table = new_table.rstrip() + f'\n| {aid} | {prompt} | {outputs} | Chờ SV đánh giá | Chờ SV dẫn chiếu và giải thích | Chờ SV điền; chưa xác nhận chỉnh sửa |\n\n'
        head = head[:table_start] + new_table + head[table_end:]
        head = re.sub(r'(- Mốc chốt dữ liệu: \*\*)[^*]+(\*\*)', lambda m: m[1]+messages[-1]['timestamp_local']+m[2], head, count=1)
        head = re.sub(r'(\| Tổng lượt yêu cầu/artifact được ghi nhận \| )\d+', lambda m:m[1]+str(len(groups)), head, count=1)
        pending = sum(1 for line in new_table.splitlines() if re.match(r'^\| A\d+ \|', line) and line.split('|')[4].strip() not in ('VALID','INVALID','INCOMPLETE'))
        head = re.sub(r'(\| Đang chờ SV đánh giá / hoàn tất lượt tương tác \| )\d+', lambda m:m[1]+str(pending), head, count=1)
        # Keep original transcript bytes; only the machine-generated count paragraph changes.
        counts = Counter(m['role'] for m in messages)
        contexts = sum(m['kind'] == 'attached_skill_context' for m in messages)
        count_text = f'Tổng: **{len(messages)} tin nhắn**, gồm **{counts["user"]-contexts} prompt**, **{counts["assistant"]} phản hồi/cập nhật AI**, **{contexts} ngữ cảnh skill đính kèm**.'
        appendix = re.sub(r'Tổng: \*\*\d+ tin nhắn\*\*[^\n]*', lambda _:count_text, appendix, count=1)
        updated = head + '## Phụ lục A — Lịch sử chat nguyên văn' + appendix
        updated += ''.join(render_message(m) for m in messages[len(old):])
        payload = updated.encode('utf-8')
        new_jsonl = b''.join((json.dumps(m, ensure_ascii=False)+'\n').encode('utf-8') for m in messages)
        backup = out / 'backups'
        backup.mkdir(exist_ok=True)
        backup_file = backup / (sha(original)+'.md')
        if not backup_file.exists():
            backup_file.write_bytes(original)
        for rel, data in images.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists() and p.read_bytes() != data:
                raise ValueError('Attachment changed; refusing overwrite')
            if not p.exists():
                atomic(p, data)
        if report.read_bytes() != original or transcript.read_bytes() != old_raw:
            raise ValueError('Audit edited concurrently; retry after edits finish')
        atomic(report, payload)
        atomic(transcript, new_jsonl)
        manifest.update(report_sha256=sha(payload), transcript_sha256=sha(new_jsonl),
                        conversation_last_message_utc=messages[-1]['timestamp_utc'],
                        artifact_count=len(groups), message_count=len(messages),
                        text_blocks_verified=sum('text' in b for m in messages for b in m['content']),
                        image_count=len(images), role_counts=dict(counts),
                        phase_counts=dict(Counter(m['phase'] for m in messages if m['role']=='assistant')))
        manifest.pop('source_snapshot_sha256', None)
        manifest['snapshot_last_source_record_utc'] = rows[-1].get('timestamp')
        atomic(manifest_path, (json.dumps(manifest, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
        return dict(changed=True, messages=len(messages), added=len(messages)-len(old))


def latest_turn(rows):
    return next((r['payload'].get('turn_id') for r in reversed(rows) if r.get('type')=='event_msg' and r.get('payload',{}).get('type')=='task_started'), None)


def watch(root, source, turn, timeout):
    deadline = time.monotonic()+timeout
    status = root / 'ai-audit/watch-status.json'
    state = dict(pid=os.getpid(), turn_id=turn, state='running')
    atomic(status, json.dumps(state).encode())
    while time.monotonic() < deadline:
        sync(root, source)
        rows = read_rows(source)
        ended = any(r.get('type')=='event_msg' and r.get('payload',{}).get('turn_id')==turn and r['payload'].get('type') in ('task_complete','turn_aborted') for r in rows)
        if ended or latest_turn(rows) != turn:
            sync(root, source)
            state['state'] = 'completed' if ended else 'superseded'
            atomic(status, json.dumps(state).encode())
            return
        time.sleep(.75)
    state['state'] = 'timeout'
    atomic(status, json.dumps(state).encode())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', type=Path, default=Path.cwd())
    p.add_argument('--source', type=Path)
    p.add_argument('--start-watch', action='store_true')
    p.add_argument('--watch-turn')
    p.add_argument('--timeout', type=float, default=1800)
    args = p.parse_args()
    root = args.project.resolve()
    try:
        if args.timeout <= 0 or args.timeout > 7200:
            raise ValueError('timeout must be between 0 and 7200 seconds')
        manifest = json.loads((root/'ai-audit/manifest.json').read_bytes())
        source = args.source
        if source is None:
            home = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
            candidates = list((home/'sessions').rglob('*'+manifest['thread_id']+'*.jsonl'))
            if len(candidates) != 1:
                raise ValueError('Cannot locate unique source log; pass --source explicitly')
            source = candidates[0]
        source = source.resolve()
        if args.watch_turn:
            watch(root, source, args.watch_turn, args.timeout)
        else:
            result = sync(root, source)
            if args.start_watch:
                turn = latest_turn(read_rows(source))
                if not turn:
                    raise ValueError('No active turn in source log')
                status = root/'ai-audit/watch-status.json'
                previous = json.loads(status.read_bytes()) if status.exists() else {}
                active = False
                if previous.get('turn_id')==turn and previous.get('state')=='running':
                    try:
                        os.kill(previous['pid'], 0)
                        active = True
                    except OSError:
                        pass
                if not active:
                    command = [sys.executable, '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--project', str(root), '--source', str(source), '--watch-turn', turn, '--timeout', str(args.timeout)]
                    with (root/'ai-audit/watcher.log').open('ab') as log:
                        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0,
                            start_new_session=os.name!='nt')
                    result['watcher_pid'] = child.pid
                else:
                    result['watcher_pid'] = previous['pid']
            print(json.dumps(result))
    except (OSError, ValueError, KeyError) as error:
        if args.watch_turn:
            atomic(root/'ai-audit/watch-status.json', json.dumps(dict(pid=os.getpid(), turn_id=args.watch_turn, state='error', error=str(error))).encode())
        print(f'Audit sync failed: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
