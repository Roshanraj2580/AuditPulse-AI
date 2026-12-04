# Accounts Payable & Expense Reimbursement SOP (SOP-AP-04)

## 1. Duplicate Invoice Prevention
Accounts Payable must enforce automated 3-point duplicate screening prior to payment batch release:
- Exact match on `(vendor_id, invoice_number)`.
- Near-duplicate match on `(vendor_id, amount)` within a 7-day window where invoice numbers exhibit high string similarity (e.g., suffix additions like `-A`, `/REV`, or character transposition).

## 2. Three-Way Match & PO Compliance
- Any invoice exceeding **INR 50,000** must reference an approved Purchase Order (`po_id`) unless classified under pre-approved statutory utilities, rent, or payroll disbursements.
- Invoice amounts exceeding linked PO amounts by more than **5% or INR 5,000** (whichever is lower) require documented variance sign-off.

## 3. Tax & GSTIN Validation
- Domestic B2B invoices claiming Input Tax Credit must carry a valid 15-digit GSTIN matching the Vendor Master record.
- Mismatched or missing GSTIN on taxable vendor invoices creates direct GST compliance and ITC disallowance risk.

## 4. Travel, Meals & Advisory Expense Caps
- Single-bill discretionary meals/entertainment above INR 15,000 require Business Unit Head justification.
- Round-number consulting or advisory invoices (exact multiples of INR 10,000 above INR 50,000) without itemized timesheets must be sampled for substantive audit testing.
