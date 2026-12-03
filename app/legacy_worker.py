"""One read-only query against the original tokenised BASIC program.

The interpreter hook synchronises key injection at line boundaries; data is
obtained EXCLUSIVELY from the emulated character screen, not BASIC variables
or direct access to either DAT file. No BASIC instruction is replaced.
"""
import argparse
import json
from pathlib import Path
import struct
import sys
import time
from app.parser import screen_rows, count_from_screen, parse_page, validate_listing, select_records

ROOT = Path(__file__).resolve().parent.parent

class Wrapper:
    def __init__(self, session, mode, value=''):
        self.session = session
        self.mode = mode
        self.value = value
        self.phase = 'initial'
        self.count = None
        self.records = []
        self.pages = 0
        self.trace = []
        self.info_screen = None
        self.page_screen = None
        self.last_page = None
        self.deadline = time.monotonic() + 85

    def capture(self):
        return screen_rows(self.session.get_chars(as_type=str))

    def event(self, action, detail=''):
        self.trace.append({'action': action, 'detail': detail})

    def step(self, token):
        if time.monotonic() > self.deadline:
            raise TimeoutError('Tiempo máximo de ejecución BASIC excedido.')
        line = struct.unpack_from('<H', token, 2)[0]
        # Hooks run before a numbered statement; 4200/6040 follow completed output.
        if line == 160:
            if self.phase == 'initial':
                self.phase = 'information'; self.event('Tecla 4', 'Información de la base de datos'); self.session.press_keys('4')
            elif self.phase == 'after_information':
                if self.mode == 'count':
                    self.phase = 'exit'; self.session.press_keys('8')
                else:
                    self.phase = 'ordering'; self.event('Tecla 3', 'Ordenar datos'); self.session.press_keys('3')
            elif self.phase == 'after_ordering':
                self.phase = 'listing'; self.event('Tecla 6', 'Listar datos según orden'); self.session.press_keys('6')
            elif self.phase == 'after_listing':
                self.phase = 'exit'; self.event('Tecla 8', 'Cerrar sesión sin guardar'); self.session.press_keys('8')
        elif line == 4200 and self.phase == 'information':
            self.info_screen = self.capture()
            self.count = count_from_screen(self.info_screen)
            self.event('Captura de pantalla', f'{self.count} registros')
            self.phase = 'after_information'
            # Numeric INPUT A is ignored; zero + Enter is a valid response.
            self.session.press_keys('0\r')
        elif line == 3040 and self.phase == 'ordering':
            self.event('Teclas 4 + Enter', 'Antigüedad: orden original de registro')
            self.phase = 'after_ordering'; self.session.press_keys('4\r')
        elif line == 6003 and self.phase == 'listing':
            self.event('Enter', 'Listar desde el principio')
            self.phase = 'pages'; self.session.press_keys('\r')
        elif line == 6040 and self.phase == 'pages':
            screen = self.capture()
            self.last_page = screen
            page = parse_page(screen)
            if not page or page[0].position != len(self.records) + 1:
                raise ValueError('Paginación incoherente.')
            self.pages += 1
            self.records.extend(page)
            # Keep one relevant real screen for the demonstration; no synthetic screen.
            if self.page_screen is None and select_records(page, self.mode, self.value):
                self.page_screen = screen
            self.event('Captura de página', f'{self.pages}: filas {page[0].position}–{page[-1].position}')
            if len(self.records) < self.count:
                self.session.press_keys(' ')
            else:
                validate_listing(self.records, self.count)
                self.phase = 'after_listing'; self.session.press_keys('x')
        elif line == 8010 and self.phase == 'exit':
            self.phase = 'finished'; self.session.press_keys('S\r')

    def run(self):
        # Load the original file, without saving changes or issuing internal data queries.
        self.session.set_hook(self.step)
        output = self.session.execute('RUN "DATABASE.BAS"')
        if self.phase != 'finished' or self.count is None:
            raise RuntimeError(f'El programa no completó la operación ({self.phase}). {str(output)[-400:]}')
        if self.mode != 'count':
            validate_listing(self.records, self.count)
        records = [] if self.mode == 'count' else select_records(self.records, self.mode, self.value)
        return {'total': self.count, 'records': [r.to_dict() for r in records],
                'pages': self.pages, 'scanned': len(self.records), 'trace': self.trace,
                'screen': self.page_screen or self.last_page or self.info_screen,
                'information_screen': self.info_screen, 'source': 'PC-BASIC · pantalla emulada'}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['count','name','tape'])
    p.add_argument('value', nargs='?', default='')
    args = p.parse_args()
    import pcbasic
    with pcbasic.Session(input_streams=None, output_streams=None, devices={b'C': str(ROOT / 'legacy'), b'Z': None},
                         current_device='C', syntax='gwbasic', video='vga', text_width=80) as session:
        result = Wrapper(session, args.mode, args.value).run()
    print(json.dumps(result, ensure_ascii=False))

if __name__ == '__main__':
    main()
