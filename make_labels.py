#!/usr/bin/env python3
"""Build printable US Letter sheets of flat-file drawer label inserts.

Reads the label spreadsheet (CSV export), writes an HTML page laid out in
millimetres, and has headless Chrome print it to PDF at exact size.

    python3 make_labels.py [labels.csv]   # -> out/labels.pdf, out/labels-test.pdf

out/labels.pdf       the sheet(s) to print on card stock.
out/labels-test.pdf  the same sheet(s) with each holder's visible window
                     outlined, for a plain-paper test against a real holder.

CSV columns: "Label Col 1", "Label Col 2", "Viewport" (e.g. "14.7mm x 44.45mm",
height x width of the holder's opening). One row per drawer. A line break
inside a cell forces a line break on the label; an empty cell prints a blank
insert.

Print at 100% / "Actual size" (never "fit to page"), then confirm the
100 mm calibration bar at the bottom measures exactly 100 mm.
"""

import argparse
import csv
import html
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CSV = HERE / "Flat file tools labels - Sheet1.csv"
OUT_DIR = HERE / "out"
FONT_PATH = HERE / "fonts" / "Overpass-Bold.ttf"

# ---- physical dimensions (mm) ------------------------------------------------
PAGE_W, PAGE_H = 215.9, 279.4  # US Letter
LABEL_W, LABEL_H = 47.55, 21.4  # one insert, as cut
INSET_X = 1.6  # keep text this far inside the visible window, left/right
INSET_Y = 0.8  # ... and top/bottom

# Standard (maximum) font size in mm. Every label uses this size unless it
# cannot fit in two lines inside its window, in which case it shrinks.
STD_FONT_MM = 5.8
LINE_HEIGHT = 1.0  # multiple of font size
MAX_LINES = 2

# Page layout: 4 columns (Col 1, Col 2, spare Col 1, spare Col 2), and at most
# this many drawers per page (11 x 21.4 mm fills a Letter page with margins).
ROWS_PER_PAGE = 11
GRID_TOP = 22.0  # mm from the top of the page to the first cut line

# ---- text clean-up applied on top of the spreadsheet -------------------------
# All labels are converted to sentence case. Words that are all caps or have a
# capital after the first letter (JST, IR, Tx/Rx, H/W) are left alone; add
# proper nouns that should stay capitalised here.
KEEP_CAPS = {"Hall", "Dupont"}
# Whole-line replacements, matched on the original spreadsheet text.
TYPO_FIXES = {"Pliars": "Pliers"}
# Two-line Col 1 cells whose second line should move to an empty Col 2,
# matched on the original spreadsheet text.
SPLIT_TO_COL2 = {"Electrical tape\nWire probes"}


def sentence_case_line(line: str) -> str:
    words = line.split()
    out = []
    for i, w in enumerate(words):
        if i == 0:
            out.append(w[:1].upper() + w[1:])
        elif w in KEEP_CAPS or any(c.isupper() for c in w[1:]) or w.isupper():
            out.append(w)  # acronyms (JST, IR, Tx/Rx, H/W) and proper nouns
        else:
            out.append(w.lower())
    return " ".join(out)


def clean(cell: str) -> list[str]:
    """Return the label as a list of explicit lines ([] = blank insert)."""
    lines = [ln.strip() for ln in cell.replace("\r", "").split("\n") if ln.strip()]
    lines = [TYPO_FIXES.get(ln, ln) for ln in lines]
    return [sentence_case_line(ln) for ln in lines]


def parse_viewport(s: str) -> tuple[float, float]:
    m = re.fullmatch(r"\s*([\d.]+)\s*mm\s*x\s*([\d.]+)\s*mm\s*", s)
    if not m:
        sys.exit(f"Cannot parse viewport {s!r}; expected like '14.7mm x 44.45mm'")
    return float(m.group(1)), float(m.group(2))  # (height, width)


def load_drawers(csv_path: Path):
    with csv_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    if [h.strip() for h in header[:3]] != ["Label Col 1", "Label Col 2", "Viewport"]:
        sys.exit(f"Unexpected CSV header {header!r}; "
                 "expected Label Col 1, Label Col 2, Viewport")
    drawers = []
    for r in body:
        r = (r + ["", "", ""])[:3]
        raw1 = r[0].replace("\r", "").strip()
        raw2 = r[1].replace("\r", "").strip()
        if raw1 in SPLIT_TO_COL2 and not raw2:
            raw1, raw2 = raw1.split("\n", 1)
        drawers.append({"cols": [clean(raw1), clean(raw2)],
                        "vp": parse_viewport(r[2])})
    return drawers


def build_page(drawers, first_drawer: int, page_no: int, n_pages: int,
               test_mode: bool) -> str:
    """One Letter page: up to ROWS_PER_PAGE drawers, absolutely positioned in mm."""
    n_rows = len(drawers)
    n_cols = 4  # main set Col 1, Col 2, spare set Col 1, Col 2
    grid_w, grid_h = n_cols * LABEL_W, n_rows * LABEL_H
    x0 = round((PAGE_W - grid_w) / 2, 3)
    y0 = GRID_TOP

    labels_html = []
    for ri, d in enumerate(drawers):
        vp_h, vp_w = d["vp"]
        drawer_no = first_drawer + ri
        for ci in range(n_cols):
            lines = d["cols"][ci % 2]
            lx = x0 + ci * LABEL_W
            ly = y0 + ri * LABEL_H
            # Window assumed centred on the insert.
            wx = lx + (LABEL_W - vp_w) / 2
            wy = ly + (LABEL_H - vp_h) / 2
            if test_mode:
                labels_html.append(
                    f'<div class="vp" style="left:{wx:.3f}mm;top:{wy:.3f}mm;'
                    f'width:{vp_w:.3f}mm;height:{vp_h:.3f}mm"></div>'
                )
            if not lines:
                continue
            explicit = len(lines) > 1
            inner = "<br>".join(f"<span>{html.escape(ln)}</span>" for ln in lines)
            labels_html.append(
                f'<div class="lbl{" explicit" if explicit else ""}" '
                f'data-id="d{drawer_no}c{ci%2+1}" '
                f'style="left:{wx+INSET_X:.3f}mm;top:{wy+INSET_Y:.3f}mm;'
                f'width:{vp_w-2*INSET_X:.3f}mm;height:{vp_h-2*INSET_Y:.3f}mm">'
                f'<div class="txt">{inner}</div></div>'
            )

    # Cut lines: every label boundary, extended across the whole sheet so the
    # cutter's blade can be lined up at both ends of each line.
    cut = []
    for i in range(n_rows + 1):
        y = y0 + i * LABEL_H
        cut.append(f'<line x1="0" y1="{y:.3f}" x2="{PAGE_W}" y2="{y:.3f}"/>')
    for j in range(n_cols + 1):
        x = x0 + j * LABEL_W
        cut.append(f'<line x1="{x:.3f}" y1="0" x2="{x:.3f}" y2="{PAGE_H}"/>')

    # Margin annotations (all outside the cut grid, so they end up as waste).
    notes = []
    col_names = ["Col 1", "Col 2", "Col 1 (spare)", "Col 2 (spare)"]
    for j, name in enumerate(col_names):
        notes.append(
            f'<div class="note colhead" style="left:{x0 + j*LABEL_W:.3f}mm;'
            f'top:{y0-5:.3f}mm;width:{LABEL_W}mm">{name}</div>'
        )
    for i in range(n_rows):
        notes.append(
            f'<div class="note rowhead" style="left:{x0-9:.3f}mm;width:7mm;'
            f'top:{y0 + i*LABEL_H:.3f}mm;height:{LABEL_H}mm">{first_drawer + i}</div>'
        )
    title = (f"Flat file labels · insert {LABEL_H} × {LABEL_W} mm · "
             "print at 100% / Actual size")
    if n_pages > 1:
        title += f" · page {page_no} of {n_pages}"
    if test_mode:
        title += " · TEST: window outlines shown"
    notes.append(f'<div class="note title" style="left:{x0:.3f}mm;top:8mm">{title}</div>')

    # 100 mm calibration bar with 10 mm ticks.
    ry = y0 + grid_h + 9
    rx = x0 + (grid_w - 100) / 2
    ruler = [f'<line class="ruler" x1="{rx}" y1="{ry}" x2="{rx+100}" y2="{ry}"/>']
    for k in range(11):
        t = 2.2 if k in (0, 5, 10) else 1.2
        ruler.append(
            f'<line class="ruler tick" x1="{rx+10*k:.3f}" y1="{ry-t}" '
            f'x2="{rx+10*k:.3f}" y2="{ry}"/>'
        )
    notes.append(
        f'<div class="note" style="left:{rx:.3f}mm;top:{ry+1:.3f}mm;width:100mm;'
        f'text-align:center">calibration: this bar must measure exactly 100 mm</div>'
    )

    return f"""<section class="sheet">
<svg class="page" viewBox="0 0 {PAGE_W} {PAGE_H}"><g class="cut">{''.join(cut)}</g>{''.join(ruler)}</svg>
{''.join(labels_html)}
{''.join(notes)}
</section>"""


def build_html(drawers, test_mode: bool) -> str:
    pages = [drawers[i:i + ROWS_PER_PAGE] for i in range(0, len(drawers), ROWS_PER_PAGE)]
    sheets = "".join(
        build_page(p, 1 + n * ROWS_PER_PAGE, n + 1, len(pages), test_mode)
        for n, p in enumerate(pages)
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Flat file labels</title>
<style>
@font-face {{ font-family: "Overpass"; font-weight: 700;
  src: url("{FONT_PATH.as_uri()}") format("truetype"); }}
@page {{ size: {PAGE_W}mm {PAGE_H}mm; margin: 0; }}
html, body {{ margin: 0; padding: 0; }}
body {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.sheet {{ width: {PAGE_W}mm; height: {PAGE_H}mm; position: relative; overflow: hidden;
  break-after: page; }}
.sheet:last-child {{ break-after: auto; }}
svg.page {{ position: absolute; left: 0; top: 0; width: {PAGE_W}mm; height: {PAGE_H}mm; }}
.cut line {{ stroke: #8a8a8a; stroke-width: 0.15; stroke-dasharray: 0.5 0.7; }}
.ruler {{ stroke: #000; stroke-width: 0.2; }}
.lbl {{ position: absolute; display: flex; align-items: center; justify-content: center; }}
.txt {{ font-family: "Overpass"; font-weight: 700; color: #000;
  font-size: {STD_FONT_MM}mm; line-height: {LINE_HEIGHT}; text-align: center;
  text-wrap: balance; overflow-wrap: normal; word-break: keep-all; max-width: 100%;
  /* centre on cap height + baseline, not the font's uneven ascent/descent */
  text-box: trim-both cap alphabetic; }}
.explicit .txt span {{ white-space: nowrap; }}
.vp {{ position: absolute; outline: 0.2mm solid #d33; box-sizing: border-box; }}
.note {{ position: absolute; font: 2.4mm/1 "DejaVu Sans", sans-serif; color: #777; }}
.colhead {{ text-align: center; }}
.rowhead {{ display: flex; align-items: center; justify-content: flex-end; }}
.title {{ font-size: 2.8mm; color: #555; }}
</style></head>
<body>
{sheets}
<pre id="report" style="display:none"></pre>
<script>
// Fit each label: keep the standard size if the text fits in the safe area
// within {MAX_LINES} lines; otherwise shrink in 0.05 mm steps until it does.
document.fonts.ready.then(() => {{
  const report = [];
  for (const box of document.querySelectorAll('.lbl')) {{
    const t = box.querySelector('.txt');
    const std = {STD_FONT_MM};
    let size = std;
    const fits = () => {{
      const lh = size * {LINE_HEIGHT};
      const pxPerMm = box.clientWidth / parseFloat(box.style.width);
      const lines = Math.round(t.scrollHeight / (lh * pxPerMm));
      return t.scrollWidth <= box.clientWidth + 0.5 &&
             // trimmed box stops at the baseline; leave room for descenders (g, j, p)
             t.scrollHeight + 0.25 * size * pxPerMm <= box.clientHeight + 0.5 &&
             lines <= {MAX_LINES};
    }};
    while (!fits() && size > 2) {{ size -= 0.05; t.style.fontSize = size + 'mm'; }}
    const pxPerMm = box.clientWidth / parseFloat(box.style.width);
    const lines = Math.round(t.scrollHeight / (size * {LINE_HEIGHT} * pxPerMm));
    report.push(box.dataset.id + '\\t' + size.toFixed(2) + 'mm\\t' + lines +
                ' line(s)\\t' + t.innerText.replace(/\\n/g, ' / '));
  }}
  document.getElementById('report').textContent = report.join('\\n');
  document.body.dataset.fitted = '1';
}});
</script>
</body></html>
"""


def chrome(*args):
    for exe in ("google-chrome", "chromium", "chromium-browser"):
        try:
            return subprocess.run(
                [exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                 "--allow-file-access-from-files", "--virtual-time-budget=5000", *args],
                check=True, capture_output=True, text=True,
            )
        except FileNotFoundError:
            continue
    sys.exit("No Chrome/Chromium found")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("csv", nargs="?", type=Path, default=DEFAULT_CSV,
                    help="label spreadsheet exported as CSV (default: %(default)s)")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR,
                    help="where to write the HTML and PDFs (default: %(default)s)")
    args = ap.parse_args()
    drawers = load_drawers(args.csv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for test_mode, name in ((False, "labels"), (True, "labels-test")):
        html_path = (args.out_dir / f"{name}.html").resolve()
        html_path.write_text(build_html(drawers, test_mode), encoding="utf-8")
        chrome(f"--print-to-pdf={html_path.with_suffix('.pdf')}", html_path.as_uri())
        if not test_mode:
            dom = chrome("--dump-dom", html_path.as_uri()).stdout
            m = re.search(r'<pre id="report"[^>]*>(.*?)</pre>', dom, re.S)
            rows = html.unescape(m.group(1)).splitlines() if m else []
            seen = set()
            print(f"Font fit (standard size {STD_FONT_MM} mm):")
            for row in rows:
                key = row.split("\t", 1)[0]
                if key in seen:
                    continue  # spare set repeats the main set
                seen.add(key)
                flag = "" if f"{STD_FONT_MM:.2f}mm" in row else "   <-- shrunk"
                print("  " + row + flag)
        print(f"wrote {html_path.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
