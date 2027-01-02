from io import BytesIO
from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

from biz_report_kit.kit.raster import svg_to_png

SVG = '<svg width="100" height="50" viewBox="0 0 100 50"><title>Chart</title></svg>'


def sample_png(svg, width):
    """A successful in-memory converter for testing picture placement on any platform."""
    out = BytesIO()
    Image.new('RGB', (2*width, width), 'white').save(out, 'PNG')
    return out.getvalue(), True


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
            with self.assertLogs('biz_report_kit.kit.raster', level='WARNING') as log:
                self.assertFalse(svg_to_png(SVG, 100)[1])
            self.assertEqual(len(log.output), 1)
        self.assertFalse(Path(run.call_args.args[0][-1]).parent.exists())

    def test_invalid_image(self):
        def run(args, **opts):
            Path(args[-1]).write_bytes(b'broken')
        with patch('shutil.which', return_value='wkhtmltoimage'), patch('subprocess.run', run):
            with self.assertLogs('biz_report_kit.kit.raster', level='WARNING') as log:
                self.assertFalse(svg_to_png(SVG, 100)[1])
            self.assertEqual(len(log.output), 1)

    def test_nonzero_exit_private_warning(self):
        from biz_report_kit.kit.demo import demo_report
        from biz_report_kit.kit.xlsx import to_xlsx
        doc = demo_report()
        chart = next(b for b in doc['blocks'] if b.get('chart') == 'waterfall')
        doc['blocks'] = [chart] * 60
        error = CalledProcessError(1, chart['title'], stderr=doc['meta']['title'])
        with patch('shutil.which', return_value='wkhtmltoimage'), patch(
                'subprocess.run', side_effect=error) as run:
            for attempt in range(2):
                with self.assertLogs('biz_report_kit.kit.raster', level='WARNING') as log:
                    to_xlsx(doc)
                self.assertEqual(run.call_count, attempt + 1)
                self.assertEqual(len(log.output), 1)
                self.assertNotIn(chart['title'], log.output[0])
                self.assertNotIn(doc['meta']['title'], log.output[0])

    def test_missing_binary_warns_once_per_export(self):
        from biz_report_kit.kit.demo import demo_deck
        from biz_report_kit.kit.xlsx import to_xlsx
        with patch('shutil.which', return_value=None) as which:
            with self.assertLogs('biz_report_kit.kit.raster', level='WARNING') as log:
                to_xlsx(demo_deck())
        which.assert_called_once_with('wkhtmltoimage')
        self.assertEqual(len(log.output), 1)
        self.assertIn('wkhtmltoimage', log.output[0])
