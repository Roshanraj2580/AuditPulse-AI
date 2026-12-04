# General Ledger & Internal Control Over Financial Reporting (ICFR-GL-09)

## 1. Manual Journal Entry Controls
- Standard sub-ledger postings (AP, AR, Payroll) flow automatically into the General Ledger during business hours (08:00–20:00 IST, Monday–Friday).
- **Off-Hours / Weekend Posting Rule:** Manual journal entries posted outside 07:00–21:00 IST or on weekends/public holidays carry elevated management override risk (ISA 240 / SOX 404) and must be flagged for 100% audit inspection.

## 2. Preparer-Approver Segregation
- Under no circumstances may the employee who prepares/posts a manual journal entry (`posted_by`) also act as the journal approver (`approved_by`).

## 3. Forensic Statistical Screening (Benford's Law & Outlier Testing)
- Finance & Internal Audit runs quarterly Benford's Law first-digit conformance tests across AP disbursements and GL manual entries.
- Mean Absolute Deviation (MAD) > 0.015 indicates non-conformity requiring targeted transaction drill-down, particularly around approval threshold digits (4 and 9).
- Transactions with Modified Z-Score > 3.5 within their cost center or flagged by multivariate Isolation Forest scoring must be reviewed in the monthly continuous audit cycle.
