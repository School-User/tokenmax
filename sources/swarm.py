"""Own worker swarms below the folder given as argument: PROJECT/pay*/ledger.jsonl (one line per paid request, times are local)
and events.jsonl of the workers. Paid work is in both, so events count only for work that no ledger has."""
import collections, glob, json, os, sys


def rows(raw, machine, cfg, day):
    paid = collections.defaultdict(set); seen = set()
    for project, lines in raw['ledgers']:
        same = collections.Counter()
        for t, job, inp, cached, out in lines:
            paid[project].add(job); k = f'{t}:{job}:{inp}:{cached}:{out}'; same[k] += 1  # no request ID: content and count, so a copied or renamed ledger adds nothing
            yield f'gate:{k}:{same[k]}', machine, 'OpenCode swarm (paid)', 'OpenRouter', 'deepseek/deepseek-v4.1-flash-1017', t, inp - cached, out, 0, cached, 0
    for i, project, job, model, t, inp, out, reas, rd, wr, cost in raw['events']:
        if cost or job in paid[project] or i in seen: continue
        seen.add(i); yield 'step:' + i, machine, 'OpenCode swarm (free)', 'OpenCode Zen', model or 'free model, name not recorded', t / 1000, inp, out + reas, reas, rd, wr


if __name__ == '__main__':
    B = sys.argv[1]; L = []; E = []; names = {}
    for f in sorted(glob.glob(B + '/*/pay*/ledger.jsonl')):
        x = [json.loads(l) for l in open(f) if l.startswith('{')]
        L.append([f[len(B) + 1:].split('/')[0], [[r['t'], r['job'], r['tin'] or 0, r['cached'] or 0, r['tout'] or 0] for r in x]])
    for f in glob.glob(B + '/*/*/tasks/*.json'):
        try: names[os.path.basename(f)[:-5]] = json.load(open(f)).get('model')
        except (ValueError, AttributeError): pass
    for f in glob.glob(B + '/*/*/log.txt'):
        for l in open(f, errors='ignore'):
            q = l.split()
            if len(q) > 3 and q[1] == 'start': names[q[2]] = q[3]
    for f in sorted({*glob.glob(B + '/*/jobs/*/events.jsonl'), *glob.glob(B + '/*/logs/**/events.jsonl', recursive=True), *glob.glob(B + '/*/*/*/events.jsonl')}):
        q = f[len(B) + 1:].split('/'); j = q[-2].split('.')[0]; j = j[4:] if j.startswith('old_') else j
        for l in open(f, errors='ignore'):
            if 'step_finish' not in l and 'step-finish' not in l: continue
            try: d = json.loads(l)
            except ValueError: continue
            p = d.get('part') or {}; t = p.get('tokens') or {}; c = t.get('cache') or {}
            if t and p.get('id'): E.append([p['id'], q[0], j, names.get(j), d.get('timestamp') or 0, *(t.get(k) or 0 for k in ('input', 'output', 'reasoning')), c.get('read') or 0, c.get('write') or 0, p.get('cost') or 0])
    json.dump(dict(ledgers=L, events=E), sys.stdout)
