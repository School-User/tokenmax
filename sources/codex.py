"""OpenAI Codex CLI. Input contains cached input, output contains reasoning. A turn has no ID of its own, so its counters are the ID."""
import glob, json, multiprocessing, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
K = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'total_tokens')


def one(f):
    ev = {}; model = None
    for l in (subprocess.Popen(['zstd', '-dcq', f], stdout=subprocess.PIPE, bufsize=1 << 20).stdout if f.endswith('.zst') else open(f, 'rb')):
        if b'"turn_context"' in l[:220]:
            try: model = json.loads(l)['payload'].get('model') or model
            except (ValueError, KeyError): pass
        elif b'"token_count"' in l[:220]:
            try: d = json.loads(l); i = d['payload'].get('info') or {}
            except (ValueError, KeyError): continue
            if not i.get('total_token_usage'): continue
            t, a = ([(i.get(n) or {}).get(k) or 0 for k in K] for n in ('total_token_usage', 'last_token_usage'))
            ev.setdefault((*t, *a), [d['timestamp'], model, t, a])
    return list(ev.values())


def rows(raw, machine, cfg, day):
    for t, model, total, last in raw:
        i, cached, wr, o, reas, _ = last
        yield 'codex:' + ','.join(map(str, total + last)), machine, 'Codex CLI', 'OpenAI', model, t, i - cached - wr, o, reas, cached, wr


if __name__ == '__main__':
    fs = sorted((f for d in ('sessions', 'archived_sessions') for x in ('jsonl', 'jsonl.zst') for f in glob.glob(os.path.expanduser(f'~/.codex/{d}/**/*.{x}'), recursive=True)), key=os.path.getsize, reverse=True)
    with ProcessPoolExecutor(6, mp_context=multiprocessing.get_context('fork')) as ex: json.dump([e for l in ex.map(one, fs) for e in l], sys.stdout)
