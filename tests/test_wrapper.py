"""Unit/contract tests. The simulated screen is ONLY a test fixture.
The deployed wrapper has no fake-data or direct-DAT fallback.
"""
import csv
from pathlib import Path
import struct
import unittest
from app.parser import Record, parse_page, count_from_screen, select_records, validate_listing
from app.legacy_worker import Wrapper

ROOT=Path(__file__).resolve().parent.parent

def reference():
    # Independent reference, outside the application. Never used by production.
    raw=(ROOT/'legacy/DATOS.DAT').read_bytes().decode('cp437').rstrip('\x1a')
    return [Record(i, name.strip(), kind.strip(), tape.strip(), i)
            for i,(name,kind,tape) in enumerate(csv.reader(raw.splitlines()),1)]

def info(n):
    rows=[' '*80 for _ in range(25)]
    rows[1]=' '*26+'INFORMACION BASE DE DATOS'
    rows[4]=f'CONTIENE  {n}  ARCHIVOS'
    return rows

def page(items):
    rows=[' '*80 for _ in range(25)]
    rows[2]='      N°    NOMBRE                           TIPO              CINTA    REGISTRO'
    for i,r in enumerate(items,4):
        row=list(' '*80)
        def put(col,s): row[col-1:col-1+len(s)]=s
        put(9-len(' '+str(r.position)), ' '+str(r.position))
        put(13,r.name); put(46,r.type);put(66,r.tape)
        put(77-len(str(r.record)), ' '+str(r.record)+' ')
        rows[i]=''.join(row)
    rows[24]='PULSA SPACE PARA CONTINUAR U OTRA TECLA PARA ACABAR'
    return rows

class FixtureSession:
    """Simulates the documented line-boundary protocol, not the BASIC program."""
    def __init__(self, rows): self.rows=rows; self.keys=[];self.screen=[]
    def set_hook(self,hook):self.hook=hook
    def get_chars(self,as_type=str):return tuple(tuple(row) for row in self.screen)
    def press_keys(self,keys):self.keys.append(keys)
    def call(self,n,screen=None):
        if screen is not None:self.screen=screen
        self.hook(struct.pack('<HH',0x1234,n))
    def execute(self,command):
        assert command=='RUN "DATABASE.BAS"'
        self.call(160); assert self.keys[-1]=='4'
        self.call(4200,info(len(self.rows)));assert self.keys[-1]=='0\r'
        self.call(160)
        if self.keys[-1]=='3':
            self.call(3040); assert self.keys[-1]=='4\r'
            self.call(160); assert self.keys[-1]=='6'
            self.call(6003);assert self.keys[-1]=='\r'
            for i in range(0,len(self.rows),18):
                self.call(6040,page(self.rows[i:i+18])); assert self.keys[-1]==(' ' if i+18<len(self.rows) else 'x')
            self.call(160)
        assert self.keys[-1]=='8'
        self.call(8010); assert self.keys[-1]=='S\r'
        return ''

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.rows=reference()
    def test_reference_count(self):self.assertEqual(len(self.rows),763)
    def test_full_fixture_listing(self):
        result=[]
        for i in range(0,len(self.rows),18):result.extend(parse_page(page(self.rows[i:i+18])))
        self.assertEqual(result,self.rows); validate_listing(result,763)
    def test_count(self):self.assertEqual(count_from_screen(info(763)),763)
    def test_bad_screen(self):
        with self.assertRaises(ValueError):parse_page(info(763))
    def test_duplicate(self):
        with self.assertRaises(ValueError):validate_listing(self.rows[:-1]+[self.rows[0]],763)
    def test_exact_tape_tokens(self):
        rows=[Record(1,'X','ARCADE','4-45',1),Record(2,'Y','ARCADE','45',2)]
        self.assertEqual([x.record for x in select_records(rows,'tape','4')],[1])
        self.assertEqual([x.record for x in select_records(rows,'tape','45')],[1,2])
    def test_wrapper_count(self):
        r=Wrapper(FixtureSession(self.rows),'count').run();self.assertEqual(r['total'],763);self.assertEqual(r['pages'],0)
    def test_wrapper_name(self):
        r=Wrapper(FixtureSession(self.rows),'name','mugsy').run();self.assertEqual(r['pages'],43);self.assertEqual(r['records'][0]['name'],'MUGSY')
    def test_wrapper_tape(self):
        r=Wrapper(FixtureSession(self.rows),'tape','A').run();self.assertEqual(r['scanned'],763)
        self.assertEqual(r['records'],[x.to_dict() for x in select_records(self.rows,'tape','A')]);self.assertEqual(r['records'][0]['name'],'MUGSY')
    def test_no_matches(self):
        self.assertEqual(Wrapper(FixtureSession(self.rows),'name','ZZZZZZZZZZZZ').run()['records'],[])

if __name__=='__main__':unittest.main()
