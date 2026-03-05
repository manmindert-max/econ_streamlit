# Golden Case Validation (Excel Parity)

Reference workbook: `Economic_Projection_EXAMPLE.xlsx`

## What “pass” means

- Annual table values match the reference workbook for the displayed years + `Rem.` + `Total` (within rounding).
- Present Worth at 10% matches the reference workbook (within rounding).
- Monthly detail matches for at least the first 12 months (within rounding).

## Quick automated check

Run:

```bash
python validate_against_example.py
```

Expected:

- The reported max difference should be near zero (typically just a few dollars due to rounding).

## Manual spot checks (recommended)

- `Economic Projection` sheet, row 14 (Year 2026):
  - Oil Gross (Mbbl), Gas Gross (MMcf), Rev Net (M$), Costs (M$), Taxes (M$), CF (M$), Cum Disc CF (M$)
- `Monthly Detail` sheet, first row (2026-01):
  - Revenue, Costs, Taxes, Cash Flow, Disc CF, Cum Disc CF

