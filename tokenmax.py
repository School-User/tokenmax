#!/usr/bin/env python3
"""tokenmax: how many AI tokens did I use this year?

  tokenmax             show the total (instant, reads only the local ledger)
  tokenmax --cards     the whole collection, one card per AI
  tokenmax --refresh   ask every machine again, then show the total
  tokenmax --details   total per machine, provider and month, and what is missing
  tokenmax --archive   after the year has ended: refresh, then save the final total for good

The ledger keeps one row per response, under the ID its own tool gave it. A copied session
has the same IDs, so it counts once. Rows are never deleted: if a log disappears or a
machine is off, its last count stays. Sources are only read.
"""
import argparse, datetime as dt, hashlib, importlib, json, os, shlex, shutil, sqlite3, subprocess, sys, tempfile, textwrap
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.environ.get('TOKENMAX_CONFIG') or os.path.expanduser('~/.config/tokenmax/config.json')
DATA = os.environ.get('TOKENMAX_DATA') or os.path.expanduser('~/.local/share/tokenmax')
LINE = '=' * 36
TOTAL = 'inp + out + read + write'  # reasoning is already part of out
sys.path.insert(0, HERE)


class Ledger:
    def __init__(self, path, zone):
        self.zone = zone
        self.db = sqlite3.connect(path, timeout=60)
        self.db.executescript('''
            create table if not exists usage(id text primary key, day text not null, machine text, tool text, provider text,
                model text, inp int, out int, reas int, read int, write int) without rowid;
            create table if not exists sources(name text primary key, machine text, ok_at text, error text) without rowid;''')

    def day(self, t):
        """Calendar day in the configured zone. t: epoch seconds or ISO text; text without a zone is already local."""
        d = dt.datetime.fromtimestamp(t, self.zone) if isinstance(t, (int, float)) else dt.datetime.fromisoformat(t.replace('Z', '+00:00'))
        return (d.astimezone(self.zone) if d.tzinfo else d).strftime('%Y-%m-%d')

    def add(self, rows):
        """rows: (id, machine, tool, provider, model, time, input, output, reasoning, cache read, cache write).
        A known ID can only grow (responses are logged while they are still being written); it never counts twice."""
        self.db.executemany('''insert into usage values(?,?,?,?,?,?,?,?,?,?,?) on conflict(id) do update set
            inp=max(inp,excluded.inp), out=max(out,excluded.out), reas=max(reas,excluded.reas),
            read=max(read,excluded.read), write=max(write,excluded.write)''',
            ((r[0], self.day(r[5]), *r[1:5], *r[6:]) for r in rows if r[6] + r[7] + r[9] + r[10] > 0))

    def total(self, year):
        return self.db.execute(f'select coalesce(sum({TOTAL}),0) from usage where day between ? and ?', span(year)).fetchone()[0]

    def split(self, year, by):
        return self.db.execute(f'select {by}, sum({TOTAL}) from usage where day between ? and ? group by 1 order by 2 desc', span(year)).fetchall()

    def failed(self):
        return self.db.execute('select name, ok_at, error from sources where error is not null order by name').fetchall()

    def updated(self):
        return self.db.execute('select max(ok_at) from sources').fetchone()[0]


def span(year):
    return f'{year}-01-01', f'{year}-12-31'


def refresh(led, cfg, now):
    """Run every collector at the same time. Each one succeeds or fails alone; a failure leaves its old rows as they are."""
    jobs = []
    for m in cfg['machines']:
        if m.get('push'):  # this machine sends its rows itself (--export there, --import here); only check that it still does
            name = m['name'] + ' / sent'; ok = led.db.execute('select ok_at from sources where name=?', (name,)).fetchone(); at = ok and ok[0] and dt.datetime.fromisoformat(ok[0]).astimezone(led.zone)
            why = 'offline' if not at or now - at > dt.timedelta(minutes=m['push']) else 'nothing sent since the year ended' if at.year <= cfg['year'] < now.year else None
            with led.db: led.db.execute('insert into sources values(?,?,null,?) on conflict(name) do update set error=excluded.error', (name, m['name'], why))
            print(f"  {'FAILED ' if why else 'ok     '} {name}{': ' + why if why else ''}"); continue
        for s, args in m['sources'].items():
            f = os.path.join(HERE, 'sources', s + '.py')
            far = [os.path.expanduser(a) for a in m.get('run', [])]
            cmd = [*far, 'nice -n 19 python3 - ' + shlex.join(args)] if far else ['nice', '-n', '19', sys.executable, f, *args]
            out = tempfile.TemporaryFile('w+'); err = tempfile.TemporaryFile('w+')
            with open(f) as code:
                jobs.append((m, s, subprocess.Popen(cmd, stdin=code if far else subprocess.DEVNULL, stdout=out, stderr=err), out, err))
    for m, s, p, out, err in jobs:
        machine = m.get('part_of', m['name']); name = f"{m['name']} / {s}"
        try:
            code = p.wait(cfg.get('timeout', 600)); out.seek(0); err.seek(0)
            if code: raise RuntimeError('offline' if code == 255 and m.get('run') else (err.read().strip().splitlines() or ['failed'])[-1][:120])
            raw = json.load(out); rows = list(importlib.import_module('sources.' + s).rows(raw, machine, cfg, led.day))
            # an empty answer where there used to be records means the logs are gone; records that just do not count are fine
            if not (any(raw.values()) if isinstance(raw, dict) else raw) and led.db.execute('select 1 from sources where name=? and ok_at is not null', (name,)).fetchone():
                raise RuntimeError('no records found')
            with led.db:
                led.add(rows)
                led.db.execute('insert into sources values(?,?,?,null) on conflict(name) do update set ok_at=excluded.ok_at, error=null', (name, machine, now.isoformat()))
            print(f'  ok      {name}')
        except Exception as e:
            if p.poll() is None: p.kill()
            why = 'took too long' if isinstance(e, subprocess.TimeoutExpired) else str(e)[:120]
            with led.db:
                led.db.execute('insert into sources values(?,?,null,?) on conflict(name) do update set error=excluded.error', (name, machine, why))
            print(f'  FAILED  {name}: {why}')


def receive(led, name, lines, now):
    """Rows from another machine's --export. All or nothing."""
    rows = [json.loads(l) for l in lines]
    if any(len(r) != 11 or not all(isinstance(v, int) and v >= 0 for v in r[6:]) for r in rows): sys.exit('These are not ledger rows.')
    with led.db:
        led.add(rows)
        led.db.execute('insert into sources values(?,?,?,null) on conflict(name) do update set ok_at=excluded.ok_at, error=null', (name + ' / sent', name, now.isoformat()))
    return len(rows)


def when(iso, zone, form='%b %-d, %Y, %-I:%M %p %Z'):
    return dt.datetime.fromisoformat(iso).astimezone(zone).strftime(form) if iso else 'never'


def state(led, cfg, now):
    y = cfg['year']; f = archive_file(y)
    if os.path.exists(f):
        with open(f) as o: a = json.load(o)
        return a['total'], a['updated'], a['failed'], 'Final, archived ' + when(a['archived'], led.zone, '%b %-d, %Y')
    return led.total(y), led.updated(), led.failed(), 'Year in progress' if now.year <= y else 'Year ended, not archived yet'


def books(led, cfg, now):
    """The ledger to read from (the frozen copy once a year is archived) and what state() says about it."""
    y = cfg['year']; s = state(led, cfg, now)
    return (Ledger(archive_file(y)[:-5] + '-ledger.db', led.zone) if s[3].startswith('Final') else led), y, s


def show(led, cfg, now, look='plain'):
    """look: plain (also for pipes and simple terminals), card (the gold card) or cards (gold card and one per AI)"""
    src, y, (total, updated, failed, status) = books(led, cfg, now); warn = missing(led, failed)
    if look == 'plain':
        return '\n'.join([LINE, f'{"":10}TOKENMAX {y}', LINE, '', f'January 1 - December 31, {y}', '', 'TOTAL TOKENS USED', f'{total:,}', '',
                          f'Last updated: {when(updated, led.zone)}', f'Status: {status}', *([''] + warn if warn else []), LINE])
    import cards
    c = cards.pick(src.db.execute(f'select provider, model, day, sum({TOTAL}) from usage where day between ? and ? group by 1, 2, 3', span(y)))
    gold = cards.main_card(y, total, when(updated, led.zone), status, c)
    if look == 'card' or not c: return '\n'.join(gold + warn)
    rest, wide = cards.album(c, total, y, shutil.get_terminal_size((155, 60)).columns); a, b = (max(0, n) * ' ' for n in ((wide - cards.MW) // 2, (cards.MW - wide) // 2))
    return '\n'.join([a + l for l in gold] + [''] + [b + l for l in rest] + warn)


def missing(led, failed):
    if not failed: return []
    out = ['The total may be incomplete.', 'Last verified count kept for:']; machines = {}
    for name, ok, why in failed:
        m, s = name.split(' / '); machines.setdefault((m, why), []).append((ok or '', s))
    for (m, why), l in machines.items():
        what = m if why == 'offline' else f"{m} ({', '.join(s for _, s in l)})"
        out += textwrap.wrap(f"{what}: {why}, last counted {when(min(l)[0], led.zone, '%b %-d, %-I:%M %p')}", 60, initial_indent='- ', subsequent_indent='  ')
    return out


def archive_file(year):
    return os.path.join(DATA, 'archive', f'{year}.json')


def archive(led, cfg, now, accept_incomplete=False):
    """Freeze a finished year: total, breakdown and a copy of the ledger, all read-only. Never overwrites."""
    y = cfg['year']; f = archive_file(y)
    if os.path.exists(f): sys.exit(f'{y} is already archived in {f}')
    if now.year <= y: sys.exit(f'{y} is not over yet. Run this on or after January 1, {y + 1}.')
    refresh(led, cfg, now)
    if led.failed() and not accept_incomplete:
        sys.exit('\n'.join([show(led, cfg, now), '', 'Not archived, because some records could not be read. Try again when everything is on,', 'or accept the gap with: tokenmax --archive --incomplete']))
    os.makedirs(os.path.dirname(f), exist_ok=True); copy = f[:-5] + '-ledger.db'
    if os.path.exists(copy): os.chmod(copy, 0o600); os.remove(copy)  # left over from an interrupted archive
    led.db.execute('vacuum into ?', (copy,))
    a = dict(year=y, total=led.total(y), updated=led.updated(), archived=now.isoformat(), failed=led.failed(), known_gaps=cfg.get('known_gaps', []),
             **{k: dict(led.split(y, v)) for k, v in SPLITS.items()}, ledger_sha256=hashlib.sha256(open(copy, 'rb').read()).hexdigest())
    with open(f + '.new', 'w') as o: json.dump(a, o, indent=1, ensure_ascii=False)
    os.chmod(copy, 0o444); os.chmod(f + '.new', 0o444); os.rename(f + '.new', f)
    print(f'Archived in {f}')


SPLITS = {'machine': 'machine', 'provider': 'provider', 'tool': 'tool', 'month': 'substr(day,1,7)'}


def details(led, cfg):
    y = cfg['year']; g = led.total(y) or 1; out = []
    for k, v in SPLITS.items():
        r = led.split(y, v); r = sorted(r) if k == 'month' else r
        out += ['', f'BY {k.upper()}'] + [f'{str(n)[:24]:24} {t:>17,} {100 * t / g:5.1f}%' for n, t in r]
    out += ['', 'NOT IN THE TOTAL (no records left or never recorded)']
    for x in cfg.get('known_gaps', []): out += textwrap.wrap(x, 60, initial_indent='- ', subsequent_indent='  ')
    return '\n'.join(out)


def main(argv=None, now=None):
    p = argparse.ArgumentParser(prog='tokenmax', description='How many AI tokens did I use this year?')
    p.add_argument('--cards', action='store_true', help='show the whole collection: one card per AI')
    p.add_argument('--plain', action='store_true', help='simple text instead of the gold card')
    p.add_argument('--refresh', action='store_true', help='ask every machine again, then show the total')
    p.add_argument('--details', action='store_true', help='also show machines, providers, months and known gaps')
    p.add_argument('--archive', action='store_true', help='after the year has ended: refresh and save the final total for good')
    p.add_argument('--incomplete', action='store_true', help='with --archive: accept that a machine could not be read')
    p.add_argument('--export', metavar='DAYS', type=int, help='print the ledger rows of the last DAYS days, for --import on another machine')
    p.add_argument('--import', metavar='NAME', dest='name', help='add rows from standard input, sent by machine NAME')
    p.add_argument('--publish', metavar='FILE', help='write the public totals as JSON: numbers per AI, nothing about machines')
    a = p.parse_args(argv)
    if not os.path.exists(CONFIG): sys.exit(f'No settings yet. Copy {HERE}/config.example.json to {CONFIG} and list your machines.')
    cfg = json.load(open(CONFIG)); zone = ZoneInfo(cfg['timezone']); now = now or dt.datetime.now(zone)
    os.makedirs(DATA, mode=0o700, exist_ok=True); led = Ledger(os.path.join(DATA, 'ledger.db'), zone)
    if a.export is not None:
        for r in led.db.execute('select id, machine, tool, provider, model, day, inp, out, reas, read, write from usage where day >= ?', ((now - dt.timedelta(days=a.export)).strftime('%Y-%m-%d'),)): print(json.dumps(r))
        return 0
    if a.name: print(receive(led, a.name, sys.stdin, now), 'rows received'); return 0
    if a.publish:
        import publish
        return publish.write(a.publish, *books(led, cfg, now))
    if a.archive: archive(led, cfg, now, a.incomplete)
    elif a.refresh: print('Reading usage records...'); refresh(led, cfg, now); print()
    colour = sys.stdout.isatty() and os.environ.get('COLORTERM') in ('truecolor', '24bit') and 'NO_COLOR' not in os.environ and shutil.get_terminal_size().columns >= 76
    print(show(led, cfg, now, 'plain' if a.plain else 'cards' if a.cards else 'card' if colour else 'plain'))
    if a.details: print(details(led, cfg))
    return 1 if a.refresh and led.failed() else 0


if __name__ == '__main__': sys.exit(main())
