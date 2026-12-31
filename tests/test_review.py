import tempfile
import unittest
from pathlib import Path
from scripts import review as r


class Review(unittest.TestCase):
    def test_unicode(self):
        self.assertEqual(r.clean('a \u200bb\ufeff c'), 'a b c')
        self.assertEqual(len(list(r.audit('Nesse contexto \u200d'))), 2)

    def test_preserve(self):
        for s in ['👩‍💻 a\u200bb', '\ufeffOlá\r\n', 'x\u00a0y', 'a \u200c b',
                  '~~~py\nx \u200by\n~~~', '.. code:: sh\n\n   x \u200by',
                  '$$\nx \u200by\n$$', '\\begin{align}\nx \u200by\n\\end{align}']:
            with self.subTest(s=s):
                self.assertEqual(r.clean(s), s)

    def test_changes(self):
        for s,t in [('IP 10.0.0.1','IP 10.0.0.2'), ('pode','deve'),
                    ('BGP','OSPF'), ('# Title','# New'), ('a\r\n','a\n')]:
            self.assertTrue(r.validate(s,t))
        self.assertFalse(r.validate('It is worth noting that BGP may fail.', 'BGP may fail.'))

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder:
            for ext in r.FORMATS:
                path = Path(folder)/('sample'+ext)
                r.save(path,'Um teste. Outro.\r\n')
                self.assertEqual(r.measure([path])['mean_words'], 1.5)
                self.assertRaises(FileExistsError, r.save, path, 'new')
                self.assertTrue(r.read(path).endswith('\r\n'))
