"""Read DXF field symbols for the separate original cable-group retention mode."""
import collections
import math
import re
from pathlib import Path


def read_ascii_dxf(path):
    raw = Path(path).read_bytes()
    if raw.startswith(b'AutoCAD Binary DXF'):
        raise ValueError('Gebruik een schematische ASCII-DXF; binaire DXF wordt niet ondersteund.')
    try:
        data = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        data = raw.decode('cp1252')
    lines = data.splitlines()
    if len(lines) % 2:
        raise ValueError('Onvolledige DXF: groepscode zonder waarde.')
    section = ''
    block = None
    record = None
    entities = []
    blocks = collections.defaultdict(list)

    def save(item):
        nonlocal block
        if not item:
            return
        kind = item['type']
        tags = dict(item['tags'])
        if section == 'ENTITIES':
            if tags.get(67, '0') != '1':
                entities.append(item)
        elif section == 'BLOCKS':
            if kind == 'BLOCK':
                block = tags.get(2, '')
            elif kind == 'ENDBLK':
                block = None
            elif block:
                blocks[block].append(item)
    for i in range(0, len(lines), 2):
        try:
            code = int(lines[i].strip())
        except ValueError as exc:
            raise ValueError('Ongeldige DXF-groepscode.') from exc
        value = lines[i + 1].strip()
        if code == 0:
            save(record)
            record = {'type': value, 'tags': []}
            if value == 'SECTION':
                section = lines[i + 3].strip() if i + 3 < len(lines) else ''
            elif value == 'ENDSEC':
                section = ''
        elif record:
            record['tags'].append((code, value))
    save(record)
    if not entities:
        raise ValueError('DXF bevat geen modelruimte-objecten.')
    return {'entities': entities, 'blocks': blocks}

def physical_field_numbers(path):
    """GEN drawing template: field text offset is (1.52h, -1.14h).

    Accept only when the reconstructed point touches exactly one field symbol.
    Moved labels and different drafting templates produce no identity guess.
    """
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    data = read_ascii_dxf(path)
    get = lambda e, k, z='': next((v for c, v in e['tags'] if c == k), z)
    symbols = [Point(float(get(e, 10)), float(get(e, 20))) for e in data['entities'] if e['type'] == 'INSERT' and get(e, 8) == 'E_LV_FIELD_LOCATION']
    tree = STRtree(symbols)
    result = []
    for e in data['entities']:
        if e['type'] != 'TEXT' or get(e, 8) != 'E_LV_FIELD_LOCATION' or (not re.fullmatch('\\d+|K|TR|OV', get(e, 1))):
            continue
        h = float(get(e, 40, '0'))
        angle = math.radians(float(get(e, 50, '0')))
        dx, dy = (1.52 * h, -1.14 * h)
        expected = Point(float(get(e, 10)) - dx * math.cos(angle) + dy * math.sin(angle), float(get(e, 20)) - dx * math.sin(angle) - dy * math.cos(angle))
        hits = [int(i) for i in tree.query(expected.buffer(0.002)) if symbols[int(i)].distance(expected) <= 0.002]
        if len(hits) == 1:
            result.append((symbols[hits[0]], get(e, 1)))
    return result
