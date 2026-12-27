
# Zippto Night Owl — Data Quality Report

## 1. Executive Summary
The data quality audit evaluated 340,249 raw transaction records across 16 weeks.
After resolving duplicate transactions, excluding test and cancelled orders, and integrating refunds, 316,981 genuine delivered orders remained.
This report documents the audit transformations and validation results for the supplied dataset.

## 2. Dataset Overview
- Raw transaction records: 340,249
- Customers: 42,000
- Stores: 28
- Riders: 240
- Experiment assignments: 42,000
- Night-enabled stores: 16
- Standardized cities: 4

## 3. Business Definitions
- Night delivery covers 00:00 inclusive to 04:00 exclusive IST.
- Day delivery covers all remaining hours.
- Night delivery launched on 28 September 2026.
- Operational KPIs use genuine delivered orders.
- Net GMV equals gross GMV minus linked refund amounts.

## 4. Consolidated Data Quality Findings
| Data_Quality_Issue | Affected_Records | Treatment | Status |
| --- | --- | --- | --- |
| Missing promo codes | 280899 | Preserve missing codes and use recorded discounts | Retained |
| Missing delivery durations | 18921 | Exclude cancelled and refund rows from delivery KPIs | Expected missingness |
| Exact duplicate rows | 1133 | Included within order ID deduplication | Resolved |
| Duplicate transaction IDs | 3702 | Standardize fields and retain one transaction per ID | Resolved |
| Conflicting normalized order IDs | 0 | Investigate conflicting business values | PASS |
| Inconsistent city names | 102359 | Standardize city using store master | Resolved |
| UTC timestamps | 102224 | Convert UTC timestamps into IST | Resolved |
| Incorrect day/night classification | 17710 | Recalculate hour bands using IST | Resolved |
| Launch-date classification changes | 201 | Apply launch filter after IST conversion | Resolved |
| Raw refund transactions | 10128 | Separate financial adjustments from order counts | Processed |
| Duplicate refund transactions | 123 | Remove duplicate refund IDs | Resolved |
| Unique refund transactions | 10005 | Attach aggregated refunds to original delivered orders | Processed |
| Raw test transactions | 917 | Identify transactions using is_test flag | Identified |
| Unique test transactions | 900 | Exclude after duplicate removal | Excluded |
| Raw cancelled transactions | 8793 | Identify cancelled order status | Identified |
| Genuine unique cancelled transactions | 8661 | Exclude from delivered order analysis | Excluded |
| Orphan refund records | 0 | Validate original delivered order references | PASS |
| Unmatched raw customer records | 917 | Remove test transactions | Resolved |
| Unmatched raw experiment records | 917 | Remove test transactions | Resolved |
| Unmatched raw store records | 0 | Validate store references | PASS |
| Unmatched raw rider records | 0 | Validate rider references | PASS |
| Statistical GMV outliers | 10777 | Retain plausible high-value purchases | Retained |
| Invalid delivery durations | 0 | Investigate missing or non-positive durations | PASS |
| Invalid promised durations | 0 | Investigate missing or non-positive promises | PASS |

Individual issue counts may overlap.
Sequential row removals are documented below.

## 5. Transaction Reconciliation
| Stage | Remaining_Rows | Rows_Removed |
| --- | --- | --- |
| Raw transactions | 340249 | 0 |
| After duplicate removal | 336547 | 3702 |
| After test order removal | 335647 | 900 |
| After cancellation removal | 326986 | 8661 |
| Delivered orders after separating refunds | 316981 | 10005 |
| After refund integration | 316981 | 0 |

Refund transactions were separated from order counts and their financial values were linked to original orders.

## 6. Timestamp Standardization
The audit identified 102,224 UTC records.
Legacy POS timestamps were converted to IST.
Existing app timestamps were preserved.
Ignoring timezone differences would have affected 17,710 day/night classifications and 201 launch-period classifications.

## 7. City Standardization
The original dataset contained 13 city spellings.
The store master was used to standardize 102,359
