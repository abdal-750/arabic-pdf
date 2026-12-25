# arabic-pdf

Turns Arabic PDFs into clean Markdown.

Most PDF readers return Arabic reversed, with broken letters, because a PDF stores Arabic as drawn glyphs from left to right. This script reads the glyphs and their positions, then puts every line back in reading order.

![A sample page with a paragraph, two columns and a table](docs/example.png)

First line of that page's text:

| Reader | Result |
| --- | --- |
| pdfminer, plain | `ﺞﻣﺎﻧﺮﺑ ﻲﻓ راوﺰﻟا ﻦﻣ %80 كرﺎﺷ .بﺎﺘﻛ 12,500 مﻮﻴﻟا ﺎﻬﻴﻓو ،1998 مﺎﻋ ً لوأ ﺔﺒﺘﻜﻤﻟا ﺖﺤﺘ ُﻓ` |
| arabic-pdf | `فُتحت المكتبة أولاً عام 1998، وفيها اليوم 12,500 كتاب. شارك 80% من الزوار في برنامج` |

The two columns come out one after the other, and the table comes out as a Markdown table:

```
| القاعة | المقاعد | السعر |
| --- | --- | --- |
| قاعة القراءة | 45 | مجاناً |
| قاعة الرسم (B2) | 20 | 15$ |
```

## Use

```
pip install -r requirements.txt
python arabic_pdf.py in.pdf out.md
```

Leave out `out.md` to print the result. From Python, `from arabic_pdf import pdf_pages` gives one list of Markdown lines per page.

## What it handles

- Letter order, joined letters (لا) and diacritics (تشكيل, تنوين)
- Numbers, dates, percentages, currency, Latin names and brackets inside Arabic lines
- Tables, with or without drawn borders, with the right-hand column first
- Side-by-side columns, read one at a time
- Left-to-right lines in an Arabic page, sideways text, and bold text that the PDF draws twice

It prints a warning when a page has no text, or when the PDF does not say which letters some glyphs stand for.

## Limits

- Scanned pages and text inside images need OCR first. This reads real text only.
- A number next to a Latin name can swap places with it. Inside Arabic, `12 York` and `York 12` look the same on the page, and the PDF does not say which was typed.
- A table without borders is read as columns if every cell holds a long text. Two-part lines of classical poetry are read as columns too.
- A table that continues on the next page becomes two tables.
- Headings and bold text are not marked.
- PDFs saved by Microsoft Word itself have not been tested. A Word file converted by another program (WordCraft) gave 28 of 30 lines and table rows; the other two had brackets next to Latin words.

## Tests

All test text is made up. The tests print it to PDF with Chrome, read it back and compare.

```
python tests/make_fixtures.py        # makes the test PDFs, in four Windows fonts
python tests/test_arabic_pdf.py -v   # lines, tables and columns, compared exactly
python tests/fuzz.py 7 Tahoma        # 150 random lines: any seed, any font
python tools/coverage.py your.pdf    # did any letters go missing?
```

In the last fuzz run (seeds 101 to 106, six fonts, not used while writing the code), 852 of 900 lines came back exactly as typed and 1 was wrong. The other 47 look the same on the page as what was typed, so the PDF cannot tell them apart. These are single lines printed by Chrome; expect more mistakes in PDFs with complex layouts or from other programs. Set the `CHROME` environment variable if Chrome is not found.

## Licence

MIT
