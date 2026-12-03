"""Parse only characters visible in the legacy application's text screen."""
import re
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Record:
    position: int
    name: str
    type: str
    tape: str
    record: int

    def to_dict(self):
        return asdict(self)


def screen_rows(chars):
    return [(''.join(row) if not isinstance(row, str) else row).replace('\x00', ' ') for row in chars]


def count_from_screen(rows):
    match = re.search(r'CONTIENE\s+(\d+)\s+ARCHIVOS', '\n'.join(rows), re.I)
    if not match:
        raise ValueError('No se encontró el contador en la pantalla de información.')
    return int(match.group(1))


def parse_page(rows):
    if len(rows) < 25 or 'NOMBRE' not in rows[2] or 'REGISTRO' not in rows[2]:
        raise ValueError('Pantalla de listado no reconocida.')
    if 'PULSA SPACE' not in rows[24]:
        raise ValueError('El listado no está completo.')
    out = []
    # BASIC 6020: columns 13, 46, 66, 77-LEN(ORD$); rows 5..22.
    for raw in rows[4:22]:
        row = raw.ljust(80)
        if not row.strip():
            continue
        n, name, kind, tape, reg = (row[:12].strip(), row[12:45].strip(),
                                    row[45:65].strip(), row[65:70].strip(),
                                    row[70:80].strip())
        if not n.isdecimal() or not reg.isdecimal():
            raise ValueError(f'Fila de listado no válida: {raw!r}')
        out.append(Record(int(n), name, kind, tape, int(reg)))
    return out


def validate_listing(records, count):
    expected = list(range(1, count + 1))
    if [r.position for r in records] != expected or [r.record for r in records] != expected:
        raise ValueError('Listado incompleto, duplicado o no ordenado por antigüedad.')


def select_records(records, mode, value):
    if mode == 'name':
        return [r for r in records if value.casefold() in r.name.casefold()]
    if mode == 'tape':
        return [r for r in records if value.upper() in [x.strip().upper() for x in r.tape.split('-')]]
    raise ValueError('Modo de consulta no admitido.')
