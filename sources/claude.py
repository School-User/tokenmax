"""Claude Code. Input, cache reads and cache writes are separate; output contains thinking. Advisor and subagent use is included."""
import glob, json, multiprocessing, os, sys
from concurrent.futures import ProcessPoolExecutor
K = ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')


def one(f):
    out = {}
    for l in open(f, 'rb'):
        if b'"usage"' not in l: continue
        try: d = json.loads(l)
        except ValueError: continue
        m = d.get('message') or {}; u = m.get('usage')
        if d.get('type') != 'assistant' or not isinstance(u, dict): continue
        k = m.get('id') or d.get('uuid'); r = [(k, m.get('model'), u)]
        # other models that helped with this response, for example the advisor
        r += [(f'{k}#{n}', i.get('model') or m.get('model'), i) for n, i in enumerate(u.get('iterations') or []) if isinstance(i, dict) and i.get('type') not in (None, 'message')]
        for k, model, u in r: merge(out, k, [model, d.get('timestamp') or '', [u.get(x) or 0 for x in K]])
    return out


def merge(out, k, r):  # one response is logged once per content block, all with the same ID: the highest value counts
    o = out.setdefault(k, r)
    if o is not r: o[1] = min(o[1], r[1]); o[2] = [max(a, b) for a, b in zip(o[2], r[2])]


def rows(raw, machine, cfg, day):
    for k, (model, t, (i, o, rd, wr)) in raw.items():
        if model != '<synthetic>': yield 'claude:' + k, machine, 'Claude Code', 'Anthropic', model, t, i, o, 0, rd, wr


if __name__ == '__main__':
    fs = sorted(glob.glob(os.path.expanduser('~/.claude/projects/**/*.jsonl'), recursive=True), key=os.path.getsize, reverse=True); A = {}
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context('fork')) as ex:
        for o in ex.map(one, fs):
            for k, r in o.items(): merge(A, k, r)
    json.dump(A, sys.stdout)
