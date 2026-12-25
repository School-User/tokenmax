"""Local model servers, from their systemd journal. Arguments: unit names. One row per finished request, so every client is covered once."""
import json, re, subprocess, sys
GREP = 'print_timing.*eval time|new prompt|general.name'
NEW = re.compile(r'id\s+(\d+) \| task (\d+) \| new prompt.*?(?:task\.n_tokens|n_prompt_tokens) = (\d+)')
PROMPT = re.compile(r'id\s+(\d+) \| task (\d+) \| prompt eval time.*?/\s+(\d+) tokens')
ANSWER = re.compile(r'id\s+(\d+) \| task (\d+) \|\s+eval time.*?/\s+(\d+) (?:tokens|runs)')
NAME = re.compile(r'general\.name\s*(?:str\s*)?=\s*(.+)'); PID = re.compile(r'\[(\d+)\]')


def scan(unit):
    p = subprocess.Popen(['bash', '-c', f"journalctl -u {unit} --no-pager -o short-unix 2>/dev/null | LC_ALL=C grep -aE '{GREP}'"], stdout=subprocess.PIPE, text=True, errors='replace')
    model = '?'; pend = {}; out = []
    for l in p.stdout:
        m = NAME.search(l)
        if m: model = m[1].strip(); continue
        pid = PID.search(l)
        for n, r in enumerate((NEW, PROMPT, ANSWER)):
            m = r.search(l)
            if not m: continue
            key = (pid and pid[1], m[1], m[2]); v = int(m[3])
            if n == 0: pend[key] = [v, 0]
            elif n == 1: pend.setdefault(key, [0, 0])[1] = v
            else:
                full, new = pend.pop(key, [0, 0]); t = l.split(' ', 1)[0]
                out.append([f'{unit}:{t}:{m[1]}:{m[2]}', float(t), model, new, v, max(0, (full or new) - new)])
            break
    return out


def rows(raw, machine, cfg, day):
    for i, t, model, inp, out, cached in raw: yield 'ollama:' + i, machine, 'Ollama server', 'Local', model, t, inp, out, 0, cached, 0


if __name__ == '__main__': json.dump([r for u in sys.argv[1:] for r in scan(u)], sys.stdout)
