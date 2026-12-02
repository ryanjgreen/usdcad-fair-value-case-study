"""
build_docx.py: build main.docx from main.tex as a real two-column Word layout that mirrors
main.pdf (title block + shaded "Key takeaways" box across the page, then two columns with the
same figures, table and sources). Replaces the old pandoc conversion.

It understands only the LaTeX that main.tex actually uses (\\section, \\textbf, \\emph, \\src,
simple $...$ math, figure/table environments, \\newpage = column break). If you add new LaTeX
constructs to main.tex, extend inline() below.

Run (from output/note):  ../../.venv/bin/python build_docx.py
"""
import os
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
FONT = os.environ.get("NOTE_FONT", "Palatino Linotype")  # Windows/Office name of Palatino (the PDF uses TeX Gyre Pagella,
#   a Palatino clone). NOTE_FONT=Palatino builds a preview copy for Mac apps (Pages) that lack the Linotype name.
ACCENT = RGBColor(0x2B, 0x3A, 0x4A)
GREY = RGBColor(0x40, 0x40, 0x40)
BOXBG = "F1F3F5"
COL_W = Inches((8.5 - 0.65 * 2 - 0.24) / 2)   # one column, same geometry as main.tex


# ---------------------------------------------------------------------------
# LaTeX -> runs
# ---------------------------------------------------------------------------
def math(s: str) -> str:
    for a, b in [(r"\sim", "~"), (r"\times", "×"), (r"\approx", "≈"), (r"\ge", "≥"), (r"\le", "≤")]:
        s = s.replace(a, b)
    s = s.replace("-", "−").replace(" ", "")
    out = ""
    for i, ch in enumerate(s):
        if ch in "=>≥<≤":
            out += (ch + " ") if i == 0 else (" " + ch + " ")
        else:
            out += ch
    return out


def text_fix(s: str) -> str:
    s = s.replace("---", "—").replace("--", "–").replace("``", "“").replace("''", "”")
    s = s.replace("~", "\u00a0").replace(r"\,", "\u202f").replace(r"\%", "%").replace(r"\$", "$")
    s = s.replace(r"\&", "&").replace(r"\'e", "é").replace(r"\'o", "ó").replace(r"\par", "")
    s = s.replace("'", "’")
    return s


def inline(s: str, bold=False, italic=False):
    """Return a list of (text, bold, italic, superscript) runs."""
    runs, i, buf = [], 0, ""

    def flush():
        nonlocal buf
        if buf:
            runs.append((text_fix(buf), bold, italic, False))
            buf = ""

    def group(j):          # s[j] == "{" -> (content, index after closing brace)
        depth, k = 0, j
        while True:
            if s[k] == "{":
                depth += 1
            elif s[k] == "}":
                depth -= 1
                if depth == 0:
                    return s[j + 1:k], k + 1
            k += 1

    while i < len(s):
        if s.startswith(r"\textbf{", i):
            flush(); g, i = group(i + 7); runs += inline(g, True, italic)
        elif s.startswith(r"\emph{", i):
            flush(); g, i = group(i + 5); runs += inline(g, bold, True)
        elif s.startswith(r"\src{", i):
            flush(); g, i = group(i + 4); runs.append((g, bold, italic, True))
        elif s.startswith("\\$", i):       # escaped dollar sign, not math
            buf += "\\$"; i += 2
        elif s[i] == "$":
            flush(); j = s.index("$", i + 1); buf = math(s[i + 1:j]); runs.append((buf, bold, italic, False)); buf = ""; i = j + 1
        else:
            buf += s[i]; i += 1
    flush()
    return runs


def add_runs(p, runs, size=10, color=None):
    for t, b, it, sup in runs:
        r = p.add_run(t)
        r.bold, r.italic = b, it
        r.font.size = Pt(size)
        r.font.superscript = sup
        if color is not None:
            r.font.color.rgb = color
    return p


# ---------------------------------------------------------------------------
# Paragraph helpers
# ---------------------------------------------------------------------------
def fmt(p, size=10, line=12, before=0, after=0, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, keep_next=False):
    # Left-aligned (ragged right): Word's justification stretches word gaps in narrow columns.
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(line)
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.first_line_indent = Pt(9) if indent else Pt(0)
    pf.alignment = align
    pf.keep_with_next = keep_next
    pf.widow_control = True
    return p


def nohyph(p):
    e = OxmlElement("w:suppressAutoHyphens"); p._p.get_or_add_pPr().append(e)


def border(p, side="bottom", sz=6, color="2B3A4A", space=1):
    pPr = p._p.get_or_add_pPr()
    bdr = pPr.find(qn("w:pBdr"))
    if bdr is None:
        bdr = OxmlElement("w:pBdr"); pPr.append(bdr)
    e = OxmlElement(f"w:{side}")
    for k, v in {"w:val": "single", "w:sz": str(sz), "w:space": str(space), "w:color": color}.items():
        e.set(qn(k), v)
    bdr.append(e)


def cell_borders(cell, **sides):      # sides: top=12, bottom=4 ... (eighths of a point)
    tcPr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        if side in sides:
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sides[side])); e.set(qn("w:color"), "000000")
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    tcPr.append(b)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill)
    tcPr.append(s)


def cell_margins(table, top=60, bottom=60, left=110, right=110):
    tblPr = table._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for side, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); m.append(e)
    tblPr.append(m)


def caption(doc, label, text):
    p = fmt(doc.add_paragraph(), size=9.5, line=11.2, before=2, after=7, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_runs(p, [(label + " ", True, False, False)] + [(t, True, it, sup) for t, _, it, sup in inline(text)], size=9.5)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def main():
    tex = (HERE / "main.tex").read_text()
    head = tex[tex.index("\\twocolumn[{%"):tex.index("\\end{center}\\vspace{2pt}}]")]
    title = re.search(r"\\color\{accent\} (USDCAD:[^}]*)\}", head).group(1).strip()
    subtitle = re.search(r"\\itshape ([^}]*)\}", head).group(1).strip()
    byline = re.search(r"\\selectfont (Ryan Green[^}]*)\}", head).group(1)
    byline = byline.replace(r"\quad\textbar\quad", "  |  ").strip()
    bullets = re.findall(r"\\item (.*)", head)
    body = tex[tex.index("\\end{center}\\vspace{2pt}}]") + 26:tex.index("\\vspace{4pt}\n\\noindent\\begin{minipage}")]
    src_block = tex[tex.index("\\textbf{Sources.}"):tex.index("\\end{minipage}\n\\end{document}")]

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = FONT, Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    # Word: hyphenate automatically, like the LaTeX version (keeps justified columns tidy)
    s = doc.settings.element
    h = OxmlElement("w:autoHyphenation"); h.set(qn("w:val"), "true"); s.append(h)

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = Inches(0.62)
    sec.left_margin = sec.right_margin = Inches(0.65)

    # ---- title block (one column)
    p = fmt(doc.add_paragraph(), line=22, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
    nohyph(p)
    add_runs(p, [(text_fix(title), True, False, False)], size=18, color=ACCENT)
    p = fmt(doc.add_paragraph(), line=13, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_runs(p, [(text_fix(subtitle), False, True, False)], size=11)
    p = fmt(doc.add_paragraph(), line=12, after=5, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_runs(p, [(byline, False, False, False)], size=10)
    border(p, "bottom", sz=5, space=3)

    box = doc.add_table(rows=1, cols=1)
    box.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell_margins(box, top=50, bottom=70, left=120, right=120)
    c = box.cell(0, 0)
    c.width = Inches(8.5 - 1.3)
    shade(c, BOXBG)
    cell_borders(c)
    p = fmt(c.paragraphs[0], line=12, after=1, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_runs(p, [("Key takeaways", True, False, False)], size=10, color=ACCENT)
    for b in bullets:
        p = fmt(c.add_paragraph(style="List Bullet"), line=12, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.paragraph_format.left_indent = Inches(0.2)
        p.paragraph_format.first_line_indent = Inches(-0.14)
        add_runs(p, inline(b))

    # ---- two-column body
    new = doc.add_section(WD_SECTION.CONTINUOUS)
    cols = new._sectPr.xpath("./w:cols")
    col = cols[0] if cols else OxmlElement("w:cols")
    col.set(qn("w:num"), "2"); col.set(qn("w:space"), str(int(0.24 * 1440)))
    if not cols:
        new._sectPr.append(col)
    p = fmt(doc.add_paragraph(), line=6)          # small gap under the box

    fig_no = tab_no = 0
    blocks = re.split(r"(\\begin\{figure\}.*?\\end\{figure\}|\\begin\{table\}.*?\\end\{table\}|\\section\{[^\n]*\}|\\newpage)", body, flags=re.S)
    # Put each table directly under the preceding figure (as in the PDF), so the table never
    # straddles a column or page break; the surrounding text splits instead.
    blocks = [b.strip() for b in blocks if b.strip()]
    for ti in [i for i, b in enumerate(blocks) if b.startswith("\\begin{table}")]:
        fi = max(i for i in range(ti) if blocks[i].startswith("\\begin{figure}"))
        blocks.insert(fi + 1, blocks.pop(ti))
    first_para_after_heading = False
    for blk in blocks:
        blk = blk.strip()
        if not blk:
            continue
        if blk.startswith("\\section{"):
            p = fmt(doc.add_paragraph(), size=10.5, line=12, before=6, after=2, align=WD_ALIGN_PARAGRAPH.LEFT, keep_next=True)
            add_runs(p, inline(blk[9:-1]), size=10.5, color=ACCENT)
            for r in p.runs:
                r.bold = True
            first_para_after_heading = True
        elif blk == "\\newpage":
            continue      # PDF-only column break: Word reflows on its own (a break here spills onto page 3)
        elif blk.startswith("\\begin{figure}"):
            fig_no += 1
            img = re.search(r"\\includegraphics\[[^\]]*\]\{([^}]*)\}", blk).group(1)
            p = fmt(doc.add_paragraph(), line=12, before=4, align=WD_ALIGN_PARAGRAPH.CENTER, keep_next=True)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.add_run().add_picture(str(HERE / f"{img}.png"), width=COL_W)
            cap = re.search(r"\\caption\{(.*)\}", blk).group(1)
            caption(doc, f"Figure {fig_no}:", cap)
        elif blk.startswith("\\begin{table}"):
            tab_no += 1
            build_table(doc, blk)
            cap = re.search(r"\\caption\{(.*)\}", blk).group(1)
            caption(doc, f"Table {tab_no}:", cap)
        else:
            for para in re.split(r"\n\s*\n", blk):
                para = " ".join(para.split())
                if not para:
                    continue
                p = fmt(doc.add_paragraph(), indent=not first_para_after_heading)
                add_runs(p, inline(para))
                first_para_after_heading = False

    # ---- sources
    p = fmt(doc.add_paragraph(), size=8, line=9.4, before=6, align=WD_ALIGN_PARAGRAPH.LEFT)
    border(p, "top", sz=3, color="999999", space=2)
    lines = [l.strip().rstrip("\\").strip() for l in src_block.replace("\\\\", "\n").splitlines() if l.strip()]
    for k, l in enumerate(lines):
        if k:
            p = fmt(doc.add_paragraph(), size=8, line=9.4, align=WD_ALIGN_PARAGRAPH.LEFT)
        l = l.replace("{[", "[").replace("]}", "]")
        if l.endswith("\\par}"):
            l = l[:-5]          # closing brace of the LaTeX font group
        add_runs(p, inline(l), size=8, color=GREY)

    out = HERE / os.environ.get("NOTE_OUT", "main.docx")
    doc.save(out)
    print("built", out.name)


def build_table(doc, blk):
    """Rebuild the booktabs table: two header rows (merged group headings) + data rows."""
    rows = [r.strip() for r in blk[blk.index("\\toprule") + 8:blk.index("\\bottomrule")].split("\\\\")]
    head1 = ["", "Sharpe ratio", "", "", "Holdout", ""]
    data = []
    for r in rows:
        r = re.sub(r"\\(midrule|cmidrule\([a-z]*\)\{[^}]*\})", "", r).strip()
        if not r:
            continue
        cells = [c.strip().replace(r"\phantom{$-$}", "") for c in r.split("&")]
        if "multicolumn" in r:
            continue
        data.append(cells)
    t = doc.add_table(rows=1 + len(data), cols=6)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); t._tbl.tblPr.append(lay)
    cell_margins(t, top=0, bottom=0, left=25, right=25)
    widths = [1.0, 0.52, 0.52, 0.52, 0.42, 0.5]          # sums to the column width (3.48 in)
    tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(int(sum(widths) * 1440))); tw.set(qn("w:type"), "dxa")
    old = t._tbl.tblPr.find(qn("w:tblW"))
    if old is not None:
        t._tbl.tblPr.remove(old)
    t._tbl.tblPr.append(tw)
    for k, gc in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(widths[k] * 1440)))
    for row in t.rows:
        for k, c in enumerate(row.cells):
            c.width = Inches(widths[k])
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
    allrows = [head1] + data
    for i, cells in enumerate(allrows):
        for k, txt in enumerate(cells):
            c = t.cell(i, k)
            p = fmt(c.paragraphs[0], size=9.5, line=11.2,
                    align=WD_ALIGN_PARAGRAPH.LEFT if k == 0 else WD_ALIGN_PARAGRAPH.CENTER)
            tcPr = c._tc.get_or_add_tcPr(); mar = OxmlElement("w:tcMar")   # per-cell padding (Pages ignores the table default)
            for side, v in (("top", 0), ("left", 20), ("bottom", 0), ("right", 20)):
                e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); mar.append(e)
            tcPr.append(mar)
            p.paragraph_format.keep_with_next = True        # keep the table (and its caption) together
            nohyph(p)
            add_runs(p, inline(txt) if txt else [], size=9.5)
    t.cell(0, 1).merge(t.cell(0, 3)); t.cell(0, 4).merge(t.cell(0, 5))
    n = len(allrows)
    for i in range(n):
        for k in range(6):
            sides = {}
            if i == 0:
                sides["top"] = 10
            if i == 0 and k >= 1:
                sides["bottom"] = 3        # cmidrules under the group headings
            if i == 1:
                sides["bottom"] = 5        # midrule
            if i == n - 1:
                sides["bottom"] = 10
            cell_borders(t.cell(i, k), **sides)


if __name__ == "__main__":
    main()
