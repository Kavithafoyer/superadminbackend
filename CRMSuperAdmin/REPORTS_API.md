# Reports & Analytics API

Use authenticated GET requests under /{tenant}/superadmin/reports/. Access uses the existing IsSuperAdminPermission policy. Data is aggregated across the configured superadmin database.

| Report slug | Optional ID filters |
| --- | --- |
| executive-dashboard | product_id, partner_id |
| product-wise-reports | product_id, partner_id |
| subscription-revenue | product_id, partner_id, plan_id |
| customer-growth-retention | product_id, partner_id, plan_id |
| partner-performance | partner_id |
| addon-sales | product_id, partner_id, plan_id |

For each slug, use these operations.

- GET /{tenant}/superadmin/reports/{slug}/filters/ returns available database IDs, formats and date periods.
- GET /{tenant}/superadmin/reports/{slug}/ returns status, report and data. The data object contains filters_applied, kpis and the report-specific breakdowns.
- GET /{tenant}/superadmin/reports/{slug}/export/ accepts the same filters plus format=csv, xlsx or pdf. CSV is the default. It returns a file containing all sections including applied filters. Each row identifies a section, a field path and its value.

Use positive integer IDs. Omit optional IDs for all records. Date presets are last_30_days, last_90_days, last_12_months (default, including the current month) and ytd. For custom dates pass both from_date and to_date in YYYY-MM-DD format. Both boundaries are inclusive. Invalid dates and unsupported filters return HTTP 400.

Examples

    GET /pegatto_superadmin/superadmin/reports/addon-sales/filters/
    GET /pegatto_superadmin/superadmin/reports/addon-sales/?from_date=2026-01-01&to_date=2026-01-31
    GET /pegatto_superadmin/superadmin/reports/addon-sales/export/?date_range=ytd&format=xlsx

## Reading the numbers

- Billed revenue follows the existing INR invoice report. It excludes draft, void, cancelled, archived and deleted invoices. Invoice totals are allocated across lines before product and plan filtering. Billed revenue can include outstanding amounts.
- Add-on sales include add-on, storage, license and extension invoice lines. Revenue excludes purchases without a corresponding invoice in this ledger. Request conversion uses paid requests divided by requests made in the period.
- MRR includes non-trial INR subscriptions with recorded coverage on the snapshot date. Numeric terms such as 12 Months and named billing terms are normalized to a monthly rate. The subscription term takes precedence over the plan cycle. ARR is twelve times MRR. Renewal rate uses subscriptions ending in the period with a linked successor booked by period end. Renewals use Renewal_Date when present and otherwise use coverage start. Future coverage contributes no MRR before it begins.
- Customer metrics count distinct billing accounts with recorded subscription coverage. Growth cohorts start at the first recorded subscription in scope. Retention measures opening customers still covered at period end. Estimated lifetime revenue divides period ARPU by the churn fraction. Rates with an empty denominator are null.
- Tenant status, plan and partner status reflect the current stored values for records existing by the end date. Historical changes cannot be reconstructed from those fields. Training and certification use the dated academy records. Payouts use net amounts with a disbursement date in the period.
