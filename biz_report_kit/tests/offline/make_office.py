"""Build the four fictional sample reports in each available Office format."""
from pathlib import Path
import sys

if __name__ == '__main__' and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from biz_report_kit.kit.demo import demo_deck, demo_gallery, demo_one_page, demo_report
from biz_report_kit.kit.docx import to_docx
from biz_report_kit.kit.pptx import to_pptx
from biz_report_kit.kit.xlsx import to_xlsx

DEMOS = (demo_report, demo_one_page, demo_deck, demo_gallery)


def save_demos():
    out = Path(__file__).with_name('out')
    out.mkdir(exist_ok=True)
    for demo in DEMOS:
        for ext, writer in [('xlsx', to_xlsx), ('docx', to_docx), ('pptx', to_pptx)]:
            path = out / f'{demo.__name__}.{ext}'
            path.write_bytes(writer(demo()))
            print(path.name)


if __name__ == '__main__':
    save_demos()
