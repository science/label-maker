# label-maker

Generates print-ready PDFs of card-stock label inserts for flat-file drawer
label holders. See README.md for usage, the CSV format and printing steps.

## How it works

`make_labels.py` is the whole program (Python standard library only).

1. It reads the CSV, applies the text clean-up (sentence case, `KEEP_CAPS`,
   `TYPO_FIXES`, `SPLIT_TO_COL2`), and parses each row's viewport size.
2. It writes an HTML page where every element is absolutely positioned in
   millimetres on a Letter-sized `.sheet`. Cut lines and the calibration bar
   are an SVG whose viewBox is in millimetres.
3. It runs headless Chrome twice per output: `--print-to-pdf` for the PDF and
   `--dump-dom` to read back the fit report. `--virtual-time-budget` gives the
   page time to load the font and run the fitting script before printing.
4. The fitting script runs in the browser: for each label it starts at
   `STD_FONT_MM` and shrinks in 0.05 mm steps until the text fits the window
   (minus `INSET_X` and `INSET_Y`) in at most `MAX_LINES` lines. The browser
   does the measuring because it is the same engine that renders the PDF.

## Things that are easy to break

- **Vertical centring relies on `text-box: trim-both cap alphabetic`** (Chrome
  133 or newer). Without it, Overpass's uneven ascent and descent push text
  about 0.7 mm high. The fit check adds 0.25 em below the trimmed box to leave
  room for descenders.
- **Two-line labels from the spreadsheet** get the `explicit` class, so each
  line is `nowrap`. Those labels shrink rather than wrap to three lines.
- **The physical numbers are the point of the project.** After any layout
  change, rasterise the PDF (`pdftoppm -r 300`) and measure: the calibration
  bar should be 100 mm (about 1181 px at 300 dpi) and rows should be
  `LABEL_H` apart. To confirm a refactor did not move anything, compare a
  raster of the old and new PDF with `cmp`.
- **The text-clean-up settings are keyed on exact spreadsheet text**, not on
  row numbers, so they stay harmless when a different CSV is used.

## Files

- `make_labels.py`: the generator.
- `Flat file tools labels - Sheet1.csv`: the current label data (CSV export of
  the `.xlsx`, which is the original Google Sheets download).
- `fonts/Overpass-Bold.ttf` and `fonts/OFL.txt`: the label font and its license.
- `docs/preview.png`: README screenshot; regenerate with
  `pdftoppm -r 80 -png -singlefile out/labels.pdf docs/preview`.
- `out/`: generated HTML and PDFs (git-ignored).
