"""OpenCode databases given as arguments, old and new table. Input excludes cache, output excludes reasoning."""
import json, os, sqlite3, sys
NAMES = {'openrouter': 'OpenRouter', 'opencode': 'OpenCode Zen', 'ollama': 'Local'}


def rows(raw, machine, cfg, day):
    for i, p, model, t, inp, out, reas, rd, wr in raw:
        m, provider = machine, 'Local' if 'llama-cpp' in (model or '') else NAMES.get(p, p); skip = False
        for host, s in cfg.get('local_servers', {}).items():
            if p in s['providers'] or (machine == host and p == 'ollama'):  # answered by one of our own servers: its log has the same request
                m, provider, skip = host, 'Local', day(t) >= s['logged_since']
        if not skip: yield 'opencode:' + i, m, 'OpenCode', provider, model, t, inp, out + reas, reas, rd, wr


if __name__ == '__main__':
    M = {}
    for p in sys.argv[1:]:
        c = sqlite3.connect(f'file:{os.path.expanduser(p)}?mode=ro', uri=True); tables = {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
        for t, w in (('message', "json_extract(data,'$.role')='assistant'"), ('session_message', "type='assistant'")):
            if t not in tables: continue
            for i, made, d in c.execute(f'select id,time_created,data from {t} where {w}'):
                d = json.loads(d); k = d.get('tokens') or {}; ca = k.get('cache') or {}; mo = d['model'] if isinstance(d.get('model'), dict) else {}
                M.setdefault(i, [i, d.get('providerID') or mo.get('providerID'), d.get('modelID') or mo.get('id'), ((d.get('time') or {}).get('created') or made) / 1000,
                                 *(k.get(x) or 0 for x in ('input', 'output', 'reasoning')), ca.get('read') or 0, ca.get('write') or 0])
    json.dump(list(M.values()), sys.stdout)
