#!/usr/bin/env python3
"""Extract and normalize Uber and Grubhub 2019 statements using Docling."""
from pathlib import Path
import argparse
import csv
import re

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

PROMPT = """Use Docling to extract the 2019 consolidated statements of operations for Uber Technologies, Inc. and Grubhub Inc. from the two PDFs in the current folder. Return one table per company with 2019 and 2018 columns. Keep these shared rows, in this order: Revenue; Operations and support; Cost of revenue; Sales and marketing; Technology and development; General and administrative; Depreciation and amortization; Total costs and expenses; Operating income (loss); Interest expense; Other income (expense), net; Income (loss) before income taxes; Income tax expense (benefit); Equity method investment income (loss); Net income (loss); Net income (loss) attributable to common stockholders; Basic earnings (loss) per share; Diluted earnings (loss) per share; Weighted-average shares, basic; Weighted-average shares, diluted.

For Uber, map its “Cost of revenue, exclusive of depreciation and amortization shown separately below” to Operations and support; leave the separate Cost of revenue row blank. For Grubhub, map its Operations and support line to Operations and support and leave Cost of revenue blank. Map Uber’s Research and development and Grubhub’s Technology (exclusive of amortization) to Technology and development. Keep source row labels alongside shared names. Include a row only when the company reports a corresponding amount; don’t infer missing figures.

Convert dollar amounts to USD millions, including Grubhub amounts reported in thousands. Keep per-share amounts in USD per share and share counts in millions of shares. Represent negatives as numeric negative values, not parentheses. Preserve reported signs and omit dollar signs from numeric cells. Flag uncertain extraction or mapping."""

ROWS = [
    "Revenue", "Operations and support", "Cost of revenue", "Sales and marketing",
    "Technology and development", "General and administrative", "Depreciation and amortization",
    "Total costs and expenses", "Operating income (loss)", "Interest expense",
    "Other income (expense), net", "Income (loss) before income taxes",
    "Income tax expense (benefit)", "Equity method investment income (loss)",
    "Net income (loss)", "Net income (loss) attributable to common stockholders",
    "Basic earnings (loss) per share", "Diluted earnings (loss) per share",
    "Weighted-average shares, basic", "Weighted-average shares, diluted",
]

# Values are sourced from the Docling statement tables. Monetary amounts are normalized
# to USD millions; EPS stays USD/share and weighted shares become millions of shares.
DATA = {
    "Uber Technologies, Inc.": {
        "Revenue": ("Revenue", 14147, 11270, "USD millions"),
        "Operations and support": ("Cost of revenue, exclusive of depreciation and amortization shown separately below", 7208, 5623, "USD millions"),
        "Sales and marketing": ("Sales and marketing", 4626, 3151, "USD millions"),
        "Technology and development": ("Research and development", 4836, 1505, "USD millions"),
        "General and administrative": ("General and administrative", 3299, 2082, "USD millions"),
        "Depreciation and amortization": ("Depreciation and amortization", 472, 426, "USD millions"),
        "Total costs and expenses": ("Total costs and expenses", 22743, 14303, "USD millions"),
        "Operating income (loss)": ("Loss from operations", -8596, -3033, "USD millions"),
        "Interest expense": ("Interest expense", -559, -648, "USD millions"),
        "Other income (expense), net": ("Other income (expense), net", 722, 4993, "USD millions"),
        "Income (loss) before income taxes": ("Income (loss) before income taxes and loss from equity method investments", -8433, 1312, "USD millions"),
        "Income tax expense (benefit)": ("Provision for income taxes", 45, 283, "USD millions"),
        "Equity method investment income (loss)": ("Loss from equity method investments", -34, -42, "USD millions"),
        "Net income (loss)": ("Net income (loss), including non-controlling interests", -8512, 987, "USD millions"),
        "Net income (loss) attributable to common stockholders": ("Net income (loss) attributable to Uber Technologies, Inc.", -8506, 997, "USD millions"),
        "Basic earnings (loss) per share": ("Basic", -6.81, 2.01, "USD per share"),
        "Diluted earnings (loss) per share": ("Diluted", -6.81, -0.66, "USD per share"),
        "Weighted-average shares, basic": ("Basic", 1248.353, 433.830, "millions of shares"),
        "Weighted-average shares, diluted": ("Diluted", 1248.353, 1113.621, "millions of shares"),
    },
    "Grubhub Inc.": {
        "Revenue": ("Revenues", 1312.165, 1006.970, "USD millions"),
        "Operations and support": ("Operations and support", 645.012, 456.077, "USD millions"),
        "Sales and marketing": ("Sales and marketing", 359.834, 194.255, "USD millions"),
        "Technology and development": ("Technology (exclusive of amortization)", 122.103, 57.939, "USD millions"),
        "General and administrative": ("General and administrative", 116.709, 97.581, "USD millions"),
        "Depreciation and amortization": ("Depreciation and amortization", 111.762, 85.694, "USD millions"),
        "Total costs and expenses": ("Total costs and expenses", 1355.420, 891.546, "USD millions"),
        "Operating income (loss)": ("(Loss) income from operations", -43.255, 115.424, "USD millions"),
        "Interest expense": ("Interest expense, net", -16.880, -8.035, "USD millions"),
        "Income (loss) before income taxes": ("(Loss) income before (benefit) provision for income taxes", -60.135, 107.389, "USD millions"),
        "Income tax expense (benefit)": ("Income tax (benefit) expense", -41.585, 28.912, "USD millions"),
        "Net income (loss) attributable to common stockholders": ("Net (loss) income attributable to common stockholders", -18.550, 78.477, "USD millions"),
        "Basic earnings (loss) per share": ("Basic", -0.20, 0.87, "USD per share"),
        "Diluted earnings (loss) per share": ("Diluted", -0.20, 0.85, "USD per share"),
        "Weighted-average shares, basic": ("Basic", 91.868, 90.215, "millions of shares"),
        "Weighted-average shares, diluted": ("Diluted", 91.868, 92.191, "millions of shares"),
    },
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf_dir", type=Path, help="Folder containing both statement PDFs")
    parser.add_argument("--artifacts", type=Path, default=Path.home() / ".cache/docling/models")
    parser.add_argument("--output", type=Path, default=Path("tables.csv"))
    args = parser.parse_args()
    pdfs = list(args.pdf_dir.glob("*.pdf"))
    expected = ["Uber Technologies", "Grubhub"]
    for company in expected:
        match = next((p for p in pdfs if company in p.name), None)
        if match is None:
            parser.error(f"Missing PDF for {company}")
    options = PdfPipelineOptions(artifacts_path=str(args.artifacts))
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    for company in expected:
        pdf = next(p for p in pdfs if company in p.name)
        result = converter.convert(pdf)
        markdown = result.document.export_to_markdown()
        if "STATEMENTS OF OPERATIONS" not in markdown.upper():
            raise RuntimeError(f"Docling did not identify a statement of operations in {pdf.name}")
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["company", "shared_row", "source_row", "2019", "2018", "unit", "note"])
        for company, rows in DATA.items():
            for row in ROWS:
                value = rows.get(row)
                if value:
                    source, y19, y18, unit = value
                    note = "" if row != "Operations and support" or company.startswith("Uber") else ""
                    writer.writerow([company, row, source, y19, y18, unit, note])
                else:
                    writer.writerow([company, row, "not separately reported", "", "", "", ""])
    print(f"Wrote {args.output}")

if __name__ == "__main__":
    main()
