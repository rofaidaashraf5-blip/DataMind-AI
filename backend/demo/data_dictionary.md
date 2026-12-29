# Sales Performance Demo - data dictionary

**This is synthetic demo data, generated for demonstration only.** It does not describe any real company.

Grain: one row per order line.

| Column | Type | Meaning |
| --- | --- | --- |
| order_id | text | Unique order identifier (ORD-######). |
| order_date | date | Date the order was placed (2025 calendar year). |
| product | text | Product name. Ten products across five categories. |
| category | text | Product category: Home, Stationery, Electronics, Kitchen, Office, Travel. |
| region | text | Egyptian sales region: Cairo, Giza, Alexandria, Delta, Upper Egypt, Red Sea. |
| channel | text | Sales channel: Online Store, Marketplace, Retail Partner, B2B. |
| customer_segment | text | Student, Professional, Small Business, Enterprise. |
| units | integer | Units sold on the line. |
| unit_price | decimal | List price per unit in EGP. |
| discount_pct | integer | Discount applied to the line, in percent (0-20). |
| revenue | decimal | Net revenue for the line in EGP, after discount. |
| satisfaction | decimal | Post-purchase satisfaction score, 1-5. Some values are missing on purpose. |

## Known data-quality notes
- 18 rows are duplicated on purpose, to exercise duplicate detection.
- Some `satisfaction` and `region` values are blank, to exercise missing-value handling.
- Around 0.6% of rows carry deliberately inflated `units` values (bulk orders) so anomaly detection has something real to find.

## Business definitions
- Revenue is recognised at order date, net of discount.
- November and December carry a seasonal uplift (holiday campaign); June and July carry a smaller one.
- A year-over-year trend of roughly +20% is built into the data.
