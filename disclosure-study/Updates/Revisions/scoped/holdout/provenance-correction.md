# RNRK table scale locator correction

The stored scale span for the RenaissanceRe 2024 Form 10-K pointed to `/html/body/div[123]/table/tr[4]/td[2]`, offsets 0–14. That cell contains the same words, `(in thousands)`, in a separate table of the same original filing.

The selected Hurricane Helene amount is in `/html/body/div[873]/table`. Its own heading carries `(in thousands)` at `/html/body/div[873]/table/tr[4]/td[2]`, offsets 0–14. The locator now points to that heading within the same table as the amount, storm column and net claims row.

This corrects the provenance pointer only. The original HTML bytes, supplied excerpt, amount conversion, label, and evaluation results retain their existing values. [SEC primary filing](https://www.sec.gov/Archives/edgar/data/913144/000091314425000009/rnr-20241231.htm)
