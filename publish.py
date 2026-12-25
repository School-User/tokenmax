"""The public totals (tokenmax --publish FILE). Built from an empty dict with fixed keys, so nothing else from the ledger can slip in:
no machines, no model names, no sessions, no times of single requests. A provider without its own card is called Other."""
import datetime as dt, json, os
import cards, tokenmax as T


def build(led, year, state):
    total, updated, failed, status = state; by = {}; d = dict.fromkeys(('input', 'output', 'reasoning', 'cache_write', 'cache_read'), 0)
    for p, m, *v in led.db.execute('select provider, model, sum(inp), sum(out), sum(reas), sum(write), sum(read) from usage where day between ? and ? group by 1, 2', T.span(year)):
        c = cards.who(p, m); c = by.setdefault(c[0] if c else 'Other', [0, 0]); c[0] += v[0] + v[1] + v[3]; c[1] += v[4]
        for k, n in zip(d, v): d[k] += n
    new, cached = d['input'] + d['output'] + d['cache_write'], d['cache_read']
    if new + cached != total: raise SystemExit(f'Not published: the parts add up to {new + cached:,}, the total is {total:,}.')
    return dict(schema=1, year=year, status='final' if status.startswith('Final') else 'in_progress',
                synced_at=dt.datetime.fromisoformat(updated).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), complete=not failed,
                total=total, new=new, cached=cached, detail=d,
                cards=[dict(name=n, total=a + b, new=a, cached=b, tier=cards.tier(a + b)) for n, (a, b) in sorted(by.items(), key=lambda x: -sum(x[1]))])


def write(path, led, year, state):
    o = build(led, year, state)
    if os.path.exists(path):
        with open(path) as f: old = json.load(f)
        if old['year'] == year and old['total'] > o['total']: raise SystemExit(f"Not published: {o['total']:,} is less than the {old['total']:,} already public.")
    with open(path + '.new', 'w') as f: json.dump(o, f, indent=1)
    os.replace(path + '.new', path); return 0
