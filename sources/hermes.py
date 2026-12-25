"""Hermes Agent. One counter per session: input excludes cache, output contains reasoning. Its local-model use is already in the server log (ollama.py).
ponytail: a session counts on the day it started; split the counter per day if a session ever runs across New Year with real volume."""
import json, os, sqlite3, sys


def rows(raw, machine, cfg, day):
    for i, provider, model, t, inp, out, reas, rd, wr in raw:
        if provider == 'openrouter': yield 'hermes:' + i, machine, 'Hermes Agent', 'OpenRouter', model, t, inp, out, reas, rd, wr


if __name__ == '__main__':
    c = sqlite3.connect('file:' + os.path.expanduser('~/.hermes/state.db') + '?mode=ro', uri=True)
    json.dump(c.execute('select id,billing_provider,model,started_at,input_tokens,output_tokens,reasoning_tokens,cache_read_tokens,cache_write_tokens from sessions').fetchall(), sys.stdout)
