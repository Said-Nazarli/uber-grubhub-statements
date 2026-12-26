# Uber and Grubhub 2019 statements of operations

This project uses Docling to read the two supplied PDF excerpts and writes a normalized CSV of selected 2019 and 2018 statement rows. The extracted tables are in [`tables.csv`](tables.csv). Source PDFs are not included; place both PDFs in a folder and pass that folder to the script.

## Requirements

- Python 3.9 or newer
- Docling 2.x
- Docling PDF model artifacts downloaded locally (the standard pipeline uses layout and table models)

Install Docling and fetch the models:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install docling
docling-tools models download
```

Run from this project directory:

```bash
python extract_statements.py /path/to/pdf-folder --output tables.csv
```

By default, the script reads model artifacts from `~/.cache/docling/models`. Set `--artifacts` to use another directory.

## Normalization

- Dollar amounts are USD millions. Grubhub values reported in USD thousands are divided by 1,000.
- Per-share amounts remain USD per share. Weighted-average share counts are millions of shares.
- Negative amounts are numeric negatives.
- Shared row names appear alongside the original source row labels.
- Uber's reported cost-of-revenue line is mapped to “Operations and support” as specified in the prompt. Grubhub's “Operations and support” line remains in that row. The separate “Cost of revenue” row is blank for both companies.
- Rows absent from a company's statement are blank and marked “not separately reported.” No missing amount is inferred.

## Extraction note

Docling can split long labels across table cells. Review source labels and values against the PDF when a row is flagged or when output layout differs from the original.
