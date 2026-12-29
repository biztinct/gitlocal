"""Turn the kit's own SVG into an opaque PNG. Never load external resources."""
from io import BytesIO
import logging
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from PIL import Image, ImageDraw

_logger = logging.getLogger(__name__)


def svg_to_png(svg, width_px, scale=2):
    root = ElementTree.fromstring(svg)
    view = root.get('viewBox')
    if view:
        w, h = map(float, view.split()[-2:])
    else:
        w, h = (float(root.get(key, '1').removesuffix('px')) for key in ('width', 'height'))
    width = round(width_px * scale)
    height = max(1, round(width * h / w))
    binary = shutil.which('wkhtmltoimage')
    if binary:
        with TemporaryDirectory() as directory:
            page, result = Path(directory) / 'chart.html', Path(directory) / 'chart.png'
            page.write_text('<!doctype html><meta charset="utf-8"><style>'
                            'html,body{margin:0;background:white}svg{display:block;'
                            f'width:{width}px;height:{height}px}}</style>' + svg, encoding='utf8')
            try:
                subprocess.run([binary, '--quiet', '--disable-javascript', '--disable-local-file-access',
                                '--disable-smart-width', '--format', 'png', '--width', str(width),
                                '--height', str(height), '--quality', '100', str(page), str(result)],
                               check=True, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                data = result.read_bytes()
                with Image.open(BytesIO(data), formats=('PNG',)) as image:
                    image.verify()
                with Image.open(BytesIO(data), formats=('PNG',)) as image:
                    image.load()
                return data, True
            except (OSError, subprocess.SubprocessError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
                # Do not include the command, paths, output or any report data.
                _logger.warning('Chart conversion failed (%s).', type(exc).__name__)
    else:
        _logger.warning('Chart conversion unavailable (wkhtmltoimage missing).')
    # A neutral missing-picture icon avoids suggesting made-up chart values.
    image = Image.new('RGB', (width, height), '#f8fafc')
    pen = ImageDraw.Draw(image)
    x, y, size = width // 2, height // 2, min(width, height) // 7
    pen.rectangle((x-size, y-size, x+size, y+size), outline='#64748b', width=3)
    pen.line((x-size, y+size, x+size, y-size), fill='#64748b', width=3)
    out = BytesIO()
    image.save(out, 'PNG')
    return out.getvalue(), False
