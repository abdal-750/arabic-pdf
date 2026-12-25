"""Make docs/example.png and print what two readers get from the same page. All text is made up."""
import pathlib
import sys
import tempfile

import pypdfium2

HERE = pathlib.Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "tests")]
from arabic_pdf import pdf_pages
from chrome import print_pdf

PAGE = """<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>@page{size:170mm 118mm;margin:9mm}body{font:12pt 'Segoe UI';line-height:1.6}
h2{margin:0 0 4pt}p{margin:0 0 8pt}.two{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-bottom:10pt}table{border-collapse:collapse;width:100%}td{border:1px solid #888;padding:3px 8px}</style>
<h2>مكتبة النور (Al Noor)</h2>
<p>فُتحت المكتبة أولاً عام 1998، وفيها اليوم 12,500 كتاب. شارك 80% من الزوار في برنامج Open Studio.</p>
<div class=two><div>عن الحديقة: زرع الأهالي أشجار الليمون قبل سنوات، واليوم يلعب الأطفال في ظلها كل مساء.</div>
<div>عن المقهى: يقدّم الشاي والقهوة للزوار، ويغلق أبوابه عند 10:30 مساءً ما عدا يوم الجمعة.</div></div>
<table><tr><td>القاعة</td><td>المقاعد</td><td>السعر</td></tr><tr><td>قاعة القراءة</td><td>45</td><td>مجاناً</td></tr><tr><td>قاعة الرسم (B2)</td><td>20</td><td>15$</td></tr></table>"""

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    pdf = f"{t}/example.pdf"
    print_pdf(PAGE, pdf)
    doc = pypdfium2.PdfDocument(pdf)
    doc[0].render(scale=1.8).to_pil().save(HERE / "example.png")
    doc.close()
    from pdfminer.high_level import extract_text
    print("--- pdfminer, plain\n" + extract_text(pdf).strip())
    print("--- arabic_pdf\n" + "\n".join(l for page in pdf_pages(pdf) for l in page))
