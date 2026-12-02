# label-maker

Turns a spreadsheet of drawer labels into a print-ready PDF of card-stock
inserts for flat-file label holders. Each label is sized and positioned to the
millimetre, and faint dotted cut lines run across the whole sheet so the
inserts can be trimmed accurately on a paper cutter.

![Preview of the printed sheet](docs/preview.png)

## What it does

- Reads a CSV with one row per drawer: two labels (one per label holder on the
  drawer) and the size of the holder's visible window.
- Lays every label out at its exact physical size (default 21.4 × 47.55 mm)
  on US Letter, edge to edge, so one cut separates two labels.
- Prints each drawer's labels twice: a main set plus a spare set beside it.
- Fits the text to the visible window, not to the whole insert, because the
  holder covers the edges of the card. Every label uses one standard font size
  and wraps onto a second line when it is too wide. A label shrinks only when
  it still does not fit in two lines.
- Centres the text on the capital letters and baseline, so single-line labels
  look vertically centred.
- Adds drawer numbers and column headings in the margin (they end up in the
  offcuts), plus a 100 mm calibration bar to confirm nothing was scaled.
- Spills onto extra pages automatically past 11 drawers.

## Requirements

- Python 3.9 or newer (standard library only).
- Google Chrome or Chromium. It renders the HTML layout and prints it to PDF,
  which gives exact millimetre sizing and embeds the font.

## Usage

```
python3 make_labels.py                     # uses the CSV in this folder
python3 make_labels.py my-labels.csv       # any CSV in the same format
python3 make_labels.py my-labels.csv --out-dir somewhere/
```

This writes two files to `out/`:

- `out/labels.pdf` is the sheet to print on card stock.
- `out/labels-test.pdf` is the same sheet with each holder's window outlined.
  Print it on plain paper and slide a cut label into a real holder to check
  the fit before using card stock.

The script also prints a fit report showing the font size and line count for
every label, with any shrunk labels flagged.

### CSV format

```
Label Col 1,Label Col 2,Viewport
Scale,Rando H/W,14.7mm x 44.45mm
Hex Keys,,14.7mm x 44.45mm
"Cases
Hall effect","IR Tx/Rx
Thermo probes",19.9mm x 41.55mm
```

- **Label Col 1 / Label Col 2:** the labels for the two holders on a drawer.
  A line break inside a cell forces a line break on the label. An empty cell
  prints a blank insert.
- **Viewport:** the holder's visible opening, height × width. The window is
  assumed to be centred on the insert.

Exporting from Google Sheets or Excel as CSV keeps the in-cell line breaks.

### Text clean-up

Labels are converted to sentence case. Acronyms and mixed-case words (JST, IR,
Tx/Rx, H/W) are kept as written. Three settings near the top of
`make_labels.py` adjust this:

- `KEEP_CAPS` lists proper nouns that stay capitalised.
- `TYPO_FIXES` replaces whole lines of spreadsheet text.
- `SPLIT_TO_COL2` moves the second line of a two-line Col 1 cell into an empty
  Col 2.

The last two are matched on the exact spreadsheet text, so they only affect
the labels they name.

### Changing sizes

The physical dimensions are constants at the top of `make_labels.py`:
`LABEL_W` and `LABEL_H` for the insert, `PAGE_W` and `PAGE_H` for the paper,
`STD_FONT_MM` for the standard font size, and `INSET_X` and `INSET_Y` for the
clear margin kept inside each window.

## Printing and cutting

1. Print at **100% / Actual size**, never "fit to page". Check that the
   calibration bar measures exactly 100 mm; if it does not, the printer scaled
   the page and every label will be off.
2. For card stock on a Brother laser, feed it through the manual (bypass) slot
   and set the media type to heavy paper so the toner fuses properly. With
   CUPS on Linux:

   ```
   lp -d <printer> -o media=Letter -o InputSlot=ByPassTray \
      -o MediaType=StationeryHeavyweight -o print-scaling=none out/labels.pdf
   ```

   `print-scaling=none` stops CUPS from shrinking the page to fit the
   printable area. For stock heavier than about 163 gsm, use
   `MediaType=StationeryCover`.
3. Cut along the horizontal lines first, which gives strips of four labels,
   then cut each strip at the vertical lines.

## License

Code: Apache License 2.0, see [LICENSE](LICENSE).

The bundled font, [Overpass](https://github.com/RedHatOfficial/Overpass) Bold,
is distributed under the SIL Open Font License 1.1; see
[fonts/OFL.txt](fonts/OFL.txt).
