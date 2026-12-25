"""Random lines of Arabic, Latin, numbers and brackets, printed to PDF and read back. usage: python tests/fuzz.py [seed] [font]

Some lines look the same on the page whichever way they were typed ("12 York" or "York 12" inside Arabic).
So every line that differs is printed again: if the two pages match, the PDF cannot tell them apart.
"""
import html
import pathlib
import random
import sys
import tempfile
import unicodedata

HERE = pathlib.Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import pdfplumber
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager

import arabic_pdf
from chrome import print_pdf

ARABIC = "كتاب مدرسة البحر سماء الأولاد لا إلى ولأن قلم جداً شجرة مؤلف سؤال قراءة الطبيب بيئة شيئاً زيارة ثلاثة آخر هؤلاء مُعلّم يُقال أولاً بلاغة للأطفال خلال والإجابة".split()
LATIN = "Python Blender iPhone Google Maps York Paris Linux Excel A4 USB-C node.js C++".split()
NUMBERS = "7 12 2025 1,250 3.5 45% 80% 200$ $30 12/05/2026 12-05-2026 10:30 ٣٥ ١٢٫٥ ٪٢٠ +963 #12 3–6 10-20 1/2 5° م²".split()


def random_line(r):
    def token():
        x = r.random()
        if x < .66: return r.choice(ARABIC)
        if x < .78: return " ".join(r.choice(LATIN) for _ in range(r.choice([1, 1, 2])))
        if x < .90: return r.choice(NUMBERS)
        o, c = r.choice(["()", "«»", "[]", '""'])
        return o + " ".join(r.choice([r.choice(ARABIC), r.choice(ARABIC), r.choice(LATIN), r.choice(NUMBERS)]) for _ in range(r.choice([1, 2]))) + c
    words = [token() for _ in range(r.randint(3, 9))]
    for i in range(len(words) - 1):
        if r.random() < .18: words[i] += r.choice(["،", ".", ":", "؛", "؟", " -", " –"])
    if r.random() < .5: words.append(r.choice(ARABIC) + r.choice([".", "؟", "!", "..."]))
    if r.random() < .12: words[0] = f"{r.randint(1, 19)}. " + words[0]
    return " ".join(words)


def draw(lines, font, out):
    css = f"@page{{size:A3;margin:12mm}}body{{font:12pt '{font}'}}p{{margin:5pt 0;white-space:nowrap}}"
    print_pdf(f"<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>{css}</style>" + "".join(f"<p>{html.escape(l)}</p>" for l in lines), out)
    return out


def as_drawn(path):
    rsrc, out = PDFResourceManager(), []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            device = arabic_pdf.Glyphs(rsrc)
            PDFPageInterpreter(rsrc, device).process_page(page.page_obj)
            for line in arabic_pdf.group_lines(arabic_pdf.tidy(device.units)):
                out.append("".join(u.text for u in sorted(line, key=lambda u: u.mid) if u.text != " "))
    return out


def main(seed=1, font="Arial", count=150):
    r, lines = random.Random(int(seed)), []
    while len(lines) < count:
        line = unicodedata.normalize("NFC", random_line(r))
        if any(unicodedata.bidirectional(c) == "AL" for c in line): lines.append(line)
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        got = [unicodedata.normalize("NFC", l) for page in arabic_pdf.pdf_pages(draw(lines, font, t / "a.pdf")) for l in page if l]
        if len(got) != count: sys.exit(f"seed {seed} {font}: {len(got)} lines came back, not {count}")
        differ = [(w, g) for w, g in zip(lines, got) if w != g]
        wrong = []
        if differ:
            a, b = (as_drawn(draw(side, font, t / f"{n}.pdf")) for n, side in enumerate(zip(*differ)))
            wrong = [pair for pair, x, y in zip(differ, a, b) if x != y]
    print(f"seed {seed} {font}: {count - len(differ)} exact, {len(differ) - len(wrong)} look the same on the page, {len(wrong)} wrong, of {count}")
    for w, g in wrong: print("  typed", w, "\n  read ", g)
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
