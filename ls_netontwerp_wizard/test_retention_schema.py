"""Keep the shared retention parser covered after retiring schema station linking."""
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

def fixture(root, closed=False, extra_fields=()):
    tables = {'LS Veld': [], 'LS Railsectie': [], 'LS Smeltveiligheid': []}
    rails = [('ra', 'MS-000001-L01-RS01', 0), ('rb', 'MS-000002-L01-RS01', 4),
             ('r1', 'LS-000001-L01-RS01', 10), ('r2', 'LS-000001-L01-RS02', 14)]
    fields = [('a', '1', 'Kabelveld', 'MS-000001-L01-VE01', 'ra', 'SMG1', 160, 'mespatroon', 1, 0),
        ('b', '1', 'Kabelveld', 'MS-000002-L01-VE01', 'rb', 'SMG2', 160, 'mespatroon', 1, 4),
        ('i1', '1', 'Kabelveld', 'LS-000001-L01-VE01', 'r1', 'SMG1', 9999, 'doorverbindingsmes', 2, 10),
        ('o1', '2', 'Kabelveld', 'LS-000001-L01-VE02', 'r1', 'SMG3', 80, 'mespatroon', 8, 10),
        ('i2', '3', 'Kabelveld', 'LS-000001-L01-VE03', 'r1', 'SMG2', 9999, 'doorverbindingsmes', 2, 14),
        ('o2', '4', 'Kabelveld', 'LS-000001-L01-VE04', 'r1', 'SMG4', 100, 'onbekend', 8, 14),
        ('k', 'K', 'Koppelveld', 'LS-000001-L01-VE05', 'r1', '0', 9999, 'doorverbindingsmes', 5, 12)]
    fields.extend(extra_fields)
    exp = ET.Element('Explorer')
    collections = {}
    for kind in ('e_lv_field', 'e_lv_rail_section', 'e_lv_fuse'):
        coll = ET.SubElement(ET.SubElement(exp, 'featureMember'), 'FeatureCollection', identifier=kind)
        collections[kind] = coll
    def obj(kind, properties, xy=None):
        node = ET.SubElement(ET.SubElement(collections[kind], 'featureMember'), 'Feature', typeName=kind)
        for key, value in properties.items():ET.SubElement(node, 'property', typeName=key).text=str(value)
        if xy is not None:
            geom = ET.SubElement(node, 'geometricProperty', typeName='position_schematic' if kind=='e_lv_fuse' else 'location_schematic')
            shape = ET.SubElement(geom, 'Point' if kind=='e_lv_fuse' else 'LineString')
            shape.set('{http://www.gesmallworld.com/gml_extension}world','schematic')
            ET.SubElement(shape, 'coordinates').text=' '.join(f'{(154000+x)*1000},{(408000+y)*1000}' for x,y in xy)
    for ident, sap, y in rails:
        row={'Id':ident,'Status':'in bedrijf','Change State':'Active','[SAP R3] Functieplaatsnummer':sap,'Rail Id':'asset-'+ident}
        tables['LS Railsectie'].append(row)
        obj('e_lv_rail_section',{'id':ident,'status':'in bedrijf','change_state':'Active'},[(0,y),(10,y)])
    for ident, number, kind, sap, rail, code, amps, fusekind, x, y in fields:
        tables['LS Veld'].append({'Id':ident,'Nummer':number,'Soort':kind,'Status':'in bedrijf','Change State':'Active',
            '[SAP R3] Functieplaatsnummer':sap,'Bovenliggend Asset Id':rail,'Kabelgroepnummer':code})
        obj('e_lv_field',{'id':ident,'status':'in bedrijf','change_state':'Active','structure_parent_id':rail})
        if (ident=='k' and not closed) or not fusekind:continue
        tables['LS Smeltveiligheid'].append({'Id':'f'+ident,'Status':'in bedrijf','Change State':'Active',
            'Bovenliggend Asset Id':ident,'Smeltveiligheid soort':fusekind,'LS Smeltveiligheid I Nominaal':str(amps)})
        obj('e_lv_fuse',{'id':'f'+ident,'status':'in bedrijf','change_state':'Active','structure_parent_id':ident,'kind':fusekind},[(x,y)])
    xml=root/('closed.xml' if closed else 'open.xml');ET.ElementTree(exp).write(xml,encoding='utf-8',xml_declaration=True)
    excel=root/('closed.xlsx' if closed else 'open.xlsx')
    with zipfile.ZipFile(excel,'w') as z:
        wb=ET.Element('workbook',xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main');sheets=ET.SubElement(wb,'sheets')
        rels=ET.Element('Relationships',xmlns='http://schemas.openxmlformats.org/package/2006/relationships')
        for i,(name,rows) in enumerate(tables.items(),1):
            ET.SubElement(sheets,'sheet',name=name,attrib={'{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id':f'r{i}'})
            ET.SubElement(rels,'Relationship',Id=f'r{i}',Target=f'worksheets/sheet{i}.xml')
            sheet=ET.Element('worksheet',xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main');sd=ET.SubElement(sheet,'sheetData')
            headers=list(dict.fromkeys(k for row in rows for k in row))
            for ridx,values in enumerate([headers]+[[r.get(h,'') for h in headers] for r in rows],1):
                row=ET.SubElement(sd,'row',r=str(ridx))
                for col,v in enumerate(values):
                    cell=ET.SubElement(row,'c',r=f'{chr(65+col)}{ridx}',t='inlineStr')
                    ET.SubElement(ET.SubElement(cell,'is'),'t').text=str(v)
            z.writestr(f'xl/worksheets/sheet{i}.xml',ET.tostring(sheet))
        z.writestr('xl/workbook.xml',ET.tostring(wb));z.writestr('xl/_rels/workbook.xml.rels',ET.tostring(rels))
    # A drawn K bridge exists whether its mes is installed or not. Only an
    # active mes is allowed to turn it into an electrical edge.
    dxf=root/('closed.dxf' if closed else 'open.dxf');pairs=[(0,'SECTION'),(2,'ENTITIES')]
    for ident,sap,y in rails:
        pairs += [(0,'LINE'),(8,'E_LV_RAIL_SECTION'),(10,154000),(20,408000+y),(11,154010),(21,408000+y)]
    pairs += [(0,'LINE'),(8,'E_LV_FIELD_LOCATION'),(10,154005),(20,408010),(11,154005),(21,408014)]
    for ident,number,kind,sap,rail,code,amps,fusekind,x,y in fields:
        if (ident=='k' and not closed) or not fusekind:continue
        pairs += [(0,'INSERT'),(8,'E_LV_FUSE'),(2,'symbol'),(10,154000+x),(20,408000+y)]
    pairs += [(0,'ENDSEC'),(0,'EOF')]
    dxf.write_text('\n'.join(str(v) for pair in pairs for v in pair)+'\n')
    return str(xml),str(excel),str(dxf)

def pair(kind, layer='', **values):
    tags=[(0,kind)]
    if layer:tags.append((8,layer))
    tags.extend((int(k[1:]),v) for k,v in values.items())
    return ''.join(f'{k}\n{v}\n' for k,v in tags)

class RetentionSchemaTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.stations = [
            {"Station": "001.001", "trafo_sap_structure_indicator": "MS-000001-T01"},
            {"Station": "002.001", "trafo_sap_structure_indicator": "MS-000002-T01"},
        ]

    def test_existing_retention_paths_still_use_xml_excel_and_dxf(self):
        from ls_netontwerp_wizard.retention_schema import build_retention_schema
        from ls_netontwerp_wizard.schema_linking import build_mapping, file_digest
        paths = fixture(self.root)
        plain = build_mapping(*paths[:2])
        checked = build_mapping(*paths)
        self.assertEqual(plain["groups"], checked["groups"])
        self.assertEqual(len(checked["corrected_rails"]), 2)
        evidence = build_retention_schema(*paths, self.stations)
        self.assertEqual(evidence["paths"]["001.001|SMG3"], ["SMG1", "SMG3"])
        self.assertEqual(evidence["paths"]["002.001|SMG4"], ["SMG2", "SMG4"])
        self.assertEqual(evidence["files"], {str(Path(p).resolve()): file_digest(p) for p in paths})

    def test_closed_coupling_does_not_invent_unique_retention_paths(self):
        from ls_netontwerp_wizard.retention_schema import build_retention_schema
        from ls_netontwerp_wizard.schema_linking import build_mapping
        paths = fixture(self.root, closed=True)
        mapping = build_mapping(*paths)
        self.assertEqual(mapping["groups"]["SMG3"]["stations"], ["MS-000001", "MS-000002"])
        self.assertEqual(mapping["groups"]["SMG4"]["stations"], ["MS-000001", "MS-000002"])
        evidence = build_retention_schema(*paths, self.stations)
        self.assertFalse(any(key.endswith(("|SMG3", "|SMG4")) for key in evidence["paths"]))

    def test_physical_field_number_validation_remains_conservative(self):
        from ls_netontwerp_wizard.schema_dxf import physical_field_numbers
        from ls_netontwerp_wizard.schema_linking import build_mapping
        paths = fixture(self.root, extra_fields=[
            ("a2", "2", "Kabelveld", "MS-000001-L01-VE02", "ra", "SMG5", 0, "", 3, 0),
        ])
        dxf = Path(paths[2])
        extra = (pair("INSERT", "E_LV_FIELD_LOCATION", c2="FIELD", c10=154001, c20=408000)
                 + pair("TEXT", "E_LV_FIELD_LOCATION", c1="2", c10=154002.2,
                        c20=407999.1, c40=.789474, c50=0))
        raw = dxf.read_text().replace("0\nENDSEC\n0\nEOF", extra + "0\nENDSEC\n0\nEOF")
        dxf.write_text(raw)
        self.assertEqual(physical_field_numbers(str(dxf))[0][1], "2")
        corrected = build_mapping(*paths)
        self.assertEqual(corrected["counts"]["corrected_fields"], 1)
        self.assertEqual(corrected["groups"]["SMG5"]["stations"], ["MS-000001"])
        self.assertEqual(corrected["groups"]["SMG1"]["stations"], [])
        dxf.write_text(raw.replace("154002.2", "154003.2"))
        self.assertEqual(physical_field_numbers(str(dxf)), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
