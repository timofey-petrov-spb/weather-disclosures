# CenterPoint Energy PDF table replay

This replay starts from CenterPoint Energy’s complete 2024 annual report PDF. It searches all 232 PDF pages for the table’s known Beryl row label. Page 87 is the single match and carries the printed page number 68. The audit records the input SHA-256, page, primary SEC filing, recovered table and the original coordinates of each company’s value. [Annual report PDF](https://www.annualreports.com/HostedData/AnnualReportArchive/c/NYSE_CNP_2024.pdf), [SEC Form 10-K](https://www.sec.gov/Archives/edgar/data/1130310/000113031025000040/cnp-20241231.htm).

The PDF labels and figures were visually checked against rendered page 87 and cross-checked against the SEC Form 10-K under *Future Sources and Uses of Cash*. The table presents USD in millions. CenterPoint Energy and Houston Electric each show 102 in their respective columns. CERC has a dash. Footnote (2) identifies the statistic as estimated cash requirements for 2025 storm restoration. The selected CenterPoint Energy cell is $102 million. The separate parent and subsidiary columns represent reporting views of the same expenditure and are kept individually.

The reader uses deduplicated PDF glyphs. It derives column boundaries from the dollar-marked capital expenditures row and assigns the wrapped company headings and target values by their x coordinates. It then resolves footnote (2) and checks the estimate year against the table heading. The output supplies the original data and a one-company text excerpt for the inherited context extractor. With the PDF-derived excerpt as input, that extractor returns the expected restoration cost and source spans.

## Run locally

Run from the `Challenge_7_Pilot` directory using Python 3.11+ with `pdfplumber` installed. Verification was run with pdfplumber 0.11.9.

```text
python CenterPoint_PDF/read_table.py path/to/NYSE_CNP_2024.pdf CenterPoint_PDF/audit.json
python extract_context.py CenterPoint_PDF/audit.json CenterPoint_PDF/context_prediction.json
```

The parser checks the downloaded PDF bytes against the digest in the audit. This is a one-table reproduction of the existing B06 example with a known row label and digital text layer. It does not estimate unconstrained retrieval accuracy or performance on scanned tables.
