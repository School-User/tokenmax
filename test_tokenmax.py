"""python3 test_tokenmax.py   (no network, no real data: everything happens in a temporary folder)"""
import contextlib, datetime as dt, io, json, os, re, stat, tempfile, unittest
from zoneinfo import ZoneInfo
import tokenmax as T
from sources import claude, codex, ollama, opencode, swarm
Z = ZoneInfo('America/Denver')
NOW = dt.datetime(2026, 12, 30, 12, tzinfo=Z); NEW_YEAR = dt.datetime(2027, 1, 1, 0, 0, 1, tzinfo=Z)
row = lambda i, t='2026-06-01', n=100, m='A': [i, m, 'tool', 'maker', 'model', t, n, 0, 0, 0, 0]


class Ledger(unittest.TestCase):
    def setUp(self): self.l = T.Ledger(':memory:', Z)

    def test_same_id_counts_once_and_only_grows(self):
        self.l.add([row('x', n=100), row('x', m='copy', n=100)]); self.l.add([row('x', n=150)]); self.l.add([row('x', n=20)])
        self.assertEqual(self.l.total(2026), 150)

    def test_year_starts_and_ends_at_midnight_in_denver(self):
        self.l.add([row('last second of 2025', '2026-01-01T06:59:59Z', 1), row('first of 2026', '2026-01-01T07:00:00Z', 10),
                    row('last of 2026', '2027-01-01T06:59:59Z', 100), row('first of 2027', '2027-01-01T07:00:00Z', 1000), row('epoch', NEW_YEAR.timestamp() - 2, 10000)])
        self.assertEqual([self.l.total(y) for y in (2025, 2026, 2027)], [1, 10110, 1000])


class Sources(unittest.TestCase):
    def total(self, rows):
        l = T.Ledger(':memory:', Z); l.add(rows); return l.total(2026)

    def test_cached_input_is_counted_once(self):
        t = '2026-12-01T12:00:00Z'
        self.assertEqual(self.total(claude.rows({'m': ['opus', t, [5, 10, 1000, 200]]}, 'A', {}, None)), 1215)       # separate from input
        self.assertEqual(self.total(codex.rows([[t, 'gpt', [1000, 900, 0, 50, 20, 1050]] + [[1000, 900, 0, 50, 20, 1050]]], 'A', {}, None)), 1050)  # inside input
        self.assertEqual(self.total(opencode.rows([['m', 'openrouter', 'ds', 1796126400, 5, 10, 3, 1000, 0]], 'A', {}, None)), 1018)

    def test_paid_swarm_work_is_not_counted_twice(self):
        g = ['2026-12-23 08:00:00', 'job', 1000, 900, 50]; e = lambda i, j, cost: [i, 'p', j, None, 1796126400000, 1, 1, 0, 0, 0, cost]
        raw = dict(ledgers=[['p', [g, g]], ['p', [g, g]]], events=[e('1', 'job', 0), e('2', 'other', 0.1), e('3', 'free', 0), e('3', 'free', 0)])
        self.assertEqual(self.total(swarm.rows(raw, 'A', {}, None)), 2 * 1050 + 2)  # two equal requests stay two, a copied ledger adds nothing

    def test_own_server_requests_count_from_the_server_log(self):
        l = T.Ledger(':memory:', Z); cfg = {'local_servers': {'Box': {'providers': ['box'], 'logged_since': '2026-10-04'}}}
        l.add(opencode.rows([['a', 'box', 'gemma', 1796126400, 7, 0, 0, 0, 0], ['b', 'box', 'gemma', 1790000000, 5, 0, 0, 0, 0]], 'A', cfg, l.day))
        l.add(ollama.rows([['ollama:1:1:1', 1796126400.5, 'gemma', 7, 0, 0]], 'Box', cfg, l.day)); self.assertEqual(l.split(2026, 'machine'), [('Box', 12)])


class Command(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); d = self.d.name; T.DATA = d + '/data'; T.CONFIG = d + '/config.json'; self.cfg('off')
        json.dump([row('a', n=1000), row('b', '2027-01-01', 5)], open(d + '/h.json', 'w')); json.dump([row('s', n=234, m='B')], open(d + '/s.json', 'w'))

    def tearDown(self): self.d.cleanup()

    def cfg(self, server):
        # stands in for ssh: "on" runs the command here, "off" ends like ssh does for a machine that is not there
        run = ['sh', '-c', 'exit 255' if server == 'off' else 'eval "$1"', 'ssh']
        json.dump(dict(year=2026, timezone='America/Denver', known_gaps=['something'], machines=[
            dict(name='Home', sources={'history': [self.d.name + '/h.json']}), dict(name='Server', run=run, sources={'history': [self.d.name + '/s.json']})]), open(T.CONFIG, 'w'))

    def run_(self, *a, now=NOW):
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            try: self.code = T.main(a, now)
            except SystemExit as e: print(e); self.code = 1
        return o.getvalue()

    def test_offline_machine_keeps_its_last_count(self):
        self.cfg('on'); o = self.run_('--refresh'); self.assertIn('\n1,234\n', o); self.assertNotIn('incomplete', o); self.assertEqual(self.code, 0)
        self.cfg('off'); o = self.run_('--refresh'); self.assertIn('\n1,234\n', o); self.assertIn('- Server: offline, last counted Dec 30, 12:00 PM', o); self.assertEqual(self.code, 1)
        self.assertIn('incomplete', self.run_())  # still said later, without a refresh
        self.cfg('on'); self.assertNotIn('incomplete', self.run_('--refresh'))

    def test_deleted_log_does_not_lower_the_total(self):
        self.cfg('on'); self.run_('--refresh'); json.dump([], open(self.d.name + '/h.json', 'w')); o = self.run_('--refresh')
        self.assertIn('\n1,234\n', o); self.assertIn('no records found', o); os.remove(self.d.name + '/h.json'); self.assertIn('\n1,234\n', self.run_('--refresh'))

    def test_source_with_nothing_to_count_is_not_a_failure(self):
        self.cfg('on'); json.dump([row('z', n=0)], open(self.d.name + '/s.json', 'w'))
        for _ in range(2): self.assertNotIn('incomplete', self.run_('--refresh'))

    def test_archive_only_after_the_year_and_only_once(self):
        self.cfg('on'); f = T.archive_file(2026)
        self.assertIn('not over yet', self.run_('--archive', now=NEW_YEAR - dt.timedelta(seconds=2))); self.assertFalse(os.path.exists(f))
        self.cfg('off'); self.assertIn('Not archived', self.run_('--archive', now=NEW_YEAR)); self.assertFalse(os.path.exists(f))
        self.cfg('on'); o = self.run_('--archive', now=NEW_YEAR); self.assertIn('\n1,234\n', o); self.assertIn('Status: Final, archived Jan 1, 2027', o)
        self.assertEqual(stat.S_IMODE(os.stat(f).st_mode), 0o444); self.assertEqual(json.load(open(f))['machine'], {'A': 1000, 'B': 234})
        self.assertIn('Final, archived Jan 1, 2027', re.sub('\x1b[^m]*m', '', self.run_('--cards', now=NEW_YEAR)).replace('▀', ' '))
        json.dump([row('late', n=9)], open(self.d.name + '/h.json', 'w')); self.assertIn('\n1,234\n', self.run_('--refresh', now=NEW_YEAR)); self.assertIn('already archived', self.run_('--archive', now=NEW_YEAR))


class Cards(unittest.TestCase):
    def test_every_token_is_on_exactly_one_card(self):
        import cards
        names = [('Anthropic', 'opus'), ('OpenRouter', 'deepseek/x'), ('OpenCode Zen', 'deepseek-free'), ('OpenCode Zen', 'other'), ('OpenRouter', None), ('Local', 'DeepSeek Coder'), ('Google', 'g'), ('OpenAI', 'gpt'), ('NewLab', 'a'), ('NewLab', 'b')]
        c = cards.pick([(p, m, '2026-06-01', 10 ** i) for i, (p, m) in enumerate(names)]); self.assertEqual(sum(x['total'] for x in c), 1111111111)
        got = {x['set'][0]: x['total'] for x in c}; self.assertEqual((got['DeepSeek'], got['Local AI'], got['NewLab']), (110, 100000, 1100000000)); self.assertEqual(len(c), 8)

    def test_all_lines_have_the_same_width(self):
        import cards
        width = lambda l: len(re.sub('\x1b[^m]*m', '', l))
        for n in (0, 7, 10 ** 12 - 1):
            c = cards.pick([('Anthropic', 'm' * 60, '2026-06-01', n), ('Nobody Knows This One', None, '2026-06-01', 3)])
            self.assertEqual({width(l) for l in cards.main_card(2026, n + 3, 'now', 'fine', c)}, {cards.MW}); self.assertEqual({width(l) for l in cards.album(c, n + 3, 2026, 80)[0] if l}, {2 * cards.W + 2})


if __name__ == '__main__': unittest.main(warnings='ignore')
