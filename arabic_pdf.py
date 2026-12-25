"""Arabic PDF to Markdown. usage: python arabic_pdf.py in.pdf [out.md]

PDFs store Arabic as drawn glyphs, left to right, so plain extraction returns it reversed.
This reads the real glyphs with pdfminer, then puts each line back in reading order.
Text layer only: scanned PDFs need OCR.
"""
import logging
import re
import sys
import unicodedata

import pdfplumber
from pdfminer.converter import PDFLayoutAnalyzer
from pdfminer.layout import LTChar
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.utils import decode_text

MIRROR = str.maketrans("()[]{}«»<>", ")(][}{»«><")
OPEN, CLOSE = "([{«", ")]}»"
STOPS = ".,:;،؛؟?!"


# ---------------------------------------------------------------- glyphs

class Unit:
    """One glyph, or several that the PDF says form one piece of text (ActualText)."""
    def __init__(self, text, x0, x1, y, size):
        self.text, self.x0, self.x1, self.y, self.size = text, x0, x1, y, size
        self.mid = (x0 + x1) / 2


def clean(text):
    out = ""
    for c in text:
        if unicodedata.category(c) in ("Cf", "Cc"): continue
        if "\ufe70" <= c <= "\ufe7f": c = unicodedata.normalize("NFKC", c)[1:]  # a mark drawn on a space or a stretch line
        elif "\ufb00" <= c <= "\ufdff" or "\ufe80" <= c <= "\ufeff": c = unicodedata.normalize("NFKC", c)  # ﻼ to لا
        out += " " if c.isspace() else c
    return out


class Glyphs(PDFLayoutAnalyzer):
    def __init__(self, rsrc):
        super().__init__(rsrc, laparams=None)
        self.tags, self.units, self.turned, self.unreadable = [], [], [], 0

    def begin_tag(self, tag, props=None):
        actual = props.get("ActualText") if isinstance(props, dict) else None
        self.tags.append(None if actual is None else [decode_text(actual), []])

    def end_tag(self):
        span = self.tags.pop() if self.tags else None
        if span and span[1]:
            wide = max(span[1], key=lambda c: abs(c.adv))  # the letter, not its mark
            # only the mark of a letter: it spilled over from the first line of the next page
            if kind(clean(span[0])) == "R" and all(kind(c.get_text()) == "M" and c.x1 - c.x0 < 0.01 for c in span[1]): return
            self.add(span[0], span[1], wide)

    def render_char(self, *args, **kwargs):
        advance = super().render_char(*args, **kwargs)
        char = self.cur_item._objs[-1]
        if isinstance(char, LTChar):
            span = next((t for t in reversed(self.tags) if t), None)
            if span: span[1].append(char)
            elif char.get_text().startswith("(cid:"): self.unreadable += 1
            else: self.add(char.get_text(), [char], char)
        return advance

    def add(self, text, chars, main):
        text = clean(text)
        if not text: return
        lo, hi = min(c.x0 for c in chars), max(c.x1 for c in chars)
        across, up, x, y = main.matrix[0], main.matrix[1], main.matrix[4], main.matrix[5]
        if abs(up) <= abs(across): self.units.append(Unit(text, lo, hi, y, main.size)); return
        lo, hi = min(c.y0 for c in chars), max(c.y1 for c in chars)  # sideways text: turn it upright, read it after the page
        size = main.x1 - main.x0
        self.turned.append(Unit(text, lo, hi, -x, size) if up > 0 else Unit(text, -hi, -lo, x, size))


def kind(text):
    """R Arabic, L Latin, N digits, A Arabic digits, M a diacritic, - anything else."""
    for c in text:
        b = unicodedata.bidirectional(c)
        if b in ("R", "AL"): return "R"
        if b == "L": return "L"
        if b == "EN": return "N"
        if b == "AN": return "A"
    return "M" if text and all(unicodedata.category(c) == "Mn" for c in text) else "-"


def tidy(units):
    """Drop letters drawn twice (fake bold) and put each loose diacritic on its letter."""
    seen, out, marks = {}, [], []
    for u in units:
        key = (u.text, round(u.y / 2))
        if any(abs(x - u.x0) < 0.08 * u.size for x in seen.get(key, ())): continue
        seen.setdefault(key, []).append(u.x0)
        if kind(u.text) == "M": marks.append((u, len(out)))
        else: out.append(u)
    for m, i in marks:
        def fits(b): return kind(b.text) == "R" and abs(b.y - m.y) < 1.2 * b.size and b.x0 - 0.35 * b.size <= m.mid <= b.x1 + 0.35 * b.size
        before, after = out[i - 1:i], out[i:i + 1]
        # drawn left to right, a mark comes just before its letter; drawn right to left, just after it
        near = after + before if before and after and before[0].x0 < after[0].x0 else before + after
        host = next((b for b in near if fits(b)), None) or min(filter(fits, out), key=lambda b: abs(b.mid - m.mid), default=None)
        if host: host.text += m.text
        else: out.append(m)
    return out


# ---------------------------------------------------------------- one line

NUMBER = re.compile(r"[NA]+(?:c[NA]+)*")   # after Arabic, only . , : / hold a number together
FIRST = re.compile(r"N+(?:[cs]N+)*e*")     # with no letter before it, - and + do too, and signs such as % stick


def right_to_left(texts, kinds, mirrored):
    """Read a drawn line from the right, but keep Latin runs and numbers left to right."""
    code = "".join("c" if t in (".", ",", ":", "/") else "s" if t in ("-", "+") else "e" if t in ("$", "€", "£", "%", "°") else k
                   for t, k in zip(texts, kinds))
    blocks, i = {}, 0  # end: start
    while i < len(kinds):
        if kinds[i] not in "LNA": i += 1; continue
        start, zone = i, i + len(re.match("[^RA]*", kinds[i:])[0])  # the zone runs up to the next Arabic
        latin = kinds.find("L", i, zone)
        before = re.search("[RL]", kinds[i:])  # the letter read before this number decides how it was drawn
        if latin >= 0 or before and before[0] == "L" and kinds[i] == "N":
            if start and texts[start - 1] in ("$", "€", "£", "#") and not re.match("[Nc]*L", code[i:]): start -= 1
            i = latin_end(texts, kinds, code, i, zone, mirrored)
            # some programs draw these the way they are typed: C++ and #3A7BD5
            if texts[i:i + 2] == ["+", "+"]: i += 2
            if start and texts[start - 1] == "#" and re.fullmatch("[0-9A-Fa-f]{6}", "".join(texts[start:i])): start -= 1
        elif before or kinds[i] == "A": i += NUMBER.match(code[i:]).end()
        else:
            if start and texts[start - 1] in ("$", "€", "£", "#") and start - 1 not in blocks: start -= 1
            i += FIRST.match(code[i:]).end()
        blocks[i] = start
    out, end = [], len(texts)
    while end:
        start = blocks.get(end, end - 1)
        piece = texts[start:end]
        if end not in blocks and mirrored: piece = [t.translate(MIRROR) for t in piece]
        out += piece
        end = start
    return out


def latin_end(texts, kinds, code, start, zone, mirrored):
    """Where a left-to-right run ends: it takes in later Latin words, numbers and whole brackets."""
    end, late = start + 1, False
    while end < zone:
        if kinds[end - 1] == "N" and code[end] == "e": end += 1; continue
        inside = "".join(texts[start:end])
        nxt = next((j for j in range(end, zone) if kinds[j] in "LN"), None)
        near = next((j for j in range(end, nxt or zone) if texts[j] in list("()[]{}")), None)
        if near is not None and texts[near] in CLOSE and inside.count(OPEN[CLOSE.index(texts[near])]) > inside.count(texts[near]): end = near + 1; continue
        if nxt is None: break
        gap = "".join(texts[end:nxt])
        # a number is only drawn left of a Latin word when another Latin word, in brackets, was read before it
        late = late or not re.search("[^N]", kinds[start:end].replace("-", "")) and gap.strip(".,:/") != ""
        # stored as typed, a bracket pair read right to left looks like ]KD[ and holds only that word
        if not mirrored and re.search(r"[(\[{] +[)\]}]", gap): break
        if not mirrored and start and texts[start - 1] in (")", "]", "}") and OPEN[CLOSE.index(texts[start - 1])] in gap: break
        if late and mirrored and re.search(r"[()\[\]{}]", gap): break
        if kinds[nxt] == "N" and re.search(r" [%s]$" % re.escape(STOPS), gap): break  # "KD .2026" on the page is a sentence end, read "2026. KD"
        if kinds[nxt] == "N" and re.match(" .*[%°]$", gap): break     # "KD %45" on the page is read "45% KD"
        if re.search(r"[()\[\]{}]", gap) and not closes(inside, gap, "".join(texts[nxt:zone])): break
        if kinds[nxt] == "N" and gap:
            glued = re.match("N+R", kinds[nxt:])  # م² or و5: the number belongs to the Arabic word it touches
            if glued or start and texts[start - 1] + gap[0] in ('""', "«»"): break  # "KD" 12: the quotes hold only the word
        end = nxt + 1
    return end


def closes(before, gap, after):
    """True if each bracket in gap has its partner before, in or after it."""
    stack = []
    for n, c in enumerate(before + gap + after):
        if c in "([{": stack.append((c, len(before) <= n < len(before + gap)))
        elif c in ")]}":
            if stack and OPEN.index(stack[-1][0]) == CLOSE.index(c): stack.pop()
            elif n < len(before + gap): return False
    return not any(in_gap for _, in_gap in stack)


def line_text(units, mirrored, page_rtl=True, side=""):
    """Text of one line. side is the margin a short line sits against: left, right, or unknown."""
    items = []
    for u in sorted(units, key=lambda u: u.mid):  # a visible gap without a space glyph is still a space
        if items and u.x0 - items[-1].x1 > 0.15 * u.size and u.text != " " and items[-1].text != " ":
            items.append(Unit(" ", items[-1].x1, u.x0, u.y, u.size))
        items.append(u)
    while items and items[0].text == " ": items.pop(0)
    while items and items[-1].text == " ": items.pop()
    if not items: return ""
    texts = [u.text for u in items]
    kinds = "".join(kind(t) for t in texts)
    if not re.search("[RL]", kinds) and re.fullmatch(r"\W*[\d.,]+\W*[-–]\W*[\d.,]+\W*", "".join(texts)):
        low, high = (float(n.replace(",", "") or 0) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", "".join(texts))[:2])
        if low < high: return "".join(texts)  # a range on its own, such as $5–50, runs from low to high
    # a sentence never starts with a full stop or comma, so one at an edge shows which side the line ends on
    if texts[0][0] in STOPS: rtl = page_rtl or "R" in kinds
    elif texts[-1][0] in STOPS and re.search("[RL]", kinds): rtl = False
    elif side and "L" in kinds and "R" in kinds: rtl = side == "right"
    elif side == "left" and "L" in kinds: rtl = False
    elif page_rtl: rtl = kinds.count("R") * 5 >= kinds.count("L")
    else: rtl = kinds.count("R") > kinds.count("L")
    if rtl: texts = right_to_left(texts, kinds, mirrored)
    else:  # left-to-right line: only its Arabic runs are backwards
        for m in re.finditer("R(?:[RNA-]*R)?", kinds):
            a, b = m.span()
            texts[a:b] = right_to_left(texts[a:b], kinds[a:b], mirrored)
    return pair_brackets(re.sub(" +", " ", "".join(texts)).strip())


def pair_brackets(text):
    """Turn a lone ")name(" into "(name)": some fonts store brackets next to Latin the other way round."""
    chars = list(text)
    for o, c in ("()", "[]", "{}", "«»"):
        at = [i for i, ch in enumerate(chars) if ch in (o, c)]
        k = 0
        while k + 1 < len(at):
            pair = chars[at[k]] + chars[at[k + 1]]
            closes_later = k + 2 < len(at) and chars[at[k + 2]] == c
            latin = not re.search("[\u0600-\u06FF]", "".join(chars[at[k]:at[k + 1]]))
            if pair == c + o and latin and not closes_later: chars[at[k]], chars[at[k + 1]] = o, c
            k += 2 if chars[at[k]] == o and chars[at[k + 1]] == c else 1
    return "".join(chars)


# ---------------------------------------------------------------- page layout

def group_lines(units):
    lines = []
    for u in sorted(units, key=lambda u: -u.y):  # top to bottom
        if lines and lines[-1][0].y - u.y < 0.35 * max(u.size, lines[-1][0].size): lines[-1].append(u)
        else: lines.append([u])
    return lines


def lines_text(units, mirrored, page_rtl=True):
    return [t for t in (line_text(ln, mirrored, page_rtl) for ln in group_lines(units)) if t]


def segments(units, gap=1.2):
    """Cut a line where it has a gap too wide to be a space."""
    out, end = [], None
    for u in sorted((u for u in units if u.text != " "), key=lambda u: u.x0):
        if out and u.x0 - end < gap * u.size: out[-1].append(u)
        else: out.append([u])
        end = max(u.x1, end or u.x1)
    if len(out) == 2:  # a bullet or list number belongs to its text
        for mark in out:
            if len(mark) < 5 and not re.search(r"[^\W\d_]", "".join(u.text for u in mark)) and out[1][0].x0 - max(u.x1 for u in out[0]) < 4 * mark[0].size:
                return [out[0] + out[1]]
    return out


def join_bands(spans, gap):
    out = []
    for lo, hi in sorted(spans):
        if out and lo - out[-1][1] < gap: out[-1] = (out[-1][0], max(hi, out[-1][1]))
        else: out.append((lo, hi))
    return out


def visual_rows(units):
    """Lines, with side-by-side pieces that sit slightly higher or lower put on the same row."""
    rows = []
    for ln in group_lines(units):
        if rows and rows[-1][0].y - ln[0].y < 0.9 * ln[0].size:
            spans = [(min(u.x0 for u in s), max(u.x1 for u in s)) for s in segments(rows[-1])]
            a, b, gap = min(u.x0 for u in ln), max(u.x1 for u in ln), 1.2 * ln[0].size
            if all(b + gap < lo or a - gap > hi for lo, hi in spans): rows[-1] += ln; continue
        rows.append(list(ln))
    return rows


def fits(spans, bands):
    """True if no band holds two separate pieces of this row."""
    return all(sum(lo <= s[0] <= hi for s in spans) < 2 for lo, hi in bands)


def regions(units):
    """Yield (rows, bands): bands are the x ranges of side-by-side texts, or [] for ordinary lines."""
    rows = visual_rows(units)
    spans = [[(min(u.x0 for u in s), max(u.x1 for u in s)) for s in segments(r)] for r in rows]
    i = 0
    while i < len(rows):
        size = max(u.size for u in rows[i])
        bands, j, pitch = join_bands(spans[i], size), i + 1, None
        last = {n: rows[i][0].y for n in range(len(bands))}
        while len(bands) > 1 and j < len(rows) and spans[j]:
            y, step = rows[j][0].y, rows[j - 1][0].y - rows[j][0].y
            new = join_bands(bands + spans[j], 0.8 * size)
            if not fits(spans[j], new) or len(new) < len(bands) or len(new) > len(bands) and j - i > 2: break
            if step > min((3.6 if len(bands) > 2 and len(spans[j]) > 2 else 2.6) * size, 2 * (pitch or step)): break
            if len(spans[j]) == 1:  # one text is longer: go on only while its lines are evenly spaced
                n = next(n for n, b in enumerate(new) if b[0] <= spans[j][0][0] <= b[1])
                then = join_bands(new + spans[j + 1], 0.8 * size) if j + 1 < len(rows) and len(spans[j + 1]) > 1 else []
                more = len(then) >= len(bands) and fits(spans[j + 1], then) and step <= 1.15 * (pitch or step)
                if len(new) > len(bands) or not more and last[n] - y > 1.15 * (pitch or 1.6 * size): break
            pitch = min(step, pitch or step)
            bands = new
            last = {n: y if any(b[0] <= s[0] <= b[1] for s in spans[j]) else last.get(n, y) for n, b in enumerate(bands)}
            j += 1
        if sum(len(s) > 1 for s in spans[i:j]) > 1: yield rows[i:j], bands; i = j
        else: yield [rows[i]], []; i += 1


def split_bands(units, bands):
    cuts = [(a[1] + b[0]) / 2 for a, b in zip(bands, bands[1:])]
    out = [[] for _ in bands]
    for u in units: out[sum(u.mid > c for c in cuts)].append(u)
    return out


def table_rows(rows, bands, rtl):
    """Cells of a table without borders. A row that only continues a wrapped cell joins the row above."""
    steps = [a[0].y - b[0].y for a, b in zip(rows, rows[1:])]
    out = []
    for n, row in enumerate(rows):
        cells = split_bands(row, bands)[::-1 if rtl else 1]
        full = [any(u.text != " " for u in c) for c in cells]
        if out and (not full[0] or not all(full) and steps[n - 1] < 0.8 * max(steps)):
            for old, more in zip(out[-1], cells): old += more
        else: out.append(cells)
    return out


def markdown(rows):
    keep = [n for n in range(len(rows[0])) if any(r[n] for r in rows)]  # double rules leave empty columns
    md = ["| " + " | ".join(r[n].replace("|", "\\|") for n in keep) + " |" for r in rows]
    md.insert(1, "|" + " --- |" * len(keep))
    return [""] + md + [""]


def ruled_tables(page, units, mirrored, page_rtl):
    """Yield (top, rows of text, units used) for each table with drawn borders."""
    for table in page.find_tables():
        grid = list(table.rows)
        while grid and sum(map(bool, grid[0].cells)) < 2: grid.pop(0)  # a one-cell row at the edge is a frame around the table
        while grid and sum(map(bool, grid[-1].cells)) < 2: grid.pop()
        rows, used = [], set()
        for row in grid:
            rows.append([])
            for box in row.cells:
                x0, top, x1, bottom = box or (0, 0, 0, 0)
                inside = [u for u in units if x0 <= u.mid < x1 and top <= page.height - u.y < bottom]
                used.update(map(id, inside))
                rows[-1].append(" ".join(lines_text(inside, mirrored, page_rtl)))
        filled = [sum(map(bool, r)) for r in rows]
        if sum(n > 1 for n in filled) < 2 and max(filled, default=0) < 3: continue  # a shaded box, not a table
        if sum(kind(c) == "R" for r in rows for c in r) * 2 > sum(filled):
            rows = [r[::-1] for r in rows]  # Arabic tables start from the right
        yield page.height - min(r.bbox[1] for r in grid), rows, used


def page_blocks(page, units, mirrored):
    """Yield (y, Markdown lines) for one page, or for its sideways text when page is None."""
    kinds = [kind(u.text) for u in units]
    page_rtl = kinds.count("R") > kinds.count("L")
    way = -1 if page_rtl else 1
    for top, rows, used in ruled_tables(page, units, mirrored, page_rtl) if page else ():
        yield top, markdown(rows)
        units = [u for u in units if id(u) not in used]
    ink = [u for u in units if u.text != " "]
    left, right = min((u.x0 for u in ink), default=0), max((u.x1 for u in ink), default=0)

    def text(ln, left, right):
        ink = [u for u in ln if u.text != " "]
        if not ink: return ""
        room_left, room_right = min(u.x0 for u in ink) - left, right - max(u.x1 for u in ink)
        near, far = sorted((room_left, room_right))
        side = "" if far < 0.25 * (right - left) or near > 0.5 * far else "left" if room_left < room_right else "right"
        return line_text(ln, mirrored, page_rtl, side)

    for rows, bands in regions(units):
        y = rows[0][0].y
        if not bands:
            parts = segments(rows[0], 2.5)
            if len(parts) > 1: yield y, [" ".join(line_text(p, mirrored, page_rtl) for p in parts[::way])]
            else: yield y, [text(rows[0], left, right)]
            continue
        columns = split_bands([u for r in rows for u in r], bands)
        letters = [sum(u.text != " " for u in c) / max(1, len(group_lines([u for u in c if u.text != " "]))) for c in columns]
        if min(letters) >= (15 if len(bands) == 2 else 11):  # running text: one column at a time
            yield y, [text(ln, *b) for c, b in list(zip(columns, bands))[::way] for ln in group_lines(c)]
        else:
            cells = [[" ".join(lines_text(c, mirrored, page_rtl)) for c in r] for r in table_rows(rows, bands, page_rtl)]
            after = []
            while len(cells) > 2 and not any(cells[-1][1:]): after.insert(0, cells.pop()[0])  # a line of text under the table
            yield y, markdown(cells) + after


def balanced(text):
    """How many brackets open before they close, minus those that don't."""
    score = depth = 0
    for c in text:
        if c in OPEN: depth += 1
        elif c in CLOSE: score += 1 if depth > 0 else -1; depth = max(0, depth - 1)
    return score


def pdf_pages(path):
    """Yield each page as a list of Markdown lines."""
    rsrc = PDFResourceManager()
    with pdfplumber.open(path) as pdf:
        pages = []
        for page in pdf.pages:
            device = Glyphs(rsrc)
            PDFPageInterpreter(rsrc, device).process_page(page.page_obj)
            pages.append((page, tidy(device.units), tidy(device.turned)))
            if device.unreadable:
                print(f"page {page.page_number}: {device.unreadable} glyphs have no text in the PDF and were left out", file=sys.stderr)
            elif not device.units + device.turned:
                print(f"page {page.page_number}: no text found; a scanned page needs OCR", file=sys.stderr)
        # some PDFs store the bracket as drawn, some as typed: keep whichever way makes brackets match
        flip = [sum(balanced(" ".join(lines_text(us, m))) for _, *both in pages for us in both) for m in (False, True)]
        for page, *both in pages:
            lines = []
            for where, units in zip((page, None), both):
                for _, block in sorted(page_blocks(where, units, flip[1] > flip[0]), key=lambda b: -b[0]):
                    lines += [t for t in block if t or len(block) > 1]
            yield lines
            page.close()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3): sys.exit(__doc__.split("\n")[0])
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    md = "".join(f"\n<!-- page {n} -->\n" + "\n".join(lines) + "\n" for n, lines in enumerate(pdf_pages(sys.argv[1]), 1))
    if len(sys.argv) == 3: open(sys.argv[2], "w", encoding="utf8").write(md)
    else: sys.stdout.reconfigure(encoding="utf8"); print(md)
