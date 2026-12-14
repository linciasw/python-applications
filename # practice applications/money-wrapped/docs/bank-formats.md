# Bank CSV Formats

Record **column headers and quirks only**, never real transactions.

| Bank | Header row | Date format | Money columns | Quirks |
| --- | --- | --- | --- | --- |
| Sample (fake) | `Transaction Date,Description,Debit,Credit,Balance` | dd/mm/yyyy | Debit + Credit | Title line and blank line before header; "Closing Balance" footer |
| FCB | ? | ? | ? | ? |
| Republic | ? | ? | ? | ? |
| RBC | ? | ? | ? | ? |
| Scotia | ? | ? | ? | ? |

If a bank's headers aren't recognised automatically, add it to `KNOWN_BANKS` in
`src/money_wrapped/parsers/__init__.py`:

```python
GenericCSVParser("bankname", columns={
    "date": "Exact Date Header",
    "description": "Exact Description Header",
    "debit": "Exact Debit Header",
    "credit": "Exact Credit Header",
})
```
