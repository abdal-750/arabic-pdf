"""Letters found by pdfium vs by arabic_pdf, per page: a gap means text was dropped. usage: python tools/coverage.py a.pdf ..."""
import pathlib, sys, unicodedata, logging
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent)); logging.disable(logging.WARNING)
def count(s): return sum(unicodedata.category(c)[0] in "LN" for c in unicodedata.normalize("NFKC", s))
def check(path):
    import pypdfium2
    from arabic_pdf import pdf_pages
    doc = pypdfium2.PdfDocument(path); rows = []
    for n, lines in enumerate(pdf_pages(path)):
        a = count(doc[n].get_textpage().get_text_range()); b = count(" ".join(l for l in lines if "| --- |" not in l))
        imgs = sum(o.type == 3 for o in doc[n].get_objects())
        rows.append(f"p{n+1} pdfium {a} ours {b} images {imgs}" + ("  <-- GAP" if a - b > max(3, .01 * a) else ""))
    return pathlib.Path(path).stem + "\n  " + "\n  ".join(rows)
if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex: print(*ex.map(check, sys.argv[1:]), sep="\n")
