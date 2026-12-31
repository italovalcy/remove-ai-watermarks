import json
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.academic_pdf import extract

ROOT = Path(__file__).resolve().parents[1]


def generate(path, pages):
    # Small real PDF fixture, with content streams in arbitrary drawing order.
    objects = ['<< /Type /Catalog /Pages 2 0 R >>', '',
               '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    kids = []
    for rows in pages:
        kids.append(f'{len(objects)+1} 0 R')
        stream = ''.join(f'BT /F1 10 Tf {x} {y} Td ({s}) Tj ET\n' for x,y,s in rows)
        objects += ['<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] '
                    f'/Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)+2} 0 R >>',
                    f'<< /Length {len(stream)} >>\nstream\n{stream}endstream']
    objects[1] = f'<< /Type /Pages /Count {len(kids)} /Kids [{" ".join(kids)}] >>'
    pdf = '%PDF-1.4\n'
    offsets = []
    for i,obj in enumerate(objects,1):
        offsets.append(len(pdf))
        pdf += f'{i} 0 obj\n{obj}\nendobj\n'
    pos = len(pdf)
    pdf += f'xref\n0 {len(objects)+1}\n0000000000 65535 f \n'
    pdf += ''.join(f'{n:010d} 00000 n \n' for n in offsets)
    pdf += f'trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n'
    path.write_bytes(pdf.encode('cp1252'))


class PopplerOutput(unittest.TestCase):
    @patch('scripts.academic_pdf.subprocess.run')
    def test_invalid_xml_glyph(self, run):
        lines = ['I. I NTRODUCTION', 'A rede\x02local funciona.', 'R EFERENCES', 'Ignore me.']
        body = ''.join(f'<line xMin="40" yMin="{100+i*20}" xMax="200"><word>{s}</word></line>'
                       for i,s in enumerate(lines))
        run.return_value.returncode = 0
        run.return_value.stdout = f'<doc><page width="600" height="800"><block>{body}</block></page></doc>'.encode()
        text, report = extract(Path('fixture.pdf'))
        self.assertIn('A rede local funciona.', text)
        self.assertNotIn('Ignore me', text)
        self.assertEqual(report['sections'], ['introduction'])
        self.assertIn('Replaced 1', report['warnings'][0])
        run.return_value.stdout = b'<doc><broken></doc>'
        with self.assertRaisesRegex(ValueError, 'malformed layout'):
            extract(Path('fixture.pdf'))


@unittest.skipUnless(shutil.which('pdftotext'), 'Poppler optional')
class PDF(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'paper.PDF'

    def test_columns(self):
        generate(self.path, [[(320,690,'Right column last.'),(40,700,'I. INTRODUCTION'),
                              (40,660,'Left column first.'),(320,620,'REFERENCES'),
                              (320,600,'Unwanted citation.')]])
        text,_ = extract(self.path)
        self.assertLess(text.index('Left'),text.index('Right'))
        self.assertNotIn('Unwanted',text)

    def test_selection(self):
        generate(self.path, [[(40,760,'Private Authors'),(40,700,'Resumo: Texto inicial.'),
                              (40,650,'1. Introdução'),(40,630,'Uma rede local.'),
                              (40,550,'2. Discussão'),(40,520,'Outro texto aqui.')]])
        self.path.with_suffix('.json').write_text(json.dumps(dict(include_sections=['Introdução'])))
        cmd = [sys.executable,str(ROOT/'scripts/review.py'),'learn-style','--input',
               str(self.path.parent),'--corpus-dir',str(self.path.parent/'out')]
        out = json.loads(subprocess.check_output(cmd))
        self.assertEqual(out['mean_words'],3)
        self.assertEqual(out['pdf_imports'][0]['sections'],['introdução'])
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)

    def test_headers_and_subsections(self):
        header = (40,775,'Journal of Testing')
        generate(self.path, [[header, (40,710,'I. INTRODUCTION'), (40,670,'First paragraph.'),
                              (40,610,'A. Background'), (40,580,'Other author.')],
                             [header, (40,710,'B. Design'), (40,670,'Second paragraph.'),
                              (40,600,'II. RESULTS'), (40,550,'Not selected.')]])
        side = self.path.with_suffix('.json')
        side.write_text(json.dumps(dict(include_sections=['Introduction'],exclude_sections=['Background'])))
        text,_ = extract(self.path)
        for phrase in ['Journal','Other author','Not selected']:
            self.assertNotIn(phrase, text)
        self.assertIn('Second paragraph.', text)
        side.write_text('{"include_sections":["Missing"]}')
        with self.assertRaisesRegex(ValueError, 'missing'):
            extract(self.path)

    def test_mixed_pages(self):
        generate(self.path, [[(40,700,'Resumo: Texto inicial.')], [],
                             [(40,670,'Outra pagina com texto.')], []])
        text, report = extract(self.path)
        self.assertIn('Texto inicial.', text)
        self.assertIn('Outra pagina', text)
        self.assertIn('2, 4', report['warnings'][0])
        generate(self.path, [[], []])
        with self.assertRaisesRegex(ValueError, 'no extractable text'):
            extract(self.path)

    def test_invalid(self):
        for rows in [[],[(40,600,'Unstructured paper')]]:
            generate(self.path,[rows])
            with self.assertRaises(ValueError):
                extract(self.path)
        self.path.write_bytes(b'broken')
        with self.assertRaises(ValueError):
            extract(self.path)
