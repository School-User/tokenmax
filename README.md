# TokenMax

How many AI tokens did you use this year? TokenMax counts them across your tools and machines and shows the total as limited edition cards in your terminal.

![The TokenMax collection: a gold card with the year's total and one card per AI](preview.png)

- Counts Claude Code, Codex CLI, OpenCode, Hermes Agent and Ollama, on this computer and on others over SSH
- Counts every response once, even if a session was copied to another machine
- Keeps its own ledger, so deleted logs or a machine that is off never lower your total
- Only reads your logs. Nothing is uploaded, no API is called, no packages are needed

## Install

Linux, Python 3.9 or newer, and a terminal with 24-bit color for the cards.

```sh
git clone https://github.com/School-User/tokenmax ~/tokenmax
mkdir -p ~/.local/bin ~/.config/tokenmax
ln -s ~/tokenmax/tokenmax.py ~/.local/bin/tokenmax
cp ~/tokenmax/config.example.json ~/.config/tokenmax/config.json
tokenmax --refresh
```

The example counts Claude Code and Codex on this computer. Set your time zone in the config first: it decides when the year starts and ends.

## Use

| Command | What it does |
|---|---|
| `tokenmax` | Shows the saved total |
| `tokenmax --cards` | Shows the collection: one card per AI |
| `tokenmax --refresh` | Reads the logs on every machine again |
| `tokenmax --details` | Adds machines, providers, tools, months and known gaps |
| `tokenmax --archive` | After the year has ended: recounts, then saves the final total read-only |
| `tokenmax --plain` | Simple text. Used by itself in pipes, narrow windows and with `NO_COLOR` |

## More tools and machines

Everything is in `~/.config/tokenmax/config.json`:

```json
{
  "year": 2026,
  "timezone": "America/Denver",
  "machines": [
    {"name": "Laptop", "sources": {
      "claude": [], "codex": [], "hermes": [],
      "opencode": ["~/.local/share/opencode/opencode.db"]}},
    {"name": "Server", "run": ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "user@server"],
     "sources": {"claude": [], "ollama": ["ollama"]}}
  ],
  "local_servers": {"Server": {"providers": ["my-ollama"], "logged_since": "2026-01-01"}},
  "known_gaps": ["Chats in the browser are not recorded."]
}
```

- `run` is how to reach a machine. The reader is sent over SSH and nothing is installed there. It needs Python 3, and `zstd` if Codex compressed its sessions.
- `local_servers` prevents double counting: requests that OpenCode sent to your own Ollama server count from the server's log, not twice.
- `history` files hold finished records whose logs are gone. `swarm` reads the logs of my own worker scripts and is probably not useful to you.

## Put the total on a website

`tokenmax --publish tokens.json` writes the totals per AI, split into new and cached tokens. It holds no machine names, model names or sessions.

My website shows it live: [school-user.github.io](https://school-user.github.io). The scripts and timers in `sync/` do that every 15 minutes. One machine, the coordinator, reads the others and pushes the file to the [`data`](https://github.com/School-User/tokenmax/tree/data) branch, where the page loads it. A laptop that the coordinator cannot reach sends its own rows with `--export` and `--import`. If a machine is off, its last count stays. After December 31 the coordinator waits until every machine has reported once more, then archives the year and publishes it as final.

## How it counts

- Total = uncached input + output (with reasoning) + cache reads + cache writes. Tools report these differently, so each reader brings them to the same form first. Expect cache reads to be most of it.
- The total is what your logs show. Browser chats and tools without token logs are missing.
- Every token is on exactly one card. DeepSeek has its own card whichever provider served it, and an AI without its own design gets one in its own color.
- The edge of a card shows its rarity: Mythic from 10 billion tokens, Legendary from 1 billion, Epic from 100 million, Rare from 1 million, Common below.

## Add your own

- A new tool is one file in `sources/`. Run as a script it prints raw records as JSON, and `rows()` turns them into ledger rows (see `Ledger.add` in `tokenmax.py`).
- A new card is one picture formula and one line in `SET` in `cards.py`.
- Run the tests with `python3 test_tokenmax.py`.

The artwork is original. TokenMax is not affiliated with any of the companies named on the cards.

MIT License
