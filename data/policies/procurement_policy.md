# Corporate Procurement & Vendor Governance Policy (POL-PROC-2026)

## 1. Approval Authority Matrix (Delegation of Authority)
All Purchase Orders (POs) and non-PO commitments must follow the tiered approval matrix:
- **Tier 1 (Up to INR 50,000):** Department Manager approval.
- **Tier 2 (INR 50,001 to INR 100,000):** Senior Manager / Cost-Center Head approval.
- **Tier 3 (INR 100,001 to INR 500,000):** Director / VP Finance approval + 3-way match required.
- **Tier 4 (Above INR 500,000):** CFO + Procurement Committee sign-off + competitive bidding (minimum 3 quotes).

## 2. Anti-Structuring / Split-PO Prohibition
Splitting a single procurement requirement into multiple Purchase Orders to the same vendor within a 72-hour window to stay below Tier 1 (INR 50,000), Tier 2 (INR 100,000), or Tier 3 (INR 500,000) approval thresholds is strictly prohibited and constitutes a High-severity control bypass.

## 3. Vendor Master Integrity & Onboarding
- Every vendor must have a unique 15-character GSTIN, PAN, and verified bank account hash.
- **Shared Bank Account Rule:** Two active vendor records must never share the same bank account hash or IFSC+account tuple unless formally flagged as subsidiary entities by Treasury.
- **Dormant Vendor Reactivation:** Vendors with no activity for 180+ days are marked `DORMANT` and require Finance Controller re-KYC before payment release.

## 4. Segregation of Duties (SoD) in Procure-to-Pay
No single employee ID may hold conflicting roles across the same transaction lifecycle:
- Vendor Master creation/modification and Invoice approval.
- Purchase Order creation and Invoice/Payment approval for that same PO.
