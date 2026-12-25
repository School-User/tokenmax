"""Finished records that have no live log any more, as JSON files given as arguments: rows in the ledger's own format (see Ledger.add)."""
import json, os, sys


def rows(raw, machine, cfg, day): return raw


if __name__ == '__main__': json.dump([r for f in sys.argv[1:] for r in json.load(open(os.path.expanduser(f)))], sys.stdout)
