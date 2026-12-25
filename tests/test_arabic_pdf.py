"""Compare each fixture with the text it was printed from. usage: python tests/test_arabic_pdf.py [-v]"""
import json
import pathlib
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from arabic_pdf import pdf_pages


def norm(s): return unicodedata.normalize("NFC", s)


def check(pdf):
    want = json.loads((HERE / "expected.json").read_text(encoding="utf8"))
    lines = [norm(l) for l in want["lines"] + ["| " + " | ".join(r) + " |" for r in want["tables"]]]
    got = [norm(l) for page in pdf_pages(pdf) for l in page if l and "| --- |" not in l]
    flat = " ".join(got)
    missing = [l for l in lines if l not in got]
    wraps = flat.count(norm(want["wrap"]))
    at = [flat.find(norm(c)) for c in want["columns"]]
    columns = at[0] >= 0 and at == sorted(at)
    print(f"{pdf.stem}: {len(lines) - len(missing)}/{len(lines)} lines and table rows, wrapped paragraph {wraps}/{want['wraps']}, columns {'ok' if columns else 'MIXED'}", flush=True)
    if "-v" in sys.argv and missing: print("  missing:", *missing, "  extra:", *[g for g in got if g not in lines], sep="\n   ", flush=True)
    return bool(missing) or wraps != want["wraps"] or not columns


if __name__ == "__main__":
    pdfs = sorted(HERE.glob("*.pdf"))
    if not pdfs: sys.exit("no fixtures: run tests/make_fixtures.py first")
    with ProcessPoolExecutor(2) as pool: sys.exit(any(list(pool.map(check, pdfs))))
