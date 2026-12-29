from io import BytesIO
from pathlib import Path
from subprocess import TimeoutExpired
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

from biz_report_kit.kit.raster import svg_to_png

SVG = '<svg width="100" height="50" viewBox="0 0 100 50"><title>Chart</title></svg>'


def check_package(case, data, brand, title):
    with ZipFile(BytesIO(data)) as parts:
        case.assertIsNone(parts.testzip())
        for path in parts.namelist():
            part = parts.read(path)
            case.assertNotIn(b'odoo', part.lower(), path)
            case.assertNotIn(b'{{fig:', part, path)
            if path.endswith('.xlsx'):
                check_package(case, part, brand, '')
        props = parts.read('docProps/core.xml')
        case.assertIn(title.encode(), props)
        case.assertIn(brand.encode(), props)
        case.assertIn(b'2026-07-01T08:00:00Z', props)
        case.assertIn(brand.encode(), parts.read('docProps/app.xml'))


class Raster(unittest.TestCase):
    def test_missing(self):
        with patch('shutil.which', return_value=None):
            data, real = svg_to_png(SVG, 150)
        self.assertFalse(real)
        self.assertEqual(Image.open(BytesIO(data)).size, (300, 150))

    def test_scale(self):
        with patch('shutil.which', return_value=None):
            data, _ = svg_to_png(SVG, 100, 3)
        self.assertEqual(Image.open(BytesIO(data)).size, (300, 150))

    def test_invocation_and_cleanup(self):
        def run(args, **opts):
            self.assertIsInstance(args, list)
            self.assertNotIn('--transparent', args)
            self.assertIn('--disable-javascript', args)
            self.assertEqual(args[args.index('--format')+1], 'png')
            self.assertEqual(args[args.index('--quality')+1], '100')
            self.assertEqual(args[args.index('--width')+1], '400')
            self.assertGreater(opts['timeout'], 0)
            self.assertFalse(opts.get('shell'))
            self.page = Path(args[-2])
            self.assertIn(SVG, self.page.read_text())
            self.assertIn('margin:0', self.page.read_text())
            Image.new('RGB', (400, 200), 'white').save(args[-1])
        with patch('shutil.which', return_value='wkhtmltoimage'), patch('subprocess.run', run):
            data, real = svg_to_png(SVG, 200)
        self.assertTrue(real)
        self.assertFalse(self.page.parent.exists())
        self.assertEqual(Image.open(BytesIO(data)).size, (400, 200))

    def test_timeout(self):
        with patch('shutil.which', return_value='wkhtmltoimage'), patch(
                'subprocess.run', side_effect=TimeoutExpired('wkhtmltoimage', 20)) as run:
            self.assertFalse(svg_to_png(SVG, 100)[1])
        self.assertFalse(Path(run.call_args.args[0][-1]).parent.exists())

    def test_invalid_image(self):
        def run(args, **opts):
            Path(args[-1]).write_bytes(b'broken')
        with patch('shutil.which', return_value='wkhtmltoimage'), patch('subprocess.run', run):
            self.assertFalse(svg_to_png(SVG, 100)[1])
