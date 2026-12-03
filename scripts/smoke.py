#!/usr/bin/env python3
"""Integration test against a RUNNING instance; no fake data or fallback.
The reference file is read by this external test only, never by the web app.
"""
import argparse
import csv
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', default='http://127.0.0.1:8083')
    args = p.parse_args()
    root = Path(__file__).resolve().parent.parent
    text = (root / 'legacy/DATOS.DAT').read_bytes().decode('cp437').rstrip('\x1a')
    expected = [{'position': i, 'record': i, 'name': n.strip(), 'type': t.strip(), 'tape': c.strip()}
                for i, (n,t,c) in enumerate(csv.reader(text.splitlines()),1)]
    def get(path, params=None):
        url = args.base.rstrip('/') + path + ('?' + urlencode(params) if params else '')
        with urlopen(url, timeout=110) as response:
            return json.load(response)
    status = get('/api/status')
    assert status['total'] == len(expected), status
    print('OK contador:', status['total'], flush=True)
    for mode, value in [('name','MUGSY'),('tape','A'),('tape','E'),('tape','4'),('tape','45'),('name','ZZZZZZZZZZZZ')]:
        rows = [r for r in expected if (value.casefold() in r['name'].casefold() if mode == 'name'
                                      else value in r['tape'].upper().split('-'))]
        got = get('/api/search', {'mode':mode,'q':value})
        assert got['total'] == len(expected), got['total']
        assert got['scanned'] == len(expected) and got['pages'] == (len(expected)+17)//18, got
        assert got['records'] == rows, (mode, value, got['records'], rows)
        assert got['screen'] and got['trace'], 'Falta evidencia del wrapper'
        print(f'OK {mode}={value}: {len(rows)} resultados / {got["pages"]} pantallas', flush=True)
    print('OK: integración real con el programa legado y resultados de referencia coincidentes.')

if __name__ == '__main__': main()
