# CSF MU — Mauritius Localization for ERPNext

Mauritius Revenue Authority (MRA) electronic invoicing and period-aware VAT filing workflows for ERPNext on the **Frappe/ERPNext v16** `version-16-hotfix` branch.

> **Scope and evidence:** This README describes features found in the v16 hotfix source and merged PR history as of 22 December 2026. Merged code is not evidence of deployment, site-level acceptance, or MRA approval. See [backlog.md](backlog.md) for the complete audited GitHub PR register (#1–#72), feature status, and pending gates.

## Business capabilities

| Capability | What it does | Evidence |
|---|---|---|
| MRA e-invoicing | Validates invoice and buyer information, maps item taxes, transmits fiscal invoices, records MRA responses, IRN and QR information | [PR #64](https://github.com/Aakvatech-Limited/csf_mu/pull/64) and existing invoice modules |
| Invoice variants | Standard invoices (STD), credit notes (CRN), debit notes (DRN), and configurable PRF/TRN | Existing MRA invoice flow |
| Per-company configuration | Separate `EBS Setting` records for credentials, endpoints, counter, certificate/key, flags, auto-send and VAT defaults | [#64](https://github.com/Aakvatech-Limited/csf_mu/pull/64), [#69](https://github.com/Aakvatech-Limited/csf_mu/pull/69) |
| Manual and queued submission | Manual resend, scheduled hourly retry of eligible pending invoices, and optional automatic sending after submit | [#67](https://github.com/Aakvatech-Limited/csf_mu/pull/67) |
| Single-request batch | Sends selected invoices in **one MRA request**, preserving an ordered same-type hash chain in the batch | [#72](https://github.com/Aakvatech-Limited/csf_mu/pull/72) |
| Integrity controls | Sequential invoice hash linkage, accepted-log integrity protection, daily integrity checks, and blocked cancellation of fiscalised invoices | [#65](https://github.com/Aakvatech-Limited/csf_mu/pull/65), [#67](https://github.com/Aakvatech-Limited/csf_mu/pull/67) |
| MRA issue timestamp | Captures actual server submit timestamp independently of a backdated accounting posting date | [#70](https://github.com/Aakvatech-Limited/csf_mu/pull/70) |
| VAT Return Filing | Classifies invoice lines by VAT return type, gathers filing-period transactions, supports input claims, carry-forward and adjustments | [#25](https://github.com/Aakvatech-Limited/csf_mu/pull/25), [#28](https://github.com/Aakvatech-Limited/csf_mu/pull/28), [#62](https://github.com/Aakvatech-Limited/csf_mu/pull/62) |
| VAT reconciliation | Base-currency tax reconciliation with rounding controls and ERPNext v16 item-wise tax detail reading | [#59](https://github.com/Aakvatech-Limited/csf_mu/pull/59), [#60](https://github.com/Aakvatech-Limited/csf_mu/pull/60) |
| Navigation and monitoring | CSF MU app icon, Dock/Sidebar and Workspace navigation, MRA monitoring and VAT filing views | [#46](https://github.com/Aakvatech-Limited/csf_mu/pull/46), [#63](https://github.com/Aakvatech-Limited/csf_mu/pull/63), [#71](https://github.com/Aakvatech-Limited/csf_mu/pull/71) |

## Installation

Install on a compatible Frappe/ERPNext v16 bench:

```bash
bench --site <your.site> install-app csf_mu
bench --site <your.site> migrate
bench --site <your.site> clear-cache
```

The app declares `frappe >=16,<17` and `erpnext >=16,<17` in `pyproject.toml` and `required_apps = ["erpnext"]` in `hooks.py`. Validate deployment Python compatibility and the bench/site upgrade process before installing. Review and back up existing credentials, files and settings before migrating an older CSF MU site.

## Configure MRA electronic invoicing

### 1. EBS Setting — one record per company

Create or review **EBS Setting** for each company. The older README instructions to populate a `CSF MU Settings Detail` child table are obsolete: [#64](https://github.com/Aakvatech-Limited/csf_mu/pull/64) migrated MRA settings to per-company EBS Setting, and [#69](https://github.com/Aakvatech-Limited/csf_mu/pull/69) moved VAT filing defaults there too.

Configure the relevant fields:

- Company; **Auth URL** and **Transmit URL** for the intended MRA environment.
- Username/password, EBS MRA ID, area code and certificate/key files, maintained by authorized administrators.
- **Disabled** and **Sandbox** flags. **Sandbox is a label only**; it does not automatically change endpoints. Verify the actual URLs before testing or transmitting.
- Optional **Auto Send to MRA on Submit**, **Enable PRF/TRN**, and **Max Invoices Per Request**.
- VAT Filing Defaults: recovery percentage, reconciliation tolerance, automatic rounding allocation, and blocking of unexplained VAT differences.

An EBS Setting invoice counter is protected against lowering on save. Certificates and keys use private storage and the form hides direct file links; this does **not** establish that privileged System Managers cannot download their files. Keep credentials and secret keys out of screenshots, logs and issue reports.

### 2. Company and Customer data

Configure the MRA-specific fields on **Company**, including TAN, BRN and business address. On **Customer**, configure applicable buyer type, tax registration, business address and transaction type. B2B/B2G sales are validated for their required buyer identifiers; requirements differ by transaction type.

### 3. Tax code mapping

Create appropriate **Sales Taxes and Charges Templates** and **Item Tax Templates** in ERPNext, then map the Item Tax Templates using **MRA Tax Code Map** to a tax code and nature (**GOODS** or **SERVICES**). Use the **Create MRA Item Tax Templates** action on Company where appropriate and review generated accounts/rates before use.

The existing mapping covers codes `TC01`–`TC06` (standard-rated, zero-rated, exempt, non-fiscal, exempt-body standard-rated, and out-of-scope supplies respectively). Verify current MRA classifications and customer tax treatment.

## Sales invoice lifecycle

1. Create a Sales Invoice with appropriate buyer details, invoice type and Item Tax Templates.
2. On validation/submit, the app applies MRA checks when the company's EBS Setting is enabled and records the issue timestamp. Eligible invoices are queued as **PENDING**; if auto-send is configured, transmission is scheduled after submit.
3. The MRA response is recorded in **MRA Einvoice Log** with request/response information, status and available fiscal identifiers such as IRN/QR information.
4. For temporary connectivity/server failures, the **hourly** scheduler attempts eligible pending invoices in order. MRA data-validation errors require correction; they are not automatically retried merely because the network recovers.
5. Authorized users can use **Re-Send to MRA** for an individual invoice or **Send to MRA (Batch Request)** from Sales Invoice List. The list batch uses **one request** for the selected invoices ([#72](https://github.com/Aakvatech-Limited/csf_mu/pull/72)), whereas submit, manual resend and scheduled retry operate individually.
6. An accepted/fiscalised invoice cannot be cancelled normally. Use the supported credit/debit note process, referencing the original successful invoice and stating the adjustment reason.

MRA hash linkage follows the most recent MRA-accepted document of the same type. The app also maintains an integrity hash for stored requests and includes a daily verification task. Verify background workers and scheduling after installation.

For CRN, use **Return / Credit Note** against the original accepted invoice and provide the required reason. For DRN, use the rate adjustment debit-note flow and required reference/reason. PRF/TRN types are available when enabled for that company.

## VAT filing

The **VAT Return Filing** DocType supports periodic VAT work with line-level VAT Return Type classification for Sales and Purchase Invoice items, tax recovery controls, input claim dates, adjustments and credits brought/carried forward.

- **VAT claim dates:** Purchase invoice line claims can be allocated to the applicable filing period; the classification and claim controls prevent inappropriate repeat claims.
- **Prior-period purchases / Box 13:** Purchase lines can use VAT Return Type `13` under [#62](https://github.com/Aakvatech-Limited/csf_mu/pull/62); taxable expense values remain in the transaction/snapshot while eligible VAT affects Box 13 and is excluded from the normal 6.x/9/10 allocation. **Important:** the `VAT Pre-Filing Validation` non-standard Script Report on BDCEL is not part of this repository and was **not** updated or tested in that PR. Do not claim an end-to-end validated Box 13 workflow until that external report is reconciled.
- **Credits:** The filing UI includes handling for opening excess credits and editable Boxes 12/16, with calculations that can reset amounts during pull/recalculation as designed.
- **Foreign currency:** Tax amounts used for VAT filing are reconciled in base/company currency; rounding tolerance and mixed-rate allocation are supported.
- **ERPNext v16 allocations:** Posted `item_wise_tax_details` rows are read where available, with legacy JSON fallback and reconciliation safeguards.
- **VAT form and navigation:** The VAT Return Filings shortcut is exposed in the MRA Integration Workspace.

**Not included:** [PR #61](https://github.com/Aakvatech-Limited/csf_mu/pull/61), which proposed reconstruction of inconsistent migrated VAT allocations from saved rates, was **closed without merging**. Do not describe its fallback as implemented.

## Monitoring, controls and known limitations

**MRA Einvoice Log** is the principal record for request/response details, error information and success status. App navigation also includes monitoring and reporting components. Permission-safe rendered dashboard verification remains a deployment acceptance task.

Do not conflate the following milestones:

- **Merged:** source is in the relevant GitHub branch.
- **Tested:** test/CI evidence exists for the precise revision.
- **Deployed:** an installed site has been migrated and verified.
- **Accepted:** the relevant business/compliance UAT and external MRA validations are complete.

Specific follow-ups are recorded in [backlog.md](backlog.md), including site-specific VAT Pre-Filing Validation changes, end-to-end EBS connectivity and role testing, migration verification, external Mosic reconciliation, and confirmation that historical v15-only work is effective on the v16 branch. The GitHub PR audit includes all 72 PRs and identifies five closed-unmerged PRs.

## Troubleshooting

- **MRA rejection:** Check company/customer identifiers and addresses, item tax mappings, original invoice references for CRN/DRN, request/response errors, company-specific URLs and EBS enabled state.
- **Unsent invoices:** Check auto-send configuration, scheduler and worker status, EBS enabled state, connection errors, and pending/error statuses.
- **VAT mismatch:** Check invoice line classification, VAT claim date, posted ERPNext tax allocations, the applicable company VAT defaults, currency conversion and rounding controls.
- **Missing VAT defaults:** Ask the authorized administrator to configure the company's EBS Setting. VAT users need not have direct access to MRA credentials.
- **Unexpected prior-period Box 13 validation errors:** Confirm whether the site's non-standard VAT Pre-Filing Validation report has been updated separately.

## Support and further work

For deployment assistance, MRA integration testing or Mauritius VAT customization, contact the Aakvatech implementation team. Track feature and release readiness in [backlog.md](backlog.md); update that register alongside future PRs before revising marketing material or feature infographics.
